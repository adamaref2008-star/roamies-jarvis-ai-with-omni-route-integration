"""core/shortcuts.py — the user's own voice shortcuts: one phrase, several steps.

Steps are limited to harmless things (open an app or web page, timer, window size, say a
line); a shortcut can never run a command or delete anything.
"""
from __future__ import annotations

import json
import re
import threading
import time
from pathlib import Path

FILE = Path(__file__).resolve().parent.parent / "memory" / "shortcuts.json"
KINDS = ("open", "url", "timer", "mini", "say")
_recent: dict[str, float] = {}


def tidy(phrase: str) -> str:
    text = re.sub(r"[^\w\s]", " ", str(phrase or "").lower())
    text = " ".join(text.split())
    return re.sub(r"^(hey |ok |okay )?(jarvis|ultron|friday|ev) ", "", text)


def everything() -> dict:
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _write(data: dict) -> None:
    FILE.parent.mkdir(parents=True, exist_ok=True)
    FILE.write_text(json.dumps(data, indent=1), encoding="utf-8")


def clean(steps) -> list[dict]:
    out = []
    for s in steps or []:
        if not isinstance(s, dict):
            continue
        do, value = str(s.get("do") or "").lower(), str(s.get("value") or "").strip()
        if do not in KINDS or not value:
            continue
        if do == "url":
            if "://" not in value:
                value = "https://" + value
            if not value.lower().startswith(("http://", "https://")):
                continue
        if do == "timer":
            try:
                value = str(max(1.0, min(240.0, float(value))))
            except ValueError:
                continue
        if do == "mini" and value not in ("small", "bubble", "full"):
            continue
        out.append({"do": do, "value": value})
    return out[:12]


def create(name: str, steps) -> str:
    key, good = tidy(name), clean(steps)
    if len(key) < 4:
        return "Give it a phrase of at least four letters."
    if not good:
        return "It needs at least one step: open an app, a web page, a timer, a window size or a line to say."
    _write({**everything(), key: good})
    return f"Saved. Say '{key}' and I'll do {len(good)} step(s)."


def delete(name: str) -> str:
    data = everything()
    if data.pop(tidy(name), None) is None:
        return "I don't have that shortcut."
    _write(data)
    return "Removed."


def match(said: str) -> str | None:
    """The shortcut whose phrase is exactly what was said, else None."""
    key = tidy(said)
    return key if key in everything() else None


def run(name: str, player) -> str:
    key = tidy(name)
    steps = clean(everything().get(key))
    if not steps:
        return "I don't have that shortcut."
    if time.monotonic() - _recent.get(key, -99) < 8:
        return "Already doing it."                 # heard it and was also told to: once is enough
    _recent[key] = time.monotonic()
    threading.Thread(target=_do, args=(steps, player), daemon=True, name="shortcut").start()
    return f"Running '{key}'."


def _do(steps: list, player) -> None:
    for s in steps:
        try:
            do, value = s["do"], s["value"]
            if do == "open":
                from actions.open_app import open_app
                open_app({"app_name": value}, player=player)
            elif do == "url":
                import webbrowser
                webbrowser.open(value)
            elif do == "timer":
                player.roamies({"timer": float(value)})
            elif do == "mini":
                player.mini(value)
            elif do == "say":
                player.request_say(f"Say this, then stop: {value}")
            time.sleep(0.6)
        except Exception as e:
            player.write_log(f"ERR: shortcut step failed: {e}")
