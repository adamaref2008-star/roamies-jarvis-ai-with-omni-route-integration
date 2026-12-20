"""gui/roamie.py — the buddy beside your cursor (the Roamies idea, built in).

Roamies (github.com/KenKaiii/Roamies) is a separate app whose best idea is
small: the assistant lives BESIDE YOUR CURSOR, in whatever app you are in.
This is that idea inside JARVIS, in one file, with no second program:

  * a little orb glides after the mouse (spring-smoothed, so it drifts rather
    than jitters) — JARVIS cyan, or a tiny living Ultron blob when Ultron is in
    charge;
  * whatever the assistant says appears in a bubble next to it, then fades;
  * Ctrl+Shift+Space opens a box right there to TYPE a question; Enter sends it
    to the assistant as if you had typed it in the main window.

It never takes a click: the orb and bubble are transparent to the mouse, so
the app underneath keeps working. Qt thread only; MainWindow owns it.
"""
from __future__ import annotations

import math
import platform
import time

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QBrush, QColor, QCursor, QFont, QPainter, QPen, QRadialGradient
from PyQt6.QtWidgets import QApplication, QLineEdit, QWidget

from gui.style import px_font
from gui.theme import C, qcol

_OS = platform.system()
_W, _H = 380, 170
_ORB = 15.0
_HOLD = 7.0


def _a(c: QColor, a: float) -> QColor:
    c = QColor(c)
    c.setAlphaF(max(0.0, min(1.0, a)))
    return c


class _AskBox(QLineEdit):
    """The small box that opens beside the cursor for a typed question."""
    submitted = pyqtSignal(str)

    def __init__(self):
        super().__init__(None)
        self.setWindowFlags(Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
                            | Qt.WindowType.WindowStaysOnTopHint)
        self.setFixedSize(340, 36)
        self.setPlaceholderText("Ask… (Enter to send, Esc to close)")
        self.returnPressed.connect(self._send)

    def restyle(self):
        self.setStyleSheet(f"QLineEdit {{ background: {C.BG}; color: {C.WHITE}; "
                           f"border: 1px solid {C.PRI}; border-radius: 16px; padding: 0 14px; }}")

    def _send(self):
        t = self.text().strip()
        self.clear()
        self.hide()
        if t:
            self.submitted.emit(t)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            self.clear()
            self.hide()
            return
        super().keyPressEvent(e)

    def focusOutEvent(self, e):
        super().focusOutEvent(e)
        QTimer.singleShot(150, lambda: (not self.hasFocus()) and self.hide())


