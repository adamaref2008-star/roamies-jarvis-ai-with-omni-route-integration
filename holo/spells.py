"""holo/spells.py — spells you can see in your hands. The lab's own art.

Every hand holds its element as a living orb. Pinch to charge it, flick and let go to throw it,
open your palm to spray it, or bring two charged hands together to merge them into one big cast.
Positions are in heights (x runs 0..aspect), like the physics world.
"""
from __future__ import annotations

import math

import numpy as np
from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPen, QPolygonF

from holo.fx import light, lightning

MAX_SHOTS = 8
CHARGE_TIME = 1.1            # seconds of pinching for a full charge
MERGE_NEAR = 0.24
THROW_SPEED = 0.45           # heights per second: slower than this is a release, not a throw


def _c(h: str, a: float = 1.0) -> QColor:
    c = QColor(h)
    c.setAlphaF(max(0.0, min(1.0, a)))
    return c


def _pen(p, colour, width, a=1.0):
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(_c(colour, a), max(1.0, width), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                  Qt.PenJoinStyle.RoundJoin))


def orb(p: QPainter, name: str, colour: str, x: float, y: float, r: float, t: float, rng) -> None:
    """The element itself, x, y, r in pixels. Each one has its own shape so you know it at a glance."""
    if name == "Shadow":
        p.setPen(Qt.PenStyle.NoPen)
        light(p, x, y, r * 2.6, colour, 0.8)
        p.setBrush(_c("#05000d", 0.95))
        p.drawEllipse(QPointF(x, y), r * 0.95, r * 0.95)
        _pen(p, colour, r * 0.14)
        for k in range(5):                                   # light being dragged in
            a = -t * 3 + k * math.tau / 5
            path = QPainterPath(QPointF(x + math.cos(a) * r * 2.1, y + math.sin(a) * r * 2.1))
            path.quadTo(QPointF(x + math.cos(a + .9) * r * 1.8, y + math.sin(a + .9) * r * 1.8),
                        QPointF(x + math.cos(a + 1.6) * r, y + math.sin(a + 1.6) * r))
            p.drawPath(path)
        p.drawEllipse(QPointF(x, y), r, r)
        return
    light(p, x, y, r * 2.4, colour, 0.85)
    light(p, x, y, r * 1.1, colour, 1.0)
    if name == "Fire":
        for layer, (tint, tall, wide) in enumerate((("#ff3a00", 2.7, 1.05), ("#ff9a1f", 2.0, 0.75),
                                                    ("#ffe9a0", 1.25, 0.45))):
            path = QPainterPath(QPointF(x - r * wide, y))
            for k in range(5):                               # tongues licking upwards
                u = (k + 0.5) / 5
                lick = math.sin(t * (9 + k) + k * 2 + layer)
                tip = QPointF(x + r * wide * (2 * u - 1) + lick * r * 0.3,
                              y - r * tall * math.sin(math.pi * u) * (0.8 + 0.28 * lick))
                base = QPointF(x + r * wide * (2 * (u + 0.1) - 1), y - r * 0.35 * math.sin(math.pi * u))
                path.quadTo(tip, base)
            path.lineTo(x + r * wide, y)
            path.arcTo(QRectF(x - r * wide, y - r * wide, 2 * r * wide, 2 * r * wide), 0, -180)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(_c(tint, 0.72))
            p.drawPath(path)
    elif name in ("Storm", "Plasma"):
        for k in range(5 if name == "Storm" else 7):
            a = rng.random() * math.tau
            far = r * (1.5 + rng.random() * 1.1)
            lightning(p, rng, (x, y), (x + math.cos(a) * far, y + math.sin(a) * far), colour, max(1.0, r * 0.07))
        if name == "Plasma":
            _pen(p, "#ffffff", r * 0.09, 0.85)
            p.drawEllipse(QPointF(x, y), r * 1.15, r * 1.15)
    elif name == "Ice":
        for k in range(8):
            a = t * 0.9 + k * math.tau / 8
            far = r * (2.1 if k % 2 == 0 else 1.5)
            shard = QPolygonF([QPointF(x + math.cos(a) * far, y + math.sin(a) * far),
                               QPointF(x + math.cos(a + .28) * r * .8, y + math.sin(a + .28) * r * .8),
                               QPointF(x + math.cos(a - .28) * r * .8, y + math.sin(a - .28) * r * .8)])
            p.setPen(QPen(_c("#ffffff", 0.95), 1.4))
            p.setBrush(_c(colour, 0.7))
            p.drawPolygon(shard)
    elif name == "Water":
        for n in range(3):
            path = QPainterPath()
            for k in range(33):
                a = k / 32 * math.tau
                q = r * (1.0 + n * 0.3 + 0.16 * math.sin(a * (3 + n) + t * (5 - n)))
                pt = QPointF(x + math.cos(a) * q, y + math.sin(a) * q)
                path.moveTo(pt) if k == 0 else path.lineTo(pt)
            _pen(p, "#dff3ff" if n == 0 else colour, r * (0.16 - n * 0.035), 0.95 - n * 0.25)
            p.drawPath(path)
    elif name == "Wind":
        for k in range(7):
            q = r * (0.7 + k * 0.24)
            _pen(p, colour, r * 0.11, 0.95 - k * 0.1)
            p.drawArc(QRectF(x - q, y - q * 0.55, 2 * q, q * 1.1), int((t * 420 + k * 63) % 360) * 16, 190 * 16)
    elif name == "Earth":
        for k in range(6):
            a = t * 2.2 + k * math.tau / 6
            cx, cy = x + math.cos(a) * r * 1.7, y + math.sin(a) * r * 1.7 * 0.6
            s = r * (0.34 + 0.12 * (k % 3))
            p.setPen(QPen(_c("#ffe0a0"), 1.5))
            p.setBrush(_c("#6b4a28"))
            p.drawPolygon(QPolygonF([QPointF(cx + math.cos(i * math.tau / 5 + a) * s * (1 + .3 * (i % 2)),
                                             cy + math.sin(i * math.tau / 5 + a) * s * (1 + .3 * (i % 2)))
                                     for i in range(5)]))
    elif name == "Light":
        for k in range(12):
            a = t * 0.8 + k * math.tau / 12
            far = r * (1.8 + 0.9 * abs(math.sin(t * 4 + k)))
            _pen(p, "#ffffff" if k % 2 else colour, r * 0.09, 0.9)
            p.drawLine(QPointF(x + math.cos(a) * r, y + math.sin(a) * r),
                       QPointF(x + math.cos(a) * far, y + math.sin(a) * far))
    elif name == "Gravity":
        for k in range(4):
            u = (t * 0.9 + k / 4) % 1.0
            _pen(p, colour, r * 0.12 * u + 1, u)
            q = r * (2.4 - 1.9 * u)                          # rings falling inwards
            p.drawEllipse(QPointF(x, y), q, q)
    light(p, x, y, r * 0.6, "#ffffff", 0.9)


