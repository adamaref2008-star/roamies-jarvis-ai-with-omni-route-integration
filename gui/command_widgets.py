"""The painted parts of the Command Center: the turning emblem, the system tiles with their status
rings, the row of big counters and the backdrop. Colours are read from the palette as they paint,
so a change of theme shows at once."""
from __future__ import annotations

import math
import time

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer
from PyQt6.QtGui import QFontMetricsF, QBrush, QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient
from PyQt6.QtWidgets import QWidget

from gui.style import px_font
from gui.theme import C

GOOD, WARN, BAD = "#00ff88", "#ffb547", "#ff3355"


def _c(h: str, a: float = 1.0) -> QColor:
    c = QColor(h)
    c.setAlphaF(max(0.0, min(1.0, a)))
    return c


def _text(p, rect, text, px, colour, weight=QFont.Weight.Normal, align=Qt.AlignmentFlag.AlignLeft, spacing=0.0):
    font = px_font(px, weight, spacing=spacing)
    p.setFont(font)
    p.setPen(colour)
    shown = p.fontMetrics().elidedText(str(text), Qt.TextElideMode.ElideRight, int(rect.width()))
    p.drawText(rect, int(align | Qt.AlignmentFlag.AlignVCenter), shown)


def _fitting(text, px, least, room, weight) -> int:
    """The largest size, down to `least`, at which the words are not cut off."""
    while px > least and QFontMetricsF(px_font(px, weight)).horizontalAdvance(str(text)) > room:
        px -= 1
    return px


class _Animated(QWidget):
    """Repaints itself while it can be seen, and not otherwise."""

    def __init__(self, every: int, parent=None):
        super().__init__(parent)
        self._tmr = QTimer(self)
        self._tmr.setInterval(every)
        self._tmr.timeout.connect(self.update)

    def showEvent(self, e):
        self._tmr.start()
        super().showEvent(e)

    def hideEvent(self, e):
        self._tmr.stop()
        super().hideEvent(e)


