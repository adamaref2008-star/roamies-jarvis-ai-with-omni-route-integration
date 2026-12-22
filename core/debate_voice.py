"""core/debate_voice.py — a different stock voice for each assistant in an argument.

Microsoft's free online voices (edge-tts). The lines being spoken are sent to that service.
"""
from __future__ import annotations

VOICES = {"jarvis": "en-GB-RyanNeural", "ultron": "en-US-ChristopherNeural",
          "friday": "en-IE-EmilyNeural", "nova": "en-US-AriaNeural", None: "en-GB-RyanNeural"}


def speak(who: str | None, text: str, still_wanted=lambda: True) -> None:
    """Blocks until the line has been said. Raises if the voice can't be made or played."""
    import asyncio

    import edge_tts

    async def synth() -> bytes:
        audio = bytearray()
        async for piece in edge_tts.Communicate(text, VOICES.get(who, VOICES[None])).stream():
            if piece["type"] == "audio":
                audio.extend(piece["data"])
        return bytes(audio)
    data = asyncio.run(asyncio.wait_for(synth(), 20))
    if data and still_wanted():
        from core.tts import _play_audio_bytes
        _play_audio_bytes(data)


def stop() -> None:
    try:
        import sounddevice
        sounddevice.stop()
    except Exception:
        pass