class Spells:
    """What the hands are holding, throwing and spraying."""

    def __init__(self):
        self.held: dict = {}      # hand key -> {x, y, charge, pinching, trail}
        self.shots: list = []     # {x, y, vx, vy, size, names, age, trail}
        self.merged = None        # {x, y, charge, trail, keys}
        self.sprays: list = []    # (x, y, dx, dy, name)
        self.t = 0.0
        self.rng = np.random.default_rng(4)

    def clear(self) -> None:
        self.held, self.shots, self.merged, self.sprays = {}, [], None, []

    @staticmethod
    def _velocity(trail) -> tuple[float, float]:
        if len(trail) < 2 or trail[-1][0] - trail[0][0] < 0.03:
            return 0.0, 0.0
        dt = trail[-1][0] - trail[0][0]
        return (trail[-1][1] - trail[0][1]) / dt, (trail[-1][2] - trail[0][2]) / dt

    def _throw(self, x, y, trail, size, names, out):
        vx, vy = self._velocity(trail)
        speed = math.hypot(vx, vy)
        if speed < THROW_SPEED:                       # let go while still: it goes off right there
            out.append((x, y, size, names))
            return
        k = min(2.4, max(0.9, speed * 1.2)) / speed / 30.0
        self.shots = (self.shots + [{"x": x, "y": y, "vx": vx * k, "vy": vy * k, "size": size,
                                     "names": names, "age": 0, "trail": []}])[-MAX_SHOTS:]

    def update(self, hands, aspect: float, now: float, names: tuple, bodies: list) -> tuple[list, list]:
        """One frame. Returns (bursts, sprays): where to set the element off."""
        dt = min(0.1, max(0.0, now - self.t)) if self.t else 1 / 30
        self.t = now
        bursts, self.sprays = [], []
        live = set()
        for h in hands:
            x, y = h.x * aspect, h.y
            live.add(h.key)
            s = self.held.setdefault(h.key, {"x": x, "y": y, "charge": 0.0, "pinching": False, "trail": []})
            was = s["pinching"]
            s["x"], s["y"], s["pinching"] = x, y, bool(h.pinch)
            s["trail"] = [q for q in s["trail"] if now - q[0] < 0.16] + [(now, x, y)]
            if h.pinch:
                s["charge"] = min(1.0, s["charge"] + dt / CHARGE_TIME)
            elif was:
                if not self.merged or h.key not in self.merged["keys"]:
                    self._throw(x, y, s["trail"], 1.0 + 1.2 * s["charge"], names, bursts)
                s["charge"] = 0.0
            elif h.gesture in ("open", "point"):
                vx, vy = self._velocity(s["trail"])
                d = math.hypot(vx, vy)
                dx, dy = (vx / d, vy / d) if d > 0.25 else (0.0, -1.0)
                self.sprays.append((x, y, dx, dy, names[0]))
        for key in [k for k in self.held if k not in live]:
            del self.held[key]

        charging = [(k, s) for k, s in self.held.items() if s["pinching"]]
        if self.merged:
            if all(k in self.held and self.held[k]["pinching"] for k in self.merged["keys"]):
                a, b = (self.held[k] for k in self.merged["keys"])
                m = self.merged
                m["x"], m["y"] = (a["x"] + b["x"]) / 2, (a["y"] + b["y"]) / 2
                m["charge"] = min(1.0, m["charge"] + dt / CHARGE_TIME)
                m["trail"] = [q for q in m["trail"] if now - q[0] < 0.16] + [(now, m["x"], m["y"])]
            else:                                     # either hand lets go: the big one flies
                m, self.merged = self.merged, None
                self._throw(m["x"], m["y"], m["trail"], 2.6 + 1.6 * m["charge"], names, bursts)
                for k in m["keys"]:
                    if k in self.held:
                        self.held[k].update(charge=0.0, pinching=False)
        elif len(charging) >= 2:
            (ka, a), (kb, b) = charging[:2]
            if math.hypot(a["x"] - b["x"], a["y"] - b["y"]) < MERGE_NEAR:
                self.merged = {"keys": (ka, kb), "x": (a["x"] + b["x"]) / 2, "y": (a["y"] + b["y"]) / 2,
                               "charge": (a["charge"] + b["charge"]) / 2, "trail": []}

        flying = []
        for s in self.shots:
            s["trail"] = (s["trail"] + [(s["x"], s["y"])])[-9:]
            s["x"] += s["vx"]
            s["y"] += s["vy"]
            s["age"] += 1
            reach = 0.028 * s["size"]
            hit = any(math.hypot(b["p"][0] - s["x"], b["p"][1] - s["y"]) < reach + b["r"] for b in bodies)
            edge = not (0.02 < s["x"] < aspect - 0.02 and 0.02 < s["y"] < 0.9)
            if hit or edge or s["age"] > 45:
                bursts.append((min(max(s["x"], 0.02), aspect - 0.02), min(max(s["y"], 0.02), 0.9),
                               s["size"], s["names"]))
            else:
                flying.append(s)
        self.shots = flying
        return bursts, self.sprays

    def paint(self, p: QPainter, H: int, names: tuple, colours: dict) -> None:
        t = self.t
        merged = self.merged["keys"] if self.merged else ()
        for n, (key, s) in enumerate(self.held.items()):
            name = names[n % len(names)]              # a mixture: one element in each hand
            colour = colours[name]
            x, y = s["x"] * H, s["y"] * H
            if key in merged:
                lightning(p, self.rng, (x, y), (self.merged["x"] * H, self.merged["y"] * H), colour, 2.6)
                continue
            r = H * (0.030 + 0.034 * s["charge"])
            orb(p, name, colour, x, y, r, t + n, self.rng)
            if s["charge"] > 0.02:                    # how charged: a ring that closes
                _pen(p, "#ffffff", 3, 0.9)
                p.drawArc(QRectF(x - r * 2.5, y - r * 2.5, r * 5, r * 5), 90 * 16, int(-360 * s["charge"] * 16))
        if self.merged:
            m = self.merged
            x, y, r = m["x"] * H, m["y"] * H, H * (0.07 + 0.05 * m["charge"])
            orb(p, names[0], colours[names[0]], x, y, r, t, self.rng)
            if len(names) > 1:
                orb(p, names[1], colours[names[1]], x, y, r * 0.65, -t, self.rng)
            _pen(p, "#ffffff", 4, 0.9)
            p.drawArc(QRectF(x - r * 2.4, y - r * 2.4, r * 4.8, r * 4.8), 90 * 16, int(-360 * m["charge"] * 16))
        for x, y, dx, dy, name in self.sprays:
            self._spray(p, name, colours[name], x * H, y * H, dx, dy, H)
        for s in self.shots:
            name, colour = s["names"][0], colours[s["names"][0]]
            r = H * 0.024 * s["size"]
            for i, (x, y) in enumerate(s["trail"]):
                u = (i + 1) / (len(s["trail"]) + 1)
                light(p, x * H, y * H, r * (0.5 + 1.3 * u), colours[s["names"][-1]], 0.25 + 0.6 * u)
            orb(p, name, colour, s["x"] * H, s["y"] * H, r, t * 2, self.rng)

    def _spray(self, p, name, colour, x, y, dx, dy, H):
        """A stream pouring out of the palm."""
        long, side = H * 0.30, (-dy, dx)
        if name in ("Storm", "Plasma"):
            for _ in range(4):
                off = self.rng.uniform(-0.45, 0.45)
                lightning(p, self.rng, (x, y), (x + (dx + side[0] * off) * long, y + (dy + side[1] * off) * long),
                          colour, 2.4)
            return
        for k in range(18):
            u = (self.t * 1.9 + k / 18) % 1.0
            off = math.sin(k * 2.4 + self.t * 7) * u * 0.26
            px, py = x + (dx + side[0] * off) * long * u, y + (dy + side[1] * off) * long * u
            light(p, px, py, H * (0.012 + 0.048 * u), colour, 0.95 * (1 - u))
            if name == "Ice" and k % 3 == 0:
                _pen(p, "#ffffff", 2, 1 - u)
                p.drawLine(QPointF(px - dx * 14, py - dy * 14), QPointF(px + dx * 14, py + dy * 14))
            elif name == "Fire" and k % 2 == 0:
                light(p, px, py, H * 0.012 * (1 - u) + 2, "#ffe9a0", 1 - u)
