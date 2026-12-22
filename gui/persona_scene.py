"""The centrepieces for Great Sage and Friday, both original designs."""
from __future__ import annotations

import math
import time

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPen, QRadialGradient

TAU = math.pi * 2


def _c(hex_, a: float = 1.0) -> QColor:
    c = QColor(hex_)
    c.setAlphaF(max(0.0, min(1.0, a)))
    return c


def _poly(points: int, r: float, angle: float = 0.0, cx: float = 0.0, cy: float = 0.0) -> QPainterPath:
    path = QPainterPath()
    for i in range(points + 1):
        a = angle + i / points * TAU
        pt = QPointF(cx + math.cos(a) * r, cy + math.sin(a) * r)
        path.lineTo(pt) if i else path.moveTo(pt)
    return path


def _star(r: float, angle: float) -> QPainterPath:
    path = QPainterPath()
    for i in range(17):
        a = angle + i / 16 * TAU
        d = r * 0.24 if i % 2 else r * (1.0 if i % 4 == 0 else 0.62)
        pt = QPointF(math.cos(a) * d, math.sin(a) * d)
        path.lineTo(pt) if i else path.moveTo(pt)
    return path


def _glow(p: QPainter, r: float, colour: str, a: float) -> None:
    g = QRadialGradient(0, 0, r)
    g.setColorAt(0, _c(colour, a))
    g.setColorAt(1, _c(colour, 0))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(g)
    p.drawEllipse(QPointF(0, 0), r, r)


def _line(p: QPainter, colour: str, width: float, a: float = 1.0) -> None:
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(_c(colour, a), width))


def paint_sage(p: QPainter, r: float, t: float, level: float, thinking: bool) -> None:
    spin = t * (1.6 if thinking else 0.3)
    _glow(p, r * 1.5, "#6a3cff", 0.45)
    for i, (tilt, squash) in enumerate(((28, 0.34), (-28, 0.34), (90, 0.26))):
        p.save()
        p.rotate(tilt + math.sin(t * 0.4 + i) * 4)
        p.scale(1, squash)
        _line(p, "#c9b0ff", r * 0.018, 0.8)
        p.drawEllipse(QPointF(0, 0), r * 1.08, r * 1.08)
        p.setPen(Qt.PenStyle.NoPen)
        for k in range(24):
            a = k / 24 * TAU + spin * (-1 if i % 2 else 1)
            p.setBrush(_c("#ffd66b" if k % 4 == 0 else "#e6d8ff", 0.95))
            p.drawRect(QRectF(math.cos(a) * r * 1.08 - r * 0.018, math.sin(a) * r * 1.08 - r * 0.05,
                              r * 0.036, r * (0.12 if k % 4 == 0 else 0.07)))
        p.restore()
    _line(p, "#b18cff", r * 0.01, 0.55)
    p.drawPath(_poly(3, r * 0.82, spin * 0.5 - math.pi / 2))
    p.drawPath(_poly(3, r * 0.82, spin * 0.5 + math.pi / 2))
    _glow(p, r * (0.62 + level * 0.35), "#ffd66b", 0.85)
    p.setPen(QPen(_c("#ffc83d"), r * 0.015))
    p.setBrush(_c("#fff0bd"))
    p.drawPath(_star(r * (0.5 + level * 0.12), spin * 0.4))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c("#ffffff"))
    p.drawEllipse(QPointF(0, 0), r * 0.09, r * 0.09)


def paint_friday(p: QPainter, r: float, t: float, level: float, thinking: bool) -> None:
    spin = t * (2.0 if thinking else 0.4)
    _glow(p, r * 1.45, "#ff7a00", 0.38)
    for k in range(-3, 4):                                  # honeycomb backdrop
        for j in range(-3, 4):
            x, y = k * r * 0.34, j * r * 0.39 + (k % 2) * r * 0.195
            d = math.hypot(x, y) / r
            if d < 1.15:
                pulse = 0.5 + 0.5 * math.sin(t * 2.2 - d * 5)
                _line(p, "#ff9d2e", r * 0.006, 0.08 + 0.3 * pulse * (1 - d / 1.2))
                p.drawPath(_poly(6, r * 0.21, 0, x, y))
    for radius, speed, width in ((1.02, 0.25, 0.04), (0.84, -0.5, 0.018)):
        _line(p, "#ffb445", r * width)
        p.drawPath(_poly(6, r * radius, spin * speed))
    for k in range(48):                                     # voice bars
        a = k / 48 * TAU
        length = r * (0.03 + level * 0.28 * abs(math.sin(t * 8 + k * 1.3)))
        _line(p, "#ffd9a0", r * 0.016, 0.9)
        p.drawLine(QPointF(math.cos(a) * r * 0.46, math.sin(a) * r * 0.46),
                   QPointF(math.cos(a) * (r * 0.46 + length), math.sin(a) * (r * 0.46 + length)))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c("#ffbd59"))
    p.drawPath(_poly(6, r * (0.27 + level * 0.06), math.pi / 6))
    p.setBrush(_c("#fff6e6"))
    p.drawEllipse(QPointF(0, 0), r * 0.11, r * 0.11)
    for k in range(3):
        a = spin + k / 3 * TAU
        p.setBrush(_c("#ffd08a"))
        p.drawPath(_poly(3, r * 0.08, a, math.cos(a) * r * 1.2, math.sin(a) * r * 1.2))


def paint(p: QPainter, style: str, cx: float, cy: float, r: float, level: float, thinking: bool) -> None:
    p.save()
    p.translate(cx, cy)
    (paint_friday if style == "friday" else paint_sage)(p, r, time.time(), max(0.0, min(1.0, level)), thinking)
    p.restore()