class Emblem(_Animated):
    def __init__(self, parent=None):
        super().__init__(50, parent)
        self.setFixedSize(56, 56)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        t, mid = time.time() % 3600, QPointF(28, 28)
        glow = QRadialGradient(mid, 28)
        glow.setColorAt(0, _c(C.PRI, 0.55))
        glow.setColorAt(1, _c(C.PRI, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(glow)
        p.drawEllipse(mid, 28, 28)
        for radius, speed, span, parts in ((24, 40, 70, 3), (18, -70, 100, 2), (12, 120, 200, 1)):
            p.setPen(QPen(_c(C.PRI, 0.9), 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            for i in range(parts):
                p.drawArc(QRectF(28 - radius, 28 - radius, radius * 2, radius * 2),
                          int((t * speed + i * 360 / parts) * 16), span * 16)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_c("#ffffff"))
        p.drawEllipse(mid, 4 + math.sin(t * 3), 4 + math.sin(t * 3))


class Systems(_Animated):
    """Four tiles with status rings, then the counters that matter today."""

    def __init__(self, parent=None):
        super().__init__(60, parent)
        self.systems: list = []
        self.stats: list = []
        self.error = ""
        self.setMinimumHeight(236)

    def set(self, html_text: str) -> None:                   # used only to report a failed read
        self.error = "Couldn't read the systems."
        self.update()

    def show_systems(self, systems: list, stats: list) -> None:
        self.systems, self.stats, self.error = list(systems), list(stats), ""
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        t, w = time.time() % 3600, self.width()
        if self.error:
            _text(p, QRectF(0, 0, w, 40), self.error, 14, _c(BAD))
            return
        n = max(1, len(self.systems))
        wide = (w - (n - 1) * 12) / n
        for i, s in enumerate(self.systems):
            box = QRectF(i * (wide + 12) + 0.5, 0.5, wide - 1, 136)
            colour = GOOD if s["ok"] else WARN
            self._plate(p, box, colour)
            roomy = box.width() >= 215                   # narrow: a small ring above, the words below
            radius = 28 if roomy else 15
            mid = QPointF(box.x() + 46, box.y() + 56) if roomy else QPointF(box.x() + 30, box.y() + 30)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(_c(colour, 0.18), 5 if roomy else 3))
            p.drawEllipse(mid, radius, radius)
            p.setPen(QPen(_c(colour, 0.95), 5 if roomy else 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawArc(QRectF(mid.x() - radius, mid.y() - radius, radius * 2, radius * 2),
                      int((90 - t * 36 - i * 70) * 16), -int((300 if s["ok"] else 130) * 16))
            _text(p, QRectF(mid.x() - 20, mid.y() - 16, 40, 32), "✓" if s["ok"] else "!", 24 if roomy else 14,
                  _c(colour), QFont.Weight.Bold, Qt.AlignmentFlag.AlignHCenter)
            left = box.x() + (86 if roomy else 12)
            room = box.right() - left - 8
            top = box.y() + (28 if roomy else 52)
            _text(p, QRectF(left, top, room, 20), s["name"].upper(), 11 if roomy else 10, _c(C.TEXT_MED),
                  QFont.Weight.DemiBold, spacing=1.5 if roomy else 0.5)
            _text(p, QRectF(left, top + 22, room, 26), s["state"], _fitting(s["state"], 18 if roomy else 14, 10, room, QFont.Weight.Bold), _c(C.WHITE),
                  QFont.Weight.Bold)
            _text(p, QRectF(box.x() + 14, box.y() + 100, box.width() - 24, 22), s["detail"], 12, _c(C.TEXT_DIM))
        m = max(1, len(self.stats))
        wide = (w - (m - 1) * 12) / m
        for i, (label, value, colour) in enumerate(self.stats):
            box = QRectF(i * (wide + 12) + 0.5, 150.5, wide - 1, 84)
            self._plate(p, box, colour or C.PRI)
            _text(p, QRectF(box.x() + 16, box.y() + 8, box.width() - 24, 44), value, 34, _c(colour or C.PRI),
                  QFont.Weight.Bold)
            _text(p, QRectF(box.x() + 16, box.y() + 54, box.width() - 24, 20), label.upper(), 10 if box.width() >= 180 else 9,
                  _c(C.TEXT_MED), QFont.Weight.DemiBold, spacing=2 if box.width() >= 180 else 0.5)
            for k in range(14):                              # a little moving trace in the corner
                tall = 4 + 16 * abs(math.sin(t * 1.6 + k * 0.5 + i))
                p.fillRect(QRectF(box.right() - 86 + k * 5.4, box.y() + 44 - tall, 3, tall),
                           _c(colour or C.PRI, 0.28))

    def _plate(self, p, box: QRectF, colour: str) -> None:
        cut = 14.0
        path = QPainterPath(QPointF(box.x() + cut, box.y()))
        for x, y in ((box.right(), box.y()), (box.right(), box.bottom() - cut), (box.right() - cut, box.bottom()),
                     (box.x(), box.bottom()), (box.x(), box.y() + cut)):
            path.lineTo(x, y)
        path.closeSubpath()
        fill = QLinearGradient(box.topLeft(), box.bottomRight())
        fill.setColorAt(0, _c(colour, 0.16))
        fill.setColorAt(0.6, _c(C.PANEL2, 1.0))
        p.setBrush(QBrush(fill))
        p.setPen(QPen(_c(C.BORDER_B, 0.9), 1))
        p.drawPath(path)
        p.setPen(QPen(_c(colour), 2.5))
        p.drawLine(QPointF(box.x() + cut, box.y() + 1), QPointF(box.x() + cut + 46, box.y() + 1))


class Backdrop(QWidget):
    """A faint grid and two soft lights behind a page."""

    def paintEvent(self, _):
        p = QPainter(self)
        w, h = self.width(), self.height()
        p.fillRect(self.rect(), _c(C.BG))
        for x, y, a in ((w * 0.85, 0, 0.13), (0, h, 0.09)):
            glow = QRadialGradient(x, y, max(w, h) * 0.6)
            glow.setColorAt(0, _c(C.PRI, a))
            glow.setColorAt(1, _c(C.PRI, 0))
            p.fillRect(self.rect(), glow)
        p.setPen(QPen(_c(C.PRI, 0.055), 1))
        for x in range(0, w, 38):
            p.drawLine(x, 0, x, h)
        for y in range(0, h, 38):
            p.drawLine(0, y, w, y)
