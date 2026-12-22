"""holo/base.py — what every Holo Lab experience shares."""
from __future__ import annotations

import math
import time

from PyQt6.QtCore import QLineF, QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QPainter, QPen

CATEGORIES = ("Create", "Music", "Science", "Space", "Energy", "Control", "Games", "Playground")
PALETTE = ("#22d3ff", "#ffd166", "#ff5d8f", "#7dffa0", "#c59bff", "#ffffff")


def has(items, item) -> bool:
    """Is this very object in the list? (`in` compares contents, which fails on arrays.)"""
    return any(o is item for o in items)


def near(x, y, bx, by, r, aspect) -> bool:
    return math.hypot((x - bx) * aspect, y - by) <= r


def glow(p: QPainter, lines, colour, width: float = 1.6) -> None:
    for extra, alpha in ((6.0, 35), (3.0, 75), (0.0, 255)):
        c = QColor(colour)
        c.setAlpha(alpha)
        pen = QPen(c, width + extra)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.drawLines(lines)


def text(p: QPainter, x, y, s, colour, size=10, width=220, bold=True) -> None:
    p.setPen(QColor(colour))
    p.setFont(QFont("Segoe UI", size, QFont.Weight.DemiBold if bold else QFont.Weight.Normal))
    p.drawText(QRectF(x - width / 2, y - size, width, size * 2), Qt.AlignmentFlag.AlignCenter, s)


class Button:
    """A round-cornered tile you pinch. Position and size are fractions of the view."""

    def __init__(self, label, x, y, action, w=0.09, h=0.065, colour=None, on=None):
        self.label, self.x, self.y, self.action, self.w, self.h = label, x, y, action, w, h
        self.colour, self.on = colour, on

    def hit(self, x, y) -> bool:
        return abs(x - self.x) <= self.w / 2 and abs(y - self.y) <= self.h / 2

    def paint(self, p, W, H, main) -> None:
        r = QRectF((self.x - self.w / 2) * W, (self.y - self.h / 2) * H, self.w * W, self.h * H)
        col = QColor(self.colour or main)
        fill = QColor(col)
        fill.setAlpha(110 if self.on and self.on() else 28)
        p.setPen(QPen(col, 1.4))
        p.setBrush(fill)
        p.drawRoundedRect(r, 9, 9)
        p.setBrush(Qt.BrushStyle.NoBrush)
        text(p, r.center().x(), r.center().y(), self.label, "#ffffff" if self.on and self.on() else col, 9, r.width())


class Experience:
    """Subclass, set name/category, override what you need."""
    name = "Experience"
    category = "Playground"
    order = 50
    help = ""
    own_gestures = False                # True: fists and swipes are the experience's own

    @property
    def world(self):
        """The shared physics world, the same one in every experience."""
        w = getattr(self.lab, "world", None)
        if w is None:
            from holo.physics import World
            w = World()
            if self.lab is not None:
                self.lab.world = w
            else:
                self.lab = type("Own", (), {"world": w, "synth": None, "message": ""})()
        return w

    def __init__(self, lab=None):
        self.lab = lab                      # .synth (may be None), .message
        self.buttons: list[Button] = []
        self._down: set = set()

    def boom(self, x, y, colour="#ffb020", size=1.0, sound=True) -> None:
        """An explosion at (x, y), fractions of the view."""
        fx = getattr(self.lab, "fx", None)
        if fx:
            fx.boom(x, y, colour, size, getattr(self, "aspect", 16 / 9))
        if sound:
            self.play(36, min(1.0, .5 + size * .3), "drum")

    def sparks(self, x, y, n, colour, **how) -> None:
        fx = getattr(self.lab, "fx", None)
        if fx:
            fx.sparks(x, y, n, colour, aspect=getattr(self, "aspect", 16 / 9), **how)

    def bolt(self, a, b, colour="#9fd8ff", width=2.0) -> None:
        """Forked lightning between two points given as fractions of the view."""
        fx = getattr(self.lab, "fx", None)
        if fx:
            fx.bolt(a, b, colour, width=width)

    def say(self, message: str) -> None:
        if self.lab is not None:
            self.lab.message = message

    def play(self, midi, loud=0.8, kind="harp") -> None:
        synth = getattr(self.lab, "synth", None)
        if synth:
            synth.play(midi, loud, kind)

    # the host calls this; it handles button presses, then gives the rest to hands()
    def update(self, hands, aspect: float, now: float) -> None:
        rest = []
        for h in hands:
            if not h.pinch:
                self._down.discard(h.key)
                rest.append(h)
                continue
            if h.key not in self._down:
                b = next((b for b in self.buttons if b.hit(h.x, h.y)), None)
                if b is not None:
                    self._down.add(h.key)
                    self._down.add(("button", h.key))
                    b.action()
                    continue
                self._down.add(h.key)
                self._down.discard(("button", h.key))
            if ("button", h.key) not in self._down:
                rest.append(h)
        self.hands(rest, aspect, now)

    def hands(self, hands, aspect, now) -> None:
        pass

    def gesture(self, action: str) -> None:
        """'activate', 'next_tool', 'previous_tool', 'undo' … from the owner's gesture map."""

    def paint(self, p: QPainter, W: int, H: int, main: QColor) -> None:
        for b in self.buttons:
            b.paint(p, W, H, main)

    def close(self) -> None:
        pass


class Looper:
    """Sits in front of the synth: records what you play on any instrument, then loops it."""

    def __init__(self, synth):
        self.synth = synth
        self.events: list = []          # (seconds into the loop, midi, loudness, sound)
        self.state = "idle"             # idle · recording · playing
        self.start = self.length = 0.0
        self.pos = -1.0

    def play(self, midi, loud=0.8, kind="harp", now=None):
        if self.state == "recording" and len(self.events) < 2000:
            now = time.monotonic() if now is None else now
            self.start = self.start or now
            self.events.append((now - self.start, midi, loud, kind))
        self.synth.play(midi, loud, kind)

    def toggle(self, now=None) -> str:
        """Record → loop what was recorded → (again) record a new layer on top."""
        now = time.monotonic() if now is None else now
        if self.state == "recording":
            if not self.events:
                self.state = "idle"
                return "nothing recorded"
            if not self.length:
                self.length = max(1.0, now - self.start)
            self.events = [(t % self.length, m, v, k) for t, m, v, k in self.events]
            self.state, self.start, self.pos = "playing", now, -1.0
            return "looping — press Loop again to add a layer"
        if self.state == "playing":
            self.state = "recording"            # keeps the same clock and length
            return "recording a new layer"
        self.state, self.start = "recording", 0.0
        return "recording — play something, then press Loop"

    def clear(self):
        self.events, self.state, self.length, self.pos = [], "idle", 0.0, -1.0

    def tick(self, now=None):
        if not self.length or self.state == "idle":
            return
        now = time.monotonic() if now is None else now
        pos = (now - self.start) % self.length
        for t, midi, loud, kind in self.events:
            due = self.pos < t <= pos if pos >= self.pos else t > self.pos or t <= pos
            if due:
                self.synth.play(midi, loud, kind)
        self.pos = pos

    def note(self, *a, **k):
        return self.synth.note(*a, **k)

    def tone(self, hz: float, vol: float) -> None:
        self.synth.tone_hz, self.synth.tone_vol = hz, vol

    def close(self):
        self.synth.close()
