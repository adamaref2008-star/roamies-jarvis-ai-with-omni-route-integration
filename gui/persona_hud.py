"""What makes Great Sage's and Friday's screens their own: a frame and side panels round the centrepiece."""
from __future__ import annotations

import math
import time

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPen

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


def _text(p, rect, text, colour, size=11, align=Qt.AlignmentFlag.AlignLeft) -> None:
    p.setFont(px_font(size))
    p.setPen(colour)
    p.drawText(rect, align, text)


def _card(p, x, y, w, title, rows, colour, ink) -> None:
    box = QRectF(x, y, w, 30 + 19 * len(rows))
    p.setPen(QPen(_c(colour, 0.55), 1))
    p.setBrush(_c(colour, 0.07))
    p.drawRoundedRect(box, 12, 12)
    _text(p, QRectF(x + 12, y + 7, w - 24, 18), title, _c(ink), 11)
    for i, (name, value) in enumerate(rows):
        _text(p, QRectF(x + 12, y + 27 + i * 19, w - 24, 18), name, _c(ink, 0.6))
        _text(p, QRectF(x + 12, y + 27 + i * 19, w - 24, 18), value, _c("#ffffff", 0.9), 11,
              Qt.AlignmentFlag.AlignRight)


def paint(p: QPainter, style: str, W: int, H: int, cx: float, cy: float, r: float, state: str) -> None:
    t = time.time()
    cpu, mem = _meters()
    p.save()
    wide = W >= 560
    cw = min(190.0, max(150.0, (W - r * 2.7) / 2 - 16))
    if style == "sage":
        p.setBrush(Qt.BrushStyle.NoBrush)
        for sx, sy in ((0, 0), (W, 0), (0, H), (W, H)):        # quarter circles of runes in each corner
            for k, rad in enumerate((46, 62)):
                p.setPen(QPen(_c("#b79cff", 0.4 - k * 0.15), 1))
                p.drawEllipse(QPointF(sx, sy), rad, rad)
        _text(p, QRectF(0, 8, W, 20), "✧  G R E A T   S A G E  ✧", _c("#d8c6ff"), 13, Qt.AlignmentFlag.AlignHCenter)
        if wide:
            thought = {"THINKING": "analysing", "PROCESSING": "analysing", "SPEAKING": "reporting",
                       "LISTENING": "attending"}.get(state, "observing")
            _card(p, 14, cy - 50, cw, "INSIGHT", [("mode", thought), ("hour", time.strftime("%H:%M")),
                                                   ("date", time.strftime("%d %b"))], "#a77bff", "#d8c6ff")
            _card(p, W - cw - 14, cy - 50, cw, "VESSEL", [("mind load", f"{cpu:.0f}%"), ("memory", f"{mem:.0f}%"),
                                                          ("archive", "open")], "#a77bff", "#d8c6ff")
    else:
        p.setPen(QPen(_c("#ff9d2e", 0.8), 3))
        for sx, sy, dx, dy in ((10, 10, 1, 1), (W - 10, 10, -1, 1), (10, H - 10, 1, -1), (W - 10, H - 10, -1, -1)):
            corner = QPainterPath(QPointF(sx + dx * 34, sy))
            corner.lineTo(sx + dx * 8, sy)
            corner.lineTo(sx, sy + dy * 8)
            corner.lineTo(sx, sy + dy * 34)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(corner)
        _text(p, QRectF(0, 8, W, 20), "F.R.I.D.A.Y.  //  TACTICAL", _c("#ffc266"), 13, Qt.AlignmentFlag.AlignHCenter)
        if wide:
            _card(p, 14, cy - 66, cw, "SYSTEMS", [("cpu", f"{cpu:.0f}%"), ("memory", f"{mem:.0f}%"),
                                                   ("status", state.lower() or "ready")], "#ff9d2e", "#ffc266")
            for i, value in enumerate((cpu, mem)):
                bar = QRectF(20, cy + 34 + i * 11, cw - 12, 5)
                p.fillRect(bar, _c("#ff9d2e", 0.18))
                p.fillRect(QRectF(bar.x(), bar.y(), bar.width() * value / 100, 5), _c("#ffb445"))
            rx, ry, rr = W - cw / 2 - 14, cy - 6, min(62.0, cw / 2 - 8)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(_c("#ff9d2e", 0.5), 1))
            for k in (1.0, 0.66, 0.33):
                p.drawEllipse(QPointF(rx, ry), rr * k, rr * k)
            sweep = t * 1.8
            for k in range(14):                                  # radar sweep with a fading tail
                a = sweep - k * 0.06
                p.setPen(QPen(_c("#ffd08a", 0.8 - k * 0.055), 2))
                p.drawLine(QPointF(rx, ry), QPointF(rx + math.cos(a) * rr, ry + math.sin(a) * rr))
            _text(p, QRectF(rx - rr, ry + rr + 6, rr * 2, 18), time.strftime("%H:%M:%S"), _c("#ffc266"), 11,
                  Qt.AlignmentFlag.AlignHCenter)
    p.restore()
