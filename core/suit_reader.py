"""core/suit_reader.py — rebuilds the paint of a suit from the pixels of a picture.

A model only points at things: here is the helmet, here is that arm. Everything after that is
measured: each part is cut out along its own direction, laid on the matching part of the game's
body, and turned into the eight paints a suit can have. So the colours sit where the picture has
them, whatever the model believes it saw.
"""
from __future__ import annotations

import math

import numpy as np

# cells across and down for the front of each part, two to a Minecraft pixel; flanks and backs follow from it
SIZES = {"head": (16, 16), "body": (16, 24), "arm": (8, 24), "leg": (8, 24)}
DEEP = {"head": 16, "body": 8, "arm": 8, "leg": 8}

STUDY = """Look at this picture as someone who has to measure it, not describe it. Reply with one JSON object:
{"known": "the name, only if this is clearly a character or suit from a film, comic, game or brand, else empty",
"views": [one entry for each time the suit or figure is shown (a sheet may show it from several sides; most pictures have one):
 {"view": "front" | "three-quarter" | "side" | "back", "facing": "left" | "right" (only for a side view: where its face points in the picture),
  "head": box of the helmet or head WITHOUT horns, fins or crests that stick out of it,
  "torso": box from the top of the shoulders at the neck down to the hips, WITHOUT the arms, shoulder pads, cape or wings,
  "arm_left", "arm_right", "leg_left", "leg_right": limbs, left and right as they are IN THE PICTURE, each
    {"from": point at the middle of its top end, "to": point at the middle of its far end (finger tips, sole), "wide": its usual width}}],
"lights": [box of each eye, lamp or glowing part, tight round it],
"build": "slim" | "standard" | "heavy",
"sticks_out": [everything that stands out from a plain body, biggest first: {"what", "where" (head, chest, back, shoulders, forearms, waist, thighs, knees, shins, boots),
  "size" compared with the head, "points" (up, back, out...), "colour", "both_sides": true/false}],
"note": "anything else worth knowing about the shape, one sentence"}
A box is [ymin, xmin, ymax, xmax] and a point is [y, x], all from 0 to 1000 across the whole picture; "wide" is on the same scale as x.
Leave out a limb that cannot be seen. Be exact: the boxes are used to cut the parts out. JSON only."""


def _nums(v, n):
    try:
        out = [float(k) for k in v]
    except (TypeError, ValueError):
        return None
    return out if len(out) == n and all(math.isfinite(k) and -20 <= k <= 1020 for k in out) else None


def _box(v, w, h):
    """[ymin, xmin, ymax, xmax] of 1000 as left, top, right, bottom in pixels."""
    b = _nums(v, 4)
    if not b:
        return None
    y0, x0, y1, x1 = b
    x0, x1, y0, y1 = min(x0, x1) * w / 1000, max(x0, x1) * w / 1000, min(y0, y1) * h / 1000, max(y0, y1) * h / 1000
    return (x0, y0, x1, y1) if x1 - x0 >= 6 and y1 - y0 >= 6 else None


def _limb(v, w, h, head):
    """The four-cornered patch of a limb: its top left corner, the way across and the way down."""
    if not isinstance(v, dict):
        return None
    a, b = _nums(v.get("from"), 2), _nums(v.get("to"), 2)
    if not a or not b:
        return None
    a, b = np.array([a[1] * w, a[0] * h]) / 1000, np.array([b[1] * w, b[0] * h]) / 1000
    down = b - a
    long = float(np.hypot(*down))
    if long < 8:
        return None
    try:
        wide = float(v.get("wide")) * w / 1000
    except (TypeError, ValueError):
        wide = long / 3
    if not math.isfinite(wide):
        wide = long / 3
    wide = min(max(wide, long * .16, 4), long * .6, (head[2] - head[0]) * 1.3)
    side = np.array([down[1], -down[0]]) / long * wide
    return a - side / 2, side, down


