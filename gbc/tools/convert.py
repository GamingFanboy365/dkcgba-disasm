#!/usr/bin/env python3
"""Makes the data of the Game Boy Color version from your own GBA ROM.

Usage: tools/convert.py [us|eu|jp] [output folder]

Reads ../baserom_<version>.gba with the tools of the disassembly. Nothing of the game is stored in this repository.
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "..", "tools")]

import numpy as np                                      # noqa: E402

import level                                            # noqa: E402
import music                                            # noqa: E402
import quantize as Q                                    # noqa: E402
import goal                                             # noqa: E402
import title                                            # noqa: E402
from common import ROM_BASE, load, u32                  # noqa: E402
from packer import Packer                               # noqa: E402
from sprites import ITEM_COLOURS, KONG_COLOURS, WOOD_COLOURS, Sprites                             # noqa: E402

# song numbers of the GBA game; the level plays its two songs in turn
SONGS = [("LEVEL", (0, 1), True), ("TITLE", (2,), True), ("LOST", (4,), False), ("DONE", (18,), False), ("BONUS", (6,), True), ("BRIDGE", (37,), True),
         ("GOAL", (16,), True), ("WARPGOAL", (38,), True), ("WON", (3,), False)]
HOLD, SPEED = 0xFF, 0                                   # clip stays on its last frame / speed set by the engine

# name, sequence in the GBA ROM, steps per frame in 1/256, plays again
KONG_CLIPS = [("IDLE", "Idle", 32, True), ("WALK", (2, 2), SPEED, True), ("RUN", (5, 1), SPEED, True), ("JUMP", "Jump", 128, False),
              ("LAND", "JumpLand", 128, False), ("ROLL", "Roll", 128, False), ("CROUCH", "Crouch", 64, True), ("BALL", "Ball", 128, True),
              ("DIE", "Die", 64, False), ("PICKUP", "BarrelPickUp", (255, 128), False), ("HOLD", "BarrelIdle", 32, True),
              ("HOLDWALK", "BarrelWalk", SPEED, True), ("THROW", "BarrelThrow", (145, 196), False), ("WIN", "Win", 64, True),
              ("SLAP", "GroundSlap", 128, False), ("RIDE", "RambiIdle", 32, True), ("RIDEWALK", "RambiWalk", SPEED, True),
              ("RIDEJUMP", "RambiJump", 128, False), ("RIDECHARGE", "RambiCharge", 128, False), ("LOSE", "Lose", 64, False)]

TOKENS = (0x43, 0x44, 0x42, 0x41)                       # the golden Expresso, Rambi, Enguarde and Winky
# name, animation bank, animation (or its number and the frames), steps per frame, plays again, sprite on top (or another palette, or a word on a board). The name up to _
# is the colour group
OTHER_CLIPS = [("GNAWTY", 0x2C, 2, 64, True, None), ("GNAWTY_DEAD", 0x2C, 0, 48, False, None),
               ("KRITTER", 0x27, 4, 128, True, None), ("KRITTER_DEAD", 0x27, 0, 96, False, None),
               ("KLUMP", 0x28, 3, 128, True, None), ("KLUMP_DEAD", 0x28, 0, 64, False, None), ("KLUMP_HIT", 0x28, 1, 0, False, None),
               ("NECKY", 0x2F, 0, 64, False, None), ("NECKY_DEAD", 0x2F, 2, 0, False, None),
               ("BARREL", 0x1C, 0, 0, False, None), ("DKBARREL", 0x1C, 0, 0, False, (0x23, 0, 4)), ("BARREL_ROLL", 0x1C, 2, 128, True, None),
               ("CONTINUE", 0x1D, 0, 40, True, None), ("BALLOON", 0x3A, 0, 40, True, None),
               ("GREENBALLOON", 0x3A, 0, 40, True, 0x4A), ("BLUEBALLOON", 0x3A, 0, 40, True, 0x49),
               ("SIGN_A", 0x40, 0, 0, False, ">"),
               ("SIGN_B", 0x40, 1, 0, False, "EXIT"), ("POOF", 0x0A, 0, 128, False, None),
               ("CRATE", 0x5B, (2, [0]), 0, False, None), ("RAMBI_IDLE", 5, (2, [0, 1, 2, 3, 4, 5, 4, 3, 2, 1]), 32, True, None),
               ("RAMBI_WALK", 5, 4, SPEED, True, None), ("RAMBI_JUMP", 5, (1, [0, 1, 2, 3]), 128, False, None),
               ("RAMBI_CHARGE", 5, (3, [0, 1, 2, 3, 4, 5, 6, 6, 6, 6, 6, 6, 7]), 128, False, None), ("RAMBI_HURT", 5, (0, [0]), 0, False, None),
               *(("TOKEN_%d" % i, bank, 0, 0, False, None) for i, bank in enumerate(TOKENS)),
               *(("REEL_%d" % i, 0x1C, 0, 0, False, (bank, 0, 0)) for i, bank in enumerate(TOKENS)),
               ("STRAW", 0x12, 0, 0, False, None), ("WALL", 0x15, 1, 0, False, None), ("WALL_CLIFF", 0x15, 0, 0, False, None),
               ("TIRE", 0x3F, (0, [6]), 0, False, None),
               ("TIRE_BOUNCE", 0x3F, (0, [1, 0, 0, 1, 2, 3, 5, 4, 3, 6, 2, 0, 2, 6, 3, 6, 2, 1, 0, 1, 2, 6, 2, 1, 2, 6]), 96, False, None),
               ("KEG", 0x66, 0, 0, False, None), ("KEG_ROLL", 0x66, 2, 128, True, None), ("HOARDSIGN", 0x5C, 0, 0, False, None),
               ("CRITTER_BUTTERFLY", 0x84, (0, [0, 1, 2, 3, 4, 5, 4, 3, 2, 1]), 128, True, None),
               ("CRITTER_BIRD", 0x86, 0, 128, True, None), ("CRITTER_LIZARD", 0x8A, 0, 64, True, None), ("CRITTER_TURN", 0x8A, 1, 0, False, None),
               ("BLAST", 0x1E, (0, [14]), 0, False, None), ("WARP", 0x20, (0, [0]), 0, False, (0x25, 0, 0))]

GUESTS = ("GNAWTY", "KRITTER", "KLUMP", "NECKY", "RAMBI", "TIRE", "KEG", "CRITTER", "GREENBALLOON", "BLUEBALLOON")       # from CRITTER on: they give way to the others
COLOURS_OF = {"BARREL": "WOOD", "DKBARREL": "WOOD", "CONTINUE": "WOOD", "BALLOON": "WOOD", "SIGN": "WOOD", "POOF": "ITEM", "CRATE": "WOOD", "TOKEN": "ITEM", "STRAW": "ITEM", "WALL": "WALL",
              "HOARDSIGN": "WOOD", "REEL": "ITEM", "BLAST": "WOOD", "WARP": "WOOD"}
# palettes 0-1 DK, 2-3 Diddy, 4 bananas, letters and digits, 7 barrels. 5 and 6 belong to whoever is about: the layouts say 4,
# and the actor adds 1 or 2
GROUPS = {"DK": (0, KONG_COLOURS["DK"], ()), "DIDDY": (2, KONG_COLOURS["DIDDY"], ()), "ITEM": (4, ITEM_COLOURS, ()), "WOOD": (7, WOOD_COLOURS, (4,)),
          "WALL": (None, None, (0, 1, 2, 4, 7)), **{g: (5, None, ()) for g in GUESTS}, "HEAD": (None, None, (1, 7))}


def sequences(ver):
    """{name: (animation, [frame])} of the Kongs"""
    d, out = load(ver), {}
    with open(os.path.join(HERE, "..", "..", "symbols", ver + ".sym")) as f:
        for l in f:
            p = l.split()
            if len(p) > 1 and p[1].startswith(("gSeqDK", "gSeqDiddy")):
                o = int(p[0], 16) - ROM_BASE
                a, n = struct.unpack_from("<2h", d, o)
                q = u32(d, o + 4) - ROM_BASE
                if 0 < n < 200 and 0 <= q < len(d) - n:
                    out[p[1]] = (a, list(d[q:q + n]))
    return out


def colours(p, light):
    return b"".join(struct.pack("<H", Q.rgb555(c * light)) for q in p for c in q)


def main():
    ver = sys.argv[1] if len(sys.argv) > 1 else "us"
    folder = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "..", "build")
    rom, equs, log = Packer(), [], print

    log("level")
    terrain = level.Terrain(ver)
    pals, cols, tiles, see = level.background(ver, terrain, log)
    ground, top, bottom = terrain.blob()
    for i in range(0, len(ground), 0x4000):
        rom.add(ground[i:i + 0x4000], 256, "Ground" if i == 0 else None, rom.bank())
    b = rom.bank()
    rom.add(top, 256, "CameraTop", b)
    rom.add(bottom, 256, "CameraBottom", b)
    objs, n, objects_of = level.objects(ver)
    rom.add(objs, 1, "Objects", b)
    equs.append(("OBJECT_COUNT", n))
    for i, t in enumerate(level.TYPES):
        equs.append(("TYPE_" + t, i))
    for i, m in enumerate(level.MODES):
        equs.append(("COMES_" + m, i))
    for i, k in enumerate(level.SPOT_KINDS):
        equs.append(("SPOT_" + k, i))
    for i, w in enumerate(level.DOORS):
        equs.append(("DOOR_" + w[0], i))
    rom.add(level.doors(), 1, "Doors", b)
    rom.add(level.routes(ver)[1], 1, "Legs", b)
    places, n, spots_of = level.spots(ver)
    rom.add(places, 1, "Spots", b)
    equs.append(("SPOT_COUNT", n))
    ban, n, bananas_of = level.banana_list(ver)
    rom.add(ban, 1, "BananaList", b)
    equs += [("BANANA_COUNT", n), ("LOADED_COLUMNS", level.WINDOW)]
    # columns: 128 to a bank, in banks that follow each other
    for i in range(0, len(cols), 128):
        rom.add(b"".join(cols[i:i + 128]), 256, "Columns" if i == 0 else None, rom.bank())
    for i in range(0, len(tiles), 0x4000):
        rom.add(tiles[i:i + 0x4000], 256, "Tiles" if i == 0 else None, rom.bank())

    log("sprites")
    s, seq, clips = Sprites(ver), sequences(ver), []
    for k, (group, name) in enumerate((("DK", "gSeqDK"), ("DIDDY", "gSeqDiddy"))):
        for clip, src, speed, again in KONG_CLIPS:
            if isinstance(src, tuple):
                total = len(s.b.anims(k)[src[0]])
                a, fr = src[0], list(range(0, total, src[1]))
            else:
                a, fr = seq.get(name + src) or seq[name + "Crouch"]     # Diddy cannot slap the ground
                fr = [f for f in fr if f < len(s.b.anims(k)[a])]
            clips.append((group + "_" + clip, [s.add(group, k, a, f) for f in fr], speed[group == "DIDDY"] if isinstance(speed, tuple) else speed, again))
    for clip, bank, a, speed, again, over in OTHER_CLIPS:
        a, fr = a if isinstance(a, tuple) else (a, range(len(s.b.anims(bank)[a])) if speed or "_WALK" in clip else [0])
        clips.append((clip, [s.add(COLOURS_OF.get(clip.split("_")[0], clip.split("_")[0]), bank, a, f, over) for f in fr], speed, again))
    first_still = len(s.frames)
    still = [("BANANA%d" % i, s.add("ITEM", 0x0B, 0, 2 * i, still=True, wide=8)) for i in range(4)]
    still += [("BUNCH", s.add("ITEM", 0x0C, 0, 0, still=True, wide=15))]
    still += [("LETTER_" + c, s.add("ITEM", 0x3C, i, 0, still=True)) for i, c in enumerate("KONG")]
    still += [("DIGIT%d" % i, s.add("ITEM", 0x0D, 0, i, still=True, wide=7)) for i in range(10)]
    still += [("HEAD", s.add("HEAD", 0x3B, 0, 0, still=True)), ("NUT", s.add("WOOD", 0x95, 0, 0, still=True, wide=7))]
    s.finish(GROUPS, log)
    kong = max(len(f["out"]) for f in s.frames if f["group"] in ("DK", "DIDDY"))
    other = max(len(f["out"]) for f in s.frames[:first_still] if f["group"] not in ("DK", "DIDDY"))
    log("  largest Kong %d pieces, largest other sprite %d" % (kong, other))
    tab = rom.bank()
    frames = bytearray()
    for f in s.frames[:first_still]:
        t = s.tiles(f)
        if f["group"] in GUESTS:
            f["out"] = [(x, y, 4, ix) for x, y, _, ix in f["out"]]
        bk, a = rom.add(t + s.layout(f), 16)
        frames += struct.pack("<BHB", bk, a, len(f["out"]))
    rom.add(bytes(frames), 1, "Frames", tab)
    base = rom.add(bytes(2 * len(clips)), 1, "Clips", tab)[1]
    at, body, heads = base + 2 * len(clips), bytearray(), []
    for i, (name, fr, speed, again) in enumerate(clips):
        equs.append(("CLIP_" + name, i))
        heads.append(at + len(body))
        body += struct.pack("<3B", len(fr), 0 if again else HOLD, speed) + struct.pack("<%dH" % len(fr), *fr)
    equs.append(("KONG_CLIPS", len(KONG_CLIPS)))
    equs += [("GUEST_" + g, i) for i, g in enumerate(GUESTS)]
    rom.add(bytes(body), 1, None, tab)
    p = base - 0x4000
    rom.banks[tab][p:p + 2 * len(clips)] = struct.pack("<%dH" % len(clips), *heads)
    # pictures that stay in video memory: tiles 64 and up of bank 0
    equs += [("FIRST_STILL", 64), ("STILL_TILES", 64)]
    t, table, body = b"", [], bytearray()
    for i, (name, f) in enumerate(still):
        equs.append(("STILL_" + name, i))
        f = s.frames[f]
        table.append(len(body))
        body.append(len(f["out"]))
        for k, (x, y, pal, _) in enumerate(f["out"]):
            body += struct.pack("<2b2B", y, x, 64 + len(t) // 16 + 2 * k, pal)
        t += s.tiles(f)
    log("  %d tiles stay loaded" % (len(t) // 16))
    assert len(t) <= 64 * 16
    a = rom.add(bytes(2 * len(table)), 1, "Stills", tab)[1]
    where = rom.add(bytes(body), 1, None, tab)[1]
    p = a - 0x4000
    rom.banks[tab][p:p + 2 * len(table)] = struct.pack("<%dH" % len(table), *(where + x for x in table))
    rom.add(t.ljust(1024, b"\0"), 16, "StillTiles")

    log("full pictures")
    seen, table = [], b""
    for pic in [title.picture(ver, s)] + [goal.picture(ver, room, line) for _, room, line in goal.GOALS]:
        p, lab, ix = Q.reduce_picture(pic)
        seen.append((p, lab, ix))
        t = rom.add(b"".join(Q.pack2(i) for i in ix), 256)
        # attributes in rows of 32, bit 3: the last 104 tiles are in the other bank
        lab2 = np.zeros((18, 32), np.uint8)
        lab2[:, :20] = (np.asarray(lab) | (np.arange(360) >> 8) << 3).reshape(18, 20)
        a = rom.add(lab2.tobytes(), 16)
        c = rom.add(b"".join(colours(p, i / 7) + colours(s.pals, i / 7) for i in range(8)), 1)
        table += struct.pack("<BHBHBH", *t, *a, *c)
    rom.add(table, 1, "Pictures", b)
    cells = np.zeros((18, 32), np.uint8)
    cells[:, :20] = (np.arange(360) & 255).reshape(18, 20)
    rom.add(cells.tobytes(), 16, "PictureMap")

    # eight steps from black to full colour
    own = rom.bank()
    rom.closed.discard(own)                                     # what is left of it may hold other things
    where = [rom.add(b"".join(colours(p, i / 7) + colours(s.pals, i / 7) for i in range(8)), 1, "RoomColours" if k == 0 else None, own)[1]
             for k, p in enumerate(pals)]
    table = b""
    for i, (r, o, n, p) in enumerate(zip(level.ROOMS, objects_of, bananas_of, spots_of)):
        left = r.column * 8
        table += struct.pack("<6H7B", left, left + r.width * 8 - 160, left + r.width * 8, r.column, r.column - (-r.width // 32) * 32 - level.WINDOW,
                             where[i], *o, *n, *p, level.SONG[r.name]).ljust(24, b"\0")
        equs.append(("ROOM_" + r.name, i))
    rom.add(table, 1, "Rooms", b)
    rom.add(b"".join(colours([s.colours[g]], i / 7) for g in GUESTS for i in range(8)), 1, "GuestColours")

    log("music")
    for i, (name, numbers, again) in enumerate(SONGS):
        block, end, n = music.convert(ver, numbers, again)
        size = len(block(0))
        k = next((k for k, b in enumerate(rom.banks) if k not in rom.closed and len(b) + size <= 0x4000), None)
        k = rom.bank(False) if k is None else k
        rom.add(block(0x4000 + len(rom.banks[k])), 1, "Song" + name.capitalize(), k)
        log("  %s: %d s, notes per voice %s, %d bytes" % (name, end / music.HZ, n, size))
    sq, wv = music.periods()
    rom.add(sq + wv, 1, "Periods")
    rom.write(folder, equs)
    log("%d banks" % len(rom.banks))
    if "--look" in sys.argv:
        look(s, see, seen, folder)


def look(s, see, seen, folder):
    """pictures of the converted graphics"""
    from PIL import Image
    Image.fromarray(see).save(os.path.join(folder, "level.png"))
    for i, (tp, lab, ix) in enumerate(seen):
        im = tp[lab][np.arange(360)[:, None], ix].reshape(18, 20, 8, 8, 3).transpose(0, 2, 1, 3, 4).reshape(144, 160, 3)
        Image.fromarray(im.astype(np.uint8)).save(os.path.join(folder, "picture%d.png" % i))
    W, x, y, h = Image.new("RGBA", (1000, 1000), (90, 110, 160, 255)), 0, 0, 0
    for f in s.frames:
        p = Image.fromarray(s.preview(f))
        if x + p.width > 1000:
            x, y, h = 0, y + h + 2, 0
        if y + p.height > 1000:
            break
        W.alpha_composite(p, (x, y))
        x, h = x + p.width + 2, max(h, p.height)
    W.save(os.path.join(folder, "sprites.png"))


if __name__ == "__main__":
    main()
