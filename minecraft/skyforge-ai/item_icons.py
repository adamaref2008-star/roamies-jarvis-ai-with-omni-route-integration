"""Draws the icons of every part, module, core and tool, 32 pixels across: solid shapes with a lit edge, a shaded one and a dark outline."""
import io
import math

import numpy as np
from PIL import Image, ImageDraw

N, UP = 32, 8
STEEL, DARK, GRAPHITE = (150, 160, 178), (52, 58, 72), (84, 92, 110)
BRASS, COPPER, INK = (214, 172, 88), (196, 122, 66), (18, 20, 28)
yy, xx = np.mgrid[0:N, 0:N]


def poly(*pts):
    im = Image.new("L", (N * UP, N * UP))
    ImageDraw.Draw(im).polygon([(x * UP, y * UP) for x, y in pts], fill=255)
    return cells(im)


def cells(im):
    return np.asarray(im).reshape(N, UP, N, UP).mean((1, 3)) > 127


def disc(x, y, rx, ry=None):
    return ((xx + 0.5 - x) / rx) ** 2 + ((yy + 0.5 - y) / (ry or rx)) ** 2 <= 1


def ring(x, y, outer, inner):
    return disc(x, y, outer) & ~disc(x, y, inner)


def rect(x0, y0, x1, y1, cut=0):
    return poly((x0 + cut, y0), (x1 - cut, y0), (x1, y0 + cut), (x1, y1 - cut), (x1 - cut, y1), (x0 + cut, y1), (x0, y1 - cut), (x0, y0 + cut))


def line(x0, y0, x1, y1, w):
    dx, dy = x1 - x0, y1 - y0
    k = w / 2 / math.hypot(dx, dy)
    return poly((x0 - dy * k, y0 + dx * k), (x1 - dy * k, y1 + dx * k), (x1 + dy * k, y1 - dx * k), (x0 + dy * k, y0 - dx * k))


def shift(m, x, y):
    out = np.zeros_like(m)
    h, w = m.shape
    out[max(0, y):h + min(0, y), max(0, x):w + min(0, x)] = m[max(0, -y):h + min(0, -y), max(0, -x):w + min(0, -x)]
    return out


class Icon:
    def __init__(self, seed=1):
        self.a = np.zeros((N, N, 4))
        self.lights = np.zeros((N, N), bool)
        self.grain = np.random.default_rng(seed).uniform(0.95, 1.05, (N, N))

    def put(self, m, colour, bevel=True, grad=0.3, sunk=False):
        """A piece of something solid: lighter at its upper left edge and towards the top, darker at the lower right."""
        if not m.any():
            return self
        ys = np.flatnonzero(m.any(1))
        t = (yy - ys[0]) / max(1, ys[-1] - ys[0])
        k = np.round((1 + grad / 2 - grad * t) * 10) / 10 * self.grain
        c = np.array(colour, float)[None, None] * k[..., None]
        if bevel:
            up, low = m & ~(shift(m, 0, 1) & shift(m, 1, 0)), m & ~(shift(m, 0, -1) & shift(m, -1, 0))
            up, low = (low, up) if sunk else (up, low)
            c[low] = c[low] * 0.62
            c[up & ~low] = c[up & ~low] * 1.2 + 26
        self.a[m, :3], self.a[m, 3] = c[m], 255
        self.lights &= ~m
        return self

    def hole(self, m, colour=INK):
        return self.put(m, colour, True, 0.1, True)

    def light(self, m, colour, core=True):
        """Something that shines: white in the middle, its own colour at the rim."""
        inner = m & shift(m, 1, 0) & shift(m, -1, 0) & shift(m, 0, 1) & shift(m, 0, -1)
        heart = inner & shift(inner, 1, 0) & shift(inner, -1, 0) & shift(inner, 0, 1) & shift(inner, 0, -1)
        c = np.array(colour, float)
        self.a[m] = (*c * 0.86, 255)
        self.a[inner] = (*(c + (255 - c) * 0.25), 255)
        if core:
            self.a[heart] = (*(c + (255 - c) * 0.8), 255)
        self.lights |= m
        return self

    def dots(self, spots, colour):
        for x, y in spots:
            self.a[y, x] = (*colour, 255)
        return self

    def done(self, outline=INK):
        a = self.a
        solid = a[..., 3] > 0
        near = (shift(solid, 1, 0) | shift(solid, -1, 0) | shift(solid, 0, 1) | shift(solid, 0, -1)) & ~solid
        a[near] = (*outline, 255)
        out = io.BytesIO()
        Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA").save(out, "PNG", optimize=True)
        return out.getvalue()


def screw(i, *spots):
    for x, y in spots:
        i.put(rect(x, y, x + 2, y + 2), STEEL, False, 0)
        i.dots([(x, y)], (222, 230, 240))
        i.dots([(x + 1, y + 1)], (74, 80, 94))


def module(glow, draw):
    i = Icon(3)
    i.put(rect(4, 1, 28, 31, 3), GRAPHITE).put(rect(6, 3, 26, 27, 2), DARK)
    i.hole(rect(8, 5, 24, 23, 1), (16, 20, 30))
    for y in range(6, 23, 3):                         # a faint grid on the glass
        i.a[y, 9:23, :3] = i.a[y, 9:23, :3] * 0.5 + np.array(glow) * 0.12
    draw(i, glow)
    i.a[5, 9:23, :3] = 60, 70, 92
    for x in range(8, 24, 4):
        i.put(rect(x, 27, x + 2, 31), BRASS, True, 0.5)
    i.light(rect(21, 24, 24, 26), glow, False)
    screw(i, (5, 25), (25, 25))
    return i.done()


def bolt(i, g):
    i.light(poly((17, 7), (11, 15), (15.4, 15), (13, 22), (21, 13), (16.6, 13), (20, 7)), g)


def blade(i, g):
    i.light(poly((22, 6.5), (22, 9), (14, 18), (12, 16)), g)
    i.put(line(10.5, 15, 15.5, 20, 1.8), BRASS).put(line(12, 18.5, 9.6, 21, 2), COPPER)


