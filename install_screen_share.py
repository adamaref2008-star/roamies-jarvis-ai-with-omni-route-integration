#!/usr/bin/env python3
"""
install_screen_share.py — adds SCREEN SHARE to JARVIS (Mark LVIII).

Put this file in the JARVIS folder (the one containing main.py and ui.py) and run:

    python install_screen_share.py

It adds:
  * plugins/screen_share.py  — JARVIS watches your screen and comments out loud
  * gui/companion.py         — the small floating JARVIS with captions
  * a SHARE SCREEN button (and F6) in the control panel

and patches gui/window.py, gui/widgets.py and ui.py. Every file it changes is
first copied to <file>.bak. Running it twice is safe. To undo: delete the two
new files and copy the .bak files back.
"""
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent

COMPANION_PY = r'''"""gui/companion.py — the small floating JARVIS that watches while you share your screen.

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
from PyQt6.QtWidgets import QWidget

from gui.style import px_font
from gui.theme import C, HoloAvatar, qcol

_W, _H = 300, 340          # default size; the user can resize by dragging the corner
_GRIP = 18                 # size of the resize corner, px
_CAPTION_H = 96            # room under the head for the spoken line
_CAPTION_HOLD = 6.0        # seconds a caption stays after the last word


class CompanionWindow(QWidget):
    stop_requested = pyqtSignal()        # the user pressed ✕ on the window

    def __init__(self, assistant_name: str = "JARVIS"):
        super().__init__(None, Qt.WindowType.Tool
                         | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setWindowTitle(f"{assistant_name} — watching")
        self.setMinimumSize(220, 260)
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

        self._place_default()

    # ── public (Qt thread) ────────────────────────────────────────────────────

    def start(self) -> None:
        self._step_t = time.time()
        self._tmr.start(16)
        self.show()
        self.raise_()

    def stop(self) -> None:
        self._tmr.stop()
        self.hide()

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

        # resize grip
        p.setPen(QPen(QColor(qcol(C.BORDER_B)), 1.2))
        for k in (6, 11, 16):
            p.drawLine(int(w - k - 2), int(h - 4), int(w - 4), int(h - k - 2))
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
'''

