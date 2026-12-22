"""The Roamie dancing to music."""

PLUGIN = {
    "name": "roamie_dance",
    "description": (
        "The current assistant's Roamie (by the mouse) dances while music plays. action=on / off "
        "('stop dancing'). They only dance to music, not videos: use music ('that's a song, dance "
        "to it') or video ('that's not music') to correct what is playing now."
    ),
    "parameters": {"type": "OBJECT", "properties": {
        "action": {"type": "STRING", "description": "on | off | music | video"}}, "required": ["action"]},
    "tier": "core",
    "brief": "The Roamie dances to music; turn it on or off, or correct song/video.",
}


def run(parameters: dict, player=None, session_memory=None) -> str:
    from gui.dance_floor import save, teach
    action = str((parameters or {}).get("action") or "").lower()
    if action in ("on", "off"):
        save(on=action == "on")
        return "It'll dance when music plays." if action == "on" else "Dancing is off."
    if action in ("music", "video"):
        return teach(action)
    return "Say on, off, music or video."
