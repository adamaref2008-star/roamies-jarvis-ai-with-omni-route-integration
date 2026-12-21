"""
core/holo.py — the Holo Lab's brain: hand gestures, holographic shapes, light strings.

No drawing and no camera here, so it can be tested on its own. Positions are
fractions of the view (x, y from 0 to 1, x already mirrored like a mirror).

BUILD    pinch a shape in the top tray to pull a new one out; pinch a shape to
         move it (tilt your wrist to turn it); pinch with BOTH hands to stretch
         and spin it; pinch empty space and drag to tumble the selected shape;
         drop it on the bin to delete. SAVE writes a real .obj file.
STRINGS  sweep your fingertips across the strings to play them.
"""
from __future__ import annotations

import math
import time
from pathlib import Path

import numpy as np

KINDS = ("cube", "sphere", "pyramid", "cylinder", "ring")
TRAY = {k: (0.12 + i * 0.13, 0.09) for i, k in enumerate(KINDS)}
BIN = (0.93, 0.90)
SAVE = (0.93, 0.09)
TIPS = (4, 8, 12, 16, 20)


# ── shapes: unit meshes (radius about 1) ────────────────────────────────────
def mesh(kind: str) -> tuple[np.ndarray, list, list]:
    """(vertices, faces, edges to draw)."""
    v, f = [], []
    if kind == "cube":
        v = [(x, y, z) for x in (-.7, .7) for y in (-.7, .7) for z in (-.7, .7)]
        f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    elif kind == "pyramid":
        v = [(-.8, .7, -.8), (.8, .7, -.8), (.8, .7, .8), (-.8, .7, .8), (0, -.9, 0)]
        f = [(0, 3, 2, 1), (0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)]
    elif kind == "cylinder":
        n = 16
        for y in (-.9, .9):
            v += [(.65 * math.cos(2 * math.pi * i / n), y, .65 * math.sin(2 * math.pi * i / n)) for i in range(n)]
        f = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        f += [tuple(range(n))[::-1], tuple(range(n, 2 * n))]
    else:                                                # sphere or ring: a grid
        ring = kind == "ring"
        a_n, b_n = (24, 10) if ring else (16, 10)
        for i in range(a_n):
            a = 2 * math.pi * i / a_n
            for j in range(b_n + (0 if ring else 1)):
                if ring:
                    b = 2 * math.pi * j / b_n
                    r = .75 + .25 * math.cos(b)
                    v.append((r * math.cos(a), .25 * math.sin(b), r * math.sin(a)))
                else:
                    b = math.pi * j / b_n - math.pi / 2
                    v.append((math.cos(b) * math.cos(a), math.sin(b), math.cos(b) * math.sin(a)))
        row = b_n if ring else b_n + 1
        for i in range(a_n):
            for j in range(b_n):
                k = ((i + 1) % a_n) * row
                f.append((i * row + j, i * row + (j + 1) % row, k + (j + 1) % row, k + j))
    edges = sorted({tuple(sorted((face[i], face[(i + 1) % len(face)]))) for face in f for i in range(len(face))})
    return np.array(v, np.float32), f, edges


_MESHES = {k: mesh(k) for k in KINDS}


def rotation(rx: float, ry: float, rz: float) -> np.ndarray:
    cx, sx, cy, sy, cz, sz = math.cos(rx), math.sin(rx), math.cos(ry), math.sin(ry), math.cos(rz), math.sin(rz)
    x = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    y = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    z = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return z @ y @ x


class Shape:
    def __init__(self, kind: str, x: float, y: float, size: float = 0.11):
        self.kind, self.x, self.y, self.size = kind, x, y, size
        self.rx, self.ry, self.rz = 0.45, 0.6, 0.0

    def vertices(self, width: float, height: float) -> np.ndarray:
        """Points in pixels (x, y, depth)."""
        v = _MESHES[self.kind][0] @ rotation(self.rx, self.ry, self.rz).T
        v = v * (self.size * height)
        return v + (self.x * width, self.y * height, 0)


