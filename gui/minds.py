"""gui/minds.py — two hologram minds: an amber one of turning rings, a blue one of broken glass.

The geometry is made once in 3-D, then turned and drawn each frame as batches of fine lines.
"""
from __future__ import annotations

import math

import numpy as np
from PyQt6.QtCore import QLineF, QPointF, Qt
from PyQt6.QtGui import QColor, QPainter, QPen, QRadialGradient

TAU = math.pi * 2
_built: dict = {}


def _c(h: str, a: int) -> QColor:
    c = QColor(h)
    c.setAlpha(max(0, min(255, int(a))))
    return c


def _turn(pts: np.ndarray, yaw: float, pitch: float, roll: float = 0.0) -> np.ndarray:
    def rot(a, i, j):
        m = np.eye(3)
        m[i, i] = m[j, j] = math.cos(a)
        m[i, j], m[j, i] = -math.sin(a), math.sin(a)
        return m
    return pts @ (rot(roll, 0, 1) @ rot(yaw, 0, 2) @ rot(pitch, 1, 2)).T


def _lines(p, seg: np.ndarray, r: float, colour: str, alpha: int, width: float) -> None:
    """seg: (n, 2, 3). A soft wide pass under a fine bright one makes it glow."""
    if not len(seg):
        return
    near = 1.0 + 0.16 * seg[:, :, 2]
    xy = seg[:, :, :2] * (near * r)[:, :, None]
    lines = [QLineF(a, b, c, d) for a, b, c, d in xy.reshape(-1, 4).tolist()]
    p.setPen(QPen(_c(colour, alpha // 5), max(1.5, width * 3.4)))
    p.drawLines(lines[::2])
    p.setPen(QPen(_c(colour, alpha), max(0.7, width)))
    p.drawLines(lines)


def _glow(p, x, y, r, colour, alpha):
    g = QRadialGradient(QPointF(x, y), max(1.0, r))
    g.setColorAt(0, _c(colour, alpha))
    g.setColorAt(1, _c(colour, 0))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(g)
    p.drawEllipse(QPointF(x, y), r, r)


# ── amber: rings, scaffolding and a tangle of threads round an eye ──────────────
def _ring(rng, radius, z, start, span, rails, ticks):
    """A broken band: a few rails with rungs across them."""
    out = []
    a = start + np.linspace(0, span, 44)
    for k in range(rails):
        q = radius - k * 0.038
        pts = np.stack([np.cos(a) * q, np.sin(a) * q, np.full_like(a, z + k * 0.012)], 1)
        out.append(np.stack([pts[:-1], pts[1:]], 1))
    for u in start + rng.random(ticks) * span:
        hi, lo = radius + 0.012, radius - rails * 0.04 - rng.random() * 0.06
        out.append(np.array([[[math.cos(u) * hi, math.sin(u) * hi, z], [math.cos(u) * lo, math.sin(u) * lo, z]]]))
    return np.concatenate(out)


def _threads(rng, count, reach):
    """Wandering filaments that mostly circle round."""
    out = []
    for _ in range(count):
        a, far, z = rng.random() * TAU, 0.12 + rng.random() * reach, rng.normal(0, 0.28)
        pts = []
        for _ in range(9):
            a += rng.uniform(0.05, 0.17)
            far = min(reach, max(0.1, far + rng.normal(0, 0.05)))
            z += rng.normal(0, 0.04)
            pts.append((math.cos(a) * far, math.sin(a) * far, z))
        pts = np.array(pts)
        out.append(np.stack([pts[:-1], pts[1:]], 1))
    return np.concatenate(out)


def _amber_parts():
    if "amber" not in _built:
        rng = np.random.default_rng(12)
        outer = np.concatenate([_ring(rng, 1.30, 0.05, 0.3, 4.6, 3, 70), _ring(rng, 1.24, -0.22, 3.6, 3.1, 2, 36)])
        middle = np.concatenate([_ring(rng, 0.93, 0.16, 1.9, 5.0, 3, 46), _ring(rng, 1.05, -0.1, 5.6, 2.2, 6, 40)])
        inner = np.concatenate([_ring(rng, 0.60, 0.1, 0.0, 5.4, 2, 24), _ring(rng, 0.25, 0.2, 2.0, TAU, 2, 10),
                                _ring(rng, 0.13, 0.22, 0.0, TAU, 2, 0)])
        _built["amber"] = (outer, middle, inner, _threads(rng, 70, 1.15), _threads(rng, 40, 0.75))
    return _built["amber"]


def amber_mind(p: QPainter, r: float, t: float, lv: float, *_) -> None:
    outer, middle, inner, far, near = _amber_parts()
    lean_y, lean_x = 0.34 + 0.12 * math.sin(t * 0.37), 0.16 * math.sin(t * 0.29)
    p.save()
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
    _glow(p, 0, 0, r * (1.25 + 0.2 * lv), "#ff7a00", 70 + 60 * lv)

    def draw(seg, spin, colour, alpha, width):
        flat = _turn(seg.reshape(-1, 3), 0, 0, spin)
        _lines(p, _turn(flat, lean_y, lean_x).reshape(-1, 2, 3), r * (1 + 0.04 * lv), colour, alpha, r * width)

    draw(far, t * 0.16, "#ff8c0a", 130, 0.006)
    draw(outer, t * 0.11, "#ffa915", 215, 0.009)
    draw(middle, -t * 0.19, "#ffb627", 200, 0.009)
    draw(near, -t * 0.4, "#ffc94a", 150 + 80 * lv, 0.007)
    draw(inner, t * 0.33, "#ffd766", 225, 0.012)
    arm = np.array([[[-1.62, 0.02, 0.1], [-0.6, -0.02, 0.1]], [[-1.55, 0.07, 0.1], [-0.9, 0.05, 0.1]],
                    [[-0.45, 0.36, 0.3], [0.55, -0.42, 0.3]], [[-0.38, 0.42, 0.3], [0.62, -0.36, 0.3]]])
    _lines(p, arm, r, "#ffc22e", 170, r * 0.022)
    _glow(p, 0, 0, r * (0.30 + 0.25 * lv), "#fff0b0", 235)
    p.restore()


# ── blue: a shell of fractured glass round a hollow, lit from a point inside ────
def _blue_parts():
    if "blue" not in _built:
        rng = np.random.default_rng(31)
        n = 230
        y = 1 - 2 * (np.arange(n) + 0.5) / n
        a = np.arange(n) * 2.399963
        pts = np.stack([np.cos(a) * np.sqrt(1 - y * y), y, np.sin(a) * np.sqrt(1 - y * y)], 1)
        pts += rng.normal(0, 0.07, pts.shape)
        lumps = 1 + 0.17 * np.sin(pts[:, 0] * 4.1 + 1) * np.sin(pts[:, 1] * 3.3) + 0.09 * np.sin(pts[:, 2] * 7)
        pts *= (lumps * 1.12)[:, None]
        dist = np.linalg.norm(pts[:, None] - pts[None], axis=2)
        edges = sorted({tuple(sorted((i, int(j)))) for i in range(n) for j in np.argsort(dist[i])[1:5]})
        cracks = []                                    # each edge bent once, like a split in glass
        for i, j in edges:
            mid = (pts[i] + pts[j]) / 2 + rng.normal(0, 0.05, 3)
            cracks += [(pts[i], mid), (mid, pts[j])]
        core = np.array([-0.05, 0.22, 0.6])
        rays = []
        for _ in range(46):
            end = pts[rng.integers(n)]
            prev = core
            for k in range(1, 5):
                here = core + (end - core) * k / 4 + rng.normal(0, 0.055, 3) * (k < 4)
                rays.append((prev, here))
                prev = here
        _built["blue"] = (np.array(cracks), np.array(rays), core)
    return _built["blue"]


def blue_mind(p: QPainter, r: float, t: float, lv: float, *_) -> None:
    cracks, rays, core = _blue_parts()
    yaw, pitch = 0.5 * math.sin(t * 0.31), 0.22 * math.sin(t * 0.23)
    p.save()
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
    _glow(p, 0, 0, r * (1.45 + 0.2 * lv), "#0a3cff", 110 + 60 * lv)

    def placed(seg, breathe):
        flat = seg.reshape(-1, 3)
        swell = 1 + breathe * np.sin(t * 2.2 + flat[:, 0] * 5 + flat[:, 1] * 4)
        return _turn(flat * swell[:, None], yaw, pitch).reshape(-1, 2, 3)

    shell = placed(cracks, 0.022 + 0.09 * lv)
    front = shell[:, :, 2].mean(1) > 0
    _lines(p, shell[~front], r, "#1557ff", 120, r * 0.006)
    _lines(p, shell[front], r, "#2f9bff", 185, r * 0.008)
    flick = ((np.arange(len(shell)) * 7919 + int(t * 12) * 104729) % 97) < 4 + int(10 * lv)
    _lines(p, shell[flick], r, "#bfefff", 235, r * 0.012)
    _lines(p, placed(rays, 0.015 + 0.06 * lv), r, "#58c6ff", 150 + 80 * lv, r * 0.007)
    heart = _turn(core[None], yaw, pitch)[0]
    hx, hy = heart[0] * r, heart[1] * r
    _glow(p, hx, hy, r * (0.34 + 0.3 * lv), "#cfeaff", 230)
    _glow(p, hx, hy, r * 0.12, "#ffe3a0", 220)
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
    _glow(p, r * 0.08, -r * 0.42, r * 0.5, "#01063a", 205)          # the hollow
    p.restore()
