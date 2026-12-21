"""core/winstart.py — start Ultron when Windows starts (through the launcher,
so updates and crash recovery apply). A small .bat in the user's Startup folder;
removing it turns it off. Nothing system-wide, no admin rights."""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NAME = "Mark LVIII Ultron.bat"


def folder() -> Path | None:
    appdata = os.environ.get("APPDATA")
    if not appdata:
        return None
    return Path(appdata) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"


def enabled() -> bool:
    f = folder()
    return bool(f and (f / NAME).exists())


def enable() -> str:
    f = folder()
    if f is None:
        return "Starting with Windows only works on Windows."
    f.mkdir(parents=True, exist_ok=True)
    pyw = Path(sys.executable).with_name("pythonw.exe")
    exe = pyw if pyw.exists() else Path(sys.executable)
    (f / NAME).write_text(f'@echo off\r\ncd /d "{ROOT}"\r\nstart "" "{exe}" launcher.py\r\n', encoding="utf-8")
    return "I'll start with Windows from now on (through the launcher, so updates and recovery apply)."


def disable() -> str:
    f = folder()
    if f and (f / NAME).exists():
        (f / NAME).unlink()
        return "I won't start with Windows any more."
    return "I wasn't set to start with Windows."
