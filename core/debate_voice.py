"""core/debate_voice.py — each assistant argues in its own Gemini voice, the one it talks with.

Each line is one short Gemini Live session, using the app's own key and live model.
"""
from __future__ import annotations

import asyncio

RATE = 24_000
_READER = ("You are a voice actor reading a script. Say the user's line out loud exactly as written, "
           "once, with feeling. Do not answer it, add to it or comment on it.")


def voice_of(who: str | None) -> str:
    """The Gemini voice for one of the four; the verdict is read by JARVIS."""
    from memory import config_manager as cm
    from plugins.persona import PERSONAS
    from plugins.ultron_takeover import NAMESPACE, ULTRON_VOICE
    if who == "ultron":
        return ULTRON_VOICE
    if who in PERSONAS:
        return PERSONAS[who]["voice"]
    # JARVIS keeps the user's own choice, even while someone else is in charge
    for state in (cm.get_plugin_config("persona"), cm.get_plugin_config(NAMESPACE)):
        if state.get("active"):
            return (state.get("orig") or {}).get("voice") or cm.DEFAULT_VOICE
    return cm.get_voice()


async def _synth(text: str, voice: str) -> bytes:
    from google import genai
    from google.genai import types

    from core import gemini
    from core import spoken
    text = spoken.names(text)
    client = genai.Client(api_key=gemini.api_key(), http_options={"api_version": "v1beta"})
    config = types.LiveConnectConfig(
        response_modalities=["AUDIO"], system_instruction=_READER,
        speech_config=types.SpeechConfig(voice_config=types.VoiceConfig(
            prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice))))
    audio = bytearray()
    async with client.aio.live.connect(model=gemini._live_model(), config=config) as session:
        await session.send_client_content(turns={"role": "user", "parts": [{"text": text}]},
                                          turn_complete=True)
        async for reply in session.receive():
            if reply.data:
                audio.extend(reply.data)
    return bytes(audio)


def _ultron_effect(pcm: bytes) -> bytes:
    """The same machine edge he has in conversation, unless the user switched it off."""
    from core import voicefx
    from memory.config_manager import get_plugin_config
    if get_plugin_config("ultron_takeover").get("voice_fx", True) is False:
        return pcm
    return voicefx.UltronVoice().process(pcm)


def speak(who: str | None, text: str, still_wanted=lambda: True) -> None:
    """Blocks until the line has been said. Raises if the voice can't be made or played."""
    pcm = asyncio.run(asyncio.wait_for(_synth(text, voice_of(who)), 25))
    if not pcm:
        raise RuntimeError("Gemini sent no audio")
    if who == "ultron":
        pcm = _ultron_effect(pcm)
    if still_wanted():
        import numpy as np
        import sounddevice as sd
        sd.play(np.frombuffer(pcm, dtype=np.int16), RATE)
        sd.wait()


def stop() -> None:
    try:
        import sounddevice
        sounddevice.stop()
    except Exception:
        pass
