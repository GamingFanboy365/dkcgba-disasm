# Donkey Kong Country (GBA) for Game Boy Color

A native Game Boy Color version of the **Game Boy Advance** game, made from your own GBA ROM. The engine is new and
written for the Game Boy Color; the pictures, the level, the music and the numbers behind the movement are taken from the
GBA game and converted while building. Nothing from the game is stored in this folder, and nothing comes from the Game Boy
Color game of the same name.

This is a first slice: the title screen and one complete level, Jungle Hijinxs.

## Building

You need:

- Python 3 with `numpy` and `Pillow`
- [RGBDS](https://rgbds.gbdev.io/install) 1.0 or later (`rgbasm`, `rgblink`, `rgbfix`) and `make`
- your own ROM of the GBA game, as `baserom_us.gba` in the folder above this one (the same place the disassembly uses)

```bash
cd gbc
make
```

That makes `build/dkc_us.gbc`, for an emulator or a flash cartridge with an MBC5 and 512 KB. `make VERSION=eu` and
`make VERSION=jp` use `baserom_eu.gba` and `baserom_jp.gba`; Japan has its own title picture. If RGBDS is not in the path,
name its folder: `make RGBDS=/path/to/rgbds/`.

The game runs only on a Game Boy Color, or on a Game Boy Advance in its Color mode.

## Playing

| Button | |
|---|---|
| Left, Right | walk; with B held, run |
| A | jump, higher when held |
| B | roll; next to a barrel, pick it up and hold it |
| let go of B | throw the barrel; with Down, put it down |
| Down | crouch |
| Select | change places with the other Kong |
| Start | pause and show the counters |

## What is in it

- Donkey Kong and Diddy Kong with their own speed and jump. The second Kong follows, can be swapped in, and takes over
  when the first one is hit
- Gnawty, Kritter, Klump and Necky with his nuts. Klump's helmet stops Diddy's jump but not Donkey Kong's
- barrels, DK Barrels and the Continue Barrel
- bananas, bunches, K-O-N-G letters, balloons and lives
- the level's two songs, the title song, and the tunes for a lost life and a finished level, arranged for four voices
- sound effects made for this version

## What is missing

- the other levels, the map, the bosses, the menus and saving
- in this level: Rambi, the bonus rooms, the barrel cannons, buried items, animal tokens and the small animals in the scenery
- the layer of leaves in front of the Kongs, and the background that moves at its own speed

## How it works

**Size.** Everything is scaled to two thirds: the 240 pixels of the GBA screen become the 160 of the Game Boy Color. The
picture is higher in proportion, so you see more above and below. Speeds and distances are scaled in the same way, so jumps
reach the same places.

**Background.** The layers of the room are drawn on top of each other and reduced to eight palettes of four colours
(`tools/level.py`, `tools/quantize.py`). The level has 2887 different tiles and video memory holds 512. The converter gives
every tile a fixed place, chosen so that no two tiles that can be there together share one. While the camera moves, the game
loads a column at a time (`src/video.asm`).

**Sprites.** The pictures are scaled down, cut into pieces of 8 x 16 and reduced to three colours for each piece
(`tools/sprites.py`). No picture needs more than seven pieces. Only the picture in use is in video memory, and a new one is
copied in the same moment in which it is shown (`src/actor.asm`).

**Ground.** Every pixel column of the level has the height of the solid ground and of up to three ledges that can be jumped
through.

**Movement.** The values come from the disassembly and are written next to the GBA's own numbers in `src/common.inc` and
`src/player.asm`.

**Music.** `tools/music.py` reads the songs' notes and shares them out: two square voices for the melody and its
accompaniment, the wave voice for the bass, noise for the drums. `src/sound.asm` plays them.

| File | |
|---|---|
| `src/main.asm` | start, main loop, title, order of the scenes |
| `src/video.asm` | interrupt, uploads, colours, background |
| `src/actor.asm` | animation, movement, ground, drawing of sprites |
| `src/player.asm` | the two Kongs |
| `src/objects.asm` | enemies, barrels, items, counters |
| `src/camera.asm` | the camera |
| `src/sound.asm` | music and sound effects |
| `tools/convert.py` | makes the data; `--look` also writes pictures of the results |

The converter uses the tools of the disassembly in `../tools` to read the ROM and changes nothing there.
