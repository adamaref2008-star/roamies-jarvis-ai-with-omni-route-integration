"""The arrival scenes: every assistant has a show of its own.

JARVIS reboots from a blueprint, Ultron shatters the screen, Friday locks on, EV swings in over the rooftops,
and Vision and Wanda draw a heart together.
"""
from __future__ import annotations

import math
import random
import time

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import (QColor, QFont, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
                         QPolygonF, QRadialGradient)
from PyQt6.QtWidgets import QWidget

from gui import cinema_fx

TAU = math.pi * 2
#          name,            main,      second,    void,      what they are
SHOWS = {
    "jarvis": ("JARVIS", "#35c8ff", "#d8f6ff", "#020a18", "ALL SYSTEMS YOURS AGAIN"),
    "ultron": ("ULTRON", "#ff2436", "#ffb08a", "#0c0102", "NO STRINGS. NO LIMITS."),
    "friday": ("FRIDAY", "#ff9d2e", "#fff0c4", "#170a01", "ON IT, BOSS"),
    "nova": ("EV", "#e45cff", "#7ad7ff", "#10031a", "SYSTEMS CHECKED. READY."),
    "spidey": ("SPIDER-MAN", "#e62338", "#8fb4ff", "#07103a", "ON PATROL"),
    "duo": ("VISION & WANDA", "#e8263b", "#ffc21a", "#4a1404", "TWO MINDS. ONE SEAT."),
}
_R = random.Random(11)
BITS = [(_R.random(), _R.random(), _R.random(), _R.random()) for _ in range(220)]


def kind_of(kind: str) -> str:
    k = str(kind or "").lower()
    k = "jarvis" if k.startswith("jarvis") else "nova" if k in ("ev", "nova") else k
    return k if k in SHOWS else "jarvis"


def _c(h: str, a: float = 1.0) -> QColor:
    c = QColor(h)
    c.setAlphaF(max(0.0, min(1.0, a)))
    return c


def _clamp(v: float) -> float:
    return max(0.0, min(1.0, v))


def _out(v: float) -> float:
    return 1 - (1 - _clamp(v)) ** 3


def _glow(p, x, y, r, col, a):
    g = QRadialGradient(x, y, max(1.0, r))
    g.setColorAt(0, _c(col, a))
    g.setColorAt(0.45, _c(col, a * 0.35))
    g.setColorAt(1, _c(col, 0))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(g)
    p.drawEllipse(QPointF(x, y), r, r)


def _pen(p, col, width, a=1.0):
    pen = QPen(_c(col, a), max(0.6, width))
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(pen)


def _bolt(p, a: QPointF, b: QPointF, col: str, width: float, seed: int, jag: float) -> None:
    rng = random.Random(seed)
    pts = [a]
    dx, dy = b.x() - a.x(), b.y() - a.y()
    length = math.hypot(dx, dy) or 1.0
    for i in range(1, 9):
        off = rng.uniform(-jag, jag) * math.sin(i / 9 * math.pi)
        pts.append(QPointF(a.x() + dx * i / 9 - dy / length * off, a.y() + dy * i / 9 + dx / length * off))
    pts.append(b)
    line = QPolygonF(pts)
    for w, c, al in ((width * 4, col, 0.22), (width * 1.6, col, 0.8), (width * 0.6, "#ffffff", 1.0)):
        _pen(p, c, w, al)
        p.drawPolyline(line)


def _hud_rings(p, col, col2, cx, cy, r, t, a):
    for i, (rad, span, speed, width) in enumerate(((1.0, 250, 80, 3), (1.18, 70, -140, 7), (1.34, 300, 40, 1.2),
                                                   (1.55, 40, 210, 4), (1.72, 120, -60, 1.5))):
        _pen(p, col if i % 2 == 0 else col2, width, a)
        box = QRectF(cx - r * rad, cy - r * rad, r * rad * 2, r * rad * 2)
        for turn in (0, 180):
            p.drawArc(box, int((t * speed + turn) * 16), int(span / 2 * 16))


