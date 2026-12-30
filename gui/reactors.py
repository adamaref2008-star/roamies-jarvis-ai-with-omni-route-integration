"""gui/reactors.py — the reactor designs, and which one each assistant wears.

Every design is this app's own, drawn live. A design takes the assistant's palette, so any of them
suits any of the four. "" means the original: each assistant's own screen as it always was.
"""
from __future__ import annotations

import math
import random

from PyQt6.QtCore import QPointF, Qt
from PyQt6.QtGui import QBrush, QColor, QPainter, QPainterPath, QPen, QPolygonF, QRadialGradient

from gui import cores, minds

TAU = math.pi * 2
PALETTES = {"jarvis": ("#35c8ff", "#d8f4ff", "#5a7bff"), "friday": ("#ffa22e", "#fff0d0", "#ff6f61"),
            "nova": ("#e45cff", "#f8deff", "#7ad7ff"), "ultron": ("#ff2e45", "#ffd6da", "#ff8a1f")}
PEOPLE = (("jarvis", "JARVIS"), ("friday", "Friday"), ("nova", "EV"), ("ultron", "Ultron"))
_chosen: dict | None = None


def _c(h: str, a: float = 1.0) -> QColor:
    c = QColor(h)
    c.setAlphaF(max(0.0, min(1.0, a)))
    return c


def _pen(p, colour, width, a=1.0):
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(_c(colour, a), max(0.8, width), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                  Qt.PenJoinStyle.RoundJoin))


def _dot(p, x, y, r, colour, a=1.0):
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c(colour, a))
    p.drawEllipse(QPointF(x, y), r, r)


def _glow(p, x, y, r, colour, a):
    cores._glow(p, x, y, r, colour, a)


def _poly(n, far, turn, x=0.0, y=0.0):
    return [QPointF(x + math.cos(turn + k * TAU / n) * far, y + math.sin(turn + k * TAU / n) * far) for k in range(n)]


def _turn3(x, y, z, yaw, pitch):
    c, s = math.cos(yaw), math.sin(yaw)
    x, z = x * c - z * s, x * s + z * c
    c, s = math.cos(pitch), math.sin(pitch)
    y, z = y * c - z * s, y * s + z * c
    return x, y, z


# ── the designs: all drawn round (0, 0) with radius about 1.35 r ────────────────
def gyro(p, r, t, lv, main, pale, other):
    """Four hoops tumbling inside one another."""
    for n, (far, colour) in enumerate(((1.25, main), (1.02, other), (0.80, pale), (0.58, main))):
        yaw, pitch = t * (0.7 + n * 0.33) + n, t * (0.45 - n * 0.21) + n * 1.7
        pts = []
        for k in range(73):
            a = k / 72 * TAU
            x, y, z = _turn3(math.cos(a) * far, math.sin(a) * far, 0, yaw, pitch)
            pts.append(QPointF(x * r, y * r))
        _pen(p, colour, r * (0.05 - n * 0.006), 0.85)
        p.drawPolyline(QPolygonF(pts))
        for k in (0, 36):
            _dot(p, pts[k].x(), pts[k].y(), r * 0.05, pale)
    _glow(p, 0, 0, r * (0.55 + 0.2 * lv), pale, 0.95)


def helix(p, r, t, lv, main, pale, other):
    """Two strands of light winding upward, joined by rungs."""
    beads = 30
    for k in range(beads):
        u = k / (beads - 1)
        y = (u - 0.5) * 2.4 * r
        a = u * TAU * 1.8 + t * 1.6
        wide = r * (0.62 + 0.16 * lv * math.sin(t * 7 + k)) * (0.45 + 0.55 * math.sin(math.pi * u))
        xa, xb = math.cos(a) * wide, -math.cos(a) * wide
        depth = math.sin(a)
        _pen(p, main, r * 0.012, 0.35)
        if k % 2 == 0:
            p.drawLine(QPointF(xa, y), QPointF(xb, y))
        _dot(p, xa, y, r * (0.052 + 0.024 * depth), main, 0.55 + 0.45 * (depth + 1) / 2)
        _dot(p, xb, y, r * (0.052 - 0.024 * depth), other, 0.55 + 0.45 * (1 - depth) / 2)
    _glow(p, 0, 0, r * 0.8, main, 0.20 + 0.3 * lv)


