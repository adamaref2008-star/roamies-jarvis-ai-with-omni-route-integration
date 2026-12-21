"""council — specialist agents working one goal together (core/council.py)."""
from __future__ import annotations

PLUGIN = {
    "name": "council",
    "description": (
        "THE COUNCIL: for a big goal that needs several kinds of work — research, planning, design, "
        "building, doing things on the PC, checking — e.g. 'prepare a presentation about the brachial "
        "plexus', 'plan my revision for the histology exam', 'research and build me a tool for X'. "
        "A Commander splits it into tasks for specialist agents (scientist, strategist, architect, "
        "analyst, professor, navigator, forge, engineer) and an auditor checks the result. Runs in "
        "the background and reports when done. Actions: start (goal), status, cancel, resume, history. "
        "For a single simple job use the specific tool instead."
    ),
    "parameters": {"type": "OBJECT", "properties": {
        "action": {"type": "STRING", "description": "start | status | cancel | resume | history"},
        "goal": {"type": "STRING", "description": "For start: the goal in full."}}, "required": []},
    "behavior": "NON_BLOCKING",
    "tier": "core",
    "brief": "The Council: a Commander and specialist agents tackling a big goal together.",
}


def run(parameters: dict, player=None, session_memory=None) -> str:
    try:
        from core import council as c
        p = parameters or {}
        a = str(p.get("action") or "start").lower()
        if a == "status":
            return c.status()
        if a == "cancel":
            return c.cancel()
        if a == "resume":
            return c.resume(player)
        if a == "history":
            ms = c.missions(8)
            return "\n".join(f"- {m.get('title') or m['goal'][:60]}: {m.get('status')}" for m in ms) or "No missions yet."
        goal = str(p.get("goal") or "").strip()
        if len(goal) < 8:
            return "What should the council work on?"
        out = c.start(goal, player)
        if out != "started":
            return out
        return ("The council is assembling: the Commander is splitting the goal into tasks for the specialists, "
                "and the Auditor will check the result. Tell the owner in one sentence, in character; you'll "
                "report when it's done. They can watch it in the Command Center (council section).")
    except Exception as e:
        return f"council failed: {e}"
