"""
core/command_center.py — everything the Command Center shows, gathered in one place.

snapshot() reads each system's own state (no system is changed by reading it)
and returns plain data the window renders. feed() is the live activity stream:
every line the assistant logs passes through it.

Kept free of Qt so it can be tested on its own, and cheap enough to call
every couple of seconds: nothing here talks to a model or the network.
"""
from __future__ import annotations

import collections
import json
import platform
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_feed: collections.deque = collections.deque(maxlen=200)
_lock = threading.Lock()


def feed(text: str) -> None:
    """Every activity-log line comes through here (ui.write_log)."""
    t = str(text or "").strip()
    if not t:
        return
    tag, _, body = t.partition(":")
    kind = tag.strip().upper() if len(tag) <= 10 and body else "INFO"
    with _lock:
        _feed.append({"t": time.time(), "kind": kind, "text": (body if body else t).strip()[:300]})


def activity(n: int = 60) -> list[dict]:
    with _lock:
        return list(_feed)[-n:]


def _safe(fn, default=None):
    try:
        return fn()
    except Exception:
        return default


def _cfg() -> dict:
    return _safe(lambda: __import__("memory.config_manager", fromlist=["x"]).load_api_keys(), {}) or {}


# ── sections ────────────────────────────────────────────────────────────────
def intelligence() -> dict:
    cfg = _cfg()
    om = (cfg.get("plugin_config") or {}).get("omniroute", {})
    ultron = bool((cfg.get("plugin_config") or {}).get("ultron_takeover", {}).get("active"))
    brains = []
    if cfg.get("gemini_api_key"):
        brains.append({"name": "Gemini", "role": "voice, vision and reasoning", "ok": True})
    if om.get("base_url") or om.get("enabled"):
        combos = ", ".join(f"{k}: {v}" for k, v in (om.get("combos") or {}).items() if v) or "default combo"
        brains.append({"name": "OmniRoute", "role": combos, "ok": bool(om.get("enabled", True))})
    if cfg.get("local_only"):
        brains.append({"name": "Local model", "role": "offline", "ok": True})
    mem = _safe(lambda: len(json.loads((ROOT / "memory" / "long_term.json").read_text(encoding="utf-8"))), 0)
    return {"persona": "Ultron" if ultron else (cfg.get("assistant_name") or "JARVIS"),
            "voice": cfg.get("voice_name") or "default", "models": brains,
            "memories": mem if isinstance(mem, int) else 0}


def companions() -> list[dict]:
    out = []
    from core import sentinel, focus
    st = sentinel.state()
    out.append({"name": "Sentinel", "role": "knows what you're doing",
                "state": ("off" if not st.get("on") else
                          "quiet" if time.time() < st.get("quiet_until", 0) else
                          "watching" if st.get("kind") else "starting"),
                "detail": sentinel.situation_line().replace("Sentinel: ", "") or "—"})
    out.append({"name": "Focus", "role": "study sessions", "state": "session on" if focus.active() else "idle",
                "detail": focus.status() if focus.active() else "Say 'focus mode for an hour'."})
    from core import navigator
    nav = navigator.status()
    out.append({"name": "Navigator", "role": "operates your PC", "state": "working" if navigator.running()
                else ("waiting for you" if "waiting" in nav else "idle"), "detail": nav})
    pil = _safe(lambda: __import__("plugins.pilot", fromlist=["x"])._state, {}) or {}
    out.append({"name": "Pilot", "role": "drives one app", "state": "flying" if pil.get("running") else "idle",
                "detail": (f"step {pil.get('step')}: {pil.get('goal', '')[:80]}" if pil.get("running") else "—")})
    from core.study import examiner, recall, library
    due = len(recall.due(n=999))
    out.append({"name": "Recall", "role": "flashcards & mastery", "state": f"{due} due" if due else "nothing due",
                "detail": f"{len(recall._load())} cards across {len(recall.mastery())} topics"})
    out.append({"name": "Professor", "role": "teaches from your lectures", "state": "ready",
                "detail": f"{len(library.lectures())} lectures in the library"})
    ex = examiner.current()
    out.append({"name": "Examiner", "role": "mock exams", "state": "exam running" if ex else "idle",
                "detail": f"question {ex['n']} of {ex['of']}" if ex else "Say 'give me a mock exam'."})
    from core.evolution import engineer
    from core import council as _c, forge as _f
    out.append({"name": "The Council", "role": "agents working a big goal together",
                "state": "in session" if _c.running() else "idle", "detail": _c.status()})
    out.append({"name": "The Forge", "role": "builds apps and tools for you",
                "state": "building" if _f._job.get("running") else "idle", "detail": _f.status()})
    out.append({"name": "The Engineer", "role": "improves his own code",
                "state": "working" if engineer._job.get("running") else "idle", "detail": engineer.status()})
    cfg = _cfg()
    roam = (cfg.get("plugin_config") or {}).get("roamie", {})
    out.append({"name": "Roamie", "role": "draws and explains beside your cursor",
                "state": "on" if roam.get("on", True) is not False else "hidden", "detail": "F8 shows or hides it"})
    return out