def vortex(p, r, t, lv, main, pale, other):
    """Arms of light spiralling into a bright eye."""
    for arm in range(5):
        for k in range(46):
            u = k / 45
            a = arm * TAU / 5 + u * 4.2 - t * 1.5
            far = r * (0.16 + 1.18 * u) * (1 + 0.07 * lv * math.sin(t * 9 - u * 14))
            _dot(p, math.cos(a) * far, math.sin(a) * far, r * (0.055 * (1 - u) + 0.012),
                 (pale, main, other)[min(2, int(u * 3))], 0.95 - u * 0.55)
    _glow(p, 0, 0, r * (0.5 + 0.25 * lv), pale, 1.0)


def galaxy(p, r, t, lv, main, pale, other):
    """A tilted disc of stars turning round a glowing middle."""
    rng = random.Random(7)
    _glow(p, 0, 0, r * 0.75, main, 0.45 + 0.3 * lv)
    for k in range(520):
        u = rng.random() ** 0.7
        a = rng.choice((0, math.pi)) + u * 4.6 + rng.gauss(0, 0.28) + t * (0.55 - 0.3 * u)
        far = r * (0.08 + 1.3 * u)
        x, y = math.cos(a) * far, math.sin(a) * far * 0.46 + rng.gauss(0, 0.02) * r
        x, y = x * 0.94 - y * 0.34, x * 0.34 + y * 0.94
        twinkle = 0.6 + 0.4 * math.sin(t * 3 + k)
        _dot(p, x, y, r * (0.008 + 0.02 * rng.random() * (1 + lv)), (pale, main, other)[k % 3], twinkle * (1 - 0.4 * u))
    _glow(p, 0, 0, r * (0.24 + 0.1 * lv), "#ffffff", 0.95)


def radar(p, r, t, lv, main, pale, other):
    """A sweeping dish: range rings, a turning beam and blips that fade."""
    for far in (0.35, 0.65, 0.95, 1.25):
        _pen(p, main, r * 0.012, 0.5)
        p.drawEllipse(QPointF(0, 0), r * far, r * far)
    for k in range(12):
        a = k * TAU / 12
        _pen(p, main, r * 0.006, 0.25)
        p.drawLine(QPointF(0, 0), QPointF(math.cos(a) * r * 1.25, math.sin(a) * r * 1.25))
    sweep = t * 1.8
    for k in range(26):
        a = sweep - k * 0.045
        _pen(p, pale if k == 0 else main, r * (0.03 if k == 0 else 0.055), 0.9 - k * 0.034)
        p.drawLine(QPointF(0, 0), QPointF(math.cos(a) * r * 1.25, math.sin(a) * r * 1.25))
    rng = random.Random(11)
    for k in range(9):
        a, far = rng.random() * TAU, (0.25 + rng.random() * 0.95) * r
        fade = 1 - ((sweep - a) % TAU) / TAU
        _glow(p, math.cos(a) * far, math.sin(a) * far, r * (0.09 + 0.08 * lv), other, fade ** 2)
    _dot(p, 0, 0, r * 0.07, pale)


def liquid(p, r, t, lv, main, pale, other):
    """A drop of molten light that wobbles with the voice."""
    for n, (size, colour, a) in enumerate(((1.12, other, 0.30), (0.95, main, 0.55), (0.70, pale, 0.85))):
        path = QPainterPath()
        for k in range(91):
            ang = k / 90 * TAU
            w = (0.05 + 0.17 * lv) * (math.sin(3 * ang + t * 2.6 + n) * 0.6 + math.sin(5 * ang - t * 3.4 - n) * 0.4)
            q = QPointF(math.cos(ang) * r * size * (1 + w), math.sin(ang) * r * size * (1 + w))
            path.moveTo(q) if k == 0 else path.lineTo(q)
        g = QRadialGradient(-r * 0.25, -r * 0.3, r * size * 1.3)
        g.setColorAt(0, _c("#ffffff", a))
        g.setColorAt(0.5, _c(colour, a))
        g.setColorAt(1, _c(colour, a * 0.25))
        p.setPen(QPen(_c(pale, a * 0.8), max(0.8, r * 0.012)))
        p.setBrush(QBrush(g))
        p.drawPath(path)


