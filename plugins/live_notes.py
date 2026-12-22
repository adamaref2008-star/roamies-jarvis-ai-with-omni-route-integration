"""Visual notes that grow while the user explains something."""

PLUGIN = {
    "name": "live_notes",
    "description": (
        "The USER explains a topic and a mind map or flowchart is drawn on their screen from their words. action=start "
        "(topic) for 'let me explain ...', 'take notes while I explain'; check for 'check me' / "
        "'what did I miss'; stop for 'stop the notes'; save."
    ),
    "parameters": {"type": "OBJECT", "properties": {
        "action": {"type": "STRING", "description": "start | check | stop | save"},
        "topic": {"type": "STRING"}}, "required": ["action"]},
    "tier": "core",
    "brief": "Live diagram while the user explains; checks what they missed.",
}


def run(parameters: dict, player=None, session_memory=None) -> str:
    p = parameters or {}
    action = str(p.get("action") or "start").lower()
    if player is None or not callable(getattr(player, "live_notes", None)):
        return "Live notes need the main window."
    player.live_notes(action, str(p.get("topic") or ""))
    if action == "start":
        return ("The notes are being drawn on their screen. Say only 'Go ahead'. While they explain, do NOT teach, "
                "correct or summarise: answer each pause with at most 'mm-hm', until they ask you to check or stop.")
    if action == "check":
        return "The corrections are appearing on screen. Say one short encouraging sentence."
    return "Done."
