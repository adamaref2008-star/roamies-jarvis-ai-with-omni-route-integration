"""Anime arena: hand-sign techniques, a charged beam, a power form, a summon and ink imps to fight.

Every technique, creature and name here is the lab's own.
"""
from __future__ import annotations

import math
import random

import numpy as np
from PyQt6.QtCore import QLineF, QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QPainterPath, QPen, QPolygonF

from holo import elements_arena as element_kit
from holo.arcane import Powered
from holo.base import Button, glow, text
from holo.fx import light, lightning, seal

# three signs in a row → technique
SIGNS = {("fist", "two", "open"): ("EMBER KOI", "#ff7a30"),
         ("two", "fist", "open"): ("GLASS CRANE", "#8affd8"),
         ("open", "fist", "point"): ("LANTERN WHALE", "#8fc4ff")}
NAMES = {"fist": "STONE", "two": "BLADE", "open": "SKY", "point": "ARROW"}
LANCE, FORM = "#ff4fd8", "#35f0c0"
MAX_IMPS = 7


class AnimeArena(Powered):
    name, category, order = "Anime arena", "Energy", -4
    help = ("pinch an element, then swipe an open palm to throw it · point both hands = great technique · "
            "hand signs · hold two fists = spirit form")

    def __init__(self, lab=None):
        super().__init__(lab)
        self.rng = random.Random(31)
        self.trails: dict = {}
        self.score = 0
        self.imps: list = []
        self.cutin = None                  # [title, colour, frames left]
        self.impact = 0                    # frames of the manga-style hit panel
        self.seq: list = []                # [(sign, when)]
        self.holding = (None, 0.0)         # (gesture, since)
        self.lance = 0.0
        self.lance_size = 0.0
        self.beam = None                   # [from, to, frames left]
        self.koi: list = []                # [x, y, vx, vy, life, tail]
        self.cranes: list = []             # [x, y, vx, vy, life]
        self.whale = None                  # [x, frames]
        self.charge = 0.0
        self.form = 0                      # frames of spirit form left
        self.auras: list = []
        self.t = 0.0
        self.element = "Flame"
        self.shots: list = []
        self.cool: dict = {}               # hand → when it may throw again
        self.gather = 0.0                  # both hands pointing
        for i, (name, (colour, _a, _b)) in enumerate(element_kit.ELEMENTS.items()):
            self.buttons.append(Button(name, .93, .28 + i * .085, lambda n=name: self.choose(n), w=.1,
                                       colour=colour, on=lambda n=name: n == self.element))
        for i, (label, fn) in enumerate((("Call imps", self.call), ("Calm", self.imps.clear), ("Reset", self.reset))):
            self.buttons.append(Button(label, .38 + i * .12, .915, fn, w=.11))
        self.call()

    def reset(self):
        self.imps.clear()
        self.koi, self.cranes, self.seq = [], [], []
        self.whale = self.beam = self.cutin = None
        self.score, self.charge, self.form, self.lance = 0, 0.0, 0, 0.0
        self.shots, self.cool, self.gather = [], {}, 0.0
        self.call()

    def choose(self, element):
        self.element = element
        self.say(f"element: {element}")
        self.play(67, .7, "bells")

    def call(self):
        for _ in range(4):
            if len(self.imps) >= MAX_IMPS:
                return
            side = self.rng.choice((-.05, 1.05))
            self.imps.append({"x": side, "y": self.rng.uniform(.22, .72), "hx": self.rng.uniform(.15, .85),
                              "hy": self.rng.uniform(.22, .7), "hp": 3.0, "r": self.rng.uniform(.045, .065),
                              "seed": self.rng.random() * 7, "hurt": 0})

    def announce(self, title, colour):
        self.cutin = [title, colour, 34]
        self.play(72, 1.0, "bells")

    # ── damage ──
    def hit(self, imp, amount, colour):
        if not any(o is imp for o in self.imps):
            return
        imp["hp"] -= amount * (2 if self.form else 1)
        imp["hurt"] = 8
        if imp["hp"] <= 0:
            self.imps = [o for o in self.imps if o is not imp]
            self.score += 1
            self.boom(imp["x"], imp["y"], colour, 1.1)
            self.impact = 3

    def near(self, x, y, reach):
        return [o for o in list(self.imps) if math.hypot((o["x"] - x) * self.aspect, o["y"] - y) < reach + o["r"]]

    aspect = 16 / 9

    # ── techniques ──
    def cast(self, signs, x, y):
        title, colour = SIGNS[signs]
        self.announce(title, colour)
        if title == "EMBER KOI":
            for i in range(5):
                a = -math.pi / 2 + (i - 2) * .7
                self.koi = self.koi[-12:] + [[x, y, math.cos(a) * .012, math.sin(a) * .018, 130, []]]
        elif title == "GLASS CRANE":
            for i in range(14):
                a = i * math.tau / 14
                self.cranes = self.cranes[-28:] + [[x, y, math.cos(a) * .014, math.sin(a) * .022, 60]]
        else:
            self.whale = [-.35, 0]

    def signs(self, hands, now):
        """One hand, holding a shape still for a moment, makes a sign."""
        h = hands[0] if len(hands) == 1 else None
        g = h.gesture if h and h.gesture in NAMES else None
        if g != self.holding[0]:
            self.holding = (g, now)
        self.seq = [s for s in self.seq if now - s[1] < 5]
        if g and now - self.holding[1] > .35 and (not self.seq or self.seq[-1][0] != g):
            self.seq = (self.seq + [(g, now)])[-3:]
            self.play(60 + 4 * len(self.seq), .6, "bells")
            self.sparks(h.x, h.y, 30, "#ffffff", speed=.012, size=.008)
            key = tuple(s[0] for s in self.seq)
            if key in SIGNS:
                self.cast(key, h.x, h.y)
                self.seq = []

    def hands(self, hands, aspect, now):
        self.frame(hands, aspect, now)
        self.aspect = aspect
        self.t += .033
        self.auras = [(h.x, h.y) for h in hands]
        self.signs(hands, now)
        opens = [h for h in hands if h.gesture == "open"]
        fists = [h for h in hands if h.gesture == "fist"]

        # Twin lance: palms side by side to charge, then push them at the camera
        if len(opens) == 2 and math.hypot((opens[0].x - opens[1].x) * aspect, opens[0].y - opens[1].y) < .38:
            mid = ((opens[0].x + opens[1].x) / 2, (opens[0].y + opens[1].y) / 2)
            size = (opens[0].size + opens[1].size) / 2
            if self.lance == 0:
                self.lance_size = size
            self.lance = min(1.0, self.lance + .025)
            self.lance_at = mid
            self.sparks(*mid, 3, LANCE, speed=.004, size=.008, spread=.06 * self.lance)
            if self.lance > .35 and size > self.lance_size * 1.22:
                self.fire_lance(mid)
            self.lance_size = min(self.lance_size, size)
        else:
            self.lance = max(0.0, self.lance - .05)

        # spirit form
        if len(fists) == 2 and not self.form:
            self.charge = min(1.0, self.charge + .016)
            for h in fists:
                self.sparks(h.x, h.y, 5, FORM, speed=.004, up=.012, fall=-.0002, spread=.03)
            if self.charge >= 1:
                self.form, self.charge = 300, 0.0
                self.announce("SPIRIT FORM", FORM)
                for h in fists:
                    self.boom(h.x, h.y, FORM, 1.6)
        elif not self.form:
            self.charge = max(0.0, self.charge - .008)

        points = [h for h in hands if h.gesture == "point"]
        if len(points) == 2:                                           # the element's great technique
            self.gather = min(1.0, self.gather + .03)
            for h in points:
                self.sparks(h.x, h.y, 4, element_kit.ELEMENTS[self.element][0], speed=.006, size=.01, spread=.03)
            if self.gather >= 1 and now > self.cool.get("great", 0):
                self.cool["great"], self.gather = now + 6, 0.0
                x, y = (points[0].x + points[1].x) / 2, (points[0].y + points[1].y) / 2
                element_kit.cast(self, self.element, x, y, .5 - x if abs(.5 - x) > .1 else 1.0, 0.0, big=True)
        else:
            self.gather = max(0.0, self.gather - .05)

        for h in hands:
            fast, before = self.speed(h.key, h.x * aspect, h.y, now)
            if h.gesture == "open" and fast > 1.4 and len(opens) == 1 and now > self.cool.get(h.key, 0):
                self.cool[h.key] = now + .7
                element_kit.cast(self, self.element, h.x, h.y, (h.x * aspect - before[0]) / aspect,
                                 h.y - before[1])
            if h.gesture == "point":                                   # a small dart from the fingertip
                for imp in self.near(h.x, h.y, .03):
                    self.hit(imp, .12, "#c59bff")
                    self.bolt((h.x, h.y), (imp["x"], imp["y"]), "#c59bff", 1.4)
            elif h.gesture == "open" and fast > 1.4:                   # a palm strike
                for imp in self.near(h.x, h.y, .09):
                    if not imp["hurt"]:
                        self.hit(imp, 1.0, "#ffd166")
                        self.sparks(imp["x"], imp["y"], 24, "#ffd166", speed=.02, size=.01)
        self.advance()

    def fire_lance(self, mid):
        target = min(self.imps, key=lambda o: abs(o["x"] - mid[0]) + abs(o["y"] - mid[1]), default=None)
        end = (target["x"], target["y"]) if target else (mid[0] + (.6 if mid[0] < .5 else -.6), mid[1])
        a = np.array((mid[0] * self.aspect, mid[1]))
        d = np.array((end[0] * self.aspect, end[1])) - a
        d /= np.linalg.norm(d) + 1e-6
        far = a + d * 2.4
        self.beam = [mid, (far[0] / self.aspect, far[1]), 24]
        width = .06 + .09 * self.lance
        for imp in list(self.imps):
            q = np.array((imp["x"] * self.aspect, imp["y"])) - a
            if np.dot(q, d) > 0 and abs(q[0] * d[1] - q[1] * d[0]) < width + imp["r"]:
                self.hit(imp, 2 + 3 * self.lance, LANCE)
        self.announce("TWIN LANCE", LANCE)
        self.boom(mid[0], mid[1], LANCE, 1.5)
        self.lance = 0.0

    def advance(self):
        self.form = max(0, self.form - 1)
        self.impact = max(0, self.impact - 1)
        if self.cutin:
            self.cutin[2] -= 1
            if self.cutin[2] <= 0:
                self.cutin = None
        element_kit.advance(self)
        for o in self.imps:
            if o.get("frozen", 0) > 0:
                o["frozen"] -= 1
                continue
            o["x"] += (o["hx"] - o["x"]) * .02 + math.sin(self.t * 2 + o["seed"]) * .0015
            o["y"] += (o["hy"] - o["y"]) * .02 + math.cos(self.t * 3 + o["seed"]) * .002
            o["hurt"] = max(0, o["hurt"] - 1)
            if self.rng.random() < .01:
                o["hx"], o["hy"] = self.rng.uniform(.1, .9), self.rng.uniform(.22, .72)
        for k in self.koi:                                   # swim at the nearest imp
            target = min(self.imps, key=lambda o: math.hypot(o["x"] - k[0], o["y"] - k[1]), default=None)
            if target:
                k[2] = k[2] * .93 + (target["x"] - k[0]) * .006
                k[3] = k[3] * .93 + (target["y"] - k[1]) * .01
            k[0] += k[2]
            k[1] += k[3]
            k[4] -= 1
            k[5] = (k[5] + [(k[0], k[1])])[-12:]
            self.sparks(k[0], k[1], 1, "#ff7a30", speed=.003, size=.008)
            for imp in self.near(k[0], k[1], .02):
                self.hit(imp, 2, "#ff7a30")
                k[4] = 0
        self.koi = [k for k in self.koi if k[4] > 0]
        for c in self.cranes:
            c[0] += c[2]
            c[1] += c[3]
            c[4] -= 1
            for imp in self.near(c[0], c[1], .02):
                self.hit(imp, 1.2, "#8affd8")
                c[4] = 0
        self.cranes = [c for c in self.cranes if c[4] > 0]
        if self.whale:
            self.whale[0] += .0085
            self.whale[1] += 1
            x = self.whale[0]
            self.sparks(x - .16, .46, 3, "#8fc4ff", speed=.004, size=.01, spread=.08)
            for imp in list(self.imps):
                if abs(imp["x"] - x) < .08:
                    self.hit(imp, 3, "#8fc4ff")
            if x > 1.35:
                self.whale = None
        if self.beam:
            self.beam[2] -= 1
            if self.beam[2] <= 0:
                self.beam = None
        if not self.imps and self.rng.random() < .012:
            self.call()

    # ── drawing ──
    def paint(self, p, W, H, main):
        noise = np.random.default_rng(int(self.t * 997) % (1 << 30))
        back = QColor("#070518")
        back.setAlpha(225)
        p.fillRect(0, 0, W, H, back)
        light(p, W * .5, H * 1.15, H * .9, "#3b1f7a", .7, soft=True)
        light(p, W * .82, H * .2, H * .16, "#cfd8ff", .8)                       # a pale moon
        if self.form:
            self._speed_lines(p, W, H, noise, FORM, 26, 110)
        if self.whale:
            self._whale(p, self.whale[0] * W, H * (.46 + .03 * math.sin(self.t * 3)), H * .2)
        for o in self.imps:
            self._imp(p, o["x"] * W, o["y"] * H, o["r"] * H, o)
        for x, y in self.auras:
            if self.form:
                self._flames(p, x * W, y * H, H * .09, FORM)
                if self.rng.random() < .5:
                    lightning(p, noise, (x * W, y * H), (x * W + self.rng.uniform(-90, 90), y * H - H * .14), FORM, 1.0)
            elif self.charge > .05:
                self._flames(p, x * W, y * H, H * .09 * self.charge, FORM)
        if self.lance > .02:
            x, y = self.lance_at
            r = H * (.03 + .09 * self.lance)
            seal(p, x * W, y * H, r * 1.8, LANCE, self.t * 4, self.lance)
            light(p, x * W, y * H, r * 1.6, LANCE, .9)
            for _ in range(int(2 + 4 * self.lance)):
                a = self.rng.uniform(0, math.tau)
                lightning(p, noise, (x * W + math.cos(a) * r * 2.4, y * H + math.sin(a) * r * 2.4),
                          (x * W, y * H), LANCE, .9)
        if self.beam:
            (ax, ay), (bx, by), left = self.beam
            a, b = QPointF(ax * W, ay * H), QPointF(bx * W, by * H)
            fade = min(1.0, left / 10)
            for width, colour, alpha in ((.2, LANCE, 70), (.11, LANCE, 180), (.05, "#ffffff", 250)):
                c = QColor(colour)
                c.setAlpha(int(alpha * fade))
                p.setPen(QPen(c, H * width * (1 + .12 * math.sin(left * 2)), Qt.PenStyle.SolidLine,
                              Qt.PenCapStyle.RoundCap))
                p.drawLine(a, b)
            for k in range(2):
                lightning(p, noise, (a.x(), a.y()), (b.x(), b.y()), "#ffffff" if k else LANCE, 1.4, fade)
            light(p, a.x(), a.y(), H * .2, LANCE, fade)
        for x, y, vx, vy, _life, tail in self.koi:
            for i, (tx, ty) in enumerate(tail):
                wave = math.sin(self.t * 18 + i) * H * .006
                light(p, tx * W + wave, ty * H, H * (.008 + .03 * i / len(tail)), "#ff6a1f", .85)
            light(p, x * W, y * H, H * .04, "#ffd27a", 1.0)
        for x, y, vx, vy, _life in self.cranes:
            a = math.atan2(vy * H, vx * W)
            flap = .5 + .45 * math.sin(self.t * 22 + x * 40)
            r = H * .03
            tip = QPointF(x * W + math.cos(a) * r, y * H + math.sin(a) * r)
            for side in (-1, 1):
                wing = QPointF(x * W + math.cos(a + side * 2.2) * r * 1.6, y * H + math.sin(a + side * 2.2) * r * 1.6 * flap)
                p.setPen(QPen(QColor("#eafff8"), 1.4))
                p.setBrush(QColor(138, 255, 216, 120))
                p.drawPolygon(QPolygonF([tip, wing, QPointF(x * W, y * H)]))
            light(p, x * W, y * H, r * 1.2, "#19e3b1", .7)
        element_kit.paint(self, p, W, H, noise)
        for o in self.imps:
            if o.get("frozen", 0) > 0:
                seal(p, o["x"] * W, o["y"] * H, o["r"] * H * 1.6, "#c6f4ff", 0.0, .9)
                light(p, o["x"] * W, o["y"] * H, o["r"] * H * 1.8, "#aee8ff", .6)
        for b in self.buttons:
            b.paint(p, W, H, main)
        self._hud(p, W, H)
        if self.cutin:
            self._cutin(p, W, H, noise)
        if self.impact:
            self._speed_lines(p, W, H, noise, "#ffffff", 34, 140)

    def _speed_lines(self, p, W, H, noise, colour, count, alpha):
        c = QColor(colour)
        c.setAlpha(alpha)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(c)
        cx, cy, far = W / 2, H / 2, math.hypot(W, H) / 2
        for a in noise.uniform(0, math.tau, count):
            inner = far * noise.uniform(.45, .8)
            p.drawPolygon(QPolygonF([QPointF(cx + math.cos(a) * inner, cy + math.sin(a) * inner),
                                     QPointF(cx + math.cos(a - .012) * far, cy + math.sin(a - .012) * far),
                                     QPointF(cx + math.cos(a + .012) * far, cy + math.sin(a + .012) * far)]))

    def _flames(self, p, x, y, r, colour):
        if r < 4:
            return
        light(p, x, y, r * 2.2, colour, .5, soft=True)
        for scale, alpha in ((1.0, 90), (.66, 150)):
            path = QPainterPath(QPointF(x - r * scale, y + r * .4))
            for i in range(1, 8):
                bx = x - r * scale + i * r * scale / 4
                height = r * scale * (1.3 + 1.5 * math.sin(math.pi * i / 8)) * (.75 + .25 * math.sin(self.t * 17 + i * 2.3))
                path.quadTo(QPointF(bx - r * scale / 6, y - height), QPointF(bx, y - r * scale * .4))
            path.lineTo(x + r * scale, y + r * .4)
            path.quadTo(QPointF(x, y + r * scale * 1.2), QPointF(x - r * scale, y + r * .4))
            c = QColor(colour)
            c.setAlpha(alpha)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(c)
            p.drawPath(path)

    def _imp(self, p, x, y, r, o):
        """An ink imp: a wobbling blot with horns of drip and two lamp eyes."""
        pts = []
        for i in range(16):
            a = i * math.tau / 16
            k = 1 + .14 * math.sin(a * 3 + self.t * 5 + o["seed"]) + (.45 if i in (10, 14) else 0)
            pts.append(QPointF(x + math.cos(a) * r * k, y + math.sin(a) * r * k))
        light(p, x, y, r * 2, "#7a3bff", .35, soft=True)
        p.setPen(QPen(QColor("#ffffff" if o["hurt"] else "#b08cff"), 2.5))
        p.setBrush(QColor("#ffffff" if o["hurt"] > 5 else "#140a26"))
        p.drawPolygon(QPolygonF(pts))
        p.setPen(Qt.PenStyle.NoPen)
        for side in (-1, 1):
            light(p, x + side * r * .34, y - r * .1, r * .34, "#ffd166", .9)
            p.setBrush(QColor("#fff3c0"))
            p.drawEllipse(QPointF(x + side * r * .34, y - r * .1), r * .12, r * (.05 if o["hurt"] else .17))
        p.fillRect(QRectF(x - r, y + r * 1.35, 2 * r * max(0.0, o["hp"]) / 3, 4), QColor("#ff5d8f"))

    def _whale(self, p, x, y, s):
        """The lantern whale: a glass-blue giant carrying its own light."""
        light(p, x, y, s * 2.4, "#3f6fff", .5, soft=True)
        body = QPainterPath(QPointF(x + s * 1.5, y))
        body.cubicTo(x + s * 1.3, y - s * .85, x - s * .2, y - s * .7, x - s * 1.3, y - s * .08)
        tail = math.sin(self.t * 5) * s * .25
        body.lineTo(x - s * 1.9, y - s * .5 + tail)
        body.quadTo(x - s * 1.6, y + tail * .4, x - s * 1.9, y + s * .45 + tail)
        body.lineTo(x - s * 1.3, y + s * .1)
        body.cubicTo(x - s * .2, y + s * .75, x + s * 1.2, y + s * .65, x + s * 1.5, y)
        p.setPen(QPen(QColor("#d8ecff"), 2.5))
        p.setBrush(QColor(90, 150, 255, 105))
        p.drawPath(body)
        for i in range(5):                                        # ribs of light
            light(p, x - s * .7 + i * s * .38, y + s * .2 + math.sin(self.t * 4 + i) * s * .05, s * .14, "#ffe9a8", .9)
        light(p, x + s * 1.05, y - s * .15, s * .14, "#ffffff", 1.0)
        glow(p, [QLineF(x + s * .9, y - s * .55, x + s * 1.35, y - s * 1.0)], "#d8ecff", 1.5)
        light(p, x + s * 1.35, y - s * 1.0, s * .25, "#ffd166", 1.0)                  # its lantern

    def _hud(self, p, W, H):
        text(p, W * .5, H * .15, f"imps sealed: {self.score}", "#ffffff", 12, 320)
        if self.seq:
            text(p, W * .5, H * .2, "  ›  ".join(NAMES[s[0]] for s in self.seq), "#ffd166", 16, W * .6)
        if self.gather > .02:
            p.fillRect(QRectF(W * .36, H * .255, W * .28 * self.gather, 8),
                       QColor(element_kit.ELEMENTS[self.element][0]))
        if self.charge > .02 or self.form:
            level = self.form / 300 if self.form else self.charge
            p.fillRect(QRectF(W * .36, H * .235, W * .28 * level, 8), QColor(FORM))
        guide = ("EMBER KOI   stone › blade › sky", "GLASS CRANE   blade › stone › sky",
                 "LANTERN WHALE   sky › stone › arrow", "stone = fist · blade = two fingers · sky = open · arrow = point")
        for i, line in enumerate(guide):
            text(p, W * .17, H * (.74 + i * .03), line, "#a9b8ff", 9, W * .33, False)

    def _cutin(self, p, W, H, noise):
        title, colour, left = self.cutin
        arrive = min(1.0, (34 - left) / 6)
        leave = min(1.0, left / 6)
        top, tall = H * .3, H * .17 * leave
        shift = (1 - arrive) * W
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(8, 4, 20, 215))
        band = QPolygonF([QPointF(-20 + shift, top + tall * .35), QPointF(W + 20 + shift, top - tall * .35),
                          QPointF(W + 20 + shift, top + tall * .65), QPointF(-20 + shift, top + tall * 1.35)])
        p.drawPolygon(band)
        p.setPen(QPen(QColor(colour), 5))
        p.drawLine(band[0], band[1])
        p.drawLine(band[3], band[2])
        for _ in range(16):
            y = noise.uniform(.05, .95) * tall + top
            x = noise.uniform(0, W)
            p.setPen(QPen(QColor(255, 255, 255, 110), 1.5))
            p.drawLine(QPointF(x, y), QPointF(x + W * .09, y - W * .09 * tall / W * .7))
        if tall > H * .08:
            p.save()
            p.translate(W / 2 - shift, top + tall * .5)
            p.rotate(-math.degrees(math.atan2(tall * .7, W)))
            font = QFont("Segoe UI", max(8, int(H * .06)), QFont.Weight.Black)
            font.setItalic(True)
            p.setFont(font)
            box = QRectF(-W / 2, -H * .08, W, H * .16)
            for dx, c in ((5, colour), (0, "#ffffff")):
                p.setPen(QColor(c))
                p.drawText(box.translated(dx, dx * .6), Qt.AlignmentFlag.AlignCenter, title)
            p.restore()
