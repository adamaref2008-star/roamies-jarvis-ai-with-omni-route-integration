"""Music: laser harp, guitar, piano, drums. All sounds are made on the spot."""
from __future__ import annotations

import math
import time

from PyQt6.QtCore import QLineF, QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QPen

from core import holo as H
from holo.base import Button, Experience, glow, text


class Harp(Experience):
    name, category, order = "Laser harp", "Music", 1
    help = "sweep your fingertips across the strings"

    def __init__(self, lab=None):
        super().__init__(lab)
        self.strings = H.Strings()
        self.buttons = [Button("Sound", .5, .11, self._next)]

    def _next(self):
        self.strings.instrument = (self.strings.instrument + 1) % len(H.INSTRUMENTS)
        self.say(f"harp sound: {H.INSTRUMENTS[self.strings.instrument]}")

    def gesture(self, action):
        if action in ("next_tool", "activate"):
            self._next()

    def hands(self, hands, aspect, now):
        self.strings.synth = getattr(self.lab, "synth", None)
        self.strings.update(hands, now)
        self.strings.shake = [s * .9 for s in self.strings.shake]

    def paint(self, p, W, H_, main):
        now = time.monotonic()
        for i in range(len(H.NOTES)):
            x, amp = H.string_x(i) * W, self.strings.shake[i] * 16
            col = QColor("#ffd166") if now - self.strings.ringing[i] < .35 else main
            pts = [QPointF(x + amp * math.sin(math.pi * k / 20) * math.sin(now * 70 + i),
                           (H.STRING_TOP + (H.STRING_BOTTOM - H.STRING_TOP) * k / 20) * H_) for k in range(21)]
            glow(p, [QLineF(a, b) for a, b in zip(pts, pts[1:])], col, 1.8)
        super().paint(p, W, H_, main)


CHORDS = {"Open": (40, 45, 50, 55, 59, 64), "E": (40, 47, 52, 56, 59, 64), "Am": (45, 45, 52, 57, 60, 64),
          "C": (48, 48, 52, 55, 60, 64), "G": (43, 47, 50, 55, 59, 67), "D": (50, 50, 50, 57, 62, 66),
          "F": (41, 48, 53, 57, 60, 65), "Em": (40, 47, 52, 55, 59, 64)}


class Guitar(Experience):
    name, category, order = "Guitar", "Music", 2
    help = "pick a chord on the left, then strum across the six strings"

    def __init__(self, lab=None):
        super().__init__(lab)
        self.chord, self.electric = "Open", False
        self.rang = [0.0] * 6
        self.last: dict = {}
        for i, c in enumerate(CHORDS):
            self.buttons.append(Button(c, .07, .2 + i * .085, lambda c=c: setattr(self, "chord", c), h=.07,
                                       on=lambda c=c: self.chord == c))
        self.buttons.append(Button("Electric", .9, .11, lambda: setattr(self, "electric", not self.electric),
                                   on=lambda: self.electric))

    @staticmethod
    def y_of(i):
        return .32 + i * .09

    def gesture(self, action):
        if action in ("next_tool", "previous_tool"):
            names = list(CHORDS)
            self.chord = names[(names.index(self.chord) + (1 if action == "next_tool" else -1)) % len(names)]
            self.say(f"chord {self.chord}")

    def hands(self, hands, aspect, now):
        seen = {}
        for h in hands:
            for t, (x, y) in enumerate(h.tips):
                key = (h.key, t)
                seen[key] = (x, y)
                if key in self.last and .18 < x < .95:
                    py = self.last[key][1]
                    for i in range(6):
                        sy = self.y_of(i)
                        if (py - sy) * (y - sy) <= 0 and py != y and now - self.rang[i] > .09:
                            self.rang[i] = now
                            self.play(CHORDS[self.chord][i], max(.4, min(1, abs(y - py) * 14)),
                                      "synth" if self.electric else "guitar")
        self.last = seen

    def paint(self, p, W, H_, main):
        now = time.monotonic()
        for i in range(6):
            y, age = self.y_of(i) * H_, now - self.rang[i]
            amp = max(0, 1 - age * 2) * 10
            pts = [QPointF(W * (.18 + .77 * k / 24), y + amp * math.sin(math.pi * k / 24) * math.sin(now * 80 + i))
                   for k in range(25)]
            glow(p, [QLineF(a, b) for a, b in zip(pts, pts[1:])],
                 QColor("#ffd166") if age < .35 else main, 3.2 - i * .4)
        super().paint(p, W, H_, main)
        text(p, W * .56, H_ * .22, f"chord: {self.chord}", main, 12)