def burst(i, g):
    for k in range(8):
        a = k * math.pi / 4
        i.light(line(16 + 3 * math.cos(a), 14 + 3 * math.sin(a), 16 + (7.5 if k % 2 == 0 else 6) * math.cos(a), 14 + (7.5 if k % 2 == 0 else 6) * math.sin(a), 1.5), g, False)
    i.light(disc(16, 14, 3.2), g)


def hornets(i, g):
    for x in (10, 14.5, 19):
        i.put(rect(x, 10, x + 3, 17), STEEL).light(poly((x, 10), (x + 1.5, 6.5), (x + 3, 10)), g, False)
        i.light(poly((x + 0.4, 17.5), (x + 2.6, 17.5), (x + 1.5, 21.5)), (255, 120, 40), False)


def waves(i, g):
    i.put(poly((9, 12), (12, 12), (15, 8.5), (15, 19.5), (12, 16), (9, 16)), STEEL)
    i.light(line(17.5, 10.5, 22.5, 17.5, 1.7), g, False).light(line(22.5, 10.5, 17.5, 17.5, 1.7), g, False)


def steer(i, g):
    i.light(ring(16, 14, 7, 5.4), g, False).put(disc(16, 14, 2.6), STEEL)
    i.light(poly((16, 5.4), (18.4, 10.4), (13.6, 10.4)), (255, 255, 255), False).light(rect(9.4, 13.2, 13, 14.8) | rect(19, 13.2, 22.6, 14.8) | rect(15.2, 17, 16.8, 20.4), g, False)


def signal(i, g):
    man = disc(12, 11, 2.2) | poly((9, 21), (9.6, 14.6), (14.4, 14.6), (15, 21))
    i.put(man, STEEL)
    for k in (3.4, 6.2, 9):
        i.light(ring(13.4, 13, k + 1.1, k) & (xx > 15 + k * 0.1) & (abs(yy - 13) < k * 0.62), g, False)


def magnet(i, g):
    m = ring(16, 14, 6.4, 3) & (yy >= 13) | rect(9.6, 8, 13, 14) | rect(19, 8, 22.4, 14)
    i.put(m, g).put(m & (yy < 10), (226, 232, 240))
    i.light(line(14.6, 8, 14.6, 11, 1.1), (255, 220, 120), False).light(line(17.6, 7, 17.6, 10, 1.1), (255, 220, 120), False)


def flake(i, g):
    for k in range(3):
        a = k * math.pi / 3 + math.pi / 6
        c, s = math.cos(a), math.sin(a)
        i.light(line(16 - 7.6 * c, 14 - 7.6 * s, 16 + 7.6 * c, 14 + 7.6 * s, 1.5), g, False)
        for e in (-1, 1):
            for t in (-0.7, 0.7):
                x, y = 16 + e * 4.4 * c, 14 + e * 4.4 * s
                i.light(line(x, y, x + 2.8 * e * math.cos(a + t), y + 2.8 * e * math.sin(a + t), 1.2), g, False)
    i.light(disc(16, 14, 1.8), (255, 255, 255))


def ghost(i, g):
    i.light(disc(16, 12.5, 5.8) | rect(10.2, 12, 21.8, 19) | poly((10.2, 19), (12, 21.5), (14, 19), (16, 21.5), (18, 19), (20, 21.5), (21.8, 19)), g, False)
    i.hole(rect(12.4, 11, 14.6, 14)).hole(rect(17.4, 11, 19.6, 14))


def hook(i, g):
    i.put(line(10, 20.5, 18, 12, 1.8), (150, 118, 82)).put(line(16, 10, 21, 15, 2), STEEL)
    i.light(poly((17, 6.6), (18.8, 11.4), (15, 11)), g, False).light(poly((23, 13), (18.6, 13), (21, 17.4)), g, False).light(poly((22.6, 7), (22, 11), (18.8, 8)), g, False)


def flame(i, g):
    i.light(poly((16, 6), (21.5, 13), (21.5, 18), (18.5, 21.6), (13.5, 21.6), (10.5, 18), (10.5, 14), (13, 14.6)), g, False)
    i.light(poly((16, 12.5), (18.8, 17), (17.6, 21), (14.4, 21), (13.2, 17)), (255, 226, 120))


def plate_disc(glow, draw):
    i = Icon(5)
    i.put(disc(16, 16, 14.6), GRAPHITE).put(ring(16, 16, 12.6, 9.4), DARK, True, 0.1)
    i.light(ring(16, 16, 11.8, 10.2), glow, False)
    i.put(disc(16, 16, 9), STEEL).put(disc(16, 16, 7.4), GRAPHITE, True, 0.4)
    for k in range(4):
        a = k * math.pi / 2 + math.pi / 4
        i.put(line(16 + 9.6 * math.cos(a), 16 + 9.6 * math.sin(a), 16 + 13.6 * math.cos(a), 16 + 13.6 * math.sin(a), 2.6), STEEL)
    draw(i, glow)
    return i.done()


def fist(i, g):
    i.light(poly((16, 9.6), (21, 15), (18.2, 15), (18.2, 22), (13.8, 22), (13.8, 15), (11, 15)), g)


def shield(i, g):
    i.light(poly((16, 9.6), (21.4, 11.6), (21.4, 16.4), (16, 22.6), (10.6, 16.4), (10.6, 11.6)), g, False).put(poly((16, 12), (19, 13), (19, 16), (16, 19.4)), tuple(c * 0.6 for c in g), False)


def swift(i, g):
    for x in (10, 14, 18):
        i.light(poly((x, 11), (x + 2, 11), (x + 5, 16), (x + 2, 21), (x, 21), (x + 2.6, 16)), g, False)


def guard(i, g):
    i.put(rect(11.4, 10.6, 20.6, 18, 2), g).hole(rect(12.8, 12.6, 19.2, 15.4))
    i.light(rect(13.4, 13.2, 15, 14.8), (255, 250, 214), False).light(rect(17, 13.2, 18.6, 14.8), (255, 250, 214), False).put(rect(13, 18.6, 19, 21.6, 1), g)


