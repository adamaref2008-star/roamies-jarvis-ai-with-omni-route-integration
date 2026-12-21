"""recall — flashcards, spaced repetition and mastery (core/study/recall.py)."""
from __future__ import annotations

PLUGIN = {
    "name": "recall",
    "description": (
        "RECALL: the owner's flashcards and what they've truly mastered. 'make_cards' (lecture and/or "
        "topic, n) writes cards from their own lecture. 'quiz' (topic optional) starts a spoken review: "
        "it returns the next card's question — ASK it, wait for their answer, then call 'answer' with "
        "card_id and their words; it marks it, schedules the card and returns the next question. "
        "'mastery' gives the table (Mastered / Needs revision / Weak / Read, not tested). 'weak' lists "
        "weak topics. Use for 'quiz me', 'flash cards on…', 'what do I need to revise?'."
    ),
    "parameters": {"type": "OBJECT", "properties": {
        "action": {"type": "STRING", "description": "make_cards | quiz | answer | mastery | weak"},
        "lecture": {"type": "STRING", "description": "Lecture name (or empty for the one on screen)."},
        "topic": {"type": "STRING"},
        "n": {"type": "INTEGER", "description": "How many cards to make (default 15)."},
        "card_id": {"type": "STRING", "description": "For answer."},
        "said": {"type": "STRING", "description": "For answer: what the owner answered, word for word."}},
        "required": []},
    "tier": "core",
    "brief": "Recall: flashcards from lectures, spaced repetition, mastery from real answers.",
}


def _ask(c: dict, left: int) -> str:
    return (f"NEXT CARD card_id={c['id']} ({c['topic']}{', a weak spot' if c.get('weak') else ''}; "
            f"{left} more due after this). Ask exactly this, then wait: {c['q']}")


def _show(player, c: dict, extra: str = "") -> None:
    fn = getattr(player, "show_content", None)
    if callable(fn):
        try:
            fn("RECALL", f"{c['topic']}\n\n{c['q']}" + (f"\n\n{extra}" if extra else ""))
        except Exception:
            pass


def run(parameters: dict, player=None, session_memory=None) -> str:
    try:
        from core.study import recall as r
        p = parameters or {}
        a = str(p.get("action") or "quiz").lower()
        topic = str(p.get("topic") or "")
        if a in ("make", "make_cards", "cards", "flashcards"):
            out = r.make_cards(str(p.get("lecture") or ""), topic, int(p.get("n") or 15))
            if out.get("error"):
                return out["error"]
            return (f"Made {out['made']} cards on {out['topic']} from {', '.join(out['sources'][:2])}. "
                    "Offer to start a quiz on them now.")
        if a == "mastery":
            return "Mastery by topic (status comes from answers, not reading):\n" + r.table()
        if a == "weak":
            w = r.weak_topics(8)
            return ("Weak or slipping: " + ", ".join(w)) if w else "No weak topics on record."
        if a == "answer":
            res = r.answer(str(p.get("card_id") or ""), str(p.get("said") or ""))
            if res.get("error"):
                return res["error"] + ". Call recall with action='quiz' to get a card."
            nxt = r.upcoming(res["topic"] if not topic else topic, 2)
            nxt = [c for c in nxt if c["id"] != p.get("card_id")]
            verdict = {"right": "RIGHT", "partial": "PARTLY RIGHT", "wrong": "WRONG"}[res["verdict"]]
            line = (f"{verdict}. {res['feedback']} Correct answer: {res['answer']}. Next review in "
                    f"{res['next_in_days']} days. Tell them briefly (warm, not wordy).")
            if nxt:
                _show(player, nxt[0])
                return line + " Then: " + _ask(nxt[0], len(r.due(topic)) - 1)
            return line + " That's all the cards due — offer the mastery table or a mock exam."
        # quiz
        cards = r.upcoming(topic, 20)
        if not cards:
            if topic or p.get("lecture"):
                made = r.make_cards(str(p.get("lecture") or ""), topic, 12)
                if made.get("made"):
                    cards = r.upcoming(made["topic"], 20)
            if not cards:
                return ("There are no cards yet" + (f" on {topic}" if topic else "") +
                        ". Make some from a lecture first (recall make_cards).")
        _show(player, cards[0])
        return "Quiz on. " + _ask(cards[0], len(cards) - 1)
    except Exception as e:
        return f"recall failed: {e}"
