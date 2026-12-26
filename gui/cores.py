"""The two centrepieces of the switching scenes, drawn live: reactors for JARVIS, Friday and EV and a cloud
of embers for Ultron. Both are this app's own designs."""
from __future__ import annotations

import math

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QBrush, QColor, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QPolygonF, QRadialGradient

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


# ── Friday: an amber reactor, a cousin of JARVIS's and not a twin ──────────────
def friday_core(p: QPainter, cx: float, cy: float, r: float, t: float, alpha: float = 1.0,
                level: float = 0.3) -> None:
    """Three tilted rings of segments turning round a stack of hexagons and a six-sided crystal."""
    if alpha <= 0 or r <= 1:
        return
    amber, pale, coral = "#ffa22e", "#fff0d0", "#ff6f61"
    level = _clamp(level)
    p.save()
    p.setOpacity(p.opacity() * _clamp(alpha))
    p.translate(cx, cy)
    _glow(p, 0, 0, r * 1.7, amber, 0.30 + 0.2 * level)

    def spot(angle, far, tilt, lean):
        """A point on a ring lying at a slant in space, seen from the front."""
        x, y = math.cos(angle) * far, math.sin(angle) * far * tilt
        return QPointF(x * math.cos(lean) - y * math.sin(lean), x * math.sin(lean) + y * math.cos(lean))

    p.setBrush(Qt.BrushStyle.NoBrush)
    for n, (far, tilt, lean, speed, parts, colour) in enumerate((
            (1.14, 0.34, 0.5 + t * 0.16, 0.9, 9, amber), (1.02, 0.52, -0.75 - t * 0.11, -1.25, 7, coral),
            (0.90, 0.80, 1.9 + t * 0.07, 0.6, 12, pale))):
        width = max(1.0, r * (0.055 - n * 0.012))
        for k in range(parts):
            start = k * TAU / parts + t * speed
            arc = QPainterPath(spot(start, far * r, tilt, lean))
            for step in range(1, 8):
                arc.lineTo(spot(start + step / 7 * TAU / parts * 0.66, far * r, tilt, lean))
            front = 0.45 + 0.55 * (0.5 + 0.5 * math.sin(start))        # the near side is brighter
            p.setPen(QPen(_c(colour, front), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
            p.drawPath(arc)
        bead = spot(t * speed * 1.7 + n * 2.1, far * r, tilt, lean)     # one bright bead per ring
        _glow(p, bead.x(), bead.y(), r * 0.12, pale, 0.9)

    def hexagon(far, turn):
        return QPolygonF([QPointF(math.cos(turn + k * TAU / 6) * far, math.sin(turn + k * TAU / 6) * far)
                          for k in range(6)])
    for k, (far, speed, a) in enumerate(((0.70, 0.25, 0.55), (0.55, -0.45, 0.75), (0.41, 0.8, 0.95))):
        swell = far * r * (1 + level * 0.09 * math.sin(t * 8 - k * 1.4))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(_c(amber, a), max(1.0, r * 0.012)))
        p.drawPolygon(hexagon(swell, t * speed))
        for corner in hexagon(swell, t * speed):
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(_c(pale, a))
            p.drawEllipse(corner, r * 0.018, r * 0.018)

    heart = r * (0.27 + 0.07 * level)
    turn = -t * 0.5
    shell = hexagon(heart, turn)
    for k in range(6):                                                 # facets catch the light in turn
        shine = 0.5 + 0.5 * math.sin(t * 1.9 + k * TAU / 6)
        facet = QPolygonF([QPointF(0, 0), shell[k], shell[(k + 1) % 6]])
        p.setPen(QPen(_c(pale, 0.9), max(1.0, r * 0.008)))
        p.setBrush(_c(pale if shine > 0.66 else amber, 0.35 + 0.55 * shine))
        p.drawPolygon(facet)
    _glow(p, 0, 0, heart * 1.1, "#ffffff", 0.55 + 0.4 * level)

    ticks = 48                                                          # the voice, round the outside
    for k in range(ticks):
        a = k / ticks * TAU - t * 0.05
        long = r * (0.03 + level * 0.20 * abs(math.sin(t * 7 + k * 0.9)))
        p.setPen(QPen(_c(amber if k % 4 else pale, 0.75), max(1.0, r * 0.022), Qt.PenStyle.SolidLine,
                      Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(math.cos(a) * r * 1.27, math.sin(a) * r * 1.27),
                   QPointF(math.cos(a) * (r * 1.27 + long), math.sin(a) * (r * 1.27 + long)))
    p.restore()


# ── EV: the youngest of the family, violet ────────────────────────────────────
def ev_core(p: QPainter, cx: float, cy: float, r: float, t: float, alpha: float = 1.0,
            level: float = 0.3) -> None:
    """Three orbits of light beads, nested pentagons and a bright cut jewel that bounces as she talks."""
    if alpha <= 0 or r <= 1:
        return
    violet, pale, sky = "#e45cff", "#f8deff", "#7ad7ff"
    level = _clamp(level)
    p.save()
    p.setOpacity(p.opacity() * _clamp(alpha))
    p.translate(cx, cy)
    _glow(p, 0, 0, r * 1.7, violet, 0.30 + 0.22 * level)

    for n, (lean, speed, colour) in enumerate(((0.0, 1.3, violet), (TAU / 6, -1.05, sky), (-TAU / 6, 0.85, pale))):
        lean += t * 0.12
        c, s_ = math.cos(lean), math.sin(lean)
        def spot(a, c=c, s_=s_):
            x, y = math.cos(a) * r * 1.12, math.sin(a) * r * 0.40
            return QPointF(x * c - y * s_, x * s_ + y * c)
        p.setPen(Qt.PenStyle.NoPen)
        for k in range(44):                                           # the orbit, as a string of beads
            a = k / 44 * TAU
            p.setBrush(_c(colour, 0.25 + 0.45 * (0.5 + 0.5 * math.sin(a))))
            p.drawEllipse(spot(a), r * 0.012, r * 0.012)
        lead = t * speed * 2 + n * 2.1
        for k in range(9):                                            # a little comet running round it
            dot = spot(lead - k * 0.09 * (1 if speed > 0 else -1))
            p.setBrush(_c(colour, 0.95 - k * 0.1))
            p.drawEllipse(dot, r * (0.042 - k * 0.0035), r * (0.042 - k * 0.0035))
        head = spot(lead)
        _glow(p, head.x(), head.y(), r * 0.14, pale, 0.9)

    def pentagon(far, turn):
        return [QPointF(math.cos(turn + k * TAU / 5) * far, math.sin(turn + k * TAU / 5) * far) for k in range(5)]
    for far, speed, a in ((0.72, 0.35, 0.5), (0.55, -0.6, 0.8)):
        corners = pentagon(far * r * (1 + level * 0.08 * math.sin(t * 9 + far * 9)), t * speed)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(_c(violet, a), max(1.0, r * 0.012)))
        p.drawPolygon(QPolygonF(corners))
        for k in range(5):                                            # a star woven inside
            p.setPen(QPen(_c(sky, a * 0.45), max(1.0, r * 0.006)))
            p.drawLine(corners[k], corners[(k + 2) % 5])

    hop = -abs(math.sin(t * 6)) * r * 0.07 * level
    heart = r * (0.29 + 0.07 * level)
    table = [QPointF(q.x(), q.y() + hop) for q in pentagon(heart * 0.52, -TAU / 4 + 0.18 * math.sin(t))]
    rim = [QPointF(q.x(), q.y() + hop) for q in pentagon(heart, -TAU / 4 + 0.18 * math.sin(t))]
    for k in range(5):                                                # the jewel's side facets
        shine = 0.5 + 0.5 * math.sin(t * 2.2 + k * TAU / 5)
        p.setPen(QPen(_c(pale, 0.9), max(1.0, r * 0.008)))
        p.setBrush(_c(pale if shine > 0.7 else violet, 0.4 + 0.5 * shine))
        p.drawPolygon(QPolygonF([rim[k], rim[(k + 1) % 5], table[(k + 1) % 5], table[k]]))
    p.setBrush(_c("#ffffff", 0.85))
    p.drawPolygon(QPolygonF(table))
    _glow(p, 0, hop, heart * 1.15, "#ffffff", 0.45 + 0.4 * level)

    ticks = 40                                                        # the voice, as bouncing dots
    p.setPen(Qt.PenStyle.NoPen)
    for k in range(ticks):
        a = k / ticks * TAU + t * 0.08
        far = r * (1.30 + level * 0.22 * abs(math.sin(t * 7 + k * 0.8)))
        p.setBrush(_c(sky if k % 4 == 0 else violet, 0.85))
        p.drawEllipse(QPointF(math.cos(a) * far, math.sin(a) * far), r * 0.022, r * 0.022)
    p.restore()


# ── Ultron: a living cloud of embers ──────────────────────────────────────────
_EMBERS = 12000
_cloud: list = []


def _points():
    """The same scatter every time: a shell, some depth inside it, and a few spike directions."""
    if not _cloud:
        import numpy as np
        rng = np.random.default_rng(13)
        v = rng.normal(size=(_EMBERS, 3))
        v /= np.linalg.norm(v, axis=1, keepdims=True)
        deep = 1.0 - rng.random(_EMBERS) ** 3 * 0.55          # most near the skin
        spikes = rng.normal(size=(11, 3))
        spikes /= np.linalg.norm(spikes, axis=1, keepdims=True)
        sharp = np.clip(v @ spikes.T, 0, 1) ** 40             # how much each ember belongs to each spike
        _cloud.extend((v, deep, sharp, rng.random(_EMBERS)))
    return _cloud


def ultron_core(p: QPainter, cx: float, cy: float, r: float, t: float, alpha: float = 1.0,
                opening: float = 1.0) -> None:
    """A churning mass of embers round a dark rift. It boils, and throws spikes out as he speaks
    (opening: 0 quiet .. 1 loud)."""
    if alpha <= 0 or r <= 1:
        return
    import numpy as np
    v, deep, sharp, spark = _points()
    loud = _clamp(opening)
    x, y, z = v[:, 0], v[:, 1], v[:, 2]
    # boiling: a few slow waves running over the surface, rougher when he is loud
    boil = (np.sin(3.1 * x + t * 1.9) * np.sin(2.7 * y - t * 1.4) + 0.6 * np.sin(5.3 * z + t * 2.6) * np.sin(4.1 * x - t)
            + 0.35 * np.sin(9.0 * y + 7.0 * z + t * 4.4))
    jab = sharp @ (0.5 + 0.5 * np.sin(t * 3.3 + np.arange(sharp.shape[1]) * 2.17))
    reach = deep * (0.86 + (0.09 + 0.15 * loud) * boil + (0.10 + 0.55 * loud) * jab)

    def turn(a, b, angle):
        c, s_ = math.cos(angle), math.sin(angle)
        return a * c - b * s_, a * s_ + b * c
    px, py, pz = x * reach, y * reach, z * reach
    px, pz = turn(px, pz, t * 0.55)
    py, pz = turn(py, pz, 0.42 * math.sin(t * 0.31))
    px, py = turn(px, py, 0.25 * math.sin(t * 0.23))

    size = int(max(64, min(256, r * 1.5)))                    # drawn small, scaled up: a soft glow
    half, unit = size / 2, size / 2 / 1.75                    # the picture spans 1.75 radii each way
    ix = (half + px * unit * (1 + 0.12 * pz)).astype(np.int32)
    iy = (half + py * unit * (1 + 0.12 * pz)).astype(np.int32)
    ok = (ix >= 0) & (ix < size - 1) & (iy >= 0) & (iy < size - 1)
    heat = 0.35 + 0.65 * np.clip(0.5 + 0.42 * boil + 0.6 * jab, 0, 1)
    weight = (heat * (0.6 + 0.4 * (pz + 1) / 2) * (0.75 + 0.25 * np.sin(t * 7 + spark * 40)))[ok]
    flat = iy[ok] * size + ix[ok]
    glow = np.bincount(flat, weights=weight, minlength=size * size).reshape(size, size)
    soft = glow.copy()                                        # spread each ember a little
    for axis in (0, 1):
        soft += 0.6 * (np.roll(soft, 1, axis) + np.roll(soft, -1, axis))
    density = _EMBERS / (size * size)
    lit = 1.0 - np.exp(-(glow * 0.55 + soft * 0.16) / max(0.08, density * 1.5))
    # the rift: a dark upright slit that widens as he speaks
    yy, xx = np.mgrid[0:size, 0:size]
    dx, dy = (xx - half) / unit, (yy - half) / unit
    wide = 0.045 + 0.10 * loud * (0.7 + 0.3 * math.sin(t * 9))
    rift = np.exp(-((dx + 0.05 * np.sin(dy * 9 + t * 3)) / wide) ** 2 - (dy / 0.5) ** 6)
    rim = np.exp(-((np.abs(dx + 0.05 * np.sin(dy * 9 + t * 3)) - wide * 1.5) / (wide * 0.6)) ** 2 - (dy / 0.52) ** 6)
    lit = np.clip(lit * (1 - 0.92 * rift) + 0.55 * rim * lit, 0, 1)
    # black, blood red, orange, then white-hot
    stops = (0.0, 0.25, 0.55, 0.8, 1.0)
    rgba = np.empty((size, size, 4), np.uint8)
    opacity = np.clip(lit * 1.35, 0, 1)
    red = np.interp(lit, stops, (90, 170, 245, 255, 255))
    green = np.interp(lit, stops, (0, 8, 36, 128, 236))
    blue = np.interp(lit, stops, (8, 18, 22, 34, 190))
    rgba[..., 0], rgba[..., 1], rgba[..., 2] = blue * opacity, green * opacity, red * opacity   # premultiplied
    rgba[..., 3] = opacity * 255
    picture = QImage(rgba.data, size, size, size * 4, QImage.Format.Format_ARGB32_Premultiplied)

    p.save()
    p.setOpacity(p.opacity() * _clamp(alpha))
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    _glow(p, cx, cy, r * 2.0, "#ff1f35", 0.30 + 0.25 * loud)
    span = r * 1.75
    p.drawImage(QRectF(cx - span, cy - span, span * 2, span * 2), picture)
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
