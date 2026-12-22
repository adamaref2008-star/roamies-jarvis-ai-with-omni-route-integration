"""Learning a language by voice."""

PLUGIN = {
    "name": "language_tutor",
    "description": (
        "Teach the user ANY language they choose. action=lesson (language, level "
        "beginner|intermediate|advanced) for 'teach me Japanese', 'next lesson'; practice "
        "(language) to get a review question; answer (card_id, said) to mark their reply; "
        "speak (language) for conversation practice; progress; open to show the learning window."
    ),
    "parameters": {"type": "OBJECT", "properties": {
        "action": {"type": "STRING", "description": "lesson | practice | answer | speak | progress | open"},
        "language": {"type": "STRING"}, "level": {"type": "STRING"},
        "card_id": {"type": "STRING"}, "said": {"type": "STRING"}}, "required": ["action"]},
    "tier": "core",
    "brief": "Language lessons, review questions and speaking practice in any language.",
}


def run(parameters: dict, player=None, session_memory=None) -> str:
    from core import tutor
    from core.study import recall
    p = parameters or {}
    action = str(p.get("action") or "").lower()
    language = tutor.tidy(p.get("language") or tutor.state().get("current"))
    show = getattr(player, "show_tutor", None)
    if action == "lesson":
        made = tutor.lesson(language, str(p.get("level") or "").lower())
        if made.get("error"):
            return made["error"]
        if callable(show):
            show()
        words = "; ".join(f"{w['word']} ({w['say']}) = {w['meaning']}" for w in made["words"])
        return (f"Teach {made['language']} lesson {made['number']}, '{made['title']}'. Words: {words}. Tip: "
                f"{made['tip']} Teach ONE word at a time: say it slowly and clearly, give the meaning, ask them "
                f"to repeat it, wait, and kindly correct their pronunciation. Finish with this: {made['practise']}")
    if action == "practice":
        card = tutor.next_card(language)
        if not card:
            return "No words yet. Offer a first lesson."
        return f"Ask exactly this and wait: {card['q']} (card_id {card['id']}; then call action=answer)."
    if action == "answer":
        result = recall.answer(str(p.get("card_id") or ""), str(p.get("said") or ""))
        if result.get("error"):
            return "I couldn't find that question."
        return f"{result['verdict']}: {result['feedback']} Correct answer: {result['answer']}. Then ask the next one."
    if action == "speak":
        return tutor.conversation_request(language) if language else "Which language?"
    if action == "open":
        if callable(show):
            show()
        return "The learning window is open."
    return tutor.progress()
