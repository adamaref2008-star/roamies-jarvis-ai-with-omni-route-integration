"""Detail for every suit: small plates worked out from each suit's own shapes, plus a few parts only that suit has.

A plate is [on, x, y, z, w, h, d, paint, rx, ry, rz, mirror] in the same units as a blueprint's: y down, front negative z, arms and
legs measured from their own middle with the outer side at negative x."""
import json
import math

import numpy as np

T = 0.32                                             # how far one layer stands off the next
OTHER = {"p": "s", "s": "p", "a": "p", "d": "s", "1": "2", "2": "1", "3": "p", "g": "d"}


def rot(t):
    x, y, z = (math.radians(k) for k in t)
    cx, sx, cy, sy, cz, sz = math.cos(x), math.sin(x), math.cos(y), math.sin(y), math.cos(z), math.sin(z)
    return (np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]]) @ np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
            @ np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]]))


class Kit:
    """Collects plates; `solid` are the ones already on the suit, which nothing may hide inside."""

    def __init__(self, motifs, solid=()):
        self.motifs, self.solid, self.out, self.turn = motifs, list(solid), [], 0

    def box(self, on, x, y, z, w, h, d, paint, mirror=False, turn=(0, 0, 0)):
        if min(w, h, d) > 0.08:
            self.out.append([on, *(round(float(k), 2) for k in (x, y, z, w, h, d)), paint, *(round(float(k), 1) for k in turn), bool(mirror)])

    def face(self, on, axis, sign, at, u0, v0, u1, v1, base="p", mirror=False, frame=None, motif=None):
        """Works one flat side: `axis` it looks along, `at` where it lies, u across (x, or z on a flank) and v down (y, or z on a lid)."""
        w, h = u1 - u0, v1 - v0
        if w < 1.1 or h < 1.1:
            return
        if motif is None:
            motif = self.motifs[self.turn % len(self.motifs)]
            self.turn += 1
        two = OTHER.get(base, "s")

        def put(a, b, c, e, layer, paint, thick=T):
            """a, b, width, height on the side; layer 0 lies on it, 1 on top of that."""
            low = at + layer * T if sign > 0 else at - layer * T - thick
            low, deep = low - (0.15 if sign > 0 else 0), thick + 0.15        # rooted, never hovering
            p, q = ({0: (low, b, a), 1: (a, low, b), 2: (a, b, low)}[axis], {0: (deep, e, c), 1: (c, deep, e), 2: (c, e, deep)}[axis])
            turn = (0, 0, 0)
            if frame:
                centre, size, turn = frame
                mid = np.array(centre) + rot(turn) @ (np.array(p) + np.array(q) / 2 - np.array(centre))
                p = mid - np.array(q) / 2
            self.box(on, *p, *q, paint, mirror, turn)

        m = min(0.35, w * 0.14, h * 0.14)
        a, b, c, e = u0 + m, v0 + m, w - 2 * m, h - 2 * m
        if motif == "panel":                          # a raised panel with a step in it and a slit of light
            put(a, b, c, e, 0, base)
            put(a + c * 0.16, b + e * 0.16, c * 0.68, e * 0.5, 1, two)
            put(a + c * 0.3, b + e * 0.78, c * 0.4, max(0.22, e * 0.09), 1, "g", 0.2)
        elif motif == "vent":                         # slats in a dark bed
            put(a, b, c, e, 0, "d")
            n = max(2, min(4, int(e / 0.75)))
            for i in range(n):
                put(a + c * 0.08, b + e * (i + 0.18) / n, c * 0.84, e / n * 0.55, 1, base if i % 2 else two)
        elif motif == "rivet":                        # a plate held by four bolts
            put(a, b, c, e, 0, base)
            r = min(0.5, w * 0.2, h * 0.2)
            for x in (a + r * 0.3, a + c - r * 1.3):
                for y in (b + r * 0.3, b + e - r * 1.3):
                    put(x, y, r, r, 1, "a", 0.25)
            put(a + c * 0.32, b + e * 0.3, c * 0.36, e * 0.4, 1, two, 0.22)
        elif motif == "rib":                          # overlapping bands, each a little wider than the last
            n = max(2, min(4, round(e / 0.9)))
            for i in range(n):
                k = 0.09 * (n - 1 - i)
                put(a + c * k, b + e * i / n, c * (1 - 2 * k), e / n * 0.84, i % 2, base if i % 2 else two)
        elif motif == "tile":                         # four blocks at different heights with a groove between
            for i, (x, y) in enumerate(((0, 0), (1, 0), (0, 1), (1, 1))):
                put(a + c * 0.52 * x, b + e * 0.52 * y, c * 0.48, e * 0.48, 0, (base, two, two, base)[i], T + (0.24 if i in (1, 2) else 0))
            put(a + c * 0.42, b + e * 0.42, c * 0.16, e * 0.16, 1, "g", 0.3)
        elif motif == "frame":                        # a sunk middle in a raised rim
            r = min(0.45, c * 0.2, e * 0.2)
            put(a, b, c, r, 1, two)
            put(a, b + e - r, c, r, 1, two)
            put(a, b + r, r, e - 2 * r, 1, two)
            put(a + c - r, b + r, r, e - 2 * r, 1, two)
            put(a + r, b + r, c - 2 * r, e - 2 * r, 0, base)
            put(a + c * 0.38, b + e * 0.38, c * 0.24, e * 0.24, 0.8, "a")
        elif motif == "stripe":                       # a long ridge with a light beside it
            put(a, b, c, e, 0, base)
            put(a + c * 0.12, b, c * 0.24, e, 1, two, 0.4)
            put(a + c * 0.46, b + e * 0.12, c * 0.13, e * 0.76, 1, "g", 0.18)
            put(a + c * 0.7, b + e * 0.15, c * 0.2, e * 0.3, 1, "a", 0.22)
        elif motif == "scale":                        # shingles, two then one
            n = max(2, min(3, round(e / 1.2)))
            for i in range(n):
                k, y = 2 - i % 2, b + e * i / n
                for j in range(k):
                    put(a + c * j / k + 0.05, y, c / k - 0.1, e / n * 0.94, 0.5 * (i % 2), base if (i + j) % 2 else two)
        elif motif == "flush":                        # one low plate in the same metal, parted by a fine groove
            put(a, b, c, e, 0, base, 0.2)
            cut = e * (0.34 + 0.3 * (self.turn % 2))
            put(a + c * 0.06, b + cut, c * 0.88, 0.14, 0, "d", 0.24)
            put(a + c * 0.1, b + cut + 0.3, c * 0.5, max(0.2, e - cut - 0.55), 0, base, 0.36)
        elif motif == "louvre":                       # shallow dark openings in plain metal
            put(a, b, c, e, 0, base, 0.2)
            n = max(2, min(4, int(e / 0.8)))
            for i in range(n):
                put(a + c * 0.18, b + e * (0.16 + 0.7 * i / n), c * 0.64, 0.24, 0, "d", 0.26)
        elif motif == "seam":                         # cloth: two folds and a stitched edge
            put(a, b, c * 0.46, e, 0, base, 0.25)
            put(a + c * 0.54, b, c * 0.46, e, 0, base, 0.4)
            put(a, b + e * 0.82, c, e * 0.1, 1, "a", 0.22)

    def done(self, most):
        """Drops what would be hidden inside something bigger."""
        keep = []
        for p in self.out:
            mid = [p[i + 1] + p[i + 4] / 2 for i in range(3)]
            hidden = any(o[0] == p[0] and not any(o[8:11]) and all(o[i + 1] + 0.02 < p[i + 1] and p[i + 1] + p[i + 4] < o[i + 1] + o[i + 4] - 0.02 for i in range(3)) for o in self.solid)
            if not hidden and all(math.isfinite(k) for k in mid):
                keep.append(p)
        return keep[:most]


