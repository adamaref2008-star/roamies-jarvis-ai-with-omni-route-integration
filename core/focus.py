"""
core/focus.py — FOCUS: protects a study session, and tells you how it went.

    "Ultron, focus mode for 90 minutes on histology."

DURING A SESSION (fed by Sentinel's view of the active window)
    * counts focused time (study, writing, notes, the assistant) against
      distracted time and away time, minute by minute
    * counts app switches; many in a short time is flagged as fragmented focus
    * a distraction that holds the screen for 20 s gets one light nudge; if it
      is still there after 3 minutes, Ultron OFFERS to block it for the session
    * blocking happens only after the owner says yes. A blocked site or app is
      never closed: its window is minimised and the study window brought back,
      with a word. Unblocking is one sentence.
    * after 50 focused minutes, a break is suggested (5-10 min); a break pauses
      the counting and ends itself
    * nothing is closed, quit or deleted, ever

AT THE END — a report (spoken briefly, shown, and saved to
memory/focus/reports/): focused vs distracted minutes, the longest focused
stretch, switches, the top distractions, the topics studied (from Sentinel)
and one concrete suggestion for next time.
"""
from __future__ import annotations

import json
import re
import threading
import time
from datetime import datetime
from pathlib import Path

_BASE = Path(__file__).resolve().parent.parent
DIR = _BASE / "memory" / "focus"
REPORTS = DIR / "reports"
STATE = DIR / "session.json"

NUDGE_AFTER = 20                 # s on a distraction before the first nudge
OFFER_BLOCK_AFTER = 180          # s before offering to block it
BREAK_AFTER = 50 * 60            # focused seconds before suggesting a break
SWITCH_BURST = 12                # app switches within …
SWITCH_WINDOW = 120              # … this many seconds = fragmented

FOCUSED_KINDS = {"study", "writing", "coding", "assistant"}

_lock = threading.RLock()
_F: dict = {}
_player = None
_switch_times: list[float] = []


def active() -> bool:
    return bool(_F.get("on"))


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


def _save() -> None:
    try:
        DIR.mkdir(parents=True, exist_ok=True)
        STATE.write_text(json.dumps(_F, ensure_ascii=False, indent=1), encoding="utf-8")
    except Exception:
        pass


def _key(doc: str, exe: str) -> str:
    """A short name for a distraction: the site or the app."""
    from core import sentinel
    m = sentinel.DISTRACTIONS.search(doc or "")
    return (m.group(0).lower() if m else (exe or doc or "?")).strip()[:40]


# ── the session ─────────────────────────────────────────────────────────────
def start(player, minutes: float = 60, topic: str = "") -> str:
    global _player
    _player = player
    with _lock:
        if active():
            return f"A Focus session is already running ({_left_min()} minutes left)."
        now = time.time()
        _F.clear()
        _F.update(on=True, topic=topic.strip()[:80], start=now, end=now + max(5, float(minutes)) * 60,
                  minutes=int(minutes), focused=0.0, distracted=0.0, away=0.0, switches=0,
                  fragmented=0, streak=0.0, best_streak=0.0, since_break=0.0, breaks=0,
                  on_break_until=0.0, distractions={}, blocked=[], topics={},
                  cur_key="", cur_since=0.0, nudged=False, offered_block=False, last_tick=now,
                  last_kind="", last_doc="", study_hwnd_title="")
        _save()
    try:
        from core import sentinel
        sentinel.listen(_on_tick)
    except Exception:
        pass
    _log(f"SYS: Focus session started — {int(minutes)} min" + (f" on {topic}" if topic else ""))
    return "started"


