"""Spider-Man here is this app's own young hero: tousled hair, red hood, round amber goggles and a
grin. The webs are the screen's decoration."""
from __future__ import annotations

import math

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import (QBrush, QColor, QLinearGradient, QPainter, QPainterPath, QPen, QPolygonF,
                         QRadialGradient)

TAU = math.pi * 2
RED, BLUE = "#e62338", "#2b6cff"


def _c(h: str, a: float = 1.0) -> QColor:
    c = QColor(h)
    c.setAlphaF(max(0.0, min(1.0, a)))
    return c


def web(p: QPainter, x: float, y: float, radius: float, start: float, span: float, colour: str = "#ffffff",
        alpha: float = 0.35, grow: float = 1.0, spokes: int = 9, rings: int = 6) -> None:
    """A web fanning out from (x, y) between two angles, spun outward as grow goes 0..1."""
    if grow <= 0 or alpha <= 0:
        return
    p.save()
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(_c(colour, alpha), 1.3))
    whole = span >= TAU - 0.01
    angles = [start + span * i / (spokes if whole else spokes - 1) for i in range(spokes)]
    for a in angles:
        p.drawLine(QPointF(x, y), QPointF(x + math.cos(a) * radius * grow, y + math.sin(a) * radius * grow))
    pairs = list(zip(angles, angles[1:] + ([angles[0] + TAU] if whole else [])))
    for ring in range(1, rings + 1):
        d = radius * ring / rings
        if d > radius * grow:
            break
        for a, b in pairs:
            mid = (a + b) / 2
            path = QPainterPath(QPointF(x + math.cos(a) * d, y + math.sin(a) * d))
            path.quadTo(QPointF(x + math.cos(mid) * d * 0.86, y + math.sin(mid) * d * 0.86),
                        QPointF(x + math.cos(b) * d, y + math.sin(b) * d))
            p.drawPath(path)
    p.restore()


