"""The second layer of the big scenes: set pieces around each hero, then lens and film touches."""
from __future__ import annotations

import math
import random

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import (QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QPolygonF,
                         QRadialGradient)

TAU = math.pi * 2
_R = random.Random(29)
BITS = [(_R.random(), _R.random(), _R.random(), _R.random()) for _ in range(260)]


def _c(h: str, a: float = 1.0) -> QColor:
    c = QColor(h)
    c.setAlphaF(max(0.0, min(1.0, a)))
    return c


def _clamp(v: float) -> float:
    return max(0.0, min(1.0, v))


def _out(v: float) -> float:
    return 1 - (1 - _clamp(v)) ** 3


def _pen(p, col, width, a=1.0):
    pen = QPen(_c(col, a), max(0.6, width))
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(pen)


def _fill(p, col, a=1.0):
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c(col, a))


def _dot(p, x, y, r, col, a):
    """A cheap glowing point: a soft halo and a bright heart."""
    _fill(p, col, a * 0.22)
    p.drawEllipse(QPointF(x, y), r * 2.6, r * 2.6)
    _fill(p, col, a)
    p.drawEllipse(QPointF(x, y), r, r)
    _fill(p, "#ffffff", a * 0.8)
    p.drawEllipse(QPointF(x, y), r * 0.4, r * 0.4)


def _floor(p, w, h, t, col, a):
    """A perspective grid rushing toward the camera."""
    top = h * 0.66
    for i in range(-12, 13):
        _pen(p, col, 1.4, a * 0.5)
        p.drawLine(QPointF(w / 2 + i * w * 0.025, top), QPointF(w / 2 + i * w * 0.17, h))
    for i in range(11):
        z = ((i + t * 1.6) % 11) / 11
        _pen(p, col, 1 + z * 2, a * z)
        y = top + (h - top) * z * z
        p.drawLine(QPointF(0, y), QPointF(w, y))


# ── JARVIS: a wire globe turns round the core, holograms fly in, data streams ──
def jarvis(p, t, since, u, w, h, cx, cy, r, main, second):
    on = _out(u)
    _floor(p, w, h, t, main, on * 0.8)
    for i in range(7):                                        # the globe
        a = i * math.pi / 7 + t * 0.7
        wide = abs(math.cos(a)) * r * 2.3
        _pen(p, main, 1.3, on * 0.35)
        p.drawEllipse(QPointF(cx, cy), wide, r * 2.3)
    for lat in (-0.66, -0.33, 0.0, 0.33, 0.66):
        half = math.sqrt(1 - lat * lat) * r * 2.3
        p.drawEllipse(QPointF(cx, cy + lat * r * 2.3), half, half * 0.16)
    for i in range(3):                                        # satellites with trails
        for k in range(14):
            a = t * (1.4 + i * 0.4) + i * 2.1 - k * 0.05
            _dot(p, cx + math.cos(a) * r * (2.7 + i * 0.3), cy + math.sin(a) * r * (0.7 + i * 0.25),
                 3.6 * (1 - k / 15), second, on * (1 - k / 14))
    for i, (side, row) in enumerate(((-1, -1), (1, -1), (-1, 1), (1, 1))):      # holographic panels
        k = _out((u - 0.35 - i * 0.1) / 0.4)
        if k <= 0:
            continue
        pw, ph = w * 0.17, h * 0.17
        x = cx + side * (w * 0.33 + (1 - k) * w * 0.4) - pw / 2
        y = cy + row * h * 0.2 - ph / 2
        box = QRectF(x, y, pw, ph)
        p.fillRect(box, _c(main, 0.1 * k))
        _pen(p, main, 1.5, k)
        p.drawRect(box)
        p.fillRect(QRectF(x, y, pw * 0.4, 5), _c(second, k))
        for j in range(9):
            tall = (0.2 + 0.7 * abs(math.sin(t * 2 + j + i * 3))) * ph * 0.6
            p.fillRect(QRectF(x + pw * 0.08 + j * pw * 0.095, y + ph * 0.86 - tall, pw * 0.055, tall),
                       _c(main, 0.65 * k))
    for i, (a, b, c, _) in enumerate(BITS[:46]):              # data rain at the sides
        x = a * w * 0.16 if i % 2 else w - a * w * 0.16
        y = ((b + t * (0.25 + c * 0.5)) % 1.0) * h
        p.fillRect(QRectF(x, y, 2, 10 + c * 30), _c(second, on * 0.55))


