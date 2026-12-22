"""core/insights.py — where the day went, kept on this PC.

Every few seconds: which program is in front, and whether anyone is at the keyboard. Only
program names and totals are saved; window titles are looked at to spot video and social
sites and then thrown away. Nothing is sent anywhere.
"""
from __future__ import annotations

import datetime as _dt
import json
import sys
import threading
import time
from pathlib import Path

FOLDER = Path(__file__).resolve().parent.parent / "memory" / "insights"
STEP = 5.0
AWAY_AFTER = 120.0
DISTRACTIONS = ("youtube", "netflix", "tiktok", "instagram", "reddit", "twitch", "facebook", "shahid",
                "disney+", "prime video", "snapchat", "steam", "roblox", "minecraft", "fortnite", "discord")
_started = False
_lock = threading.Lock()


def _blank() -> dict:
    return {"apps": {}, "distracted": 0.0, "active": 0.0, "best": 0.0, "run": 0.0, "switches": 0,
            "hours": {}, "last": ""}


def _file(day: _dt.date) -> Path:
    return FOLDER / f"{day.isoformat()}.json"


def load(day: _dt.date | None = None) -> dict:
    try:
        return {**_blank(), **json.loads(_file(day or _dt.date.today()).read_text(encoding="utf-8"))}
    except Exception:
        return _blank()


def save(data: dict, day: _dt.date | None = None) -> None:
    FOLDER.mkdir(parents=True, exist_ok=True)
    _file(day or _dt.date.today()).write_text(json.dumps(data), encoding="utf-8")


def add(data: dict, app: str, title: str, seconds: float, hour: int) -> dict:
    """Count one stretch of time in front of one program."""
    app = (app or "").replace(".exe", "").strip() or "desktop"
    distracted = any(word in f"{app} {title}".lower() for word in DISTRACTIONS)
    data["apps"][app] = data["apps"].get(app, 0.0) + seconds
    data["active"] += seconds
    data["hours"][str(hour)] = data["hours"].get(str(hour), 0.0) + seconds
    if distracted:
        data["distracted"] += seconds
        data["run"] = 0.0
    else:
        data["run"] += seconds
        data["best"] = max(data["best"], data["run"])
    if data["last"] and data["last"] != app:
        data["switches"] += 1
    data["last"] = app
    return data


def _idle_seconds() -> float:
    if sys.platform != "win32":
        return 0.0
    try:
        import ctypes

        class Info(ctypes.Structure):
            _fields_ = [("size", ctypes.c_uint), ("time", ctypes.c_uint)]
        info = Info()
        info.size = ctypes.sizeof(Info)
        ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info))
        return ((ctypes.windll.kernel32.GetTickCount() - info.time) & 0xFFFFFFFF) / 1000.0
    except Exception:
        return 0.0


def enabled() -> bool:
    from memory.config_manager import get_plugin_config
    return bool(get_plugin_config("insights").get("on", True))


def set_enabled(on: bool) -> None:
    from memory.config_manager import save_plugin_config
    save_plugin_config("insights", {"on": bool(on)})


def forget() -> None:
    with _lock:
        for f in FOLDER.glob("*.json"):
            f.unlink(missing_ok=True)


def start() -> None:
    global _started
    if not _started:
        _started = True
        threading.Thread(target=_loop, daemon=True, name="insights").start()


def _loop() -> None:
    while True:
        time.sleep(STEP)
        try:
            if not enabled() or _idle_seconds() > AWAY_AFTER:
                continue
            from core import screenview
            front = screenview.front_windows(1)
            if not front:
                continue
            _pid, app, title = front[0]
            with _lock:
                save(add(load(), app, title, STEP, _dt.datetime.now().hour))
        except Exception as e:
            print(f"[Insights] {e}")
            time.sleep(60)


def _span(seconds: float) -> str:
    minutes = int(seconds // 60)
    return f"{minutes // 60} h {minutes % 60} min" if minutes >= 60 else f"{minutes} min"


def report(days: int = 1) -> str:
    today = _dt.date.today()
    total = _blank()
    for back in range(max(1, days)):
        d = load(today - _dt.timedelta(days=back))
        for key in ("distracted", "active", "switches"):
            total[key] += d[key]
        total["best"] = max(total["best"], d["best"])
        for group in ("apps", "hours"):
            for name, sec in d[group].items():
                total[group][name] = total[group].get(name, 0.0) + sec
    if total["active"] < 60:
        return ("Nothing to report yet: tracking has only just started."
                if enabled() else "Activity tracking is off.")
    top = sorted(total["apps"].items(), key=lambda kv: -kv[1])[:5]
    share = total["distracted"] / total["active"]
    lines = ["Today" if days == 1 else f"Last {days} days",
             f"Active time: {_span(total['active'])}",
             f"Longest focus stretch: {_span(total['best'])}",
             f"Video, social and games: {_span(total['distracted'])} ({share:.0%})",
             f"App switches: {total['switches']}", "", "Most used:"]
    lines += [f"  {name}: {_span(sec)}" for name, sec in top]
    hour = max(total["hours"], key=total["hours"].get)
    lines += ["", f"Busiest hour: {int(hour):02d}:00"]
    if share > 0.35:
        lines.append("Tip: a 25 minute focus timer would give you a clean block with no videos.")
    elif total["switches"] > total["active"] / 90:
        lines.append("Tip: you are switching apps a lot. Try one window at a time for your next task.")
    elif total["best"] > 90 * 60:
        lines.append("Tip: great focus. Take a short break before the next long stretch.")
    return "\n".join(lines)