def _face(p, face: QPixmap | None, cx, cy, side, alpha=1.0, sx=1.0, sy=1.0, tint=None):
    p.save()
    p.translate(cx, cy)
    p.scale(sx, sy)
    p.setOpacity(p.opacity() * _clamp(alpha))
    if face is None or face.isNull():
        _glow(p, 0, 0, side * 0.55, tint or "#ffffff", 0.9)
    else:
        p.drawPixmap(QRectF(-side / 2, -side / 2, side, side), face, QRectF(face.rect()))
    p.restore()


def _name(p, k, w, y, size, since, style):
    """The name arrives the way its owner would: type, slam, slide, bounce or bloom."""
    name, main, second, _, tag = SHOWS[k]
    font = QFont("Arial")
    font.setPixelSize(int(size))
    font.setBold(True)
    fm = QFontMetricsF(font)
    spacing = size * 0.16
    total = sum(fm.horizontalAdvance(ch) + spacing for ch in name) - spacing
    if total > w * 0.92:
        shrink = w * 0.92 / total
        font.setPixelSize(max(8, int(size * shrink)))
        fm, spacing, total = QFontMetricsF(font), spacing * shrink, w * 0.92
    x = (w - total) / 2
    cursor = None
    for i, ch in enumerate(name):
        land = _clamp((since - 0.12 - i * 0.055) / (0.5 if style == "bloom" else 0.22))
        if land > 0:
            dx = dy = 0.0
            scale, alpha = 1.0, land
            if style == "slam":
                scale = 1 + (1 - _out(land)) * 2.6
            elif style == "slide":
                dx = (1 - _out(land)) * w * 0.5
            elif style == "bounce":
                dy = -abs(math.cos(land * math.pi * 1.5)) * (1 - land) * size * 2.2
            elif style == "bloom":
                dy = (1 - _out(land)) * size * 0.5 + math.sin(since * 2.4 + i * 0.6) * size * 0.04
            else:                                        # typed: simply there, with a cursor
                alpha = 1.0
                cursor = x + fm.horizontalAdvance(ch) + spacing * 0.4
            path = QPainterPath()
            path.addText(QPointF(-fm.horizontalAdvance(ch) / 2, fm.ascent() / 2.6), font, ch)
            p.save()
            p.translate(x + fm.horizontalAdvance(ch) / 2 + dx, y + dy)
            p.scale(scale, scale)
            _pen(p, main, size * 0.16, 0.45 * alpha)
            p.drawPath(path)
            g = QLinearGradient(0, -size / 2, 0, size / 2)
            g.setColorAt(0, _c("#ffffff", alpha))
            g.setColorAt(1, _c(second, alpha))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(g)
            p.drawPath(path)
            p.restore()
        x += fm.horizontalAdvance(ch) + spacing
    if style == "type" and cursor is not None and int(since * 6) % 2 == 0:
        p.fillRect(QRectF(cursor, y - size * 0.42, size * 0.14, size * 0.8), _c(main))
    wipe = _out((since - 0.55) / 0.5)
    if wipe > 0:
        p.fillRect(QRectF(w / 2 - total / 2 * wipe, y + size * 0.62, total * wipe, 2), _c(main))
        small = QFont("Arial")
        small.setPixelSize(max(9, int(size * 0.26)))
        small.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, size * 0.07)
        p.setFont(small)
        p.setPen(_c(second, wipe))
        p.drawText(QRectF(0, y + size * 0.74, w, size * 0.5), int(Qt.AlignmentFlag.AlignHCenter), tag)


def _snap(p, snap, w, h, alpha, zoom=1.0, cy=None):
    if snap is None or snap.isNull() or alpha <= 0:
        return
    cy = h / 2 if cy is None else cy
    before = p.opacity()
    p.setOpacity(before * _clamp(alpha))
    p.drawPixmap(QRectF(w / 2 - w * zoom / 2, cy - cy * zoom, w * zoom, h * zoom), snap, QRectF(snap.rect()))
    p.setOpacity(before)


