"""gui/ultron_scene.py — Ultron's centrepiece: the neural blob and the burning face.

Two looks, switched live from the dock (BLOB / FACE) or by voice:

    blob   a living neural orb: a few thousand points on a sphere that is
           pushed around by moving 3-D noise, laced with organic contour
           lines. It breathes when idle, churns while thinking and swells
           with the real audio level while Ultron speaks.

    face   a glowing wireframe head and shoulders standing in a red void,
           with wireframe mountain ranges on both sides, golden lightning
           crawling up them, and a core of sparks burning in the face that
           flares with the voice.

Everything is software QPainter + numpy, like gui/reactor.py and core/avatar.py:
no OpenGL, no GPU, no new dependency. The expensive parts are vectorised and the
static parts (background glow) are cached per size, so a frame costs a few ms.
The scene keeps its own palette — Ultron is red whatever accent JARVIS had.
"""
from __future__ import annotations

import math
import random

import numpy as np
from PyQt6.QtCore import QLineF, QPointF, QRectF, Qt
from PyQt6.QtGui import (QBrush, QColor, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
                         QPolygonF, QRadialGradient)

# Ultron palette
RED = QColor("#ff1e3c")
HOT = QColor("#ff5a78")
PINK = QColor("#ff9fb4")
EMBER = QColor("#ff8a1e")
GOLD = QColor("#ffd36a")
VOID = QColor("#070001")
DEEP = QColor("#3c0410")


def _a(col: QColor, alpha: float) -> QColor:
    c = QColor(col)
    c.setAlphaF(max(0.0, min(1.0, alpha)))
    return c


def _fib_sphere(n: int) -> np.ndarray:
    i = np.arange(n) + 0.5
    phi = np.arccos(1 - 2 * i / n)
    th = math.pi * (1 + 5 ** 0.5) * i
    return np.stack([np.cos(th) * np.sin(phi), np.cos(phi), np.sin(th) * np.sin(phi)], 1)


