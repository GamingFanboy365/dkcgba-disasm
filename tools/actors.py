#!/usr/bin/env python3
"""Actor classes and room placement lists.

Usage: tools/actors.py <ver> [--by-class | --classes]
  (default)    classes used by each room
  --by-class   rooms that use each class
  --classes    the class table: animation bank, callbacks, placement size

gActorClasses: 24-byte records {u32 anim bank, s32 hitbox id, init, update, destroy, u32 placement size}.
Placement list (archive type 6): u16 count, then entries {u16 flags, u16 class, s16 x, s16 y, class fields...}.
"""
import collections
import os
import struct
import sys

from archive import archive
from common import CODE_END, REPO_ROOT, ROM_BASE, cstr, load, u16, u32
from rooms import COUNT, SIZE, table

REC = 24


def class_table(ver, d):
    """(offset, count). The literal is found through its record 1, the only one with bank 0xFFFF and no callbacks."""
    code = CODE_END[ver]
    lits = collections.Counter(u32(d, i) for i in range(0, code, 4))
    for v in lits:
        o = v - ROM_BASE
        if v & 3 or not CODE_END[ver] <= o < len(d) - 2 * REC:
            continue
        if [u32(d, o + REC + 4 * k) for k in range(6)] == [0xFFFF, 0, 0, 0, 0, 0x16] and u32(d, o) == 0:
            n = 0
            while all(p == 0 or (p & 1 and ROM_BASE < p < ROM_BASE + code) for p in struct.unpack_from("<3I", d, o + n * REC + 8)) \
                    and (u32(d, o + n * REC + 4) + 1) & 0xFFFFFFFF < 0x1000 and u32(d, o + n * REC + 20) < 0x100:
                n += 1
            return o, n
    raise SystemExit("class table not found")


def callbacks(ver, d):
    """Init, update and destroy address of every class in order (0 = none), Thumb bit cleared."""
    o, n = class_table(ver, d)
    return [u32(d, o + c * REC + k) & ~1 for c in range(n) for k in (8, 12, 16)]


def names():
    """class id -> name, from symbols/actor_classes.txt; a leading ? marks a tentative one."""
    out = {}
    for line in open(os.path.join(REPO_ROOT, "symbols", "actor_classes.txt")):
        f = line.split()
        if f and f[0].isdigit():
            out[int(f[0])] = f[1]
    return out


def decompress(d, o):
    h = u32(d, o)
    size, method, out, p = h >> 8, h & 0xF0, bytearray(), o + 4
    if method in (0, 0x40):                       # 0x40: stored, read in place by the sprite code
        return d[p:p + size]
    if method == 0x20:                            # BIOS Huffman, 4 or 8 bit symbols
        bits, root = h & 15, p + 1
        src, node, acc, n = p + 2 * d[p] + 2, root, 0, 0
        while len(out) < size:
            w = u32(d, src)
            src += 4
            for b in range(31, -1, -1):
                v, right = d[node], w >> b & 1
                node = (node & ~1) + (v & 0x3F) * 2 + 2 + right
                if v & (0x40 if right else 0x80):
                    acc |= d[node] << n
                    n, node = n + bits, root
                    if n == 8:
                        out.append(acc)
                        acc = n = 0
        return bytes(out[:size])
    while len(out) < size:
        f = d[p]
        p += 1
        if method == 0x30:
            if f & 0x80:
                out += bytes([d[p]]) * ((f & 0x7F) + 3)
                p += 1
            else:
                out += d[p:p + f + 1]
                p += f + 1
        elif method == 0x10:
            for b in range(8):
                if len(out) >= size:
                    break
                if f & (0x80 >> b):
                    n, back = (d[p] >> 4) + 3, ((d[p] & 15) << 8 | d[p + 1]) + 1
                    p += 2
                    for _ in range(n):
                        out.append(out[-back])
                else:
                    out.append(d[p])
                    p += 1
        else:
            raise ValueError("method 0x%02X" % method)
    return bytes(out[:size])