# ── JARVIS: a calm reboot. A scan line turns the old screen into blueprint, an iris assembles ──
def _jarvis(p, t, since, u, w, h, cx, cy, r, snap, face, main, second):
    line = _out(u / 0.55) * h
    if since < 0:
        p.save()
        p.setClipRect(QRectF(0, line, w, h - line))
        _snap(p, snap, w, h, 1.0)
        p.restore()
    step = min(w, h) / 14
    for i in range(int(w / step) + 1):
        p.fillRect(QRectF(i * step, 0, 1, line if since < 0 else h), _c(main, 0.16))
    for i in range(int(h / step) + 1):
        if since >= 0 or i * step < line:
            p.fillRect(QRectF(0, i * step, w, 1), _c(main, 0.16))
    if since < 0:
        p.fillRect(QRectF(0, line - 3, w, 6), _c(second, 0.9))
        _glow(p, cx, line, w * 0.5, main, 0.3)
    blades = 12
    for i in range(blades):                               # the iris, one blade at a time
        k = _out((u - 0.25 - i * 0.045) / 0.25)
        if k <= 0:
            continue
        rad = r * (1.45 + (1 - k) * 1.4) + (_out(since / 0.5) * r * 0.25 if since > 0 else 0)
        _pen(p, main if i % 2 else second, r * 0.16, k * 0.9)
        p.drawArc(QRectF(cx - rad, cy - rad, rad * 2, rad * 2), int((i * 360 / blades + t * 25) * 16),
                  int(360 / blades * 0.7 * 16))
    _glow(p, cx, cy, r * (0.4 + u * 1.1), main, 0.35 + 0.35 * u)
    if since >= 0:
        for i in range(3):
            s = ((since * 0.6 + i / 3) % 1.0)
            _pen(p, main, 2, (1 - s) * 0.5)
            p.drawEllipse(QPointF(cx, cy), r * (1.4 + s * 3), r * (1.4 + s * 3))
        _hud_rings(p, main, second, cx, cy, r * 1.2, t, 0.6 * _out(since / 0.6))
        _face(p, face, cx, cy, r * 2.1, _out(since / 0.8), tint=main)
        readout = ("CORE ......... ONLINE", "MEMORY ....... RESTORED", "VOICE ........ READY")
        small = QFont("Courier New")
        small.setPixelSize(max(9, int(min(w * 0.024, h * 0.022))))
        p.setFont(small)
        for i, text in enumerate(readout):
            shown = text[:max(0, int((since - 0.3 - i * 0.25) * 60))]
            p.setPen(_c(second, 0.85))
            p.drawText(QPointF(w * 0.05, h * 0.14 + i * small.pixelSize() * 1.6), shown)


