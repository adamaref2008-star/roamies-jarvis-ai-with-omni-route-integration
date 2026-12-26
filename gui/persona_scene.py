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
    cores.friday_core(p, 0, 0, r * 0.98, t * (3.0 if thinking else 1.0), 1.0, level)


_DOTS = 420
_SPHERE = []                                                 # evenly spread points (golden spiral)
for _i in range(_DOTS):
    _y = 1 - (_i + 0.5) / _DOTS * 2
    _a = _i * 2.399963
    _SPHERE.append((math.cos(_a) * math.sqrt(1 - _y * _y), _y, math.sin(_a) * math.sqrt(1 - _y * _y)))


def paint_nova(p: QPainter, r: float, t: float, level: float, thinking: bool) -> None:
    """EV: a turning sphere of light points that ripples when it speaks."""
    main, light, _ = LOOKS["nova"]
    _glow(p, 0, 0, r * 1.75, main, 0.24 + level * 0.18)
    _glow(p, 0, 0, r * (0.62 + level * 0.3), light, 0.5 + level * 0.35)
    yaw, tilt = t * (1.1 if thinking else 0.32), 0.42
    cy_, sy_, ct, st = math.cos(yaw), math.sin(yaw), math.cos(tilt), math.sin(tilt)
    p.setPen(Qt.PenStyle.NoPen)
    cool, warm = QColor("#7ad7ff"), QColor(main)
    for i, (x, y, z) in enumerate(_SPHERE):
        swell = 1 + (0.02 + level * 0.2) * math.sin(y * 7 + t * 6) * math.sin(x * 5 - t * 3.5)
        x, z = x * cy_ + z * sy_, -x * sy_ + z * cy_
        y, z = y * ct - z * st, y * st + z * ct
        depth = (z + 1) / 2
        mix = (y + 1) / 2
        colour = QColor(int(cool.red() + (warm.red() - cool.red()) * mix),
                        int(cool.green() + (warm.green() - cool.green()) * mix),
                        int(cool.blue() + (warm.blue() - cool.blue()) * mix))
        colour.setAlphaF(0.18 + 0.8 * depth)
        p.setBrush(colour)
        size = r * (0.008 + 0.017 * depth)
        p.drawEllipse(QPointF(x * r * swell, y * r * swell), size, size)
    p.save()
    p.rotate(-18)
    _line(p, light, r * 0.007, 0.45)
    p.drawEllipse(QPointF(0, 0), r * 1.34, r * 0.36)
    a = t * (2.4 if thinking else 0.9)
    _glow(p, math.cos(a) * r * 1.34, math.sin(a) * r * 0.36, r * 0.12, "#ffffff", 0.95)
    p.restore()


def paint(p: QPainter, style: str, cx: float, cy: float, r: float, level: float, thinking: bool) -> None:
    p.save()
    p.translate(cx, cy + math.sin(time.time() * 1.4) * r * 0.025)
    t, level = time.time() % 3600.0, max(0.0, min(1.0, level))
    (paint_friday if style == "friday" else paint_nova)(p, r, t, level, thinking)
    p.restore()
