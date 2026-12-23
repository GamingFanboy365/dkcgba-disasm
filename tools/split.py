#!/usr/bin/env python3
"""Take the data out of your ROM: writes data/<ver>/, the files the ROM is then built from. docs/building.md describes them.

  tools/split.py <ver>            make data/<ver>/ if it is missing or from an older version of the tools
  tools/split.py <ver> --force    start over; if data/<ver>/ has changes in it, it is kept as data/<ver>.old1/

An existing data/<ver>/ with changes in it is never touched without --force. Every file is turned back into ROM data right
after writing and compared, so what it leaves behind is known to give the original ROM."""
import hashlib
import json
import os
import shutil
import struct
import sys

import formats as F
from actors import bananas, class_table, names, placements
from anims import Banks
from common import REPO_ROOT, ROM_BASE, cstr, u16, u32
from extract_audio import sound_player_names
from extract_backgrounds import KANA, FONTS, block_entries, safe
from extract_levels import world_map_paths
from extract_sprites import bank_users
from extract_text import EU_LANG
from gfx import Assets
from romdata import RomData
from rooms import COUNT, SIZE, table
import codec

FORMAT = 1                  # raise when the files change in a way that older ones do not fit any more
FOLDERS = {0: "palettes", 1: "sprites", 2: "blocks", 3: "maps", 4: "tiles", 5: "terrain", 6: "placements", 7: "paths", 8: "text"}
GREY = [(i * 17,) * 3 for i in range(16)]


def files_in(root):
    out = {}
    for folder, _, fs in os.walk(root):
        for f in fs:
            p = os.path.join(folder, f)
            out[os.path.relpath(p, root)] = p
    return out


def digest(path):
    with open(path, "rb") as f:
        return hashlib.sha1(f.read()).hexdigest()


def changes(root):
    """files that were changed, added or removed since the ROM was split"""
    with open(os.path.join(root, ".original.json")) as f:
        orig = json.load(f)["files"]
    now = {k: v for k, v in files_in(root).items() if k != ".original.json"}
    out = [k for k, p in now.items() if k not in orig or digest(p) != orig[k]]
    return sorted(out + [k for k in orig if k not in now])


def labels_of(ver):
    path = os.path.join(REPO_ROOT, "asm", ver, "rom_labels.txt")
    code, refs = {}, []
    for line in open(path):
        if line[0] == "#":
            continue
        kind, a, *n = line.split()
        if kind == "code":
            code[int(a, 16)] = n[0]
        else:
            refs.append(int(a, 16))
    return code, refs, digest(path)


# -------------------------------------------------------------------- tables as assembler source
ESC = {10: "\\n", 34: '\\"', 92: "\\\\"}
DIRECTIVE = {1: ".byte", 2: ".hword", 4: ".word"}


def quoted(b):
    return '"%s"' % "".join(ESC.get(c) or (chr(c) if 32 <= c < 127 else "\\%03o" % c) for c in b)


def comment(b):
    """readable form of text with accents"""
    return " @ " + b.decode("cp1252", "replace").replace("\n", " / ") if any(c >= 127 for c in b) else ""


def write_table(r, region, path):
    name, a, b, _ = r.region(region)
    out = ["@ %s 0x%08X-0x%08X. Made by tools/split.py; yours to edit" % (r.ver, ROM_BASE + a, ROM_BASE + b)]
    for s, e, t, body in r.segments[region]:
        widest = max((w for row in (body if t else [body]) for _, w, *_ in row), default=1)
        if s in r.label:
            out.append("")
            if widest > 1 and s % widest == 0:
                out.append("\t.balign %d, 0" % widest)
            ns = r.syms.get(s, [r.label[s]])
            for n in ns if r.label[s] in ns else [r.label[s]] + ns:
                out.append("%s:%s" % (n, " @ " + r.notes[n] if r.notes.get(n) else ""))
        if t:
            many = len(body) > 1
            for i, rec in enumerate(body):
                groups = []
                for o, w, x, n in rec:
                    if groups and groups[-1][0] == w and len(groups[-1][1]) < 16:
                        groups[-1][1].append(x), groups[-1][2].append(n)
                    else:
                        groups.append((w, [x], [n]))
                for k, (w, xs, ns) in enumerate(groups):
                    note = ([str(i)] if many and not k else []) + ([", ".join(ns)] if any(ns) and (len(rec) > 8 or not i) else [])
                    out.append("\t%s %s%s" % (DIRECTIVE[w], ", ".join(xs), " @ " + ": ".join(note) if note else ""))
            continue
        row, width, end = [], None, s

        def flush():
            if row:
                out.append("\t%s %s" % (DIRECTIVE[width], ", ".join(row)))
                row.clear()
        for o, w, x, _ in body:
            if o != end:                                # the zeros after a string
                flush()
                out.append("\t.balign 4, 0" if not o % 4 and o - end < 4 else "\t.space %d" % (o - end))
            if w == 0:
                flush()
                out.append("\t.asciz %s%s" % (quoted(x), comment(x)))
                end = o + len(x) + 1
                continue
            if w != width or len(row) >= (4 if w == 4 else 16):
                flush()
                width = w
            row.append(x)
            end = o + w
        flush()
        if end != e:
            out.append("\t.balign 4, 0" if not e % 4 and e - end < 4 else "\t.space %d" % (e - end))
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")


