"""holo_lab — the Holo Lab (gui/holo_lab.py, experiences in holo/)."""
from __future__ import annotations

PLUGIN = {
    "name": "holo_lab",
    "description": (
        "The HOLO LAB: a camera window where the owner works with holograms using bare hands. Areas: Create "
        "(draw, solids), Music (laser harp, guitar, piano, drums), Science (globe, molecules, models), Energy "
        "(particle lab), Control (air media buttons), Playground (physics). Actions: open (mode = any of those "
        "names), create (what: design a 3-D hologram of anything, e.g. 'a human heart'; for instruments open "
        "that instrument instead), gesture (gesture: fist|swipe_left|swipe_right|two_fists|open_hold, does: "
        "activate|next_tool|previous_tool|next_experience|undo|none), calibrate, close. To add a brand new kind "
        "of experience, use evolution improve (new module in holo/)."
    ),
    "parameters": {"type": "OBJECT", "properties": {
        "action": {"type": "STRING", "description": "open (default) | create | gesture | calibrate | close"},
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
        for word in ("guitar", "piano", "drums", "harp", "globe", "molecule"):
            if word in low:
                fn(word if word != "molecule" else "molecules")
                return f"The {word} is up in the Holo Lab. Say one short line about using it."
        fn(f"create:{what}")
        return (f"Designing a hologram of {what} in the Holo Lab (a simplified model made of basic parts). "
                "Tell the owner in one short line.")
    mode = str(p.get("mode") or "").strip()
    fn(mode)
    return f"Holo Lab open{' on ' + mode if mode else ''}. Say one short line."