class RoamieBuddy(QWidget):
    asked = pyqtSignal(str)            # a typed question, for MainWindow to send
    area_requested = pyqtSignal()      # Ctrl+Shift+A anywhere: "ask about an area"

    def __init__(self):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setFixedSize(_W, _H)
        self._pos = None
        self._vel = (0.0, 0.0)
        self._text = ""
        self._text_t = 0.0
        self._amp = 0.0
        self._t = 0.0
        self._last = time.time()
        self.ultron = False
        self._scene = None
        self._ask = _AskBox()
        self._ask.submitted.connect(self.asked.emit)
        self._was_chord = False
        self._tmr = QTimer(self)
        self._tmr.timeout.connect(self._step)

    # ── public (Qt thread) ───────────────────────────────────────────────────
    def start(self):
        self._pos = None
        self.show()
        self._tmr.start(16)

    def stop(self):
        self._tmr.stop()
        self._ask.hide()
        self.hide()

    def say(self, text: str):
        self._text = " ".join(str(text or "").split())[:280]
        self._text_t = time.time()
        self.update()

    def set_audio_level(self, level: float):
        self._amp = max(self._amp, float(level or 0))

    def open_ask(self):
        c = QCursor.pos()
        self._ask.restyle()
        self._ask.move(c.x() + 26, c.y() + 26)
        self._ask.show()
        self._ask.raise_()
        self._ask.activateWindow()
        self._ask.setFocus()

    # ── animation ────────────────────────────────────────────────────────────
    def _chord(self) -> bool:
        """Ctrl+Shift+Space anywhere (Windows); elsewhere the window shortcut does it."""
        if _OS != "Windows":
            return False
        try:
            import ctypes
            k = ctypes.windll.user32.GetAsyncKeyState
            return bool(k(0x11) & 0x8000 and k(0x10) & 0x8000 and k(0x20) & 0x8000)
        except Exception:
            return False

    def _area_chord(self) -> bool:
        if _OS != "Windows":
            return False
        try:
            import ctypes
            k = ctypes.windll.user32.GetAsyncKeyState
            return bool(k(0x11) & 0x8000 and k(0x10) & 0x8000 and k(0x41) & 0x8000)
        except Exception:
            return False

    def _step(self):
        now = time.time()
        dt = min(0.05, now - self._last)
        self._last = now
        self._t += dt
        self._amp *= 0.9
        c = QCursor.pos()
        tx, ty = c.x() + 22.0, c.y() + 18.0
        scr = QApplication.screenAt(c) or QApplication.primaryScreen()
        g = scr.availableGeometry()
        tx = min(tx, g.right() - _W)
        ty = min(ty, g.bottom() - _H)
        if self._pos is None:
            self._pos = (tx, ty)
        # critically-damped spring: drifts after the cursor, never overshoots
        x, y = self._pos
        vx, vy = self._vel
        k, d = 90.0, 19.0
        vx += ((tx - x) * k - vx * d) * dt
        vy += ((ty - y) * k - vy * d) * dt
        x, y = x + vx * dt, y + vy * dt
        self._pos, self._vel = (x, y), (vx, vy)
        self.move(int(x), int(y))
        chord = self._chord()
        if chord and not self._was_chord:
            self.open_ask()
        self._was_chord = chord
        area = self._area_chord()
        if area and not getattr(self, "_was_area", False):
            self.area_requested.emit()
        self._was_area = area
        if self.ultron and self._scene is not None:
            self._scene.step(dt, self._amp, self._amp > 0.05, False, False)
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        if not p.isActive():
            return
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        cx, cy = _ORB + 8, _ORB + 8
        if self.ultron:
            if self._scene is None:
                try:
                    from gui.ultron_scene import UltronScene
                    self._scene = UltronScene()
                    self._scene._pts = self._scene._pts[::5]   # a small blob needs few points
                except Exception:
                    self._scene = None
            if self._scene is not None:
                self._scene.paint_blob(p, cx, cy, _ORB * 0.8)
        else:
            pri = qcol(C.PRI)
            pulse = 0.5 + 0.5 * math.sin(self._t * 2.4)
            g = QRadialGradient(cx, cy, _ORB * 1.9)
            g.setColorAt(0.0, _a(pri, 0.55 + 0.35 * self._amp))
            g.setColorAt(1.0, _a(pri, 0.0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(g))
            p.drawEllipse(QPointF(cx, cy), _ORB * 1.9, _ORB * 1.9)
            p.setBrush(QBrush(_a(qcol(C.BG), 0.85)))
            p.setPen(QPen(_a(pri, 0.9), 1.6))
            p.drawEllipse(QPointF(cx, cy), _ORB * 0.75, _ORB * 0.75)
            p.setBrush(QBrush(_a(pri, 0.6 + 0.4 * pulse)))
            p.setPen(Qt.PenStyle.NoPen)
            r = _ORB * (0.28 + 0.25 * self._amp)
            p.drawEllipse(QPointF(cx, cy), r, r)

        age = time.time() - self._text_t
        if self._text and age < _HOLD:
            fade = 1.0 if age < _HOLD - 1.0 else max(0.0, _HOLD - age)
            p.setFont(px_font(13, QFont.Weight.Normal))
            box = QRectF(cx + _ORB + 6, 4, _W - cx - _ORB - 12, _H - 10)
            br = p.fontMetrics().boundingRect(box.toRect(),
                                              int(Qt.TextFlag.TextWordWrap), self._text)
            bub = QRectF(box.left(), box.top(), min(box.width(), br.width() + 24),
                         min(box.height(), br.height() + 18))
            accent = QColor("#ff1e3c") if self.ultron else qcol(C.PRI)
            p.setBrush(QBrush(_a(qcol(C.BG), 0.88 * fade)))
            p.setPen(QPen(_a(accent, 0.9 * fade), 1.2))
            p.drawRoundedRect(bub, 10, 10)
            p.setPen(QPen(_a(qcol(C.WHITE), fade)))
            p.drawText(bub.adjusted(12, 9, -12, -9),
                       int(Qt.TextFlag.TextWordWrap | Qt.AlignmentFlag.AlignLeft), self._text)
        p.end()
