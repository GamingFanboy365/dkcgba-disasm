"""Colour reduction for the Game Boy Color: 8 palettes of 4 colours, one palette per 8 x 8 tile."""
import numpy as np
from PIL import Image

WEIGHT = np.array([.9, 1.2, .7], np.float32)      # how much the eye notices a difference in red, green and blue


def snap(c):
    """round to the 32 levels per channel that the hardware has"""
    return np.round(np.clip(c, 0, 255) / 255 * 31) / 31 * 255


def rgb555(c):
    r, g, b = (int(round(float(v) / 255 * 31)) for v in c)
    return r | g << 5 | b << 10


def kmeans(px, w, k, rounds=12, seed=0, init=None):
    rng = np.random.default_rng(seed)
    if init is None:
        c = [px[rng.choice(len(px), p=w / w.sum())]]
        for _ in range(k - 1):
            d = np.min([((px - x) ** 2).sum(1) for x in c], 0) * w
            c.append(px[rng.choice(len(px), p=d / d.sum())] if d.sum() > 0 else c[0])
        c = np.array(c)
    else:
        c = init.copy()
    for _ in range(rounds):
        a = ((px[:, None] - c[None]) ** 2).sum(2).argmin(1)
        for i in range(k):
            m = a == i
            if m.any():
                c[i] = np.average(px[m], 0, w[m])
    return c


def tiles_of(rgb):
    h, w, _ = rgb.shape
    return rgb.reshape(h // 8, 8, w // 8, 8, 3).transpose(0, 2, 1, 3, 4).reshape(-1, 64, 3)


def errors(tiles, pals):
    return np.stack([((tiles[:, :, None] - p[None, None]) ** 2).sum(3).min(2).sum(1) for p in pals], 1)


def palettes(tiles, count, n=8, rounds=10, seed=1):
    """(n palettes of 4 colours, palette number of every tile)"""
    t = tiles.astype(np.float32) * WEIGHT
    f = np.concatenate([t.mean(1), t.std(1) * .7], 1)
    lab = ((f[:, None] - kmeans(f, count, n, 20, seed)[None]) ** 2).sum(2).argmin(1)
    pals, rng = np.zeros((n, 4, 3), np.float32), np.random.default_rng(seed)
    for r in range(rounds):
        for p in range(n):
            m = np.where(lab == p)[0]
            if len(m) == 0:                         # nobody uses it: give it the tile that looks worst
                m = np.array([(errors(t, pals).min(1) * count).argmax()])
            if len(m) > 400:
                m = rng.choice(m, 400, p=count[m] / count[m].sum(), replace=False)
            px, w = t[m].reshape(-1, 3), np.repeat(count[m], 64).astype(np.float64)
            pals[p] = kmeans(px, w, 4, 8, seed, None if r < 3 else pals[p])
        lab = errors(t, pals).argmin(1)
    pals = snap(pals / WEIGHT)
    return pals, errors(t, pals * WEIGHT).argmin(1)


def index(tiles, pals, lab):
    """colour number 0-3 of every pixel"""
    q = pals[lab]
    return ((((tiles[:, :, None] - q[:, None]) * WEIGHT) ** 2).sum(3)).argmin(2).astype(np.uint8)


def reduce_picture(rgb, seed=1):
    """(palettes, palette number per tile, colour numbers per tile) of a picture whose sides are multiples of 8"""
    t = tiles_of(rgb.astype(np.float32))
    u, first, inv, cnt = np.unique(t.reshape(len(t), -1).astype(np.uint8), axis=0, return_index=True, return_inverse=True, return_counts=True)
    inv = inv.ravel()
    ut = t[first]
    pals, lab = palettes(ut, cnt.astype(np.float64), seed=seed)
    return pals, lab[inv], index(ut, pals, lab)[inv]


def pack2(ix):
    """64 colour numbers -> 16 bytes"""
    r = ix.reshape(8, 8)
    out = bytearray()
    for row in r:
        lo = hi = 0
        for v in row:
            lo, hi = lo << 1 | int(v) & 1, hi << 1 | int(v) >> 1
        out += bytes((lo, hi))
    return bytes(out)


def two_thirds(rgb):
    h, w = rgb.shape[:2]
    return np.asarray(Image.fromarray(rgb.astype(np.uint8)).resize((w * 2 // 3, h * 2 // 3), Image.BOX)).astype(np.float32)
