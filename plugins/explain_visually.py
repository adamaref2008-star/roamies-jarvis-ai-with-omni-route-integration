"""
explain_visually — JARVIS explains a topic with floating cards on the screen.

Say "explain black holes visually", "show me how a bill becomes law" or "draw me
how DNA works" and, while JARVIS talks, cards appear at the edge of the screen:
a caption bubble, a timeline (when the subject is a sequence), a photo, and a
slowly turning wireframe sketch. Close them with the X on each card, CLOSE ALL,
or by saying "close the explanation".

Files involved
    plugins/explain_visually.py   this file — decides WHAT to show
    gui/explain.py                the cards themselves (Qt thread only)
    ui.py / gui/window.py         JarvisUI.show_explanation() hands over safely

Rules from AGENTS.md followed here: no Qt in this file, run() returns at once,
every model call goes through core.gemini, and every failure is a sentence.
"""
from __future__ import annotations

import os
import re
import tempfile
import threading

PLUGIN = {
    "name": "explain_visually",
    "description": (
        "Explain a topic with visual cards on the screen while you speak: a "
        "caption, a timeline, a photo and a turning 3D sketch. Use when the "
        "user asks to explain, show, visualize or illustrate something "
        "('explain black holes visually', 'show me how photosynthesis works', "
        "'draw how an engine works'). Also use with action='close' when the "
        "user says 'close the explanation', 'clear the cards' or 'hide "
        "that'. Do NOT use for a quiz (use the quiz tool), for playing a "
        "video (video_player) or for a plain web lookup (web_search). After "
        "calling it, give a short spoken explanation in your own words — the "
        "cards show the same idea in writing."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "topic": {
                "type": "STRING",
                "description": "What to explain, in the user's own words.",
            },
            "action": {
                "type": "STRING",
                "description": "'show' (default) or 'close' to clear the cards.",
            },
        },
        "required": [],
    },
}

_SHAPES = ("sphere", "torus", "cube", "pyramid", "helix", "disk")

_PROMPT = """You are preparing small on-screen cards that explain a topic.
Topic: {topic}

Reply with ONLY a JSON object, no other text, with these keys:
  "title":       the topic in 1-3 words
  "caption":     a plain, accurate explanation in at most 2 sentences (under 230 characters)
  "timeline":    a list of 0 to 5 steps ONLY if the topic is a sequence, a history or a process,
                 each {{"label": "max 14 characters", "note": "max 30 characters"}}; otherwise []
  "photo_query": the title of the Wikipedia article whose lead picture best shows the topic, or ""
  "shape":       the 3-D shape that best suggests the topic, one of
                 sphere, torus, cube, pyramid, helix, disk — or "" if none fits
  "shape_label": 1-3 words naming what the shape stands for

Write every text value in the same language as the topic above."""


def _send(player, spec: dict) -> bool:
    """Hand a spec to the Qt thread. Uses JarvisUI.show_explanation when the
    patched ui.py is installed, and reaches the window's signal directly when
    only gui/window.py was updated. False when neither exists."""
    fn = getattr(player, "show_explanation", None)
    if callable(fn):
        fn(spec)
        return True
    sig = getattr(getattr(player, "_win", None), "_explain_sig", None)
    if sig is not None:
        sig.emit(dict(spec))
        return True
    return False


def _clip(v, n: int) -> str:
    return " ".join(str(v or "").split())[:n]


def _clean_spec(data) -> dict | None:
    if not isinstance(data, dict):
        return None
    tl = []
    for it in (data.get("timeline") or [])[:5]:
        if isinstance(it, dict) and str(it.get("label", "")).strip():
            tl.append({"label": _clip(it.get("label"), 18),
                       "note": _clip(it.get("note"), 34)})
    shape = str(data.get("shape") or "").strip().lower()
    return {
        "title": _clip(data.get("title"), 28),
        "caption": _clip(data.get("caption"), 260),
        "timeline": tl if len(tl) >= 2 else [],
        "photo_query": _clip(data.get("photo_query"), 80),
        "shape": shape if shape in _SHAPES else "",
        "shape_label": _clip(data.get("shape_label"), 28),
    }


