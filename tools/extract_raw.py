#!/usr/bin/env python3
"""Every resource archive entry of all 9 types, decompressed to .bin, so that nothing is left out.

Types 0 (palettes) and 8 (text) have no compression header and are copied as they are.
"""
import os

from archive import KIND
from gfx import Assets, subdir, write_json

METHOD = {0x00: "stored", 0x10: "LZ77", 0x20: "Huffman", 0x30: "RLE", 0x40: "stored, read in place"}


def extract(ver, out, log=print):
    a, index = Assets(ver), []
    for (t, k), (o, n) in sorted(a.ent.items()):
        packed = t not in (0, 8)
        data = a.unpacked(t, k) if packed else a.stored(t, k)
        name = os.path.join("type%d_%s" % (t, KIND[t].replace(" ", "_")), "%03X.bin" % k)
        subdir(out, os.path.dirname(name))
        with open(os.path.join(out, name), "wb") as f:
            f.write(data)
        index.append({"type": t, "id": k, "file": name, "rom_offset": "0x%06X" % o, "stored_size": n, "size": len(data),
                      "method": METHOD[a.d[o] & 0xF0] if packed else "none"})
    write_json(os.path.join(out, "index.json"), {"entries": index})
    return {"entries": len(index), "bytes": sum(e["size"] for e in index)}
