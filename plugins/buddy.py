"""
buddy — the Roamie buddy that rides beside your cursor (gui/roamie.py).

    "Show my buddy" / "follow my cursor"   -> action=show
    "Hide the buddy"                        -> action=hide

F8 toggles it, Ctrl+Shift+Space opens a box beside the cursor to type a question.
(The separate Roamies desktop app is still controlled by the `roamies` tool.)
"""
from __future__ import annotations

PLUGIN = {
    "name": "buddy",
    "description": (
        "Shows or hides the built-in Roamie BUDDY: a small orb that follows the "
        "mouse cursor in every app, shows the assistant's replies in a bubble and "
        "lets the user type a question beside the cursor (Ctrl+Shift+Space). "
        "action='show' for 'show my buddy', 'follow my cursor', 'come with me'; "
        "'hide' for 'hide the buddy', 'stop following my cursor'. Not for the "
        "separate Roamies app (use the roamies tool for that)."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {"action": {"type": "STRING", "description": "show (default) | hide"}},
        "required": [],
    },
    "tier": "extra",
    "brief": 'Show or hide the Roamies companion.'
}


def run(parameters: dict, player=None, session_memory=None) -> str:
    try:
        on = str((parameters or {}).get("action") or "show").lower() not in ("hide", "off", "stop")
        if player is None or not callable(getattr(player, "show_buddy", None)):
            return "The buddy needs the main window."
        player.show_buddy(on)
        return ("Right beside your cursor. Ctrl+Shift+Space to type to me there."
                if on else "Buddy hidden. F8 brings it back.")
    except Exception as e:
        return f"Buddy failed: {e}"
