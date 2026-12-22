"""Shrink the assistant to a small text chat or a bubble, and bring it back."""

PLUGIN = {
    "name": "mini_mode",
    "description": (
        "Change the assistant's window size. Call for 'go small', 'mini mode', 'shrink', 'text mode' "
        "(mode=small: a little always-on-top chat box, replies in text only), 'go tiny' / 'bubble' "
        "(mode=bubble), 'come back', 'full size', 'go big' (mode=full)."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {"mode": {"type": "STRING", "description": "small | bubble | full"}},
        "required": ["mode"],
    },
    "tier": "core",
    "brief": "Shrink to a small text chat or bubble, or go back to full size.",
}


def run(parameters: dict, player=None, session_memory=None) -> str:
    mode = str((parameters or {}).get("mode") or "small").strip().lower()
    mode = {"mini": "small", "chat": "small", "tiny": "bubble", "big": "full", "expand": "full"}.get(mode, mode)
    if mode not in ("small", "bubble", "full"):
        return "Choose small, bubble or full."
    if player is None or not callable(getattr(player, "mini", None)):
        return "That needs the main window."
    player.mini(mode)
    return "Done."
