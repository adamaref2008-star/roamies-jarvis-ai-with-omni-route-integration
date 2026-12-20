"""
core/draw_router.py — "draw it" must always draw.

The voice model decides for itself which tool to call, and now and then it
describes a drawing instead of making one. This module recognises a drawing
request from its words, so it can be sent to the drawing tools directly:

  * typed commands (command bar, Ultron's bar, the Roamies ask bar, the
    screen-share box) go straight to the tool — no model in between, so it is
    also faster;
  * a spoken request the model did not act on is drawn anyway (main.py checks
    at the end of the turn).

match(text) -> (tool name, parameters) or None.
"""
from __future__ import annotations

import re

_LEAD = re.compile(r"^(?:(?:hey|ok|okay|yo)\s+)?(?:(?:jarvis|ultron)[\s,:.!-]*)?"
                   r"(?:(?:please|pls|can you|could you|would you|will you|go ahead and|now|"
                   r"quickly|quick|just|real quick|fast|briefly)[\s,]+)*", re.I)

# verbs that mean "put marks on my screen"
_SCREEN_VERBS = ("annotate", "highlight", "circle", "underline", "point at", "point to", "point out",
                 "mark ", "mark up", "show me where", "where is", "where's", "label ")
# verbs that mean "draw something" (cards, or marks if it is about the screen)
_DRAW_VERBS = ("draw", "sketch", "diagram", "make a diagram", "make a chart", "chart ", "graph ",
               "make a flowchart", "flowchart", "timeline of", "make a timeline", "mind map", "mindmap",
               "quiz me", "flash card", "flashcard", "make flash cards", "make flashcards",
               "make me flash cards", "make me flashcards", "test me on", "visualise", "visualize", "illustrate", "explain this on screen",
               "explain this screen", "explain my screen", "explain what's on my screen")
_SCREEN_WORDS = re.compile(r"\b(this|that|these|here|there|screen|page|window|code|button|error|"
                           r"tab|menu|app|site|website|line|field|box|setting)\b", re.I)
_FAST = re.compile(r"\b(quick|quickly|fast|just|real quick|briefly)\b", re.I)
_THOROUGH = re.compile(r"\b(thorough|thoroughly|in depth|in-depth|in detail|step by step|"
                       r"teach me|make me understand)\b", re.I)


def _core(text: str) -> str:
    t = " ".join(str(text or "").split())
    t = _LEAD.sub("", t).strip(" ,.!")
    return t


def match(text: str):
    t = _core(text)
    low = t.lower()
    full = " ".join(str(text or "").split()).lower()
    if not low or len(low) > 400:
        return None
    if low.startswith(("clear the drawing", "clear drawings", "clear the screen", "erase the drawing",
                       "remove the drawing", "stop drawing")):
        return "annotate_screen", {"mode": "clear"}
    if low in ("next", "next step"):
        return None                        # too short to be sure; the model handles it
    fast = bool(_FAST.search(full))
    thorough = bool(_THOROUGH.search(low)) and not fast
    if low.startswith(_SCREEN_VERBS):
        mode = "point" if low.startswith(("point", "show me where", "where")) else "explain"
        return "annotate_screen", {"mode": mode, "question": t, "fast": fast, "thorough": thorough}
    if low.startswith(_DRAW_VERBS):
        if low.startswith(("explain this", "explain my", "explain what")):
            return "annotate_screen", {"mode": "explain", "question": t, "fast": fast, "thorough": thorough}
        on_screen = bool(_SCREEN_WORDS.search(low))
        return "roamies", {"action": "draw", "request": t, "deep": thorough, "fast": fast,
                           "screen": on_screen}
    if low.startswith(("how do i", "how can i", "how to")) and _SCREEN_WORDS.search(low) and \
            re.search(r"\b(show|draw|on screen|here)\b", low):
        return "annotate_screen", {"mode": "walkthrough", "question": t, "fast": fast, "thorough": thorough}
    return None
