"""JARVIS, Ultron, Friday and EV arguing it out."""

PLUGIN = {
    "name": "debate",
    "description": (
        "The four assistants (JARVIS, Ultron, Friday, EV) answer and argue on screen. action=on / off "
        "when the user says 'let them argue' / 'stop arguing' (on = they argue by themselves when "
        "they disagree about a question). action=voices_on / voices_off for 'let them talk out loud' / "
        "'argue silently'. action=ask with question for 'what do you all think', "
        "'debate this', 'argue about X': shows all of them right away."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {"action": {"type": "STRING", "description": "on | off | voices_on | voices_off | ask"},
                       "question": {"type": "STRING"}},
        "required": ["action"],
    },
    "tier": "core",
    "brief": "The assistants debate a question on screen; can be switched on or off.",
}


def run(parameters: dict, player=None, session_memory=None) -> str:
    from core import debate
    p = parameters or {}
    action = str(p.get("action") or "").lower()
    if action in ("voices_on", "voices_off"):
        debate.set_speaking(action == "voices_on")
        return "They'll speak their lines." if action == "voices_on" else "They'll argue in text only."
    if action in ("on", "off"):
        debate.set_enabled(action == "on")
        if player is not None:
            player.debate_changed()
        return f"Arguing is {action}."
    question = str(p.get("question") or "").strip()
    if not question:
        return "What should they debate?"
    if player is None:
        return "That needs the main window."
    player.debate(question, True)
    return "The debate takes a few seconds to prepare. Say only: let's hear them out."
