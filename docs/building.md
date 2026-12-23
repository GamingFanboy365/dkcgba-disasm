# Building, and changing the game

`make` takes your ROM apart and puts it together again:

```
baserom_us.gba ─┬─ tools/gen_asm.py ──> asm/us/    code, as assembly
                └─ tools/split.py ────> data/us/   graphics, levels, music, text, tables
asm/us/ + data/us/ ── tools/build_data.py, assembler, linker ──> build/us.gba
```

The ROM in `build/` is made only from `asm/` and `data/`. With nothing changed it is identical to yours. `make` says which it is:

```
build/us.gba: OK, identical to the original
build/us.gba: built with your changes to text/en_main.json
```

`asm/` and `data/` come from your ROM. Git ignores both, and they must not be committed.

## What to edit

* **`data/<ver>/` is yours to edit.** `make` writes it once and does not touch it again while it holds changes. `make clean`
  leaves it alone too. To start over, run `python3 tools/split.py us --force`; your version is kept as `data/us.old1/`.
* **`asm/<ver>/` is not.** It is written again whenever the symbols or tools change. Names belong in `symbols/`.
* If the tools change while you have edits, `make` stops and says so instead of overwriting anything.

Nothing has to keep its size. All pointers in code and data are labels, so everything behind a longer file moves along. The
original ROMs are 8 MB. If yours grows past that, it becomes a 16 MB ROM.

## An example mod

[`examples/blue_diddy.py`](../examples/blue_diddy.py) changes four files, one of each kind that is easy to start with: Diddy's palette
turns blue, the first menu entry gets a new text, bananas at the start of Jungle Hijinxs spell HI, and a DK Barrel stands close by.

```bash
make us
```

```bash
python3 examples/blue_diddy.py us
```

```bash
make us
```

It works for `eu` and `jp` too. The script does nothing you could not do by hand: open the files it names and look at what changed. To see
the start of the level you need a new game. Going back to the original is `python3 tools/split.py us --force`, then `make us`.

Things it shows:

* Sprites that share a palette change together. In the US version, banks `001`, `002`, `004`, `0C0`, `0D7` and `10F` all use palette 80.
* New bananas go into the cell whose rectangle they lie in. A placement is easiest to make by copying one of the same class, because its
  `fields` are then right already.

## The files

Every folder but `tables` has an `index.json` that lists its files in order. Most also say which rooms or objects use a file.

| Folder | Format | Notes |
|---|---|---|
| `palettes/` | JASC `.pal`, 16 or 256 colours | The GBA has 32 steps per colour, so the lowest three bits are dropped |
| `tiles/` | PNG, 16 tiles of 8 x 8 in a row | Indexed colour. Only the colour number matters, modulo 16. To add tiles, make the picture taller and raise `tiles` in the index |
| `blocks/` | CSV, one line per block of 3 x 3 tiles | A cell is `tile:palette row`, then `x` or `y` if it is mirrored: `412:3xy` |
| `maps/` | CSV of block numbers | One line per row of the level |
| `terrain/` | JSON | What the Kongs stand on: zones with a type and corner points |
| `placements/` | JSON | Objects of a room: class, position, flags and the class's own fields ([actors.md](actors.md)) |
| `paths/` | JSON | Roads on the world map and routes of moving objects |
| `bananas/` | JSON | Cells with a rectangle and the bananas in it. A third value `"bunch"` makes it a bunch |
| `text/` | JSON | Two banks per language. `\n` is a new line |
| `sprites/` | A folder per animation bank: `bank.json` and a PNG per animation | See below |
| `tile_anims/` | PNG | Animated background tiles |
| `music/` | MIDI, format 0 or 1, up to 16 tracks | Programs are the game's instruments. Events the driver does not know are ignored |
| `samples/` | WAV, uncompressed, mono, 8 bits | `loop_length` in the index is the length of the part that repeats, counted back from the end |
| `tables/` | Assembly | Every table of the game with its fields as comments ([data.md](data.md)), the cartridge header, instruments |
| `leftover.bin` | Raw bytes | The unused end of the ROM ([unused.md](unused.md)) |

A mistake in a file stops the build with the name of the file and what is wrong with it.

### Sprites

An animation is one picture with its frames side by side, `columns` in a row. `canvas` is the frame's `x, y, width, height` around
the sprite's origin. `pieces` are the hardware sprites that make up the frame, as `x, y, width, height`, front to back. Only what
lies inside a piece is stored. Hardware sprites come in these sizes: 8x8, 16x16, 32x32, 64x64, 16x8, 32x8, 32x16, 64x32 and the
same upright.

Where pieces of a frame lie over each other, the hidden part cannot be in the same picture. Such a frame takes more than one cell,
and its pieces have a fifth value that says which.

To change how a sprite looks, paint inside the pieces and keep the picture indexed. Colour 0 is see-through.

### Compression

`method` in an index or `bank.json` says how an entry is packed: `lz`, `rle`, `huffman` or `none`. `tools/codec.c` packs in the same
way as the original tools did, down to the byte. That is why the build can come out identical.

## How it is checked

* `gen_asm.py` assembles the code once against your ROM (`check.s`) and stops at any byte of the code area that is neither code,
  known data nor padding.
* `split.py` turns every file back into ROM data right after writing it and compares.
* `make` compares the finished ROM with the original.

To make sure no address is left over as a plain number, all three versions were built with extra bytes in five tables, which moves
nearly all the data. The shifted ROMs showed the same pictures as the originals in the title menu and in seven rooms (six in Europe and
Japan). The US one also gave exactly the same sound over 23 seconds. Forcing Orang-Utan Gang from the title menu
crashes the original European and Japanese ROMs in the emulator, so that level was compared in the US version only.

Changed text, bananas, objects, maps, Diddy's pictures and a new song were also built and tried in the US version.

## Limits

* Room, actor, sprite bank and song ids are positions in lists, and code refers to them by number. Adding entries at the end is
  fine. Taking one out shifts the ones after it.
* Changing `asm/` by hand works for a test, but the next run of `gen_asm.py` overwrites it.
