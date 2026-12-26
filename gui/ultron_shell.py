"""gui/ultron_shell.py — Ultron's own interface, not JARVIS's in red.

When Ultron takes over, this covers the whole window (except the Studio, which
stays usable beside it). Layout, top to bottom:

    U · L · T · R · O · N                          05:39 pm   (◉) (↺) (☰) (✕)
    NEURAL INTERFACE · ONLINE                      WED, 16 DEC
    ┌ TRANSCRIPT ─────┐                            ┌ SYSTEM ───────────────┐
    │ what was said   │      the blob / the face   │ CPU graph, RAM, GPU,  │
    └─────────────────┘      (full-bleed scene)    │ health ring + bars,   │
                                                   │ model, ears, uptime   │
                                ● STANDBY          └───────────────────────┘
                              (◉ VISION MODE)      ┌ NOW · Standby ────────┐
                 ┌ 🎙  Type a command…           ➤ ┐

Tap the core (or press Space outside the text box) to open or close the mic.
Double-click the core to switch between the blob and the face.
The four round buttons: vision mode (screen share), transcript, the menu
(pilot, explain, 3-D, OmniRoute, buddy, voice ID…), and stand down to JARVIS.

Qt thread only. The window feeds it transcript lines and reads the HUD's live
state (speaking, level, mute) every frame; system figures come from a small
background thread so nothing here ever blocks the UI.
"""
from __future__ import annotations

import math
import os
import platform
import threading
import time
from collections import deque

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import (QBrush, QColor, QFont, QFontMetrics, QLinearGradient, QPainter,
                         QPainterPath, QPen, QRadialGradient)
from PyQt6.QtWidgets import QLineEdit, QMenu, QPushButton, QWidget

from gui.style import px_font

RED = QColor("#ff2a3d")
RED_D = QColor("#7a0d18")
EDGE = QColor("#4a0a12")
INK = QColor("#f3d6da")
DIM = QColor("#a5737a")
GOLD = QColor("#ffcf5a")
PANEL = QColor(16, 2, 5, 205)
_START = time.time()


def _a(c: QColor, a: float) -> QColor:
    c = QColor(c)
    c.setAlphaF(max(0.0, min(1.0, a)))
    return c


def _mono(px, w=QFont.Weight.Normal, sp=0.0):
    return px_font(px, w, mono=True, spacing=sp)


# ── system figures, off the UI thread ────────────────────────────────────────
class _Stats:
    def __init__(self):
        self.d = {"cpu": 0.0, "ram_used": 0.0, "ram_total": 0.0, "gpu": -1.0, "vram_used": 0.0,
                  "vram_total": 0.0, "gpu_name": "", "disk_free": -1.0, "battery": -1.0}
        self.hist = deque([0.0] * 60, maxlen=60)
        self._nv = None
        threading.Thread(target=self._loop, daemon=True, name="ultron-stats").start()

    def _loop(self):
        try:
            import psutil
        except Exception:
            return
        psutil.cpu_percent(None)
        while True:
            try:
                d = dict(self.d)
                d["cpu"] = float(psutil.cpu_percent(None))
                vm = psutil.virtual_memory()
                d["ram_used"], d["ram_total"] = (vm.total - vm.available) / 2**30, vm.total / 2**30
                try:
                    du = psutil.disk_usage(os.path.expanduser("~"))
                    d["disk_free"] = 100.0 - du.percent
                except Exception:
                    pass
                try:
                    b = psutil.sensors_battery()
                    d["battery"] = float(b.percent) if b is not None else -1.0
                except Exception:
                    pass
                self._gpu(d)
                self.d = d
                self.hist.append(d["cpu"])
            except Exception:
                pass
            time.sleep(1.5)

    def _gpu(self, d):
        if self._nv is False:
            return
        try:
            if self._nv is None:
                import pynvml
                pynvml.nvmlInit()
                self._nv = (pynvml, pynvml.nvmlDeviceGetHandleByIndex(0))
            nv, h = self._nv
            u = nv.nvmlDeviceGetUtilizationRates(h)
            m = nv.nvmlDeviceGetMemoryInfo(h)
            d["gpu"] = float(u.gpu)
            d["vram_used"], d["vram_total"] = m.used / 2**30, m.total / 2**30
            if not d["gpu_name"]:
                n = nv.nvmlDeviceGetName(h)
                d["gpu_name"] = (n.decode() if isinstance(n, bytes) else str(n)).replace("NVIDIA GeForce ", "")
        except Exception:
            self._nv = False
            if not d.get("gpu_name"):
                d["gpu_name"] = platform.processor()[:24] or "integrated"


_STATS: _Stats | None = None


