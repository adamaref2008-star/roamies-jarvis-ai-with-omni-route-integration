"""Space: shaded, turning planets under real gravity. Add suns and worlds, or blow them up.

Sizes and distances are squeezed to fit the screen: it is a picture, not to scale.
"""
from __future__ import annotations

import math
import random

import numpy as np
from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QImage, QPainter, QPen

from holo.base import Button, Experience, has, text
from holo.fx import light

G = 1.0e-9                    # an inner planet takes about ten seconds to go round
SOFT = 4e-4
ORBITS = (.13, .17, .215, .26, .35, .455, .535, .605)
MAX_BODIES = 26

# name: (radius, land or band colours, kind, a fact)
WORLDS = {
    "Mercury": (.016, ("#8d8580", "#b9afa6"), "rock", "A year here lasts 88 Earth days."),
    "Venus": (.024, ("#d9a860", "#f2d59a"), "cloud", "Its thick air makes it the hottest planet."),
    "Earth": (.027, ("#1c5fb8", "#3f9c55"), "earth", "Most of its surface is ocean."),
    "Mars": (.021, ("#a8442a", "#d97b4a"), "rock", "It has the tallest volcano known on any planet."),
    "Jupiter": (.058, ("#b9855c", "#f0ddc0"), "bands", "The biggest planet; its Great Red Spot is a storm."),
    "Saturn": (.050, ("#c7a56b", "#f1e2b4"), "bands", "Its rings are mostly chunks of ice."),
    "Uranus": (.036, ("#7fd3d8", "#a9e8ea"), "bands", "It spins tipped over on its side."),
    "Neptune": (.035, ("#2f55c9", "#5b86f0"), "bands", "The farthest planet, with very fast winds."),
}
EXTRA = (("#7a3fb0", "#e08cff"), ("#1f7a6c", "#8af0c8"), ("#8a2f2f", "#ff9a66"), ("#405070", "#d8e6ff"))


def _noise(rng, w, h, cells):
    """Smooth random values that wrap left to right."""
    g = rng.random((cells + 1, cells * 2))
    y = np.linspace(0, cells - 1e-6, h)
    x = np.arange(w) / w * cells * 2
    y0, x0 = y.astype(int), x.astype(int)
    fy, fx = (y - y0)[:, None], (x - x0)[None, :]
    fy, fx = fy * fy * (3 - 2 * fy), fx * fx * (3 - 2 * fx)
    x1 = (x0 + 1) % (cells * 2)
    top = g[y0][:, x0] * (1 - fx) + g[y0][:, x1] * fx
    bottom = g[y0 + 1][:, x0] * (1 - fx) + g[y0 + 1][:, x1] * fx
    return top * (1 - fy) + bottom * fy


def texture(colours, kind: str, seed: int) -> np.ndarray:
    """An equirectangular surface map (64 x 128 x RGB)."""
    rng = np.random.default_rng(seed)
    a, b = (np.array(QColor(c).getRgb()[:3], float) for c in colours)
    w, h = 128, 64
    n = _noise(rng, w, h, 4) * .55 + _noise(rng, w, h, 9) * .3 + _noise(rng, w, h, 20) * .15
    if kind == "bands":
        lat = np.linspace(0, 1, h)[:, None]
        mix = .5 + .5 * np.sin(lat * 26 + n * 4)
    elif kind == "earth":
        mix = np.clip((n - .52) * 14, 0, 1)
    else:
        mix = np.clip((n - .3) * 1.8, 0, 1)
    tex = a + (b - a) * mix[..., None]
    if kind in ("earth", "cloud"):
        cloud = np.clip((_noise(rng, w, h, 7) - .55) * 3.5, 0, 1)[..., None]
        tex = tex + (255 - tex) * cloud * (.85 if kind == "earth" else .45)
    if kind == "earth":
        ice = (np.abs(np.linspace(-1, 1, h))[:, None] + n * .15 > .93)[..., None]
        tex = np.where(ice, 240.0, tex)
    if kind == "sun":
        tex = a + (b - a) * np.clip((n - .35) * 2.6, 0, 1)[..., None]
    return tex.astype(np.float32)


_GRID: dict = {}


