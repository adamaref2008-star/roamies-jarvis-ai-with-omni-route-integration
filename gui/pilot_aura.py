"""gui/pilot_aura.py — the glow around the cursor while the AI is piloting.

Blue for JARVIS, red for Ultron. A small click-through, always-on-top window
that rides on the cursor: a breathing halo, two orbiting sparks and a short
fading trail where the cursor has just been, so you can see the AI's hand move
from across the room. core/pilot_cursor.py colours the cursor itself.
Qt thread only.
"""
from __future__ import annotations

import math
import time
from collections import deque

from PyQt6.QtCore import QPointF, Qt, QTimer
from PyQt6.QtGui import QBrush, QColor, QCursor, QPainter, QPen, QRadialGradient
from PyQt6.QtWidgets import QWidget

_S = 220                      # window size; the cursor sits in the middle


def _a(c: QColor, a: float) -> QColor:
    c = QColor(c)
    c.setAlphaF(max(0.0, min(1.0, a)))
    return c


class PilotAura(QWidget):
    def __init__(self):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setFixedSize(_S, _S)
        self.color = QColor("#1e90ff")
        self._t0 = time.time()
        self._trail: deque = deque(maxlen=14)
        self._tmr = QTimer(self)
        self._tmr.timeout.connect(self._tick)

    def start(self, color: str):
        self.color = QColor(color)
        self._trail.clear()
        self._t0 = time.time()
        self._tick()
        self.show()
        self._tmr.start(16)

    def stop(self):
        self._tmr.stop()
        self.hide()

    def _tick(self):
        p = QCursor.pos()
        self._trail.append((p.x(), p.y(), time.time()))
        self.move(p.x() - _S // 2, p.y() - _S // 2)
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        t = time.time() - self._t0
        c = QPointF(_S / 2 + 6, _S / 2 + 9)          # the middle of the arrow, not its tip
        col = self.color
        breathe = 0.5 + 0.5 * math.sin(t * 3.2)
        # trail: where the hand has just been
        g0 = self.pos()
        now = time.time()
        p.setPen(Qt.PenStyle.NoPen)
        for (x, y, ts) in list(self._trail)[:-1]:
            age = now - ts
            if age > 0.35:
                continue
            q = QPointF(x - g0.x() + 6, y - g0.y() + 9)
            r = 10 * (1 - age / 0.35) + 2
            p.setBrush(QBrush(_a(col, 0.22 * (1 - age / 0.35))))
            p.drawEllipse(q, r, r)
        # halo
        R = 34 + 6 * breathe
        g = QRadialGradient(c, R * 1.9)
        g.setColorAt(0.0, _a(col, 0.42))
        g.setColorAt(0.45, _a(col, 0.18))
        g.setColorAt(1.0, _a(col, 0.0))
        p.setBrush(QBrush(g))
        p.drawEllipse(c, R * 1.9, R * 1.9)
        # ring and orbiting sparks
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(_a(col, 0.55 + 0.3 * breathe), 2.0))
        p.drawEllipse(c, R, R)
        p.setPen(QPen(_a(QColor("#ffffff"), 0.35), 1.0))
        p.drawEllipse(c, R + 7, R + 7)
        for k in range(2):
            a = t * 2.6 + k * math.pi
            s = QPointF(c.x() + math.cos(a) * (R + 7), c.y() + math.sin(a) * (R + 7))
            sg = QRadialGradient(s, 7)
            sg.setColorAt(0.0, _a(QColor("#ffffff"), 0.95))
            sg.setColorAt(0.4, _a(col, 0.8))
            sg.setColorAt(1.0, _a(col, 0.0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(sg))
            p.drawEllipse(s, 7, 7)
        p.end()
