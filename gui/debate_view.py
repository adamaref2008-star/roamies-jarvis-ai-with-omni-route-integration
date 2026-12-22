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
DEFAULT_LOOKS = {"jarvis": "jarvis", "ultron": "ultren", "friday": "friday", "nova": "zigzag"}
SIZE = 120                                     # how big a Roamie stands
MOVES = {"ultron": "shove", "friday": "bonk", "jarvis": "pulse", "nova": "swing"}
SHOUTS = {"shove": "SHOVE!", "bonk": "BONK!", "pulse": "VWOOM", "swing": "YOINK!"}


def face_of(who: str):
    from memory.config_manager import get_plugin_config
    look = get_plugin_config("roamies").get(f"style_{who}") or DEFAULT_LOOKS[who]
    return custom_picture.path_for(who) if look == "custom" else PICTURES / f"{look}.png"


class Actor:
    def __init__(self, key: str, home: float, start: float):
        self.key, self.home = key, home
        self.x, self.y, self.vx, self.vy = start, 0.0, 0.0, 0.0      # y: height above the floor, negative is up
        self.angle = self.spin = self.squash = 0.0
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
        self._charge: tuple | None = None         # (attacker, target, move, until)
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
        turns = result["turns"] or [{"who": k, "say": v} for k, v in result["answers"].items()]
        self._steps = [(t["who"], t["say"]) for t in turns]
        if result["verdict"]:
            self._steps.append((None, result["verdict"]))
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
    def _step(self) -> None:
        if not self._steps:
            return
        who, text = self._steps.pop(0)
        previous, self.speaker = self.speaker, who
        self.text, self.shown_at = text, time.monotonic()
        if who is None:
            self._finale()
        elif previous and previous != who:        # answering someone: go and get them
            move = MOVES[who]
            self._charge = (who, previous, move, time.monotonic() + (0.05 if move == "pulse" else 0.42))
            self.actors[who].feel("angry", 1.6)
        else:
            self.actors[who].vy -= 420            # a little hop to take the floor
        if debate.speaking():
            self._say(who, text)                  # the next line starts when this one ends
        elif self._steps:
            self._next.start(int(1900 + 60 * len(text)))

    def _finale(self) -> None:
        self.winner = self._won_by
        for key, actor in self.actors.items():
            if self.winner is None or key == self.winner:
                actor.vy -= 620
                actor.feel("happy", 30)
                self._confetti(actor.x, self.height() - SIZE * 1.6, 14)
            else:
                actor.feel("sulk", 30)

    def _confetti(self, x: float, y: float, count: int) -> None:
        now = time.monotonic()
        for _ in range(count):
            colour = random.choice([c for _n, c, _m in debate.CAST.values()])
            self.bits.append([x, y, random.uniform(-260, 260), random.uniform(-420, -60), now, colour])

    def _impact(self, attacker: Actor, target: Actor, move: str) -> None:
        way = 1.0 if target.x >= attacker.x else -1.0
        colour = debate.CAST[attacker.key][1]
        y = self.height() - SIZE * 0.9
        if move == "shove":
            target.hit(way, 900)
            attacker.vx *= -0.25
            self.shake = 14
        elif move == "bonk":
            target.hit(way * 0.4, 420)
            target.squash = 0.55
            attacker.vy = -520
            self.shake = 8
        elif move == "swing":
            target.hit(-way, 640)                 # yanked towards her
            self.shake = 7
        else:                                     # a ring that pushes everyone off
            self.rings.append([attacker.x, y, time.monotonic(), colour])
            for other in self.actors.values():
                if other is not attacker:
                    other.hit(1.0 if other.x >= attacker.x else -1.0, 520 if other is target else 300)
            self.shake = 6
        self.shout = (SHOUTS[move], target.x, y - SIZE * 0.6, time.monotonic())
        self._confetti(target.x, y, 8)

    # ── motion ──
    def _tick(self) -> None:
        now = time.monotonic()
        dt = min(0.033, now - self._last)
        self._last = now
        self.advance(dt, now)
        self.update()

    def advance(self, dt: float, now: float) -> None:
        charge = self._charge
        for key, a in self.actors.items():
            goal = a.home
            if charge and charge[0] == key and charge[2] != "pulse":
                victim = self.actors[charge[1]]
                goal = victim.x - (1 if victim.x >= a.x else -1) * SIZE * 0.55
                a.vx += (goal - a.x) * 90 * dt     # a dash
                if charge[2] == "bonk" and a.y == 0:
                    a.vy = -640
            elif self.speaker == key:
                a.vx += (goal - a.x) * 26 * dt
            else:
                a.vx += (goal - a.x) * 14 * dt
            a.vx *= max(0.0, 1 - 4.2 * dt)
            a.vy += 1900 * dt                      # gravity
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
            if a.mood and now > a.mood_until:
                a.mood = ""
        # anyone knocked into a neighbour passes it on
        row = sorted(self.actors.values(), key=lambda a: a.x)
        for left, right in zip(row, row[1:]):
            overlap = SIZE * 0.62 - (right.x - left.x)
            if overlap > 0 and left.x > 0 and right.x < self.width():
                push = overlap * 9
                left.vx -= push
                right.vx += push
        if charge and now >= charge[3]:
            self._charge = None
            self._impact(self.actors[charge[0]], self.actors[charge[1]], charge[2])
        self.shake = max(0.0, self.shake - dt * 40)
        for b in self.bits:
            b[3] += 900 * dt
            b[0] += b[2] * dt
            b[1] += b[3] * dt
        self.bits = [b for b in self.bits if now - b[4] < 1.3]
        self.rings = [r for r in self.rings if now - r[2] < 0.7]

    # ── paint ──
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        now = time.monotonic()
        if self.shake:
            p.translate(random.uniform(-self.shake, self.shake), random.uniform(-self.shake, self.shake) * 0.5)
        floor = self.height() - 52
        for x, y, born, colour in self.rings:
            u = (now - born) / 0.7
            ring = QColor(colour)
            ring.setAlphaF(max(0.0, 1 - u))
            p.setPen(QPen(ring, 7 * (1 - u) + 1))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QPointF(x, y), 30 + 340 * u, 30 + 340 * u)
        charge = self._charge
        if charge and charge[2] == "swing":       # EV's thread
            a, b = self.actors[charge[0]], self.actors[charge[1]]
            p.setPen(QPen(QColor("#e45cff"), 3))
            p.drawLine(QPointF(a.x, floor - SIZE * 0.6 + a.y), QPointF(b.x, floor - SIZE * 0.6 + b.y))
        for a in sorted(self.actors.values(), key=lambda a: a.key == self.speaker):
            self._paint_actor(p, a, floor, now)
        p.setPen(Qt.PenStyle.NoPen)
        for x, y, _vx, _vy, born, colour in self.bits:
            c = QColor(colour)
            c.setAlphaF(max(0.0, 1 - (now - born) / 1.3))
            p.setBrush(c)
            p.drawRoundedRect(QRectF(x - 4, y - 4, 8, 8), 2, 2)
        if self.shout and now - self.shout[3] < 0.7:
            self._paint_shout(p, now)
        self._paint_words(p, floor, now)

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
