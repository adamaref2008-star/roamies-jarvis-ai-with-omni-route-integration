"""Energy lab: orb, lightning, fire, shield, push, portals, black hole — all from your hands."""
from __future__ import annotations

import math

import numpy as np
from PyQt6.QtCore import QLineF, QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QPen, QRadialGradient

from holo.base import Button, Experience, glow, text
from holo.create import tidy

WORLDS = (("Deep space", "#05031a", "#ffffff"), ("Under the sea", "#021c2b", "#7de8ff"),
          ("Ember cavern", "#210802", "#ffb45c"), ("Glass forest", "#031a10", "#7dffa0"))


class Powers(Experience):
    name, category, order = "Powers", "Energy", 0
    help = ("palms together = orb, push to throw · two index fingers = lightning · one open palm = fire · "
            "arms wide = shield · draw a circle = portal")

    def __init__(self, lab=None):
        super().__init__(lab)
        self.rng = np.random.default_rng(2)
        self.sparks = np.zeros((0, 5))             # x, y, vx, vy, life
        self.orb = self.portal = self.shield = self.hole = None
        self.fire_on: list = []
        self.arcs: list = []
        self.thrown: list = []
        self.waves: list = []
        self.stroke: list = []
        self.sizes: dict = {}
        self.scenery, self.frozen, self.t, self.aspect = 0, False, 0.0, 16 / 9
        row = [("Freeze time", lambda: setattr(self, "frozen", not self.frozen)),
               ("Black hole", self.black_hole), ("World", self.next_world), ("Clear", self.clear)]
        for i, (label, fn) in enumerate(row):
            self.buttons.append(Button(label, .33 + i * .115, .9, fn, w=.105,
                                       on=(lambda: self.frozen) if label == "Freeze time" else
                                       (lambda: self.hole is not None) if label == "Black hole" else None))

    def clear(self):
        self.sparks = np.zeros((0, 5))
        self.orb = self.portal = self.hole = None
        self.thrown, self.waves, self.stroke = [], [], []

    def black_hole(self):
        self.hole = None if self.hole else (.5, .45)

    def next_world(self):
        self.scenery = (self.scenery + 1) % len(WORLDS)
        self.say(f"portal world: {WORLDS[self.scenery][0]}")

    def gesture(self, action):
        if action == "activate":
            self.burst(.5, .5, 160, .012)
        elif action == "undo":
            self.clear()
        elif action == "next_tool":
            self.next_world()

    def burst(self, x, y, n, speed, up=0.0, spread=0.0):
        a = self.rng.random(n) * 2 * math.pi
        v = self.rng.random(n) * speed
        new = np.c_[x + self.rng.normal(0, spread, n), y + self.rng.normal(0, spread, n),
                    np.cos(a) * v / self.aspect, np.sin(a) * v - up, self.rng.uniform(.5, 1.0, n)]
        self.sparks = np.vstack([self.sparks, new])[-900:]

    def dist(self, a, b):
        return math.hypot((a[0] - b[0]) * self.aspect, a[1] - b[1])

    def hands(self, hands, aspect, now):
        self.aspect = aspect
        flat = [h for h in hands if h.gesture in ("open", "other")]
        self.arcs, self.fire_on, self.shield = [], [], None
        # a push: an open palm coming quickly toward the camera grows fast
        pushed = None
        for h in flat:
            trail = [s for s in self.sizes.get(h.key, []) if now - s[0] < .3] + [(now, h.size)]
            self.sizes[h.key] = trail
            if len(trail) > 2 and h.size > trail[0][1] * 1.28:
                pushed, self.sizes[h.key] = h, []
        if len(flat) == 2:
            a, b = flat
            d = self.dist((a.x, a.y), (b.x, b.y))
            mid = ((a.x + b.x) / 2, (a.y + b.y) / 2)
            if d < .55:
                self.orb = (mid[0], mid[1], max(.03, d * .28))
            elif d > .95:
                self.shield, self.orb = (mid[0], mid[1], d / 2), None
        elif self.orb and pushed is None:
            self.orb = (self.orb[0], self.orb[1], self.orb[2] * .9) if self.orb[2] > .02 else None
        if pushed is not None:
            self.waves.append([pushed.x, pushed.y, .03])
            if self.orb:
                x, y, r = self.orb
                self.thrown.append([x, y, (x - .5) * .01, (y - .6) * .02, r, 1.0])
                self.orb = None
        elif len(flat) == 1 and len(hands) == 1 and flat[0].gesture == "open" and not self.frozen:
            h = flat[0]
            self.fire_on = [(h.x, h.y)]
            self.burst(h.x, h.y - .02, 14, .002, up=.008, spread=.018)
        points = [h for h in hands if h.gesture == "point"]
        if len(points) == 2:
            self.arcs.append(((points[0].x, points[0].y), (points[1].x, points[1].y)))
            self.stroke = []
        for h in hands:
            if h.gesture == "two" and len(h.tips) > 2:
                self.arcs.append((h.tips[1], h.tips[2]))
        if len(points) == 1:                                        # drawing a portal
            h = points[0]
            self.stroke = (self.stroke + [(h.x, h.y)])[-90:]
            if len(self.stroke) > 14 and self.dist(self.stroke[0], self.stroke[-1]) < .07:
                shape = tidy(self.stroke, aspect)
                if shape and shape[0] == "circle":
                    xs, ys = zip(*shape[1])
                    r = (max(ys) - min(ys)) / 2
                    if r > .07:
                        self.portal, self.stroke = ((max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2, r), []
                        self.say(f"portal open: {WORLDS[self.scenery][0]} — Clear closes it")
        elif not points:
            self.stroke = []
        for h in hands:                                             # pinch drags the black hole
            if h.pinch and self.hole:
                self.hole = (h.x, h.y)
        if not self.frozen:
            self.step()

    def step(self):
        self.t += .033
        if len(self.sparks):
            s = self.sparks
            if self.hole:
                d = (np.array(self.hole) - s[:, :2]) * (self.aspect, 1)
                r = np.linalg.norm(d, axis=1) + .02
                u = d / r[:, None]
                s[:, 2:4] += (u * .0009 / r[:, None] + u[:, ::-1] * (-1, 1) * .0006) / (self.aspect, 1)
                s[:, 4] += .02
                s = s[r > .045]
            if self.shield:
                x, y, r = self.shield
                d = (s[:, :2] - (x, y)) * (self.aspect, 1)
                hit = np.abs(np.linalg.norm(d, axis=1) - r) < .02
                s[hit, 2:4] *= -1
            s[:, :2] += s[:, 2:4]
            s[:, 4] -= .022
            self.sparks = s[s[:, 4] > 0]
        for w in self.waves:
            w[2] += .03
            if len(self.sparks):
                d = (self.sparks[:, :2] - w[:2]) * (self.aspect, 1)
                r = np.linalg.norm(d, axis=1) + 1e-6
                hit = np.abs(r - w[2]) < .04
                self.sparks[hit, 2:4] += d[hit] / r[hit, None] * .012 / (self.aspect, 1)
        self.waves = [w for w in self.waves if w[2] < .8]
        for o in self.thrown:
            o[0] += o[2]
            o[1] += o[3]
            o[5] -= .03
            self.burst(o[0], o[1], 6, .004, spread=o[4] * .3)
        self.thrown = [o for o in self.thrown if o[5] > 0]
        if self.hole and len(self.sparks) < 500:
            self.burst(float(self.rng.random()), float(self.rng.random()), 5, .001)

    # ── drawing ──
    def _ball(self, p, x, y, r, colour):
        g = QRadialGradient(QPointF(x, y), r)
        for at, alpha in ((0, 255), (.35, 190), (1, 0)):
            c = QColor("#ffffff" if at == 0 else colour)
            c.setAlpha(alpha)
            g.setColorAt(at, c)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(g)
        p.drawEllipse(QPointF(x, y), r, r)
        p.setBrush(Qt.BrushStyle.NoBrush)

    def _bolt(self, p, a, b, W, H_, colour):
        a, b = np.array([a[0] * W, a[1] * H_]), np.array([b[0] * W, b[1] * H_])
        n = np.array([-(b - a)[1], (b - a)[0]]) / max(1.0, np.linalg.norm(b - a))
        pts = [a + (b - a) * i / 14 + n * self.rng.normal(0, 14) * math.sin(math.pi * i / 14) for i in range(15)]
        glow(p, [QLineF(u[0], u[1], v[0], v[1]) for u, v in zip(pts, pts[1:])], colour, 1.4)

    def paint(self, p, W, H_, main):
        if self.portal:
            x, y, r = self.portal[0] * W, self.portal[1] * H_, self.portal[2] * H_
            _name, back, star = WORLDS[self.scenery]
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(back))
            p.drawEllipse(QPointF(x, y), r, r)
            for i in range(90):                             # things drifting toward you
                a, far = i * 2.399, (i * .137 + self.t * .25) % 1.0
                c = QColor(star)
                c.setAlpha(int(60 + 190 * far))
                p.setBrush(c)
                p.drawEllipse(QPointF(x + math.cos(a) * r * far, y + math.sin(a) * r * far), 1 + far * 3, 1 + far * 3)
            p.setBrush(Qt.BrushStyle.NoBrush)
            for k in range(3):
                p.setPen(QPen(QColor(("#ffd166", "#ff5d8f", "#22d3ff")[k]), 3))
                box = QRectF(x - r - k * 5, y - r - k * 5, 2 * (r + k * 5), 2 * (r + k * 5))
                for j in range(4):
                    p.drawArc(box, int((self.t * (120 - k * 50) + j * 90) * 16), 55 * 16)
        if self.hole:
            x, y = self.hole[0] * W, self.hole[1] * H_
            self._ball(p, x, y, H_ * .12, "#8a4dff")
            p.setBrush(QColor("#000000"))
            p.setPen(QPen(QColor("#c59bff"), 2))
            p.drawEllipse(QPointF(x, y), H_ * .045, H_ * .045)
            p.setBrush(Qt.BrushStyle.NoBrush)
        for x, y, _vx, _vy, life in self.sparks:
            c = QColor("#ffe08a" if life > .65 else "#ff7a30" if life > .3 else "#c43b6b")
            pen = QPen(c, 2 + life * 4)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.drawPoint(QPointF(x * W, y * H_))
        if self.orb:
            x, y, r = self.orb
            self._ball(p, x * W, y * H_, r * H_ * 1.7, "#22d3ff")
            for i in range(4):
                a = self.t * 5 + i * 1.57
                self._bolt(p, (x, y), (x + math.cos(a) * r / self.aspect, y + math.sin(a) * r), W, H_, "#7de8ff")
        for o in self.thrown:
            self._ball(p, o[0] * W, o[1] * H_, o[4] * H_ * 1.7 * o[5], "#22d3ff")
        if self.shield:
            x, y, r = self.shield
            for k, alpha in ((1.0, 230), (.82, 130), (.62, 70)):
                c = QColor("#22d3ff")
                c.setAlpha(alpha)
                p.setPen(QPen(c, 3))
                pts = [QPointF(x * W + math.cos(i * math.pi / 3 + self.t) * r * k * H_,
                               y * H_ + math.sin(i * math.pi / 3 + self.t) * r * k * H_) for i in range(7)]
                p.drawPolyline(pts)
        for x, y, r in self.waves:
            c = QColor("#ffffff")
            c.setAlpha(max(0, int(220 * (1 - r / .8))))
            p.setPen(QPen(c, 4))
            p.drawEllipse(QPointF(x * W, y * H_), r * H_, r * H_)
        for a, b in self.arcs:
            self._bolt(p, a, b, W, H_, "#c59bff")
            self._bolt(p, a, b, W, H_, "#22d3ff")
        if len(self.stroke) > 1:
            glow(p, [QLineF(a[0] * W, a[1] * H_, b[0] * W, b[1] * H_) for a, b in zip(self.stroke, self.stroke[1:])],
                 "#ffd166", 2)
        super().paint(p, W, H_, main)
