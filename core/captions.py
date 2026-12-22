"""core/captions.py — reveal the reply's words in step with the voice.

The words arrive well before they are heard. What has been PLAYED, as a share of the
audio received, decides how much of the text is on screen.
"""
from __future__ import annotations

_BYTES_PER_S = 48_000          # 24 kHz, 16-bit mono
_MAX_CPS = 19                  # nobody talks faster than this, in characters a second


class Captions:
    def __init__(self, emit):
        self.emit = emit       # emit(kind, text): "begin" | "start" | "text" | "done" | "cancel"
        self._clear()

    def _clear(self) -> None:
        self.text, self.shown, self.received, self.heard = "", 0, 0, 0
        self.open = False

    def add_text(self, piece: str) -> None:
        piece = str(piece or "").strip()
        if piece:
            glue = "" if not self.text or piece[0] in ".,!?;:'’" else " "
            self.text += glue + piece

    def add_audio(self, size: int) -> None:
        if not self.received:
            self.emit("begin", "")
        self.received += size

    def played(self, size: int) -> None:
        if not self.received:
            return
        self.heard = min(self.received, self.heard + size)
        upto = min(len(self.text) * self.heard / self.received, self.heard / _BYTES_PER_S * _MAX_CPS + 6)
        self._show(int(upto))

    def _show(self, upto: int) -> None:
        if upto < len(self.text):                   # whole words only
            cut = self.text.find(" ", upto)
            upto = len(self.text) if cut < 0 else cut
        if upto <= self.shown:
            return
        if not self.open:
            self.open = True
            self.emit("start", "")
        self.emit("text", self.text[self.shown:upto])
        self.shown = upto

    def finish(self) -> None:
        """The voice has stopped: put up what is left and close the line."""
        if self.received:
            self._show(len(self.text))
            if self.open:
                self.emit("done", self.text)
        self._clear()

    def cancel(self) -> None:
        if self.open:
            self.emit("done", self.text[:self.shown])
        elif self.received:
            self.emit("cancel", "")
        self._clear()
