"""core/beatstream.py — draw an explanation while it is still being written.

The model's reply is one JSON object with a "beats" list. This reads it as it streams in and
hands over each beat the moment it is complete, instead of after the last one.
"""
from __future__ import annotations

import json
import re


class Splitter:
    """feed(text) -> the beats completed by that piece. .say holds the spoken overview once known."""

    def __init__(self, key: str = "beats"):
        self.key = key
        self.buf, self.say = "", ""
        self._at = -1                      # where to scan next, inside the beats list
        self._depth, self._start, self._quoted, self._escaped = 0, 0, False, False
        self._done = False

    def feed(self, piece: str) -> list[dict]:
        self.buf += piece or ""
        if not self.say:
            m = re.search(r'"say"\s*:\s*("(?:[^"\\]|\\.)*")\s*,\s*"beats"', self.buf)
            if m:
                self.say = json.loads(m.group(1))
        if self._at < 0:
            m = re.search(rf'"{self.key}"\s*:\s*\[', self.buf)
            if not m:
                return []
            self._at = m.end()
        found = []
        while self._at < len(self.buf) and not self._done:
            c = self.buf[self._at]
            if self._quoted:
                if self._escaped:
                    self._escaped = False
                elif c == "\\":
                    self._escaped = True
                elif c == '"':
                    self._quoted = False
            elif c == '"':
                self._quoted = True
            elif c == "{":
                if self._depth == 0:
                    self._start = self._at
                self._depth += 1
            elif c == "}":
                self._depth -= 1
                if self._depth == 0:
                    try:
                        found.append(json.loads(self.buf[self._start:self._at + 1]))
                    except ValueError:
                        pass                       # one malformed beat doesn't stop the rest
            elif c == "]" and self._depth == 0:
                self._done = True
            self._at += 1
        return found


def stream(prompt: str, img, models: list[str], key: str, timeout_ms: int = 60_000):
    """Text pieces from the first model that starts answering. Raises if none does."""
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=key, http_options={"timeout": timeout_ms})
    error: Exception | None = None
    for model in models:
        # no thinking first: it delays the first word; models that insist on it get the plain request
        for config in (types.GenerateContentConfig(thinking_config=types.ThinkingConfig(thinking_budget=0)), None):
            started = False
            try:
                for chunk in client.models.generate_content_stream(model=model, contents=[x for x in (prompt, img) if x is not None],
                                                                 config=config):
                    if chunk.text:
                        started = True
                        yield chunk.text
                if started:
                    return
            except Exception as e:
                if started:
                    raise
                error = e
    raise RuntimeError(f"no model answered: {error}")