def _sphere(d: int):
    """For a d-pixel disc: which texture cell each pixel shows, its normal and its soft edge."""
    if d not in _GRID:
        c = (np.arange(d) + .5) / d * 2 - 1
        x, y = np.meshgrid(c, c)
        r2 = x * x + y * y
        z = np.sqrt(np.clip(1 - r2, 0, 1))
        row = np.clip(((np.arcsin(np.clip(y, -1, 1)) / math.pi + .5) * 64).astype(int), 0, 63)
        col = ((np.arctan2(x, z) / (2 * math.pi)) * 128).astype(int)
        edge = np.clip((1 - np.sqrt(r2)) * d / 2 + .5, 0, 1).astype(np.float32)
        _GRID[d] = (row, col, x.astype(np.float32), y.astype(np.float32), z.astype(np.float32), edge)
    return _GRID[d]


def render(tex: np.ndarray, radius: int, turn: float, sun=(0.0, 0.0, 1.0), glowing=False) -> QImage:
    """A lit, turning globe."""
    d = max(4, min(180, int(radius * 2)))
    row, col, x, y, z, edge = _sphere(d)
    rgb = tex[row, (col + int(turn * 128)) % 128]
    if glowing:
        shade = .75 + .45 * z
    else:
        lx, ly, lz = sun
        shade = .12 + 1.05 * np.clip(x * lx + y * ly + z * lz, 0, 1)
    out = np.empty((d, d, 4), np.uint8)
    lit = np.clip(rgb * shade[..., None], 0, 255) * edge[..., None]      # premultiplied by the soft edge
    out[..., 0], out[..., 1], out[..., 2] = lit[..., 2], lit[..., 1], lit[..., 0]
    out[..., 3] = (edge * 255).astype(np.uint8)
    return QImage(out.tobytes(), d, d, d * 4, QImage.Format.Format_ARGB32_Premultiplied).copy()


