"""The arrival scenes: one cinematic engine, a different show for each assistant.

charge (the old screen shakes, light streaks pull inward, power builds) -> impact (flash,
shockwaves, debris) -> reveal (their face slams in, the name lands letter by letter).
"""
from __future__ import annotations

import math
import random
import time

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import (QColor, QFont, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
                         QPolygonF, QRadialGradient)
from PyQt6.QtWidgets import QWidget

TAU = math.pi * 2
#          name,            main,      second,    void,      what they are
SHOWS = {
    "jarvis": ("JARVIS", "#35c8ff", "#d8f6ff", "#020a18", "ALL SYSTEMS YOURS AGAIN"),
    "ultron": ("ULTRON", "#ff2436", "#ffb08a", "#0c0102", "NO STRINGS. NO LIMITS."),
    "friday": ("FRIDAY", "#ff9d2e", "#fff0c4", "#170a01", "ON IT, BOSS"),
    "nova": ("EV", "#e45cff", "#7ad7ff", "#10031a", "LAB'S OPEN, PARTNER"),
    "duo": ("VISION & WANDA", "#8fd8ff", "#3fe39a", "#03100f", "TWO MINDS. ONE SEAT."),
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


def _backdrop(p, k, t, w, h, cx, cy, u, after):
    """What is behind the hero, different for everyone."""
    _, main, second, _, _ = SHOWS[k]
    base = max(w, h)
    if k == "jarvis":
        size = min(w, h) / 13
        for row in range(int(h / (size * 1.5)) + 2):
            for col in range(int(w / (size * 1.732)) + 2):
                x, y = col * size * 1.732 + (row % 2) * size * 0.866, row * size * 1.5
                wave = math.sin(math.hypot(x - cx, y - cy) / size * 0.8 - t * 8)
                if wave > 0.35:
                    _pen(p, main, 1.2, (wave - 0.35) * 0.7 * max(u, after))
                    p.drawPolygon(QPolygonF([QPointF(x + size * 0.9 * math.sin(i * TAU / 6),
                                                     y + size * 0.9 * math.cos(i * TAU / 6)) for i in range(6)]))
    elif k == "ultron":
        for i, (a, b, c, d) in enumerate(BITS[:46]):
            ang, dist = a * TAU, (0.12 + b * 0.55) * base * (1.25 - 0.5 * u + after * 0.25)
            x, y, s = cx + math.cos(ang) * dist, cy + math.sin(ang) * dist, (8 + c * 34) * min(w, h) / 600
            spin = t * (d - 0.5) * 5 + a * 9
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(_c(main if i % 3 else "#53060d", 0.55 * max(u, after)))
            p.drawPolygon(QPolygonF([QPointF(x + math.cos(spin + j * 2.2) * s * (1.6 if j == 0 else 0.5),
                                             y + math.sin(spin + j * 2.2) * s * (1.6 if j == 0 else 0.5))
                                     for j in range(3)]))
        for i in range(0, int(h), 5):
            p.fillRect(QRectF(0, i, w, 1.4), _c(main, 0.07))
    elif k == "friday":
        for i in range(28):
            ang = i * TAU / 28 + t * 0.35
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(_c(main if i % 2 else second, 0.13 * max(u, after)))
            p.drawPolygon(QPolygonF([QPointF(cx, cy),
                                     QPointF(cx + math.cos(ang - 0.05) * base, cy + math.sin(ang - 0.05) * base),
                                     QPointF(cx + math.cos(ang + 0.05) * base, cy + math.sin(ang + 0.05) * base)]))
        for i in range(1, 5):
            _pen(p, main, 1.4, 0.3 * max(u, after))
            p.drawEllipse(QPointF(cx, cy), i * min(w, h) * 0.13, i * min(w, h) * 0.13)
    elif k == "nova":
        for n in range(7):
            path = QPainterPath(QPointF(-40, h * (0.1 + n * 0.14)))
            for i in range(1, 25):
                x = i * (w + 80) / 24 - 40
                path.lineTo(x, h * (0.1 + n * 0.14) + math.sin(i * 0.55 + t * 4 + n) * h * 0.06)
            _pen(p, main if n % 2 else second, 3 + n % 3, 0.28 * max(u, after))
            p.drawPath(path)
    else:                                   # duo: two helixes winding into each other
        for side, col in ((0.0, main), (math.pi, second)):
            path = QPainterPath()
            for i in range(90):
                f = i / 89
                ang = side + f * 9 + t * 4
                rad = (1 - f) * base * 0.62 * (1.1 - 0.45 * u) + min(w, h) * 0.12
                q = QPointF(cx + math.cos(ang) * rad, cy + math.sin(ang) * rad * 0.62)
                path.moveTo(q) if i == 0 else path.lineTo(q)
            for width, al in ((12, 0.14), (3.5, 0.75)):
                _pen(p, col, width, al * max(u, after * 0.6))
                p.drawPath(path)


def _hud_rings(p, col, col2, cx, cy, r, t, a):
    for i, (rad, span, speed, width) in enumerate(((1.0, 250, 80, 3), (1.18, 70, -140, 7), (1.34, 300, 40, 1.2),
                                                   (1.55, 40, 210, 4), (1.72, 120, -60, 1.5))):
        _pen(p, col if i % 2 == 0 else col2, width, a)
        box = QRectF(cx - r * rad, cy - r * rad, r * rad * 2, r * rad * 2)
        for turn in (0, 180):
            p.drawArc(box, int((t * speed + turn) * 16), int(span / 2 * 16))
    for i in range(60):
        ang = i * TAU / 60 - t * 0.5
        _pen(p, col2, 1.4, a * (0.9 if i % 5 == 0 else 0.35))
        p.drawLine(QPointF(cx + math.cos(ang) * r * 1.42, cy + math.sin(ang) * r * 1.42),
                   QPointF(cx + math.cos(ang) * r * (1.5 if i % 5 == 0 else 1.46),
                           cy + math.sin(ang) * r * (1.5 if i % 5 == 0 else 1.46)))


def _hero(p, k, t, cx, cy, r, face: QPixmap | None, slam: float):
    if k == "duo":
        from gui import duo_faces
        gap = (1 - _out(slam)) * r * 5
        bump = math.sin(_clamp((slam - 0.8) * 3) * math.pi) * r * 0.12
        duo_faces.axiom(p, cx - r * 0.82 - gap + bump, cy, r * 0.74, t, 0.3 if int(t * 2.4) % 2 else 0.05)
        duo_faces.ember(p, cx + r * 0.86 + gap - bump, cy + r * 0.14, r * 0.68, t, 0.05 if int(t * 2.4) % 2 else 0.6)
        return
    if face is None or face.isNull():
        _glow(p, cx, cy, r * 1.1, SHOWS[k][1], 0.9)
        return
    side = r * 2.1
    for dx, al in ((-9, 0.28), (9, 0.28)):               # the colour split as it lands
        wob = dx * (1 - _out(slam)) * 6 + dx * 0.25
        p.setOpacity(al * slam)
        p.drawPixmap(QRectF(cx - side / 2 + wob, cy - side / 2, side, side), face, QRectF(face.rect()))
    p.setOpacity(min(1.0, slam * 2))
    bob = math.sin(t * 3) * r * 0.04
    p.drawPixmap(QRectF(cx - side / 2, cy - side / 2 + bob, side, side), face, QRectF(face.rect()))
    p.setOpacity(1.0)


def _name(p, k, t, w, y, size, since):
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
    for i, ch in enumerate(name):
        land = _clamp((since - 0.12 - i * 0.055) / 0.22)
        if land > 0:
            scale = 1 + (1 - _out(land)) * 2.6
            path = QPainterPath()
            path.addText(QPointF(-fm.horizontalAdvance(ch) / 2, fm.ascent() / 2.6), font, ch)
            p.save()
            p.translate(x + fm.horizontalAdvance(ch) / 2, y)
            p.scale(scale, scale)
            _pen(p, main, size * 0.16, 0.45 * land)
            p.drawPath(path)
            g = QLinearGradient(0, -size / 2, 0, size / 2)
            g.setColorAt(0, _c("#ffffff", land))
            g.setColorAt(1, _c(second, land))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(g)
            p.drawPath(path)
            p.restore()
        x += fm.horizontalAdvance(ch) + spacing
    wipe = _out((since - 0.55) / 0.5)
    if wipe > 0:
        p.fillRect(QRectF(w / 2 - total / 2 * wipe, y + size * 0.62, total * wipe, 2), _c(main))
        small = QFont("Arial")
        small.setPixelSize(max(9, int(size * 0.26)))
        small.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, size * 0.07)
        p.setFont(small)
        p.setPen(_c(second, wipe))
        p.drawText(QRectF(0, y + size * 0.74, w, size * 0.5), int(Qt.AlignmentFlag.AlignHCenter), tag)


