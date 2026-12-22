"""Surge: anime-style powers of the lab's own. Big, loud, and they move the shared world."""
from __future__ import annotations

import math
import random

import numpy as np
from PyQt6.QtCore import QLineF, QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QLinearGradient, QPen

from holo.arcane import Powered
from holo.base import Button, glow, text
from holo.fx import light, lightning, seal

AURA = ("#19e3b1", "#6a7bff", "#ff5ac8")          # colour by how charged you are


class Surge(Powered):
    name, category, order = "Surge", "Energy", -3
    help = ("two fists = power up · both palms high = sky pillar · clap = thunderclap · palms slam down = quake · "
            "point = storm serpent · fast flick = crystal volley · point high, swipe down = meteors")

    def __init__(self, lab=None):
        super().__init__(lab)
        self.rng = random.Random(12)
        self.trails: dict = {}
        self.level = 0.0
        self.auras: list = []
        self.pillar = None                 # [x, frames left]
        self.raised = 0.0
        self.serpent: list = []
        self.serpent_on = False
        self.shards: list = []
        self.meteors: list = []
        self.cracks: list = []
        self.called = None                 # when a hand last pointed high
        self.cool: dict = {}
        row = [("Meteors", self.meteor_shower), ("Sky pillar", lambda: self.sky_pillar(.5)),
               ("Quake", lambda: self.quake(1.0)), ("Add objects", self.add), ("Clear", lambda: self.world.clear())]
        for i, (label, fn) in enumerate(row):
            self.buttons.append(Button(label, .26 + i * .12, .915, fn, w=.11))

    def add(self):
        for i in range(5):
            self.world.spawn("rock" if i % 2 else "block", self.world.aspect * (.18 + i * .16), .7)

    def ready(self, key, now, wait) -> bool:
        if now - self.cool.get(key, -99) < wait:
            return False
        self.cool[key] = now
        return True

    # ── the powers ──
    def sky_pillar(self, x):
        self.pillar = [x, 70]
        self.boom(x, .88, "#8fe8ff", 2.0)
        self.play(96, 1.0, "bells")
        self.say("SKY PILLAR")

    def thunderclap(self, x, y):
        w = self.world
        w.blast(x * w.aspect, y, .05 + .03 * self.level, .9, "#ffffff")
        self.boom(x, y, "#9fd0ff", 1.2 + self.level)
        for i in range(8):
            a = i * math.tau / 8 + self.rng.random()
            self.bolt((x, y), (x + math.cos(a) * .4, y + math.sin(a) * .5), "#8fc4ff", 2.6)
        self.say("THUNDERCLAP")

    def quake(self, strength):
        w = self.world
        self.cracks = [[self.rng.random(), [(0.0, 0.0)], 80] for _ in range(7)]
        for crack in self.cracks:
            x = y = 0.0
            for _ in range(8):
                x += self.rng.uniform(-.03, .03)
                y -= self.rng.uniform(.004, .03)
                crack[1].append((x, y))
        for body in w.bodies:
            body["frozen"] = 0
            body["v"][1] -= self.rng.uniform(.018, .034) * strength
        for i in range(8):
            self.sparks(i / 7, .9, 14, "#d9a066", speed=.01, up=.012, size=.02)
            if getattr(self.lab, "fx", None):
                self.lab.fx.puff(i / 7, .9, .09)
        fx = getattr(self.lab, "fx", None)
        if fx:
            fx.shake = 1.0
        self.play(36, 1.0, "drum")
        self.say("QUAKE")

    def meteor_shower(self):
        for i in range(9):
            x = self.rng.uniform(.1, .95)
            self.meteors = self.meteors[-20:] + [[x + .18, -.1 - i * .09, -.006, .019, self.rng.uniform(.018, .034)]]
        self.say("METEOR SHOWER")

    def volley(self, x, y, dx, dy):
        n = math.hypot(dx, dy) or 1.0
        angle = math.atan2(dy / n, dx / n)
        for i in range(-3, 4):
            a = angle + i * .09
            self.shards = self.shards[-40:] + [[x, y, math.cos(a) * .032, math.sin(a) * .032, 40]]
        self.play(88, .7, "bells")

    # ── reading the hands ──
    def hands(self, hands, aspect, now):
        self.frame(hands, aspect, now)
        w = self.world
        pos = {h.key: (h.x, h.y) for h in hands}
        for k in [k for k in self.trails if k not in pos]:
            self.trails.pop(k)
        fists = [h for h in hands if h.gesture == "fist"]
        opens = [h for h in hands if h.gesture == "open"]
        self.auras = []

        # power up
        if len(fists) == 2:
            self.level = min(1.0, self.level + .012)
            colour = AURA[min(2, int(self.level * 3))]
            for h in fists:
                self.auras.append((h.x, h.y, colour))
                self.sparks(h.x, h.y, 3 + 6 * self.level, colour, speed=.004, up=.008 + .008 * self.level,
                            fall=-.0002, spread=.02)
            w.field("lift", (fists[0].x + fists[1].x) / 2 * aspect, .7, .9, .0004 + .0012 * self.level, 2, colour)
            fx = getattr(self.lab, "fx", None)
            if fx:
                fx.shake = max(fx.shake, self.level * .35)
        else:
            self.level = max(0.0, self.level - .003)

        moves = {}
        for h in hands:
            fast, before = self.speed(h.key, h.x * aspect, h.y, now)
            moves[h.key] = (fast, h.x * aspect - before[0], h.y - before[1])

        if len(opens) == 2:
            a, b = opens
            gap = math.hypot((a.x - b.x) * aspect, a.y - b.y)
            down = all(moves[h.key][2] > .09 and moves[h.key][0] > .9 for h in opens)
            if down and self.ready("quake", now, 1.5):
                self.quake(1.0 + self.level)
            elif a.y < .28 and b.y < .28:
                self.raised = self.raised or now
                if now - self.raised > .5 and self.ready("pillar", now, 3.0):
                    self.sky_pillar((a.x + b.x) / 2)
            else:
                self.raised = 0.0
            if gap < .2 and getattr(self, "_gap", 0) > .42 and self.ready("clap", now, 1.0):
                self.thunderclap((a.x + b.x) / 2, (a.y + b.y) / 2)
            self._gap = max(gap, getattr(self, "_gap", 0) * .9) if gap >= .2 else 0
        else:
            self.raised, self._gap = 0.0, 0

        if len(opens) == 1 and len(hands) == 1:
            h = opens[0]
            fast, dx, dy = moves[h.key]
            if fast > 1.8 and self.ready("volley", now, .5):
                self.volley(h.x, h.y, dx / aspect, dy)

        pointing = next((h for h in hands if h.gesture == "point"), None)
        if pointing:
            if pointing.y < .25:
                self.called = now
            elif self.called and now - self.called < .7 and pointing.y > .5 and self.ready("meteor", now, 3.0):
                self.meteor_shower()
                self.called = None
            self.serpent = (self.serpent + [(pointing.x, pointing.y)])[-28:]
            self.serpent_on = True
            self.sparks(pointing.x, pointing.y, 2, "#c59bff", speed=.006, size=.008)
        elif self.serpent_on:
            self.serpent_on = False
            self.strike()
        elif self.serpent:
            self.serpent = self.serpent[2:]
        self.advance()
        w.step()

    def strike(self):
        """The serpent leaps at the nearest object."""
        w = self.world
        if len(self.serpent) < 8 or not w.bodies:
            return
        head = np.array([self.serpent[-1][0] * w.aspect, self.serpent[-1][1]])
        target = min(w.bodies, key=lambda b: np.linalg.norm(b["p"] - head))
        x, y = target["p"][0] / w.aspect, target["p"][1]
        self.serpent += [(x, y)]
        w.shatter(target)
        self.boom(x, y, "#c59bff", 1.4)
        for dx in (-.08, .0, .11):
            self.bolt((x + dx, 0.0), (x, y), "#b08cff", 3.0)

    def advance(self):
        w = self.world
        if self.pillar:
            x, left = self.pillar
            self.pillar[1] -= 1
            for body in w.bodies:
                if abs(body["p"][0] - x * w.aspect) < .16:
                    body["v"][1] -= .004
                    body["frozen"] = 0
            self.sparks(x, .9, 9, "#8fe8ff", speed=.004, up=.02, fall=-.0002, spread=.05)
            if left <= 1:
                self.pillar = None
        for m in self.meteors:
            m[0] += m[2]
            m[1] += m[3]
            if m[1] > 0:
                self.sparks(m[0], m[1], 2, "#ff8a3d", speed=.002, size=m[4], fall=-.0001)
        for m in [m for m in self.meteors if m[1] >= .87]:
            self.boom(m[0], .88, "#ff8a3d", .9)
            w.blast(m[0] * w.aspect, .88, .03, .3, "#ff8a3d", breaking=True)
        self.meteors = [m for m in self.meteors if m[1] < .87]
        for s in self.shards:
            s[0] += s[2] / w.aspect
            s[1] += s[3]
            s[4] -= 1
            hit = w.at(s[0] * w.aspect, s[1], 1.0)
            if hit is not None and hit["kind"] != "shard":
                w.shatter(hit)
                s[4] = 0
        self.shards = [s for s in self.shards if s[4] > 0]
        for c in self.cracks:
            c[2] -= 1
        self.cracks = [c for c in self.cracks if c[2] > 0]

    def paint(self, p, W, H, main):
        w = self.world
        w.paint_back(p, W, H)
        if self.level > .05:
            light(p, W / 2, H * 1.05, H * (.4 + self.level), AURA[min(2, int(self.level * 3))], self.level * .5)
        w.paint(p, W, H)
        for x, pts, left in self.cracks:
            line = [QPointF((x + dx) * W, (.9 + dy) * H) for dx, dy in pts]
            glow(p, [QLineF(a, b) for a, b in zip(line, line[1:])], "#ffb060", left / 40)
        if self.pillar:
            x, left = self.pillar
            width = W * .075 * min(1.0, left / 25) * (1 + .1 * math.sin(left))
            g = QLinearGradient(x * W - width, 0, x * W + width, 0)
            for at, colour, alpha in ((0, "#2a7bff", 0), (.3, "#4fd2ff", 170), (.5, "#ffffff", 250),
                                      (.7, "#4fd2ff", 170), (1, "#2a7bff", 0)):
                c = QColor(colour)
                c.setAlpha(alpha)
                g.setColorAt(at, c)
            p.fillRect(QRectF(x * W - width, 0, 2 * width, H * .9), g)
            seal(p, x * W, H * .88, width * 2.4, "#6fdcff", w.t * 1.8, min(1.0, left / 20))
            for side in (0.0, math.pi):              # two ribbons winding up the column
                pts = [QPointF(x * W + math.sin(i * .45 - w.t * 9 + side) * width * 1.5, H * .9 - i * H * .03)
                       for i in range(31)]
                glow(p, [QLineF(a, b) for a, b in zip(pts, pts[1:])], "#bff4ff", 2)
            for _ in range(2):
                lightning(p, np.random.default_rng(self.rng.randrange(1 << 30)), (x * W, H * .9),
                          (x * W + self.rng.uniform(-3, 3) * width, self.rng.uniform(.1, .6) * H), "#7fd8ff", 1.2)
            light(p, x * W, H * .9, H * .25, "#8fe8ff", .9)
        for x, y, colour in self.auras:
            r = H * (.08 + .14 * self.level)
            seal(p, x * W, y * H, r * 1.5, colour, w.t * (1.5 + 3 * self.level), .35 + .65 * self.level)
            light(p, x * W, y * H, r * 2, colour, .6)
            if self.level > .45:                     # arcs crackle off a full charge
                for _ in range(2):
                    a = self.rng.uniform(0, math.tau)
                    lightning(p, np.random.default_rng(self.rng.randrange(1 << 30)), (x * W, y * H),
                              (x * W + math.cos(a) * r * 2, y * H + math.sin(a) * r * 2), colour, 1.0)
            for k in range(14):
                a = -math.pi / 2 + (k - 7) * .2
                flick = 1.2 + .7 * abs(math.sin(w.t * 9 + k * 1.7))
                glow(p, [QLineF(x * W + math.cos(a) * r * .5, y * H + math.sin(a) * r * .5,
                                x * W + math.cos(a) * r * flick, y * H + math.sin(a) * r * flick)], colour, 1.5)
        if len(self.auras) == 2 and self.level > .7:
            (ax, ay, ac), (bx, by, _c) = self.auras
            lightning(p, np.random.default_rng(self.rng.randrange(1 << 30)), (ax * W, ay * H), (bx * W, by * H), ac, 2.2)
        if len(self.serpent) > 1:
            n = len(self.serpent)
            for i, (x, y) in enumerate(self.serpent):
                wob = math.sin(w.t * 14 + i * .7) * H * .012
                light(p, x * W + wob, y * H + wob * .5, H * (.008 + .03 * i / n), "#9a6bff", .9)
            pts = [QPointF(x * W + self.rng.uniform(-7, 7), y * H + self.rng.uniform(-7, 7)) for x, y in self.serpent]
            glow(p, [QLineF(a, b) for a, b in zip(pts, pts[1:])], "#e4d4ff", 1.5)
        for x, y, vx, vy, _l in self.shards:
            glow(p, [QLineF(x * W, y * H, (x - vx * 1.6 / w.aspect) * W, (y - vy * 1.6) * H)], "#8affd8", 3)
            light(p, x * W, y * H, H * .025, "#19e3b1", .9)
        for x, y, _vx, _vy, r in self.meteors:
            light(p, x * W, y * H, r * H * 4, "#ff6a1f", .9)
            light(p, x * W, y * H, r * H * 1.6, "#ffe0a0", 1.0)
        for b in self.buttons:
            b.paint(p, W, H, main)
        if self.level > .02:
            p.fillRect(QRectF(W * .36, H * .125, W * .28 * self.level, 9), QColor(AURA[min(2, int(self.level * 3))]))
            text(p, W / 2, H * .16, f"POWER {int(self.level * 100)}%", "#ffffff", 11, 300)