SCREEN_SHARE_PY = r'''"""
screen_share — share your screen with JARVIS, Discord-style, and he comments.

You start it ("Jarvis, watch my screen", "share my screen, I'm gonna play
Elden Ring") and stop it ("stop watching", or the ✕ on his little window).
While it runs a small floating JARVIS sits on top of everything with a live
dot, and every few seconds he looks at the screen and, when there is something
worth saying, says it out loud — with the words captioned under his face.

Nothing is captured unless you started it, and only while it runs. Frames go to
the configured model for the comment and are not written to disk.

How it fits the app (see AGENTS.md):
  * no Qt here — the window is shown through player.show_companion() /
    player.companion_say(), which hand the work to the Qt thread;
  * the model is reached through core.gemini (deadlines, fallback ladder);
  * speech goes through player.request_say(), the same channel reminders use.
"""
from __future__ import annotations

import io
import threading
import time

PLUGIN = {
    "name": "screen_share",
    "description": (
        "Start, stop or check a live SCREEN SHARE where JARVIS watches the user's "
        "screen and comments out loud on what they do — a game they play or work "
        "they are doing — shown with a small floating JARVIS window. Use when the "
        "user says things like 'watch my screen', 'share my screen', 'comment on "
        "my game', 'stop watching', 'stop sharing', or 'what do you think of this' "
        "(action=comment_now). For a single one-off look at the screen with no "
        "ongoing commentary, use screen_process instead, not this tool."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "start | stop | status | comment_now. Default: start.",
            },
            "mode": {
                "type": "STRING",
                "description": (
                    "auto (default: he decides from what he sees) | gaming (react "
                    "like a friend watching the game) | work (speak only when it "
                    "helps: errors, mistakes, ideas)."
                ),
            },
            "interval": {
                "type": "NUMBER",
                "description": "Seconds between looks, 10 to 180. Default 25.",
            },
            "monitor": {
                "type": "NUMBER",
                "description": "Which monitor to share: 1 is the main one. Default 1.",
            },
        },
        "required": [],
    },
}

_MIN_INTERVAL, _MAX_INTERVAL, _DEFAULT_INTERVAL = 10.0, 180.0, 25.0
_MAX_W = 1280                    # longest side sent to the model
_CHANGE_THRESHOLD = 5.0          # mean grey-level change (0-255) that counts as "different"
_QUIET_FORCE = 4                 # even on a still screen, look again every N intervals
_HISTORY = 6                     # recent comments remembered, so he does not repeat himself

_lock = threading.Lock()
_session: "_Share | None" = None


# ── the loop ──────────────────────────────────────────────────────────────────

class _Share:
    def __init__(self, player, mode: str, interval: float, monitor: int):
        self.player = player
        self.mode = mode
        self.interval = interval
        self.monitor = monitor
        self.stop_evt = threading.Event()
        self.now_evt = threading.Event()
        self.thread = threading.Thread(target=self._run, name="screen-share", daemon=True)
        self.history: list[str] = []
        self.last_thumb = None
        self.last_look = 0.0
        self.quiet_looks = 0
        self.mute_until = 0.0
        self.comments = 0

    # lifecycle ---------------------------------------------------------------

    def start(self) -> None:
        self.player.show_companion(True)
        self.player.companion_say(status="WATCHING")
        self.thread.start()

    def stop(self) -> None:
        self.stop_evt.set()
        self.now_evt.set()
        try:
            self.player.show_companion(False)
        except Exception:
            pass

    # helpers -----------------------------------------------------------------

    def _speaking(self) -> bool:
        """JARVIS is already talking — his own earlier comment, or any reply."""
        if time.monotonic() < self.mute_until:
            return True
        try:
            if self.player.companion_speaking():
                return True
            hud = self.player._win.hud            # state line: SPEAKING / THINKING
            return bool(getattr(hud, "speaking", False))
        except Exception:
            return False

    def _grab(self):
        """One frame of the chosen monitor -> (jpeg_bytes, small_grey_array)."""
        import mss
        import numpy as np
        from PIL import Image

        with mss.mss() as sct:
            mons = sct.monitors
            idx = self.monitor if 1 <= self.monitor < len(mons) else 1
            shot = sct.grab(mons[idx] if len(mons) > 1 else mons[0])
            img = Image.frombytes("RGB", shot.size, shot.rgb)
        thumb = np.asarray(img.resize((48, 27)).convert("L"), dtype=np.float32)
        img.thumbnail((_MAX_W, _MAX_W))
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=80)
        return buf.getvalue(), thumb

    def _language(self) -> str:
        try:
            from memory.memory_manager import load_memory
            entry = load_memory().get("identity", {}).get("language", {})
            lang = entry.get("value", "") if isinstance(entry, dict) else str(entry)
            return lang.strip() or "the language the user speaks to you"
        except Exception:
            return "the language the user speaks to you"

    def _prompt(self, forced: bool) -> str:
        mode_rule = {
            "gaming": (
                "The user is playing a game. React like a sharp friend watching "
                "over their shoulder: name what is actually happening (a fight, a "
                "low health bar, a puzzle, a score, a mistake, a clutch), give a "
                "short tip or a dry joke. Be specific to THIS frame."
            ),
            "work": (
                "The user is working. Stay out of the way: speak only when you "
                "can add something concrete — an error message, a typo, a bug, a "
                "better approach, a missing step. Routine work gets SKIP."
            ),
        }.get(self.mode, (
            "First work out whether this is a game, work or something else, then "
            "comment the way a good friend or colleague watching would."
        ))
        recent = "\n".join(f"- {c}" for c in self.history[-_HISTORY:]) or "(nothing yet)"
        skip = ("" if forced else
                "If there is nothing new or worth saying, reply with exactly: SKIP\n")
        return (
            "You are JARVIS, watching the user's screen live while they share it "
            "with you. The image is their screen right now.\n"
            f"{mode_rule}\n\n"
            "Rules:\n"
            "- ONE or TWO short spoken sentences. No lists, no markdown, no emoji.\n"
            "- Speak TO the user, in the first person, in "
            f"{self._language()}.\n"
            "- Never describe the whole screen. Say one thing about what matters now.\n"
            "- A small floating window with your own face is you — ignore it.\n"
            "- Do not read out passwords, keys, tokens or private messages you can "
            "see; if the screen is mostly private content, reply SKIP.\n"
            f"{skip}"
            "- Do not repeat a point you already made:\n"
            f"{recent}\n\n"
            "Reply with only the words to say."
        )

    def _comment(self, jpeg: bytes, forced: bool) -> str:
        from core import gemini
        from google.genai import types

        contents = [
            types.Part.from_bytes(data=jpeg, mime_type="image/jpeg"),
            self._prompt(forced),
        ]
        resp = gemini.call(contents, tier=gemini.SMART, timeout_ms=30_000, vision=True)
        text = (getattr(resp, "text", "") or "").strip() if resp is not None else ""
        text = text.strip("`\"' \n")
        if not text or text.upper().startswith("SKIP"):
            return ""
        return text[:320]

    def _say(self, text: str) -> None:
        self.history.append(text)
        self.comments += 1
        self.player.companion_say(caption=text, status="SPEAKING")
        # Speech takes a moment to start; hold off looking again until it has
        # plausibly finished (about 2.7 words a second, plus start-up).
        self.mute_until = time.monotonic() + 2.5 + len(text.split()) / 2.7
        self.player.request_say(
            "[SCREEN COMMENTARY — the user is sharing their screen with you and "
            "asked you to comment on it as you watch]\n"
            f"Say this to them now, in your own voice, keeping the meaning and the "
            f"language: {text}\n"
            "Say only that. Do not call any tools."
        )

    # main loop ---------------------------------------------------------------

    def _run(self) -> None:
        import numpy as np

        # First look comes quickly so he does not seem to have ignored the start.
        wait = 3.0
        while not self.stop_evt.is_set():
            forced = self.now_evt.wait(timeout=wait)
            self.now_evt.clear()
            if self.stop_evt.is_set():
                break
            wait = self.interval
            if self._speaking() and not forced:
                wait = 2.0
                continue
            try:
                self.player.companion_say(status="LOOKING")
                jpeg, thumb = self._grab()
                changed = True
                if self.last_thumb is not None and not forced:
                    diff = float(np.mean(np.abs(thumb - self.last_thumb)))
                    changed = diff >= _CHANGE_THRESHOLD
                    self.quiet_looks = 0 if changed else self.quiet_looks + 1
                    if not changed and self.quiet_looks < _QUIET_FORCE:
                        self.player.companion_say(status="WATCHING")
                        continue
                    self.quiet_looks = 0
                self.last_thumb = thumb
                text = self._comment(jpeg, forced)
                if text and not self.stop_evt.is_set():
                    self._say(text)
                else:
                    self.player.companion_say(status="WATCHING")
            except Exception as e:
                print(f"[ScreenShare] {type(e).__name__}: {e}")
                try:
                    self.player.companion_say(status="WATCHING")
                except Exception:
                    pass
                wait = max(self.interval, 15.0)
        print("[ScreenShare] stopped")


# ── plugin entry ──────────────────────────────────────────────────────────────

def _stop_current() -> bool:
    global _session
    with _lock:
        s, _session = _session, None
    if s is None:
        return False
    s.stop()
    return True


def run(parameters: dict, player=None, session_memory=None) -> str:
    global _session
    try:
        action = str(parameters.get("action") or "start").strip().lower()
        if player is None or not hasattr(player, "show_companion"):
            return "Sir, screen sharing needs the main window, and I don't have it here."

        if action in ("stop", "end", "off", "quit"):
            return ("Screen share ended. I can no longer see your screen."
                    if _stop_current() else "I wasn't watching your screen.")

        if action == "status":
            with _lock:
                s = _session
            if s is None:
                return "I'm not watching your screen."
            return (f"I'm watching in {s.mode} mode, looking every "
                    f"{int(s.interval)} seconds. I've commented {s.comments} times.")

        if action in ("comment_now", "now", "look"):
            with _lock:
                s = _session
            if s is None:
                return "Share your screen first and I'll look — say 'watch my screen'."
            s.now_evt.set()
            return "Looking now."

        # start (or restart with new settings)
        mode = str(parameters.get("mode") or "auto").strip().lower()
        if mode not in ("auto", "gaming", "work"):
            mode = "auto"
        try:
            interval = float(parameters.get("interval") or _DEFAULT_INTERVAL)
        except (TypeError, ValueError):
            interval = _DEFAULT_INTERVAL
        interval = max(_MIN_INTERVAL, min(_MAX_INTERVAL, interval))
        try:
            monitor = int(parameters.get("monitor") or 1)
        except (TypeError, ValueError):
            monitor = 1

        try:
            import mss  # noqa: F401
            from PIL import Image  # noqa: F401
        except ImportError as e:
            return f"Sir, I can't capture the screen: {e.name} is not installed."

        _stop_current()
        share = _Share(player, mode, interval, monitor)
        player.on_companion_stop = _stop_current       # the ✕ on his window ends the share
        with _lock:
            _session = share
        share.start()
        try:
            player.write_log(f"SYS: Screen share on ({mode}, every {int(interval)}s).")
        except Exception:
            pass
        return (f"Screen share on, {mode} mode. I'll look every {int(interval)} seconds "
                "and comment when there's something to say. Say stop watching to end it.")
    except Exception as e:
        return f"Sir, screen share failed: {e}"
'''