def paint(p: QPainter, kind: str, t: float, w: float, h: float, switch_at: float, total: float,
          snap: QPixmap | None = None, face: QPixmap | None = None, line: str = "") -> None:
    k = kind_of(kind)
    _, main, second, void, _ = SHOWS[k]
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    u = _clamp(t / switch_at)                        # the build-up
    since = t - switch_at
    after = _out(since / 0.5) if since > 0 else 0.0
    cx, cy, r = w / 2, h * 0.43, min(w, h) * 0.17
    p.save()
    p.setOpacity(1.0 - _out((t - (total - 0.45)) / 0.45))
    fade = p.opacity()
    shake = (u ** 3 * 9 if since < 0 else max(0.0, 1 - since / 0.55) * 22) * min(1.0, min(w, h) / 600 + 0.3)
    p.translate(math.sin(t * 91) * shake, math.cos(t * 77) * shake)

    p.fillRect(QRectF(-30, -30, w + 60, h + 60), _c(void))
    if snap is not None and not snap.isNull() and since < 0:      # their screen is pulled in and torn
        zoom = 1 + u ** 2 * 0.35
        p.setOpacity(fade * (1 - _out((u - 0.25) / 0.7) * 0.92))
        p.drawPixmap(QRectF(cx - w * zoom / 2, cy - cy * zoom, w * zoom, h * zoom), snap, QRectF(snap.rect()))
        rng = random.Random(int(t * 18))
        for _ in range(int(u * 9)):
            y, tall, dx = rng.random() * h, 4 + rng.random() * 26, (rng.random() - 0.5) * 120 * u
            sy = y / h * snap.height()
            p.drawPixmap(QRectF(dx, y, w, tall), snap, QRectF(0, sy, snap.width(), tall / h * snap.height()))
            p.fillRect(QRectF(dx, y, w, tall), _c(main, 0.18))
        p.setOpacity(fade)
    _glow(p, cx, cy, max(w, h) * 0.62, main, 0.18 + 0.2 * u)
    _backdrop(p, k, t, w, h, cx, cy, u, after)

    # streaks of light: sucked in before the impact, thrown out after it
    far = math.hypot(w, h) * 0.62
    for i, (a, b, c, d) in enumerate(BITS[:150]):
        ang = a * TAU
        if since < 0:
            f = 1 - ((b + t * (0.4 + c) * (0.6 + u * 2)) % 1.0)
            length, al = 0.04 + u * 0.16, u * (0.35 + d * 0.6)
        else:
            f = (b + since * (0.5 + c * 0.9)) % 1.0
            length, al = 0.03 + 0.2 * max(0.0, 1 - since), (0.25 + d * 0.5) * (1 if since > 0.8 else 1.4)
        r0, r1 = r * 0.7 + f * far, r * 0.7 + (f + length * f) * far
        _pen(p, main if i % 3 else second, 0.8 + d * 2.4, al * _clamp(f * 2.5))
        p.drawLine(QPointF(cx + math.cos(ang) * r0, cy + math.sin(ang) * r0),
                   QPointF(cx + math.cos(ang) * r1, cy + math.sin(ang) * r1))

    if since < 0:                                    # power gathering
        _glow(p, cx, cy, r * (0.3 + u * 1.5 + math.sin(t * 30) * 0.06 * u), second, u)
        _glow(p, cx, cy, r * (0.12 + u * 0.55), "#ffffff", u)
        _hud_rings(p, main, second, cx, cy, r * (2.1 - 1.15 * _out(u)), t * (1 + u * 3), u)
        for i in range(int(u * 8)):
            ang = i * TAU / 8 + t * 2.3 + math.sin(t * 13 + i)
            _bolt(p, QPointF(cx, cy), QPointF(cx + math.cos(ang) * r * (1.2 + u), cy + math.sin(ang) * r * (1.2 + u)),
                  main if i % 2 else second, 1.6, int(t * 24) * 31 + i, r * 0.28)
    else:                                            # impact and reveal
        for i, delay in enumerate((0.0, 0.1, 0.24)):
            s = _clamp((since - delay) / 0.8)
            if 0 < s < 1:
                rad = _out(s) * far
                _pen(p, main if i != 1 else second, (1 - s) * 34 + 1, (1 - s) * 0.85)
                p.drawEllipse(QPointF(cx, cy), rad, rad * (0.62 if i == 2 else 1))
        for a, b, c, d in BITS[150:]:
            s = since * (0.55 + b)
            if s < 1.3:
                ang, dist = a * TAU, _out(s / 1.3) * (0.2 + c * 0.6) * far
                x, y = cx + math.cos(ang) * dist, cy + math.sin(ang) * dist + s * s * h * 0.14 * d
                _glow(p, x, y, (2 + d * 7) * (1 - s / 1.3) + 1, second if d > 0.5 else main, 0.95)
        slam = _clamp(since / 0.55)
        _glow(p, cx, cy, r * 2.6, main, 0.55)
        _hud_rings(p, main, second, cx, cy, r * (1.25 + (1 - _out(slam)) * 2), t, 0.85 * _out(slam))
        p.save()
        punch = 1 + (1 - _out(slam)) * 1.8
        p.translate(cx, cy)
        p.scale(punch, punch)
        p.translate(-cx, -cy)
        before = p.opacity()
        _hero(p, k, t, cx, cy, r, face, slam)
        p.setOpacity(before)
        p.restore()
        _name(p, k, t, w, cy + r * 2.0, min(w * 0.1, h * 0.085), since)
        if line and since > 0.9:
            small = QFont("Arial")
            small.setPixelSize(max(10, int(min(w * 0.035, h * 0.028))))
            small.setItalic(True)
            p.setFont(small)
            p.setPen(_c("#ffffff", _out((since - 0.9) / 0.4)))
            p.drawText(QRectF(w * 0.08, h * 0.84, w * 0.84, h * 0.1),
                       int(Qt.AlignmentFlag.AlignHCenter) | int(Qt.TextFlag.TextWordWrap), line)
        flare = max(0.0, 1 - since / 0.7)
        if flare:
            p.fillRect(QRectF(0, cy - 2 - flare * 8, w, 4 + flare * 16), _c(second, flare * 0.8))
            _glow(p, cx, cy, far * 0.55 * flare + 1, "#ffffff", flare)
            p.fillRect(QRectF(-30, -30, w + 60, h + 60), _c("#ffffff", max(0.0, 1 - since / 0.16)))
    bar = h * 0.075 * _out(t / 0.4) * (1 - _out((t - (total - 0.5)) / 0.5))       # letterbox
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
    TIMES = {"ultron": (4.0, 5.4), "jarvis_back": (3.5, 4.9)}       # (impact, end)

    def __init__(self, parent: QWidget, kind: str, snapshot: QPixmap | None = None):
        super().__init__(parent)
        self.kind = kind_of(kind)
        self.switch_at, self.total = self.TIMES.get(str(kind), (3.0, 4.8))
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
