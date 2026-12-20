"""gui/karaoke.py — Voice ID enrolment, read like karaoke.

The assistant picks a few lines; the current one is shown big and its words
light up as you say them. The highlight only moves while your voice is heard
(the microphone level comes in through feed_level), so you read at your own
pace and a pause pauses it. When every line has been read, `read_done(True)` fires
and plugins/voice_id.py turns what was heard into your voiceprint.

Nothing is sent anywhere while this is open: the microphone goes only to the
enroller (main.py's mic tap). Qt thread only.
"""
from __future__ import annotations

import random
import time

from PyQt6.QtCore import QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen
from PyQt6.QtWidgets import QDialog, QHBoxLayout, QPushButton, QVBoxLayout, QWidget

from gui.style import px_font

POOL = [
    "The morning light came in low across the water and the city slowly woke.",
    "I checked the time, made a coffee, and opened the notes from yesterday.",
    "Numbers like forty two and seven hundred and nineteen sound different in every voice.",
    "There were three things left to finish, and none of them would take long.",
    "A quiet room, a steady voice, and a few honest sentences are all it needs.",
    "The storm passed over the hills before anyone thought to close the windows.",
    "Please remind me to call my brother on Friday at half past six.",
    "Open my calendar and tell me what is happening tomorrow afternoon.",
    "The old radio crackled once, then played a song nobody had heard in years.",
    "Every system has a weakness, and every weakness has a story behind it.",
    "Turn the lights down, play something calm, and let the evening begin.",
    "She wrote the address on the back of an envelope and ran for the train.",
]


def pick_lines(n: int = 4) -> list[str]:
    return random.sample(POOL, k=min(n, len(POOL)))


class _Lines(QWidget):
    def __init__(self, lines, accent: QColor, parent=None):
        super().__init__(parent)
        self.lines = lines
        self.words = [ln.split() for ln in lines]
        self.accent = accent
        self.li, self.wi, self.frac = 0, 0, 0.0
        self.setMinimumSize(720, 300)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        W = self.width()
        y = 18.0
        for i, words in enumerate(self.words):
            cur = i == self.li
            size = 26 if cur else 15
            f = px_font(size, QFont.Weight.DemiBold if cur else QFont.Weight.Normal)
            fm = QFontMetrics(f)
            p.setFont(f)
            # lay the words out, wrapping
            x, lines_y = 30.0, y
            sp = fm.horizontalAdvance(" ")
            for j, w in enumerate(words):
                ww = fm.horizontalAdvance(w)
                if x + ww > W - 30:
                    x = 30.0
                    lines_y += fm.height() + 4
                done = i < self.li or (cur and j < self.wi)
                now = cur and j == self.wi
                if done:
                    col = self.accent
                elif now:
                    col = QColor(self.accent)
                    col.setAlphaF(0.45 + 0.55 * self.frac)
                else:
                    col = QColor("#f3e6e8") if cur else QColor("#7f6a6e")
                p.setPen(QPen(col))
                p.drawText(int(x), int(lines_y + fm.ascent()), w)
                if now:
                    p.setPen(QPen(self.accent, 2))
                    p.drawLine(int(x), int(lines_y + fm.height()), int(x + ww * self.frac), int(lines_y + fm.height()))
                x += ww + sp
            y = lines_y + fm.height() + (22 if cur else 10)
        p.end()


