"""holo/base.py — what every Holo Lab experience shares."""
from __future__ import annotations

import math

from PyQt6.QtCore import QLineF, QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QPainter, QPen

CATEGORIES = ("Create", "Music", "Science", "Energy", "Control", "Playground")
PALETTE = ("#22d3ff", "#ffd166", "#ff5d8f", "#7dffa0", "#c59bff", "#ffffff")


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

    def __init__(self, lab=None):
        self.lab = lab                      # .synth (may be None), .message
        self.buttons: list[Button] = []
        self._down: set = set()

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