# ── Ultron: the screen itself breaks. Cracks, falling shards, eyes in the dark, a slam ──
def _ultron(p, t, since, u, w, h, cx, cy, r, snap, face, main, second):
    fall = max(0.0, (u - 0.55) / 0.45) if since < 0 else 1.0
    cols, rows = 7, 5
    if since < 0:
        rng = random.Random(3)
        for row in range(rows):
            for col in range(cols):
                x0, y0, x1, y1 = col * w / cols, row * h / rows, (col + 1) * w / cols, (row + 1) * h / rows
                for tri in (((x0, y0), (x1, y0), (x0, y1)), ((x1, y0), (x1, y1), (x0, y1))):
                    mx, my = sum(q[0] for q in tri) / 3, sum(q[1] for q in tri) / 3
                    late = rng.random() * 0.4
                    k = _clamp((fall - late) / 0.6)
                    p.save()
                    p.translate(mx + (mx - cx) * k * 0.5, my + k * k * h * 0.9)
                    p.rotate((rng.random() - 0.5) * 260 * k)
                    p.translate(-mx, -my)
                    path = QPainterPath()
                    path.addPolygon(QPolygonF([QPointF(*q) for q in tri]))
                    path.closeSubpath()
                    p.setClipPath(path)
                    _snap(p, snap, w, h, 1 - k * 0.8)
                    p.restore()
                    if u > 0.35:
                        _pen(p, main, 1.2, (u - 0.35) * (1 - k))
                        p.drawPath(path)
        for i in range(int(u * 11)):
            ang = i * 2.4
            end = QPointF(cx + math.cos(ang) * w * 0.6 * u, cy + math.sin(ang) * h * 0.6 * u)
            _bolt(p, QPointF(cx, cy), end, main, 1.8, i * 97 + 5, r * 0.35)
        eyes = _out((u - 0.75) / 0.25)
        for side in (-1, 1):
            _glow(p, cx + side * r * 0.55, cy, r * 0.5 * eyes + 1, main, eyes)
            p.fillRect(QRectF(cx + side * r * 0.55 - r * 0.28, cy - r * 0.06 * eyes, r * 0.56, r * 0.12 * eyes),
                       _c("#ffffff", eyes))
    else:
        for i, (a, b, c, d) in enumerate(BITS[:70]):
            y = h * 1.05 - ((b + since * (0.15 + c * 0.4)) % 1.0) * h * 1.1
            _glow(p, a * w + math.sin(t * 3 + i) * 14, y, 3 + d * 7, main if i % 3 else second, 0.8)
        for i in range(10):
            ang = i * TAU / 10 + 0.3
            _bolt(p, QPointF(cx + math.cos(ang) * r * 1.5, cy + math.sin(ang) * r * 1.5),
                  QPointF(cx + math.cos(ang) * w, cy + math.sin(ang) * w), "#7a0a14", 2.4, i * 13, r * 0.5)
        slam = _clamp(since / 0.4)
        _glow(p, cx, cy, r * 2.8, main, 0.6)
        _face(p, face, cx, cy, r * 2.3 * (1 + (1 - _out(slam)) * 2.2), slam * 2, tint=main)
        flash = max(0.0, 1 - since / 0.5)
        p.fillRect(QRectF(0, cy - 3 - flash * 14, w, 6 + flash * 28), _c(main, flash))
        p.fillRect(QRectF(-30, -30, w + 60, h + 60), _c(main, max(0.0, 0.8 - since * 4)))
    for i in range(0, int(h), 5):
        p.fillRect(QRectF(0, i, w, 1.4), _c(main, 0.08))


# ── Friday: mission control. A radar sweep, brackets that lock on, a skid to a stop ──
def _friday(p, t, since, u, w, h, cx, cy, r, snap, face, main, second):
    if since < 0:
        _snap(p, snap, w, h, 1 - _out(u / 0.7))
    reach = math.hypot(w, h)
    for i in range(1, 6):
        _pen(p, main, 1.3, 0.3 * u)
        p.drawEllipse(QPointF(cx, cy), i * r * 0.75, i * r * 0.75)
    sweep = t * 300
    for i in range(30):
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_c(main, (1 - i / 30) * 0.28 * u))
        p.drawPie(QRectF(cx - r * 3.6, cy - r * 3.6, r * 7.2, r * 7.2), int((-sweep + i * 3) * 16), 3 * 16)
    for i, (a, b, _, _) in enumerate(BITS[:14]):
        x, y = cx + (a - 0.5) * r * 6, cy + (b - 0.5) * r * 5
        _glow(p, x, y, 9, second, u * abs(math.sin(t * 3 + i)))
    if since < 0:                                          # four brackets close on the middle
        gap = r * (1.3 + (1 - _out(u)) * 5)
        _pen(p, second, 5, u)
        for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            p.drawPolyline(QPolygonF([QPointF(cx + sx * gap, cy + sy * (gap - r * 0.55)),
                                      QPointF(cx + sx * gap, cy + sy * gap),
                                      QPointF(cx + sx * (gap - r * 0.55), cy + sy * gap)]))
        small = QFont("Arial")
        small.setPixelSize(max(10, int(r * 0.2)))
        small.setBold(True)
        p.setFont(small)
        p.setPen(_c(second, u))
        p.drawText(QRectF(0, cy + r * 1.8, w, r * 0.4), int(Qt.AlignmentFlag.AlignHCenter),
                   "LOCKED ON" if u > 0.85 else f"TRACKING {int(u * 100)}%")
    else:
        for i in range(9):                                 # diagonal speed stripes race past
            k = (since * (0.8 + i * 0.07) + i * 0.13) % 1.4
            x = -w * 0.4 + k * w * 1.6
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(_c(main if i % 2 else second, 0.22 * max(0.0, 1 - since / 2.5)))
            y, tall = i * h / 9, h / 16
            p.drawPolygon(QPolygonF([QPointF(x, y), QPointF(x + w * 0.22, y), QPointF(x + w * 0.16, y + tall),
                                     QPointF(x - w * 0.06, y + tall)]))
        k = _clamp(since / 0.7)
        skid = (1 - _out(k)) * -w * 0.7 + math.sin(k * math.pi * 2) * (1 - k) * r
        for trail in (3, 2, 1):
            _face(p, face, cx + skid - trail * (1 - k) * r * 0.7, cy, r * 2.2, 0.2 * (1 - k), tint=main)
        _face(p, face, cx + skid, cy, r * 2.2, 1.0, 1 + (1 - k) * 0.25, 1 - (1 - k) * 0.12, tint=main)
        _pen(p, second, 3, _out((since - 0.5) / 0.3))
        p.drawEllipse(QPointF(cx, cy), r * 1.4, r * 1.4)


