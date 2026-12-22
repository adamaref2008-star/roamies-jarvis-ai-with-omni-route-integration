"""A short arrival scene over the mini window whenever the assistant changes (gui/mini_acts)."""
from __future__ import annotations

import time

from PyQt6.QtCore import QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QPainter, QPainterPath, QPixmap
from PyQt6.QtWidgets import QWidget

from gui import cinema, mini_acts

LASTS = 4.6                                     # long enough to read what they say
SWITCH_AT = 1.3                                  # the window changes colour while it is covered
SCENES = {"jarvis": "All systems yours again.", "ultron": "I'll take it from here.",
          "friday": "Morning! What are we doing?", "nova": "Online. Ready when you are.",
          "spidey": "Hey! Okay, what did I miss?",
          "duo": "Good evening. Hey, you."}


def scene_for(kind: str) -> str:
    """The takeover's name for a switch -> one of the scenes."""
    return cinema.kind_of(kind)


class MiniScene(QWidget):
    switched = pyqtSignal()
    finished = pyqtSignal()

    def __init__(self, parent: QWidget, kind: str, face: QPixmap | None = None):
        super().__init__(parent)
        self.kind = scene_for(kind)
        self.line = SCENES.get(self.kind, SCENES["jarvis"])
        self.face = face if face is not None and not face.isNull() else cinema.face_for(self.kind)
        self._t0, self._switched, self.fixed_t = 0.0, False, None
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
        shape = QPainterPath()
        shape.addRoundedRect(QRectF(1, 1, self.width() - 2, self.height() - 2), 26, 26)
        p.setClipPath(shape)
        mini_acts.paint(p, self.kind, self._now(), self.width(), self.height(), SWITCH_AT, LASTS,
                     face=self.face, line=self.line)
