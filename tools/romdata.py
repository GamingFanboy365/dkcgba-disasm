#!/usr/bin/env python3
"""What lies where in the ROM outside the code, and a label for every place something points to.

tools/gen_asm.py uses the labels in the code, tools/split.py writes the data between them to data/<ver>/. Tables are
followed with the types in symbols/structs.txt ("global gRoomTable Room[195]"); where nothing is declared, an aligned word
counts as a pointer if it leads to the start of a function or into the data. Bytes that only look like one are in NOT_POINTERS.

  tools/romdata.py <ver>        the regions, and how the tables are covered
"""
import re
import struct
import sys

from common import CODE_END, ROM_BASE, cstr, load, u16, u32
from fields import Decls
from songs import song_headers, walk
from symbols import read_syms

LEFTOVER = {"us": 0x7F2CD4, "eu": 0x7FF7A4, "jp": 0x7F5F94}     # what follows the last table, see docs/unused.md
WIDTH = {"u8": 1, "s8": 1, "u16": 2, "s16": 2, "u32": 4, "s32": 4, "func": 4, "ptr": 4}
SIGNED = {1: "b", 2: "h", 4: "i"}
# (symbol, offset): the same bytes in all three versions, so not an address
NOT_POINTERS = set()


class RomData:
    def __init__(self, ver, code_names=None, refs=()):
        """code_names: {offset: label} of the code. refs: offsets of data that the code uses"""
        self.ver, self.d, self.decls = ver, load(ver), Decls(ver)
        self.code = code_names or {}
        self.syms = {}                                  # offset -> [names], data symbols only
        self.notes = {}
        for a, n, c in read_syms(ver):
            if c.startswith("data") and a >= ROM_BASE:
                self.syms.setdefault(a - ROM_BASE, []).append(n)
                self.notes[n] = c[4:].strip(" .")
        self.at = {n: o for o, ns in self.syms.items() for n in ns}
        self.label = {o: ns[0] for o, ns in self.syms.items()}
        self.used = {n for ns in self.syms.values() for n in ns}
        self.types = {self.at[n]: t for n, t in self.decls.globals.items() if n in self.at}
        self.refs = set(refs)
        self.find_regions()
        self.name_sound()
        self.name_bananas()
        self.name_tile_anims()
        self.segments = {}
        self.follow_tables()

    # ---------------------------------------------------------------- layout
    def find_regions(self):
        d, at = self.d, self.at
        self.headers = song_headers(d)
        self.track_at, self.track_size = [], {}
        self.track_lists = []
        for h in self.headers:
            lst = u32(d, h + 8) - ROM_BASE
            ts = [u32(d, lst + 4 * t) - ROM_BASE for t in range(u32(d, h))]
            self.track_lists.append((lst, ts))
            for t in ts:
                self.track_size[t] = walk(d, t, self.ver == "eu")[0]
        self.pool_at = min(u32(d, h + 0x10) - ROM_BASE for h in self.headers)
        lists_end = max(l + 4 * len(t) for l, t in self.track_lists)
        first_list = min(l for l, _ in self.track_lists)
        n = 0
        while u32(d, self.pool_at + 4 * n) - ROM_BASE < first_list and ROM_BASE < u32(d, self.pool_at + 4 * n):
            n += 1
        while self.pool_at + 4 * n > at["gSongTable"]:
            n -= 1
        self.pool_count = n
        self.records = sorted({u32(d, self.pool_at + 4 * i) - ROM_BASE for i in range(n)})
        tracks = min(self.track_size)
        self.end_tracks = max(t + s for t, s in self.track_size.items())
        anim_end = at["gTileAnimData"] + self.size_of("gTileAnimData")
        self.regions = [                                        # name, start, end, kind
            ("header", 4, 0xC0, "header"),
            ("sound_math", at["gSndPitchTable"], at["gTileAnimData"], "table"),
            ("tile_anims", at["gTileAnimData"], anim_end, "tile_anims"),
            ("bananas", at["gBananaLayouts"], at["gBananaLayouts"] + self.size_of("gBananaLayouts"), "bananas"),
            ("tables_1", CODE_END[self.ver], at["gResourceDir"], "table"),
            ("archive", at["gResourceDir"], at["gPowersOf10"], "archive"),
            ("tables_2", at["gPowersOf10"], self.pool_at, "table"),
            ("instruments", self.pool_at, first_list, "table"),
            ("track_lists", first_list, lists_end, "track_lists"),
            ("samples", lists_end, tracks, "samples"),
            ("tracks", tracks, self.end_tracks, "tracks"),
            ("tables_3", self.end_tracks, LEFTOVER[self.ver], "table"),
            ("leftover", LEFTOVER[self.ver], len(d), "leftover")]

    def size_of(self, name):
        return int(re.search(r"size=(0x\w+)", self.notes[name])[1], 16)

    def region(self, name):
        return next(r for r in self.regions if r[0] == name)

    def set_label(self, off, name):
        if off in self.label:
            return self.label[off]
        base, n = name, 2
        while name in self.used:
            name, n = "%s_%d" % (base, n), n + 1
        self.used.add(name)
        self.label[off] = name
        return name

    # ---------------------------------------------------------------- names of the structured parts
    def name_sound(self):
        d = self.d
        self.types[self.pool_at] = "ptr[%d]" % self.pool_count
        self.set_label(self.pool_at, "gSndInstrumentPool")
        self.types[self.at["gSongTable"]] = "ptr[%d]" % len(self.headers)
        self.samples = {}                                       # start -> (end, rate, loop length, loop type, record)
        for i, r in enumerate(self.records):
            self.set_label(r, "gInstrument_%03d" % i)
            self.types[r] = "SndInstrument"
            kind, loop, rate, _, a, n, b = struct.unpack_from("<7I", d, r)
            if kind in (0x20, 0x21):
                self.samples.setdefault(a - ROM_BASE, (b - ROM_BASE, rate, n, loop, i))
            else:
                self.set_label(u32(d, r + 0x20) - ROM_BASE, "gInstrumentParts_%03d" % i)
                self.set_label(u32(d, r + 0x1C) - ROM_BASE, "gKeyMap_%03d" % i)
                self.types.setdefault(u32(d, r + 0x1C) - ROM_BASE, "u8[128]")
        for i, s in enumerate(sorted(self.samples)):
            self.set_label(s, "gSample_%03d" % i)
            self.set_label(self.samples[s][0], "gSample_%03d_End" % i)
        self.song_fields = {}
        for i, h in enumerate(self.headers):
            name = self.set_label(h, "gSong_%02d" % i)
            self.types[h] = "SndSong"
            self.set_label(self.track_lists[i][0], name + "_Tracks")
            self.song_fields[h], self.song_fields[h + 4] = name + "_TrackCount", name + "_Division"
            self.set_label(u32(d, h + 0xC) - ROM_BASE, "gSndPrograms")
            self.types.setdefault(u32(d, h + 0xC) - ROM_BASE, "u8[128]")
            for t, o in enumerate(self.track_lists[i][1]):
                self.set_label(o, "%s_Track%02d" % (name, t))

    def name_bananas(self):
        """layouts in the order they are stored, and every one's groups"""
        d, (_, a, b, _) = self.d, self.region("bananas")
        self.banana_at, o = [], a
        while o < b:
            n = u16(d, o)
            groups = [u32(d, o + 4 + 4 * i) - ROM_BASE for i in range(n)]
            self.banana_at.append((o, groups))
            self.set_label(o, "gBananaLayouts_%02d" % (len(self.banana_at) - 1))
            end = o + 4 + 4 * n
            for g in groups:
                if g != end:
                    raise ValueError("banana group at 0x%X, expected 0x%X" % (g, end))
                end = g + 10 + 4 * u16(d, g + 8)
            o = end + 15 & ~15

    def name_tile_anims(self):
        d, (_, a, b, _) = self.d, self.region("tile_anims")
        self.anims, o = [], a
        while o < b:
            parts = []
            end = o + 4 + 4 * u32(d, o)
            for i in range(u32(d, o)):
                p = u32(d, o + 4 + 4 * i) - ROM_BASE
                first, tiles, frames = struct.unpack_from("<H2B", d, p)
                parts.append((p, first, tiles, [u32(d, p + 4 + 4 * f) - ROM_BASE for f in range(frames)]))
                end = max([end, p + 4 + 4 * frames] + [f + 32 * tiles for f in parts[-1][3]])
            end = end + 15 & ~15
            self.anims.append((o, parts, end))
            self.set_label(o, "gTileAnim_%d" % (len(self.anims) - 1))
            o = end

    # ---------------------------------------------------------------- tables
    def flatten(self, t, off=0, name=""):
        """[(offset, type, name)] of the plain values in a structure"""
        s, out = self.decls.structs[t], []
        for f in sorted(s.fields.values(), key=lambda f: f.off):
            for i in range(f.count):
                o, n = off + f.off + i * f.size, name + f.name + ("[%d]" % i if f.count > 1 else "")
                if f.type in self.decls.structs:
                    out += self.flatten(f.type, o, n + ".")
                else:
                    out.append((o, f.type, n))
        return out

    def in_tables(self, o):
        return any(a <= o < b for _, a, b, k in self.regions if k == "table")

    def in_data(self, o):
        return any(a <= o < b for _, a, b, k in self.regions)

    def target(self, v, strict):
        """offset a word points to, or None"""
        if not ROM_BASE <= v < ROM_BASE + len(self.d):
            return None
        o = v - ROM_BASE
        if o & ~1 in self.code and not self.in_data(o):
            return o
        if self.in_tables(o) or not strict and self.in_data(o):
            return o
        return o if o in self.label else None

    def text_at(self, o):
        e = self.d.find(b"\0", o)
        s = self.d[o:e]
        return s if len(s) > 2 and all(32 <= c < 127 or c == 10 or c > 0xA0 for c in s) else None

    def follow(self, v, where, field, strict=True):
        """label for the target of a pointer, made up if there is none"""
        o = self.target(v, strict)
        if o is None:
            return None
        if o & ~1 in self.code and not self.in_data(o):
            return self.code[o & ~1]
        if o not in self.label:
            s = self.text_at(o)
            if s:
                name = "gStr_" + (re.sub(r"[^A-Za-z0-9]+", "_", s.decode("cp1252", "replace")).strip("_")[:28] or "%X" % o)
            else:
                name = where + "_" + (field or "Data")
            self.set_label(o, name)
            self.todo.append(o)
        return self.label[o]

    def follow_tables(self):
        self.todo = []
        for o in sorted(self.refs):
            if o not in self.label and self.in_tables(o):
                s = self.text_at(o)
                self.set_label(o, "gStr_" + re.sub(r"[^A-Za-z0-9]+", "_", s.decode("cp1252", "replace")).strip("_")[:28] if s else "g_%08X" % (ROM_BASE + o))
        while True:
            before = len(self.label)
            for name, a, b, kind in self.regions:
                if kind == "table":
                    self.segments[name] = self.cut(a, b)
            if len(self.label) == before:
                break

    def cut(self, a, b):
        """[(offset, end, type or None, items)] with one part per label; items: (offset, width, text, field name)"""
        marks = sorted({a, b} | {o for o in self.label if a < o < b})
        out = []
        for s, e in zip(marks, marks[1:]):
            name, t = self.label.get(s, "gData_%X" % s), self.types.get(s)
            if t:
                base, _, n = t.partition("[")
                n = int(n[:-1], 0) if n else 1
                plain = base in WIDTH or base.endswith("*")
                size = (4 if base.endswith("*") else WIDTH[base]) if plain else self.decls.structs[base].size
                if size and s + size * n > e and (e - s) % size == 0:   # a label inside: the rest of the table goes on there
                    self.types.setdefault(e, "%s[%d]" % (base, n - (e - s) // size))
                    n = (e - s) // size
                if size and s + size * n <= e:
                    fields = [(0, base, "")] if plain else self.flatten(base)
                    recs = [self.record(s + i * size, size, fields, name) for i in range(n)]
                    out.append((s, s + size * n, t, recs))
                    s += size * n
            if s < e:
                out.append((s, e, None, self.guess(s, e, name)))
        return out

    def value(self, o, w, signed):
        return struct.unpack_from("<" + (SIGNED[w] if signed else SIGNED[w].upper()), self.d, o)[0]

    def record(self, o, size, fields, name):
        items, p = [], o
        for f, t, n in fields + [(size, None, None)]:
            while p < o + f:                                    # not declared
                w = 4 if p % 4 == 0 and p + 4 <= o + f else 2 if p % 2 == 0 and p + 2 <= o + f else 1
                items.append((p, w, str(self.value(p, w, False)), "-"))
                p += w
            if t is None:
                break
            w = WIDTH.get(t, 4)
            v = self.value(p, w, t[0] == "s")
            text = str(v)
            if w == 4 and p in self.song_fields:
                text = self.song_fields[p]
            elif w == 4 and t[0] not in "su":
                clean = re.sub(r"\W", "", n)
                text = self.follow(v, name, clean[:1].upper() + clean[1:], False) or ("0x%08X" % v if v else "0")
            elif w == 4 and abs(v) > 0xFFFFFF:
                text = "0x%08X" % (v & 0xFFFFFFFF)
            items.append((p, w, text, n))
            p += w
        return items

    def guess(self, a, b, name):
        """a table without a declared type: pointers, text, or numbers of the size given in the symbol's comment"""
        d, note = self.d, self.notes.get(name, "")
        items, o, first = [], a, self.at.get(name, a)
        m = re.search(r"\b([us])(8|16|32)\b", note)
        width, signed = (int(m[2]) // 8, m[1] == "s") if m else (1, False)
        seq = name.startswith("gSeq")
        if seq:
            width, signed = 2, True
        if a % width or name.endswith("_Frames"):
            width = 1
        while o < b:
            if o % 4 == 0 and o + 4 <= b and (name, o - first) not in NOT_POINTERS:
                v = u32(d, o)
                t = self.follow(v, name, "Frames" if seq else "Data") if v else None
                if t:
                    items.append((o, 4, t, ""))
                    o += 4
                    continue
            s = self.text_at(o) if o in self.label or not items or items[-1][1] == 0 else None
            if s and o + len(s) < b and width == 1:
                items.append((o, 0, s, ""))                     # width 0: a string and its zero
                o += len(s) + 1
                while o < b and o % 4 and not d[o]:
                    o += 1
                continue
            w = width if o + width <= b else 1
            items.append((o, w, str(self.value(o, w, signed)), ""))
            o += w
        return items


def main():
    ver = sys.argv[1]
    names = {}
    for line in open("asm/%s/functions.txt" % ver):
        if line[0] != "#":
            a, _, n = line.split()
            names[int(a, 16) - ROM_BASE] = n
    r = RomData(ver, names)
    for n, a, b, k in r.regions:
        print("%-12s 0x%06X-0x%06X %8d bytes" % (n, a, b, b - a))
    print(len(r.label), "labels;", len(r.samples), "samples;", len(r.banana_at), "banana layouts;", len(r.anims), "tile animations")
    typed = sum(e - s for seg in r.segments.values() for s, e, t, _ in seg if t)
    print("typed", typed, "untyped", sum(e - s for seg in r.segments.values() for s, e, t, _ in seg if not t))
    return r


if __name__ == "__main__":
    main()
