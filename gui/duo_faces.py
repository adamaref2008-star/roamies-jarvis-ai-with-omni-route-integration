"""The faces of Vision and Wanda. Original designs, drawn here; r is the head's radius."""
from __future__ import annotations

import math

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import (QBrush, QColor, QLinearGradient, QPainter, QPainterPath, QPen, QPolygonF,
                         QRadialGradient)

TAU = math.pi * 2
AXIOM, EMBER = "#8fd8ff", "#3fe39a"


def _c(h: str, a: float = 1.0) -> QColor:
    c = QColor(h)
    c.setAlphaF(max(0.0, min(1.0, a)))
    return c


def _glow(p, x, y, r, col, a):
    g = QRadialGradient(x, y, r)
    g.setColorAt(0, _c(col, a))
    g.setColorAt(1, _c(col, 0))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(g)
    p.drawEllipse(QPointF(x, y), r, r)


def axiom(p: QPainter, x: float, y: float, r: float, t: float, level: float = 0.1) -> None:
    """A calm porcelain-silver mind: faceted head, seams, two level eyes and a slow halo."""
    p.save()
    p.translate(x, y + math.sin(t * 1.3) * r * 0.05)
    _glow(p, 0, 0, r * 1.55, AXIOM, 0.5)
    head = QPolygonF([QPointF(math.sin(a) * r * 0.92, -math.cos(a) * r) for a in (i * TAU / 8 + TAU / 16 for i in range(8))])
    g = QLinearGradient(-r, -r, r, r)
    g.setColorAt(0, _c("#f4f8ff"))
    g.setColorAt(0.55, _c("#aebdd6"))
    g.setColorAt(1, _c("#56698c"))
    p.setBrush(QBrush(g))
    p.setPen(QPen(_c("#e8f4ff"), r * 0.04))
    p.drawPolygon(head)
    p.setPen(QPen(_c("#5b6f93", 0.8), r * 0.022))
    for sx in (-1, 1):                                                       # seams
        p.drawPolyline(QPolygonF([QPointF(sx * r * 0.18, -r * 0.9), QPointF(sx * r * 0.34, -r * 0.52),
                                  QPointF(sx * r * 0.84, -r * 0.32)]))
        p.drawPolyline(QPolygonF([QPointF(sx * r * 0.82, r * 0.34), QPointF(sx * r * 0.42, r * 0.52),
                                  QPointF(sx * r * 0.28, r * 0.9)]))
    blink = 0.12 if (t % 4.7) < 0.13 else 1.0
    for sx in (-1, 1):
        _glow(p, sx * r * 0.36, -r * 0.08, r * 0.3, AXIOM, 0.8)
        p.setBrush(_c("#0b2238"))
        p.drawRoundedRect(QRectF(sx * r * 0.36 - r * 0.2, -r * 0.08 - r * 0.11 * blink, r * 0.4, r * 0.22 * blink),
                          r * 0.1, r * 0.1)
        p.setBrush(_c("#bdf0ff"))
        p.drawEllipse(QPointF(sx * r * 0.36 + math.sin(t * 0.7) * r * 0.05, -r * 0.08), r * 0.065, r * 0.065 * blink)
    p.setBrush(_c("#23395c"))
    w = r * (0.32 + level * 0.18)
    p.drawRoundedRect(QRectF(-w / 2, r * 0.4, w, r * (0.05 + level * 0.14)), r * 0.04, r * 0.04)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.rotate(-12)
    p.setPen(QPen(_c(AXIOM, 0.65), r * 0.028))
    p.drawEllipse(QPointF(0, -r * 0.98), r * 0.74, r * 0.16)
    a = t * 1.1
    _glow(p, math.cos(a) * r * 0.74, -r * 0.98 + math.sin(a) * r * 0.16, r * 0.14, "#ffffff", 0.9)
    p.restore()


