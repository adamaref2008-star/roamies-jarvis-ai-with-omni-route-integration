"""Theremin, beat maker, gears, sand & water, kaleidoscope, star core and command mode."""
from __future__ import annotations

import math
import random
import threading
import time

import numpy as np
from PyQt6.QtCore import QLineF, QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QImage, QPen

from holo.base import PALETTE, Button, Experience, glow, text


def _circle(p, x, y, r, colour, fill=40, width=2.0):
    c, f = QColor(colour), QColor(colour)
    f.setAlpha(fill)
    p.setPen(QPen(c, width))
    p.setBrush(f)
    p.drawEllipse(QPointF(x, y), r, r)
    p.setBrush(Qt.BrushStyle.NoBrush)


def _ring(x, y, r, sides, turn=0.0):
    pts = [QPointF(x + math.cos(turn + i / sides * 6.2832) * r, y + math.sin(turn + i / sides * 6.2832) * r)
           for i in range(sides + 1)]
    return [QLineF(a, b) for a, b in zip(pts, pts[1:])]


class Theremin(Experience):
    name, category, order = "Theremin", "Music", 5
    help = "one open hand: left-right = pitch, up-down = loudness · fist or take it away = silence"

    def __init__(self, lab=None):
        super().__init__(lab)
        self.hz = self.vol = 0.0

    def _sound(self):
        tone = getattr(getattr(self.lab, "synth", None), "tone", None)
        if tone:
            tone(self.hz, self.vol)

    def hands(self, hands, aspect, now):
        h = next((h for h in hands if h.gesture != "fist"), None)
        if h:
            self.hz = 130.8 * 2 ** (max(0.0, min(1.0, h.x)) * 3)       # three octaves
            self.vol = max(0.0, min(.35, (.9 - h.y) * .5))
        else:
            self.vol = 0.0
        self._sound()

    def close(self):
        self.vol = 0.0
        self._sound()

    def paint(self, p, W, H_, main):
        t = time.monotonic()
        if self.vol:
            pts = [QPointF(W * i / 160, H_ * (.55 + self.vol * .6 * math.sin(i * self.hz / 2200 + t * 9)))
                   for i in range(161)]
            glow(p, [QLineF(a, b) for a, b in zip(pts, pts[1:])], "#c59bff", 2)
        text(p, W / 2, H_ * .2, f"{self.hz:.0f} Hz" if self.vol else "silent", main, 16, 300)
        super().paint(p, W, H_, main)


