"""core/screennotes.py — "read my screen": what is on it, explained as a diagram and a few plain lines."""
from __future__ import annotations

import re
import time

_ASKED = re.compile(r"\b(read|explain|take notes (on|of)|make notes (on|of|from)|notes (on|of|from))\b"
                    r"[^.?!]{0,30}\b(my|the|this)\s+screen\b|\bread\b[^.?!]{0,30}\bon (my|the) screen\b", re.I)

_PROMPT = """Explain what is on {what} to a student, as study notes, in your own words (do not copy
sentences from it). Reply with JSON only, in this order:
{{"title": "2-5 words", "kind": "mindmap" or "flow",
  "nodes": [{{"id": "a", "text": "max 7 words", "parent": "id of the node above, or empty"}}],
  "explain": ["3 to 5 short, clear sentences that explain it"]}}
The first node is the topic. Use "flow" only for steps in order. At most 16 nodes. Explain the content the
person is looking at, not the window's buttons or menus."""


def asked(text: str) -> bool:
    """Did they ask for their screen to be read into notes?"""
    return bool(_ASKED.search(str(text or "")))


def grab():
    """A picture of the screen the person is working on."""
    from core import frontwin, screenview
    try:
        if frontwin.focus_user_window():          # not our own window
            time.sleep(0.2)
    except Exception:
        pass
    view = screenview.look(budget_s=0.5)
    img, _mon, _k = screenview.capture(screenview.monitor_rect(view))
    img = img.convert("RGB")
    if img.width > 1400:
        img = img.resize((1400, int(img.height * 1400 / img.width)))
    return img


def explain(image=None, text: str = "", show=None, ask=None) -> dict:
    """Notes about a picture or some text. show(map) is called as the boxes are written."""
    from core import beatstream, gemini
    from core.livenotes import tree
    prompt = _PROMPT.format(what="this screen" if image is not None else "the text below")
    if text:
        prompt += "\n\nTEXT:\n" + text[:6000]
    contents = prompt if image is None else [prompt, image]
    reply = ""
    key = gemini.api_key() if ask is None else ""
    if key and not gemini._provider_first():       # boxes appear while it is still writing
        split, nodes = beatstream.Splitter("nodes"), []
        models = [m for m in gemini.usable_rungs(gemini._LADDERS[gemini.FAST]) if str(m).startswith("gemini-")][:2]
        try:
            for piece in beatstream.stream(prompt, image, models, key, timeout_ms=30_000):
                reply += piece
                new = split.feed(piece)
                nodes += new
                if new and show and tree(nodes):
                    show({"title": "Reading…", "kind": "mindmap", "nodes": tree(nodes)})
        except Exception as e:
            print(f"[ScreenNotes] live reply stopped: {e}")
            reply = ""
    data = gemini.parse_json(reply, default=None)
    if not isinstance(data, dict):
        if ask is None:
            def ask(c):
                r = gemini.call(c, tier=gemini.FAST, timeout_ms=45_000, vision=image is not None)
                return getattr(r, "text", "") or ""
        data = gemini.parse_json(ask(contents), default=None)
    nodes = tree(data.get("nodes")) if isinstance(data, dict) else []
    if not nodes:
        raise RuntimeError("I couldn't make notes from that. Try again.")
    return {"title": str(data.get("title") or "Notes")[:60], "kind": "flow" if data.get("kind") == "flow" else "mindmap",
            "nodes": nodes, "explain": [" ".join(str(x).split())[:240] for x in (data.get("explain") or [])][:5]}
