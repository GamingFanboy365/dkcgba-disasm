# dkcgba-disasm

A disassembly of the Game Boy Advance version of **Donkey Kong Country** (Rare / Nintendo, 2003), covering all three
regional releases.

| id | Title | Game code | SHA-1 |
|----|-------|-----------|-------|
| `us` | Donkey Kong Country (USA) | `A5NE` | `fcc62356a3b7157ca7dda1398c9bf1af1dd31265` |
| `eu` | Donkey Kong Country (Europe, En/Fr/De/Es/It) | `A5NP` | `8995f0be99a9cff66474a8975b8499bd69fb4c45` |
| `jp` | Super Donkey Kong (Japan) | `A5NJ` | `fca4288a99046dfd7dd193ee9f4f8114e3758fcd` |

**This repository contains no game data.** It holds tools, symbol names and research notes. The assembly source and the editable
graphics, levels, music and text are made on your machine from your own ROM dumps. All of that is git-ignored.

## Progress

<!-- progress:start -->
| Version | Builds byte-identical | Code decoded | ROM built from files | Functions named | RAM addresses named | ROM addresses named | Structure offsets named |
|---------|-----------------------|--------------|----------------------|-----------------|---------------------|---------------------|-------------------------|
| USA (A5NE) | yes | 100% | 100% | 2629 / 2629 | 256 / 256 | 1264 / 1264 | 100% |
| Europe (A5NP) | yes | 100% | 100% | 2632 / 2632 | 256 / 256 | 1289 / 1289 | 100% |
| Japan (A5NJ) | yes | 100% | 100% | 2638 / 2638 | 256 / 256 | 1269 / 1269 | 100% |
<!-- progress:end -->

* **Builds byte-identical**: the ROM made from `asm/<ver>/` and `data/<ver>/` is the original, bit for bit.
* **Code decoded**: share of the code written as instructions, literal pools, jump tables and padding. Tables and graphics that sit
  between functions (24% of that area) are not code and count in the next column.
* **ROM built from files**: share of the ROM that the build makes from source files and does not copy from your dump. The unused
  end of the ROM is one of these files, `leftover.bin`, and stays raw bytes.
* **Functions named**: functions with a real name, out of every function found. Named does not mean certain: 13 names are still marked
  `tentative` in each symbol file, 7 of them empty functions, and rare states are named from the code only.
* **RAM / ROM addresses named**: distinct addresses in the code's literal pools that the source writes as a name.
* **Structure offsets named**: places where the code touches a field of a structure and the source shows its name, for example
  `Actor_stateTimer`. Where shared code reaches one of two fields, the source shows both.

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
| Structures | 290 described in `symbols/structs.txt`; fields that nothing reads are called `unused` |
| Data tables | every table the code refers to is named, and the fields of its entries are described (`docs/data.md`) |
| Building from files | graphics, levels, music, sound, text and tables can be edited and built into a ROM (`docs/building.md`) |
| Asset extractor | sprites with metasprite layouts, backgrounds, levels, music, sound, text, palettes |

## Building

You need `binutils-arm-none-eabi`, a C compiler and Python 3 with three packages (`pip install capstone Pillow numpy`). Put your
dumps in the repo root as `baserom_us.gba`, `baserom_eu.gba` and `baserom_jp.gba`, then:

```bash
make -j3
```

This writes the code to `asm/<ver>/` and everything else to `data/<ver>/`, builds each ROM from them into `build/` and compares it with
the original. `make us` does one version.

## Changing the game

Edit the files in `data/<ver>/`, such as `text/en_main.json`, `maps/`, `sprites/` or `music/`, and run `make` again. Files can get longer or
shorter; everything after them moves along. [`docs/building.md`](docs/building.md) describes each kind of file.

[`examples/blue_diddy.py`](examples/blue_diddy.py) is a small example mod: run it after the first `make us`, then `make us` again.

To contribute names, edit `symbols/<ver>.sym` or `symbols/structs.txt` and run `make` again. Never hand-edit `asm/`.

## Extracting assets

```bash
make extract
```

This writes the graphics, metasprites, levels, music, sound effects and text of your own ROMs to `extracted/`, as pictures and files
to look at and listen to. The files to edit are the ones in `data/`. For part of it, use `python3 tools/extract.py us --only sprites,audio`. See
[`docs/assets.md`](docs/assets.md) for the output and the formats.

## Tools

| Script | Purpose |
|--------|---------|
| `tools/gen_asm.py <ver>` | generate the byte-matching disassembly |
| `tools/split.py <ver> [--force]` | write the editable files in `data/<ver>/` |
| `tools/build_data.py <ver>` | turn them back into ROM data; `tools/formats.py` and `tools/codec.py` hold the formats and packers |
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

* [`docs/building.md`](docs/building.md): how the build works, the files in `data/`, how to change the game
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
