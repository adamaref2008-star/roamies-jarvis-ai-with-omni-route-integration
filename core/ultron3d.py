"""
core/ultron3d.py — Ultron's face as a real 3-D model.

Two sources for the mesh, one renderer:

* `build_head()` — an original chrome robot head modelled in code: a lofted
  skull with a V brow ridge, sunken eye sockets, cheek ridges, a nose bridge
  and a hinged jaw. Original artwork in the spirit of the film; not a copy of
  any studio's model.
* `load_model(path)` — a .obj or .glb file the user supplies. It is centred,
  scaled to head size, thinned to a triangle budget the software renderer can
  hold at 30 fps, and lit exactly like the built-in head.

`Head3D` renders either with QPainter only (no OpenGL, same as the JARVIS
head): perspective projection, back-face culling, a painter's sort and a
chrome shader — an environment reflection (bright sky, white horizon band,
red floor bounce), a key-light highlight and a red rim. The jaw opens with the
voice, the eyes burn brighter with energy, and the head sways and turns.

Any failure to load a user model falls back to the built-in head: a bad file
must never cost the user their interface.
"""
from __future__ import annotations

import json
import math
import os
import struct

import numpy as np
from PyQt6.QtCore import QPointF, Qt
from PyQt6.QtGui import QBrush, QColor, QImage, QPainter, QPen, QPolygonF, QRadialGradient

_CAM_D = 5.0          # camera distance, in head half-heights
_MAX_TRIS = 3600      # what the software renderer holds at ~30 fps


# ── the built-in head ───────────────────────────────────────────────────────