def shape_of_hand(p: np.ndarray) -> str:
    """point · two · open · fist · other (pinch is judged separately)."""
    out = [np.linalg.norm(p[tip] - p[0]) > np.linalg.norm(p[pip] - p[0]) * 1.15
           for tip, pip in ((8, 6), (12, 10), (16, 14), (20, 18))]
    if all(out):
        return "open"
    if not any(out):
        return "fist"
    if out == [True, False, False, False]:
        return "point"
    if out == [True, True, False, False]:
        return "two"
    return "other"


# ── hands ───────────────────────────────────────────────────────────────────
class Hand:
    """One hand in one frame."""

    def __init__(self, key, pinch: bool, x: float, y: float, roll: float = 0.0, tips=(),
                 gesture: str = "", size: float = 0.2):
        self.key, self.pinch, self.x, self.y, self.roll, self.tips = key, pinch, x, y, roll, list(tips)
        self.gesture = gesture or ("pinch" if pinch else "open")
        self.size = size          # palm length / picture height: bigger = nearer the camera


class Steady:
    """One-euro filter: very smooth when your hand is still, no lag when it moves fast."""

    def __init__(self, min_cutoff: float = 1.4, beta: float = 9.0):
        self.min_cutoff, self.beta = min_cutoff, beta
        self.x = self.dx = None
        self.t = 0.0

    def __call__(self, value, t: float):
        value = np.asarray(value, float)
        if self.x is None or t - self.t > 0.5:
            self.x, self.dx, self.t = value, np.zeros_like(value), t
            return value
        dt = max(1e-3, t - self.t)
        alpha = lambda cut: 1.0 / (1.0 + 1.0 / (2 * math.pi * cut * dt))
        self.dx = self.dx + alpha(1.0) * ((value - self.x) / dt - self.dx)
        cut = self.min_cutoff + self.beta * np.abs(self.dx)
        self.x = self.x + alpha(cut) * (value - self.x)
        self.t = t
        return self.x


class HandReader:
    """Tracker points → Hands, with steady pinching and smoothed positions."""

    def __init__(self):
        self.prev: list[Hand] = []
        self.sensitivity = 1.0          # >1: pinches register with fingers further apart
        self.filters: dict = {}

    def read(self, found: list[dict], width: int, height: int) -> list[Hand]:
        out, free = [], list(self.prev)
        for i, h in enumerate(found[:2]):
            p = np.asarray(h["points"], float)
            palm = max(1.0, float(np.linalg.norm(p[9] - p[0])))
            gap = float(np.linalg.norm(p[4] - p[8])) / palm
            mid = (p[4] + p[8]) / 2
            x, y = 1.0 - mid[0] / width, mid[1] / height            # mirrored
            before = min(free, key=lambda o: math.hypot(o.x - x, o.y - y), default=None)
            if before and math.hypot(before.x - x, before.y - y) < 0.25:
                free.remove(before)
                key = before.key
                pinch = gap < (0.55 if before.pinch else 0.35) * self.sensitivity   # hysteresis
            else:
                key, pinch = f"h{time.monotonic_ns()}{i}", gap < 0.35 * self.sensitivity
            d = p[9] - p[0]
            roll = math.atan2(-d[0], -d[1])                          # mirrored wrist tilt
            tips = [(1.0 - p[t][0] / width, p[t][1] / height) for t in TIPS]
            shape = shape_of_hand(p)
            if shape == "fist":
                pinch = False                  # a closed fist is not a pinch
            elif shape == "point" and gap > 0.45:
                pinch = False
            gesture = "pinch" if pinch else shape
            pts = self.filters.setdefault(key, Steady())(np.array([(x, y)] + tips), time.monotonic())
            (x, y), tips = pts[0], [(float(a), float(b)) for a, b in pts[1:]]
            if gesture == "point":             # drawing follows the index fingertip
                x, y = tips[1]
            out.append(Hand(key, pinch, float(x), float(y), float(roll), tips, gesture, palm / height))
        self.prev = out
        self.filters = {h.key: self.filters[h.key] for h in out}
        return out


