"""examiner — mock exams from the owner's lectures (core/study/examiner.py)."""
from __future__ import annotations

PLUGIN = {
    "name": "examiner",
    "description": (
        "EXAMINER: a mock exam from the owner's own lectures. 'start' (lecture and/or topic — or "
        "topic='weak' for an exam on their past mistakes; n questions, default 10; kinds: mcq, short, "
        "case (clinical scenarios), any mix; minutes; pressure=true for EXAM PRESSURE MODE: timed, "
        "focus on, no marks until the end). Then READ each question (and MCQ options) aloud, wait, "
        "and call 'answer' with said = their answer; it returns the marking (practice mode) and the "
        "next question. 'skip', 'status', 'stop' (ends and gives the report)."
    ),
    "parameters": {"type": "OBJECT", "properties": {
        "action": {"type": "STRING", "description": "start | answer | skip | status | stop"},
        "lecture": {"type": "STRING"},
        "topic": {"type": "STRING", "description": "A topic, or 'weak' for their weak areas."},
        "n": {"type": "INTEGER"},
        "kinds": {"type": "STRING", "description": "mcq, short, case — any mix (default all)."},
        "minutes": {"type": "NUMBER"},
        "pressure": {"type": "BOOLEAN"},
        "said": {"type": "STRING", "description": "For answer: the owner's answer (e.g. 'B', or their words)."}},
        "required": []},
    "behavior": "NON_BLOCKING",
    "tier": "core",
    "brief": "Examiner: timed mock exams (MCQ, short, clinical cases) with reports and weak-area follow-ups.",
}


def _q(c: dict) -> str:
    opts = (" Options: " + " | ".join(c["options"])) if c.get("options") else ""
    return f"Question {c['n']} of {c['of']} ({c['type']}): {c['stem']}{opts}"


def run(parameters: dict, player=None, session_memory=None) -> str:
    try:
        from core.study import examiner as ex
        p = parameters or {}
        a = str(p.get("action") or "start").lower()
        if a == "status":
            c = ex.current()
            return _q(c) if c else "No exam is running."
        if a in ("stop", "finish", "end"):
            return "[EXAM OVER] Give the result in two short sentences: " + ex.stop()
        if a in ("answer", "skip"):
            out = ex.skip() if a == "skip" else ex.answer(str(p.get("said") or ""))
            if out.get("error"):
                return out["error"]
            mark = ""
            if "verdict" in out:
                mark = (f"Q{out['n']}: {out['verdict'].upper()}. {out.get('feedback', '')} "
                        f"Answer: {out.get('correct', '')}. {out.get('explanation', '')} Tell them briefly. ")
            if out.get("finished"):
                return mark + "[EXAM OVER] Give the result in two short sentences: " + out["report"]
            return mark + "Then read: " + _q(out["next"])
        r = ex.create(player, str(p.get("lecture") or ""), str(p.get("topic") or ""), int(p.get("n") or 10),
                      str(p.get("kinds") or ""), float(p.get("minutes") or 0), bool(p.get("pressure")))
        if r != "ok":
            return r
        c = ex.current()
        mode = ("EXAM PRESSURE MODE: timed, no marks until the end, Sentinel quiet. Say it like an "
                "invigilator, then read" if c["pressure"] else "Practice mode. Read")
        return f"Exam ready ({c['of']} questions). {mode} the first question and wait: " + _q(c)
    except Exception as e:
        return f"examiner failed: {e}"
