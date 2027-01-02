"""What do we know about …? — the spoken file on any subject, with cards, pictures and a clip."""

PLUGIN = {
    "name": "dossier",
    "description": (
        "Open the big animated file on a person, character, place, thing, event or idea: cards, pictures and a clip "
        "fly in while it is read aloud. ALWAYS call it for 'what do we know about X', 'who is X', 'tell me about X', "
        "'brief me on X', 'pull up everything on X', and when the user picks one of the directions you offered after a "
        "file ('the villains', 'the films'): then pass the full subject, such as 'the villains of Batman'. Say nothing "
        "before calling it. NOT for the user's own PC, files, day or reminders (rundown), what is on screen, or quick "
        "sums. action=close when they say 'that'll be all', 'close it' or 'clear the screen'."
    ),
    "parameters": {"type": "OBJECT",
                   "properties": {"topic": {"type": "STRING", "description": "The subject, complete on its own."},
                                  "question": {"type": "STRING", "description": "The user's question, word for word."},
                                  "action": {"type": "STRING", "description": "show (default) | close"}}},
    "tier": "core",
    "brief": "Animated spoken file on any subject: cards, pictures, a clip.",
}


def run(parameters: dict, player=None, session_memory=None) -> str:
    import time

    from core import dossier
    parameters = parameters or {}
    show = getattr(player, "dossier", None)
    if not callable(show):
        return "That needs the main window."
    dossier.last_call = time.monotonic()
    if str(parameters.get("action") or "").strip().lower() == "close":
        show({"close": True})
        return "The screen is clear. At most two words, such as 'Of course.'"
    topic = " ".join(str(parameters.get("topic") or "").split())[:160]
    if not topic:
        return "Ask what it should be about."
    if not dossier.begin(topic):
        return "Say nothing at all: this is already on the screen and being read out."
    question = " ".join(str(parameters.get("question") or "").split())[:160] or f"What do we know about {topic}?"
    show({"think": question})
    try:
        from plugins.persona import who
        me = who()
        data = dossier.gather(topic, me, {"nova": "EV"}.get(me, me.upper()))
    except Exception as e:
        print(f"[Dossier] {type(e).__name__}: {e}")
        data = None
    if not data:
        dossier.end(topic)
        show({"close": True})
        return "The file could not be put together. Answer the question yourself in two or three sentences."
    data["question"], data["topic"] = question, topic
    dossier.stamp(data)
    show({"show": data})
    dossier.fetch_media(data, show)
    told = " ".join(b["say"] for b in dossier.beats(data))
    return ("Say nothing at all now: the screen is reading this to them itself. For your own memory it says: "
            f"{told} If they pick a direction, call dossier again with the full subject.")
