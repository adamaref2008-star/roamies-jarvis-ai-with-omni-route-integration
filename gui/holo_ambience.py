"""gui/holo_ambience.py — what makes the Holo Lab feel like a room you are standing in.

Behind the experience: a floor and ceiling running off into the distance that shift as your hand
moves, and dust at different depths that your hands push aside. In front: light trails from your
fingertips, a turning ring round each hand, a shockwave on every pinch, and a scan when the tool
changes. Everything is cheap strokes; nothing here touches the experiences themselves.
"""
from __future__ import annotations

import math
import random
import time
from collections import deque

from PyQt6.QtCore import QLineF, QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QLinearGradient, QPainter, QPen, QPolygonF

from gui.style import px_font

DUST = 150
TRAIL = 14


def _a(colour: QColor, alpha: float) -> QColor:
    c = QColor(colour)
    c.setAlpha(int(max(0, min(255, alpha))))
    return c


class Ambience:
    def __init__(self, seed: int = 8):
        rng = random.Random(seed)
        # x, y in 0..1, depth 0.2 (far) .. 1 (near), and a pushed-away velocity
        self.dust = [[rng.random(), rng.random(), 0.2 + 0.8 * rng.random() ** 2, 0.0, 0.0] for _ in range(DUST)]
        self.look = [0.5, 0.5]              # where the "viewer" leans, eased towards the hands
        self.trails: dict = {}
        self.waves: list = []               # [x, y, born]
        self.pinched: dict = {}
        self.switched = 0.0
        self.title = ""
        self._last = time.monotonic()

    def switch(self, title: str) -> None:
        self.switched, self.title = time.monotonic(), title

    # ── once a frame ──
    def step(self, hands: list) -> None:
        now = time.monotonic()
        dt, self._last = min(0.1, now - self._last), now
        want = [sum(h.x for h in hands) / len(hands), sum(h.y for h in hands) / len(hands)] if hands else \
               [0.5 + 0.12 * math.sin(now * 0.23), 0.5 + 0.08 * math.sin(now * 0.31)]
        for k in (0, 1):
            self.look[k] += (want[k] - self.look[k]) * min(1.0, dt * 4)
        for d in self.dust:
            for h in hands:
                dx, dy = d[0] - h.x, d[1] - h.y
                far = math.hypot(dx, dy)
                if 0.001 < far < 0.13:
                    push = (0.13 - far) * d[2] * 2.2 * dt / far
                    d[3] += dx * push
                    d[4] += dy * push
            d[0] = (d[0] + d[3] + 0.004 * d[2] * math.sin(now * 0.4 + d[1] * 9) * dt * 10) % 1.0
            d[1] = (d[1] + d[4] - 0.012 * d[2] * dt) % 1.0
            d[3] *= 0.9
            d[4] *= 0.9
        seen = set()
        for n, h in enumerate(hands):
            for k, tip in enumerate(h.tips or [(h.x, h.y)]):
                key = (n, k)
                seen.add(key)
                self.trails.setdefault(key, deque(maxlen=TRAIL)).append(tip)
            if h.pinch and not self.pinched.get(n):
                self.waves.append([h.x, h.y, now])
            self.pinched[n] = bool(h.pinch)
        for key in [k for k in self.trails if k not in seen]:
            del self.trails[key]
        self.waves = [w for w in self.waves if now - w[2] < 0.7][-8:]

    # ── behind the experience ──
    def back(self, p: QPainter, W: int, H: int, main: QColor) -> None:
        t = time.monotonic()
        vx = W * (0.5 - (self.look[0] - 0.5) * 0.22)          # the vanishing point leans away from you
        vy = H * (0.52 - (self.look[1] - 0.5) * 0.12)
        smooth = p.testRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, False)    # hairlines: a third of the cost
        for edge, strength in ((H, 1.0), (0, 0.45)):          # floor, then a fainter ceiling
            for near, alpha in ((0.16, 26), (0.5, 62), (1.0, 0)):     # spokes, brighter as they come closer
                if alpha:
                    far = near + (0.34 if near < 0.3 else 0.5)
                    p.setPen(QPen(_a(main, alpha * strength * 1.6), 1))
                    p.drawLines([QLineF(vx + W * (i / 8 - 1.0) * near * 1.25, vy + (edge - vy) * near,
                                        vx + W * (i / 8 - 1.0) * far * 1.25, vy + (edge - vy) * far)
                                 for i in range(17)])
            for k in range(9):                                # rungs gliding towards you
                u = ((k + t * 0.45) % 9) / 9
                y = vy + (edge - vy) * (0.16 + 0.84 * u * u)
                p.setPen(QPen(_a(main, (20 + 110 * u) * strength), 1))
                p.drawLine(QLineF(0, y, W, y))
        p.setRenderHint(QPainter.RenderHint.Antialiasing, smooth)
        p.setBrush(Qt.BrushStyle.NoBrush)
        floor = QPointF(W / 2 + (vx - W / 2) * 0.4, H * 0.86)  # the turning platform
        for n, (size, speed) in enumerate(((0.36, 22), (0.27, -34), (0.17, 55))):
            box = QRectF(floor.x() - W * size, floor.y() - H * size * 0.28, W * size * 2, H * size * 0.56)
            p.setPen(QPen(_a(main, 34 + n * 14), 2))
            for k in range(3):
                p.drawArc(box, int((t * speed + k * 120) * 16), 74 * 16)
        for x, y, depth, _vx, _vy in self.dust:
            sx = (x + (0.5 - self.look[0]) * 0.07 * depth) * W
            sy = (y + (0.5 - self.look[1]) * 0.05 * depth) * H
            p.setPen(QPen(_a(main, 40 + 150 * depth), 0.8 + 2.6 * depth, Qt.PenStyle.SolidLine,
                          Qt.PenCapStyle.RoundCap))
            p.drawPoint(QPointF(sx, sy))

    # ── in front of it ──
    def front(self, p: QPainter, W: int, H: int, main: QColor, hot: QColor, hands: list) -> None:
        t = time.monotonic()
        for pts in self.trails.values():
            line = [QPointF(x * W, y * H) for x, y in pts]
            for i in range(1, len(line)):
                u = i / len(line)
                p.setPen(QPen(_a(main, 190 * u), 1 + 6 * u, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                p.drawLine(line[i - 1], line[i])
        p.setBrush(Qt.BrushStyle.NoBrush)
        for h in hands:
            c = QPointF(h.x * W, h.y * H)
            colour = hot if h.pinch else main
            r = 26 if h.pinch else 40
            box = QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r)
            p.setPen(QPen(_a(colour, 210), 2.2))
            for k in range(3):
                p.drawArc(box, int((t * 140 + k * 120) * 16), 56 * 16)
            p.setPen(QPen(_a(colour, 80), 1))
            p.drawEllipse(c, r + 8, r + 8)
        for x, y, born in self.waves:
            u = (t - born) / 0.7
            c, r = QPointF(x * W, y * H), 14 + u * H * 0.16
            p.setPen(QPen(_a(hot, 220 * (1 - u)), 1 + 4 * (1 - u)))
            p.drawEllipse(c, r, r)
            p.drawPolygon(QPolygonF([QPointF(c.x() + math.cos(k * math.pi / 3 + u) * r * 0.7,
                                             c.y() + math.sin(k * math.pi / 3 + u) * r * 0.7) for k in range(6)]))
        since = t - self.switched
        if since < 0.9:                                        # the new tool scans in
            u = since / 0.9
            y = H * u
            band = QLinearGradient(0, y - H * 0.18, 0, y)
            band.setColorAt(0, _a(main, 0))
            band.setColorAt(1, _a(main, 90 * (1 - u * 0.5)))
            p.fillRect(QRectF(0, y - H * 0.18, W, H * 0.18), band)
            p.setPen(QPen(_a(main, 255 * (1 - u)), 2))
            p.drawLine(QLineF(0, y, W, y))
            p.setFont(px_font(30, 700, spacing=10))
            p.setPen(_a(QColor("white"), 255 * math.sin(math.pi * min(1.0, u * 1.15)) ** 0.6 if u < 0.87 else 0))
            p.drawText(QRectF(0, H * 0.4, W, 60), Qt.AlignmentFlag.AlignCenter, self.title.upper())
        p.setPen(QPen(_a(main, 170), 2))                       # the frame of the visor
        for x, dx in ((10, 1), (W - 10, -1)):
            for y, dy in ((10, 1), (H - 10, -1)):
                p.drawLine(QLineF(x, y, x + 34 * dx, y))
                p.drawLine(QLineF(x, y, x, y + 34 * dy))