class Piano(Experience):
    name, category, order = "Piano", "Music", 3
    help = "move fingertips down onto the keys · several fingers make chords"
    SOUNDS = ("piano", "organ", "synth", "bells")
    TOP, BOTTOM = .55, .9

    def __init__(self, lab=None):
        super().__init__(lab)
        self.octave, self.sound = 4, 0
        self.pressed: dict = {}                 # finger → key number
        self.buttons = [Button("Octave -", .34, .11, lambda: self._oct(-1)),
                        Button("Octave +", .45, .11, lambda: self._oct(1)),
                        Button("Sound", .6, .11, self._sound)]
        whites = [0, 2, 4, 5, 7, 9, 11, 12, 14, 16, 17, 19, 21, 23]
        self.white = [(n, .06 + i * .0629, .0629) for i, n in enumerate(whites)]
        self.black = [(n + 1, x + w * .68, w * .64) for n, x, w in self.white if n % 12 not in (4, 11) and n < 23]

    def _oct(self, d):
        self.octave = max(2, min(6, self.octave + d))
        self.say(f"octave {self.octave}")

    def _sound(self):
        self.sound = (self.sound + 1) % len(self.SOUNDS)
        self.say(f"sound: {self.SOUNDS[self.sound]}")

    def gesture(self, action):
        if action in ("next_tool", "activate"):
            self._sound()

    def key_at(self, x, y):
        if not self.TOP <= y <= self.BOTTOM:
            return None
        if y < self.TOP + (self.BOTTOM - self.TOP) * .6:
            for n, kx, w in self.black:
                if kx <= x < kx + w:
                    return n
        return next((n for n, kx, w in self.white if kx <= x < kx + w), None)

    def hands(self, hands, aspect, now):
        down = {}
        for h in hands:
            for t, (x, y) in enumerate(h.tips):
                n = self.key_at(x, y)
                if n is not None:
                    key = (h.key, t)
                    down[key] = n
                    if self.pressed.get(key) != n:
                        self.play(12 * (self.octave + 1) + n, .8, self.SOUNDS[self.sound])
        self.pressed = down

    def paint(self, p, W, H_, main):
        lit = set(self.pressed.values())
        for keys, height, base in ((self.white, 1.0, 40), (self.black, .6, 190)):
            for n, x, w in keys:
                fill = QColor("#ffd166") if n in lit else QColor(main) if base == 40 else QColor("#05121f")
                fill.setAlpha(150 if n in lit else base)
                p.setPen(QPen(main, 1.3))
                p.setBrush(fill)
                p.drawRect(QRectF(x * W, self.TOP * H_, w * W, (self.BOTTOM - self.TOP) * H_ * height))
        p.setBrush(Qt.BrushStyle.NoBrush)
        super().paint(p, W, H_, main)


class Drums(Experience):
    name, category, order = "Drums", "Music", 4
    help = "strike the pads with a downward flick"
    PADS = (("Hat", 42, .2, .42), ("Snare", 38, .36, .68), ("Kick", 36, .52, .78), ("Tom", 45, .68, .66),
            ("Low tom", 41, .82, .44))
    R = .1

    def __init__(self, lab=None):
        super().__init__(lab)
        self.inside: set = set()
        self.hit_at = {}
        self.last: dict = {}

    def hands(self, hands, aspect, now):
        seen, inside = {}, set()
        for h in hands:
            x, y = h.tips[1] if len(h.tips) > 1 else (h.x, h.y)      # the index finger is the stick
            seen[h.key] = y
            for name, midi, px, py in self.PADS:
                if math.hypot((x - px) * aspect, y - py) < self.R:
                    inside.add((h.key, name))
                    dy = y - self.last.get(h.key, y)
                    if (h.key, name) not in self.inside and dy > .004:
                        self.hit_at[name] = now
                        self.play(midi, max(.5, min(1, dy * 20)), "drum")
        self.inside, self.last = inside, seen

    def paint(self, p, W, H_, main):
        now = time.monotonic()
        for name, _m, px, py in self.PADS:
            hot = now - self.hit_at.get(name, 0) < .18
            col = QColor("#ffd166") if hot else main
            fill = QColor(col)
            fill.setAlpha(120 if hot else 30)
            p.setPen(QPen(col, 2.5))
            p.setBrush(fill)
            p.drawEllipse(QPointF(px * W, py * H_), self.R * H_, self.R * H_ * .8)
            text(p, px * W, py * H_, name, col, 11)
        p.setBrush(Qt.BrushStyle.NoBrush)
