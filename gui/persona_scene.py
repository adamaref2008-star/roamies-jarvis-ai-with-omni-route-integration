"""The orbs of Friday (amber) and EV (violet). The saved style key for EV stays "nova"."""
from __future__ import annotations

import math
import time

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QBrush, QColor, QPainter, QPen, QRadialGradient

TAU = math.pi * 2
LOOKS = {"friday": ("#ff9d2e", "#ffd9a0", "#1c0d02"), "nova": ("#e45cff", "#ffc9f6", "#14041d"),
         "spidey": ("#e62338", "#8fb4ff", "#07103a"),
         "duo": ("#e8263b", "#ffd23f", "#4a1404")}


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


def _plate(p: QPainter, path: QPainterPath, r: float, style: str) -> None:
    main, light, dark = LOOKS[style]
    g = QLinearGradient(0, -r, 0, r)
    g.setColorAt(0, _c(main, 0.34))
    g.setColorAt(0.45, _c(dark, 0.94))
    g.setColorAt(1, _c(main, 0.22))
    p.setBrush(QBrush(g))
    p.setPen(QPen(_c(main), r * 0.022))
    p.drawPath(path)


def paint_friday(p: QPainter, r: float, t: float, level: float, thinking: bool) -> None:
    """A calm amber core inside a ring of voice bars and two slow arcs."""
    main, light, _ = LOOKS["friday"]
    spin = t * (110 if thinking else 24)
    _glow(p, 0, 0, r * 1.7, main, 0.22 + level * 0.16)
    bars = 120
    for i in range(bars):                                    # the voice, all the way round
        a = i / bars * TAU
        wave = 0.5 + 0.5 * math.sin(i * 0.42 + t * 5.5) * math.sin(i * 0.13 - t * 2.1)
        length = r * (0.025 + wave * (0.04 + level * 0.3))
        _line(p, main if i % 3 else light, r * 0.012, 0.45 + wave * 0.5)
        p.drawLine(QPointF(math.cos(a) * r * 0.78, math.sin(a) * r * 0.78),
                   QPointF(math.cos(a) * (r * 0.78 + length), math.sin(a) * (r * 0.78 + length)))
    for rr, speed, span, width, a in ((1.24, 1.0, 100, 0.022, 0.95), (1.36, -0.6, 62, 0.008, 0.6)):
        _line(p, light if rr > 1.3 else main, r * width, a)
        for half in (0, 180):
            p.drawArc(QRectF(-r * rr, -r * rr, r * rr * 2, r * rr * 2), int((spin * speed + half) * 16), span * 16)
    for rr, a in ((0.66, 0.55), (0.5, 0.25)):
        _line(p, main, r * 0.008, a)
        p.drawEllipse(QPointF(0, 0), r * rr, r * rr)
    core = r * (0.3 + level * 0.09 + 0.012 * math.sin(t * 2))
    _glow(p, 0, 0, core * 2.1, main, 0.9)
    g = QRadialGradient(0, -core * 0.3, core * 1.3)
    g.setColorAt(0, _c("#ffffff"))
    g.setColorAt(0.45, _c(light))
    g.setColorAt(1, _c(main, 0.9))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(g))
    p.drawEllipse(QPointF(0, 0), core, core)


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
    if style == "spidey":
        from gui import spidey_art
        spidey_art.web(p, 0, 0, r * 1.55, -math.pi / 2, TAU, "#8fb4ff", 0.45, 1.0, 14, 6)
        spidey_art.face(p, 0, 0, r * 0.85, t, level)
    elif style == "duo":
        from gui import duo_faces
        duo_faces.together(p, 0, 0, r, t, level)
    else:
        (paint_friday if style == "friday" else paint_nova)(p, r, t, level, thinking)
    p.restore()