def placements(ver, d=None):
    """[(room, name, [(class, flags, raw bytes)] or None)]"""
    d = d or load(ver)
    ct, n = class_table(ver, d)
    lists = {k: o for t, k, o, _ in archive(d) if t == 6}
    base, out = table(d), []
    for i in range(COUNT):
        r = base + i * SIZE
        name, t6 = cstr(d, u32(d, r) - ROM_BASE), u16(d, r + 8)
        if t6 not in lists:
            out.append((i, name, None))
            continue
        x, p, ents = decompress(d, lists[t6]), 2, []
        for _ in range(u16(x, 0)):
            c = u16(x, p + 2)
            assert c < n, (i, name, c)
            size = u32(d, ct + c * REC + 20)
            ents.append((c, u16(x, p), x[p:p + size]))
            p += size
        assert p == len(x) or len(x) - p < 4, (i, name, p, len(x))
        out.append((i, name, ents))
    return out


def bananas(ver, d=None):
    """{room: [(x, y, is a bunch)]}. Bananas are not actors: Bananas_LoadRoom picks one layout per room with a switch.

    Layout: u16 group count, u16 item count, group pointers. Group: s16 x0, x1, y0, y1, u16 count, then {u8 dx, u8 dy, u16 id}
    with bit 0 of the id set for a bunch; the rest numbers the item in the array of collected flags.
    """
    d = d or load(ver)
    with open(os.path.join(REPO_ROOT, "symbols", ver + ".sym")) as f:
        sym = {l.split()[1]: int(l.split()[0], 16) - ROM_BASE for l in f if l[:1] == "0" and len(l.split()) > 1}
    lo, sw, out = sym["gBananaLayouts"], sym["Bananas_LoadRoom"] + 0x24, {}
    for room in range(0xB1):
        case, p = u32(d, sw + 4 * room) - ROM_BASE, None
        for a in range(case, case + 12, 2):
            op = u16(d, a)
            if op >> 8 == 0x48:         # ldr r0, [pc, #n]: the layout
                p = u32(d, (a + 4 & ~3) + 4 * (op & 0xFF)) - ROM_BASE
                break
            if op >> 11 == 0x1C:        # b
                break
        if p is None or not lo <= p < lo + 0x8B74:
            continue
        items = []
        for g in struct.unpack_from("<%dI" % u16(d, p), d, p + 4):
            x, _, y, _, n = struct.unpack_from("<4hH", d, g - ROM_BASE)
            for dx, dy, i in struct.iter_unpack("<2BH", d[g - ROM_BASE + 10:g - ROM_BASE + 10 + 4 * n]):
                items.append((x + dx, y + dy, bool(i & 1)))
        out[room] = items
    return out


def main():
    ver, mode = sys.argv[1], (sys.argv[2:] or [""])[0]
    d = load(ver)
    ct, n = class_table(ver, d)
    nm = names()
    print("# gActorClasses at 0x%08X, %d classes" % (ROM_BASE + ct, n))
    if mode == "--classes":
        for c in range(n):
            print("%3d %-22s bank %04X  hitbox %3d  init %08X  update %08X  destroy %08X  size %2d" % ((c, nm[c]) + struct.unpack_from("<Ii4I", d, ct + c * REC)))
        return
    where = collections.defaultdict(list)
    for i, name, ents in placements(ver, d):
        cls = collections.Counter(e[0] for e in ents or [])
        for c in cls:
            where[c].append((i, name, cls[c]))
        if not mode and ents:
            print("%3d %-26s %3d: %s" % (i, name, len(ents), " ".join("%s*%d" % (nm[c], k) for c, k in sorted(cls.items()))))
    if mode == "--by-class":
        for c in sorted(where):
            print("%3d %-22s (%3d placed, %2d rooms): %s" % (c, nm[c], sum(w[2] for w in where[c]), len(where[c]), "; ".join(w[1] for w in where[c])))


if __name__ == "__main__":
    main()
