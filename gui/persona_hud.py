"""Friday's and EV's own screens: a title, two glass panels and a voice bar round the orb."""
from __future__ import annotations

import math
import time

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen

from gui.persona_scene import LOOKS
from gui.style import px_font

_cpu = [0.0, 0.0, 0.0]          # last read time, cpu %, memory %


def _c(hex_, a: float = 1.0) -> QColor:
    c = QColor(hex_)
    c.setAlphaF(max(0.0, min(1.0, a)))
    return c


def _meters() -> tuple[float, float]:
    if time.time() - _cpu[0] > 1.0:
        try:
            import psutil
            _cpu[:] = [time.time(), psutil.cpu_percent(), psutil.virtual_memory().percent]
        except Exception:
            _cpu[0] = time.time()
    return _cpu[1], _cpu[2]


def _text(p, rect, text, colour, size=11, align=Qt.AlignmentFlag.AlignLeft, weight=QFont.Weight.Normal) -> None:
    p.setFont(px_font(size, weight))
    p.setPen(colour)
    p.drawText(rect, align, text)


def _panel(p, x, y, w, h, title, main, light) -> None:
    box = QRectF(x, y, w, h)
    g = QLinearGradient(x, y, x, y + h)
    g.setColorAt(0, _c(main, 0.16))
    g.setColorAt(1, _c(main, 0.03))
    p.setBrush(g)
    p.setPen(QPen(_c(main, 0.35), 1))
    p.drawRoundedRect(box, 14, 14)
    p.fillRect(QRectF(x + 14, y, 34, 2), _c(light))
    _text(p, QRectF(x + 14, y + 10, w - 28, 18), title, _c(light), 11, weight=QFont.Weight.Bold)


def _meter(p, x, y, w, name, value, main, light) -> None:
    _text(p, QRectF(x, y, w, 16), name, _c(light, 0.65))
    _text(p, QRectF(x, y, w, 16), f"{value:.0f}%", _c("#ffffff", 0.95), 11, Qt.AlignmentFlag.AlignRight)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c(main, 0.18))
    p.drawRoundedRect(QRectF(x, y + 19, w, 5), 2.5, 2.5)
    p.setBrush(_c(main))
    p.drawRoundedRect(QRectF(x, y + 19, max(5.0, w * value / 100), 5), 2.5, 2.5)


def paint(p: QPainter, style: str, W: int, H: int, cx: float, cy: float, r: float, state: str) -> None:
    main, light, _ = LOOKS.get(style, LOOKS["nova"])
    t = time.time()
    cpu, mem = _meters()
    p.save()
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(_c(main, 0.8), 2))
    for sx, sy, dx, dy in ((10, 10, 1, 1), (W - 10, 10, -1, 1), (10, H - 10, 1, -1), (W - 10, H - 10, -1, -1)):
        if style == "friday":
            path = QPainterPath(QPointF(sx + dx * 36, sy))
            path.lineTo(sx + dx * 9, sy)
            path.lineTo(sx, sy + dy * 9)
            path.lineTo(sx, sy + dy * 36)
        else:
            path = QPainterPath(QPointF(sx + dx * 36, sy))
            path.quadTo(sx, sy, sx, sy + dy * 36)
        p.drawPath(path)
    if style == "spidey":                              # webs in the corners
        from gui import spidey_art
        for x, y, start in ((0, 0, 0.0), (W, 0, 1.5708), (W, H, 3.1416), (0, H, -1.5708)):
            spidey_art.web(p, x, y, min(W, H) * 0.34, start, 1.5708, "#ffffff", 0.28)
    _text(p, QRectF(0, 12, W, 24), {"friday": "F R I D A Y", "duo": "V I S I O N   &   W A N D A",
           "spidey": "S P I D E R - M A N"}.get(style, "E V"), _c(light), 17,
          Qt.AlignmentFlag.AlignHCenter, QFont.Weight.Bold)
    _text(p, QRectF(0, 36, W, 18), {"friday": "tactical assistant", "duo": "two minds, one seat", "spidey": "on patrol"}.get(style, "lab partner"),
          _c(main, 0.9), 11, Qt.AlignmentFlag.AlignHCenter)
    cw = min(188.0, (W - r * 3.1) / 2 - 8)
    if cw >= 128:
        doing = {"THINKING": "working on it", "PROCESSING": "working on it", "SPEAKING": "talking",
                 "LISTENING": "listening"}.get(state, "standing by")
        _panel(p, 14, cy - 62, cw, 124, "RIGHT NOW", main, light)
        _text(p, QRectF(28, cy - 32, cw - 28, 24), doing, _c("#ffffff"), 15)
        _text(p, QRectF(28, cy + 2, cw - 28, 26), time.strftime("%H:%M"), _c(light), 21)
        _text(p, QRectF(28, cy + 34, cw - 28, 18), time.strftime("%A %d %B"), _c(light, 0.65))
        _panel(p, W - cw - 14, cy - 62, cw, 124, "YOUR PC", main, light)
        _meter(p, W - cw, cy - 30, cw - 28, "processor", cpu, main, light)
        _meter(p, W - cw, cy + 14, cw - 28, "memory", mem, main, light)
    bars, width = 40, min(W * 0.5, 320.0)
    loud = 1.0 if state == "SPEAKING" else 0.18
    p.setPen(Qt.PenStyle.NoPen)
    base = cy + r * 1.34
    if base < H - 62:
        for i in range(bars):
            tall = 3 + loud * 15 * abs(math.sin(t * 6 + i * 0.55)) * math.sin((i + 1) / (bars + 1) * math.pi)
            p.setBrush(_c(main if i % 2 else light, 0.85))
            p.drawRoundedRect(QRectF(cx - width / 2 + i * width / bars, base - tall / 2, 3, tall), 1.5, 1.5)
    p.restore()
