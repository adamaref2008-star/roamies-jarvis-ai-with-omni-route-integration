"""The Roamies jamming: a little see-through dance floor in the corner while music plays."""
from __future__ import annotations

import math
import random
import time

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QGuiApplication, QPainter, QPainterPath, QPen, QPixmap, QRadialGradient
from PyQt6.QtWidgets import QWidget

from core import beat, debate, mediakind, videowatch
from gui.debate_view import face_of

SIZE = 84
MOVES = ("bop", "sway", "hop", "wave", "spin")
PASTEL = ("#ff8fc7", "#8fe3ff", "#ffe27a", "#b9a2ff", "#8dffc0")


def settings() -> dict:
    from memory.config_manager import get_plugin_config
    saved = get_plugin_config("dance")
    return {"on": saved.get("on", True) is not False, "everyone": saved.get("everyone", True) is not False}


def playing_music() -> bool:
    from memory.config_manager import get_plugin_config
    return (videowatch.status() == "playing"
            and mediakind.classify(videowatch.playing_info(), get_plugin_config("dance").get("learned")) == "music")


def teach(kind: str) -> str:
    """Remember that what is playing now is 'music' or 'video'."""
    from memory.config_manager import get_plugin_config
    key = mediakind.key_of(videowatch.playing_info())
    if not key:
        return "I can't see what's playing right now."
    learned = dict(get_plugin_config("dance").get("learned") or {})
    learned[key] = kind
    save(learned=dict(list(learned.items())[-200:]))
    return f"Got it: {key} counts as {kind} from now on."


def save(**values) -> None:
    from memory.config_manager import save_plugin_config
    save_plugin_config("dance", values)


