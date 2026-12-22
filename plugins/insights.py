"""Where the user's time went."""

PLUGIN = {
    "name": "insights",
    "description": (
        "Personal productivity report from activity on this PC. Call for 'how was my day', 'where "
        "did my time go', 'my stats', 'how focused was I' (action=today) or 'this week' "
        "(action=week). action=off / on stops or resumes tracking; action=forget erases it."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {"action": {"type": "STRING", "description": "today | week | on | off | forget"}},
        "required": [],
    },
    "tier": "core",
    "brief": "Report where the time went: apps, focus stretches, distractions.",
}


def run(parameters: dict, player=None, session_memory=None) -> str:
    from core import insights
    action = str((parameters or {}).get("action") or "today").lower()
    if action in ("on", "off"):
        insights.set_enabled(action == "on")
        return f"Activity tracking is {action}."
    if action == "forget":
        insights.forget()
        return "I've erased the activity history."
    text = insights.report(7 if action == "week" else 1)
    if player is not None:
        try:
            player.show_content("Your week" if action == "week" else "Your day", text)
        except Exception:
            pass
    return "It's on screen. Summarise it for the user in two friendly sentences:\n" + text
