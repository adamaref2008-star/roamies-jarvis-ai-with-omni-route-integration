"""core/humanplay.py — the difference between a macro and a hand on the mouse.

Camera turns speed up and slow down instead of jumping, key presses are not
machine-exact, and he keeps walking or glances about while he thinks.
"""
from __future__ import annotations

import math
import random
import threading
import time

from core import gameinput as gi

PIXELS = 6.0              # mouse counts per unit of "look" (100 is a big turn)
FRAME = 0.008
CRUISE_LIMIT = 2.5        # longest he walks on while waiting for the next decision


def jitter(seconds: float, share: float = 0.08) -> float:
    return max(0.0, seconds * random.uniform(1 - share, 1 + share))


def _ease(t: float) -> float:
    return t * t * t * (t * (t * 6 - 15) + 10)          # still at both ends


def look(dx: float, dy: float, alive) -> None:
    """Turn by (dx, dy) as a wrist does: quick in the middle, gentle at the ends, a slight arc."""
    tx, ty = dx * PIXELS, dy * PIXELS
    distance = math.hypot(tx, ty)
    if distance < 1:
        return
    steps = max(8, int((0.12 + distance / 2600) / FRAME))
    bow = random.uniform(-0.035, 0.035)                  # hands don't draw straight lines
    sent_x = sent_y = 0
    for i in range(1, steps + 1):
        if not alive():
            return
        t = _ease(i / steps)
        arc = math.sin(math.pi * t) * bow
        x, y = round(tx * t - ty * arc), round(ty * t + tx * arc)
        if x != sent_x or y != sent_y:
            gi.move_relative(x - sent_x, y - sent_y)
            sent_x, sent_y = x, y
        time.sleep(FRAME)


class WhileThinking:
    """Keeps him alive between decisions: walks on if the last decision said it
    was safe, otherwise a small glance that returns to where it started."""

    def __init__(self, walk: bool, alive):
        self.walk, self.alive = walk, alive
        self._done = threading.Event()
        self.thread = threading.Thread(target=self._run, daemon=True, name="game-idle")

    def __enter__(self) -> "WhileThinking":
        self.thread.start()
        return self

    def __exit__(self, *_exc) -> None:
        self._done.set()
        self.thread.join(timeout=3)

    def _wait(self, seconds: float) -> bool:
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if self._done.is_set() or not self.alive():
                return False
            time.sleep(0.03)
        return True

    def _run(self) -> None:
        try:
            if self.walk:
                gi.key_down("w")
                try:
                    self._wait(CRUISE_LIMIT)
                finally:
                    gi.key_up("w")
                return
            while self._wait(random.uniform(0.9, 1.8)):
                dx, dy = random.uniform(-7, 7), random.uniform(-2, 2)
                look(dx, dy, self.alive)
                self._wait(random.uniform(0.15, 0.4))
                look(-dx, -dy, self.alive)               # back, so the next move aims true
        except Exception as e:
            print(f"[GamePilot] idle movement: {e}")
