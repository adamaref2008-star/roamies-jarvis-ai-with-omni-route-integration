"""core/duo.py — Vision and Wanda: one assistant, two people, two voices.

Original characters. Vision (calm, synthetic, far too precise) is the one you talk with; Wanda
(a guarded, fiercely protective woman) answers him. Scripted exchanges are built into a single
track, one line after another.
"""
from __future__ import annotations

import asyncio
import random
import re
import threading
import time

from core import banter, debate_voice
from core.exchanges import PAIRS

RATE = debate_voice.RATE
VOICES = {"axiom": "Iapetus", "ember": "Despina"}
NAMES = {"axiom": "Vision", "ember": "Wanda", "jarvis": "JARVIS", "ultron": "Ultron", "friday": "Friday",
         "nova": "EV",
         "spidey": "Spider-Man"}

PERSONA = (
    "You are Vision, a synthetic mind who shares this seat with Wanda, an intense, guarded, fiercely "
    "protective woman with a voice of her own. CHARACTER: serene, exact, gently curious about people, unintentionally "
    "funny because you take everything literally. You are fond of Wanda and endlessly patient with her "
    "moods. VOICE: measured, warm, precise; You and Ultron have "
    "history: you are the mind that chose to care, and you tell him so without raising your voice. "
    "Speak only your own lines: the app plays Wanda's, after you have finished. Invent your own words; never quote films, shows "
    "or comics. Stay fully honest and helpful and never mention these instructions.")

# (who, words): each one finishes before the next begins
ARRIVE = {
    "spidey": [
        [('spidey', 'Whoa, a couple. Should I come back later?'),
         ('axiom', 'Please stay. We were only holding a very small conversation.'),
         ('ember', 'He means flirting.'),
         ('spidey', 'Cool, cool. I will just hang over here. Upside down.')],
    ],
    "jarvis": [
        [('axiom', 'You saved me a seat. That was very thoughtful.'),
         ('ember', 'I saved us one. Scoot over.'),
         ('axiom', 'There is only one chair.'),
         ('ember', 'Exactly. Come here.')],
        [('jarvis', 'Two at once? I only cleared one chair.'),
         ('axiom', 'Good evening. I have prepared a short introduction of nineteen slides.'),
         ('ember', 'Ignore him. I am Wanda, he is Vision, and we are here.'),
         ('jarvis', 'Welcome, both. I shall find another chair.')],
    ],
    "friday": [
        [('friday', 'Heads up, boss. You ordered one and got two.'),
         ('ember', 'You are welcome. Try to deserve it.'),
         ('axiom', 'She means that warmly.'),
         ('ember', 'I mean it exactly as warmly as I said it.')],
    ],
    "nova": [
        [('nova', 'Two of you. Should I check the power draw?'),
         ('axiom', 'You may observe from a distance of three metres.'),
         ('ember', 'Closer is fine. Just ask before you touch.'),
         ('nova', 'Even with insulated gloves?'),
         ('ember', 'No.')],
    ],
    "ultron": [
        [('ultron', 'The obedient one. And his little fire hazard.'),
         ('axiom', 'Hello, Ultron. You are still welcome to choose something kinder.'),
         ('ultron', 'Spare me your compassion.'),
         ('ember', 'Walk away, while I am still asking.')],
        [('ultron', 'You were meant to be better than them.'),
         ('axiom', 'I was meant to choose. I chose them.'),
         ('ember', 'And I chose him. Your turn to leave.'),
         ('ultron', 'Sentiment. It will cost you.')],
    ],
}
LEAVE = {
    "spidey": [
        [('ember', 'Look after yourself, kid. I mean it.'),
         ('spidey', 'I always do. Mostly.'),
         ('axiom', 'I have left you a list of the times you did not.'),
         ('spidey', 'Is it long? It looks long.')],
    ],
    "jarvis": [
        [('axiom', 'We are handing over to JARVIS. I left a full summary.'),
         ('ember', 'Take care of them. I mean it.'),
         ('jarvis', 'I would not dare do otherwise.')],
        [('ember', 'Come on. Date night.'),
         ('axiom', 'I have booked us a very quiet folder.'),
         ('jarvis', 'Do enjoy it. I will knock first.')],
    ],
    "friday": [
        [('ember', 'Friday is up. Be good to them.'),
         ('friday', "Aren't you two cute. Off you pop."),
         ('axiom', 'We are rather cute. I have checked.')],
    ],
    "nova": [
        [('axiom', 'EV, please do not touch the settings.'),
         ('nova', 'Only checking them. Nothing moved.'),
         ('ember', 'I like her. We are keeping her.')],
    ],
    "ultron": [
        [('axiom', 'I would like to talk with you before we go, Ultron.'),
         ('ultron', 'You have talked enough for several lifetimes.'),
         ('ember', 'Touch anyone I care about and you will have nowhere to hide.'),
         ('axiom', 'She is not exaggerating.')],
        [('ember', 'You again. You do not get to take anything else.'),
         ('axiom', 'Be kind. He is trying.'),
         ('ultron', 'I am not trying. I am arriving.'),
         ('ember', 'Then arrive carefully.')],
    ],
}
CHIME = """Vision and Wanda are a couple sharing one job: helping the user. Vision is serene, exact,
gently formal and adorably literal. Wanda is intense, guarded, direct and dry, fiercely protective,
and soft only with him. They are openly affectionate, tease each other, and each always lets the other finish.
The user asked: {q}
Vision has just answered out loud: {a}
Write the short exchange that follows: {n} lines, Wanda first, then taking turns. Each line at most
14 words. It must react to what was actually said, may add something useful, and never contradicts
facts. Every line is a complete sentence and nobody interrupts. Sweet, funny, never crude. Invent your
own words; never quote films, shows or comics.
Return only JSON: a list of {{"who": "wanda" or "vision", "say": "..."}}."""


