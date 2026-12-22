"""Friday's arrival: hex tiles slam shut from the middle, the amber core grows, brackets lock on
and the power bars fill. An original design; her first switching scene."""
from __future__ import annotations

import math

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen

from gui import persona_scene
from gui.style import px_font

SWITCH_AT = 3.0
TAU = math.pi * 2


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


def _scene(p, t, w, h, cx, cy, r) -> None:
    size = max(30.0, min(w, h) / 13)
    cols, rows = int(w / (size * 1.5)) + 3, int(h / (size * 1.73)) + 3
    far = math.hypot(cx, cy)
    for i in range(cols):
        for j in range(rows):
            x, y = i * size * 1.5, j * size * 1.732 + (i % 2) * size * 0.866
            d = math.hypot(x - cx, y - cy) / far
            u = _ease((t - d * 0.9) / 0.45)          # tiles slam shut from the middle out
            if u <= 0:
                continue
            path = QPainterPath()
            for k in range(7):
                a = k / 6 * TAU
                pt = QPointF(x + math.cos(a) * size * u * 1.02, y + math.sin(a) * size * u * 1.02)
                path.lineTo(pt) if k else path.moveTo(pt)
            p.setBrush(_c("#180a00"))
            p.setPen(QPen(_c("#ff9d2e", 0.12 + 0.55 * max(0, 1 - abs(t * 1.1 - d - 0.5) * 3)), 1.5))
            p.drawPath(path)
    p.fillRect(QRectF(0, (t * 0.55 % 1.0) * h, w, 2), _c("#ffc266", 0.8))
    grow = _ease((t - 1.3) / 1.2)
    if grow > 0:
        persona_scene.paint(p, "friday", cx, cy, r * grow, 0.45 + 0.4 * abs(math.sin(t * 7)), t < SWITCH_AT)
    lock = _ease((t - 1.8) / 1.0)
    if lock > 0:
        d = r * (3.0 - 1.55 * lock)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(_c("#ffd08a", lock), 4))
        for sx in (-1, 1):
            for sy in (-1, 1):
                corner = QPointF(cx + sx * d, cy + sy * d)
                p.drawLine(corner, corner + QPointF(-sx * r * 0.32, 0))
                p.drawLine(corner, corner + QPointF(0, -sy * r * 0.32))
    p.setFont(px_font(12))
    for i, name in enumerate(("POWER", "SENSORS", "NETWORK", "VOICE", "TACTICAL")):
        u = _clamp((t - 0.7 - i * 0.3) / 0.9)
        box = QRectF(w - 236, 20 + i * 26, 200, 8)
        p.setPen(_c("#ffc266"))
        p.drawText(QRectF(box.x() - 90, box.y() - 6, 82, 20), Qt.AlignmentFlag.AlignRight, name)
        p.fillRect(box, _c("#ff9d2e", 0.18))
        p.fillRect(QRectF(box.x(), box.y(), box.width() * u, box.height()), _c("#ffb445"))
    _log(p, t, ["handover requested", "moving systems across", "tactical suite online"], "#ffc266")
    _title(p, t, w, cy, r, "F R I D A Y", "online, boss", "#ffc266")


def paint(p: QPainter, t: float, w: float, h: float, total: float) -> None:
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.save()
    p.setOpacity(_clamp((total - t) / 0.7))
    _scene(p, t, w, h, w / 2, h * 0.45, min(w, h) * 0.21)
    flash = 1 - abs(t - SWITCH_AT) / 0.28            # the moment of the switch
    if flash > 0:
        p.fillRect(QRectF(0, 0, w, h), _c("#ffffff", flash * 0.85))
    p.restore()
