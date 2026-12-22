"""The user's own voice shortcuts."""

PLUGIN = {
    "name": "shortcuts",
    "description": (
        "The user's OWN voice shortcuts: one phrase that does several things. action=create when "
        "they say 'when I say X, do ...' (name=the phrase, steps in order); action=run when they "
        "say a saved phrase; action=list; action=delete. Step kinds: open (an app name), url (a web "
        "address), timer (minutes), mini (small | bubble | full), say (a sentence)."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {"type": "STRING", "description": "create | run | list | delete"},
            "name": {"type": "STRING", "description": "The phrase, e.g. 'study time'."},
            "steps": {"type": "ARRAY", "description": "For create.", "items": {
                "type": "OBJECT",
                "properties": {"do": {"type": "STRING", "description": "open | url | timer | mini | say"},
                               "value": {"type": "STRING"}},
                "required": ["do", "value"]}},
        },
        "required": ["action"],
    },
    "tier": "core",
    "brief": "Make and run the user's own voice shortcuts.",
}


def run(parameters: dict, player=None, session_memory=None) -> str:
    from core import shortcuts
    p = parameters or {}
    action = str(p.get("action") or "list").lower()
    if action == "create":
        return shortcuts.create(p.get("name"), p.get("steps"))
    if action == "delete":
        return shortcuts.delete(p.get("name"))
    if action == "run":
        return shortcuts.run(p.get("name"), player) if player is not None else "That needs the main window."
    saved = shortcuts.everything()
    if not saved:
        return "No shortcuts yet. Say: when I say study time, open Notion and start a 25 minute timer."
    return "\n".join(f"{k}: " + ", ".join(f"{s['do']} {s['value']}" for s in v) for k, v in saved.items())
