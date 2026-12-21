"""
core/delegate.py — ULTRON DELEGATE: give him work, go out, come back to it done.

    "When I'm out, organise my lectures, make flashcards from lecture 5,
     and have a report ready by 7 PM."
    "Every Sunday at 6, make me a revision plan for the week."
    "When I get home, open my study setup."

MISSIONS (memory/delegate/missions.json — survives restarts)
    when     now · at <time> · every <weekday> at <time> · by <deadline>
             · when I'm back (the next time you use the PC after being away)
    how      each mission is handed to the Council, whose Commander picks the
             agents it needs (research, Navigator on the PC, the Forge, study
             tools…) — so one sentence can mix kinds of work
    order    one mission at a time, by priority then time; a mission due later
             waits; one that depends on another waits for it

WHILE YOU'RE AWAY
    * the PC is kept awake while missions are queued (Windows' own
      "system required" flag — released as soon as the queue is empty)
    * finished, failed and "needs your approval" are pushed to your phone
      (core/hive_notify) — approvals can be given from the phone
    * anything risky still waits for a CONFIRM, exactly as at the desk
"""
from __future__ import annotations

import json
import threading
import time
import uuid
from datetime import datetime, timedelta
from pathlib import Path

FILE = Path(__file__).resolve().parent.parent / "memory" / "delegate" / "missions.json"
TICK = 20.0
AWAY_AFTER = 20 * 60           # idle this long = "away"
_lock = threading.RLock()
_player = None
_thread: threading.Thread | None = None
_awake = False
_was_away = False
DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


def _load() -> list[dict]:
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except Exception:
        return []


