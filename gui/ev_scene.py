"""EV's arrival: a swirl of light falls inward, ignites into her sphere and throws out rings.
An original design; her first switching scene."""
from __future__ import annotations

import math
import random

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QRadialGradient

from gui import persona_scene
from gui.style import px_font

SWITCH_AT = 3.0
TAU = math.pi * 2
_rng = random.Random(7)
STARS = [(_rng.random(), _rng.random(), _rng.uniform(0.2, 1.0), _rng.random() * TAU) for _ in range(170)]


def _clamp(v: float) -> float:
    return max(0.0, min(1.0, v))


def _ease(v: float) -> float:
    return 1 - (1 - _clamp(v)) ** 3


def _c(hex_, a: float = 1.0) -> QColor:
    c = QColor(hex_)
    c.setAlphaF(_clamp(a))
    return c


def _title(p, t, w, cy, r, name, sub, ink) -> None:
    u = _clamp((t - SWITCH_AT) / 0.8)
    if u <= 0:
        return
    size = min(58, int(w / 12))
    p.setFont(px_font(size, QFont.Weight.Bold))
    box = QRectF(0, cy + r * 1.72, w, size + 18)
    shown = name[:int(len(name) * u + 0.999)]
    p.setPen(_c(ink, 0.45))
    for dx in (-3, 3):
        p.drawText(box.translated(dx, 0), Qt.AlignmentFlag.AlignHCenter, shown)
    p.setPen(_c("#ffffff"))
    p.drawText(box, Qt.AlignmentFlag.AlignHCenter, shown)
    p.setFont(px_font(17))
    p.setPen(_c(ink, _clamp((t - SWITCH_AT - 0.8) * 3)))
    p.drawText(box.translated(0, size + 14), Qt.AlignmentFlag.AlignHCenter, sub)


def _log(p, t, lines, ink) -> None:
    p.setFont(px_font(14))
    p.setPen(_c(ink))
    for i, line in enumerate(lines):
        u = _clamp((t - 0.5 - i * 0.55) * 2.5)
        if u > 0:
            p.drawText(QRectF(22, 14 + i * 22, 420, 22), Qt.AlignmentFlag.AlignLeft,
                       "› " + line[:int(len(line) * u)])


def _scene(p, t, w, h, cx, cy, r, stars) -> None:
    g = QRadialGradient(cx, cy, max(w, h) * 0.75)
    g.setColorAt(0, _c("#3a0a52", _clamp(t / 0.5)))
    g.setColorAt(1, _c("#07010f", _clamp(t / 0.5)))
    p.fillRect(QRectF(0, 0, w, h), g)
    pull = _clamp((t - 0.5) / (SWITCH_AT - 0.5)) ** 2
    burst = _ease((t - SWITCH_AT) / 1.6)
    for i, (sx, sy, size, phase) in enumerate(stars):
        a = phase + t * (0.4 + size) + pull * 5
        start = math.hypot(sx * w - cx, sy * h - cy)
        d = start * (1 - pull * 0.96) if t < SWITCH_AT else r * 0.2 + burst * (w * 0.6) * size
        tail = 0.16 + pull * 0.3 if t < SWITCH_AT else 0.08
        col = ("#ff9df2", "#c58bff", "#7ad7ff", "#ffffff")[i % 4]
        p.setPen(QPen(_c(col, 0.35 + 0.55 * size), 1 + size * 2.4, Qt.PenStyle.SolidLine,
                      Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(cx + math.cos(a) * d, cy + math.sin(a) * d),
                   QPointF(cx + math.cos(a - tail) * d, cy + math.sin(a - tail) * d))
    core = QRadialGradient(cx, cy, r * (0.3 + pull * 1.2))
    core.setColorAt(0, _c("#ffffff", pull * (1 - burst)))
    core.setColorAt(1, _c("#e45cff", 0))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(core)
    p.drawEllipse(QPointF(cx, cy), r * 1.6, r * 1.6)
    p.setBrush(Qt.BrushStyle.NoBrush)
    for k in range(4):
        u = _clamp((t - SWITCH_AT - k * 0.14) / 1.2)
        if 0 < u < 1:
            p.setPen(QPen(_c("#ffc9f6" if k % 2 else "#7ad7ff", 1 - u), 8 * (1 - u) + 1))
            p.drawEllipse(QPointF(cx, cy), r * (0.3 + u * 4.5), r * (0.3 + u * 4.5))
    grow = (t - SWITCH_AT) / 0.9
    if grow > 0:
        pop = _ease(grow) + 0.12 * math.sin(_clamp(grow) * math.pi)
        persona_scene.paint(p, "nova", cx, cy, r * 0.95 * pop, 0.3 + 0.4 * abs(math.sin(t * 8)), False)
    _log(p, t, ["gathering signal", "waking up", "systems shining", "hi there!"], "#ffc9f6")
    _title(p, t, w, cy, r, "E V", "your lab partner is online", "#ffc9f6")



def paint(p: QPainter, t: float, w: float, h: float, total: float) -> None:
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.save()
    p.setOpacity(_clamp((total - t) / 0.7))
    _scene(p, t, w, h, w / 2, h * 0.45, min(w, h) * 0.21, STARS)
    flash = 1 - abs(t - SWITCH_AT) / 0.28            # the moment of the switch
    if flash > 0:
        p.fillRect(QRectF(0, 0, w, h), _c("#ffffff", flash * 0.85))
    p.restore()
