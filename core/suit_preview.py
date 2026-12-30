"""core/suit_preview.py — a quick picture of a suit design, so the designer can look at its own work.

Draws the same boxes the Skyforge mod builds, flat shaded, from the front, the side and the back.
"""
from __future__ import annotations

import math

PAINT = {"p": "primary", "s": "secondary", "a": "accent", "d": "dark", "g": "glow", "1": "colour1", "2": "colour2", "3": "colour3"}
# where each limb hangs, with the mod's own offsets
HALF, TOP = 14, 18                                   # how far a drawing reaches to each side and above the shoulders
LIMBS = {"right_arm": (-6, 0, 1), "left_arm": (6, 0, -1), "right_leg": (-1.9, 12, 1), "left_leg": (1.9, 12, -1)}


def _rgb(text, other="#808080"):
    try:
        v = int(str(text).strip().lstrip("#"), 16)
    except ValueError:
        v = int(other[1:], 16)
    return (v >> 16 & 255, v >> 8 & 255, v & 255)


def _numbers(v, n):
    try:
        out = [float(k) for k in v]
        return out if len(out) == n and all(map(math.isfinite, out)) else None
    except (TypeError, ValueError):
        return None


def _turned(rx, ry, rz):
    """Rz * Ry * Rx, the order the game turns model parts in."""
    a, b, c = (math.radians(k) for k in (rx, ry, rz))
    ca, sa, cb, sb, cc, sc = math.cos(a), math.sin(a), math.cos(b), math.sin(b), math.cos(c), math.sin(c)
    return ((cc * cb, cc * sb * sa - sc * ca, cc * sb * ca + sc * sa),
            (sc * cb, sc * sb * sa + cc * ca, sc * sb * ca - cc * sa),
            (-sb, cb * sa, cb * ca))


def _faces(centre, size, turn, colour):
    m = _turned(*turn)
    w, h, d = (k / 2 for k in size)
    pts = []
    for x in (-w, w):
        for y in (-h, h):
            for z in (-d, d):
                pts.append(tuple(centre[i] + m[i][0] * x + m[i][1] * y + m[i][2] * z for i in range(3)))
    for ids, axis, sign in (((0, 1, 3, 2), 0, -1), ((4, 5, 7, 6), 0, 1), ((0, 1, 5, 4), 1, -1),
                            ((2, 3, 7, 6), 1, 1), ((0, 2, 6, 4), 2, -1), ((1, 3, 7, 5), 2, 1)):
        yield [pts[i] for i in ids], tuple(m[i][axis] * sign for i in range(3)), colour


def _solids(spec):
    colours = {k: _rgb(spec.get(v) or spec.get({"colour1": "primary", "colour2": "secondary", "colour3": "accent"}.get(v, v))) for k, v in PAINT.items()}

    def paint(word, other="p"):
        return colours.get(str(word or other).strip().lower()[:1], colours[other])

    shell = spec.get("shell") if isinstance(spec.get("shell"), dict) else {}
    grow = {"slim": .14, "heavy": .95}.get(str(spec.get("frame")), .42)
    thin = min(grow, .6)

    def box(x, y, z, w, h, d, g, c):
        return list(_faces((x + w / 2, y + h / 2, z + d / 2), (w + 2 * g, h + 2 * g, d + 2 * g), (0, 0, 0), c))

    out = box(-4, -8, -4, 8, 8, 8, .55, paint(shell.get("head"))) + box(-4, 0, -2, 8, 12, 4, .2 + grow, paint(shell.get("body")))
    out += box(-4, 9, -2, 8, 3, 4, .28 + grow, paint(shell.get("waist"), "d"))
    for side in (-1, 1):
        out += box(6 * side - 2, 0, -2, 4, 12, 4, .2 + thin, paint(shell.get("arms")))
        out += box(1.9 * side - 2, 12, -2, 4, 12, 4, .16 + thin * .8, paint(shell.get("legs")))
        out += box(1.9 * side - 2, 18, -2, 4, 6, 4, .36 + thin, paint(shell.get("boots")))
    for name, y0, high, z, flip in (("face", -8, 7, -5.1, 1), ("chest", 0, 12, -2.25 - grow, 1), ("back", 0, 12, 2.25 + grow, -1)):
        rows = [str(r) for r in spec.get(name) or [] if r] if isinstance(spec.get(name), list) else []
        for i, row in enumerate(rows):
            for k, c in enumerate(row):
                if c.lower() in colours:
                    w, h = 8 / len(row), high / len(rows)
                    x, y = (-4 + k * w) * flip, y0 + i * h
                    out.append(([(x, y, z), (x + w * flip, y, z), (x + w * flip, y + h, z), (x, y + h, z)], (0, 0, -flip), colours[c.lower()]))
    out += _painted(spec, colours, grow, thin)
    for p in spec.get("parts") or []:
        b = _numbers(p.get("box"), 6) if isinstance(p, dict) else None
        if not b:
            continue
        size = [max(.3, abs(k)) for k in b[3:]]
        mid = [b[i] + size[i] / 2 for i in range(3)]
        t = _numbers(p.get("turn"), 3) or [0, 0, 0]
        on, c = str(p.get("on") or "body").lower(), paint(p.get("paint"))
        spots = [(0, 0, 1)] + ([(0, 0, -1)] if p.get("mirror") else [])
        if on not in ("head", "body"):
            spots = [LIMBS[k] for k in LIMBS if k == on or k.endswith(on.rstrip("s")) and on in ("arms", "legs")]
        for dx, dy, side in spots:
            out += _faces((mid[0] * side + dx, mid[1] + dy, mid[2]), size, (t[0], t[1] * side, t[2] * side), c)
    return out


