"""holo/fx.py — the effects every experience shares: glow, sparks, flashes, shockwaves, shake.

Positions are fractions of the view. Everything is capped so it can't run away.
"""
from __future__ import annotations

import math

import numpy as np
from PyQt6.QtCore import QLineF, QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QImage, QPainter, QPen, QRadialGradient

MAX_SPARKS = 1400
_SPRITES: dict = {}
_FIRE: dict = {}
FIRE_FRAMES = 18


def _noise(rng, size: int, cells: int) -> np.ndarray:
    g = rng.random((cells + 1, cells + 1))
    x = np.linspace(0, cells - 1e-6, size)
    i, f = x.astype(int), x - x.astype(int)
    f = f * f * (3 - 2 * f)
    top = g[i][:, i] * (1 - f) + g[i][:, i + 1] * f
    bottom = g[i + 1][:, i] * (1 - f) + g[i + 1][:, i + 1] * f
    return top * (1 - f[:, None]) + bottom * f[:, None]


def fireball(colour: str) -> list:
    """The life of one rolling fireball, as frames, made once per colour."""
    frames = _FIRE.get(colour)
    if frames is None:
        d = 96
        rng = np.random.default_rng(5)
        c = (np.arange(d) + .5) / d * 2 - 1
        x, y = np.meshgrid(c, c)
        r = np.sqrt(x * x + y * y)
        a, b = _noise(rng, d, 6), _noise(rng, d, 13)
        tint = np.array(QColor(colour).getRgb()[:3], float)
        frames = []
        for k in range(FIRE_FRAMES):
            age = k / (FIRE_FRAMES - 1)
            churn = np.roll(a, k * 2, 0) * .65 + np.roll(b, -k * 3, 1) * .35
            body = np.clip((1.02 - r - (churn - .5) * 1.3) * 2.4, 0, 1)
            holes = np.clip((churn + .75 - age * 1.25) * 2, 0, 1)         # it breaks up as it cools
            alpha = body * holes * (1 - age) ** .6 * np.clip((1 - r) * 5, 0, 1)
            heat = np.clip(1.25 - r * 1.3 - age * .9 + (churn - .5), 0, 1)[..., None]
            rgb = tint * .55 + (tint - tint * .55) * np.clip(heat * 2, 0, 1)
            rgb = rgb + (np.array((255.0, 250.0, 225.0)) - rgb) * np.clip(heat * 2 - 1, 0, 1)
            out = np.empty((d, d, 4), np.uint8)
            lit = rgb * alpha[..., None]
            out[..., 0], out[..., 1], out[..., 2], out[..., 3] = lit[..., 2], lit[..., 1], lit[..., 0], alpha * 255
            frames.append(QImage(out.tobytes(), d, d, d * 4, QImage.Format.Format_ARGB32_Premultiplied).copy())
        if len(_FIRE) > 40:
            _FIRE.clear()
        _FIRE[colour] = frames
    return frames


def _jagged(rng, a, b, rough: float, splits: int) -> list:
    pts = [np.array(a, float), np.array(b, float)]
    for _ in range(splits):
        out = [pts[0]]
        for p, q in zip(pts, pts[1:]):
            d = q - p
            out += [(p + q) / 2 + np.array((-d[1], d[0])) * rng.uniform(-rough, rough), q]
        pts = out
    return pts


def lightning(p: QPainter, rng, a, b, colour: str, width: float = 2.0, fade: float = 1.0) -> None:
    """A forked bolt between two pixel points; a different shape every call, so it flickers."""
    pts = _jagged(rng, a, b, .28, 4)
    paths = [(pts, 1.0)]
    for i in rng.integers(2, len(pts) - 2, 2):
        reach = (np.array(b) - np.array(a)) * rng.uniform(.12, .3) + rng.normal(0, 30, 2)
        paths.append((_jagged(rng, pts[i], pts[i] + reach, .3, 3), .45))
    p.save()
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
    for path, thin in paths:
        lines = [QLineF(u[0], u[1], v[0], v[1]) for u, v in zip(path, path[1:])]
        for scale, alpha, tone in ((4.5, 70, colour), (2.2, 160, colour), (1, 255, "#ffffff")):
            c = QColor(tone)
            c.setAlpha(int(alpha * fade))
            pen = QPen(c, width * scale * thin)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.drawLines(lines)
    p.restore()


