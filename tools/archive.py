#!/usr/bin/env python3
"""Resource archive: summary per version, and which entries differ between versions.

Usage: tools/archive.py              summary of every version
       tools/archive.py us jp        entries that differ (by content, not by position)

GetResource(type, index):  sub = base + dir[type];  entry = base + u32(sub + 4 + index * 4);  u32(sub) = entry count
"""
import collections
import hashlib
import sys

from common import ROM_BASE, VERSIONS, load, u32

KIND = {0: "palettes", 1: "animation banks", 2: "background blocks", 3: "background maps", 4: "background tiles", 5: "room object lists",
        6: "room placement lists", 7: "type 7", 8: "text"}


def archive(d):
    """[(type, index, offset, size)], found through GetResource's literal pool."""
    i = d.find(bytes.fromhex("8000c0180068"), 0, 0x2000)          # lsls r0,#2 ; adds r0,r0,r3 ; ldr r0,[r0]
    lit = ((i - 2 + 4) & ~3) + d[i - 2] * 4
    dr, base = u32(d, lit) - ROM_BASE, u32(d, lit + 4) - ROM_BASE
    ents, cuts = [], set()
    for t in range((base - dr) // 4):
        sub = base + u32(d, dr + 4 * t)
        cuts.add(sub)
        for k in range(u32(d, sub)):
            o = base + u32(d, sub + 4 + 4 * k)
            ents.append((t, k, o))
            cuts.add(o)
    order = sorted(cuts)
    nxt = dict(zip(order, order[1:]))
    return [(t, k, o, nxt.get(o, o) - o) for t, k, o in ents]      # the very last entry gets size 0


def hashes(v):
    d = load(v)
    out = collections.defaultdict(list)
    for t, k, o, n in archive(d):
        out[t].append(hashlib.sha1(d[o:o + n]).hexdigest() if n else "end-of-archive")
    return out


def main():
    if len(sys.argv) == 3:
        a, b = hashes(sys.argv[1]), hashes(sys.argv[2])
        for t in sorted(a):
            sa, sb = set(a[t]), set(b[t])
            oa = [i for i, h in enumerate(a[t]) if h not in sb]
            ob = [i for i, h in enumerate(b[t]) if h not in sa]
            print("type %d %-21s %s %d / %s %d entries; only %s: %s; only %s: %s" % (
                t, KIND[t], sys.argv[1], len(a[t]), sys.argv[2], len(b[t]), sys.argv[1], oa or "-", sys.argv[2], ob or "-"))
        return
    for v in VERSIONS:
        ents = archive(load(v))
        print(v, "archive 0x%X-0x%X" % (min(e[2] for e in ents), max(e[2] for e in ents)))
        for t in sorted({e[0] for e in ents}):
            e = [x for x in ents if x[0] == t]
            print("   type %d %-21s %4d entries %8d bytes" % (t, KIND[t], len(e), sum(x[3] for x in e)))


if __name__ == "__main__":
    main()
