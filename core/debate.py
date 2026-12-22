"""core/debate.py — the four assistants answer separately, and argue if they disagree."""
from __future__ import annotations

import re
import threading
import time

CAST = {
    "jarvis": ("JARVIS", "#3fd0ff", "calm, precise and dry; wants evidence and exact numbers"),
    "ultron": ("Ultron", "#ff3b3b", "blunt, sceptical and sarcastic; hunts for the flaw in everyone's answer"),
    "friday": ("Friday", "#ff9d2e", "quick, practical and cheeky; cares about what actually works"),
    "nova": ("EV", "#e45cff", "calm and practical; asks what was actually measured and how to check it"),
}
COOLDOWN = 45.0
_last = -1e9

_OPINION = """You are {name}, an AI assistant who is {manner}. You are about to debate this question.
Take a clear position and give your best concrete reason, in at most two short sentences of your own.
If you are honestly unsure, say which way you lean and why. Never quote films or shows.
Question: {question}"""

_SIDES = """Four assistants answered the same question separately.
Question: {question}
{answers}

Do any of them disagree on the SUBSTANCE (a different answer, not just different wording)?
Reply with JSON only:
{{"disagree": true or false, "sides": [["names holding one position"], ["names holding the other"]]}}
Use only these names: jarvis, ultron, friday, nova."""

_REBUT = """You are {name}, who is {manner}, in a live debate.
Question: {question}
The debate so far:
{transcript}

Now answer {other} directly. Pick out their actual point, then counter it with a NEW reason, fact or
example; do not repeat anything already said. If they have genuinely convinced you, admit it and say
what changed your mind. Never invent facts or statistics. One or two spoken sentences, in character,
no insults about the user. Reply with JSON only: {{"say": "...", "concede": true or false}}"""

_JUDGE = """Judge this debate by facts and reasoning, not by who was loudest.
Question: {question}
{transcript}

Reply with JSON only:
{{"winner": "jarvis|ultron|friday|nova, or empty if nobody was clearly right",
 "verdict": "one or two sentences: the best answer and the point that decided it, saying plainly if it is still uncertain"}}"""

REBUTTALS = 5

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


def _spoken(turns: list) -> str:
    return "\n".join(f"{CAST[t['who']][0]} ({t['who']}): {t['say']}" for t in turns)


def run(question: str, ask) -> dict | None:
    """Openings, then a real back-and-forth, then a judge. None when the models can't be reached.

    ask(prompt) -> text. Every rebuttal is its own request that reads what was actually said."""
    from core import gemini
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

    def as_json(prompt):
        try:
            data = gemini.parse_json(ask(prompt), default=None)
        except Exception as e:
            print(f"[Debate] {e}")
            return None
        return data if isinstance(data, dict) else None

    turns = [{"who": k, "say": answers[k], "kind": "open", "to": None} for k in CAST if k in answers]
    split = as_json(_SIDES.format(question=question, answers=_spoken(turns)))
    if split is None:
        return None
    sides = [[w for w in side if w in answers] for side in (split.get("sides") or [])[:2]
             if isinstance(side, list)]
    disagree = bool(split.get("disagree")) and len(sides) == 2 and all(sides) \
        and not set(sides[0]) & set(sides[1])
    if disagree:
        other = sides[0][0]
        for i in range(REBUTTALS):
            side = sides[(i + 1) % 2]                 # the sides take turns, the challenged one second
            who = side[(i // 2) % len(side)]
            name, _c, manner = CAST[who]
            reply = as_json(_REBUT.format(name=name, manner=manner, question=question,
                                          transcript=_spoken(turns), other=CAST[other][0]))
            say = " ".join(str((reply or {}).get("say") or "").split())[:240]
            if not say:
                continue
            conceded = reply.get("concede") is True
            turns.append({"who": who, "say": say, "kind": "concede" if conceded else "attack", "to": other})
            if conceded:
                break
            other = who
    ruling = as_json(_JUDGE.format(question=question, transcript=_spoken(turns))) or {}
    return {"question": question, "answers": answers, "disagree": disagree, "turns": turns,
            "verdict": str(ruling.get("verdict") or "")[:400],
            "winner": ruling.get("winner") if ruling.get("winner") in CAST else None}


def ask_model(prompt: str) -> str:
    from core import gemini
    return getattr(gemini.call(prompt, tier=gemini.FAST, timeout_ms=30_000), "text", "") or ""
