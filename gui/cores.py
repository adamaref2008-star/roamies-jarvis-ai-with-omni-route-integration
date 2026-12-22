"""The two centrepieces of the switching scenes, drawn live: a holographic reactor for JARVIS and a
great mechanical eye for Ultron. Both are this app's own designs."""
from __future__ import annotations

import math

from PyQt6.QtCore import QPointF, Qt
from PyQt6.QtGui import QBrush, QColor, QLinearGradient, QPainter, QPainterPath, QPen, QPolygonF, QRadialGradient

TAU = math.pi * 2


def _c(h: str, a: float = 1.0) -> QColor:
    c = QColor(h)
    c.setAlphaF(max(0.0, min(1.0, a)))
    return c


def _clamp(v: float) -> float:
    return max(0.0, min(1.0, v))


def _glow(p, x, y, radius, colour, alpha):
    if radius <= 0 or alpha <= 0:
        return
    g = QRadialGradient(x, y, radius)
    g.setColorAt(0, _c(colour, alpha))
    g.setColorAt(1, _c(colour, 0))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(g)
    p.drawEllipse(QPointF(x, y), radius, radius)


# ── a geodesic sphere: an icosahedron, each face split in four ──────────────────
def _sphere():
    g = (1 + 5 ** 0.5) / 2
    pts = [(-1, g, 0), (1, g, 0), (-1, -g, 0), (1, -g, 0), (0, -1, g), (0, 1, g), (0, -1, -g), (0, 1, -g),
           (g, 0, -1), (g, 0, 1), (-g, 0, -1), (-g, 0, 1)]
    unit = lambda v: tuple(a / math.sqrt(sum(b * b for b in v)) for a in v)
    pts = [unit(v) for v in pts]
    short = min(math.dist(pts[0], q) for q in pts[1:])
    edges = {(i, j) for i in range(12) for j in range(i + 1, 12) if math.dist(pts[i], pts[j]) < short * 1.01}
    middle, split = {}, set()
    for i, j in sorted(edges):
        middle[(i, j)] = len(pts)
        pts.append(unit(tuple((a + b) / 2 for a, b in zip(pts[i], pts[j]))))
        split |= {(i, middle[(i, j)]), (j, middle[(i, j)])}
    for i, j in sorted(edges):
        for k in range(12):
            if (min(i, k), max(i, k)) in edges and (min(j, k), max(j, k)) in edges:
                split.add(tuple(sorted((middle[(i, j)], middle[tuple(sorted((i, k)))]))))
    return pts, sorted(split)


_PTS, _EDGES = _sphere()


def _turn(v, ay, ax):
    x, y, z = v
    x, z = x * math.cos(ay) + z * math.sin(ay), z * math.cos(ay) - x * math.sin(ay)
    y, z = y * math.cos(ax) - z * math.sin(ax), z * math.cos(ax) + y * math.sin(ax)
    return x, y, z


