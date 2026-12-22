"""core/switch_talk.py — what the two assistants say to each other at a switch.

The lines are built into one track, each voice after the other.
"""
from __future__ import annotations

import asyncio
import random
import threading
import time

from core import banter, debate_voice
from core.exchanges import PAIRS

RATE = debate_voice.RATE
NAMES = banter.NAMES


def _trim(pcm):
    """Drop the silence at both ends, so that overlaps are heard as overlaps."""
    import numpy as np
    loud = np.flatnonzero(np.abs(pcm.astype(np.int32)) > 500)
    if not len(loud):
        return pcm
    return pcm[max(0, loud[0] - RATE // 50): loud[-1] + RATE // 12]


def mix(clips: list):
    """One track, each line after the last with a breath between. Nothing overlaps or is cut."""
    import numpy as np
    gap = np.zeros(RATE // 4, dtype=np.int16)
    parts = []
    for clip in clips:
        parts += [_trim(clip), gap]
    return np.concatenate(parts[:-1])


def voice_of(who: str) -> str:
    return debate_voice.voice_of(who)


async def _synth_all(lines):
    return await asyncio.gather(*(asyncio.wait_for(debate_voice._synth(text, voice_of(who)), 25)
                                  for who, text in lines))


def render(lines: list):
    import numpy as np
    clips = []
    for (who, _), pcm in zip(lines, asyncio.run(_synth_all(lines))):
        if not pcm:
            raise RuntimeError("Gemini sent no audio")
        if who == "ultron":
            pcm = debate_voice._ultron_effect(pcm)
        clips.append(np.frombuffer(pcm, dtype=np.int16))
    return mix(clips)


def _mic(player, closed: bool) -> None:
    hold = getattr(player, "hold_mic", None)
    if callable(hold):
        try:
            hold(closed)
        except Exception:
            pass


_speaker = threading.Lock()


def _wait_quiet(player, longest: float = 30.0) -> None:
    """Let whoever is talking live finish first."""
    state = getattr(player, "speech_state", None)
    if not callable(state):
        return
    start = quiet = time.monotonic()
    while time.monotonic() - start < longest:
        if state()[0]:
            quiet = time.monotonic()
        elif time.monotonic() - quiet >= 0.8:
            return
        time.sleep(0.1)


def _voice(player, held: bool) -> None:
    hold = getattr(player, "hold_voice", None)
    if callable(hold):
        try:
            hold(held)
        except Exception:
            pass


def _padded(track):
    """Silence round it: speakers can swallow the first and last moments of a clip."""
    import numpy as np
    return np.concatenate([np.zeros(RATE // 5, dtype=np.int16), track, np.zeros(RATE // 2, dtype=np.int16)])


def switch_talk_on() -> bool:
    from memory.config_manager import get_plugin_config
    return get_plugin_config("persona").get("switch_talk", True) is not False


def set_switch_talk(on: bool) -> None:
    from memory.config_manager import save_plugin_config
    save_plugin_config("persona", {"switch_talk": bool(on)})


def _arrival(comer: str) -> str:
    """One voice only: the newcomer says it is here."""
    from plugins import persona, ultron_takeover
    if comer == "jarvis":
        return persona.BACK
    if comer == "ultron":
        return ultron_takeover.ULTRON_ARRIVES
    return persona.PERSONAS[comer]["arrive"]


def _play(player, track) -> None:
    import sounddevice as sd
    with _speaker:                                   # one scripted voice track at a time
        _wait_quiet(player)
        _mic(player, True)                           # so nobody answers their own speakers
        _voice(player, True)                         # and the live voice waits its turn
        try:
            sd.play(_padded(track), RATE)
            sd.wait()
        finally:
            _voice(player, False)
            _mic(player, False)


def script(leaver: str, comer: str) -> list:
    """What these two say to each other at a switch."""
    choices = list(PAIRS.get((leaver, comer)) or PAIRS[("jarvis", "friday")])
    # or one made from their remarks about each other, answered back
    parting, hello = banter.pick(banter.GOODBYE, leaver, comer), banter.pick(banter.HELLO, comer, leaver)
    jab = banter.pick_roast(leaver, comer)
    if parting and hello and jab:
        choices.append([(leaver, parting), (comer, hello), (leaver, jab)])
    lines = list(random.choice(choices))
    if comer == "jarvis" and not any(who == "jarvis" and "JARVIS" in text for who, text in lines):
        first = next((i for i, (who, _) in enumerate(lines) if who == "jarvis"), len(lines))
        lines.insert(first, ("jarvis", random.choice(("JARVIS, online.", "This is JARVIS. I am back.",
                                                      "JARVIS, at your service."))))
    return lines


def stage(player, leaver: str, comer: str):
    """Get the voices ready now; the returned call plays them when the new look is on.
    With the chats switched off, returns just the newcomer's own line instead."""
    if not switch_talk_on():
        return _arrival(comer)
    lines = script(leaver, comer)
    made: dict = {}
    ready = threading.Event()

    def work():
        try:
            made["track"] = render(lines)
        except Exception as e:
            made["error"] = e
        ready.set()
    threading.Thread(target=work, daemon=True, name="switch-voices").start()

    def play():
        ready.wait(40)
        for who, text in lines:
            player.write_log(f"{NAMES[who]}: {text}")
        try:
            if "track" not in made:
                raise RuntimeError(made.get("error") or "the voices took too long")
            _play(player, made["track"])
        except Exception as e:
            player.write_log(f"SYS: Their voices couldn't be played ({str(e)[:80]}).")
            mine = " ".join(text for who, text in lines if who == comer)
            if mine:                                     # at least the newcomer is heard
                player.request_say(banter.say_this(mine))
    return play
