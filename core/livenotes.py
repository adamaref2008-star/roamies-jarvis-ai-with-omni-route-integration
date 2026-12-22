"""core/livenotes.py — the user explains; a mind map or flowchart grows from their words."""
from __future__ import annotations

import datetime as _dt
import re
import threading
import time
from pathlib import Path

NOTES = Path(__file__).resolve().parent.parent / "memory" / "notes"
MIN_NEW_WORDS = 7                        # redraw once this much more has been said
MIN_GAP = 2.5                            # seconds between requests, for the free quota
_STOP = re.compile(r"\b(stop|end|finish|close)\b.{0,15}\b(notes|explaining)\b|\bcheck me\b")

_MAP = """Turn what someone is explaining out loud into a study diagram.
Topic: {topic}
Their words so far (speech to text, so fix obvious mishearings of terms):
\"\"\"{said}\"\"\"

Reply with JSON only:
{{"title": "2-5 words", "kind": "mindmap" or "flow",
  "nodes": [{{"id": "a", "text": "max 7 words", "parent": "id of the node above, or empty"}}]}}
Use "flow" when they describe steps or a process (then list the nodes in order), otherwise "mindmap".
Only include what THEY said, even if it is wrong or incomplete: do not add facts of your own.
At most 18 nodes."""

_REVIEW = """A student explained a topic out loud. Check it honestly and kindly.
Topic: {topic}
What they said:
\"\"\"{said}\"\"\"
{lecture}
Reply with JSON only:
{{"right": ["short points they got right"], "wrong": ["mistake, then the correct fact"],
  "missing": ["important things they left out"], "question": "one question that gets them to fill a gap"}}
At most 5 per list. Say nothing you are not confident of; an empty list is fine."""


def is_command(text: str) -> bool:
    return bool(_STOP.search(str(text or "").lower()))


_BREAK = re.compile(r"[.!?;,]+|\b(?:and then|after that|then|because|which|so that|but|also|and)\b", re.I)
_FILLER = re.compile(r"^(?:(?:um+|uh+|so|okay|ok|like|well|now)\b[ ,]*)+", re.I)


def phrases(text: str) -> list[str]:
    """Speech cut into short lines, with no AI involved, so they can be shown at once."""
    out = []
    for bit in _BREAK.split(str(text or "")):
        words = _FILLER.sub("", bit.strip()).split()
        for i in range(0, len(words), 7):
            out.append(" ".join(words[i:i + 7]))
    return [p for p in out if p]


def tree(nodes: list) -> list[dict]:
    """Clean the model's nodes: unique ids, real parents, no loops."""
    out, seen = [], set()
    for n in nodes or []:
        if not isinstance(n, dict):
            continue
        nid, text = str(n.get("id") or ""), " ".join(str(n.get("text") or "").split())[:70]
        if not nid or not text or nid in seen:
            continue
        parent = str(n.get("parent") or "")
        out.append({"id": nid, "text": text, "parent": parent if parent in seen else ""})
        seen.add(nid)                     # a parent must come first, so no loops are possible
    return out[:18]


