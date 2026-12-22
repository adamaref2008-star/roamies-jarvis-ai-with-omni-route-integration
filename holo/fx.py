"""holo/fx.py — the effects every experience shares: glow, sparks, flashes, shockwaves, shake.

Positions are fractions of the view. Everything is capped so it can't run away.
"""
from __future__ import annotations

import math

import numpy as np
from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QImage, QPainter, QPen, QRadialGradient

MAX_SPARKS = 1400
_SPRITES: dict = {}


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
        self.trails: dict = {}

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
        for trail in self.trails.values():
            for i, (x, y, colour) in enumerate(trail):
                light(p, x * W, y * H, H * .004 * (i + 2) * .6, colour, i / len(trail) * .8)
        if len(self.life):
            p.save()
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
            step = max(1, len(self.life) // 700)       # draw a sample when there are very many
            for i in range(0, len(self.life), step):
                r = self.size[i] * H * (.35 + self.life[i])
                p.drawImage(QRectF(self.pos[i, 0] * W - r, self.pos[i, 1] * H - r, 2 * r, 2 * r), sprite(self.col[i]))
            p.restore()
        for x, y, r, colour, _s in self.waves:
            fade = max(0.0, 1 - r / 1.3)
            c = QColor(colour)
            for width, alpha in ((18, 40), (7, 110), (2, 255)):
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
        if self.layer is None or self.layer.width() != W or self.layer.height() != H:
            self.layer = QImage(max(1, W), max(1, H), QImage.Format.Format_ARGB32_Premultiplied)
        self.layer.fill(0)
        q = QPainter(self.layer)
        q.setRenderHint(QPainter.RenderHint.Antialiasing)
        return q

    def end(self, p: QPainter) -> None:
        W, H = self.layer.width(), self.layer.height()
        p.drawImage(0, 0, self.layer)
        fast = Qt.TransformationMode.SmoothTransformation
        ignore = Qt.AspectRatioMode.IgnoreAspectRatio
        small = self.layer.scaled(max(1, W // 4), max(1, H // 4), ignore, fast)
        tiny = small.scaled(max(1, W // 12), max(1, H // 12), ignore, fast)
        tiny = tiny.scaled(small.width(), small.height(), ignore, fast)     # two steps: no blocks
        p.save()
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
        for img, strength in ((small, .28), (tiny, .34)):
            p.setOpacity(strength)
            p.drawImage(QRectF(0, 0, W, H), img)
        p.restore()

    def timed(self, seconds: float) -> bool:
        """Report how long a frame took; True if that just switched the glow off."""
        self.slow = self.slow + 1 if seconds > .045 else max(0, self.slow - 1)
        if self.on and self.slow > 30:
            self.on = False
            return True
        return False