PATCHES = {
    "gui/window.py": [
        ("""    _camera_sig     = pyqtSignal(bytes)      # show camera frame preview (small overlay)
""", """    _camera_sig     = pyqtSignal(bytes)      # show camera frame preview (small overlay)
    _companion_sig  = pyqtSignal(bool)       # screen share: show / hide the floating companion
    _companion_cap_sig = pyqtSignal(str, str)  # (status, caption) for the companion
"""),
        ("""        self._camera_sig.connect(self._show_camera_frame)
""", """        self._camera_sig.connect(self._show_camera_frame)
        self._companion = None
        self._sharing = False
        self.on_companion_stop = None          # set by the screen_share plugin
        self.on_share_toggle = None            # set by JarvisUI: cb(start: bool)
        self._companion_sig.connect(self._on_companion_toggle)
        self._companion_cap_sig.connect(self._on_companion_caption)
"""),
        ("""        row.addWidget(self._interrupt_btn, 1)
        cmd.body.addLayout(row)
""", """        row.addWidget(self._interrupt_btn, 1)
        cmd.body.addLayout(row)
        self._share_btn = IconButton("screen", 38, "SHARE SCREEN", "PRI")
        self._share_btn.setToolTip("Let JARVIS watch your screen and comment live  [F6]")
        self._share_btn.clicked.connect(self._toggle_share)
        cmd.body.addWidget(self._share_btn)
        sc_share = QShortcut(QKeySequence("F6"), self)
        sc_share.activated.connect(self._toggle_share)
"""),
        ("""    def _show_camera_frame(self, img_bytes: bytes):""", """    def _toggle_share(self) -> None:
        \"\"\"The SHARE SCREEN button / F6: start or stop the live screen share.\"\"\"
        cb = self.on_share_toggle
        if cb is None:
            self._log.append_log("SYS: Screen share is not available yet.")
            return
        try:
            cb(not self._sharing)
        except Exception as e:
            self._log.append_log(f"ERR: screen share — {e}")

    def _style_share_btn(self) -> None:
        btn = getattr(self, "_share_btn", None)
        if btn is None:
            return
        if self._sharing:
            btn.set_look("screen", "STOP SHARING", "MUTED_C")
        else:
            btn.set_look("screen", "SHARE SCREEN", "PRI")

    def _on_companion_toggle(self, on: bool) -> None:
        \"\"\"Qt thread: create the floating companion on first use, show or hide it.\"\"\"
        self._sharing = bool(on)
        self._style_share_btn()
        try:
            if on:
                if self._companion is None:
                    from gui.companion import CompanionWindow
                    self._companion = CompanionWindow(self._assistant_name)
                    self._companion.stop_requested.connect(self._on_companion_x)
                self._companion.start()
            elif self._companion is not None:
                self._companion.stop()
        except Exception as e:
            print(f"[Companion] {e}")

    def _on_companion_x(self) -> None:
        \"\"\"The user pressed the X on the companion: end the share, not just the window.\"\"\"
        cb = self.on_companion_stop
        if cb is not None:
            try:
                cb()
                return
            except Exception as e:
                print(f"[Companion] stop callback failed: {e}")
        self._on_companion_toggle(False)

    def _on_companion_caption(self, status: str, caption: str) -> None:
        if self._companion is None:
            return
        if status:
            self._companion.set_status(status)
        if caption:
            self._companion.set_caption(caption)

    def _show_camera_frame(self, img_bytes: bytes):"""),
    ],
    "gui/widgets.py": [
        ("""        p.drawArc(QRectF(cx - s * 0.3, cy - s * 0.5, s * 0.8, s * 1.0), -60 * 16, 120 * 16)

""", """        p.drawArc(QRectF(cx - s * 0.3, cy - s * 0.5, s * 0.8, s * 1.0), -60 * 16, 120 * 16)
    elif kind == "screen":
        # a monitor on its stand, with a small "live" dot
        p.drawRoundedRect(QRectF(cx - s * 0.9, cy - s * 0.7, s * 1.8, s * 1.2), 2, 2)
        p.drawLine(QLineF(cx, cy + s * 0.5, cx, cy + s * 0.8))
        p.drawLine(QLineF(cx - s * 0.5, cy + s * 0.8, cx + s * 0.5, cy + s * 0.8))
        p.setBrush(QBrush(col))
        p.drawEllipse(QPointF(cx, cy - s * 0.1), s * 0.22, s * 0.22)

"""),
    ],
    "ui.py": [
        ("""        self.root = _RootShim(self._app)
""", """        self.root = _RootShim(self._app)
        self._win.on_share_toggle = self._share_toggle
"""),
        ("""        try:
            self._win.hud.push_visemes(frames, hop, at)
        except Exception:
            pass
""", """        try:
            self._win.hud.push_visemes(frames, hop, at)
        except Exception:
            pass
        comp = getattr(self._win, "_companion", None)
        if comp is not None:
            try:
                comp.push_visemes(frames, hop, at)
            except Exception:
                pass
"""),
        ("""        try:
            self._win.hud.set_audio_level(level)
        except Exception:
            pass
""", """        try:
            self._win.hud.set_audio_level(level)
        except Exception:
            pass
        comp = getattr(self._win, "_companion", None)
        if comp is not None:
            try:
                comp.set_audio_level(level)
            except Exception:
                pass
"""),
        ("""    def show_camera_frame(self, img_bytes: bytes):""", """    def _share_toggle(self, start: bool) -> None:
        \"\"\"SHARE SCREEN button / F6. Runs the screen_share plugin's own entry
        point, so the button and the voice command can never disagree.\"\"\"
        try:
            from plugins import screen_share
            msg = screen_share.run({"action": "start" if start else "stop"}, self)
            self.write_log(f"SYS: {msg}")
        except Exception as e:
            self.write_log(f"ERR: screen share — {e}")

    def show_companion(self, on: bool = True) -> None:
        \"\"\"Thread-safe: show or hide the small floating JARVIS (screen share).\"\"\"
        self._win._companion_sig.emit(bool(on))

    def companion_say(self, caption: str = "", status: str = "") -> None:
        \"\"\"Thread-safe: put a line of text and/or a status word on the companion.\"\"\"
        self._win._companion_cap_sig.emit(str(status or "")[:24], str(caption or "")[:400])

    def companion_speaking(self) -> bool:
        \"\"\"True while the companion's mouth schedule is still playing.\"\"\"
        comp = getattr(self._win, "_companion", None)
        try:
            return bool(comp is not None and comp.is_speaking())
        except Exception:
            return False

    @property
    def on_companion_stop(self):
        return self._win.on_companion_stop

    @on_companion_stop.setter
    def on_companion_stop(self, cb):
        self._win.on_companion_stop = cb

    def show_camera_frame(self, img_bytes: bytes):"""),
    ],
}

