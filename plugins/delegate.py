"""delegate — missions for when the owner is away (core/delegate.py)."""
from __future__ import annotations

PLUGIN = {
    "name": "delegate",
    "description": (
        "ULTRON DELEGATE: queue work to do later or while the owner is out — 'when I'm out, organise my "
        "lectures and make flashcards', 'at 5 PM research X', 'every Sunday at 6 make my revision plan', "
        "'have a report ready by 7', 'when I get home, open my study setup'. Each mission is carried out "
        "by the Council. Actions: add (text; when_type now|at|back|weekly|by; time like 17:00; day for "
        "weekly; priority 1-3), list, cancel (id, or empty for all). For something to do right now, just "
        "do it (or use the council) instead."
    ),
    "parameters": {"type": "OBJECT", "properties": {
        "action": {"type": "STRING", "description": "add | list | cancel"},
        "text": {"type": "STRING", "description": "For add: the mission, in full."},
        "when_type": {"type": "STRING", "description": "now | at | back (when the owner returns) | weekly | by (deadline)"},
        "time": {"type": "STRING", "description": "For at/weekly/by: e.g. 17:00 or 5pm."},
        "day": {"type": "STRING", "description": "For weekly: monday … sunday."},
        "priority": {"type": "INTEGER", "description": "1 low, 2 normal, 3 high."},
        "id": {"type": "STRING", "description": "For cancel."}}, "required": []},
    "tier": "core",
    "brief": "Delegate: missions queued for later or while you're away (at a time, weekly, by a deadline, when you're back).",
}


def run(parameters: dict, player=None, session_memory=None) -> str:
    try:
        from core import delegate as d
        p = parameters or {}
        a = str(p.get("action") or "add").lower()
        if a == "list":
            ms = d.missions(active_only=False)[-12:]
            return "\n".join(d.describe(m) for m in ms) or "No missions."
        if a == "cancel":
            return d.cancel(str(p.get("id") or ""))
        text = str(p.get("text") or "").strip()
        if len(text) < 4:
            return "What should I do while you're away?"
        when = {"type": str(p.get("when_type") or "now").lower()}
        if p.get("time"):
            when["time"] = str(p["time"])
        if p.get("day"):
            when["day"] = str(p["day"]).lower()
        m = d.add(text, when, int(p.get("priority") or 2))
        extra = ""
        try:
            from core import hive_notify
            if not hive_notify.enabled():
                extra = " (Phone notifications aren't set up yet: Hive → Home → Phone notifications.)"
        except Exception:
            pass
        return f"Mission queued: {d.describe(m)}. The PC stays awake while it's queued.{extra} Tell the owner briefly."
    except Exception as e:
        return f"delegate failed: {e}"
