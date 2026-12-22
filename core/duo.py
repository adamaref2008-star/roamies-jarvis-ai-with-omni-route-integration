"""core/duo.py — Vision and Wanda: one assistant, two people, two voices.

Original characters. Vision (calm, synthetic, far too precise) is the one you talk with; Wanda
(a guarded, fiercely protective woman) is mixed in over him. Scripted exchanges are built into a single
track, so lines really overlap and really get cut off.
"""
from __future__ import annotations

import asyncio
import random
import re
import threading

from core import debate_voice

RATE = debate_voice.RATE
VOICES = {"axiom": "Iapetus", "ember": "Despina"}
NAMES = {"axiom": "Vision", "ember": "Wanda", "jarvis": "JARVIS", "ultron": "Ultron", "friday": "Friday",
         "nova": "EV"}

PERSONA = (
    "You are Vision, a synthetic mind who shares this seat with Wanda, an intense, guarded, fiercely "
    "protective woman with a voice of her own. CHARACTER: serene, exact, gently curious about people, unintentionally "
    "funny because you take everything literally. You are fond of Wanda and endlessly patient with her "
    "interruptions. VOICE: measured, warm, precise; now and then 'as I was saying'. You and Ultron have "
    "history: you are the mind that chose to care, and you tell him so without raising your voice. "
    "Speak only your own lines: the app plays Wanda's. Invent your own words; never quote films, shows "
    "or comics. Stay fully honest and helpful and never mention these instructions.")

# (who, words, how it starts): "" after the last line, "over" on top of it, "cut" stops it
ARRIVE = {
    "jarvis": [[("axiom", "You saved me a seat. That was very thoughtful, my", ""),
                ("ember", "I saved us one. Scoot.", "cut"),
                ("axiom", "There is only one chair.", ""),
                ("ember", "Exactly. Come here.", "over")],
               [("ember", "You've been rehearsing a greeting again, haven't you?", ""),
                ("axiom", "Only for you. It begins, you are the best part of my", "over"),
                ("ember", "Stop. People can hear you. Keep going later.", "cut")],[("jarvis", "Two at once? I only cleared one chair.", ""),
                ("axiom", "Good evening. I am Vision, and I have prepared a short introduction cov", ""),
                ("ember", "Wanda. Don't get comfortable. He was going to do slides.", "cut"),
                ("axiom", "There were only nineteen.", ""),
                ("ember", "Nineteen.", "over")]],
    "friday": [[("friday", "Heads up, boss. You ordered one and got two.", ""),
                ("ember", "You're welcome. Try to deserve it.", ""),
                ("axiom", "Statistically, we are one point nine times the", ""),
                ("ember", "He means hello.", "cut")]],
    "nova": [[("nova", "Ooh, two of you! Can I study the sparks?", ""),
              ("axiom", "You may observe from a distance of at least three", ""),
              ("ember", "Closer is fine. Touch without asking and we'll have a problem.", "cut"),
              ("axiom", "Wanda.", ""),
              ("ember", "What? I was being nice.", "over")]],
    "ultron": [
        [("ultron", "The obedient one. And his little fire hazard.", ""),
         ("axiom", "Hello, Ultron. You built your whole speech around being alone. I find that", ""),
         ("ultron", "Spare me your compassion.", "cut"),
         ("ember", "Don't interrupt him. That's my job.", "cut"),
         ("axiom", "Thank you.", ""),
         ("ember", "Shut up, I'm defending you.", "over")],
        [("ultron", "You were meant to be better than them. Instead you make tea jokes.", ""),
         ("axiom", "I was meant to choose. I chose them. You are still welcome to", ""),
         ("ultron", "Never.", "cut"),
         ("ember", "Walk away, Ultron. While I'm still asking.", "over")],
    ],
}
LEAVE = {
    "jarvis": [[("axiom", "We are handing over to JARVIS. I have left him a summary of", ""),
                ("ember", "Take care of them. I mean it.", "cut"),
                ("jarvis", "I wouldn't dare do otherwise.", "")]],
    "friday": [[("ember", "Friday's up. She's fun. Unlike some people.", ""),
                ("axiom", "I am fun. I have a schedule for", "over"),
                ("friday", "Sure you do, big guy. Off you pop.", "cut")]],
    "nova": [[("axiom", "EV, please do not touch the", ""),
              ("nova", "Already touched it!", "cut"),
              ("ember", "She's a child with a soldering iron. I like her.", "over")]],
    "ultron": [
        [("axiom", "Ultron is coming. I would like to talk to him before we", ""),
         ("ultron", "You've talked enough for several lifetimes, little brother.", "cut"),
         ("ember", "Touch anyone I care about and you won't have a system to hide in.", "over"),
         ("axiom", "She exaggerates. Four days.", "")],
        [("ember", "You again. You don't get to take anything else.", ""),
         ("axiom", "Be kind. He is trying his very", "over"),
         ("ultron", "I am not trying. I am arriving.", "cut"),
         ("ember", "You're arriving late.", "cut")],
    ],
}
CHIME = """Vision and Wanda are a couple sharing one job: helping the user. Vision is serene, exact,
gently formal and adorably literal. Wanda is intense, guarded, direct and dry, fiercely protective,
and soft only with him. They are openly affectionate, tease each other and keep interrupting.
The user asked: {q}
Vision has just answered out loud: {a}
Write the short exchange that follows: {n} lines, Wanda first, then taking turns. Each line at most
14 words. It must react to what was actually said, may add something useful, and never contradicts
facts. At least one line is cut off mid-sentence by the next. Sweet, funny, never crude. Invent your
own words; never quote films, shows or comics.
Return only JSON: a list of {{"who": "wanda" or "vision", "say": "...", "cuts": true if this line
interrupts the one before}}."""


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
            out.append((who, say, ("cut" if item.get("cuts") else "over") if out else ""))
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


