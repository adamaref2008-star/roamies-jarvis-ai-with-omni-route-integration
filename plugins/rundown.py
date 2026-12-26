"""A spoken update on screen: the PC, study, reminders, what is running and what needs the user."""

PLUGIN = {
    "name": "rundown",
    "description": (
        "Show the animated update screen and read it aloud. Call for 'give me an update', 'give me a "
        "rundown', 'status report', 'brief me', 'give me my briefing', 'what's going on', 'catch me up'. NOT for updating the "
        "app itself ('install the update', 'check for updates': that is evolution). action=close shuts it."
    ),
    "parameters": {"type": "OBJECT",
                   "properties": {"action": {"type": "STRING", "description": "show (default) | close"}}},
    "tier": "core",
    "brief": "Animated spoken update: PC, study, reminders, what needs you.",
}


def run(parameters: dict, player=None, session_memory=None) -> str:
    action = str((parameters or {}).get("action") or "show").strip().lower()
    if player is None or not callable(getattr(player, "rundown", None)):
        return "That needs the main window."
    if action == "close":
        player.rundown(None)
        return "Done."
    try:
        from core import rundown
        data = rundown.gather()
    except Exception as e:
        return f"I couldn't put the update together: {e}"
    player.rundown(data)
    return "Say nothing at all: the update screen is reading it to them."