def jarvis_core(p: QPainter, cx: float, cy: float, r: float, t: float, alpha: float = 1.0) -> None:
    """A turning lattice sphere round a crystal, three orbits and a crown of sound bars."""
    if alpha <= 0 or r <= 1:
        return
    blue, pale, gold = "#27c8ff", "#d9f6ff", "#ffc45c"
    p.save()
    p.setOpacity(p.opacity() * _clamp(alpha))
    p.translate(cx, cy)
    _glow(p, 0, 0, r * 1.7, blue, 0.4)
    for i in range(72):                                              # sound bars round the outside
        a = i * TAU / 72 + t * 0.15
        tall = r * (0.06 + 0.2 * abs(math.sin(t * 3.1 + i * 0.7) * math.sin(t * 1.3 + i * 0.23)))
        p.setPen(QPen(_c(gold if i % 9 == 0 else blue, 0.85), max(1.0, r * 0.018)))
        p.drawLine(QPointF(math.cos(a) * r * 1.14, math.sin(a) * r * 1.14),
                   QPointF(math.cos(a) * (r * 1.14 + tall), math.sin(a) * (r * 1.14 + tall)))
    turned = [_turn(v, t * 0.6, 0.45 + math.sin(t * 0.4) * 0.2) for v in _PTS]
    for i, j in _EDGES:
        depth = (turned[i][2] + turned[j][2]) / 2
        p.setPen(QPen(_c(pale if depth > 0.55 else blue, 0.18 + 0.7 * _clamp((depth + 1) / 2)),
                      max(0.8, r * (0.006 + 0.008 * _clamp(depth + 0.5)))))
        p.drawLine(QPointF(turned[i][0] * r * 0.92, turned[i][1] * r * 0.92),
                   QPointF(turned[j][0] * r * 0.92, turned[j][1] * r * 0.92))
    p.setPen(Qt.PenStyle.NoPen)
    for x, y, z in turned:
        p.setBrush(_c(pale, 0.3 + 0.7 * _clamp((z + 1) / 2)))
        p.drawEllipse(QPointF(x * r * 0.92, y * r * 0.92), r * 0.016 * (1.4 + z), r * 0.016 * (1.4 + z))
    beat = 1 + 0.07 * math.sin(t * 5)
    corners = [_turn(v, -t * 1.5, t * 0.9) for v in ((1, 0, 0), (0, 1, 0), (0, 0, 1),
                                                     (-1, 0, 0), (0, -1, 0), (0, 0, -1))]
    faces = [(a, b, c) for a in (0, 3) for b in (1, 4) for c in (2, 5)]
    for face in sorted(faces, key=lambda f: sum(corners[i][2] for i in f)):
        depth = sum(corners[i][2] for i in face) / 3
        p.setBrush(_c(blue, 0.25 + 0.4 * _clamp(depth + 0.5)))
        p.setPen(QPen(_c(pale, 0.9), max(1.0, r * 0.012)))
        p.drawPolygon(QPolygonF([QPointF(corners[i][0] * r * 0.42 * beat, corners[i][1] * r * 0.42 * beat)
                                 for i in face]))
    _glow(p, 0, 0, r * 0.45 * beat, "#ffffff", 0.95)
    for k, (tilt, squash, speed, colour) in enumerate(((-28, 0.3, 1.7, gold), (34, 0.36, -1.3, pale),
                                                       (88, 0.24, 2.2, blue))):
        p.save()
        p.rotate(tilt + math.sin(t * 0.7 + k) * 6)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(_c(colour, 0.55), max(1.0, r * 0.012)))
        p.drawEllipse(QPointF(0, 0), r * 1.34, r * 1.34 * squash)
        for n in range(16):                                          # a comet running the orbit
            a = t * speed + k * 2 - n * 0.07 * (1 if speed > 0 else -1)
            _glow(p, math.cos(a) * r * 1.34, math.sin(a) * r * 1.34 * squash, r * 0.1 * (1 - n / 18),
                  colour, 1 - n / 16)
        p.restore()
    p.restore()


def _poly(p, r, points, fill, edge="#8d95a6", width=0.012, mirror=True):
    """A plate given in units of r; drawn on both sides of the face unless told not to."""
    for side in ((1, -1) if mirror else (1,)):
        p.setBrush(fill if not isinstance(fill, str) else _c(fill))
        p.setPen(QPen(_c(edge, 0.85), max(1.0, r * width), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                      Qt.PenJoinStyle.MiterJoin))
        p.drawPolygon(QPolygonF([QPointF(x * r * side, y * r) for x, y in points]))


def _metal(r, top, bottom, high="#5b6272", low="#0d0f15"):
    g = QLinearGradient(0, top * r, 0, bottom * r)
    g.setColorAt(0, _c(high))
    g.setColorAt(1, _c(low))
    return QBrush(g)