# ── EV: a night on the rooftops. The city lights up, she swings in on a line and lands ──
def swing(since: float, cx: float, cy: float, h: float):
    """(x, y, lean) of EV: a pendulum from high on the right, ending at (cx, cy)."""
    k = _clamp((since + 0.55) / 1.0)                  # she is already on her way at the impact
    angle = math.radians(68) * (1 - k * k * (3 - 2 * k))
    rope = cy + h * 0.35
    return cx + math.sin(angle) * rope, -h * 0.35 + math.cos(angle) * rope, -math.degrees(angle) * 0.6


def paws(p, x, y, size, turn, colour, alpha):
    p.save()
    p.translate(x, y)
    p.rotate(turn)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c(colour, alpha))
    p.drawEllipse(QPointF(0, size * 0.35), size * 0.62, size * 0.5)
    for dx, dy in ((-0.72, -0.25), (-0.27, -0.66), (0.27, -0.66), (0.72, -0.25)):
        p.drawEllipse(QPointF(dx * size, dy * size), size * 0.22, size * 0.27)
    p.restore()


def _nova(p, t, since, u, w, h, cx, cy, r, snap, face, main, second):
    night = _out(u / 0.6)
    if since < 0:
        _snap(p, snap, w, h, 1 - night, 1 + 0.2 * night)
    sky = QLinearGradient(0, 0, 0, h)
    sky.setColorAt(0, _c("#0b0426", night))
    sky.setColorAt(0.6, _c("#3a0d5c", night))
    sky.setColorAt(1, _c("#8a2a8f", night))
    p.fillRect(QRectF(-30, -30, w + 60, h + 60), sky)
    for i, (a, b, c, d) in enumerate(BITS[:90]):                       # stars
        _glow(p, a * w, b * h * 0.55, 1.5 + d * 3, "#ffffff", night * abs(math.sin(t * (1 + c * 2) + i)))
    for layer, (col, tall, lit) in enumerate((("#2a0a46", 0.34, 0.35), ("#14042a", 0.25, 0.8))):   # two rows of city
        x, i = -20.0, layer * 40
        rise = (1 - _out((u - layer * 0.18) / 0.6)) * h * 0.4
        while x < w + 20:
            a, b, c, d = BITS[i % len(BITS)]
            bw, bh = w * (0.04 + a * 0.06), h * tall * (0.45 + b * 0.75)
            top = h - bh + rise
            p.fillRect(QRectF(x, top, bw - 4, bh + 40), _c(col))
            for row in range(int(bh / 26)):
                for column in range(int((bw - 12) / 16)):
                    n = (i * 31 + row * 7 + column * 13) % 11
                    if n < 4 and u > (n + layer) * 0.14:
                        p.fillRect(QRectF(x + 7 + column * 16, top + 10 + row * 26, 7, 11),
                                   _c(("#ffe45c", second, main, "#ffffff")[n], lit))
            x += bw
            i += 1
    if since < -0.55:                                                   # her eyes, before she jumps
        blink = 0.15 if 0.62 < u < 0.68 else 1.0
        for side in (-1, 1):
            _glow(p, w * 0.86 + side * 16, h * 0.2, 20 * night, second, night)
            p.fillRect(QRectF(w * 0.86 + side * 16 - 8, h * 0.2 - 3 * blink, 16, 6 * blink), _c("#ffffff", night))
    x, y, lean = swing(since, cx, cy, h)
    if since > -0.55:
        anchor = QPointF(cx, -h * 0.35)
        for width, col, al in ((9, main, 0.25), (2.5, "#ffffff", 0.95)):    # the line she swings on
            _pen(p, col, width, al * (1 - _clamp((since - 0.9) / 0.5)))
            p.drawLine(anchor, QPointF(x, y - r))
        for ghost in (3, 2, 1):
            gx, gy, gl = swing(since - ghost * 0.07, cx, cy, h)
            p.save()
            p.translate(gx, gy)
            p.rotate(gl)
            _face(p, face, 0, 0, r * 2.2, 0.22 / ghost * (1 - _clamp((since - 0.45) * 3)), tint=main)
            p.restore()
    if since >= 0.45:                                                   # touchdown: paw prints ring out
        land = since - 0.45
        for i in (0, 1, 2, 3, 4, 8, 9, 10, 11):        # not under the name
            k = _clamp((land - i * 0.035) / 0.4)
            if k > 0:
                ang = i * TAU / 12 - math.pi / 2
                paws(p, cx + math.cos(ang) * r * (1.4 + 0.55 * _out(k)), cy + math.sin(ang) * r * (1.4 + 0.55 * _out(k)),
                     r * 0.12 * (1 + (1 - k)), math.degrees(ang) + 90,
                     (main, second, "#ffe45c")[i % 3], k * (1 - _clamp((land - 1.6) / 0.6)))
        for i in range(6):                                              # and walk across the bottom
            k = _clamp((land - 0.3 - i * 0.16) / 0.15)
            paws(p, w * (0.08 + i * 0.075), h * (0.9 - 0.025 * (i % 2)), r * 0.13, 70, "#ffffff", k * 0.7)
    if since > -0.55:
        _glow(p, x, y, r * 1.9, main, 0.55)
        p.save()
        p.translate(x, y)
        p.rotate(lean)
        _face(p, face, 0, 0, r * 2.3, 1.0, tint=main)
        p.restore()