def _save(ms: list[dict]) -> None:
    FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(ms[-200:], ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(FILE)


def _say(text: str) -> None:
    fn = getattr(_player, "request_say", None)
    if callable(fn):
        try:
            fn(text)
        except Exception:
            pass


def _log(text: str) -> None:
    fn = getattr(_player, "write_log", None)
    if callable(fn):
        try:
            fn(text)
        except Exception:
            pass


def _notify(title: str, text: str, priority: str = "default") -> None:
    try:
        from core import hive_notify
        hive_notify.send(title, text, priority)
    except Exception:
        pass


# ── when ────────────────────────────────────────────────────────────────────
def _parse_time(s: str, base: datetime) -> datetime | None:
    """'17:00', '5pm', '5:30 pm', or an ISO date-time."""
    s = (s or "").strip().lower()
    if not s:
        return None
    try:
        return datetime.fromisoformat(s)
    except Exception:
        pass
    import re
    m = re.match(r"^(\d{1,2})(?::(\d{2}))?\s*(am|pm)?$", s)
    if not m:
        return None
    h, mi, ap = int(m.group(1)), int(m.group(2) or 0), m.group(3)
    if ap == "pm" and h < 12:
        h += 12
    if ap == "am" and h == 12:
        h = 0
    if not (0 <= h < 24 and 0 <= mi < 60):
        return None
    t = base.replace(hour=h, minute=mi, second=0, microsecond=0)
    return t if t > base else t + timedelta(days=1)


def next_run(when: dict, now: datetime | None = None) -> float:
    """Epoch seconds the mission becomes due; 0 = as soon as possible;
    -1 = waiting for the owner to come back."""
    now = now or datetime.now()
    kind = when.get("type", "now")
    if kind in ("now", "by"):
        return 0.0
    if kind == "back":
        return -1.0
    if kind == "at":
        t = _parse_time(when.get("time", ""), now)
        return t.timestamp() if t else 0.0
    if kind == "weekly":
        day = DAYS.index(when.get("day", "sunday").lower()) if when.get("day", "").lower() in DAYS else 6
        t = _parse_time(when.get("time", "9:00"), now.replace(hour=0, minute=0)) or now
        t = now.replace(hour=t.hour, minute=t.minute, second=0, microsecond=0)
        ahead = (day - now.weekday()) % 7
        cand = t + timedelta(days=ahead)
        if cand <= now:
            cand += timedelta(days=7)
        return cand.timestamp()
    return 0.0


# ── the queue ───────────────────────────────────────────────────────────────
def _new(text: str, when: dict | None = None, priority: int = 2, after: str = "") -> dict:
    when = when or {"type": "now"}
    m = {"id": uuid.uuid4().hex[:6], "text": text.strip()[:1000], "when": when, "priority": int(priority),
         "after": after, "status": "queued", "created": time.time(), "due": next_run(when),
         "deadline": 0.0, "council": "", "result": "", "runs": 0}
    if when.get("type") == "by":
        t = _parse_time(when.get("time", ""), datetime.now())
        m["deadline"] = t.timestamp() if t else 0.0
    return m


def add(text: str, when: dict | None = None, priority: int = 2, after: str = "") -> dict:
    m = _new(text, when, priority, after)
    with _lock:
        ms = _load()
        ms.append(m)
        _save(ms)
    _keep_awake()
    return m


def missions(active_only: bool = False) -> list[dict]:
    ms = _load()
    if active_only:
        ms = [m for m in ms if m["status"] in ("queued", "running", "waiting")]
    return ms


def cancel(mid: str = "") -> str:
    with _lock:
        ms = _load()
        hit = [m for m in ms if (not mid or m["id"] == mid) and m["status"] in ("queued", "running", "waiting")]
        for m in hit:
            if m["status"] == "running":
                try:
                    from core import council
                    council.cancel()
                except Exception:
                    pass
            m["status"] = "cancelled"
        _save(ms)
    _keep_awake()
    return f"Cancelled {len(hit)} mission(s)." if hit else "No such mission is waiting."


def _ready(m: dict, ms: list[dict], now: float, back: bool) -> bool:
    if m["status"] != "queued":
        return False
    if m.get("after"):
        dep = next((x for x in ms if x["id"] == m["after"]), None)
        if dep and dep["status"] not in ("done", "failed", "cancelled"):
            return False
    if m["due"] == -1.0:
        return back
    return m["due"] <= now


def _idle() -> float:
    try:
        from core import sentinel
        return float(sentinel.state().get("idle", 0.0))
    except Exception:
        return 0.0


def _run(m: dict) -> None:
    from core import council
    out = council.start(m["text"], _player)
    if out != "started":
        m["status"], m["result"] = "waiting", out          # the council is busy: try again shortly
        return
    m["status"], m["started"] = "running", time.time()
    m["council"] = council._M.get("id", "")
    _log(f"SYS: Delegate — started: {m['text'][:90]}")
    _notify("Ultron started a mission", m["text"][:180], "low")


def _check_running(m: dict) -> dict | None:
    """Returns the next booking of a weekly mission, if one is due."""
    from core import council
    if council.running():
        return None
    rec = next((x for x in council.missions(20) if x.get("id") == m.get("council")), None)
    status = (rec or {}).get("status", "failed")
    m["finished"] = time.time()
    m["runs"] += 1
    m["result"] = ((rec or {}).get("report") or "")
    late = m.get("deadline") and m["finished"] > m["deadline"]
    if status == "done":
        m["status"] = "done"
        _notify("Mission complete ✓", f"{m['text'][:120]}" + (" (finished after the deadline)" if late else ""), "default")
        _say(f"[DELEGATE] A mission the owner gave you is done: '{m['text'][:160]}'. Tell them in one sentence "
             "when they're next at the PC, and that the report is in the Command Center.")
    else:
        m["status"] = "failed"
        _notify("Mission failed", m["text"][:160], "high")
    if m["when"].get("type") == "weekly":                 # a weekly mission books its next run
        return _new(m["text"], m["when"], m["priority"])
    return None


def tick(now: float | None = None) -> None:
    global _was_away
    now = now or time.time()
    idle = _idle()
    away = idle >= AWAY_AFTER
    back = _was_away and idle < 60
    if away:
        _was_away = True
    with _lock:
        ms = _load()
        running = [m for m in ms if m["status"] == "running"]
        for m in running:
            nxt = _check_running(m)
            if nxt:
                ms.append(nxt)
        if not any(m["status"] == "running" for m in ms):
            for m in ms:
                if m["status"] == "waiting":
                    m["status"] = "queued"
            ready = sorted((m for m in ms if _ready(m, ms, now, back)),
                           key=lambda m: (-m["priority"], m["deadline"] or 9e12, m["created"]))
            if ready:
                _run(ready[0])
        if back:
            _was_away = False
        _save(ms)
    _keep_awake()


def _keep_awake() -> None:
    """Hold Windows awake while missions are queued; let it sleep when not."""
    global _awake
    want = any(m["status"] in ("queued", "running", "waiting") for m in _load())
    if want == _awake:
        return
    try:
        import ctypes
        ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001
        ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | (ES_SYSTEM_REQUIRED if want else 0))
        _awake = want
    except Exception:
        _awake = want


def _loop() -> None:
    while True:
        time.sleep(TICK)
        try:
            tick()
        except Exception as e:
            print(f"[Delegate] {e}")


def attach(player) -> None:
    global _player, _thread
    _player = player
    with _lock:                       # a mission cut off by a restart goes back in the queue
        ms = _load()
        for m in ms:
            if m["status"] == "running":
                m["status"] = "queued"
        _save(ms)
    if _thread is None:
        _thread = threading.Thread(target=_loop, daemon=True, name="delegate")
        _thread.start()
    _keep_awake()


def describe(m: dict) -> str:
    w = m["when"]
    when = {"now": "as soon as possible", "back": "when you're back"}.get(w.get("type"))
    if not when:
        if w.get("type") == "weekly":
            when = f"every {w.get('day', 'sunday').capitalize()} at {w.get('time', '9:00')}"
        elif w.get("type") == "by":
            when = f"by {w.get('time')}"
        else:
            when = f"at {w.get('time')}"
    return f"[{m['id']}] {m['text'][:90]} — {when} — {m['status']}"