class SolarSystem(Experience):
    name, category, order = "Solar system", "Space", 1
    help = "pinch a world to fling it · pinch space to look around · two hands zoom · two fingers tilt"
    TOOLS = ("Move", "Add planet", "Add sun", "Black hole", "Explode")
    own_gestures = True

    def __init__(self, lab=None):
        super().__init__(lab)
        self.rng = random.Random(5)
        self.tex: dict = {}
        self.stars = np.random.default_rng(8).random((320, 3))
        self.tool = "Move"
        for i, t in enumerate(self.TOOLS):
            self.buttons.append(Button(t, .17 + i * .11, .915, lambda t=t: setattr(self, "tool", t), w=.102,
                                       on=lambda t=t: self.tool == t))
        self.buttons.append(Button("Supernova", .73, .915, self.supernova, w=.102, colour="#ff8a3d"))
        self.buttons.append(Button("Reset", .84, .915, self.reset, w=.102, colour="#7dffa0"))
        self.reset()

    # ── the system ──
    def reset(self):
        self.bodies: list = []
        self.held: dict = {}
        self.spread = None
        self.zoom, self.tilt, self.cx, self.cy, self.t = 1.0, .42, 0.0, 0.0, 0.0
        self.selected = None
        self.drag: dict = {}
        self.pinched: set = set()
        sun = self.add("sun", 0, 0, name="Sun", radius=.075, mass=1000.0)
        for i, (name, (radius, *_rest)) in enumerate(WORLDS.items()):
            self.orbiting(name, sun, ORBITS[i], i * 2.4 + .6, radius=radius,
                          mass=.004 if i > 3 else .0006)
        self.selected = None

    def _tex(self, key, colours, kind):
        if key not in self.tex:
            self.tex[key] = texture(colours, kind, len(self.tex) + 11)
        return self.tex[key]

    def add(self, kind, x, y, vx=0.0, vy=0.0, name=None, radius=None, mass=None):
        if len(self.bodies) >= MAX_BODIES:
            self.say("that's as many worlds as I can hold")
            return None
        if kind == "sun":
            name = name or f"Sun {sum(b['kind'] == 'sun' for b in self.bodies) + 1}"
            colours = self.rng.choice((("#ff7a18", "#ffe27a"), ("#ff4d2e", "#ffb060"), ("#4d8bff", "#d6ecff")))
            if name == "Sun":
                colours = ("#ff8a18", "#fff0a0")
            tex = self._tex(name + colours[0], colours, "sun")
            radius, mass, glowcol = radius or .06, mass or 700.0, colours[0]
        elif kind == "hole":
            name, tex, radius, mass, glowcol = "Black hole", None, .032, 2200.0, "#a05cff"
        else:
            known = WORLDS.get(name or "")
            colours = known[1] if known else self.rng.choice(EXTRA)
            look = known[2] if known else self.rng.choice(("rock", "bands", "earth", "cloud"))
            name = name or f"World {self.rng.randint(100, 999)}"
            tex = self._tex(name, colours, look)
            radius, mass, glowcol = radius or self.rng.uniform(.018, .042), mass or .001, colours[1]
        body = {"kind": kind, "name": name, "p": np.array([x, y], float), "v": np.array([vx, vy], float),
                "r": radius, "m": mass, "tex": tex, "col": glowcol, "spin": self.rng.random(), "trail": []}
        self.bodies.append(body)
        return body

    def orbiting(self, name, sun, distance, angle, **kw):
        """A planet set going at the speed that keeps it circling."""
        p = sun["p"] + (math.cos(angle) * distance, math.sin(angle) * distance)
        speed = math.sqrt(G * sun["m"] * distance ** 2 / (distance ** 2 + SOFT) ** 1.5)
        v = sun["v"] + (-math.sin(angle) * speed, math.cos(angle) * speed)
        return self.add("planet", p[0], p[1], v[0], v[1], name=name, **kw)

    def remove(self, body):
        self.bodies = [b for b in self.bodies if b is not body]
        if self.selected is body:
            self.selected = None

    def explode(self, body, size=None):
        if not has(self.bodies, body):
            return
        x, y = self.screen(body["p"])
        self.remove(body)
        if body["kind"] == "hole":
            return
        big = body["kind"] == "sun"
        self.boom(x, y, body["col"], size or (2.4 if big else .9))
        if not big:
            for i in range(min(6, MAX_BODIES - len(self.bodies))):       # the pieces keep flying
                a = i * 1.047 + self.rng.random()
                piece = self.add("planet", *(body["p"] + (math.cos(a) * body["r"], math.sin(a) * body["r"])),
                                 *(body["v"] + (math.cos(a) * .003, math.sin(a) * .003)),
                                 name=f"debris {self.rng.randint(1000, 9999)}", radius=body["r"] * .24, mass=1e-5)
                piece["debris"] = 420

    def supernova(self):
        suns = [b for b in self.bodies if b["kind"] == "sun"]
        if not suns:
            self.say("there's no sun left to explode")
            return
        sun = self.selected if has(suns, self.selected) else suns[-1]
        where = sun["p"].copy()
        self.explode(sun, 3.0)
        x, y = self.screen(where)
        fx = getattr(self.lab, "fx", None)
        if fx:
            for k, colour in enumerate(("#ffffff", "#8fc4ff", "#ff6a3d")):
                fx.waves.append([x, y, .02, colour, .045 - k * .011])
            for k in range(5):
                a = k * math.tau / 5 + .3
                self.bolt((x, y), (x + math.cos(a) * .45, y + math.sin(a) * .7), "#ffd27a", 2.4)
        for body in self.bodies:
            d = body["p"] - where
            r = float(np.linalg.norm(d)) + 1e-6
            body["v"] += d / r * .004 / (1 + r * 4)

    def step(self):
        self.t += .033
        bodies = self.bodies
        if not bodies:
            return
        held = {id(b) for b in self.drag.values() if b is not None}
        pos = np.array([b["p"] for b in bodies])
        vel = np.array([b["v"] for b in bodies])
        mass = np.array([b["m"] for b in bodies])
        for _ in range(3):
            d = pos[None, :, :] - pos[:, None, :]
            r2 = (d * d).sum(-1) + SOFT
            np.fill_diagonal(r2, np.inf)
            acc = G * (d * (mass[None, :] / r2 ** 1.5)[..., None]).sum(1)
            vel += acc / 3
            speed = np.linalg.norm(vel, axis=1)
            fast = speed > .03
            vel[fast] *= (.03 / speed[fast])[:, None]
            for i, b in enumerate(bodies):
                if id(b) in held:
                    vel[i] = b["v"]
                else:
                    pos[i] += vel[i] / 3
        for b, p, v in zip(bodies, pos, vel):
            if id(b) not in held:
                b["p"], b["v"] = p, v
            b["spin"] += .004
            b["trail"] = (b["trail"] + [tuple(b["p"])])[-46:]
        for b in list(bodies):
            if "debris" in b:
                b["debris"] -= 1
                if b["debris"] <= 0:
                    self.remove(b)
                    continue
            if float(np.linalg.norm(b["p"])) > 3.5:
                self.remove(b)
        self._collide()

    def _collide(self):
        for i, a in enumerate(list(self.bodies)):
            for b in list(self.bodies)[i + 1:]:
                if not has(self.bodies, a) or not has(self.bodies, b):
                    continue
                if np.linalg.norm(a["p"] - b["p"]) > (a["r"] + b["r"]) * .7:
                    continue
                small, big = sorted((a, b), key=lambda o: o["m"])
                if "debris" in small:
                    self.remove(small)
                elif big["kind"] in ("sun", "hole"):          # swallowed
                    x, y = self.screen(small["p"])
                    self.remove(small)
                    self.boom(x, y, big["col"], .7)
                else:                                          # two worlds smash
                    self.explode(small)
                    self.explode(big)

    # ── the camera over it ──
    def screen(self, p) -> tuple[float, float]:
        x = .5 + (p[0] - self.cx) * self.zoom / self.aspect
        y = .52 + (p[1] - self.cy) * self.zoom * self.tilt
        return x, y

    def world_at(self, x, y):
        return np.array([(x - .5) * self.aspect / self.zoom + self.cx, (y - .52) / self.zoom / self.tilt + self.cy])

    def pick_body(self, x, y):
        best = None
        for b in self.bodies:
            bx, by = self.screen(b["p"])
            d = math.hypot((bx - x) * self.aspect, by - y)
            if d < b["r"] * self.zoom + .03 and (best is None or d < best[0]):
                best = (d, b)
        return best[1] if best else None

    aspect = 16 / 9

    def gesture(self, action):
        if action == "undo":
            self.reset()

    def hands(self, hands, aspect, now):
        self.aspect = aspect
        pins = [h for h in hands if h.pinch]
        for k in [k for k in self.drag if k not in {h.key for h in pins}]:
            self.drag.pop(k)
        if len(pins) == 2:
            d = math.hypot((pins[0].x - pins[1].x) * aspect, pins[0].y - pins[1].y)
            if self.spread:
                self.zoom = max(.4, min(5.0, self.zoom * d / max(.02, self.spread)))
            self.spread = d
            self.drag = {h.key: None for h in pins}
        else:
            self.spread = None
            for h in pins:
                first = h.key not in self.pinched
                body = self.drag.get(h.key)
                if first:
                    hit = self.pick_body(h.x, h.y)
                    self.selected = hit or self.selected
                    if self.tool == "Explode" and hit:
                        self.explode(hit)
                    elif self.tool == "Add sun":
                        self.add("sun", *self.world_at(h.x, h.y))
                    elif self.tool == "Black hole":
                        self.add("hole", *self.world_at(h.x, h.y))
                    elif self.tool == "Add planet":
                        where = self.world_at(h.x, h.y)
                        suns = [b for b in self.bodies if b["kind"] != "planet"]
                        if suns:
                            sun = min(suns, key=lambda s: np.linalg.norm(s["p"] - where))
                            d = where - sun["p"]
                            self.orbiting(None, sun, max(.08, float(np.linalg.norm(d))), math.atan2(d[1], d[0]))
                        else:
                            self.add("planet", *where)
                    body = hit if self.tool == "Move" else None
                    self.drag[h.key] = body
                    self._last = {**getattr(self, "_last", {}), h.key: (h.x, h.y)}
                lx, ly = getattr(self, "_last", {}).get(h.key, (h.x, h.y))
                if body is not None and has(self.bodies, body):
                    target = self.world_at(h.x, h.y)
                    body["v"] = np.clip((target - body["p"]) * .25, -.012, .012)
                    body["p"] = target
                elif self.tool == "Move" and not first:
                    self.cx -= (h.x - lx) * aspect / self.zoom
                    self.cy -= (h.y - ly) / self.zoom / self.tilt
                self._last[h.key] = (h.x, h.y)
        for h in hands:
            if h.gesture == "two":
                self.tilt = max(.15, min(1.0, .15 + h.y))
        self.pinched = {h.key for h in pins}
        self.step()

    def paint(self, p, W, H, main):
        self.aspect = W / max(1, H)
        back = QColor("#02030b")
        back.setAlpha(238)
        p.fillRect(0, 0, W, H, back)
        for i, (x, y, depth) in enumerate(self.stars):
            a = int(60 + 190 * depth * (.75 + .25 * math.sin(self.t * 2 + i)))
            p.setPen(QPen(QColor(200, 215, 255, a), 1 + 1.6 * depth))
            p.drawPoint(QPointF(((x - self.cx * .05 * depth) % 1.0) * W, y * H))
        for k, colour in enumerate(("#20306a", "#3a1c58", "#123e52")):      # far-off gas clouds
            light(p, W * (.2 + k * .3), H * (.3 + .25 * (k % 2)), H * .6, colour, .7, soft=True)
        suns = [b for b in self.bodies if b["kind"] == "sun"]
        for b in self.bodies:
            if len(b["trail"]) > 2 and "debris" not in b:
                c = QColor(b["col"])
                pts = [QPointF(*(np.array(self.screen(q)) * (W, H))) for q in b["trail"]]
                for i in range(1, len(pts), 2):
                    c.setAlpha(int(130 * i / len(pts)))
                    p.setPen(QPen(c, 1.4))
                    p.drawLine(pts[i - 1], pts[min(i + 1, len(pts) - 1)])
        for b in sorted(self.bodies, key=lambda b: b["p"][1]):
            x, y = self.screen(b["p"])
            x, y, r = x * W, y * H, b["r"] * self.zoom * H
            if not (-r * 4 < x < W + r * 4 and -r * 4 < y < H + r * 4):
                continue
            if b["kind"] == "hole":
                self._hole(p, x, y, r)
                continue
            if b["kind"] == "sun":
                pulse = 1 + .05 * math.sin(self.t * 3 + b["spin"] * 40)
                light(p, x, y, r * 4.0 * pulse, b["col"], .6, soft=True)
                light(p, x, y, r * 1.8, b["col"], .55)
                img = render(b["tex"], r, b["spin"], glowing=True)
            else:
                lx, ly, lz = -.5, -.4, .76
                if suns:
                    sun = min(suns, key=lambda s: np.linalg.norm(s["p"] - b["p"]))
                    d = sun["p"] - b["p"]
                    n = float(np.linalg.norm(d)) + 1e-6
                    lx, ly, lz = d[0] / n * .85, 0.0, d[1] / n * .85 + .25
                light(p, x, y, r * 1.55, b["col"], .35)                        # thin air
                img = render(b["tex"], r, b["spin"], (lx, ly, lz))
            if b["name"] == "Saturn":
                self._rings(p, x, y, r, back=True)
            p.drawImage(QRectF(x - r, y - r, 2 * r, 2 * r), img)
            if b["name"] == "Saturn":
                self._rings(p, x, y, r, back=False)
            if "debris" not in b and (b is self.selected or self.zoom > 1.3 or b["kind"] == "sun"):
                text(p, x, y + r + 12, b["name"], "#ffffff", 9, bold=False)
        for b in self.buttons:
            b.paint(p, W, H, main)
        sel = self.selected
        if sel is not None and has(self.bodies, sel):
            fact = WORLDS[sel["name"]][3] if sel["name"] in WORLDS else {
                "sun": "A star: everything here is pulled toward it.", "hole": "Nothing that touches it comes back.",
                "planet": "One of your own worlds."}[sel["kind"]]
            text(p, W / 2, H * .15, f"{sel['name']} — {fact}", "#ffffff", 11, W * .8, False)

    def _rings(self, p, x, y, r, back):
        p.setBrush(Qt.BrushStyle.NoBrush)
        for k, alpha in ((1.45, 90), (1.62, 190), (1.78, 150), (2.05, 110)):
            p.setPen(QPen(QColor(225, 205, 160, alpha), max(1.0, r * .12)))
            box = QRectF(x - r * k, y - r * k * .32, 2 * r * k, 2 * r * k * .32)
            p.drawArc(box, 0 if back else 180 * 16, 180 * 16)

    def _hole(self, p, x, y, r):
        light(p, x, y, r * 6, "#6a2cff", .6)
        for k in range(26):
            a = self.t * (2.6 - k * .05) + k * 2.4
            rr = r * (1.5 + (k % 7) * .28)
            light(p, x + math.cos(a) * rr * 1.3, y + math.sin(a) * rr * .45, r * .35,
                  "#ffb060" if k % 3 else "#c59bff", .9)
        p.setPen(QPen(QColor("#ffd9a0"), 2))
        p.setBrush(QColor("#000000"))
        p.drawEllipse(QPointF(x, y), r, r)
        p.setBrush(Qt.BrushStyle.NoBrush)
