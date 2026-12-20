"""
core/backing.py — a small backing band for when the assistant sings.

Synthesised on the fly, nothing downloaded: pads playing a chord progression,
a bass line, and drums (kick, snare, hats), in one of a few styles. It is mixed
into the assistant's own speech blocks just before they reach the speakers, so:

* it follows the singer: it plays while he sings and stops when the turn ends;
* the echo guard is handed the mixed signal, so the music cannot trip barge-in;
* it ducks under the voice (side-chain), so every word stays clear.

The state is a sample counter, so the groove runs continuously across blocks
without clicks. Any failure returns the voice untouched.
"""
from __future__ import annotations

import math
import threading
import time

import numpy as np

SR = 24000

# style: tempo, chord roots (MIDI), minor?, drum pattern, pad level
STYLES = {
    "dark":    {"bpm": 76,  "roots": [45, 41, 43, 40], "minor": True,  "drums": "heavy", "pad": 0.55},
    "ballad":  {"bpm": 72,  "roots": [48, 43, 45, 41], "minor": False, "drums": "soft",  "pad": 0.60},
    "pop":     {"bpm": 112, "roots": [48, 43, 45, 41], "minor": False, "drums": "four",  "pad": 0.45},
    "rock":    {"bpm": 120, "roots": [40, 43, 45, 38], "minor": False, "drums": "rock",  "pad": 0.40},
    "lullaby": {"bpm": 64,  "roots": [48, 41, 43, 48], "minor": False, "drums": "none",  "pad": 0.55},
    "rap":     {"bpm": 90,  "roots": [45, 45, 41, 43], "minor": True,  "drums": "boom",  "pad": 0.30},
}
ALIASES = {"sad": "ballad", "slow": "ballad", "love": "ballad", "happy": "pop", "dance": "pop",
           "metal": "rock", "hip hop": "rap", "hiphop": "rap", "trap": "rap", "sleep": "lullaby",
           "villain": "dark", "evil": "dark", "epic": "dark", "cinematic": "dark"}


def _hz(m: float) -> float:
    return 440.0 * 2 ** ((m - 69) / 12)


