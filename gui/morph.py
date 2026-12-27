"""gui/morph.py — a cloud of light that breaks apart and rebuilds itself into what is being talked about.

Each shape is drawn once into a small mask with QPainter and sampled into points; moving from one
topic to the next is just moving every point. Original shapes, drawn here.
"""
from __future__ import annotations

import math

import numpy as np
from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen, QPolygonF

N = 1500
BOX = 200
_cache: dict = {}


def _draw(p: QPainter, kind: str) -> None:
    pen = QPen(QColor("white"), 7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    thin = QPen(QColor("white"), 4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    mid = QPointF(100, 100)
    if kind == "pc":                                     # a processor chip
        p.drawRoundedRect(QRectF(48, 48, 104, 104), 12, 12)
        p.drawRoundedRect(QRectF(74, 74, 52, 52), 6, 6)
        for k in (66, 88, 112, 134):
            for a, b in (((k, 46), (k, 18)), ((k, 154), (k, 182)), ((46, k), (18, k)), ((154, k), (182, k))):
                p.drawLine(QPointF(*a), QPointF(*b))
    elif kind == "study":                                # an open book
        for side in (-1, 1):
            path = QPainterPath(QPointF(100, 62))
            path.quadTo(100 + side * 40, 32, 100 + side * 82, 50)
            path.lineTo(100 + side * 82, 152)
            path.quadTo(100 + side * 40, 134, 100, 164)
            p.drawPath(path)
            p.setPen(thin)
            for y in (78, 100, 122):
                p.drawLine(QPointF(100 + side * 20, y), QPointF(100 + side * 64, y - 6))
            p.setPen(pen)
        p.drawLine(QPointF(100, 62), QPointF(100, 164))
    elif kind == "reminders":                            # a clock
        p.drawEllipse(mid, 78, 78)
        p.drawLine(mid, QPointF(100, 48))
        p.drawLine(mid, QPointF(138, 118))
        for k in range(12):
            a = k * math.pi / 6
            p.drawLine(QPointF(100 + math.cos(a) * 62, 100 + math.sin(a) * 62),
                       QPointF(100 + math.cos(a) * 69, 100 + math.sin(a) * 69))
    elif kind == "work":                                 # a gear
        pts = []
        for k in range(48):
            a = k / 48 * math.tau
            far = 82 if (k // 3) % 2 == 0 else 62
            pts.append(QPointF(100 + math.cos(a) * far, 100 + math.sin(a) * far))
        p.drawPolygon(QPolygonF(pts))
        p.drawEllipse(mid, 28, 28)
    elif kind == "news":                                 # a globe
        p.drawEllipse(mid, 80, 80)
        for wide in (30, 60):
            p.drawEllipse(mid, wide, 80)
        p.drawLine(QPointF(20, 100), QPointF(180, 100))
        for y, half in ((58, 68), (142, 68)):
            p.drawLine(QPointF(100 - half, y), QPointF(100 + half, y))
    elif kind == "attention":                            # a warning sign
        p.drawPolygon(QPolygonF([QPointF(100, 22), QPointF(184, 168), QPointF(16, 168)]))
        p.setPen(QPen(QColor("white"), 14, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(100, 76), QPointF(100, 120))
        p.drawPoint(QPointF(100, 146))
    elif kind == "calm":                                 # a tick in a ring
        p.drawEllipse(mid, 80, 80)
        p.setPen(QPen(QColor("white"), 14, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                      Qt.PenJoinStyle.RoundJoin))
        p.drawPolyline(QPolygonF([QPointF(62, 102), QPointF(90, 130), QPointF(142, 72)]))
    else:                                                # a plain ring
        p.drawEllipse(mid, 74, 74)


def points(kind: str) -> np.ndarray:
    """N points (x, y in -1..1) that spell out the shape, ordered by angle so moves look orderly."""
    if kind not in _cache:
        img = QImage(BOX, BOX, QImage.Format.Format_Grayscale8)
        img.fill(0)
        p = QPainter(img)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        _draw(p, kind)
        p.end()
        raw = img.constBits()
        raw.setsize(img.sizeInBytes())
        a = np.frombuffer(raw, np.uint8).reshape(BOX, img.bytesPerLine())[:, :BOX]
        ys, xs = np.nonzero(a > 128)
        rng = np.random.default_rng(5)
        pick = rng.choice(len(xs), N, replace=len(xs) < N)
        pts = np.stack([xs[pick], ys[pick]], 1).astype(np.float32)
        pts += rng.uniform(-0.6, 0.6, pts.shape)
        pts = (pts - BOX / 2) / (BOX / 2)
        _cache[kind] = pts[np.argsort(np.arctan2(pts[:, 1], pts[:, 0]))]
    return _cache[kind]


def paint(p: QPainter, before: str, kind: str, into: float, cx: float, cy: float, r: float,
          clock: float, level: float, colour: str, pale: str) -> None:
    """The cloud part-way (into seconds) from one shape to the next."""
    a, b = points(before), points(kind)
    idx = np.arange(N, dtype=np.float32)
    seed = (idx * 0.6180339) % 1.0
    # every point sets off a little after the last, so the change flows instead of snapping
    u = np.clip((into / 1.4 - seed * 0.35) / 0.65, 0.0, 1.0)
    u = u * u * u * (u * (u * 6 - 15) + 10)
    pos = a + (b - a) * u[:, None]
    burst = np.sin(math.pi * u)                          # apart in the middle of the change
    if burst.any():
        angle = idx * 2.399 + u * 2.2
        far = burst * (0.10 + 0.34 * seed)
        pos = pos + np.stack([np.cos(angle) * far, np.sin(angle) * far], 1)
    pos = pos + 0.012 * (1 + 3 * level) * np.stack([np.sin(clock * 3 + idx), np.cos(clock * 2.3 + idx * 1.7)], 1)
    yaw = math.sin(clock * 0.8) * 0.45                   # a slow turn, with a little depth
    depth = pos[:, 0] * math.sin(yaw)
    scale = r * (1.0 + 0.07 * level) / (1.0 - 0.16 * depth)
    xs = cx + pos[:, 0] * math.cos(yaw) * scale
    ys = cy + pos[:, 1] * scale
    p.save()
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
    for step, size, alpha, tint in ((1, r * 0.075, 26, colour), (1, r * 0.022, 190, colour), (5, r * 0.028, 235, pale)):
        c = QColor(tint)
        c.setAlpha(alpha)
        p.setPen(QPen(c, max(1.0, size), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawPoints(QPolygonF([QPointF(float(x), float(y)) for x, y in zip(xs[::step], ys[::step])]))
    p.restore()