def _painted(spec, colours, grow, thin):
    """The skin that was read from a picture, laid on the front, back and flanks of every part."""
    skin, out = spec.get("skin") if isinstance(spec.get("skin"), dict) else {}, []
    places = [("head", 0, -8, 8, 8, 4, .55, 1), ("body", 0, 0, 8, 12, 2, .2 + grow, 1)]
    for side in (-1, 1):
        places += [("arm", 6 * side, 0, 4, 12, 2, .2 + thin, -side), ("leg", 1.9 * side, 12, 4, 12, 2, .36 + thin, -side)]
    for part, x, y, w, h, deep, g, way in places:
        g += .06
        for face in ("front", "back", "side"):
            rows = [str(r) for r in skin.get(f"{part}_{face}") or [] if r]
            for i, row in enumerate(rows):
                y0, y1 = y - g + (h + 2 * g) * i / len(rows), y - g + (h + 2 * g) * (i + 1) / len(rows)
                k = 0
                while k < len(row):
                    n = k
                    while n < len(row) and row[n] == row[k]:
                        n += 1
                    c, a, b = colours.get(row[k]), k / len(row), n / len(row)
                    k = n
                    if not c:
                        continue
                    if face == "side":
                        for s in (-1, 1):
                            z0, z1, at = (deep + g) * (2 * a - 1), (deep + g) * (2 * b - 1), x + s * (w / 2 + g)
                            out.append(([(at, y0, z0), (at, y0, z1), (at, y1, z1), (at, y1, z0)], (s, 0, 0), c))
                    else:
                        near = -1 if face == "front" else 1
                        s = way * -near                  # the left limbs are the right ones mirrored
                        x0, x1, at = x + s * (w + 2 * g) * (a - .5), x + s * (w + 2 * g) * (b - .5), near * (deep + g)
                        out.append(([(x0, y0, at), (x1, y0, at), (x1, y1, at), (x0, y1, at)], (0, 0, near), c))
    return out


def front(spec: dict, k: int = 8):
    """The front in plain colours without any shading, k picture pixels to a Minecraft one."""
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (2 * HALF * k, (TOP + 26) * k), "#8a8f98")
    draw = ImageDraw.Draw(img)
    for pts, _, c in sorted((f for f in _solids(spec) if f[1][2] < -.01), key=lambda f: -sum(p[2] for p in f[0])):
        draw.polygon([((x + HALF) * k, (y + TOP) * k) for x, y, _ in pts], fill=c)
    return img


def sheet(spec: dict, tall: int = 620):
    """Front, side and back beside each other, as a PIL picture."""
    from PIL import Image, ImageDraw
    solids, wide = _solids(spec), int(tall * .78)
    scale = tall / 46
    img = Image.new("RGB", (wide * 3, tall), "#8a8f98")
    draw = ImageDraw.Draw(img)
    # each view: which way is right on the picture, and which way is towards the viewer
    for n, (label, right, near) in enumerate((("FRONT", (1, 0, 0), (0, 0, -1)), ("SIDE", (0, 0, -1), (-1, 0, 0)), ("BACK", (-1, 0, 0), (0, 0, 1)))):
        seen = []
        for pts, normal, colour in solids:
            facing = sum(a * b for a, b in zip(normal, near))
            if facing <= .01:
                continue
            light = .5 + .42 * facing - .14 * normal[1]
            seen.append((sum(sum(a * b for a, b in zip(p, near)) for p in pts) / 4, pts, tuple(min(255, int(c * light)) for c in colour)))
        seen.sort(key=lambda f: f[0])
        for _, pts, c in seen:
            draw.polygon([(wide * (n + .5) + sum(a * b for a, b in zip(p, right)) * scale, (p[1] + 18) * scale) for p in pts],
                         fill=c, outline=tuple(int(k * .72) for k in c))
        draw.text((wide * n + 8, 6), label, fill="white")
    return img
