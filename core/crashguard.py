"""
core/crashguard.py — one mistake shouldn't close the whole app.

PyQt6 ends the program on any unhandled error in a button, timer or drawing
routine. With these hooks the error is written to memory/crash.log (and told to
Phoenix) and the app carries on. Hard crashes inside C libraries can't be
caught, but faulthandler records where they happened in memory/crash_native.log.
"""
from __future__ import annotations

import faulthandler
import sys
import threading
import time
import traceback
from pathlib import Path

FOLDER = Path(__file__).resolve().parent.parent / "memory"
_seen: dict[str, float] = {}
_native = None
_installed = False


def record(kind, value, tb) -> None:
    try:
        frames = traceback.extract_tb(tb)
        where = f"{Path(frames[-1].filename).name}:{frames[-1].lineno}" if frames else "?"
        key = f"{kind.__name__}@{where}"
        now = time.time()
        if now - _seen.get(key, 0.0) < 60:          # a failing timer must not flood the log
            return
        _seen[key] = now
        text = "".join(traceback.format_exception(kind, value, tb))
        print(f"[Crashguard] survived {key}\n{text}", file=sys.stderr)
        FOLDER.mkdir(parents=True, exist_ok=True)
        log = FOLDER / "crash.log"
        if log.exists() and log.stat().st_size > 500_000:
            log.replace(FOLDER / "crash.old.log")
        with open(log, "a", encoding="utf-8") as f:
            f.write(f"--- {time.strftime('%Y-%m-%d %H:%M:%S')} {key}\n{text}\n")
        from core import phoenix
        phoenix.issue("error", where, f"{kind.__name__}: {value}")
    except Exception:
        pass                                        # the guard itself must never raise


def install() -> None:
    global _native, _installed
    if _installed:
        return
    _installed = True

    def main_hook(kind, value, tb):
        if issubclass(kind, KeyboardInterrupt):
            sys.__excepthook__(kind, value, tb)
        else:
            record(kind, value, tb)

    sys.excepthook = main_hook
    threading.excepthook = lambda a: record(a.exc_type, a.exc_value, a.exc_traceback)
    try:
        FOLDER.mkdir(parents=True, exist_ok=True)
        _native = open(FOLDER / "crash_native.log", "a", encoding="utf-8")
        faulthandler.enable(file=_native, all_threads=True)
    except Exception:
        pass