def tesseract(p, r, t, lv, main, pale, other):
    """A cube inside a cube, folding through itself."""
    pts = []
    for i in range(16):
        x, y, z, w = [1 if i >> b & 1 else -1 for b in range(4)]
        c, s = math.cos(t * 0.7), math.sin(t * 0.7)
        x, w = x * c - w * s, x * s + w * c
        k = 2.4 / (3.4 - w)
        x, y, z = _turn3(x * k, y * k, z * k, t * 0.4, 0.45)
        k = 3.6 / (4.2 - z)
        pts.append(QPointF(x * k * r * 0.56 * (1 + 0.08 * lv), y * k * r * 0.56 * (1 + 0.08 * lv)))
    for i in range(16):
        for b in range(4):
            j = i ^ (1 << b)
            if j > i:
                _pen(p, (main, other, pale, main)[b], r * 0.018, 0.8)
                p.drawLine(pts[i], pts[j])
    for q in pts:
        _dot(p, q.x(), q.y(), r * 0.035, pale)
    _glow(p, 0, 0, r * (0.45 + 0.3 * lv), main, 0.8)


def bloom(p, r, t, lv, main, pale, other):
    """Layers of petals that open as the voice rises."""
    for layer, (n, reach, turn, colour) in enumerate(((14, 1.30, 0.14, other), (10, 1.0, -0.22, main),
                                                      (7, 0.68, 0.35, pale))):
        for k in range(n):
            a = k * TAU / n + t * turn
            long = r * reach * (0.82 + 0.26 * lv * abs(math.sin(t * 5 + k + layer)))
            wide = r * 0.21 * reach
            tip = QPointF(math.cos(a) * long, math.sin(a) * long)
            side = QPointF(-math.sin(a) * wide, math.cos(a) * wide)
            mid = tip * 0.55
            path = QPainterPath(QPointF(0, 0))
            path.quadTo(mid + side, tip)
            path.quadTo(mid - side, QPointF(0, 0))
            p.setPen(QPen(_c(colour, 0.9), max(0.8, r * 0.011)))
            p.setBrush(_c(colour, 0.16 + 0.07 * layer))
            p.drawPath(path)
    _glow(p, 0, 0, r * 0.45, pale, 1.0)


def shards(p, r, t, lv, main, pale, other):
    """A crystal at the middle with splinters orbiting it."""
    heart = _poly(8, r * (0.46 + 0.07 * lv), t * 0.4)
    for k in range(8):
        shine = 0.5 + 0.5 * math.sin(t * 2.4 + k * 0.9)
        p.setPen(QPen(_c(pale, 0.9), max(0.8, r * 0.009)))
        p.setBrush(_c(pale if shine > 0.72 else main, 0.3 + 0.55 * shine))
        p.drawPolygon(QPolygonF([QPointF(0, 0), heart[k], heart[(k + 1) % 8]]))
    for k in range(18):
        a = k * 2.399 + t * (0.55 - (k % 3) * 0.18)
        far = r * (0.72 + (k % 4) * 0.19 + 0.18 * lv * abs(math.sin(t * 6 + k)))
        size = r * (0.07 + (k % 3) * 0.035)
        x, y, spin = math.cos(a) * far, math.sin(a) * far, a * 2 + t * 2
        sliver = [QPointF(x + math.cos(spin) * size * 1.6, y + math.sin(spin) * size * 1.6),
                  QPointF(x + math.cos(spin + 2.3) * size * 0.6, y + math.sin(spin + 2.3) * size * 0.6),
                  QPointF(x + math.cos(spin - 2.3) * size * 0.6, y + math.sin(spin - 2.3) * size * 0.6)]
        p.setPen(QPen(_c(pale, 0.7), max(0.6, r * 0.007)))
        p.setBrush(_c((main, other)[k % 2], 0.65))
        p.drawPolygon(QPolygonF(sliver))