# ---- the seventeen that come with Skyforge ----

# bulk, depth of the engines, shoulder (width, height, depth), motifs
STOCK = {
    "anvil": (0.2, 5.2, (5, 4, 6), ("rivet", "panel", "rivet", "vent")), "kestrel": (0, 3.2, (5, 3, 5), ("stripe", "scale", "panel")),
    "vanguard": (0, 4.0, (5, 4, 5), ("panel", "frame", "stripe", "vent")), "courier": (0, 3.2, None, ("stripe", "seam", "panel")),
    "swarm": (0, 3.2, (4, 3, 5), ("tile", "vent", "tile", "panel")), "colossus": (0.7, 5.8, (8, 6, 9), ("rivet", "frame", "vent", "panel")),
    "warden": (0.2, 5.0, (5, 4, 5), ("vent", "panel", "rivet", "tile")), "manta": (0, 3.2, (4.5, 3, 5), ("rib", "scale", "stripe")),
    "wraith": (0, 3.2, (4.2, 2.4, 4.6), ("seam", "rib", "seam", "frame")), "lifeline": (0, 4.8, (5, 3.4, 5), ("frame", "panel", "rib")),
    "courser": (0, 3.2, (3.8, 2.4, 4.4), ("stripe", "rib", "stripe", "vent")), "cinder": (0, 3.2, (4.6, 3, 5), ("vent", "rib", "vent", "panel")),
    "quarry": (0, 3.4, (6, 4.5, 6), ("rivet", "vent", "frame", "rivet"))}


