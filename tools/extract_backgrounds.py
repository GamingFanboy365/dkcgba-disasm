#!/usr/bin/env python3
"""Every room's background layers in full, single-screen rooms put together, tilesets and fonts.

backgrounds/
  index.json                      rooms with the archive entries of each layer
  rooms/NNN_<name>/layerN.png     the whole map of a layer in the room's palette, colour 0 transparent
  rooms/NNN_<name>/screen.png     the top left 240 x 160 pixels of all layers, for rooms made of single screens
  tilesets/NNN.png                background tiles (archive type 4), 32 per row, in the palette of the first room using them.
                                  Each tile takes the palette row its first use in a map gives it, unused ones row 0
  fonts/                          the fonts, in greys

Format: a map (type 3) is u16 width, u16 height, then block numbers. A block (type 2) is 3 x 3 tiles: u16 count, then nine
u16 per block. If bit 15 of the count is set, those are plain tile numbers and one more byte per tile follows with the
palette row (high nibble) and the flips. Otherwise they are ordinary GBA map entries. A room record names blocks, tiles and
map for up to four layers.

Layers scroll at different speeds in the game, so a level has no single combined picture. Animated tiles, weather and other
effects drawn by code are not included.
"""
import os
import re
import struct

import numpy as np

from common import ROM_BASE, cstr, u16, u32
from gfx import Assets, save_indexed, save_rgba, sheet, subdir, tiles4, write_json
from rooms import COUNT, SIZE, table

FONTS = {0: ("small", 1, 1), 1: ("textbox_frame", 1, 1), 2: ("large", 1, 4)}
KANA = {3: ("kana_small", 1, 1), 4: ("kana_large", 1, 2)}         # not in the European ROM


def block_entries(raw):
    """(count, 9) array of GBA map entries, tile numbers up to 0xFFFF in a second array"""
    n, attr = u16(raw, 0) & 0x7FFF, u16(raw, 0) & 0x8000
    e = np.frombuffer(raw, "<u2", n * 9, 2).astype(np.uint32).reshape(n, 9)
    if attr:
        a = np.frombuffer(raw, np.uint8, n * 9, 2 + n * 18).astype(np.uint32).reshape(n, 9)
        return e, a >> 4, a >> 2 & 1, a >> 3 & 1
    return e & 0x3FF, e >> 12, e >> 10 & 1, e >> 11 & 1


def draw_layer(a, blocks, tiles, mp):
    """colour numbers (palette row * 16 + colour) of the whole map, and the set of (tile, row) used"""
    t, pal, hf, vf = block_entries(a.unpacked(2, blocks))
    px = tiles4(a.unpacked(4, tiles))
    m = a.unpacked(3, mp)
    w, h = struct.unpack_from("<2H", m)
    grid = np.frombuffer(m, "<u2", w * h, 4).reshape(h, w)
    # one 24 x 24 picture per block, then the map
    pics = np.zeros((len(t), 24, 24), np.uint8)
    for b in range(len(t)):
        for i in range(9):
            if t[b, i] >= len(px):
                continue
            p = px[t[b, i]]
            p = p[:, ::-1] if hf[b, i] else p
            p = p[::-1] if vf[b, i] else p
            y, x = i // 3 * 8, i % 3 * 8
            pics[b, y:y + 8, x:x + 8] = np.where(p, p + pal[b, i] * 16, 0)
    bad = int((grid >= len(t)).sum())
    out = pics[np.minimum(grid, len(t) - 1)].transpose(0, 2, 1, 3).reshape(h * 24, w * 24)
    rows = {}
    for tile, row in zip(t.ravel().tolist(), pal.ravel().tolist()):
        rows.setdefault(tile, row)
    return out, rows, bad


def safe(s):
    return re.sub(r"[^A-Za-z0-9]+", "_", s).strip("_")


def extract(ver, out, log=print):
    a = Assets(ver)
    d, base, index, tilesets, bad, screens, layers_n = a.d, table(a.d), [], {}, 0, 0, 0
    for r in range(COUNT):
        o = base + r * SIZE
        name, pid, pal = cstr(d, u32(d, o) - ROM_BASE).strip(), u16(d, o + 4), None
        rec = {"room": r, "name": name, "palette": pid, "mode": d[o + 0xC], "layers": []}
        folder, pics = "%03d_%s" % (r, safe(name)), []
        for n in range(4):
            l = o + 0x10 + 0x14 * n
            blocks, tiles, mp = struct.unpack_from("<3H", d, l)
            if blocks == 0xFFFF:
                continue
            pal = a.palette(pid) if pal is None else pal
            px, rows, b = draw_layer(a, blocks, tiles, mp)
            bad += b
            layers_n += 1
            tilesets.setdefault(tiles, (pid, {}))[1].update({k: v for k, v in rows.items() if k not in tilesets[tiles][1]})
            img = pal.reshape(-1, 4)[px]
            save_rgba(os.path.join(subdir(out, "rooms", folder), "layer%d.png" % n), img)
            prio = d[l + 7] & 3
            rec["layers"].append({"layer": n, "blocks": blocks, "tiles": tiles, "map": mp, "priority": prio, "size": [px.shape[1], px.shape[0]],
                                  "scroll": ["%.2f" % (v / 256) for v in struct.unpack_from("<2i", d, l + 0xC)]})
            pics.append((prio, n, img))
        if pics and all(i.shape[0] <= 192 and i.shape[1] <= 288 for _, _, i in pics):
            back = pal[0, 0].copy()
            back[3] = 255
            scr = np.tile(back, (160, 240, 1))
            for _, _, i in sorted(pics, key=lambda x: (-x[0], -x[1])):
                i = np.tile(i, (-(-160 // i.shape[0]), -(-240 // i.shape[1]), 1))[:160, :240]
                scr = np.where(i[:, :, 3:], i, scr)
            save_rgba(os.path.join(out, "rooms", folder, "screen.png"), scr.astype(np.uint8))
            screens += 1
        index.append(rec)
    folder = subdir(out, "tilesets")
    for k, (pid, rows) in sorted(tilesets.items()):
        px = tiles4(a.unpacked(4, k)).copy()
        for t, row in rows.items():
            if t < len(px):
                px[t] = np.where(px[t], px[t] + row * 16, 0)
        save_rgba(os.path.join(folder, "%03d.png" % k), a.palette(pid).reshape(-1, 4)[sheet(px, 32)])
    grey = np.array([[17 * i] * 3 + [255] for i in range(16)], np.uint8)
    fonts = {**FONTS, **({} if ver == "eu" else KANA)}
    for k, (name, w, h) in fonts.items():
        save_indexed(os.path.join(subdir(out, "fonts"), name + ".png"), sheet(tiles4(a.unpacked(4, k)), 16, w, h), grey)
    unused = [k for k in range(a.count(4)) if k not in tilesets and k not in fonts]
    write_json(os.path.join(out, "index.json"), {
        "description": "Lower priority numbers are in front; equal ones go by layer number. Ids are archive entries.",
        "tilesets_without_a_room": unused, "rooms": index})
    return {"rooms": sum(1 for r in index if r["layers"]), "layers": layers_n, "screens": screens, "tilesets": len(tilesets),
            "fonts": len(fonts), "tilesets_without_a_room": unused, "bad_blocks": bad}
