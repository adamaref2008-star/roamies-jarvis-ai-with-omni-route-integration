"""
focus — a study session that protects itself, then reports how it went.
The engine is core/focus.py; it reads what the owner is doing from Sentinel.
"""
from __future__ import annotations

PLUGIN = {
    "name": "focus",
    "description": (
        "FOCUS mode for studying or deep work. 'start' (minutes, topic; prepare=true to also have "
        "Navigator set the PC up for it), 'stop' (ends it and gives the report), 'status', "
        "'break' (minutes), 'block' / 'unblock' (target: a site or app such as youtube, discord). "
        "ONLY block something after the owner has said yes to blocking it — never on your own. "
        "Blocked things are minimised, never closed."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {"type": "STRING", "description": "start | stop | status | break | block | unblock"},
            "minutes": {"type": "NUMBER", "description": "For start: session length (default 60). For break: 5."},
            "topic": {"type": "STRING", "description": "For start: what they're studying."},
            "target": {"type": "STRING", "description": "For block/unblock: the site or app."},
            "prepare": {"type": "BOOLEAN", "description": "For start: also set up the PC for studying."},
        },
        "required": [],
    },
    "tier": "core",
    "brief": "Focus sessions: track focused time, nudge off distractions, block on request, report.",
}


def run(parameters: dict, player=None, session_memory=None) -> str:
    try:
        from core import focus as f
        p = parameters or {}
        a = str(p.get("action") or "start").strip().lower()
        if a in ("stop", "end", "finish", "report"):
            return f.stop()
        if a == "status":
            return f.status()
        if a == "break":
            return f.take_break(float(p.get("minutes") or 5))
        if a == "block":
            return f.block(str(p.get("target") or ""))
        if a == "unblock":
            return f.unblock(str(p.get("target") or ""))
        try:
            from core import sentinel
            if not sentinel.state().get("on"):
                sentinel.set_on(True)
        except Exception:
            pass
        minutes = float(p.get("minutes") or 60)
        topic = str(p.get("topic") or "")
        out = f.start(player, minutes, topic)
        if out != "started":
            return out
        extra = ""
        if p.get("prepare") and player is not None and callable(getattr(player, "run_tool", None)):
            goal = ("Prepare the PC for a focused study session" + (f" on {topic}" if topic else "")
                    + ": open the relevant lecture or notes if they can be found, put the study window "
                      "and a notes window side by side, and minimise anything unrelated (do not close it).")
            extra = " " + str(player.run_tool("navigator", {"goal": goal}))[:200]
        return (f"Focus session started: {int(minutes)} minutes" + (f" on {topic}" if topic else "")
                + ". Tell the owner in one short sentence, in your manner." + extra)
    except Exception as e:
        return f"focus failed: {e}"
