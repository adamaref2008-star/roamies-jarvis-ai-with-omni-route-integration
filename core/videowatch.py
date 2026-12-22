"""core/videowatch.py — know when a fullscreen video plays and when it is paused (Windows).

Windows itself reports what the browser or player is doing (the same source as the keyboard's
play/pause keys). Nothing on screen is looked at for this.
"""
from __future__ import annotations

import sys
import threading
import time

_status: str | None = None          # "playing" | "paused" | None (nothing, or unknown)
_started = False
_info: dict = {}                    # app, title, artist, album of what's playing


def status() -> str | None:
    """The latest answer. The first call starts a small background check."""
    global _started
    if not _started and sys.platform == "win32":
        _started = True
        threading.Thread(target=_poll, daemon=True, name="videowatch").start()
    return _status


def playing_info() -> dict:
    """What the player says it is playing; empty when nothing or unknown."""
    status()
    return dict(_info)


def _poll() -> None:
    global _status
    try:
        import asyncio

        from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager as Manager
    except Exception as e:
        print(f"[Video] pause detection unavailable: {e}")
        return

    async def run():
        global _status, _info
        manager = await Manager.request_async()
        while True:
            try:
                session = manager.get_current_session()
                code = int(session.get_playback_info().playback_status) if session else -1
                _status = "playing" if code == 4 else "paused" if code == 5 else None
                info = {}
                if session:
                    info["app"] = session.source_app_user_model_id or ""
                    try:
                        track = await session.try_get_media_properties_async()
                        info.update(title=track.title or "", artist=track.artist or "",
                                    album=track.album_title or "")
                    except Exception:
                        pass                        # some players give no details
                _info = info
            except Exception:
                _status, _info = None, {}
            await asyncio.sleep(0.7)
    while True:
        try:
            asyncio.run(run())
        except Exception as e:
            print(f"[Video] {e}")
            _status = None
            _info.clear()
            time.sleep(10)


class Manners:
    """What to do as a fullscreen video starts, pauses, resumes and ends."""

    def __init__(self):
        self.state = "idle"                     # idle | watching | paused

    def update(self, fullscreen: bool, playback: str | None) -> str | None:
        """Returns "start", "pause", "resume", "end" or None."""
        if self.state == "idle":
            if fullscreen and playback == "playing":
                self.state = "watching"
                return "start"
        elif not fullscreen:
            self.state = "idle"
            return "end"
        elif self.state == "watching" and playback == "paused":
            self.state = "paused"
            return "pause"
        elif self.state == "paused" and playback == "playing":
            self.state = "watching"
            return "resume"
        return None
