"""core/videostudy.py — a YouTube link becomes study notes: timed key points, a mind map and flashcards."""
from __future__ import annotations

import datetime as _dt
import html
import re
from pathlib import Path

NOTES = Path(__file__).resolve().parent.parent / "memory" / "videos"
_LINK = re.compile(r"^(?:https?://)?(?:www\.|m\.|music\.)?"
                   r"(?:youtube\.com/(?:watch\?(?:\S*&)?v=|shorts/|live/|embed/)|youtu\.be/)([\w-]{11})", re.I)

_SUMMARY = """Watch the whole video and turn it into revision notes for a student. Reply with JSON only:
{"title": "short title", "overview": "3 sentences: what it teaches",
 "sections": [{"time": "m:ss where this part starts", "heading": "max 6 words",
               "points": ["3 to 6 key points, each a full specific sentence with the numbers and names used"]}],
 "terms": [{"term": "", "meaning": ""}],
 "cards": [{"q": "one question about one fact", "a": "the answer in one or two lines"}]}
Cover the whole video in order: 4 to 10 sections, up to 12 terms, 8 to 15 cards. Only what is in the video."""


def video_url(text: str) -> str | None:
    """A clean YouTube watch address, or None when the text is not one."""
    m = _LINK.match(str(text or "").strip())
    return f"https://www.youtube.com/watch?v={m.group(1)}" if m else None


def seconds(clock: str) -> int:
    parts = re.findall(r"\d+", str(clock or ""))[:3]
    total = 0
    for p in parts:
        total = total * 60 + int(p)
    return total


def watch(url: str, question: str) -> str:
    """Gemini watches the video itself (pictures and sound) and answers."""
    from google.genai import types

    from actions import video_watch as vw
    from core import gemini
    if not gemini.api_key():
        raise RuntimeError("watching a video needs your Gemini API key.")
    client = gemini.client(timeout_ms=vw._ASK_TIMEOUT_MS)
    data = types.FileData(file_uri=url)
    try:
        return vw._ask(client, data, question, None, None, low_res=False)
    except vw._TooLong:
        return vw._ask(client, data, question, None, None, low_res=True)


def summarise(url: str, ask=watch) -> dict:
    from core import gemini
    data = gemini.parse_json(ask(url, _SUMMARY), default=None)
    if not isinstance(data, dict):
        raise RuntimeError("the summary came back unreadable. Try again.")
    text = lambda v, n: " ".join(str(v or "").split())[:n]
    rows = lambda v: [x for x in (v if isinstance(v, list) else []) if isinstance(x, dict)]
    sections = [{"time": text(s.get("time"), 10), "heading": text(s.get("heading"), 70),
                 "points": [text(p, 300) for p in (s.get("points") or []) if str(p).strip()][:6]}
                for s in rows(data.get("sections"))][:10]
    if not sections:
        raise RuntimeError("no key points came back. Try again.")
    return {"url": url, "title": text(data.get("title"), 80) or "Video",
            "overview": text(data.get("overview"), 600), "sections": sections,
            "terms": [{"term": text(t.get("term"), 60), "meaning": text(t.get("meaning"), 240)}
                      for t in rows(data.get("terms")) if t.get("term")][:12],
            "cards": [{"q": text(c.get("q"), 240), "a": text(c.get("a"), 400)}
                      for c in rows(data.get("cards")) if c.get("q") and c.get("a")][:15]}


def mind_map(notes: dict) -> dict:
    nodes = [{"id": "top", "text": notes["title"], "parent": ""}]
    for i, s in enumerate(notes["sections"]):
        nodes.append({"id": f"s{i}", "text": s["heading"], "parent": "top"})
        for j, p in enumerate(s["points"][:3]):
            short = " ".join(p.split()[:7]) + ("…" if len(p.split()) > 7 else "")
            nodes.append({"id": f"s{i}p{j}", "text": short, "parent": f"s{i}"})
    return {"title": notes["title"], "kind": "mindmap", "nodes": nodes}


def as_html(notes: dict) -> str:
    e = html.escape
    out = [f"<h2>{e(notes['title'])}</h2><p>{e(notes['overview'])}</p>"]
    for s in notes["sections"]:
        link = f"{notes['url']}&t={seconds(s['time'])}s"
        out.append(f"<h3><a href='{e(link)}' style='color:#8fe3ff'>▶ {e(s['time'] or '0:00')}</a>&nbsp; {e(s['heading'])}</h3><ul>")
        out += [f"<li>{e(p)}</li>" for p in s["points"]]
        out.append("</ul>")
    if notes["terms"]:
        out.append("<h3>Words to know</h3><ul>")
        out += [f"<li><b>{e(t['term'])}</b>: {e(t['meaning'])}</li>" for t in notes["terms"]]
        out.append("</ul>")
    return "".join(out)


def save(notes: dict) -> Path:
    NOTES.mkdir(parents=True, exist_ok=True)
    name = re.sub(r"[^\w]+", "-", notes["title"]).strip("-")[:40] or "video"
    lines = [f"# {notes['title']}", notes["url"], "", notes["overview"]]
    for s in notes["sections"]:
        lines += ["", f"## {s['time']} {s['heading']}"] + [f"- {p}" for p in s["points"]]
    lines += ["", "## Words to know"] + [f"- {t['term']}: {t['meaning']}" for t in notes["terms"]]
    path = NOTES / f"{_dt.datetime.now():%Y-%m-%d_%H%M}_{name}.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def keep_cards(notes: dict) -> int:
    """The video's flashcards go into Recall, to be quizzed on later."""
    from core.study import recall
    for c in notes["cards"]:
        recall.add_card(c["q"], c["a"], notes["title"], source=notes["url"])
    return len(notes["cards"])