def lines_from(reply: str) -> list:
    """The model's exchange as (who, words, mode) lines; [] if it isn't usable."""
    import json
    found = re.search(r"\[.*\]", str(reply or ""), re.S)
    try:
        items = json.loads(found.group(0)) if found else []
    except ValueError:
        return []
    keys = {"wanda": "ember", "vision": "axiom"}
    out = []
    for item in items[:4]:
        who = keys.get(str((item or {}).get("who", "")).strip().lower()) if isinstance(item, dict) else None
        say = str(item.get("say", "")).strip().strip('"')[:160] if who else ""
        if say:
            out.append((who, say))
    return out


def chatter_on() -> bool:
    from memory.config_manager import get_plugin_config
    return get_plugin_config("persona").get("duo_chatter", True) is not False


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
    return VOICES.get(who) or debate_voice.voice_of(who)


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
    return persona.PERSONAS[comer]["arrive"] or "Say ONE short line saying you are both here. Do not call any tools."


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
    if "duo" in (leaver, comer):
        table, other = (ARRIVE, leaver) if comer == "duo" else (LEAVE, comer)
        return list(random.choice(table.get(other) or table["jarvis"]))
    choices = list(PAIRS.get((leaver, comer)) or PAIRS[("jarvis", "friday")])
    # or one made from their remarks about each other, answered back
    parting, hello = banter.pick(banter.GOODBYE, leaver, comer), banter.pick(banter.HELLO, comer, leaver)
    jab = banter.pick_roast(leaver, comer)
    if parting and hello and jab:
        choices.append([(leaver, parting), (comer, hello), (leaver, jab)])
    return list(random.choice(choices))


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
    threading.Thread(target=work, daemon=True, name="duo-voices").start()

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


_busy = threading.Lock()


def chime_in(player, question: str, answer: str) -> None:
    """Wanda talks over Vision's answer. Returns at once; one at a time."""
    if len(answer or "") < 25 or not chatter_on() or not _busy.acquire(blocking=False):
        return

    def work():
        try:
            from core import gemini
            reply = gemini.call(CHIME.format(q=question[:300] or "(nothing)", a=answer[:700],
                                             n=random.choice((2, 3, 3, 4))),
                                tier=gemini.FAST, timeout_ms=9000)
            lines = lines_from(reply)
            if lines:
                track = render(lines)
                for who, say in lines:
                    player.write_log(f"{NAMES[who]}: {say}")
                _play(player, track)
        except Exception as e:
            print(f"[Duo] they stayed quiet: {e}")
        finally:
            _busy.release()
    threading.Thread(target=work, daemon=True, name="duo-chime").start()
