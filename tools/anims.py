#!/usr/bin/env python3
"""Animation banks (archive type 1): list them, or render frames from your own ROM.

Bank: u16 default palette (archive type 0), u8 animation count, u8 ?, u32 offset[count + 1] (last = bank size).
Animation: u32 frame count (low byte), then (count + 1) x {u32 graphics, u32 pieces}; offsets are from the animation
      start and the last record holds the end offsets.
Piece: {s8 dx, s8 dy, u8 tiles, u8 OAM shape << 6 | size << 2}, relative to the previous piece. Tiles are 4bpp, 1D order.
If a frame's graphics take fewer bytes than its tiles need, they are a compressed resource of their own (header and
      methods as in the archive). Banks stored with method 0x40 do this so that frames can be unpacked straight from ROM.

Usage: tools/anims.py <ver> list
       tools/anims.py <ver> render <bank> [out.png]     one row per animation (needs Pillow)
"""
import struct
import sys

from actors import decompress
from archive import archive
from common import load, u16, u32

OAM = {0x00: (8, 8), 0x04: (16, 16), 0x08: (32, 32), 0x0C: (64, 64), 0x40: (16, 8), 0x44: (32, 8), 0x48: (32, 16),
       0x4C: (64, 32), 0x80: (8, 16), 0x84: (8, 32), 0x88: (16, 32), 0x8C: (32, 64)}


class Banks:
    def __init__(self, ver):
        self.d = load(ver)
        ents = archive(self.d)
        self.off = {k: o for t, k, o, _ in ents if t == 1}
        self.pal = {k: o for t, k, o, _ in ents if t == 0}

    def raw(self, i):
        return decompress(self.d, self.off[i])

    def palette(self, i):
        out = [(0, 0, 0, 0)]
        for k in range(1, 16):
            c = u16(self.d, self.pal[i] + 2 * k)
            out.append(tuple((c >> s & 31) * 255 // 31 for s in (0, 5, 10)) + (255,))
        return out

    def anims(self, i):
        raw, out = self.raw(i), []
        for a in range(raw[2]):
            base = u32(raw, 4 + 4 * a)
            recs = [struct.unpack_from("<2I", raw, base + 4 + 8 * f) for f in range(raw[base] + 1)]
            frames = []
            for (g, p), (g2, p2) in zip(recs, recs[1:]):
                pieces = [struct.unpack_from("<bbBB", raw, base + q) for q in range(p, p2, 4)]
                px, size = raw[base + g:base + g2], 32 * sum(q[2] for q in pieces)
                if len(px) == 4 and not any(px):          # reserves tiles only; the game draws into them at run time
                    px = bytes(size)
                elif len(px) != size:
                    px = decompress(raw, base + g)
                    assert len(px) == size, (i, a, len(px), size)
                frames.append((px, pieces))
            out.append(frames)
        return out


def frame_image(frame, pal):
    from PIL import Image
    data, pieces = frame
    x = y = t = 0
    boxes = []
    for dx, dy, n, attr in pieces:
        x, y = x + dx, y + dy
        boxes.append((x, y) + OAM[attr])
    if not boxes:
        return Image.new("RGBA", (1, 1)), (0, 0)
    x0, y0 = min(b[0] for b in boxes), min(b[1] for b in boxes)
    im = Image.new("RGBA", (max(b[0] + b[2] for b in boxes) - x0, max(b[1] + b[3] for b in boxes) - y0))
    done = set()                                    # the first piece is in front where pieces overlap
    for bx, by, w, h in boxes:
        for i in range(w * h // 64):
            for k in range(64):
                o = 32 * t + k // 2
                v = (data[o] >> (4 * (k & 1))) & 15 if o < len(data) else 0
                at = bx - x0 + i % (w // 8) * 8 + k % 8, by - y0 + i // (w // 8) * 8 + k // 8
                if v and at not in done:
                    im.putpixel(at, pal[v])
                    done.add(at)
            t += 1
    return im, (-x0, -y0)


def main():
    b = Banks(sys.argv[1])
    if sys.argv[2] == "list":
        for i in sorted(b.off):
            try:
                raw, an = b.raw(i), b.anims(i)
                print("%3d 0x%03X  palette %3d  %2d animations  frames %s" % (i, i, u16(raw, 0), len(an), " ".join(str(len(f)) for f in an)))
            except (ValueError, IndexError, struct.error) as e:
                print("%3d 0x%03X  not parsed: %s" % (i, i, e))
        return
    from PIL import Image
    i = int(sys.argv[3], 0)
    pal = b.palette(u16(b.raw(i), 0))
    rows = [[frame_image(f, pal)[0] for f in an] for an in b.anims(i)]
    sheet = Image.new("RGBA", (max(sum(m.width + 2 for m in r) for r in rows if r), sum(max(m.height for m in r) + 2 for r in rows if r)), (64, 96, 128, 255))
    y = 0
    for r in filter(None, rows):
        x = 0
        for m in r:
            sheet.alpha_composite(m, (x, y))
            x += m.width + 2
        y += max(m.height for m in r) + 2
    sheet.save(sys.argv[4] if len(sys.argv) > 4 else "bank%03X.png" % i)


if __name__ == "__main__":
    main()
