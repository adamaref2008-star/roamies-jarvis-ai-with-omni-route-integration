"""Energy, Control and Playground: particles, hands-free media buttons, things to throw."""
from __future__ import annotations

import math
import random

import numpy as np
from PyQt6.QtCore import QPointF, Qt
from PyQt6.QtGui import QColor, QPen

from holo.base import PALETTE, Button, Experience, text


class Particles(Experience):
    name, category, order = "Particle lab", "Energy", 1
    help = "open palm pushes · pinch pulls into an orbit · point leaves a trail · fist = burst"

    def __init__(self, lab=None, count=700):
        super().__init__(lab)
        self.rng = np.random.default_rng(1)
        self.pos = self.rng.random((count, 2))
        self.vel = self.rng.normal(0, .002, (count, 2))
        self.forces: list = []

    def gesture(self, action):
        if action == "activate":
            a = self.rng.random(len(self.pos)) * 2 * math.pi
            self.vel += np.c_[np.cos(a), np.sin(a)] * .02

    def hands(self, hands, aspect, now):
        for h in hands:
            d = (np.array([h.x, h.y]) - self.pos) * (aspect, 1)
            r = np.linalg.norm(d, axis=1) + 1e-6
            u = d / r[:, None]
            near = np.clip(1 - r / .35, 0, 1)[:, None]
            if h.pinch:
                self.vel *= 1 - .18 * near                  # drag, so they are caught, not flung past
                self.vel += (u * .0022 + u[:, ::-1] * (-1, 1) * .0009) * near / (aspect, 1)
            elif h.gesture == "open":
                self.vel -= u * near * .006 / (aspect, 1)
            elif h.gesture == "point":
                idx = self.rng.integers(0, len(self.pos), 8)
                self.pos[idx] = (h.x, h.y) + self.rng.normal(0, .006, (8, 2))
                self.vel[idx] = self.rng.normal(0, .0025, (8, 2))
        self.pos += self.vel
        self.vel *= .97
        self.vel += self.rng.normal(0, .00012, self.vel.shape)
        out = (self.pos < 0) | (self.pos > 1)
        self.vel[out] *= -1
        self.pos = np.clip(self.pos, 0, 1)

    def paint(self, p, W, H_, main):
        speed = np.linalg.norm(self.vel, axis=1)
        for sel, col, size in ((speed < .004, main, 2.2), (speed >= .004, QColor("#ffd166"), 3.4)):
            c = QColor(col)
            c.setAlpha(210)
            pen = QPen(c, size)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            for x, y in self.pos[sel]:
                p.drawPoint(QPointF(x * W, y * H_))


class Sandbox(Experience):
    name, category, order = "Physics sandbox", "Playground", 1
    help = "pinch a ball and throw it · pinch empty space for a new one · fist = zero gravity"

    def __init__(self, lab=None):
        super().__init__(lab)
        self.balls = [self._ball(.3 + i * .2, .3) for i in range(3)]
        self.held: dict = {}
        self.gravity = True

    @staticmethod
    def _ball(x, y):
        return {"x": x, "y": y, "vx": random.uniform(-.006, .006), "vy": 0.0, "r": random.uniform(.045, .07),
                "c": random.choice(PALETTE[:5])}

    def gesture(self, action):
        if action == "activate":
            self.gravity = not self.gravity
            self.say("gravity on" if self.gravity else "zero gravity")

    def hands(self, hands, aspect, now):
        live = {h.key for h in hands if h.pinch}
        for k in [k for k in self.held if k not in live]:
            self.held.pop(k)
        for h in hands:
            if not h.pinch:
                continue
            b = self.held.get(h.key)
            if b is None:
                b = next((b for b in self.balls if math.hypot((h.x - b["x"]) * aspect, h.y - b["y"]) < b["r"] * 1.3), None)
                if b is None and len(self.balls) < 25:
                    b = self._ball(h.x, h.y)
                    self.balls.append(b)
                self.held[h.key] = b
            if b is not None:
                b["vx"], b["vy"] = (h.x - b["x"]) * .7, (h.y - b["y"]) * .7     # the throw
                b["x"], b["y"] = h.x, h.y
        held = [id(b) for b in self.held.values() if b is not None]
        for b in self.balls:
            if id(b) in held:
                continue
            if self.gravity:
                b["vy"] += .0016
            b["x"] += b["vx"]
            b["y"] += b["vy"]
            rx = b["r"] / aspect
            if not rx <= b["x"] <= 1 - rx:
                b["vx"] *= -.85
                b["x"] = min(1 - rx, max(rx, b["x"]))
            if not b["r"] <= b["y"] <= .96 - b["r"]:
                b["vy"] *= -.82
                b["vx"] *= .99
                b["y"] = min(.96 - b["r"], max(b["r"], b["y"]))
        for i, a in enumerate(self.balls):                                 # they knock into each other
            for b in self.balls[i + 1:]:
                dx, dy = (b["x"] - a["x"]) * aspect, b["y"] - a["y"]
                d = math.hypot(dx, dy) or 1e-6
                over = a["r"] + b["r"] - d
                if over > 0:
                    nx, ny = dx / d, dy / d
                    rel = (b["vx"] - a["vx"]) * aspect * nx + (b["vy"] - a["vy"]) * ny
                    if rel < 0:
                        for s, ball in ((1, a), (-1, b)):
                            ball["vx"] += s * rel * nx * .92 / aspect
                            ball["vy"] += s * rel * ny * .92
                    for s, ball in ((-1, a), (1, b)):
                        ball["x"] += s * nx * over / 2 / aspect
                        ball["y"] += s * ny * over / 2

    def paint(self, p, W, H_, main):
        for b in self.balls:
            col = QColor(b["c"])
            fill = QColor(col)
            fill.setAlpha(60)
            p.setPen(QPen(col, 2.4))
            p.setBrush(fill)
            p.drawEllipse(QPointF(b["x"] * W, b["y"] * H_), b["r"] * H_, b["r"] * H_)
        p.setBrush(Qt.BrushStyle.NoBrush)


class AirControls(Experience):
    name, category, order = "Air controls", "Control", 1
    help = "pinch a tile: it presses that key on your PC"
    KEYS = (("Play / Pause", "playpause"), ("Previous", "prevtrack"), ("Next", "nexttrack"),
            ("Volume -", "volumedown"), ("Mute", "volumemute"), ("Volume +", "volumeup"),
            ("Show desktop", ("win", "d")), ("Screenshot", ("win", "printscreen")), ("Task view", ("win", "tab")))

    def __init__(self, lab=None, send=None):
        super().__init__(lab)
        self.send = send or self._send
        for i, (label, key) in enumerate(self.KEYS):
            self.buttons.append(Button(label, .28 + (i % 3) * .22, .3 + (i // 3) * .2,
                                       lambda k=key, t=label: self._press(k, t), w=.18, h=.14))

    @staticmethod
    def _send(key):
        import pyautogui
        pyautogui.hotkey(*key) if isinstance(key, tuple) else pyautogui.press(key)

    def _press(self, key, label):
        try:
            self.send(key)
            self.say(label)
        except Exception as e:
            self.say(f"couldn't: {e}")

    def paint(self, p, W, H_, main):
        super().paint(p, W, H_, main)
        text(p, W / 2, H_ * .88, "Media keys work in whatever is playing on your PC", main, 10, 500, False)
