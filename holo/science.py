"""Science: a globe, molecules, and a model table (your own files, or ones Ultron designs)."""
from __future__ import annotations

import math
import threading

import numpy as np
from PyQt6.QtCore import QLineF, QPointF, Qt, QTimer
from PyQt6.QtGui import QColor

from core import holo as H
from holo.base import Button, Experience, glow, text


class Orbit(Experience):
    """Shared hand control: pinch-drag turns it, two hands zoom."""
    help = "pinch and drag to turn · pinch with both hands and pull apart to zoom · fist = next"

    def __init__(self, lab=None):
        super().__init__(lab)
        self.yaw, self.pitch, self.zoom = 0.4, 0.3, 1.0
        self.last: dict = {}
        self.spread = None

    def hands(self, hands, aspect, now):
        pin = [h for h in hands if h.pinch]
        if len(pin) == 2:
            d = math.hypot((pin[0].x - pin[1].x) * aspect, pin[0].y - pin[1].y)
            if self.spread:
                self.zoom = max(.4, min(3.0, self.zoom * d / max(.01, self.spread)))
            self.spread = d
            self.last.clear()
            return
        self.spread = None
        for h in pin:
            if h.key in self.last:
                lx, ly = self.last[h.key]
                self.yaw += (h.x - lx) * 5
                self.pitch = max(-1.4, min(1.4, self.pitch + (h.y - ly) * 5))
        self.last = {h.key: (h.x, h.y) for h in pin}
        if not pin:
            self.yaw += .004                                   # a slow idle spin

    def project(self, pts, W, H_, radius=.32):
        v = np.asarray(pts, float) @ H.rotation(self.pitch, self.yaw, 0).T
        r = radius * H_ * self.zoom
        k = 4.0 / (4.0 + v[:, 2])
        return np.c_[W / 2 + v[:, 0] * r * k, H_ * .54 + v[:, 1] * r * k, v[:, 2]]


# rough hand-placed outlines (latitude, longitude): good enough to recognise, not a map
LAND = {
    "N. America": [(70, -165), (72, -95), (60, -65), (45, -60), (30, -80), (25, -97), (15, -92), (23, -110), (40, -124), (58, -152), (70, -165)],
    "S. America": [(12, -72), (5, -52), (-8, -35), (-23, -42), (-40, -62), (-55, -70), (-40, -74), (-18, -71), (0, -80), (12, -72)],
    "Africa": [(36, -6), (33, 12), (31, 32), (12, 44), (10, 51), (-5, 39), (-26, 33), (-34, 20), (-17, 12), (5, 8), (5, -8), (15, -17), (28, -13), (36, -6)],
    "Europe-Asia": [(36, -9), (44, -2), (58, 8), (70, 25), (73, 80), (72, 140), (65, 180), (55, 160), (42, 132), (30, 122), (10, 108), (22, 90), (8, 77), (24, 66), (13, 45), (30, 33), (40, 27), (38, 15), (44, 8), (36, -9)],
    "Australia": [(-12, 131), (-11, 142), (-25, 153), (-38, 145), (-32, 133), (-35, 116), (-22, 114), (-12, 131)],
}


def on_sphere(lat, lon, r=1.0):
    a, o = math.radians(lat), math.radians(lon)
    return (r * math.cos(a) * math.sin(o), -r * math.sin(a), -r * math.cos(a) * math.cos(o))


class Globe(Orbit):
    name, category, order = "Globe", "Science", 1

    def hands(self, hands, aspect, now):
        super().hands(hands, aspect, now)

    def paint(self, p, W, H_, main):
        rings = [[on_sphere(lat, lon) for lon in range(-180, 181, 12)] for lat in range(-60, 61, 30)]
        rings += [[on_sphere(lat, lon) for lat in range(-90, 91, 9)] for lon in range(-180, 180, 30)]
        dim = QColor(main)
        for ring in rings:
            v = self.project(ring, W, H_)
            dim.setAlpha(60)
            p.setPen(dim)
            p.drawPolyline([QPointF(x, y) for x, y, _z in v])
        for label, coast in LAND.items():
            pts = []
            for (a, b), (c, d) in zip(coast, coast[1:]):
                pts += [on_sphere(a + (c - a) * t / 5, b + (d - b) * t / 5) for t in range(5)]
            v = self.project(pts, W, H_)
            lines = [QLineF(v[i][0], v[i][1], v[i + 1][0], v[i + 1][1]) for i in range(len(v) - 1) if v[i][2] < .15]
            if lines:
                glow(p, lines, "#7dffa0", 1.6)
                mid = v[v[:, 2].argmin()]
                text(p, mid[0], mid[1] - 10, label, "#ffffff", 8, bold=False)


