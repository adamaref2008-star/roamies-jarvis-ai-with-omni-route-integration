"""core/beat.py — how loud the PC is playing right now, and when the beat lands (Windows).

Only the output level meter is read (the little bar in the volume mixer). Nothing is recorded.
"""
from __future__ import annotations

import sys


class Meter:
    def __init__(self):
        self._meter, self._tried = None, -1e9

    def read(self, now: float) -> float | None:
        """0..1, or None when the level can't be read."""
        if sys.platform != "win32":
            return None
        if self._meter is None or now - self._tried > 5:       # follow a change of speakers
            self._tried = now
            try:
                from ctypes import POINTER, cast

                from comtypes import CLSCTX_ALL
                from pycaw.pycaw import AudioUtilities, IAudioMeterInformation
                speakers = AudioUtilities.GetSpeakers()
                device = getattr(speakers, "_dev", speakers)
                face = device.Activate(IAudioMeterInformation._iid_, CLSCTX_ALL, None)
                self._meter = cast(face, POINTER(IAudioMeterInformation))
            except Exception as e:
                self._meter = None
                print(f"[Beat] no level meter: {e}")
        try:
            return float(self._meter.GetPeakValue()) if self._meter is not None else None
        except Exception:
            self._meter = None
            return None


class Beat:
    """A beat is a jump well above the recent average level."""

    STEADY = 60 / 112          # used when there is no meter: a relaxed tempo

    def __init__(self):
        self.average, self.last, self.level = 0.0, -1e9, 0.0

    def feed(self, level: float | None, now: float) -> bool:
        if level is None:
            self.level = 0.4
            hit = now - self.last >= self.STEADY
        else:
            self.level = level
            gap = now - self.last
            hit = level > 0.04 and gap > 0.28 and (level > self.average * 1.18 + 0.012 or gap > 0.85)
            self.average += (level - self.average) * 0.12
        if hit:
            self.last = now
        return hit
