"""holo/physics.py — one shared world. Powers, elements and objects all act on it.

Positions are in units of the view's height: x runs 0..aspect, y runs 0..1.
"""
from __future__ import annotations

import math
import random

import numpy as np
from PyQt6.QtCore import QLineF, QPointF, Qt
from PyQt6.QtGui import QColor, QPen

from holo.base import PALETTE, glow, has

FLOOR = .9
LIMIT = 70

# A realm changes the look and the physics. Only numbers and colours: safe to generate.
REALMS = (
    {"name": "Laboratory", "back": "", "accent": "#22d3ff", "gravity": 1.0, "bounce": .75, "drift": 0.0, "motes": 0, "bolts": 0},
    {"name": "Star Ocean", "back": "#04031c", "accent": "#8fa8ff", "gravity": 0.0, "bounce": .95, "drift": .00005, "motes": 160, "bolts": 0},
    {"name": "Paper Library", "back": "#1a1006", "accent": "#ffd59a", "gravity": .25, "bounce": .45, "drift": 0.0, "motes": 90, "bolts": 0},
    {"name": "Thunder Steppe", "back": "#071420", "accent": "#bfe9ff", "gravity": 1.3, "bounce": .6, "drift": .00035, "motes": 110, "bolts": 1},
    {"name": "Violet Hollow", "back": "#12021f", "accent": "#d18bff", "gravity": -.18, "bounce": .85, "drift": 0.0, "motes": 130, "bolts": 0},
    {"name": "Lantern Shrine", "back": "#160505", "accent": "#ff9a5c", "gravity": .6, "bounce": .7, "drift": -.00008, "motes": 70, "bolts": 0},
)


def clean_realm(raw: dict) -> dict | None:
    """Turn anything (e.g. a model's answer) into a safe realm, or None."""
    if not isinstance(raw, dict) or not raw.get("name"):
        return None

    def num(key, low, high, default):
        try:
            v = float(raw.get(key, default))
            return max(low, min(high, v)) if math.isfinite(v) else default
        except (TypeError, ValueError):
            return default

    def colour(key, default):
        c = str(raw.get(key) or default)
        return c if QColor(c).isValid() else default

    return {"name": str(raw["name"])[:30], "back": colour("back", "#0a0418"), "accent": colour("accent", "#c59bff"),
            "gravity": num("gravity", -1.0, 2.0, 1.0), "bounce": num("bounce", 0.0, .98, .75),
            "drift": num("drift", -.001, .001, 0.0), "motes": int(num("motes", 0, 220, 100)),
            "bolts": int(num("bolts", 0, 1, 0))}