_ATOM = {"H": ("#ffffff", .09), "C": ("#8b98a8", .16), "O": ("#ff5d6c", .15), "N": ("#5b8cff", .15)}


def _benzene():
    atoms, bonds = [], []
    for i in range(6):
        a = math.pi / 3 * i
        atoms += [("C", (.62 * math.cos(a), .62 * math.sin(a), 0)), ("H", (1.08 * math.cos(a), 1.08 * math.sin(a), 0))]
        bonds += [(2 * i, 2 * i + 1, 1), (2 * i, 2 * ((i + 1) % 6), 2 if i % 2 == 0 else 1)]
    return atoms, bonds


MOLECULES = {
    "Water H2O": ([("O", (0, -.15, 0)), ("H", (.76, .44, 0)), ("H", (-.76, .44, 0))], [(0, 1, 1), (0, 2, 1)]),
    "Methane CH4": ([("C", (0, 0, 0)), ("H", (.6, .6, .6)), ("H", (-.6, -.6, .6)), ("H", (-.6, .6, -.6)),
                     ("H", (.6, -.6, -.6))], [(0, i, 1) for i in range(1, 5)]),
    "Carbon dioxide CO2": ([("C", (0, 0, 0)), ("O", (.95, 0, 0)), ("O", (-.95, 0, 0))], [(0, 1, 2), (0, 2, 2)]),
    "Ammonia NH3": ([("N", (0, -.25, 0)), ("H", (.75, .25, 0)), ("H", (-.38, .25, .65)), ("H", (-.38, .25, -.65))],
                    [(0, 1, 1), (0, 2, 1), (0, 3, 1)]),
    "Benzene C6H6": _benzene(),
}


class Molecules(Orbit):
    name, category, order = "Molecules", "Science", 2

    def __init__(self, lab=None):
        super().__init__(lab)
        self.which = 0
        self.buttons = [Button("Next molecule", .5, .11, lambda: self.gesture("next_tool"), w=.14)]

    def gesture(self, action):
        if action in ("next_tool", "previous_tool", "activate"):
            self.which = (self.which + (-1 if action == "previous_tool" else 1)) % len(MOLECULES)

    def paint(self, p, W, H_, main):
        name = list(MOLECULES)[self.which]
        atoms, bonds = MOLECULES[name]
        v = self.project([a[1] for a in atoms], W, H_, .26)
        for a, b, order in bonds:
            for k in ((0,) if order == 1 else (-5, 5)):
                glow(p, [QLineF(v[a][0], v[a][1] + k, v[b][0], v[b][1] + k)], main, 1.6)
        for i in sorted(range(len(atoms)), key=lambda i: -v[i][2]):
            col, size = _ATOM[atoms[i][0]]
            fill = QColor(col)
            fill.setAlpha(170)
            p.setPen(QColor(col))
            p.setBrush(fill)
            rr = size * H_ * .34 * self.zoom * 4 / (4 + v[i][2])
            p.drawEllipse(QPointF(v[i][0], v[i][1]), rr, rr)
            text(p, v[i][0], v[i][1], atoms[i][0], "#03060a", 10, 60)
        p.setBrush(Qt.BrushStyle.NoBrush)
        super().paint(p, W, H_, main)
        text(p, W / 2, H_ * .9, name, main, 14, 400)


