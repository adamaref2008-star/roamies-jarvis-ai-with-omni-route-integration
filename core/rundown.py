"""core/rundown.py — "give me an update": what is worth telling, beat by beat, from real data.

A beat is one thing said, with the numbers to draw while it is said. No Qt here.
"""
from __future__ import annotations

import datetime as _dt
import shutil
from pathlib import Path

HELLO = {"jarvis": "Good {part}, sir. Here is where things stand.",
         "friday": "Right, {part} rundown. Coming at you.",
         "nova": "Hiii! Happy {part}! Story time, the true kind.",
         "ultron": "You want a report. Very well. Listen this {part}."}
CALM = {"jarvis": "Nothing needs you. All quiet.",
        "friday": "Nothing on fire. You're clear, boss.",
        "nova": "And nothing's broken! Gold star for us.",
        "ultron": "Nothing requires you. For once."}
ASK = {"jarvis": "Shall I deal with it?", "friday": "Want me on it?",
       "nova": "Want me to poke it?", "ultron": "Shall I end it?"}


def _part(now: _dt.datetime) -> str:
    return "morning" if now.hour < 12 else "afternoon" if now.hour < 18 else "evening"


def _many(n: int, word: str) -> str:
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


def pc_numbers() -> dict:
    import psutil
    disk = shutil.disk_usage(str(Path.home()))
    battery = None
    try:
        b = psutil.sensors_battery()
        battery = None if b is None else (round(b.percent), bool(b.power_plugged))
    except Exception:
        pass
    return {"cpu": round(psutil.cpu_percent(interval=0.3)), "ram": round(psutil.virtual_memory().percent),
            "free": round(disk.free / 1e9), "used": round(100 * disk.used / max(1, disk.total)),
            "battery": battery}


def gather(now: _dt.datetime | None = None) -> dict:
    """Everything the update can talk about. A part that fails is simply left out."""
    from core import alerts, command_center as cc
    return {"now": now or _dt.datetime.now(),
            "pc": cc._safe(pc_numbers, {}) or {},
            "study": cc._safe(cc.study, {}) or {},
            "reminders": [alerts.describe(r) for r in (cc._safe(alerts.everything, []) or [])],
            "overview": cc._safe(cc.overview, {}) or {}}


def _beat(kind, title, big, say, **more) -> dict:
    return {"kind": kind, "title": title, "big": big, "say": say, "actions": [], **more}


def beats(who: str, data: dict) -> list[dict]:
    now = data.get("now") or _dt.datetime.now()
    out = [_beat("hello", "Hello", now.strftime("%H:%M"), HELLO.get(who, HELLO["jarvis"]).format(part=_part(now)),
                 sub=now.strftime("%A %d %B"))]

    pc = data.get("pc") or {}
    if pc:
        say = f"Your PC is at {pc['cpu']} percent processor and {pc['ram']} percent memory, with {pc['free']} gigabytes free."
        if pc.get("battery"):
            level, plugged = pc["battery"]
            say += f" Battery {level} percent{', charging' if plugged else ''}."
        gauges = [("CPU", pc["cpu"]), ("Memory", pc["ram"]), ("Disk", pc["used"])]
        if pc.get("battery"):
            gauges.append(("Battery", pc["battery"][0]))
        out.append(_beat("pc", "Your PC", f"{pc['cpu']}%", say, sub="processor in use", gauges=gauges))

    study = data.get("study") or {}
    cards, due, lectures = study.get("cards", 0), study.get("due", 0), len(study.get("lectures") or [])
    if cards or lectures:
        say = (f"{_many(due, 'study card')} to review today, out of {cards}." if due
               else f"No study cards are due. You have {_many(lectures, 'lecture')} saved.")
        out.append(_beat("study", "Study", str(due), say, sub="cards due", stack=min(due, 12)))

    reminders = data.get("reminders") or []
    if reminders:
        first = reminders[0]
        out.append(_beat("reminders", "Reminders", str(len(reminders)),
                         f"You have {_many(len(reminders), 'reminder')} set. First: {first}.",
                         sub="set", rows=reminders[:4]))

    overview = data.get("overview") or {}
    active = overview.get("active") or []
    if active:
        names = [a["name"] for a in active]
        out.append(_beat("work", "Running now", str(len(active)),
                         f"Running right now: {', '.join(names[:3])}.", sub="at work",
                         rows=[f"{a['name']}: {a['state']}" for a in active[:4]]))

    news = data.get("news") or []
    if news:
        out.append(_beat("news", "News", str(len(news)), f"In the news: {news[0].rstrip('.')}.",
                         sub="headlines", rows=news[:4]))

    # the one thing that matters most comes last: it is the one with buttons
    order = {"action": 0, "info": 1, "warn": 2}
    problems = sorted(overview.get("alerts") or [], key=lambda a: order.get(a.get("level"), 3))
    if problems:
        top = str(problems[0].get("text") or "").strip().rstrip(".")
        actions = [("Tell me more", f"Tell me more about this and what to do: {top}"), ("Leave it", "")]
        if top.startswith("Update available"):
            actions.insert(0, ("Install it", "Install the update."))
        out.append(_beat("attention", "Needs you", str(len(problems)),
                         (("One thing needs you. " if len(problems) == 1 else f"{len(problems)} things need you. First: ")
                          + f"{top}. {ASK.get(who, ASK['jarvis'])}"),
                         sub="needs you", rows=[a["text"] for a in problems[:3]], actions=actions))
    else:
        out.append(_beat("calm", "All clear", "✓", CALM.get(who, CALM["jarvis"]), sub="all clear"))
    return out


def headlines(text: str) -> list[str]:
    """The headline lines out of a block of news results, without bullets or links."""
    import re
    if not text or text.startswith(("No news found", "Search failed", "Please provide")):
        return []
    out = []
    for line in str(text).splitlines():
        line = re.sub(r"https?://\S+", "", line)
        line = re.sub(r"^\s*(?:[-•*▸]|\d+[.)])\s*", "", line).replace("**", "").strip(" -—|")
        if 25 <= len(line) and not line.endswith(":") and not line.lower().startswith(("source", "news", "latest")):
            out.append(line[:150])
    return out[:5]


def seconds_for(text: str) -> float:
    """How long a line takes to read when there is no voice for it."""
    return max(2.6, 0.9 + len(text.split()) * 0.34)