class Band:
    def __init__(self, style: str = "dark"):
        self.s = STYLES.get(style, STYLES["dark"])
        self.n = 0                      # samples played so far
        self.env = 0.0                  # voice envelope, for ducking
        self.fade = 0.0                 # fade in at the start

    def _drums(self, t: np.ndarray, beat: float) -> np.ndarray:
        kind = self.s["drums"]
        if kind == "none":
            return np.zeros_like(t)
        bt = 60.0 / self.s["bpm"]
        pos = (t / bt)                              # in beats
        ph = pos % 1.0                              # place inside the beat
        bar = pos % 4.0
        out = np.zeros_like(t)

        def kick(at_beats):
            m = np.zeros_like(t)
            for b in at_beats:
                d = (bar - b) % 4.0 * bt
                hit = d < 0.35
                f = 52 + 90 * np.exp(-d * 30)
                m += hit * np.sin(2 * np.pi * f * d) * np.exp(-d * 9)
            return m

        def snare(at_beats, level=0.35):
            m = np.zeros_like(t)
            for b in at_beats:
                d = (bar - b) % 4.0 * bt
                hit = d < 0.25
                m += hit * self._noise(t) * np.exp(-d * 22) * level
                m += hit * np.sin(2 * np.pi * 190 * d) * np.exp(-d * 30) * level * 0.6
            return m

        hat_d = (pos * 2 % 1.0) * bt / 2
        hats = self._noise(t) * np.exp(-hat_d * 70) * 0.08
        if kind == "four":
            out += kick([0, 1, 2, 3]) * 0.9 + snare([1, 3]) + hats
        elif kind == "rock":
            out += kick([0, 2, 2.5]) * 0.9 + snare([1, 3], 0.45) + hats * 1.3
        elif kind == "boom":
            out += kick([0, 1.75, 2.5]) * 1.0 + snare([1, 3], 0.4) + hats * 0.8
        elif kind == "heavy":
            out += kick([0, 2]) * 1.1 + snare([2], 0.30) + hats * 0.35
        elif kind == "soft":
            out += kick([0, 2]) * 0.45 + snare([1, 3], 0.12)
        return out

    def _noise(self, t: np.ndarray) -> np.ndarray:
        # deterministic per-sample noise, so blocks join seamlessly
        k = (np.arange(len(t)) + self.n).astype(np.uint64)
        k = (k * np.uint64(6364136223846793005) + np.uint64(1442695040888963407)) >> np.uint64(33)
        return (k % np.uint64(2000)).astype(np.float64) / 1000.0 - 1.0

    def render(self, count: int) -> np.ndarray:
        t = (np.arange(count) + self.n) / SR
        bt = 60.0 / self.s["bpm"]
        bar_len = bt * 4
        chord_i = (t // bar_len).astype(int) % len(self.s["roots"])
        roots = np.array(self.s["roots"], dtype=np.float64)[chord_i]
        third = 3 if self.s["minor"] else 4
        pad = np.zeros(count)
        for iv, amp in ((0, 0.5), (third, 0.35), (7, 0.35), (12, 0.25)):
            f = 440.0 * 2 ** ((roots + 12 + iv - 69) / 12)
            ph = 2 * np.pi * f * t
            pad += amp * (np.sin(ph) + 0.25 * np.sin(2 * ph + 0.3) + 0.08 * np.sin(3 * ph))
        # a slow swell inside each bar keeps the pads alive
        inbar = (t % bar_len) / bar_len
        pad *= (0.65 + 0.35 * np.sin(np.pi * np.clip(inbar * 1.2, 0, 1)))
        fb = 440.0 * 2 ** ((roots - 69) / 12)
        beat_ph = (t / bt) % 1.0
        bass = np.sin(2 * np.pi * fb * t) * (0.55 + 0.45 * np.exp(-beat_ph * 4))
        mix = (pad * 0.10 * self.s["pad"] + bass * 0.16 + self._drums(t, bt) * 0.30) * 0.55
        self.n += count
        return mix

    def mix(self, voice: np.ndarray) -> np.ndarray:
        """voice: int16 samples. Returns int16 with the band underneath."""
        v = voice.astype(np.float64) / 32768.0
        music = self.render(len(v))
        # side-chain: the band dips while he is loud, swells in the gaps
        rms = float(np.sqrt(np.mean(v * v))) if v.size else 0.0
        self.env += (rms - self.env) * 0.5
        duck = 1.0 - min(0.55, self.env * 4.0)
        self.fade = min(1.0, self.fade + len(v) / (SR * 1.5))
        y = v + music * duck * self.fade
        y = np.tanh(y * 1.1) / math.tanh(1.1)
        return (np.clip(y, -1, 1) * 32767).astype(np.int16)


# ── on / off ────────────────────────────────────────────────────────────────
_lock = threading.Lock()
_band: Band | None = None
_until = 0.0


def start(style: str = "dark", max_seconds: float = 240.0) -> str:
    """Start the band for the next song. Returns the style actually used."""
    global _band, _until
    st = str(style or "").strip().lower()
    st = ALIASES.get(st, st)
    if st in ("none", "off", "acapella", "a cappella", "a capella"):
        stop()
        return "none"
    if st not in STYLES:
        st = "dark"
    with _lock:
        _band = Band(st)
        _until = time.monotonic() + max(10.0, float(max_seconds))
    return st


def stop() -> None:
    global _band
    with _lock:
        _band = None


def end_of_turn() -> None:
    """The assistant finished a turn: if the band has actually played, the
    song is over. (A turn that ended before the song began leaves it ready.)"""
    b = _band
    if b is not None and b.n > SR:
        stop()


def playing() -> bool:
    return _band is not None and time.monotonic() < _until


def apply(pcm16: bytes) -> bytes:
    """Mix the band under one block of 24 kHz mono int16 speech, or return the
    block unchanged when no song is on (or anything goes wrong)."""
    global _band
    b = _band
    if b is None:
        return pcm16
    if time.monotonic() > _until:
        stop()
        return pcm16
    try:
        with _lock:
            return b.mix(np.frombuffer(pcm16, dtype=np.int16)).tobytes()
    except Exception as e:
        print(f"[Backing] bypassed: {e}")
        return pcm16