_DESIGN = """Design a 3-D hologram of: {what}
Build it from simple parts so that it is clearly recognisable. Coordinates: x right, y DOWN, z away,
all roughly within -1..1. Reply with JSON only:
{{"title":"...","parts":[{{"shape":"sphere|cube|cylinder|pyramid|ring","x":0,"y":0,"z":0,
"sx":0.3,"sy":0.3,"sz":0.3,"rx":0,"ry":0,"rz":0,"color":"#22d3ff","label":"<part name or empty>"}}]}}
8 to 40 parts. sx/sy/sz are half-sizes along each axis; rotations are in degrees."""


def build_parts(parts: list) -> list:
    """[(points, edges, colour, label, label point)] from a part list; bad parts are skipped."""
    out = []
    for part in (parts or [])[:60]:
        try:
            verts, _faces, edges = H._MESHES[part["shape"]]
            num = lambda k, d=0.0: max(-3.0, min(3.0, float(part.get(k, d))))
            v = verts * (num("sx", .3), num("sy", .3), num("sz", .3))
            deg = [math.radians(float(part.get(k, 0))) for k in ("rx", "ry", "rz")]
            centre = np.array([num("x"), num("y"), num("z")])
            v = v @ H.rotation(*deg).T + centre
            col = str(part.get("color") or "#22d3ff")
            out.append((v, edges, col if QColor(col).isValid() else "#22d3ff", str(part.get("label") or "")[:30], centre))
        except Exception:
            continue
    return out


class Models(Orbit):
    name, category, order = "Models", "Science", 3
    help = "say 'create a hologram of ...' · Open loads your own .obj/.glb · pinch to turn, two hands to zoom"

    def __init__(self, lab=None):
        super().__init__(lab)
        self.parts: list = []
        self.title = "Nothing loaded — say: Ultron, create a hologram of a heart"
        self.buttons = [Button("Open file…", .4, .11, lambda: QTimer.singleShot(0, self.open_file), w=.12),
                        Button("Labels", .56, .11, lambda: setattr(self, "labels", not self.labels))]
        self.labels = True

    def design(self, what: str) -> None:
        """Ask the AI for a model made of simple parts (runs in the background)."""
        self.title = f"designing {what}…"

        def go():
            try:
                from core import gemini
                data = gemini.as_json(_DESIGN.format(what=what[:200]), tier=gemini.SMART, timeout_ms=60_000)
                parts = build_parts((data or {}).get("parts"))
                if parts:
                    self.parts, self.title = parts, str(data.get("title") or what)[:60]
                else:
                    self.title = f"I couldn't design '{what[:40]}' this time — try again"
            except Exception as e:
                self.title = f"design failed: {e}"
        threading.Thread(target=go, daemon=True, name="holo-design").start()

    def load_file(self, path: str) -> None:
        from core import ultron3d
        mesh = ultron3d.load_model(path, target=1800)
        v = mesh["verts"].astype(float) * (1, -1, 1)
        v = v - v.mean(0)
        v /= max(1e-6, np.abs(v).max())
        edges = sorted({tuple(sorted((int(f[i]), int(f[(i + 1) % 3])))) for f in mesh["faces"] for i in range(3)})
        import os
        self.parts, self.title = [(v, edges, "#22d3ff", "", np.zeros(3))], os.path.basename(path)

    def open_file(self):
        from PyQt6.QtWidgets import QFileDialog
        path, _ = QFileDialog.getOpenFileName(None, "Open a 3-D model", "", "3-D models (*.obj *.glb)")
        if path:
            try:
                self.load_file(path)
            except Exception as e:
                self.say(f"couldn't open it: {e}")

    def paint(self, p, W, H_, main):
        for v, edges, col, label, centre in self.parts:
            s = self.project(v, W, H_)
            glow(p, [QLineF(s[a][0], s[a][1], s[b][0], s[b][1]) for a, b in edges], col, .8)
            if label and self.labels:
                c = self.project([centre], W, H_)[0]
                text(p, c[0], c[1], label, "#ffffff", 9, bold=False)
        super().paint(p, W, H_, main)
        text(p, W / 2, H_ * .93, self.title, main, 11, 700)
