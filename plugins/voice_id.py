"""
voice_id — teach the assistant your voice, so it answers you and nobody else.

    "Learn my voice" / "set up voice ID"         -> action=enrol (read aloud for ~15 s)
    "Only answer me" / "voice ID on"             -> action=on
    "Answer anyone" / "voice ID off"             -> action=off
    "Voice ID stricter / looser"                 -> action=stricter | looser
    "Is voice ID on?"                            -> action=status

Everything runs on this computer (core/voiceid.py): the 26 MB speaker model is
downloaded once, the recording is turned into a voiceprint and thrown away.
"""
from __future__ import annotations

import threading
import time

PLUGIN = {
    "name": "voice_id",
    "description": (
        "Voice ID: makes the assistant respond ONLY to the user's own voice (its creator) and "
        "ignore other people, the TV or videos — strangers are told 'you are not my creator'. "
        "It learns the voice by itself from the first seconds of normal speech. action='enrol' "
        "for 'learn my voice (again)', 'only listen to me'; 'read' only if they ask to read lines; "
        "'on' / 'off' to switch it; 'stricter' / 'looser' if it ignores the user "
        "or lets others through; 'status'."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {"action": {"type": "STRING",
                                  "description": "enrol (listen once) | read | on | off | stricter | looser | status"}},
        "required": [],
    },
    "behavior": "NON_BLOCKING",
    "tier": "core",
    "brief": "Voice ID: learn the user's voice and ignore other voices."
}

NS = "voice_id"
SECONDS = 15.0
_busy = threading.Lock()


def _say(player, text):
    try:
        if player is not None and callable(getattr(player, "request_say", None)):
            player.request_say(text)
    except Exception:
        pass


def _log(player, msg):
    try:
        if player is not None:
            player.write_log(msg)
    except Exception:
        pass


def _content(player, title, text):
    try:
        player.show_content(title, text)
    except Exception:
        pass


def _enrol(player):
    import numpy as np
    from core import voiceid
    from memory.config_manager import save_plugin_config
    chunks: list[bytes] = []
    voiceid.ensure_model(lambda m: _log(player, m))
    voiceid._extractor()

    if callable(getattr(player, "karaoke_open", None)):
        # Karaoke: the lines are picked here, the words light up as they are read.
        from gui.karaoke import pick_lines
        finished = threading.Event()
        result = {"ok": False}

        def on_done(ok):
            result["ok"] = bool(ok)
            finished.set()

        def tap(b):
            chunks.append(b)
            x = np.frombuffer(b, dtype=np.int16).astype(np.float32) / 32768.0
            try:
                player.karaoke_level(float(np.sqrt(np.mean(x * x))) if x.size else 0.0)
            except Exception:
                pass

        player.set_mic_tap(tap)
        try:
            player.karaoke_open(pick_lines(4), on_done)
            finished.wait(120)
        finally:
            try:
                player.set_mic_tap(None)
            except Exception:
                pass
        if not result["ok"]:
            _log(player, "SYS: Voice ID — read-along cancelled; nothing was saved.")
            return
    else:
        _content(player, "VOICE ID", "Read anything aloud in your normal voice until the timer ends.")
        time.sleep(1.5)
        player.set_mic_tap(chunks.append)
        try:
            start = time.time()
            while time.time() - start < SECONDS:
                _log(player, f"SYS: Voice ID — listening… {int(SECONDS - (time.time() - start)) + 1}s")
                time.sleep(1.0)
        finally:
            try:
                player.set_mic_tap(None)
            except Exception:
                pass
    try:
        raw = b"".join(chunks)
        x = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
        vp, consistency = voiceid.enrol_from(x)
        thr = voiceid.calibrate(x, vp)
        voiceid.save_print(vp)
        save_plugin_config(NS, {"enrolled": True, "on": True, "threshold": round(thr, 3),
                                "quality": round(consistency, 3), "when": time.strftime("%Y-%m-%d")})
        try:
            player.reload_voice_gate()
        except Exception:
            pass
        try:
            player.sync_dock()
        except Exception:
            pass
        q = "good" if consistency > 0.8 else "usable, but a quieter room would help"
        _log(player, f"SYS: Voice ID enrolled — quality {consistency:.2f} ({q}), threshold {thr:.2f}.")
        _content(player, "VOICE ID", f"Learned your voice ({q}).\n\nFrom now on only you are answered. "
                                     "Say “voice ID off” to let anyone talk to it again.")
        _say(player, "In one short sentence, in character, tell the user you now know their voice and "
                     "will answer only them.")
    except Exception as e:
        _log(player, f"ERR: Voice ID — {e}")
        _say(player, f"Tell the user in one sentence that learning their voice failed: {str(e)[:120]}.")


def run(parameters: dict, player=None, session_memory=None) -> str:
    try:
        from core import voiceid
        from memory.config_manager import get_plugin_config, save_plugin_config
        action = str((parameters or {}).get("action") or "status").strip().lower()
        cfg = get_plugin_config(NS)
        ok, why = voiceid.available()

        if action in ("enrol", "enroll", "learn", "setup", "set_up", "relearn", "listen"):
            # Listen once: no reading. The next ~10 s of the owner's ordinary speech
            # becomes the voiceprint (core/voiceid.MicGate._listen_once).
            if not ok:
                return f"Voice ID can't run here: {why}."
            save_plugin_config(NS, {"enrolled": False, "on": True, "auto_learn": True})
            try:
                voiceid.print_path().unlink()
            except Exception:
                pass
            if player is not None and callable(getattr(player, "voice_relearn", None)):
                player.voice_relearn()
            return ("Just keep talking to me normally for a few seconds — I'm learning your voice "
                    "as you speak. No reading needed.")

        if action in ("read", "read_along", "karaoke"):
            if not ok:
                return f"Voice ID can't run here: {why}."
            if player is None or not callable(getattr(player, "set_mic_tap", None)):
                return "Voice ID needs the running assistant (the microphone)."
            if not _busy.acquire(blocking=False):
                return "I'm already learning your voice."

            def work():
                try:
                    _enrol(player)
                finally:
                    _busy.release()
            threading.Thread(target=work, daemon=True, name="voice-id-enrol").start()
            return ("Read the highlighted lines on screen aloud, karaoke style. I am listening only "
                    "to learn your voice — I won't answer until it's done.")

        if action in ("on", "enable"):
            if not cfg.get("enrolled"):
                return "I don't know your voice yet. Say 'learn my voice' first."
            save_plugin_config(NS, {"on": True})
            return "Voice ID on. I answer only you now."
        if action in ("off", "disable"):
            save_plugin_config(NS, {"on": False})
            return "Voice ID off. Anyone can talk to me."
        if action in ("stricter", "looser"):
            thr = float(cfg.get("threshold") or voiceid.DEFAULT_THRESHOLD)
            thr = min(0.75, thr + 0.05) if action == "stricter" else max(0.2, thr - 0.05)
            save_plugin_config(NS, {"threshold": round(thr, 3)})
            return f"Voice ID is {'stricter' if action == 'stricter' else 'looser'} now ({thr:.2f})."
        if not cfg.get("enrolled"):
            return "Voice ID isn't set up. Say 'learn my voice' to set it up." + ("" if ok else f" ({why})")
        return (f"Voice ID is {'on' if cfg.get('on') else 'off'}; learned on {cfg.get('when', '?')}, "
                f"threshold {float(cfg.get('threshold') or 0):.2f}.")
    except Exception as e:
        return f"Voice ID failed: {e}"