class World:
    def __init__(self):
        self.rng = random.Random(9)
        self.bodies: list[dict] = []
        self.fields: list[dict] = []
        self.rings: list[list] = []         # [x, y, radius, colour]
        self.held: dict = {}
        self.realm = dict(REALMS[0])
        self.gravity_on = True
        self.time = 1.0                     # 1 normal · 0 frozen · .3 slow
        self.aspect = 16 / 9
        self.t = 0.0
        self.strike = None
        self.events: list = []          # explosions for the effects engine
        for i in range(5):
            self.spawn("block" if i % 2 else "ball", .35 + i * .27, .3)

    # ── objects ──
    def spawn(self, kind="ball", x=.8, y=.3, r=None, colour=None, vx=0.0, vy=0.0, life=None) -> dict | None:
        if len(self.bodies) >= LIMIT:
            return None
        r = r or {"core": .08, "rock": .06, "shard": .018}.get(kind, self.rng.uniform(.035, .06))
        colour = colour or {"core": "#ffd166", "rock": "#b98d63"}.get(kind) or self.rng.choice(PALETTE[:5])
        body = {"p": np.array([x, y], float), "v": np.array([vx, vy], float), "r": r, "kind": kind,
                "col": colour, "frozen": 0, "a": 0.0, "life": life}
        self.bodies.append(body)
        return body

    def at(self, x, y, reach=1.25) -> dict | None:
        near = [(np.linalg.norm(b["p"] - (x, y)), i) for i, b in enumerate(self.bodies)]
        near = [(d, i) for d, i in near if d < self.bodies[i]["r"] * reach + .02]
        return self.bodies[min(near)[1]] if near else None

    def shatter(self, body) -> None:
        if not has(self.bodies, body) or body["kind"] == "shard":
            return
        self.bodies = [b for b in self.bodies if b is not body]
        self.events = self.events[-20:] + [(body["p"][0], body["p"][1], body["col"], .45)]
        for i in range(5):
            a = i * 1.2566 + self.rng.random()
            self.spawn("shard", *(body["p"] + (math.cos(a) * body["r"] * .6, math.sin(a) * body["r"] * .6)),
                       r=body["r"] * .4, colour=body["col"], vx=math.cos(a) * .012 + body["v"][0],
                       vy=math.sin(a) * .012 + body["v"][1], life=150)

    def blast(self, x, y, strength=.03, radius=.45, colour="#ffffff", breaking=False) -> None:
        self.rings.append([x, y, .02, colour])
        self.events = self.events[-20:] + [(x, y, colour, min(1.6, strength * 30))]
        for body in list(self.bodies):
            d = body["p"] - (x, y)
            dist = float(np.linalg.norm(d)) + 1e-6
            if dist < radius:
                body["frozen"] = 0
                body["v"] += d / dist * strength * (1 - dist / radius)
                if breaking and dist < radius * .5:
                    self.shatter(body)

    def cut(self, a, b) -> int:
        """Break whatever a stroke from a to b passes through."""
        a, b = np.array(a, float), np.array(b, float)
        line = b - a
        n = 0
        for body in list(self.bodies):
            k = max(0.0, min(1.0, float(np.dot(body["p"] - a, line) / max(1e-9, np.dot(line, line)))))
            if body["kind"] != "shard" and np.linalg.norm(a + line * k - body["p"]) < body["r"]:
                self.shatter(body)
                n += 1
        return n

    def field(self, kind, x, y, radius, strength, life=1, colour="#22d3ff") -> None:
        self.fields.append({"kind": kind, "p": np.array([x, y], float), "r": radius, "s": strength,
                            "life": life, "col": colour})

    def grab(self, hands) -> None:
        """Pinch picks an object up; letting go throws it."""
        live = {h.key: h for h in hands if h.pinch}
        self.held = {k: v for k, v in self.held.items() if k in live}
        for k, h in live.items():
            pos = np.array([h.x * self.aspect, h.y])
            if k not in self.held:
                self.held[k] = self.at(*pos)
            body = self.held[k]
            if body is not None:
                body["v"] = (pos - body["p"]) * .7
                body["p"] = pos
                body["frozen"] = 0

    def set_realm(self, realm: dict) -> None:
        self.realm = dict(realm)
        self.blast(self.aspect / 2, .5, .018, 2.0, realm["accent"])

    def clear(self) -> None:
        self.bodies, self.fields, self.rings, self.held = [], [], [], {}

    # ── one tick ──
    def step(self) -> None:
        self.t += .033
        k = self.time
        held = [id(b) for b in self.held.values() if b is not None]
        realm = self.realm
        gravity = .0016 * realm["gravity"] if self.gravity_on else 0.0
        for b in self.bodies:
            if b["life"] is not None:
                b["life"] -= k
            if id(b) in held or b["frozen"] > 0 or k <= 0:
                b["frozen"] = max(0, b["frozen"] - 1)
                continue
            b["v"][1] += gravity * k
            b["v"][0] += realm["drift"] * k
            for f in self.fields:
                d = f["p"] - b["p"]
                dist = float(np.linalg.norm(d)) + 1e-6
                if dist > f["r"]:
                    continue
                u = d / dist
                if f["kind"] == "pull":
                    b["v"] += (u * f["s"] + u[::-1] * (-1, 1) * f["s"] * .6) * k
                    b["v"] *= .96
                elif f["kind"] == "push":
                    b["v"] -= u * f["s"] * k
                elif f["kind"] == "lift":
                    b["v"][1] -= (gravity + f["s"]) * k
                elif f["kind"] == "mirror":            # bounce off the dome's surface
                    out = -u
                    b["p"] = f["p"] + out * f["r"]
                    b["v"] = out * max(f["s"], float(np.linalg.norm(b["v"])))
            b["v"] *= .995
            speed = float(np.linalg.norm(b["v"]))
            if speed > .06:
                b["v"] *= .06 / speed
            b["p"] += b["v"] * k
            b["a"] += b["v"][0] * k / max(.01, b["r"])
            r, bounce = b["r"], realm["bounce"]
            for axis, low, high in ((0, r, self.aspect - r), (1, r + .1, FLOOR - r)):
                if not low <= b["p"][axis] <= high:
                    b["p"][axis] = min(high, max(low, b["p"][axis]))
                    b["v"][axis] *= -bounce
                    if axis == 1:
                        b["v"][0] *= .985
        if k > 0:
            self._collide(held)
        self.bodies = [b for b in self.bodies if b["life"] is None or b["life"] > 0]
        for f in self.fields:
            f["life"] -= 1
        self.fields = [f for f in self.fields if f["life"] > 0]
        for ring in self.rings:
            ring[2] += .03
        self.rings = [r for r in self.rings if r[2] < 1.2]
        self.strike = None
        if realm["bolts"] and self.bodies and self.rng.random() < .012 * k:
            target = self.rng.choice(self.bodies)
            self.strike = (target["p"].copy(), 6)
            target["v"][1] -= .03

    def _collide(self, held) -> None:
        for i, a in enumerate(self.bodies):
            for b in self.bodies[i + 1:]:
                d = b["p"] - a["p"]
                dist = float(np.linalg.norm(d)) or 1e-6
                over = a["r"] + b["r"] - dist
                if over <= 0:
                    continue
                n = d / dist
                wa = 0.0 if id(a) in held or a["frozen"] else 1.0 / a["r"]
                wb = 0.0 if id(b) in held or b["frozen"] else 1.0 / b["r"]
                if not wa + wb:
                    continue
                a["p"] -= n * over * wa / (wa + wb)
                b["p"] += n * over * wb / (wa + wb)
                rel = float(np.dot(b["v"] - a["v"], n))
                if rel < 0:
                    j = -(1 + self.realm["bounce"]) * rel / (wa + wb)
                    a["v"] -= n * j * wa
                    b["v"] += n * j * wb

    # ── drawing ──
    def paint_back(self, p, W, H) -> None:
        realm = self.realm
        if not realm["back"]:
            return
        back = QColor(realm["back"])
        back.setAlpha(225)
        p.fillRect(0, 0, W, H, back)
        accent = QColor(realm["accent"])
        for i in range(realm["motes"]):
            x = (i * 0.6180339 + self.t * realm["drift"] * 90 + math.sin(self.t * .4 + i) * .004) % 1.0
            y = (i * 0.3819661 - self.t * (.006 + (i % 7) * .002)) % 1.0
            accent.setAlpha(60 + (i * 37) % 180)
            p.setPen(QPen(accent, 1 + i % 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawPoint(QPointF(x * W, y * H))
        accent.setAlpha(55)
        p.setPen(QPen(accent, 2))
        for k, sides in enumerate((3, 6, 9)):
            r = H * (.22 + k * .1)
            turn = self.t * (.12 if k % 2 == 0 else -.09)
            pts = [QPointF(W / 2 + math.cos(turn + i / sides * 6.2832) * r,
                           H / 2 + math.sin(turn + i / sides * 6.2832) * r) for i in range(sides + 1)]
            p.drawPolyline(pts)
            p.drawEllipse(QPointF(W / 2, H / 2), r, r)

    def paint(self, p, W, H) -> None:
        sx = lambda v: QPointF(float(v[0]) * H, float(v[1]) * H)
        floor = QColor(self.realm["accent"])
        floor.setAlpha(70)
        p.setPen(QPen(floor, 2))
        p.drawLine(QLineF(0, FLOOR * H, W, FLOOR * H))
        for f in self.fields:
            if f["kind"] == "mirror":
                continue
            c = QColor(f["col"])
            for k in range(3):
                c.setAlpha(150 - k * 40)
                p.setPen(QPen(c, 2))
                r = max(4, (f["r"] * .35) * H * ((self.t * 1.4 + k / 3) % 1.0 if f["kind"] == "push"
                                                  else 1 - (self.t * 1.4 + k / 3) % 1.0))
                p.drawEllipse(sx(f["p"]), r, r)
        for b in self.bodies:
            colour = QColor("#bfefff" if b["frozen"] else b["col"])
            fill = QColor(colour)
            fill.setAlpha(150 if b["frozen"] else 65)
            centre, r, a = sx(b["p"]), b["r"] * H, b["a"]
            p.setPen(QPen(colour, 2.2))
            p.setBrush(fill)
            if b["kind"] in ("block", "shard", "rock"):
                sides = {"block": 4, "shard": 3, "rock": 6}[b["kind"]]
                p.drawPolygon(*[QPointF(centre.x() + math.cos(a + .785 + i / sides * 6.2832) * r * 1.1,
                                        centre.y() + math.sin(a + .785 + i / sides * 6.2832) * r * 1.1)
                                for i in range(sides)])
            else:
                p.drawEllipse(centre, r, r)
                if b["kind"] == "core":
                    for k in (.7, .4):
                        p.drawEllipse(centre, r * k, r * k * (.4 + .6 * abs(math.sin(self.t * 3 + k * 5))))
        p.setBrush(Qt.BrushStyle.NoBrush)
        for x, y, r, col in self.rings:
            c = QColor(col)
            c.setAlpha(max(0, int(230 * (1 - r / 1.2))))
            p.setPen(QPen(c, 5))
            p.drawEllipse(sx((x, y)), r * H, r * H)
        if self.strike:
            end = self.strike[0]
            pts = [QPointF(float(end[0]) * H + (self.rng.uniform(-18, 18) if i < 8 else 0),
                           float(end[1]) * H * i / 8) for i in range(9)]
            glow(p, [QLineF(a, b) for a, b in zip(pts, pts[1:])], "#dff4ff", 2)
