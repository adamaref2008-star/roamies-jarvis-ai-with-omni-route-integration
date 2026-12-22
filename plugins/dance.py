"""The Roamies dancing to music."""

PLUGIN = {
    "name": "roamie_dance",
    "description": (
        "The Roamies dance on screen while music plays. action=on / off ('stop dancing'), "
        "everyone (all four dance) or solo (only the current assistant's Roamie). They only dance "
        "to music, not videos: use music ('that's a song, dance to it') or video ('that's not music') "
        "to correct what is playing now."
    ),
    "parameters": {"type": "OBJECT", "properties": {
        "action": {"type": "STRING", "description": "on | off | everyone | solo | music | video"}}, "required": ["action"]},
    "tier": "core",
    "brief": "Roamies dance to music: on, off, all four or just one.",
}


def run(parameters: dict, player=None, session_memory=None) -> str:
    from gui.dance_floor import save, teach
    action = str((parameters or {}).get("action") or "").lower()
    if action in ("on", "off"):
        save(on=action == "on")
        return "They'll dance when music plays." if action == "on" else "Dancing is off."
    if action in ("everyone", "solo"):
        save(everyone=action == "everyone", on=True)
        return "All four will dance." if action == "everyone" else "Just the one will dance."
    if action in ("music", "video"):
        return teach(action)
    return "Say on, off, everyone, solo, music or video."