def _seg_dist(px, py, ax, ay, bx, by):
    """Distance from points (px, py) to the segment a-b (vectorised)."""
    dx, dy = bx - ax, by - ay
    t = np.clip(((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy), 0.0, 1.0)
    return np.hypot(px - (ax + t * dx), py - (ay + t * dy))


def _profile(y):
    """Half-width, half-depth and squareness of the skull at height y (y up,
    crown at 1.22, chin at -0.98)."""
    y = np.asarray(y, dtype=np.float64)
    a = np.empty_like(y)
    b = np.empty_like(y)
    top = y > 0.2
    k = np.clip((y[top] - 0.2) / 1.02, 0.0, 1.0)
    a[top] = 0.62 * np.sqrt(np.clip(1 - k ** 2.8, 0, 1))
    b[top] = 0.80 * np.sqrt(np.clip(1 - k ** 2.0, 0, 1))
    mid = (y <= 0.2) & (y > -0.30)
    k = (0.2 - y[mid]) / 0.5
    a[mid] = 0.62 - 0.10 * k
    b[mid] = 0.80 - 0.06 * k
    low = y <= -0.30
    yl = y[low]
    k = np.clip((yl + 0.98) / 0.68, 0.0, 1.0)
    # an angular jaw: straight down to the jaw corner, then in to a square chin
    a[low] = np.where(yl > -0.72, 0.52 - (-0.30 - yl) / 0.42 * 0.12,
                      0.22 + (yl + 0.98) / 0.26 * 0.18)
    b[low] = 0.40 + 0.34 * k ** 0.8
    k = np.clip((0.55 - y) / 0.45, 0, 1)
    n = 2.2 + 0.8 * k * k * (3 - 2 * k)          # boxier through the face, smoothly
    return a, b, n


def build_head(rows: int = 50, cols: int = 50) -> dict:
    """The original chrome head, as vertices (y up, z toward the viewer),
    triangle faces and the anchors the renderer needs."""
    u = np.arange(rows + 1) / rows
    # denser rows through the face (y ≈ 0.45 … -0.6), where the detail is
    ys = 1.22 - (u + 0.10 * np.sin(2 * math.pi * u) / (2 * math.pi) * 2.0) * 2.20
    phis = np.linspace(-math.pi, math.pi, cols, endpoint=False)
    Y, PHI = np.meshgrid(ys, phis, indexing="ij")
    a, b, n = _profile(Y.ravel())
    a, b, n = a.reshape(Y.shape), b.reshape(Y.shape), n.reshape(Y.shape)
    s, c = np.sin(PHI), np.cos(PHI)
    X = a * np.sign(s) * np.abs(s) ** (2.0 / n)
    Z = b * np.sign(c) * np.abs(c) ** (2.0 / n)

    # sculpt the face: only the front half moves
    front = np.clip(Z / np.maximum(b, 1e-6), 0, 1) ** 1.5
    ax_ = np.abs(X)
    d = np.zeros_like(X)
    # the V brow ridge, standing proud
    d += 0.09 * np.exp(-(_seg_dist(ax_, Y, 0.58, 0.40, 0.05, 0.19) / 0.08) ** 2)
    # sunken eye sockets under it
    d -= 0.10 * np.exp(-(((ax_ - 0.27) / 0.18) ** 2 + ((Y - 0.19) / 0.10) ** 2))
    # cheekbone ridges
    d += 0.05 * np.exp(-(_seg_dist(ax_, Y, 0.52, 0.02, 0.24, -0.10) / 0.08) ** 2)
    # nose bridge
    d += 0.07 * np.exp(-((X / 0.08) ** 2)) * np.exp(-(((Y - 0.02) / 0.20) ** 2))
    # forehead keel
    d += 0.03 * np.exp(-((X / 0.06) ** 2)) * np.clip((Y - 0.2) / 0.15, 0, 1)
    # the mouth groove and lip plates
    lipw = np.exp(-(ax_ / 0.20) ** 4)
    d -= 0.05 * np.exp(-((Y + 0.47) / 0.05) ** 2) * lipw
    d += 0.035 * np.exp(-((Y + 0.38) / 0.06) ** 2) * lipw
    d += 0.03 * np.exp(-((Y + 0.58) / 0.06) ** 2) * lipw
    # jaw-line plates
    d += 0.03 * np.exp(-(_seg_dist(ax_, Y, 0.50, -0.30, 0.30, -0.78) / 0.07) ** 2)
    Z = Z + d * front
    # ambient occlusion: hollows (sockets, the mouth groove) sit in shadow
    ao = np.clip(1.0 + 4.5 * np.minimum(d * front, 0.0), 0.30, 1.0)

    verts = np.stack([X.ravel(), Y.ravel(), Z.ravel()], 1)
    R, C = rows + 1, cols
    faces = []
    for i in range(R - 1):
        for j in range(C):
            v00 = i * C + j
            v01 = i * C + (j + 1) % C
            v10 = (i + 1) * C + j
            v11 = (i + 1) * C + (j + 1) % C
            faces.append((v00, v10, v11))
            faces.append((v00, v11, v01))
    # cap the chin
    centre = len(verts)
    verts = np.vstack([verts, [[0.0, ys[-1] - 0.01, 0.0]]])
    for j in range(C):
        faces.append(((R - 1) * C + j, centre, (R - 1) * C + (j + 1) % C))
    faces = np.array(faces, dtype=np.int32)
    # how much each vertex follows the jaw: 0 above the mouth, 1 at the chin
    jaw = np.clip((-0.45 - verts[:, 1]) / 0.12, 0, 1) * (verts[:, 2] > -0.15)
    return {"verts": verts.astype(np.float32), "faces": faces, "jaw": jaw.astype(np.float32),
            "grid": (X, Y, Z), "ao": np.r_[ao.ravel(), 1.0].astype(np.float32),
            "mouth_y": -0.47, "builtin": True,
            "eyes": [(-1, 0.20), (1, 0.20)]}


def _front_z(x: float, y: float, mesh: dict) -> float:
    """Height of the face surface at (x, y): interpolated along the two
    nearest rows of the built-in grid."""
    grid = mesh.get("grid")
    if grid is None:
        return 0.5
    X, Y, Z = grid
    ys = Y[:, 0]
    i = int(np.clip(np.searchsorted(-ys, -y), 1, len(ys) - 1))
    zs = []
    for r in (i - 1, i):
        fr = Z[r] >= 0
        if fr.sum() < 2:
            zs.append(float(Z[r].max()))
            continue
        xr, zr = X[r][fr], Z[r][fr]
        o = np.argsort(xr)
        zs.append(float(np.interp(x, xr[o], zr[o])))
    t = (ys[i - 1] - y) / max(1e-6, ys[i - 1] - ys[i])
    return zs[0] * (1 - t) + zs[1] * t


# the plate seams that give him his look: (x, y) polylines on the face
_SEAMS = [
    [(0.0, 1.18), (0.0, 0.30)],                                       # crest
    [(-0.56, 0.62), (-0.20, 0.32), (-0.06, 0.21)],                    # forehead plates
    [(0.56, 0.62), (0.20, 0.32), (0.06, 0.21)],
    [(-0.55, 0.05), (-0.30, -0.06), (-0.12, -0.12)],                  # cheek plates
    [(0.55, 0.05), (0.30, -0.06), (0.12, -0.12)],
    [(-0.12, -0.12), (-0.22, -0.40), (-0.33, -0.70)],                 # muzzle
    [(0.12, -0.12), (0.22, -0.40), (0.33, -0.70)],
    [(-0.50, -0.30), (-0.38, -0.62), (-0.25, -0.86)],                 # jaw plates
    [(0.50, -0.30), (0.38, -0.62), (0.25, -0.86)],
]


# ── user models ─────────────────────────────────────────────────────────────

def _load_obj(path: str):
    vs, fs = [], []
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            if line.startswith("v "):
                p = line.split()
                vs.append((float(p[1]), float(p[2]), float(p[3])))
            elif line.startswith("f "):
                idx = []
                for tok in line.split()[1:]:
                    k = int(tok.split("/")[0])
                    idx.append(k - 1 if k > 0 else len(vs) + k)
                for t in range(1, len(idx) - 1):            # fan-triangulate
                    fs.append((idx[0], idx[t], idx[t + 1]))
    return np.array(vs, dtype=np.float64), np.array(fs, dtype=np.int64)


_GL_TYPES = {5120: "b", 5121: "B", 5122: "h", 5123: "H", 5125: "I", 5126: "f"}
_GL_SIZE = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def _quat_mat(q):
    x, y, z, w = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def _node_matrix(node) -> np.ndarray:
    m = np.eye(4)
    if "matrix" in node:
        return np.array(node["matrix"], dtype=np.float64).reshape(4, 4).T
    if "scale" in node:
        m = np.diag(list(node["scale"]) + [1.0]) @ m
    if "rotation" in node:
        r = np.eye(4)
        r[:3, :3] = _quat_mat(node["rotation"])
        m = r @ m
    if "translation" in node:
        t = np.eye(4)
        t[:3, 3] = node["translation"]
        m = t @ m
    return m


def _load_glb(path: str):
    data = open(path, "rb").read()
    if len(data) < 20:
        raise ValueError("not a valid .glb file")
    magic, _ver, _len = struct.unpack_from("<4sII", data, 0)
    if magic != b"glTF":
        raise ValueError("not a .glb file")
    off, js, binary = 12, None, b""
    while off < len(data):
        clen, ctype = struct.unpack_from("<II", data, off)
        chunk = data[off + 8: off + 8 + clen]
        if ctype == 0x4E4F534A:
            js = json.loads(chunk.decode("utf-8"))
        elif ctype == 0x004E4942:
            binary = chunk
        off += 8 + clen
    if js is None:
        raise ValueError("no glTF JSON in the file")

    def read(acc_i):
        acc = js["accessors"][acc_i]
        bv = js["bufferViews"][acc["bufferView"]]
        fmt = _GL_TYPES[acc["componentType"]]
        n = _GL_SIZE[acc["type"]]
        csize = struct.calcsize(fmt)
        start = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
        stride = bv.get("byteStride") or csize * n
        cnt = acc["count"]
        dt = np.dtype("<" + fmt)
        if stride == csize * n:
            arr = np.frombuffer(binary, dtype=dt, count=cnt * n, offset=start)
            return arr.reshape(cnt, n) if n > 1 else arr
        rows = [np.frombuffer(binary, dtype=dt, count=n, offset=start + i * stride) for i in range(cnt)]
        return np.array(rows)

    vs, fs = [], []
    base = 0

    def walk(ni, parent):
        nonlocal base
        node = js["nodes"][ni]
        m = parent @ _node_matrix(node)
        if "mesh" in node:
            for prim in js["meshes"][node["mesh"]].get("primitives", []):
                if prim.get("mode", 4) != 4 or "POSITION" not in prim.get("attributes", {}):
                    continue
                pos = read(prim["attributes"]["POSITION"]).astype(np.float64)
                pos = (np.c_[pos, np.ones(len(pos))] @ m.T)[:, :3]
                if "indices" in prim:
                    idx = read(prim["indices"]).astype(np.int64).reshape(-1, 3)
                else:
                    idx = np.arange(len(pos)).reshape(-1, 3)
                vs.append(pos)
                fs.append(idx + base)
                base += len(pos)
        for ch in node.get("children", []):
            walk(ch, m)

    scenes = js.get("scenes") or [{"nodes": list(range(len(js.get("nodes", []))))}]
    roots = scenes[js.get("scene", 0)].get("nodes", [])
    for r in roots:
        walk(r, np.eye(4))
    if not vs:
        raise ValueError("the file has no triangle meshes")
    return np.vstack(vs), np.vstack(fs)


def _decimate(v: np.ndarray, f: np.ndarray, target: int):
    """Vertex clustering: snap to a grid, merge, drop collapsed triangles.
    The grid gets coarser until the model fits the budget."""
    if len(f) <= target:
        return v, f
    lo, hi = v.min(0), v.max(0)
    span = float((hi - lo).max()) or 1.0
    best = (v, f)
    for res in (160, 128, 100, 80, 64, 52, 42, 34, 28, 24, 20, 16):
        q = np.floor((v - lo) / span * res).astype(np.int64)
        key = (q[:, 0] * (res + 1) + q[:, 1]) * (res + 1) + q[:, 2]
        uniq, inv = np.unique(key, return_inverse=True)
        nv = np.zeros((len(uniq), 3))
        np.add.at(nv, inv, v)
        nv /= np.bincount(inv)[:, None]
        nf = inv[f]
        ok = (nf[:, 0] != nf[:, 1]) & (nf[:, 1] != nf[:, 2]) & (nf[:, 0] != nf[:, 2])
        nf = nf[ok]
        if len(nf):
            # drop duplicates, keeping each survivor's original winding
            nf = nf[np.unique(np.sort(nf, 1), axis=0, return_index=True)[1]]
        best = (nv, nf)
        if len(nf) <= target:
            break
    return best


def load_model(path: str, yaw_deg: float = 0.0, target: int = _MAX_TRIS) -> dict:
    """A user's .obj or .glb, as a mesh the renderer can draw as Ultron."""
    path = os.path.expanduser(str(path or "").strip().strip('"'))
    ext = os.path.splitext(path)[1].lower()
    if ext == ".obj":
        v, f = _load_obj(path)
    elif ext in (".glb",):
        v, f = _load_glb(path)
    else:
        raise ValueError("use a .obj or .glb file")
    if len(v) < 4 or len(f) < 4:
        raise ValueError("the model is empty")
    v, f = _decimate(v, f, target)
    if yaw_deg:
        a = math.radians(yaw_deg)
        rot = np.array([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]])
        v = v @ rot.T
    lo, hi = v.min(0), v.max(0)
    centre = (lo + hi) / 2
    v = v - centre
    h = float(hi[1] - lo[1]) or 1.0
    v = v * (2.2 / h)
    v[:, 1] += 0.12                 # same span as the built-in head: -0.98 … 1.22
    return {"verts": v.astype(np.float32), "faces": f.astype(np.int32),
            "jaw": None, "mouth_y": None, "builtin": False, "eyes": None}