# ── Ultron: an army's eyes wake in the dark, steel shutters slam, embers rage ──
def ultron(p, t, since, u, w, h, cx, cy, r, main, second):
    for i, (a, b, c, d) in enumerate(BITS[:38]):              # pairs of eyes, far off
        x, y = a * w, h * (0.12 + b * 0.76)
        wake = _out((u - 0.3 - c * 0.6) / 0.15) if since < 0 else 1.0
        flick = 0.65 + 0.35 * math.sin(t * 9 + i)
        gap = 5 + d * 9
        for side in (-1, 1):
            _dot(p, x + side * gap, y, 1.2 + d * 2.2, main, wake * flick * (0.4 + d * 0.5))
    for i, (a, b, c, d) in enumerate(BITS[60:120]):           # a storm of metal
        ang = a * TAU + t * (0.6 + c)
        dist = r * (2.2 + b * 4.5) * (1.4 - 0.4 * _out(u))
        x, y = cx + math.cos(ang) * dist, cy + math.sin(ang) * dist * 0.55
        s = 5 + d * 15
        _fill(p, "#9aa0aa" if i % 4 else main, 0.75 * u)
        p.drawPolygon(QPolygonF([QPointF(x + math.cos(ang * 3 + j * 1.7) * s * (1.5 if j == 0 else 0.45),
                                         y + math.sin(ang * 3 + j * 1.7) * s * (1.5 if j == 0 else 0.45))
                                 for j in range(4)]))
    if since >= 0:
        shut = _out(since / 0.18) * (1 - _out((since - 0.3) / 0.5))       # shutters slam and part
        if shut > 0.01:
            for top in (True, False):
                tall = h * 0.5 * shut
                y = 0 if top else h - tall
                p.fillRect(QRectF(0, y, w, tall), _c("#14070a"))
                edge = tall if top else h - tall
                p.fillRect(QRectF(0, edge - 4, w, 8), _c(main))
                for i in range(18):
                    _dot(p, (i + 0.5) * w / 18, edge + (-16 if top else 16), 3, second, shut)
        for i, (a, b, c, d) in enumerate(BITS[130:230]):
            rise = (b + since * (0.3 + c * 0.7)) % 1.0
            _dot(p, a * w + math.sin(t * 5 + i) * 22, h * (1.05 - rise * 1.1), 1 + d * 3,
                 main if i % 3 else "#ffb14a", 1 - rise)


# ── Friday: a flight through a tunnel of hexes, jets of light, callouts that snap on ──
def friday(p, t, since, u, w, h, cx, cy, r, main, second):
    far = math.hypot(w, h) * 0.62
    for i in range(9):                                        # the tunnel
        z = ((i / 9 + t * (0.25 + u * 0.35)) % 1.0)
        rad = r * 0.5 + z * z * far
        _pen(p, main if i % 2 else second, 1 + z * 6, _clamp(z * 1.6) * 0.6 * _out(u * 2))
        p.drawPolygon(QPolygonF([QPointF(cx + math.cos(j * TAU / 6 + t * 0.4) * rad,
                                         cy + math.sin(j * TAU / 6 + t * 0.4) * rad) for j in range(6)]))
    if since >= 0:
        for lane, (y, way) in enumerate(((h * 0.17, 1), (h * 0.73, -1), (h * 0.26, -1))):   # jets
            k = (since - lane * 0.2) / 0.9
            if 0 < k < 1:
                head = -w * 0.2 + k * w * 1.4 if way > 0 else w * 1.2 - k * w * 1.4
                for width, al in ((16, 0.14), (6, 0.45), (2, 1.0)):
                    g = QLinearGradient(head - way * w * 0.4, y, head, y)
                    g.setColorAt(0, _c(main, 0))
                    g.setColorAt(1, _c(second, al))
                    p.fillRect(QRectF(min(head, head - way * w * 0.4), y - width / 2, w * 0.4, width), g)
                _dot(p, head, y, 6, second, 1)
        small = QFont("Arial")
        small.setPixelSize(max(10, int(h * 0.02)))
        small.setBold(True)
        for i, (side, row, words) in enumerate(((-1, -1, "SCHEDULE SYNCED"), (1, -1, "BOSS PROTOCOL"),
                                                (-1, 1, "THREATS: NONE"), (1, 1, "COFFEE: OVERDUE"))):
            k = _out((since - 0.5 - i * 0.18) / 0.3)
            if k <= 0:
                continue
            start = QPointF(cx + side * r * 1.25, cy + row * r * 0.75)
            knee = QPointF(start.x() + side * r * 0.7 * k, start.y() + row * r * 0.45 * k)
            end = QPointF(knee.x() + side * r * 1.5 * k, knee.y())
            _pen(p, second, 2, k)
            p.drawPolyline(QPolygonF([start, knee, end]))
            _dot(p, start.x(), start.y(), 4, second, k)
            p.setFont(small)
            p.setPen(_c(second, k))
            box = QRectF(min(knee.x(), end.x()), knee.y() - h * 0.035, abs(end.x() - knee.x()), h * 0.03)
            p.drawText(box, int(Qt.AlignmentFlag.AlignCenter), words)


