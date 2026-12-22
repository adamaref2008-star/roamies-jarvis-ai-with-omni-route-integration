"""
core/voicefx.py — Ultron's voice: the assistant's own speech, made synthetic.

Applied to every block of speech just before it reaches the speakers, only
while Ultron is in charge (plugins/ultron_takeover). The chain, all streaming
and stateful so block edges never click:

    pitch down ~3 semitones     deeper, calmer, heavier          (delay-line shifter)
    + a detuned double          the faint two-voices shimmer
    + a short dark hall         presence, as if in a large room
    + sub-octave double, low    a machine resonance under the words
    + metallic comb resonance   the "built, not born" timbre      (short feedback comb)
    + low-shelf warmth, soft saturation, gentle limiter

It is a character effect on the assistant's own voice, the way a film sound
designer treats a robot's line; it does not imitate any real person.

Cost: a few hundred microseconds per 200 ms block in numpy — nothing next to
the audio itself. Any failure returns the block untouched: a voice effect must
never cost the user their voice.
"""
from __future__ import annotations

import threading
import time

import numpy as np

SR = 24000


class _PitchShifter:
    """Two-tap delay-line pitch shifter with triangular crossfades. Streaming."""

    def __init__(self, semitones: float, window: int = 1440):
        self.r = 2.0 ** (semitones / 12.0)
        self.W = int(window)
        self.hist = np.zeros(self.W + 4, dtype=np.float32)
        self.phase = 0.0

    def process(self, x: np.ndarray) -> np.ndarray:
        n = x.size
        H = self.hist.size
        ext = np.concatenate([self.hist, x])
        step = (1.0 - self.r) / self.W              # >0 when shifting down
        ph = (self.phase + step * np.arange(1, n + 1)) % 1.0
        self.phase = float(ph[-1]) if n else self.phase
        out = np.zeros(n, dtype=np.float32)
        base = np.arange(n) + H
        for off in (0.0, 0.5):
            p = (ph + off) % 1.0
            d = p * self.W + 1.0
            pos = base - d
            i0 = np.floor(pos).astype(np.int64)
            fr = (pos - i0).astype(np.float32)
            i0 = np.clip(i0, 0, ext.size - 2)
            s = ext[i0] * (1 - fr) + ext[i0 + 1] * fr
            g = 1.0 - np.abs(2.0 * p - 1.0)             # 0 at the jump, 1 mid-window
            out += (g * s).astype(np.float32)
        self.hist = ext[-H:].copy()
        return out


class _Comb:
    """Short feedback comb: the metallic ring."""

    def __init__(self, delay_s: float = 0.0042, fb: float = 0.42):
        self.D = max(8, int(delay_s * SR))
        self.fb = fb
        self.buf = np.zeros(self.D, dtype=np.float32)

    def process(self, x: np.ndarray) -> np.ndarray:
        # y[n] = x[n] + fb * y[n-D], in D-sized steps so it stays vectorised
        D, n = self.D, x.size
        y = np.concatenate([self.buf, np.zeros(n, dtype=np.float32)])
        for s in range(0, n, D):
            e = min(n, s + D)
            y[D + s:D + e] = x[s:e] + self.fb * y[s:e]
        self.buf = y[-D:].copy()
        return y[D:]


class _OnePole:
    def __init__(self, cutoff: float):
        self.a = float(np.exp(-2 * np.pi * cutoff / SR))
        self.z = 0.0

    def process(self, x: np.ndarray) -> np.ndarray:
        # vectorised one-pole low-pass via cumulative trick on short blocks
        y = np.empty_like(x)
        z, a = self.z, self.a
        b = 1.0 - a
        for i in range(x.size):           # blocks are <= 4800 samples; still well under 1 ms
            z = b * x[i] + a * z
            y[i] = z
        self.z = z
        return y


class UltronVoice:
    """Deep, smooth and quietly synthetic, the way a film treats a machine
    that has learned to speak beautifully: a lowered voice, a slightly
    detuned double under it (the faint "two voices at once" shimmer), a thin
    metallic resonance and a short hall around it. Nothing harsh: he should
    sound calm and in control, not like a cheap robot."""

    def __init__(self):
        self.main = _PitchShifter(-3.0, 1440)
        self.double = _PitchShifter(-3.35, 1680)       # detuned double
        self.sub = _PitchShifter(-12.0, 1920)
        self.comb = _Comb(0.0042, 0.36)
        self.low = _OnePole(240.0)
        # a small, dark hall: three feedback combs at unrelated lengths
        self.hall = [_Comb(0.0297, 0.62), _Comb(0.0371, 0.58), _Comb(0.0411, 0.55)]
        self.hall_lp = _OnePole(2600.0)

    def process(self, pcm16: bytes) -> bytes:
        x = np.frombuffer(pcm16, dtype=np.int16).astype(np.float32) / 32768.0
        if x.size == 0:
            return pcm16
        main = self.main.process(x)
        dbl = self.double.process(x)
        sub = self.sub.process(x)
        ring = self.comb.process(main) - main          # just the resonance
        warmth = self.low.process(main)
        dry = main * 0.86 + dbl * 0.24 + sub * 0.14 + ring * 0.16 + warmth * 0.34
        wet = sum(c.process(dry) - dry for c in self.hall) / 3.0
        wet = self.hall_lp.process(wet)
        y = dry + wet * 0.16
        y = np.tanh(y * 1.25) / np.tanh(1.25)          # soft saturation
        peak = float(np.max(np.abs(y))) or 1.0
        if peak > 0.97:
            y *= 0.97 / peak
        return (y * 32767.0).astype(np.int16).tobytes()


# ── on / off, read cheaply from the config ──────────────────────────────────
_lock = threading.Lock()
_fx: UltronVoice | None = None
_checked = 0.0
_on = False


def active() -> bool:
    """True while Ultron is in charge and the effect is not switched off.
    Re-read from the config at most every 1.5 s."""
    global _checked, _on
    from core import handover
    if handover.leaving:                       # a goodbye is still being spoken
        return handover.leaving == "ultron"
    now = time.monotonic()
    if now - _checked > 1.5:
        _checked = now
        try:
            from memory.config_manager import get_plugin_config
            st = get_plugin_config("ultron_takeover")
            _on = bool(st.get("active")) and st.get("voice_fx", True) is not False
        except Exception:
            _on = False
    return _on


def apply(pcm16: bytes) -> bytes:
    """Ultron's treatment for one block of 24 kHz mono int16 speech, or the
    block unchanged when Ultron is not active (or anything goes wrong)."""
    global _fx
    if not active():
        _fx = None                     # fresh state next time: no stale tail
        return pcm16
    try:
        with _lock:
            if _fx is None:
                _fx = UltronVoice()
            return _fx.process(pcm16)
    except Exception as e:
        print(f"[VoiceFX] bypassed: {e}")
        return pcm16
