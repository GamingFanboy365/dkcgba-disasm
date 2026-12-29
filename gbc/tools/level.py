"""Jungle Hijinxs at two thirds of its size: background, ground, objects and bananas.

A GBA background block is 24 x 24 pixels. At two thirds it is 16 x 16, which is exactly 2 x 2 tiles, and the 240 pixels of
the GBA screen become the 160 of the Game Boy Color.
"""
import struct

import numpy as np

import quantize as Q
from actors import bananas, placements
from common import u16
from extract_backgrounds import draw_layer
from extract_levels import zones
from gfx import Assets
from rooms import SIZE, table

ROOM = 0
WINDOW = 24                     # tile columns that are in video memory together
SLOTS = 512                     # background tiles that fit
ORDER = (1, 3, 0)               # layers from back to front; layer 2 is the foreground, which the port leaves out


def backdrop(ver, room, order, size=None):
    """the layers of a room drawn on top of each other, as RGB"""
    a = Assets(ver)
    o = table(a.d) + room * SIZE
    pal = a.palette(u16(a.d, o + 4)).reshape(-1, 4)
    out = None
    for n in order:
        b, t, m = struct.unpack_from("<3H", a.d, o + 0x10 + 0x14 * n)
        px, _, _ = draw_layer(a, b, t, m)
        img = pal[px]
        if out is None:
            if size is None:
                b0, t0, m0 = struct.unpack_from("<3H", a.d, o + 0x10 + 0x14 * order[-1])
                w, h = struct.unpack_from("<2H", a.unpacked(3, m0))
                size = (h * 24, w * 24)
            out = np.tile(pal[0, :3], size + (1,)).astype(np.float32)
        img = np.tile(img, (-(-size[0] // img.shape[0]), -(-size[1] // img.shape[1]), 1))[:size[0], :size[1]]
        out = np.where(img[:, :, 3:] > 127, img[:, :, :3], out)
    return out


class Terrain:
    """ground height per pixel column, in Game Boy Color pixels. 255 = nothing there"""

    def __init__(self, ver, width):
        a = Assets(ver)
        o = table(a.d) + ROOM * SIZE
        self.zones = zones(a.unpacked(5, u16(a.d, o + 6)))[1]
        self.width = width
        self.solid = np.full(width, 255)
        self.ledges = np.full((width, 3), 255)
        self.cam = np.zeros((width // 8, 2), int)
        self.build()

    @staticmethod
    def spans(pts, x):
        """heights where the vertical line at x crosses the outline, in pairs"""
        ys = []
        for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
            if (x0 <= x) != (x1 <= x):
                ys.append(y0 + (y1 - y0) * (x - x0) / (x1 - x0))
        ys.sort()
        return list(zip(ys[::2], ys[1::2]))

    def build(self):
        ground = [z["points"] for z in self.zones if z["type"] == 0x303 and len(z["points"]) > 2]
        ledge = [z["points"] for z in self.zones if z["type"] == 0x301 and len(z["points"]) > 2]
        limit = [z["points"] for z in self.zones if z["type"] == 0x10 and len(z["points"]) > 2]
        for c in range(self.width):
            x = c * 1.5 + .75
            s = [a for z in ground for a, b in self.spans(z, x)]
            if s:
                self.solid[c] = max(1, min(254, round(min(s) / 1.5)))
            t = sorted(set(round(a / 1.5) for z in ledge for a, b in self.spans(z, x)))
            t = [y for y in t if y < self.solid[c]][:3]
            self.ledges[c, :len(t)] = t
        for c in range(self.width // 8):
            top, bottom = 0, 256
            for z in limit:
                for a, b in self.spans(z, c * 12 + 6):
                    if a > 192:
                        bottom = min(bottom, round(a / 1.5))
                    else:
                        top = max(top, round(b / 1.5))
            self.cam[c] = min(top, 112), max(0, min(112, bottom - 144))
        # smooth the limits a little so that the camera does not jump
        for k in (0, 1):
            v = np.pad(self.cam[:, k], 6, "edge")
            self.cam[:, k] = np.convolve(v, np.ones(13) / 13, "valid").round()

    def blob(self):
        out = bytearray()
        for c in range(self.width):
            out += bytes([int(self.solid[c])] + [int(v) for v in self.ledges[c]])
        return bytes(out), bytes(int(v) for v in self.cam[:, 0]), bytes(int(v) for v in self.cam[:, 1])


def flips(ix):
    """(smallest form of a tile, attribute bits that turn it back)"""
    g = ix.reshape(8, 8)
    forms = [(g.tobytes(), 0), (g[:, ::-1].tobytes(), 0x20), (g[::-1].tobytes(), 0x40), (g[::-1, ::-1].tobytes(), 0x60)]
    return min(forms)


def background(ver, terrain, log):
    """(palettes, column records of 128 bytes, tile data, picture for a check)"""
    rgb = Q.two_thirds(backdrop(ver, ROOM, ORDER))
    H, W = rgb.shape[0] // 8, rgb.shape[1] // 8
    # rows that the camera never shows are blanked, so they need no tiles
    for c in range(W):
        lo = terrain.cam[max(0, c - 21):c + 22, 0].min() // 8
        hi = (terrain.cam[max(0, c - 21):c + 22, 1].max() + 143) // 8
        rgb[:lo * 8, c * 8:c * 8 + 8] = 0
        rgb[(hi + 1) * 8:, c * 8:c * 8 + 8] = 0
    pals, lab, ix = Q.reduce_picture(rgb)
    ids, forms, cell, turn = {}, [], np.zeros(H * W, int), np.zeros(H * W, int)
    for i in range(H * W):
        f, t = flips(ix[i])
        # the same pattern in another palette is still the same tile
        if f not in ids:
            ids[f] = len(forms)
            forms.append(np.frombuffer(f, np.uint8))
        cell[i], turn[i] = ids[f], t
    log("  %d x %d tiles, %d different" % (W, H, len(forms)))
    forms = np.array(forms)
    cell, turn, lab = cell.reshape(H, W), turn.reshape(H, W), lab.reshape(H, W)
    merged = squeeze(cell, turn, lab, forms, pals)
    log("  %d tiles replaced by a similar one so that every %d columns fit" % (merged, WINDOW))
    slot = assign(cell)
    used = sorted(set(cell.ravel()))
    number = {t: i for i, t in enumerate(used)}
    data = b"".join(Q.pack2(forms[t]) for t in used)
    cols = []
    for c in range(W):
        s, d = slot[:, c], [number[t] for t in cell[:, c]]
        cols.append(bytes(int(v) & 255 for v in s) + bytes(int(lab[r, c]) | int(turn[r, c]) | (int(s[r]) >> 8) << 3 for r in range(H))
                    + bytes(v & 255 for v in d) + bytes(v >> 8 for v in d))
    # what the screen will show
    see = np.zeros((H * 8, W * 8, 3), np.uint8)
    for r in range(H):
        for c in range(W):
            g = forms[cell[r, c]].reshape(8, 8)
            g = g[:, ::-1] if turn[r, c] & 0x20 else g
            g = g[::-1] if turn[r, c] & 0x40 else g
            see[r * 8:r * 8 + 8, c * 8:c * 8 + 8] = pals[lab[r, c]][g]
    log("  %d tiles kept" % len(used))
    return pals, cols, data, see


def squeeze(cell, turn, lab, forms, pals):
    """merge similar tiles until no window of columns needs more than SLOTS tiles"""
    W, merged = cell.shape[1], 0
    # how a pattern looks depends on the palettes it is used with; compare brightness patterns per palette
    look = {}

    def seen(t):
        if t not in look:
            r, c = np.argwhere(cell == t)[0]
            look[t] = (pals[lab[r, c]][forms[t]] * Q.WEIGHT).ravel()
        return look[t]

    use = {}
    for t, n in zip(*np.unique(np.stack([cell, lab], 2).reshape(-1, 2), axis=0, return_counts=True)):
        use.setdefault(int(t[0]), {})[int(t[1])] = int(n)
    while True:
        sizes = [len(np.unique(cell[:, c:c + WINDOW])) for c in range(W - WINDOW + 1)]
        c = int(np.argmax(sizes))
        extra = sizes[c] - SLOTS
        if extra <= 0:
            return merged
        ts = np.unique(cell[:, c:c + WINDOW])
        cnt = np.array([(cell == t).sum() for t in ts], float)
        F = np.stack([seen(int(t)) for t in ts]).astype(np.float32)
        n2 = (F ** 2).sum(1)
        D = np.maximum(n2[:, None] + n2[None] - 2 * F @ F.T, 0)
        cost = D * cnt[:, None]                    # replacing row by column
        np.fill_diagonal(cost, np.inf)
        same = np.array([[bool(set(use[int(a)]) <= set(use[int(b)])) for b in ts] for a in ts])
        cost[~same] *= 3
        gone, todo = set(), max(1, extra // 3)
        for k in np.argsort(cost, axis=None):
            a, b = divmod(int(k), len(ts))
            if a in gone or b in gone:
                continue
            ta, tb = int(ts[a]), int(ts[b])
            cell[cell == ta] = tb
            for p, n in use[ta].items():
                use[tb][p] = use[tb].get(p, 0) + n
            gone.add(a)
            merged += 1
            todo -= 1
            if not todo:
                break


def assign(cell):
    """a video memory slot per cell. Tiles that are ever in the same window never share one"""
    H, W = cell.shape
    slot, home, last, owner = np.zeros((H, W), int), {}, {}, [None] * SLOTS
    for c in range(W):
        need = [int(t) for t in np.unique(cell[:, c])]
        for t in need:
            if t in last and c - last[t] >= WINDOW:
                if owner[home[t]] == t:
                    owner[home[t]] = None
                del last[t]
        for t in list(last):
            if c - last[t] >= WINDOW:
                owner[home[t]] = None
                del last[t]
        for t in need:
            if t not in last:
                h = home.get(t)
                if h is None or owner[h] is not None:
                    h = owner.index(None)
                home[t], owner[h] = h, t
            last[t] = c
        for r in range(H):
            slot[r, c] = home[int(cell[r, c])]
    return slot


KINDS = {27: "GNAWTY", 119: "GNAWTY", 2: "KRITTER", 68: "KRITTER", 28: "KLUMP", 40: "NECKY", 66: "BARREL", 65: "DKBARREL",
         14: "CONTINUE", 7: "BALLOON", 8: "BALLOON", 227: "BALLOON", 10: "LETTER", 11: "LETTER", 12: "LETTER", 13: "LETTER",
         24: "SIGN", 25: "SIGN", 146: "EXIT"}
TYPES = ["NONE", "KONG", "GNAWTY", "KRITTER", "KLUMP", "NECKY", "NUT", "BARREL", "DKBARREL", "CONTINUE", "BALLOON", "LETTER", "SIGN", "EXIT"]


def objects(ver):
    """8 bytes each, from left to right: type, x (u16), y, extra, speed, way to the left, way to the right"""
    out = []
    for c, flags, raw in placements(ver)[ROOM][2]:
        if c not in KINDS:
            continue
        x, y = struct.unpack_from("<2h", raw, 4)
        kind, extra, speed, left, right = KINDS[c], 0, 0, 0, 0
        if c in (27, 28):
            rng, rl, speed = struct.unpack_from("<3h", raw, 12)
            left, right = min(255, rl * 2 // 3), min(255, (rng - rl) * 2 // 3)
        elif c == 2:
            rng, rl, speed = struct.unpack_from("<3h", raw, 12)
            left, right = min(255, rl * 2 // 3), min(255, (rng - rl) * 2 // 3)
        elif c in (119, 68):
            speed = struct.unpack_from("<h", raw, 12)[0]
        elif kind == "LETTER":
            extra = c - 10
        elif kind == "BALLOON":
            extra = {7: 1, 8: 2, 227: 3}[c]
        elif kind == "SIGN":
            extra = c - 24
        extra |= 0x80 if flags & 1 else 0
        out.append((round(x / 1.5), TYPES.index(kind), max(0, min(255, round(y / 1.5))), extra, min(255, max(0, speed) * 2 // 3), left, right))
    out.sort()
    return b"".join(struct.pack("<BH5B", t, max(0, x), y, e, s, l, r) for x, t, y, e, s, l, r in out), len(out), out


def banana_list(ver):
    """4 bytes each: x (u16) and y of the middle, 1 for a bunch"""
    b = sorted((round((x + 8) / 1.5), round((y + 3) / 1.5), int(big)) for x, y, big in bananas(ver)[ROOM])
    return b"".join(struct.pack("<HBB", x, y, k) for x, y, k in b), len(b)
