"""Sprites at two thirds of their size, cut into 8 x 16 hardware sprites of three colours each."""
import struct

import numpy as np
from PIL import Image

import quantize as Q
from anims import Banks, frame_image
from common import u16

MAX_PIECES = 16

# Three colours per hardware sprite are too few to leave the choice to averages: red clothes and pink skin would become the
# same shade. The Kongs therefore get two palettes each, picked by hand, and every piece uses the one that suits it better.
KONG_COLOURS = {
    "DK": [[(56, 24, 0), (184, 92, 16), (248, 176, 136)], [(56, 24, 0), (232, 136, 32), (255, 220, 200)]],
    "DIDDY": [[(88, 16, 16), (224, 24, 24), (248, 168, 128)], [(88, 16, 16), (208, 88, 64), (255, 224, 200)]],
}
ITEM_COLOURS = [[(104, 56, 0), (248, 200, 32), (255, 255, 255)]]
WOOD_COLOURS = [[(64, 28, 8), (208, 104, 32), (240, 32, 24)]]


def shrink(im, origin, least=.5):
    """(RGB, mask, origin) at two thirds. The origin stays on a whole pixel"""
    ox, oy = origin
    px, py = -ox % 3, -oy % 3
    w, h = im.width + px, im.height + py
    a = np.zeros((h + -h % 3, w + -w % 3, 4), np.float32)
    a[py:py + im.height, px:px + im.width] = np.asarray(im)
    H, W = a.shape[0] * 2 // 3, a.shape[1] * 2 // 3
    al = a[:, :, 3] / 255
    # every new pixel covers one and a half old ones: weights 1 and 1/2 on two neighbours
    k = np.arange(max(H, W))
    lo, hi = np.where(k % 2, k // 2 * 3 + 2, k // 2 * 3), k // 2 * 3 + 1
    wl, wh = 1.0, .5
    rows, cols = [(lo[:H], wl), (hi[:H], wh)], [(lo[:W], wl), (hi[:W], wh)]
    tot, rgb, cand = np.zeros((H, W)), np.zeros((H, W, 3)), []
    for r, wr in rows:
        for c, wc in cols:
            m, p = al[np.ix_(r, c)] * wr * wc, a[np.ix_(r, c)][:, :, :3]
            tot += m
            rgb += p * m[:, :, None]
            cand.append((p, m > 0))
    mean = rgb / np.maximum(tot, .01)[:, :, None]
    # half the average, half the source pixel nearest to it: keeps edges and small details from going grey
    best, near = np.full((H, W), np.inf), mean.copy()
    for p, m in cand:
        d = np.where(m, ((p - mean) ** 2).sum(2), np.inf)
        near = np.where((d < best)[:, :, None], p, near)
        best = np.minimum(best, d)
    return (mean + near) / 2, tot > 2.25 * least, ((ox + px) * 2 // 3, (oy + py) * 2 // 3)


THIN = (0x43,)                                  # the golden ostrich has a neck of one pixel


def darker(im):
    a = np.asarray(im).copy()
    a[:, :, :3] = a[:, :, :3] * .45
    return Image.fromarray(a)


# letters for signs whose own are too fine to survive the smaller size
FONT = {"E": ("###", "#..", "##.", "#..", "###"), "X": ("#.#", "#.#", ".#.", "#.#", "#.#"), "I": ("#",) * 5,
        "T": ("###", ".#.", ".#.", ".#.", ".#."), ">": (".....#...", ".....##..", "########.", "#########", "########.", ".....##..", ".....#...")}
FACE = (1, 3, 7)                                # of the board: left, top and height


def word(rgb, m, text):
    """writes on a wooden board: letters as white pieces of their own on a dark face, or a red arrow on the wood"""
    on = np.array([list(".".join(FONT[c][y] for c in text)) for y in range(len(FONT[text[0]]))]) == "#"
    x, y, h = FACE
    mark = m & (rgb[:, :, 2] > (90 if text != ">" else 0)) & (np.arange(len(m)) < y + h + 1)[:, None]
    rgb = np.where(mark[:, :, None], np.float32((208, 104, 32)), rgb)           # the old letters or the old arrow go
    if text == ">":
        rgb[y:y + on.shape[0], x + 3:x + 3 + on.shape[1]][on] = 240, 32, 24
        return rgb, []
    dark = np.zeros_like(m)
    dark[y:y + h, x:x + on.shape[1] + 2] = True
    rgb = np.where((dark & m)[:, :, None], np.float32((64, 28, 8)), rgb)
    white = np.full(on.shape + (3,), 255, np.float32)
    return rgb, [(x + 1 + i, y + 1, block(white, i, 0), block(on, i, 0)) for i in range(0, on.shape[1], 8)]


def cut(mask):
    """top left corners of the 8 x 16 pieces that cover the mask, with as few pieces as possible"""
    H, W = mask.shape
    best = None
    for off in range(8):
        out = []
        for x in range(off - 8 if off else 0, W, 8):
            col = mask[:, max(0, x):x + 8].any(1)
            y = 0
            while y < H:
                if col[y]:
                    out.append((x, y))
                    y += 16
                else:
                    y += 1
        if best is None or len(out) < len(best):
            best = out
    return best


def block(arr, x, y, fill=0):
    """16 x 8 cut-out that may reach over the edge"""
    out = np.full((16, 8) + arr.shape[2:], fill, arr.dtype)
    y1, x0, x1 = min(arr.shape[0], y + 16), max(0, x), min(arr.shape[1], x + 8)
    out[:y1 - y, x0 - x:x1 - x] = arr[y:y1, x0:x1]
    return out


class Sprites:
    def __init__(self, ver):
        self.b, self.frames, self.cache = Banks(ver), [], {}

    def picture(self, bank, anim, frame, over=None):
        an = self.b.anims(bank) if bank not in self.cache else self.cache[bank]
        self.cache[bank] = an
        im, o = frame_image(an[anim][frame], self.b.palette(over if isinstance(over, int) else u16(self.b.raw(bank), 0)))
        if isinstance(over, tuple):                                # another sprite on top, middle on middle
            t, _ = self.picture(*over)
            im = darker(im)                     # so that the one on top stands out with three colours
            im.alpha_composite(t.crop(t.getbbox()), ((im.width - t.getbbox()[2] + t.getbbox()[0]) // 2, (im.height - t.getbbox()[3] + t.getbbox()[1]) // 2))
        return im, o

    def add(self, group, bank, anim, frame, over=None, still=False, wide=None):
        """number of the converted frame"""
        key = (group, bank, anim, frame, over, still)
        for i, f in enumerate(self.frames):
            if f["key"] == key:
                return i
        im, o = self.picture(bank, anim, frame, None if isinstance(over, str) else over)
        box = im.getbbox() or (0, 0, 1, 1)
        im, o = im.crop(box), (o[0] - box[0], o[1] - box[1])
        if wide:                                # squeezed to a width, for things that must be a single piece
            f = wide * 1.5 / im.width
            o = (round(o[0] * f), o[1])
            im = im.resize((round(im.width * f), im.height), 1)
        rgb, m, o = shrink(im, o, .25 if group == "ITEM" and bank in THIN else .5)
        ys, xs = np.where(m)
        rgb, m = rgb[ys.min():ys.max() + 1, xs.min():xs.max() + 1], m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
        o = (o[0] - xs.min(), o[1] - ys.min())
        top = []
        if isinstance(over, str):
            rgb, top = word(rgb, m, over)
        ps = top + [(x, y, block(rgb, x, y), block(m, x, y)) for x, y in cut(m)]
        assert len(ps) <= MAX_PIECES, (key, len(ps))
        self.frames.append({"key": key, "group": group, "pieces": ps, "origin": o})
        return len(self.frames) - 1

    def finish(self, groups, log):
        """choose the palettes. groups: {name: (first own palette, its colours or None, other palettes it may use)}

        Groups that never meet on the screen may name the same palette: self.colours keeps what each of them wants there.
        """
        self.pals, self.colours = np.zeros((8, 4, 3), np.float32), {}
        for g, (first, fixed, also) in groups.items():
            mine = [f for f in self.frames if f["group"] == g]
            if first is not None:
                fixed = self.learn([p for f in mine for p in f["pieces"]], 1) if fixed is None else fixed
                self.pals[first:first + len(fixed), 1:] = Q.snap(np.array(fixed, np.float32))
                self.colours[g] = self.pals[first].copy()
            use = list(range(first, first + len(fixed)) if first is not None else []) + list(also)
            for f in mine:
                f["pals"], f["out"] = self.pals.copy(), []
                for x, y, rgb, m in f["pieces"]:
                    d = (((rgb[:, :, None, None] - self.pals[use, 1:][None, None]) * Q.WEIGHT) ** 2).sum(4)
                    p = int((d.min(3) * m[:, :, None]).sum((0, 1)).argmin())
                    f["out"].append((x - f["origin"][0], y - f["origin"][1], use[p], np.where(m, d[:, :, p].argmin(2) + 1, 0)))
        log("  %d frames, %d pieces at most" % (len(self.frames), max(len(f["out"]) for f in self.frames)))

    @staticmethod
    def learn(ps, n):
        """n palettes of three colours for these pieces"""
        px = [(rgb[m] * Q.WEIGHT).astype(np.float32) for _, _, rgb, m in ps]
        f = np.array([np.concatenate([p.mean(0), p.std(0)]) for p in px])
        lab = ((f[:, None] - Q.kmeans(f, np.ones(len(f)), n, 20, 3)[None]) ** 2).sum(2).argmin(1)
        rng = np.random.default_rng(3)
        for _ in range(8):
            pals = []
            for p in range(n):
                q = np.concatenate([x for x, l in zip(px, lab) if l == p] or [np.concatenate(px)])
                q = q[rng.choice(len(q), min(len(q), 6000), replace=False)]
                pals.append(Q.kmeans(q, np.ones(len(q)), 3, 15, 5))
            lab = np.array([np.argmin([((x[:, None] - p[None]) ** 2).sum(2).min(1).sum() for p in pals]) for x in px])
        return [p / Q.WEIGHT for p in pals]

    @staticmethod
    def tiles(f):
        return b"".join(Q.pack2(ix[:8]) + Q.pack2(ix[8:]) for _, _, _, ix in f["out"])

    @staticmethod
    def layout(f):
        return b"".join(struct.pack("<2bB", y, x, p) for x, y, p, _ in f["out"])

    def preview(self, f):
        """RGBA picture of the converted frame"""
        x0, y0 = min(p[0] for p in f["out"]), min(p[1] for p in f["out"])
        w, h = max(p[0] for p in f["out"]) + 8 - x0, max(p[1] for p in f["out"]) + 16 - y0
        out = np.zeros((h, w, 4), np.uint8)
        for x, y, p, ix in reversed(f["out"]):
            s = np.s_[y - y0:y - y0 + 16, x - x0:x - x0 + 8]
            out[s] = np.where(ix[:, :, None] > 0, np.dstack([f["pals"][p][ix], np.full(ix.shape, 255)]), out[s])
        return out
