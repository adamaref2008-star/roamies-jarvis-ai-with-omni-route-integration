"""core/alerts.py — the phone notifications the user sets up.

Kinds: once (HH:MM), daily (HH:MM), every (minutes), battery (below %), app_closed (a program
stops running: a download, a render, a game). Only the user's own wording is sent.
"""
from __future__ import annotations

import datetime as _dt
import json
import re
import secrets
import threading
import time
from pathlib import Path

FILE = Path(__file__).resolve().parent.parent / "memory" / "alerts.json"
KINDS = ("once", "daily", "every", "battery", "app_closed")
_lock = threading.Lock()
_started = False


def everything() -> list[dict]:
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except Exception:
        return []


def _write(rows: list) -> None:
    FILE.parent.mkdir(parents=True, exist_ok=True)
    FILE.write_text(json.dumps(rows, indent=1), encoding="utf-8")


def _clock(value: str) -> tuple[int, int] | None:
    m = re.fullmatch(r"\s*(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\s*", str(value or "").lower())
    if not m:
        return None
    hour, minute = int(m.group(1)), int(m.group(2) or 0)
    if m.group(3):
        if not 1 <= hour <= 12:
            return None
        hour = hour % 12 + (12 if m.group(3) == "pm" else 0)
    return (hour, minute) if hour < 24 and minute < 60 else None


def add(kind: str, value: str, text: str, now: _dt.datetime | None = None) -> dict:
    """Returns the saved alert, or raises ValueError with a sentence for the user."""
    now = now or _dt.datetime.now()
    kind, value, text = str(kind).lower().strip(), str(value or "").strip(), " ".join(str(text or "").split())[:200]
    row = {"id": secrets.token_hex(4), "kind": kind, "value": value, "text": text, "last": "", "seen": False}
    if kind not in KINDS:
        raise ValueError("Choose a time, every day, every few minutes, low battery or a program closing.")
    if kind in ("once", "daily"):
        at = _clock(value)
        if not at:
            raise ValueError("Give a time like 18:30 or 6:30 pm.")
        row["value"] = f"{at[0]:02d}:{at[1]:02d}"
        if kind == "once":
            due = now.replace(hour=at[0], minute=at[1], second=0, microsecond=0)
            row["due"] = (due if due > now else due + _dt.timedelta(days=1)).isoformat()
        elif (now.hour, now.minute) >= at:
            row["last"] = now.date().isoformat()          # today's has passed: start tomorrow
    elif kind in ("every", "battery"):
        try:
            number = int(float(value.rstrip("% ")))
        except ValueError:
            raise ValueError("Give a number.") from None
        row["value"] = str(max(5, min(1440, number)) if kind == "every" else max(5, min(95, number)))
        if kind == "every":
            row["last"] = now.isoformat()
    elif not value:
        raise ValueError("Which program?")
    if not text:
        row["text"] = {"battery": f"Battery is below {row['value']}%. Plug in the PC.",
                       "app_closed": f"{value} has finished or closed."}.get(kind, "Reminder from your PC.")
    with _lock:
        _write(everything()[-49:] + [row])
    return row


def delete(alert_id: str) -> bool:
    with _lock:
        rows = everything()
        keep = [r for r in rows if r["id"] != alert_id and r["text"].lower() != str(alert_id).lower()]
        _write(keep)
        return len(keep) < len(rows)


def describe(r: dict) -> str:
    when = {"once": f"once at {r['value']}", "daily": f"every day at {r['value']}",
            "every": f"every {r['value']} minutes", "battery": f"when battery drops below {r['value']}%",
            "app_closed": f"when {r['value']} closes"}[r["kind"]]
    return f"{when}: {r['text']}"


def due(rows: list, now: _dt.datetime, battery: tuple | None, running: set) -> tuple[list, list]:
    """(texts to send, alerts to keep). Pure, so it can be checked without waiting."""
    send, keep = [], []
    for r in rows:
        r, fire, drop = dict(r), False, False
        kind, value = r["kind"], r["value"]
        if kind == "once":
            fire = drop = now >= _dt.datetime.fromisoformat(r["due"])
        elif kind == "daily":
            hour, minute = _clock(value)
            if (now.hour, now.minute) >= (hour, minute) and r["last"] != now.date().isoformat():
                fire, r["last"] = True, now.date().isoformat()
        elif kind == "every":
            if now - _dt.datetime.fromisoformat(r["last"]) >= _dt.timedelta(minutes=int(value)):
                fire, r["last"] = True, now.isoformat()
        elif kind == "battery" and battery is not None:
            percent, plugged = battery
            low = percent < int(value) and not plugged
            fire = low and not r["seen"]                  # once per discharge
            r["seen"] = low
        elif kind == "app_closed":
            open_now = any(value.lower() in name for name in running)
            fire = r["seen"] and not open_now             # it was running, now it is not
            r["seen"] = open_now
        if fire:
            send.append(r["text"])
        if not drop:
            keep.append(r)
    return send, keep


def tick() -> int:
    from core import hive_notify
    if not hive_notify.enabled() or not everything():
        return 0
    import psutil
    b = psutil.sensors_battery()
    running = {(p.info["name"] or "").lower() for p in psutil.process_iter(["name"])}
    with _lock:
        send, keep = due(everything(), _dt.datetime.now(), (b.percent, b.power_plugged) if b else None, running)
        _write(keep)
    for text in send:
        hive_notify.send("Ultron", text, "high")
    return len(send)


def start() -> None:
    global _started
    if _started:
        return
    _started = True

    def loop():
        while True:
            time.sleep(20)
            try:
                tick()
            except Exception as e:
                print(f"[Alerts] {e}")
    threading.Thread(target=loop, daemon=True, name="alerts").start()