class UltronScene:
    """Holds the animation state for both looks. step() advances it, paint_*
    draws it. Safe to keep for the life of the window."""

    # Vertical extent of the face scene, in head radii, above / below centre.
    FACE_TOP = 1.25
    FACE_BOTTOM = 1.9

    def __init__(self):
        self.t = 0.0
        self.energy = 0.0          # smoothed "how active": speech, thinking
        self.amp = 0.0
        self.speaking = False
        self.thinking = False
        self.muted = False
        self.yaw = 0.0
        self._rng = random.Random(8080)
        # blob
        self._pts = _fib_sphere(2200)
        self._rings = [self._ring(k) for k in range(15)]
        # face sparks (in head space)
        n = 260
        r = np.random.default_rng(3)
        self._sparks = np.stack([r.normal(0, 0.16, n), r.normal(0.05, 0.16, n),
                                 r.uniform(0, math.tau, n), r.uniform(0.5, 1.6, n)], 1)
        # lightning
        self._bolts: list[tuple[list[tuple[float, float]], float]] = []
        self._bolt_t = 0.0
        self.form = "armor"          # face look: "armor" (the metal Ultron) | "hologram" (glowing outline)
        self.blob_style = "neural"   # blob look: "neural" (golden sphere) | "classic" (red cell)
        self._neural_init()
        self._bg_cache: QPixmap | None = None

        self._bg_key = None

    # ── animation ────────────────────────────────────────────────────────────
    def step(self, dt: float, amp: float, speaking: bool, thinking: bool, muted: bool) -> None:
        dt = max(0.0, min(0.1, dt))
        self.speaking, self.thinking, self.muted = speaking, thinking, muted
        self.amp = amp
        target = 0.15 + (0.55 if thinking else 0.0) + (0.35 + amp * 1.4 if speaking else amp * 0.6)
        if muted:
            target = 0.05
        self.energy += (target - self.energy) * min(1.0, dt * 4.0)
        self.t += dt * (0.6 + self.energy * 1.4)
        self.yaw = 0.22 * math.sin(self.t * 0.37) + 0.06 * math.sin(self.t * 1.3)
        self._bolt_t -= dt
        if self._bolt_t <= 0:
            self._bolt_t = self._rng.uniform(0.06, 0.16) / (0.6 + self.energy)
            self._bolts = [(self._bolt(), self._rng.uniform(0.5, 1.0))
                           for _ in range(self._rng.randint(2, 4 + int(self.energy * 4)))]

    # ── blob ─────────────────────────────────────────────────────────────────
    @staticmethod
    def _ring(k: int) -> np.ndarray:
        """A tilted great-circle-ish loop used for the organic contour lines."""
        rng = np.random.default_rng(100 + k)
        a = np.linspace(0, math.tau, 90)
        lat = rng.uniform(-0.9, 0.9)
        r = math.sqrt(1 - lat * lat)
        ring = np.stack([np.cos(a) * r, np.full_like(a, lat), np.sin(a) * r], 1)
        ax, az = rng.uniform(0, math.pi), rng.uniform(0, math.pi)
        rx = np.array([[1, 0, 0], [0, math.cos(ax), -math.sin(ax)], [0, math.sin(ax), math.cos(ax)]])
        rz = np.array([[math.cos(az), -math.sin(az), 0], [math.sin(az), math.cos(az), 0], [0, 0, 1]])
        return ring @ rx.T @ rz.T

    def _displace(self, P: np.ndarray) -> np.ndarray:
        t, e = self.t, self.energy
        x, y, z = P[:, 0], P[:, 1], P[:, 2]
        n = (np.sin(x * 3.1 + t * 1.3) * np.cos(y * 2.7 - t * 0.9)
             + 0.6 * np.sin(z * 4.3 + y * 1.7 + t * 1.9)
             + 0.35 * np.sin((x + z) * 6.0 - t * 2.6))
        k = 0.06 + 0.09 * e + 0.07 * self.amp
        return P * (1.0 + k * n)[:, None]

    def _rot(self) -> np.ndarray:
        a, b = self.t * 0.45, 0.35 + 0.15 * math.sin(self.t * 0.21)
        ry = np.array([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]])
        rx = np.array([[1, 0, 0], [0, math.cos(b), -math.sin(b)], [0, math.sin(b), math.cos(b)]])
        return ry.T @ rx.T

    def paint_blob_classic(self, p: QPainter, cx: float, cy: float, r: float) -> None:
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        e = self.energy
        # outer glow
        g = QRadialGradient(cx, cy, r * 2.0)
        g.setColorAt(0.0, _a(RED, 0.22 + 0.18 * e))
        g.setColorAt(0.45, _a(RED, 0.06 + 0.06 * e))
        g.setColorAt(1.0, _a(RED, 0.0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(g))
        p.drawEllipse(QPointF(cx, cy), r * 2.0, r * 2.0)

        R = self._rot()
        scale = r * (0.92 + 0.10 * e + 0.12 * self.amp)

        # body: a soft filled core so it reads as a mass, not a cloud
        core = QRadialGradient(cx - r * 0.2, cy - r * 0.25, scale * 1.15)
        core.setColorAt(0.0, _a(HOT, 0.50 + 0.2 * e))
        core.setColorAt(0.6, _a(RED, 0.34))
        core.setColorAt(0.92, _a(QColor("#7a0418"), 0.30))
        core.setColorAt(1.0, _a(DEEP, 0.0))
        p.setBrush(QBrush(core))
        # the body follows the same noise as the points, so the edge wobbles
        edge = np.linspace(0, math.tau, 96)
        ring = np.stack([np.cos(edge), np.sin(edge), np.zeros_like(edge)], 1)
        E = self._displace(ring @ R.T) @ R
        body = QPolygonF([QPointF(cx + float(x) * scale, cy - float(y) * scale)
                          for x, y in zip(E[:, 0], E[:, 1])])
        p.drawPolygon(body)

        # contour lines
        p.setBrush(Qt.BrushStyle.NoBrush)
        for k, ring in enumerate(self._rings):
            Q = self._displace(ring) @ R
            path = QPainterPath()
            front = Q[:, 2]
            for i, (x, y) in enumerate(zip(Q[:, 0], Q[:, 1])):
                pt = QPointF(cx + x * scale, cy - y * scale)
                (path.moveTo if i == 0 else path.lineTo)(pt)
            depth = float(np.mean(front))
            p.setPen(QPen(_a(PINK if k % 3 == 0 else RED, 0.18 + 0.22 * (depth + 1) / 2 + 0.2 * e), 1.0))
            p.drawPath(path)

        # particles, bucketed by depth so they draw in a handful of calls
        Q = self._displace(self._pts) @ R
        xs = cx + Q[:, 0] * scale
        ys = cy - Q[:, 1] * scale
        zs = Q[:, 2]
        order = np.argsort(zs)
        buckets = np.array_split(order, 5)
        for bi, idx in enumerate(buckets):
            f = (bi + 1) / 5.0
            col = PINK if bi == 4 else HOT if bi >= 3 else RED
            pen = QPen(_a(col, 0.16 + 0.70 * f * (0.7 + 0.3 * e)), 0.8 + 1.4 * f)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.drawPoints(QPolygonF([QPointF(float(xs[i]), float(ys[i])) for i in idx]))

        # rim highlight along the wobbling edge
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(_a(PINK, 0.30 + 0.3 * e), 1.3))
        p.drawPolygon(body)
        p.restore()

    # ── face ─────────────────────────────────────────────────────────────────
    @staticmethod
    def _half_width(y: float) -> float:
        """Half-width of the figure at height y (head radii; +y is up)."""
        if y > -0.62:                                  # skull and face
            yc, ry = 0.18, 1.05
            u = (y - yc) / ry
            if abs(u) >= 1:
                return 0.0
            w = 0.66 * math.sqrt(1 - u * u)
            if y < 0.05:                               # jaw taper to the chin
                w *= 1.0 - 0.38 * min(1.0, (0.05 - y) / 0.67) ** 1.3
            return w
        if y > -0.95:                                  # neck, matching the chin
            return 0.265 + 0.07 * ((-0.62 - y) / 0.33)
        # trapezius, then shoulders sweeping out
        d = (-0.95 - y)
        return 0.335 + 2.4 * (1 - math.exp(-d * 2.0)) ** 1.2

    def _silhouette(self, cx, cy, r, yaw, bottom: float = -1.95) -> QPainterPath:
        ys = np.linspace(1.2292, bottom, 140)
        sq = math.cos(yaw) * 0.12 + 0.88
        left, right = [], []
        for y in ys:
            w = self._half_width(float(y)) * sq * r
            shift = math.sin(yaw) * r * 0.10 * max(0.0, (y + 0.6))
            left.append(QPointF(cx - w + shift, cy - y * r))
            right.append(QPointF(cx + w + shift, cy - y * r))
        path = QPainterPath()
        path.moveTo(left[0])
        for pt in left[1:]:
            path.lineTo(pt)
        path.moveTo(right[0])
        for pt in right[1:]:
            path.lineTo(pt)
        path.moveTo(left[0])
        path.lineTo(right[0])
        return path

    def _glow_path(self, p: QPainter, path: QPainterPath, col: QColor, k: float) -> None:
        p.setBrush(Qt.BrushStyle.NoBrush)
        for w, a in ((16, 0.05), (9, 0.11), (4.5, 0.30), (1.8, 0.95)):
            pen = QPen(_a(col, a * k), w)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            p.setPen(pen)
            p.drawPath(path)

    def _background(self, p: QPainter, W: int, H: int) -> None:
        key = (W, H)
        if self._bg_cache is None or self._bg_key != key:
            pm = QPixmap(max(1, W), max(1, H))
            pm.fill(VOID)
            q = QPainter(pm)
            g = QRadialGradient(W / 2, H * 0.45, max(W, H) * 0.75)
            g.setColorAt(0.0, _a(QColor("#8a0a24"), 0.85))
            g.setColorAt(0.45, _a(QColor("#3a0410"), 0.9))
            g.setColorAt(1.0, _a(VOID, 1.0))
            q.fillRect(0, 0, W, H, QBrush(g))
            q.end()
            self._bg_cache, self._bg_key = pm, key
        p.drawPixmap(0, 0, self._bg_cache)

    def _terrain_rows(self, W: float, H: float, base_y: float):
        """Wireframe mountain ranges on both sides, as rows of points."""
        rows = []
        cols = np.linspace(0, 1, 90)
        side = np.clip(np.abs(cols - 0.5) * 2.0, 0, 1) ** 1.6     # low in the middle
        for k in range(14):
            depth = k / 13.0
            ph = self.t * 0.12 + k * 0.55
            ridge = 1.0 - np.abs(np.sin(cols * 9.0 + k * 0.9 + ph * 0.3))
            h = (ridge ** 2 * 0.75 + np.abs(np.sin(cols * 23 + ph)) * 0.25
                 + np.sin(cols * 61 - ph * 1.7) * 0.07 + np.sin(cols * 147 + k * 3) * 0.04)
            h = np.clip(h, 0, None) * side * (0.45 + 0.55 * (1 - depth))
            y0 = base_y + depth * H * 0.06
            ys = y0 - h * H * 0.60 * (1 - 0.35 * depth)
            xs = cols * W
            rows.append((xs, ys, depth))
        return rows

    def _bolt(self) -> list[tuple[float, float]]:
        """A jagged bolt in unit space (0..1, 0..1), climbing a mountain side."""
        rng = self._rng
        x = rng.choice([rng.uniform(0.03, 0.28), rng.uniform(0.72, 0.97)])
        y = rng.uniform(0.86, 0.99)
        pts = [(x, y)]
        top = rng.uniform(0.30, 0.60)
        while y > top:
            y -= rng.uniform(0.02, 0.05)
            x += rng.uniform(-0.018, 0.018)
            pts.append((x, y))
        return pts

    # ══ the golden neural sphere ═════════════════════════════════════════════
    def _neural_init(self):
        rng = np.random.default_rng(1015)
        n = 170
        P = _fib_sphere(n) * (1.0 + rng.normal(0, 0.035, (n, 1)))
        self._nodes = P.astype(np.float32)
        # a mesh: each node to its 3 nearest, plus long chords straight through
        d = np.linalg.norm(P[:, None, :] - P[None, :, :], axis=2)
        edges = set()
        for i in range(n):
            for j in np.argsort(d[i])[1:4]:
                edges.add((min(i, j), max(i, j)))
        for _ in range(46):
            i, j = rng.integers(0, n, 2)
            if i != j:
                edges.add((min(i, j), max(i, j)))
        self._edges = np.array(sorted(edges), dtype=np.int32)
        # tilted orbit rings
        self._orbits = []
        for k in range(5):
            a = np.linspace(0, math.tau, 120)
            ring = np.stack([np.cos(a), np.zeros_like(a), np.sin(a)], 1) * rng.uniform(0.96, 1.12)
            ax, az = rng.uniform(-1.2, 1.2), rng.uniform(-1.2, 1.2)
            rx = np.array([[1, 0, 0], [0, math.cos(ax), -math.sin(ax)], [0, math.sin(ax), math.cos(ax)]])
            rz = np.array([[math.cos(az), -math.sin(az), 0], [math.sin(az), math.cos(az), 0], [0, 0, 1]])
            self._orbits.append((ring @ rx.T @ rz.T).astype(np.float32))
        # meridians and parallels
        self._globe = []
        a = np.linspace(0, math.tau, 97)
        for k in range(6):
            lon = k * math.pi / 6
            self._globe.append(np.stack([np.cos(a) * math.cos(lon), np.sin(a), np.cos(a) * math.sin(lon)], 1).astype(np.float32))
        for lat in (-0.6, -0.25, 0.25, 0.6):
            rr = math.sqrt(1 - lat * lat)
            self._globe.append(np.stack([np.cos(a) * rr, np.full_like(a, lat), np.sin(a) * rr], 1).astype(np.float32))
        # spokes from the core to the shell
        self._spokes = _fib_sphere(18).astype(np.float32)
        self._twinkle = rng.uniform(0, math.tau, n).astype(np.float32)

    def _neural_rot(self):
        a = self.t * 0.32
        b = 0.28 + 0.12 * math.sin(self.t * 0.17)
        ry = np.array([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]])
        rx = np.array([[1, 0, 0], [0, math.cos(b), -math.sin(b)], [0, math.sin(b), math.cos(b)]])
        return (ry.T @ rx.T).astype(np.float32)

    def paint_blob(self, p: QPainter, cx: float, cy: float, r: float) -> None:
        if self.blob_style != "neural":
            return self.paint_blob_classic(p, cx, cy, r)
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        e, amp = self.energy, self.amp
        GOLD_HI = QColor("#ffe3a0")
        ORANGE = QColor("#ff9a2e")
        AMBER = QColor("#ffb84d")
        # warm haze behind it
        g = QRadialGradient(cx, cy, r * 1.7)
        g.setColorAt(0.0, _a(ORANGE, 0.10 + 0.10 * e))
        g.setColorAt(0.55, _a(QColor("#5a1e00"), 0.06 + 0.05 * e))
        g.setColorAt(1.0, _a(ORANGE, 0.0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(g))
        p.drawEllipse(QPointF(cx, cy), r * 1.9, r * 1.9)

        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)   # light adds up, like a hologram
        R = self._neural_rot()
        breathe = 1.0 + 0.03 * math.sin(self.t * 1.7) + 0.08 * amp
        N = self._nodes @ R
        # a nervous shimmer while it thinks or talks
        if e > 0.2:
            N = N * (1.0 + (np.sin(self._twinkle * 3 + self.t * 9) * 0.012 * e))[:, None]
        sc = r * breathe
        X, Y, Z = cx + N[:, 0] * sc, cy - N[:, 1] * sc, N[:, 2]

        # mesh + chords, bucketed by depth into four passes (one drawLines each)
        E = self._edges
        zmid = (Z[E[:, 0]] + Z[E[:, 1]]) * 0.5
        order = np.argsort(zmid)
        for bi, idx in enumerate(np.array_split(order, 4)):
            f = (bi + 1) / 4
            col = GOLD_HI if bi == 3 else AMBER if bi >= 2 else ORANGE
            p.setPen(QPen(_a(col, 0.05 + 0.22 * f * (0.7 + 0.5 * e)), 0.6 + 0.7 * f))
            p.drawLines([QLineF(float(X[E[i, 0]]), float(Y[E[i, 0]]), float(X[E[i, 1]]), float(Y[E[i, 1]])) for i in idx])

        # the globe's own lines: meridians and parallels, faint behind, bright in front
        for G in self._globe:
            Q = G @ R
            front = Q[:, 2] > 0
            for sel, a in ((~front, 0.06), (front, 0.30 + 0.15 * e)):
                pts = [QLineF(cx + float(Q[i, 0]) * sc, cy - float(Q[i, 1]) * sc,
                              cx + float(Q[i + 1, 0]) * sc, cy - float(Q[i + 1, 1]) * sc)
                       for i in range(Q.shape[0] - 1) if sel[i] and sel[i + 1]]
                if pts:
                    p.setPen(QPen(_a(AMBER, a), 1.1))
                    p.drawLines(pts)

        # orbit rings
        for k, ring in enumerate(self._orbits):
            Q = ring @ R
            path = QPainterPath()
            for i in range(Q.shape[0]):
                pt = QPointF(cx + float(Q[i, 0]) * sc * 1.02, cy - float(Q[i, 1]) * sc * 1.02)
                (path.moveTo if i == 0 else path.lineTo)(pt)
            p.setPen(QPen(_a(AMBER, 0.12 + 0.10 * e), 1.2 if k % 2 else 0.8))
            p.drawPath(path)

        # spokes from the core
        S = self._spokes @ R
        p.setPen(QPen(_a(GOLD_HI, 0.08 + 0.16 * e), 1.0))
        p.drawLines([QLineF(cx + float(v[0]) * sc * 0.22, cy - float(v[1]) * sc * 0.22,
                            cx + float(v[0]) * sc * 0.98, cy - float(v[1]) * sc * 0.98) for v in S])

        # the eye at the centre: rings and a burning core
        core_r = r * (0.14 + 0.04 * e + 0.07 * amp)
        for k, (rr, a) in enumerate(((1.0, 0.65), (1.45, 0.38), (2.0, 0.22))):
            p.setPen(QPen(_a(GOLD_HI if k == 0 else AMBER, a), 2.2 if k == 0 else 1.2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            rect = QRectF(cx - core_r * rr, cy - core_r * rr * 0.62, core_r * rr * 2, core_r * rr * 1.24)
            p.drawEllipse(rect)
        ang = self.t * 60
        p.setPen(QPen(_a(GOLD_HI, 0.7), 2.4))
        rr = core_r * 2.35
        for st in (ang, ang + 120, ang + 240):
            p.drawArc(QRectF(cx - rr, cy - rr * 0.62, rr * 2, rr * 1.24), int(st * 16), 34 * 16)
        cg = QRadialGradient(cx, cy, core_r * 1.3)
        cg.setColorAt(0.0, _a(QColor("#fffbe8"), 0.85))
        cg.setColorAt(0.35, _a(GOLD_HI, 0.45))
        cg.setColorAt(1.0, _a(ORANGE, 0.0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(cg))
        p.drawEllipse(QPointF(cx, cy), core_r * 1.3, core_r * 1.3)

        # nodes: bright twinkling points, the front ones biggest
        tw = 0.5 + 0.5 * np.sin(self._twinkle + self.t * (2.0 + 3.0 * e))
        front = Z > 0
        for sel, w, a in ((~front, 1.4, 0.25), (front & (tw < 0.7), 2.0, 0.55), (front & (tw >= 0.7), 3.2, 0.95)):
            idx = np.where(sel)[0]
            if not len(idx):
                continue
            pen = QPen(_a(GOLD_HI, a * (0.6 + 0.4 * e)), w)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.drawPoints(QPolygonF([QPointF(float(X[i]), float(Y[i])) for i in idx]))
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
        p.restore()

    # ══ the armoured Ultron ══════════════════════════════════════════════════
    def _metal(self, x0, y0, x1, y1, dark=0.0):
        g = QLinearGradient(x0, y0, x1, y1)
        k = 1.0 - dark
        g.setColorAt(0.0, QColor(int(150 * k), int(158 * k), int(170 * k)))
        g.setColorAt(0.18, QColor(int(88 * k), int(94 * k), int(104 * k)))
        g.setColorAt(0.55, QColor(int(38 * k), int(41 * k), int(47 * k)))
        g.setColorAt(1.0, QColor(12, 13, 16))
        return QBrush(g)

    def _tube(self, p: QPainter, path: QPainterPath, w: float, glow: QColor | None = None):
        """A metal band: dark body, a bright edge on top, a red rim beneath."""
        p.setBrush(Qt.BrushStyle.NoBrush)
        if glow is not None:
            pen = QPen(_a(glow, 0.35), w * 1.6)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.drawPath(path)
        for col, ww in ((QColor(10, 11, 14), w), (QColor(58, 63, 72), w * 0.72), (QColor(120, 128, 140), w * 0.30),
                        (QColor(205, 212, 222), w * 0.10)):
            pen = QPen(col, max(0.8, ww))
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            p.setPen(pen)
            p.drawPath(path)

    def _paint_armor(self, p: QPainter, W: int, H: int, cx: float, cy: float, r: float) -> None:
        e, amp, t = self.energy, self.amp, self.t
        yaw = self.yaw * 0.6
        sq = 0.92 + 0.08 * math.cos(yaw)
        fx = math.sin(yaw) * r * 0.16           # how far the face turns
        breathe = 1.0 + 0.012 * math.sin(t * 1.3)

        def P(x, y, turn=1.0):                  # head-space → screen
            return QPointF(cx + x * r * sq + fx * turn * (1 - abs(x) * 0.6), cy + y * r)

        def T(x, y):                            # torso-space → screen (turns less)
            return QPointF(cx + x * r * breathe + fx * 0.15, cy + y * r)

        # ── torso, shoulders and neck: drawn once into a cached layer ──────
        key = (W, H, round(cx), round(cy), round(r, 1))
        if getattr(self, "_armor_key", None) != key:
            dpr = 1.0
            try:
                dpr = float(p.device().devicePixelRatioF())
            except Exception:
                pass
            pm = QPixmap(int(W * dpr), int(H * dpr))
            pm.setDevicePixelRatio(dpr)
            pm.fill(QColor(0, 0, 0, 0))
            q = QPainter(pm)
            q.setRenderHint(QPainter.RenderHint.Antialiasing)
            self._armor_body(q, W, H, cx, cy, r)
            q.end()
            self._armor_pm, self._armor_key = pm, key
        p.drawPixmap(0, 0, self._armor_pm)
        # the red seam on the chest pulses with him (live)
        seam = QPainterPath()
        seam.moveTo(QPointF(cx, cy + r * 1.55))
        seam.lineTo(QPointF(cx, cy + r * 2.75))
        self._glow_path(p, seam, RED, 0.35 + 0.5 * e)
        self._armor_head(p, W, H, cx, cy, r)

    def _armor_body(self, p: QPainter, W: int, H: int, cx: float, cy: float, r: float) -> None:
        e = 0.0
        fx = 0.0
        breathe = 1.0

        def P(x, y, turn=1.0):
            return QPointF(cx + x * r, cy + y * r)

        def T(x, y):
            return QPointF(cx + x * r, cy + y * r)

        bot = (H - cy) / r + 0.2
        torso = QPainterPath()
        torso.moveTo(T(-0.30, 0.95))
        torso.cubicTo(T(-0.6, 1.25), T(-1.3, 1.32), T(-2.1, 1.62))
        torso.cubicTo(T(-2.7, 1.85), T(-3.0, 2.5), T(-3.1, bot))
        torso.lineTo(T(3.1, bot))
        torso.cubicTo(T(3.0, 2.5), T(2.7, 1.85), T(2.1, 1.62))
        torso.cubicTo(T(1.3, 1.32), T(0.6, 1.25), T(0.30, 0.95))
        torso.closeSubpath()
        p.setPen(QPen(_a(HOT, 0.55), 3.0))      # red rim light from behind
        p.setBrush(self._metal(cx - 2 * r, cy + r, cx + 1.5 * r, cy + 3.5 * r, dark=0.15))
        p.drawPath(torso)

        # pauldrons: heavy curved shells over each shoulder, layered like the film's armour
        for sgn in (-1, 1):
            for k, (sh, dy) in enumerate(((1.0, 0.0), (0.82, 0.42))):
                shell = QPainterPath()
                shell.moveTo(T(sgn * 0.62 * sh, 1.30 + dy))
                shell.cubicTo(T(sgn * 1.25, 1.18 + dy), T(sgn * 2.05, 1.30 + dy), T(sgn * 2.55, 1.85 + dy))
                shell.cubicTo(T(sgn * 2.95, 2.30 + dy), T(sgn * 2.95, 2.95 + dy), T(sgn * 2.70, 3.30 + dy))
                shell.cubicTo(T(sgn * 2.25, 2.80 + dy), T(sgn * 1.55, 2.25 + dy), T(sgn * 0.85, 1.95 + dy))
                shell.closeSubpath()
                p.setPen(QPen(QColor(6, 7, 9), max(1.0, r * 0.03)))
                lx = cx + sgn * r * 0.8
                p.setBrush(self._metal(lx - sgn * r * 0.2, cy + r * (1.2 + dy), cx + sgn * r * 2.9, cy + r * (3.2 + dy),
                                       dark=0.10 + 0.15 * k))
                p.drawPath(shell)
                # the bright rolled edge along the top of the shell
                edge = QPainterPath()
                edge.moveTo(T(sgn * 0.62 * sh, 1.30 + dy))
                edge.cubicTo(T(sgn * 1.25, 1.18 + dy), T(sgn * 2.05, 1.30 + dy), T(sgn * 2.55, 1.85 + dy))
                edge.cubicTo(T(sgn * 2.95, 2.30 + dy), T(sgn * 2.95, 2.95 + dy), T(sgn * 2.70, 3.30 + dy))
                self._tube(p, edge, r * (0.075 if k == 0 else 0.06))
                # grooves following the curve
                for gk in range(2):
                    g = QPainterPath()
                    o = 0.22 + gk * 0.22
                    g.moveTo(T(sgn * (0.9 + o * 0.5), 1.55 + dy + o * 0.4))
                    g.cubicTo(T(sgn * (1.6 + o * 0.2), 1.50 + dy + o * 0.6), T(sgn * (2.3 - o * 0.2), 1.95 + dy + o * 0.6),
                              T(sgn * (2.55 - o * 0.35), 2.75 + dy + o * 0.3))
                    p.setPen(QPen(QColor(8, 9, 11), max(1.0, r * 0.03)))
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    p.drawPath(g)
                    p.setPen(QPen(_a(QColor(170, 178, 190), 0.45), max(0.8, r * 0.012)))
                    p.drawPath(g.translated(0, -max(1.0, r * 0.022)))

        # chest: a central keel plate with a red seam
        keel = QPainterPath()
        keel.moveTo(T(-0.42, 1.45))
        keel.lineTo(T(0.42, 1.45))
        keel.lineTo(T(0.62, 2.45))
        keel.lineTo(T(0.0, 3.0))
        keel.lineTo(T(-0.62, 2.45))
        keel.closeSubpath()
        p.setPen(QPen(QColor(8, 9, 11), max(1.0, r * 0.03)))
        p.setBrush(self._metal(cx - r * 0.6, cy + r * 1.4, cx + r * 0.6, cy + r * 3.0, dark=0.05))
        p.drawPath(keel)

        # ── neck: a core and cables ────────────────────────────────────────
        for sgn, w, x in ((0, 0.30, 0.0), (-1, 0.11, -0.26), (1, 0.11, 0.26)):
            neck = QPainterPath()
            a, b = P(x - w / 2, 0.78, 0.5), P(x + w / 2, 0.78, 0.5)
            c, d = T(x * 1.25 + w / 2, 1.42), T(x * 1.25 - w / 2, 1.42)
            neck.moveTo(a)
            neck.lineTo(b)
            neck.lineTo(c)
            neck.lineTo(d)
            neck.closeSubpath()
            p.setPen(QPen(QColor(6, 7, 9), 1.2))
            p.setBrush(self._metal(a.x(), a.y(), b.x() + r * 0.3, c.y(), dark=0.25))
            p.drawPath(neck)
        for k in range(4):
            y = 0.95 + k * 0.12
            p.setPen(QPen(QColor(10, 11, 14), max(1.0, r * 0.02)))
            p.drawLine(T(-0.14, y), T(0.14, y))

    def _armor_head(self, p: QPainter, W: int, H: int, cx: float, cy: float, r: float) -> None:
        e, amp, t = self.energy, self.amp, self.t
        yaw = self.yaw * 0.6
        sq = 0.92 + 0.08 * math.cos(yaw)
        fx = math.sin(yaw) * r * 0.16

        def P(x, y, turn=1.0):                  # head-space → screen
            return QPointF(cx + x * r * sq + fx * turn * (1 - abs(x) * 0.6), cy + y * r)

        # ── head ───────────────────────────────────────────────────────────
        head = QPainterPath()
        head.moveTo(P(0, -1.24))
        head.cubicTo(P(0.40, -1.24), P(0.60, -0.98), P(0.60, -0.56))
        head.cubicTo(P(0.62, -0.18), P(0.62, 0.14), P(0.50, 0.40))
        head.cubicTo(P(0.42, 0.64), P(0.26, 0.90), P(0.13, 0.97))
        head.lineTo(P(-0.13, 0.97))
        head.cubicTo(P(-0.26, 0.90), P(-0.42, 0.64), P(-0.50, 0.40))
        head.cubicTo(P(-0.62, 0.14), P(-0.62, -0.18), P(-0.60, -0.56))
        head.cubicTo(P(-0.60, -0.98), P(-0.40, -1.24), P(0, -1.24))
        p.setPen(QPen(_a(HOT, 0.6), 3.2))
        p.setBrush(self._metal(cx - r * 0.7, cy - r * 1.2, cx + r * 0.5, cy + r, dark=0.0))
        p.drawPath(head)
        # specular sheen on the dome
        sh = QRadialGradient(cx - r * 0.18 + fx * 0.6, cy - r * 0.85, r * 0.55)
        sh.setColorAt(0.0, QColor(235, 240, 248, 120))
        sh.setColorAt(1.0, QColor(235, 240, 248, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(sh))
        p.drawPath(head)

        # crest and dome grooves
        crest = QPainterPath()
        crest.moveTo(P(0, -1.22))
        crest.cubicTo(P(0.02, -0.9), P(0.0, -0.6), P(0, -0.34))
        self._tube(p, crest, r * 0.06)
        for sgn in (-1, 1):
            g = QPainterPath()
            g.moveTo(P(sgn * 0.16, -1.17))
            g.cubicTo(P(sgn * 0.36, -1.0), P(sgn * 0.46, -0.75), P(sgn * 0.44, -0.44))
            p.setPen(QPen(QColor(10, 11, 13), max(1.0, r * 0.025)))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(g)

        # cheek loops: the bands that circle the eyes and run down the face
        for sgn in (-1, 1):
            loop = QPainterPath()
            c = P(sgn * 0.31, 0.10)
            rx, ry = r * 0.17 * sq, r * 0.47
            tilt = math.radians(12 * sgn)
            for i in range(73):
                a = i / 72 * math.tau
                x0, y0 = math.cos(a) * rx, math.sin(a) * ry
                pt = QPointF(c.x() + x0 * math.cos(tilt) - y0 * math.sin(tilt),
                             c.y() + x0 * math.sin(tilt) + y0 * math.cos(tilt))
                (loop.moveTo if i == 0 else loop.lineTo)(pt)
            # the dark socket inside the loop
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(QColor(8, 8, 10, 235)))
            p.drawPath(loop)
            self._tube(p, loop, r * 0.085)

        # muzzle plate
        muz = QPainterPath()
        muz.moveTo(P(-0.17, 0.10))
        muz.lineTo(P(0.17, 0.10))
        muz.cubicTo(P(0.25, 0.30), P(0.24, 0.55), P(0.12, 0.80))
        muz.lineTo(P(-0.12, 0.80))
        muz.cubicTo(P(-0.24, 0.55), P(-0.25, 0.30), P(-0.17, 0.10))
        p.setPen(QPen(QColor(6, 7, 9), max(1.0, r * 0.02)))
        p.setBrush(self._metal(cx - r * 0.25, cy, cx + r * 0.25, cy + r * 0.8, dark=0.1))
        p.drawPath(muz)
        # the mouth: a slit that opens a little with the voice, lit from inside
        open_ = r * (0.012 + 0.05 * min(1.0, amp * 2.2 if self.speaking else 0.0))
        my = cy + r * 0.40
        mouth = QRectF(P(-0.16, 0.40).x(), my - open_, (P(0.16, 0.40).x() - P(-0.16, 0.40).x()), open_ * 2)
        mg = QRadialGradient(mouth.center(), mouth.width() * 0.6)
        mg.setColorAt(0.0, _a(HOT, 0.4 + 0.6 * min(1.0, amp * 2) if self.speaking else 0.25))
        mg.setColorAt(1.0, _a(QColor("#200005"), 1.0))
        p.setBrush(QBrush(mg))
        p.setPen(QPen(QColor(4, 4, 6), 1.0))
        p.drawRoundedRect(mouth, open_, open_)
        p.setPen(QPen(QColor(30, 32, 36), max(1.0, r * 0.012)))
        for k in range(-3, 4):
            x = P(k * 0.04, 0.4).x()
            p.drawLine(QPointF(x, my - open_ - r * 0.05), QPointF(x, my + open_ + r * 0.05))

        # brow: a hard V over the eyes
        brow = QPainterPath()
        brow.moveTo(P(-0.52, -0.40))
        brow.lineTo(P(0, -0.16))
        brow.lineTo(P(0.52, -0.40))
        self._tube(p, brow, r * 0.07)

        # eyes: red, burning brighter as he speaks or thinks
        heat = 0.55 + 0.45 * min(1.0, e + amp * 1.5)
        flick = 0.9 + 0.1 * math.sin(t * 23)
        for sgn in (-1, 1):
            ec = P(sgn * 0.26, -0.15)
            glow = QRadialGradient(ec, r * 0.30)
            glow.setColorAt(0.0, _a(QColor("#ff3040"), 0.55 * heat))
            glow.setColorAt(1.0, _a(QColor("#ff0020"), 0.0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(glow))
            p.drawEllipse(ec, r * 0.30, r * 0.30)
            eye = QPainterPath()
            w, h = r * 0.095 * sq, r * 0.040
            eye.moveTo(QPointF(ec.x() - w, ec.y() + h * 0.3 * sgn * 0))
            eye.quadTo(QPointF(ec.x(), ec.y() - h * 1.4), QPointF(ec.x() + w, ec.y()))
            eye.quadTo(QPointF(ec.x(), ec.y() + h * 1.4), QPointF(ec.x() - w, ec.y()))
            ig = QRadialGradient(ec, w)
            ig.setColorAt(0.0, QColor(255, 235, 235))
            ig.setColorAt(0.35, _a(QColor("#ff2a3a"), 1.0))
            ig.setColorAt(1.0, _a(QColor("#a0000f"), 1.0))
            p.setBrush(QBrush(ig))
            p.drawPath(eye)
            p.setBrush(QBrush(_a(QColor(255, 255, 255), 0.9 * flick * heat)))
            p.drawEllipse(ec, r * 0.018, r * 0.018)

    def paint_face_scene(self, p: QPainter, W: int, H: int, cx: float, cy: float, r: float) -> None:
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        e = self.energy
        self._background(p, W, H)

        # mountains: they drift slowly, so they are redrawn into a layer ~4 times a second
        tkey = (W, H, int(self.t * 4))
        if getattr(self, "_terrain_key", None) != tkey:
            dpr = 1.0
            try:
                dpr = float(p.device().devicePixelRatioF())
            except Exception:
                pass
            pm = QPixmap(int(W * dpr), int(H * dpr))
            pm.setDevicePixelRatio(dpr)
            pm.fill(QColor(0, 0, 0, 0))
            q = QPainter(pm)
            q.setRenderHint(QPainter.RenderHint.Antialiasing)
            self._paint_terrain(q, W, H)
            q.end()
            self._terrain_pm, self._terrain_key = pm, tkey
        p.drawPixmap(0, 0, self._terrain_pm)
        self._paint_bolts(p, W, H, e)
        if self.form == "armor":
            self._paint_armor(p, W, H, cx, cy, r)
            p.restore()
            return
        self._paint_hologram(p, W, H, cx, cy, r)
        p.restore()

    def _paint_terrain(self, p: QPainter, W: int, H: int) -> None:
        base_y = H * 0.94
        rows = self._terrain_rows(W, H, base_y)
        for xs, ys, depth in rows:          # far rows first
            pts = [QPointF(float(x), float(y)) for x, y in zip(xs, ys)]
            solid = QPolygonF(pts + [QPointF(W, H), QPointF(0, H)])
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(_a(QColor("#1a0006"), 0.55)))
            p.drawPolygon(solid)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(_a(HOT if depth < 0.15 else RED, 0.22 + 0.55 * (1 - depth)), 1.0 + 0.6 * (1 - depth)))
            p.drawPolyline(QPolygonF(pts))
        # vertical struts on the nearest range make it read as a wireframe
        xs, ys, _ = rows[0]
        p.setPen(QPen(_a(RED, 0.25), 0.8))
        for i in range(0, len(xs), 3):
            p.drawLine(QLineF(float(xs[i]), float(ys[i]), float(xs[i]), H))

    def _paint_bolts(self, p: QPainter, W: int, H: int, e: float) -> None:
        # lightning
        for pts, s in self._bolts:
            path = QPainterPath()
            path.moveTo(QPointF(pts[0][0] * W, pts[0][1] * H))
            for x, y in pts[1:]:
                path.lineTo(QPointF(x * W, y * H))
            k = s * (0.5 + 0.8 * e)
            self._glow_path(p, path, GOLD if s > 0.75 else EMBER, k)

    def _paint_hologram(self, p: QPainter, W: int, H: int, cx: float, cy: float, r: float) -> None:
        e = self.energy
        # the figure: a dark fill so the mountains do not show through the head
        bottom = -(H - cy) / max(1.0, r) - 0.05
        sil = self._silhouette(cx, cy, r, self.yaw, bottom)
        fill = QPainterPath()
        ys = np.linspace(1.2292, bottom, 100)
        sq = math.cos(self.yaw) * 0.12 + 0.88
        poly = []
        for y in ys:
            w = self._half_width(float(y)) * sq * r
            shift = math.sin(self.yaw) * r * 0.10 * max(0.0, (y + 0.6))
            poly.append(QPointF(cx - w + shift, cy - y * r))
        for y in ys[::-1]:
            w = self._half_width(float(y)) * sq * r
            shift = math.sin(self.yaw) * r * 0.10 * max(0.0, (y + 0.6))
            poly.append(QPointF(cx + w + shift, cy - y * r))
        fill.addPolygon(QPolygonF(poly))
        g = QRadialGradient(cx, cy, r * 1.6)
        g.setColorAt(0.0, _a(QColor("#5a0618"), 0.95))
        g.setColorAt(1.0, _a(QColor("#16010a"), 0.96))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(g))
        p.drawPath(fill)

        # contour rings across the head (front halves only)
        p.setBrush(Qt.BrushStyle.NoBrush)
        for y in np.linspace(1.05, -1.1, 16):
            w = self._half_width(float(y)) * r
            if w <= 1:
                continue
            shift = math.sin(self.yaw) * r * 0.10 * max(0.0, (y + 0.6))
            rect = QRectF(cx - w * sq + shift, cy - y * r - w * 0.10, 2 * w * sq, w * 0.20)
            p.setPen(QPen(_a(RED, 0.14 + 0.10 * e), 1.0))
            p.drawArc(rect, 180 * 16, 180 * 16)

        # sparks burning in the face
        sp = self._sparks
        t = self.t
        jitter = 0.04 + 0.10 * e
        sx = cx + (sp[:, 0] + np.sin(t * 3 * sp[:, 3] + sp[:, 2]) * jitter) * r * (0.8 + 0.6 * e)
        sy = cy - (sp[:, 1] + np.cos(t * 2.3 * sp[:, 3] + sp[:, 2]) * jitter) * r * (0.8 + 0.6 * e)
        tw = 0.5 + 0.5 * np.sin(t * 6 * sp[:, 3] + sp[:, 2])
        core = QRadialGradient(cx, cy + r * 0.0, r * (0.45 + 0.45 * e))
        core.setColorAt(0.0, _a(GOLD, 0.55 + 0.4 * e))
        core.setColorAt(0.35, _a(EMBER, 0.30 + 0.3 * e))
        core.setColorAt(1.0, _a(EMBER, 0.0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(core))
        p.drawEllipse(QPointF(cx, cy), r * (0.45 + 0.45 * e), r * (0.45 + 0.45 * e))
        for lo, hi, col, wdt in ((0.0, 0.5, EMBER, 1.6), (0.5, 0.85, GOLD, 2.0), (0.85, 1.01, QColor("#fff3d0"), 2.4)):
            idx = np.where((tw >= lo) & (tw < hi))[0]
            if not len(idx):
                continue
            pen = QPen(_a(col, 0.6 + 0.4 * e), wdt)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.drawPoints(QPolygonF([QPointF(float(sx[i]), float(sy[i])) for i in idx]))

        # eyes: two slits that burn while speaking
        ey = cy - 0.20 * r
        eo = 0.24 * r
        ew = 0.15 * r
        shift = math.sin(self.yaw) * r * 0.08
        eye_a = 0.25 + 0.75 * min(1.0, e)
        for sgn in (-1, 1):
            path = QPainterPath()
            x0 = cx + sgn * eo + shift
            path.moveTo(QPointF(x0 - sgn * ew * 0.9, ey - r * 0.02))
            path.lineTo(QPointF(x0 + sgn * ew * 0.6, ey + r * 0.03))
            self._glow_path(p, path, HOT, eye_a)

        # the silhouette glow, last, on top of everything
        self._glow_path(p, sil, HOT, 0.85 + 0.3 * e)