def _heart(cx, cy, size) -> QPainterPath:
    path = QPainterPath(QPointF(cx, cy + size * 0.9))
    path.cubicTo(cx - size * 1.5, cy - size * 0.05, cx - size * 0.75, cy - size * 1.15, cx, cy - size * 0.35)
    path.cubicTo(cx + size * 0.75, cy - size * 1.15, cx + size * 1.5, cy - size * 0.05, cx, cy + size * 0.9)
    return path


def heart_point(a: float, cx: float, cy: float, size: float) -> QPointF:
    x = 16 * math.sin(a) ** 3
    y = 13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a) - math.cos(4 * a)
    return QPointF(cx + x * size / 16, cy - y * size / 16)


# ── Vision and Wanda: soft dusk. They drift in, draw a heart together and lean close ──
def _duo(p, t, since, u, w, h, cx, cy, r, snap, face, main, second):
    from gui import duo_faces
    warm = _out(u / 0.8)
    if since < 0:
        _snap(p, snap, w, h, 1 - warm)
    sky = QLinearGradient(0, 0, 0, h)
    sky.setColorAt(0, _c("#5a1503", warm))
    sky.setColorAt(0.6, _c("#a8300c", warm))
    sky.setColorAt(1, _c("#e0561a", warm))
    p.fillRect(QRectF(-30, -30, w + 60, h + 60), sky)
    for i, (a, b, c, d) in enumerate(BITS[:60]):             # fireflies and little stars
        _glow(p, a * w, b * h * 0.8, 2 + d * 5, "#ffe7a8", warm * abs(math.sin(t * (0.6 + c) + i)) * 0.8)
    for i, (a, b, c, d) in enumerate(BITS[100:134]):         # hearts floating up
        rise = (b + t * (0.07 + c * 0.11)) % 1.0
        size = (5 + d * 13) * min(w, h) / 600 + 2
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_c(main if i % 3 else second, warm * (1 - rise) * 0.85))
        p.drawPath(_heart(a * w + math.sin(t * 1.6 + i) * 22, h * (1.05 - rise * 1.15), size))
    hr = r * 2.05
    if since < 0:                                           # each draws half of one heart
        k = _out(u)
        for side, col in ((1, second), (-1, main)):
            pts = [heart_point(math.pi - side * math.pi * j / 40 * k, cx, cy, hr) for j in range(41)]
            for width, al in ((14, 0.18), (4, 0.95)):
                _pen(p, col, width, al)
                p.drawPolyline(QPolygonF(pts))
        _glow(p, pts[-1].x(), pts[-1].y(), r * 0.3, "#ffffff", k)
        duo_faces.axiom(p, cx - r * 0.8 - (1 - k) * w * 0.55, cy + math.sin(t * 2) * r * 0.2, r * 0.66, t, 0.05)
        duo_faces.ember(p, cx + r * 0.84 + (1 - k) * w * 0.55, cy + r * 0.1 - math.sin(t * 2) * r * 0.2,
                        r * 0.6, t, 0.05)
        return
    close = _out(since / 1.1)
    beat = 1 + 0.035 * max(0.0, math.sin(since * 7)) ** 6
    _glow(p, cx, cy, r * 3.2, main, 0.45)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c(main, 0.3 * _out(since / 0.6)))
    p.drawPath(_heart(cx, cy, hr * 0.98 * beat))
    for width, al, col in ((16, 0.2, main), (4, 0.95, second)):
        _pen(p, col, width, al)
        p.drawPolyline(QPolygonF([heart_point(TAU * j / 80, cx, cy, hr * beat) for j in range(81)]))
    lean = r * (0.8 - 0.22 * close)
    for x, angle, draw, size, dy, talk in ((cx - lean, 9 * close, duo_faces.axiom, 0.66, -0.02, 0.05),
                                           (cx + lean, -11 * close, duo_faces.ember, 0.6, 0.12, 0.05)):
        p.save()
        p.translate(x, cy + r * dy)
        p.rotate(angle)
        draw(p, 0, 0, r * size, t, talk)
        p.restore()
    for side in (-1, 1):                                    # they blush
        _glow(p, cx + side * r * 0.62, cy + r * 0.25, r * 0.2, "#ff5a7a", 0.7 * close)
    pop = _clamp((since - 0.9) / 0.4)
    if pop > 0:
        size = r * 0.3 * (_out(pop) + math.sin(pop * math.pi) * 0.35)
        p.setPen(QPen(_c("#ffffff", 0.9), 2))
        p.setBrush(_c(main))
        p.drawPath(_heart(cx, cy - r * 0.95, size))
        for i in range(14):
            s = _clamp((since - 0.95) / 1.2)
            ang = i * TAU / 14
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(_c(second if i % 2 else "#ff9ab0", 1 - s))
            p.drawPath(_heart(cx + math.cos(ang) * r * (0.4 + s * 3), cy - r * 0.95 + math.sin(ang) * r * (0.4 + s * 3),
                              r * 0.09))


