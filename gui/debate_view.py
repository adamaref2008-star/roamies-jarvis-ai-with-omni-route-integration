"""The argument, acted out: the four Roamies come onto the desktop and get physical.

The stage is see-through and lets clicks pass to whatever is underneath; only the small
button bar takes the mouse.
"""
from __future__ import annotations

import math
import random
import threading
import time
from pathlib import Path

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import (QColor, QFont, QFontMetrics, QGuiApplication, QPainter, QPainterPath,
                         QPen, QPixmap, QRadialGradient)
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QWidget

from core import custom_picture, debate, debate_voice

PICTURES = Path(__file__).resolve().parent.parent / "assets" / "roamie_designs"
DEFAULT_LOOKS = {"jarvis": "jarvis", "ultron": "ultren", "friday": "friday", "nova": "zigzag", "spidey": "spidey"}
SIZE = 120                                     # how big a Roamie stands
MOVES = {"ultron": "slam", "friday": "flurry", "jarvis": "beam", "nova": "comet"}
SHOUTS = {"slam": "KRA-KOOM!", "flurry": "BAM!", "beam": "ZZRAAK!", "comet": "WHAM!"}
WINDUP = {"slam": 0.95, "flurry": 0.4, "beam": 0.7, "comet": 0.75}      # seconds before it lands


def face_of(who: str):
    from memory.config_manager import get_plugin_config
    look = get_plugin_config("roamies").get(f"style_{who}") or DEFAULT_LOOKS[who]
    return custom_picture.path_for(who) if look == "custom" else PICTURES / f"{look}.png"


class Actor:
    def __init__(self, key: str, home: float, start: float):
        self.key, self.home = key, home
        self.x, self.y, self.vx, self.vy = start, 0.0, 0.0, 0.0      # y: height above the floor, negative is up
        self.angle = self.spin = self.squash = self.shield = 0.0
        self.trail: list[tuple] = []
        self.mood, self.mood_until = "", 0.0
        self.face: QPixmap | None = None

    def feel(self, mood: str, seconds: float) -> None:
        self.mood, self.mood_until = mood, time.monotonic() + seconds

    def hit(self, direction: float, power: float) -> None:
        self.vx += direction * power
        self.vy -= power * 0.55
        self.spin += direction * power * 0.9
        self.squash = 0.35
        self.feel("dizzy", 1.1)


