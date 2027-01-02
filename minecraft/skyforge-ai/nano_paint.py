"""Paints the nano suits and the Nano Reactor's icon. Colours come from Skyforge's own sheets, so every repaint keeps its palette."""
import io
import math

import numpy as np
from PIL import Image

K, SIZE, FRAMES = 4, 512, 10                       # pixels to a model unit, sheet size, pictures of the weaving
SHELLS = {"head": (0, 0, 8, 8, 8), "body": (32, 0, 8, 12, 4), "arm": (56, 0, 4, 12, 4), "leg": (72, 0, 4, 12, 4),
          "boot": (88, 0, 4, 6, 4), "waist": (104, 0, 8, 3, 4), "visor": (0, 16, 8, 7, 1)}


def png(a):
    out = io.BytesIO()
    Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA").save(out, "PNG", optimize=True)
    return out.getvalue()


def load(data):
    return np.asarray(Image.open(io.BytesIO(data)).convert("RGBA").resize((SIZE, SIZE), Image.NEAREST)).astype(float)




VISOR = {
    "nova": ("pssssssp", "sdddddds", "sggddggs", "sdgddgds", "sdddddds", "ssddddss", "pssssssp"),
    "tempest": ("ssssssss", "sddddddd", "sggddddd", "sddggddd", "sddddggd", "ssddddds", "ssssssss"),
    "apogee": ("pppppppp", "pdnddwdp", "pggddggp", "pggddggp", "pdwdnndp", "pnddddwp", "pppssppp"),
    "umbra": ("dddddddd", "dgdddddd", "ddddddgd", "dddgdddd", "dddddddd", "dgdddgdd", "dddddddd")}


APOGEE = ("ssppppss", "ppsssspp", "pppddppp", "ppddddpp", "ppddddpp", "pppddppp", "dsppppsd", "ddsppsdd", "wddssddn", "dnddddwd", "ddwdnndd", "ssssssss")
# main, second, accent, dark, light, and two for the star field: nebula and star
TONES = {"p": (158, 24, 38), "s": (224, 166, 58), "a": (246, 206, 118), "d": (17, 12, 38), "g": (14, 84, 255), "n": (74, 36, 116), "w": (226, 224, 255)}


def sky(x, y):
    """Deep space, half a pixel at a time."""
    k = (x * 73 + y * 151 + x * y * 31) % 61
    cloud = math.sin(x * 0.55 + y * 0.3) + math.sin(y * 0.7 - x * 0.2)
    return "w" if k < 3 else "n" if cloud > 0.7 or k < 8 else "d"


