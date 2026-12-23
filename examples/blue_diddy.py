#!/usr/bin/env python3
"""Example mod: Blue Diddy. Makes four small changes to data/<ver>/, one for each kind of file you are likely to start with:

  palettes/    Diddy's red cap and shirt turn blue
  text/        the first entry of the title menu says something else
  bananas/     bananas at the start of Jungle Hijinxs spell HI
  placements/  a DK Barrel close by, so you meet him right away

  python3 examples/blue_diddy.py us       (or eu, jp; run make once before, so that data/us/ exists)
  make us                                 builds build/us.gba

To go back to the original game: python3 tools/split.py us --force. It keeps the changed files as data/us.old1/ (or old2, ...)."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
from formats import dump_json, load_json          # noqa: E402

MENU = {"us": ("en_main.json", "GO BLUE"), "eu": ("en_main.json", "GO BLUE"), "jp": ("ja_main.json", "ブルー")}
START = 202                                       # number of the text "START"
HI = ["X.X.XXX",
      "X.X..X.",
      "XXX..X.",
      "X.X..X.",
      "X.X.XXX"]
LEFT, TOP, STEP = 150, 180, 12                    # where the bananas go, in pixels from the corner of the level


def clothes(data):
    """Pure reds (as much green as blue) become blues. His fur has more green than blue and stays."""
    bank = load_json(os.path.join(data, "sprites", "001_DiddyKong", "bank.json"))
    path = os.path.join(data, "palettes", "%03d.pal" % bank["palette"])
    lines = open(path).read().splitlines()
    for i in range(4, len(lines)):                # three header lines, then colour 0, which is see-through
        r, g, b = map(int, lines[i].split())
        if g == b < r:
            lines[i] = "%d %d %d" % (b, max(g, r // 3), r)
    with open(path, "w", newline="") as f:
        f.write("\r\n".join(lines) + "\r\n")


def menu(data, ver):
    name, new = MENU[ver]
    path = os.path.join(data, "text", name)
    bank = load_json(path)
    bank["strings"][START]["text"] = new
    dump_json(path, bank)


def bananas(data):
    """Every cell lists the bananas inside its rectangle (left, right, top, bottom), so each new one goes into the cell it lies in."""
    path = os.path.join(data, "bananas", "00_Jungle_Hijinxs.json")
    layout = load_json(path)
    for row, line in enumerate(HI):
        for col, c in enumerate(line):
            if c != "X":
                continue
            x, y = LEFT + col * STEP, TOP + row * STEP
            for cell in layout["cells"]:
                x0, x1, y0, y1 = cell["rect"]
                if x0 <= x <= x1 and y0 <= y <= y1:
                    break
            else:
                cell = {"rect": [x // 256 * 256, x // 256 * 256 + 255, y // 176 * 176, y // 176 * 176 + 175], "bananas": []}
                layout["cells"].append(cell)
            cell["bananas"].append([x, y])
    dump_json(path, layout)


def barrel(data):
    """A copy of a DK Barrel that is already in the level, at another place. The list is sorted by x."""
    path = os.path.join(data, "placements", "000_Jungle_Hijinxs.json")
    room = load_json(path)
    new = dict(next(p for p in room["placements"] if p["name"] == "DKBarrel"), x=300, y=245)
    room["placements"].append(new)
    room["placements"].sort(key=lambda p: p["x"])
    dump_json(path, room)


def main():
    ver = sys.argv[1] if len(sys.argv) == 2 else ""
    if ver not in MENU:
        raise SystemExit(__doc__)
    data = os.path.join(ROOT, "data", ver)
    if not os.path.exists(data):
        raise SystemExit("There is no data/%s/ yet. Run make %s first." % (ver, ver))
    if load_json(os.path.join(data, "text", MENU[ver][0]))["strings"][START]["text"] == MENU[ver][1]:
        raise SystemExit("data/%s/ has this mod already." % ver)
    clothes(data)
    menu(data, ver)
    bananas(data)
    barrel(data)
    print("Changed four files in data/%s/. Now run: make %s" % (ver, ver))


if __name__ == "__main__":
    main()
