"""The handover scenes for Great Sage, Friday and JARVIS coming back from either."""
from __future__ import annotations

import math
import time

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import QWidget

from gui import persona_scene
from gui.style import px_font

SWITCH_AT = 3.0          # plugins/persona.py changes identity here, while the screen is covered
TOTAL = 4.4

_SCENES = {
    "sage": ("#0d0624", "#c9b0ff", ["analysing request…", "unfolding archive", "linking thought to thought"],
             "GREAT SAGE", "at your service"),
    "friday": ("#1a0b00", "#ffc266", ["handover requested", "moving systems across", "tactical suite online"],
               "F.R.I.D.A.Y.", "online, boss"),
    "jarvis_back": ("#021421", "#8fe2ff", ["closing session", "restoring core", "voice restored"],
                    "J.A.R.V.I.S.", "welcome back"),
}


def _clamp(v: float) -> float:
    return max(0.0, min(1.0, v))


class PersonaFX(QWidget):
    finished = pyqtSignal()

    def __init__(self, parent: QWidget, kind: str, snapshot: QPixmap | None = None):
        super().__init__(parent)
        self.kind = kind if kind in _SCENES else "jarvis_back"
        self.snap = snapshot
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
        bg, ink, lines, name, sub = _SCENES[self.kind]
        fade = _clamp((TOTAL - t) / 0.8)
        cover = _clamp(t / 0.6) * fade
        base = QColor(bg)
        base.setAlphaF(cover)
        p.fillRect(self.rect(), base)
        w, h = self.width(), self.height()
        cx, cy = w / 2, h * 0.45
        r = min(w, h) * 0.2
        p.setOpacity(fade)
        col = QColor(ink)
        for i in range(3):                       # rings that draw themselves
            u = _clamp((t - 0.3 - i * 0.25) / 0.9)
            p.setPen(QPen(col, 2 if i else 3))
            rr = r * (1.25 + i * 0.22)
            p.drawArc(QRectF(cx - rr, cy - rr, rr * 2, rr * 2), int((90 + t * 40 * (-1) ** i) * 16),
                      int(-360 * u * 16))
        if self.kind == "friday":
            sweep = (t * 0.9) % 1.0
            p.fillRect(QRectF(0, h * sweep, w, 3), col)
        grow = _clamp((t - 0.8) / 1.0)
        if grow > 0:
            style = "friday" if self.kind == "friday" else "sage"
            if self.kind == "jarvis_back":
                p.setPen(QPen(col, 4))
                for k in range(3):
                    rr = r * grow * (0.3 + k * 0.28)
                    p.drawArc(QRectF(cx - rr, cy - rr, rr * 2, rr * 2), int(t * 220 * (k + 1) * 16) % 5760, 250 * 16)
            else:
                persona_scene.paint(p, style, cx, cy, r * (1 - (1 - grow) ** 3), 0.5, True)
        p.setPen(col)
        p.setFont(px_font(14))
        for i, line in enumerate(lines):
            if t > 0.5 + i * 0.7:
                p.drawText(QRectF(20, 14 + i * 22, w - 40, 22), Qt.AlignmentFlag.AlignLeft, "› " + line)
        u = _clamp((t - 2.0) / 0.9)
        if u > 0:
            p.setFont(px_font(min(54, int(w / 13)), QFont.Weight.Bold))
            p.setPen(QColor("#ffffff"))
            p.drawText(QRectF(0, cy + r * 1.75, w, 70), Qt.AlignmentFlag.AlignHCenter, name[:int(len(name) * u + 0.999)])
            p.setFont(px_font(17))
            p.setPen(col)
            p.drawText(QRectF(0, cy + r * 1.75 + 68, w, 30), Qt.AlignmentFlag.AlignHCenter, sub if u >= 1 else "")
        p.end()
