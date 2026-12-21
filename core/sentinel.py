"""
core/sentinel.py — SENTINEL: knows what you are doing, and speaks up when it helps.

WHAT IT WATCHES (every 2 s, on this PC only)
    The active window's title and app, and how long since you last touched the
    keyboard or mouse. No screenshots, no keystrokes, nothing sent anywhere: a
    model is asked only once per new document, with its TITLE, to name the
    subject and topic.

WHAT IT UNDERSTANDS
    activity   study · work · coding · writing · browsing · distraction · error · idle
    topic      "Histology — epithelial tissue", from the document's title
    dwell      how long you have been on this document, actively (idle time excluded)
    history    every topic you studied, for how long, when, and whether you were
               tested on it (memory/sentinel/topics.json)

WHEN IT SPEAKS UP (each offer once, with cooldowns, never while Navigator runs)
    long passive reading   20+ active minutes on one study document, no quiz yet
                           → "Want me to test you on <topic>?"
    stuck on a part        back from looking things up 5+ times in 15 minutes
                           → offers a simpler explanation of that part
    spaced revision        you open a topic last studied 2+ days ago
                           → offers a quick recall quiz first
    an error on screen     a window titled error / not responding / failed
                           → offers to look at it and explain
    drifted off            from studying to a distraction for 2+ minutes
                           → a light nudge (Focus handles this inside sessions)
    back from a break      idle 10+ minutes after studying, then back
                           → offers a 30-second recap of where you were

The assistant always knows the current context: it is added to every request
through core/situation, so "what am I studying?" just works.

Switch: "Sentinel off" / "on"; "Sentinel, be quiet for an hour".
"""
from __future__ import annotations

import json
import re
import threading
import time
from datetime import datetime
from pathlib import Path

_BASE = Path(__file__).resolve().parent.parent
DIR = _BASE / "memory" / "sentinel"
TOPICS = DIR / "topics.json"

POLL = 2.0
IDLE_AFTER = 120                  # s without input = idle (not counted as studying)
OFFER_GAP = 8 * 60                # at most one offer every 8 minutes
READ_OFFER_AFTER = 20 * 60        # passive reading before a quiz offer
STUCK_RETURNS = 5                 # returns from looking things up, within …
STUCK_WINDOW = 15 * 60            # … this many seconds
REVISION_AFTER_DAYS = 2
DRIFT_AFTER = 120                 # s on a distraction right after studying
BREAK_IDLE = 10 * 60

STUDY_APPS = {"acrord32", "acrobat", "sumatrapdf", "foxitpdfreader", "foxitreader", "powerpnt",
              "onenote", "anki", "xodo", "drawboard pdf", "okular", "evince", "notability"}
STUDY_WORDS = re.compile(
    r"\.pdf\b|\.pptx?\b|lecture|lect\b|chapter|textbook|slides?\b|notes?\b|syllabus|exam|revision|"
    r"anatomy|histology|physiology|biochem|pharmacolog|patholog|microbio|embryolog|neuro|cardio|"
    r"kenhub|osmosis|teachmeanatomy|khan academy|lecturio|amboss|passmedicine|quizlet|pubmed|"
    r"medscape|uptodate|geeky medics|coursera|edx|udemy|moodle|blackboard|canvas", re.I)
DISTRACTIONS = re.compile(
    r"youtube|netflix|tiktok|instagram|twitter|\bx\.com|reddit|facebook|twitch|discord|"
    r"9gag|pinterest|snapchat|prime video|disney\+|hulu|steam|epic games|roblox|minecraft|"
    r"fortnite|valorant|league of legends", re.I)
DISTRACT_APPS = {"steam", "epicgameslauncher", "discord", "robloxplayerbeta", "minecraft",
                 "valorant", "leagueclient", "netflix", "tiktok"}
ERROR_WORDS = re.compile(r"\berror\b|exception|not responding|has stopped|failed|crash|"
                         r"traceback|fatal|blue screen|0x[0-9a-f]{6,}", re.I)
CODE_APPS = {"code", "pycharm64", "devenv", "idea64", "sublime_text", "notepad++", "windowsterminal",
             "cmd", "powershell", "wt"}
WRITE_APPS = {"winword", "notepad", "obsidian", "notion", "wordpad"}
BROWSERS = {"chrome", "msedge", "firefox", "brave", "opera", "vivaldi", "arc"}
_SUFFIX = re.compile(r"\s*[-—|·]\s*(google chrome|microsoft​? edge|mozilla firefox|brave|opera|"
                     r"adobe acrobat.*|acrobat reader.*|sumatrapdf|powerpoint|word|onenote|"
                     r"visual studio code|notepad)\s*$", re.I)

