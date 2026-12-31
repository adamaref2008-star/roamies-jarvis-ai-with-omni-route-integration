"""One sheet of fire: 16 licks of flame, 16 billows of smoke and a soft glow, all in white so the game can heat and colour them.

512 x 512. Flames fill the left half's top 256 rows (4 x 4 frames of 64), smoke the right half's; below are the glow and a ripple, 128 x 128 each."""
import io
import numpy as np
from PIL import Image

N = 64
rng = np.random.default_rng(77)


def lattice(seed, size=8, depth=16):
    return np.random.default_rng(seed).random((depth, size, size))


def noise(grid, x, y, t):
    """Smooth noise that wraps in all three directions."""
    d, h, w = grid.shape
    out = 0
    x0, y0, t0 = np.floor(x).astype(int), np.floor(y).astype(int), int(np.floor(t))
    s = lambda v: v * v * (3 - 2 * v)
    fx, fy, ft = s(x - x0), s(y - y0), s(t - t0)
    for a, ka in ((0, 1 - ft), (1, ft)):
        for b, kb in ((0, 1 - fy), (1, fy)):
            for c, kc in ((0, 1 - fx), (1, fx)):
                out = out + grid[(t0 + a) % d, (y0 + b) % h, (x0 + c) % w] * ka * kb * kc
    return out


def cloud(seed, x, y, t, octaves=4):
    total, size, out = 0, 1.0, 0
    for o in range(octaves):
        out = out + noise(lattice(seed + o), x * 2 ** o, y * 2 ** o, t * (1 + o % 2)) * size
        total += size; size *= .55
    return out / total


def smooth(lo, hi, v):
    v = np.clip((v - lo) / (hi - lo), 0, 1)
    return v * v * (3 - 2 * v)


yy, xx = (np.mgrid[0:N, 0:N] + .5) / N * 2 - 1


def flame(k):
    """Root at the top (v = 0), torn tongues at the bottom."""
    t = k
    push = cloud(10, xx * 1.4 + 3, yy * 1.4 - k / 2, t) - .5
    x, y = xx + push * .75 * (yy + 1) / 2, yy
    body = 1 - np.hypot(x / (.72 - .22 * y), (y + .12) / .86)
    tear = cloud(20, x * 2.6 + 9, y * 1.5 - k / 2, t, 5)
    dense = smooth(-.02, .62, body + (tear - .52) * 1.25)
    rim = np.clip((1 - np.hypot(xx, yy)) * 3.2, 0, 1)
    hot = .62 + .38 * smooth(.25, .95, dense)
    return hot, dense * rim * .85


def smoke(k):
    lump = cloud(40, xx * 1.5 + 5, yy * 1.5 + 5, k, 3)
    r = np.hypot(xx, yy)
    dense = smooth(0, .55, 1 - r * 1.04 + (lump - .5) * 1.1) * np.clip((1 - r) * 4, 0, 1)
    gy, gx = np.gradient(lump * 1.6 + (1 - r) * .8)
    light = np.clip(.8 + (gx + gy) * 3.4, .5, 1)
    return light, dense * .8


def sheet():
    out = np.zeros((512, 512, 4))
    for i, draw in enumerate((flame, smoke)):
        for k in range(16):
            light, alpha = draw(k)
            y, x = k // 4 * N, i * 256 + k % 4 * N
            out[y:y + N, x:x + N, :3] = light[..., None]; out[y:y + N, x:x + N, 3] = alpha
    gy, gx = (np.mgrid[0:128, 0:128] + .5) / 64 - 1
    r = np.clip(1 - np.hypot(gx, gy), 0, 1)
    out[256:384, 0:128, :3] = 1; out[256:384, 0:128, 3] = r ** 2.2
    a = np.arctan2(gy, gx); d = np.hypot(gx, gy)
    d = d + .018 * np.sin(a * 5 + 1) + .012 * np.sin(a * 9 + 3)                     # not quite round
    waves = sum(k * np.exp(-((d - at) / w) ** 2) for at, w, k in ((.88, .035, 1), (.70, .045, .55), (.52, .05, .28)))
    out[256:384, 128:256, :3] = 1; out[256:384, 128:256, 3] = np.clip(waves * (.72 + .28 * np.sin(a * 3 + 2)), 0, 1) * (np.hypot(gx, gy) < .98)
    b = io.BytesIO(); Image.fromarray((out * 255).round().astype("uint8"), "RGBA").save(b, "PNG", optimize=True)
    return b.getvalue()


if __name__ == "__main__":
    import sys
    open(sys.argv[1], "wb").write(sheet())