def ember(p: QPainter, x: float, y: float, r: float, t: float, level: float = 0.1) -> None:
    """A spark with opinions: green flame for hair, bright slanted eyes, a crooked grin."""
    p.save()
    p.translate(x, y + math.sin(t * 2.3) * r * 0.07)
    _glow(p, 0, 0, r * 1.6, EMBER, 0.5)

    def flame(scale, col, phase):
        path = QPainterPath(QPointF(-r * 0.95 * scale, r * 0.12))
        tips = 7
        for i in range(tips):
            a = math.pi + (i + 0.5) / tips * math.pi
            lick = 1.25 + 0.28 * math.sin(t * 6 + i * 1.7 + phase) + level * 0.3
            end = math.pi + (i + 1) / tips * math.pi
            path.quadTo(QPointF(math.cos(a) * r * lick * scale + math.sin(t * 3 + i) * r * 0.08,
                                math.sin(a) * r * lick * scale),
                        QPointF(math.cos(end) * r * 0.95 * scale, math.sin(end) * r * 0.82 * scale + r * 0.12))
        path.closeSubpath()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_c(col))
        p.drawPath(path)
    flame(1.12, "#0f7a55", 0.0)
    flame(0.98, "#2fd189", 2.1)
    g = QRadialGradient(-r * 0.2, -r * 0.1, r * 1.1)
    g.setColorAt(0, _c("#fff2e4"))
    g.setColorAt(1, _c("#f3c2a2"))
    p.setBrush(QBrush(g))
    p.drawEllipse(QRectF(-r * 0.74, -r * 0.55, r * 1.48, r * 1.45))
    fringe = QPainterPath(QPointF(-r * 0.76, r * 0.05))
    fringe.cubicTo(-r * 0.8, -r * 0.85, r * 0.35, -r * 0.92, r * 0.76, -r * 0.1)
    fringe.cubicTo(r * 0.25, -r * 0.45, r * 0.02, -r * 0.2, -r * 0.3, -r * 0.3)
    fringe.cubicTo(-r * 0.42, -r * 0.1, -r * 0.6, -r * 0.12, -r * 0.76, r * 0.05)
    p.setBrush(_c("#1fae72"))
    p.drawPath(fringe)
    blink = 0.12 if (t % 3.9) < 0.12 else 1.0
    for sx in (-1, 1):
        cx, cy = sx * r * 0.3, r * 0.14
        p.setBrush(_c("#10281f"))
        p.drawEllipse(QPointF(cx, cy), r * 0.14, r * 0.17 * blink)
        p.setBrush(_c(EMBER))
        p.drawEllipse(QPointF(cx, cy + r * 0.04), r * 0.09, r * 0.09 * blink)
        p.setBrush(_c("#ffffff"))
        p.drawEllipse(QPointF(cx - r * 0.04, cy - r * 0.06), r * 0.045, r * 0.045 * blink)
        p.setPen(QPen(_c("#0d5c40"), r * 0.055, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(cx - sx * r * 0.15, cy - r * 0.2), QPointF(cx + sx * r * 0.14, cy - r * 0.3))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_c("#ff7a7a", 0.35))
        p.drawEllipse(QPointF(sx * r * 0.5, r * 0.38), r * 0.11, r * 0.07)
    grin = QPainterPath(QPointF(-r * 0.2, r * 0.5))
    grin.quadTo(QPointF(r * 0.02, r * (0.6 + level * 0.32)), QPointF(r * 0.24, r * 0.44))
    if level > 0.25:
        grin.closeSubpath()
        p.setBrush(_c("#7a2b3a"))
    else:
        p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(_c("#7a2b3a"), r * 0.05, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawPath(grin)
    p.setPen(Qt.PenStyle.NoPen)
    for i in range(7):
        k = (t * (0.35 + i * 0.05) + i * 0.29) % 1.0
        p.setBrush(_c("#b8ffdd", 1 - k))
        p.drawEllipse(QPointF(math.sin(i * 2.4 + t) * r * 1.05, r * 0.6 - k * r * 2.2), r * 0.035, r * 0.035)
    p.restore()


def together(p: QPainter, cx: float, cy: float, r: float, t: float, level: float = 0.1) -> None:
    """Both of them, leaning in on each other; whoever's turn it is talks."""
    ember_turn = int(t * 0.8) % 3 == 2
    axiom(p, cx - r * 0.68, cy - r * 0.06, r * 0.66, t, 0.05 if ember_turn else level)
    ember(p, cx + r * 0.72, cy + r * 0.2, r * 0.58, t, level if ember_turn else 0.05)