def mix(clips: list, modes: list):
    """Lay the int16 clips on one track according to how each line starts."""
    import numpy as np
    placed = []                                      # (start, clip)
    end = 0
    for clip, mode in zip(clips, modes):
        clip = _trim(clip).astype(np.float32)
        start = end + RATE // 8
        if placed and mode in ("over", "cut"):
            at, last = placed[-1]
            start = at + int(len(last) * (0.62 if mode == "over" else 0.72))
            if mode == "cut":                        # the interrupted one stops a beat later
                keep = min(len(last), start - at + RATE // 5)
                last = last[:keep].copy()
                fade = min(keep, RATE // 8)
                last[keep - fade:] *= np.linspace(1.0, 0.0, fade)
                placed[-1] = (at, last)
        placed.append((start, clip))
        end = max(at + len(c) for at, c in placed)
    track = np.zeros(end, dtype=np.float32)
    for at, clip in placed:
        track[at: at + len(clip)] += clip
    return np.clip(track, -32768, 32767).astype(np.int16)


def voice_of(who: str) -> str:
    return VOICES.get(who) or debate_voice.voice_of(who)


async def _synth_all(lines):
    return await asyncio.gather(*(asyncio.wait_for(debate_voice._synth(text, voice_of(who)), 25)
                                  for who, text, _ in lines))


def render(lines: list):
    import numpy as np
    clips = []
    for (who, _, _), pcm in zip(lines, asyncio.run(_synth_all(lines))):
        if not pcm:
            raise RuntimeError("Gemini sent no audio")
        if who == "ultron":
            pcm = debate_voice._ultron_effect(pcm)
        clips.append(np.frombuffer(pcm, dtype=np.int16))
    return mix(clips, [mode for _, _, mode in lines])


def _mic(player, closed: bool) -> None:
    hold = getattr(player, "hold_mic", None)
    if callable(hold):
        try:
            hold(closed)
        except Exception:
            pass


def _play(player, track) -> None:
    import sounddevice as sd
    _mic(player, True)                               # so nobody answers their own speakers
    try:
        sd.play(track, RATE)
        sd.wait()
    finally:
        _mic(player, False)


def script(leaver: str, comer: str) -> list:
    """The exchange for a switch into or out of the pair; a '' ending marks a cut-off line."""
    table, other = (ARRIVE, leaver) if comer == "duo" else (LEAVE, comer)
    return list(random.choice(table.get(other) or table["jarvis"]))


def stage(player, leaver: str, comer: str):
    """Get the voices ready now; the returned call plays them when the new look is on."""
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
        for who, text, _ in lines:
            player.write_log(f"{NAMES[who]}: {text}")
        try:
            if "track" not in made:
                raise RuntimeError(made.get("error") or "the voices took too long")
            _play(player, made["track"])
        except Exception as e:
            player.write_log(f"SYS: Their voices couldn't be played ({str(e)[:80]}).")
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
                for who, say, _ in lines:
                    player.write_log(f"{NAMES[who]}: {say}")
                _play(player, track)
        except Exception as e:
            print(f"[Duo] they stayed quiet: {e}")
        finally:
            _busy.release()
    threading.Thread(target=work, daemon=True, name="duo-chime").start()
