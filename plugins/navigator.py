"""
navigator — give the assistant a GOAL for the whole PC and it carries it out.

The engine is core/navigator.py: plan → act → observe → recover, saved after
every action, with an action log, a CONFIRM banner for anything risky, Esc×2 to
stop and the owner's own mouse to pause.
"""
from __future__ import annotations

PLUGIN = {
    "name": "navigator",
    "description": (
        "NAVIGATOR: operate the whole PC to reach a goal that takes several steps across apps, "
        "windows, files and the browser — e.g. 'prepare my PC for studying anatomy', 'find my "
        "lectures and sort them into folders by week', 'open my lecture and a notes document "
        "side by side', 'clean up my desktop'. It plans the steps, does them one by one, checks "
        "the screen after each and recovers from mistakes. Use pilot instead for a quick job "
        "inside ONE app ('click Save', 'add 12 and 30 in Calculator'). Actions: start (with "
        "goal), stop, status, resume (after a pause, a question, or a restart — pass the "
        "owner's answer in 'answer' if it asked one), log (what it did recently)."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {"type": "STRING", "description": "start (default) | stop | status | resume | log"},
            "goal": {"type": "STRING", "description": "For start: the goal in full, and what 'done' looks like."},
            "answer": {"type": "STRING", "description": "For resume: the owner's answer to Navigator's question."},
        },
        "required": [],
    },
    "behavior": "NON_BLOCKING",
    "tier": "core",
    "brief": "Navigator: give it a multi-step goal for the whole PC and it plans, acts, checks and recovers.",
}


def run(parameters: dict, player=None, session_memory=None) -> str:
    try:
        from core import navigator as nav
        p = parameters or {}
        action = str(p.get("action") or "start").strip().lower()
        if action in ("stop", "cancel", "abort"):
            return nav.stop()
        if action == "status":
            return nav.status()
        if action == "log":
            rows = nav.history(12)
            if not rows:
                return "Navigator has no actions logged yet."
            out = []
            for r in rows:
                if r.get("kind") == "action":
                    mv = r.get("move") or {}
                    what = mv.get("tool") or (mv.get("ui") or {}).get("do") or mv.get("do")
                    out.append(f"{r['t'][11:16]} {what}: {str(r.get('result', ''))[:80]}")
                elif r.get("kind") in ("start", "end", "plan", "replan", "approval"):
                    out.append(f"{r['t'][11:16]} {r['kind']}: "
                               f"{str(r.get('goal') or r.get('status') or r.get('why') or r.get('approved') or '')[:80]}")
            return "Recent Navigator actions:\n" + "\n".join(out[-12:])
        if player is None or not callable(getattr(player, "run_tool", None)):
            return "Navigator needs the main window."
        if action in ("resume", "continue", "answer"):
            return nav.resume(player, str(p.get("answer") or ""))
        goal = str(p.get("goal") or "").strip()
        if len(goal) < 4:
            return "What should Navigator get done on your PC?"
        out = nav.start(goal, player)
        if out == "Navigator engaged.":
            return ("Navigator engaged: it will plan this and work through it on your PC. Tell the "
                    "owner in one short sentence, and that Esc twice stops it and moving the mouse "
                    "pauses it.")
        return out
    except Exception as e:
        return f"navigator failed: {e}"
