"""
core/phoenix.py — PHOENIX: keeps the assistant alive while it runs.

Two halves:
  * launcher.py (a separate process) restarts the whole app after a crash, rolls
    back a change that crashed it on start, and repairs a damaged settings file.
  * this module, inside the app, watches the parts that run in the background.

INSIDE THE APP, every 15 seconds
    components   each registered part says whether it is alive; a dead one is
                 restarted — at most 3 times in 10 minutes, with a growing
                 pause, then it is left off and reported. Never an endless loop.
    resources    the app's own memory and CPU. Steady memory growth over an
                 hour (a leak) or sustained high CPU is reported once.
    issues       everything above goes to memory/phoenix/issues.json, which
                 "what's wrong with you?" and The Engineer both read.
"""
from __future__ import annotations

import json
import threading
import time
from pathlib import Path

DIR = Path(__file__).resolve().parent.parent / "memory" / "phoenix"
ISSUES = DIR / "issues.json"
TICK = 15.0
MAX_RESTARTS, WINDOW = 3, 600
RSS_WARN_MB = 2500

_lock = threading.RLock()
_comps: dict[str, dict] = {}
_issues: list[dict] = []
_player = None
_thread = None
_rss: list[tuple[float, float]] = []
_cpu_high_since = 0.0
_warned: set[str] = set()


def _log(text: str) -> None:
    fn = getattr(_player, "write_log", None)
    if callable(fn):
        try:
            fn(text)
        except Exception:
            pass


def issue(kind: str, component: str, detail: str) -> None:
    with _lock:
        _issues.append({"t": time.time(), "kind": kind, "component": component, "detail": detail[:400]})
        del _issues[:-100]
        try:
            DIR.mkdir(parents=True, exist_ok=True)
            ISSUES.write_text(json.dumps(_issues, indent=1), encoding="utf-8")
        except Exception:
            pass


def register(name: str, alive, restart) -> None:
    """alive() -> bool; restart() brings it back (may raise)."""
    with _lock:
        _comps[name] = {"alive": alive, "restart": restart, "restarts": [], "gave_up": False,
                        "next_try": 0.0, "status": "ok"}


def _check_components(now: float) -> None:
    for name, c in list(_comps.items()):
        if c["gave_up"] or now < c["next_try"]:
            continue
        try:
            ok = bool(c["alive"]())
        except Exception:
            ok = False
        if ok:
            c["status"] = "ok"
            continue
        c["restarts"] = [t for t in c["restarts"] if now - t < WINDOW]
        if len(c["restarts"]) >= MAX_RESTARTS:
            c["gave_up"] = True
            c["status"] = "stopped"
            issue("gave_up", name, f"failed {MAX_RESTARTS} times in {WINDOW // 60} minutes; left off")
            _maybe_engineer(name)
            _log(f"ERR: Phoenix — {name} keeps failing, so I've left it off. Say 'what's wrong with you?' for details.")
            continue
        c["restarts"].append(now)
        c["next_try"] = now + 5 * 2 ** len(c["restarts"])
        try:
            c["restart"]()
            c["status"] = "restarted"
            issue("restarted", name, "it had stopped; restarted it")
            _log(f"SYS: Phoenix — {name} had stopped; restarted it.")
        except Exception as e:
            c["status"] = "failing"
            issue("restart_failed", name, str(e))


_engineer_asked: dict[str, float] = {}


def _maybe_engineer(component: str) -> None:
    """Evolution on 'full': ask The Engineer to fix a component that keeps failing —
    at most once a day per component. Its fix still has to pass every check."""
    try:
        from core.evolution import engineer
        if engineer.mode() != "full" or time.time() - _engineer_asked.get(component, 0) < 86400:
            return
        _engineer_asked[component] = time.time()
        engineer.start(f"{component} keeps crashing and Phoenix had to leave it off. Find out why from the "
                       f"recorded issues and the code, and fix it safely, with a test.", _player)
    except Exception:
        pass


def _check_resources(now: float) -> None:
    global _cpu_high_since
    try:
        import psutil
        p = psutil.Process()
        rss = p.memory_info().rss / 1e6
        cpu = p.cpu_percent(interval=None) / max(1, psutil.cpu_count() or 1)
    except Exception:
        return
    _rss.append((now, rss))
    del _rss[:-300]
    if rss > RSS_WARN_MB and "rss" not in _warned:
        _warned.add("rss")
        issue("memory", "app", f"using {int(rss)} MB")
    hour = [r for t, r in _rss if now - t < 3600]
    if len(hour) > 200 and hour[-1] - hour[0] > 600 and all(b >= a - 5 for a, b in zip(hour, hour[1:])):
        if "leak" not in _warned:
            _warned.add("leak")
            issue("leak", "app", f"memory grew steadily by {int(hour[-1] - hour[0])} MB in an hour")
    if cpu > 85:
        _cpu_high_since = _cpu_high_since or now
        if now - _cpu_high_since > 180 and "cpu" not in _warned:
            _warned.add("cpu")
            issue("cpu", "app", f"high CPU ({int(cpu)}%) for 3+ minutes")
    else:
        _cpu_high_since = 0.0


def _loop() -> None:
    while True:
        time.sleep(TICK)
        now = time.time()
        with _lock:
            try:
                _check_components(now)
            except Exception as e:
                print(f"[Phoenix] {e}")
        _check_resources(now)


def attach(player) -> None:
    global _player, _thread
    _player = player
    try:
        _issues.extend(json.loads(ISSUES.read_text(encoding="utf-8"))[-100:])
    except Exception:
        pass
    # what we know how to bring back
    try:
        from core import sentinel
        register("Sentinel", lambda: sentinel._thread is None or sentinel._thread.is_alive(),
                 lambda: (setattr(sentinel, "_thread", None), sentinel.attach(player)))
    except Exception:
        pass
    if _thread is None:
        _thread = threading.Thread(target=_loop, daemon=True, name="phoenix")
        _thread.start()


def status() -> str:
    comps = ", ".join(f"{n}: {c['status']}" for n, c in _comps.items()) or "none registered"
    recent = [i for i in _issues if time.time() - i["t"] < 7 * 86400]
    crashes = 0
    try:
        crashes = sum(1 for line in (DIR / "crashes.jsonl").read_text(encoding="utf-8").splitlines()
                      if line.strip() and time.time() - json.loads(line)["t"] < 7 * 86400)
    except Exception:
        pass
    out = f"Components: {comps}. App crashes this week: {crashes}."
    if recent:
        out += " Recent issues: " + "; ".join(f"{i['component']} — {i['detail']}" for i in recent[-6:])
    return out


def recent_issues(days: float = 7) -> list[dict]:
    return [i for i in _issues if time.time() - i["t"] < days * 86400]
