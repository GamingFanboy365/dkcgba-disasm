#!/usr/bin/env python3
"""Every room as JSON (settings, terrain lines, placed objects), and a map picture with the objects drawn in.

levels/
  index.json                rooms with counts
  NNN_<name>.json           record fields, terrain zones with their corner points, placements
  maps/NNN_<name>.png       layer 0 with every placed object at its position (first frame of its class's animation bank) and
                            the terrain lines: green, or blue for zone types whose number is 0x10 and up

Object list (archive type 5): u16 zone count, s16 bounds x0, y0, x1, y1, then 16 bytes per zone: u16 type, s16 x0, y0, x1, y1,
s16 first point x, y, u8 line count, u8 flags. After the zones come s8 dx, dy pairs in units of 2 pixels, one per line except
the last line of each zone, which closes the shape.
Placements (archive type 6): see docs/actors.md. "fields" are the class-specific u16 values from offset 8 on.
"""
import os
import struct

import numpy as np

from actors import class_table, names, placements
from anims import Banks
from common import ROM_BASE, cstr, u16, u32
from extract_backgrounds import draw_layer, safe
from extract_sprites import draw, layout
from gfx import Assets, rgba, save_rgba, subdir, tiles4, write_json
from rooms import SIZE, table


def zones(x):
    n, bounds, out = u16(x, 0), struct.unpack_from("<4h", x, 2), []
    p = 10 + 16 * n
    for i in range(n):
        kind, x0, y0, x1, y1, px, py, lines, flags = struct.unpack_from("<H6h2B", x, 10 + 16 * i)
        pts = [[px, py]]
        for _ in range(max(0, lines - 1)):
            dx, dy = struct.unpack_from("<2b", x, p)
            p += 2
            pts.append([pts[-1][0] + 2 * dx, pts[-1][1] + 2 * dy])
        out.append({"type": kind, "rect": [x0, y0, x1, y1], "flags": flags, "points": pts if lines else []})
    return bounds, out, p


def line(img, a, b, col):
    n = max(abs(b[0] - a[0]), abs(b[1] - a[1]), 1)
    xs = np.rint(np.linspace(a[0], b[0], n + 1)).astype(int)
    ys = np.rint(np.linspace(a[1], b[1], n + 1)).astype(int)
    ok = (xs >= 0) & (ys >= 0) & (xs < img.shape[1]) & (ys < img.shape[0])
    img[ys[ok], xs[ok]] = col


def stamp(img, spr, x, y):
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + spr.shape[1], img.shape[1]), min(y + spr.shape[0], img.shape[0])
    if x0 < x1 and y0 < y1:
        s = spr[y0 - y:y1 - y, x0 - x:x1 - x]
        img[y0:y1, x0:x1] = np.where(s[:, :, 3:], s, img[y0:y1, x0:x1])


def extract(ver, out, log=print):
    a, b, nm = Assets(ver), Banks(ver), names()
    d, base = a.d, table(a.d)
    ct, _ = class_table(ver, d)
    sprites, index, maps, slack = {}, [], 0, 0

    def sprite(cls):
        """first frame of the class's bank and its offset from the actor position"""
        if cls not in sprites:
            sprites[cls] = None
            bank = u32(d, ct + cls * 24)
            if bank in b.off:
                fr = next((f for f in b.anims(bank)[0] if f[1]), None)
                if fr:
                    l = layout(fr[1])
                    box = min(p["x"] for p in l), min(p["y"] for p in l), max(p["x"] + p["w"] for p in l), max(p["y"] + p["h"] for p in l)
                    pid = b.pal[u16(b.raw(bank), 0)]
                    sprites[cls] = rgba(d[pid:pid + 32])[0][draw(tiles4(fr[0]), l, box)], box[0], box[1]
        return sprites[cls]

    for r, name, ents in placements(ver, d):
        o, name = base + r * SIZE, name.strip()
        file = "%03d_%s" % (r, safe(name))
        objs = u16(d, o + 6)
        rec = {"room": r, "name": name, "palette": u16(d, o + 4), "object_list": objs, "placement_list": u16(d, o + 8),
               "type7_entry": u16(d, o + 0xA), "background_mode": d[o + 0xC], "bounds": None, "zones": [], "placements": []}
        if (5, objs) in a.ent:
            x = a.unpacked(5, objs)
            rec["bounds"], rec["zones"], end = zones(x)
            slack = max(slack, len(x) - end)
        for c, flags, raw in ents or []:
            rec["placements"].append({"class": c, "name": nm.get(c, "class%d" % c).lstrip("?"), "x": struct.unpack_from("<h", raw, 4)[0],
                                      "y": struct.unpack_from("<h", raw, 6)[0], "flags": "0x%X" % flags,
                                      "fields": ["0x%X" % v for v in struct.unpack_from("<%dH" % (len(raw) // 2 - 4), raw, 8)] if len(raw) > 8 else []})
        write_json(os.path.join(out, file + ".json"), rec)
        blocks, tiles, mp = struct.unpack_from("<3H", d, o + 0x10)
        if blocks != 0xFFFF and (rec["zones"] or rec["placements"]):
            img = a.palette(rec["palette"]).reshape(-1, 4)[draw_layer(a, blocks, tiles, mp)[0]]
            img[img[:, :, 3] == 0] = (40, 48, 64, 255)
            for z in rec["zones"]:
                p = z["points"]
                for i in range(len(p)) if len(p) > 1 else []:
                    line(img, p[i], p[(i + 1) % len(p)], (64, 160, 255, 255) if z["type"] >= 0x10 else (0, 255, 0, 255))
            for e in rec["placements"]:
                s = sprite(e["class"])
                if s:
                    stamp(img, s[0], e["x"] + s[1], e["y"] + s[2])
            save_rgba(os.path.join(subdir(out, "maps"), file + ".png"), img)
            maps += 1
        index.append({"room": r, "name": name, "file": file + ".json", "zones": len(rec["zones"]), "placements": len(rec["placements"])})
    write_json(os.path.join(out, "index.json"), {"rooms": index})
    return {"rooms": len(index), "placements": sum(i["placements"] for i in index), "zones": sum(i["zones"] for i in index), "maps": maps,
            "max_unread_bytes": slack}