def chip(tone, trace):
    i = Icon(7)
    for k in range(5):
        p = 6.4 + k * 4.3
        for m in (rect(p, 1, p + 2, 6), rect(p, 26, p + 2, 31), rect(1, p, 6, p + 2), rect(26, p, 31, p + 2)):
            i.put(m, BRASS, True, 0.5)
    i.put(rect(5, 5, 27, 27, 1.4), tone)
    for a, b in (((8, 8), (8, 22)), ((8, 22), (12, 22)), ((23, 9), (23, 14)), ((12, 8), (20, 8)), ((23, 18), (23, 23)), ((14, 23), (20, 23))):
        i.a[min(a[1], b[1]):max(a[1], b[1]) + 1, min(a[0], b[0]):max(a[0], b[0]) + 1, :3] = trace
    i.put(rect(11, 11, 21, 21, 1), (40, 44, 58)).put(rect(12.6, 12.6, 19.4, 19.4), (68, 74, 94)).light(rect(14, 14, 18, 18), trace)
    i.dots([(6, 6)], (240, 240, 250))
    return i.done()


def canister(cap, glow, lit=True):
    """A core: a crystal held in a caged tube."""
    i = Icon(9)
    if lit:
        for y in (11, 16, 21):
            i.light(rect(1, y, 4, y + 1), glow, False).light(rect(28, y, 31, y + 1), glow, False)
    i.put(rect(5, 7, 8, 25), tuple(c * 0.72 for c in cap)).put(rect(24, 7, 27, 25), tuple(c * 0.72 for c in cap))
    i.hole(rect(8, 6, 24, 26), (24, 22, 34))
    g = glow if lit else tuple(c * 0.36 for c in glow)
    left, right = poly((16, 6.4), (10, 13), (10, 19), (16, 25.6)), poly((16, 6.4), (22, 13), (22, 19), (16, 25.6))
    i.put(left, tuple(c + (255 - c) * (0.35 if lit else 0.05) for c in g), True, 0.2).put(right, tuple(c * 0.62 for c in g), True, 0.4)
    i.put(rect(15, 8, 17, 24), tuple(c + (255 - c) * (0.8 if lit else 0.15) for c in g), False, 0.2)
    for y0, y1, w in ((1, 4, 11), (4, 7, 9)):
        i.put(rect(16 - w, y0, 16 + w, y1, 0.8), cap).put(rect(16 - w, 32 - y1, 16 + w, 32 - y0, 0.8), cap)
    screw(i, (7, 1), (23, 1), (7, 29), (23, 29))
    return i


def petals(tone, heart, metal=True):
    """The Prism Core: three blades of crystal round a gem, in a thin frame."""
    i, light = Icon(11), Icon(11)
    if metal:
        i.put(ring(16, 16, 14.6, 12.4), GRAPHITE)
    for k in range(3):
        a = k * math.tau / 3 - math.pi / 2
        c, s = math.cos(a), math.sin(a)
        at = lambda r, t: (16 + r * c - t * s, 16 + r * s + t * c)
        if metal:
            i.put(line(*at(10.6, 0), *at(14.8, 0), 3.4), STEEL)
        light.put(poly(at(12.6, -5.6), at(10.4, 5.8), at(5, 2.6), at(6.6, -3.4)), tone, True, 0.1)
        light.put(poly(at(12.6, -5.6), at(10.4, 5.8), at(8.8, 1)), tuple(v + (255 - v) * 0.55 for v in tone), False, 0)
    light.put(poly((16, 11.8), (20.2, 16), (16, 20.2), (11.8, 16)), heart).put(poly((16, 13), (18, 15), (16, 16), (14, 15)), tuple(v + (255 - v) * 0.6 for v in heart), False)
    return i, light


def over(a, b):
    m = b.a[..., 3] > 0
    a.a[m] = b.a[m]
    return a


def ingot():
    i = Icon(13)
    i.put(poly((3, 24), (8, 12), (24, 8), (29, 19), (29, 23), (12, 28)), (104, 114, 134))
    i.put(poly((8, 12), (24, 8), (29, 19), (12, 23.4)), (176, 190, 214))
    i.put(poly((10.6, 14), (22.6, 11), (25.4, 17.4), (13.4, 20.4)), (142, 156, 182), True, 0.2, True)
    i.dots([(9, 13), (10, 13), (9, 14)], (240, 246, 255))
    return i.done()


def blend():
    i, r = Icon(15), np.random.default_rng(4)
    i.put(poly((2, 27), (8, 18), (15, 12), (20, 15), (27, 22), (30, 27), (24, 29), (8, 29)), (112, 118, 136))
    for _ in range(70):
        x, y = r.integers(5, 28), r.integers(14, 28)
        if i.a[y, x, 3]:
            i.a[y, x, :3] = [(196, 204, 222), (74, 78, 94), (150, 158, 180), (226, 150, 84)][r.integers(0, 4) if r.random() < 0.6 else 0]
    return i.put(rect(6, 8, 9, 11), (170, 178, 198)).put(rect(22, 9, 24, 11), (130, 138, 158)).done()


