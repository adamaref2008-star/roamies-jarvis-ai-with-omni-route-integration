"""Open the reactor designs, or set one by name."""

PLUGIN = {
    "name": "reactors",
    "description": (
        "The reactor in the middle of the screen. Call for 'change your reactor', 'show me the reactor designs', "
        "'pick a new reactor' (action=open), or 'use the galaxy reactor' (action=set, design=galaxy). "
        "Designs: crystal, amber, jewel, embers, gyro, helix, vortex, galaxy, radar, liquid, tesseract, bloom, "
        "shards, equaliser, plasma, supernova, honeycomb, orrery, dotglobe, waves, runes, snowflake, phoenix, ambermind (the orange JARVIS hologram), bluemind (the blue Ultron one); design=original puts the usual screen back."
    ),
    "parameters": {"type": "OBJECT",
                   "properties": {"action": {"type": "STRING", "description": "open (default) | set"},
                                  "design": {"type": "STRING", "description": "for set"}}},
    "tier": "core",
    "brief": "Choose the reactor design on screen.",
}


def run(parameters: dict, player=None, session_memory=None) -> str:
    action = str((parameters or {}).get("action") or "open").strip().lower()
    design = str((parameters or {}).get("design") or "").strip().lower().replace("equalizer", "equaliser")
    if player is None or not callable(getattr(player, "reactor_picker", None)):
        return "That needs the main window."
    if action == "set" and design:
        from gui import reactors
        design = "" if design in ("original", "normal", "default") else design
        if design and design not in reactors.DESIGNS:
            return "No design by that name. The choices: " + ", ".join(reactors.DESIGNS) + "."
        from plugins.persona import who
        reactors.choose(who(), design)
        return "Changed."
    player.reactor_picker()
    return "The designs are on screen."