def face(p: QPainter, x: float, y: float, r: float, t: float, level: float = 0.1) -> None:
    p.save()
    p.translate(x, y + math.sin(t * 2.2) * r * 0.05)
    p.setPen(Qt.PenStyle.NoPen)
    glow = QRadialGradient(0, 0, r * 1.55)
    glow.setColorAt(0, _c(RED, 0.45))
    glow.setColorAt(1, _c(BLUE, 0))
    p.setBrush(glow)
    p.drawEllipse(QPointF(0, 0), r * 1.55, r * 1.55)
    p.setBrush(_c("#1f4fd1"))                                            # hoodie shoulders
    body = QPainterPath(QPointF(-r * 1.02, r * 1.3))
    body.cubicTo(-r * 0.95, r * 0.55, r * 0.95, r * 0.55, r * 1.02, r * 1.3)
    body.closeSubpath()
    p.drawPath(body)
    hood = QLinearGradient(0, -r, 0, r)
    hood.setColorAt(0, _c("#ff4a55"))
    hood.setColorAt(1, _c("#a8101f"))
    p.setBrush(QBrush(hood))
    p.drawEllipse(QRectF(-r * 1.02, -r * 1.08, r * 2.04, r * 2.05))
    p.setBrush(_c("#5c0a12"))
    p.drawEllipse(QRectF(-r * 0.83, -r * 0.82, r * 1.66, r * 1.7))
    p.setBrush(_c("#f0bd96"))
    p.drawEllipse(QRectF(-r * 0.7, -r * 0.62, r * 1.4, r * 1.45))
    hair = QPainterPath(QPointF(-r * 0.74, r * 0.0))
    for px, py in ((-0.8, -0.62), (-0.48, -0.55), (-0.4, -0.96), (-0.08, -0.66), (0.18, -1.0), (0.34, -0.64),
                   (0.72, -0.74), (0.66, -0.4), (0.76, 0.02), (0.42, -0.34), (0.16, -0.2), (0.0, -0.4),
                   (-0.3, -0.18), (-0.46, -0.34)):
        hair.lineTo(px * r, py * r)
    hair.closeSubpath()
    p.setBrush(_c("#3a2317"))
    p.drawPath(hair)
    blink = 0.14 if (t % 3.6) < 0.12 else 1.0
    p.setPen(QPen(_c("#1b1b22"), r * 0.07))
    p.drawLine(QPointF(-r * 0.7, r * 0.05), QPointF(r * 0.7, r * 0.05))
    for sx in (-1, 1):
        c = QPointF(sx * r * 0.3, r * 0.07)
        lens = QRadialGradient(c.x() - r * 0.08, c.y() - r * 0.08, r * 0.3)
        lens.setColorAt(0, _c("#fff2b0"))
        lens.setColorAt(1, _c("#e8930c"))
        p.setBrush(QBrush(lens))
        p.drawEllipse(c, r * 0.24, r * 0.23)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_c("#24140c"))
        p.drawEllipse(QPointF(c.x() + math.sin(t * 0.9) * r * 0.05, c.y()), r * 0.08, r * 0.09 * blink)
        p.setBrush(_c("#ffffff"))
        p.drawEllipse(QPointF(c.x() - r * 0.08, c.y() - r * 0.09), r * 0.045, r * 0.045)
        p.setPen(QPen(_c("#1b1b22"), r * 0.07))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(c, r * 0.24, r * 0.23)
    grin = QPainterPath(QPointF(-r * 0.24, r * 0.48))
    grin.quadTo(QPointF(0, r * (0.66 + level * 0.3)), QPointF(r * 0.26, r * 0.46))
    p.setPen(QPen(_c("#7a2b2b"), r * 0.055, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    if level > 0.25:
        grin.closeSubpath()
        p.setBrush(_c("#7a2b2b"))
    p.drawPath(grin)
    p.setPen(QPen(_c("#ffd9d9"), r * 0.04))                              # drawstrings
    for sx in (-1, 1):
        p.drawLine(QPointF(sx * r * 0.22, r * 0.93), QPointF(sx * r * 0.27 + math.sin(t * 3) * r * 0.04, r * 1.22))
    p.restore()


def scene(p: QPainter, t: float, since: float, u: float, w: float, h: float, cx: float, cy: float, r: float,
          switch_at: float) -> None:
    """Webs shoot across the screen, then he drops in upside down and flips upright."""
    k = max(0.0, min(1.0, u * 1.5))
    sky = QLinearGradient(0, 0, 0, h)
    sky.setColorAt(0, _c("#0a1650", k))
    sky.setColorAt(1, _c("#3a0714", k))
    p.fillRect(QRectF(-30, -30, w + 60, h + 60), sky)
    far = math.hypot(w, h) * 0.62
    for i, (x, y, start) in enumerate(((0, 0, 0.0), (w, 0, math.pi / 2), (w, h, math.pi), (0, h, -math.pi / 2))):
        web(p, x, y, far, start, math.pi / 2, "#ffffff", 0.4, max(0.0, min(1.0, (u - i * 0.12) / 0.45)))
    web(p, cx, cy, r * 3.4, -math.pi / 2, TAU, "#ff5a68" if since >= 0 else "#8fb4ff", 0.55,
        max(0.0, min(1.0, (u - 0.55) / 0.45)), 14, 7)
    for i in range(6):                                                    # web shots
        go = max(0.0, min(1.0, (u - 0.1 - i * 0.11) / 0.16))
        if 0 < go < 1:
            side = -1 if i % 2 else 1
            sx, sy = cx + side * w * 0.56, h * (0.15 + (i % 3) * 0.33)
            hx, hy = sx + (cx - sx) * go, sy + (cy - sy) * go
            p.setPen(QPen(_c("#ffffff", 0.95), 3))
            p.drawLine(QPointF(sx + (cx - sx) * go * 0.5, sy + (cy - sy) * go * 0.5), QPointF(hx, hy))
            web(p, hx, hy, r * 0.4, 0, TAU, "#ffffff", 0.9, 1.0, 8, 3)
    if since > -0.6:
        drop = max(0.0, min(1.0, (since + 0.6) / 0.7))
        y = cy - (1 - (1 - drop) ** 3) * 0 - (1 - drop) ** 2 * h * 0.8
        y += math.sin(max(0.0, since - 0.1) * 9) * r * 0.35 * max(0.0, 1 - since / 1.2) if since > 0.1 else 0.0
        flip = max(0.0, min(1.0, (since - 0.45) / 0.55))
        angle = 180 * (1 - flip * flip * (3 - 2 * flip))
        p.setPen(QPen(_c("#ffffff", 0.9 * (1 - max(0.0, min(1.0, (since - 0.8) / 0.5)))), 3))
        p.drawLine(QPointF(cx, -20), QPointF(cx, y - r))
        p.save()
        p.translate(cx, y)
        p.rotate(angle)
        face(p, 0, 0, r * 1.05, t, 0.35 if since > 1.0 else 0.1)
        p.restore()
