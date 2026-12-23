#!/usr/bin/env python3
"""The files in data/<ver>/ and how they become ROM data. Every format here works both ways without losing anything:
tools/split.py uses the to_* functions, tools/build_data.py the from_* functions. docs/building.md describes the files."""
import json
import os
import struct
import unicodedata

import numpy as np

import codec
from anims import OAM
from common import u16, u32
from extract_text import jp_char, fix_shared, strings


class DataError(Exception):
    """something in a data file that cannot be turned into ROM data"""


def check(ok, text, *args):
    if not ok:
        raise DataError(text % args if args else text)


# -------------------------------------------------------------------- small helpers
def dump_json(path, obj):
    """JSON with one line per list entry, so that files are easy to edit and to compare"""
    def flat(v):
        return json.dumps(v, ensure_ascii=False)

    def write(v, ind):
        pad = " " * ind
        if isinstance(v, dict) and len(flat(v)) > 180:
            return "{\n" + ",\n".join("%s %s: %s" % (pad, flat(k), write(x, ind + 1)) for k, x in v.items()) + "\n" + pad + "}"
        if isinstance(v, list) and v and (len(flat(v)) > 180 or isinstance(v[0], dict)):
            if not isinstance(v[0], (dict, list, str)):
                rows = [", ".join(flat(x) for x in v[i:i + 16]) for i in range(0, len(v), 16)]
                return "[\n" + ",\n".join(pad + " " + r for r in rows) + "\n" + pad + "]"
            return "[\n" + ",\n".join(pad + " " + write(x, ind + 1) for x in v) + "\n" + pad + "]"
        return flat(v)
    with open(path, "w", encoding="utf-8") as f:
        f.write(write(obj, 0) + "\n")


def load_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError as e:
        raise DataError("%s: not valid JSON: %s" % (path, e))


def pad4(b):
    return b + bytes(-len(b) % 4)


def tiles_to_px(raw):
    """4bpp tiles -> (n, 8, 8) colour numbers"""
    b = np.frombuffer(raw, np.uint8).reshape(-1, 8, 4)
    return np.stack([b & 15, b >> 4], -1).reshape(-1, 8, 8)


def px_to_tiles(px):
    p = px.reshape(-1, 8, 4, 2)
    return (p[..., 0] | p[..., 1] << 4).astype(np.uint8).tobytes()


def write_png(path, px, colours):
    """colour numbers with a palette (list of (r, g, b))"""
    from PIL import Image
    im = Image.fromarray(px.astype(np.uint8))
    im = im.convert("P") if im.mode != "P" else im
    im.putpalette([x for c in colours for x in c])
    im.save(path, transparency=0, bits=4 if len(colours) <= 16 else 8, compress_level=6)


def read_png(path):
    from PIL import Image
    with Image.open(path) as im:
        check(im.mode in ("P", "L", "1"), "%s: not an indexed picture. Save it with its palette (indexed colour), not as RGB", path)
        return np.array(im.convert("P") if im.mode == "1" else im, np.uint8)


# -------------------------------------------------------------------- palettes (archive type 0): JASC .pal
def rgb(c):
    return tuple((v << 3 | v >> 2) for v in (c & 31, c >> 5 & 31, c >> 10 & 31))


def to_palette(raw, path):
    n = len(raw) // 2
    with open(path, "w", newline="") as f:
        f.write("JASC-PAL\r\n0100\r\n%d\r\n" % n + "".join("%d %d %d\r\n" % rgb(u16(raw, 2 * i)) for i in range(n)))


def read_palette(path):
    lines = open(path).read().split("\n")
    check(lines[0].strip() == "JASC-PAL", "%s: not a JASC palette", path)
    rows = [tuple(int(x) for x in l.split()[:3]) for l in lines[3:] if l.strip()]
    check(len(rows) == int(lines[2]), "%s: says %s colours but has %d", path, lines[2].strip(), len(rows))
    check(all(0 <= v < 256 for r in rows for v in r), "%s: colour values go from 0 to 255", path)
    return rows