# ── the build table ─────────────────────────────────────────────────────────
class Builder:
    def __init__(self):
        self.shapes: list[Shape] = []
        self.grabs: dict = {}                      # hand key → grab info
        self.selected: Shape | None = None
        self.message = ""

    def _hit(self, x: float, y: float, aspect: float) -> Shape | None:
        best, dist = None, 1e9
        for s in self.shapes:
            d = math.hypot((x - s.x) * aspect, y - s.y)
            if d < s.size * 1.15 and d < dist:
                best, dist = s, d
        return best

    def update(self, hands: list[Hand], aspect: float = 16 / 9) -> None:
        live = {h.key for h in hands if h.pinch}
        for key in [k for k in self.grabs if k not in live]:        # let go
            g = self.grabs.pop(key)
            s = g.get("shape")
            if s in self.shapes and math.hypot((s.x - BIN[0]) * aspect, s.y - BIN[1]) < 0.11:
                self.shapes.remove(s)
                self.selected = None if self.selected is s else self.selected
                self.message = f"deleted the {s.kind}"
        for h in hands:
            if h.pinch and h.key not in self.grabs:
                self._press(h, aspect)
        pinching = [h for h in hands if h.pinch and h.key in self.grabs]
        if len(pinching) == 2 and self.selected is not None:
            self._two(pinching, aspect)
            return
        for h in pinching:
            g = self.grabs[h.key]
            s = g.get("shape")
            if s is not None and s in self.shapes:                  # move + wrist turn
                s.x, s.y = h.x + g["dx"], h.y + g["dy"]
                turn = math.atan2(math.sin(h.roll - g["roll"]), math.cos(h.roll - g["roll"]))
                s.rz -= turn
            elif g.get("tumble") and self.selected is not None:
                self.selected.ry += (h.x - g["x"]) * 6.0
                self.selected.rx -= (h.y - g["y"]) * 6.0
            g.update(x=h.x, y=h.y, roll=h.roll)
            g.pop("two", None)

    def _press(self, h: Hand, aspect: float) -> None:
        g = {"x": h.x, "y": h.y, "roll": h.roll}
        for kind, (tx, ty) in TRAY.items():
            if math.hypot((h.x - tx) * aspect, h.y - ty) < 0.07:
                s = Shape(kind, h.x, h.y)
                self.shapes.append(s)
                self.selected, self.message = s, f"new {kind}"
                g.update(shape=s, dx=0.0, dy=0.0)
                self.grabs[h.key] = g
                return
        if math.hypot((h.x - SAVE[0]) * aspect, h.y - SAVE[1]) < 0.08:
            self.message = self.save()
            self.grabs[h.key] = g
            return
        s = self._hit(h.x, h.y, aspect)
        if s is not None:
            self.selected = s
            g.update(shape=s, dx=s.x - h.x, dy=s.y - h.y)
        else:
            g["tumble"] = True
        self.grabs[h.key] = g

    def _two(self, hands: list[Hand], aspect: float) -> None:
        a, b = sorted(hands, key=lambda h: h.x)
        dist = math.hypot((b.x - a.x) * aspect, b.y - a.y)
        angle = math.atan2(b.y - a.y, (b.x - a.x) * aspect)
        s = self.selected
        start = self.grabs[a.key].get("two")
        if start is None:
            start = (max(0.02, dist), angle, s.size, s.rz, s.x - (a.x + b.x) / 2, s.y - (a.y + b.y) / 2)
            self.grabs[a.key]["two"] = start
        d0, a0, size0, rz0, dx, dy = start
        s.size = max(0.03, min(0.45, size0 * dist / d0))
        s.rz = rz0 + (angle - a0)
        s.x, s.y = (a.x + b.x) / 2 + dx, (a.y + b.y) / 2 + dy

    def clear(self) -> None:
        self.shapes.clear()
        self.grabs.clear()
        self.selected, self.message = None, "cleared"

    def save(self, folder: Path | None = None) -> str:
        """The whole table as one .obj (3-D printing, Blender, or Ultron's face loader)."""
        if not self.shapes:
            return "nothing to save yet"
        folder = folder or Path.home() / "Documents" / "Ultron Holograms"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"hologram-{time.strftime('%Y%m%d-%H%M%S')}.obj"
        lines, base = ["# made in the Holo Lab"], 1
        for i, s in enumerate(self.shapes):
            v = s.vertices(16.0, 9.0) - (8.0, 4.5, 0)
            v[:, 1] *= -1                                  # up is up
            lines.append(f"o {s.kind}_{i + 1}")
            lines += [f"v {x:.4f} {y:.4f} {z:.4f}" for x, y, z in v]
            lines += ["f " + " ".join(str(base + k) for k in face) for face in _MESHES[s.kind][1]]
            base += len(v)
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return f"saved {path}"