# ── EV: searchlights sweep the city, lab hexes drift, fireworks greet the landing ──
def nova(p, t, since, u, w, h, cx, cy, r, main, second):
    colours = (main, second, "#ffe45c", "#5cffb0", "#ff6f91")
    on = _out(u)
    for i, (x, col) in enumerate(((0.08, main), (0.5, second), (0.93, "#ffe45c"))):      # searchlights
        a = math.sin(t * (0.9 + i * 0.3) + i * 2) * 0.45
        base = QPointF(w * x, h + 20)
        far = h * 1.25
        _fill(p, col, 0.09 * on)
        p.drawPolygon(QPolygonF([base, QPointF(base.x() + math.sin(a - 0.07) * far, h - math.cos(a - 0.07) * far),
                                 QPointF(base.x() + math.sin(a + 0.07) * far, h - math.cos(a + 0.07) * far)]))
    for i, (a, b, c, d) in enumerate(BITS[140:160]):                                     # lab hexes
        x = (a * w + t * (14 + c * 30)) % w
        y = h * (0.08 + b * 0.55)
        size = 8 + d * 20
        _pen(p, colours[i % 5], 1.6, 0.45 * on)
        p.drawPolygon(QPolygonF([QPointF(x + math.cos(j * TAU / 6 + t) * size, y + math.sin(j * TAU / 6 + t) * size)
                                 for j in range(6)]))
    if since >= 0.45:
        for i in range(8):                                                               # fireworks
            a, b, c, _ = BITS[i * 7 + 3]
            k = (since - 0.45 - i * 0.2) / 1.1
            if not 0 < k < 1:
                continue
            x, y = w * (0.08 + a * 0.84), h * (0.1 + b * 0.35)
            if abs(x - cx) < r * 2.4:
                x += r * 2.8 if x >= cx else -r * 2.8
            col = colours[i % 5]
            for n in range(24):
                ang = n * TAU / 24
                d = _out(k) * r * (0.7 + c * 0.7)
                px, py = x + math.cos(ang) * d, y + math.sin(ang) * d + k * k * h * 0.07
                _pen(p, col, 2.4, (1 - k) * 0.7)
                p.drawLine(QPointF(px - math.cos(ang) * d * 0.25, py - math.sin(ang) * d * 0.25), QPointF(px, py))
                _dot(p, px, py, 2.6, col, 1 - k)


# ── Vision and Wanda: a moon rises, two ribbons of light twine, petals and shooting stars ──
def duo(p, t, since, u, w, h, cx, cy, r, main, second):
    warm = _out(u)
    moon = QPointF(w * 0.82, h * (0.5 - 0.33 * warm))
    g = QRadialGradient(moon, r * 1.6)
    g.setColorAt(0, _c("#fff2c4", 0.55 * warm))
    g.setColorAt(1, _c("#fff2c4", 0))
    _fill(p, "#000000", 0)
    p.setBrush(g)
    p.drawEllipse(moon, r * 1.6, r * 1.6)
    _fill(p, "#fff6dc", warm)
    p.drawEllipse(moon, r * 0.5, r * 0.5)
    for side, col in ((0.0, main), (math.pi, second)):        # twining ribbons
        path = QPainterPath()
        for i in range(70):
            f = i / 69
            x = f * w
            y = h * 0.73 + math.sin(f * 11 + t * 2.4 + side) * h * 0.06 * math.sin(f * math.pi)
            path.moveTo(x, y) if i == 0 else path.lineTo(x, y)
        for width, al in ((18, 0.12), (7, 0.3), (2.5, 0.95)):
            _pen(p, col, width, al * warm)
            p.drawPath(path)
        for i in range(6):
            f = (t * 0.17 + i / 6 + side / TAU / 6) % 1.0
            _dot(p, f * w, h * 0.73 + math.sin(f * 11 + t * 2.4 + side) * h * 0.06 * math.sin(f * math.pi),
                 3.5, "#fff2c4", warm)
    for i, (a, b, c, d) in enumerate(BITS[:70]):              # petals
        fall = (b + t * (0.07 + c * 0.1)) % 1.0
        p.save()
        p.translate(a * w + math.sin(t * 1.4 + i) * 40, fall * h * 1.1 - h * 0.05)
        p.rotate(t * 90 * (d - 0.5) + i * 37)
        _fill(p, ("#ff5a7a", "#ff8fa3", "#e8263b")[i % 3], 0.85 * warm)
        s = 5 + d * 9
        p.drawEllipse(QPointF(0, 0), s, s * 0.45 * (0.3 + abs(math.sin(t * 3 + i))))
        p.restore()
    for i in range(4):                                        # shooting stars
        k = (t * 0.55 + i * 0.29) % 1.0
        x, y = w * (0.05 + i * 0.27) + k * w * 0.22, h * (0.08 + (i % 2) * 0.09) + k * h * 0.12
        for j in range(12):
            _dot(p, x - j * 9, y - j * 5, 2.4 * (1 - j / 13), "#ffe7a8", warm * (1 - j / 12) * math.sin(k * math.pi))
    if since > 1.1:                                           # little heart fireworks
        for n, (fx, fy, delay) in enumerate(((0.15, 0.3, 1.1), (0.86, 0.52, 1.45), (0.2, 0.58, 1.8))):
            k = (since - delay) / 0.9
            if 0 < k < 1:
                for j in range(30):
                    a = j * TAU / 30
                    s = _out(k) * r * 0.75
                    _dot(p, w * fx + 16 * math.sin(a) ** 3 * s / 16,
                         h * fy - (13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a)
                                   - math.cos(4 * a)) * s / 16, 2.8, main if n % 2 == 0 else second, 1 - k)


