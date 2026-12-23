"""Pixel helpers for the extractors (numpy arrays, GBA 4bpp tiles, BGR555 palettes)."""
import json
import os

import numpy as np

from actors import decompress
from archive import archive
from common import load


class Assets:
    """Every archive entry of one ROM, decompressed on demand."""

    def __init__(self, ver):
        self.ver, self.d = ver, load(ver)
        self.ent = {(t, k): (o, n) for t, k, o, n in archive(self.d)}
        self.cache = {}

    def count(self, t):
        return sum(1 for x in self.ent if x[0] == t)

    def stored(self, t, k):
        o, n = self.ent[t, k]
        return self.d[o:o + n] if n else self.d[o:o + 0x10000]

    def unpacked(self, t, k):
        if (t, k) not in self.cache:
            self.cache[t, k] = decompress(self.d, self.ent[t, k][0])
        return self.cache[t, k]

    def palette(self, k):
        """RGBA rows of 16 colours; colour 0 of each row is transparent"""
        return rgba(self.stored(0, k)[:512 if self.ent[0, k][1] >= 512 else 32])


def rgba(raw):
    c = np.frombuffer(raw[:len(raw) & ~31], "<u2").astype(np.uint32)
    out = np.stack([(c >> s & 31) * 255 // 31 for s in (0, 5, 10)] + [np.full(len(c), 255, np.uint32)], 1).astype(np.uint8)
    out = out.reshape(-1, 16, 4)
    out[:, 0, 3] = 0
    return out


def tiles4(raw):
    """4bpp tile data -> (n, 8, 8) array of colour numbers"""
    b = np.frombuffer(raw[:len(raw) & ~31], np.uint8)
    return np.stack([b & 15, b >> 4], 1).reshape(-1, 8, 8)


def sheet(tiles, cols, w=1, h=1):
    """tiles laid out in cells of w x h tiles, cols cells per row"""
    n = -(-len(tiles) // (w * h))
    rows = max(1, -(-n // cols))
    out = np.zeros((rows * h * 8, cols * w * 8), np.uint8)
    for i, t in enumerate(tiles):
        c, k = divmod(i, w * h)
        y, x = (c // cols * h + k // w) * 8, (c % cols * w + k % w) * 8
        out[y:y + 8, x:x + 8] = t
    return out


def save_indexed(path, px, pal):
    """palette PNG: pixel values stay the original colour numbers. pal: (16, 4) array"""
    from PIL import Image
    p = Image.new("P", (px.shape[1], px.shape[0]))
    p.frombytes(px.tobytes())
    p.putpalette([int(v) for c in pal for v in c[:3]])
    p.save(path, transparency=0)


def save_rgba(path, px):
    from PIL import Image
    Image.fromarray(px).save(path)


def write_json(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)


def subdir(*parts):
    p = os.path.join(*parts)
    os.makedirs(p, exist_ok=True)
    return p