# ── light strings ───────────────────────────────────────────────────────────
NOTES = (48, 50, 52, 55, 57, 60, 62, 64, 67, 69)      # C major pentatonic: any sweep sounds good
STRING_TOP, STRING_BOTTOM = 0.2, 0.92
INSTRUMENTS = ("harp", "synth", "bells")


def string_x(i: int) -> float:
    return 0.1 + 0.8 * i / (len(NOTES) - 1)


class Strings:
    def __init__(self, synth=None):
        self.synth = synth
        self.last: dict = {}                       # finger → (x, y)
        self.ringing = [0.0] * len(NOTES)          # when each was last plucked
        self.shake = [0.0] * len(NOTES)
        self.instrument = 0

    def update(self, hands: list[Hand], now: float | None = None) -> list[int]:
        now = time.monotonic() if now is None else now
        played, seen = [], {}
        for h in hands:
            for t, (x, y) in enumerate(h.tips):
                key = (h.key, t)
                seen[key] = (x, y)
                if key not in self.last:
                    continue
                px, py = self.last[key]
                for i in range(len(NOTES)):
                    sx = string_x(i)
                    if (px - sx) * (x - sx) <= 0 and px != x and STRING_TOP <= (y + py) / 2 <= STRING_BOTTOM \
                            and now - self.ringing[i] > 0.09:
                        loud = max(0.35, min(1.0, abs(x - px) * 14))
                        self.ringing[i], self.shake[i] = now, loud
                        played.append(i)
                        if self.synth:
                            self.synth.play(NOTES[i], loud, INSTRUMENTS[self.instrument])
        self.last = seen
        return played


