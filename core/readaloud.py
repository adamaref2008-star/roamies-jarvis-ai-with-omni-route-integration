"""core/readaloud.py — a script read by one assistant, playable while it is still being made.

One Gemini Live session reads every line in turn, so there is one connection to wait for, not one
per line, and each line's sound can be played from its first moments. No Qt here.
"""
from __future__ import annotations

import asyncio
import contextlib
import threading

RATE = 24_000
FIRST_SOUND = 5.0            # seconds without any sound before a line counts as failed
TAKES = 3                    # how often one line is tried before the live voice says it
_LOUD = 500


class Line:
    """One line's sound, growing as it arrives."""

    def __init__(self, text: str):
        self.text = text
        self.pcm = bytearray()
        self.done = self.failed = self.skipped = False
        self.takes = 1                       # a line that broke off is read again from its start
        self.changed = threading.Condition()

    def add(self, data: bytes) -> None:
        with self.changed:
            self.pcm.extend(data)
            self.changed.notify_all()

    def again(self) -> None:
        """Forget this take; whoever is playing it starts the sentence over with the next one."""
        with self.changed:
            self.pcm = bytearray()
            self.takes += 1
            self.changed.notify_all()

    def broke_off(self) -> bool:
        """The voice sometimes stops in the middle of a sentence: far too little sound for its words."""
        import numpy as np
        words, loud = len(self.text.split()), np.flatnonzero(np.abs(self.samples().astype(np.int32)) > _LOUD)
        return words >= 8 and len(loud) > 0 and (loud[-1] - loud[0]) / RATE < words / 5.5

    def finish(self, failed: bool = False) -> None:
        with self.changed:
            self.done, self.failed = True, failed
            self.changed.notify_all()

    def samples(self):
        import numpy as np
        with self.changed:
            return np.frombuffer(bytes(self.pcm[:len(self.pcm) // 2 * 2]), dtype=np.int16)

    def blocks(self, stop: threading.Event, wait: float, size: int = RATE // 25):
        """The sound in small pieces, without the silence at either end. Ends when the line does."""
        import numpy as np
        at, begun, patience, take = 0, False, wait, self.takes
        while not stop.is_set():
            with self.changed:                        # together, so a new take is never mixed with the old one
                done, now, pcm = self.done, self.takes, np.frombuffer(bytes(self.pcm[:len(self.pcm) // 2 * 2]), dtype=np.int16)
            if now != take:
                at, begun, patience, take = 0, False, wait, now
            loud = np.flatnonzero(np.abs(pcm[at:].astype(np.int32)) > _LOUD) + at
            if not begun:
                # a little in hand first, so the opening word can't stutter
                if len(loud) and (done or len(pcm) - loud[0] >= RATE // 6):
                    at, begun = max(0, int(loud[0]) - RATE // 50), True
                    continue
            else:
                # quiet at the end is only dropped once we know that it is the end
                end = len(pcm) if not done else (min(len(pcm), int(loud[-1]) + RATE // 4) if len(loud) else at)
                if end - at >= size or (done and end > at):
                    piece = pcm[at:min(end, at + size)]
                    at += len(piece)
                    patience = wait
                    yield piece
                    continue
            if done:
                return
            with self.changed:
                if not self.done and len(self.pcm) // 2 == len(pcm):
                    self.changed.wait(0.05)
                    patience -= 0.05
            if patience <= 0:
                self.skipped = self.failed = True     # too slow: someone else says it
                return


@contextlib.asynccontextmanager
async def _connect(voice: str):
    from google import genai
    from google.genai import types

    from core import gemini
    from core.debate_voice import _READER
    client = genai.Client(api_key=gemini.api_key(), http_options={"api_version": "v1beta"})
    config = types.LiveConnectConfig(
        response_modalities=["AUDIO"], system_instruction=_READER,
        speech_config=types.SpeechConfig(voice_config=types.VoiceConfig(
            prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice))))
    async with client.aio.live.connect(model=gemini._live_model(), config=config) as session:
        yield session


async def _read(session, line: Line, effect, owed: int) -> int:
    """Read one line. `owed`: end-of-turn marks still to come from earlier lines; returns the new count.

    "generation_complete" is the end of a line's sound. Its "turn_complete" can come seconds later,
    in the middle of the next line, and must not end that one."""
    await session.send_client_content(turns={"role": "user", "parts": [{"text": line.text}]}, turn_complete=True)
    heard = False
    while True:
        replies = session.receive().__aiter__()       # each receive() stops at a turn_complete
        while True:
            try:
                reply = await asyncio.wait_for(replies.__anext__(), FIRST_SOUND)
            except StopAsyncIteration:
                break
            if line.skipped:                          # a fresh connection, or its sound joins the next line
                raise RuntimeError("too slow")
            if reply.data:
                heard = True
                line.add(effect(reply.data) if effect else reply.data)
            said = getattr(reply, "server_content", None)
            turn_over = bool(said and getattr(said, "turn_complete", None))
            if heard and said and getattr(said, "generation_complete", None):
                return owed + (0 if turn_over else 1)
            if turn_over:
                if owed:
                    owed -= 1
                elif heard:
                    return 0


class Reader:
    def __init__(self, who: str, texts: list[str], stop: threading.Event, log=print):
        from core import spoken
        self.who, self.stop, self.log = who, stop, log
        self.lines = [Line(spoken.names(t)) for t in texts]

    def start(self) -> None:
        threading.Thread(target=self._run, daemon=True, name="read-aloud").start()

    def _effect(self):
        if self.who != "ultron":
            return None
        from core import voicefx
        from memory.config_manager import get_plugin_config
        if get_plugin_config("ultron_takeover").get("voice_fx", True) is False:
            return None
        return voicefx.UltronVoice().process          # keeps its state from piece to piece

    def _run(self) -> None:
        try:
            asyncio.run(self._all())
        except Exception as e:
            self.log(f"SYS: Update voice — using the live voice ({str(e)[:70]}).")
        finally:
            for line in self.lines:
                if not line.done:
                    line.finish(failed=True)

    async def _all(self) -> None:
        from core.debate_voice import voice_of
        voice, misses = voice_of(self.who), 0
        while not self.stop.is_set():
            try:
                async with asyncio.timeout(None) as limit:
                    limit.reschedule(asyncio.get_running_loop().time() + 8)      # connecting
                    async with _connect(voice) as session:
                        limit.reschedule(None)
                        owed = 0
                        for line in self.lines:
                            if self.stop.is_set():
                                return
                            if line.done:
                                continue
                            if not line.skipped:
                                owed = await _read(session, line, self._effect(), owed)
                                while line.broke_off() and line.takes < TAKES and not self.stop.is_set():
                                    print("[Update] voice stopped mid-sentence: reading it again")
                                    line.again()
                                    owed = await _read(session, line, self._effect(), owed)
                            line.finish(failed=line.skipped)
                            misses = 0
                        return
            except Exception as e:
                misses += 1
                print(f"[Update] voice, miss {misses}: {e!r}")
                broken = next((x for x in self.lines if not x.done), None)
                if broken is None:
                    return
                if broken.skipped or broken.takes >= TAKES:
                    broken.finish(failed=True)        # this one is left to the live voice, the rest go on
                    misses = 0
                elif broken.pcm:                      # part of it may have been heard already
                    broken.again()
                elif misses >= TAKES:
                    raise
                await asyncio.sleep(0.4)
