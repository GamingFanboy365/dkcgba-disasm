#!/usr/bin/env python3
"""Every animation bank as assembled metasprites, plus the raw tiles and the layout of each frame.

sprites/
  index.json                      all banks: name, palette, actor classes that use them, counts
  <bank>_<Name>/
    metasprites.json              every frame: origin, and per hardware sprite its x, y, width, height and first tile
    tiles.png                     all tiles of the bank, 16 per row; pixel values are the original colour numbers
    anim_NN.png                   the frames of one animation side by side, on one canvas size and with one origin
    anim_NN.gif                   the same, moving (only if it has more than one frame)
    frames/AA_FF.png              each assembled frame, transparent, on its animation's canvas

Positions in the JSON are relative to the sprite's origin, the point the game places at the actor's position. Tiles run
in 1D order: a w x h piece takes w * h / 64 tiles from "tile" on, row by row. Pictures use the bank's own palette; code
can pick another one. The game's playback speed is set by code and is not part of the bank, so GIFs run at 15 frames a
second. Bank layout: see tools/anims.py.
"""
import collections
import os
import re

import numpy as np

from actors import class_table, names
from anims import OAM, Banks
from common import u16, u32
from gfx import rgba, save_indexed, save_rgba, sheet, subdir, tiles4, write_json


def bank_users(ver, d):
    o, n = class_table(ver, d)
    nm, out = names(), collections.defaultdict(list)
    for c in range(n):
        bank, init = u32(d, o + c * 24), u32(d, o + c * 24 + 8)
        if init and bank != 0xFFFF:
            out[bank].append((c, nm.get(c, "class%d" % c)))
    return out


def layout(pieces):
    """absolute x, y, w, h, first tile of each piece"""
    x = y = t = 0
    out = []
    for dx, dy, n, attr in pieces:
        x, y = x + dx, y + dy
        w, h = OAM[attr]
        out.append({"x": x, "y": y, "w": w, "h": h, "tile": t, "tiles": n})
        t += n
    return out


def draw(tiles, pieces, box):
    x0, y0, x1, y1 = box
    im = np.zeros((y1 - y0, x1 - x0), np.uint8)
    for p in reversed(pieces):                          # earlier pieces are in front
        cols = p["w"] // 8
        for i in range(p["w"] * p["h"] // 64):
            if p["tile"] + i >= len(tiles):
                break
            y, x = p["y"] - y0 + i // cols * 8, p["x"] - x0 + i % cols * 8
            t = tiles[p["tile"] + i]
            np.copyto(im[y:y + 8, x:x + 8], t, where=t != 0)
    return im


def extract(ver, out, log=print):
    from PIL import Image
    b = Banks(ver)
    users, index, total, empty = bank_users(ver, b.d), [], 0, 0
    for k in sorted(b.off):
        raw = b.raw(k)
        pid, anims = u16(raw, 0), b.anims(k)
        pal = rgba(b.d[b.pal[pid]:b.pal[pid] + 32])[0]
        own = users.get(k, [])
        label = re.sub(r"\W", "", own[0][1]) if own else ""
        name = "%03X%s" % (k, "_" + label if label else "")
        folder = subdir(out, name)
        all_tiles, meta = [], []
        for ai, frames in enumerate(anims):
            recs = []
            for px, pieces in frames:
                recs.append((tiles4(px), layout(pieces)))
            ps = [p for _, l in recs for p in l]
            if not ps:
                meta.append({"animation": ai, "frames": [{"pieces": []} for _ in recs]})
                continue
            box = (min(p["x"] for p in ps), min(p["y"] for p in ps), max(p["x"] + p["w"] for p in ps), max(p["y"] + p["h"] for p in ps))
            ims, fr = [], []
            for fi, (t, l) in enumerate(recs):
                im = draw(t, l, box)
                ims.append(pal[im])
                save_rgba(os.path.join(subdir(folder, "frames"), "%02d_%02d.png" % (ai, fi)), ims[-1])
                blank = not t.any()
                empty += blank
                fr.append({"file": "frames/%02d_%02d.png" % (ai, fi), "first_tile": sum(len(x) for x in all_tiles),
                           "tiles": len(t), "pieces": l, **({"blank": True} if blank else {})})
                all_tiles.append(t)
            gap = np.zeros((ims[0].shape[0], 1, 4), np.uint8)
            save_rgba(os.path.join(folder, "anim_%02d.png" % ai), np.hstack([x for im in ims for x in (im, gap)][:-1]))
            if len(ims) > 1:
                g = []
                for im in ims:                          # colour 0 = transparent
                    q = Image.fromarray(im[:, :, :3]).quantize(255)
                    px = np.array(q) + 1
                    px[im[:, :, 3] == 0] = 0
                    p = Image.fromarray(px.astype(np.uint8))
                    p = p.convert("P") if p.mode != "P" else p
                    p.putpalette([0, 0, 0] + q.getpalette()[:765])
                    g.append(p)
                g[0].save(os.path.join(folder, "anim_%02d.gif" % ai), save_all=True, append_images=g[1:], duration=67, loop=0,
                          transparency=0, disposal=2, optimize=False)
            meta.append({"animation": ai, "canvas": [box[2] - box[0], box[3] - box[1]], "origin": [-box[0], -box[1]], "frames": fr})
            total += len(recs)
        if all_tiles:
            save_indexed(os.path.join(folder, "tiles.png"), sheet(np.concatenate(all_tiles), 16), pal)
        info = {"bank": k, "hex": "0x%03X" % k, "folder": name, "palette": pid, "classes": [{"id": c, "name": n.lstrip("?")} for c, n in own],
                "animations": len(anims), "frames": sum(len(f) for f in anims), "tiles": sum(len(t) for t in all_tiles)}
        write_json(os.path.join(folder, "metasprites.json"), {**info, "animation_list": meta})
        index.append(info)
    write_json(os.path.join(out, "index.json"), {
        "description": "Animation banks. A folder is named after the first actor class that uses the bank; banks without a "
                       "name are loaded by code (menus, effects, the Kongs' extra animations).", "banks": index})
    return {"banks": len(index), "frames": total, "blank_frames": empty}


if __name__ == "__main__":
    import sys
    from common import REPO_ROOT
    print(extract(sys.argv[1], subdir(REPO_ROOT, "extracted", sys.argv[1], "sprites")))