def stock(name):
    b, back, shoulder, motifs = STOCK[name]
    k = Kit(motifs)
    f, big = -2.96 - b, name == "colossus"
    # helmet: a brow, cheek guards, a chin, ears in three layers, panels on top and louvres behind
    h = 4.55 + b / 2
    k.box("head", -3.7, -h - 4.2, -h - 1.1, 7.4, 0.9, 1.3, "p")
    k.box("head", -1, -h - 4.45, -h - 1.35, 2, 1.1, 1.2, "a")
    k.box("head", h - 0.75, -4, -h - 0.95, 1, 3.4, 1.7, "p", True)
    k.box("head", h - 0.55, -3.4, -h - 1.15, 0.5, 1.4, 0.7, "a", True)
    k.box("head", -1.5, -0.75, -h - 1, 3, 1, 1.3, "s")
    k.box("head", h - 0.1, -5.9, -1.7, 0.7, 3.6, 3.6, "d", True)
    k.box("head", h + 0.4, -5.4, -1.2, 0.5, 2.6, 2.6, "s", True)
    k.box("head", h + 0.8, -4.7, -0.5, 0.35, 1.2, 1.2, "g", True)
    k.box("head", h - 0.15, -7.6, -3.4, 0.5, 1, 6.6, "p", True)
    k.box("head", h - 0.15, -1.7, -2.4, 0.5, 0.9, 5.4, "s", True)
    for z in (-3.1, 0.2):
        k.face("head", 1, -1, -3.95 - h, 0.9, z, 3.7, z + 2.9, "p", True, motif="panel" if z < 0 else "frame")
    k.face("head", 2, 1, h, -2.9, -7.4, 2.9, -3.6, "p", motif="vent")
    k.box("head", -2.7, -2.7, h - 0.2, 5.4, 1.7, 0.8, "s")
    k.box("head", -0.5, -2.3, h + 0.5, 1, 0.9, 0.3, "g")
    # chest and belly
    k.face("body", 2, -1, f, 2.45, 0.9, 4.1, 4.9, "s", True)
    k.box("body", 3.9, 0.3, f + 0.1, 0.55, 4.4, 1, "a", True)
    for i in range(4):
        k.box("body", 2.35 - 0.1 * i, 5.55 + 1.05 * i, f + 0.25, 1.7 - 0.15 * i, 0.75, 0.7, "ps"[i % 2], True)
    k.box("body", 2.4, 6.35, f + 0.45, 1.3, 0.22, 0.4, "g", True)
    for i in range(3):
        k.box("body", 4.45 + b, 5 + 1.45 * i, -1.1, 0.4, 1, 2.2, "sps"[i], True)
    k.box("body", 1.2, -0.6, -1.6, 2.6, 0.8, 3.2, "p", True)
    # the engines: a cap, slats and a nozzle that glows
    e = back + 2.4
    k.face("body", 2, 1, e, 0.95, 2.2, 3.65, 5.2, "p", True)
    for i in range(3):
        k.box("body", 1.2, 5.5 + 0.65 * i, e - 0.15, 2.2, 0.36, 0.45, "sd"[i % 2], True)
    k.box("body", 1.4, 8.6, back + 0.6, 1.8, 0.5, 1.3, "g", True)
    k.box("body", 3.7, 2.6, back + 0.5, 0.5, 4, 1.4, "s", True)
    k.box("body", -0.45, 2, back + 0.9, 0.9, 5.2, 1.1, "s")
    k.box("body", -0.25, 2.8, back + 1.9, 0.5, 1.4, 0.3, "g")
    # belt
    k.box("body", -1, 10.2, -3.5 - b, 2, 1.8, 0.7, "s")
    k.box("body", -0.45, 10.7, -3.75 - b, 0.9, 0.8, 0.4, "g")
    k.box("body", 1.8, 10, -3 - b, 1.7, 1.9, 0.9, "p", True)
    k.box("body", 2.1, 10.4, -3.25 - b, 1.1, 0.5, 0.4, "a", True)
    k.box("body", 4.8 + b, 10, -1, 0.45, 2, 2, "p", True)
    k.box("body", -3.2, 9.8, 2.4 + b, 6.4, 1.8, 0.8, "s")
    k.box("body", 0.8, 10.2, 3 + b, 1.6, 0.9, 0.4, "a", True)
    # shoulders
    if shoulder:
        w, hh, d = shoulder
        x = 2.4 - w
        k.face("arms", 0, -1, x, -d / 2 + 0.3, -0.7, d / 2 - 0.3, hh - 1.3, "p", motif=motifs[0])
        k.face("arms", 2, -1, -d / 2, x + 0.3, -0.7, x + min(w - 1.2, 4.6), hh - 1.4, "p", motif=motifs[1 % len(motifs)])
        k.face("arms", 2, 1, d / 2, x + 0.3, -0.7, x + min(w - 1.2, 4.6), hh - 1.4, "p", motif=motifs[1 % len(motifs)])
        k.box("arms", x - 0.2, hh - 1.4, -d / 2 - 0.2, w - 0.9, 0.55, d + 0.4, "d")
    else:
        k.face("arms", 0, -1, -2.35, -2, 0.4, 2, 3.4, "p")
        k.box("arms", -2.6, 3.4, -2.6, 4.6, 0.5, 5.2, "s")
    if big:                                           # the great forearms
        k.face("arms", 0, -1, -3.5, -3, 6.5, 3, 13.4, "p", motif="rivet")
        k.face("arms", 2, -1, -3.5, -3, 6.5, 2, 10, "p", motif="vent")
        k.face("arms", 2, 1, 3.5, -3, 6.5, 2, 13.4, "p", motif="panel")
        k.box("arms", -3.7, 13, -3.7, 7.4, 1.5, 7.4, "s")
    else:
        k.box("arms", -1.6, 3.6 if shoulder and hh > 3.2 else 3, -2.75 - b, 3, 1.7, 0.7, "s")
        k.box("arms", -1.1, 5.4, 2.4 + b, 2.2, 1.5, 0.9, "p")
        k.box("arms", -0.4, 5.8, 3.1 + b, 0.8, 0.7, 0.35, "g")
        k.box("arms", -3.1 - b, 7, -2.2, 1.1, 3.7, 4.4, "s")               # one flat guard: ribs here read as curled fingers
        k.face("arms", 2, 1, 2.34 + b, -1.8, 7.3, 1.6, 10.3, "p")
        k.box("arms", -1.3, 7.5, -3 - b, 2.4, 1.8, 0.8, "p")
        k.box("arms", -0.9, 7.8, -3.25 - b, 1.6, 0.35, 0.35, "g")
        k.box("arms", -2.75 - b, 10.5, -2.75 - b, 5.5 + 2 * b, 0.4, 5.5 + 2 * b, "d")
        k.box("arms", -2.95 - b, 10.9, -2.95 - b, 5.9 + 2 * b, 1.7 + b, 5.9 + 2 * b, "s")          # one closed block for a hand
    # legs
    k.face("legs", 0, -1, -2.28 - b * 0.6, -1.8, 0.8, 1.8, 4.2, "p")
    k.box("legs", -1.1, 1.3, -3 - b, 2.2, 1.6, 0.5, "s")
    k.box("legs", -0.7, 3.2, -2.95 - b, 1.4, 0.3, 0.4, "g")
    k.box("legs", -1.1, 4.5, -3.6 - b, 2.2, 1.7, 0.6, "s")
    k.box("legs", -0.5, 4.9, -3.85 - b, 1, 0.8, 0.4, "a")
    k.box("legs", -2.9 - b, 4.7, -0.9, 0.7, 1.6, 1.8, "s")
    k.box("legs", -1.5, 1.4, 2.4 + b * 0.6, 3, 2.4, 0.6, "p")
    k.box("legs", -0.35, 1.6, 2.8 + b, 0.7, 6, 0.6, "a")
    for i in range(3):
        k.box("legs", -1.7 + 0.1 * i, 6.7 + 0.95 * i, -2.8 - b - 0.08 * i, 1.05, 0.72, 0.7, "sps"[i])
        k.box("legs", 0.65 - 0.1 * i, 6.7 + 0.95 * i, -2.8 - b - 0.08 * i, 1.05, 0.72, 0.7, "sps"[i])
    k.face("legs", 0, -1, -2.5 - b, -1.7, 7, 1.7, 10.4, "p")
    k.box("legs", -1.2, 7.4, 3.4 + b, 2.4, 1.2, 0.5, "s")
    k.box("legs", -0.8, 9, 3.4 + b, 1.6, 0.4, 0.4, "g")
    k.box("legs", -1.8, 10.9, -3.7 - b, 3.6, 0.7, 0.6, "s")
    k.box("legs", -1.3, 10.9, 2.6 + b, 2.6, 1.3, 1.1, "p")
    theme(k, name, b, back)
    return k.done(190)