def ultron_core(p: QPainter, cx: float, cy: float, r: float, t: float, alpha: float = 1.0,
                opening: float = 1.0) -> None:
    """A war machine's face: a crown of blades, six eyes and a jaw with a furnace behind it."""
    if alpha <= 0 or r <= 1:
        return
    red, hot, ember = "#ff1f35", "#ffe3d6", "#ff6a1f"
    opening = _clamp(opening)
    roar = opening * (0.55 + 0.45 * abs(math.sin(t * 5.3) * math.sin(t * 2.1)))
    p.save()
    p.setOpacity(p.opacity() * _clamp(alpha))
    p.translate(cx, cy + math.sin(t * 1.7) * r * 0.025)
    _glow(p, 0, 0, r * 2.1, red, 0.5)
    for i, (bx, by, tx, ty, wide) in enumerate(((0.16, -0.86, 0.22, -1.78, 0.13), (0.42, -0.78, 0.82, -1.62, 0.15),
                                                (0.66, -0.56, 1.36, -1.22, 0.16), (0.8, -0.26, 1.62, -0.6, 0.15),
                                                (0.82, 0.06, 1.46, 0.06, 0.12))):
        lift = 1 + 0.05 * math.sin(t * 2.6 + i) - 0.35 * (1 - opening)       # the crown rises
        tip = (tx * lift, ty * lift)
        _poly(p, r, [(bx - wide, by + 0.04), (bx * 0.5 + tip[0] * 0.5 - wide * 0.55, by * 0.5 + tip[1] * 0.5),
                     tip, (bx + wide, by + wide)], _metal(r, -1.7, 0.2, "#737b8e", "#171a23"))
        p.setPen(QPen(_c(red, 0.9), max(1.0, r * 0.022)))
        for side in (1, -1):
            p.drawLine(QPointF(side * bx * r, by * r), QPointF(side * tip[0] * r * 0.93, tip[1] * r * 0.93))
    # skull, brow, cheeks
    _poly(p, r, [(0, -1.02), (0.5, -0.9), (0.86, -0.42), (0.9, 0.12), (0.66, 0.5), (0.36, 0.34), (0, 0.34)],
          _metal(r, -1.0, 0.5))
    _poly(p, r, [(0, -1.02), (0.13, -0.92), (0.09, -0.34), (0, -0.2)], _metal(r, -1.0, -0.2, "#9aa2b4", "#2a2f3b"))
    _poly(p, r, [(0.04, -0.2), (0.3, -0.44), (0.9, -0.62), (0.82, -0.36), (0.26, -0.12)],
          _metal(r, -0.62, -0.1, "#868ea0", "#20242f"))
    _poly(p, r, [(0.13, -0.1), (0.8, -0.34), (0.74, 0.16), (0.4, 0.26), (0.17, 0.14)], "#07080c", "#39404e")
    blink = 0.2 if (t % 4.3) < 0.09 else 1.0
    for side in (1, -1):
        for n, (ex, ey, size) in enumerate(((0.3, 0.01, 0.105), (0.52, -0.09, 0.082), (0.68, -0.19, 0.058))):
            lit = _clamp(opening * 3 - n * 0.6) * (0.85 + 0.15 * math.sin(t * 9 + n * 2))
            _glow(p, side * ex * r, ey * r, size * r * 3, red, lit)
            p.save()
            p.translate(side * ex * r, ey * r)
            p.rotate(-22 * side)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(_c(red, lit))
            p.drawPolygon(QPolygonF([QPointF(-size * r * 1.3, 0), QPointF(0, -size * r * 0.55 * blink),
                                     QPointF(size * r * 1.3, 0), QPointF(0, size * r * 0.55 * blink)]))
            p.setBrush(_c(hot, lit))
            p.drawEllipse(QPointF(0, 0), size * r * 0.55, size * r * 0.22 * blink)
            p.restore()
    _poly(p, r, [(0.07, -0.06), (0.17, 0.2), (0.1, 0.38), (0, 0.3), (0, -0.04)], _metal(r, -0.1, 0.4, "#7b8395", "#1b1f29"))
    # the furnace behind the jaw
    drop = 0.3 * roar
    throat = QRadialGradient(0, (0.55 + drop * 0.4) * r, r * 0.6)
    throat.setColorAt(0, _c("#fff3c4"))
    throat.setColorAt(0.35, _c(ember))
    throat.setColorAt(1, _c("#4a0006"))
    _poly(p, r, [(0, 0.3), (0.36, 0.34), (0.6, 0.48), (0.4, 0.72 + drop), (0, 0.82 + drop)], QBrush(throat),
          "#4a0006")
    for k in range(5):                                                   # fangs, upper and lower
        x = 0.06 + k * 0.095
        _poly(p, r, [(x - 0.035, 0.33 + k * 0.012), (x + 0.035, 0.34 + k * 0.012), (x, 0.52 - k * 0.012)],
              _metal(r, 0.3, 0.55, "#e6eaf2", "#6b7384"), "#20242f", 0.006)
        low = 0.76 + drop - k * 0.045
        _poly(p, r, [(x - 0.035, low), (x + 0.035, low - 0.02), (x + 0.005, low - 0.19)],
              _metal(r, 0.6, 1.1, "#e6eaf2", "#6b7384"), "#20242f", 0.006)
    _poly(p, r, [(0.64, 0.42), (0.84, 0.18), (0.8, 0.66), (0.44, 1.0 + drop), (0, 1.16 + drop),
                 (0, 0.8 + drop), (0.4, 0.7 + drop)], _metal(r, 0.2, 1.4))
    _poly(p, r, [(0, 0.92 + drop), (0.11, 0.98 + drop), (0, 1.3 + drop)], _metal(r, 0.9, 1.6, "#8d95a6", "#20242f"))
    p.setPen(QPen(_c(red, 0.85), max(1.0, r * 0.018)))                   # seams that glow
    for side in (1, -1):
        for (x0, y0), (x1, y1) in (((0.78, -0.34), (0.66, 0.44)), ((0.13, -0.9), (0.5, -0.74)),
                                   ((0.72, 0.5), (0.46, 0.86 + drop)), ((0.46, -0.66), (0.14, -0.4))):
            p.drawLine(QPointF(side * x0 * r, y0 * r), QPointF(side * x1 * r, y1 * r))
    pulse = 0.7 + 0.3 * math.sin(t * 6)
    _glow(p, 0, -0.56 * r, r * 0.3, red, pulse * opening)
    _poly(p, r, [(0, -0.72), (0.085, -0.56), (0, -0.4)], _c(hot, opening), red, 0.02)
    p.restore()