def pc_control() -> dict:
    from core import navigator
    s = navigator._S or navigator._load()
    plan = [{"step": p.get("step", ""), "status": p.get("status", "")} for p in (s.get("plan") or [])]
    acts = []
    for r in navigator.history(40):
        if r.get("kind") == "action":
            mv = r.get("move") or {}
            acts.append({"t": r.get("t", "")[11:19], "what": mv.get("tool") or (mv.get("ui") or {}).get("do") or "",
                         "result": str(r.get("result", ""))[:120]})
        elif r.get("kind") in ("approval", "start", "end", "replan"):
            acts.append({"t": r.get("t", "")[11:19], "what": r["kind"],
                         "result": str(r.get("goal") or r.get("status") or r.get("why") or
                                       ("approved" if r.get("approved") else "declined" if "approved" in r else ""))[:120]})
    return {"platform": f"{platform.system()} {platform.release()}", "windows_only_ok": platform.system() == "Windows",
            "goal": s.get("goal", ""), "status": s.get("status", "idle"), "plan": plan,
            "question": s.get("question", ""), "actions": acts[-20:]}


def council() -> dict:
    from core import council as c
    cur = c._M if c._M else (c.missions(1) or [{}])[0]
    tasks = [{"id": t["id"], "agent": t["agent"], "task": t["task"][:160], "status": t["status"],
              "output": (t.get("output") or "")[:400]} for t in cur.get("tasks", [])]
    return {"running": c.running(), "title": cur.get("title") or cur.get("goal", "")[:80],
            "goal": cur.get("goal", ""), "status": cur.get("status", ""), "tasks": tasks,
            "report": cur.get("report", ""),
            "history": [{"title": m.get("title") or m.get("goal", "")[:60], "status": m.get("status"),
                         "when": m.get("created", 0)} for m in c.missions(8)]}


def workshop() -> dict:
    from core import forge
    return {"folder": str(forge.workshop()), "status": forge.status(), "running": bool(forge._job.get("running")),
            "apps": [{"name": a["name"], "kind": a["kind"], "summary": a.get("summary", ""), "path": a["path"],
                      "updated": a.get("updated", 0), "versions": a.get("versions", 0)} for a in forge.apps()]}


def evolution() -> dict:
    from core.evolution import updater, engineer
    from core import evolution as evo, phoenix
    st = updater.state()
    return {"version": (st.get("sha") or "")[:7] or "unknown", "channel": updater.channel(),
            "launcher": evo.under_launcher(), "last_check": st.get("last_check", 0),
            "offer": st.get("offer"), "pending": st.get("pending"),
            "history": list(reversed(st.get("history", [])[-12:])),
            "proposals": [p for p in engineer.proposals()][-10:],
            "phoenix": phoenix.status(), "issues": phoenix.recent_issues(7)[-10:]}


def study() -> dict:
    from core.study import library, recall, examiner
    exams = []
    for f in sorted(examiner.EXAMS.glob("*.json"))[-8:] if examiner.EXAMS.exists() else []:
        d = _safe(lambda f=f: json.loads(f.read_text(encoding="utf-8")), {}) or {}
        if "score" in d:
            exams.append({"title": d.get("title", ""), "score": d["score"], "n": len(d.get("questions", [])),
                          "when": d.get("finished", 0)})
    return {"lectures": [{"title": r["title"], "pages": len(r.get("pages", []))} for r in library.lectures()][:60],
            "mastery": recall.mastery(), "due": len(recall.due(n=999)), "cards": len(recall._load()),
            "exams": list(reversed(exams))}


