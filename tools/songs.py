#!/usr/bin/env python3
"""Walk every music track and report counts and sizes (no music data is printed).

Usage: tools/songs.py [ver ...]

Song header (0x14 bytes): u32 track count, u32 ticks per quarter note (480 or 384), ptr track list, ptr program map,
ptr instrument table. Event encoding differs per version, see docs/regional.md:
  us, jp   event byte, then (note / control / program / bend events only) a separate channel byte
  eu       one byte: event in the low nibble, channel in the high nibble
"""
import collections
import sys

from common import ROM_BASE, VERSIONS, is_rom_ptr, load, u32

NAMES = ["tempo", "wait8", "wait16", "wait24", "unk4", "note_on", "note_off", "control", "program", "skip1",
         "pitch_bend", "end", "nop"]
# operand bytes after the event byte (without the channel byte)
ARGS = [3, 1, 2, 3, 2, 2, 2, 2, 1, 1, 2, 0, 0]
HAS_CHANNEL = {5, 6, 7, 8, 9, 10}


def is_header(d, o):
    return 0 <= o < len(d) - 0x14 and u32(d, o + 4) in (384, 480) and 0 < u32(d, o) <= 16 \
        and all(is_rom_ptr(u32(d, o + k)) for k in (8, 12, 16))


def song_headers(d):
    """offsets of the song headers in song id order, from the pointer list that Snd_Init stores"""
    o = 0x530000
    while not all(is_header(d, u32(d, o + 4 * k) - ROM_BASE) for k in range(8)):
        o += 4
    out = []
    while is_header(d, u32(d, o) - ROM_BASE):
        out.append(u32(d, o) - ROM_BASE)
        o += 4
    return out


def walk(d, off, packed):
    start, count = off, collections.Counter()
    while True:
        ev = d[off]
        off += 1
        if packed:
            ev &= 0x0F
        if ev >= len(NAMES):
            raise ValueError("bad event 0x%02X at 0x%X" % (ev, off - 1))
        count[NAMES[ev]] += 1
        if ev == 11:
            return off - start, count
        off += ARGS[ev] + (1 if ev in HAS_CHANNEL and not packed else 0)


def main():
    for v in sys.argv[1:] or VERSIONS:
        d = load(v)
        total, tracks, events = 0, 0, collections.Counter()
        for h in song_headers(d):
            lst = u32(d, h + 8) - ROM_BASE
            for t in range(u32(d, h)):
                n, c = walk(d, u32(d, lst + 4 * t) - ROM_BASE, v == "eu")
                total, tracks, events = total + n, tracks + 1, events + c
        print("%s: %d songs, %d tracks, %d sequence bytes" % (v, len(song_headers(d)), tracks, total))
        print("   " + ", ".join("%s %d" % (k, events[k]) for k in NAMES if events[k]))


if __name__ == "__main__":
    main()
