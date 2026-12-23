"""Shrink the assistant to a small text chat or a bubble, and bring it back."""

PLUGIN = {
    "name": "mini_mode",
    "description": (
        "Change the assistant's window size. Call for 'go small', 'mini mode', 'shrink', 'text mode' "
        "(mode=small: a little always-on-top chat box, replies in text only), 'go tiny' / 'bubble' "
        "(mode=bubble), 'come back', 'full size', 'go big' (mode=full). In the tiny window also: "
        "'talk out loud' (mode=speak_on), 'be quiet' / 'text only' (mode=speak_off), 'look at my "
        "screen' (mode=watch_on), 'stop looking' (mode=watch_off). While watching, never comment "
        "on the screen unless the user asks. For videos: 'stop saying stuff when I'm watching' or "
        "'just disappear' (mode=cheer_off), 'say enjoy watching again' (mode=cheer_on)."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {"mode": {"type": "STRING", "description": "small | bubble | full | speak_on | speak_off | watch_on | watch_off | cheer_on | cheer_off"}},
        "required": ["mode"],
    },
    "tier": "core",
    "brief": "Shrink to a small text chat or bubble, or go back to full size.",
}


def run(parameters: dict, player=None, session_memory=None) -> str:
    mode = str((parameters or {}).get("mode") or "small").strip().lower()
    mode = {"mini": "small", "chat": "small", "tiny": "bubble", "big": "full", "expand": "full"}.get(mode, mode)
    if mode in ("speak_on", "speak_off", "watch_on", "watch_off", "cheer_on", "cheer_off"):
        if player is None or not callable(getattr(player, "mini_option", None)):
            return "That needs the main window."
        key, state = mode.split("_")
        player.mini_option(key, state == "on")
        return "Done."
    if mode not in ("small", "bubble", "full"):
        return "Choose small, bubble or full."
    if player is None or not callable(getattr(player, "mini", None)):
        return "That needs the main window."
    player.mini(mode)
    return "Done."