def seal(p: QPainter, x: float, y: float, r: float, colour: str, t: float, strength: float = 1.0) -> None:
    """A turning magic circle: the lab's own pattern of rings, a seven-point star and ticks."""
    if r < 6 or strength <= .02:
        return
    light(p, x, y, r * 1.5, colour, .45 * strength, soft=True)
    p.save()
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
    p.setBrush(Qt.BrushStyle.NoBrush)
    c = QColor(colour)
    c.setAlpha(int(235 * min(1.0, strength)))
    for k, w in ((1.0, 2.6), (.9, 1.0), (.56, 1.6), (.2, 1.0)):
        p.setPen(QPen(c, w))
        p.drawEllipse(QPointF(x, y), r * k, r * k)
    def at(angle, k):
        return QPointF(x + math.cos(angle) * r * k, y + math.sin(angle) * r * k)
    p.setPen(QPen(c, 1.6))
    for i in range(7):
        p.drawLine(at(t + i * math.tau / 7, .9), at(t + (i + 3) * math.tau / 7, .9))
        p.drawEllipse(at(-t * 1.7 + i * math.tau / 7, .73), r * .055, r * .055)
    for i in range(36):
        p.drawLine(at(-t * .6 + i * math.tau / 36, 1.04), at(-t * .6 + i * math.tau / 36, 1.13 if i % 3 == 0 else 1.08))
    p.restore()


