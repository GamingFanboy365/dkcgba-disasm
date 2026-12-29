"""Rewrites songs of the GBA game for the four voices of the Game Boy.

The GBA mixes up to eight samples; the Game Boy has two square waves, one wave table and noise. The lowest notes go to the wave
channel, drums to noise, and the two loudest of the other notes to the squares.

One stream per voice, three bytes per event: note (0 = silence), sound byte, frames until the next event.
Note 0xFF ends the stream; the two bytes after it are the address to go on from, or 0 to stay silent.
"""
import bisect
import struct

from common import ROM_BASE, load
from extract_audio import decode_song
from songs import song_headers

HZ = 4194304 / 70224
DRUMS = (126, 127)
LOWEST = 24                     # MIDI key of note 1


def notes_of(song):
    seg, us, at, t = [], 500000, 0, 0.0
    ev = sorted(((e[0], i, k, e) for i, tr in enumerate(song["events"]) for k, e in enumerate(tr)), key=lambda x: x[:3])
    seg = [(0, 0.0, us)]
    for tick, _, _, e in ev:
        if e[1] == "tempo":
            t0, s0, u0 = seg[-1]
            seg.append((tick, s0 + (tick - t0) * u0 / 1e6 / song["ppqn"], e[3]))
    ticks = [s[0] for s in seg]

    def frame(tick):
        t0, s0, u0 = seg[bisect.bisect_right(ticks, tick) - 1]
        return int(round((s0 + (tick - t0) * u0 / 1e6 / song["ppqn"]) * HZ))

    vol, prog, on, out = [127] * 16, [0] * 16, {}, []
    for tick, _, _, e in ev:
        _, kind, ch, a, b = e
        if kind == "cc" and a == 7:
            vol[ch] = b
        elif kind == "program":
            prog[ch] = a
        elif kind == "on" and b:
            n = {"start": frame(tick), "end": None, "key": a, "power": b * vol[ch] / 16129, "prog": prog[ch]}
            on.setdefault((ch, a), []).append(n)
            out.append(n)
        elif kind == "off" or kind == "on":
            for n in on.pop((ch, a), []):
                n["end"] = frame(tick)
    end = frame(song["length"])
    for n in out:
        n["end"] = max(n["start"] + 1, end if n["end"] is None else n["end"])
    return out, end, frame(song["loop"][0]) if song["loop"] else 0


def share_out(notes):
    """[(start, end, key, power)] per voice"""
    voice = [[], [], [], []]

    def put(v, n):
        if voice[v] and voice[v][-1][1] > n["start"]:
            s, _, k, p = voice[v][-1]
            if s >= n["start"]:
                voice[v].pop()
            else:
                voice[v][-1] = (s, n["start"], k, p)
        voice[v].append((n["start"], n["end"], n["key"], n["power"]))

    def busy(v, t):
        return voice[v] and voice[v][-1][1] > t

    for n in sorted(notes, key=lambda n: (n["start"], -n["power"], -n["key"])):
        if n["power"] < .03:
            continue
        if n["prog"] in DRUMS:
            if not (busy(3, n["start"]) and voice[3][-1][0] == n["start"] and voice[3][-1][3] >= n["power"]):
                put(3, dict(n, end=n["start"] + 12))
            continue
        if n["key"] < 54 and not (busy(2, n["start"]) and voice[2][-1][2] <= n["key"] and voice[2][-1][0] == n["start"]):
            put(2, n)
            continue
        if any(busy(v, n["start"]) and voice[v][-1][2] == n["key"] for v in (0, 1)):
            continue
        free = [v for v in (0, 1) if not busy(v, n["start"])]
        if free:
            put(free[0], n)
        else:
            v = min((0, 1), key=lambda v: voice[v][-1][3])
            if voice[v][-1][3] <= n["power"] * 1.1 and voice[v][-1][0] < n["start"]:
                put(v, n)
    return voice


def sound(v, key, power, frames, kit):
    """(note, sound byte)"""
    if v == 3:
        k = kit.index(key) % 4                  # low drums first
        noise = (0x63, 0x34, 0x21, 0x11)[k]
        level = max(3, min(12, round(power * 13)))
        return noise, level << 4 | (2, 1, 1, 1)[k]
    note = key - LOWEST + 1
    while note < 13 + (0 if v == 2 else 12):    # the squares do not reach below this
        note += 12
    if v == 2:
        return note, 0x20 if power > .4 else 0x40
    level = max(3, min(11, round(4 + power * 8)))
    return note, level << 4 | (3 if frames < 20 else 5 if frames < 60 else 7)


def stream(events, v, end, loop, kit, base):
    """bytes of one voice; base: address of the first byte"""
    out, at, back = bytearray(), 0, None

    def rest(frames, first):
        note, snd = first
        while frames > 0:
            n = min(frames, 255)
            out.extend((note, snd, n))
            frames -= n
            note, snd = 0xFE, 0                 # 0xFE: leave the sound alone and wait

    for s, e, k, p in events + [(end, end, None, 0)]:
        if back is None and s >= loop:
            if at < loop:
                rest(loop - at, (0, 0))
                at = loop
            back = base + len(out)
        rest(s - at, (0, 0))
        at = max(at, s)
        if k is None:
            break
        e = min(e, end)
        rest(e - at, sound(v, k, p, e - at, kit))
        at = max(at, e)
    out.extend(b"\xff" + struct.pack("<H", back if loop is not None and back else 0))
    return bytes(out)


def convert(ver, numbers, looped):
    """the songs one after another. f(base address) -> song block: four stream addresses, then the streams"""
    d, notes, end, loop, kit = load(ver), [], 0, None, set()
    for number in numbers:
        ns, length, back = notes_of(decode_song(d, song_headers(d)[number] + ROM_BASE, ver == "eu"))
        notes += [dict(n, start=n["start"] + end, end=n["end"] + end) for n in ns]
        loop = back + end if loop is None else loop
        end += length
    loop = loop if len(numbers) == 1 else 0
    voices = share_out(notes)
    kit = sorted({n["key"] for n in notes if n["prog"] in DRUMS}) or [0]
    # a note may not run into the next one of its voice
    for v in voices:
        for i in range(len(v) - 1):
            if v[i][1] > v[i + 1][0]:
                v[i] = (v[i][0], v[i + 1][0]) + v[i][2:]

    def block(base):
        body, heads = b"", []
        for v in range(4):
            heads.append(base + 8 + len(body))
            s = stream(voices[v], v, end, loop, kit, base + 8 + len(body))
            if not looped:
                s = s[:-2] + b"\0\0"
            body += s
        return struct.pack("<4H", *heads) + body

    return block, end, [len(v) for v in voices]


def periods():
    """(square, wave) register values for note 1 up; the wave channel sounds an octave lower at the same value"""
    sq, wv = [0], [0]
    for i in range(1, 97):
        f = 440 * 2 ** ((i + LOWEST - 1 - 69) / 12)
        sq.append(max(0, min(2047, round(2048 - 131072 / f))))
        wv.append(max(0, min(2047, round(2048 - 65536 / f))))
    return struct.pack("<97H", *sq), struct.pack("<97H", *wv)
