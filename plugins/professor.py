"""professor — a tutor that teaches from the owner's own lectures (core/study/professor.py)."""
from __future__ import annotations

PLUGIN = {
    "name": "professor",
    "description": (
        "PROFESSOR: teach the owner a topic FROM THEIR OWN LECTURE. 'teach' (topic, lecture, style: "
        "socratic (default) | explain | oral for a viva-style oral exam) returns the lecture pages and "
        "how to teach — then teach in your own voice. 'simpler' (topic, level 0-4) when they didn't "
        "follow. 'teach_back' (topic, said = their own explanation, word for word) checks their "
        "explanation against the lecture: what's right, missing, misconceptions, and a guiding "
        "question — use for 'let me explain it to you', 'test my understanding'."
    ),
    "parameters": {"type": "OBJECT", "properties": {
        "action": {"type": "STRING", "description": "teach | simpler | teach_back"},
        "topic": {"type": "STRING"},
        "lecture": {"type": "STRING", "description": "Lecture name; empty = the one on screen."},
        "style": {"type": "STRING", "description": "socratic | explain | oral"},
        "level": {"type": "INTEGER", "description": "For simpler: 0 (expert) … 4 (child)."},
        "said": {"type": "STRING", "description": "For teach_back: the owner's explanation."}},
        "required": []},
    "tier": "core",
    "brief": "Professor: Socratic teaching, oral exams and teach-back from the owner's lectures.",
}


def run(parameters: dict, player=None, session_memory=None) -> str:
    try:
        from core.study import professor as pr
        p = parameters or {}
        a = str(p.get("action") or "teach").lower()
        topic = str(p.get("topic") or "")
        if a == "simpler":
            return pr.simpler(topic, int(p.get("level") if p.get("level") is not None else 3))
        if a in ("teach_back", "teachback", "check"):
            said = str(p.get("said") or "")
            if len(said) < 15:
                return (f"[TEACH-BACK] Ask the owner to explain '{topic}' in their own words, as if teaching "
                        "a classmate. Wait for the full explanation, then call professor with "
                        "action='teach_back' and said=<their words>.")
            r = pr.teach_back(topic, said, str(p.get("lecture") or ""))
            if r.get("error"):
                return r["error"]
            missing = "; ".join(m.get("point", "") for m in r.get("missing", []) if isinstance(m, dict))
            wrong = "; ".join(f"{m.get('wrong')} → {m.get('right')}" for m in r.get("misconceptions", [])
                              if isinstance(m, dict))
            return (f"[TEACH-BACK RESULT] Score {r.get('score')}/100. Right: {'; '.join(r.get('correct', []))[:400]}. "
                    f"Missing: {missing[:400] or 'nothing important'}. Misconceptions: {wrong[:400] or 'none'}. "
                    f"Say: {r.get('summary', '')} Praise what was right in one line; correct any misconception "
                    "plainly; then DON'T list what's missing — ask this guiding question and wait: "
                    f"{r.get('follow_up', '')} (The gaps are now Recall cards.)")
        return pr.lesson(topic, str(p.get("lecture") or ""), str(p.get("style") or "socratic").lower())
    except Exception as e:
        return f"professor failed: {e}"
