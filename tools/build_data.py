#!/usr/bin/env python3
"""Turn data/<ver>/ into what the assembler includes: build/<ver>/*.bin, and one .s per kind that puts labels to them.

  tools/build_data.py <ver>              everything in data/<ver>/ except tables/, which the assembler reads itself
  tools/build_data.py <ver> --finish     build/<ver>.raw, as linked -> build/<ver>.gba, filled up to the size of a cartridge
  tools/build_data.py <ver> --check      compare build/<ver>.gba with the original by checksum
"""
import hashlib
import os
import struct
import sys

import codec
import formats as F
from common import REPO_ROOT
from split import FOLDERS, changes

ORDER = [0, 1, 4, 2, 3, 5, 6, 7, 8]                    # how the archive is stored
SIZES = [8 << 20, 16 << 20]                             # up to 16 MB the save chip stays where the game looks for it


class Build:
    def __init__(self, ver):
        self.ver, self.src, self.out = ver, os.path.join(REPO_ROOT, "data", ver), os.path.join(REPO_ROOT, "build", ver)
        os.makedirs(self.out, exist_ok=True)

    def index(self, folder):
        path = os.path.join(self.src, folder, "index.json")
        return F.load_json(path)

    def path(self, folder, file):
        p = os.path.join(self.src, folder, file)
        F.check(os.path.exists(p), "%s: missing", p)
        return p

    def write(self, name, blob, lines):
        """one binary for all entries of a kind and the source that labels its parts"""
        with open(os.path.join(self.out, name + ".bin"), "wb") as f:
            f.write(b"".join(blob))
        with open(os.path.join(self.out, name + ".s"), "w") as f:
            f.write("@ made by tools/build_data.py from data/%s/%s\n" % (self.ver, name) + "\n".join(lines) + "\n")

    def piece(self, name, at, size):
        return '\t.incbin "build/%s/%s.bin", %d, %d' % (self.ver, name, at, size)

    def archive_entry(self, t, folder, e, sizes):
        path = self.path(folder, e["file"])
        if t == 0:
            return F.from_palette(path)
        if t == 8:
            return F.from_text(path, e)
        raw = {1: F.from_bank, 2: F.from_blocks, 3: F.from_map, 4: F.from_tiles, 5: F.from_terrain, 7: F.from_paths}.get(t)
        raw = raw(path, e) if raw else F.from_placements(path, e, sizes)
        if e.get("method", "best") != "best":
            return codec.pack(raw, e["method"])
        packed = [codec.pack(raw, m) for m in ("stored", "lz", "rle")]
        return min(packed, key=len)

    def archive(self):
        blob, lines, at = [], ["\t.balign 4, 0", "gResourceDir:"] + ["\t.word gResources_%s - gResourceBase" % FOLDERS[t] for t in range(9)] + ["gResourceBase:"], 0
        for t in ORDER:
            folder = FOLDERS[t]
            j = self.index(folder)
            offs = []
            for i, e in enumerate(j["entries"]):
                F.check(e["id"] == i, "%s/index.json: the entry after %d has id %s; ids must count up without gaps", folder, i - 1, e["id"])
                b = self.archive_entry(t, folder, e, j.get("class_sizes"))
                offs.append(at)
                blob.append(b)
                at += len(b)
            offs.append(-1 if t in (1, 8) else at)      # the end, which two of the lists leave out
            lines += [self.piece("archive", offs[0], at - offs[0]), "gResources_%s: @ count, offsets from gResourceBase" % folder]
            head = struct.pack("<%di" % (len(offs) + 1), len(offs) - 1, *offs)
            lines.append(self.piece("archive", at, len(head)))
            blob.append(head)
            at += len(head)
        self.write("archive", blob, lines)

    def bananas(self):
        lines = []
        for e in self.index("bananas")["entries"]:
            path = self.path("bananas", e["file"])
            j, n = F.load_json(path), 0
            label = e["label"]
            lines += ["\t.balign 16, 0", label + ":"]
            total = sum(len(c["bananas"]) for c in j["cells"])
            lines.append("\t.hword %d, %d" % (len(j["cells"]), j.get("count", total)))
            lines += ["\t.word %s_Cell%d" % (label, k) for k in range(len(j["cells"]))]
            for k, c in enumerate(j["cells"]):
                x0, x1, y0, y1 = c["rect"]
                lines += ["%s_Cell%d:" % (label, k), "\t.hword %d, %d, %d, %d, %d" % (x0, x1, y0, y1, len(c["bananas"]))]
                for b in c["bananas"]:
                    dx, dy = b[0] - x0, b[1] - y0
                    F.check(0 <= dx < 256 and 0 <= dy < 256, "%s: banana %s is outside the 256 x 256 pixels its cell can reach", path, b)
                    lines.append("\t.byte %d, %d\n\t.hword %d" % (dx, dy, n << 1 | (len(b) > 2 and b[2] == "bunch")))
                    n += 1
        self.write("bananas", [], lines + ["\t.balign 4, 0"])

    def tile_anims(self):
        blob, lines, at = [], [], 0
        for e in self.index("tile_anims")["entries"]:
            label, parts = e["label"], []
            for p in e["parts"]:
                im = F.read_png(self.path("tile_anims", p["file"]))
                F.check(im.shape[0] % 8 == 0 and im.shape[1] % 8 == 0, "%s: width and height must be multiples of 8", p["file"])
                n, w = im.shape[0] // 8, im.shape[1] // 8
                parts.append((p["first_tile"], w, n, F.px_to_tiles(im.reshape(n, 8, w, 8).transpose(0, 2, 1, 3).reshape(-1, 8, 8) & 15)))
            lines += ["\t.balign 16, 0", label + ":", "\t.word %d" % len(parts)] + ["\t.word %s_%d" % (label, k) for k in range(len(parts))]
            gfx = []
            for k, (first, w, n, raw) in enumerate(parts):
                lines += ["%s_%d: @ first tile, tiles, frames" % (label, k), "\t.hword %d\n\t.byte %d, %d" % (first, w, n)]
                lines += ["\t.word %s_%d_%d" % (label, k, f) for f in range(n)]
                here = []
                for f in range(n):
                    here += ["%s_%d_%d:" % (label, k, f), self.piece("tile_anims", at, 32 * w)]
                    blob.append(raw[32 * w * f:32 * w * f + 32 * w])
                    at += 32 * w
                gfx.append(here)
                lines.append("@GFX%d" % k)
            lines = self.place(lines, gfx)
        self.write("tile_anims", blob, lines + ["\t.balign 16, 0"])

    @staticmethod
    def place(lines, gfx):
        out = []
        for l in lines:
            out += gfx[int(l[4:])] if l.startswith("@GFX") else [l]
        return out

    def sound(self):
        blob, lines, at = [], [], 0
        for e in self.index("samples")["entries"]:
            raw = F.from_wav(self.path("samples", e["file"]))
            n = e.get("loop_length", 0)
            F.check(n <= len(raw), "samples/%s is shorter than its loop", e["file"])
            blob.append(raw + (raw[-n:][:1] if n else b"\0"))
            lines += [e["label"] + ":", self.piece("samples", at, len(raw)), e["label"] + "_End:", self.piece("samples", at + len(raw), 1)]
            at += len(raw) + 1
        self.write("samples", blob, lines)
        blob, lines, lists, at = [], [], ["\t.balign 4, 0"], 0
        for e in self.index("music")["entries"]:
            tracks, division = F.from_midi(self.path("music", e["file"]), self.ver == "eu")
            label = e["label"]
            lists += ["\t.set %s_TrackCount, %d" % (label, len(tracks)), "\t.set %s_Division, %d" % (label, division), "%s_Tracks:" % label]
            for t, raw in enumerate(tracks):
                name = "%s_Track%02d" % (label, t)
                lists.append("\t.word " + name)
                lines += [name + ":", self.piece("tracks", at, len(raw))]
                blob.append(raw)
                at += len(raw)
        self.write("tracks", blob, lines)
        self.write("track_lists", [], lists)

    def run(self):
        self.archive(), self.bananas(), self.tile_anims(), self.sound()


