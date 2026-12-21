"""Create: the drawing studio and the solids table."""
from __future__ import annotations

import copy
import math

import numpy as np
from PyQt6.QtCore import QLineF

from core import holo as H
from holo.base import PALETTE, Button, Experience, glow, text

TOOLS = ("free", "line", "circle", "square", "triangle", "star", "hexagon", "erase")


def outline(kind: str, cx: float, cy: float, r: float, aspect: float) -> list:
    """A clean 2-D shape as points (fractions of the view)."""
    n, turn, inner = {"circle": (48, 0, 1), "square": (4, math.pi / 4, 1), "triangle": (3, 0, 1),
                      "hexagon": (6, 0, 1), "star": (10, 0, .45)}[kind]
    pts = []
    for i in range(n + 1):
        a = -math.pi / 2 + turn + 2 * math.pi * i / n
        k = r * (inner if i % 2 else 1) if kind == "star" else r
        pts.append((cx + math.cos(a) * k / aspect, cy + math.sin(a) * k))
    return pts


def tidy(points: list, aspect: float) -> tuple[str, list] | None:
    """A rough sketch → the clean shape it looks like (line, circle, square, triangle)."""
    p = np.array([(x * aspect, y) for x, y, *_ in points], float)
    if len(p) < 6:
        return None
    length = np.linalg.norm(np.diff(p, axis=0), axis=1).sum()
    ends = np.linalg.norm(p[-1] - p[0])
    if length < 0.05:
        return None
    if ends > length * 0.92:
        return "line", [(p[0][0] / aspect, p[0][1]), (p[-1][0] / aspect, p[-1][1])]
    if ends > length * 0.25:
        return None                                   # open scribble: leave it alone
    mn, mx = p.min(0), p.max(0)
    c, size = (mn + mx) / 2, (mx - mn).max() / 2
    area = abs(np.dot(p[:, 0], np.roll(p[:, 1], 1)) - np.dot(p[:, 1], np.roll(p[:, 0], 1))) / 2
    fill = area / max(1e-9, (mx - mn).prod())          # how much of its box it covers
    kind = "square" if fill > 0.87 else "circle" if fill > 0.64 else "triangle"
    r = size * math.sqrt(2) if kind == "square" else size
    return kind, outline(kind, c[0] / aspect, c[1], r, aspect)