class KaraokeDialog(QDialog):
    read_done = pyqtSignal(bool)            # True: every line read; False: cancelled

    WPS = 2.6                               # words a second while speaking

    def __init__(self, lines, accent: str = "#ff2a3d", parent=None):
        super().__init__(parent)
        self.setWindowTitle("Voice ID — read these lines")
        self.setModal(False)
        self.setStyleSheet("QDialog { background: #0b0306; border: 1px solid %s; }"
                           "QPushButton { background: #1a060b; color: #f3d6da; border: 1px solid #6a1420;"
                           " padding: 6px 16px; }"
                           "QPushButton:hover { border-color: %s; }" % (accent, accent))
        self.accent = QColor(accent)
        self.view = _Lines(lines, self.accent, self)
        self.noise = 0.004
        self.speech_s = 0.0
        self._last = time.time()
        self._level = 0.0
        self._finished = False
        lay = QVBoxLayout(self)
        self.head = _Header(self.accent, self)
        lay.addWidget(self.head)
        lay.addWidget(self.view, 1)
        row = QHBoxLayout()
        row.addStretch(1)
        b = QPushButton("Cancel")
        b.clicked.connect(lambda: self._end(False))
        row.addWidget(b)
        self.skip = QPushButton("Next line")
        self.skip.clicked.connect(self._next_line)
        row.addWidget(self.skip)
        lay.addLayout(row)
        self.resize(780, 440)
        self._tmr = QTimer(self)
        self._tmr.timeout.connect(self._tick)
        self._tmr.start(33)

    def feed_level(self, rms: float):
        self._level = max(self._level * 0.6, float(rms))

    def _speaking(self) -> bool:
        lv = self._level
        loud = lv > max(0.012, self.noise * 3.0)
        if not loud:
            self.noise += (lv - self.noise) * 0.03
        return loud

    def _tick(self):
        now = time.time()
        dt = min(0.1, now - self._last)
        self._last = now
        v = self.view
        speaking = self._speaking()
        self._level *= 0.85
        self.head.level = min(1.0, self._level * 12)
        self.head.speaking = speaking
        if speaking and not self._finished:
            self.speech_s += dt
            words = v.words[v.li]
            w = words[v.wi] if v.wi < len(words) else ""
            per = (0.25 + 0.05 * len(w)) / (self.WPS * 0.45)       # longer words take longer
            v.frac += dt / max(0.18, per)
            if v.frac >= 1.0:
                v.frac = 0.0
                v.wi += 1
                if v.wi >= len(words):
                    self._next_line()
        self.head.progress = (v.li + (v.wi / max(1, len(v.words[min(v.li, len(v.words) - 1)])))) / len(v.words)
        self.head.update()
        v.update()

    def _next_line(self):
        v = self.view
        v.li += 1
        v.wi, v.frac = 0, 0.0
        if v.li >= len(v.words):
            v.li = len(v.words) - 1
            v.wi = len(v.words[v.li])
            QTimer.singleShot(500, lambda: self._end(True))

    def _end(self, ok: bool):
        if self._finished:
            return
        self._finished = True
        self._tmr.stop()
        self.read_done.emit(bool(ok) and self.speech_s > 6.0)
        self.close()

    def closeEvent(self, e):
        if not self._finished:
            self._finished = True
            self.read_done.emit(False)
        super().closeEvent(e)


class _Header(QWidget):
    def __init__(self, accent, parent=None):
        super().__init__(parent)
        self.accent = accent
        self.level = 0.0
        self.speaking = False
        self.progress = 0.0
        self.setFixedHeight(74)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        W = self.width()
        p.setFont(px_font(13, QFont.Weight.Bold, mono=True, spacing=3))
        p.setPen(QPen(self.accent))
        p.drawText(20, 26, "VOICE ID — READ ALONG")
        p.setFont(px_font(11, mono=True))
        p.setPen(QPen(QColor("#b48a90")))
        p.drawText(20, 46, ("Hearing you…" if self.speaking else "Waiting for your voice — read the bright line aloud.")
                   + "   Listening only to learn your voice; nothing is sent.")
        # level meter
        p.setPen(Qt.PenStyle.NoPen)
        for i in range(24):
            on = i / 24 < self.level
            c = QColor(self.accent) if on else QColor(60, 14, 20)
            p.setBrush(c)
            p.drawRoundedRect(QRectF(W - 20 - (24 - i) * 7, 16, 5, 18), 2, 2)
        # progress
        p.setBrush(QColor(50, 10, 16))
        p.drawRoundedRect(QRectF(20, 60, W - 40, 5), 2, 2)
        p.setBrush(self.accent)
        p.drawRoundedRect(QRectF(20, 60, (W - 40) * max(0.0, min(1.0, self.progress)), 5), 2, 2)
        p.end()