def write_header(d, path):
    logo = ["\t.byte " + ", ".join(str(x) for x in d[o:o + 16]) for o in range(4, 0xA0, 16)]
    out = ["@ the cartridge header. Made by tools/split.py; yours to edit", "\t@ boot logo, checked by the console"]
    out += logo[:-1] + ["\t.byte " + ", ".join(str(x) for x in d[0x94:0xA0])]
    out += ["\t.ascii %s @ title, 12 characters" % quoted(d[0xA0:0xAC]), "\t.ascii %s @ game code" % quoted(d[0xAC:0xB0]),
            "\t.ascii %s @ maker" % quoted(d[0xB0:0xB2]), "\t.byte %s @ fixed value, unit code, device type, 7 reserved, version" %
            ", ".join(str(x) for x in d[0xB2:0xBD]), "\t.byte %d @ checksum of 0xA0-0xBC" % d[0xBD], "\t.hword %d" % u16(d, 0xBE)]
    open(path, "w").write("\n".join(out) + "\n")


# -------------------------------------------------------------------- everything else
class Split:
    def __init__(self, ver, root):
        self.ver, self.root = ver, root
        code, refs, self.stamp = labels_of(ver)
        self.r = RomData(ver, code, refs)
        self.d, self.a = self.r.d, Assets(ver)
        self.base = table(self.d)
        self.rooms = [cstr(self.d, u32(self.d, self.base + i * SIZE) - ROM_BASE).strip() for i in range(COUNT)]

    def folder(self, *name):
        p = os.path.join(self.root, *name)
        os.makedirs(p, exist_ok=True)
        return p

    def same(self, new, old, what):
        if new != old:
            raise SystemExit("%s: %s does not give the original data back; please report this" % (self.ver, what))

    def users(self):
        """archive entry -> rooms that use it"""
        use = {}
        paths = world_map_paths(self.d)
        for i in range(COUNT):
            o = self.base + i * SIZE
            pal, terrain, place, path = struct.unpack_from("<4H", self.d, o + 4)
            path = paths.get(i, path)
            ks = [(0, pal), (5, terrain), (6, place), (7, path)]
            for k in range(4):
                b, t, m = struct.unpack_from("<3H", self.d, o + 0x10 + 0x14 * k)
                if b != 0xFFFF:
                    ks += [(2, b), (4, t), (3, m)]
                    if (t, "look") not in use:
                        use[t, "look"] = pal, b
            for k in ks:
                if k[1] != 0xFFFF and i not in use.setdefault(k, []):
                    use[k].append(i)
        return use

    def colours(self, pal):
        raw = self.a.stored(0, pal)
        return [F.rgb(u16(raw, 2 * i)) for i in range(len(raw) // 2)]

    def archive(self):
        d, use = self.d, self.users()
        ct, n = class_table(self.ver, d)
        self.sizes = [u32(d, ct + c * 24 + 20) for c in range(n)]
        nm, banks = names(), bank_users(self.ver, d)
        langs = self.a.count(8) // 2
        for t, folder in FOLDERS.items():
            out, entries = self.folder(folder), []
            for k in range(self.a.count(t)):
                off, size = self.a.ent[t, k]
                rooms = use.get((t, k), [])
                stem = "%03d" % k + ("_" + safe(self.rooms[rooms[0]]) if rooms else "")
                e = {"id": k}
                if t == 0:
                    raw, method, ext = d[off:off + size], None, ".pal"
                elif t == 8:
                    raw, method, ext = self.a.stored(8, k), None, ".json"
                    raw = raw[:u32(raw, u32(raw, 0) - 4)]
                    lang = EU_LANG[k % langs] if self.ver == "eu" else {"us": "en", "jp": "ja"}[self.ver]
                    stem = "%s_%s" % (lang, "extra" if k >= langs else "main")
                else:
                    raw, method, _ = codec.unpack(d, off)
                    ext = {1: "", 2: ".csv", 3: ".csv", 4: ".png"}.get(t, ".json")
                if t == 1:
                    own = banks.get(k, [])
                    stem = "%03X%s" % (k, "_" + safe(own[0][1]) if own else "")
                e["file"] = stem + ext
                path = os.path.join(out, e["file"])
                if method:
                    e["method"] = method
                if t == 0:
                    F.to_palette(raw, path)
                    new = F.from_palette(path)
                elif t == 1:
                    os.makedirs(path)
                    F.to_bank(raw, path, self.colours(u16(raw, 0))[:16])
                    new = F.from_bank(path)
                    if own:
                        e["used_by"] = [nm.get(c, "class%d" % c).lstrip("?") for c, _ in own]
                elif t == 4:
                    pal, rows = GREY, None
                    if (k, "look") in use:
                        p, b = use[k, "look"]
                        ti, row, _, _ = block_entries(self.a.unpacked(2, b))
                        rows, pal = {}, self.colours(p)
                        for x, y in zip(ti.ravel().tolist(), row.ravel().tolist()):
                            rows.setdefault(x, y if 16 * y < len(pal) else 0)
                    elif k in FONTS or k in KANA and self.ver != "eu":
                        e["font"] = {**FONTS, **KANA}[k][0]
                    e.update(F.to_tiles(raw, path, pal, rows))
                    new = F.from_tiles(path, e)
                elif t == 6:
                    F.to_placements(raw, path, self.sizes, nm)
                    new = F.from_placements(path, e, self.sizes)
                else:
                    to, back = {2: (F.to_blocks, F.from_blocks), 3: (F.to_map, F.from_map), 5: (F.to_terrain, F.from_terrain),
                                7: (F.to_paths, F.from_paths), 8: (F.to_text, F.from_text)}[t]
                    e.update(to(raw, path))
                    new = back(path, e)
                self.same(new, raw, path)
                if method:
                    self.same(codec.pack(new, method), d[off:off + size], path + " (packed)")
                if rooms:
                    e["used_by"] = [self.rooms[i] for i in rooms]
                entries.append(e)
            index = {"entries": entries}
            if t == 6:
                index["class_sizes"] = self.sizes
            F.dump_json(os.path.join(out, "index.json"), index)

    def bananas(self):
        d, out, by_room = self.d, self.folder("bananas"), {}
        for room, items in bananas(self.ver, d).items():
            by_room.setdefault(tuple(items), []).append(room)
        entries = []
        for i, (o, groups) in enumerate(self.r.banana_at):
            cells, spots = [], []
            for g in groups:
                x0, x1, y0, y1, n = struct.unpack_from("<4hH", d, g)
                bs = []
                for dx, dy, f in struct.iter_unpack("<2BH", d[g + 10:g + 10 + 4 * n]):
                    self.same(f >> 1, len(spots), "banana layout %d" % i)
                    bs.append([x0 + dx, y0 + dy] + (["bunch"] if f & 1 else []))
                    spots.append((x0 + dx, y0 + dy, bool(f & 1)))
                cells.append({"rect": [x0, x1, y0, y1], "bananas": bs})
            j = {"cells": cells}
            if u16(d, o + 2) != len(spots):
                j["count"] = u16(d, o + 2)
            rooms = by_room.get(tuple(spots), [])
            file = "%02d%s.json" % (i, "_" + safe(self.rooms[rooms[0]]) if rooms else "")
            F.dump_json(os.path.join(out, file), j)
            entries.append({"label": self.r.label[o], "file": file,
                            "used_by": [self.rooms[x] for x in rooms]})
        F.dump_json(os.path.join(out, "index.json"), {"entries": entries})

    def tile_anims(self):
        d, out, entries = self.d, self.folder("tile_anims"), []
        for i, (o, parts, _) in enumerate(self.r.anims):
            rows = []
            for k, (_, first, tiles, frames) in enumerate(parts):
                file = "%d_%d.png" % (i, k)
                px = F.tiles_to_px(b"".join(d[f:f + 32 * tiles] for f in frames))
                F.write_png(os.path.join(out, file), px.reshape(len(frames), tiles, 8, 8).transpose(0, 2, 1, 3).reshape(-1, tiles * 8), GREY)
                rows.append({"file": file, "first_tile": first})
            entries.append({"label": self.r.label[o], "parts": rows})
        F.dump_json(os.path.join(out, "index.json"), {"entries": entries})

    def sound(self):
        r, d, packed = self.r, self.d, self.ver == "eu"
        out, entries = self.folder("samples"), []
        for i, (s, (e, rate, _, _, rec)) in enumerate(sorted(r.samples.items())):
            _, _, _, _, _, n, _ = struct.unpack_from("<7I", d, r.records[rec])
            file = "%03d.wav" % i
            F.to_wav(d[s:e], rate, os.path.join(out, file))
            self.same(F.from_wav(os.path.join(out, file)), d[s:e], file)
            # the byte after a sample is what follows the last one when it plays on: the start of the loop, or silence
            loops = r.samples[s][3] in (2, 4)
            self.same(d[e], d[e - n] if loops else 0, "end of sample %d" % i)
            entry = {"label": r.label[s], "file": file}
            if loops:
                entry["loop_length"] = n
            entries.append(entry)
        F.dump_json(os.path.join(out, "index.json"), {"entries": entries})
        out, entries = self.folder("music"), []
        titles = sound_player_names(d)
        for i, (_, ts) in enumerate(r.track_lists):
            name = "%02d%s.mid" % (i, "_" + safe(titles[i]) if titles.get(i) else "")
            path = os.path.join(out, name)
            raw = [d[t:t + r.track_size[t]] for t in ts]
            division = u32(d, r.headers[i] + 4)
            F.to_midi(raw, division, packed, path)
            self.same(F.from_midi(path, packed), (raw, division), name)
            entries.append({"label": r.label[r.headers[i]], "file": name})
        F.dump_json(os.path.join(out, "index.json"), {"entries": entries})

    def run(self):
        out = self.folder("tables")
        for name, _, _, kind in self.r.regions:
            if kind == "table":
                write_table(self.r, name, os.path.join(out, name + ".s"))
        write_header(self.d, os.path.join(out, "header.s"))
        self.archive(), self.bananas(), self.tile_anims(), self.sound()
        _, a, b, _ = self.r.region("leftover")
        open(os.path.join(self.root, "leftover.bin"), "wb").write(self.d[a:b])


def main():
    ver = sys.argv[1]
    final = os.path.join(REPO_ROOT, "data", ver)
    orig = os.path.join(final, ".original.json")
    stamp = [FORMAT, labels_of(ver)[2]]
    tools = [digest(os.path.join(REPO_ROOT, "tools", f)) for f in ("split.py", "formats.py", "romdata.py")]
    old = None                                          # where changed files are moved to
    if os.path.isdir(final):
        if not os.path.exists(orig):
            raise SystemExit("data/%s/ was not made by this script. Move it away and try again." % ver)
        have, mine = json.load(open(orig)), changes(final)
        if "--force" in sys.argv:
            old = next(p for p in (final + ".old%d" % i for i in range(1, 1000)) if not os.path.exists(p)) if mine else None
        elif have["stamp"] == stamp and (mine or have.get("tools") == tools):
            os.utime(orig)
            return
        elif mine:
            raise SystemExit("data/%s/ comes from an older version of the tools and has your changes in it (%s%s).\nRun tools/split.py %s --force: "
                             "it moves that folder to data/%s.old1/ and makes a new one. Then put your changes into the new files." % (
                                 ver, ", ".join(mine[:5]), ", ..." if len(mine) > 5 else "", ver, ver))
    new = final + ".new"
    shutil.rmtree(new, ignore_errors=True)
    os.makedirs(new)
    Split(ver, new).run()
    files = {k: digest(p) for k, p in sorted(files_in(new).items())}
    with open(os.path.join(new, ".original.json"), "w") as f:
        json.dump({"stamp": stamp, "tools": tools, "files": files}, f, indent=0)
    if old:
        os.rename(final, old)
        print("%s: your changed files are in data/%s/" % (ver, os.path.basename(old)))
    elif os.path.isdir(final):
        shutil.rmtree(final)                            # nothing in it was changed
    os.rename(new, final)
    print("%s: wrote %d files to data/%s/" % (ver, len(files), ver))


if __name__ == "__main__":
    main()
