"""Games: six of the lab's own, played with your hands (or the mouse)."""
from __future__ import annotations

import json
import math
import random
import threading
from pathlib import Path

from PyQt6.QtCore import QLineF, QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QPen

from holo import chessrules as C
from holo.base import Button, Experience, glow, text
from holo.create import outline, tidy

SCORES = Path(__file__).resolve().parent.parent / "memory" / "holo" / "scores.json"


def best_score(game: str, new: int = 0) -> int:
    """The record for a game; pass a score to store it if it beats the record."""
    try:
        data = json.loads(SCORES.read_text(encoding="utf-8"))
    except Exception:
        data = {}
    if new > data.get(game, 0):
        data[game] = new
        SCORES.parent.mkdir(parents=True, exist_ok=True)
        SCORES.write_text(json.dumps(data), encoding="utf-8")
    return data.get(game, 0)


def dot(p, x, y, r, colour, fill=90, width=2.0):
    c = QColor(colour)
    f = QColor(colour)
    f.setAlpha(fill)
    p.setPen(QPen(c, width))
    p.setBrush(f)
    p.drawEllipse(QPointF(x, y), r, r)
    p.setBrush(Qt.BrushStyle.NoBrush)


class Game(Experience):
    """Waits for Start; keeps a score and a record; stops when it's over."""
    category = "Games"
    start_button = True

    def __init__(self, lab=None):
        super().__init__(lab)
        self.rng = random.Random()
        self.aspect = 16 / 9
        self.running = self.over = False
        self.score = 0
        if self.start_button:
            self.buttons.append(Button("Start", .06, .93, self.start, w=.09, colour="#7dffa0"))
        self.new()

    def new(self):
        pass

    def start(self):
        self.score, self.over, self.running = 0, False, True
        self.new()

    def end(self, message: str):
        self.running, self.over = False, True
        record = best_score(self.name, self.score)
        self.say(f"{message} — score {self.score}, best {record}. Start to play again.")

    def hands(self, hands, aspect, now):
        self.aspect = aspect
        if self.running:
            self.play_frame(hands, now)

    def play_frame(self, hands, now):
        pass

    def dist(self, ax, ay, bx, by):
        return math.hypot((ax - bx) * self.aspect, ay - by)

    def hud(self, p, W, H_, main, extra=""):
        text(p, W / 2, H_ * .14, f"score {self.score}" + (f" · {extra}" if extra else ""), main, 12, 600)
        if not self.running:
            text(p, W / 2, H_ * .5, "GAME OVER" if self.over else "pinch START", "#ffd166", 22, 600)


# ── chess ───────────────────────────────────────────────────────────────────
GLYPH = {"k": "♚", "q": "♛", "r": "♜", "b": "♝", "n": "♞", "p": "♟"}


