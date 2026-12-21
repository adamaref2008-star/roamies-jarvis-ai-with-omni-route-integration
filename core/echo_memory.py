"""
core/echo_memory.py — ECHO: Ultron remembers HOW he did things, so "like last time" works.

When Navigator finishes a goal, the goal, the plan that worked and the key
actions are kept (memory/echo/procedures.json, the last 60). When a new goal
looks like an old one — or says "like last time" / "same as before" — the old
procedure is handed to the planner to reuse and adapt.

Matching is by shared words, so it is instant and offline. Everything stays on
this PC; "forget how you did X" removes it.
"""
from __future__ import annotations

import json
import re
import threading
import time
from pathlib import Path

FILE = Path(__file__).resolve().parent.parent / "memory" / "echo" / "procedures.json"
KEEP = 60
_lock = threading.Lock()
_STOP = set("the a an and or to of for in on my me with please can you it this that like last time same as before "
            "again do make get set up ultron jarvis".split())


def _load() -> list[dict]:
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except Exception:
        return []


def _save(rows: list[dict]) -> None:
    FILE.parent.mkdir(parents=True, exist_ok=True)
    FILE.write_text(json.dumps(rows[-KEEP:], ensure_ascii=False, indent=1), encoding="utf-8")


def _words(s: str) -> set[str]:
    words = {w for w in re.findall(r"[a-z0-9]{3,}", (s or "").lower()) if w not in _STOP}
    return {w.replace("ise", "ize") for w in words}          # organise == organize


def remember(goal: str, steps: list[str], actions: list[str], kind: str = "navigator") -> None:
    with _lock:
        rows = [r for r in _load() if r.get("goal", "").strip().lower() != goal.strip().lower()]
        rows.append({"goal": goal[:400], "kind": kind, "steps": steps[:15], "actions": actions[-20:],
                     "when": time.time(), "uses": 0})
        _save(rows)


def recall(goal: str, kind: str = "navigator") -> dict | None:
    """The past procedure most like this goal, or None."""
    want = _words(goal)
    again = bool(re.search(r"like last time|same as (before|last time)|as usual|again", goal, re.I))
    best, score = None, 0.0
    rows = [r for r in _load() if r.get("kind") == kind]
    if again and not want and rows:                 # "do it like last time": the most recent
        return max(rows, key=lambda r: r.get("when", 0))
    for r in rows:
        w = _words(r["goal"])
        s = len(want & w) / max(1, len(want | w))
        if s > score:
            best, score = r, s
    if best is None:
        return None
    if score >= 0.25 or (again and score >= 0.12):
        return best
    return None


def note_used(goal: str) -> None:
    with _lock:
        rows = _load()
        for r in rows:
            if r["goal"] == goal:
                r["uses"] = r.get("uses", 0) + 1
                r["last_used"] = time.time()
        _save(rows)


def forget(text: str) -> int:
    with _lock:
        rows = _load()
        keep = [r for r in rows if not (_words(text) & _words(r["goal"]))] if text else []
        _save(keep)
        return len(rows) - len(keep)


def all_procedures() -> list[dict]:
    return sorted(_load(), key=lambda r: -r.get("when", 0))
