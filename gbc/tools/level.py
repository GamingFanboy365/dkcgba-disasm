"""Jungle Hijinxs and the small rooms that belong to it, at two thirds of their size: background, ground, objects, bananas.

A GBA background block is 24 x 24 pixels. At two thirds it is 16 x 16, which is exactly 2 x 2 tiles, and the 240 pixels of
the GBA screen become the 160 of the Game Boy Color.

All rooms lie side by side in one world, each at a multiple of 256 pixels and with a gap before the next one. The engine only
has to know between which two places the camera may move.
"""
from collections import namedtuple
import struct

import numpy as np

import quantize as Q
from actors import bananas, placements
from common import u16
from extract_backgrounds import draw_layer
from extract_levels import paths, zones
from gfx import Assets
from rooms import SIZE, table

WINDOW = 24                     # tile columns that are in video memory together
SLOTS = 512                     # background tiles that fit

# name, GBA room, layers from back to front, first tile column in the world, width in tiles, pixels moved down.
# Rooms lower than the 144 lines of the screen get a dark border above and below.
Room = namedtuple("Room", "name number order column width down")
ROOMS = [Room("LEVEL", 0, (1, 3, 0), 0, 336, 0),
         Room("CAVE", 45, (1, 3, 0), 352, 64, 8),
         Room("GROVE", 44, (1, 3, 0), 448, 20, 8),
         Room("HOUSE", 115, (1, 0), 480, 20, 16),
         Room("HOARD", 152, (1, 3, 2, 0), 512, 20, 16),
         Room("BRIDGE", 131, (1, 2, 3, 0), 544, 30, 0)]
COLUMNS = 576
PATHS = 10                      # field of a GBA room: its paths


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
    """ground per pixel column of the world, in Game Boy Color pixels: solid ground, two ledges (255 = nothing there), and the
    ceiling (0 = none)"""

    def __init__(self, ver):
        self.a = Assets(ver)
        self.solid = np.full(COLUMNS * 8, 255)
        self.ledges = np.full((COLUMNS * 8, 2), 255)
        self.ceiling = np.zeros(COLUMNS * 8, int)
        self.cam = np.zeros((COLUMNS, 2), int)
        for r in ROOMS:
            self.build(r)

    @staticmethod
    def spans(pts, x):
        """heights where the vertical line at x crosses the outline, in pairs"""
        ys = []
        for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
            if (x0 <= x) != (x1 <= x):
                ys.append(y0 + (y1 - y0) * (x - x0) / (x1 - x0))
        ys.sort()
        return list(zip(ys[::2], ys[1::2]))

    def build(self, room):
        o = table(self.a.d) + room.number * SIZE
        zs = [z for z in zones(self.a.unpacked(5, u16(self.a.d, o + 6)))[1] if len(z["points"]) > 2 and not z["flags"]]
        ground, ledge, slope, limit = ([z["points"] for z in zs if z["type"] == t] for t in (0x303, 0x301, 0x103, 0x10))
        first = room.column * 8
        for c in range(room.width * 8):
            x = c * 1.5 + .75
            solid = [y for z in ground for y in self.spans(z, x)]
            # what hangs from above is a ceiling, not ground. The big level has none
            hang = [b for a, b in solid if room.number and a <= 0 and b < 150]
            stand = [a for a, b in solid if not (room.number and a <= 0 and b < 150)]
            if stand:
                self.solid[first + c] = max(1, min(254, round(min(stand) / 1.5) + room.down))
            if hang:
                self.ceiling[first + c] = max(0, round(max(hang) / 1.5) + room.down)
            t = sorted(set(round(a / 1.5) + room.down for z in ledge + slope for a, b in self.spans(z, x)))
            t = [y for y in t if y < self.solid[first + c]]
            assert len(t) <= 2
            self.ledges[first + c, :len(t)] = t
        cam = self.cam[room.column:room.column + room.width]
        if room.number == 0:
            for c in range(room.width):
                top, bottom = 0, 256
                for z in limit:
                    for a, b in self.spans(z, c * 12 + 6):
                        if a > 192:
                            bottom = min(bottom, round(a / 1.5))
                        else:
                            top = max(top, round(b / 1.5))
                cam[c] = min(top, 112), max(0, min(112, bottom - 144))
            # smooth the limits a little so that the camera does not jump
            for k in (0, 1):
                cam[:, k] = np.convolve(np.pad(cam[:, k], 6, "edge"), np.ones(13) / 13, "valid").round()
        elif room.name == "BRIDGE":
            cam[:, 1] = 112

    def blob(self):
        g = np.concatenate([self.solid[:, None], self.ledges, self.ceiling[:, None]], 1).astype(np.uint8)
        return g.tobytes(), bytes(int(v) for v in self.cam[:, 0]), bytes(int(v) for v in self.cam[:, 1])