class Chess(Game):
    name, order = "Chess", 1
    help = "pinch a piece, carry it to a lit square, let go · fist = take back"
    start_button = False
    TOP, SIZE = .17, .095                       # board position as fractions of the height

    def __init__(self, lab=None):
        self.vs_computer = True
        self.thinking = None
        self.depth = 2
        super().__init__(lab)
        self.buttons = [Button("New game", .1, .3, self.new, w=.12),
                        Button("Take back", .1, .4, self.take_back, w=.12),
                        Button("Vs computer", .1, .5, self._opponent, w=.12, on=lambda: self.vs_computer)]

    def new(self):
        self.pos, self.history, self.carry, self.result = C.START, [], None, None
        self.thinking = None

    def _opponent(self):
        self.vs_computer = not self.vs_computer
        self.say("playing the computer" if self.vs_computer else "two players")

    def take_back(self):
        steps = 2 if self.vs_computer and len(self.history) % 2 == 0 else 1
        for _ in range(min(steps, len(self.history))):
            self.pos = self.history.pop()
        self.thinking = self.carry = self.result = None

    def gesture(self, action):
        if action in ("activate", "undo"):
            self.take_back()

    def square(self, x, y):
        left = .5 - 4 * self.SIZE / self.aspect
        f = math.floor((x - left) / (self.SIZE / self.aspect))
        r = math.floor((y - self.TOP) / self.SIZE)
        return r * 8 + f if 0 <= f < 8 and 0 <= r < 8 else None

    def centre(self, sq):
        left = .5 - 4 * self.SIZE / self.aspect
        return left + (sq % 8 + .5) * self.SIZE / self.aspect, self.TOP + (sq // 8 + .5) * self.SIZE

    def move(self, a, b) -> bool:
        if (a, b) not in C.legal(self.pos):
            return False
        self.history.append(self.pos)
        self.pos = C.apply(self.pos, (a, b))
        self.play(72 if self.pos[1] else 67, .5, "piano")
        state = C.status(self.pos)
        if state == "checkmate":
            self.result = ("Black" if self.pos[1] else "White") + " wins by checkmate"
        elif state == "stalemate":
            self.result = "stalemate: a draw"
        self.say(self.result or ("check!" if state == "check" else ""))
        return True

    def think(self):
        token = self.thinking = {"move": None, "done": False}
        position = self.pos

        def go():
            try:
                token["move"] = C.best_move(position, self.depth)
            finally:
                token["done"] = True
        threading.Thread(target=go, daemon=True, name="holo-chess").start()

    def hands(self, hands, aspect, now):
        self.aspect = aspect
        if self.vs_computer and not self.pos[1] and not self.result:
            if self.thinking is None:
                self.think()
            elif self.thinking["done"]:
                move, self.thinking = self.thinking["move"], None
                if move:
                    self.move(*move)
            return
        pin = next((h for h in hands if h.pinch and (not self.carry or h.key == self.carry[0])), None)
        if pin and not self.carry:
            sq = self.square(pin.x, pin.y)
            if sq is not None and not self.result and self.pos[0][sq] != "." and \
                    self.pos[0][sq].isupper() == self.pos[1]:
                self.carry = [pin.key, sq, pin.x, pin.y]
        elif pin:
            self.carry[2:] = pin.x, pin.y
        elif self.carry:
            _k, a, x, y = self.carry
            self.carry = None
            b = self.square(x, y)
            if b is not None and b != a:
                self.move(a, b)

    def paint(self, p, W, H_, main):
        s = self.SIZE * H_
        aim = {b for a, b in C.legal(self.pos) if self.carry and a == self.carry[1]}
        font = QFont("Segoe UI Symbol")
        font.setPixelSize(int(s * .74))
        for sq in range(64):
            cx, cy = self.centre(sq)
            box = QRectF(cx * W - s / 2, cy * H_ - s / 2, s, s)
            fill = QColor("#ffd166") if sq in aim else QColor(main)
            fill.setAlpha(110 if sq in aim else 62 if (sq % 8 + sq // 8) % 2 == 0 else 14)
            p.fillRect(box, fill)
        for sq, piece in enumerate(self.pos[0]):
            if piece == "." or (self.carry and sq == self.carry[1]):
                continue
            cx, cy = self.centre(sq)
            self._piece(p, font, cx * W, cy * H_, s, piece)
        if self.carry:
            self._piece(p, font, self.carry[2] * W, self.carry[3] * H_, s * 1.2, self.pos[0][self.carry[1]])
        for b in self.buttons:
            b.paint(p, W, H_, main)
        turn = self.result or ("thinking…" if self.thinking else "White to move" if self.pos[1] else "Black to move")
        text(p, W * .87, H_ * .5, turn, "#ffd166" if self.result else main, 12, W * .22)

    @staticmethod
    def _piece(p, font, x, y, s, piece):
        p.setFont(font)
        box = QRectF(x - s / 2, y - s / 2, s, s)
        p.setPen(QColor("#ffffff" if piece.isupper() else "#ff5d8f"))
        p.drawText(box, Qt.AlignmentFlag.AlignCenter, GLYPH[piece.lower()])


# ── tower defence ───────────────────────────────────────────────────────────
PATH = [(0.0, .3), (.25, .3), (.25, .72), (.55, .72), (.55, .34), (.8, .34), (.8, .62), (.93, .62)]
TOWERS = {"Pulse": (50, .17, 14, 1.0, "#22d3ff"), "Frost": (70, .15, 26, .35, "#7de8ff"),
          "Lance": (110, .3, 40, 2.6, "#ffd166")}      # cost, range, reload frames, damage


class CoreKeepers(Game):
    name, order = "Core Keepers", 2
    help = "pinch open ground to build a tower (they cost energy) · keep the glitches out of your core"

    def __init__(self, lab=None):
        self.kind = "Pulse"
        super().__init__(lab)
        for i, k in enumerate(TOWERS):
            self.buttons.append(Button(f"{k} {TOWERS[k][0]}", .38 + i * .12, .93,
                                       lambda k=k: setattr(self, "kind", k), w=.11,
                                       on=lambda k=k: self.kind == k))

    def new(self):
        self.energy, self.lives, self.wave, self.queue, self.wait = 150, 10, 0, 0, 30
        self.towers, self.enemies, self.shots = [], [], []
        self.pinched: set = set()
        self.length = [math.dist(a, b) for a, b in zip(PATH, PATH[1:])]

    def where(self, d):
        for (a, b), n in zip(zip(PATH, PATH[1:]), self.length):
            if d <= n:
                return a[0] + (b[0] - a[0]) * d / n, a[1] + (b[1] - a[1]) * d / n
            d -= n
        return PATH[-1]

    def can_build(self, x, y) -> bool:
        if not (.02 < x < .9 and .18 < y < .86):
            return False
        on_path = any(self.dist(x, y, *self.where(i / 150 * sum(self.length))) < .065 for i in range(151))
        return not on_path and all(self.dist(x, y, t["x"], t["y"]) > .09 for t in self.towers)

    def build(self, x, y) -> bool:
        cost = TOWERS[self.kind][0]
        if self.energy < cost or not self.can_build(x, y):
            return False
        self.energy -= cost
        self.towers.append({"x": x, "y": y, "kind": self.kind, "wait": 0})
        return True

    def play_frame(self, hands, now):
        live = {h.key for h in hands if h.pinch}
        for h in hands:
            if h.pinch and h.key not in self.pinched:
                self.build(h.x, h.y)
        self.pinched = live
        self.step()

    def step(self):
        self.wait -= 1
        if not self.queue and not self.enemies and self.wait <= 0:
            self.wave += 1
            self.queue = 4 + self.wave * 2
        if self.queue and self.wait <= 0:
            hp = 3 + self.wave * 1.6
            self.enemies.append({"d": 0.0, "hp": hp, "full": hp, "slow": 0})
            self.queue -= 1
            self.wait = 18 if self.queue else 90
        total = sum(self.length)
        for e in self.enemies:
            e["d"] += (.0022 + .00012 * self.wave) * (.5 if e["slow"] > 0 else 1)
            e["slow"] -= 1
        self.shots = []
        for t in self.towers:
            _cost, reach, reload, damage, colour = TOWERS[t["kind"]]
            t["wait"] -= 1
            if t["wait"] > 0:
                continue
            near = [e for e in self.enemies if e["hp"] > 0 and self.dist(t["x"], t["y"], *self.where(e["d"])) < reach]
            if near:
                e = max(near, key=lambda e: e["d"])
                e["hp"] -= damage
                if t["kind"] == "Frost":
                    e["slow"] = 45
                t["wait"] = reload
                self.shots.append((t["x"], t["y"], *self.where(e["d"]), colour))
        for e in list(self.enemies):
            if e["hp"] <= 0:
                self.enemies.remove(e)
                self.energy += 8
                self.score += 10
            elif e["d"] >= total:
                self.enemies.remove(e)
                self.lives -= 1
        if self.lives <= 0:
            self.end(f"the core fell on wave {self.wave}")

    def paint(self, p, W, H_, main):
        pen = QColor(main)
        pen.setAlpha(45)
        p.setPen(QPen(pen, .09 * H_, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawPolyline([QPointF(x * W, y * H_) for x, y in PATH])
        dot(p, PATH[-1][0] * W, PATH[-1][1] * H_, .06 * H_, "#7dffa0", 110, 3)
        for t in self.towers:
            colour = TOWERS[t["kind"]][4]
            dot(p, t["x"] * W, t["y"] * H_, .032 * H_, colour, 120)
            dot(p, t["x"] * W, t["y"] * H_, TOWERS[t["kind"]][1] * H_, colour, 5, .6)
        for e in self.enemies:
            x, y = self.where(e["d"])
            dot(p, x * W, y * H_, (.016 + .012 * max(0, e["hp"] / e["full"])) * H_, "#ff5d8f", 140)
        for x, y, a, b, colour in self.shots:
            glow(p, [QLineF(x * W, y * H_, a * W, b * H_)], colour, 2)
        super().paint(p, W, H_, main)
        self.hud(p, W, H_, main, f"energy {self.energy} · core {self.lives} · wave {self.wave}")


# ── archery ─────────────────────────────────────────────────────────────────
class SkyRange(Game):
    name, order = "Sky Range", 3
    help = "pinch the bow, pull back, let go · longer pull = faster arrow · watch the wind"
    BOW = (.14, .6)

    def new(self):
        self.arrows_left, self.wind = 12, 0.0
        self.arrow = self.draw = None
        self.targets = [self._target(.55 + i * .15) for i in range(3)]

    def _target(self, x):
        return {"x": x, "y": self.rng.uniform(.25, .75), "vy": self.rng.choice((-1, 1)) * self.rng.uniform(.002, .006),
                "r": self.rng.uniform(.045, .075)}

    def play_frame(self, hands, now):
        pin = next((h for h in hands if h.pinch), None)
        if pin and self.arrow is None and self.arrows_left:
            if self.draw or self.dist(pin.x, pin.y, *self.BOW) < .18:
                self.draw = (pin.x, pin.y)
        elif not pin and self.draw:
            x, y = self.draw
            self.draw = None
            dx, dy = (self.BOW[0] - x) * self.aspect, self.BOW[1] - y
            power = math.hypot(dx, dy)
            if power > .04:
                k = min(power, .35) / power * .16
                self.arrow = [self.BOW[0], self.BOW[1], dx * k / self.aspect, dy * k]
                self.arrows_left -= 1
        self.step()

    def step(self):
        for t in self.targets:
            t["y"] += t["vy"]
            if not .2 < t["y"] < .82:
                t["vy"] *= -1
        a = self.arrow
        if a:
            a[2] += self.wind
            a[3] += .0012
            for _ in range(4):                     # small steps so a fast arrow can't skip a target
                a[0] += a[2] / 4
                a[1] += a[3] / 4
                hit = next((t for t in self.targets if self.dist(a[0], a[1], t["x"], t["y"]) < t["r"]), None)
                if hit:
                    centre = self.dist(a[0], a[1], hit["x"], hit["y"]) < hit["r"] * .5
                    self.score += 50 if centre else 20
                    self.play(84 if centre else 72, .8, "bells")
                    self.targets[self.targets.index(hit)] = self._target(hit["x"])
                    a[0] = 9
                    break
            if a[0] > 1.05 or a[0] < -.05 or a[1] > 1.05:
                self.arrow = None
                self.wind = self.rng.uniform(-.00035, .00035)
        if not self.arrows_left and self.arrow is None:
            self.end("out of arrows")

    def paint(self, p, W, H_, main):
        for t in self.targets:
            for k, colour in ((1, "#22d3ff"), (.66, "#ff5d8f"), (.33, "#ffd166")):
                dot(p, t["x"] * W, t["y"] * H_, t["r"] * H_ * k, colour, 70)
        bx, by = self.BOW[0] * W, self.BOW[1] * H_
        pull = (self.draw[0] * W, self.draw[1] * H_) if self.draw else (bx, by)
        top, bottom = (bx, by - .14 * H_), (bx, by + .14 * H_)
        glow(p, [QLineF(*top, bx + .05 * H_, by), QLineF(bx + .05 * H_, by, *bottom)], "#c59bff", 3)
        glow(p, [QLineF(*top, *pull), QLineF(*pull, *bottom)], "#ffffff", 1)
        if self.draw:
            glow(p, [QLineF(*pull, bx + (bx - pull[0]) * .4, by + (by - pull[1]) * .4)], "#ffd166", 3)
        if self.arrow and self.arrow[0] < 2:
            x, y, vx, vy = self.arrow
            glow(p, [QLineF((x - vx) * W, (y - vy) * H_, x * W, y * H_)], "#ffd166", 3)
        super().paint(p, W, H_, main)
        wind = "calm" if abs(self.wind) < .00006 else ("wind →" if self.wind > 0 else "wind ←")
        self.hud(p, W, H_, main, f"arrows {self.arrows_left} · {wind}")


# ── space ───────────────────────────────────────────────────────────────────
class CometGuard(Game):
    name, order = "Comet Guard", 4
    help = "your ship follows your hand and fires by itself · pinch = shield (drains) · stop the comets"

    def new(self):
        self.x, self.lives, self.shield, self.on, self.frame = .5, 3, 100.0, False, 0
        self.bolts, self.comets = [], []

    def play_frame(self, hands, now):
        if hands:
            self.x += (hands[0].x - self.x) * .5
        self.on = bool(hands and hands[0].pinch and self.shield > 1)
        self.step()

    def step(self):
        self.frame += 1
        self.shield = max(0.0, self.shield - 1.4) if self.on else min(100.0, self.shield + .25)
        if self.frame % 8 == 0:
            self.bolts.append([self.x, .84])
        if self.frame % max(10, 36 - self.frame // 200) == 0:
            self.comets.append([self.rng.uniform(.06, .94), .16, self.rng.uniform(-.0015, .0015),
                                self.rng.uniform(.004, .006) + self.frame * .000001, self.rng.uniform(.025, .055)])
        for b in self.bolts:
            b[1] -= .03
        for c in self.comets:
            c[0] += c[2]
            c[1] += c[3]
        for c in list(self.comets):
            hit = next((b for b in self.bolts if self.dist(b[0], b[1], c[0], c[1]) < c[4] + .012), None)
            if hit:
                self.bolts.remove(hit)
                c[4] -= .018
                if c[4] < .02:
                    self.comets.remove(c)
                    self.score += 10
                continue
            if self.dist(c[0], c[1], self.x, .88) < c[4] + (.09 if self.on else .035):
                self.comets.remove(c)
                if not self.on:
                    self.lives -= 1
            elif c[1] > 1:
                self.comets.remove(c)
        self.bolts = [b for b in self.bolts if b[1] > .14]
        if self.lives <= 0:
            self.end("your ship is gone")

    def paint(self, p, W, H_, main):
        x, y = self.x * W, .88 * H_
        s = .035 * H_
        ship = [(x, y - s * 1.3), (x + s, y + s), (x, y + s * .4), (x - s, y + s), (x, y - s * 1.3)]
        glow(p, [QLineF(*a, *b) for a, b in zip(ship, ship[1:])], "#7dffa0", 2)
        if self.on:
            dot(p, x, y, .09 * H_, "#22d3ff", 40, 3)
        for bx, by in self.bolts:
            glow(p, [QLineF(bx * W, by * H_, bx * W, (by - .025) * H_)], "#ffd166", 2)
        for cx, cy, vx, vy, r in self.comets:
            glow(p, [QLineF(cx * W, cy * H_, (cx - vx * 9) * W, (cy - vy * 9) * H_)], "#ff8a3d", r * H_ * .4)
            dot(p, cx * W, cy * H_, r * H_, "#ff5d8f", 130)
        super().paint(p, W, H_, main)
        self.hud(p, W, H_, main, f"ships {self.lives} · shield {int(self.shield)}%")


# ── puzzle ──────────────────────────────────────────────────────────────────
# 8 x 5 grid. S source (shoots right), C crystal, # wall, / and \ mirrors.
LEVELS = (
    ("......#.", "....C../", "S......\\", "...\\....", "../....\\"),
    ("...#....", "\\\\...../", ".../\\//.", "..#.C...", "S....\\.."),
    ("..\\#.../", "S/./..#.", "....#...", ".//.../C", "/.\\...\\/"),
)


class LightPaths(Game):
    name, order = "Light Paths", 5
    help = "pinch a mirror to turn it · guide the beam into the crystal"
    start_button = False

    def __init__(self, lab=None):
        self.level = 0
        super().__init__(lab)
        self.buttons = [Button("Restart", .06, .93, self.new, w=.09),
                        Button("Next puzzle", .18, .93, self.skip, w=.12)]

    def new(self):
        self.grid = [list(row) for row in LEVELS[self.level]]
        self.turns, self.solved = 0, False
        self.pinched: set = set()

    def skip(self):
        self.level = (self.level + 1) % len(LEVELS)
        self.new()

    def beam(self):
        """Cells the light passes through, and whether it reaches the crystal."""
        x, y = next((c, r) for r, row in enumerate(self.grid) for c, v in enumerate(row) if v == "S")
        dx, dy, path = 1, 0, [(x, y)]
        for _ in range(80):
            x, y = x + dx, y + dy
            if not (0 <= x < 8 and 0 <= y < 5):
                return path + [(x, y)], False
            path.append((x, y))
            v = self.grid[y][x]
            if v == "C":
                return path, True
            if v == "#":
                return path, False
            if v == "/":
                dx, dy = -dy, -dx
            elif v == "\\":
                dx, dy = dy, dx
        return path, False

    def cell(self, x, y):
        c, r = int((x - .18) // .08), int((y - .2) // .13)
        return (c, r) if 0 <= c < 8 and 0 <= r < 5 else None

    def turn(self, c, r):
        v = self.grid[r][c]
        if v in "/\\" and not self.solved:
            self.grid[r][c] = "/" if v == "\\" else "\\"
            self.turns += 1
            if self.beam()[1]:
                self.solved = True
                self.play(84, .8, "bells")
                self.say(f"solved in {self.turns} turns — press Next puzzle")

    def hands(self, hands, aspect, now):
        for h in hands:
            if h.pinch and h.key not in self.pinched:
                at = self.cell(h.x, h.y)
                if at:
                    self.turn(*at)
        self.pinched = {h.key for h in hands if h.pinch}

    def paint(self, p, W, H_, main):
        centre = lambda c, r: ((.22 + c * .08) * W, (.265 + r * .13) * H_)
        grid = QColor(main)
        grid.setAlpha(50)
        for r in range(5):
            for c in range(8):
                x, y = centre(c, r)
                box = QRectF(x - .037 * W, y - .06 * H_, .074 * W, .12 * H_)
                p.setPen(QPen(grid, 1))
                p.drawRoundedRect(box, 8, 8)
                v = self.grid[r][c]
                if v in "/\\":
                    a, b = ((box.bottomLeft(), box.topRight()) if v == "/" else (box.topLeft(), box.bottomRight()))
                    mid = box.center()
                    glow(p, [QLineF(mid + (a - mid) * .6, mid + (b - mid) * .6)], "#c59bff", 3)
                elif v == "#":
                    p.fillRect(box.adjusted(8, 8, -8, -8), QColor(120, 140, 160, 120))
                elif v in "SC":
                    dot(p, x, y, .03 * H_, "#ffd166" if v == "S" else "#7dffa0", 220 if v == "S" or self.solved else 50)
        path = [QPointF(*centre(c, r)) for c, r in self.beam()[0]]
        glow(p, [QLineF(a, b) for a, b in zip(path, path[1:])], "#ffd166", 2)
        super(Game, self).paint(p, W, H_, main)
        text(p, W / 2, H_ * .15, f"puzzle {self.level + 1} of {len(LEVELS)} · turns {self.turns}", main, 12, 500)


# ── spells ──────────────────────────────────────────────────────────────────
SPELLS = {"triangle": ("Fire", 24, 18, "#ff8a3d"), "line": ("Spark", 10, 7, "#c59bff"),
          "circle": ("Ward", 0, 12, "#22d3ff"), "square": ("Mend", 0, 20, "#7dffa0")}   # name, damage, mana


class RuneDuel(Game):
    name, order = "Rune Duel", 6
    help = "draw with your index finger: triangle = fire · line = spark · circle = ward · square = mend"

    def new(self):
        self.hp, self.foe, self.mana, self.ward = 100, 100, 100.0, 0
        self.stroke, self.charge, self.flash = [], 150, None

    def cast(self, shape: str) -> bool:
        spell = SPELLS.get(shape)
        if not spell or self.mana < spell[2]:
            self.say("not enough mana" if spell else "that rune means nothing")
            return False
        name, damage, cost, colour = spell
        self.mana -= cost
        self.foe -= damage
        self.ward = 90 if name == "Ward" else self.ward
        self.hp = min(100, self.hp + 22) if name == "Mend" else self.hp
        self.flash = [colour, 12, name]
        self.play(60 + 2 * len(name), .8, "bells")
        if self.foe <= 0:
            self.foe = 0
            self.score = 500 + self.hp * 5
            self.end("you win the duel")
        return True

    def play_frame(self, hands, now):
        point = next((h for h in hands if h.gesture == "point"), None)
        if point:
            self.stroke = (self.stroke + [(point.x, point.y)])[-120:]
        elif self.stroke:
            stroke, self.stroke = self.stroke, []
            found = tidy(stroke, self.aspect) if len(stroke) > 8 else None
            if found:
                self.cast(found[0])
        if self.running:
            self.step()

    def step(self):
        self.mana = min(100.0, self.mana + .3)
        self.ward = max(0, self.ward - 1)
        self.charge -= 1
        if self.charge <= 0:
            self.charge = self.rng.randint(90, 160)
            hit = self.rng.choice((9, 12, 18))
            if self.ward:
                self.flash = ["#22d3ff", 12, "blocked!"]
            else:
                self.hp -= hit
                self.flash = ["#ff5d6c", 12, f"-{hit}"]
            if self.hp <= 0:
                self.hp = 0
                self.end("the sentinel wins")
        if self.flash:
            self.flash[1] -= 1
            if self.flash[1] <= 0:
                self.flash = None

    def paint(self, p, W, H_, main):
        for label, value, x, colour in (("you", self.hp, .2, "#7dffa0"), ("sentinel", self.foe, .8, "#ff5d8f"),
                                        ("mana", int(self.mana), .2, "#22d3ff")):
            y = H_ * (.2 if label != "mana" else .25)
            p.fillRect(QRectF((x - .12) * W, y, .24 * W * value / 100, 12), QColor(colour))
            text(p, x * W, y - 10, f"{label} {value}", colour, 9)
        cx, cy, r = .8 * W, .5 * H_, H_ * (.1 + .04 * max(0, 1 - self.charge / 90))
        for k, sides in ((1.0, 3), (.7, 4)):
            pts = [QPointF(cx + math.cos(i / sides * 6.283 + self.charge * .04 * k) * r * k * 1.4,
                           cy + math.sin(i / sides * 6.283 + self.charge * .04 * k) * r * k * 1.4)
                   for i in range(sides + 1)]
            glow(p, [QLineF(a, b) for a, b in zip(pts, pts[1:])], "#ff5d8f", 2)
        if self.ward:
            dot(p, .2 * W, .55 * H_, .14 * H_, "#22d3ff", 30, 3)
        if len(self.stroke) > 1:
            glow(p, [QLineF(a[0] * W, a[1] * H_, b[0] * W, b[1] * H_) for a, b in zip(self.stroke, self.stroke[1:])],
                 "#ffd166", 3)
        if self.flash:
            text(p, W / 2, H_ * .4, self.flash[2], self.flash[0], 24, 400)
        for i, (shape, (name, _d, cost, colour)) in enumerate(SPELLS.items()):
            x = W * (.3 + i * .14)
            if shape == "line":
                pts = [(x - 18, H_ * .84), (x + 18, H_ * .8)]
            else:
                pts = [((px - .5) * W + x, py * H_) for px, py in outline(shape, .5, .82, .025, W / H_)]
            glow(p, [QLineF(*a, *b) for a, b in zip(pts, pts[1:])], colour, 1.5)
            text(p, x, H_ * .875, f"{name} {cost}", colour, 9)
        super().paint(p, W, H_, main)
        self.hud(p, W, H_, main)
