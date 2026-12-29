"""The title picture: the GBA backdrop with the logo, which the GBA draws with sprites."""
import numpy as np
from PIL import Image

from level import backdrop

ROOM = 179
EDGE = 24                       # the backdrop starts this far into its map
TALL = .9                       # height of this screen compared to the GBA's
SMALL = .72                     # size of the logo, the widest one fills the screen

# The parts of the finished logo from top to bottom. Their pieces: animation bank, animation, frame, x and y on the GBA screen.
DONKEY_KONG = [(0, 0, 120), (1, 0, 120)]
COUNTRY = [(0, i, x) for i, x in enumerate((52, 82, 106, 130, 152, 174, 196))] + [(2, 0, 212)]      # one frame per letter, then TM


def western(kong, country):
    return [[(kong, a, f, x, 60) for a, f, x in DONKEY_KONG], [(country, a, f, x, 112) for a, f, x in COUNTRY]]


LOGO = {"us": western(0xEB, 0xEA), "eu": western(0xF3, 0xF2),
        # Japan: SUPER with the name in Japanese, then DONKEY KONG with the trademark sign
        "jp": [[(0xEB, 0, 0, 120, 85)], [(0xEC, a, f, x, 78) for a, f, x in DONKEY_KONG] + [(0xEB, 2, 0, 120, 85)]]}


def part(sprites, pieces):
    """one part of the logo on a GBA screen of its own"""
    im = Image.new("RGBA", (240, 160))
    for bank, anim, frame, x, y in pieces:
        p, (ox, oy) = sprites.picture(bank, anim, frame)
        one = Image.new("RGBA", im.size)
        one.paste(p, (x - ox, y - oy))
        im.alpha_composite(one)
    return im


def picture(ver, sprites):
    bg = Image.fromarray(backdrop(ver, ROOM, (1, 0)).astype(np.uint8)).crop((EDGE, EDGE, EDGE + 240, EDGE + 160))
    out = bg.crop((28, 0, 206, 160)).resize((160, 144), Image.LANCZOS).convert("RGBA")
    parts = [part(sprites, p) for p in LOGO[ver]]
    boxes = [p.getbbox() for p in parts]
    middle = (min(b[0] for b in boxes) + max(b[2] for b in boxes)) / 2
    for p, (x0, y0, x1, y1) in zip(parts, boxes):
        # the letters shrink evenly, but the middle of each part stays at its height on the screen
        p = p.crop((x0, y0, x1, y1)).resize((round((x1 - x0) * SMALL), round((y1 - y0) * SMALL)), Image.HAMMING)
        # hard edges: a tile has only four colours, none to spare for mixtures of letter and backdrop
        p.putalpha(p.getchannel("A").point(lambda v: 255 * (v > 127)))
        out.alpha_composite(p, (round(80 + (x0 - middle) * SMALL), round((y0 + y1) / 2 * TALL - p.height / 2)))
    return np.asarray(out.convert("RGB")).astype(np.float32)