def theme(k, name, b, back):
    """What only this suit has."""
    if name == "anvil":                               # a furnace grate, tie rods and heavy bolts
        for x in (-2.4, -0.8, 0.8):
            k.box("head", x, -9.95, -4.9, 1.6, 0.4, 1.2, "a")
        for y in (1.2, 4.6):
            k.box("body", 4.2, y, -2.9, 1.1, 1.1, 1.1, "a", True)
        k.box("body", 2.5, 1, 7.7, 1.2, 7.4, 1, "d", True)
        k.box("body", 2.3, 0.2, 7.5, 1.6, 1, 1.4, "a", True)
        k.box("arms", -3.6, -2.4, -1.2, 1.4, 1.4, 2.4, "a")
    elif name == "kestrel":                           # feathers on the fins, the arms and the back
        for i in range(4):
            k.box("body", 2.2 + 1.05 * i, 1.2 + 0.7 * i, 3.4, 0.9, 7.2 - 0.6 * i, 0.4, "psap"[i], True)
        for i in range(3):
            k.box("arms", -3.5 - 0.15 * i, 7 + 1.1 * i, 0.6 + 0.7 * i, 0.5, 2.4, 2.2, "sap"[i])
            k.box("head", 4.9, -6.8 + 0.8 * i, 2 + 0.9 * i, 0.45, 0.6, 4 - 0.5 * i, "asp"[i], True)
        k.box("head", -0.3, -11.6, 0.5, 0.6, 1.4, 5, "s")
    elif name == "vanguard":                          # an officer's collar, crest and rank bars
        k.box("body", 3, -1.8, -2.6, 1.7, 1.6, 5.6, "s", True)
        k.box("head", -0.5, -10.2, -3.4, 1, 1, 6.6, "s")
        for i in range(3):
            k.box("arms", -3.05, 0.1 + 0.75 * i, -1.4, 0.4, 0.4, 2.8, "a")
        k.box("body", 1.5, 1.6, 4.2, 1.5, 4.6, 0.5, "p", True)
    elif name == "courier":                           # a strap across, a satchel, a roll and an aerial
        k.box("body", 3.1, -0.6, -4, 0.9, 10.6, 0.5, "s", True)
        k.box("body", 2.9, 5.6, -4.3, 1.3, 1, 0.5, "a", True)
        k.box("body", 3.6, 8, -2.4, 2, 3.4, 4.8, "p")
        k.box("body", 3.4, 7.7, -2.7, 2.4, 1.6, 5.4, "s")
        k.box("body", 5.6, 9, -0.5, 0.4, 0.8, 1, "g")
        k.box("body", -4, -0.6, 3, 8, 1.8, 1.8, "s")
        for x in (-2.6, 1.8):
            k.box("body", x, -0.8, 2.8, 0.8, 2.2, 2.2, "a")
        k.box("head", 5.1, -10.5, 0.4, 0.35, 6, 0.35, "d")
        k.box("head", 5, -11, 0.3, 0.55, 0.6, 0.55, "g")
    elif name == "swarm":                             # racks full of warheads on the shoulders, hexes down the arms
        for y in (-3.3, -2.1):
            for z in (-2.2, -0.7, 0.8):
                k.box("arms", -1.7, y, z, 2.6, 1, 1.2, "d")
                k.box("arms", -2, y + 0.2, z + 0.25, 0.5, 0.6, 0.7, "a")
        for i in range(3):
            k.box("arms", -4.3, 4.4 + 1.6 * i, -0.5, 0.5, 1.1, 1, "g")
        k.box("body", 3.8, 0.4, 3.5, 1.4, 8, 0.5, "a", True)
    elif name == "colossus":                          # hydraulics, a towing hook and warning blocks
        for z in (-3.9, 2.9):
            k.box("arms", -1.2, 4, z, 1, 6, 1, "s")
            k.box("arms", -1.5, 5.6, z - 0.3, 1.6, 2, 1.6, "d")
        k.box("body", 3.5, 1, -4.4, 1.6, 4, 1, "s", True)
        for i in range(3):
            k.box("body", 3.7, 1.3 + 1.25 * i, -4.7, 1.2, 0.6, 0.5, "d", True)
        k.box("legs", -3.7, 1.4, -1.4, 0.7, 4.4, 2.8, "s")
        k.box("body", 1.6, 1, 8, 1.8, 7.4, 1.2, "s", True)
        k.box("head", -3.2, -10.7, -2.2, 6.4, 0.9, 5.4, "p")
    elif name == "warden":                            # belts of shells, a sight and kit
        for i in range(7):
            k.box("body", 2.75, 0.5 + 1.3 * i, -4, 1.6, 0.75, 0.6, "sa"[i % 2], True)
            k.box("body", 2.4, 0.6 + 1.3 * i, -3.95, 0.4, 0.55, 0.45, "d", True)
        k.box("body", 1.2, 9.4, -3.7, 1.4, 1.8, 0.8, "d", True)
        k.box("arms", -2.1, -4.7, -5.4, 2, 2, 0.8, "a")
        k.box("arms", -3.2, 6.6, -2.9, 0.9, 1.2, 5.6, "d")
        k.box("body", -2.6, 1.6, 7.6, 5.2, 2, 0.9, "p")
        k.box("body", -2.2, 4.4, 7.6, 4.4, 2.6, 0.9, "d")
    elif name == "manta":                             # gills, a tail and lights along the wings
        for i in range(4):
            k.box("body", 3 + 1.4 * i, 2 + 0.5 * i, 3.5, 1, 4 - 0.2 * i, 0.4, "sa"[i % 2], True)
            k.box("body", 3.3 + 1.4 * i, 5.7 + 0.35 * i, 3.85, 0.4, 0.5, 0.25, "g", True)
        for i in range(3):
            k.box("head", 5.2, -3.7 + 0.9 * i, -2.6 + 0.4 * i, 0.5, 0.45, 3.6, "g" if i == 1 else "s", True)
            k.box("body", -0.5 + 0.08 * i, 9 + 2 * i, 3.2 + 0.7 * i, 1 - 0.16 * i, 2.2, 0.8, "pa"[i % 2])
        k.box("head", -0.35, -11.1, 0, 0.7, 1, 5.4, "a")
    elif name == "wraith":                            # a second cloth over the hood, charms and tatters
        k.box("head", -5.3, -9.7, -4.4, 10.6, 0.9, 2.2, "p")
        k.box("head", 4.7, -8.6, -4.4, 0.9, 7.6, 1.6, "p", True)
        k.box("head", -4.4, -8.6, 5, 8.8, 8.4, 0.7, "p")
        k.box("head", -2.4, -4, 5.5, 4.8, 5, 0.5, "s")
        for i in range(5):
            k.box("body", -4.2 + 1.8 * i, 9 - i % 2, 3.4, 1.2, 5.5 + 1.8 * (i * 7 % 3), 0.3, "sdp"[i % 3])
        k.box("body", 1.6, 9.6, -3.7, 0.5, 3.2, 0.4, "a", True)
        k.box("body", 1.5, 12.6, -3.8, 0.7, 0.7, 0.6, "g", True)
        k.box("arms", -2.9, 8, 0.4, 0.5, 4.6, 2.4, "s")
    elif name == "lifeline":                          # crosses, vials and rolled dressings
        for x, y, w, h in ((-1.9, 4.6, 3.8, 1.2), (-0.6, 3.3, 1.2, 3.8)):
            k.box("body", x, y, 7.3, w, h, 0.5, "a")
        k.box("arms", -3.05, -0.3, -0.35, 0.4, 2.1, 0.7, "a")
        k.box("arms", -3.05, 0.4, -1.05, 0.4, 0.7, 2.1, "a")
        for i in range(4):
            k.box("body", 1.7 + 0.75 * i, 9.2, -3.7, 0.5, 1.7, 0.6, "gsga"[i], True)
        k.box("body", -4.6, 9.2, 5.2, 9.2, 1.5, 1.2, "p")
        k.box("legs", -3.1, 2, -1.3, 0.8, 2.6, 2.6, "s")
        k.box("legs", -3.35, 2.8, -0.3, 0.4, 1, 0.6, "a")
    elif name == "courser":                           # speed fins swept back everywhere
        for i in range(3):
            k.box("arms", -2.9 - 0.2 * i, 6.6 + 1.3 * i, 1.2, 0.5, 0.7, 3 + 0.5 * i, "as"[i % 2], turn=(-18, 0, 0))
            k.box("legs", -2.9, 7 + 1.2 * i, 0.8, 0.5, 0.7, 3.2, "sa"[i % 2], turn=(-20, 0, 0))
            k.box("head", 4.8, -7 + 1.5 * i, 1.4, 0.45, 0.6, 5 - i, "a" if i == 1 else "s", True, (-8, 0, 0))
        k.box("body", 3, 0.6, 2.8, 0.6, 6.4, 3.8, "a", True, (14, 0, 0))
        k.box("body", 1.5, 0, -4, 0.5, 3.4, 0.5, "g", True)
    elif name == "cinder":                            # chimneys that glow, a grate over the belly, coal on the shoulders
        for i in (-1, 0, 1):
            k.box("head", i * 2.3 - 0.45, -11.35 + abs(i) * 0.6, 0.75, 0.9, 0.5, 0.9, "g")
            k.box("head", i * 2.3 - 0.95, -10.2 + abs(i) * 0.6, 0.25, 1.9, 0.5, 1.9, "s")
        for i in range(4):
            k.box("body", -1.7 + 1.0 * i, 5.8, -3.9, 0.5, 3.6, 0.5, "d")
        k.box("body", -1.6, 6.2, -3.55, 3.2, 2.8, 0.3, "g")
        for i in range(3):
            k.box("body", 4.3, 1 + 1.4 * i, 4.2, 1, 0.7, 2.4, "sd"[i % 2], True)
            k.box("arms", -2.8 + 1.3 * i, -5.8, -1.2 + 0.6 * (i % 2), 0.9, 1.1, 0.9, "d")
        k.box("arms", -2.4, -5.05, -1.8, 3.6, 0.3, 3.6, "g")
    elif name == "quarry":                            # tracks on the boots, a pick, a rope and a second lamp
        for i in range(5):
            k.box("legs", -2.7, 11.5, -3.4 + 1.4 * i, 5, 1, 0.9, "d")
        k.box("body", -4.6, 4, 6.2, 9.6, 0.9, 0.9, "s", turn=(0, 0, 40))
        k.box("body", 1.6, 0, 6.1, 4.4, 0.8, 1.1, "a", turn=(0, 0, 40))
        k.box("body", -5.9, 8.8, -1.5, 0.6, 2.6, 3, "s")
        k.box("body", -6.2, 9.5, -0.7, 0.5, 1.2, 1.4, "a")
        k.box("head", -6.2, -9.6, -4.4, 1.9, 2, 2.2, "d")
        k.box("head", -5.9, -9.2, -4.8, 1.2, 1.2, 0.5, "g")
        k.box("head", -4.4, -8.4, -4.7, 8.8, 0.7, 9.2, "a")
        for i in range(3):
            k.box("body", 3 - 0.2 * i, 0.4 + 1.5 * i, -4, 0.6, 1.1, 0.5, "a", True)


