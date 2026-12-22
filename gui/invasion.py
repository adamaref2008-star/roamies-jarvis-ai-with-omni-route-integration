"""Ultron creeping over the screen: cables that grow in from the edges, with light running along
them, and tiles of the picture being eaten. Used by the takeover scene and by his interface."""
from __future__ import annotations

import math
import random
import time

from PyQt6.QtCore import QEvent, QPointF, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPixmap
from PyQt6.QtWidgets import QWidget

RED = "#ff2438"


def _c(h: str, a: float = 1.0) -> QColor:
    c = QColor(h)
    c.setAlphaF(max(0.0, min(1.0, a)))
    return c


_cache: dict = {}


def _paths(w: int, h: int) -> list:
    """(points, width) for every cable; the same for the same screen size."""
    key = (w, h)
    if key not in _cache:
        if len(_cache) > 4:
            _cache.clear()
        rng = random.Random(11)
        out = []
        for i in range(28):
            side = i % 4
            f = (i // 4 + rng.random()) / 7
            x, y = ((w * f, -10), (w + 10, h * f), (w * (1 - f), h + 10), (-10, h * (1 - f)))[side]
            aim = math.atan2(h * 0.5 - y, w * 0.5 - x) + rng.uniform(-0.6, 0.6)
            reach = rng.uniform(0.24, 0.46) * min(w, h) * 1.3
            points, turn = [(x, y)], 0.0
            for _ in range(14):
                turn = turn * 0.6 + rng.uniform(-0.45, 0.45)
                x += math.cos(aim + turn) * reach / 14
                y += math.sin(aim + turn) * reach / 14
                points.append((x, y))
            out.append((points, rng.uniform(7, 17)))
        _cache[key] = out
    return _cache[key]


def _upto(points, grow: float) -> QPainterPath:
    path = QPainterPath(QPointF(*points[0]))
    span = grow * (len(points) - 1)
    for i in range(1, len(points)):
        if i > span + 1:
            break
        k = min(1.0, span - (i - 1))
        (x0, y0), (x1, y1) = points[i - 1], points[i]
        path.lineTo(x0 + (x1 - x0) * k, y0 + (y1 - y0) * k)
    return path


def cables(p: QPainter, w: float, h: float, grow: float, alpha: float = 1.0) -> None:
    if grow <= 0 or alpha <= 0:
        return
    p.save()
    p.setBrush(Qt.BrushStyle.NoBrush)
    for points, width in _paths(int(w), int(h)):
        path = _upto(points, min(1.0, grow))
        for colour, scale, a in (("#05060a", 1.35, 1.0), ("#3a404c", 0.85, 1.0), ("#7d8595", 0.3, 0.8),
                                 (RED, 0.11, 0.95)):
            p.setPen(QPen(_c(colour, a * alpha), width * scale, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                          Qt.PenJoinStyle.RoundJoin))
            p.drawPath(path)
    p.restore()


def pulses(p: QPainter, w: float, h: float, t: float, grow: float, alpha: float = 1.0) -> None:
    p.save()
    p.setPen(Qt.PenStyle.NoPen)
    for i, (points, width) in enumerate(_paths(int(w), int(h))):
        at = ((t * 0.55 + i * 0.37) % 1.0) * min(1.0, grow) * (len(points) - 1)
        j = min(int(at), len(points) - 2)
        k = at - j
        x = points[j][0] + (points[j + 1][0] - points[j][0]) * k
        y = points[j][1] + (points[j + 1][1] - points[j][1]) * k
        for radius, a in ((width * 0.9, 0.25), (width * 0.3, 0.95)):
            p.setBrush(_c(RED, a * alpha))
            p.drawEllipse(QPointF(x, y), radius, radius)
        tx, ty = _upto(points, min(1.0, grow)).currentPosition().x(), _upto(points, min(1.0, grow)).currentPosition().y()
        p.setBrush(_c("#ffd0d5", alpha * (0.5 + 0.5 * math.sin(t * 8 + i))))
        p.drawEllipse(QPointF(tx, ty), width * 0.28, width * 0.28)
    p.restore()


def consume(p: QPainter, w: float, h: float, amount: float, t: float) -> None:
    """Tiles of the picture die from the edges inward, leaving red code."""
    if amount <= 0:
        return
    size = max(36.0, min(w, h) / 13)
    cols, rows = int(w / size) + 1, int(h / size) + 1
    rng = random.Random(5)
    font = QFont("Courier New")
    font.setPixelSize(int(size * 0.3))
    p.save()
    p.setFont(font)
    for row in range(rows):
        for col in range(cols):
            edge = min(col, row, cols - 1 - col, rows - 1 - row) / max(1.0, min(cols, rows) / 2)
            late = edge * 0.75 + rng.random() * 0.3
            k = max(0.0, min(1.0, (amount - late) / 0.12))
            if k <= 0:
                continue
            box = QRectF(col * size, row * size, size + 1, size + 1)
            p.fillRect(box, _c("#0a0204", k * 0.97))
            if k < 1:
                p.fillRect(box, _c(RED, 0.75 * (1 - k)))
            p.setPen(_c(RED, 0.5 * k))
            for line in range(2):
                seed = col * 31 + row * 57 + line * 13 + int(t * 6)
                p.drawText(QPointF(box.x() + size * 0.1, box.y() + size * (0.4 + line * 0.34)),
                           f"{(seed * 2654435761) % 0xFFFFF:05X}")
    p.restore()


def shell_layer(w: int, h: int) -> QPixmap:
    """The cables resting round the edges of his interface, drawn once per size."""
    key = ("shell", w, h)
    if key not in _cache:
        pm = QPixmap(max(1, w), max(1, h))
        pm.fill(Qt.GlobalColor.transparent)
        q = QPainter(pm)
        q.setRenderHint(QPainter.RenderHint.Antialiasing)
        q.setClipRect(QRectF(0, 58, w, h - 142))         # the title and the bottom bar stay readable
        cables(q, w, h, 0.24, 0.85)
        q.end()
        _cache[key] = pm
    return _cache[key]


class Overlay(QWidget):
    """Lies over the whole window while he is in charge. Clicks pass straight through, and it is
    drawn once per size: only the small lights along the edges move."""

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        parent.installEventFilter(self)
        self._tmr = QTimer(self)
        self._tmr.timeout.connect(self.update)

    def set_on(self, on: bool) -> None:
        if on:
            self.setGeometry(self.parentWidget().rect())
            self.show()
            self.raise_()
            self._tmr.start(90)
        else:
            self._tmr.stop()
            self.hide()

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.Resize and self.isVisible():
            self.setGeometry(obj.rect())
            self.raise_()
        return False

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        p.drawPixmap(0, 0, shell_layer(w, h))
        p.setClipRect(QRectF(0, 58, w, h - 142))
        pulses(p, w, h, time.time(), 0.24, 0.8)