def equaliser(p, r, t, lv, main, pale, other):
    """Bars all the way round, dancing to the voice."""
    n = 72
    for k in range(n):
        a = k / n * TAU
        tall = 0.10 + (0.14 + 0.55 * lv) * abs(math.sin(k * 0.55 + t * 4.2) * math.sin(k * 0.17 - t * 2.3))
        for seg in range(int(tall / 0.085) + 1):
            far = r * (0.78 + seg * 0.085)
            _pen(p, (main, main, other, pale)[min(3, seg // 2)], r * 0.033, 0.95 - seg * 0.07)
            p.drawLine(QPointF(math.cos(a) * far, math.sin(a) * far),
                       QPointF(math.cos(a) * (far + r * 0.05), math.sin(a) * (far + r * 0.05)))
    _pen(p, main, r * 0.02, 0.8)
    p.drawEllipse(QPointF(0, 0), r * 0.66, r * 0.66)
    _glow(p, 0, 0, r * (0.40 + 0.22 * lv), pale, 1.0)


def plasma(p, r, t, lv, main, pale, other):
    """A glass globe with arcs crawling to its wall."""
    rng = random.Random(int(t * 14))
    _pen(p, main, r * 0.025, 0.8)
    p.drawEllipse(QPointF(0, 0), r * 1.25, r * 1.25)
    for k in range(7 + int(5 * lv)):
        a = k * TAU / 9 + math.sin(t * 0.8 + k) * 0.9
        pts = [QPointF(0, 0)]
        for i in range(1, 7):
            far, wob = r * 1.25 * i / 6, (rng.random() - 0.5) * 0.5 * (i < 6)
            pts.append(QPointF(math.cos(a + wob) * far, math.sin(a + wob) * far))
        for width, colour, al in ((0.055, other, 0.35), (0.014, pale, 0.95)):
            _pen(p, colour, r * width, al)
            p.drawPolyline(QPolygonF(pts))
        _glow(p, pts[-1].x(), pts[-1].y(), r * 0.16, main, 0.9)
    _glow(p, 0, 0, r * (0.42 + 0.2 * lv), pale, 1.0)


def supernova(p, r, t, lv, main, pale, other):
    """A star that keeps bursting outwards."""
    for k in range(3):
        u = (t * 0.45 + k / 3) % 1.0
        _pen(p, (main, other, pale)[k], r * 0.06 * (1 - u) + 1, 1 - u)
        p.drawEllipse(QPointF(0, 0), r * (0.3 + 1.1 * u), r * (0.3 + 1.1 * u))
    for k in range(48):
        a = k * TAU / 48 + t * 0.12
        u = (t * 0.7 + (k * 0.618) % 1.0) % 1.0
        _pen(p, (pale, main)[k % 2], r * 0.018, 1 - u)
        p.drawLine(QPointF(math.cos(a) * r * (0.3 + u), math.sin(a) * r * (0.3 + u)),
                   QPointF(math.cos(a) * r * (0.45 + u * (1.05 + 0.3 * lv)),
                           math.sin(a) * r * (0.45 + u * (1.05 + 0.3 * lv))))
    _glow(p, 0, 0, r * (0.62 + 0.25 * lv + 0.04 * math.sin(t * 6)), pale, 1.0)


def honeycomb(p, r, t, lv, main, pale, other):
    """A wall of cells lighting in waves."""
    size = r * 0.21
    for q in range(-4, 5):
        for s in range(-4, 5):
            x, y = size * 1.75 * (q + s / 2), size * 1.52 * s
            far = math.hypot(x, y)
            if far > r * 1.32:
                continue
            wave = max(0.0, math.sin(far / r * 7 - t * 4)) ** 3
            p.setPen(QPen(_c(main, 0.35 + 0.6 * wave), max(1.0, r * 0.012)))
            p.setBrush(_c(pale if wave > 0.8 else (main if (q - s) % 3 else other), 0.06 + 0.6 * wave * (0.6 + lv)))
            p.drawPolygon(QPolygonF(_poly(6, size * 0.9, math.pi / 6, x, y)))


def orrery(p, r, t, lv, main, pale, other):
    """Little worlds on tilted orbits round a sun."""
    _glow(p, 0, 0, r * (0.42 + 0.2 * lv), pale, 1.0)
    for n, far in enumerate((0.55, 0.8, 1.05, 1.3)):
        _pen(p, main, r * 0.008, 0.45)
        p.drawEllipse(QPointF(0, 0), r * far, r * far * 0.42)
        a = t * (1.6 - n * 0.3) + n * 2.1
        x, y = math.cos(a) * r * far, math.sin(a) * r * far * 0.42
        size = r * (0.06 + 0.025 * (n % 3)) * (1 + 0.25 * math.sin(a))
        _glow(p, x, y, size * 3, (main, other)[n % 2], 0.55)
        _dot(p, x, y, size, (other, pale, main, other)[n])


def dotglobe(p, r, t, lv, main, pale, other):
    """A turning globe of points that swells with the voice."""
    for k in range(380):
        y = 1 - 2 * (k + 0.5) / 380
        ring = math.sqrt(1 - y * y)
        a = k * 2.399963
        swell = 1 + lv * 0.28 * max(0.0, math.sin(y * 7 + t * 6))
        x, yy, z = _turn3(math.cos(a) * ring, y, math.sin(a) * ring, t * 0.7, 0.4)
        _dot(p, x * r * 1.15 * swell, yy * r * 1.15 * swell, r * (0.017 + 0.014 * (z + 1) / 2),
             pale if z > 0.55 else main if z > -0.2 else other, 0.3 + 0.35 * (z + 1))
    _glow(p, 0, 0, r * 0.5, main, 0.35 + 0.4 * lv)


def waves(p, r, t, lv, main, pale, other):
    """Ribbons of sound crossing each other."""
    for n, colour in enumerate((other, main, pale)):
        path = QPainterPath()
        for k in range(81):
            u = k / 80
            x = (u - 0.5) * 2.7 * r
            y = math.sin(u * TAU * (1.5 + n * 0.5) + t * (3 + n)) * r * (0.22 + 0.6 * lv) * math.sin(math.pi * u)
            path.moveTo(x, y) if k == 0 else path.lineTo(x, y)
        for width, al in ((0.11, 0.20), (0.028, 0.95)):
            _pen(p, colour, r * width, al)
            p.drawPath(path)
    _pen(p, main, r * 0.012, 0.45)
    p.drawEllipse(QPointF(0, 0), r * 1.38, r * 1.38)


def runes(p, r, t, lv, main, pale, other):
    """A casting circle: rings of marks turning against each other."""
    for far, turn, n, colour in ((1.3, 0.22, 24, main), (0.98, -0.34, 16, other), (0.64, 0.55, 10, pale)):
        _pen(p, colour, r * 0.014, 0.85)
        p.drawEllipse(QPointF(0, 0), r * far, r * far)
        p.drawEllipse(QPointF(0, 0), r * (far - 0.17), r * (far - 0.17))
        rng = random.Random(n)
        for k in range(n):
            a = k * TAU / n + t * turn
            c, s = math.cos(a), math.sin(a)
            pts = [QPointF(c * r * (far - 0.14 + rng.random() * 0.11) - s * r * (rng.random() - 0.5) * 0.11,
                           s * r * (far - 0.14 + rng.random() * 0.11) + c * r * (rng.random() - 0.5) * 0.11)
                   for _ in range(4)]
            _pen(p, pale, r * 0.012, 0.55 + 0.45 * max(0.0, math.sin(t * 3 + k)))
            p.drawPolyline(QPolygonF(pts))
    for k in range(2):
        p.setPen(QPen(_c(main, 0.9), max(1.0, r * 0.016)))
        p.setBrush(_c(main, 0.06 + 0.12 * lv))
        p.drawPolygon(QPolygonF(_poly(3, r * 0.47, t * 0.6 + k * math.pi / 3)))
    _glow(p, 0, 0, r * (0.28 + 0.2 * lv), pale, 1.0)


def snowflake(p, r, t, lv, main, pale, other):
    """A six-armed crystal that grows branches as the voice rises."""
    _glow(p, 0, 0, r * 0.9, main, 0.35)
    for k in range(6):
        a = k * TAU / 6 + t * 0.2
        c, s = math.cos(a), math.sin(a)
        _pen(p, pale, r * 0.04)
        p.drawLine(QPointF(0, 0), QPointF(c * r * 1.3, s * r * 1.3))
        for i, at in enumerate((0.4, 0.68, 0.96)):
            long = r * (0.34 - i * 0.07) * (0.7 + lv + 0.15 * math.sin(t * 3 + i))
            for side in (-1, 1):
                b = a + side * math.pi / 3
                _pen(p, (main, other, main)[i], r * 0.025)
                p.drawLine(QPointF(c * r * at, s * r * at),
                           QPointF(c * r * at + math.cos(b) * long, s * r * at + math.sin(b) * long))
        _dot(p, c * r * 1.3, s * r * 1.3, r * 0.05, pale)
    p.setPen(QPen(_c(pale), 1.4))
    p.setBrush(_c(main, 0.7))
    p.drawPolygon(QPolygonF(_poly(6, r * 0.24, -t * 0.5)))


def phoenix(p, r, t, lv, main, pale, other):
    """Two wings of fire beating round a heart."""
    beat = math.sin(t * 3.2) * (0.16 + 0.2 * lv)
    for side in (-1, 1):
        for k in range(9):
            u = k / 8
            a = -1.15 + u * 1.75 - beat * (1 - u)
            long = r * (1.45 - 0.75 * u)
            tip = QPointF(side * math.cos(a) * long, math.sin(a) * long)
            path = QPainterPath(QPointF(0, r * 0.1))
            path.quadTo(QPointF(tip.x() * 0.45, tip.y() * 0.45 - r * 0.3), tip)
            path.quadTo(QPointF(tip.x() * 0.55, tip.y() * 0.55 + r * 0.12), QPointF(0, r * 0.1))
            p.setPen(QPen(_c(pale, 0.55), max(0.8, r * 0.008)))
            p.setBrush(_c((main, other)[k % 2], 0.42))
            p.drawPath(path)
    for k in range(22):
        u = (t * 0.8 + k * 0.618) % 1.0
        _dot(p, math.sin(k * 9 + t) * r * 0.3 * u, r * (0.2 + u * 1.1), r * 0.045 * (1 - u), other, 1 - u)
    _glow(p, 0, 0, r * (0.45 + 0.2 * lv), pale, 1.0)


def _classic(fn, takes_level):
    """The four original centrepieces, wearable by anyone (they keep their own colours)."""
    def draw(p, r, t, lv, *_):
        if takes_level:
            fn(p, 0, 0, r, t, 1.0, lv)
        else:
            fn(p, 0, 0, r * (1.0 + 0.08 * lv), t)
    return draw


DESIGNS = {"crystal": ("Crystal Reactor", _classic(cores.jarvis_core, False)),
           "amber": ("Amber Rings", _classic(cores.friday_core, True)),
           "jewel": ("Violet Jewel", _classic(cores.ev_core, True)),
           "embers": ("Ember Cloud", _classic(cores.ultron_core, True)),
           "gyro": ("Gyroscope", gyro), "helix": ("Helix", helix), "vortex": ("Vortex", vortex),
           "galaxy": ("Galaxy", galaxy), "radar": ("Radar", radar), "liquid": ("Liquid Light", liquid),
           "tesseract": ("Tesseract", tesseract), "bloom": ("Bloom", bloom), "shards": ("Shards", shards),
           "equaliser": ("Equaliser", equaliser), "plasma": ("Plasma Globe", plasma),
           "supernova": ("Supernova", supernova), "honeycomb": ("Honeycomb", honeycomb),
           "orrery": ("Orrery", orrery), "dotglobe": ("Dot Globe", dotglobe), "waves": ("Sound Ribbons", waves),
           "runes": ("Casting Circle", runes), "snowflake": ("Snowflake", snowflake),
           "phoenix": ("Phoenix", phoenix), "ambermind": ("Amber Mind", minds.amber_mind),
           "bluemind": ("Blue Mind", minds.blue_mind)}
ONLY = {"ambermind": ("jarvis", "ultron"), "bluemind": ("jarvis", "ultron")}   # listed for these two
ORIGINAL = {"jarvis": "crystal", "friday": "amber", "nova": "jewel", "ultron": "embers"}


def paint(p: QPainter, design: str, who: str, cx: float, cy: float, r: float, t: float, level: float) -> None:
    fn = DESIGNS.get(design, DESIGNS[ORIGINAL.get(who, "crystal")])[1]
    p.save()
    p.translate(cx, cy)
    fn(p, r, t % 3600.0, max(0.0, min(1.0, level)), *PALETTES.get(who, PALETTES["jarvis"]))
    p.restore()


def chosen(who: str) -> str:
    """The design picked for this assistant, "" for the original. Cheap enough to ask every frame."""
    global _chosen
    if _chosen is None:
        try:
            from memory.config_manager import get_plugin_config
            _chosen = dict(get_plugin_config("reactors"))
        except Exception:
            _chosen = {}
    pick = str(_chosen.get(who) or "")
    return pick if pick in DESIGNS else ""


def choose(who: str, design: str) -> None:
    global _chosen
    from memory.config_manager import save_plugin_config
    save_plugin_config("reactors", {who: design})
    _chosen = None
