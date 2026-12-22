"""The six elements of the anime arena. All of them are the lab's own.

Each is a shot with its own behaviour; the arena throws them.
"""
from __future__ import annotations

import math

from PyQt6.QtCore import QPointF, Qt
from PyQt6.QtGui import QColor, QPen, QPolygonF

from holo.fx import light, lightning, seal

# name → (colour, technique, great technique)
ELEMENTS = {"Flame": ("#ff7a30", "CINDER BLOOM", "SUNFALL"),
            "Tide": ("#3aa8ff", "BREAKER", "DROWNED MOON"),
            "Gale": ("#8affc1", "SPINDLE WIND", "SKY MILL"),
            "Stone": ("#d8a85a", "BOULDER RAIN", "MOUNTAIN CALL"),
            "Volt": ("#ffe94a", "THREAD LIGHTNING", "HUNDRED THREADS"),
            "Frost": ("#c6f4ff", "RIME FAN", "STILL WINTER")}
MAX_SHOTS = 60


class Shot:
    def __init__(self, element, x, y, vx, vy, big=False):
        self.element, self.x, self.y, self.vx, self.vy, self.big = element, x, y, vx, vy, big
        self.life, self.age, self.seen = 80, 0, []


def cast(arena, element, x, y, dx, dy, big=False):
    """Throw one technique from (x, y) towards (dx, dy)."""
    colour, name, great = ELEMENTS[element]
    d = math.hypot(dx * arena.aspect, dy) or 1.0
    ux, uy = dx * arena.aspect / d, dy / d
    arena.announce(great if big else name, colour)
    arena.boom(x, y, colour, 1.4 if big else .6)
    shots = []
    if element == "Flame":
        for i in range(9 if big else 3):
            a = math.atan2(uy, ux) + (i - (4 if big else 1)) * (.7 if big else .22)
            shots.append(Shot(element, x, y, math.cos(a) * .017 / arena.aspect, math.sin(a) * .017, big))
    elif element == "Tide":
        shots += [Shot(element, x, y, ux * .012 / arena.aspect, uy * .012, big)]
        if big:
            shots.append(Shot(element, x, y, -ux * .012 / arena.aspect, -uy * .012, big))
    elif element == "Gale":
        shots += [Shot(element, x, y, ux * .007 / arena.aspect, uy * .007, big)]
    elif element == "Stone":
        for i in range(12 if big else 5):
            px = arena.rng.uniform(.08, .92) if big else x + ux * .22 / arena.aspect + arena.rng.uniform(-.1, .1)
            shots.append(Shot(element, px, -.05 - i * .06, 0.0, .014, big))
    elif element == "Volt":
        chain, here = 0, (x, y)
        left = list(arena.imps)
        while left and chain < (12 if big else 4):
            imp = min(left, key=lambda o: math.hypot((o["x"] - here[0]) * arena.aspect, o["y"] - here[1]))
            left = [o for o in left if o is not imp]
            arena.bolt(here, (imp["x"], imp["y"]), colour, 2.6)
            arena.sparks(imp["x"], imp["y"], 30, colour, speed=.018, size=.008)
            here = (imp["x"], imp["y"])
            arena.hit(imp, 3 if big else 1.6, colour)
            chain += 1
        if not chain:
            arena.bolt((x, y), (x + ux * .4 / arena.aspect, y + uy * .4), colour, 2.6)
    elif element == "Frost":
        for imp in list(arena.imps):
            vx, vy = (imp["x"] - x) * arena.aspect, imp["y"] - y
            ahead = (vx * ux + vy * uy) / (math.hypot(vx, vy) or 1.0)
            if big or ahead > .6:
                imp["frozen"] = 200 if big else 100
                arena.hit(imp, 1.0 if big else .6, colour)
        for i in range(36 if big else 14):
            a = i * math.tau / 36 if big else math.atan2(uy, ux) + (i - 7) * .07
            shots.append(Shot(element, x, y, math.cos(a) * .016 / arena.aspect, math.sin(a) * .016, big))
    arena.shots = (arena.shots + shots)[-MAX_SHOTS:]


