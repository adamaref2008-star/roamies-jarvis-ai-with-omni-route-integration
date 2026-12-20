"""gui/companion.py — the small floating JARVIS that watches while you share your screen.

A frameless, always-on-top, draggable window with the same holographic head the
HUD uses and a caption line under it showing what he is saying. It exists so
the main window can stay out of the way (or be minimised) while JARVIS comments
on a game or on your work.

Threading: everything here lives on the Qt thread. Other threads reach it only
through the signals on MainWindow (see gui/window.py) and the thin methods on
JarvisUI (see ui.py) — never by calling a method of this class directly.

The mouth is driven exactly like the HUD's: JarvisUI.push_visemes() forwards the
same schedule of (level, openness, width) frames to `push_visemes()` below.
"""
from __future__ import annotations

import math
import time

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPainter, QPen
from PyQt6.QtWidgets import QLineEdit, QWidget

from gui.style import px_font
from gui.theme import C, HoloAvatar, qcol

_W, _H = 300, 384          # default size; the user can resize by dragging the corner
_ASK_H = 44                # the text box along the bottom (ask while sharing)
_GRIP = 18                 # size of the resize corner, px
_CAPTION_H = 96            # room under the head for the spoken line
_CAPTION_HOLD = 6.0        # seconds a caption stays after the last word