def from_palette(path):
    rows = read_palette(path)
    check(len(rows) in (16, 256), "%s: a palette has 16 or 256 colours", path)
    return struct.pack("<%dH" % len(rows), *(r >> 3 | g >> 3 << 5 | b >> 3 << 10 for r, g, b in rows))


# -------------------------------------------------------------------- tiles (type 4): PNG, 16 tiles per row
TILE_COLS = 16


def to_tiles(raw, path, colours, rows=None):
    """rows: palette row per tile, only so that the picture has sensible colours"""
    n = len(raw) // 32
    px = tiles_to_px(raw[:n * 32])
    if rows is not None:
        px = px + (np.array([rows.get(i, 0) for i in range(n)], np.uint8) * 16)[:, None, None]
    h = -(-n // TILE_COLS)
    full = np.zeros((h * TILE_COLS, 8, 8), np.uint8)
    full[:n] = px
    write_png(path, full.reshape(h, TILE_COLS, 8, 8).transpose(0, 2, 1, 3).reshape(h * 8, TILE_COLS * 8), colours)
    info = {"tiles": n}
    if len(raw) % 32:
        check(not any(raw[n * 32:]), "%s: data after the last tile", path)
        info["extra_zeros"] = len(raw) % 32
    return info


def from_tiles(path, info):
    im, n = read_png(path), info["tiles"]
    check(im.shape[1] % 8 == 0 and im.shape[0] % 8 == 0, "%s: width and height must be multiples of 8", path)
    h, w = im.shape[0] // 8, im.shape[1] // 8
    check(h * w >= n, "%s: %d tiles in the picture, but the index asks for %d", path, h * w, n)
    px = im.reshape(h, 8, w, 8).transpose(0, 2, 1, 3).reshape(-1, 8, 8)
    check(not (px[n:] & 15).any(), "%s: something is drawn after tile %d. Raise \"tiles\" in the index to keep it", path, n)
    return px_to_tiles(px[:n] & 15) + bytes(info.get("extra_zeros", 0))


# -------------------------------------------------------------------- blocks (type 2) and maps (type 3): CSV
def to_blocks(raw, path):
    """one line per block, nine cells: tile:palette row, then x and / or y if it is mirrored"""
    n, wide = u16(raw, 0) & 0x7FFF, u16(raw, 0) >> 15
    t = np.frombuffer(raw, "<u2", 9 * n, 2).astype(int)
    if wide:
        a = np.frombuffer(raw, np.uint8, 9 * n, 2 + 18 * n).astype(int)
        check(not (a & 3).any(), "%s: unknown attribute bits", path)
        cells = zip(t, a >> 4, a >> 2 & 1, a >> 3 & 1)
    else:
        cells = zip(t & 0x3FF, t >> 12, t >> 10 & 1, t >> 11 & 1)
    cells = ["%d:%d%s%s" % (i, p, "x" if x else "", "y" if y else "") for i, p, x, y in cells]
    with open(path, "w") as f:
        f.writelines(",".join(cells[9 * i:9 * i + 9]) + "\n" for i in range(n))
    return {"wide": True} if wide else {}


def from_blocks(path, info):
    wide, tiles, attr = info.get("wide", False), [], []
    lines = [l.strip() for l in open(path) if l.strip()]
    for num, line in enumerate(lines, 1):
        cells = line.split(",")
        check(len(cells) == 9, "%s:%d: a block has 9 cells", path, num)
        for c in cells:
            t, _, p = c.strip().partition(":")
            row = p.rstrip("xy")
            check(t.isdigit() and row.isdigit() and int(row) < 16, "%s:%d: cannot read %r", path, num, c)
            check(int(t) < (65536 if wide else 1024), "%s:%d: tile number %s is too high", path, num, t)
            tiles.append(int(t)), attr.append((int(row), "x" in p, "y" in p))
    check(len(lines) < 0x8000, "%s: too many blocks", path)
    head = struct.pack("<H", len(lines) | (0x8000 if wide else 0))
    if wide:
        return pad4(head + struct.pack("<%dH" % len(tiles), *tiles) + bytes(p << 4 | x << 2 | y << 3 for p, x, y in attr))
    return pad4(head + struct.pack("<%dH" % len(tiles), *(t | x << 10 | y << 11 | p << 12 for t, (p, x, y) in zip(tiles, attr))))


def to_map(raw, path):
    w, h = struct.unpack_from("<2H", raw)
    v = struct.unpack_from("<%dH" % (w * h), raw, 4)
    with open(path, "w") as f:
        f.writelines(",".join(map(str, v[w * y:w * y + w])) + "\n" for y in range(h))
    return {}


def from_map(path, info):
    rows = [[int(c) for c in l.split(",")] for l in open(path) if l.strip()]
    check(rows and len({len(r) for r in rows}) == 1, "%s: every line needs the same number of blocks", path)
    b = struct.pack("<2H", len(rows[0]), len(rows)) + b"".join(struct.pack("<%dH" % len(r), *r) for r in rows)
    return b + bytes(4 - len(b) % 4)


# -------------------------------------------------------------------- terrain (type 5), placements (6), paths (7): JSON
def to_terrain(raw, path):
    n, zones, p = u16(raw, 0), [], 10 + 16 * u16(raw, 0)
    for i in range(n):
        kind, x0, y0, x1, y1, px, py, lines, flags = struct.unpack_from("<H6h2B", raw, 10 + 16 * i)
        z = {"type": kind, "flags": flags, "rect": [x0, y0, x1, y1], "points": [[px, py]]}
        for _ in range(max(0, lines - 1)):
            dx, dy = struct.unpack_from("<2b", raw, p)
            p += 2
            z["points"].append([z["points"][-1][0] + 2 * dx, z["points"][-1][1] + 2 * dy])
        if not lines:
            z["lines"] = 0
        zones.append(z)
    dump_json(path, {"bounds": list(struct.unpack_from("<4h", raw, 2)), "zones": zones})
    return {}


def from_terrain(path, info):
    j, steps = load_json(path), b""
    out = struct.pack("<H4h", len(j["zones"]), *j["bounds"])
    for i, z in enumerate(j["zones"]):
        p = z["points"]
        out += struct.pack("<H6h2B", z["type"], *z["rect"], *p[0], z.get("lines", len(p)), z["flags"])
        for a, b in zip(p, p[1:]):
            dx, dy = b[0] - a[0], b[1] - a[1]
            check(not (dx | dy) & 1 and -256 <= dx <= 254 and -256 <= dy <= 254,
                  "%s: zone %d: from %s to %s: each step must be even and at most 254 pixels; add a point between them", path, i, a, b)
            steps += struct.pack("<2b", dx // 2, dy // 2)
    return pad4(out + steps)


def to_placements(raw, path, sizes, names):
    p, rows = 2, []
    for _ in range(u16(raw, 0)):
        flags, c = struct.unpack_from("<2H", raw, p)
        x, y = struct.unpack_from("<2h", raw, p + 4)
        r = {"class": c, "name": names.get(c, "class%d" % c).lstrip("?"), "x": x, "y": y, "flags": flags, "fields": []}
        if p + sizes[c] <= len(raw):
            r["fields"] = list(struct.unpack_from("<%dH" % (sizes[c] // 2 - 4), raw, p + 8))
        else:
            r["short"] = True                           # list 141, which no room uses: the class has more fields now
        rows.append(r)
        p += sizes[c]
    dump_json(path, {"placements": rows})
    return {}


def from_placements(path, info, sizes):
    rows = load_json(path)["placements"]
    out = struct.pack("<H", len(rows))
    for i, r in enumerate(rows):
        c, f = r["class"], r["fields"]
        check(0 <= c < len(sizes), "%s: entry %d: there is no class %s", path, i, c)
        check(len(f) == sizes[c] // 2 - 4 or r.get("short"), "%s: entry %d: class %d takes %d fields, not %d", path, i, c, sizes[c] // 2 - 4, len(f))
        out += struct.pack("<2H2h%dH" % len(f), r["flags"], c, r["x"], r["y"], *f)
    return pad4(out)


PATH_KINDS = {"map": ("spot", "link_a", "link_b"), "route": ("id", "next", "speed"), "snow": ("stage",)}


def to_paths(raw, path):
    rows, p = [], 2
    for _ in range(u16(raw, 0)):
        kind, x, y = struct.unpack_from("<H2h", raw, p)
        name = list(PATH_KINDS)[kind]
        keys = PATH_KINDS[name]
        rows.append({"kind": name, "x": x, "y": y, **dict(zip(keys, struct.unpack_from("<%dh" % len(keys), raw, p + 6)))})
        p += 6 + 2 * len(keys)
    dump_json(path, {"nodes": rows})
    return {}


def from_paths(path, info):
    rows = load_json(path)["nodes"]
    out = struct.pack("<H", len(rows))
    for r in rows:
        keys = PATH_KINDS[r["kind"]]
        out += struct.pack("<H2h%dh" % len(keys), list(PATH_KINDS).index(r["kind"]), r["x"], r["y"], *(r[k] for k in keys))
    return pad4(out)


# -------------------------------------------------------------------- text (type 8): JSON
JP_CODE = {}
for _c in list(range(0x80)) + list(range(0x80, 0x120)):
    _s = jp_char(_c)
    if not _s.startswith("\\u"):
        JP_CODE.setdefault(_s, _c)
JP_SAME = {"ー": "-", "ヘ": "へ", "リ": "り"}


def jp_encode(s):
    out, i = [], 0
    while i < len(s):
        c = s[i]
        i += 1
        if c == "\\" and s[i:i + 1] == "u":
            out.append(int(s[i + 1:i + 5], 16))
            i += 5
        elif c in "\n\f":
            out.append(0xFFFF if c == "\n" else 0xFFFE)
        else:
            parts = unicodedata.normalize("NFD", c)
            base = JP_SAME.get(parts[0], parts[0])
            check(base in JP_CODE, "the font has no %r", c)
            out.append(JP_CODE[base] | {"\u3099": 0xE00, "\u309A": 0xF00}.get(parts[1:], 0))
    return out


def to_text(raw, path):
    rows = []
    for i, (flags, text, codes) in enumerate(strings(raw)):
        a, b = u32(raw, 4 * i), u32(raw, 4 * i + 4)
        r = {"id": i, "flags": flags, "text": text}
        used = 4 + (2 * len(codes) + 2 if codes is not None else len(text) + 1)
        if codes is not None and jp_encode(text) != codes:
            r["text"] = "".join(map(jp_char, codes)).replace("\x0c", "\f")
            check(jp_encode(r["text"]) == codes, "%s: string %d does not survive", path, i)
        rest = raw[a + used:b]
        if any(rest):
            r["leftover"] = rest.decode("cp1252")
        rows.append(r)
    dump_json(path, {"strings": rows})
    return {}


def from_text(path, info):
    offs, body, rows = [], b"", load_json(path)["strings"]
    at = 4 * len(rows) + 4
    for i, r in enumerate(rows):
        check(r["id"] == i, "%s: the string after %d has id %s; ids must count up without gaps", path, i - 1, r["id"])
        offs.append(at + len(body))
        try:
            if r["flags"] & 0x20:
                codes = jp_encode(r["text"]) + [0xFFFD]
                s = struct.pack("<%dH" % len(codes), *codes)
            else:
                s = r["text"].encode("cp1252") + b"\0"
        except (DataError, UnicodeEncodeError) as e:
            raise DataError("%s: string %d: %s" % (path, i, e))
        body += pad4(struct.pack("<I", r["flags"]) + s + r.get("leftover", "").encode("cp1252"))
    return struct.pack("<%dI" % (len(offs) + 1), *offs, at + len(body)) + body


# -------------------------------------------------------------------- animation banks (type 1): bank.json and a PNG per animation
SHAPES = {v: k for k, v in OAM.items()}


def spread(pieces):
    """Picture number for each piece of a frame. Pieces that lie over each other cannot share one picture, so a piece goes
    into the first picture where its place is still free."""
    pics, out = [], []
    for x, y, w, h in pieces:
        k = 0
        while k < len(pics) and any(x < X + W and X < x + w and y < Y + H and Y < y + h for X, Y, W, H in pics[k]):
            k += 1
        if k == len(pics):
            pics.append([])
        pics[k].append((x, y, w, h))
        out.append(k)
    return out, len(pics)


def cells(anim):
    """[(frame, first cell, pictures)], total cells"""
    out, n = [], 0
    for f in anim["frames"]:
        if f["pieces"] and f.get("graphics") != "none":
            where, k = spread([tuple(p) for p in f["pieces"]])
            out.append((f, n, where))
            n += k
    return out, n


def to_bank(raw, folder, colours):
    j = {"palette": u16(raw, 0), "vram_blocks": raw[3], "animations": []}
    for a in range(raw[2]):
        base = u32(raw, 4 + 4 * a)
        recs = [struct.unpack_from("<2I", raw, base + 4 + 8 * f) for f in range(raw[base] + 1)]
        frames, gfx = [], []
        for (g, p), (g2, p2) in zip(recs, recs[1:]):
            x = y = 0
            pieces = []
            for q in range(p, p2, 4):
                dx, dy, n, attr = struct.unpack_from("<bbBB", raw, base + q)
                x, y = x + dx, y + dy
                w, h = OAM[attr]
                check(n == w * h // 64, "%s: odd tile count", folder)
                pieces.append([x, y, w, h])
            size, px, f = sum(w * h // 2 for _, _, w, h in pieces), raw[base + g:base + g2], {"pieces": pieces}
            if len(px) == 4 and size > 4 and not any(px):
                f, px = {"graphics": "none", **f}, None
            elif len(px) != size:
                px, method, _ = codec.unpack(raw, base + g)
                f = {"graphics": method, **f}
            frames.append(f), gfx.append(px)
        anim = {"frames": frames}
        if u32(raw, base) >> 8 != 1:
            anim["wave_phase"] = u32(raw, base) >> 8
        cl, n = cells(anim)
        if n:
            ps = [p for f, _, _ in cl for p in f["pieces"]]
            x0, y0 = min(p[0] for p in ps), min(p[1] for p in ps)
            w, h = max(p[0] + p[2] for p in ps) - x0, max(p[1] + p[3] for p in ps) - y0
            cols = max(1, min(n, 1024 // w))
            im = np.zeros((-(-n // cols) * h, cols * w), np.uint8)
            datas = [px for f, px in zip(frames, gfx) if f["pieces"] and px is not None]
            for (f, first, where), data in zip(cl, datas):
                px, t = tiles_to_px(data), 0
                for (x, y, pw, ph), k in zip(f["pieces"], where):
                    cy, cx = divmod(first + k, cols)
                    m = pw * ph // 64
                    im[cy * h + y - y0:, cx * w + x - x0:][:ph, :pw] = \
                        px[t:t + m].reshape(ph // 8, pw // 8, 8, 8).transpose(0, 2, 1, 3).reshape(ph, pw)
                    t += m
            anim = {"picture": "anim_%02d.png" % a, "canvas": [x0, y0, w, h], "columns": cols, **anim}
            write_png(os.path.join(folder, anim["picture"]), im, colours)
        j["animations"].append(anim)
    dump_json(os.path.join(folder, "bank.json"), j)
    return {}


def from_bank(folder, info=None):
    path = os.path.join(folder, "bank.json")
    j = load_json(path)
    offs, body = [], b""
    head = 8 + 4 * len(j["animations"])
    for a, anim in enumerate(j["animations"]):
        where = "%s: animation %d" % (path, a)
        offs.append(head + len(body))
        im = read_png(os.path.join(folder, anim["picture"])) if "picture" in anim else None
        cl, n = cells(anim)
        place = {id(f): (first, w) for f, first, w in cl}
        recs, pieces, gfx = [], b"", b""
        at = 4 + 8 * (len(anim["frames"]) + 1)
        gfx0 = at + 4 * sum(len(f["pieces"]) for f in anim["frames"])
        for k, f in enumerate(anim["frames"]):
            recs.append((gfx0 + len(gfx), at + len(pieces)))
            X = Y = 0
            for x, y, w, h in f["pieces"]:
                check((w, h) in SHAPES, "%s, frame %d: the GBA has no %dx%d sprites", where, k, w, h)
                check(-128 <= x - X < 128 and -128 <= y - Y < 128, "%s, frame %d: a piece is more than 127 pixels from the one before", where, k)
                pieces += struct.pack("<bbBB", x - X, y - Y, w * h // 64, SHAPES[w, h])
                X, Y = x, y
            mode = f.get("graphics", "raw")
            if mode == "none":
                gfx += bytes(4)
                continue
            if id(f) not in place:
                continue
            x0, y0, cw, ch = anim["canvas"]
            first, pics = place[id(f)]
            px = []
            for (x, y, w, h), pic in zip(f["pieces"], pics):
                cy, cx = divmod(first + pic, anim["columns"])
                check(x0 <= x and y0 <= y and x + w <= x0 + cw and y + h <= y0 + ch, "%s, frame %d: a piece lies outside the canvas", where, k)
                part = im[cy * ch + y - y0:, cx * cw + x - x0:][:h, :w]
                check(part.shape == (h, w), "%s: %s is too small for frame %d", where, anim["picture"], k)
                px.append(part.reshape(h // 8, 8, w // 8, 8).transpose(0, 2, 1, 3).reshape(-1, 8, 8))
            px = np.concatenate(px)
            check(px.max() < 16, "%s: %s uses more than 16 colours", where, anim["picture"])
            data = px_to_tiles(px)
            if mode != "raw":
                packed = codec.pack(data, mode)
                data = packed if len(packed) < len(data) else data      # the game tells them apart by the size
            gfx += data
        recs.append((gfx0 + len(gfx), gfx0))
        count = len(anim["frames"])
        check(count < 256, "%s: more than 255 frames", where)
        body += struct.pack("<I", count | anim.get("wave_phase", 1) << 8) + b"".join(struct.pack("<2I", *r) for r in recs) + pieces + gfx
    check(len(offs) < 256, "%s: more than 255 animations", path)
    return struct.pack("<H2B%dI" % (len(offs) + 1), j["palette"], len(offs), j["vram_blocks"], *offs, head + len(body)) + body


# -------------------------------------------------------------------- songs: MIDI files
# Song event -> operand bytes. In the American and Japanese ROMs a channel byte follows events 5 to 8 and 10
E_TEMPO, E_WAIT, E_ON, E_OFF, E_CONTROL, E_PROGRAM, E_BEND, E_END = 0, 1, 5, 6, 7, 8, 10, 11
SPLIT = b"\xFF\x01\x05pause"         # an empty text event between two waits, so that both survive


def vlq(n):
    out = [n & 127]
    while n > 127:
        n >>= 7
        out.append(n & 127 | 128)
    return bytes(reversed(out))


def to_midi(tracks, division, packed, path):
    """tracks: the raw event data of each track"""
    out = struct.pack(">4sIHHH", b"MThd", 6, 1, len(tracks), division)
    for raw in tracks:
        o, t, body, waited = 0, 0, b"", False
        while True:
            e = raw[o]
            ch, e = (e >> 4, e & 15) if packed else (0, e)
            o += 1
            if e in (1, 2, 3):
                if waited:
                    body, t = body + vlq(t) + SPLIT, 0
                t, waited, o = t + int.from_bytes(raw[o:o + e], "little"), True, o + e
                continue
            waited = False
            if e == E_END:
                body += vlq(t) + b"\xFF\x2F\0"
                break
            if e == E_TEMPO:
                m, o = b"\xFF\x51\x03" + raw[o:o + 3][::-1], o + 3
            else:
                if not packed:
                    ch, o = raw[o], o + 1
                a, b = raw[o], raw[o + 1]
                m = {E_ON: bytes([0x90 | ch, a, b]), E_OFF: bytes([0x80 | ch, a, b]), E_CONTROL: bytes([0xB0 | ch, a, b]),
                     E_PROGRAM: bytes([0xC0 | ch, a]), E_BEND: bytes([0xE0 | ch, a & 127, (a | b << 8) >> 7 & 127])}[e]
                o += 1 if e == E_PROGRAM else 2
            body, t = body + vlq(t) + m, 0
        out += b"MTrk" + struct.pack(">I", len(body)) + body
    with open(path, "wb") as f:
        f.write(out)


def from_midi(path, packed):
    """(event data of each track, ticks per quarter note). Events the sound driver does not know are left out."""
    d = open(path, "rb").read()
    check(d[:4] == b"MThd", "%s: not a MIDI file", path)
    size, form, n, division = struct.unpack_from(">IHHH", d, 4)
    check(form in (0, 1) and not division & 0x8000, "%s: only MIDI formats 0 and 1 with a tempo work", path)
    o, tracks = 8 + size, []
    while o + 8 <= len(d) and len(tracks) < n:
        tag, size = struct.unpack_from(">4sI", d, o)
        p, end, o = o + 8, o + 8 + size, o + 8 + size
        if tag != b"MTrk":
            continue
        out, wait, status, ended = b"", 0, 0, False

        def number(p):
            v = 0
            while True:
                v, p = v << 7 | d[p] & 127, p + 1
                if not d[p - 1] & 128:
                    return v, p

        def pause(t):
            check(t < 1 << 24, "%s: a pause is too long", path)
            k = 1 if t < 256 else 2 if t < 65536 else 3
            return bytes([k]) + t.to_bytes(k, "little") if t else b""

        while p < end and not ended:
            t, p = number(p)
            wait += t
            if d[p] & 128:
                status, p = d[p], p + 1
            if status in (0xFF, 0xF0, 0xF7):
                kind = -1
                if status == 0xFF:
                    kind, p = d[p], p + 1
                ln, p = number(p)
                data, p = d[p:p + ln], p + ln
                if kind == 0x51:
                    out, wait = out + pause(wait) + bytes([E_TEMPO]) + data[::-1], 0
                elif kind == 0x2F:
                    out, ended = out + pause(wait) + bytes([E_END]), True
                elif kind == 1 and data == b"pause":
                    out, wait = out + pause(wait), 0
                continue
            hi, ch = status >> 4, status & 15
            a = d[p:p + (1 if hi in (12, 13) else 2)]
            p += len(a)
            if hi in (10, 13):                          # pressure
                continue
            if hi == 9 and not a[1]:
                hi, a = 8, bytes([a[0], 64])
            e = {8: E_OFF, 9: E_ON, 11: E_CONTROL, 12: E_PROGRAM, 14: E_BEND}[hi]
            if e == E_BEND:
                a = struct.pack("<H", a[0] | a[1] << 7)
            out, wait = out + pause(wait) + (bytes([e | ch << 4]) if packed else bytes([e, ch])) + a, 0
        tracks.append(out if ended else out + bytes([E_END]))
    check(0 < len(tracks) <= 16, "%s: a song has 1 to 16 tracks", path)
    return tracks, division


# -------------------------------------------------------------------- samples: 8-bit mono WAV
def to_wav(raw, rate, path):
    data = bytes(b ^ 0x80 for b in raw)
    with open(path, "wb") as f:
        f.write(struct.pack("<4sI4s4sIHHIIHH4sI", b"RIFF", 36 + len(data) + (len(data) & 1), b"WAVE", b"fmt ", 16, 1, 1, rate, rate, 1, 8,
                            b"data", len(data)) + data + bytes(len(data) & 1))


def from_wav(path):
    d = open(path, "rb").read()
    check(d[:4] == b"RIFF" and d[8:12] == b"WAVE", "%s: not a WAV file", path)
    o, fmt = 12, None
    while o + 8 <= len(d):
        tag, n = struct.unpack_from("<4sI", d, o)
        if tag == b"fmt ":
            fmt = struct.unpack_from("<HHIIHH", d, o + 8)
        elif tag == b"data":
            check(fmt and fmt[0] == 1 and fmt[1] == 1 and fmt[5] == 8, "%s: must be uncompressed, mono and 8 bits", path)
            return bytes(b ^ 0x80 for b in d[o + 8:o + 8 + n])
        o += 8 + n + (n & 1)
    raise DataError("%s: no sound data" % path)
