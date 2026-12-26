"""The orbs of Friday (amber) and EV (violet). The saved style key for EV stays "nova"."""
from __future__ import annotations

import math
import time

from PyQt6.QtCore import QPointF, Qt
from PyQt6.QtGui import QColor, QPainter, QPen, QRadialGradient

TAU = math.pi * 2
LOOKS = {"friday": ("#ff9d2e", "#ffd9a0", "#1c0d02"), "nova": ("#e45cff", "#ffc9f6", "#14041d")}


def _c(hex_, a: float = 1.0) -> QColor:
    c = QColor(hex_)
    c.setAlphaF(max(0.0, min(1.0, a)))
    return c


def _glow(p: QPainter, x: float, y: float, r: float, colour: str, a: float) -> None:
    g = QRadialGradient(x, y, r)
    g.setColorAt(0, _c(colour, a))
    g.setColorAt(1, _c(colour, 0))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(g)
    p.drawEllipse(QPointF(x, y), r, r)


def _line(p: QPainter, colour: str, width: float, a: float = 1.0) -> None:
    pen = QPen(_c(colour, a), width)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(pen)


def paint_friday(p: QPainter, r: float, t: float, level: float, thinking: bool) -> None:
    """Her amber reactor; it spins up while she thinks."""
    from gui import cores
    cores.friday_core(p, 0, r * 0.07, r * 0.84, t * (3.0 if thinking else 1.0), 1.0, level)


def paint_nova(p: QPainter, r: float, t: float, level: float, thinking: bool) -> None:
    """EV's violet reactor, one of the family; it spins up while she thinks."""
    from gui import cores
    cores.ev_core(p, 0, r * 0.07, r * 0.84, t * (3.0 if thinking else 1.0), 1.0, level)


def paint(p: QPainter, style: str, cx: float, cy: float, r: float, level: float, thinking: bool) -> None:
    p.save()
    p.translate(cx, cy + math.sin(time.time() * 1.4) * r * 0.025)
    t, level = time.time() % 3600.0, max(0.0, min(1.0, level))
    (paint_friday if style == "friday" else paint_nova)(p, r, t, level, thinking)
    p.restore()