class CompanionWindow(QWidget):
    stop_requested = pyqtSignal()        # the user pressed ✕ on the window
    asked = pyqtSignal(str)              # a question typed in the box at the bottom

    def __init__(self, assistant_name: str = "JARVIS"):
        super().__init__(None, Qt.WindowType.Tool
                         | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setWindowTitle(f"{assistant_name} — watching")
        self.setMinimumSize(240, 304)
        self.resize(_W, _H)

        self._name = assistant_name.upper()
        self._avatar = None
        if HoloAvatar is not None:
            try:
                self._avatar = HoloAvatar()
            except Exception:
                self._avatar = None

        self._status = "WATCHING"
        self._caption = ""
        self._caption_t = 0.0
        self._visemes = None             # (frames, t0, hop) — same shape as HudCanvas
        self._vis_i = None
        self._live_amp = 0.0
        self._amp_disp = 0.0
        self._step_t = time.time()
        self._drag = None                # QPoint offset while dragging
        self._resizing = False
        self._pulse = 0.0

        self._tmr = QTimer(self)
        self._tmr.timeout.connect(self._step)

        # Ask while sharing: type a question, Enter sends it to the assistant,
        # which is watching the same screen you are.
        self._ask = _AskLine(self)
        self._ask.setPlaceholderText(f"Ask {assistant_name} about your screen…")
        self._ask.returnPressed.connect(self._send_ask)
        self._style_ask()

        self._place_default()

    # ── public (Qt thread) ────────────────────────────────────────────────────

    def start(self) -> None:
        self._style_ask()                 # follows a colour change (JARVIS ⇄ Ultron)
        self._step_t = time.time()
        self._tmr.start(16)
        self.show()
        self.raise_()

    def stop(self) -> None:
        self._tmr.stop()
        self.hide()

    def _style_ask(self) -> None:
        self._ask.setStyleSheet(
            f"QLineEdit {{ background: {C.PANEL2}; color: {C.WHITE}; border: 1px solid {C.BORDER_B};"
            f" border-radius: 15px; padding: 0 12px; font-size: 12px; }}"
            f"QLineEdit:focus {{ border-color: {C.PRI}; }}")

    def _send_ask(self) -> None:
        text = self._ask.text().strip()
        if not text:
            return
        self._ask.clear()
        self.set_caption(f"You: {text}")
        self.set_status("THINKING")
        self.asked.emit(text)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        w, h = self.width(), self.height()
        # leave the bottom-right corner free for the resize grip
        self._ask.setGeometry(10, h - _ASK_H + 6, w - 10 - _GRIP - 6, 30)

    def set_status(self, text: str) -> None:
        self._status = (text or "").upper()[:24]

    def set_caption(self, text: str) -> None:
        self._caption = (text or "").strip()
        self._caption_t = time.time()
        self.update()

    def is_speaking(self) -> bool:
        s = self._visemes
        if s is None:
            return False
        frames, t0, hop = s
        return time.time() < t0 + len(frames) * hop + 0.25

    def push_visemes(self, frames, hop: float, at: float) -> None:
        """Same contract as HudCanvas.push_visemes — append into one timeline."""
        try:
            if not frames or not self.isVisible():
                return
            hop = max(1e-3, float(hop))
            at = float(at)
            new = list(frames)
            cur = self._visemes
            if cur is not None:
                old, t0, ohop = cur
                if abs(ohop - hop) < 1e-6:
                    i = int(round((at - t0) / hop))
                    if 0 <= i <= len(old) + 1:
                        merged = old[:i] + new
                        played = int((time.time() - t0) / hop) - 2
                        if played > 60:
                            merged = merged[played:]
                            t0 += played * hop
                            if self._vis_i is not None:
                                self._vis_i = max(0, self._vis_i - played)
                        self._visemes = (merged, t0, hop)
                        return
            self._visemes = (new, at, hop)
            self._vis_i = None
        except Exception:
            pass

    def set_audio_level(self, level: float) -> None:
        try:
            lv = max(0.0, min(1.0, float(level)))
        except (TypeError, ValueError):
            return
        if lv > self._live_amp:
            self._live_amp = lv

    # ── animation ─────────────────────────────────────────────────────────────

    def _step(self) -> None:
        now = time.time()
        dt = max(0.0, min(0.1, now - self._step_t))
        self._step_t = now
        self._pulse += dt

        v_open = v_wide = v_level = None
        v_seq = None
        sched = self._visemes
        if sched is not None:
            frames, t0, hop = sched
            i = int((now - t0) / hop)
            if 0 <= i < len(frames):
                j = self._vis_i if self._vis_i is not None else i
                v_seq = frames[max(0, j):i + 1]
                self._vis_i = max(j, i + 1)
                v_level, v_open, v_wide = frames[i]
                if v_seq:
                    peak = max(f[0] for f in v_seq)
                    if peak > self._live_amp:
                        self._live_amp = peak
            elif i >= len(frames):
                self._visemes = None
                self._vis_i = None

        self._live_amp *= 0.86
        self._amp_disp += (self._live_amp - self._amp_disp) * 0.45

        speaking = self.is_speaking()
        if self._avatar is not None:
            try:
                self._avatar.step(dt, self._amp_disp, speaking=speaking, muted=False,
                                  state="SPEAKING" if speaking else "LISTENING",
                                  v_open=v_open, v_wide=v_wide or 0.0, v_level=v_level,
                                  v_seq=v_seq,
                                  v_hop=(sched[2] if sched is not None else 0.02))
            except Exception:
                pass
        self.update()

    # ── painting ──────────────────────────────────────────────────────────────

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = self.width(), self.height()
        speaking = self.is_speaking()

        # card
        card = QRectF(1, 1, w - 2, h - 2)
        bg = QColor(qcol(C.BG))
        bg.setAlpha(232)
        p.setPen(QPen(QColor(qcol(C.PRI if speaking else C.BORDER_B)), 1.4))
        p.setBrush(bg)
        p.drawRoundedRect(card, 14, 14)

        # head
        h_full = h
        h = h - _ASK_H                    # everything above the text box
        head_h = h - _CAPTION_H - 34
        if self._avatar is not None:
            r = max(30.0, min(head_h * 0.40, w * 0.28))
            self._avatar.paint(p, w / 2, 26 + head_h * 0.46, r,
                               QColor(qcol(C.PRI)), QColor(qcol(C.ACC)),
                               QColor(qcol(C.BG)))

        # header: name, status dot, close
        p.setFont(px_font(10, QFont.Weight.DemiBold, spacing=2.0))
        p.setPen(QColor(qcol(C.TEXT_MED)))
        p.drawText(QRectF(12, 6, w - 70, 18), Qt.AlignmentFlag.AlignVCenter, self._name)
        live = 0.55 + 0.45 * abs(math.sin(self._pulse * 2.2))
        dot = QColor(qcol(C.RED))
        dot.setAlphaF(live)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(dot)
        p.drawEllipse(QPointF(w - 56, 15), 4.0, 4.0)
        p.setFont(px_font(9, QFont.Weight.DemiBold, spacing=1.4))
        p.setPen(QColor(qcol(C.TEXT_DIM)))
        p.drawText(QRectF(10, h - _CAPTION_H - 24, w - 20, 16),
                   Qt.AlignmentFlag.AlignCenter, self._status)
        p.setFont(px_font(14, QFont.Weight.DemiBold))
        p.setPen(QColor(qcol(C.TEXT_MED)))
        p.drawText(QRectF(w - 30, 4, 22, 22), Qt.AlignmentFlag.AlignCenter, "✕")

        # caption
        if self._caption and (time.time() - self._caption_t) < (_CAPTION_HOLD + 0.06 * len(self._caption)):
            p.setFont(px_font(12))
            p.setPen(QColor(qcol(C.WHITE)))
            p.drawText(QRectF(14, h - _CAPTION_H - 4, w - 28, _CAPTION_H - 10),
                       int(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
                       | int(Qt.TextFlag.TextWordWrap), self._caption)

        # resize grip (bottom-right of the whole window)
        p.setPen(QPen(QColor(qcol(C.BORDER_B)), 1.2))
        for k in (6, 11, 16):
            p.drawLine(int(w - k - 2), int(h_full - 4), int(w - 4), int(h_full - k - 2))
        p.end()

    # ── mouse: drag to move, corner to resize, ✕ to stop ──────────────────────

    def mousePressEvent(self, e):
        pos = e.position()
        if e.button() != Qt.MouseButton.LeftButton:
            return
        if pos.x() > self.width() - 32 and pos.y() < 28:
            self.stop_requested.emit()
            return
        if pos.x() > self.width() - _GRIP and pos.y() > self.height() - _GRIP:
            self._resizing = True
            return
        self._drag = e.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if self._resizing:
            gp = e.globalPosition().toPoint() - self.frameGeometry().topLeft()
            self.resize(max(self.minimumWidth(), gp.x()), max(self.minimumHeight(), gp.y()))
        elif self._drag is not None:
            self.move(e.globalPosition().toPoint() - self._drag)

    def mouseReleaseEvent(self, _):
        self._drag = None
        self._resizing = False

    def _place_default(self) -> None:
        """Bottom-right of the primary screen, clear of the taskbar."""
        try:
            from PyQt6.QtGui import QGuiApplication
            g = QGuiApplication.primaryScreen().availableGeometry()
            self.move(g.right() - self.width() - 24, g.bottom() - self.height() - 24)
        except Exception:
            pass


class _AskLine(QLineEdit):
    """The companion never takes focus on its own (it must not steal keys from
    your game or editor); clicking the box is what lets you type."""

    def mousePressEvent(self, e):
        self.window().activateWindow()
        self.setFocus()
        super().mousePressEvent(e)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            self.clear()
            self.clearFocus()
            return
        super().keyPressEvent(e)
