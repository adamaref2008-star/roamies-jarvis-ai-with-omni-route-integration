"""A short arrival scene over the mini window whenever the assistant changes. All drawn here."""
from __future__ import annotations

import math
import random
import time

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import (QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QPolygonF,
                         QRadialGradient)
from PyQt6.QtWidgets import QWidget

LASTS = 4.6                                     # long enough to read what they say
SWITCH_AT = 1.3                                  # the window changes colour while it is covered
SCENES = {"jarvis": ("JARVIS", "#3fd0ff", "All systems yours again."),
          "ultron": ("ULTRON", "#ff3b3b", "I'll take it from here."),
          "friday": ("FRIDAY", "#ff9d2e", "Morning! What are we doing?"),
          "nova": ("EV", "#e45cff", "Hiii! I'm here!")}


def scene_for(kind: str) -> str:
    """The takeover's name for a switch -> one of the four scenes."""
    kind = str(kind or "").lower()
    return "jarvis" if kind.startswith("jarvis") else "nova" if kind in ("ev", "nova") else kind


def ease(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


class MiniScene(QWidget):
    switched = pyqtSignal()
    finished = pyqtSignal()

    def __init__(self, parent: QWidget, kind: str, face: QPixmap | None = None):
        super().__init__(parent)
        self.kind = scene_for(kind)
        self.name, color, self.line = SCENES.get(self.kind, SCENES["jarvis"])
        self.color = QColor(color)
        self.face = face if face is not None and not face.isNull() else None
        self._t0, self._switched, self.fixed_t = 0.0, False, None
        self._rng = random.Random(7)
        self._bits = [(self._rng.random(), self._rng.random(), self._rng.random()) for _ in range(60)]
        self.setGeometry(parent.rect())
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._step)

    def start(self) -> None:
        self._t0 = time.monotonic()
        self.show()
        self.raise_()
        self._timer.start(16)

    def _now(self) -> float:
        return self.fixed_t if self.fixed_t is not None else time.monotonic() - self._t0

    def _step(self) -> None:
        t = self._now()
        if t >= SWITCH_AT and not self._switched:
            self._switched = True
            self.switched.emit()
        if t >= LASTS:
            self._timer.stop()
            self.hide()
            self.finished.emit()
            self.deleteLater()
            return
        self.update()

    def mousePressEvent(self, e):                # a click skips it
        self._t0 = time.monotonic() - LASTS
        e.accept()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        t, w, h = self._now(), self.width(), self.height()
        p.setOpacity(1.0 - ease((t - (LASTS - 0.5)) / 0.5))
        shape = QPainterPath()
        shape.addRoundedRect(QRectF(1, 1, w - 2, h - 2), 26, 26)
        p.setClipPath(shape)
        getattr(self, "_" + (self.kind if self.kind in SCENES else "jarvis"))(p, t, w, h)
        self._arrive(p, t, w, h)

    def _arrive(self, p: QPainter, t: float, w: int, h: int) -> None:
        """The face pops in and the name is typed out."""
        k = ease((t - 1.0) / 0.45)
        if k <= 0:
            return
        centre = QPointF(w / 2, h * 0.42)
        side = w * 0.46 * (k + math.sin(k * math.pi) * 0.18)
        glow = QRadialGradient(centre, side)
        tint = QColor(self.color)
        tint.setAlpha(int(170 * k))
        glow.setColorAt(0.2, tint)
        tint.setAlpha(0)
        glow.setColorAt(1, tint)
        p.fillRect(self.rect(), glow)
        if self.face is not None:
            bob = math.sin(t * 5) * 5
            p.drawPixmap(QRectF(centre.x() - side / 2, centre.y() - side / 2 + bob, side, side), self.face,
                         QRectF(self.face.rect()))
        font = QFont(p.font())
        font.setPixelSize(max(16, int(w * 0.12)))
        font.setBold(True)
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 6)
        p.setFont(font)
        shown = self.name[:max(0, int((t - 1.3) * 14))]
        box = QRectF(0, h * 0.64, w, font.pixelSize() * 1.5)
        p.setPen(QColor(0, 0, 0, 200))
        p.drawText(box.translated(2, 3), int(Qt.AlignmentFlag.AlignCenter), shown)
        p.setPen(QColor("#ffffff"))
        p.drawText(box, int(Qt.AlignmentFlag.AlignCenter), shown)
        font.setPixelSize(max(11, int(w * 0.04)))
        font.setBold(False)
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 0)
        p.setFont(font)
        ink = QColor(self.color).lighter(150)
        ink.setAlpha(int(255 * ease((t - 1.9) / 0.4)))
        p.setPen(ink)
        p.drawText(QRectF(18, h * 0.745, w - 36, h * 0.15),
                   int(Qt.AlignmentFlag.AlignCenter) | int(Qt.TextFlag.TextWordWrap), self.line)

    # ── JARVIS: a calm blue lattice builds itself, then a scan passes down ──
    def _jarvis(self, p, t, w, h):
        p.fillRect(self.rect(), QColor(4, 12, 26, int(255 * ease(t / 0.3))))
        r, far = 22.0, math.hypot(w, h) / 2
        row = 0
        y = 0.0
        while y < h + r:
            x = (r * 0.866) * (row % 2)
            while x < w + r:
                order = math.hypot(x - w / 2, y - h / 2) / far
                k = ease((t - (1 - order) * 0.9) / 0.35)
                if k > 0:
                    hexagon = QPolygonF([QPointF(x + math.cos(i * math.pi / 3 + math.pi / 6) * r * 0.92 * k,
                                                 y + math.sin(i * math.pi / 3 + math.pi / 6) * r * 0.92 * k)
                                         for i in range(6)])
                    c = QColor(self.color)
                    pulse = max(0.0, 1 - abs(order - (t * 0.8) % 1.4) * 5)
                    c.setAlpha(int(45 + 160 * pulse))
                    p.setPen(QPen(c, 1.3))
                    c.setAlpha(int(12 + 70 * pulse))
                    p.setBrush(c)
                    p.drawPolygon(hexagon)
                x += r * 1.732
            y += r * 1.5
            row += 1
        line = (t * 0.75 % 1.0) * h
        beam = QLinearGradient(0, line - 40, 0, line)
        beam.setColorAt(0, QColor(63, 208, 255, 0))
        beam.setColorAt(1, QColor(190, 240, 255, 150))
        p.fillRect(QRectF(0, line - 40, w, 40), beam)

    # ── ULTRON: the picture tears, red shards slam shut and cracks burn through ──
    def _ultron(self, p, t, w, h):
        p.fillRect(self.rect(), QColor(10, 0, 0, int(255 * ease(t / 0.25))))
        for i, (a, b, c) in enumerate(self._bits[:14]):          # torn strips
            if t < 1.0 and (int(t * 20) + i) % 3 == 0:
                p.fillRect(QRectF((c - 0.5) * 60, a * h, w, 3 + b * 14), QColor(255, int(30 * b), 40, 170))
        shut = ease((t - 0.25) / 0.5) - 0.55 * ease((t - 1.0) / 0.6)
        for side in (0, 1):
            edge = [QPointF(0, 0)]
            for i in range(9):
                reach = w * (0.5 if i % 2 else 0.66) * shut
                edge.append(QPointF(reach, h * i / 8))
            edge.append(QPointF(0, h))
            if side:
                edge = [QPointF(w - q.x(), q.y()) for q in edge]
            p.setBrush(QColor(52, 4, 8))
            p.setPen(QPen(self.color, 2.5))
            p.drawPolygon(QPolygonF(edge))
        grow = ease((t - 0.8) / 0.8)
        for i in range(11):                                      # cracks from the middle
            angle = i * 0.571 + self._bits[i][0] * 0.3
            at = QPointF(w / 2, h * 0.42)
            path = QPainterPath(at)
            for step in range(1, 8):
                if step / 7 > grow:
                    break
                angle += (self._bits[(i * 7 + step) % 60][1] - 0.5) * 0.8
                at = QPointF(at.x() + math.cos(angle) * w * 0.11, at.y() + math.sin(angle) * w * 0.11)
                path.lineTo(at)
            p.setBrush(Qt.BrushStyle.NoBrush)
            for width, alpha in ((6, 55), (2, 230)):
                p.setPen(QPen(QColor(255, 60, 50, alpha), width))
                p.drawPath(path)
        if 0.72 < t < 0.95:
            p.fillRect(self.rect(), QColor(255, 80, 60, int(200 * (0.95 - t) / 0.23)))

    # ── FRIDAY: sunrise, turning rays and a bouncing voice line ──
    def _friday(self, p, t, w, h):
        sky = QLinearGradient(0, 0, 0, h)
        rise = ease(t / 1.2)
        sky.setColorAt(0, QColor(36, 14, 40, int(255 * ease(t / 0.3))))
        sky.setColorAt(1, QColor(int(90 + 140 * rise), int(30 + 80 * rise), 30, int(255 * ease(t / 0.3))))
        p.fillRect(self.rect(), sky)
        sun = QPointF(w / 2, h * (1.15 - 0.73 * rise))
        p.setPen(Qt.PenStyle.NoPen)
        for i in range(16):
            a = i * math.pi / 8 + t * 0.35
            p.setBrush(QColor(255, 190, 90, 40))
            p.drawPolygon(QPolygonF([sun] + [QPointF(sun.x() + math.cos(a + d) * h, sun.y() + math.sin(a + d) * h)
                                             for d in (-0.09, 0.09)]))
        disc = QRadialGradient(sun, w * 0.34)
        disc.setColorAt(0, QColor("#fff3c4"))
        disc.setColorAt(0.6, QColor("#ffae3a"))
        disc.setColorAt(1, QColor(255, 140, 40, 0))
        p.setBrush(disc)
        p.drawEllipse(sun, w * 0.34, w * 0.34)
        for i in range(27):
            tall = (8 + 42 * abs(math.sin(t * 7 + i * 0.7)) * math.sin((i + 1) / 28 * math.pi)) * rise
            p.setBrush(QColor(255, 214, 140, 220))
            p.drawRoundedRect(QRectF(w * 0.06 + i * w * 0.033, h * 0.88 - tall / 2, w * 0.018, tall), 3, 3)

    # ── EV: ribbons swirl, little paw prints trot across and hearts float up ──
    def _nova(self, p, t, w, h):
        back = QLinearGradient(0, 0, w, h)
        back.setColorAt(0, QColor(50, 10, 66, int(255 * ease(t / 0.3))))
        back.setColorAt(1, QColor(22, 8, 40, int(255 * ease(t / 0.3))))
        p.fillRect(self.rect(), back)
        p.setBrush(Qt.BrushStyle.NoBrush)
        for i, color in enumerate(("#ff7ad9", "#b06bff", "#6fe7ff")):
            path = QPainterPath()
            for step in range(int(60 * ease((t - i * 0.12) / 1.0)) + 1):
                u = step / 60
                x, y = u * w * 1.1 - w * 0.05, h * (0.2 + i * 0.27) + math.sin(u * 7 + t * 4 + i * 2) * h * 0.09
                path.moveTo(x, y) if step == 0 else path.lineTo(x, y)
            p.setPen(QPen(QColor(color), 7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawPath(path)
        p.setPen(Qt.PenStyle.NoPen)
        for i in range(8):                                       # paw prints, one step at a time
            k = ease((t - 0.3 - i * 0.14) / 0.2)
            if k > 0:
                x, y = w * (0.08 + i * 0.12), h * (0.93 - i * 0.012) + (10 if i % 2 else -10)
                p.setBrush(QColor(255, 214, 244, int(220 * k)))
                p.drawEllipse(QPointF(x, y), 7 * k, 6 * k)
                for dx, dy in ((-7, -8), (0, -11), (7, -8)):
                    p.drawEllipse(QPointF(x + dx * k, y + dy * k), 3 * k, 3.4 * k)
        for i, (a, b, c) in enumerate(self._bits[:22]):
            u = (t * (0.35 + b * 0.4) + c) % 1
            x, y, s = a * w + math.sin(t * 3 + i) * 8, h * (1 - u), 4 + b * 6
            heart = QPainterPath(QPointF(x, y + s * 0.8))
            heart.cubicTo(x - s * 1.5, y - s * 0.2, x - s * 0.6, y - s * 1.2, x, y - s * 0.35)
            heart.cubicTo(x + s * 0.6, y - s * 1.2, x + s * 1.5, y - s * 0.2, x, y + s * 0.8)
            p.setBrush(QColor(255, 120, 200, int(200 * (1 - u) * ease(t / 0.6))))
            p.drawPath(heart)
