#!/usr/bin/env python3
"""Every palette (archive type 0): PNG swatches, JASC .pal files, and which banks and rooms use it.

16-colour palettes belong to sprites, 256-colour ones to backgrounds.
"""
import collections
import os
import struct

import numpy as np

from common import ROM_BASE, cstr, u16, u32
from gfx import Assets, save_rgba, write_json
from rooms import COUNT, SIZE, table


def extract(ver, out, log=print):
    a = Assets(ver)
    d, users = a.d, collections.defaultdict(list)
    for k in range(a.count(1)):
        users[u16(a.unpacked(1, k), 0)].append("animation bank 0x%03X" % k)
    base = table(d)
    for r in range(COUNT):
        o = base + r * SIZE
        users[u16(d, o + 4)].append("room %d %s" % (r, cstr(d, u32(d, o) - ROM_BASE).strip()))
    index = []
    for k in range(a.count(0)):
        pal = a.palette(k).copy()
        pal[:, :, 3] = 255
        name = "pal_%03X" % k
        save_rgba(os.path.join(out, name + ".png"), np.kron(pal, np.ones((8, 8, 1), np.uint8)))
        with open(os.path.join(out, name + ".pal"), "w", newline="\r\n") as f:
            f.write("JASC-PAL\n0100\n%d\n" % (pal.shape[0] * 16) + "".join("%d %d %d\n" % tuple(c[:3]) for c in pal.reshape(-1, 4)))
        index.append({"id": k, "colours": pal.shape[0] * 16, "used_by": users.get(k, []),
                      "bgr555": ["%04X" % c for c in struct.unpack_from("<%dH" % (pal.shape[0] * 16), a.stored(0, k))]})
    write_json(os.path.join(out, "index.json"), {
        "description": "Colour 0 of each row of 16 is transparent in the game. used_by lists default palettes only: code "
                       "can load others.", "palettes": index})
    return {"palettes": len(index), "with_known_user": sum(1 for p in index if p["used_by"])}
