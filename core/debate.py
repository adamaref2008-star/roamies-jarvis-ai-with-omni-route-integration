"""core/debate.py — the four assistants answer separately, and argue if they disagree."""
from __future__ import annotations

import re
import threading
import time

CAST = {
    "jarvis": ("JARVIS", "#3fd0ff", "calm, precise and dry; wants evidence and exact numbers"),
    "ultron": ("Ultron", "#ff3b3b", "blunt, sceptical and sarcastic; hunts for the flaw in everyone's answer"),
    "friday": ("Friday", "#ff9d2e", "quick, practical and cheeky; cares about what actually works"),
    "nova": ("EV", "#e45cff", "curious and upbeat; likes a simple comparison and a way to test it"),
}
COOLDOWN = 45.0
_last = -1e9

_OPINION = """You are {name}, an AI assistant who is {manner}. Answer the question honestly in at most
two short sentences, in your own original words. If you are unsure, say so. Never quote films or shows.
Question: {question}"""

_JUDGE = """Four assistants answered the same question separately.
Question: {question}
{answers}

Do any of them disagree on the SUBSTANCE (a different answer, not just different wording)?
Reply with JSON only:
{{"disagree": true or false,
 "turns": [{{"who": "jarvis|ultron|friday|nova", "say": "one short line"}}],
 "winner": "who turned out right: jarvis|ultron|friday|nova, or empty if nobody clearly did",
 "verdict": "one or two sentences: the best answer, saying plainly if it is still uncertain"}}
If they disagree, "turns" is a lively argument of 4 to 7 lines: each speaker in character, answering the
previous point, no insults about the user, and whoever is wrong concedes. Judge by facts, not by who is
loudest. If they agree, "turns" is empty. Characters: {manners}"""

_ASKING = re.compile(r"^(what|which|why|how|who|when|where|is|are|am|was|were|does|do|did|can|could|should|would|will)\b")
_COMMANDS = re.compile(r"^(can|could|would|will) you\b|^(do|how about you)\b.*\b(open|play|set|close|draw)\b")


def enabled() -> bool:
    from memory.config_manager import get_plugin_config
    return bool(get_plugin_config("debate").get("on", False))


def set_enabled(on: bool) -> None:
    from memory.config_manager import save_plugin_config
    save_plugin_config("debate", {"on": bool(on)})


def speaking() -> bool:
    from memory.config_manager import get_plugin_config
    return bool(get_plugin_config("debate").get("speak", False))


def set_speaking(on: bool) -> None:
    from memory.config_manager import save_plugin_config
    save_plugin_config("debate", {"speak": bool(on)})


def worth_it(said: str) -> bool:
    """A real question, not an order and not small talk."""
    t = " ".join(str(said or "").lower().split())
    t = re.sub(r"^(hey |ok |okay )?(jarvis|ultron|friday|ev)[, ]+", "", t)
    if len(t.split()) < 4 or _COMMANDS.search(t) or re.search(r"\b(my screen|my pc|your name|the time)\b", t):
        return False
    return bool(_ASKING.search(t)) or t.endswith("?")


def may_start(forced: bool) -> bool:
    global _last
    if not forced and time.monotonic() - _last < COOLDOWN:
        return False
    _last = time.monotonic()
    return True


def run(question: str, ask) -> dict | None:
    """ask(prompt) -> text. None when the models could not be reached."""
    answers: dict[str, str] = {}

    def opinion(key):
        name, _c, manner = CAST[key]
        try:
            answers[key] = " ".join(str(ask(_OPINION.format(name=name, manner=manner, question=question))).split())[:300]
        except Exception as e:
            print(f"[Debate] {name}: {e}")
    threads = [threading.Thread(target=opinion, args=(k,), daemon=True) for k in CAST]
    for t in threads:
        t.start()
    for t in threads:
        t.join(40)
    answers = {k: v for k, v in answers.items() if v}
    if len(answers) < 2:
        return None
    from core import gemini
    raw = ask(_JUDGE.format(question=question,
                            answers="\n".join(f"{k} ({CAST[k][0]}): {v}" for k, v in answers.items()),
                            manners="; ".join(f"{k}: {c[2]}" for k, c in CAST.items())))
    data = gemini.parse_json(raw, default=None)
    if not isinstance(data, dict):
        return None
    turns = [{"who": t["who"], "say": str(t["say"])[:240]} for t in data.get("turns") or []
             if isinstance(t, dict) and t.get("who") in CAST and t.get("say")][:7]
    return {"question": question, "answers": answers, "disagree": bool(data.get("disagree")) and bool(turns),
            "turns": turns, "verdict": str(data.get("verdict") or "")[:400],
            "winner": data.get("winner") if data.get("winner") in CAST else None}


def ask_model(prompt: str) -> str:
    from core import gemini
    return getattr(gemini.call(prompt, tier=gemini.FAST, timeout_ms=30_000), "text", "") or ""