# ── renderer ────────────────────────────────────────────────────────────────

def _env(ry: np.ndarray) -> np.ndarray:
    """Chrome reflection by the reflected ray's height: a soft studio sky
    above, a broad bright band, and the dark red room below."""
    t = np.clip(ry, -1, 1)
    up = np.clip((t + 0.55) / 1.1, 0, 1)
    up = up * up * (3 - 2 * up)                      # smoothstep
    low = np.array([96, 54, 62.0])
    high = np.array([176, 184, 198.0])
    out = low[None] * (1 - up[:, None]) + high[None] * up[:, None]
    band = np.exp(-((t - 0.28) / 0.22) ** 2)
    out += band[:, None] * np.array([52, 52, 54.0])
    return out


class Head3D:
    def __init__(self, mesh: dict | None = None):
        self.set_mesh(mesh or build_head())
        self.t = 0.0
        self.jaw = 0.0
        self.energy = 0.0
        self.speaking = False

    def set_mesh(self, mesh: dict) -> None:
        self.mesh = mesh
        self.v0 = mesh["verts"].astype(np.float64)
        self.f = mesh["faces"]
        ao = mesh.get("ao")
        self.ao = np.asarray(ao, dtype=np.float64) if ao is not None else None
        jm = mesh.get("jaw")
        self.jaw_mask = np.asarray(jm, dtype=np.float64) if jm is not None else None
        # smooth vertex normals, for blending into the flat ones
        fn = np.cross(self.v0[self.f[:, 1]] - self.v0[self.f[:, 0]],
                      self.v0[self.f[:, 2]] - self.v0[self.f[:, 0]])
        vn = np.zeros_like(self.v0)
        for k in range(3):
            np.add.at(vn, self.f[:, k], fn)
        self.vn0 = vn / np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-9)
        if not mesh.get("builtin"):
            # User models come with any winding. Point the normals away from
            # the model's middle, which is right for a head or a bust.
            out = self.v0 - self.v0.mean(0)
            self.vn0 *= np.where((self.vn0 * out).sum(1) < 0, -1.0, 1.0)[:, None]
        self._seams = []
        self._brows = []
        self._mouth = None
        if mesh.get("builtin"):
            for line in _SEAMS:
                pts = []
                for (x0, y0), (x1, y1) in zip(line[:-1], line[1:]):
                    for k in range(10):
                        t = k / 10
                        pts.append((x0 + (x1 - x0) * t, y0 + (y1 - y0) * t))
                pts.append(line[-1])
                self._seams.append(np.array([(x, y, _front_z(x, y, mesh) + 0.006) for x, y in pts]))
            self._brows = []
            for sgn in (-1, 1):
                bx = np.linspace(0.58, 0.06, 14)
                by = 0.40 + (0.19 - 0.40) * (0.58 - bx) / 0.52
                self._brows.append(np.array([(sgn * x, y, _front_z(sgn * x, y, mesh) + 0.03)
                                             for x, y in zip(bx, by)]))
            xs = np.linspace(-0.19, 0.19, 15)
            self._mouth = np.array([(x, -0.47, _front_z(x, -0.47, mesh) + 0.004) for x in xs])
        self._eye_pts = None
        if mesh.get("eyes"):
            pts = []
            for sgn, y in mesh["eyes"]:
                slit = [(sgn * 0.12, y + 0.005), (sgn * 0.42, y + 0.085),
                        (sgn * 0.40, y + 0.005), (sgn * 0.14, y - 0.045)]
                pts.append([(x, yy, _front_z(x, yy, mesh) + 0.012) for x, yy in slit])
            self._eye_pts = np.array(pts, dtype=np.float64)

    def step(self, dt: float, amp: float, speaking: bool, energy: float) -> None:
        self.t += dt
        self.speaking = speaking
        self.energy = energy
        target = min(1.0, amp * 2.4) if speaking else 0.0
        self.jaw += (target - self.jaw) * min(1.0, dt * 22.0)

    def _pose(self):
        t = self.t
        yaw = 0.30 * math.sin(t * 0.33) + 0.06 * math.sin(t * 1.1)
        pitch = 0.05 * math.sin(t * 0.47) - 0.03
        v = self.v0.copy()
        n = self.vn0.copy()
        if self.jaw_mask is not None and self.jaw > 0.002:
            v = self._jawed(v)
        cy, sy = math.cos(yaw), math.sin(yaw)
        cp, sp = math.cos(pitch), math.sin(pitch)
        ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
        rx = np.array([[1, 0, 0], [0, cp, -sp], [0, sp, cp]])
        m = rx @ ry
        return v @ m.T, n @ m.T, m

    def _jawed(self, v: np.ndarray) -> np.ndarray:
        """The jaw swings down about a hinge under the ears, each vertex as
        far as its weight says, so the face bends instead of tearing."""
        a = self.jaw * 0.16 * self.jaw_mask
        hy, hz = -0.30, -0.25
        y, z = v[:, 1] - hy, v[:, 2] - hz
        out = v.copy()
        out[:, 1] = hy + y * np.cos(a) - z * np.sin(a)
        out[:, 2] = hz + y * np.sin(a) + z * np.cos(a)
        return out

    def _project(self, pts, cx, cy, r, rot):
        q = pts @ rot.T
        k = (_CAM_D / np.maximum(_CAM_D - q[:, 2], 0.5)) * r
        return cx + q[:, 0] * k, cy - q[:, 1] * k

    def _paint_seams(self, p, cx, cy, r, rot) -> None:
        if not self._seams:
            return
        dark = QPen(QColor(10, 8, 12, 230), max(1.2, r * 0.014))
        dark.setCapStyle(Qt.PenCapStyle.RoundCap)
        lite = QPen(QColor(235, 238, 246, 130), max(0.8, r * 0.005))
        p.setBrush(Qt.BrushStyle.NoBrush)
        # the brow: a heavy polished bar on each side, the V of his scowl
        for bar in self._brows:
            sx, sy = self._project(bar, cx, cy, r, rot)
            poly = QPolygonF([QPointF(float(x), float(y)) for x, y in zip(sx, sy)])
            for colr, w in ((QColor(8, 8, 10), 0.075), (QColor(70, 74, 84), 0.055),
                            (QColor(150, 156, 168), 0.028), (QColor(236, 240, 248), 0.010)):
                pen = QPen(colr, max(1.0, r * w))
                pen.setCapStyle(Qt.PenCapStyle.RoundCap)
                p.setPen(pen)
                p.drawPolyline(poly)
        for pts in self._seams:
            sx, sy = self._project(pts, cx, cy, r, rot)
            poly = QPolygonF([QPointF(float(x), float(y)) for x, y in zip(sx, sy)])
            p.setPen(dark)
            p.drawPolyline(poly)
            p.setPen(lite)
            p.drawPolyline(poly.translated(0, -max(1.0, r * 0.009)))

    def _paint_mouth(self, p, cx, cy, r, rot) -> None:
        if self._mouth is None:
            return
        m = self._mouth
        n = len(m)
        shape = np.sin(np.linspace(0, math.pi, n)) ** 0.7
        gap = 0.012 + 0.075 * self.jaw
        top = m.copy()
        top[:, 1] += gap * 0.35 * shape
        bot = m.copy()
        bot[:, 1] -= gap * shape
        bot[:, 1] -= self.jaw * 0.02
        tx, ty = self._project(top, cx, cy, r, rot)
        bx, by = self._project(bot, cx, cy, r, rot)
        poly = QPolygonF([QPointF(float(x), float(y)) for x, y in zip(tx, ty)] +
                         [QPointF(float(x), float(y)) for x, y in zip(bx[::-1], by[::-1])])
        mx, my = float(tx.mean()), float((ty.mean() + by.mean()) / 2)
        g = QRadialGradient(QPointF(mx, my), r * 0.2)
        g.setColorAt(0.0, QColor(255, 70, 60, int(60 + 195 * self.jaw)))
        g.setColorAt(1.0, QColor(30, 2, 6))
        p.setPen(QPen(QColor(8, 6, 8), max(1.0, r * 0.01)))
        p.setBrush(QBrush(g))
        p.drawPolygon(poly)

    def paint(self, p: QPainter, cx: float, cy: float, r: float) -> None:
        v, vn, rot = self._pose()
        f = self.f
        w = _CAM_D - v[:, 2]
        k = (_CAM_D / np.maximum(w, 0.5)) * r
        xs = cx + v[:, 0] * k
        ys = cy - v[:, 1] * k

        a, b, c = f[:, 0], f[:, 1], f[:, 2]
        # screen-space winding decides visibility: robust for any user model
        area = (xs[b] - xs[a]) * (ys[c] - ys[a]) - (xs[c] - xs[a]) * (ys[b] - ys[a])
        fn = np.cross(v[b] - v[a], v[c] - v[a])
        fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-9)
        sm = vn[a] + vn[b] + vn[c]
        sm /= np.maximum(np.linalg.norm(sm, axis=1, keepdims=True), 1e-9)
        # orient flat normals with the smooth ones (user models can be mixed)
        fn *= np.sign((fn * sm).sum(1) + 1e-9)[:, None]
        if self.mesh.get("builtin"):
            vis = area < -0.4
        else:
            vis = (np.abs(area) > 0.3) & (sm[:, 2] > -0.15)
        idx = np.flatnonzero(vis)
        if idx.size == 0:
            return
        nrm = 0.05 * fn[idx] + 0.95 * sm[idx]
        nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9)
        if not self.mesh.get("builtin"):
            nrm *= np.where(nrm[:, 2] < 0, -1.0, 1.0)[:, None]   # whatever we draw faces us
        nz = np.clip(nrm[:, 2], 0.0, 1.0)

        # chrome: reflect the view ray, look the colour up in the room
        ry = 2 * nz * nrm[:, 1]
        col = _env(ry)
        L = np.array([-0.45, 0.55, 0.70])
        L /= np.linalg.norm(L)
        h = (L + np.array([0, 0, 1.0]))
        h /= np.linalg.norm(h)
        spec = np.clip(nrm @ h, 0, 1) ** 46
        col += spec[:, None] * 200
        diff = np.clip(nrm @ L, 0, 1)
        col *= (0.55 + 0.45 * diff)[:, None]
        if self.ao is not None:
            col *= ((self.ao[a[idx]] + self.ao[b[idx]] + self.ao[c[idx]]) / 3.0)[:, None]
        rim = np.clip(1.0 - nz, 0, 1) ** 2.4
        col = col * (1 - rim[:, None] * 0.55) + np.array([255, 40, 56.0]) * rim[:, None] * 0.75

        col = np.clip(col, 0, 255).astype(np.int32)

        z = (v[a[idx], 2] + v[b[idx], 2] + v[c[idx], 2])
        order = np.argsort(z, kind="stable")
        ii = idx[order]
        cols = col[order].tolist()
        pts = np.stack([xs[a[ii]], ys[a[ii]], xs[b[ii]], ys[b[ii]], xs[c[ii]], ys[c[ii]]], 1).tolist()

        p.save()
        # The surface is drawn off-screen and softened (down- then up-scaled,
        # both smooth), which melts the facets into a polished surface for
        # about a millisecond. The seams, brow, mouth and eyes are drawn on
        # top afterwards, so they stay sharp.
        P_ = np.asarray(pts)
        x0 = int(max(0, P_[:, 0::2].min() - 4))
        y0 = int(max(0, P_[:, 1::2].min() - 4))
        x1 = int(P_[:, 0::2].max() + 4)
        y1 = int(P_[:, 1::2].max() + 4)
        bw, bh = max(2, x1 - x0), max(2, y1 - y0)
        img = QImage(bw, bh, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(0)
        q = QPainter(img)
        q.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        q.translate(-x0, -y0)
        # Aliased fills leave no hairline seams between neighbours, so no pen
        # is needed. Colours are quantised so runs of facets reuse one brush.
        q.setPen(Qt.PenStyle.NoPen)
        last = None
        for t, cc in zip(pts, cols):
            key = (cc[0] >> 2, cc[1] >> 2, cc[2] >> 2)
            if key != last:
                q.setBrush(QColor(cc[0], cc[1], cc[2]))
                last = key
            q.drawPolygon(QPolygonF([QPointF(t[0], t[1]), QPointF(t[2], t[3]), QPointF(t[4], t[5])]))
        q.end()
        f_ = 0.42
        small = img.scaled(max(1, int(bw * f_)), max(1, int(bh * f_)),
                           Qt.AspectRatioMode.IgnoreAspectRatio,
                           Qt.TransformationMode.SmoothTransformation)
        soft = small.scaled(bw, bh, Qt.AspectRatioMode.IgnoreAspectRatio,
                            Qt.TransformationMode.SmoothTransformation)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        p.drawImage(x0, y0, soft)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        self._paint_seams(p, cx, cy, r, rot)
        self._paint_mouth(p, cx, cy, r, rot)
        if self.jaw_mask is not None and self.jaw > 0.05:
            mp = np.array([[0.0, -0.49, 0.42]]) @ rot.T
            kk = (_CAM_D / (_CAM_D - mp[0, 2])) * r
            mx, my = cx + mp[0, 0] * kk, cy - mp[0, 1] * kk
            g = QRadialGradient(QPointF(mx, my), r * 0.22)
            g.setColorAt(0.0, QColor(255, 60, 50, int(170 * self.jaw)))
            g.setColorAt(1.0, QColor(255, 20, 30, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(g))
            p.drawEllipse(QPointF(mx, my), r * 0.22, r * 0.12)
        self._paint_eyes(p, cx, cy, r, rot)
        p.restore()

    def _paint_eyes(self, p: QPainter, cx, cy, r, rot) -> None:
        heat = 0.55 + 0.45 * min(1.0, self.energy + self.jaw)
        flick = 0.92 + 0.08 * math.sin(self.t * 23)
        if self._eye_pts is None:
            # a user model: we cannot know where its eyes are, so the whole
            # face glows red from within as he speaks
            g = QRadialGradient(QPointF(cx, cy - r * 0.15), r * 0.9)
            g.setColorAt(0.0, QColor(255, 30, 50, int(60 + 90 * heat * (0.4 + self.jaw))))
            g.setColorAt(1.0, QColor(255, 0, 30, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(g))
            p.drawEllipse(QPointF(cx, cy - r * 0.15), r * 0.9, r * 0.9)
            return
        for slit in self._eye_pts:
            s3 = slit @ rot.T
            if s3[:, 2].mean() < 0.05:
                continue
            w = _CAM_D - s3[:, 2]
            kk = (_CAM_D / w) * r
            sx = cx + s3[:, 0] * kk
            sy = cy - s3[:, 1] * kk
            mx, my = float(sx.mean()), float(sy.mean())
            g = QRadialGradient(QPointF(mx, my), r * 0.36)
            g.setColorAt(0.0, QColor(255, 48, 64, int(150 * heat)))
            g.setColorAt(0.45, QColor(255, 16, 40, int(46 * heat)))
            g.setColorAt(1.0, QColor(255, 0, 32, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(g))
            p.drawEllipse(QPointF(mx, my), r * 0.36, r * 0.36)
            poly = QPolygonF([QPointF(float(x), float(y)) for x, y in zip(sx, sy)])
            p.setBrush(QBrush(QColor(255, 70, 80)))
            p.drawPolygon(poly)
            p.setBrush(QBrush(QColor(255, 236, 236, int(230 * flick * heat))))
            p.drawEllipse(QPointF(mx, my), r * 0.03, r * 0.014)