class DrawStudio(Experience):
    name, category, order = "Draw", "Create", 1
    help = "point = draw · pinch = grab · pinch with two hands = stretch/turn · two fingers = tilt in 3-D"

    def __init__(self, lab=None):
        super().__init__(lab)
        self.strokes: list = []          # {"pts": [(x, y, z)], "col", "w", "layer"}
        self.undo_stack, self.redo_stack = [], []
        self.tool, self.colour, self.width, self.layer, self.tidy_on = "free", 0, 3, 0, True
        self.live: dict = {}             # hand → stroke being drawn
        self.grab: dict = {}
        self.picked = None
        self.yaw = self.pitch = 0.0
        self.aspect = 16 / 9
        for i, t in enumerate(TOOLS):
            self.buttons.append(Button(t.title(), 0.06, 0.2 + i * 0.075, lambda t=t: setattr(self, "tool", t),
                                       on=lambda t=t: self.tool == t))
        for i, col in enumerate(PALETTE):
            self.buttons.append(Button("●", 0.94, 0.2 + i * 0.07, lambda i=i: self._colour(i), w=0.05,
                                       colour=col, on=lambda i=i: self.colour == i))
        row = [("Undo", self.undo), ("Redo", self.redo), ("Copy", self.duplicate), ("Connect", self.connect),
               ("Thickness", lambda: setattr(self, "width", 2 if self.width >= 9 else self.width + 2)),
               ("Layer", self.next_layer), ("Tidy", lambda: setattr(self, "tidy_on", not self.tidy_on)),
               ("Flat", lambda: (setattr(self, "yaw", 0.0), setattr(self, "pitch", 0.0))), ("Clear", self.clear)]
        for i, (label, fn) in enumerate(row):
            self.buttons.append(Button(label, 0.16 + i * 0.085, 0.93, fn, w=0.08,
                                       on=(lambda: self.tidy_on) if label == "Tidy" else None))

    # ── history ──
    def keep(self):
        self.undo_stack = self.undo_stack[-40:] + [copy.deepcopy(self.strokes)]
        self.redo_stack.clear()

    def undo(self):
        if self.undo_stack:
            self.redo_stack.append(self.strokes)
            self.strokes, self.picked = self.undo_stack.pop(), None

    def redo(self):
        if self.redo_stack:
            self.undo_stack.append(self.strokes)
            self.strokes, self.picked = self.redo_stack.pop(), None

    def clear(self):
        self.keep()
        self.strokes, self.picked = [], None

    def duplicate(self):
        if self.picked in self.strokes:
            self.keep()
            c = copy.deepcopy(self.picked)
            c["pts"] = [(x + .04, y + .05, z) for x, y, z in c["pts"]]
            self.strokes.append(c)
            self.picked = c

    def connect(self):
        if len(self.strokes) >= 2:
            a, b = self.strokes[-2:]
            self.keep()
            self.strokes.append({"pts": [self.centre(a), self.centre(b)], "col": self.colour, "w": 2,
                                 "layer": self.layer})

    def next_layer(self):
        self.layer = (self.layer + 1) % 3
        self.say(f"layer {self.layer + 1} of 3")

    def _colour(self, i):
        self.colour = i
        if self.picked in self.strokes:
            self.picked["col"] = i

    def gesture(self, action):
        if action == "undo":
            self.undo()
        elif action in ("next_tool", "previous_tool"):
            self.tool = TOOLS[(TOOLS.index(self.tool) + (1 if action == "next_tool" else -1)) % len(TOOLS)]
            self.say(f"tool: {self.tool}")

    @staticmethod
    def centre(s):
        return tuple(np.mean(s["pts"], axis=0))

    # ── 3-D view ──
    def view(self, pt):
        x, y, z = (pt[0] - .5) * self.aspect, pt[1] - .5, pt[2]
        v = H.rotation(self.pitch, self.yaw, 0) @ (x, y, z)
        k = 2.2 / max(0.6, 2.2 + v[2])                  # perspective
        return .5 + v[0] * k / self.aspect, .5 + v[1] * k

    def _at(self, x, y):
        best, dist = None, 0.05
        for s in reversed(self.strokes):
            if s["layer"] != self.layer:
                continue
            for pt in s["pts"]:
                vx, vy = self.view(pt)
                d = math.hypot((vx - x) * self.aspect, vy - y)
                if d < dist:
                    best, dist = s, d
        return best

    def hands(self, hands, aspect, now):
        self.aspect = aspect
        active = {h.key for h in hands}
        for k in [k for k in self.live if k not in {h.key for h in hands if h.gesture == "point"}]:
            self._finish(self.live.pop(k))
        for k in [k for k in self.grab if k not in {h.key for h in hands if h.gesture in ("pinch", "two")}]:
            self.grab.pop(k)
        pinching = [h for h in hands if h.gesture == "pinch"]
        if len(pinching) == 2 and self.picked in self.strokes:
            self._stretch(pinching)
            return
        for h in hands:
            z = max(-.5, min(.5, (0.22 - h.size) * 2.5))     # nearer hand = nearer you
            if h.gesture == "point":
                if h.key not in self.live:
                    if h.x < 0.12 or h.x > 0.89 or h.y > 0.88:
                        continue                            # over the menus
                    self.keep()
                    st = {"pts": [], "col": self.colour, "w": self.width, "layer": self.layer,
                          "tool": self.tool, "start": (h.x, h.y, z)}
                    self.live[h.key] = st
                    if self.tool != "erase":
                        self.strokes.append(st)
                self._extend(self.live[h.key], h.x, h.y, z)
            elif h.gesture == "pinch":
                g = self.grab.get(h.key)
                if g is None:
                    self.picked = self._at(h.x, h.y)
                    if self.picked is not None:
                        self.keep()
                    self.grab[h.key] = {"x": h.x, "y": h.y}
                elif self.picked in self.strokes:
                    dx, dy = h.x - g["x"], h.y - g["y"]
                    self.picked["pts"] = [(x + dx, y + dy, pz) for x, y, pz in self.picked["pts"]]
                    g.update(x=h.x, y=h.y, two=None)
            elif h.gesture == "two":
                g = self.grab.get(h.key)
                if g is not None:
                    self.yaw += (h.x - g["x"]) * 3
                    self.pitch = max(-1.2, min(1.2, self.pitch - (h.y - g["y"]) * 3))
                self.grab[h.key] = {"x": h.x, "y": h.y}

    def _stretch(self, hands):
        a, b = sorted(hands, key=lambda h: h.x)
        d = math.hypot((b.x - a.x) * self.aspect, b.y - a.y) or .01
        ang = math.atan2(b.y - a.y, (b.x - a.x) * self.aspect)
        g = self.grab.setdefault(a.key, {"x": a.x, "y": a.y})
        if not g.get("two"):
            g["two"] = (d, ang, list(self.picked["pts"]))
        d0, a0, pts = g["two"]
        k, turn = d / d0, ang - a0
        cx, cy, _ = np.mean(pts, axis=0)
        out = []
        for x, y, z in pts:
            dx, dy = (x - cx) * self.aspect, y - cy
            out.append((cx + (dx * math.cos(turn) - dy * math.sin(turn)) * k / self.aspect,
                        cy + (dx * math.sin(turn) + dy * math.cos(turn)) * k, z * k))
        self.picked["pts"] = out

    def _extend(self, st, x, y, z):
        tool = st["tool"]
        if tool == "erase":
            before = len(self.strokes)
            self.strokes = [s for s in self.strokes if s["layer"] != self.layer or not any(
                math.hypot((self.view(p)[0] - x) * self.aspect, self.view(p)[1] - y) < .03 for p in s["pts"])]
            if before != len(self.strokes):
                self.picked = None
            return
        x0, y0, z0 = st["start"]
        if tool == "free":
            if not st["pts"] or math.hypot((x - st["pts"][-1][0]) * self.aspect, y - st["pts"][-1][1]) > .006:
                st["pts"].append((x, y, z))
        elif tool == "line":
            st["pts"] = [(x0, y0, z0), (x, y, z)]
        else:
            r = max(.02, math.hypot((x - x0) * self.aspect, y - y0))
            st["pts"] = [(px, py, z0) for px, py in outline(tool, x0, y0, r, self.aspect)]

    def _finish(self, st):
        if st.get("tool") == "erase":
            return
        if st.get("tool") == "free" and self.tidy_on:
            clean = tidy(st["pts"], self.aspect)
            if clean:
                z = float(np.mean([p[2] for p in st["pts"]]))
                st["pts"] = [(x, y, z) for x, y in clean[1]]
                self.say(f"tidied into a {clean[0]}")
        if len(st["pts"]) < 2 and st in self.strokes:
            self.strokes.remove(st)
        else:
            self.picked = st

    def paint(self, p, W, H_, main):
        for s in self.strokes:
            if len(s["pts"]) < 2:
                continue
            v = [self.view(pt) for pt in s["pts"]]
            lines = [QLineF(a[0] * W, a[1] * H_, b[0] * W, b[1] * H_) for a, b in zip(v, v[1:])]
            p.setOpacity(1.0 if s["layer"] == self.layer else 0.35)
            glow(p, lines, PALETTE[s["col"]], s["w"] + (2 if s is self.picked else 0))
        p.setOpacity(1.0)
        super().paint(p, W, H_, main)
        text(p, W / 2, H_ * .15, f"{self.tool} · layer {self.layer + 1} · thickness {self.width}", main, 9, 400)