def _left_min() -> int:
    return max(0, int((_F.get("end", 0) - time.time()) // 60))


def _on_tick(s: dict) -> None:
    """Sentinel calls this every poll with what the owner is doing."""
    if not active():
        return
    with _lock:
        now = time.time()
        dt = min(10.0, now - _F.get("last_tick", now))
        _F["last_tick"] = now
        if now >= _F["end"]:
            _finish(auto=True)
            return
        kind, doc, exe = s.get("kind", ""), s.get("doc", ""), s.get("exe", "")
        idle = s.get("idle", 0.0)
        on_break = now < _F.get("on_break_until", 0)
        # app switches
        if doc != _F.get("last_doc"):
            _F["switches"] += 1
            _switch_times.append(now)
            del _switch_times[:-SWITCH_BURST * 2]
            recent = [t for t in _switch_times if now - t < SWITCH_WINDOW]
            if len(recent) >= SWITCH_BURST:
                _F["fragmented"] += 1
                _switch_times.clear()
                if not on_break:
                    _say("[FOCUS] The owner has switched windows a dozen times in two minutes — focus is "
                         "fragmenting. One short, kind sentence suggesting they pick one thing for the next "
                         "ten minutes.")
        _F["last_doc"], _F["last_kind"] = doc, kind
        if on_break:
            return
        if idle > 120:
            _F["away"] += dt
            _F["streak"] = 0.0
        elif kind == "distraction":
            _F["distracted"] += dt
            _F["streak"] = 0.0
            k = _key(doc, exe)
            _F["distractions"][k] = _F["distractions"].get(k, 0.0) + dt
            if _F["cur_key"] != k:
                _F.update(cur_key=k, cur_since=now, nudged=False, offered_block=False)
            held = now - _F["cur_since"]
            if k in _F["blocked"]:
                _enforce_block(k)
            elif held > NUDGE_AFTER and not _F["nudged"]:
                _F["nudged"] = True
                _say(f"[FOCUS — you noticed this yourself] The owner is in a Focus session"
                     f"{' on ' + _F['topic'] if _F['topic'] else ''} with {_left_min()} minutes left and "
                     f"has opened {k}. One short, light nudge back in your own manner. No lecture.")
            elif held > OFFER_BLOCK_AFTER and not _F["offered_block"]:
                _F["offered_block"] = True
                _say(f"[FOCUS] The owner has been on {k} for 3 minutes during their Focus session. Offer "
                     f"to block {k} until the session ends. ONLY if they say yes, call focus with "
                     f"action='block' and target='{k}'.")
        else:
            _F["cur_key"] = ""
            if kind in FOCUSED_KINDS or kind == "browsing":
                _F["focused"] += dt
                _F["streak"] += dt
                _F["since_break"] += dt
                _F["best_streak"] = max(_F["best_streak"], _F["streak"])
                if kind in ("study", "writing"):
                    _F["study_hwnd_title"] = doc
                t = s.get("topic") or ""
                if t:
                    _F["topics"][t] = _F["topics"].get(t, 0.0) + dt
                if _F["since_break"] >= BREAK_AFTER:
                    _F["since_break"] = 0.0
                    _say(f"[FOCUS] The owner has focused for {BREAK_AFTER // 60} minutes. Suggest a short "
                         "break (stand up, water, eyes off the screen). If they agree, call focus with "
                         "action='break' and minutes=5 (or what they ask).")
        if int(now) % 30 < 3:
            _save()


def _enforce_block(key: str) -> None:
    """A site or app the owner agreed to block: minimise it (never close it) and
    bring the study window back."""
    try:
        from plugins import _uia as uia
        import ctypes
        u = ctypes.windll.user32
        hwnd = u.GetForegroundWindow()
        u.ShowWindow(hwnd, 6)                       # SW_MINIMIZE — nothing is closed
        back = _F.get("study_hwnd_title")
        if back:
            h = uia.find_hwnd(back)
            if h:
                uia.focus(h)
        _F["blocked_hits"] = _F.get("blocked_hits", 0) + 1
        if _F["blocked_hits"] % 3 == 1:
            _say(f"[FOCUS] {key} is blocked for this session, as the owner asked; you just put it away and "
                 "brought their work back. One short sentence, in character.")
    except Exception as e:
        print(f"[Focus] block: {e}")


def block(target: str) -> str:
    k = str(target or "").strip().lower()[:40]
    if not k:
        return "Block what?"
    if not active():
        return "Blocking only works during a Focus session."
    with _lock:
        if k not in _F["blocked"]:
            _F["blocked"].append(k)
        _save()
    return f"{k} is blocked until the session ends: if it comes up, I'll put it away (never close it)."


def unblock(target: str = "") -> str:
    with _lock:
        if not target:
            _F["blocked"] = []
            return "Everything is unblocked."
        k = target.strip().lower()
        _F["blocked"] = [b for b in _F.get("blocked", []) if b != k]
    return f"{k} is unblocked."


def take_break(minutes: float = 5) -> str:
    if not active():
        return "There's no Focus session to pause."
    m = max(1.0, min(30.0, float(minutes)))
    with _lock:
        _F["on_break_until"] = time.time() + m * 60
        _F["end"] += m * 60                          # a break does not eat the session
        _F["breaks"] += 1
        _F["streak"] = 0.0
    threading.Timer(m * 60, lambda: active() and _say(
        "[FOCUS] The owner's break is over. One short sentence welcoming them back to work"
        + (f" on {_F.get('topic')}" if _F.get("topic") else "") + ".")).start()
    return f"Break for {int(m)} minutes. The session clock is paused."


def status() -> str:
    if not active():
        return "No Focus session is running."
    f = _F
    return (f"Focus: {_left_min()} min left of {f['minutes']}. Focused {int(f['focused'] // 60)} min, "
            f"distracted {int(f['distracted'] // 60)} min, {f['switches']} switches"
            + (f", blocked: {', '.join(f['blocked'])}" if f["blocked"] else "") + ".")


def situation_line() -> str:
    if not active():
        return ""
    f = _F
    br = " (on a break)" if time.time() < f.get("on_break_until", 0) else ""
    return (f"Focus session{br}: {_left_min()} of {f['minutes']} minutes left"
            + (f", topic {f['topic']}" if f["topic"] else "")
            + f"; focused {int(f['focused'] // 60)} min, distracted {int(f['distracted'] // 60)} min.")


def _report() -> tuple[str, str]:
    f = _F
    total = max(1.0, f["focused"] + f["distracted"] + f["away"])
    pct = int(100 * f["focused"] / total)
    top = sorted(f["distractions"].items(), key=lambda kv: -kv[1])[:5]
    topics = sorted(f["topics"].items(), key=lambda kv: -kv[1])[:6]
    if f["distracted"] > 0.25 * total and top:
        tip = f"{top[0][0]} took the most time: next session, block it from the start."
    elif f["fragmented"]:
        tip = "Your attention kept splitting: try one window for 25 minutes, then switch."
    elif f["best_streak"] < 20 * 60:
        tip = "Your longest stretch was short: aim for one 25-minute block without switching."
    else:
        tip = "Strong session. Test yourself on what you read before the next one."
    started = datetime.fromtimestamp(f["start"]).strftime("%Y-%m-%d %H:%M")
    lines = [f"# Focus report — {started}", "",
             f"Planned: {f['minutes']} min" + (f" on {f['topic']}" if f["topic"] else ""),
             f"Focused: {int(f['focused'] // 60)} min ({pct}%)",
             f"Distracted: {int(f['distracted'] // 60)} min",
             f"Away: {int(f['away'] // 60)} min",
             f"Longest focused stretch: {int(f['best_streak'] // 60)} min",
             f"Window switches: {f['switches']}" + (f" (fragmented {f['fragmented']}×)" if f["fragmented"] else ""),
             f"Breaks: {f['breaks']}", ""]
    if top:
        lines += ["## Distractions"] + [f"- {k}: {int(v // 60)} min {int(v % 60)} s" for k, v in top] + [""]
    if topics:
        lines += ["## Studied"] + [f"- {k}: {int(v // 60)} min" for k, v in topics] + [""]
    lines += ["## Next time", tip]
    spoken = (f"Session over: {int(f['focused'] // 60)} focused minutes out of {int(total // 60)}, {pct} percent"
              + (f"; biggest distraction {top[0][0]}" if top else "") + f". Tip: {tip}")
    return "\n".join(lines), spoken


def _finish(auto: bool = False) -> str:
    with _lock:
        if not active():
            return "No Focus session is running."
        text, spoken = _report()
        _F["on"] = False
        _save()
    try:
        REPORTS.mkdir(parents=True, exist_ok=True)
        path = REPORTS / f"focus-{datetime.now().strftime('%Y%m%d-%H%M')}.md"
        path.write_text(text, encoding="utf-8")
    except Exception:
        path = None
    fn = getattr(_player, "show_content", None)
    if callable(fn):
        try:
            fn("FOCUS REPORT", text)
        except Exception:
            pass
    _log("SYS: Focus session ended" + (f" — report saved to {path}" if path else ""))
    _say(("[FOCUS] The session's time is up. " if auto else "[FOCUS] ") +
         f"Give the owner this report in two short sentences, in your manner: {spoken}")
    return spoken


def stop() -> str:
    return _finish(auto=False)