def flips(ix):
    """(smallest form of a tile, attribute bits that turn it back)"""
    g = ix.reshape(8, 8)
    forms = [(g.tobytes(), 0), (g[:, ::-1].tobytes(), 0x20), (g[::-1].tobytes(), 0x40), (g[::-1, ::-1].tobytes(), 0x60)]
    return min(forms)


def background(ver, terrain, log):
    """([palettes of a room], column records of 128 bytes, tile data, picture for a check)"""
    ids, forms, rooms = {}, [], []
    for room in ROOMS:
        rgb = Q.two_thirds(backdrop(ver, room.number, room.order))[:256 - room.down]
        rgb = rgb[:106] if room.name == "HOUSE" else rgb        # the GBA never shows what is below
        wide = min(room.width * 8, rgb.shape[1])
        full = np.zeros((256, -(-room.width // 32) * 256, 3), np.float32)
        full[room.down:room.down + rgb.shape[0], :wide] = rgb[:, :wide]
        if room.name in ("CAVE", "GROVE"):          # 128 lines: the edges go on for the 8 that are missing above and below
            full[:8, :wide] = rgb[7::-1, :wide]
            full[136:144, :wide] = rgb[:-9:-1, :wide]
        rgb = full
        H, W = 32, rgb.shape[1] // 8
        if room.number == 0:                        # rows that the camera never shows are blanked, so they need no tiles
            for c in range(room.width):
                near = terrain.cam[max(0, c - 21):min(room.width, c + 22)]
                rgb[((near[:, 1].max() + 143) // 8 + 1) * 8:, c * 8:c * 8 + 8] = 0
        pals, lab, ix = Q.reduce_picture(rgb)
        cell, turn = np.zeros(H * W, int), np.zeros(H * W, int)
        for i in range(H * W):
            f, t = flips(ix[i])
            if f not in ids:                        # the same pattern in another palette is still the same tile
                ids[f] = len(forms)
                forms.append(np.frombuffer(f, np.uint8))
            cell[i], turn[i] = ids[f], t
        rooms.append([room, pals, cell.reshape(H, W), turn.reshape(H, W), lab.reshape(H, W)])
    forms = np.array(forms)
    for room, pals, cell, turn, lab in rooms:
        n = len(np.unique(cell))
        merged = squeeze(cell, turn, lab, forms, pals)
        log("  %s: %d x %d tiles, %d different, %d of them replaced by a similar one" % (room.name, cell.shape[1], cell.shape[0], n, merged))
    used = sorted(set(int(t) for r in rooms for t in np.unique(r[2])))
    number = {t: i for i, t in enumerate(used)}
    data = b"".join(Q.pack2(forms[t]) for t in used)
    blank = bytes(128)
    cols, see = [blank] * COLUMNS, np.zeros((256, COLUMNS * 8, 3), np.uint8)
    for room, pals, cell, turn, lab in rooms:
        slot = assign(cell)
        for c in range(cell.shape[1]):
            s, d = slot[:, c], [number[int(t)] for t in cell[:, c]]
            cols[room.column + c] = (bytes(int(v) & 255 for v in s)
                                     + bytes(int(lab[r, c]) | int(turn[r, c]) | (int(s[r]) >> 8) << 3 for r in range(32))
                                     + bytes(v & 255 for v in d) + bytes(v >> 8 for v in d))
            for r in range(32):                     # what the screen will show
                g = forms[cell[r, c]].reshape(8, 8)
                g = g[:, ::-1] if turn[r, c] & 0x20 else g
                g = g[::-1] if turn[r, c] & 0x40 else g
                see[r * 8:r * 8 + 8, (room.column + c) * 8:(room.column + c) * 8 + 8] = pals[lab[r, c]][g]
    log("  %d tiles kept" % len(used))
    return [r[1] for r in rooms], cols, data, see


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
         14: "CONTINUE", 7: "BALLOON", 8: "BALLOON", 227: "BALLOON", 229: "BALLOON", 10: "LETTER", 11: "LETTER", 12: "LETTER", 13: "LETTER",
         24: "SIGN", 25: "SIGN", 23: "CRATE", 17: "TOKEN", 103: "STRAW", 105: "WALL", 241: "CLIFF", 70: "TIRE", 26: "HOARDSIGN",
         50: "BUTTERFLY", 51: "BIRD", 54: "LIZARD", 63: "BLAST"}
TYPES = ["NONE", "KONG", "GNAWTY", "KRITTER", "KLUMP", "NECKY", "NUT", "BARREL", "DKBARREL", "CONTINUE", "BALLOON", "LETTER", "SIGN",
         "KEG", "BUNCH", "RAMBI", "CRATE", "TOKEN", "STRAW", "WALL", "CLIFF", "TIRE", "HOARDSIGN", "BUTTERFLY", "BIRD", "LIZARD", "BLAST",
         "WARP", "REEL"]
# the three barrels of the bonus game, put there by a controller of the GBA game
REELS = (72, 122, 172)

# song of sound.inc per room
SONG = {"LEVEL": 0, "CAVE": 4, "GROVE": 4, "HOUSE": 4, "HOARD": 4, "BRIDGE": 5}

# ways into a room: number of the picture shown before (0 = none), room, GBA position, looks to the left, and how the Kong comes in:
# STAND, RUN (frames, speed), SAD (the same, then he sees that the bananas are gone), SHOT (frames hidden, speed, frames
# without steering, frames without falling)
RUN = 2.5
DOORS = [("HOUSE", 0, "HOUSE", 311, 105, 1, "RUN", 48, -RUN, 0, 0, 0),
         ("HOARD", 0, "HOARD", 299, 127, 1, "SAD", 44, -RUN, 0, 0, 0),
         ("CAVE", 1, "CAVE", -59, 131, 0, "RUN", 40, RUN, 0, 0, 0),
         ("GROVE", 2, "GROVE", -42, 160, 0, "RUN", 40, RUN, 0, 0, 0),
         ("BRIDGE", 3, "BRIDGE", 27, 321, 0, "STAND", 0, 0, 0, 0, 0),
         ("START", 0, "LEVEL", 36, 112, 0, "SHOT", 10, 1.367, -3.21, 1, 0),
         ("FROM_HOARD", 0, "LEVEL", 102, 253, 0, "STAND", 0, 0, 0, 0, 0),
         ("FROM_CAVE", 0, "LEVEL", 3065, 206, 0, "SHOT", 1, 1.5625, -3.67, 26, 26),
         ("FROM_BONUS", 0, "LEVEL", 3278, 132, 0, "SHOT", 10, 0, 3.5, 10, 10),
         ("DONE", 0, "LEVEL", 0, 0, 0, "STAND", 0, 0, 0, 0, 0)]
MODES = ("STAND", "RUN", "SAD", "SHOT")

# places where something happens when the Kong's feet get there: kind, door, GBA position, middle and reach of the place around it.
# The buried items come from the ROM's list
SPOT_KINDS = ("DOOR", "WALL", "WARP", "BURIED")
SPOTS = {"LEVEL": [("DOOR", "HOUSE", 9, 90, 8, 12, 16), ("DOOR", "HOARD", 70, 233, 8, 12, 16), ("WARP", "BRIDGE", 466, 150, 1, 17, 15),
                   ("WALL", "CAVE", 2671, 284, 12, 12, 13), ("WALL", "GROVE", 3225, 333, 12, 12, 13), ("DOOR", "DONE", 3987, 320, 2, 12, 16)],
         "CAVE": [("DOOR", "FROM_CAVE", 754, 112, 5, 12, 19)], "HOUSE": [("DOOR", "START", 211, 90, 5, 12, 19)],
         "BRIDGE": [("DOOR", "FROM_BONUS", 347, 308, 5, 12, 19)], "HOARD": [], "GROVE": []}


def place(room, x, y):
    return room.column * 8 + round(x / 1.5), max(0, min(255, round(y / 1.5) + room.down))


def doors():
    """16 bytes per way into a room"""
    by, out = {r.name: r for r in ROOMS}, b""
    for name, goal, room, x, y, left, mode, wait, vx, vy, lock, hover in DOORS:
        px, py = place(by[room], x, y)
        out += struct.pack("<2BH4B2h4B", ROOMS.index(by[room]), goal, px, py, 32 * left, MODES.index(mode), wait,
                           round(vx * 512 / 3), round(vy * 512 / 3), lock, hover, 0, 0)
    return out


def spots(ver):
    """8 bytes each: x, y, kind, door, half width, half height, 0. Also returns (first, number) per room"""
    every, parts = [], []
    names = [d[0] for d in DOORS]
    for room in ROOMS:
        out = []
        for kind, door, x, y, down, w, h in SPOTS[room.name]:
            px, py = place(room, x, y)
            out.append((px, py + down, SPOT_KINDS.index(kind), names.index(door), w, h))
        for c, flags, raw in placements(ver)[room.number][2]:
            if c == 238:
                out.append(place(room, *struct.unpack_from("<2h", raw, 4)) + (SPOT_KINDS.index("BURIED"), 0, 18, 18))
        parts.append((len(every), len(out)))
        every += out
    return b"".join(struct.pack("<H6B", *s, 0) for s in every), len(every), parts


def routes(ver):
    """{(room, first point): (start, number of the first leg)}, legs of 8 bytes: speed x, y, frames (255 = away), 0"""
    a, found, legs = Assets(ver), {}, b""
    n = 0
    for room in ROOMS:
        nodes = None
        for c, flags, raw in placements(ver)[room.number][2]:
            if c != 50:
                continue
            if nodes is None:
                nodes = {p["id"]: p for p in paths(a.unpacked(7, u16(a.d, table(a.d) + room.number * SIZE + PATHS)))}
            first, last = struct.unpack_from("<2h", raw, 8)
            at = nodes[first]
            found[room.number, at["id"]] = (at["x"], at["y"]), n
            for to in (nodes[i] for i in range(first + 1, last + 1)):
                dx, dy = to["x"] - at["x"], to["y"] - at["y"]
                t = max(abs(dx), abs(dy), 1)
                legs += struct.pack("<2h4B", round(dx / t * 512 / 3), round(dy / t * 512 / 3), t, 0, 0, 0)
                n, at = n + 1, to
            legs += struct.pack("<2h4B", -171, -171, 255, 0, 0, 0)
            n += 1
    return found, legs


def objects(ver):
    """8 bytes each, room by room from left to right: type, x (u16), y, extra, speed, way to the left, way to the right.
    Also returns (first, number) per room"""
    every, parts, flights = [], [], routes(ver)[0]
    for room in ROOMS:
        out = []
        if room.name == "GROVE":
            out += [place(room, x, 100)[:1] + (TYPES.index("REEL"), place(room, x, 100)[1], i, 0, 0, 0) for i, x in enumerate(REELS)]
        for c, flags, raw in placements(ver)[room.number][2]:
            if c not in KINDS:
                continue
            x, y = struct.unpack_from("<2h", raw, 4)
            kind, extra, speed, left, right = KINDS[c], 0, 0, 0, 0
            if c in (2, 27, 28):
                rng, rl, speed = struct.unpack_from("<3h", raw, 12)
                left, right = min(255, rl * 2 // 3), min(255, (rng - rl) * 2 // 3)
            elif c in (119, 68):
                speed = struct.unpack_from("<h", raw, 12)[0]
            elif kind == "LETTER":
                extra = c - 10
            elif kind == "BALLOON":
                extra = {7: 1, 8: 2, 227: 3, 229: 1}[c]
            elif kind == "SIGN":
                extra = struct.unpack_from("<h", raw, 8)[0]     # 0: the arrow, 1: EXIT
            elif kind == "STRAW":                       # bit 0: a steel keg is in it, bit 1: it flies to the right
                extra = struct.unpack_from("<h", raw, 10)[0] | (struct.unpack_from("<h", raw, 12)[0] > 0) << 1
            elif kind == "WALL":                        # its bit in wWalls
                extra = {45: 1, 44: 2}[struct.unpack_from("<h", raw, 10)[0]]
            elif kind == "CLIFF":
                extra = 4
            elif kind == "BUTTERFLY":
                (x, y), extra = flights[room.number, struct.unpack_from("<h", raw, 8)[0]]
            elif kind == "LIZARD":
                speed, left, right = 51, round((x - 3698) / 1.5), round((3743 - x) / 1.5)
            elif kind == "BIRD":
                speed = 0x180
            extra |= 0x80 if flags & 1 and kind in ("GNAWTY", "KRITTER", "KLUMP", "NECKY") else 0
            out.append((room.column * 8 + max(0, round(x / 1.5)), TYPES.index(kind), max(0, min(255, round(y / 1.5) + room.down)), extra,
                        min(255, max(0, speed) * 2 // 3), left, right))
        parts.append((len(every), len(out)))
        every += sorted(out)
    return b"".join(struct.pack("<BH5B", t, x, y, e, s, l, r) for x, t, y, e, s, l, r in every), len(every), parts


def banana_list(ver):
    """4 bytes each: x (u16) and y of the middle, 1 for a bunch. Also returns (first, number) per room"""
    every, parts = [], []
    for room in ROOMS:
        b = sorted((room.column * 8 + round((x + 8) / 1.5), round((y + 3) / 1.5) + room.down, int(big)) for x, y, big in bananas(ver).get(room.number, []))
        parts.append((len(every), len(b)))
        every += b
    return b"".join(struct.pack("<HBB", x, y, k) for x, y, k in every), len(every), parts