# ── small painted controls ───────────────────────────────────────────────────
class _RoundBtn(QPushButton):
    def __init__(self, kind: str, tip: str, parent=None):
        super().__init__(parent)
        self.kind = kind
        self.setToolTip(tip)
        self.setFixedSize(30, 30)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.on = False

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        hot = self.underMouse() or self.on
        c = QPointF(15, 15)
        p.setBrush(QBrush(_a(RED, 0.22) if hot else QColor(22, 4, 8, 220)))
        p.setPen(QPen(_a(RED, 0.9 if hot else 0.45), 1.2))
        p.drawEllipse(c, 13.5, 13.5)
        pen = QPen(INK if hot else DIM, 1.5)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        k = self.kind
        if k == "eye":
            path = QPainterPath()
            path.moveTo(7, 15)
            path.quadTo(15, 7, 23, 15)
            path.quadTo(15, 23, 7, 15)
            p.drawPath(path)
            p.drawEllipse(c, 2.6, 2.6)
        elif k == "history":
            p.drawArc(QRectF(8, 8, 14, 14), 100 * 16, 300 * 16)
            p.drawLine(QPointF(15, 11), QPointF(15, 15))
            p.drawLine(QPointF(15, 15), QPointF(18, 17))
            p.drawLine(QPointF(8.5, 10), QPointF(8.5, 13.5))
        elif k == "sliders":
            for y, x in ((11, 18), (15, 11), (19, 17)):
                p.drawLine(QPointF(8, y), QPointF(22, y))
                p.drawEllipse(QPointF(x, y), 1.6, 1.6)
        elif k == "holo":                            # a floating wireframe cube
            front, back = QRectF(8.5, 12, 9, 9), QRectF(12.5, 8, 9, 9)
            p.drawRect(front)
            p.drawRect(back)
            for a, b in ((front.topLeft(), back.topLeft()), (front.topRight(), back.topRight()),
                         (front.bottomRight(), back.bottomRight())):
                p.drawLine(a, b)
        elif k == "close":
            p.drawLine(QPointF(10, 10), QPointF(20, 20))
            p.drawLine(QPointF(20, 10), QPointF(10, 20))
        elif k == "mic":
            p.drawRoundedRect(QRectF(12, 7, 6, 10), 3, 3)
            p.drawArc(QRectF(9.5, 10, 11, 10), 200 * 16, 140 * 16)
            p.drawLine(QPointF(15, 20), QPointF(15, 23))
            if self.on:
                p.setPen(QPen(RED, 1.6))
                p.drawLine(QPointF(8, 8), QPointF(22, 22))
        elif k == "send":
            path = QPainterPath()
            path.moveTo(9, 9)
            path.lineTo(22, 15)
            path.lineTo(9, 21)
            path.lineTo(11.5, 15)
            path.closeSubpath()
            p.drawPath(path)
        p.end()


class _Pill(QPushButton):
    def __init__(self, text: str, parent=None):
        super().__init__(parent)
        self._t = text
        self.on = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setFixedSize(150, 34)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(1, 1, self.width() - 2, self.height() - 2)
        hot = self.underMouse() or self.on
        p.setBrush(QBrush(_a(RED, 0.25) if self.on else QColor(26, 4, 9, 225)))
        p.setPen(QPen(_a(RED, 0.95 if hot else 0.55), 1.3))
        p.drawRoundedRect(r, 16, 16)
        # the eye
        c = QPointF(24, r.center().y())
        path = QPainterPath()
        path.moveTo(c.x() - 7, c.y())
        path.quadTo(c.x(), c.y() - 6, c.x() + 7, c.y())
        path.quadTo(c.x(), c.y() + 6, c.x() - 7, c.y())
        p.setPen(QPen(INK, 1.3))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)
        p.drawEllipse(c, 2, 2)
        p.setFont(_mono(11, QFont.Weight.DemiBold, 1.5))
        p.drawText(QRectF(36, 0, self.width() - 40, self.height()), Qt.AlignmentFlag.AlignVCenter,
                   ("VISION ON" if self.on else self._t))
        p.end()


