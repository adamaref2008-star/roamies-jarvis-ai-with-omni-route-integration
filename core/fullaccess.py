"""core/fullaccess.py — the owner's "full access" switch.

Off unless the owner turns it on at the PC, by typing the words in the warning.
The switch is kept in the system settings store (the registry on Windows), not in
a file the assistant's file tools can write.
"""
from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path

from PyQt6.QtCore import QSettings

PHRASE = "FULL ACCESS"
LOG = Path(__file__).resolve().parent.parent / "memory" / "phoenix" / "full_access.log"
_running: set = set()


def _store() -> QSettings:
    return QSettings("MarkLVIII", "Ultron")


def enabled() -> bool:
    return str(_store().value("full_access", "")) == "on"


def set_enabled(on: bool, typed: str = "") -> bool:
    """Turning it on needs the words; turning it off never does."""
    if on and typed.strip().upper() != PHRASE:
        return False
    s = _store()
    s.setValue("full_access", "on" if on else "off")
    s.sync()
    note("turned ON by the owner" if on else "turned off")
    return True


def note(text: str) -> None:
    try:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {text}\n")
    except Exception:
        pass


def run(command: str, timeout: int = 120, folder: str = "") -> str:
    """One PowerShell (or shell) command, with whatever rights the app itself has."""
    if not enabled():
        return "Full access is off, so nothing was run."
    note(f"run: {command}")
    if os.name == "nt":
        args = ["powershell", "-NoProfile", "-NonInteractive", "-Command",
                "[Console]::OutputEncoding=[Text.Encoding]::UTF8; " + command]
        extra = {"creationflags": subprocess.CREATE_NO_WINDOW}
    else:
        args, extra = ["/bin/sh", "-c", command], {"start_new_session": True}
    cwd = Path(folder).expanduser() if folder else Path.home()
    proc = subprocess.Popen(args, cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", **extra)
    _running.add(proc)
    try:
        out, _ = proc.communicate(timeout=max(5, min(int(timeout), 1800)))
    except subprocess.TimeoutExpired:
        _kill(proc)
        out, _ = proc.communicate()
        out = (out or "") + "\n[stopped: it ran out of time]"
    finally:
        _running.discard(proc)
    note(f"exit {proc.returncode}")
    return f"exit {proc.returncode}\n{(out or '').strip()[-6000:]}".strip()


def _kill(proc) -> None:
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
        else:
            import signal
            os.killpg(proc.pid, signal.SIGKILL)
    except Exception:
        proc.kill()


def stop_all() -> int:
    n = 0
    for proc in list(_running):
        _kill(proc)
        n += 1
    return n
