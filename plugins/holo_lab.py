"""holo_lab — hand-tracked holograms and light strings (gui/holo_lab.py)."""
from __future__ import annotations

PLUGIN = {
    "name": "holo_lab",
    "description": (
        "Open the HOLO LAB: a camera window where the owner builds 3-D hologram models with their bare hands "
        "(mode 'build': pinch to create, move, stretch, spin, delete, save as .obj) or plays music on strings of "
        "light with their fingers (mode 'strings'). Use for 'open the holo lab', 'I want to make a hologram', "
        "'let me play the air strings / harp'. action 'close' shuts it and releases the camera."
    ),
    "parameters": {"type": "OBJECT", "properties": {
        "mode": {"type": "STRING", "description": "build (default) | strings"},
        "action": {"type": "STRING", "description": "open (default) | close"}}, "required": []},
    "tier": "core",
    "brief": "Holo Lab: build holograms with your hands, play light strings, using the camera.",
}


def run(parameters: dict, player=None, session_memory=None) -> str:
    p = parameters or {}
    fn = getattr(player, "open_holo", None)
    if not callable(fn):
        return "The Holo Lab needs the main window."
    if str(p.get("action") or "").lower() == "close":
        fn("close")
        return "Holo Lab closed; the camera is released."
    mode = "strings" if str(p.get("mode") or "").lower().startswith(("s", "m", "h")) else "build"
    fn(mode)
    return ("Holo Lab is open on the " + mode + " table. Tell the owner in one short line: "
            + ("sweep your fingers across the strings." if mode == "strings" else
               "pinch a shape at the top to pull it out, both hands to stretch it."))
