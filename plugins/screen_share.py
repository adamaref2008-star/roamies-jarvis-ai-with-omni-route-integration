"""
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
    try:
        lv = getattr(s.player, "live_vision", None)
        if callable(lv):
            lv(False)
    except Exception:
        pass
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
        # Real time: the screen also streams straight into the conversation, so the
        # assistant sees what you are doing as you do it (main._set_live_vision).
        live = False
        try:
            lv = getattr(player, "live_vision", None)
            live = bool(lv(True, monitor)) if callable(lv) else False
        except Exception:
            live = False
        try:
            player.write_log(f"SYS: Screen share on ({mode}, every {int(interval)}s).")
        except Exception:
            pass
        if live:
            return (f"Screen share on, live: I see your screen as you work, in real time ({mode} mode). "
                    "Ask me about anything on it. Say stop watching to end it.")
        return (f"Screen share on, {mode} mode. I'll look every {int(interval)} seconds "
                "and comment when there's something to say. Say stop watching to end it.")
    except Exception as e:
        return f"Sir, screen share failed: {e}"