class DebateView(QWidget):
    turned_off = pyqtSignal()
    speech_over = pyqtSignal(int)                 # a spoken line finished (its ticket)
    mic = pyqtSignal(bool)                        # True: close the microphone while they talk

    def __init__(self):
        flags = (Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
                 | Qt.WindowType.WindowStaysOnTopHint)
        super().__init__(None, flags | Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)

        self.bar = QWidget(None, flags)
        self.bar.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.bar.setStyleSheet(
            "QWidget{background:#0d1220;} QPushButton{background:#161e30;color:#dbe4fb;"
            "border:1px solid #2b3756;border-radius:11px;padding:6px 13px;}")
        row = QHBoxLayout(self.bar)
        row.setContentsMargins(8, 6, 8, 6)
        self.voice_btn = QPushButton()
        self.voice_btn.clicked.connect(lambda _=False: self._toggle_voice())
        off = QPushButton("Turn arguing off")
        off.clicked.connect(lambda _=False: (self.turned_off.emit(), self.close_view()))
        close = QPushButton("Close")
        close.clicked.connect(lambda _=False: self.close_view())
        for b in (self.voice_btn, off, close):
            row.addWidget(b)

        self.actors: dict[str, Actor] = {}
        self.question = ""
        self.speaker: str | None = None
        self.text, self.shown_at = "", 0.0
        self.winner: str | None = None
        self.bits: list[list] = []                # [x, y, vx, vy, born, colour]
        self.rings: list[list] = []               # [x, y, born, colour]
        self.shout: tuple | None = None           # (word, x, y, born)
        self.shake = 0.0
        self._charge: tuple | None = None         # (attacker, target, move, lands_at, began)
        self._hits: list[tuple] = []              # follow-up blows: (at, attacker, target, last)
        self.beam: tuple | None = None            # (attacker, target, born)
        self.cracks: list[tuple] = []             # (x, born, spokes)
        self.flash = self.slow = 0.0
        self.banner: tuple = ("", 0.0)
        self._attacks = 0
        self._steps: list = []
        self._ticket = 0
        self.speech_over.connect(self._spoken)
        self._next = QTimer(self)
        self._next.setSingleShot(True)
        self._next.timeout.connect(self._step)
        self._frame = QTimer(self)
        self._frame.timeout.connect(self._tick)
        self._last = time.monotonic()

    # ── show ──
    def play(self, result: dict) -> None:
        self._silence()
        area = QGuiApplication.primaryScreen().availableGeometry()
        height = min(460, area.height())
        self.setGeometry(area.left(), area.bottom() - height + 1, area.width(), height)
        span = min(area.width() - 2 * SIZE, 900)
        first = (area.width() - span) / 2
        self.actors = {}
        for i, key in enumerate(debate.CAST):
            actor = Actor(key, first + span * i / 3, -SIZE if i < 2 else area.width() + SIZE)
            pic = QPixmap(str(face_of(key)))
            actor.face = None if pic.isNull() else pic
            self.actors[key] = actor
        self.question = result["question"]
        self.speaker, self.text, self.winner, self._charge = None, "", None, None
        self.bits, self.rings, self.shout = [], [], None
        self._hits, self.cracks, self.beam = [], [], None
        self.flash = self.slow = 0.0
        self.banner, self._attacks = ("", 0.0), 0
        turns = result["turns"] or [{"who": k, "say": v} for k, v in result["answers"].items()]
        self._steps = [(t["who"], t["say"], t.get("kind", "open"), t.get("to")) for t in turns]
        if result["verdict"]:
            self._steps.append((None, result["verdict"], "verdict", None))
        self._won_by = result.get("winner") if result.get("winner") in self.actors else None
        self._voice_label()
        self.show()
        self.raise_()
        self.bar.adjustSize()
        self.bar.move(area.center().x() - self.bar.width() // 2, area.bottom() - self.bar.height() - 4)
        self.bar.show()
        self.bar.raise_()
        self._last = time.monotonic()
        self._frame.start(16)
        self._next.start(1100)                    # time to walk on

    # ── voice ──
    def _voice_label(self) -> None:
        self.voice_btn.setText("🔊 Voices on" if debate.speaking() else "🔇 Voices off")

    def _toggle_voice(self) -> None:
        debate.set_speaking(not debate.speaking())
        self._voice_label()
        self.bar.adjustSize()
        if not debate.speaking():
            self._silence()
            if self._steps:
                self._next.start(2500)

    def _silence(self) -> None:
        """Cut off whatever is being said and give the microphone back."""
        self._ticket += 1
        debate_voice.stop()
        self.mic.emit(False)

    def _say(self, who, text: str) -> None:
        self._ticket += 1
        ticket = self._ticket
        self.mic.emit(True)                       # or the assistant would answer the argument

        def work():
            try:
                debate_voice.speak(who, text, lambda: ticket == self._ticket)
            except Exception as e:
                print(f"[Debate] voice: {e}")
                threading.Event().wait(1.6 + 0.06 * len(text))      # read it instead
            self.speech_over.emit(ticket)
        threading.Thread(target=work, daemon=True, name="debate-voice").start()

    def _spoken(self, ticket: int) -> None:
        if ticket != self._ticket:
            return
        if self._steps:
            self._next.start(250)
        else:
            self.mic.emit(False)

    # ── script ──
    def _announce(self, text: str) -> None:
        self.banner = (text, time.monotonic())

    def _step(self) -> None:
        if not self._steps:
            return
        who, text, kind, other = self._steps.pop(0)
        previous, self.speaker = self.speaker, who
        self.text, self.shown_at = text, time.monotonic()
        now = self.shown_at
        if who is None:
            self._announce("VERDICT")
            self._finale()
        elif kind == "attack" and other in self.actors and other != who:
            if not self._attacks:
                self._announce("REBUTTALS")
            self._attacks += 1
            move = MOVES[who]
            actor = self.actors[who]
            self._charge = (who, other, move, now + WINDUP[move], now)
            actor.feel("angry", 2.2)
            if move == "slam":
                actor.vy = -1000
            elif move == "comet":
                actor.vy = -760
        elif kind == "concede":
            self.actors[who].feel("sulk", 3.0)     # no blow: a bow, and fair play
            self.shout = ("FAIR POINT", self.actors[who].x, self.height() - SIZE * 1.5, now)
        else:
            if previous is None:
                self._announce("OPENING STATEMENTS")
            self.actors[who].vy -= 420             # a little hop to take the floor
        if debate.speaking():
            self._say(who, text)                   # the next line starts when this one ends
        elif self._steps:
            self._next.start(int(2100 + 60 * len(text)))

    def _finale(self) -> None:
        self.winner = self._won_by
        self._charge, self._hits, self.beam = None, [], None
        self.flash = 0.5
        for key, actor in self.actors.items():
            if self.winner is None or key == self.winner:
                actor.vy -= 760
                actor.spin += 900
                actor.feel("happy", 30)
                self._confetti(actor.x, self.height() - SIZE * 1.6, 30)
                self.rings.append([actor.x, self.height() - SIZE * 0.6, time.monotonic(), "#ffd23f"])
            else:
                actor.hit(1.0 if actor.x >= self.actors[self.winner].x else -1.0, 320)
                actor.feel("sulk", 30)

    def _confetti(self, x: float, y: float, count: int, colour: str = "") -> None:
        now = time.monotonic()
        for _ in range(count):
            tone = colour or random.choice([c for _n, c, _m in debate.CAST.values()])
            self.bits.append([x, y, random.uniform(-380, 380), random.uniform(-520, -60), now, tone])

    def _impact(self, attacker: Actor, target: Actor, move: str, now: float) -> None:
        way = 1.0 if target.x >= attacker.x else -1.0
        colour = debate.CAST[attacker.key][1]
        y = self.height() - SIZE * 0.9
        blocked = self._attacks % 3 == 0             # now and then the guard holds
        power = 0.35 if blocked else 1.0
        if blocked:
            target.shield = 1.0
        if move == "slam":
            target.hit(way, 1000 * power)
            self.cracks.append((attacker.x, now, [random.uniform(0.5, 1.0) for _ in range(9)]))
            self.rings.append([attacker.x, self.height() - 52, now, colour])
            for other in self.actors.values():
                if other not in (attacker, target):
                    other.vy -= 380                  # the ground throws everyone up
            self.shake, self.flash = 22, 0.45
        elif move == "beam":
            self.beam = (attacker.key, target.key, now)
            target.hit(way, 820 * power)
            attacker.vx -= way * 260                 # recoil
            self.shake, self.flash = 13, 0.3
        elif move == "comet":
            target.hit(way, 880 * power)
            attacker.vx *= -0.6
            attacker.vy = -420
            attacker.spin += way * 700
            self.shake, self.flash = 15, 0.3
        else:                                        # a flurry: three quick ones, then the big one
            self._hits = [(now + i * 0.13, attacker.key, target.key, i == 3) for i in range(4)]
            return
        self.slow = 0.28
        self.shout = ("BLOCKED!" if blocked else SHOUTS[move], target.x, y - SIZE * 0.6, now)
        self._confetti(target.x, y, 22, "" if not blocked else "#bfe8ff")

    def _blow(self, attacker: Actor, target: Actor, last: bool, now: float) -> None:
        way = 1.0 if target.x >= attacker.x else -1.0
        y = self.height() - SIZE * 0.9
        attacker.vx += way * 220
        self._confetti(target.x - way * SIZE * 0.3, y + random.uniform(-25, 25), 8, debate.CAST[attacker.key][1])
        if last:
            target.hit(way, 780)
            attacker.vy = -380
            self.shake, self.flash, self.slow = 14, 0.3, 0.25
            self.shout = (SHOUTS["flurry"], target.x, y - SIZE * 0.6, now)
        else:
            target.angle += way * 14
            target.squash = 0.25
            self.shake = 6

    # ── motion ──
    def _tick(self) -> None:
        now = time.monotonic()
        dt = min(0.033, now - self._last)
        self._last = now
        self.advance(dt, now)
        self.update()

    def advance(self, dt: float, now: float) -> None:
        if self.slow > 0:                              # slow motion just after a big hit
            self.slow -= dt
            dt *= 0.35
        charge = self._charge
        busy_hits = {a for _t, a, _o, _l in self._hits}
        for key, a in self.actors.items():
            goal, pull = a.home, 26 if self.speaker == key else 14
            attacking = charge and charge[0] == key and charge[2] != "beam"
            if attacking or key in busy_hits:
                victim = self.actors[charge[1] if attacking else self._hits[0][2]]
                goal, pull = victim.x - (1 if victim.x >= a.x else -1) * SIZE * 0.6, 60
            a.vx += (goal - a.x) * pull * dt
            a.vx *= max(0.0, 1 - 4.2 * dt)
            a.vy += 1900 * dt                          # gravity
            was_inside = SIZE / 2 <= a.x <= self.width() - SIZE / 2
            a.x += a.vx * dt
            if was_inside and not SIZE / 2 <= a.x <= self.width() - SIZE / 2:
                a.x = max(SIZE / 2, min(self.width() - SIZE / 2, a.x))      # bounce off the screen edge
                a.vx *= -0.5
            a.y = min(0.0, a.y + a.vy * dt)
            if a.y == 0 and a.vy > 0:
                if a.vy > 250:
                    a.squash = max(a.squash, min(0.3, a.vy / 2600))
                a.vy = -a.vy * 0.28 if a.vy > 220 else 0.0
            a.spin += (-a.angle * 60 - a.spin * 5) * dt
            a.angle += a.spin * dt
            a.squash = max(0.0, a.squash - dt * 1.4)
            a.shield = max(0.0, a.shield - dt * 1.3)
            fast = abs(a.vx) + abs(a.vy) > 420
            a.trail = (a.trail + [(a.x, a.y)])[-7:] if fast else a.trail[1:]
            if a.mood and now > a.mood_until:
                a.mood = ""
        # anyone knocked into a neighbour passes it on (only while both are near the floor)
        row = sorted(self.actors.values(), key=lambda a: a.x)
        for left, right in zip(row, row[1:]):
            overlap = SIZE * 0.62 - (right.x - left.x)
            if overlap > 0 and left.x > 0 and right.x < self.width() and left.y > -30 and right.y > -30:
                push = overlap * 9
                left.vx -= push
                right.vx += push
        if charge and now >= charge[3]:
            self._charge = None
            self._impact(self.actors[charge[0]], self.actors[charge[1]], charge[2], now)
        while self._hits and now >= self._hits[0][0]:
            _at, attacker, target, last = self._hits.pop(0)
            self._blow(self.actors[attacker], self.actors[target], last, now)
        self.shake = max(0.0, self.shake - dt * 40)
        self.flash = max(0.0, self.flash - dt * 1.8)
        for b in self.bits:
            b[3] += 900 * dt
            b[0] += b[2] * dt
            b[1] += b[3] * dt
        self.bits = [b for b in self.bits if now - b[4] < 1.3]
        self.rings = [r for r in self.rings if now - r[2] < 0.7]
        self.cracks = [c for c in self.cracks if now - c[1] < 3.0]
        if self.beam and now - self.beam[2] > 0.55:
            self.beam = None

    # ── paint ──
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        now = time.monotonic()
        if self.shake:
            p.translate(random.uniform(-self.shake, self.shake), random.uniform(-self.shake, self.shake) * 0.5)
        floor = self.height() - 52
        for x, born, spokes in self.cracks:        # the floor gives way
            fade = max(0.0, 1 - (now - born) / 3.0)
            p.setPen(QPen(QColor(15, 10, 20, int(220 * fade)), 3))
            for i, reach in enumerate(spokes):
                angle = i / len(spokes) * math.tau
                mid = QPointF(x + math.cos(angle) * 55 * reach, floor + math.sin(angle) * 9 * reach + 4)
                p.drawLine(QPointF(x, floor), mid)
                p.drawLine(mid, QPointF(x + math.cos(angle + 0.25) * 120 * reach, floor + math.sin(angle + 0.25) * 18 * reach))
        for x, y, born, colour in self.rings:
            u = (now - born) / 0.7
            ring = QColor(colour)
            ring.setAlphaF(max(0.0, 1 - u))
            p.setPen(QPen(ring, 7 * (1 - u) + 1))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QPointF(x, y), 30 + 340 * u, 30 + 340 * u)
        charge = self._charge
        if charge and charge[2] == "comet":       # EV's thread, to swing in on
            a, b = self.actors[charge[0]], self.actors[charge[1]]
            p.setPen(QPen(QColor("#e45cff"), 3))
            p.drawLine(QPointF(a.x, floor - SIZE * 0.6 + a.y), QPointF((a.x + b.x) / 2, 40))
        for a in self.actors.values():            # speed trails
            tone = QColor(debate.CAST[a.key][1])
            p.setPen(Qt.PenStyle.NoPen)
            for i, (x, y) in enumerate(a.trail):
                tone.setAlpha(12 + i * 13)
                p.setBrush(tone)
                size = SIZE * (0.16 + i * 0.035)
                p.drawEllipse(QPointF(x, floor - SIZE / 2 + y), size, size)
        for a in sorted(self.actors.values(), key=lambda a: a.key == self.speaker):
            self._paint_actor(p, a, floor, now)
        self._paint_powers(p, floor, now)
        p.setPen(Qt.PenStyle.NoPen)
        for x, y, _vx, _vy, born, colour in self.bits:
            c = QColor(colour)
            c.setAlphaF(max(0.0, 1 - (now - born) / 1.3))
            p.setBrush(c)
            p.drawRoundedRect(QRectF(x - 4, y - 4, 8, 8), 2, 2)
        if self.shout and now - self.shout[3] < 0.7:
            self._paint_shout(p, now)
        self._paint_words(p, floor, now)
        self._paint_banner(p, floor, now)

    def _paint_powers(self, p: QPainter, floor: float, now: float) -> None:
        """Charging orbs, the beam, and shields."""
        charge = self._charge
        if charge:
            a, move = self.actors[charge[0]], charge[2]
            u = min(1.0, (now - charge[4]) / max(0.01, charge[3] - charge[4]))
            tone = QColor(debate.CAST[a.key][1])
            centre = QPointF(a.x, floor - SIZE / 2 + a.y)
            p.setPen(QPen(tone, 3))
            p.setBrush(Qt.BrushStyle.NoBrush)
            for i in range(3):                     # power drawing inwards
                r = SIZE * (1.2 - ((u * 2 + i / 3) % 1) * 0.7)
                p.drawArc(QRectF(centre.x() - r, centre.y() - r, r * 2, r * 2),
                          int((now * 260 + i * 120) % 360) * 16, 70 * 16)
            if move == "beam":
                way = 1 if self.actors[charge[1]].x >= a.x else -1
                orb = QPointF(a.x + way * SIZE * 0.62, centre.y())
                glow = QRadialGradient(orb, 10 + 30 * u)
                glow.setColorAt(0.0, QColor("#ffffff"))
                glow.setColorAt(0.45, tone)
                tone.setAlpha(0)
                glow.setColorAt(1.0, tone)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(glow)
                p.drawEllipse(orb, 10 + 30 * u, 10 + 30 * u)
        if self.beam:
            a, b = self.actors[self.beam[0]], self.actors[self.beam[1]]
            fade = max(0.0, 1 - (now - self.beam[2]) / 0.55)
            start = QPointF(a.x + (SIZE * 0.55 if b.x >= a.x else -SIZE * 0.55), floor - SIZE / 2 + a.y)
            end = QPointF(b.x, floor - SIZE / 2 + b.y)
            for width, colour, alpha in ((34, debate.CAST[a.key][1], 90), (18, debate.CAST[a.key][1], 200), (6, "#ffffff", 255)):
                c = QColor(colour)
                c.setAlpha(int(alpha * fade))
                p.setPen(QPen(c, width * (0.6 + 0.4 * fade), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                p.drawLine(start, end)
            p.setPen(QPen(QColor(255, 255, 255, int(230 * fade)), 2))
            for _ in range(9):                     # sparks where it lands
                angle, reach = random.uniform(0, math.tau), random.uniform(25, 70)
                p.drawLine(end, QPointF(end.x() + math.cos(angle) * reach, end.y() + math.sin(angle) * reach))
        for a in self.actors.values():
            if a.shield <= 0:
                continue
            tone = QColor(debate.CAST[a.key][1]).lighter(150)
            r, cx, cy = SIZE * 0.72, a.x, floor - SIZE / 2 + a.y
            shape = QPainterPath()
            for i in range(7):
                point = QPointF(cx + math.cos(i / 6 * math.tau) * r, cy + math.sin(i / 6 * math.tau) * r)
                shape.lineTo(point) if i else shape.moveTo(point)
            tone.setAlpha(int(70 * a.shield))
            p.setBrush(tone)
            tone.setAlpha(int(255 * a.shield))
            p.setPen(QPen(tone, 4))
            p.drawPath(shape)

    def _paint_banner(self, p: QPainter, floor: float, now: float) -> None:
        if self.flash > 0:                         # a soft flash round the impact, not the whole screen
            glow = QRadialGradient(QPointF(self.width() / 2, floor - 60), self.width() * 0.35)
            glow.setColorAt(0.0, QColor(255, 255, 255, int(150 * self.flash)))
            glow.setColorAt(1.0, QColor(255, 255, 255, 0))
            p.fillRect(self.rect(), glow)
        text, born = self.banner
        age = now - born
        if not text or age > 1.4:
            return
        f = QFont(p.font())
        f.setPixelSize(38)
        f.setWeight(QFont.Weight.Black)
        f.setItalic(True)
        wide = QFontMetrics(f).horizontalAdvance(text)
        slide = max(0.0, 1 - age / 0.25) * -self.width() / 2
        alpha = int(255 * min(1.0, (1.4 - age) / 0.3))
        path = QPainterPath()
        path.addText((self.width() - wide) / 2 + slide, 92, f, text)
        p.setPen(QPen(QColor(10, 12, 24, alpha), 8))
        p.drawPath(path)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 210, 63, alpha))
        p.drawPath(path)

    def _paint_actor(self, p: QPainter, a: Actor, floor: float, now: float) -> None:
        colour = QColor(debate.CAST[a.key][1])
        talking = self.speaker == a.key
        side = SIZE * (1.16 if talking else 1.0) * (0.86 if a.mood == "sulk" else 1.0)
        bob = math.sin(now * 2.6 + a.home) * 4 - (abs(math.sin(now * 9)) * 7 if talking else 0)
        cx, cy = a.x, floor - side / 2 + a.y + bob + (10 if a.mood == "sulk" else 0)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 80))
        p.drawEllipse(QPointF(a.x, floor + 2), side * max(0.14, 0.34 + a.y / 900), 7)
        glow = QRadialGradient(QPointF(cx, cy), side * 0.75)
        tint = QColor(colour)
        tint.setAlpha(150 if talking else 70)
        glow.setColorAt(0.2, tint)
        tint.setAlpha(0)
        glow.setColorAt(1.0, tint)
        p.setBrush(glow)
        p.drawEllipse(QPointF(cx, cy), side * 0.75, side * 0.75)

        p.save()
        p.translate(cx, cy)
        p.rotate(a.angle + (math.sin(now * 8) * 4 if talking else 0))
        p.scale(1 + a.squash * 0.7, 1 - a.squash)
        # little hands: thrown forward when angry, up when happy
        way = 1 if a.vx >= 0 else -1
        for hand in (-1, 1):
            if a.mood == "angry":
                hx, hy = way * side * 0.52 + hand * 6, hand * side * 0.14
            elif a.mood == "happy":
                hx, hy = hand * side * 0.52, -side * 0.34 + math.sin(now * 12 + hand) * 6
            else:
                hx, hy = hand * side * 0.5, side * 0.14 + math.sin(now * 3 + hand) * 3
            p.setPen(QPen(QColor("#0b1020"), 3))
            p.setBrush(colour)
            p.drawEllipse(QPointF(hx, hy), side * 0.085, side * 0.085)
        if a.face is not None:
            p.drawPixmap(QRectF(-side / 2, -side / 2, side, side), a.face, QRectF(a.face.rect()))
        else:
            self._paint_blob(p, side, colour, a.mood)
        p.restore()

        if a.mood == "dizzy":                      # stars round its head
            p.setPen(QColor("#ffe066"))
            f = QFont(p.font())
            f.setPixelSize(20)
            p.setFont(f)
            for i in range(3):
                t = now * 7 + i * 2.1
                p.drawText(QPointF(cx + math.cos(t) * side * 0.38 - 8, cy - side * 0.48 + math.sin(t) * 9), "★")
        if a.key == self.winner:
            crown = QPainterPath()
            top = cy - side * 0.56
            crown.moveTo(cx - 24, top)
            for dx, dy in ((-24, -24), (-11, -11), (0, -30), (11, -11), (24, -24), (24, 0)):
                crown.lineTo(cx + dx, top + dy)
            crown.closeSubpath()
            p.setPen(QPen(QColor("#7a5200"), 2))
            p.setBrush(QColor("#ffd23f"))
            p.drawPath(crown)

    def _paint_blob(self, p: QPainter, side: float, colour: QColor, mood: str) -> None:
        """A Roamie with no picture: a round little creature with eyes."""
        r = side * 0.42
        body = QRadialGradient(QPointF(-r * 0.3, -r * 0.4), r * 1.6)
        body.setColorAt(0.0, colour.lighter(170))
        body.setColorAt(0.45, colour)
        body.setColorAt(1.0, colour.darker(320))
        p.setPen(QPen(QColor("#0b1020"), 3))
        p.setBrush(body)
        p.drawEllipse(QPointF(0, 0), r, r)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#ffffff"))
        for s in (-1, 1):
            p.drawEllipse(QPointF(s * r * 0.34, -r * 0.08), r * 0.19, r * 0.22)
        p.setBrush(QColor("#0b1020"))
        for s in (-1, 1):
            p.drawEllipse(QPointF(s * r * 0.34, -r * 0.05), r * 0.09, r * 0.11)
        if mood == "angry":
            p.setPen(QPen(QColor("#0b1020"), 5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            for s in (-1, 1):
                p.drawLine(QPointF(s * r * 0.6, -r * 0.48), QPointF(s * r * 0.14, -r * 0.28))

    def _paint_shout(self, p: QPainter, now: float) -> None:
        word, x, y, born = self.shout
        u = (now - born) / 0.7
        f = QFont(p.font())
        f.setPixelSize(int(30 + 26 * min(1.0, u * 4)))
        f.setWeight(QFont.Weight.Black)
        path = QPainterPath()
        wide = QFontMetrics(f).horizontalAdvance(word)
        path.addText(max(8.0, min(self.width() - wide - 8.0, x - wide / 2)), y - 30 * u, f, word)
        c = QColor("#ffffff")
        c.setAlphaF(max(0.0, 1 - u))
        p.setPen(QPen(QColor(10, 12, 24, c.alpha()), 6))
        p.drawPath(path)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(c)
        p.drawPath(path)

    def _box(self, p: QPainter, text: str, font_px: int, width: int, centre: float, bottom: float,
             edge: str, tail: float | None = None) -> QRectF:
        f = QFont(p.font())
        f.setPixelSize(font_px)
        p.setFont(f)
        need = QFontMetrics(f).boundingRect(0, 0, width, 400, int(Qt.TextFlag.TextWordWrap), text)
        w, h = need.width() + 30, need.height() + 20
        left = max(8.0, min(self.width() - w - 8.0, centre - w / 2))
        box = QRectF(left, max(4.0, bottom - h), w, h)
        shape = QPainterPath()
        shape.addRoundedRect(box, 16, 16)
        if tail is not None:
            point = QPainterPath()
            x = max(box.left() + 22, min(box.right() - 22, tail))
            point.moveTo(x - 11, box.bottom() - 1)
            point.lineTo(x, box.bottom() + 14)
            point.lineTo(x + 11, box.bottom() - 1)
            shape = shape.united(point)
        p.setPen(QPen(QColor(edge), 2.5))
        p.setBrush(QColor(12, 16, 30, 238))
        p.drawPath(shape)
        p.setPen(QColor("#eef3ff"))
        p.drawText(box.adjusted(15, 10, -15, -10), int(Qt.TextFlag.TextWordWrap), text)
        return box

    def _paint_words(self, p: QPainter, floor: float, now: float) -> None:
        if self.question:
            self._box(p, self.question, 13, 420, self.width() / 2, 40, "#33415f")
        if not self.text:
            return
        typed = self.text[: int((now - self.shown_at) * 60) + 1]
        if self.speaker is None:
            self._box(p, "Verdict: " + typed, 16, 520, self.width() / 2, floor - SIZE * 1.75, "#ffd23f")
            return
        a = self.actors[self.speaker]
        name, colour, _m = debate.CAST[self.speaker]
        self._box(p, f"{name}: {typed}", 16, 340, a.x, floor - SIZE * 1.45, colour, tail=a.x)

    def close_view(self) -> None:
        self._steps = []
        self._silence()
        self._next.stop()
        self._frame.stop()
        self.bar.hide()
        self.hide()