class DanceFloor(QWidget):
    def __init__(self):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.meter, self.beat = beat.Meter(), beat.Beat()
        self.cast: list[str] = []
        self.faces: dict[str, QPixmap] = {}
        self.count, self.bits, self._born = 0, [], 0.0
        self._last = time.monotonic()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)

    # ── on and off ──
    def start(self, cast: list[str]) -> None:
        if self.isVisible() and cast == self.cast:
            return
        self.cast = list(cast)
        self.faces = {}
        for key in cast:
            picture = QPixmap(str(face_of(key)))
            if not picture.isNull():
                self.faces[key] = picture
        width = max(260, 118 * len(cast) + 40)
        area = QGuiApplication.primaryScreen().availableGeometry()
        self.setGeometry(area.right() - width - 16, area.bottom() - 236, width, 236)
        self.count, self.bits = 0, []
        self._born = self._last = time.monotonic()
        self.show()
        self._timer.start(33)

    def stop(self) -> None:
        self._timer.stop()
        self.hide()

    # ── motion ──
    def _tick(self) -> None:
        now = time.monotonic()
        self.advance(min(0.05, now - self._last), now, self.meter.read(now))
        self._last = now
        self.update()

    def advance(self, dt: float, now: float, level: float | None) -> None:
        if self.beat.feed(level, now):
            self.count += 1
            for _ in range(1 + int(self.beat.level * 4)):
                self.bits.append([random.uniform(30, self.width() - 30), random.uniform(90, 150),
                                  random.uniform(-25, 25), random.uniform(-85, -40), now,
                                  random.choice(("note", "note", "heart", "star")), random.choice(PASTEL)])
        for b in self.bits:
            b[0] += b[2] * dt
            b[1] += b[3] * dt
        self.bits = [b for b in self.bits if now - b[4] < 1.7][-60:]

    @property
    def move(self) -> str:
        return MOVES[(self.count // 8) % len(MOVES)]          # a new step every eight beats

    # ── paint ──
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        now = time.monotonic()
        since = now - self.beat.last
        pulse = max(0.0, 1 - since / 0.3)                     # 1 on the beat, fading
        rise = min(1.0, (now - self._born) / 0.6)
        floor = self.height() - 34
        p.translate(0, (1 - rise) ** 2 * 200)                 # they pop up from below
        self._paint_floor(p, floor, pulse)
        step = self.width() / max(1, len(self.cast))
        for i, key in enumerate(self.cast):
            self._paint_dancer(p, key, i, step * (i + 0.5), floor, since, pulse, now)
        for x, y, _vx, _vy, born, kind, colour in self.bits:
            c = QColor(colour)
            c.setAlphaF(max(0.0, 1 - (now - born) / 1.7))
            self._paint_bit(p, kind, x, y, c)

    def _paint_floor(self, p: QPainter, floor: float, pulse: float) -> None:
        tiles = max(6, self.width() // 46)
        wide = (self.width() - 20) / tiles
        p.setPen(Qt.PenStyle.NoPen)
        for i in range(tiles):
            c = QColor(PASTEL[(i + self.count) % len(PASTEL)])
            c.setAlpha(int(90 + 140 * pulse) if (i + self.count) % 2 == 0 else 80)
            p.setBrush(c)
            p.drawRoundedRect(QRectF(10 + i * wide + 2, floor + 6, wide - 4, 13), 6, 6)

    def _paint_dancer(self, p, key, i, x, floor, since, pulse, now):
        colour = QColor(debate.CAST[key][1])
        side, move = SIZE, self.move
        swing = -1 if (self.count + i) % 2 else 1
        hop = math.sin(min(1.0, since / 0.4) * math.pi)       # up and down once per beat
        lift, shift, tilt, turn = hop * 10, 0.0, swing * 6 * hop, 1.0
        if move == "sway":
            shift, tilt = swing * 13 * hop, swing * 15 * hop
        elif move == "hop":
            lift = hop * (26 + 20 * self.beat.level)
        elif move == "wave":
            lift = 34 * hop if self.count % max(1, len(self.cast)) == i else 4 * hop
        elif move == "spin" and self.count % 4 == 0:
            turn = math.cos(min(1.0, since / 0.45) * math.pi * 2)
        squash = 0.16 * pulse
        cx, cy = x + shift, floor - side / 2 - lift

        light = QRadialGradient(QPointF(cx, cy), side * 0.85)
        tint = QColor(colour)
        tint.setAlpha(int(60 + 110 * pulse))
        light.setColorAt(0.15, tint)
        tint.setAlpha(0)
        light.setColorAt(1.0, tint)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(light)
        p.drawEllipse(QPointF(cx, cy), side * 0.85, side * 0.85)
        p.setBrush(QColor(0, 0, 0, 70))
        p.drawEllipse(QPointF(cx, floor + 2), side * max(0.18, 0.36 - lift / 220), 6)

        p.save()
        p.translate(cx, cy + side / 2)                        # squash from the feet
        p.scale(1 + squash, 1 - squash)
        p.translate(0, -side / 2)
        p.rotate(tilt)
        p.scale(turn if abs(turn) > 0.08 else 0.08, 1)
        p.setPen(QPen(QColor("#1b1330"), 2.5))
        p.setBrush(colour.lighter(125))
        for hand in (-1, 1):                                  # hands take turns in the air
            up = hand == swing or move == "hop"
            p.drawEllipse(QPointF(hand * side * 0.56, -side * 0.26 * hop if up else side * 0.18), 8, 8)
        for foot in (-1, 1):
            p.drawEllipse(QPointF(foot * side * 0.2, side * 0.46 - (7 * hop if foot == swing else 0)), 10, 6)
        if key in self.faces:
            picture = self.faces[key]
            p.drawPixmap(QRectF(-side / 2, -side / 2, side, side), picture, QRectF(picture.rect()))
        else:
            self._paint_cutie(p, side, colour)
        self._paint_headphones(p, side, colour, pulse)
        p.restore()

    def _paint_cutie(self, p, side, colour):
        """For a Roamie with no picture: round, rosy cheeks, happy closed eyes."""
        r = side * 0.4
        body = QRadialGradient(QPointF(-r * 0.3, -r * 0.4), r * 1.6)
        body.setColorAt(0.0, colour.lighter(175))
        body.setColorAt(0.5, colour)
        body.setColorAt(1.0, colour.darker(230))
        p.setPen(QPen(QColor("#1b1330"), 2.5))
        p.setBrush(body)
        p.drawEllipse(QPointF(0, 0), r, r)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 130, 170, 170))
        for s in (-1, 1):
            p.drawEllipse(QPointF(s * r * 0.55, r * 0.2), r * 0.17, r * 0.11)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor("#1b1330"), 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        for s in (-1, 1):
            p.drawArc(QRectF(s * r * 0.36 - 7, -r * 0.2, 14, 14), 20 * 16, 140 * 16)
        p.drawArc(QRectF(-8, r * 0.04, 16, 14), 200 * 16, 140 * 16)

    def _paint_headphones(self, p, side, colour, pulse):
        r = side * 0.46
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor("#2a2145"), 6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawArc(QRectF(-r, -r * 1.1, r * 2, r * 2), 18 * 16, 144 * 16)
        p.setPen(QPen(QColor("#2a2145"), 2.5))
        p.setBrush(colour.lighter(int(110 + 50 * pulse)))
        for s in (-1, 1):
            p.drawRoundedRect(QRectF(s * r * 0.98 - 8, -r * 0.38, 16, 26), 8, 8)

    def _paint_bit(self, p, kind, x, y, colour):
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(colour)
        if kind == "heart":
            shape = QPainterPath(QPointF(x, y + 7))
            shape.cubicTo(x - 14, y - 2, x - 7, y - 12, x, y - 4)
            shape.cubicTo(x + 7, y - 12, x + 14, y - 2, x, y + 7)
            p.drawPath(shape)
        elif kind == "star":
            shape = QPainterPath(QPointF(x, y - 8))
            for dx, dy in ((8, 0), (0, 8), (-8, 0), (0, -8)):
                shape.quadTo(x, y, x + dx, y + dy)
            p.drawPath(shape)
        else:
            p.drawEllipse(QPointF(x, y), 5.5, 4.2)
            p.setPen(QPen(colour, 2.4))
            p.drawLine(QPointF(x + 5, y), QPointF(x + 5, y - 16))
            p.drawLine(QPointF(x + 5, y - 16), QPointF(x + 11, y - 11))


class Dj:
    """Decides when the floor is out. Call tick() about twice a second."""

    def __init__(self):
        self.floor: DanceFloor | None = None
        self.quiet_since = None

    def tick(self, busy: bool, now: float | None = None) -> None:
        now = time.monotonic() if now is None else now
        prefs = settings()
        playing = prefs["on"] and playing_music()
        self.quiet_since = None if playing else (self.quiet_since or now)
        out = self.floor is not None and self.floor.isVisible()
        if busy or not prefs["on"] or (out and self.quiet_since and now - self.quiet_since > 3):
            if out:
                self.floor.stop()                             # fullscreen, arguing, off, or music over
        elif playing:
            if self.floor is None:
                self.floor = DanceFloor()
            from plugins.persona import who
            self.floor.start(list(debate.CAST) if prefs["everyone"] else [who()])
