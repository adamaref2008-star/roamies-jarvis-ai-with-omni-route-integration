"""
sentinel — what the owner is doing, what they've studied, and whether to speak up.
The engine is core/sentinel.py (window titles and idle time only; nothing leaves the PC).
"""
from __future__ import annotations

import time

PLUGIN = {
    "name": "sentinel",
    "description": (
        "SENTINEL watches what the owner is working on (the active window's title and app, on this "
        "PC only) and offers help on its own. Actions: 'status' (what they're doing now), "
        "'studied' (topics they've covered, for how long, when, and whether they've been tested — "
        "use for 'what have I studied?', 'what haven't I revised?'), 'quizzed' (call right after "
        "you quiz or test them on a topic, with topic), 'quiet' (with minutes: no suggestions for a "
        "while), 'off' / 'on'."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {"type": "STRING", "description": "status | studied | quizzed | quiet | off | on"},
            "topic": {"type": "STRING", "description": "For quizzed: the topic they were tested on."},
            "minutes": {"type": "NUMBER", "description": "For quiet: how long, default 60."},
        },
        "required": [],
    },
    "tier": "core",
    "brief": "Sentinel: knows what the owner is studying or doing, and their study history.",
}


def run(parameters: dict, player=None, session_memory=None) -> str:
    try:
        from core import sentinel as s
        p = parameters or {}
        a = str(p.get("action") or "status").strip().lower()
        if a == "off":
            s.set_on(False)
            return "Sentinel is off: I won't watch or suggest anything until you turn it back on."
        if a == "on":
            s.set_on(True)
            return "Sentinel is on."
        if a == "quiet":
            m = float(p.get("minutes") or 60)
            s.quiet(m)
            return f"No suggestions for {int(m)} minutes."
        if a == "quizzed":
            s.mark_quizzed(str(p.get("topic") or ""))
            return "Noted: tested."
        if a in ("studied", "covered", "history", "topics"):
            rows = s.covered()
            if not rows:
                return "Sentinel hasn't seen any studying yet."
            now = time.time()
            out = []
            for topic, mins, last, quiz in rows[:20]:
                ago = int((now - last) // 86400) if last else None
                when = "today" if ago == 0 else (f"{ago} days ago" if ago is not None else "?")
                out.append(f"- {topic}: {mins} min, last {when}, "
                           + ("tested" if quiz else "never tested"))
            return "Topics studied (most recent first):\n" + "\n".join(out)
        st = s.state()
        line = s.situation_line()
        if not st.get("on"):
            return "Sentinel is off."
        return line or "Sentinel hasn't seen anything yet."
    except Exception as e:
        return f"sentinel failed: {e}"