def claws(p: QPainter, w: float, h: float, reach: float, t: float) -> None:
    """Two great hands come in from the sides and take hold of the screen."""
    reach = _clamp(reach)
    if reach <= 0:
        return
    size = min(w * 0.3, h * 0.42)
    p.save()
    for side in (-1, 1):
        p.save()
        p.translate(0 if side < 0 else w, h * 0.56)
        p.scale(-side, 1)                                    # both hands drawn as the left one
        p.translate(-(1 - reach) * size * 1.3, 0)
        for n, (y, long, lean) in enumerate(((-0.62, 0.78, -0.16), (-0.24, 0.96, -0.05), (0.15, 0.94, 0.05),
                                             (0.52, 0.72, 0.16))):
            curl = 0.14 * reach + 0.02 * math.sin(t * 7 + n)
            joints = [(-0.2, y * 0.7), (long * 0.42, y + lean * 0.4), (long * 0.76, y + lean * 0.9),
                      (long * 0.9, y + lean * 0.9 + curl)]
            for (x0, y0), (x1, y1), thick in zip(joints, joints[1:], (0.17, 0.13, 0.09)):
                p.setPen(QPen(_c("#05060a"), thick * size * 1.25, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                p.drawLine(QPointF(x0 * size, y0 * size), QPointF(x1 * size, y1 * size))
                p.setPen(QPen(_c("#4b5262"), thick * size * 0.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                p.drawLine(QPointF(x0 * size, y0 * size), QPointF(x1 * size, y1 * size))
                p.setPen(QPen(_c("#a3abbc", 0.8), thick * size * 0.16))
                p.drawLine(QPointF(x0 * size, (y0 - thick * 0.25) * size), QPointF(x1 * size, (y1 - thick * 0.25) * size))
                _glow(p, x1 * size, y1 * size, thick * size * 0.55, "#ff1f35", 0.95)
            tx, ty = joints[-1]
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(_c("#d9dee8"))
            p.drawPolygon(QPolygonF([QPointF((tx - 0.02) * size, (ty - 0.045) * size),
                                     QPointF((tx + 0.19) * size, (ty + 0.13) * size),
                                     QPointF((tx - 0.035) * size, (ty + 0.05) * size)]))
        p.restore()
    p.restore()