def _fetch_photo(query: str) -> str:
    """Download the lead picture of the best-matching Wikipedia article to a
    temp file and return its path, or '' for any problem — a card without a
    photo is fine, a plugin that hangs or raises is not."""
    if not query:
        return ""
    try:
        import requests
        headers = {"User-Agent": "JARVIS-explain/1.0 (desktop assistant)"}
        r = requests.get(
            "https://en.wikipedia.org/w/api.php",
            params={"action": "query", "generator": "search",
                    "gsrsearch": query, "gsrlimit": 1, "prop": "pageimages",
                    "piprop": "thumbnail", "pithumbsize": 640,
                    "format": "json", "formatversion": 2},
            headers=headers, timeout=6)
        pages = (r.json().get("query") or {}).get("pages") or []
        url = ((pages[0].get("thumbnail") or {}).get("source")) if pages else ""
        if not url:
            return ""
        img = requests.get(url, headers=headers, timeout=8)
        if img.status_code != 200 or len(img.content) < 500:
            return ""
        ext = ".png" if url.lower().split("?")[0].endswith(".png") else ".jpg"
        fd, path = tempfile.mkstemp(prefix="jarvis_explain_", suffix=ext)
        with os.fdopen(fd, "wb") as f:
            f.write(img.content)
        return path
    except Exception as e:
        print(f"[explain_visually] photo skipped: {type(e).__name__}: {e}")
        return ""


def _build_and_show(topic: str, player) -> None:
    """Runs on its own thread: model call, photo download, then hand the
    finished spec to the Qt thread through the player."""
    try:
        from core import gemini
        data = gemini.as_json(_PROMPT.format(topic=topic),
                              tier=gemini.FAST, timeout_ms=20_000)
        spec = _clean_spec(data)
        if not spec or not spec["caption"]:
            # Fall back to a plain one-line explanation so something appears.
            line = gemini.text(
                f"Explain in at most 2 short sentences, in the language of "
                f"this request: {topic}", tier=gemini.FAST, timeout_ms=15_000)
            if not line:
                player.write_log("JARVIS: Could not build an explanation just now.")
                return
            spec = {"title": _clip(topic, 28), "caption": _clip(line, 260)}
        spec["photo_path"] = _fetch_photo(spec.pop("photo_query", ""))
        spec["photo_caption"] = spec.get("title", "")
        if not _send(player, spec):
            player.write_log("JARVIS: explain_visually needs the updated gui/window.py.")
    except Exception as e:
        try:
            player.write_log(f"JARVIS: explain_visually failed: {e}")
        except Exception:
            pass


def run(parameters: dict, player=None, session_memory=None) -> str:
    try:
        action = str(parameters.get("action") or "show").strip().lower()
        topic = _clip(parameters.get("topic"), 200)

        if player is None:
            return "Sir, I have no screen to put the explanation on."

        if action in ("close", "hide", "clear"):
            if not _send(player, {"close": True}):
                return ("Sir, the explanation cards are not installed: "
                        "gui/window.py is still the old version.")
            return "Cleared."

        if not (callable(getattr(player, "show_explanation", None))
                or hasattr(getattr(player, "_win", None), "_explain_sig")):
            return ("Sir, the explanation cards are not installed: "
                    "gui/window.py is still the old version.")

        if not topic:
            return "Sir, what should I explain?"

        threading.Thread(target=_build_and_show, args=(topic, player),
                         daemon=True).start()
        return (f"Putting a visual explanation of {topic} on screen now. "
                f"Explain it aloud briefly in your own words.")
    except Exception as e:
        return f"Sir, explain_visually failed: {e}"
