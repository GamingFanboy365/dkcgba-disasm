"""The pictures that say what to do in a bonus room: a picture of the GBA with a line of text over it."""
import struct
import unicodedata

import numpy as np
from PIL import Image

import extract_text as T
from common import u16
from extract_backgrounds import draw_layer
from gfx import Assets, sheet, tiles4
from level import backdrop
from rooms import SIZE, table

GOALS = [("FIND", 147, 0), ("STOP", 148, 1), ("WARP", 189, 10)]     # name, room of the picture, line of the text
TEXT = 3                                                            # the string with all these lines
LATIN = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz!0123456789?"
KONG_SIZE = .75
DASH = 74                           # the large font has the dash, the kana do not
EDGE, FILL = (214, 0, 0), (255, 222, 33)


def text(ver, line):
    """the line as an RGBA picture 16 pixels high"""
    a = Assets(ver)
    s = T.strings(a.stored(8, 0))[TEXT][1].split("\n")[line]
    japan = ver == "jp"
    font = sheet(tiles4(a.unpacked(4, 4 if japan else 2)), 16, 1, 2 if japan else 4)
    dash = sheet(tiles4(a.unpacked(4, 2)), 16, 1, 4)[DASH // 16 * 32 + 8:, DASH % 16 * 8:][:16, :8]
    cells = []
    for c in s:
        if japan:
            base, *mark = unicodedata.normalize("NFD", c)
            i = DASH if base == "ー" else T.KANA.find(base)
            cells.append((i, {"\u3099": T.KANA.index("゛"), "\u309a": T.KANA.index("゜")}.get(mark[0]) if mark else None))
        else:
            cells.append((LATIN.find(c), None))

    def glyph(i):
        if i == DASH:
            return dash
        y = i // 16 * (16 if japan else 32) + (0 if japan else 8)
        return font[y:y + 16, i % 16 * 8:i % 16 * 8 + 8]

    wide = 9 if japan else 8
    px = np.zeros((18, len(cells) * wide + 6), np.uint8)
    for k, (i, mark) in enumerate(cells):
        for g, dx, dy in ([(glyph(i), 0, 2)] if i >= 0 else []) + ([(glyph(mark), 6, 0)] if mark else []):
            part = px[dy:dy + 16, k * wide + dx:k * wide + dx + 8]
            part[:] = np.where(g[:, :part.shape[1]] > 0, g[:, :part.shape[1]], part)
    out = np.zeros(px.shape + (4,), np.uint8)
    out[px > 0] = FILL + (255,)
    out[(px > 0) & (px <= 6)] = EDGE + (255,)
    return Image.fromarray(out)


def kongs(ver, room):
    """the front layer alone: the two Kongs and what they show, as an RGBA picture"""
    a = Assets(ver)
    o = table(a.d) + room * SIZE
    b, t, m = struct.unpack_from("<3H", a.d, o + 0x10)
    px, _, _ = draw_layer(a, b, t, m)
    im = Image.fromarray(a.palette(u16(a.d, o + 4)).reshape(-1, 4)[px].astype(np.uint8)).crop((0, 0, 240, 160))
    return im.crop(im.getbbox())


def picture(ver, room, line):
    """what to do at the top, the Kongs at the bottom, both in the middle"""
    bg = Image.fromarray(backdrop(ver, room, (1,)).astype(np.uint8)).crop((0, 0, 240, 160))
    out = bg.crop((31, 0, 209, 160)).resize((160, 144), Image.LANCZOS).convert("RGBA")
    k = kongs(ver, room)
    hard = k.getchannel("A").resize((round(k.width * KONG_SIZE), round(k.height * KONG_SIZE)), Image.BOX).point(lambda v: 255 * (v > 127))
    k = k.resize(hard.size, Image.HAMMING)
    k.putalpha(hard)
    out.alpha_composite(k, (80 - k.width // 2, 142 - k.height))
    t = text(ver, line)
    t = t.crop(t.getbbox())
    out.alpha_composite(t, (80 - t.width // 2, 6))
    return np.asarray(out.convert("RGB")).astype(np.float32)