# ---- the woven three: plates in tiers over a painted body ----

def nano(name):
    k = Kit(("panel",))
    B = k.box
    cut = {"nova": 0, "tempest": 1, "umbra": 2}[name]
    lean = (0, 0, 0) if cut != 1 else (-14, 0, 0)
    # helmet
    if cut == 0:
        B("head", -4.2, -9.1, -5.7, 8.4, 1.2, 1.2, "p"); B("head", -1.2, -9.7, -6, 2.4, 1.8, 1, "s"); B("head", -0.5, -9.2, -6.15, 1, 0.8, 0.3, "g")
        B("head", 3.4, -4.4, -5.7, 1.5, 3, 1.2, "s", True); B("head", 1.8, -1.8, -5.8, 2.6, 1.6, 1.1, "p", True); B("head", -1.1, -1.4, -6, 2.2, 1.4, 1.1, "s")
        B("head", 4.5, -8, -4, 0.8, 1.4, 8.4, "p", True); B("head", 5, -5.4, -1.2, 0.8, 2.8, 2.6, "p", True); B("head", 5.6, -4.8, -0.6, 0.35, 1.6, 1.4, "g", True)
        B("head", 4.5, -1.9, -3, 0.7, 1.5, 7, "s", True)
        for z in (-3.4, 0.2):
            B("head", -1, -9.5, z, 2, 0.9, 3.2, "s"); B("head", 1.4, -9.3, z, 2.8, 0.7, 3.2, "p", True)
        for y in (-7.8, -5.8, -3.8):
            B("head", 0.9, y, 4.3, 3, 1.6, 0.8, "p", True); B("head", -0.6, y + 0.2, 4.3, 1.2, 1.2, 1, "g" if y == -5.8 else "s")
    elif cut == 1:
        for i in range(3):
            B("head", 4.4, -7.6 + 2.2 * i, -3 + i, 0.8, 1.3, 9 - i, "psp"[i], True, lean); B("head", 5, -7.2 + 2.2 * i, 1 + i, 0.4, 0.5, 5, "ag"[i % 2], True, lean)
        B("head", -3.9, -9, -5.6, 7.8, 0.9, 1.2, "s"); B("head", 1.4, -9.3, -4.6, 1, 0.9, 9.6, "p", True); B("head", 3.2, -9, -4, 1, 0.7, 8.6, "s", True)
        B("head", 3.5, -3.4, -5.6, 1.4, 2.8, 1.2, "p", True); B("head", -1.6, -1.5, -5.8, 3.2, 1.5, 1.1, "p"); B("head", -0.9, -0.9, -6, 1.8, 0.35, 0.4, "g")
        for y in (-7.4, -5, -2.6):
            B("head", 0.7, y, 4.2, 3.2, 1.9, 1, "p", True, (12, 0, 0)); B("head", -0.5, y + 0.4, 4.4, 1, 1.4, 1, "a")
    else:
        B("head", -5.2, -10, -6, 10.4, 0.9, 2.4, "s"); B("head", -3.8, -10.4, -4, 7.6, 0.8, 8.4, "p"); B("head", 5, -8.6, -6, 1.1, 8, 1.4, "s", True)
        B("head", 5.4, -7, -4.2, 0.6, 7.6, 3.4, "p", True); B("head", 5.2, -6, -0.6, 0.6, 7, 4.4, "s", True)
        B("head", -4.4, -8.6, 5, 8.8, 4, 0.7, "p"); B("head", -3.8, -5, 5.3, 7.6, 3.6, 0.7, "s"); B("head", -3, -1.8, 5.5, 6, 3, 0.6, "p")
        B("head", 2.4, -1.4, -5.7, 2.4, 1.8, 1, "p", True); B("head", -0.4, -10.8, -4.6, 0.8, 0.6, 1.4, "g"); B("head", 5.95, -4.8, -3, 0.2, 0.8, 0.8, "g", True)
    # body
    B("body", 1.3, -0.4, -3.4, 2.8, 1.1, 1.2, "p", True)
    for i in range(2):
        B("body", 2.8, 1 + 2.1 * i, -3.7 + 0.1 * i, 1.6, 1.8, 1.1, "sp"[i], True); B("body", 3.2, 1.4 + 2.1 * i, -3.95 + 0.1 * i, 0.9, 0.5, 0.4, "ga"[i], True)
    for i in range(3):
        y, w = 6.3 + 1.3 * i, 3 - 0.3 * i
        if cut == 1:
            B("body", 0.9, y, -3.4, w, 0.95, 0.9, "ps"[i % 2], True, (0, 0, 14))
        elif cut == 2:
            for j in range(2):
                B("body", 0.3 + 1.6 * j + 0.4 * (i % 2), y, -3.3 - 0.15 * (i % 2), 1.4, 1.25, 0.8, "ps"[(i + j) % 2], True)
        else:
            B("body", 0.9, y, -3.4, w, 1, 0.9, "p", True); B("body", 1.4, y + 1, -3.05, w - 0.9, 0.3, 0.6, "g", True)
        B("body", -0.6, y - 0.1, -3.7, 1.2, 1.1, 1, "s" if cut != 2 else "d")
    for y, h in ((1.2, 2.6), (4.2, 1.9), (6.5, 1.4), (8.2, 1.3)):
        B("body", 3.8, y, -1.8, 0.75, h, 3.6, "ps"[int(y) % 2], True)
    B("body", -4.3, 10.4, -3.2, 8.6, 1.1, 6.4, "p"); B("body", -1.1, 10, -3.7, 2.2, 1.9, 1.1, "s"); B("body", -0.45, 10.5, -3.9, 0.9, 0.9, 0.4, "g")
    B("body", 3.7, 9.9, -1.4, 1.2, 2.2, 2.8, "s", True); B("body", 1.8, 10.6, -3.45, 1.5, 0.7, 0.5, "a" if cut else "s", True)
    if cut == 0:                                      # a square pack with four nozzles
        B("body", -3, 0.8, 3.4, 6, 5.4, 1.4, "p"); B("body", -2.2, 1.6, 4.6, 4.4, 2.6, 0.7, "s"); B("body", -1.4, 2.3, 5.1, 2.8, 0.5, 0.4, "g"); B("body", -1.4, 3.2, 5.1, 2.8, 0.5, 0.4, "g")
        for x in (0.6, 2):
            B("body", x, 6, 3.4, 1, 1.4, 1.2, "s", True); B("body", x + 0.2, 7.3, 3.6, 0.6, 0.5, 0.8, "g", True)
    elif cut == 1:                                    # four blades down the back
        for i in range(4):
            B("body", 0.8 + 0.9 * i, 0.8 + 0.8 * i, 2.6, 0.55, 7 - i, 3.2 - 0.5 * i, "spas"[i], True, (12, 0, 0))
        B("body", -0.2, 1.4, 4.1, 0.4, 6, 0.4, "g")
    else:                                             # a short cape in shingles over the tails
        for i in range(4):
            for j in range(2 + i % 2):
                n = 2 + i % 2
                B("body", -4.2 + 8.4 * j / n + 0.1, 0.4 + 2.5 * i, 2.7 + 0.25 * i, 8.4 / n - 0.2, 2.9, 0.5, "ps"[(i + j) % 2])
        B("body", -0.4, 1.4, 3.2, 0.8, 0.8, 0.6, "g")
    # arms
    if cut == 0:
        B("arms", -3.5, -1.7, -2.1, 3.2, 0.9, 4.2, "p"); B("arms", -3.5, 0.9, -2.7, 3.2, 1.2, 5.4, "p"); B("arms", -3.3, -0.4, -0.7, 0.8, 0.8, 1.4, "g"); B("arms", -2.4, -0.5, -3, 2.8, 1.2, 0.6, "a")
    elif cut == 1:
        for i in range(3):
            B("arms", -3.3 + 0.2 * i, -1 + 1.4 * i, -2.4, 1, 1.1, 7 - i, "psa"[i], turn=(-16, 0, 0))
        B("arms", -2.4, -0.8, -2.95, 4, 2, 0.8, "p"); B("arms", -1.6, -0.2, -3.2, 1.6, 0.4, 0.4, "g")
    else:
        for i in range(3):
            B("arms", -3.2 + 0.15 * i, -0.6 + 1.3 * i, -2.8 + 0.1 * i, 4.4 - 0.3 * i, 1.5, 5.6 - 0.2 * i, "psp"[i])
        B("arms", -3.35, 0, -0.4, 0.4, 0.7, 0.8, "g")
    for z in (-3, 2.2):
        B("arms", -1.8, 3.5, z, 1.6, 1.6, 0.8, "s"); B("arms", 0.1, 3.5, z, 1.6, 1.6, 0.8, "p")
    B("arms", -1, 5.3, 2.3, 2, 1.4, 1, "p"); B("arms", -0.4, 5.7, 3.1, 0.8, 0.6, 0.4, "g")
    for i, (y, h) in enumerate(((6.9, 1.2), (8.4, 1.1), (9.8, 1))):
        B("arms", -2.95 - (0.12 if i == 1 else 0), y, -2.9 - (0.1 if i == 1 else 0), 5.4, h, 5.8 + (0.2 if i == 1 else 0), "psp"[i])
        if i < 2:
            B("arms", -2.75, y + h, -2.7, 5.2, 0.3, 5.4, "g" if cut < 2 else "d")
    B("arms", -3.8, 7.2, -0.7, 0.7, 3, 1.4, "s", turn=lean); B("arms", -1, 7.2, -3.35, 2, 1.8, 0.6, "a" if cut == 1 else "p")
    B("arms", -3, 10.9, -3, 5.6, 1.4, 6, "s")
    B("arms", -0.9, 12, -0.9, 1.8, 0.5, 1.8, "g")
    # legs
    B("legs", -1.8, 0.8, -3, 1.6, 2, 0.9, "s"); B("legs", 0, 0.8, -3, 1.7, 2, 0.9, "p"); B("legs", -1.7, 3, -3.1, 3.3, 0.9, 0.9, "p")
    B("legs", -2.9, 0.6, -2, 0.85, 1.5, 4, "p"); B("legs", -2.9, 2.3, -1.7, 0.85, 1.5, 3.4, "s"); B("legs", -3.05, 1.1, -0.4, 0.4, 0.5, 0.8, "g")
    B("legs", -1.7, 0.8, 2.1, 3.3, 1.4, 0.9, "p"); B("legs", -1.7, 2.4, 2.1, 3.3, 1.3, 0.9, "s")
    B("legs", -1.6, 4.3, -3.4, 3.1, 1.7, 1.2, "s"); B("legs", -0.8, 4.6, -3.7, 1.5, 1.1, 0.6, "a" if cut else "p"); B("legs", -2.9, 4.5, -0.8, 0.8, 1.3, 1.6, "s")
    for i in range(3):
        if cut == 1:
            B("legs", -1.7, 6.5 + 1.2 * i, -3.3, 3.3, 0.85, 1, "psp"[i], turn=(0, 0, 12)); B("legs", -2.9, 6.6 + 1.2 * i, -0.6, 0.5, 0.8, 3.6, "sas"[i], turn=(-16, 0, 0))
        else:
            B("legs", -1.8 + 0.1 * i, 6.4 + 1.2 * i, -3.1 - 0.05 * i, 3.5 - 0.2 * i, 1, 1, "psp"[i] if cut else "p")
    if cut != 1:
        B("legs", -0.45, 6.4, -3.5, 0.9, 3.4, 0.8, "s"); B("legs", -2.9, 6.5, -1.9, 0.85, 3, 3.8, "p"); B("legs", -3.15, 7.1, -0.8, 0.5, 1.8, 1.6, "s")
    B("legs", -1.7, 6.3, 2, 3.3, 1.5, 1.3, "p"); B("legs", -1, 7.8, 2, 1.9, 0.4, 1, "g"); B("legs", -1.4, 8.2, 2, 2.7, 1.3, 1.1, "s")
    B("legs", -2.7, 10.1, -2.95, 4.5, 1.1, 5.8, "p"); B("legs", -1.6, 10.7, -3.8, 3.2, 1.4, 1.3, "s"); B("legs", -1, 12.1, -1.2, 1.9, 0.45, 2.4, "g")
    return k.done(190)


