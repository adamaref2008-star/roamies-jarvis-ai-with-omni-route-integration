"""core/tutor.py — learning a language: lessons, practice and progress.

Words go into the app's flashcards (core/study/recall), so they come back for review just
before they are forgotten.
"""
from __future__ import annotations

import json
import threading
from pathlib import Path

from core.study import recall

FILE = Path(__file__).resolve().parent.parent / "memory" / "tutor.json"
LEVELS = ("beginner", "intermediate", "advanced")
_lock = threading.Lock()

_LESSON = """Write one short {level} {language} lesson for an English speaker. Lesson number {number}.
Words already taught (do not repeat them): {known}
Reply with JSON only:
{{"title": "what the lesson is about", 
 "words": [{{"word": "in {language}, in its own script", "say": "how to pronounce it, spelled for an English reader",
            "meaning": "in English"}}],
 "tip": "one grammar or culture point in two sentences",
 "practise": "one little situation to act out using these words"}}
Give 6 to 8 useful everyday words or short phrases. Only real, correct {language}. If "{language}" is
not a language you know, reply {{"words": []}}."""


def state() -> dict:
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except Exception:
        return {"current": "", "languages": {}}


def _save(data: dict) -> None:
    FILE.parent.mkdir(parents=True, exist_ok=True)
    FILE.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def topic(language: str) -> str:
    return f"Language: {language}"


def tidy(language: str) -> str:
    return " ".join(str(language or "").split())[:40].title()


def lesson(language: str, level: str = "", ask=None) -> dict:
    """A new lesson, saved. {"error": ...} when it can't be made."""
    from core import gemini
    data = state()
    language = tidy(language or data.get("current"))
    if not language:
        return {"error": "Which language would you like to learn?"}
    mine = data["languages"].get(language, {"level": "beginner", "lessons": 0, "words": []})
    if level in LEVELS:
        mine["level"] = level
    prompt = _LESSON.format(level=mine["level"], language=language, number=mine["lessons"] + 1,
                            known=", ".join(mine["words"][-120:]) or "none yet")
    try:
        raw = ask(prompt) if ask else getattr(gemini.call(prompt, tier=gemini.FAST, timeout_ms=40_000), "text", "")
        made = gemini.parse_json(raw or "", default=None)
    except Exception as e:
        return {"error": f"I couldn't reach the AI to write the lesson: {str(e)[:120]}"}
    words = [{k: str(w.get(k) or "")[:120] for k in ("word", "say", "meaning")}
             for w in (made or {}).get("words", []) if isinstance(w, dict) and w.get("word") and w.get("meaning")][:8]
    if not words:
        return {"error": f"I couldn't make a lesson for '{language}'. Check the language name."}
    for w in words:
        recall.add_card(f"{language}: what does “{w['word']}” mean?", w["meaning"], topic(language), "tutor")
        recall.add_card(f"How do you say “{w['meaning']}” in {language}?", w["word"], topic(language), "tutor")
    with _lock:
        data = state()
        mine["lessons"] += 1
        mine["words"] = (mine["words"] + [w["word"] for w in words])[-600:]
        mine["last"] = {"title": str(made.get("title") or "")[:120], "words": words,
                        "tip": str(made.get("tip") or "")[:400], "practise": str(made.get("practise") or "")[:300]}
        data["languages"][language] = mine
        data["current"] = language
        _save(data)
    return {"language": language, "level": mine["level"], "number": mine["lessons"], **mine["last"]}


def next_card(language: str = "") -> dict | None:
    language = tidy(language or state().get("current"))
    cards = recall.upcoming(topic(language), 1) if language else []
    return cards[0] if cards else None


def progress() -> str:
    data = state()
    if not data["languages"]:
        return "No language started yet."
    lines = []
    for name, mine in data["languages"].items():
        waiting = len(recall.due(topic(name), 500))
        lines.append(f"{name} ({mine['level']}): {mine['lessons']} lessons, {len(mine['words'])} words, "
                     f"{waiting} ready to review.")
    return "\n".join(lines)


def conversation_request(language: str) -> str:
    """What to tell the assistant to start spoken practice."""
    mine = state()["languages"].get(language, {})
    words = ", ".join(mine.get("words", [])[-24:])
    return (f"Let's practise speaking {language}. Talk with me in simple {language} at {mine.get('level', 'beginner')} "
            f"level, one short sentence at a time, and wait for my answer. After each answer, correct my mistakes "
            f"gently in English, then carry on. Use words I've learned where you can: {words or 'basic greetings'}. "
            "Stop when I say stop.")