_lock = threading.RLock()
_S = {
    "on": True, "quiet_until": 0.0,
    "title": "", "exe": "", "kind": "", "topic": "", "doc": "",
    "doc_since": 0.0, "doc_active": 0.0, "idle": 0.0,
    "last_study_t": 0.0, "last_study_doc": "", "distract_since": 0.0,
    "was_idle_long": False, "error_since": 0.0,
}
_returns: dict[str, list[float]] = {}
_offered: dict[str, float] = {}           # offer key → when
_last_offer = 0.0
_topic_cache: dict[str, str] = {}
_topics: dict = {}
_player = None
_thread: threading.Thread | None = None
_listeners: list = []                     # Focus subscribes: fn(state_dict)


# ── reading the desktop (Windows) ───────────────────────────────────────────
def _probe() -> tuple[str, str, float]:
    """(title, exe, seconds since last input) of the active window."""
    import ctypes
    import ctypes.wintypes as w
    import psutil
    u = ctypes.windll.user32
    hwnd = u.GetForegroundWindow()
    n = u.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(n + 1)
    u.GetWindowTextW(hwnd, buf, n + 1)
    pid = w.DWORD()
    u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    try:
        exe = psutil.Process(pid.value).name().lower().removesuffix(".exe")
    except Exception:
        exe = ""

    class LASTINPUTINFO(ctypes.Structure):
        _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]
    li = LASTINPUTINFO()
    li.cbSize = ctypes.sizeof(li)
    idle = 0.0
    if u.GetLastInputInfo(ctypes.byref(li)):
        idle = max(0.0, (ctypes.windll.kernel32.GetTickCount() - li.dwTime) / 1000.0)
    return buf.value, exe, idle


def classify(title: str, exe: str) -> str:
    t = title or ""
    e = (exe or "").lower()
    ours = re.search(r"\bj\.?a\.?r\.?v\.?i\.?s\b|\bultron\b|mark lviii", t, re.I)
    if ours:
        return "assistant"
    if ERROR_WORDS.search(t):
        return "error"
    if e in DISTRACT_APPS or (DISTRACTIONS.search(t) and not STUDY_WORDS.search(t)):
        return "distraction"
    if e in STUDY_APPS or STUDY_WORDS.search(t):
        return "study"
    if e in CODE_APPS:
        return "coding"
    if e in WRITE_APPS:
        return "writing"
    if e in BROWSERS:
        return "browsing"
    return "work" if t else ""


def doc_name(title: str) -> str:
    return _SUFFIX.sub("", title or "").strip()[:120]


# ── topics and their history ────────────────────────────────────────────────
def _load_topics() -> None:
    global _topics
    try:
        _topics = json.loads(TOPICS.read_text(encoding="utf-8"))
    except Exception:
        _topics = {}


def _save_topics() -> None:
    try:
        DIR.mkdir(parents=True, exist_ok=True)
        TOPICS.write_text(json.dumps(_topics, ensure_ascii=False, indent=1), encoding="utf-8")
    except Exception:
        pass


def _private() -> str:
    """Your window titles are private: the local model names them when it's on."""
    try:
        from core import local_core
        return local_core.private("titles")
    except Exception:
        return ""


def _name_topic(doc: str) -> str:
    """'Histology — Epithelial tissue' from a document title; cached; falls back to the title."""
    if doc in _topic_cache:
        return _topic_cache[doc]
    topic = doc
    try:
        from core import gemini
        data = gemini.as_json(
            "A student has this document open: " + json.dumps(doc) + ". Name the subject and the "
            "specific topic it covers, as JSON {\"subject\":\"...\",\"topic\":\"...\"}. Short, e.g. "
            "{\"subject\":\"Histology\",\"topic\":\"Epithelial tissue\"}. If unclear, use the title's "
            "words. JSON only.", tier=gemini.FAST, provider=_private())
        if isinstance(data, dict) and data.get("topic"):
            subj = str(data.get("subject") or "").strip()
            topic = (f"{subj} — " if subj else "") + str(data["topic"]).strip()
    except Exception:
        pass
    _topic_cache[doc] = topic[:90]
    return _topic_cache[doc]


def _topic_rec(topic: str) -> dict:
    return _topics.setdefault(topic, {"seconds": 0, "first": time.time(), "last": 0,
                                      "sessions": 0, "quizzed": 0, "docs": []})


def mark_quizzed(topic: str = "") -> None:
    """Called when the owner was tested (a quiz or flash cards) on a topic."""
    with _lock:
        t = topic or _S.get("topic") or ""
        if t:
            _topic_rec(t)["quizzed"] = time.time()
            _save_topics()