# ---- the designed ones: every plate they already have is worked, and bare armour filled in ----

MOTIFS = {"Meridian": ("stripe", "panel", "frame"), "Tinpot": ("rivet", "vent", "rivet"), "Carryall": ("seam", "frame", "seam", "panel"),
          "Overbright": ("tile", "stripe"), "Armiger": ("rib", "scale", "rib"), "Halyard": ("seam", "stripe", "rib"),
          "Lanternmoth": ("scale", "scale", "frame"), "Duskglass": ("tile", "seam", "stripe"), "Broadside": ("rivet", "vent", "panel", "frame"),
          "Swiftlet": ("stripe", "scale", "rib"), "Farside": ("frame", "panel", "vent"), "Patchwork": ("tile", "rivet", "seam", "vent", "panel"),
          "Monolith": ("tile", "tile", "rib"), "Vesper": ("flush", "flush", "louvre"), "Harrow": ("flush", "louvre", "flush", "rivet"),
          "Halcyon": ("flush", "louvre", "flush"), "Requiem": ("flush", "flush", "louvre"),
          "Cardinal": ("flush", "flush", "louvre"), "Vermeil": ("flush", "louvre", "flush"), "Sunder": ("flush", "flush", "rivet")}
BULK = {"lean": 0.06, "slim": 0.14, "standard": 0.42, "heavy": 0.95}