def orbit(part, x, y, side, m):
    """Apogee under its plates, two steps to a pixel: night sky wherever a joint lets it show, crimson where armour lies flat."""
    around = x + {0: 0, 2: 32, 1: 64}[side]
    if part == "visor":
        return VISOR["apogee"][y // 2][x // 2] if VISOR["apogee"][y // 2][x // 2] in "gps" else sky(x, y)
    if part == "waist":
        return "s" if y == 0 else "p" if y < 5 else "d"
    if part == "body" and side == 0 and m >= 5 and 3 <= y <= 11:
        return "d"                                 # the bed the core sits in
    if part == "boot" and y >= 10:
        return "d"
    return sky(around, y + {"head": 0, "body": 7, "arm": 3, "leg": 11, "boot": 23}[part])


def design(suit, part, x, y, side, w):
    """One Minecraft pixel. 'p' main, 's' second, 'a' accent, 'd' dark, 'g' light. side: 0 front, 1 back, 2 a flank."""
    m = min(x, w - 1 - x)                          # 0 at an edge
    if part == "visor":
        return VISOR[suit][y][x] if side == 0 else "p"
    if part == "head":
        return "d" if y == 7 else "s" if side == 1 and m == 3 and suit != "umbra" else "p"
    if part == "waist":
        return "d" if y == 0 else "g" if side == 0 and m == 3 and y == 1 else "s" if y == 1 else "p"
    if part == "body":
        if side == 2:
            return "d" if m == 1 and y > 2 else "p"
        if suit == "umbra":
            return "d" if m == 3 and y > 6 else "s" if (x // 2 + y // 2) % 2 else "p"
        if y < 6:
            return "s" if m > 0 and y < 5 and suit == "nova" else "p"
        k = (y + (m < 2) + (3 - m if suit == "tempest" else 0)) % 3
        return "d" if m == 3 and suit == "nova" else "g" if k == 2 and m == 1 and y == 7 else "psd"[k]
    if part == "boot":
        return "d" if y >= 4 else "s" if y == 0 else "p"
    if suit == "umbra":
        return "d" if y % 4 == 3 else "s" if m == 1 and y % 4 < 2 else "p"
    if suit == "tempest":
        k = (y + x + (4 if side == 1 else 0)) % 6
        return "s" if k < 2 else "g" if k == 2 and y in (5, 6) else "p"
    return "g" if y == 6 and m == 1 else "d" if y in (3, 10) else "s" if 4 <= y <= 8 else "p"


AURELIAN = {"p": (92, 9, 15), "s": (150, 106, 38), "a": (190, 148, 72), "d": (21, 23, 28), "g": (64, 168, 255)}


def aurelian(part, fx, fy, side):
    """Four steps to a pixel: flush crimson plate, thin dark seams, gold where the limbs are bare of it, dark metal at the joints."""
    s = abs(fx)
    seam = lambda v: abs(v) < 0.022
    if part == "visor":
        if side:
            return "p"
        band = 0.44 - 0.1 * s                        # one dark visor right across, and two thin cold slits in it
        k = (s - 0.16) / 0.7
        if 0 < k < 1 and abs(fy - band) < 0.033 * min(1, 5 * k + 0.4, 3.5 * (1 - k) + 0.3):
            return "g"
        if abs(fy - band) < 0.115 + 0.03 * (1 - s):
            return "d"
        if s < 0.05 or fy < band and abs(fy - 0.3 + 0.2 * s) < 0.02 and s < 0.5:
            return "s"                              # the ridge down the middle, forked over the brow
        if fy > 0.62 and s < 0.62 - 0.3 * (fy - 0.62):
            return "d" if (fy - 0.62) % 0.11 < 0.045 else "p"       # louvres where a mouth would be
        return "d" if abs(s - 0.8 + 0.25 * (fy - 0.55)) < 0.025 and fy > 0.55 else "p"
    if part == "head":
        return "d" if fy > 0.9 or side == 2 and seam(fy - 0.55) else "p"
    if part == "waist":
        return "d"
    if part == "body":
        if side == 0 and math.hypot(s * 4, (fy - 0.29) * 12) < 2.1 or side == 2 and fy > 0.35 and s < 0.72:
            return "d"
        cut = 0.44 - 0.1 * s
        if seam(fy - cut) or s < 0.03 and fy < cut:
            return "d"
        if fy < cut:
            return "p"
        rib = (fy - cut) % 0.13
        return "d" if rib < 0.03 or s > 0.78 else "p" if fy < 0.86 else "d"
    if part == "boot":
        return "d" if fy > 0.78 or seam(fy - 0.2) else "p"
    joint = 0.40 < fy < 0.50
    if joint:
        return "d"
    if part == "arm":
        return "d" if fy > 0.9 or seam(fy - 0.86) or 0.16 < fy < 0.4 and s > 0.5 else "p"
    return "d" if seam(fy - 0.06) or side == 2 and s < 0.12 else "p"


def grow(part, fx, fy, side):
    """When the weaving gets here, 0 to 1: outwards from the core, down the limbs, and the face last."""
    if part == "body":
        far = min(1, math.hypot(fx * 0.55, fy - 0.3) * 1.25)
        return far * 0.6 if side == 0 else 0.45 + 0.1 * abs(fx) if side == 2 else 0.6 + far * 0.4
    if part == "head":
        return 0.75 * (1 - fy)
    if part == "visor":
        return 1 - 0.45 * abs(fx)
    return fy


OWN = {"apogee": TONES, "aurelian": AURELIAN}


def paint(files, A):
    T = A + "textures/suit/"
    # Apogee is a nano suit in the mod's own list; it borrows Nova's scratches and shine map
    for name in [k for k in files if k.startswith(T + "nova")]:
        files[name.replace(T + "nova", T + "apogee")] = files[name.replace(T + "nova", T + "aurelian")] = files[name]
    for suit in ("apogee", "aurelian", "nova", "tempest", "umbra"):
        letters = np.full((SIZE, SIZE), ".", "<U1")
        when, shade = np.ones((SIZE, SIZE)), np.ones((SIZE, SIZE))
        for part, (u, v, w, h, d) in SHELLS.items():
            for y in range((v + d) * K, (v + d + h) * K):
                for x in range(u * K, (u + 2 * (w + d)) * K):
                    gx, gy = (x + 0.5) / K - u, (y + 0.5) / K - v - d
                    side, fx = (2, gx / d) if gx < d else (0, (gx - d) / w) if gx < d + w else (2, (gx - d - w) / d) if gx < 2 * d + w else (1, (gx - 2 * d - w) / w)
                    fx, fy = fx * 2 - 1, gy / h
                    px, wide = int(gx - (0 if gx < d else d if gx < d + w else d + w if gx < 2 * d + w else 2 * d + w)), d if side == 2 else w
                    if suit == "apogee":
                        tx, ty = min(int(gx * 2) % (2 * (2 * d + 2 * w)) - 2 * (0 if gx < d else d if gx < d + w else d + w if gx < 2 * d + w else 2 * d + w), 2 * wide - 1), int(gy * 2)
                        letters[y, x] = "p" if part == "visor" and side else orbit(part, tx, ty, side, min(tx, 2 * wide - 1 - tx))
                    elif suit == "aurelian":
                        letters[y, x] = aurelian(part, fx, fy, side)
                    else:
                        letters[y, x] = design(suit, part, px, int(gy), side, wide)
                    fx, fy = (px + 0.5) / wide * 2 - 1, (int(gy) + 0.5) / h
                    when[y, x] = grow(part, fx, fy, side)
                    shade[y, x] = (1.1 - 0.22 * fy) * (0.86 if px in (0, wide - 1) and wide > 1 else 1.04)
        yy, xx = np.mgrid[0:SIZE, 0:SIZE]
        grain = np.random.default_rng(len(suit) * 7 + ord(suit[0])).uniform(0.9, 1.1, (SIZE // K, SIZE // K))
        weave = np.kron(grain, np.ones((K, K)))
        # every plate is made of small tiles, lit from above and dark in the grooves
        tx, ty = xx % (2 * K), yy % (2 * K)
        each = np.kron(np.random.default_rng(11).uniform(0.86, 1.12, (SIZE // K // 2, SIZE // K // 2)), np.ones((2 * K, 2 * K)))
        weave = (0.55 * weave + 0.45) * each * np.where((tx == 2 * K - 1) | (ty == 2 * K - 1), 0.66, np.where((tx == 0) | (ty == 0), 1.2, 1))
        if suit == "aurelian":                     # one sheet of brushed metal, no tiles
            rng = np.random.default_rng(23)
            weave = 0.93 + 0.1 * np.kron(rng.random((SIZE, SIZE // 8)), np.ones((1, 8))) + 0.05 * rng.random((SIZE, SIZE))
        swatch = (yy >= 32 * K) & (yy < 64 * K)
        when = np.where(swatch, (yy % (16 * K)) / (16 * K), when)
        when = 0.68 * when + 0.32 * np.kron(np.random.default_rng(5).random((SIZE // K, SIZE // K)), np.ones((K, K)))
        old_base, old_glow, old_shine = load(files[T + suit + ".png"]), load(files[T + suit + "_glow.png"]), load(files[T + suit + "_shine.png"])
        solid = old_base[..., 3] > 0
        fit = np.polyfit(old_base[solid][:, :3].ravel(), old_shine[solid][:, :3].ravel(), 1)
        light = old_glow[48 * K:64 * K, :32 * K, :3].mean((0, 1)) if suit not in OWN else np.array(OWN[suit]["g"], float)
        ours = (letters != ".") & solid
        shining = np.where(ours, letters == "g", old_glow[..., 3] > 0)
        for end in ("", "_stealth", "_arctic", "_ember", "_steel"):
            a = load(files[T + suit + end + ".png"])
            tone = {k: np.median(a[33 * K:47 * K, i * 32 * K:(i + 1) * 32 * K, :3], (0, 1)) for i, k in enumerate("psad")}
            tone["g"] = light
            if suit in OWN:
                tone = {k: np.array(v, float) for k, v in OWN[suit].items()}
                tops = solid & ~ours
                a[tops, :3] = tone["p"][None] * np.clip(a[tops, :3].mean(1) / 60, 0.7, 1.15)[:, None]
                a[48 * K:64 * K, :32 * K, :3] = light
            for k, rgb in tone.items():
                at = ours & (letters == k)
                f = np.ones((SIZE, SIZE)) if k == "g" else shade * weave
                if k in "dnw":
                    f = np.ones((SIZE, SIZE))      # no tiles in the sky
                a[at, :3] = (rgb[None] * f[at][:, None]) + (0 if k == "g" else 6)
            for i, k in enumerate("psad"):
                box = np.s_[32 * K:48 * K, i * 32 * K:(i + 1) * 32 * K]
                a[box][..., :3] = tone[k][None, None] * weave[box][..., None] + 4
            a = np.clip(a, 0, 255)
            files[T + suit + end + ".png"] = png(a)
            if end:
                continue
            shine = old_shine.copy()
            shine[ours, :3] = np.clip(a[ours, :3] * fit[0] + fit[1], 0, 255)
            files[T + suit + "_shine.png"] = png(shine)
            g = np.zeros_like(a)
            g[shining, :3] = np.where(ours[shining][:, None] | (suit in OWN), light[None], old_glow[shining][:, :3])
            g[shining, 3] = 255
            files[T + suit + "_glow.png"] = png(g)
            for i in range(FRAMES):
                far = (i + 0.6) / FRAMES * 1.02
                there = solid & (when < far)
                half = a.copy()
                half[~there] = 0
                rim = there & (when > far - 0.075)
                half[rim, :3] = light
                files[T + f"{suit}_reveal{i}.png"] = png(half)
                hot = np.zeros_like(a)
                lit = rim | (there & shining)
                hot[lit, :3], hot[lit, 3] = light, 255
                files[T + f"{suit}_reveal{i}_glow.png"] = png(hot)
    icon(files, A)


ICON = ("................", ".nnnnn....nnnnn.", ".nLLSn....nLLSn.", ".nLSSn.nn.nLSSn.", ".nSSDnnggnnSSDn.", ".nnnnngwwgnnnnn.",
        "....nngwcgnn....", "...nggwwccggn...", "...nggwcccggn...", "....nngccgnn....", ".nnnnngccgnnnnn.", ".nLLSnnggnnLLSn.",
        ".nLSSn.nn.nLSSn.", ".nSSDn....nSSDn.", ".nnnnn....nnnnn.", "................")


def icon(files, A):
    """The reactor in the hand: four studs round a square crystal that breathes."""
    n = 8
    sheet = np.zeros((16 * n, 16, 4))
    for f in range(n):
        beat = 0.5 + 0.5 * math.sin(f / n * math.tau)
        tone = {"n": (18, 26, 66), "L": (132, 178, 250), "S": (80, 124, 214), "D": (48, 78, 160),
                "g": (70 + 50 * beat, 160 + 50 * beat, 235), "c": (150 + 40 * beat, 226, 255), "w": (225 + 30 * beat, 250, 255)}
        for y, row in enumerate(ICON):
            for x, k in enumerate(row):
                if k != ".":
                    sheet[f * 16 + y, x] = (*tone[k], 255)
    files[A + "textures/item/nova_seed.png"] = png(sheet)