def covered() -> list[tuple[str, int, float, float]]:
    """(topic, minutes studied, last studied, last quizzed), most recent first."""
    out = [(k, int(v.get("seconds", 0) // 60), v.get("last", 0), v.get("quizzed", 0))
           for k, v in _topics.items()]
    return sorted(out, key=lambda r: -r[2])


# ── speaking up ─────────────────────────────────────────────────────────────
def _busy() -> bool:
    try:
        from core import navigator
        if navigator.running():
            return True
    except Exception:
        pass
    try:
        from plugins import pilot
        if pilot._state.get("running"):
            return True
    except Exception:
        pass
    return False


def _offer(key: str, cooldown: float, text: str) -> bool:
    global _last_offer
    now = time.time()
    if not _S["on"] or now < _S["quiet_until"] or _busy():
        return False
    if now - _last_offer < OFFER_GAP or now - _offered.get(key, 0) < cooldown:
        return False
    _offered[key] = now
    _last_offer = now
    fn = getattr(_player, "request_say", None)
    if callable(fn):
        try:
            fn("[SENTINEL — you noticed this yourself; nobody asked] " + text +
               " Offer it in ONE short sentence in your own manner, then wait for the owner's answer. "
               "If they say no, drop it. Do not call a tool until they say yes.")
        except Exception:
            pass
    log = getattr(_player, "write_log", None)
    if callable(log):
        try:
            log(f"SYS: Sentinel — {key.split(':')[0]}")
        except Exception:
            pass
    return True


def _signals(now: float) -> None:
    s = _S
    kind, doc, topic = s["kind"], s["doc"], s["topic"]
    # long passive reading
    if kind == "study" and s["doc_active"] >= READ_OFFER_AFTER:
        rec = _topics.get(topic) or {}
        if now - (rec.get("quizzed") or 0) > READ_OFFER_AFTER:
            _offer(f"quiz:{doc}", 25 * 60,
                   f"The owner has been reading '{doc}' ({topic}) for {int(s['doc_active'] // 60)} active "
                   "minutes and hasn't tested themselves. Offer to quiz them on it. If they accept, call "
                   f"recall with action='quiz', topic='{topic}' and lecture='{doc}' (it makes cards from "
                   "the lecture if there are none), and run the quiz.")
    # stuck on a part
    hits = [t for t in _returns.get(doc, []) if now - t < STUCK_WINDOW]
    if kind == "study" and len(hits) >= STUCK_RETURNS:
        _offer(f"stuck:{doc}", 30 * 60,
               f"The owner keeps coming back to '{doc}' ({topic}) — {len(hits)} times in 15 minutes; "
               "something there may be hard. Offer a simpler explanation of the part they're on. If they "
               "accept, call annotate_screen with mode='explain' and thorough=true.")
    # an error on screen
    if kind == "error" and s["error_since"] and now - s["error_since"] > 5:
        _offer(f"error:{s['title'][:60]}", 10 * 60,
               f"A window titled '{s['title'][:100]}' looks like an error. Offer to look at it and explain "
               "what went wrong. If they accept, call annotate_screen with mode='explain'.")
    # drifted off (outside a Focus session; Focus does its own nudging)
    try:
        from core import focus
        in_session = focus.active()
    except Exception:
        in_session = False
    if (not in_session and kind == "distraction" and s["distract_since"]
            and now - s["distract_since"] > DRIFT_AFTER and now - s["last_study_t"] < 15 * 60):
        _offer("drift", 30 * 60,
               f"The owner was studying '{s['last_study_doc']}' and has been on '{doc}' for a few "
               "minutes. A light, good-humoured nudge back — no lecture. Offer to start a Focus session "
               "(call focus with action='start') if they want one.")


# ── the loop ────────────────────────────────────────────────────────────────
def _tick(title: str, exe: str, idle: float, now: float) -> None:
    s = _S
    kind = classify(title, exe)
    doc = doc_name(title)
    s["idle"] = idle
    active = idle < IDLE_AFTER
    if kind == "assistant":          # talking to us is not leaving the document
        kind, doc = s["kind"], s["doc"]
    prev_doc, prev_kind = s["doc"], s["kind"]
    if doc != prev_doc:
        # Alt-tabbing to your notes is normal. Coming back after looking
        # something up in the browser, again and again, is the sign.
        if kind == "study" and prev_kind == "browsing":
            _returns.setdefault(doc, []).append(now)
            _returns[doc] = [t for t in _returns[doc] if now - t < STUCK_WINDOW]
        s.update(doc=doc, doc_since=now, doc_active=0.0)
        s["topic"] = _name_topic(doc) if kind == "study" and doc else ""
        if kind == "study" and s["topic"]:
            rec = _topic_rec(s["topic"])
            if rec.get("last") and now - rec["last"] > REVISION_AFTER_DAYS * 86400 and rec.get("seconds", 0) > 600:
                days = int((now - rec["last"]) // 86400)
                _offer(f"revise:{s['topic']}", 20 * 3600,
                       f"The owner just opened '{doc}' — {s['topic']}, which they last studied {days} days "
                       "ago. Offer a quick recall quiz before they reread it (testing first strengthens "
                       f"memory). If they accept, call recall with action='quiz' and "
                       f"topic='{s['topic']}'.")
            rec["sessions"] = rec.get("sessions", 0) + (1 if now - rec.get("last", 0) > 3600 else 0)
            if doc not in rec["docs"]:
                rec["docs"] = (rec["docs"] + [doc])[-12:]
    s["title"], s["exe"], s["kind"] = title, exe, kind
    if active:
        s["doc_active"] += POLL
    if kind == "study" and active:
        s["last_study_t"], s["last_study_doc"] = now, doc
        if s["topic"]:
            rec = _topic_rec(s["topic"])
            rec["seconds"] = rec.get("seconds", 0) + POLL
            rec["last"] = now
    s["distract_since"] = (s["distract_since"] or now) if kind == "distraction" else 0.0
    s["error_since"] = (s["error_since"] or now) if kind == "error" else 0.0
    # back from a break
    if idle >= BREAK_IDLE and now - s["last_study_t"] < BREAK_IDLE + 60:
        s["was_idle_long"] = True
    elif s["was_idle_long"] and idle < 5:
        s["was_idle_long"] = False
        if s["last_study_doc"]:
            _offer("welcome_back", 45 * 60,
                   f"The owner is back after a break; they were studying '{s['last_study_doc']}'. Offer a "
                   "30-second recap of where they were.")
    _signals(now)
    for fn in list(_listeners):
        try:
            fn(dict(s))
        except Exception as e:
            print(f"[Sentinel] listener: {e}")


def _loop(probe) -> None:
    n = 0
    while True:
        time.sleep(POLL)
        if not _S["on"]:
            continue
        try:
            title, exe, idle = probe()
        except Exception:
            continue
        with _lock:
            try:
                _tick(title, exe, idle, time.time())
            except Exception as e:
                print(f"[Sentinel] {e}")
            n += 1
            if n % 15 == 0:
                _save_topics()


def situation_line() -> str:
    s = _S
    if not s["on"] or not s["kind"]:
        return ""
    if s["kind"] == "study":
        rec = _topics.get(s["topic"]) or {}
        quiz = "never tested on it" if not rec.get("quizzed") else "tested before"
        line = (f"Sentinel: the owner is studying {s['topic'] or s['doc']} in '{s['doc'][:80]}' — "
                f"{int(s['doc_active'] // 60)} active minutes on it now, {quiz}.")
    elif s["kind"] == "idle" or s["idle"] >= IDLE_AFTER:
        line = f"Sentinel: the owner has been away from the keyboard {int(s['idle'] // 60)} minutes."
    else:
        line = f"Sentinel: the owner is {s['kind']} — active window '{s['doc'][:80]}'."
    try:
        from core import focus
        fl = focus.situation_line()
        if fl:
            line += " " + fl
    except Exception:
        pass
    return line


# ── public ──────────────────────────────────────────────────────────────────
def attach(player, probe=None) -> bool:
    """Start watching. Windows only (pass `probe` to test elsewhere)."""
    global _player, _thread
    _player = player
    if probe is None:
        import platform
        if platform.system() != "Windows":
            return False
        probe = _probe
    try:
        from memory.config_manager import get_plugin_config
        cfg = get_plugin_config("sentinel")
        _S["on"] = cfg.get("on", True) is not False
    except Exception:
        pass
    _load_topics()
    try:
        from core import situation
        situation.register("sentinel", situation_line)
    except Exception:
        pass
    if _thread is None:
        _thread = threading.Thread(target=_loop, args=(probe,), daemon=True, name="sentinel")
        _thread.start()
    return True


def set_on(on: bool) -> None:
    _S["on"] = bool(on)
    try:
        from memory.config_manager import save_plugin_config
        save_plugin_config("sentinel", {"on": bool(on)})
    except Exception:
        pass


def quiet(minutes: float) -> None:
    _S["quiet_until"] = time.time() + max(1.0, float(minutes)) * 60


def state() -> dict:
    return dict(_S)


def listen(fn) -> None:
    if fn not in _listeners:
        _listeners.append(fn)