# ── the shell ────────────────────────────────────────────────────────────────
class UltronShell(QWidget):
    command = pyqtSignal(str)          # typed command
    vision_toggled = pyqtSignal()      # VISION MODE / the eye button
    mic_toggled = pyqtSignal()         # tap the core, Space, the mic button
    view_toggled = pyqtSignal()        # double-click the core: blob ⇄ face
    stand_down = pyqtSignal()          # ✕ : back to JARVIS
    menu_action = pyqtSignal(str)      # pilot, explain, model3d, omni, buddy, voiceid, setup, studio

    def __init__(self, hud, parent=None):
        super().__init__(parent)
        global _STATS
        if _STATS is None:
            _STATS = _Stats()
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.hud = hud                         # HudCanvas: speaking / state / level / mute
        from gui.ultron_scene import UltronScene
        self.scene = UltronScene()
        self.view = "ublob"
        self.vision = False
        self.lines: deque = deque(maxlen=40)
        self.now_text = "Standby"
        self.model = "—"
        self.ears = "Default microphone"
        self.voice_name = "Ultron"
        self.voice_id = ""                     # "", "on", "off"
        self.voice_state = ""                  # "creator", "learning 40%", "intruder" (flashes)
        self.pilot = False
        self.omni = False
        self.roamies = False
        self._alarm_t = 0.0                    # a stranger's voice was rejected
        self._preview = None                   # QImage of the shared screen, while vision is on
        self._preview_t = 0.0
        self.transcript_open = True
        self.system_open = True
        self.history_big = False
        self._last_t = time.time()
        self._you_t = 0.0
        self._first_word = None
        self._was_speaking = False
        self._core_rect = QRectF()
        self._card_hits: list = []

        self.b_holo = _RoundBtn("holo", "Holo Lab — build, play and fight with your hands (camera)", self)
        self.b_holo.clicked.connect(lambda: self.menu_action.emit("holo"))
        self.b_eye = _RoundBtn("eye", "Vision mode — let Ultron watch your screen", self)
        self.b_hist = _RoundBtn("history", "Transcript", self)
        self.b_menu = _RoundBtn("sliders", "Pilot, explain, 3-D, OmniRoute, voice ID, settings", self)
        self.b_close = _RoundBtn("close", "Stand down — back to JARVIS", self)
        self.b_eye.clicked.connect(self.vision_toggled.emit)
        self.b_hist.clicked.connect(self._toggle_history)
        self.b_menu.clicked.connect(self._open_menu)
        self.b_close.clicked.connect(self.stand_down.emit)
        self.pill = _Pill("VISION MODE", self)
        self.pill.clicked.connect(self.vision_toggled.emit)

        self.b_mic = _RoundBtn("mic", "Mute / unmute the mic  [F4]", self)
        self.b_mic.clicked.connect(self.mic_toggled.emit)
        self.b_send = _RoundBtn("send", "Send", self)
        self.edit = QLineEdit(self)
        self.edit.setPlaceholderText("Type a command…")
        self.edit.setFont(_mono(13))
        self.edit.setStyleSheet(
            "QLineEdit { background: transparent; color: #f3d6da; border: none; }"
            "QLineEdit::placeholder { color: #8a5a61; }")
        self.edit.returnPressed.connect(self._send)
        self.b_send.clicked.connect(self._send)

        self._tmr = QTimer(self)
        self._tmr.timeout.connect(self._tick)

    # ── public ───────────────────────────────────────────────────────────────
    def start(self):
        self._last_t = time.time()
        self._tmr.start(33)
        self.show()
        self.raise_()

    def stop(self):
        self._tmr.stop()
        self.hide()

    def add_line(self, who: str, text: str):
        text = " ".join(str(text or "").split())
        if not text:
            return
        self.lines.append((who, text, time.strftime("%H:%M")))
        if who == "you":
            self._you_t = time.time()
            self._first_word = None
        self.update()

    # ── layout ───────────────────────────────────────────────────────────────
    def resizeEvent(self, e):
        super().resizeEvent(e)
        W, H = self.width(), self.height()
        x = W - 18 - 5 * 36 + 6
        for i, b in enumerate((self.b_holo, self.b_eye, self.b_hist, self.b_menu, self.b_close)):
            b.move(int(x + i * 36), 16)
        bar_w = min(560, W - 80)
        self._bar = QRectF((W - bar_w) / 2, H - 64, bar_w, 44)
        self.b_mic.move(int(self._bar.left() + 10), int(self._bar.top() + 7))
        self.b_send.move(int(self._bar.right() - 40), int(self._bar.top() + 7))
        self.edit.setGeometry(int(self._bar.left() + 48), int(self._bar.top() + 6),
                              int(bar_w - 96), 32)
        self.pill.move(int(W / 2 - 75), int(H - 64 - 56))

    # ── per frame ────────────────────────────────────────────────────────────
    def _tick(self):
        now = time.time()
        dt = now - self._last_t
        self._last_t = now
        h = self.hud
        speaking = bool(getattr(h, "speaking", False))
        state = str(getattr(h, "state", "") or "")
        amp = float(getattr(h, "_amp_disp", 0.0) or 0.0)
        muted = bool(getattr(h, "muted", False))
        if speaking and not self._was_speaking and self._you_t and self._first_word is None:
            self._first_word = now - self._you_t
        self._was_speaking = speaking
        self.scene.step(dt, amp, speaking, state in ("THINKING", "PROCESSING"), muted)
        self.b_mic.on = muted
        self.pill.on = self.b_eye.on = self.vision
        self._refresh_preview()
        if self.isVisible() and not (self.window().isMinimized()):
            self.update()

    def _state_word(self) -> tuple[str, QColor]:
        h = self.hud
        if getattr(h, "muted", False):
            return "MUTED", DIM
        if getattr(h, "speaking", False):
            return "SPEAKING", RED
        st = str(getattr(h, "state", "") or "").upper()
        if st in ("THINKING", "PROCESSING"):
            return "THINKING", GOLD
        if st == "LISTENING":
            return "LISTENING", QColor("#ff6b7d")
        return "STANDBY", RED

    # ── painting ─────────────────────────────────────────────────────────────
    def paintEvent(self, _):
        p = QPainter(self)
        if not p.isActive():
            return
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        W, H = self.width(), self.height()
        s = self.scene
        self._card_hits = []
        self._anchors = {}
        # the scene
        from gui import reactors
        design = reactors.chosen("ultron")
        if self.view == "uface" and not design:
            r = max(40.0, min(W * 0.16, (H - 150) / 3.2))
            cy = 70 + 1.25 * r
            s.paint_face_scene(p, W, H, W / 2, cy, r)
            self._core_rect = QRectF(W / 2 - r * 0.7, cy - r * 1.1, r * 1.4, r * 2.0)
        else:
            s._background(p, W, H)
            p.fillRect(0, 0, W, H, QColor(0, 0, 0, 120))
            r = max(40.0, min(W * 0.14, (H - 200) * 0.26))
            cx, cy = W / 2, H * 0.42
            self._paint_grid(p, W, H)
            self._paint_bearing(p, cx, cy, r)
            if design:
                level = 0.45 + 0.4 * abs(math.sin(time.time() * 9)) if getattr(self.hud, "speaking", False) else 0.1
                reactors.paint(p, design, "ultron", cx, cy, r * 0.95, time.time(), level)
            else:
                s.paint_blob(p, cx, cy, r)
            self._core_rect = QRectF(cx - r * 1.2, cy - r * 1.2, r * 2.4, r * 2.4)

        self._paint_header(p, W)
        self._paint_chips(p, W)
        self._paint_alarm(p, W, H)
        self._paint_transcript(p, W, H)
        self._paint_system(p, W, H)
        self._paint_connectors(p)
        self._paint_status(p, W, H)
        self._paint_bar(p)
        p.end()

    # ── status chips, the intruder pulse, the live preview ──────────────────
    def alarm(self):
        """A voice that is not the creator's was just refused."""
        self._alarm_t = time.time()
        self.voice_state = "intruder"

    def _chip(self, p, x, y, text, on, col=None):
        f = _mono(8, QFont.Weight.Bold, 1.5)
        p.setFont(f)
        w = QFontMetrics(f).horizontalAdvance(text) + 22
        r = QRectF(x, y, w, 18)
        c = col or (RED if on else DIM)
        p.setPen(QPen(_a(c, 0.9 if on else 0.4), 1.0))
        p.setBrush(QBrush(_a(c, 0.16 if on else 0.04)))
        p.drawRoundedRect(r, 9, 9)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(_a(c, (0.6 + 0.4 * math.sin(time.time() * 4)) if on else 0.4)))
        p.drawEllipse(QPointF(x + 9, y + 9), 3, 3)
        p.setPen(QPen(INK if on else DIM))
        p.drawText(QRectF(x + 15, y, w - 17, 18), Qt.AlignmentFlag.AlignVCenter, text)
        return w + 6

    def _paint_chips(self, p, W):
        x, y = 18.0, 66.0
        vs = self.voice_state
        if vs == "intruder" and time.time() - self._alarm_t > 6:
            self.voice_state = vs = "creator" if self.voice_id == "on" else ""
        if vs == "intruder":
            x += self._chip(p, x, y, "VOICE: NOT MY CREATOR", True, QColor("#ff4d2e"))
        elif vs.startswith("learning"):
            x += self._chip(p, x, y, f"VOICE: {vs.upper()}", True, GOLD)
        elif self.voice_id == "on":
            x += self._chip(p, x, y, "VOICE: CREATOR", True)
        else:
            x += self._chip(p, x, y, "VOICE: OPEN", False)
        x += self._chip(p, x, y, "VISION LIVE" if self.vision else "VISION", self.vision)
        x += self._chip(p, x, y, "PILOT ACTIVE" if self.pilot else "PILOT", self.pilot)
        x += self._chip(p, x, y, "OMNIROUTE", self.omni)
        self._chip(p, x, y, "ROAMIES", self.roamies)

    def _paint_alarm(self, p, W, H):
        age = time.time() - self._alarm_t
        if age > 1.6:
            return
        a = (1 - age / 1.6) * (0.5 + 0.5 * math.sin(age * 18))
        g = QRadialGradient(W / 2, H / 2, max(W, H) * 0.75)
        g.setColorAt(0.55, _a(QColor("#ff2a3d"), 0.0))
        g.setColorAt(1.0, _a(QColor("#ff2a3d"), 0.45 * a))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(g))
        p.drawRect(QRectF(0, 0, W, H))

    def _refresh_preview(self):
        """A small live picture of the shared screen for the NOW card (1 a second)."""
        if not self.vision or time.time() - self._preview_t < 1.0 or getattr(self, "_grabbing", False):
            return
        self._preview_t = time.time()
        self._grabbing = True

        def work():
            try:
                import mss
                from PIL import Image
                from PyQt6.QtGui import QImage
                with mss.mss() as sct:
                    mon = sct.monitors[1] if len(sct.monitors) > 1 else sct.monitors[0]
                    shot = sct.grab(mon)
                img = Image.frombytes("RGB", shot.size, shot.rgb)
                img.thumbnail((400, 225))
                data = img.tobytes("raw", "RGB")
                q = QImage(data, img.width, img.height, img.width * 3, QImage.Format.Format_RGB888).copy()
                self._preview = q
            except Exception:
                self._preview = None
            finally:
                self._grabbing = False
        threading.Thread(target=work, daemon=True, name="ultron-preview").start()

    def _paint_header(self, p, W):
        p.setFont(_mono(15, QFont.Weight.Bold, 7))
        p.setPen(QPen(RED))
        p.drawText(QPointF(18, 30), "U·L·T·R·O·N")
        p.setFont(_mono(10, QFont.Weight.DemiBold, 2))
        p.setPen(QPen(INK))
        p.drawText(QPointF(18, 46), "NEURAL INTERFACE · ONLINE")
        p.setFont(_mono(9))
        p.setPen(QPen(DIM))
        p.drawText(QPointF(18, 60), "Mark LVIII · Ultron edition")
        # clock
        x = W - 18 - 4 * 36 - 14
        p.setFont(_mono(22, QFont.Weight.Bold))
        p.setPen(QPen(INK))
        clock = time.strftime("%I:%M %p").lstrip("0").lower()
        fm = QFontMetrics(p.font())
        p.drawText(QPointF(x - fm.horizontalAdvance(clock), 36), clock)
        p.setFont(_mono(9, QFont.Weight.DemiBold, 1.5))
        p.setPen(QPen(DIM))
        date = time.strftime("%a, %d %b").upper()
        p.drawText(QPointF(x - QFontMetrics(p.font()).horizontalAdvance(date), 52), date)

    def _card(self, p, rect: QRectF, title: str, open_: bool, key: str, extra: str = ""):
        p.setPen(QPen(_a(RED, 0.55), 1.1))
        p.setBrush(QBrush(PANEL))
        p.drawRoundedRect(rect, 9, 9)
        # a JARVIS-style number tab, cut at an angle
        num = {"transcript": "01", "system": "02", "now": "03"}.get(key, "")
        if num:
            tab = QPainterPath()
            tab.moveTo(rect.left() + 10, rect.top() + 9)
            tab.lineTo(rect.left() + 34, rect.top() + 9)
            tab.lineTo(rect.left() + 40, rect.top() + 25)
            tab.lineTo(rect.left() + 10, rect.top() + 25)
            tab.closeSubpath()
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(RED))
            p.drawPath(tab)
            p.setFont(_mono(8, QFont.Weight.Bold))
            p.setPen(QPen(QColor("#120206")))
            p.drawText(QRectF(rect.left() + 10, rect.top() + 9, 26, 16), Qt.AlignmentFlag.AlignCenter, num)
            rect = QRectF(rect.left() + 34, rect.top(), rect.width() - 34, rect.height())
            self._anchors[key] = (rect.left() - 34, rect.top(), rect.width() + 34, rect.height())
        p.setFont(_mono(10, QFont.Weight.Bold, 2))
        p.setPen(QPen(RED))
        p.drawText(QPointF(rect.left() + 14, rect.top() + 22), title)
        if extra:
            tw = QFontMetrics(p.font()).horizontalAdvance(title)
            p.setPen(QPen(RED, 0))
            p.setBrush(QBrush(RED))
            p.drawEllipse(QPointF(rect.left() + 26 + tw, rect.top() + 18), 3, 3)
            p.setFont(_mono(10))
            p.setPen(QPen(INK))
            p.drawText(QPointF(rect.left() + 34 + tw, rect.top() + 22), extra)
        # chevron
        c = QPointF(rect.right() - 18, rect.top() + 17)
        p.setPen(QPen(DIM, 1.4))
        d = 3.5 if open_ else -3.5
        p.drawLine(QPointF(c.x() - 4, c.y() - d / 2), QPointF(c.x(), c.y() + d / 2))
        p.drawLine(QPointF(c.x(), c.y() + d / 2), QPointF(c.x() + 4, c.y() - d / 2))
        self._card_hits.append((QRectF(rect.left(), rect.top(), rect.width(), 30), key))

    def _paint_transcript(self, p, W, H):
        w = min(300.0, W * 0.24)
        big = self.history_big
        x, y = 18.0, 92.0
        if not self.transcript_open:
            self._card(p, QRectF(x, y, w, 32), "TRANSCRIPT", False, "transcript")
            return
        f = _mono(11)
        fm = QFontMetrics(f)
        inner = w - 28
        rows = []
        lines = list(self.lines)[-(30 if big else 6):]
        if not lines:
            lines = [("sys", "Press Space or tap the core, then speak. You can also type below.", "")]
        for who, text, t in lines:
            br = fm.boundingRect(0, 0, int(inner), 2000, int(Qt.TextFlag.TextWordWrap), text)
            rows.append((who, text, t, br.height()))
        body = sum(r[3] + (16 if r[0] != "sys" else 4) for r in rows) + 8
        h = min(H - y - 150 if big else 300.0, 40 + body)
        rect = QRectF(x, y, w, max(70.0, h))
        self._card(p, rect, "TRANSCRIPT", True, "transcript")
        p.save()
        p.setClipRect(rect.adjusted(10, 32, -10, -8))
        cy = rect.top() + 36
        # newest at the bottom: start so the last rows fit
        total = body
        avail = rect.height() - 44
        if total > avail:
            cy -= (total - avail)
        for who, text, t, hh in rows:
            if who != "sys":
                p.setFont(_mono(9, QFont.Weight.Bold, 1.2))
                p.setPen(QPen(RED if who == "ultron" else GOLD))
                p.drawText(QPointF(x + 14, cy + 10), ("ULTRON" if who == "ultron" else "YOU") + (f"  {t}" if t else ""))
                cy += 14
            p.setFont(f)
            p.setPen(QPen(INK if who != "sys" else DIM))
            p.drawText(QRectF(x + 14, cy, inner, hh + 2), int(Qt.TextFlag.TextWordWrap), text)
            cy += hh + (6 if who != "sys" else 4)
        p.restore()

    def _bar_row(self, p, x, y, w, label, pct, txt=None, bar=(0.42, 0.44)):
        p.setFont(_mono(9, QFont.Weight.DemiBold, 1))
        p.setPen(QPen(DIM))
        p.drawText(QPointF(x, y + 8), label)
        bx, bw = x + w * bar[0], w * bar[1]
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor(60, 10, 16)))
        p.drawRoundedRect(QRectF(bx, y + 3, bw, 4), 2, 2)
        if pct is not None and pct >= 0:
            col = GOLD if pct < 30 else RED
            p.setBrush(QBrush(col))
            p.drawRoundedRect(QRectF(bx, y + 3, bw * max(0.0, min(1.0, pct / 100)), 4), 2, 2)
        p.setPen(QPen(INK))
        p.drawText(QRectF(x, y - 2, w, 14), Qt.AlignmentFlag.AlignRight,
                   txt if txt is not None else ("—" if pct is None or pct < 0 else f"{pct:.0f}%"))

    def _kv(self, p, x, y, w, k, v):
        p.setFont(_mono(9, QFont.Weight.DemiBold, 1))
        p.setPen(QPen(DIM))
        p.drawText(QPointF(x, y + 9), k)
        p.setFont(_mono(10))
        p.setPen(QPen(INK))
        fm = QFontMetrics(p.font())
        p.drawText(QRectF(x, y - 1, w, 14), Qt.AlignmentFlag.AlignRight,
                   fm.elidedText(str(v), Qt.TextElideMode.ElideLeft, int(w * 0.62)))

    def _paint_system(self, p, W, H):
        d = _STATS.d if _STATS else {}
        w = min(320.0, W * 0.26)
        x, y = W - w - 18, 92.0
        if not self.system_open:
            rect = QRectF(x, y, w, 32)
            self._card(p, rect, "SYSTEM", False, "system")
            ny = rect.bottom() + 10
        else:
            rect = QRectF(x, y, w, min(H - y - 140, 452.0))
            self._card(p, rect, "SYSTEM", True, "system")
            ix, iw = x + 14, w - 28
            cy = y + 38
            # CPU with its sparkline
            cpu = d.get("cpu", 0.0)
            self._kv(p, ix, cy, iw, "CPU", f"{cpu:.0f}%")
            cy += 16
            g = QRectF(ix, cy, iw, 26)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(QColor(40, 6, 10, 180)))
            p.drawRect(g)
            hist = list(_STATS.hist) if _STATS else []
            if hist:
                path = QPainterPath()
                for i, v in enumerate(hist):
                    pt = QPointF(g.left() + i / (len(hist) - 1) * g.width(), g.bottom() - v / 100 * g.height())
                    (path.moveTo if i == 0 else path.lineTo)(pt)
                p.setPen(QPen(RED, 1.4))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawPath(path)
            cy += 34
            ram_u, ram_t = d.get("ram_used", 0), d.get("ram_total", 0)
            gpu = d.get("gpu", -1)
            wide = (0.16, 0.44)
            self._bar_row(p, ix, cy, iw, "RAM", (ram_u / ram_t * 100) if ram_t else None,
                          f"{ram_u:.1f} / {ram_t:.1f} GB" if ram_t else "—", wide)
            cy += 16
            self._bar_row(p, ix, cy, iw, "GPU", gpu if gpu >= 0 else None, None, wide)
            cy += 16
            vu, vt = d.get("vram_used", 0), d.get("vram_total", 0)
            self._bar_row(p, ix, cy, iw, "VRAM", (vu / vt * 100) if vt else None,
                          f"{vu:.1f} / {vt:.0f} GB" if vt else "—", wide)
            cy += 24
            # health ring + bars
            link = 0.0 if str(getattr(self.hud, "state", "")).upper() in ("OFFLINE", "ERROR", "RECONNECTING", "CONNECTING") else 100.0
            fw = self._first_word
            speed = None if fw is None else max(0.0, min(100.0, 100 - (fw - 0.8) * 20))
            bars = [("CPU HEADROOM", 100 - cpu),
                    ("MEMORY FREE", (100 - ram_u / ram_t * 100) if ram_t else None),
                    ("GPU HEADROOM", (100 - gpu) if gpu >= 0 else None),
                    ("GPU MEM FREE", (100 - vu / vt * 100) if vt else None),
                    ("DISK FREE", d.get("disk_free", -1)),
                    ("BATTERY", d.get("battery", -1)),
                    ("BRAIN LINK", link),
                    ("BRAIN SPEED", speed)]
            vals = [v for _, v in bars if v is not None and v >= 0]
            health = sum(vals) / len(vals) if vals else 0
            rc = QPointF(ix + 30, cy + 62)
            p.setPen(QPen(QColor(60, 10, 16), 6))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(rc, 24, 24)
            pen = QPen(RED, 6)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.drawArc(QRectF(rc.x() - 24, rc.y() - 24, 48, 48), 90 * 16, int(-health / 100 * 360 * 16))
            p.setFont(_mono(12, QFont.Weight.Bold))
            p.setPen(QPen(INK))
            p.drawText(QRectF(rc.x() - 24, rc.y() - 12, 48, 16), Qt.AlignmentFlag.AlignCenter, f"{health:.0f}%")
            p.setFont(_mono(7, QFont.Weight.DemiBold, 1))
            p.setPen(QPen(DIM))
            p.drawText(QRectF(rc.x() - 24, rc.y() + 3, 48, 12), Qt.AlignmentFlag.AlignCenter, "HEALTH")
            bx = ix + 70
            for i, (lab, v) in enumerate(bars):
                self._bar_row(p, bx, cy + i * 15, iw - 70, lab, v)
            cy += len(bars) * 15 + 14
            p.setPen(QPen(_a(RED, 0.25), 1))
            p.drawLine(QPointF(ix, cy), QPointF(ix + iw, cy))
            cy += 10
            fw_txt = "—" if fw is None else f"{fw:.1f} s to first word"
            up = int(time.time() - _START)
            for k, v in (("MODEL", self.model), ("GRAPHICS", d.get("gpu_name") or "—"),
                         ("SPEED", fw_txt), ("EARS", self.ears), ("VOICE", self.voice_name),
                         ("VOICE ID", {"on": "creator only", "off": "off"}.get(self.voice_id, "listening to learn")),
                         ("UPTIME", f"{up // 3600}h {up % 3600 // 60}m")):
                if cy + 14 > rect.bottom() - 6:
                    break
                self._kv(p, ix, cy, iw, k, v)
                cy += 17
            ny = rect.bottom() + 10
        word, _c = self._state_word()
        prev = self._preview if self.vision else None
        now = QRectF(x, ny, w, 32 + (int(w * 9 / 16) - 20 if prev is not None else 0))
        self._card(p, now, "NOW", False, "now", extra=self.now_text if word == "STANDBY" else word.title())
        if prev is not None and now.bottom() < H - 10:
            pr = QRectF(x + 12, ny + 34, w - 24, (w - 24) * 9 / 16)
            p.save()
            path = QPainterPath()
            path.addRoundedRect(pr, 6, 6)
            p.setClipPath(path)
            p.drawImage(pr, prev)
            p.restore()
            p.setPen(QPen(_a(RED, 0.6), 1.0))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(pr, 6, 6)
            p.setFont(_mono(8, QFont.Weight.Bold, 1.5))
            p.setPen(QPen(RED))
            p.drawText(QPointF(pr.left() + 8, pr.top() + 14), "● LIVE")

    def _paint_status(self, p, W, H):
        word, col = self._state_word()
        y = H - 64 - 56 - 24
        p.setFont(_mono(11, QFont.Weight.Bold, 4))
        fm = QFontMetrics(p.font())
        tw = fm.horizontalAdvance(word)
        pulse = 0.6 + 0.4 * math.sin(time.time() * 3)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(_a(col, pulse)))
        p.drawEllipse(QPointF(W / 2 - tw / 2 - 12, y - 4), 3.5, 3.5)
        p.setPen(QPen(col))
        p.drawText(QPointF(W / 2 - tw / 2, y), word)
        # JARVIS-style brackets and an oscilloscope line under the word
        bx = tw / 2 + 24
        p.setPen(QPen(_a(col, 0.8), 1.3))
        for sg in (-1, 1):
            x = W / 2 + sg * bx
            p.drawLine(QPointF(x, y - 14), QPointF(x, y + 4))
            p.drawLine(QPointF(x, y - 14), QPointF(x - sg * 6, y - 14))
            p.drawLine(QPointF(x, y + 4), QPointF(x - sg * 6, y + 4))
        amp = float(getattr(self.hud, "_amp_disp", 0.0) or 0.0)
        t = self.scene.t * 2.0
        span = min(W * 0.42, 380.0)
        path = QPainterPath()
        for i in range(97):
            u = i / 96
            env = math.sin(u * math.pi) ** 1.5
            yv = env * (1.2 + amp * 20) * (math.sin(u * 23 + t * 7) * 0.55 + math.sin(u * 41 - t * 11) * 0.3)
            pt = QPointF(W / 2 - span / 2 + u * span, y + 16 - yv)
            (path.moveTo if i == 0 else path.lineTo)(pt)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(_a(col, 0.15), 4))
        p.drawPath(path)
        p.setPen(QPen(_a(col, 0.85), 1.2))
        p.drawPath(path)

    # ── JARVIS-style touches, in Ultron's colours ───────────────────────────
    def _paint_grid(self, p, W, H):
        key = (W, H)
        if getattr(self, "_grid_key", None) != key:
            from PyQt6.QtGui import QPixmap
            pm = QPixmap(max(1, W), max(1, H))
            pm.fill(QColor(0, 0, 0, 0))
            q = QPainter(pm)
            q.setPen(QPen(QColor(255, 40, 60, 16), 1))
            for x in range(0, W, 40):
                q.drawLine(x, 0, x, H)
            for y in range(0, H, 40):
                q.drawLine(0, y, W, y)
            q.setPen(QPen(QColor(255, 40, 60, 40), 1))
            for x in range(0, W, 40):
                for y in range(0, H, 40):
                    q.drawLine(x - 2, y, x + 2, y)
            q.end()
            self._grid_pm, self._grid_key = pm, key
        p.drawPixmap(0, 0, self._grid_pm)

    def _paint_bearing(self, p, cx, cy, r):
        """A bearing scale round the core, like JARVIS's deck — turning slowly."""
        # Stay clear of the header above and the status line below.
        R1 = max(r * 1.25, min(r * 1.92, cy - 110, self.height() - 190 - cy))
        rot = self.scene.t * 6.0
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(_a(RED, 0.22), 1.0))
        p.drawEllipse(QPointF(cx, cy), R1, R1)
        p.drawEllipse(QPointF(cx, cy), R1 * 0.88, R1 * 0.88)
        p.setFont(_mono(8, QFont.Weight.DemiBold))
        for k in range(72):
            deg = k * 5
            a = math.radians(deg + rot)
            long_ = deg % 30 == 0
            r0 = R1 - (12 if long_ else 6)
            p.setPen(QPen(_a(RED, 0.55 if long_ else 0.25), 1.2 if long_ else 0.8))
            p.drawLine(QPointF(cx + math.cos(a) * r0, cy + math.sin(a) * r0),
                       QPointF(cx + math.cos(a) * R1, cy + math.sin(a) * R1))
            if long_:
                tx, ty = cx + math.cos(a) * (R1 + 14), cy + math.sin(a) * (R1 + 14)
                p.setPen(QPen(_a(DIM, 0.8)))
                p.drawText(QRectF(tx - 14, ty - 7, 28, 14), Qt.AlignmentFlag.AlignCenter, f"{deg:03d}")
        # two lit arcs and a sweeping scan line
        p.setPen(QPen(_a(RED, 0.6), 2.4))
        rect = QRectF(cx - R1 * 0.94, cy - R1 * 0.94, R1 * 1.88, R1 * 1.88)
        for st in (-rot * 2, -rot * 2 + 180):
            p.drawArc(rect, int(st * 16), 36 * 16)
        a = math.radians(-rot * 3)
        p.setPen(QPen(_a(RED, 0.25), 1.0))
        p.drawLine(QPointF(cx + math.cos(a) * R1 * 0.3, cy + math.sin(a) * R1 * 0.3),
                   QPointF(cx + math.cos(a) * R1 * 0.88, cy + math.sin(a) * R1 * 0.88))

    def _paint_connectors(self, p):
        """Lines from the cards to the core with pulses running in, as JARVIS's panels have."""
        c = self._core_rect.center()
        t = self.scene.t
        for i, key in enumerate(("transcript", "system", "now")):
            a = self._anchors.get(key)
            if not a:
                continue
            x, y, w, h = a
            right_side = x > c.x()
            sx = x if right_side else x + w
            sy = y + 16
            elbow = QPointF(sx + (-28 if right_side else 28), sy)
            end = QPointF(c.x() + (-1 if not right_side else 1) * self._core_rect.width() * 0.62,
                          c.y() + (i - 1) * 24)
            pts = [QPointF(sx, sy), elbow, QPointF(elbow.x(), end.y()) if abs(end.y() - sy) > 2 else elbow, end]
            p.setPen(QPen(_a(RED, 0.28), 1.0, Qt.PenStyle.DashLine))
            for a0, b0 in zip(pts, pts[1:]):
                p.drawLine(a0, b0)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(_a(RED, 0.8)))
            p.drawEllipse(pts[0], 2.5, 2.5)
            # a pulse travelling toward the core
            segs = list(zip(pts, pts[1:]))
            lens = [math.hypot(b0.x() - a0.x(), b0.y() - a0.y()) for a0, b0 in segs]
            total = sum(lens) or 1.0
            d = ((t * 0.35 + i * 0.33) % 1.0) * total
            for (a0, b0), ln in zip(segs, lens):
                if d <= ln and ln > 0:
                    k = d / ln
                    q = QPointF(a0.x() + (b0.x() - a0.x()) * k, a0.y() + (b0.y() - a0.y()) * k)
                    g = QRadialGradient(q, 7)
                    g.setColorAt(0.0, _a(QColor("#ffd0d6"), 0.9))
                    g.setColorAt(0.4, _a(RED, 0.5))
                    g.setColorAt(1.0, _a(RED, 0.0))
                    p.setBrush(QBrush(g))
                    p.drawEllipse(q, 7, 7)
                    break
                d -= ln

    def _paint_bar(self, p):
        r = self._bar
        p.setPen(QPen(_a(RED, 0.5), 1.2))
        p.setBrush(QBrush(QColor(20, 3, 7, 230)))
        p.drawRoundedRect(r, 12, 12)

    # ── input ────────────────────────────────────────────────────────────────
    def _send(self):
        t = self.edit.text().strip()
        if t:
            self.edit.clear()
            self.add_line("you", t)
            self.command.emit(t)

    def _toggle_history(self):
        self.history_big = not self.history_big
        self.transcript_open = True
        self.b_hist.on = self.history_big
        self.update()

    def _open_menu(self):
        m = QMenu(self)
        m.setStyleSheet("QMenu { background: #12030a; color: #f3d6da; border: 1px solid #7a0d18; }"
                        "QMenu::item:selected { background: #3a0610; }")
        for key, text in (("holo", "Holo Lab"), ("game", "Game Pilot…"), ("command", "Command Center  (F9)"), ("view", "Switch blob / face"),
                          ("navigator", "Navigator — give me a goal for your PC…"),
                          ("pilot", "Pilot mode…"),
                          ("explain", "Explain something on screen  (Ctrl+Shift+A)"),
                          ("model3d", "3-D model from the camera…"), ("omni", "OmniRoute & combos…"),
                          ("face_model", "Use my own 3-D model as his face (.obj / .glb)…"),
                          ("face_builtin", "Use the built-in 3-D face"),
                          ("buddy", "Roamies companion on / off  (F8)"),
                          ("voiceid", "Voice ID — learn my voice again"),
                          ("voiceid_off", "Voice ID off (answer anyone)"),
                          ("studio", "Studio  (F6)"), ("setup", "Settings…"), (None, None),
                          ("jarvis", "Stand down — back to JARVIS"),
                          ("ai:friday", "Switch to Friday"), ("ai:nova", "Switch to EV")):
            if key is None:
                m.addSeparator()
                continue
            act = m.addAction(text)
            act.setData(key)
        a = m.exec(self.b_menu.mapToGlobal(self.b_menu.rect().bottomLeft()))
        if a is not None:
            k = a.data()
            if k == "view":
                self.view_toggled.emit()
            elif k in ("face_model", "face_builtin"):
                self._choose_face_model(k == "face_model")
            elif k == "jarvis":
                self.stand_down.emit()
            else:
                self.menu_action.emit(k)

    def _choose_face_model(self, pick: bool) -> None:
        """Point Ultron's face at a .obj / .glb file, or back at the built-in head."""
        from PyQt6.QtWidgets import QFileDialog, QMessageBox
        from memory.config_manager import save_plugin_config
        path = ""
        if pick:
            path, _ = QFileDialog.getOpenFileName(self, "Ultron's face — choose a 3-D model", "",
                                                  "3-D models (*.obj *.glb)")
            if not path:
                return
            try:
                from core import ultron3d
                mesh = ultron3d.load_model(path)
            except Exception as ex:
                QMessageBox.warning(self, "Ultron's face", f"That model could not be used:\n{ex}")
                return
            msg = (f"Loaded — {len(mesh['faces'])} triangles after thinning.\n\n"
                   "Tip: if he faces sideways or away, say \"Ultron, turn your model 90 degrees\".")
        save_plugin_config("ultron_takeover", {"face_model": path, "face_3d": True})
        if pick:
            QMessageBox.information(self, "Ultron's face", msg)

    def mousePressEvent(self, e):
        pos = e.position()
        for r, key in self._card_hits:
            if r.contains(pos):
                if key == "transcript":
                    self.transcript_open = not self.transcript_open
                elif key == "system":
                    self.system_open = not self.system_open
                self.update()
                return
        if self._core_rect.contains(pos):
            self._core_click_t = time.time()
            QTimer.singleShot(260, self._maybe_single)
            return
        self.setFocus()
        super().mousePressEvent(e)

    def _maybe_single(self):
        if getattr(self, "_core_click_t", 0) and time.time() - self._core_click_t >= 0.25:
            self._core_click_t = 0
            self.mic_toggled.emit()

    def mouseDoubleClickEvent(self, e):
        if self._core_rect.contains(e.position()):
            self._core_click_t = 0
            self.view_toggled.emit()
            return
        super().mouseDoubleClickEvent(e)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Space and not self.edit.hasFocus():
            self.mic_toggled.emit()
            return
        super().keyPressEvent(e)