def finish(ver):
    """The original ROMs are filled up with old data that nothing uses. It stays where it was as far as there is room."""
    base = os.path.join(REPO_ROOT, "build", ver)
    rom = open(base + ".raw", "rb").read()
    rest = open(os.path.join(REPO_ROOT, "data", ver, "leftover.bin"), "rb").read()
    size = next((s for s in SIZES if len(rom) <= s), None)
    F.check(size, "the ROM is %d bytes, more than the 16 MB that fit", len(rom))
    if size == SIZES[0]:
        at = size - len(rest)
        rom += bytes(max(0, at - len(rom)))
        rom += rest[len(rom) - at:]
    else:
        rom += b"\xFF" * (size - len(rom))
    with open(base + ".gba", "wb") as f:
        f.write(rom)


def report(ver):
    """identical to the original, or different because of changes in data/; anything else is a mistake in the tools"""
    with open(os.path.join(REPO_ROOT, "build", ver + ".gba"), "rb") as f:
        got = hashlib.sha1(f.read()).hexdigest()
    want = next(l.split()[0] for l in open(os.path.join(REPO_ROOT, "checksums.sha1")) if l.split()[1].endswith("/%s.gba" % ver))
    mine = changes(os.path.join(REPO_ROOT, "data", ver))
    if got == want:
        print("build/%s.gba: OK, identical to the original" % ver)
    elif mine:
        print("build/%s.gba: built with your changes to %s" % (ver, ", ".join(mine[:8]) + (" and %d more" % (len(mine) - 8) if len(mine) > 8 else "")))
    else:
        raise F.DataError("build/%s.gba is NOT identical to the original, and nothing in data/%s/ was changed" % (ver, ver))


if __name__ == "__main__":
    try:
        if "--check" in sys.argv:
            report(sys.argv[1])
        elif "--finish" in sys.argv:
            finish(sys.argv[1])
        else:
            Build(sys.argv[1]).run()
    except F.DataError as e:
        sys.exit("error: %s" % e)