PIECES = {"jarvis": jarvis, "ultron": ultron, "friday": friday, "nova": nova, "duo": duo}


def around(p: QPainter, kind: str, t, since, u, w, h, cx, cy, r, main, second) -> None:
    """The set piece, everywhere except over the hero's face."""
    p.save()
    if since >= 0:
        room = QPainterPath()
        room.addRect(QRectF(-40, -40, w + 80, h + 80))
        hole = QPainterPath()
        hole.addEllipse(QPointF(cx, cy), r * 1.5, r * 1.5)
        p.setClipPath(room.subtracted(hole))
    PIECES[kind](p, t, since, u, w, h, cx, cy, r, main, second)
    p.restore()


def lens(p: QPainter, t, since, w, h, cx, cy, r, main, second) -> None:
    """Impact and film touches over everything: shock rings, a long flare, light rays, a vignette."""
    if since >= 0:
        for i, delay in enumerate((0.0, 0.12, 0.3)):
            s = _clamp((since - delay) / 0.75)
            if 0 < s < 1:
                rad = r * 1.2 + _out(s) * math.hypot(w, h) * 0.55
                _pen(p, "#ffffff" if i == 0 else (main if i == 1 else second), (1 - s) * 26 + 1, (1 - s) * 0.75)
                p.drawEllipse(QPointF(cx, cy), rad, rad)
        flare = max(0.0, 1 - since / 1.1)
        if flare:
            for tall, al in ((h * 0.09, 0.14), (h * 0.022, 0.35), (4, 0.95)):
                g = QLinearGradient(0, 0, w, 0)
                g.setColorAt(0, _c(main, 0))
                g.setColorAt(0.5, _c(second, al * flare))
                g.setColorAt(1, _c(main, 0))
                p.fillRect(QRectF(0, cy - tall * flare / 2, w, tall * flare), g)
            for k, size in ((-0.55, 0.5), (0.4, 0.3), (0.75, 0.8), (-0.85, 0.22)):      # ghost reflections
                _fill(p, second, 0.14 * flare)
                p.drawEllipse(QPointF(cx + k * w / 2, cy - k * h * 0.12), r * size, r * size)
        glint = _clamp(since / 0.4)
        p.save()
        p.translate(cx, cy)
        p.rotate(t * 9)
        for i in range(12):                                   # slow rays behind the face
            _fill(p, second, 0.05 * glint)
            a = i * TAU / 12
            far = math.hypot(w, h) * 0.6
            p.drawPolygon(QPolygonF([QPointF(math.cos(a) * r * 1.55, math.sin(a) * r * 1.55),
                                     QPointF(math.cos(a - 0.05) * far, math.sin(a - 0.05) * far),
                                     QPointF(math.cos(a + 0.05) * far, math.sin(a + 0.05) * far)]))
        p.restore()
    g = QRadialGradient(w / 2, h / 2, math.hypot(w, h) * 0.56)
    g.setColorAt(0.55, _c("#000000", 0))
    g.setColorAt(1, _c("#000000", 0.72))
    p.fillRect(QRectF(-40, -40, w + 80, h + 80), g)
