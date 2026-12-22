"""The handover scenes for Great Sage, Friday and JARVIS coming back from either. Original designs."""
from __future__ import annotations

import math
import random
import time

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPixmap, QRadialGradient
from PyQt6.QtWidgets import QWidget

from gui import persona_scene
from gui.style import px_font

SWITCH_AT = 3.0          # plugins/persona.py changes identity here, while the screen is covered
TOTAL = 5.6
TAU = math.pi * 2


def _clamp(v: float) -> float:
    return max(0.0, min(1.0, v))


def _ease(v: float) -> float:
    return 1 - (1 - _clamp(v)) ** 3


def _c(hex_, a: float = 1.0) -> QColor:
    c = QColor(hex_)
    c.setAlphaF(_clamp(a))
    return c


class PersonaFX(QWidget):
    finished = pyqtSignal()

    def __init__(self, parent: QWidget, kind: str, snapshot: QPixmap | None = None):
        super().__init__(parent)
        self.kind = kind if kind in ("sage", "friday") else "jarvis_back"
        self.snap = snapshot
        rng = random.Random(7)
        self.stars = [(rng.random(), rng.random(), rng.uniform(0.2, 1.0), rng.random() * TAU) for _ in range(170)]
        self.t0 = time.time()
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
        if time.time() - self.t0 >= TOTAL:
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
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        t = time.time() - self.t0
        fade = _clamp((TOTAL - t) / 0.7)
        w, h = self.width(), self.height()
        cx, cy, r = w / 2, h * 0.45, min(w, h) * 0.21
        p.setOpacity(fade)
        {"sage": self._sage, "friday": self._friday, "jarvis_back": self._jarvis}[self.kind](p, t, w, h, cx, cy, r)
        flash = 1 - abs(t - SWITCH_AT) / 0.28            # the moment of the switch
        if flash > 0:
            p.fillRect(self.rect(), _c("#ffffff", flash * 0.85))
        p.end()

    def _title(self, p, t, w, cy, r, name, sub, ink) -> None:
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

    def _log(self, p, t, lines, ink) -> None:
        p.setFont(px_font(14))
        p.setPen(_c(ink))
        for i, line in enumerate(lines):
            u = _clamp((t - 0.5 - i * 0.55) * 2.5)
            if u > 0:
                p.drawText(QRectF(22, 14 + i * 22, 420, 22), Qt.AlignmentFlag.AlignLeft,
                           "› " + line[:int(len(line) * u)])

    # ── Great Sage: a night sky that reads itself into a circle of runes ──────
    def _sage(self, p, t, w, h, cx, cy, r) -> None:
        g = QRadialGradient(cx, cy, max(w, h) * 0.75)
        g.setColorAt(0, _c("#2a1466", _clamp(t / 0.5)))
        g.setColorAt(1, _c("#05010f", _clamp(t / 0.5)))
        p.fillRect(self.rect(), g)
        pull = _ease((t - 1.4) / 1.6)
        for sx, sy, size, phase in self.stars:            # stars fall into the centre
            x, y = sx * w, sy * h
            x, y = x + (cx - x) * pull * size * 0.92, y + (cy - y) * pull * size * 0.92
            p.setPen(QPen(_c("#e6d8ff", 0.3 + 0.6 * abs(math.sin(t * 2 + phase))), 1 + size * 2))
            tail = 0.10 * pull * size if t < SWITCH_AT else 0
            p.drawLine(QPointF(x, y), QPointF(x - (cx - x) * tail, y - (cy - y) * tail))
        if t < SWITCH_AT:
            p.setPen(QPen(_c("#8f6cff", 0.35), 1))       # constellation lines
            for i in range(0, 40, 2):
                if t > 0.4 + i * 0.04:
                    a, b = self.stars[i], self.stars[i + 1]
                    if abs(a[0] - b[0]) < 0.35:
                        p.drawLine(QPointF(a[0] * w, a[1] * h), QPointF(b[0] * w, b[1] * h))
        for i, (rr, speed) in enumerate(((1.62, 14), (1.38, -22), (1.16, 34))):
            u = _ease((t - 0.3 - i * 0.3) / 1.1)
            box = QRectF(cx - r * rr, cy - r * rr, r * rr * 2, r * rr * 2)
            p.setPen(QPen(_c("#c9b0ff"), 2.4 - i * 0.6))
            p.drawArc(box, int((90 + t * speed) * 16), int(-360 * u * 16))
            p.setFont(px_font(max(9, int(r * 0.09))))
            for k in range(int(28 * u)):                  # made-up runes riding the ring
                a = k / 28 * 360 + t * speed
                p.save()
                p.translate(cx, cy)
                p.rotate(a)
                p.translate(0, -r * (rr - 0.09))
                p.setPen(_c("#ffd66b" if k % 7 == 0 else "#b79cff"))
                p.drawText(QRectF(-12, -10, 24, 20), Qt.AlignmentFlag.AlignCenter, "◇△○✧⊙⋈≡⌬∴⟁"[(k + i * 3) % 10])
                p.restore()
        for k in range(9):                               # pages of light circling in
            u = _ease((t - 0.8 - k * 0.12) / 1.3)
            if 0 < u and t < SWITCH_AT:
                a, d = k / 9 * TAU + t * 0.9, r * (3.2 - 2.1 * u)
                p.save()
                p.translate(cx + math.cos(a) * d, cy + math.sin(a) * d * 0.7)
                p.rotate(math.degrees(a) + 90)
                p.setPen(QPen(_c("#f2e9ff", 0.9 * (1 - u * 0.5)), 1.4))
                p.setBrush(_c("#8f6cff", 0.25))
                p.drawRect(QRectF(-r * 0.14, -r * 0.1, r * 0.28, r * 0.2))
                for row in (-1, 0, 1):
                    p.drawLine(QPointF(-r * 0.09, row * r * 0.045), QPointF(r * 0.09, row * r * 0.045))
                p.restore()
        p.setBrush(Qt.BrushStyle.NoBrush)
        for k in range(3):                               # shockwave
            u = _clamp((t - SWITCH_AT - k * 0.16) / 1.0)
            if 0 < u < 1:
                p.setPen(QPen(_c("#ffd66b", 1 - u), 6 * (1 - u) + 1))
                p.drawEllipse(QPointF(cx, cy), r * (0.4 + u * 4), r * (0.4 + u * 4))
        grow = _ease((t - 1.6) / 1.4)
        if grow > 0:
            persona_scene.paint(p, "sage", cx, cy, r * grow, 0.35 + 0.3 * math.exp(-abs(t - SWITCH_AT) * 2), t < SWITCH_AT)
        self._log(p, t, ["request received", "analysing…", "unfolding archive", "report: ready"], "#c9b0ff")
        self._title(p, t, w, cy, r, "GREAT SAGE", "report: at your service", "#c9b0ff")

    # ── Friday: armour-plate tiles, a boot checklist and a target lock ────────
    def _friday(self, p, t, w, h, cx, cy, r) -> None:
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
        self._log(p, t, ["handover requested", "moving systems across", "tactical suite online"], "#ffc266")
        self._title(p, t, w, cy, r, "F.R.I.D.A.Y.", "online, boss", "#ffc266")

    def _jarvis(self, p, t, w, h, cx, cy, r) -> None:
        p.fillRect(self.rect(), _c("#021421", _clamp(t / 0.5)))
        p.setBrush(Qt.BrushStyle.NoBrush)
        for k in range(5):
            u = _ease((t - 0.4 - k * 0.22) / 1.2)
            rr = r * (0.35 + k * 0.26)
            p.setPen(QPen(_c("#8fe2ff"), 4 if k % 2 == 0 else 1.5))
            p.drawArc(QRectF(cx - rr, cy - rr, rr * 2, rr * 2), int((t * 90 * (k + 1) * (-1) ** k) * 16) % 5760,
                      int(300 * u * 16))
        self._log(p, t, ["closing session", "restoring core", "voice restored"], "#8fe2ff")
        self._title(p, t, w, cy, r, "J.A.R.V.I.S.", "welcome back", "#8fe2ff")