class Solids(Experience):
    name, category, order = "Solids", "Create", 2
    help = "pinch a shape from the top · move, tilt, two hands to stretch · SAVE makes a .obj"

    def __init__(self, lab=None):
        super().__init__(lab)
        self.table = H.Builder()

    def hands(self, hands, aspect, now):
        self.table.update(hands, aspect)
        if self.table.message:
            self.say(self.table.message)
            self.table.message = ""

    def paint(self, p, W, H_, main):
        paint_table(p, self.table, W, H_, main)


def paint_solid(p, shape, W, H_, colour, width):
    from PyQt6.QtCore import QPointF, Qt
    from PyQt6.QtGui import QColor, QPolygonF
    v = shape.vertices(W, H_)
    _verts, faces, edges = H._MESHES[shape.kind]
    fill = QColor(colour)
    fill.setAlpha(16)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(fill)
    for face in faces:
        p.drawPolygon(QPolygonF([QPointF(float(v[i][0]), float(v[i][1])) for i in face]))
    p.setBrush(Qt.BrushStyle.NoBrush)
    glow(p, [QLineF(float(v[a][0]), float(v[a][1]), float(v[b][0]), float(v[b][1])) for a, b in edges], colour, width)


def paint_table(p, table, W, H_, main):
    from PyQt6.QtCore import QPointF
    from PyQt6.QtGui import QColor, QPen
    for kind, (x, y) in H.TRAY.items():
        paint_solid(p, H.Shape(kind, x, y, .042), W, H_, main, 1.0)
    for label, (x, y), col in (("SAVE", H.SAVE, main), ("BIN", H.BIN, QColor("#ff5d6c"))):
        p.setPen(QPen(col, 1.8))
        r = .06 * H_
        p.drawEllipse(QPointF(x * W, y * H_), r, r)
        text(p, x * W, y * H_, label, col, 9, 2 * r)
    for s in table.shapes:
        paint_solid(p, s, W, H_, QColor("#ffd166") if s is table.selected else main, 1.4)
