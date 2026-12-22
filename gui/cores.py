"""The two centrepieces of the switching scenes, drawn live: a holographic reactor for JARVIS and a
great mechanical eye for Ultron. Both are this app's own designs."""
from __future__ import annotations

import math

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPen, QPolygonF, QRadialGradient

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


def ultron_core(p: QPainter, cx: float, cy: float, r: float, t: float, alpha: float = 1.0,
                opening: float = 1.0) -> None:
    """A great machine eye: barbed armour round an iris of blades and a slit that looks about."""
    if alpha <= 0 or r <= 1:
        return
    red, hot, steel, dark = "#ff1f35", "#ffd2c4", "#8d95a6", "#14060a"
    opening = _clamp(opening)
    p.save()
    p.setOpacity(p.opacity() * _clamp(alpha))
    p.translate(cx, cy)
    _glow(p, 0, 0, r * 1.9, red, 0.55)
    for ring, (count, inner, outer, speed, fill) in enumerate(((9, 0.98, 1.62, 0.18, "#2b2f3a"),
                                                               (13, 0.86, 1.3, -0.3, "#4a505e"))):
        for i in range(count):                                       # barbs, hooked and breathing
            a = i * TAU / count + t * speed
            reach = outer + 0.12 * math.sin(t * 3 + i * 2.1 + ring) - (1 - opening) * 0.3
            half = TAU / count * 0.42
            pts = [(a - half, inner), (a - half * 0.35, reach * 0.86), (a + half * 0.55, reach),
                   (a + half * 0.2, reach * 0.82), (a + half, inner)]
            p.setBrush(_c(fill))
            p.setPen(QPen(_c(steel, 0.9), max(1.0, r * 0.012)))
            p.drawPolygon(QPolygonF([QPointF(math.cos(b) * r * d, math.sin(b) * r * d) for b, d in pts]))
            p.setPen(QPen(_c(red, 0.75), max(1.0, r * 0.018)))
            p.drawLine(QPointF(math.cos(a) * r * inner, math.sin(a) * r * inner),
                       QPointF(math.cos(a) * r * reach * 0.74, math.sin(a) * r * reach * 0.74))
    p.setBrush(_c(dark))
    p.setPen(QPen(_c(steel), r * 0.07))
    p.drawEllipse(QPointF(0, 0), r * 0.92, r * 0.92)
    for i in range(30):                                              # teeth on the rim
        a = i * TAU / 30 - t * 0.9
        p.setPen(QPen(_c(red if i % 5 == 0 else "#39404e"), r * 0.05))
        p.drawLine(QPointF(math.cos(a) * r * 0.79, math.sin(a) * r * 0.79),
                   QPointF(math.cos(a) * r * 0.87, math.sin(a) * r * 0.87))
    iris = QRadialGradient(0, 0, r * 0.74)
    iris.setColorAt(0, _c(hot))
    iris.setColorAt(0.35, _c(red))
    iris.setColorAt(1, _c("#3a0008"))
    p.setBrush(iris)
    p.setPen(Qt.PenStyle.NoPen)
    p.drawEllipse(QPointF(0, 0), r * 0.74, r * 0.74)
    for i in range(10):                                              # shutter blades
        a = i * TAU / 10 + t * 0.55
        gap = 0.3 + 0.26 * opening
        p.setBrush(_c(dark, 0.55))
        p.setPen(QPen(_c(hot, 0.5), max(1.0, r * 0.008)))
        p.drawPolygon(QPolygonF([QPointF(math.cos(a) * r * 0.74, math.sin(a) * r * 0.74),
                                 QPointF(math.cos(a + 0.75) * r * 0.74, math.sin(a + 0.75) * r * 0.74),
                                 QPointF(math.cos(a + 1.35) * r * gap, math.sin(a + 1.35) * r * gap)]))
    look = QPointF(math.sin(t * 1.9) * r * 0.09 * opening, math.sin(t * 2.7) * r * 0.05 * opening)
    wide, tall = r * (0.03 + 0.07 * opening), r * 0.5
    slit = QPainterPath(look + QPointF(0, -tall))
    slit.quadTo(look + QPointF(wide * 2, 0), look + QPointF(0, tall))
    slit.quadTo(look + QPointF(-wide * 2, 0), look + QPointF(0, -tall))
    _glow(p, look.x(), look.y(), r * 0.42, hot, 0.6)
    p.setPen(QPen(_c(hot), r * 0.018))
    p.setBrush(_c("#050002"))
    p.drawPath(slit)
    lid = (1 - opening) * r * 0.9                                    # the lids part as he wakes
    if lid > 1:
        eye = QPainterPath()
        eye.addEllipse(QPointF(0, 0), r * 0.9, r * 0.9)
        p.setClipPath(eye)
        for top in (-1, 1):
            p.fillRect(QRectF(-r, -r * 0.9 if top < 0 else r * 0.9 - lid, r * 2, lid), _c("#232833"))
            p.fillRect(QRectF(-r, -r * 0.9 + lid - r * 0.025 if top < 0 else r * 0.9 - lid, r * 2, r * 0.025),
                       _c(red))
    p.restore()
