#!/usr/bin/env python3
"""Print gRoomTable from your own ROM (index, internal name, fields).

Usage: tools/rooms.py <ver> [index ...]
"""
import struct
import sys

from common import ROM_BASE, cstr, load, u32

COUNT, SIZE = 195, 0x60


def table(d):
    """offset of record 0, found through the pointer to the SPRITE GRID name (record 140)"""
    p = struct.pack("<I", ROM_BASE + d.find(b"SPRITE GRID\0"))
    return d.find(p) - 140 * SIZE


def main():
    d = load(sys.argv[1])
    base = table(d)
    print("table at 0x%08X" % (ROM_BASE + base))
    for i in [int(x, 0) for x in sys.argv[2:]] or range(COUNT):
        o = base + i * SIZE
        pal, objs, place, t7 = struct.unpack_from("<4H", d, o + 4)
        chars = [struct.unpack_from("<3H", d, o + 0x10 + 0x14 * k) for k in range(4)]
        print("%3d 0x%02X  pal %04X  objects %04X  placements %04X  type7 %04X  mode %d  layers %s  %s" % (
            i, i, pal, objs, place, t7, d[o + 0xC], " ".join("/".join("%X" % x for x in c) if c[0] != 0xFFFF else "-" for c in chars),
            cstr(d, u32(d, o) - ROM_BASE)))


if __name__ == "__main__":
    main()