def background(px):
    """True where the picture is only what is behind the figure: everything like the edge that can be reached from it."""
    h, w = px.shape[:2]
    k = max(1, max(h, w) // 320)
    rows, cols = h // k, w // k
    small = px[:rows * k, :cols * k].reshape(rows, k, cols, k, 3).astype(float).mean((1, 3))
    edge = np.concatenate([small[0], small[-1], small[:, 0], small[:, -1]])
    # the few colours that make up most of the edge; a figure cut off by the edge is not one of them
    keys, count = np.unique((edge // 32).astype(int), axis=0, return_counts=True)
    tones = [edge[((edge // 32).astype(int) == key).all(1)].mean(0) for key, n in zip(keys, count) if n > len(edge) * .06]
    if not tones:
        return np.zeros((h, w), bool)
    start = np.min([np.abs(small - t).sum(2) for t in tones], axis=0) < 34
    out = np.zeros((rows, cols), bool)
    out[0], out[-1], out[:, 0], out[:, -1] = start[0], start[-1], start[:, 0], start[:, -1]
    # A sky or a studio wall changes slowly and a figure starts with a jump, even a blurred one: every step carries
    # the background it has seen along with it, and that follows only slowly.
    seen = small.copy()
    fresh = out.copy()
    while fresh.any():
        new = np.zeros_like(out)
        for to, frm in (((slice(1, None), slice(None)), (slice(None, -1), slice(None))), ((slice(None, -1), slice(None)), (slice(1, None), slice(None))),
                        ((slice(None), slice(1, None)), (slice(None), slice(None, -1))), ((slice(None), slice(None, -1)), (slice(None), slice(1, None)))):
            ok = fresh[frm] & ~out[to] & ~new[to] & (np.abs(small[to] - seen[frm]).sum(2) < 27)
            seen[to] = np.where(ok[..., None], seen[frm] * .85 + small[to] * .15, seen[to])
            new[to] |= ok
        out |= new
        fresh = new
    big = np.zeros((h, w), bool)
    grown = np.repeat(np.repeat(out, k, 0), k, 1)
    big[:grown.shape[0], :grown.shape[1]] = grown
    big[grown.shape[0]:], big[:, grown.shape[1]:] = big[grown.shape[0] - 1], big[:, grown.shape[1] - 1:grown.shape[1]]
    return big


def _cut(px, behind, glow, corner, across, down, cols, rows):
    """A part laid flat: its colour in each cell (nan where only background shows) and how much of the cell is lit."""
    n = 6
    u = (np.arange(cols * n) + .5) / (cols * n)
    v = (np.arange(rows * n) + .5) / (rows * n)
    h, w = px.shape[:2]
    xs = np.clip((corner[0] + across[0] * u[None] + down[0] * v[:, None]).astype(int), 0, w - 1)
    ys = np.clip((corner[1] + across[1] * u[None] + down[1] * v[:, None]).astype(int), 0, h - 1)

    def cells(a):
        return a.reshape(rows, n, cols, n, *a.shape[2:]).swapaxes(1, 2).reshape(rows, cols, n * n, *a.shape[2:])

    colour, away, lit = cells(px[ys, xs].astype(float)), cells(behind[ys, xs]), cells(glow[ys, xs])
    out = np.full((rows, cols, 3), np.nan)
    for r in range(rows):
        for c in range(cols):
            on = colour[r, c][~away[r, c]]
            if len(on) >= n * n * .4:
                # the pixel nearest the middle of the cell's colours, never a mixture of two
                out[r, c] = on[np.abs(on - np.median(on, 0)).sum(1).argmin()]
    return _filled(out), lit.mean(2)


def _filled(g):
    """Holes take the nearest colour in their row, and empty rows the nearest row."""
    g = g.copy()
    some = ~np.isnan(g[..., 0])
    if not some.any():
        return None
    for r in np.flatnonzero(some.any(1)):
        have = np.flatnonzero(some[r])
        for c in np.flatnonzero(~some[r]):
            g[r, c] = g[r, have[np.abs(have - c).argmin()]]
    rows = np.flatnonzero(some.any(1))
    for r in np.flatnonzero(~some.any(1)):
        g[r] = g[rows[np.abs(rows - r).argmin()]]
    return g


def _tones(pixels, most=7):
    """The few colours that stand for all of these, biggest first."""
    p = pixels.astype(float)
    centres = [np.median(p, 0)]
    far = ((p - centres[0]) ** 2).sum(1)
    while len(centres) < most and far.max() > 28 ** 2:
        # the biggest crowd that is badly served, not the single oddest pixel
        weight = np.where(far > 28 ** 2, far, 0)
        pick = p[np.argsort(weight)[-max(1, len(p) // 60):]]
        centres.append(np.median(pick, 0))
        far = np.minimum(far, ((p - centres[-1]) ** 2).sum(1))
    c = np.array(centres)
    for _ in range(12):
        near = ((p[:, None] - c[None]) ** 2).sum(2).argmin(1)
        c = np.array([np.median(p[near == i], 0) if (near == i).any() else c[i] for i in range(len(c))])
    keep: list = []
    near = ((p[:, None] - c[None]) ** 2).sum(2).argmin(1)
    for i in np.argsort(-np.bincount(near, minlength=len(c))):
        if (near == i).any() and all(np.abs(c[i] - k).sum() > 30 for k in keep):
            keep.append(c[i])
    return np.array(keep)


def _hex(c):
    return "#%02X%02X%02X" % tuple(int(max(0, min(255, round(float(k))))) for k in c)


def _sane(head, torso):
    """Do these two belong to one upright figure?"""
    hw, hh, tw, th = head[2] - head[0], head[3] - head[1], torso[2] - torso[0], torso[3] - torso[1]
    return ((head[1] + head[3]) < (torso[1] + torso[3]) and head[0] < torso[2] and torso[0] < head[2]
            and .3 < hw / hh < 3 and .3 < tw / hw < 5 and .4 < th / hh < 6)


def read(picture, notes: dict) -> dict | None:
    """The skin, colours and build of the suit in a picture, or None when the pointers make no sense."""
    px = np.asarray(picture.convert("RGB"))
    h, w = px.shape[:2]
    views = {}
    for v in notes.get("views") or [] if isinstance(notes.get("views"), list) else []:
        if not isinstance(v, dict):
            continue
        head, torso = _box(v.get("head"), w, h), _box(v.get("torso"), w, h)
        if head and torso and _sane(head, torso):
            name = str(v.get("view"))
            views.setdefault("front" if name in ("front", "three-quarter") else name, (v, head, torso))
    if "front" not in views:
        return None
    behind = background(px)
    glow = np.zeros((h, w), bool)
    for one in (notes.get("lights") or [])[:24] if isinstance(notes.get("lights"), list) else []:
        b = _box(one, w, h) if _nums(one, 4) else None
        if not b or (b[2] - b[0]) * (b[3] - b[1]) > w * h * .03:
            continue
        x0, y0, x1, y1 = (int(k) for k in b)
        patch = px[y0:y1, x0:x1].astype(float)
        bright = patch.max(2)
        # the light itself is the brightest part of what was pointed at
        core = np.median(patch[bright >= np.percentile(bright, 75)], 0)
        glow[y0:y1, x0:x1] |= (np.abs(patch - core).sum(2) < 110) & (bright > 90)

    colour, lit, places = {}, {}, {}

    def take(name, place, flip=False):
        if place is None:
            return False
        part, way = name.split("_")
        cols = DEEP[part] if way == "side" else SIZES[part][0]
        got, on = _cut(px, behind, glow, *place, cols, SIZES[part][1])
        if got is None:
            return False
        places[name] = place
        colour[name], lit[name] = (got[:, ::-1], on[:, ::-1]) if flip else (got, on)
        return True

    def square(b):
        return np.array(b[:2]), np.array([b[2] - b[0], 0.]), np.array([0., b[3] - b[1]])

    for way in ("front", "back", "side"):
        if way not in views:
            continue
        v, head, torso = views[way]
        flip = way == "side" and str(v.get("facing")) == "right"      # flanks are kept front edge first
        take("head_" + way, square(head), flip)
        take("body_" + way, square(torso), flip)
        for part in ("arm", "leg"):
            # the wearer's right is on the left of a front view and on the right of a back view
            first, second = ("left", "right") if way != "back" else ("right", "left")
            if not take(f"{part}_{way}", _limb(v.get(f"{part}_{first}"), w, h, head), flip):
                take(f"{part}_{way}", _limb(v.get(f"{part}_{second}"), w, h, head), flip or way != "side")
    if "head_front" not in colour or "body_front" not in colour:
        return None

    unlit = [colour[k][lit[k] < .3] for k in colour]
    tones = _tones(np.concatenate(unlit + [colour["head_front"][lit["head_front"] < .3]]))
    every = np.concatenate([g.reshape(-1, 3) for g in colour.values()])
    size = np.bincount(((every[:, None] - tones[None]) ** 2).sum(2).argmin(1), minlength=len(tones))
    if (size >= len(every) * .012).any():             # a tone for three stray cells is dirt
        tones = tones[size >= len(every) * .012]
    names, dark = ["p", "s", "a", "1", "2", "3", "d"], int(tones.sum(1).argmin())
    if len(tones) == 7 or tones[dark].sum() < 210 and len(tones) > 1:
        order = [i for i in range(len(tones)) if i != dark]
        letters = {i: names[n] for n, i in enumerate(order)} | {dark: "d"}
    else:
        letters = {i: names[n] for n, i in enumerate(range(len(tones)))}
    palette = {letters[i]: _hex(tones[i]) for i in letters}
    shining = np.concatenate([px[glow]]) if glow.any() else None
    if shining is not None:
        palette["g"] = _hex(np.median(shining[shining.max(1) >= np.percentile(shining.max(1), 50)], 0))

    skin = {}
    for k, grid in colour.items():
        near = ((grid[:, :, None] - tones[None, None]) ** 2).sum(3).argmin(2)
        skin[k] = ["".join("g" if lit[k][r, c] >= .3 else letters[int(near[r, c])] for c in range(grid.shape[1])) for r in range(grid.shape[0])]
    for rows in skin.values():                        # one odd cell between others is a speck of the picture
        old = list(rows)
        for r in range(1, len(old) - 1):
            for c in range(1, len(old[0]) - 1):
                round_it = [old[r - 1][c], old[r + 1][c], old[r][c - 1], old[r][c + 1]]
                if old[r][c] != "g" and old[r][c] not in round_it:
                    rows[r] = rows[r][:c] + common("".join(round_it), old[r][c]) + rows[r][c + 1:]
    _round(skin)
    v, head, torso = views["front"]
    ratio = (torso[2] - torso[0]) / (head[2] - head[0])
    build = notes.get("build") if notes.get("build") in ("slim", "heavy") else "standard"
    if str(v.get("view")) == "front":                 # measured beats guessed; a Minecraft body is as wide as its head
        build = "slim" if ratio < .9 else "heavy" if ratio > 1.7 and build == "heavy" else "standard" if build == "slim" and ratio > 1.2 else build

    def probe(part, x0, y0, x1, y1):
        """What the picture has where a plate would show, in the part's own pixels: how much is background, and the paint of the rest."""
        place = places.get(part + "_front")
        if place is None:
            return None
        left, top, _, wide, high, _ = _SHELL[part]
        corner, across, down = place
        u = ((np.linspace(x0, x1, 14) - left) / wide)[None, :, None]
        t = ((np.linspace(y0, y1, 14) - top) / high)[:, None, None]
        at = (corner + across * u + down * t).reshape(-1, 2).astype(int)
        inside = (at[:, 0] >= 0) & (at[:, 1] >= 0) & (at[:, 0] < w) & (at[:, 1] < h)
        at = at[inside]
        if len(at) < 60:
            return None                               # past the edge of the picture: nobody knows
        gone = behind[at[:, 1], at[:, 0]]
        rest = px[at[:, 1], at[:, 0]][~gone].astype(float)
        if not len(rest):
            return 1., None
        near = ((rest[:, None] - tones[None]) ** 2).sum(2).argmin(1)
        return float(gone.mean()), letters[int(np.bincount(near).argmax())]

    # with no plain background there is nothing to compare an outline with
    clear = behind.mean() > .15 and str(v.get("view")) == "front"
    return {"skin": skin, "palette": palette, "frame": build, "sides": sorted(views), "probe": probe if clear else None}


def common(text: str, other: str = "p") -> str:
    """The paint most of it has, lights aside."""
    rest = [c for c in text if c not in "g."]
    return max(sorted(set(rest)), key=rest.count) if rest else other


def _round(skin):
    """What the picture doesn't show: flanks carry on from the edge of the front, backs repeat its rows without the details."""
    for part, (cols, rows) in SIZES.items():
        front = skin.get(part + "_front")
        if not front:
            continue
        # shoulders and hands often hide an edge, so three cells decide together
        skin.setdefault(part + "_side", [common(r[:3], common(r)) * DEEP[part] for r in front])
        skin.setdefault(part + "_back", [common(r[:3] + r[-3:], common(r)) * cols for r in front])


# ---- plates: only what a body can carry ----

_SHELL = {"head": (-4, -8, -4, 8, 8, 8), "body": (-4, 0, -2, 8, 12, 4), "arm": (-2, 0, -2, 4, 12, 4), "leg": (-2, 0, -2, 4, 12, 4)}
_BIG = {"head": (12, 8, 13), "body": (14, 13, 8), "arm": (6.5, 9, 7), "leg": (5.5, 9, 7)}
_GROW = {"slim": .14, "heavy": .95}


def tidy(spec: dict, most: int = 48, probe=None) -> dict:
    """Puts right what makes a suit look broken: plates that float, are far too big, lean at odd angles, hide the mask or have
    the wrong colour for where they sit."""
    skin = spec.get("skin") if isinstance(spec.get("skin"), dict) else {}
    grow, out, seen = _GROW.get(str(spec.get("frame")), .42), [], set()
    for p in spec.get("parts") or []:
        if not isinstance(p, dict) or len(out) >= most:
            continue
        try:
            b = [float(k) for k in p.get("box") or ()]
            t = [float(k) for k in p.get("turn") or (0, 0, 0)]
        except (TypeError, ValueError):
            continue
        on = str(p.get("on") or "body").lower().replace("torso", "body").replace("helmet", "head")
        part = "arm" if "arm" in on else "leg" if "leg" in on else on
        if len(b) != 6 or len(t) != 3 or not all(map(math.isfinite, b + t)) or part not in _SHELL and not on.startswith("wing"):
            continue
        if on.startswith("wing"):
            out.append({**p, "on": on})
            continue
        lo, size = b[:3], [abs(k) for k in b[3:]]
        if min(size) < .05:
            continue
        flat = sorted(size)
        fin = flat[0] <= 1.6 and flat[2] >= 3 * flat[0]           # a thin blade may lean, a block may not
        most_turn = 40 if fin else 18
        t = [max(-most_turn, min(most_turn, round(k / 2.5) * 2.5)) if abs(k) >= 4 else 0 for k in t]
        mid = [lo[i] + size[i] / 2 for i in range(3)]
        size = [min(size[i], _BIG[part][i]) for i in range(3)]
        size = [max(.5, round(k * 4) / 4) for k in size]
        shell = _SHELL[part]
        g = .55 if part == "head" else .2 + min(grow, .6) if part != "body" else .2 + grow
        for i in range(3):                                        # nothing floats, nothing hangs far off
            low, high = shell[i] - g, shell[i] + shell[i + 3] + g
            reach = size[i] / 2
            room = 9 if fin and part in ("head", "body") else 4 if fin else 2.5 if part in ("head", "body") else 1.75
            mid[i] = max(low - reach + .4, min(high + reach - .4, mid[i]))
            mid[i] = max(low - room + reach, min(high + room - reach, mid[i])) if size[i] <= high - low + 2 * room else (low + high) / 2
        lo = [round((mid[i] - size[i] / 2) * 4) / 4 for i in range(3)]
        if all(lo[i] >= shell[i] - g and lo[i] + size[i] <= shell[i] + shell[i + 3] + g for i in range(3)):
            continue                                              # buried in the body
        if part == "body" and lo[0] < 4 and lo[0] + size[0] > -4 and lo[1] < 0 and lo[1] + size[1] < .3:
            lo[1] = 0.
        front = lo[2] < shell[2] - g
        if part == "head" and skin and front and lo[0] < 3 and lo[0] + size[0] > -3 and lo[1] < -2 and lo[1] + size[1] > -6.5:
            continue                                              # would cover the mask that was read from the picture
        mirror = bool(p.get("mirror")) and part in ("head", "body")
        if mirror and lo[0] < 0 < lo[0] + size[0]:
            mirror, lo[0], t[1], t[2] = False, -size[0] / 2, 0, 0  # one piece in the middle, not two through each other
        paint = str(p.get("paint") or "p").strip().lower()[:1]
        way = "front" if front else "back" if lo[2] + size[2] > shell[2] + shell[5] + g else "side"
        if way == "side" and part in ("head", "body") and abs(lo[0] + size[0] / 2) < 1:
            way = "front"                                         # a crest along the middle is seen from the front
        art = skin.get(f"{part}_{way}")
        if art and paint != "g":
            low, wide = (shell[2], shell[5]) if way == "side" else (shell[0], shell[3])
            at, across = (lo[2], size[2]) if way == "side" else (lo[0], size[0])
            x0, x1 = (at - low) / wide, (at + across - low) / wide
            if way == "back":
                x0, x1 = 1 - x1, 1 - x0

            def under(y):
                """The picture's own paint where the plate would lie, and how much of the plate lies there."""
                y0, y1 = (y - shell[1]) / shell[4], (y + size[1] - shell[1]) / shell[4]
                rows, cols = len(art), len(art[0])
                text = "".join(r[max(0, int(x0 * cols)):max(1, math.ceil(x1 * cols))] for r in art[max(0, round(y0 * rows)):max(1, round(y1 * rows))])
                return text, max(0, min(1, x1) - max(0, x0)) * max(0, min(1, y1) - max(0, y0)) / max(.01, (x1 - x0) * (y1 - y0))

            text, inside = under(lo[1])
            if text and inside > .35:
                real = common(text)
                if real != paint and size[1] <= 4 and way == "front":
                    # a belt or knee a little too high or low slides to where the picture has it
                    for step in (.5, -.5, 1, -1, 1.5, -1.5, 2, -2, 2.5, -2.5):
                        there, part_of = under(lo[1] + step)
                        if there and part_of > .35 and there.count(paint) > len(there) * .6:
                            lo[1] += step
                            text, real = there, paint
                            break
                share = text.count(real) / len(text)
                if way == "front" and share < (.8 if size[0] * size[1] > 20 else .55) and size[0] * size[1] > 5:
                    continue                                      # it would lie flat over details the picture has there
                if text.count(paint) < len(text) * .25:           # a crest or stripe the picture does show there keeps its colour
                    paint = real
        if probe:                                                 # the part of it that shows past the body has to be in the picture
            x0, y0, x1, y1 = lo[0], lo[1], lo[0] + size[0], lo[1] + size[1]
            left, top, right, foot = shell[0] - .5, shell[1] - .5, shell[0] + shell[3] + .5, shell[1] + shell[4] + .5
            strips = [q for q in ((x0, y0, x1, min(y1, top)), (x0, max(y0, foot), x1, y1), (x0, max(y0, top), min(x1, left), min(y1, foot)),
                                  (max(x0, right), max(y0, top), x1, min(y1, foot))) if q[2] - q[0] > .3 and q[3] - q[1] > .3]
            if part in ("arm", "leg"):                            # the inner side is hidden behind the body or the other leg
                strips = [q for q in strips if q[0] < 1.5]
            found = [(probe(part, *q), (q[2] - q[0]) * (q[3] - q[1])) for q in strips]
            found = [(f, a) for f, a in found if f]
            area = sum(a for _, a in found)
            # thin edges are within the error of the pointers
            if area > 1.5 and sum(f[0] * a for f, a in found) / area > .7 and max(min(q[2] - q[0], q[3] - q[1]) for q in strips) > .9:
                continue
            best = max(found, key=lambda k: k[1] * (1 - k[0][0]), default=None)
            if best and best[0][1] and best[0][0] < .7 and area > size[0] * size[1] * .4 and paint != "g":
                paint = best[0][1]
        key = (on, tuple(round(k) for k in lo), tuple(round(k) for k in size))
        if key in seen:
            continue
        seen.add(key)
        new = {"on": on, "box": [round(k, 2) for k in lo + size], "paint": paint}
        if any(t):
            new["turn"] = t
        if mirror:
            new["mirror"] = True
        out.append(new)
    return {**spec, "parts": out}


def likeness(spec: dict) -> float:
    """How near the suit's front is to what was read from the picture, plates and all: 1 is the same everywhere."""
    from core import suit_preview
    skin, k = spec.get("skin") or {}, 8
    img = np.asarray(suit_preview.front(spec, k)).astype(float)
    tone = {c: np.array(suit_preview._rgb(spec.get(name))) for c, name in suit_preview.PAINT.items()}
    off = []
    for part, x, y in (("head", -4, -8), ("body", -4, 0), ("arm", -8, 0), ("leg", -3.9, 12)):
        rows = skin.get(part + "_front") or []
        wide = 8 if part in ("head", "body") else 4
        high = 8 if part == "head" else 12
        for r, row in enumerate(rows):
            for c, ch in enumerate(row):
                sx, sy = int((x + (c + .5) * wide / len(row) + suit_preview.HALF) * k), int((y + (r + .5) * high / len(rows) + suit_preview.TOP) * k)
                off.append(min(1, np.abs(img[sy, sx] - tone.get(ch, 0)).sum() / 200))
    return 1 - float(np.mean(off)) if off else 0.
