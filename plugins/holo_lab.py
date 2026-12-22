"""holo_lab — the Holo Lab (gui/holo_lab.py, experiences in holo/)."""
from __future__ import annotations

PLUGIN = {
    "name": "holo_lab",
    "description": (
        "The HOLO LAB: a camera window where the owner works with holograms using bare hands. Areas: Create "
        "(creator: grabbable multi-part holograms, built in robot, rocket, solar system, DNA; draw, solids), Music "
        "(laser harp, guitar, piano, drums, loop station), Science (globe, molecules, models), Energy (powers: orb, "
        "lightning, fire, shield, portal, black hole; particle lab), Control (air mouse, media buttons, volume and "
        "slides, symbol launcher), Games (chess, core keepers = tower defence, sky range = archery, comet guard = "
        "space, light paths = puzzle, rune duel = magic), Playground (physics, sand & water). Also: command mode "
        "(say 'initialize command mode': PC readings and Ultron status), theremin, beat maker, gears, symmetry, "
        "star core. Space has the solar system (add suns, planets, black holes; explode worlds; supernova). "
        "Energy has anime arena (hand-sign techniques, beam, spirit form, summon, imps to fight), surge (big anime-style powers) and elements can be mixed in pairs. Energy also has arcana (hand powers that move objects, and realms) and elements; "
        "Playground has god mode (everything in one shared physics world). action=realm (what: describe a new "
        "environment or a change to this one). action=world (what: ball|block|core|explode|float|gravity|"
        "freeze|slow|normal|clear) acts on the shared objects. Actions: open (mode = any of those names), create (what: "
        "design an interactive hologram of anything, e.g. 'a car engine'; for instruments open that instrument "
        "instead), save (keep the current creator hologram), load (what: a saved or built-in one), gesture (gesture: fist|swipe_left|swipe_right|two_fists|open_hold, does: "
        "activate|next_tool|previous_tool|next_experience|undo|none), calibrate, close. To add a brand new kind "
        "of experience, use evolution improve (new module in holo/)."
    ),
    "parameters": {"type": "OBJECT", "properties": {
        "action": {"type": "STRING", "description": "open (default) | create | save | load | realm | world | gesture | calibrate | close"},
        "mode": {"type": "STRING"}, "what": {"type": "STRING"},
        "gesture": {"type": "STRING"}, "does": {"type": "STRING"}}, "required": []},
    "tier": "core",
    "brief": "Holo Lab: hand-controlled holograms, instruments, science and play through the camera.",
}


def run(parameters: dict, player=None, session_memory=None) -> str:
    p = parameters or {}
    fn = getattr(player, "open_holo", None)
    if not callable(fn):
        return "The Holo Lab needs the main window."
    action = str(p.get("action") or "open").lower()
    if action == "close":
        fn("close")
        return "Holo Lab closed; the camera is released."
    if action == "save":
        fn("save:")
        return "Saved; the owner can ask for it by name."
    if action == "load":
        fn(f"saved:{str(p.get('what') or '')}")
        return "Opening it in the Holo Lab."
    if action == "realm":
        fn(f"realm:{str(p.get('what') or 'something new')}")
        return "Shaping the realm in the Holo Lab. One short line."
    if action == "world":
        fn(f"world:{str(p.get('what') or '')}")
        return "Done in the Holo Lab. One short line."
    if action == "calibrate":
        fn("calibrate:")
        return "Tell the owner to hold a comfortable pinch in front of the camera for three seconds, now."
    if action == "gesture":
        g, does = str(p.get("gesture") or "").lower(), str(p.get("does") or "").lower()
        fn(f"gesture:{g}={does}")
        return f"Set: {g} now does {does}. (Gestures: fist, swipe_left, swipe_right, two_fists, open_hold.)"
    if action == "create":
        what = str(p.get("what") or "").strip()
        if not what:
            return "What should I create?"
        low = what.lower()
        for word in ("guitar", "piano", "drums", "harp", "globe"):
            if word in low:
                fn(word)
                return f"The {word} is up in the Holo Lab. Say one short line about using it."
        fn(f"create:{what}")
        return (f"Designing a hologram of {what} in the Holo Lab (a simplified model made of grabbable parts; "
                "a film or game item gets an original design of that type). Tell the owner in one short line.")
    mode = str(p.get("mode") or "").strip()
    fn(mode)
    return f"Holo Lab open{' on ' + mode if mode else ''}. Say one short line."
