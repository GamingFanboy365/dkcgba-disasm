# dkcgba-disasm

A disassembly of the Game Boy Advance version of **Donkey Kong Country** (Rare / Nintendo, 2003), covering all three
regional releases.

| id | Title | Game code | SHA-1 |
|----|-------|-----------|-------|
| `us` | Donkey Kong Country (USA) | `A5NE` | `fcc62356a3b7157ca7dda1398c9bf1af1dd31265` |
| `eu` | Donkey Kong Country (Europe, En/Fr/De/Es/It) | `A5NP` | `8995f0be99a9cff66474a8975b8499bd69fb4c45` |
| `jp` | Super Donkey Kong (Japan) | `A5NJ` | `fca4288a99046dfd7dd193ee9f4f8114e3758fcd` |

**This repository contains no game data.** It holds tools, symbol names and research notes. The assembly source is
generated on your machine from your own ROM dumps, and ROMs, generated assembly and extracted assets are git-ignored.

## Progress

<!-- progress:start -->
| Version | Builds byte-identical | Code area as instructions | Code area identified | Functions named | RAM addresses named | ROM addresses named | Structure offsets named | Progress (named) |
|---------|-----------------------|---------------------------|----------------------|-----------------|---------------------|---------------------|-------------------------|------------------|
| USA (A5NE) | yes | 75.7% | 99.9% | 2617 / 2617 | 256 / 256 | 1264 / 1264 | 99.2% | 100.00% |
| Europe (A5NP) | yes | 75.8% | 99.9% | 2620 / 2620 | 256 / 256 | 1289 / 1289 | 99.2% | 100.00% |
| Japan (A5NJ) | yes | 75.8% | 99.9% | 2626 / 2626 | 256 / 256 | 1269 / 1269 | 99.2% | 100.00% |
<!-- progress:end -->

* **Builds byte-identical**: the generated `asm/<ver>/` reassembles to the original ROM.
* **Code area as instructions**: share of the code area decoded as instructions, literal pools and jump tables. The rest
  is mostly two large data blocks that sit between functions (tile-animation graphics and banana layouts).
* **Code area identified**: the above plus bytes covered by a named data symbol.
* **RAM / ROM addresses named**: distinct addresses in the code's literal pools that the source writes as a name.
* **Structure offsets named**: loads and stores with an offset that the source writes as a field, for example
  `Actor_stateTimer`. Most of the rest are text, tile data and link cable packets.
* **Progress (named)**: functions with a real name, out of every function found. This is the headline figure. Named does not mean
  certain: 9 names are still marked `tentative` in each symbol file, and rare states are named from the code only.

`make progress` refreshes the table. About 80 of the named functions are empty actor callbacks, a single `bx lr`.

### Subsystems

| Area | State |
|------|-------|
| Startup, interrupts, main loop | named; all 16 game modes located |
| Resource archive | format and loader understood; all 9 types identified |
| Room table (195 records) | located in every version, main fields known; background format understood |
| Heap, palettes, sprite graphics, animation banks | named |
| Sound driver (Thumb and ARM parts) | named, sequence format decoded in full |
| Save (EEPROM) and BIOS wrappers | named |
| Actor engine (spawning, collision, motion, animation) | named |
| Enemies, items, barrels, platforms | all 269 classes named; common enemies named down to their states |
| The Kongs (leading, following, riding animals) | states named |
| Bosses | states named and followed in an emulator |
| Mine carts, bonus rooms | states named, most of them seen in an emulator |
| Menus, saves, text helpers | screens named, most of them seen in an emulator |
| World map, huts, scrapbook, dance game | named |
| Per-level effects (weather, light, water) | named, each kind seen in an emulator |
| Funky's Fishing | named, one-player game seen in an emulator |
| Link cable | named; never run with two machines |
| Text encoding | decoded in all versions; a few Japanese letters that share a shape are guessed from context |
| Structures | 262 described in `symbols/structs.txt`; fields that nothing reads are called `unused` |
| Data tables | every table the code refers to is named, and the fields of its entries are described (`docs/data.md`) |
| Asset extractor | sprites with metasprite layouts, backgrounds, levels, music, sound, text, palettes |

## Building

You need Python 3 with `capstone` (`pip install capstone`) and `binutils-arm-none-eabi`. Put your dumps in the repo root
as `baserom_us.gba`, `baserom_eu.gba` and `baserom_jp.gba`, then:

```bash
make -j3
```

This writes `asm/<ver>/`, rebuilds each ROM into `build/` and compares it with `checksums.sha1`. `make us` does one version.

To contribute names, edit `symbols/<ver>.sym` or `symbols/structs.txt` and run `make` again. Never hand-edit `asm/`.

## Extracting assets

```bash
make extract
```

This writes the graphics, metasprites, levels, music, sound effects and text of your own ROMs to `extracted/`. It also needs
`pip install Pillow numpy`. For part of it, use `python3 tools/extract.py us --only sprites,audio`. See
[`docs/assets.md`](docs/assets.md) for the output and the formats.

## Tools

| Script | Purpose |
|--------|---------|
| `tools/gen_asm.py <ver>` | generate the byte-matching disassembly |
| `tools/symbols.py port us <ver>` | carry names to another version (run it twice, with `make` in between) |
| `tools/symbols.py progress [--write]` | progress table |
| `tools/disasm.py <ver> <addr> [len] [--arm]` | quick look at one address range |
| `tools/funcmatch.py <a> <b> [--csv f]` | match functions between versions |
| `tools/rominfo.py` | identify dumps and check headers |
| `tools/archive.py [a b]` | archive summary, or the entries that differ between two versions |
| `tools/rooms.py <ver> [index ...]` | print the room table |
| `tools/actors.py <ver> [--by-class \| --classes]` | actor classes, and what each room places |
| `tools/anims.py <ver> list \| render <bank> [out.png]` | animation banks; draws them from your own ROM (needs Pillow) |
| `tools/songs.py` | check and count every music track |
| `tools/extract.py <ver\|all> [--only ...]` | asset extractor; runs the `tools/extract_<kind>.py` modules |

The generator, symbol and matching tools and the audio extractor are adapted from our `dkc3gba-disasm` project.

## Documentation

* [`docs/notes.md`](docs/notes.md): memory layout, main loop, archive, room table
* [`docs/ram.md`](docs/ram.md): RAM map, heap, the main structures, save data
* [`docs/structs.md`](docs/structs.md): how structure fields get their names, and how to add one
* [`docs/sound.md`](docs/sound.md): sound driver, channels, envelopes, song events, controllers
* [`docs/data.md`](docs/data.md): tables in ROM, animation sequences
* [`docs/actors.md`](docs/actors.md): actor structure, class table, placement lists, bananas
* [`docs/background_animals.md`](docs/background_animals.md): the harmless animals and fish that decorate the levels
* [`docs/player.md`](docs/player.md): the Kongs, partner following, contact types
* [`docs/bosses.md`](docs/bosses.md): how each boss fight runs
* [`docs/menus.md`](docs/menus.md): menus, button codes, saves, world map, minigames
* [`docs/bonus.md`](docs/bonus.md): mine carts and bonus rooms
* [`docs/level_effects.md`](docs/level_effects.md): snow, light, water and other per-level effects
* [`docs/fishing.md`](docs/fishing.md): Funky's Fishing, its two-player game and the link cable
* [`docs/assets.md`](docs/assets.md): the asset extractor, and the sprite, background, font, text and terrain formats
* [`docs/regional.md`](docs/regional.md): differences between the three releases
* [`docs/unused.md`](docs/unused.md): test rooms and other leftovers