def sprite(colour: str, soft: bool = False) -> QImage:
    """A soft glowing dot with a white-hot centre, made once per colour."""
    key = (colour, soft)
    img = _SPRITES.get(key)
    if img is None:
        img = QImage(64, 64, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(0)
        p = QPainter(img)
        g = QRadialGradient(32, 32, 32)
        stops = ((0, 110, False), (.5, 45, False), (1, 0, False)) if soft else \
            ((0, 255, True), (.18, 230, False), (.45, 70, False), (1, 0, False))
        for at, alpha, white in stops:
            c = QColor("#ffffff" if white else colour)
            c.setAlpha(alpha)
            g.setColorAt(at, c)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(g)
        p.drawEllipse(0, 0, 64, 64)
        p.end()
        if len(_SPRITES) > 200:
            _SPRITES.clear()
        _SPRITES[key] = img
    return img


def light(p: QPainter, x: float, y: float, r: float, colour: str, strength: float = 1.0,
          soft: bool = False) -> None:
    """Add light at a pixel position (brightens what's already there)."""
    if r < .5 or strength <= 0:
        return
    before_mode, before_alpha = p.compositionMode(), p.opacity()
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
    p.setOpacity(min(1.0, strength))
    p.drawImage(QRectF(x - r, y - r, 2 * r, 2 * r), sprite(colour, soft))
    p.setOpacity(before_alpha)
    p.setCompositionMode(before_mode)


class Effects:
    def __init__(self, seed: int = 3):
        self.rng = np.random.default_rng(seed)
        self.clear()

    def clear(self) -> None:
        self.pos = np.zeros((0, 2))
        self.vel = np.zeros((0, 2))
        self.life = np.zeros(0)
        self.size = np.zeros(0)
        self.fall = np.zeros(0)
        self.col = np.zeros(0, dtype=object)
        self.waves: list = []           # [x, y, radius, colour, speed]
        self.flash = [0.0, "#ffffff"]
        self.shake = 0.0
        self.punch, self.focus, self.dim = 0.0, (.5, .5), 0.0
        self.balls: list = []           # [x, y, size, colour, age, speed, turn]
        self.smoke: list = []           # [x, y, size, age]
        self.bolts: list = []           # [a, b, colour, frames left, width]
        self.trails: dict = {}

    def bolt(self, a, b, colour="#9fd8ff", frames=9, width=2.0):
        self.bolts = self.bolts[-9:] + [[a, b, colour, frames, width]]

    def puff(self, x, y, size=.06):
        self.smoke = self.smoke[-12:] + [[x, y, size, 0.0]]

    def sparks(self, x, y, n, colour, speed=.01, size=.012, fall=.0002, up=0.0, spread=0.0, aspect=16 / 9):
        n = int(n)
        a = self.rng.random(n) * 2 * math.pi
        v = self.rng.random(n) ** .5 * speed
        pos = np.c_[x + self.rng.normal(0, spread, n) / aspect, y + self.rng.normal(0, spread, n)]
        vel = np.c_[np.cos(a) * v / aspect, np.sin(a) * v - up]
        self.pos = np.vstack([self.pos, pos])[-MAX_SPARKS:]
        self.vel = np.vstack([self.vel, vel])[-MAX_SPARKS:]
        self.life = np.r_[self.life, self.rng.uniform(.6, 1.0, n)][-MAX_SPARKS:]
        self.size = np.r_[self.size, self.rng.uniform(.5, 1.3, n) * size][-MAX_SPARKS:]
        self.fall = np.r_[self.fall, np.full(n, fall)][-MAX_SPARKS:]
        self.col = np.r_[self.col, np.array([colour] * n, dtype=object)][-MAX_SPARKS:]

    def boom(self, x, y, colour="#ffb020", size=1.0, aspect=16 / 9, ring=True):
        """An explosion: hot core, flying embers, a shockwave, a flash and a jolt."""
        size = max(.1, min(3.0, size))
        self.balls = self.balls[-5:] + [[x, y, .07 + .085 * size, colour, 0.0, 1.0 / (.8 + .35 * size),
                                         0.0]]
        for _ in range(int(2 + size * 2)):
            dx, dy = self.rng.normal(0, .035 * size, 2)
            self.puff(x + dx / aspect, y + dy, .05 + .04 * size)
        if size > .9:
            self.dim = max(self.dim, min(.5, .22 * size))
            self.punch, self.focus = max(self.punch, min(.07, .025 * size)), (x, y)
            for i in range(int(min(3, size * 2))):
                a = self.rng.uniform(0, math.tau)
                reach = self.rng.uniform(.14, .26) * size ** .5
                self.bolt((x, y), (x + math.cos(a) * reach / aspect, y + math.sin(a) * reach), colour, 7, 1.3)
        self.sparks(x, y, 70 * size, colour, .022 * size, .012, .00035, aspect=aspect)
        self.sparks(x, y, 10 * size, "#ffffff", .012 * size, .012, 0, aspect=aspect)
        self.sparks(x, y, 14 * size, "#ff5a1f", .007 * size, .024, -.0001, aspect=aspect)
        if ring:
            self.waves = self.waves[-12:] + [[x, y, .01, colour, .025 * size]]
        if size > .6:
            self.flash = [min(.28, .11 * size), colour]
            self.shake = max(self.shake, min(1.0, .45 * size))

    def trail(self, key, x, y, colour):
        self.trails.setdefault(key, []).append((x, y, colour))
        del self.trails[key][:-14]

    def update(self, live_keys=()) -> None:
        if len(self.life):
            self.vel[:, 1] += self.fall
            self.vel *= .975
            self.pos += self.vel
            self.life -= .022
            keep = self.life > 0
            if not keep.all():
                for name in ("pos", "vel", "life", "size", "fall", "col"):
                    setattr(self, name, getattr(self, name)[keep])
        for f in self.balls:
            f[4] += .05 * f[5]
        self.balls = [f for f in self.balls if f[4] < 1]
        for s in self.smoke:
            s[1] -= .0025
            s[2] *= 1.028
            s[3] += .028
        self.smoke = [s for s in self.smoke if s[3] < 1]
        for b in self.bolts:
            b[3] -= 1
        self.bolts = [b for b in self.bolts if b[3] > 0]
        self.punch *= .8
        self.dim *= .88
        for w in self.waves:
            w[2] += w[4]
        self.waves = [w for w in self.waves if w[2] < 1.3]
        self.flash[0] *= .82
        self.shake *= .86
        for k in list(self.trails):
            if k not in live_keys:
                self.trails[k] = self.trails[k][2:]
                if not self.trails[k]:
                    del self.trails[k]

    def offset(self, H: int) -> tuple[float, float]:
        if self.shake < .02:
            return 0.0, 0.0
        dx, dy = self.rng.uniform(-1, 1, 2) * self.shake * H * .018
        return float(dx), float(dy)

    def paint(self, p: QPainter, W: int, H: int) -> None:
        if self.dim > .02:                       # the room darkens so the blast stands out
            p.fillRect(-40, -40, W + 80, H + 80, QColor(0, 0, 8, int(255 * self.dim)))
        for x, y, size, age in self.smoke:
            r = size * H
            p.setOpacity(.8 * (1 - age))
            p.drawImage(QRectF(x * W - r, y * H - r, 2 * r, 2 * r), sprite("#15101c", True))
        p.setOpacity(1.0)
        if self.balls:
            p.save()
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
            for x, y, size, colour, age, _speed, turn in self.balls:
                r = min(H * .34, size * H * (.45 + .9 * age ** .4))
                frame = fireball(colour)[int(age * (FIRE_FRAMES - 1))]
                p.drawImage(QRectF(x * W - r, y * H - r, 2 * r, 2 * r), frame)
            p.restore()
        for a, b, colour, left, width in self.bolts:
            lightning(p, self.rng, (a[0] * W, a[1] * H), (b[0] * W, b[1] * H), colour, width, min(1.0, left / 5))
        for trail in self.trails.values():
            for i, (x, y, colour) in enumerate(trail):
                light(p, x * W, y * H, H * .004 * (i + 2) * .6, colour, i / len(trail) * .8)
        if len(self.life):
            p.save()
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
            step = max(1, -(-len(self.life) // 420))       # draw a sample when there are very many
            for i in range(0, len(self.life), step):
                r = self.size[i] * H * (.35 + self.life[i])
                x, y = self.pos[i, 0] * W, self.pos[i, 1] * H
                vx, vy = self.vel[i, 0] * W, self.vel[i, 1] * H
                if vx * vx + vy * vy > 9:                       # fast ones leave a streak
                    c = QColor(self.col[i])
                    c.setAlpha(int(230 * min(1.0, self.life[i])))
                    p.setPen(QPen(c, max(1.0, r * .28)))
                    p.drawLine(QLineF(x, y, x - vx * 2.6, y - vy * 2.6))
                    r *= .65
                p.drawImage(QRectF(x - r, y - r, 2 * r, 2 * r), sprite(self.col[i]))
            p.restore()
        for x, y, r, colour, _s in self.waves:
            fade = max(0.0, 1 - r / 1.3)
            c = QColor(colour)
            for width, alpha in ((9, 60), (2, 255)):
                c.setAlpha(int(alpha * fade))
                p.setPen(QPen(c, width * fade + 1))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawEllipse(QPointF(x * W, y * H), r * H, r * H)
        if self.flash[0] > .02:
            c = QColor(self.flash[1])
            c.setAlpha(int(255 * self.flash[0]))
            p.fillRect(0, 0, W, H, c)


class Bloom:
    """Makes bright things shine. Turns itself off if the PC can't keep up."""

    def __init__(self):
        self.on = True
        self.layer: QImage | None = None
        self.slow = 0

    def begin(self, W: int, H: int) -> QPainter:
        # On a big window the glowing things are drawn smaller and stretched: far fewer pixels to fill.
        k = min(1.0, (1_100_000 / max(1, W * H)) ** 0.5)
        w, h = max(1, round(W * k)), max(1, round(H * k))
        if self.layer is None or self.layer.width() != w or self.layer.height() != h:
            self.layer = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
        self.full = (W, H)
        self.layer.fill(0)
        q = QPainter(self.layer)
        q.setRenderHint(QPainter.RenderHint.Antialiasing)
        q.scale(w / max(1, W), h / max(1, H))
        return q

    def end(self, p: QPainter) -> None:
        W, H = self.layer.width(), self.layer.height()
        fast = Qt.TransformationMode.SmoothTransformation
        ignore = Qt.AspectRatioMode.IgnoreAspectRatio
        small = self.layer.scaled(max(1, W // 4), max(1, H // 4), ignore, fast)
        tiny = small.scaled(max(1, W // 12), max(1, H // 12), ignore, fast)
        tiny = tiny.scaled(small.width(), small.height(), ignore, fast)     # two steps: no blocks
        # the glow is added on the small layer, so the window is filled once, not three times
        q = QPainter(self.layer)
        q.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        q.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
        for img, strength in ((small, .28), (tiny, .34)):
            q.setOpacity(strength)
            q.drawImage(QRectF(0, 0, W, H), img)
        q.end()
        p.save()
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.drawImage(QRectF(0, 0, *self.full), self.layer)
        p.restore()

    def timed(self, seconds: float) -> bool:
        """Report how long a frame took; True if that just switched the glow off."""
        self.slow = self.slow + 1 if seconds > .045 else max(0, self.slow - 1)
        if self.on and self.slow > 30:
            self.on = False
            return True
        return False
