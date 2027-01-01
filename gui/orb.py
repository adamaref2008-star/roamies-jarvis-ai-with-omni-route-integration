"""gui/orb.py — a ball of light made of thousands of points, drawn without a GPU.

It opens into a ring while it listens, knits itself into a turning wire globe while it thinks, closes
into a trembling shell while it speaks and rests as a loose cloud. Every point belongs to all four
shapes at once, so it always flows from one into the next.
"""
from __future__ import annotations

import math

import numpy as np
from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QImage, QPainter, QRadialGradient

N = 8400
STATES = ("rest", "listen", "think", "speak")
REACH = 1.62                                  # how far out, in radii, a point can stray


def _shapes() -> dict:
    rng = np.random.default_rng(7)
    unit = rng.normal(size=(N, 3)); unit /= np.linalg.norm(unit, axis=1, keepdims=True)
    # rest: a loose cloud with a few strays
    far = np.clip(np.abs(rng.normal(0.72, 0.24, N)), 0.05, 1.1)
    far[: N // 40] = rng.uniform(1.05, 1.4, N // 40)
    cloud = unit * far[:, None]
    # listen: a flat ring, dense along its inner edge
    a, out = rng.uniform(0, 2 * math.pi, N), 0.74 + rng.exponential(0.17, N).clip(0, 0.8)
    ring = np.stack([np.cos(a) * out, np.sin(a) * out, rng.normal(0, 0.05, N)], 1)
    # think: a globe of thin lines round a small bright one
    wire = np.empty((N, 3)); k = np.arange(N); inner = k % 6 == 0
    turn = rng.uniform(0, 2 * math.pi, N)
    lat = (k % 5 - 2) / 3.1 * (math.pi / 2)
    wire[:, 0], wire[:, 1], wire[:, 2] = np.cos(lat) * np.cos(turn), np.sin(lat), np.cos(lat) * np.sin(turn)
    hoops = k % 4 != 1
    axes = rng.normal(size=(26, 3)); axes /= np.linalg.norm(axes, axis=1, keepdims=True)
    side = np.cross(axes, [0.3, 0.9, 0.2]); side /= np.linalg.norm(side, axis=1, keepdims=True)
    up, which = np.cross(axes, side), rng.integers(0, 26, N)
    hoop = side[which] * np.cos(turn)[:, None] + up[which] * np.sin(turn)[:, None]
    wire[hoops] = hoop[hoops]
    wire[inner] = unit[inner] * 0.34
    # speak: an even shell, with a little dust inside
    y = 1 - 2 * (k + 0.5) / N
    r, g = np.sqrt(1 - y * y), k * math.pi * (3 - math.sqrt(5))
    shell = np.stack([r * np.cos(g), y, r * np.sin(g)], 1)[rng.permutation(N)]
    shell[::9] *= rng.uniform(0.3, 0.95, len(shell[::9]))[:, None]
    return {"rest": cloud, "listen": ring, "think": wire, "speak": shell}


class Orb:
    _made = None

    def __init__(self, accent: str, pale: str):
        if Orb._made is None:
            Orb._made = {k: v.astype(np.float32) for k, v in _shapes().items()}
        self.w = dict.fromkeys(STATES, 0.0)
        self.w["rest"] = 1.0
        self.v = dict.fromkeys(STATES, 0.0)
        self.t, self.accent = 0.0, QColor(accent)
        rng = np.random.default_rng(3)
        self.seed = rng.uniform(0, 2 * math.pi, (N, 3)).astype(np.float32)
        self.light = rng.uniform(0.55, 1.25, N).astype(np.float32)
        self.light[rng.integers(0, N, 90)] = 3.2         # some points glitter
        self.lut = self._ramp(accent, pale)

    @staticmethod
    def _ramp(accent: str, pale: str):
        """Brightness to colour, already multiplied by its own opacity."""
        a, b = QColor(accent), QColor(pale)
        x = np.linspace(0, 1, 256)
        hot = np.clip((x - 0.35) / 0.65, 0, 1) ** 1.2
        alpha = np.clip(x * 1.9, 0, 1)
        ch = [(ca + (cb - ca) * hot) * alpha for ca, cb in
              ((a.red(), b.red()), (a.green(), b.green()), (a.blue(), b.blue()))]
        r, g, bl = (np.clip(c, 0, 255).astype(np.uint32) for c in ch)
        return ((alpha * 255).astype(np.uint32) << 24) | (r << 16) | (g << 8) | bl

    def step(self, dt: float, state: str) -> None:
        self.t += dt
        for s in STATES:                                 # a damped spring: no jerk at either end
            pull = 42.0 * ((s == state) - self.w[s]) - 13.0 * self.v[s]
            self.v[s] += pull * dt
            self.w[s] += self.v[s] * dt

    def _points(self, level: float):
        t, w = self.t, self.w
        total = sum(max(0.0, v) for v in w.values()) or 1.0
        out = np.zeros((N, 3), np.float32)
        for name in STATES:
            k = max(0.0, w[name]) / total
            if k < 0.004:
                continue
            q = self._made[name]
            if name == "listen":                         # faces you, turning slowly, breathing with the voice
                c, s = math.cos(t * 0.35), math.sin(t * 0.35)
                grow = 1 + 0.13 * level + 0.02 * math.sin(t * 2.3)
                q = np.stack([(q[:, 0] * c - q[:, 1] * s) * grow, (q[:, 0] * s + q[:, 1] * c) * grow, q[:, 2]], 1)
            else:
                turn = t * {"think": 1.15, "speak": 0.5, "rest": 0.3}[name]
                c, s = math.cos(turn), math.sin(turn)
                x, y, z = q[:, 0] * c + q[:, 2] * s, q[:, 1], q[:, 2] * c - q[:, 0] * s
                ct, st = math.cos(0.32), math.sin(0.32)
                y, z = y * ct - z * st, y * st + z * ct
                if name == "speak":                      # the voice pushes waves through the shell
                    wave = 1 + (0.025 + 0.085 * level) * (np.sin(4 * x + t * 6.1) * np.sin(5 * y - t * 4.7) + 0.5 * np.sin(7 * z + t * 8.3))
                    x, y, z = x * wave, y * wave, z * wave
                q = np.stack([x, y, z], 1)
            out += q * k
        mixed = 1 - max(0.0, max(w.values())) / total    # in between shapes it boils a little
        out += np.sin(self.seed + t * 2.1) * (0.012 + 0.16 * mixed)
        return out

    def paint(self, p: QPainter, cx: float, cy: float, r: float, level: float = 0.0, alpha: float = 1.0) -> None:
        if alpha <= 0.01 or r < 2:
            return
        half = r * REACH
        glow = QRadialGradient(QPointF(cx, cy), half * 1.5)
        c = QColor(self.accent)
        hole = max(0.0, min(1.0, self.w["listen"]))      # the ring is dark inside
        for at, a in ((0, (0.30 + 0.14 * level) * (1 - hole)), (0.24, (0.26 + 0.1 * level) * (1 - hole)),
                      (0.42, 0.17 + 0.10 * hole), (0.7, 0.05), (1, 0.0)):
            c.setAlphaF(min(1.0, a * alpha))
            glow.setColorAt(at, c)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(glow)
        p.drawEllipse(QPointF(cx, cy), half * 1.5, half * 1.5)

        size = int(max(48, min(560, half * 2))) // 4 * 4
        q = self._points(level)
        k = size / 2 / REACH
        x, y = q[:, 0] * k + size / 2 - 0.5, q[:, 1] * k + size / 2 - 0.5
        ix, iy = x.astype(np.int32), y.astype(np.int32)
        ok = (ix >= 0) & (iy >= 0) & (ix < size - 1) & (iy < size - 1)
        ix, iy, fx, fy = ix[ok], iy[ok], (x - ix)[ok], (y - iy)[ok]
        lit = (self.light * (0.42 + 0.58 * np.clip((q[:, 2] + 1) / 2, 0, 1)))[ok]
        at = iy * size + ix
        grid = np.bincount(np.concatenate([at, at + 1, at + size, at + size + 1]),      # each point shared by four
                           np.concatenate([lit * (1 - fx) * (1 - fy), lit * fx * (1 - fy), lit * (1 - fx) * fy, lit * fx * fy]),
                           size * size).reshape(size, size)
        gain = 92.0 * (size / 420.0) ** 1.35             # the same brightness at any size
        p.save()
        p.setOpacity(alpha)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        box = QRectF(cx - half, cy - half, half * 2, half * 2)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
        n = size // 4
        soft = grid.reshape(n, 4, n, 4).mean((1, 3))     # the bloom: a coarse copy, stretched smooth
        for cells, m, scale in ((soft, n, gain * 1.0), (grid, size, gain * 1.7)):
            px = self.lut[np.minimum(cells * scale, 255).astype(np.uint8)].astype(np.uint32)
            img = QImage(px.tobytes(), m, m, m * 4, QImage.Format.Format_ARGB32_Premultiplied)
            p.drawImage(box, img)
        p.restore()
