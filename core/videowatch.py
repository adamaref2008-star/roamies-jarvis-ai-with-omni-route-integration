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
_unavailable = False                # Windows can't tell us what is playing on this PC

# where films are watched: only used when Windows can't say whether something is playing
PLAYERS = ("chrome.exe", "msedge.exe", "firefox.exe", "brave.exe", "opera.exe", "vivaldi.exe", "vlc.exe",
           "mpc-hc64.exe", "mpv.exe", "potplayermini64.exe", "wmplayer.exe", "video.ui.exe",
           "microsoft.media.player.exe", "netflix.exe")


def status(fullscreen: bool | None = False) -> str | None:
    """The latest answer. The first call starts a small background check."""
    global _started
    if not _started and sys.platform == "win32":
        _started = True
        threading.Thread(target=_poll, daemon=True, name="videowatch").start()
    if _unavailable:                     # go by the program: a full screen browser or player
        return "playing" if fullscreen and foreground_program() in PLAYERS else None
    return _status


def foreground_program() -> str:
    """The file name of the program in front, in lower case ("" if it can't be told)."""
    try:
        import ctypes
        import os
        from ctypes import wintypes

        import psutil
        u = ctypes.windll.user32
        u.GetForegroundWindow.restype = wintypes.HWND
        pid = wintypes.DWORD()
        u.GetWindowThreadProcessId(u.GetForegroundWindow(), ctypes.byref(pid))
        return os.path.basename(psutil.Process(pid.value).name()).lower()
    except Exception:
        return ""


def _poll() -> None:
    global _status, _unavailable
    try:
        import asyncio

        from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager as Manager
    except Exception as e:
        print(f"[Video] pause detection unavailable: {e}")
        _unavailable = True
        return

    async def run():
        global _status
        manager = await Manager.request_async()
        while True:
            try:
                session = manager.get_current_session()
                code = int(session.get_playback_info().playback_status) if session else -1
                _status = "playing" if code == 4 else "paused" if code == 5 else None
            except Exception:
                _status = None
            await asyncio.sleep(0.7)
    while True:
        try:
            asyncio.run(run())
        except Exception as e:
            print(f"[Video] {e}")
            _status = None
            time.sleep(10)


class Manners:
    """What to do as a fullscreen video starts, pauses, resumes and ends."""

    def __init__(self):
        self.state = "idle"                     # idle | watching | paused | held

    def hold(self) -> None:
        """The user brought the window back during a video: don't take it away again."""
        if self.state != "idle":
            self.state = "held"

    def update(self, fullscreen: bool, playback: str | None) -> str | None:
        """Returns "start", "pause", "resume", "end" or None."""
        if self.state == "idle":
            if fullscreen and playback == "playing":
                self.state = "watching"
                return "start"
        elif not fullscreen:
            held, self.state = self.state == "held", "idle"
            if held:
                return None
            return "end"
        elif self.state == "watching" and playback == "paused":
            self.state = "paused"
            return "pause"
        elif self.state == "paused" and playback == "playing":
            self.state = "watching"
            return "resume"
        return None
