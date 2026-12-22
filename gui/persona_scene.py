"""The faces of Friday (amber, angular) and Nova (violet-pink, round). Both original designs."""
from __future__ import annotations

import math
import time

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QBrush, QColor, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient

TAU = math.pi * 2
LOOKS = {"friday": ("#ff9d2e", "#ffd9a0", "#1c0d02"), "nova": ("#e45cff", "#ffc9f6", "#14041d")}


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


def _plate(p: QPainter, path: QPainterPath, r: float, style: str) -> None:
    main, light, dark = LOOKS[style]
    g = QLinearGradient(0, -r, 0, r)
    g.setColorAt(0, _c(main, 0.34))
    g.setColorAt(0.45, _c(dark, 0.94))
    g.setColorAt(1, _c(main, 0.22))
    p.setBrush(QBrush(g))
    p.setPen(QPen(_c(main), r * 0.022))
    p.drawPath(path)


def _mouth(p: QPainter, r: float, y: float, level: float, t: float, colour: str) -> None:
    """A voice line that lies still when silent and dances when she speaks."""
    path = QPainterPath()
    for i in range(33):
        u = i / 32
        swell = math.sin(u * math.pi)
        wave = math.sin(u * 18 + t * 14) * level * r * 0.13 * swell
        pt = QPointF((u - 0.5) * r * 0.62, y + wave + swell * r * 0.035 * (1 - level))
        path.lineTo(pt) if i else path.moveTo(pt)
    for width, a in ((r * 0.075, 0.25), (r * 0.026, 1.0)):
        _line(p, colour, width, a)
        p.drawPath(path)


def _blink(t: float) -> float:
    u = t % 4.3
    return max(0.08, abs(u - 0.09) / 0.09) if u < 0.18 else 1.0


def paint_friday(p: QPainter, r: float, t: float, level: float, thinking: bool) -> None:
    main, light, _ = LOOKS["friday"]
    _glow(p, 0, 0, r * 1.6, main, 0.32 + level * 0.15)
    spin = t * (1.6 if thinking else 0.3)
    for i in range(3):                                      # segmented halo
        _line(p, main if i != 1 else light, r * (0.035 if i == 0 else 0.012), 0.9 - i * 0.2)
        rr = r * (1.14 + i * 0.1)
        for k in range(6 + i * 3):
            start = spin * (-1) ** i * 57 + k * 360 / (6 + i * 3)
            p.drawArc(QRectF(-rr, -rr, rr * 2, rr * 2), int(start * 16), int(360 / (6 + i * 3) * 0.55 * 16))
    head = QPainterPath(QPointF(-r * 0.56, -r * 0.82))
    for x, y in ((0.56, -0.82), (0.86, -0.34), (0.74, 0.42), (0.28, 0.9), (-0.28, 0.9), (-0.74, 0.42),
                 (-0.86, -0.34), (-0.56, -0.82)):
        head.lineTo(x * r, y * r)
    _plate(p, head, r, "friday")
    _line(p, light, r * 0.008, 0.5)
    for x0, y0, x1, y1 in ((-0.56, -0.82, -0.2, -0.56), (0.56, -0.82, 0.2, -0.56), (-0.2, -0.56, 0.2, -0.56),
                           (-0.74, 0.42, -0.36, 0.3), (0.74, 0.42, 0.36, 0.3), (0, 0.66, 0, 0.9)):
        p.drawLine(QPointF(x0 * r, y0 * r), QPointF(x1 * r, y1 * r))
    open_ = _blink(t)
    look = math.sin(t * 0.7) * r * 0.03
    for side in (-1, 1):                                    # angled visor eyes
        eye = QPainterPath(QPointF(side * r * 0.14 + look, -r * 0.08))
        eye.lineTo(side * r * 0.60 + look, -r * 0.08 - r * 0.17 * open_)
        eye.lineTo(side * r * 0.52 + look, -r * 0.08 + r * 0.08 * open_)
        eye.lineTo(side * r * 0.22 + look, -r * 0.08 + r * 0.1 * open_)
        eye.closeSubpath()
        _glow(p, side * r * 0.36 + look, -r * 0.1, r * 0.34, main, 0.5)
        p.setPen(QPen(_c(light), r * 0.014))
        p.setBrush(_c("#fff6e6"))
        p.drawPath(eye)
    _mouth(p, r, r * 0.45, level, t, light)
    p.setBrush(_c(main))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawPath(_poly(6, r * (0.07 + level * 0.025), math.pi / 6, 0, -r * 0.4))


def paint_nova(p: QPainter, r: float, t: float, level: float, thinking: bool) -> None:
    main, light, _ = LOOKS["nova"]
    _glow(p, 0, 0, r * 1.65, main, 0.34 + level * 0.15)
    spin = t * (2.2 if thinking else 0.45)
    for i, (tilt, col) in enumerate(((24, main), (-24, "#7ad7ff"))):     # two orbits with a travelling star
        p.save()
        p.rotate(tilt)
        _line(p, col, r * 0.014, 0.75)
        p.drawEllipse(QPointF(0, 0), r * 1.36, r * 0.46)
        a = spin * (1 if i else -1) + i * 2
        _glow(p, math.cos(a) * r * 1.36, math.sin(a) * r * 0.46, r * 0.16, "#ffffff", 0.95)
        p.restore()
    head = QPainterPath()
    head.addRoundedRect(QRectF(-r * 0.82, -r * 0.8, r * 1.64, r * 1.6), r * 0.68, r * 0.62)
    _plate(p, head, r, "nova")
    _line(p, light, r * 0.018, 0.7)
    p.drawArc(QRectF(-r * 0.66, -r * 0.66, r * 1.32, r * 1.1), 55 * 16, 70 * 16)
    open_ = _blink(t + 1.7)
    lx, ly = math.sin(t * 0.9) * r * 0.045, math.cos(t * 0.6) * r * 0.025
    for side in (-1, 1):                                    # big round lens eyes
        x, y = side * r * 0.34, -r * 0.08
        _glow(p, x, y, r * 0.36, main, 0.55)
        p.setPen(QPen(_c(light), r * 0.02))
        p.setBrush(_c("#fdf2ff"))
        p.drawEllipse(QPointF(x, y), r * 0.2, r * 0.23 * open_)
        if open_ > 0.45:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(_c("#7a1fa0"))
            p.drawEllipse(QPointF(x + lx, y + ly), r * 0.105, r * 0.125 * open_)
            p.setBrush(_c("#ffffff"))
            p.drawEllipse(QPointF(x + lx - r * 0.035, y + ly - r * 0.045), r * 0.036, r * 0.036)
    for side in (-1, 1):
        _glow(p, side * r * 0.55, r * 0.24, r * 0.16, "#ff7ab6", 0.5)
    _mouth(p, r, r * 0.4, level, t, light)
    star = QPainterPath()                                   # the little nova on her forehead
    for i in range(9):
        a = i / 8 * TAU - math.pi / 2
        d = r * (0.035 if i % 2 else 0.11 + level * 0.04)
        pt = QPointF(math.cos(a) * d, -r * 0.52 + math.sin(a) * d)
        star.lineTo(pt) if i else star.moveTo(pt)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c("#ffffff"))
    p.drawPath(star)


def paint(p: QPainter, style: str, cx: float, cy: float, r: float, level: float, thinking: bool) -> None:
    p.save()
    p.translate(cx, cy + math.sin(time.time() * 1.4) * r * 0.025)
    (paint_friday if style == "friday" else paint_nova)(p, r, time.time() % 3600.0, max(0.0, min(1.0, level)), thinking)
    p.restore()
