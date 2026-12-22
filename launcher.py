"""
launcher.py — start Mark LVIII through this:   python launcher.py

It is a small, separate process that keeps the assistant healthy:

  * before starting: repairs a damaged settings file from its last good copy,
    and installs an official update if one is ready (core/evolution/updater)
  * starts the app (main.py) and watches it
  * if the app crashes within 90 seconds of an update or of an approved
    self-improvement, that change is rolled back and the app starts again
  * any other crash: the app is restarted, at most 3 times in 10 minutes —
    never in an endless loop — then it stops and says why
  * exit code 75 from the app means "restart me" (after an update or an
    approved change); 0 means you closed it

Standard library only, so it still runs when the app's own packages are broken.
Running main.py directly still works; you just don't get these protections.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
LOGDIR = ROOT / "memory" / "phoenix"
RESTART = 75
HEALTHY_AFTER = 90           # seconds a fresh install must survive
MAX_CRASHES, CRASH_WINDOW = 3, 600
BACKOFF_MAX = 30


def echo(text: str) -> None:
    """Show text if there is anywhere to show it. Never raises: the installed app has no
    console, and a Windows code page cannot encode the emoji the app prints."""
    out = sys.stdout
    if out is None:
        return
    try:
        out.write(text)
        out.flush()
    except UnicodeError:
        enc = getattr(out, "encoding", None) or "ascii"
        try:
            out.write(text.encode(enc, "replace").decode(enc))
        except Exception:
            pass
    except Exception:
        pass


def app_log():
    """A fresh memory/phoenix/app.log for this run, so a problem can be looked up."""
    try:
        LOGDIR.mkdir(parents=True, exist_ok=True)
        path = LOGDIR / "app.log"
        if path.exists():
            os.replace(path, LOGDIR / "app.previous.log")
        return open(path, "w", encoding="utf-8", errors="replace", buffering=1)
    except Exception:
        return None


def log(msg: str) -> None:
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}"
    echo(line + "\n")
    try:
        LOGDIR.mkdir(parents=True, exist_ok=True)
        with open(LOGDIR / "launcher.log", "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def repair_config() -> None:
    """A settings file that no longer parses is put back from its last good copy."""
    cfg = ROOT / "config" / "api_keys.json"
    good = ROOT / "config" / "api_keys.last-good.json"
    if not cfg.exists():
        return
    try:
        json.loads(cfg.read_text(encoding="utf-8"))
        shutil.copy2(cfg, good)                         # remember this one as good
    except Exception as e:
        if good.exists():
            shutil.copy2(cfg, cfg.with_suffix(".broken.json"))
            shutil.copy2(good, cfg)
            log(f"[Phoenix] settings file was damaged ({e}); restored the last good copy")
            _notice("Your settings file was damaged, so I restored the last good copy.")
        else:
            log(f"[Phoenix] settings file is damaged and there is no good copy: {e}")


def _notice(text: str) -> None:
    try:
        from core.evolution import updater
        st = updater.state()
        st["notice"] = (st.get("notice", "") + " " + text).strip()
        updater._write_state(st)
    except Exception:
        pass


def _record_crash(code: int, ran: float, tail: str) -> None:
    try:
        LOGDIR.mkdir(parents=True, exist_ok=True)
        with open(LOGDIR / "crashes.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps({"t": time.time(), "code": code, "ran_s": round(ran, 1),
                                "tail": tail[-3000:]}) + "\n")
    except Exception:
        pass


def _message_box(text: str) -> None:
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(0, text, "Mark LVIII", 0x30)
        except Exception:
            pass


def sync_packages() -> None:
    """Installed app only: after an update changes requirements.txt, install what it needs.

    The installer leaves env/.uv beside the code; a checkout run by hand has none."""
    env = ROOT.parent / "env"
    try:
        uv = (env / ".uv").read_text(encoding="utf-8").strip()
        from core import envsync
        if envsync.needed(ROOT, env):
            log("[Evolution] the update needs new packages; installing them")
            failed = envsync.sync(ROOT, env, uv, log)
            if failed:
                log("[Evolution] could not install: " + ", ".join(failed))
    except FileNotFoundError:
        pass
    except Exception as e:
        log(f"[Evolution] package check failed: {e}")


def run_once() -> tuple[int, float, str]:
    env = dict(os.environ, ULTRON_LAUNCHER="1", PYTHONUNBUFFERED="1", PYTHONUTF8="1")
    t0 = time.monotonic()
    proc = subprocess.Popen([sys.executable, str(ROOT / "main.py")], cwd=str(ROOT), env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                            encoding="utf-8", errors="replace")
    tail: list[str] = []
    marked = {"done": False}

    def healthy_timer():
        # measured, not assumed: the app must still be running once the
        # window has truly elapsed
        while proc.poll() is None and time.monotonic() - t0 < HEALTHY_AFTER:
            time.sleep(1.0)
        if proc.poll() is None and time.monotonic() - t0 >= HEALTHY_AFTER and not marked["done"]:
            marked["done"] = True
            try:
                from core.evolution import updater
                if updater.state().get("pending"):
                    updater.verified()
                    log("[Evolution] the new version is running healthily; keeping it")
            except Exception:
                pass
    threading.Thread(target=healthy_timer, daemon=True).start()
    record, written = app_log(), 0
    for line in proc.stdout:                     # pass the app's output through
        echo(line)
        if record and written < 5_000_000:       # a chatty run can't fill the disk
            try:
                written += record.write(line)
            except Exception:
                pass
        tail.append(line)
        del tail[:-80]
    code = proc.wait()
    if record:
        record.close()
    return code, time.monotonic() - t0, "".join(tail)


def main() -> int:
    crashes: list[float] = []
    while True:
        repair_config()
        try:
            from core.evolution import updater
            note = updater.auto_update(log=log)
            if note:
                log(note)
        except Exception as e:
            log(f"[Updater] unavailable: {e}")
        sync_packages()
        code, ran, tail = run_once()
        if code == 0:
            log("closed")
            return 0
        if code == RESTART:
            log("restart requested")
            continue
        log(f"[Phoenix] the app stopped unexpectedly (exit {code}) after {int(ran)} s")
        _record_crash(code, ran, tail)
        try:
            from core.evolution import updater
            pending = updater.state().get("pending")
        except Exception:
            pending = None
        if pending and ran < HEALTHY_AFTER:
            res = updater.rollback(f"it crashed on start (exit {code})")
            log(f"[Phoenix] rolled back the last {pending.get('kind')}: {res}")
            continue                                  # a rollback earns a fresh start
        now = time.time()
        crashes = [t for t in crashes if now - t < CRASH_WINDOW] + [now]
        if len(crashes) > MAX_CRASHES:
            msg = (f"Mark LVIII crashed {len(crashes)} times in {CRASH_WINDOW // 60} minutes, so I've "
                   f"stopped restarting it. The details are in {LOGDIR / 'crashes.jsonl'}.")
            log("[Phoenix] " + msg)
            _message_box(msg)
            return 1
        _notice(f"I recovered from a crash (exit {code}).")
        time.sleep(min(BACKOFF_MAX, 2 ** len(crashes)))   # back off a little more each time


if __name__ == "__main__":
    sys.exit(main())
