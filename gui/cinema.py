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
from gui import invasion
from PyQt6.QtWidgets import QWidget

from gui import cinema_fx

TAU = math.pi * 2
#          name,            main,      second,    void,      what they are
SHOWS = {
    "jarvis": ("JARVIS", "#35c8ff", "#d8f6ff", "#020a18", "ALL SYSTEMS YOURS AGAIN"),
    "ultron": ("ULTRON", "#ff2436", "#ffb08a", "#0c0102", "NO STRINGS. NO LIMITS."),
    "friday": ("FRIDAY", "#ff9d2e", "#fff0c4", "#170a01", "ON IT, BOSS"),
    "nova": ("EV", "#e45cff", "#7ad7ff", "#10031a", "LAB'S OPEN, PARTNER"),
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
_words: dict = {}


def _letters(word: str, width: float) -> list:
    """Points filling the word, centred on (0, 0): where the particles come to rest."""
    key = (word, int(width))
    if key not in _words:
        font = QFont("Arial")
        font.setPixelSize(100)
        font.setBold(True)
        path = QPainterPath()
        path.addText(0, 0, font, word)
        box = path.boundingRect()
        scale, step = width / box.width(), 4.6
        pts = []
        y = box.top()
        while y < box.bottom():
            x = box.left()
            while x < box.right():
                if path.contains(QPointF(x, y)):
                    pts.append(((x - box.center().x()) * scale, (y - box.center().y()) * scale))
                x += step
            y += step
        _words.clear()
        _words[key] = (path, box, scale, pts)
    return _words[key]


def _word(p, w, cy, t, u, since, main, second):
    """J A R V I S gathered out of light, then held, then struck solid."""
    path, box, scale, pts = _letters("JARVIS", min(w * 0.82, 1500.0))
    cx = w / 2
    fade = 1.0 if since < 0.15 else 1 - _clamp((since - 0.15) / 0.55)
    if fade <= 0:
        return
    grow = 1 + _out(_clamp(since / 0.7)) * 0.35 if since > 0 else 1.0
    size = max(2.0, scale * 3.0)
    for i, (x, y) in enumerate(pts):
        a, b = (i * 0.61803) % 1.0, (i * 0.41421) % 1.0
        k = _out(_clamp((u - 0.12 - a * 0.3) / 0.38))
        if k <= 0:
            continue
        ang = b * TAU + (1 - k) * 4
        far = (1 - k) * w * (0.35 + a * 0.4)
        px = cx + (x * grow) * k + math.cos(ang) * far
        py = cy + (y * grow) * k + math.sin(ang) * far * 0.6
        twinkle = 0.75 + 0.25 * math.sin(t * 7 + i)
        p.fillRect(QRectF(px - size / 2, py - size / 2, size, size),
                   _c("#ffffff" if i % 7 == 0 else main if i % 3 else second, fade * twinkle * (0.3 + 0.7 * k)))
    solid = _clamp((u - 0.8) / 0.2) * fade
    if solid > 0:
        p.save()
        p.translate(cx, cy)
        p.scale(scale * grow, scale * grow)
        p.translate(-box.center().x(), -box.center().y())
        p.strokePath(path, QPen(_c(main, solid * 0.35), 7))
        p.strokePath(path, QPen(_c("#ffffff", solid), 1.6))
        p.restore()


def _jarvis(p, t, since, u, w, h, cx, cy, r, snap, face, main, second):
    line = _out(u / 0.4) * h
    if since < 0:
        p.save()
        p.setClipRect(QRectF(0, line, w, h - line))
        _snap(p, snap, w, h, 1.0)
        p.restore()
    step = min(w, h) / 14
    for i in range(int(w / step) + 1):
        p.fillRect(QRectF(i * step, 0, 1, line if since < 0 else h), _c(main, 0.14))
    for i in range(int(h / step) + 1):
        if since >= 0 or i * step < line:
            p.fillRect(QRectF(0, i * step, w, 1), _c(main, 0.14))
    if since < 0 and u < 0.45:
        p.fillRect(QRectF(0, line - 3, w, 6), _c(second, 0.9))
        _glow(p, cx, line, w * 0.5, main, 0.3)
    for ray in range(24):                                 # light drawn in from every side
        k = _clamp((u - 0.2 - (ray % 6) * 0.05) / 0.5)
        if 0 < k < 1 and since < 0:
            a = ray * TAU / 24 + 0.13
            outer, inner = w * 0.75 * (1 - k) + r, w * 0.75 * (1 - min(1.0, k * 1.5))
            _pen(p, main if ray % 2 else second, 2.5, math.sin(k * math.pi) * 0.8)
            p.drawLine(QPointF(cx + math.cos(a) * outer, cy + math.sin(a) * outer),
                       QPointF(cx + math.cos(a) * inner, cy + math.sin(a) * inner))
    for ring in range(3):                                 # three counter-turning rings of blades
        blades = 10 + ring * 6
        for i in range(blades):
            k = _out((u - 0.3 - ring * 0.12 - i * 0.012) / 0.25)
            if k <= 0:
                continue
            rad = r * (1.3 + ring * 0.42 + (1 - k) * 1.6) + (_out(since / 0.5) * r * 0.2 if since > 0 else 0)
            _pen(p, main if (i + ring) % 2 else second, r * (0.13 - ring * 0.035), k * (0.9 - ring * 0.2))
            p.drawArc(QRectF(cx - rad, cy - rad, rad * 2, rad * 2),
                      int((i * 360 / blades + t * (30 - ring * 28)) * 16), int(360 / blades * 0.62 * 16))
    _glow(p, cx, cy, r * (0.4 + u * 1.3), main, 0.3 + 0.35 * u)
    if since >= 0:
        for i in range(4):
            s = ((since * 0.55 + i / 4) % 1.0)
            _pen(p, main, 2, (1 - s) * 0.55)
            p.drawEllipse(QPointF(cx, cy), r * (1.4 + s * 3.6), r * (1.4 + s * 3.6))
        _hud_rings(p, main, second, cx, cy, r * 1.2, t, 0.6 * _out(since / 0.6))
        _face(p, face, cx, cy, r * 2.1, _out((since - 0.15) / 0.6), tint=main)
        burst = _clamp(since / 0.7)
        for i in range(70):                               # the burst as the name strikes
            a, far = i * 2.399, _out(burst) * w * (0.2 + (i % 9) * 0.05)
            cinema_fx._dot(p, cx + math.cos(a) * far, cy + math.sin(a) * far, 3.5 * (1 - burst), second, 1 - burst)
        readout = ("CORE ......... ONLINE", "MEMORY ....... RESTORED", "VOICE ........ READY",
                   "IDENTITY ..... J.A.R.V.I.S.")
        small = QFont("Courier New")
        small.setPixelSize(max(9, int(min(w * 0.024, h * 0.022))))
        p.setFont(small)
        for i, text in enumerate(readout):
            shown = text[:max(0, int((since - 0.3 - i * 0.25) * 60))]
            p.setPen(_c(second, 0.85))
            p.drawText(QPointF(w * 0.05, h * 0.14 + i * small.pixelSize() * 1.6), shown)
    _word(p, w, cy, t, u, since, main, second)


# ── Ultron: he takes the screen. It tears, cables crawl in, tiles die, systems fall one by one ──
def _ultron(p, t, since, u, w, h, cx, cy, r, snap, face, main, second):
    if since < 0:
        _snap(p, snap, w, h, 1.0)
        rng = random.Random(int(t * 14))                  # the picture tears, worse and worse
        for _ in range(int(3 + u * 16)):
            y, tall = rng.random() * h, 4 + rng.random() * h * 0.05
            dx = (rng.random() - 0.5) * w * 0.16 * u
            p.save()
            p.setClipRect(QRectF(0, y, w, tall))
            p.translate(dx, 0)
            _snap(p, snap, w, h, 1.0)
            p.fillRect(QRectF(-abs(dx), y, w + 2 * abs(dx), tall), _c(main, 0.3 * u))
            p.restore()
        p.fillRect(QRectF(0, 0, w, h), _c("#3a0006", 0.55 * u))
        invasion.consume(p, w, h, (u - 0.15) / 0.8 * 1.15, t)
        invasion.cables(p, w, h, _out(u / 0.85))
        invasion.pulses(p, w, h, t, _out(u / 0.85))
        _seizure(p, w, h, u, main)
        eyes = _out((u - 0.72) / 0.28)
        if eyes > 0:
            _face(p, face, cx, cy, r * 2.2 * (0.7 + 0.3 * eyes), eyes * 0.6, tint=main)
        for side in (-1, 1):
            _glow(p, cx + side * r * 0.45, cy - r * 0.1, r * 0.45 * eyes + 1, main, eyes)
    else:
        invasion.cables(p, w, h, 1.0 - 0.45 * _out((since - 0.4) / 0.9))
        invasion.pulses(p, w, h, t, 1.0 - 0.45 * _out((since - 0.4) / 0.9))
        for i, (a, b, c, d) in enumerate(BITS[:70]):
            y = h * 1.05 - ((b + since * (0.15 + c * 0.4)) % 1.0) * h * 1.1
            _glow(p, a * w + math.sin(t * 3 + i) * 14, y, 3 + d * 7, main if i % 3 else second, 0.8)
        slam = _clamp(since / 0.4)
        _glow(p, cx, cy, r * 2.8, main, 0.6)
        _face(p, face, cx, cy, r * 2.5 * (1 + (1 - _out(slam)) * 2.2), slam * 2, tint=main)
        flash = max(0.0, 1 - since / 0.5)
        p.fillRect(QRectF(0, cy - 3 - flash * 14, w, 6 + flash * 28), _c(main, flash))
        p.fillRect(QRectF(-30, -30, w + 60, h + 60), _c(main, max(0.0, 0.8 - since * 4)))
        k = _out((since - 0.55) / 0.3)
        if k > 0:
            big = QFont("Courier New")
            big.setPixelSize(max(11, int(min(w * 0.036, h * 0.036))))
            big.setBold(True)
            p.setFont(big)
            p.setPen(_c("#ffb4bc", k))
            p.drawText(QRectF(0, h * 0.09, w, h * 0.06), Qt.AlignmentFlag.AlignHCenter, "THIS SCREEN IS MINE")
    for i in range(0, int(h), 5):
        p.fillRect(QRectF(0, i, w, 1.4), _c(main, 0.08))


def _seizure(p, w, h, u, main):
    """What he has taken so far."""
    systems = ("DISPLAY", "AUDIO", "MICROPHONE", "NETWORK", "MEMORY", "JARVIS")
    size = max(10, int(min(w * 0.022, h * 0.024)))
    font = QFont("Courier New")
    font.setPixelSize(size)
    font.setBold(True)
    p.setFont(font)
    wide, x, y = size * 19, w * 0.04, h * 0.1
    p.fillRect(QRectF(x - size, y - size * 1.6, wide + size * 2, size * (len(systems) * 2 + 2.2)),
               _c("#0a0204", 0.85 * _clamp(u * 5)))
    for i, name in enumerate(systems):
        k = _clamp((u - 0.08 - i * 0.13) / 0.16)
        if k <= 0:
            continue
        row = y + i * size * 2
        p.setPen(_c("#ffffff" if k < 1 else main, 1.0))
        p.drawText(QPointF(x, row), f"SEIZING {name}" if k < 1 else f"{name} TAKEN")
        p.fillRect(QRectF(x, row + size * 0.3, wide, size * 0.35), _c(main, 0.22))
        p.fillRect(QRectF(x, row + size * 0.3, wide * k, size * 0.35), _c(main, 0.95))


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


ACTS = {"jarvis": (_jarvis, "type", 0.0), "ultron": (_ultron, "slam", 1.0), "friday": (_friday, "slide", 0.45),
        "nova": (_nova, "bloom", 0.0)}      # act, how the name lands, shake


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
        _name(p, k, w, cy + r * 2.0, min(w * 0.1, h * 0.085), since, lettering)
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