def weave(a, b, light=None):
    i = Icon(17)
    m = poly((3, 5), (27, 2), (30, 26), (6, 30))
    i.put(m, a)
    u, v = (xx + yy // 8) // 4, (yy - xx // 8) // 4
    turn = (u + v) % 2 == 0
    for on, c in ((m & turn, a), (m & ~turn, b)):
        i.a[on, :3] = np.array(c) * (1.15 - 0.3 * (((xx + yy // 8) % 4)[on][:, None] / 3 if c is a else ((yy - xx // 8) % 4)[on][:, None] / 3))
    if light:
        s = m & ((xx + yy // 8) % 8 == 3)
        i.a[s, :3] = light
        i.a[m & ((yy - xx // 8) % 8 == 5), :3] = tuple(k * 0.8 for k in light)
    edge = m & ~(shift(m, 1, 0) & shift(m, 0, 1))
    i.a[edge, :3] = np.minimum(255, i.a[edge, :3] * 1.3 + 30)
    i.put(poly((24, 2.4), (27, 2), (28, 9), (23, 6)), tuple(min(255, c * 1.4 + 20) for c in a))         # a turned corner
    return i.done()


def plate():
    i = Icon(19)
    i.put(poly((3, 13), (19, 3), (29, 12), (29, 17), (13, 29), (3, 18)), (96, 104, 122))
    i.put(poly((3, 13), (19, 3), (29, 12), (13, 23.6)), STEEL).put(poly((8, 13.4), (18.6, 6.6), (24.4, 12), (13.4, 19.6)), (178, 188, 206), True, 0.2, True)
    screw(i, (5, 12), (18, 4), (26, 11), (12, 20))
    return i.done()


def case():
    i = Icon(21)
    i.put(ring(16, 7, 6, 3.6) & (yy < 8), STEEL).put(rect(2, 8, 30, 28, 2), DARK).put(rect(4, 10, 28, 16, 1), GRAPHITE).put(rect(4, 19, 28, 26, 1), GRAPHITE)
    i.light(rect(2, 16, 30, 18.6), (166, 240, 60), False)
    for x in (6, 23):
        i.put(rect(x, 8, x + 3, 28), (40, 44, 56))
        i.put(rect(x, 15, x + 3, 20), BRASS)
    return i.put(rect(13, 14, 19, 21, 1), STEEL).light(rect(15, 16.4, 17, 19), (166, 240, 60), False).done()


def cell():
    i = Icon(23)
    i.put(rect(9, 1, 23, 5, 1), STEEL).put(rect(12, 0, 20, 2), GRAPHITE).put(rect(9, 27, 23, 31, 1), STEEL)
    i.put(rect(8, 5, 24, 27), GRAPHITE).hole(rect(10, 6, 22, 26), (12, 40, 52)).light(rect(11, 9, 21, 26), (70, 226, 255))
    for y in (12, 17, 22):
        i.dots([(x, y) for x in (11, 12, 13)], (14, 74, 96))
    i.a[7:26, 12, :3] = np.minimum(255, i.a[7:26, 12, :3] + 70)
    return i.put(rect(15, 5, 17, 27), GRAPHITE, True, 0.2).done()


def turbine(i, x, y, r, glow):
    """The fan on the outside of every jet: a ring, four swept blades in a dark well, and a lit hub."""
    i.put(disc(x, y, r), BRASS).hole(disc(x, y, r - 1.3))
    for k in range(4):
        a = math.pi / 2 * k + 0.5
        i.put(line(x + math.cos(a) * 1.2, y + math.sin(a) * 1.2, x + math.cos(a + 0.45) * (r - 1.6), y + math.sin(a + 0.45) * (r - 1.6), 1.7) & disc(x, y, r - 1.3), STEEL, False)
    return i.light(disc(x, y, r * 0.36), glow)


def boot(left):
    i = Icon(25)
    i.light(poly((11, 27), (18, 27), (14.5, 32)), (80, 170, 255)).light(poly((21, 27), (27, 27), (24, 31)), (80, 170, 255), False)
    i.put(poly((3, 6), (9, 10), (9, 20), (5, 17)), STEEL).light(line(5.5, 9.5, 6.5, 15.5, 1.2), (110, 220, 255), False)       # the wing at the heel
    i.put(poly((9, 5), (20, 5), (20, 17), (28, 20.5), (30, 24), (8, 24)), DARK)
    i.put(rect(8, 2, 21, 6, 1), GRAPHITE).put(rect(8.6, 6, 20.4, 7.6), COPPER)
    i.put(poly((17, 9), (21, 9), (22, 17), (18, 16)), GRAPHITE).light(rect(19, 10.4, 20, 15), (110, 220, 255), False)          # shin
    i.put(poly((22, 17.6), (28, 20), (30, 23.6), (22, 23.6)), COPPER)                                                          # toe
    i.put(poly((7, 23), (31, 23), (30, 27), (8, 27)), GRAPHITE)
    return turned(turbine(i, 13.4, 15, 5.6, (80, 214, 255)), left)


def palm(left):
    i = Icon(27)
    i.light(poly((12, 27), (20, 27), (16, 32)), (80, 190, 255))
    i.put(poly((8, 9), (2, 6), (2, 13), (8, 20)), STEEL).light(line(3.6, 8.6, 3.9, 12.6, 1.2), (110, 220, 255), False)         # an open flap
    i.put(rect(8, 7, 24, 24), DARK)
    i.put(rect(7, 1, 25, 6, 1), GRAPHITE).put(rect(8, 6, 24, 7.6), COPPER).light(rect(13, 3, 19, 4), (110, 220, 255), False)
    i.put(rect(24, 9, 27.4, 20, 1), COPPER).put(rect(24, 13.6, 28, 15.4), DARK)                                               # fuel cell
    i.put(rect(7.4, 21, 24.6, 25, 1), GRAPHITE).put(poly((11, 25), (21, 25), (19.6, 27.6), (12.4, 27.6)), BRASS)
    return turned(turbine(i, 16, 14.4, 6.8, (80, 214, 255)), left)


def turned(i, left):
    if not left:                                      # the other hand, and the badge that tells them apart
        i.a = i.a[:, ::-1].copy()
    x = 1 if left else 22
    i.put(rect(x, 22, x + 9, 31, 1), (30, 32, 42))
    glyph = ("#....", "#....", "#....", "#....", "#####") if left else ("####.", "#...#", "####.", "#.#..", "#..##")
    return i.dots([(x + 2 + c, 24 + r) for r, row in enumerate(glyph) for c, k in enumerate(row) if k == "#"], (255, 208, 84)).done()


def missile():
    i = Icon(29)
    i.light(poly((1, 31), (4.6, 22), (10, 27.4)), (255, 150, 40)).put(line(6.4, 25.6, 9.6, 22.4, 7), DARK)
    i.put(poly((4, 19), (10.6, 16), (12.4, 20)), COPPER).put(poly((13, 28), (16, 21.4), (12, 19.6)), COPPER)
    i.put(line(8.6, 23.4, 21.6, 10.4, 6.6), STEEL).put(line(12.6, 19.4, 14.6, 17.4, 7), (222, 66, 56)).put(line(18.4, 13.6, 19.4, 12.6, 6.8), DARK)
    return i.put(poly((19.4, 8.2), (30, 2), (23.8, 12.6)), (226, 62, 54)).dots([(12, 17), (13, 16), (15, 14), (16, 13)], (238, 244, 252)).done()


def harness():
    i = Icon(31)
    i.put(line(6, 1, 11, 12, 2.6), DARK).put(line(26, 1, 21, 12, 2.6), DARK).put(line(11, 19, 6, 25, 2.6), DARK).put(line(21, 19, 26, 25, 2.6), DARK)
    for x in (5.4, 24.4):
        i.put(rect(x, 4, x + 2.6, 6.6), BRASS)
    for x in (1.5, 20.5):
        i.put(rect(x, 22, x + 10, 31, 2), GRAPHITE).hole(rect(x + 2.6, 24, x + 7.6, 29, 1), (30, 34, 44)).light(rect(x + 4, 25.4, x + 6.2, 27.6), (80, 214, 255), False)
    i.put(rect(8, 8, 24, 22, 4), GRAPHITE).put(disc(16, 15, 5.6), STEEL)
    return i.light(disc(16, 15, 4.2), (80, 214, 255)).done()


def emitter(tone):
    i = Icon(33)
    for k in range(6):
        a = k * math.pi / 3
        i.put(line(16 + 10 * math.cos(a), 16 + 10 * math.sin(a), 16 + 14.8 * math.cos(a), 16 + 14.8 * math.sin(a), 4), GRAPHITE)
    i.put(disc(16, 16, 12.6), STEEL).put(disc(16, 16, 10.4), DARK, True, 0.2, True).put(ring(16, 16, 9, 7), COPPER)
    return i.light(disc(16, 16, 6.4), tone).done()


def cuff(tone):
    i = Icon(35)
    i.put(disc(16, 16, 14.6), GRAPHITE).put(disc(16, 16, 11.6), DARK, True, 0.2, True)
    for k in range(8):
        a = k * math.pi / 4 + math.pi / 8
        i.put(line(16 + 11.4 * math.cos(a), 16 + 11.4 * math.sin(a), 16 + 14 * math.cos(a), 16 + 14 * math.sin(a), 2.4), STEEL)
    i.put(rect(11, 1, 21, 6, 1), STEEL).light(rect(13, 2.4, 19, 4.4), tone, False)
    i.put(poly((16, 6.6), (24, 11.4), (24, 20.6), (16, 25.4), (8, 20.6), (8, 11.4)), STEEL)
    return i.light(poly((16, 9.4), (21.6, 12.8), (21.6, 19.2), (16, 22.6), (10.4, 19.2), (10.4, 12.8)), tone).done()


def key():
    i, g = Icon(37), (232, 196, 108)
    i.put(line(12, 12, 28, 28, 3.6), g).put(line(22, 26, 25.4, 22.6, 2.4), g).put(line(18.6, 22.6, 21.6, 19.6, 2.4), g)
    return i.put(disc(9.6, 9.6, 8.4), g).put(disc(9.6, 9.6, 5.4), (60, 66, 82), True, 0.2, True).light(disc(9.6, 9.6, 2.8), (80, 214, 255)).done()


def motor():
    i = Icon(39)
    i.put(rect(21, 13, 31, 19), STEEL).put(rect(27, 11, 30, 21), BRASS)
    i.put(rect(2, 7, 22, 25, 2), GRAPHITE)
    for x in (5, 8.6, 12.2):
        i.put(rect(x, 8, x + 2.4, 24), COPPER)
    i.put(rect(16, 6, 21, 26, 1), STEEL).put(rect(5, 25, 9, 29), DARK).put(rect(14, 25, 18, 29), DARK).put(rect(6, 3.6, 13, 7), DARK)
    return i.light(rect(8, 4.6, 11, 6), (90, 255, 140), False).done()


def beacon():
    i = Icon(41)
    i.put(rect(20, 5, 22, 16), STEEL).light(disc(21, 4, 3), (255, 76, 60)).light(line(25.6, 1.4, 26.8, 6, 1), (255, 120, 100), False).light(line(16.4, 1.4, 15.2, 6, 1), (255, 120, 100), False)
    i.put(rect(5, 11, 25, 31, 2), GRAPHITE).put(rect(3, 15, 5, 26), DARK).hole(rect(8, 14, 22, 22, 1), (10, 30, 42))
    i.light(line(9, 20, 12, 17, 1.2), (80, 214, 255), False).light(line(12, 17, 15, 20, 1.2), (80, 214, 255), False).light(line(15, 20, 21, 16, 1.2), (80, 214, 255), False)
    for x, c in ((8, (255, 76, 60)), (13, (255, 208, 84)), (18, (90, 255, 140))):
        i.light(rect(x, 25, x + 3, 28), c, False)
    return i.done()


def thruster():
    i = Icon(43)
    i.light(poly((7, 22), (25, 22), (20, 27), (16, 32), (12, 27)), (255, 140, 40)).light(poly((12, 22), (20, 22), (16, 28)), (255, 236, 160))
    i.put(rect(12, 1, 20, 6, 1), GRAPHITE).put(poly((9, 5), (23, 5), (25, 13), (7, 13)), STEEL).put(rect(6, 12, 26, 15.4), COPPER).put(poly((8, 15), (24, 15), (28, 22), (4, 22)), GRAPHITE)
    for x in (10, 15, 20):
        i.put(line(x + 1, 16, x + 1 + (x - 15) * 0.4, 22, 1.6), DARK, False)
    return i.dots([(11, 7), (11, 8), (12, 7)], (244, 248, 255)).put(rect(3, 8, 7, 14), DARK).put(rect(25, 8, 29, 14), DARK).done()


def seed():
    """The Nano Reactor: four studs round a crystal that breathes, eight pictures one under the other."""
    out = np.zeros((N * 8, N, 4))
    for f in range(8):
        beat = 0.5 + 0.5 * math.sin(f / 8 * math.tau)
        i = Icon(45)
        glow = (50 + 60 * beat, 150 + 60 * beat, 245)
        for a in range(4):
            c, s = math.cos(a * math.pi / 2 + math.pi / 4), math.sin(a * math.pi / 2 + math.pi / 4)
            i.light(line(16 + 4 * c, 16 + 4 * s, 16 + 10 * c, 16 + 10 * s, 1.6), glow, False)
        for x in (1.5, 21.5):
            for y in (1.5, 21.5):
                i.put(rect(x, y, x + 9, y + 9, 1.4), (62, 100, 188)).put(rect(x + 2, y + 2, x + 7, y + 7), (104, 150, 236)).light(rect(x + 3.4, y + 3.4, x + 5.6, y + 5.6), glow, False)
        i.put(poly((16, 5), (24, 16), (16, 27), (8, 16)), (24, 34, 84)).light(poly((16, 7), (22, 16), (16, 25), (10, 16)), glow)
        i.put(poly((16, 8), (16, 24), (11.4, 16)), tuple(min(255, k + 60) for k in glow), False, 0.1)
        out[f * N:(f + 1) * N] = np.asarray(Image.open(io.BytesIO(i.done((16, 22, 52)))))
    b = io.BytesIO()
    Image.fromarray(out.astype(np.uint8), "RGBA").save(b, "PNG", optimize=True)
    return b.getvalue()


def round_reactor():
    """The reactor of a ring of coils: a steel rim in four clamps, ten coils of light and a white heart."""
    m, l = Icon(70), Icon(70)
    m.put(disc(16, 16, 14.6), (46, 50, 58)).put(ring(16, 16, 14, 11.4), (168, 176, 190)).put(disc(16, 16, 11), (18, 21, 27))
    for a in range(4):
        c, s = math.cos(a * math.pi / 2 + math.pi / 4), math.sin(a * math.pi / 2 + math.pi / 4)
        m.put(line(16 + 10.6 * c, 16 + 10.6 * s, 16 + 15 * c, 16 + 15 * s, 4.4), (196, 142, 52)).put(disc(16 + 12.8 * c, 16 + 12.8 * s, 1), (96, 20, 24))
    w = (232, 232, 232)
    for a in range(10):
        c, s = math.cos(a * math.tau / 10), math.sin(a * math.tau / 10)
        l.light(line(16 + 6.6 * c, 16 + 6.6 * s, 16 + 9.4 * c, 16 + 9.4 * s, 2.3), w if a % 2 else (190, 190, 190), False)
    l.light(ring(16, 16, 5.6, 4.6), (170, 170, 170), False).light(disc(16, 16, 3.1), (255, 255, 255), False)
    return m.done((40, 40, 40)), l.done((40, 40, 40))


def legion():
    """Three broken rings inside one another in a heavy gold rim with eight studs: one core for a house of suits."""
    m, l = Icon(70), Icon(70)
    m.put(disc(16, 16, 15), (40, 34, 26)).put(ring(16, 16, 14.4, 12), (206, 152, 58)).put(disc(16, 16, 11.6), (18, 18, 22))
    for a in range(8):
        c, s = math.cos(a * math.tau / 8), math.sin(a * math.tau / 8)
        m.put(disc(16 + 13.2 * c, 16 + 13.2 * s, 1.5), (92, 98, 110))
    for r, n, v, off in ((10, 9, 235, 0), (7.3, 6, 190, 0.35), (4.8, 4, 225, 0.8)):
        for a in range(n):
            t0, t1 = a * math.tau / n + off, (a + 0.66) * math.tau / n + off
            steps = 5
            for k in range(steps):
                u, w = t0 + (t1 - t0) * k / steps, t0 + (t1 - t0) * (k + 1) / steps
                l.light(line(16 + r * math.cos(u), 16 + r * math.sin(u), 16 + r * math.cos(w), 16 + r * math.sin(w), 1.7), (v, v, v), False)
    l.light(disc(16, 16, 2.6), (255, 255, 255), False)
    return m.done((40, 40, 40)), l.done((40, 40, 40))


def hall():
    """A dark hall with three lit stands in it."""
    i = Icon(50)
    i.put(poly((2, 11), (16, 3), (30, 11), (30, 29), (2, 29)), (52, 58, 70)).put(rect(5, 12, 27, 27), (18, 21, 28))
    for x, c, top in ((10, (196, 142, 52), 15), (16, (150, 24, 30), 13.4), (22, (110, 120, 138), 15)):
        i.put(disc(x, top + 1.2, 1.3), c).put(rect(x - 2, top + 2.8, x + 2, top + 7.4), c).put(rect(x - 1.5, top + 7.4, x + 1.5, 24.6), c)
        i.light(rect(x - 2.5, 25, x + 2.5, 26.4), (120, 220, 255), False)
    return i.light(rect(12, 6.8, 20, 8.2), (255, 214, 120), False).done()


def sizes(i, g):
    man = lambda x, y, k: disc(x, y, 1.5 * k) | rect(x - 1.7 * k, y + 1.7 * k, x + 1.7 * k, y + 5 * k) | rect(x - 1.4 * k, y + 5 * k, x + 1.4 * k, y + 8 * k)
    i.light(man(18.6, 8.4, 1.55), g, False).light(man(11, 15.4, 0.75), (255, 255, 255), False)


def copies(i, g):
    man = lambda x, y: disc(x, y, 2.4) | rect(x - 2.8, y + 2.8, x + 2.8, y + 11)
    for x, k in ((11.4, 0.42), (20.6, 0.42), (16, 1)):
        i.light(man(x, 9.4 if k < 1 else 8.8), tuple(c * k for c in g), False)


def grab(i, g):
    i.put(rect(12, 16.6, 20, 21.6, 1), STEEL)
    for x, y in ((10.4, 13.6), (13.2, 11.6), (16.4, 11.6), (19.4, 13)):
        i.put(rect(x, y, x + 2.2, 18), STEEL)
    i.light(disc(16, 8.4, 2.6), g).light(ring(16, 8.4, 4.6, 3.7) & (yy < 9), g, False)


def edges(i, g):
    i.light(poly((9, 6.4), (11.4, 7.4), (15, 18), (13, 19)), g).light(poly((23, 6.4), (20.6, 7.4), (17, 18), (19, 19)), g)
    i.put(rect(11.4, 18, 15, 21.6), BRASS).put(rect(17, 18, 20.6, 21.6), BRASS)


def claws(i, g):
    for a, b in ((9.4, 1), (22.6, -1)):
        lo, hi = sorted((a - b, a + b * 1.6))
        i.put(poly((16, 15), (a + b * 1.5, 9.4), (a - b, 10.6), (16, 17.6)), STEEL).put(poly((lo, 9.4), (hi, 9.4), (a - b * .6, 15)), BRASS)
        i.put(poly((16, 16), (a + b * 1.5, 19), (a - b * .6, 18), (16, 14.2)), STEEL).put(poly((lo, 17.6), (hi, 18), (a, 22)), BRASS)
    i.light(disc(16, 16, 2.2), g)


def giant(i, g):
    for a, b in ((9, 1), (23, -1)):
        i.put(poly((a - 2, 9), (a + 2, 9), (a + 2, 14), (a - 2, 14)), BRASS).put(poly((a - 1.4, 14), (a + 1.4, 14), (a + 1.8, 21), (a - 1.8, 21)), STEEL)
        i.put(poly((16 - b * 4, 17), (16 - b * 1, 17), (16 - b * 1.4, 24), (16 - b * 5.4, 24)), STEEL)
    i.put(poly((11.4, 9), (20.6, 9), (19, 17.6), (13, 17.6)), STEEL).put(poly((13.6, 5.4), (18.4, 5.4), (18.4, 8.8), (13.6, 8.8)), BRASS)
    i.light(disc(16, 13, 2.2), g)


def jump(i, g):
    for x in (9.4, 12):
        i.light(rect(x, 11 + (x > 10), x + 1.4, 18 - (x > 10)), tuple(c * 0.5 for c in g), False)
    i.light(rect(14, 12.6, 18, 15.4) | poly((17.6, 9), (23, 14), (17.6, 19)), g, False)


def wrench(i, g):
    i.light(line(12.4, 19.6, 19, 13, 2.6), g, False).light(ring(19.8, 12.2, 3.6, 1.7) & ~poly((19.8, 12.2), (25, 8.6), (22, 6)), g, False)


def phial(tone, mark):
    i = Icon(47)
    i.put(rect(12, 1, 20, 5, 1), COPPER).put(rect(13, 5, 19, 10), (176, 206, 220)).put(disc(16, 20, 10.4), (176, 206, 220), True, 0.2)
    i.hole(disc(16, 20, 8.8), (30, 38, 50)).light(disc(16, 20, 8.2) & (yy > 15), tone)
    i.light(mark, tuple(c + (255 - c) * 0.75 for c in tone), False)
    i.a[14:20, 9, :3] = 236, 246, 252
    return i.put(rect(10, 9, 22, 11, 0.6), BRASS).done()


def crate():
    i = Icon(49)
    i.put(ring(16, 8, 6, 4) & (yy < 9), STEEL).put(rect(2, 8, 30, 29, 2), (70, 96, 132)).put(rect(2, 14, 30, 17), DARK).put(rect(5, 19, 27, 27, 1), (92, 122, 164))
    i.light(poly((16, 18.4), (21, 23), (18.2, 23), (18.2, 26.4), (13.8, 26.4), (13.8, 23), (11, 23)), (120, 255, 150), False)
    screw(i, (4, 10), (26, 10), (4, 25), (26, 25))
    return i.put(rect(13.4, 13, 18.6, 18, 0.6), BRASS).done()


def doughnut():
    i = Icon(51)
    i.put(disc(16, 17, 14.4, 12.6), (206, 146, 78)).put(disc(16, 15.6, 13, 10.6), (240, 128, 168), True, 0.2)
    i.put(disc(16, 15.4, 4.6, 3.6), (176, 116, 58), True, 0.2, True)
    i.a[disc(16, 15.6, 3.2, 2.2)] = 0
    for k, (x, y) in enumerate(((7, 11), (11, 8), (17, 7), (22, 9), (25, 13), (24, 18), (19, 21), (12, 21), (7, 17), (9, 14), (21, 12), (14, 10))):
        i.dots([(x, y), (x + 1, y)], ((110, 220, 255), (255, 232, 110), (255, 255, 255), (140, 240, 150))[k % 4])
    return i.done((70, 40, 28))


def grip(i, x0, y0, x1, y1):
    i.put(line(x0, y0, x1, y1, 3), (112, 78, 50))
    n = 4
    for k in range(1, n):
        x, y = x0 + (x1 - x0) * k / n, y0 + (y1 - y0) * k / n
        i.put(line(x - 1.2, y - 1.2, x + 1.2, y + 1.2, 1.2), (64, 44, 32), False)


def tool(kind):
    i, blade, lit = Icon(53), (150, 164, 190), (90, 220, 255)
    if kind == "sword":
        i.put(poly((29, 3), (30, 8), (13, 23), (9, 19), (24, 2.6)), blade).light(line(12.6, 19.4, 26, 6, 1), lit, False)
        i.put(line(6, 17, 15, 26, 3), BRASS)
        grip(i, 9.6, 22.4, 4, 28)
        return i.put(disc(4, 28, 2.4), BRASS).done()
    if kind == "hammer":
        grip(i, 18, 14, 3.4, 28.6)
        i.put(poly((12, 7), (19, 0.8), (31.2, 13), (25, 20)), GRAPHITE).put(poly((10.4, 8.6), (13.6, 5.4), (26.6, 18.4), (23.4, 21.6)), blade).put(poly((17.6, 2), (20.4, 0.8), (31.2, 11.6), (30, 14.4)), blade)
        return i.light(line(17.6, 7.6, 24.4, 14.4, 2.2), (255, 150, 50)).done()
    grip(i, 21, 11, 3.4, 28.6)
    if kind == "pickaxe":
        i.put(poly((7, 4), (16, 3), (25, 7), (29, 16), (28, 25), (25.6, 17), (21, 11), (15, 6.4)), blade).light(line(17, 5.6, 26.4, 15, 1), lit, False)
    elif kind == "axe":
        i.put(poly((11, 5), (18, 1.6), (26, 8), (22, 13), (17, 17), (11, 15)), blade).light(line(12.4, 6, 12.4, 14.4, 1), lit, False)
    elif kind == "shovel":
        i.put(poly((19, 6), (24, 2), (30, 2), (30, 8), (26, 13), (19.6, 12.4)), blade).light(line(21.6, 10.4, 27.6, 4.4, 1), lit, False)
    else:
        i.put(poly((10, 5), (22, 3), (27, 8), (26, 12), (20, 9.4), (10, 9)), blade).light(line(12, 6.6, 21, 5.6, 1), lit, False)
    return i.put(line(18.6, 9.4, 22.6, 13.4, 3), BRASS).done()


def effects():
    """The two little pictures beside the inventory."""
    sick, ember = Icon(55), Icon(57)
    sick.put(ring(16, 16, 14, 11), (96, 120, 60)).light(poly((16, 5), (24, 17), (23, 23), (16, 26.6), (9, 23), (8, 17)), (155, 214, 58))
    sick.hole(rect(12, 16, 14.6, 19.6)).hole(rect(17.4, 16, 20, 19.6)).hole(rect(13, 21.6, 19, 23))
    ember.light(poly((16, 1), (25, 13), (26, 22), (20, 30), (12, 30), (6, 22), (7, 14), (11.6, 15)), (255, 122, 42)).light(poly((16, 13), (21, 21), (18.6, 29), (13.4, 29), (11, 21)), (255, 230, 130))
    return {"core_sickness": sick.done(), "ember": ember.done()}


def everything():
    metal, light = petals((190, 190, 190), (226, 226, 226))
    solid = light.a[..., 3] > 0
    metal.a[solid] = 0
    core = petals((40, 214, 120), (240, 196, 96))
    out = {"advanced_chip": chip((66, 44, 104), (196, 130, 255)), "control_chip": chip((24, 84, 66), (90, 240, 170)), "alloy_plate": plate(), "carbon_weave": weave((74, 80, 96), (40, 44, 56)),
           "courier_case": case(), "field_cell": cell(), "flux_core": canister((222, 146, 80), (196, 92, 255)).done(), "incomplete_flux_core": canister((132, 106, 92), (150, 84, 220), False).done(),
           "scrap_core": canister((150, 112, 76), (255, 158, 36)).done(), "star_core": canister((240, 206, 104), (255, 236, 120)).done(), "prism_core": over(*core).done(),
           "hardsteel_blend": blend(), "hardsteel_ingot": ingot(), "left_jet_boot": boot(True), "right_jet_boot": boot(False), "left_palm_thruster": palm(True), "right_palm_thruster": palm(False),
           "micro_missile": missile(), "nanoweave": weave((52, 84, 176), (34, 54, 124), (120, 220, 255)), "nova_seed": seed(), "palm_harness": harness(), "pulse_emitter": emitter((80, 214, 255)),
           "wrist_emitter": cuff((80, 214, 255)), "service_key": key(), "servo_motor": motor(), "suit_beacon": beacon(), "thruster_unit": thruster(),
           "force_disc": plate_disc((255, 98, 74), fist), "guard_disc": plate_disc((110, 236, 130), shield), "swift_disc": plate_disc((90, 220, 255), swift), "guard_core": plate_disc((255, 184, 72), guard),
           "forged_core_metal": metal.done((70, 70, 70)), "forged_core_light": light.done((70, 70, 70))}
    for name, glow, draw in (("blackout", (90, 226, 255), bolt), ("cutter", (255, 74, 58), blade), ("dazzle", (255, 236, 130), burst), ("hornet", (255, 196, 60), hornets), ("hush", (196, 150, 255), waves),
                             ("lodestone", (238, 72, 84), magnet), ("rime", (150, 226, 255), flake), ("shade", (150, 130, 232), ghost), ("tether", (214, 230, 244), hook), ("torch", (255, 140, 44), flame)):
        out[name + "_module"] = module(glow, draw)
    for name, glow, draw in (("scale", (120, 255, 170), sizes), ("mirage", (150, 200, 255), copies), ("grip", (160, 216, 255), grab), ("edge", (120, 240, 255), edges), ("blink", (214, 130, 255), jump), ("strider", (255, 170, 80), claws), ("goliath", (255, 196, 90), giant)):
        out[name + "_module"] = module(glow, draw)
    out["autopilot_module"], out["remote_module"] = module((120, 255, 200), steer), module((120, 200, 255), signal)
    out["mender_disc"] = plate_disc((120, 240, 220), wrench)
    out["upgrade_kit"], out["glazed_doughnut"], out["breaker_hammer"] = crate(), doughnut(), tool("hammer")
    out["core_flush"] = phial((120, 226, 255), rect(15, 17, 17, 25) | rect(12, 20, 20, 22))
    out["ember_serum"] = phial((255, 124, 40), poly((16, 15.6), (19.6, 20.6), (18.4, 25), (13.6, 25), (12.4, 20.6)))
    out["suit_hall"] = hall()
    for kind in ("sword", "pickaxe", "axe", "shovel", "hoe"):
        out["hardsteel_" + kind] = tool(kind)
    return out