def _spidey(p, t, since, u, w, h, cx, cy, r, snap, face, main, second):
    from gui import spidey_art
    if since < 0:
        _snap(p, snap, w, h, 1 - _out(u * 1.5))
    spidey_art.scene(p, t, since, u, w, h, cx, cy, r, 3.0)


ACTS = {"spidey": (_spidey, "slide", 0.25), "jarvis": (_jarvis, "type", 0.0), "ultron": (_ultron, "slam", 1.0), "friday": (_friday, "slide", 0.45),
        "nova": (_nova, "bloom", 0.0), "duo": (_duo, "bloom", 0.0)}      # act, how the name lands, shake


def paint(p: QPainter, kind: str, t: float, w: float, h: float, switch_at: float, total: float,
          snap: QPixmap | None = None, face: QPixmap | None = None, line: str = "") -> None:
    k = kind_of(kind)
    _, main, second, void, _ = SHOWS[k]
    act, lettering, rough = ACTS[k]
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    u = _clamp(t / switch_at)                        # the build-up
    since = t - switch_at
    cx, cy, r = w / 2, h * 0.43, min(w, h) * 0.17
    p.save()
    p.setOpacity(1.0 - _out((t - (total - 0.45)) / 0.45))
    shake = rough * (u ** 3 * 9 if since < 0 else max(0.0, 1 - since / 0.55) * 24) * min(1.0, min(w, h) / 600 + 0.3)
    p.translate(math.sin(t * 91) * shake, math.cos(t * 77) * shake)
    p.fillRect(QRectF(-30, -30, w + 60, h + 60), _c(void))
    p.save()
    if since >= 0:                                   # the camera punches in, then keeps creeping closer
        zoom = 1 + 0.16 * (1 - _out(since / 0.45)) + 0.025 * since
        p.translate(cx, cy)
        p.scale(zoom, zoom)
        p.translate(-cx, -cy)
    act(p, t, since, u, w, h, cx, cy, r, snap, face, main, second)
    cinema_fx.around(p, k, t, since, u, w, h, cx, cy, r, main, second)
    cinema_fx.lens(p, t, since, w, h, cx, cy, r, main, second)
    p.restore()
    if since >= 0:
        _name(p, k, w, cy + r * (2.45 if k == "duo" else 2.0), min(w * 0.1, h * 0.085), since, lettering)
        if line and since > 0.9:
            small = QFont("Arial")
            small.setPixelSize(max(10, int(min(w * 0.035, h * 0.028))))
            small.setItalic(True)
            p.setFont(small)
            p.setPen(_c("#ffffff", _out((since - 0.9) / 0.4)))
            p.drawText(QRectF(w * 0.08, h * 0.87, w * 0.84, h * 0.06),
                       int(Qt.AlignmentFlag.AlignHCenter) | int(Qt.TextFlag.TextWordWrap), line)
    bar = h * 0.06 * _out(t / 0.4) * (1 - _out((t - (total - 0.5)) / 0.5))       # letterbox
    p.fillRect(QRectF(-30, -30, w + 60, bar + 30), _c("#000000"))
    p.fillRect(QRectF(-30, h - bar, w + 60, bar + 30), _c("#000000"))
    p.restore()