class Synth:
    """Makes the string sounds here (no sound files) and mixes them live."""
    RATE = 44100

    def __init__(self, stream: bool = True):
        self.voices: list = []
        self.cache: dict = {}
        self.tone_hz = self.tone_vol = 0.0      # one held tone (theremin)
        self._phase = self._vol = 0.0
        self.stream = None
        if stream:
            try:
                import sounddevice as sd
                self.stream = sd.OutputStream(samplerate=self.RATE, channels=1, dtype="float32",
                                              blocksize=256, callback=self._fill)
                self.stream.start()
            except Exception as e:
                print(f"[Holo] no sound: {e}")

    def note(self, midi: int, kind: str = "harp") -> np.ndarray:
        key = (midi, kind)
        if key not in self.cache:
            f = 440.0 * 2 ** ((midi - 69) / 12)
            n = int(self.RATE * 1.6)
            t = np.arange(n) / self.RATE
            if kind == "harp":                     # plucked string (Karplus-Strong)
                period = max(2, int(self.RATE / f))
                rng = np.random.default_rng(midi)
                buf = rng.uniform(-1, 1, period)
                wave = np.zeros(n)
                for s in range(0, n, period):
                    e = min(period, n - s)
                    wave[s:s + e] = buf[:e]
                    buf = 0.498 * (buf + np.roll(buf, -1))
            elif kind == "piano":
                wave = sum(a * np.sin(2 * np.pi * f * k * t) * np.exp(-t * (1.6 + k)) for k, a in ((1, 1), (2, .5), (3, .25), (4, .12)))
            elif kind == "organ":
                wave = sum(np.sin(2 * np.pi * f * k * t) * a for k, a in ((1, 1), (2, .6), (4, .3))) * np.exp(-t * .9)
            elif kind == "guitar":                 # a warmer, longer pluck
                period = max(2, int(self.RATE / f))
                buf = np.convolve(np.random.default_rng(midi).uniform(-1, 1, period), np.ones(4) / 4, "same")
                wave = np.zeros(n)
                for s in range(0, n, period):
                    e = min(period, n - s)
                    wave[s:s + e] = buf[:e]
                    buf = 0.499 * (buf + np.roll(buf, -1))
            elif kind == "drum":                   # midi picks the drum: 36 kick, 38 snare, 42 hat, 45 tom
                noise = np.random.default_rng(midi).uniform(-1, 1, n)
                if midi == 36:
                    wave = np.sin(2 * np.pi * (45 * t + 25 * (1 - np.exp(-t * 30)) / 10)) * np.exp(-t * 9)
                elif midi == 38:
                    wave = (noise * .8 + np.sin(2 * np.pi * 190 * t)) * np.exp(-t * 18)
                elif midi == 42:
                    wave = (noise - np.roll(noise, 1)) * np.exp(-t * 45)
                else:
                    wave = np.sin(2 * np.pi * f * t) * np.exp(-t * 7)
            elif kind == "synth":
                wave = sum(np.sin(2 * np.pi * f * k * t) / k for k in (1, 2, 3, 5)) * np.exp(-t * 2.2)
            else:                                  # bells
                wave = sum(a * np.sin(2 * np.pi * f * m * t) * np.exp(-t * d)
                           for m, a, d in ((1, 1.0, 2.0), (2.76, .5, 3.2), (5.4, .25, 5.0)))
            wave = wave * np.minimum(1.0, t * 400) * np.minimum(1.0, (n - np.arange(n)) / 2000)
            self.cache[key] = (wave / (np.abs(wave).max() or 1)).astype(np.float32)
        return self.cache[key]

    def play(self, midi: int, loud: float = 0.8, kind: str = "harp") -> None:
        self.voices = self.voices[-11:] + [[self.note(midi, kind), 0, 0.35 * loud]]

    def mix(self, frames: int) -> np.ndarray:
        out = np.zeros(frames, np.float32)
        for v in list(self.voices):
            wave, pos, gain = v
            chunk = wave[pos:pos + frames]
            out[:len(chunk)] += chunk * gain
            v[1] = pos + frames
            if v[1] >= len(wave) and v in self.voices:
                self.voices.remove(v)
        if self.tone_vol > 0 or self._vol > 0.001:
            vol = np.linspace(self._vol, self.tone_vol, frames, dtype=np.float32)    # no clicks
            phase = self._phase + 2 * np.pi * self.tone_hz / self.RATE * np.arange(1, frames + 1)
            out += (np.sin(phase) + .25 * np.sin(2 * phase)).astype(np.float32) * vol
            self._phase, self._vol = float(phase[-1] % (2 * np.pi)), float(self.tone_vol)
        return np.tanh(out)

    def _fill(self, out, frames, _time, _status):
        out[:, 0] = self.mix(frames)

    def close(self) -> None:
        if self.stream:
            try:
                self.stream.stop()
                self.stream.close()
            except Exception:
                pass
            self.stream = None