MARKERS = {"gui/window.py": "_companion_sig", "gui/widgets.py": 'kind == "screen"', "ui.py": "_share_toggle"}


def fail(msg):
    print(f"\n[!] {msg}")
    sys.exit(1)


def main():
    if not (ROOT / "main.py").exists() or not (ROOT / "gui" / "window.py").exists():
        fail("Run this from the JARVIS folder (the one with main.py and gui/).")

    # 1. check every patch applies BEFORE touching anything
    plans = {}
    for rel, edits in PATCHES.items():
        path = ROOT / rel
        raw = path.read_bytes().decode("utf-8")
        if MARKERS[rel] in raw:
            print(f"  = {rel}: already patched, skipping")
            continue
        nl = "\r\n" if "\r\n" in raw else "\n"
        text = raw.replace("\r\n", "\n")
        for old, new in edits:
            if text.count(old) != 1:
                fail(f"{rel}: could not find the spot to patch (this version of JARVIS "
                     f"differs from Mark LVIII). Nothing was changed.")
            text = text.replace(old, new, 1)
        plans[rel] = text.replace("\n", nl)

    # 2. write: backups first, then new files, then patches
    for rel, text in plans.items():
        path = ROOT / rel
        bak = path.with_name(path.name + ".bak")
        if not bak.exists():
            shutil.copy2(path, bak)
        path.write_bytes(text.encode("utf-8"))
        print(f"  + {rel}: patched (backup: {bak.name})")

    for rel, body in (("gui/companion.py", COMPANION_PY), ("plugins/screen_share.py", SCREEN_SHARE_PY)):
        (ROOT / rel).write_text(body, encoding="utf-8")
        print(f"  + {rel}: written")

    print("\nDone. Restart JARVIS, then click SHARE SCREEN (or press F6),")
    print('or say: "Jarvis, watch my screen" / "watch my screen, gaming mode".')


if __name__ == "__main__":
    main()
