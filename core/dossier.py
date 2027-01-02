"""core/dossier.py — "what do we know about …?": what the scene says and shows (drawn by gui/dossier_view).

Facts come from Wikipedia's article and the assistant's own model; pictures and a silent clip arrive
on their own threads while it is already talking. No Qt in here.
"""
from __future__ import annotations

import os
import re
import tempfile
import threading
import time

_ASK = re.compile(
    r"\b(?:what do (?:we|you) know about|what (?:have|do) we (?:got |have )?on|what can you tell me about|"
    r"tell me everything (?:about|on)|show me everything (?:about|on|you know about)|"
    r"(?:pull|bring) up (?:everything|the file|a file|files|info|information) (?:about|on)|"
    r"open (?:a|the) (?:file|dossier) (?:about|on)|brief me (?:about|on))\b[\s,:]*(.*)", re.I | re.S)
# about the user, their screen or their things: that is conversation, not a file
_PERSONAL = re.compile(r"^(?:me|my|mine|us|our|this|that|these|those|it|you|your|yourself|the screen|today)\b", re.I)
_TONE = {"jarvis": "calm, precise, dry British wit", "friday": "warm, quick and upbeat",
         "nova": "gentle, curious and bright", "ultron": "cold, superior, faintly menacing, but every fact stays true"}

last_call = 0.0          # when the tool last ran (main.py: did the model act on the question?)
_open: tuple = ("", 0.0)  # the subject being put together or read out, and since when
_open_lock = threading.Lock()


def _plain(topic: str) -> str:
    return re.sub(r"^(?:the|an?) ", "", " ".join(re.findall(r"\w+", (topic or "").lower())))


def begin(topic: str) -> bool:
    """False when this very subject is already on its way or being read: asked twice, it would cut itself off."""
    global _open
    new, now = _plain(topic), time.monotonic()
    with _open_lock:
        old, since = _open
        if old and now - since < 150 and (new == old or now - since < 12 and (f" {new} " in f" {old} " or f" {old} " in f" {new} ")):
            return False
        _open = (new, now)
        return True


def end(topic: str) -> None:
    """It has been read, or was put away: the same subject may be asked for again."""
    global _open
    with _open_lock:
        if _open[0] == _plain(topic):
            _open = ("", 0.0)

_PROMPT = """You are {name}, an assistant briefing your user out loud while cards appear on screen.
Question: {topic}
Your manner: {tone}.

{facts}
Reply with ONLY a JSON object:
  "title":  who or what this is, 1-3 words
  "intro":  {{"text": "one line for the card, under 90 characters", "say": "one spoken sentence, under 22 words",
             "picture": "title of the Wikipedia article whose lead picture shows the subject"}}
  "number": {{"value": "the one number or year that matters most, digits first, at most 7 characters",
             "text": "what it is, under 60 characters", "say": "one spoken sentence containing it, under 22 words"}}
  "cards":  4 or 5 of {{"tag": "1-3 words", "title": "1-3 words", "text": "under 110 characters",
             "say": "one spoken sentence, under 22 words", "picture": "title of a DIFFERENT Wikipedia article whose lead picture fits"}}
            in the order a good storyteller would use; the last one is something few people know
  "video":  a short YouTube search that finds a good clip of the subject
  "ask":    one short question offering two directions to go further, for example "Shall I go further into the films or the villains?"

Only state facts you are sure of. Spoken sentences are natural speech: no lists, no brackets, no links.
Write everything except "picture" in the language of the question."""


def asked(text: str) -> bool:
    """True as soon as the question has begun, even before its subject has been said."""
    m = _ASK.search(text or "")
    return bool(m) and not _PERSONAL.match(m.group(1).strip())


def topic_of(text: str) -> str:
    """The subject of such a question, or '' when it is not one."""
    m = _ASK.search(text or "")
    topic = re.sub(r"\s+", " ", m.group(1)).strip(" .,?!") if m else ""
    return "" if len(topic) < 2 or _PERSONAL.match(topic) else topic[:120]


def _clip(v, n: int) -> str:
    v = " ".join(str(v or "").split())
    if len(v) <= n:
        return v
    return v[:n].rsplit(" ", 1)[0].rstrip(" ,;:-") + "…"


# ── facts ────────────────────────────────────────────────────────────────────
def _wiki(params: dict, timeout: float = 4.0) -> list:
    import requests
    r = requests.get("https://en.wikipedia.org/w/api.php",
                     params={"action": "query", "format": "json", "formatversion": 2, **params},
                     headers={"User-Agent": "desktop-assistant/1.0"}, timeout=timeout)
    return (r.json().get("query") or {}).get("pages") or []


def article(topic: str) -> tuple[str, str]:
    """(title, opening text) of the best Wikipedia article, or two empty strings."""
    try:
        pages = _wiki({"generator": "search", "gsrsearch": topic, "gsrlimit": 1, "prop": "extracts",
                       "exintro": 1, "explaintext": 1}, 3.0)
        if pages:
            return str(pages[0].get("title") or ""), str(pages[0].get("extract") or "")[:5000]
    except Exception as e:
        print(f"[Dossier] no article: {type(e).__name__}")
    return "", ""


def _piece(d, **limits) -> dict:
    d = d if isinstance(d, dict) else {}
    return {k: _clip(d.get(k), n) for k, n in limits.items()}