def advance(arena):
    for s in arena.shots:
        s.age += 1
        s.life -= 1
        s.x += s.vx
        s.y += s.vy
        colour = ELEMENTS[s.element][0]
        if s.element == "Flame":
            arena.sparks(s.x, s.y, 2, colour, speed=.004, size=.012, up=.002)
            if arena.near(s.x, s.y, .03):
                for imp in arena.near(s.x, s.y, .16 if s.big else .12):
                    arena.hit(imp, 2, colour)
                arena.boom(s.x, s.y, colour, 1.0)
                s.life = 0
        elif s.element == "Tide":
            reach = (.2 if s.big else .12) * min(1.0, .3 + s.age / 30)
            arena.sparks(s.x, s.y, 3, "#dff3ff", speed=.006, size=.008, spread=reach * .5)
            for imp in arena.near(s.x, s.y, reach):        # washes them along
                imp["x"] += s.vx * 1.4
                imp["y"] += s.vy * 1.4
                if not any(o is imp for o in s.seen):
                    s.seen.append(imp)
                    arena.hit(imp, 2.0 if s.big else 1.2, colour)
        elif s.element == "Gale":
            pull = .55 if s.big else .3
            arena.sparks(s.x + math.cos(s.age * .5) * .05, s.y + math.sin(s.age * .5) * .08, 2, colour,
                         speed=.003, size=.008)
            for imp in arena.near(s.x, s.y, pull):         # drags them into the middle
                imp["x"] += (s.x - imp["x"]) * .07
                imp["y"] += (s.y - imp["y"]) * .07
            if s.age % 14 == 0:
                for imp in arena.near(s.x, s.y, .08 if s.big else .05):
                    arena.hit(imp, 1.0, colour)
        elif s.element == "Stone":
            for imp in arena.near(s.x, s.y, .06 if s.big else .04):
                arena.hit(imp, 3, colour)
                s.life = 0
            if s.y > .86:
                arena.boom(s.x, .86, colour, .9 if s.big else .5)
                s.life = 0
        elif s.element == "Frost":
            for imp in arena.near(s.x, s.y, .01):
                imp["frozen"] = max(imp.get("frozen", 0), 60)
    arena.shots = [s for s in arena.shots if s.life > 0 and -.3 < s.x < 1.3 and s.y < 1.1]


def paint(arena, p, W, H, noise):
    for s in arena.shots:
        colour = ELEMENTS[s.element][0]
        x, y, grow = s.x * W, s.y * H, 1.5 if s.big else 1.0
        if s.element == "Flame":
            light(p, x, y, H * .06 * grow, "#ff4a10", .85)
            light(p, x, y, H * .025 * grow, "#ffe9a8", 1.0)
        elif s.element == "Tide":
            reach = H * (.2 if s.big else .12) * min(1.0, .3 + s.age / 30)
            a = math.degrees(math.atan2(-s.vy * H, s.vx * W))
            light(p, x, y, reach, colour, .45, soft=True)
            for k, (c, width) in enumerate(((colour, 14), ("#aee0ff", 7), ("#ffffff", 3))):
                p.setPen(QPen(QColor(c), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                r = reach * (1 - k * .14)
                p.drawArc(int(x - r), int(y - r), int(2 * r), int(2 * r), int((a - 65) * 16), 130 * 16)
        elif s.element == "Gale":
            light(p, x, y, H * .12 * grow, colour, .4, soft=True)
            for k in range(9):
                r = H * (.012 + k * .014) * grow
                c = QColor(colour)
                c.setAlpha(230 - k * 20)
                p.setPen(QPen(c, 3))
                p.setBrush(Qt.BrushStyle.NoBrush)
                wob = math.sin(s.age * .4 + k) * H * .012
                p.drawArc(int(x - r + wob), int(y + H * .08 - k * H * .022 * grow - r * .35), int(2 * r),
                          int(r * .7), int((s.age * 23 + k * 40) % 360) * 16, 250 * 16)
        elif s.element == "Stone":
            r = H * .032 * grow
            pts = [QPointF(x + math.cos(i * math.tau / 7 + s.age * .1) * r * (1 + .25 * math.sin(i * 2.7)),
                           y + math.sin(i * math.tau / 7 + s.age * .1) * r * (1 + .25 * math.sin(i * 2.7)))
                   for i in range(7)]
            light(p, x, y - r * 2, r * 2, colour, .5, soft=True)
            p.setPen(QPen(QColor("#ffe0a0"), 2))
            p.setBrush(QColor("#5a3d22"))
            p.drawPolygon(QPolygonF(pts))
        elif s.element == "Frost":
            a = math.atan2(s.vy * H, s.vx * W)
            r = H * .022 * grow
            p.setPen(QPen(QColor("#ffffff"), 1.2))
            p.setBrush(QColor(170, 230, 255, 170))
            p.drawPolygon(QPolygonF([QPointF(x + math.cos(a) * r * 2, y + math.sin(a) * r * 2),
                                     QPointF(x + math.cos(a + 1.7) * r * .5, y + math.sin(a + 1.7) * r * .5),
                                     QPointF(x - math.cos(a) * r, y - math.sin(a) * r),
                                     QPointF(x + math.cos(a - 1.7) * r * .5, y + math.sin(a - 1.7) * r * .5)]))
    colour = ELEMENTS[arena.element][0]
    for x, y in arena.auras:                                   # the chosen element rides the hands
        light(p, x * W, y * H, H * .07, colour, .55)
        if arena.element == "Volt":
            lightning(p, noise, (x * W, y * H),
                      (x * W + arena.rng.uniform(-80, 80), y * H + arena.rng.uniform(-80, 80)), colour, 1.0)
        elif arena.element == "Frost":
            seal(p, x * W, y * H, H * .08, colour, arena.t * 1.5, .5)