class Session:
    def __init__(self, topic: str = ""):
        self.topic = " ".join(str(topic or "").split())[:80]
        self.said: list[str] = []
        self.map: dict = {}
        self.review: dict = {}
        self.partial = ""                 # the sentence still being spoken
        self._built = 0                   # words already in the diagram
        self._asked = 0.0
        self._flush = False               # a finished sentence is waiting to be drawn
        self._lock = threading.Lock()

    def add(self, text: str) -> bool:
        """True when it was part of the explanation (not an order to stop)."""
        text = " ".join(str(text or "").split())
        with self._lock:
            self.partial = ""             # the finished sentence replaces its live pieces
        if not text or is_command(text):
            return False
        with self._lock:
            self.said.append(text)
            self._flush = True
        return True

    def hear(self, piece: str) -> None:
        """A few words, the moment they are recognised."""
        with self._lock:
            self.partial = " ".join(f"{self.partial} {piece}".split())

    def text(self) -> str:
        with self._lock:
            return " ".join(self.said + ([self.partial] if self.partial else []))

    def words(self) -> int:
        return len(self.text().split())

    def due(self) -> bool:
        if time.monotonic() - self._asked < MIN_GAP:
            return False
        new = self.words() - self._built
        return new > 0 and self._flush or new >= (4 if not self.map else MIN_NEW_WORDS)

    def with_draft(self, base: dict | None = None, after: int | None = None) -> dict | None:
        """The diagram plus boxes for the words the AI hasn't organised yet."""
        base = self.map if base is None else base
        after = self._built if after is None else after
        new = phrases(" ".join(self.text().split()[after:]))[-8:]
        if not new:
            return base or None
        flow = base.get("kind") == "flow"
        nodes = list(base.get("nodes") or [])
        if not nodes:
            nodes = [{"id": "draft-top", "text": self.topic or "Your explanation", "parent": ""}]
        top = nodes[0]["id"]
        nodes += [{"id": f"draft{i}", "text": t, "parent": top, "draft": True} for i, t in enumerate(new)]
        return {"title": base.get("title") or self.topic or "Notes", "kind": "flow" if flow else "mindmap",
                "nodes": nodes}

    def build(self, ask, stream=None, show=None) -> dict | None:
        from core import gemini
        count, said = self.words(), self.text()[-6000:]
        if not said:
            return None
        self._asked, self._flush = time.monotonic(), False
        prompt = _MAP.format(topic=self.topic or "(they haven't named it)", said=said)
        reply = self._streamed(prompt, stream, show) if stream else ""
        data = gemini.parse_json(reply or ask(prompt), default=None)
        nodes = tree(data.get("nodes")) if isinstance(data, dict) else []
        if not nodes:
            return None
        self._built = count
        self.map = {"title": str(data.get("title") or self.topic or "Notes")[:60],
                    "kind": "flow" if data.get("kind") == "flow" else "mindmap", "nodes": nodes}
        return self.map

    def _streamed(self, prompt: str, stream, show) -> str:
        """The reply, showing each box as it is written. Empty when streaming isn't possible."""
        from core import beatstream
        split, nodes, reply = beatstream.Splitter("nodes"), [], ""
        had = len(self.map.get("nodes", []))
        try:
            pieces = stream(prompt)
            if pieces is None:
                return ""
            for piece in pieces:
                reply += piece
                new = split.feed(piece)
                nodes += new
                # never shrink the diagram on screen while it is being rewritten
                if new and show and len(tree(nodes)) > had:
                    kind = "flow" if re.search(r'"kind"\s*:\s*"flow"', reply) else "mindmap"
                    show({"title": self.map.get("title") or self.topic or "Notes", "kind": kind, "nodes": tree(nodes)})
        except Exception as e:
            print(f"[Notes] live reply stopped: {e}")
            return ""
        return reply

    def check(self, ask, lecture: str = "") -> dict | None:
        from core import gemini
        if not self.text():
            return None
        extra = f"Their lecture says (check against this first):\n{lecture[:4000]}\n" if lecture else ""
        data = gemini.parse_json(ask(_REVIEW.format(topic=self.topic or self.map.get("title", ""),
                                                    said=self.text()[-6000:], lecture=extra)), default=None)
        if not isinstance(data, dict):
            return None
        self.review = {k: [str(x)[:220] for x in (data.get(k) or [])][:5] for k in ("right", "wrong", "missing")}
        self.review["question"] = str(data.get("question") or "")[:220]
        return self.review

    def markdown(self) -> str:
        lines = [f"# {self.map.get('title') or self.topic or 'Notes'}", ""]
        depth: dict[str, int] = {}
        for n in self.map.get("nodes", []):
            depth[n["id"]] = depth.get(n["parent"], -1) + 1
            lines.append("  " * depth[n["id"]] + f"- {n['text']}")
        for key, head in (("wrong", "To correct"), ("missing", "Left out")):
            if self.review.get(key):
                lines += ["", f"## {head}"] + [f"- {x}" for x in self.review[key]]
        lines += ["", "## What I said", ""] + self.said
        return "\n".join(lines) + "\n"

    def save(self) -> Path:
        NOTES.mkdir(parents=True, exist_ok=True)
        name = re.sub(r"[^\w]+", "-", self.map.get("title") or self.topic or "notes").strip("-")[:40] or "notes"
        path = NOTES / f"{_dt.datetime.now():%Y-%m-%d_%H%M}_{name}.md"
        path.write_text(self.markdown(), encoding="utf-8")
        return path


def ask_model(prompt: str) -> str:
    from core import gemini
    return getattr(gemini.call(prompt, tier=gemini.FAST, timeout_ms=30_000), "text", "") or ""


def stream_model(prompt: str):
    """The quickest models, answering word by word; None when only the ordinary call can be used."""
    from core import beatstream, gemini
    key = gemini.api_key()
    if not key or gemini._provider_first():
        return None
    models = [m for m in gemini.usable_rungs(gemini._LADDERS[gemini.FAST]) if str(m).startswith("gemini-")][:2]
    return beatstream.stream(prompt, None, models, key, timeout_ms=20_000) if models else None


def lecture_for(topic: str) -> str:
    """The most relevant pages of the user's own lectures, or nothing."""
    try:
        from core.study import library
        return "\n".join(p["text"][:1200] for p in library.search(topic, 3)) if topic else ""
    except Exception:
        return ""