def clean(raw, topic: str, title: str = "", extract: str = "") -> dict | None:
    """The model's answer made safe to show; the article alone when there is no usable answer."""
    raw = raw if isinstance(raw, dict) else {}
    intro = _piece(raw.get("intro"), text=110, say=320, picture=90)
    cards = [c for c in (_piece(x, tag=26, title=30, text=150, say=320, picture=90)
                         for x in (raw.get("cards") if isinstance(raw.get("cards"), list) else []))
             if c["say"] and (c["title"] or c["text"])][:5]
    if not intro["say"] or not cards:
        lines = [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", extract) if 25 < len(s.strip()) < 260]
        if not lines:
            return None
        intro = {"text": _clip(lines[0], 110), "say": lines[0], "picture": title}
        cards = [{"tag": f"Fact {i}", "title": _clip(title or topic, 30), "text": _clip(s, 150), "say": s, "picture": ""}
                 for i, s in enumerate(lines[1:5], 1)]
    number = _piece(raw.get("number"), value=9, text=80, say=320)
    if not re.search(r"\d", number["value"]) or not number["say"]:
        number = None
    return {"title": _clip(raw.get("title") or title or topic, 34), "question": topic, "intro": intro, "number": number,
            "cards": cards, "video": _clip(raw.get("video") or topic, 80), "ask": _clip(raw.get("ask"), 160)}


def gather(question: str, who: str = "jarvis", name: str = "JARVIS") -> dict | None:
    from core import gemini
    title, extract = article(question)
    facts = f'Wikipedia, "{title}":\n{extract}\n\nUse it where it fits the question; ignore it if it is about something else.\n' if extract else ""
    raw = gemini.as_json(_PROMPT.format(name=name, topic=question, tone=_TONE.get(who, _TONE["jarvis"]), facts=facts),
                         tier=gemini.FAST, timeout_ms=20_000)
    return clean(raw, question, title, extract)


def beats(data: dict) -> list[dict]:
    """What is said, in order, and which card it is about ('' for none)."""
    out = [{"say": data["intro"]["say"], "card": "hero"}]
    if data["number"]:
        out.append({"say": data["number"]["say"], "card": "number"})
    out += [{"say": c["say"], "card": f"c{i}"} for i, c in enumerate(data["cards"])]
    if data["ask"]:
        out.append({"say": data["ask"], "card": ""})
    return out


# ── pictures and the clip ────────────────────────────────────────────────────
def _save(url: str) -> str:
    import requests
    r = requests.get(url, headers={"User-Agent": "desktop-assistant/1.0"}, timeout=8, stream=True)
    body = r.raw.read(12_000_000, decode_content=True) if r.status_code == 200 else b""
    if len(body) < 500 or not r.headers.get("Content-Type", "image").startswith("image"):
        return ""
    fd, path = tempfile.mkstemp(prefix="assistant_file_", suffix=".img")
    with os.fdopen(fd, "wb") as f:
        f.write(body)
    return path


def picture(article_title: str, subject: str, taken: set, lock=threading.Lock()) -> str:
    """A picture's path, or ''. The article's own first, then an image search; never the same one twice."""
    def fresh(url):
        with lock:
            if not url or url in taken:
                return False
            taken.add(url)
            return True
    try:
        if article_title:
            pages = _wiki({"generator": "search", "gsrsearch": article_title, "gsrlimit": 1, "prop": "pageimages",
                           "piprop": "thumbnail", "pithumbsize": 900})
            url = ((pages[0].get("thumbnail") or {}).get("source")) if pages else ""
            if fresh(url):
                path = _save(url)
                if path:
                    return path
    except Exception as e:
        print(f"[Dossier] article picture: {type(e).__name__}")
    try:
        from actions.web_search import image_results
        words = article_title if subject.lower() in article_title.lower() else f"{subject} {article_title}"
        for hit in image_results(words, max_results=5):
            if fresh(hit["image"]):
                try:
                    path = _save(hit["image"])
                except Exception:
                    path = ""
                if path:
                    return path
    except Exception as e:
        print(f"[Dossier] image search: {type(e).__name__}")
    return ""


def fetch_media(data: dict, send) -> None:
    """Start every download; each is handed over with send({...}) as it lands."""
    taken: set = set()

    def one(card, title):
        path = picture(title, data["title"], taken)
        if path:
            send({"picture": card, "path": path, "of": data["id"]})

    def clip():
        from actions.video_player import _resolve_youtube
        url, _audio, title, error = _resolve_youtube(data["video"], max_height=360)
        if url:
            send({"clip": url, "title": _clip(title, 60), "of": data["id"]})
        elif error:
            print(f"[Dossier] no clip: {error[:100]}")
    jobs = [(one, ("hero", data["intro"]["picture"] or data["title"]))]
    jobs += [(one, (f"c{i}", c["picture"] or f"{data['title']} {c['title']}")) for i, c in enumerate(data["cards"])]
    jobs.append((clip, ()))
    for fn, args in jobs:
        threading.Thread(target=fn, args=args, daemon=True, name="dossier-media").start()


def stamp(data: dict) -> dict:
    """An id, so a late picture never lands on the next question's cards."""
    data["id"] = f"{time.monotonic():.3f}"
    return data