class BeatMaker(Experience):
    name, category, order = "Beat maker", "Music", 6
    help = "pinch squares to build a drum pattern, then Play"
    ROWS = (("Hat", 42), ("Snare", 38), ("Tom", 45), ("Kick", 36))

    def __init__(self, lab=None):
        super().__init__(lab)
        self.grid = [[False] * 16 for _ in self.ROWS]
        self.playing, self.step, self.bpm, self.next_at = False, -1, 100, 0.0
        self.pinched: set = set()
        self.buttons = [Button("Play", .35, .9, self.toggle, w=.1, on=lambda: self.playing),
                        Button("Slower", .47, .9, lambda: self._tempo(-10), w=.1),
                        Button("Faster", .59, .9, lambda: self._tempo(10), w=.1),
                        Button("Wipe", .71, .9, self.wipe, w=.1)]

    def toggle(self):
        self.playing, self.step, self.next_at = not self.playing, -1, 0.0

    def _tempo(self, d):
        self.bpm = max(60, min(180, self.bpm + d))
        self.say(f"{self.bpm} beats per minute")

    def wipe(self):
        self.grid = [[False] * 16 for _ in self.ROWS]

    def cell(self, x, y):
        c, r = int((x - .12) // .052), int((y - .3) // .12)
        return (r, c) if 0 <= c < 16 and 0 <= r < 4 else None

    def hands(self, hands, aspect, now):
        for h in hands:
            if h.pinch and h.key not in self.pinched:
                at = self.cell(h.x, h.y)
                if at:
                    self.grid[at[0]][at[1]] = not self.grid[at[0]][at[1]]
        self.pinched = {h.key for h in hands if h.pinch}
        if self.playing and now >= self.next_at:
            self.step = (self.step + 1) % 16
            self.next_at = now + 60 / self.bpm / 4
            for row, (_name, midi) in zip(self.grid, self.ROWS):
                if row[self.step]:
                    self.play(midi, .8, "drum")

    def paint(self, p, W, H_, main):
        for r, (name, _m) in enumerate(self.ROWS):
            text(p, W * .07, H_ * (.36 + r * .12), name, main, 11, 90)
            for c in range(16):
                box = QRectF((.12 + c * .052) * W + 2, (.3 + r * .12) * H_ + 3, .052 * W - 4, .12 * H_ - 6)
                col = QColor("#ffd166") if self.grid[r][c] else QColor(main)
                col.setAlpha(210 if self.grid[r][c] else 70 if self.playing and c == self.step else
                             34 if c % 4 == 0 else 14)
                p.fillRect(box, col)
        super().paint(p, W, H_, main)


class Gears(Experience):
    name, category, order = "Gears", "Science", 4
    help = "pinch and drag a gear until its teeth touch another · the gold one is the motor"

    def __init__(self, lab=None):
        super().__init__(lab)
        self.aspect = 16 / 9
        self.held: dict = {}
        self.buttons = [Button("Add small", .38, .9, lambda: self.add(.07), w=.11),
                        Button("Add big", .5, .9, lambda: self.add(.13), w=.11),
                        Button("Reset", .62, .9, self.reset, w=.11)]
        self.reset()

    def reset(self):
        self.gears = [{"x": .3, "y": .5, "r": .11, "a": 0.0, "speed": .03}]
        self.add(.07, .46, .5)
        self.add(.13, .66, .55)

    def add(self, r, x=.8, y=.35):
        if len(self.gears) < 14:
            self.gears.append({"x": x, "y": y, "r": r, "a": 0.0, "speed": 0.0})

    def turn(self):
        """Spread the motor's turning through every gear that touches it."""
        for g in self.gears[1:]:
            g["speed"] = 0.0
        done, todo, self.jammed = {0}, [0], False
        while todo:
            i = todo.pop()
            a = self.gears[i]
            for j, b in enumerate(self.gears):
                d = math.hypot((a["x"] - b["x"]) * self.aspect, a["y"] - b["y"])
                if j == i or abs(d - a["r"] - b["r"]) > .025:
                    continue
                speed = -a["speed"] * a["r"] / b["r"]                 # opposite way, geared by size
                if j not in done:
                    b["speed"] = speed
                    done.add(j)
                    todo.append(j)
                elif abs(b["speed"] - speed) > 1e-6:
                    self.jammed = True
        for g in self.gears:
            g["a"] += 0.0 if self.jammed else g["speed"]
        return len(done)

    def hands(self, hands, aspect, now):
        self.aspect = aspect
        live = {h.key: h for h in hands if h.pinch}
        self.held = {k: v for k, v in self.held.items() if k in live}
        for k, h in live.items():
            if k not in self.held:
                self.held[k] = next((g for g in self.gears
                                     if math.hypot((g["x"] - h.x) * aspect, g["y"] - h.y) < g["r"]), None)
            if self.held[k] is not None:
                self.held[k]["x"], self.held[k]["y"] = h.x, h.y
        self.turn()

    def paint(self, p, W, H_, main):
        for i, g in enumerate(self.gears):
            x, y, r = g["x"] * W, g["y"] * H_, g["r"] * H_
            col = "#ffd166" if i == 0 else "#ff5d6c" if self.jammed else "#7dffa0" if g["speed"] else main
            teeth = max(8, int(g["r"] * 130))
            pts = []
            for k in range(teeth * 4 + 1):
                a = g["a"] + k / (teeth * 4) * 6.2832
                rr = r + (8 if k % 4 in (1, 2) else -6)
                pts.append(QPointF(x + math.cos(a) * rr, y + math.sin(a) * rr))
            glow(p, [QLineF(a, b) for a, b in zip(pts, pts[1:])], col, 1.4)
            glow(p, [QLineF(x, y, x + math.cos(g["a"]) * r * .7, y + math.sin(g["a"]) * r * .7)], col, 2)
            _circle(p, x, y, r * .18, col)
        if getattr(self, "jammed", False):
            text(p, W / 2, H_ * .2, "JAMMED — those gears fight each other", "#ff5d6c", 13, 500)
        super().paint(p, W, H_, main)


class Matter(Experience):
    """Falling-grain simulation: sand piles, water flows, stone stays."""
    name, category, order = "Sand & water", "Playground", 2
    help = "point to pour · open palm to wipe · buttons choose sand, water or stone"
    COLS, ROWS = 160, 90
    KINDS = {"Sand": 1, "Water": 2, "Stone": 3}

    def __init__(self, lab=None):
        super().__init__(lab)
        self.kind = 1
        self.rng = np.random.default_rng(4)
        self.flip = False
        self.g = np.zeros((self.ROWS, self.COLS), np.uint8)
        self.buttons = [Button(n, .35 + i * .11, .93, lambda v=v: setattr(self, "kind", v), w=.1,
                               on=lambda v=v: self.kind == v) for i, (n, v) in enumerate(self.KINDS.items())]
        self.buttons.append(Button("Empty", .72, .93, lambda: self.g.fill(0), w=.1))

    def pour(self, x, y, kind, size=2):
        c, r = int(x * self.COLS), int(y * self.ROWS)
        area = self.g[max(0, r - size): max(0, r + size + 1), max(0, c - size): max(0, c + size + 1)]
        if kind == 0:
            area[:] = 0
        else:
            area[(area == 0) & (self.rng.random(area.shape) < (1.0 if kind == 3 else .45))] = kind

    def _fall(self, kind, dx, dy):
        """Move every grain of `kind` one cell by (dx, dy) where there's room, bottom row first."""
        g = self.g
        rows = range(self.ROWS - 2, -1, -1) if dy else range(self.ROWS)
        for r in rows:
            src, dst = g[r], g[r + dy]
            free = (dst == 0) | ((dst == 2) if kind == 1 and dy else False)     # sand sinks in water
            move = src == kind
            if dx > 0:
                move[-dx:] = False
                move[:-dx] &= free[dx:]
            elif dx < 0:
                move[:-dx] = False
                move[-dx:] &= free[:dx]
            else:
                move &= free
            cols = np.flatnonzero(move)
            if not dy:                                   # sideways within a row: no two into one cell
                cols = cols[g[r, cols + dx] == 0]
            if len(cols):
                under = dst[cols + dx].copy()
                dst[cols + dx] = kind
                src[cols] = under

    def step(self):
        self.flip = not self.flip
        side = 1 if self.flip else -1
        for kind in (1, 2):
            self._fall(kind, 0, 1)
            self._fall(kind, side, 1)
            self._fall(kind, -side, 1)
        self._fall(2, side, 0)

    def hands(self, hands, aspect, now):
        for h in hands:
            if h.gesture == "point" or h.pinch:
                self.pour(h.x, h.y, self.kind)
            elif h.gesture == "open":
                self.pour(h.x, h.y, 0, 7)
        self.step()

    def paint(self, p, W, H_, main):
        table = np.array([0x00000000, 0xFFE8C27A, 0xD03AA8FF, 0xFF8795A8], np.uint32)
        rgba = table[self.g]
        img = QImage(rgba.tobytes(), self.COLS, self.ROWS, self.COLS * 4, QImage.Format.Format_ARGB32)
        p.drawImage(QRectF(0, 0, W, H_), img.copy())
        super().paint(p, W, H_, main)


class Kaleidoscope(Experience):
    name, category, order = "Symmetry", "Create", 4
    help = "point to draw; every line is mirrored around the middle · pinch a button"

    def __init__(self, lab=None):
        super().__init__(lab)
        self.folds, self.aspect = 8, 16 / 9
        self.strokes: list = []
        self.live: dict = {}
        self.buttons = [Button("Folds", .38, .92, self.more, w=.11),
                        Button("Undo", .5, .92, lambda: self.gesture("undo"), w=.11),
                        Button("Clear", .62, .92, lambda: self.strokes.clear(), w=.11)]

    def more(self):
        self.folds = {4: 6, 6: 8, 8: 12, 12: 4}[self.folds]
        self.say(f"{self.folds} folds")

    def gesture(self, action):
        if action == "undo" and self.strokes:
            self.strokes.pop()
        elif action in ("next_tool", "activate"):
            self.more()

    def hands(self, hands, aspect, now):
        self.aspect = aspect
        points = {h.key: h for h in hands if h.gesture == "point"}
        self.live = {k: v for k, v in self.live.items() if k in points}
        for k, h in points.items():
            if k not in self.live:
                self.live[k] = {"pts": [], "col": PALETTE[len(self.strokes) % len(PALETTE)]}
                self.strokes = self.strokes[-60:] + [self.live[k]]
            pts = self.live[k]["pts"]
            if len(pts) < 500:
                pts.append(((h.x - .5) * aspect, h.y - .5))

    def paint(self, p, W, H_, main):
        for s in self.strokes:
            if len(s["pts"]) < 2:
                continue
            colour = QColor(s["col"])
            p.setPen(QPen(colour, 2.2))
            for k in range(self.folds):
                c, sn = math.cos(k * 6.2832 / self.folds), math.sin(k * 6.2832 / self.folds)
                for mirror in (1, -1):
                    p.drawPolyline([QPointF(W / 2 + (x * c - y * mirror * sn) * H_,
                                            H_ / 2 + (x * sn + y * mirror * c) * H_) for x, y in s["pts"]])
        super().paint(p, W, H_, main)


class StarCore(Experience):
    name, category, order = "Star core", "Energy", 3
    help = "pinch the four cells into the sockets · then spread two hands to turn the power up"
    SOCKETS = ((.5, .24), (.66, .52), (.5, .8), (.34, .52))

    def __init__(self, lab=None):
        super().__init__(lab)
        self.buttons = [Button("Take apart", .9, .92, self.reset, w=.12)]
        self.reset()

    def reset(self):
        self.cells = [{"x": .1, "y": .25 + i * .17, "in": None} for i in range(4)]
        self.held, self.power, self.spin = {}, .3, 0.0

    @property
    def online(self) -> bool:
        return all(c["in"] is not None for c in self.cells)

    def hands(self, hands, aspect, now):
        live = {h.key: h for h in hands if h.pinch}
        for k in [k for k in self.held if k not in live]:
            cell = self.held.pop(k)
            if cell is None:
                continue
            taken = {c["in"] for c in self.cells if c is not cell}
            for i, (x, y) in enumerate(self.SOCKETS):
                if i not in taken and math.hypot((cell["x"] - x) * aspect, cell["y"] - y) < .09:
                    cell.update(x=x, y=y)
                    cell["in"] = i
                    self.play(64 + 4 * sum(c["in"] is not None for c in self.cells), .8, "bells")
                    if self.online:
                        self.say("core online — spread your hands for power")
        for k, h in live.items():
            if k not in self.held:
                self.held[k] = next((c for c in self.cells
                                     if math.hypot((c["x"] - h.x) * aspect, c["y"] - h.y) < .07), None)
            if self.held[k] is not None:
                self.held[k].update(x=h.x, y=h.y)
                self.held[k]["in"] = None
        free = [h for h in hands if not h.pinch]
        if self.online and len(free) == 2:
            d = math.hypot((free[0].x - free[1].x) * aspect, free[0].y - free[1].y)
            self.power += (max(.1, min(1.0, d / 1.2)) - self.power) * .15
        self.spin += .01 + (self.power * .12 if self.online else 0)

    def paint(self, p, W, H_, main):
        cx, cy = .5 * W, .52 * H_
        lit = self.online
        for x, y in self.SOCKETS:
            glow(p, _ring(x * W, y * H_, .06 * H_, 4, 0), main, 1.2)
        for k, (r, sides) in enumerate(((.09, 5), (.14, 7), (.19, 9))):
            glow(p, _ring(cx, cy, r * H_, sides, self.spin * (1 if k % 2 == 0 else -1.4)),
                 "#ff8ad8" if lit else "#4a6070", 1.5)
        _circle(p, cx, cy, H_ * (.03 + (.045 * self.power if lit else 0)), "#ffd166" if lit else "#4a6070",
                200 if lit else 60)
        if lit:
            for x, y in self.SOCKETS:
                for i in range(5):
                    f = (i / 5 + self.spin * .6) % 1.0
                    _circle(p, x * W + (cx - x * W) * f, y * H_ + (cy - y * H_) * f, 3 + 3 * self.power, "#ffd166", 255)
        for c in self.cells:
            glow(p, _ring(c["x"] * W, c["y"] * H_, .045 * H_, 6, self.spin if c["in"] is not None else 0),
                 "#ffd166" if c["in"] is not None else "#7dffa0", 2.5)
        text(p, W / 2, H_ * .14, f"STAR CORE  {int(self.power * 100)}%" if lit else "STAR CORE offline",
             "#ffd166" if lit else main, 14, 400)
        super().paint(p, W, H_, main)


class CommandMode(Experience):
    name, category, order = "Command mode", "Control", -1
    help = "your PC and Ultron's systems, live · say 'open the holo lab command mode'"

    def __init__(self, lab=None):
        super().__init__(lab)
        self.stats: dict = {}
        self.info: dict = {}
        self.next_at = 0.0
        self.busy = False
        self.history: list = []
        self.spin = 0.0

    def collect(self):
        try:
            import psutil
            disk = psutil.disk_usage("/")
            self.stats = {"CPU": psutil.cpu_percent(interval=.2), "RAM": psutil.virtual_memory().percent,
                          "Disk": disk.percent}
            self.history = (self.history + [self.stats["CPU"]])[-60:]
        except Exception as e:
            self.say(f"no system readings: {e}")
        try:
            from core import command_center
            self.info = command_center.overview()
        except Exception as e:
            self.say(f"no mission status: {e}")
        finally:
            self.busy = False

    def hands(self, hands, aspect, now):
        self.spin += .012
        if now >= self.next_at and not self.busy:
            self.next_at, self.busy = now + 3.0, True
            threading.Thread(target=self.collect, daemon=True, name="holo-status").start()

    def paint(self, p, W, H_, main):
        stats, info = self.stats, self.info
        for i, (name, value) in enumerate(stats.items()):
            x, y, r = W * .12, H_ * (.28 + i * .22), H_ * .08
            col = "#ff5d6c" if value > 85 else "#ffd166" if value > 60 else "#22d3ff"
            glow(p, _ring(x, y, r, 48)[:max(1, int(48 * value / 100))], col, 4)
            text(p, x, y, f"{name} {value:.0f}%", col, 10, 160)
        for k, (r, sides) in enumerate(((.1, 3), (.16, 6), (.22, 10))):
            glow(p, _ring(W * .5, H_ * .5, r * H_, sides, self.spin * (k + 1) * (-1) ** k), main, 1.2)
        text(p, W / 2, H_ * .5, str(info.get("persona", "ULTRON")), "#ffffff", 14, 200)
        if len(self.history) > 1:
            pts = [QPointF(W * (.35 + .3 * i / 59), H_ * (.88 - .1 * v / 100)) for i, v in enumerate(self.history)]
            glow(p, [QLineF(a, b) for a, b in zip(pts, pts[1:])], "#22d3ff", 1.2)
        rows = [(f"{s['name']}: {s['state']}", "#7dffa0" if s.get("ok") else "#ffd166")
                for s in info.get("systems", [])]
        rows += [(f"▸ {c['name']}: {c['state']}", "#ffffff") for c in info.get("active", [])[:5]]
        rows += [(f"! {a['text']}", "#ff5d8f") for a in info.get("alerts", [])[:5]]
        for i, (line, colour) in enumerate(rows[:16]):
            text(p, W * .82, H_ * (.2 + i * .045), line[:52], colour, 9, W * .32, False)
        super().paint(p, W, H_, main)
