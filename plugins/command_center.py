"""command_center — open the Command Center (gui/command_center.py)."""
from __future__ import annotations

PLUGIN = {
    "name": "command_center",
    "description": (
        "Open the COMMAND CENTER window: everything the assistant is doing in one place — systems, "
        "active operations, what needs the owner, Navigator's plan and actions, updates and The "
        "Engineer's proposals, study progress, safety and stored data, live activity. Use for 'show me "
        "what you're doing', 'open the command center', 'show my study progress' (section study), "
        "'show me your updates' (evolution), 'what did you do on my PC' (pc). Sections: overview, "
        "intelligence, companions, pc, evolution, study, security, activity."
    ),
    "parameters": {"type": "OBJECT", "properties": {
        "section": {"type": "STRING", "description": "Which section to open (default overview)."}},
        "required": []},
    "tier": "core",
    "brief": "Command Center: one window showing everything the assistant is doing.",
}

_ALIAS = {"pc": "pc control", "study": "study center", "updates": "evolution", "safety": "security",
          "log": "activity", "models": "intelligence", "apps": "workshop", "forge": "workshop",
          "agents": "council", "mission": "council"}


def run(parameters: dict, player=None, session_memory=None) -> str:
    try:
        sec = str((parameters or {}).get("section") or "overview").strip().lower()
        sec = _ALIAS.get(sec, sec)
        fn = getattr(player, "open_command_center", None)
        if not callable(fn):
            return "The Command Center needs the main window."
        fn(sec)
        return f"Command Center open at {sec}. Tell the owner in one short line."
    except Exception as e:
        return f"command_center failed: {e}"