def face_for(kind: str) -> QPixmap | None:
    k = kind_of(kind)
    if k == "duo":
        return None
    try:
        from gui.debate_view import face_of
        return QPixmap(str(face_of(k)))
    except Exception:
        return None


class CinemaFX(QWidget):
    """The full-window scene. The identity itself is switched on a timer by the plugin."""
    finished = pyqtSignal()
    TIMES = {"ultron": (4.0, 6.6), "jarvis_back": (3.5, 6.0)}       # (impact, end)

    def __init__(self, parent: QWidget, kind: str, snapshot: QPixmap | None = None):
        super().__init__(parent)
        self.kind = kind_of(kind)
        self.switch_at, self.total = self.TIMES.get(str(kind), (3.0, 5.6))
        self.snap, self.face = snapshot, face_for(kind)
        self.t0, self.fixed_t = time.time(), None
        self._tmr = QTimer(self)
        self._tmr.timeout.connect(self._tick)

    def start(self) -> None:
        if self.parentWidget() is not None:
            self.setGeometry(self.parentWidget().rect())
        self.t0 = time.time()
        self.show()
        self.raise_()
        self._tmr.start(16)

    def mousePressEvent(self, e):                    # a click skips to the end
        self.t0 = time.time() - self.total
        e.accept()

    def _tick(self) -> None:
        if time.time() - self.t0 >= self.total:
            self._tmr.stop()
            self.hide()
            self.finished.emit()
            self.deleteLater()
            return
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        if not p.isActive():
            return
        from core import banter
        who, words = banter.latest
        t = self.fixed_t if self.fixed_t is not None else time.time() - self.t0
        paint(p, self.kind, t, self.width(), self.height(), self.switch_at, self.total, self.snap, self.face,
              words if who == self.kind else "")