def designed(b):
    g = BULK.get(b.get("frame"), 0.42)
    thin = min(g, 0.6)
    shell = {"head": (-4, -8, -4, 4, 0, 4, 0.55), "body": (-4, 0, -2, 4, 12, 2, 0.2 + g), "arms": (-2, 0, -2, 2, 12, 2, 0.2 + thin), "legs": (-2, 0, -2, 2, 12, 2, 0.16 + thin * 0.8)}
    has = []
    for p in b.get("parts", []):
        has.append([p["on"], *p["box"], str(p.get("paint") or "p")[:1], *p.get("turn", (0, 0, 0)), bool(p.get("mirror"))])
    k = Kit(MOTIFS[b["name"]], has)

    def part(on):
        return "arms" if "arm" in on else "legs" if "leg" in on else on

    for p in has:
        on = part(p[0])
        if on not in shell or p[7] == "g":
            continue
        s, (x, y, z, w, h, d) = shell[on], p[1:7]
        mid, half = (x + w / 2, y + h / 2, z + d / 2), (w / 2, h / 2, d / 2)
        sides = []
        for axis in range(3):
            c, r = (s[axis] + s[axis + 3]) / 2, (s[axis + 3] - s[axis]) / 2 + s[6]
            for sign in (-1, 1):
                if on == "head" and axis == 2 and sign < 0 and abs(mid[0]) - half[0] < 3.2 and -7.4 < mid[1] < -0.8:
                    continue                           # the mask is a face, not a panel
                if on == "body" and axis == 2 and sign < 0 and mid[1] < 0:
                    continue                           # nor is the mouth of a gun
                out = (mid[axis] + sign * half[axis] - c) * sign - r         # how far this side clears the body
                area = np.prod([2 * half[i] for i in range(3) if i != axis])
                if out > 0.15 and area > 2 and not (axis == 1 and sign > 0):
                    sides.append((area * (0.5 + min(out, 1.5)) * (0.55 if axis == 1 else 1), axis, sign))
        for _, axis, sign in sorted(sides, reverse=True)[:2]:
            at = mid[axis] + sign * half[axis]
            u, v = {0: (2, 1), 1: (0, 2), 2: (0, 1)}[axis]
            k.face(p[0], axis, sign, at, mid[u] - half[u], mid[v] - half[v], mid[u] + half[u], mid[v] + half[v], p[7], p[11], (mid, half, tuple(p[8:11])))

    # what no plate covers yet
    paint = b.get("shell") or {}
    fx, bz, ax, lx = shell["body"][6], 2 + shell["body"][6], 2 + shell["arms"][6], 2 + shell["legs"][6]
    look = lambda name: str(paint.get(name) or "p")[:1].replace("g", "d")
    bare = [("head", 0, 1, 4.55, -3.2, -7, 3.2, -4.4, "head", True), ("head", 0, 1, 4.55, -3.2, -3.8, 3.2, -0.8, "head", True), ("head", 2, 1, 4.55, 0.3, -7.2, 3.8, -4, "head", True),
            ("head", 2, 1, 4.55, 0.3, -3.6, 3.8, -0.8, "head", True), ("head", 1, -1, -8.55, 0.4, -3.4, 3.8, 0, "head", True), ("head", 1, -1, -8.55, 0.4, 0.4, 3.8, 3.8, "head", True),
            ("body", 2, -1, -bz, 2.1, 0.6, 4, 4.6, "body", True), ("body", 2, -1, -bz, 0.3, 6, 3.7, 7.6, "body", True), ("body", 2, -1, -bz, 0.3, 7.9, 3.5, 9.4, "body", True),
            ("body", 2, 1, bz, 0.3, 0.5, 3.8, 4, "body", True), ("body", 2, 1, bz, 0.3, 4.4, 3.8, 8.6, "body", True), ("body", 2, -1, -bz - 0.08, 1.2, 10, 3.9, 11.9, "waist", True),
            ("body", 2, 1, bz + 0.08, 0.3, 10, 3.9, 11.9, "waist", True)]
    for on, r, one, foot in (("arms", ax, "arms", "arms"), ("legs", lx, "legs", "boots")):
        far = r + (0.2 if on == "legs" else 0)
        for z0, y1, y2, name, at in ((-1.7, 0.6, 4, one, r), (-1.7, 6.8, 9.9, foot, far)):
            bare += [(on, 0, -1, -at, z0, y1, -z0, y2, name, False), (on, 2, -1, -at, -1.7, y1, 1.7, y2, name, False), (on, 2, 1, at, -1.7, y1, 1.7, y2, name, False)]
    for on, axis, sign, at, u0, v0, u1, v1, name, mirror in bare:
        covered = 0
        for i in range(5):
            for j in range(5):
                u, v = u0 + (u1 - u0) * (i + 0.5) / 5, v0 + (v1 - v0) * (j + 0.5) / 5
                p = {0: (at + sign * 0.2, v, u), 1: (u, at + sign * 0.2, v), 2: (u, v, at + sign * 0.2)}[axis]
                spots = [p, (-p[0], *p[1:])]
                covered += any(part(o[0]) == on and any(all(o[1 + n] - 0.1 <= q[n] <= o[1 + n] + o[4 + n] + 0.1 for n in range(3)) for q in (spots if o[11] else spots[:1])) for o in has)
        if covered < 13:
            k.face(on, axis, sign, at, u0, v0, u1, v1, look(name), mirror)
    # hands and soles light up on all of them
    k.box("arms", -0.8, 12 + shell["arms"][6] - 0.2, -0.8, 1.6, 0.4, 1.6, "g")
    k.box("legs", -0.9, 12.3 + thin, -1.1, 1.8, 0.4, 2.2, "g")
    return k.done(230)


def everything(builtin):
    out = {n: stock(n) for n in STOCK} | {n: nano(n) for n in ("nova", "tempest", "umbra")}
    return out | {b["name"]: designed(b) for b in builtin if b["name"] in MOTIFS}


if __name__ == "__main__":
    for n, p in everything(json.load(open("src/main/resources/skyforge_suits/builtin.json"))).items():
        print(n, len(p), end="; ")