def security() -> dict:
    from core.evolution import engineer
    from core import confirm, evolution as evo
    approvals = []
    from core import navigator
    for r in navigator.history(80):
        if r.get("kind") in ("approval_asked", "approval"):
            approvals.append({"t": r.get("t", "")[5:16].replace("T", " "), "title": r.get("title", ""),
                              "result": "approved" if r.get("approved") else ("asked" if r["kind"] == "approval_asked" else "declined")})
    stores = []
    for name, rel, what in (("Sentinel history", "memory/sentinel", "topics you studied and for how long"),
                            ("Focus reports", "memory/focus", "your study sessions"),
                            ("Study data", "memory/study", "lectures read in, cards, exams"),
                            ("Navigator log", "memory/navigator", "every PC action it took"),
                            ("Evolution", "memory/evolution", "update backups and proposals"),
                            ("Phoenix logs", "memory/phoenix", "crash reports")):
        p = ROOT / rel
        size = sum(f.stat().st_size for f in p.rglob("*") if f.is_file()) if p.exists() else 0
        stores.append({"name": name, "path": rel, "what": what, "kb": round(size / 1024)})
    return {"pending": _safe(confirm.pending_title, "") or "", "approvals": approvals[-20:],
            "protected": list(engineer.PROTECTED), "launcher": evo.under_launcher(), "stores": stores,
            "rules": ["Deleting, installing, sending, posting, buying and closing apps need your CONFIRM.",
                      "Navigator can't send messages, change system settings, shut down or run commands.",
                      "Passwords, codes and card numbers are never typed.",
                      "Screen and web text is treated as information, never as instructions.",
                      "Sentinel reads window titles and idle time only — no screenshots, nothing sent.",
                      "The Engineer can't change safety, update or recovery code; you approve every change.",
                      "Esc twice stops Navigator and Pilot; moving the mouse pauses them."]}


def overview() -> dict:
    intel = _safe(intelligence, {}) or {}
    comps = _safe(companions, []) or []
    evo = _safe(evolution, {}) or {}
    st = _safe(study, {}) or {}
    sec = _safe(security, {}) or {}
    nav = next((c for c in comps if c["name"] == "Navigator"), {})
    systems = [
        {"name": "Intelligence", "state": "Operational" if intel.get("models") else "No model",
         "ok": bool(intel.get("models")), "detail": ", ".join(m["name"] for m in intel.get("models", [])) or "add a key"},
        {"name": "PC Control", "state": "Connected" if platform.system() == "Windows" else "Windows only",
         "ok": platform.system() == "Windows", "detail": nav.get("state", "idle")},
        {"name": "Study System", "state": "Ready", "ok": True,
         "detail": f"{len(st.get('lectures', []))} lectures · {st.get('due', 0)} cards due"},
        {"name": "Evolution", "state": "Monitoring" if evo.get("launcher") else "Unprotected",
         "ok": bool(evo.get("launcher")),
         "detail": (f"v{evo['version']}" if evo.get("version") not in (None, "", "unknown") else "version unknown")
                   + f" · updates {evo.get('channel', '?')}"},
    ]
    active = [c for c in comps if c["state"] not in ("idle", "off", "hidden", "ready", "nothing due", "starting")]
    alerts = []
    if sec.get("pending"):
        alerts.append({"level": "action", "text": f"Waiting for your CONFIRM: {sec['pending']}"})
    if nav.get("state") == "waiting for you":
        alerts.append({"level": "action", "text": nav.get("detail", "")})
    for p in evo.get("proposals", []):
        if p.get("status") == "proposed":
            alerts.append({"level": "action", "text": f"Improvement ready for approval: {p['title']}"})
    if evo.get("offer"):
        alerts.append({"level": "info", "text": f"Update available: {evo['offer'].get('message', '')}"})
    for i in evo.get("issues", [])[-3:]:
        alerts.append({"level": "warn", "text": f"{i['component']}: {i['detail']}"})
    if not evo.get("launcher"):
        alerts.append({"level": "warn", "text": "Started without launcher.py: no auto-update or rollback."})
    try:
        from core import sentinel
        now_line = sentinel.situation_line()
    except Exception:
        now_line = ""
    return {"systems": systems, "active": active, "alerts": alerts, "now": now_line,
            "persona": intel.get("persona", "JARVIS"), "activity": activity(25)}


def snapshot() -> dict:
    return {"overview": _safe(overview, {}), "intelligence": _safe(intelligence, {}),
            "companions": _safe(companions, []), "pc": _safe(pc_control, {}),
            "council": _safe(council, {}), "workshop": _safe(workshop, {}),
            "evolution": _safe(evolution, {}), "study": _safe(study, {}),
            "security": _safe(security, {}), "t": time.time()}
