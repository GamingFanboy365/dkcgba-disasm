# Assets and their formats

`tools/extract.py` turns the resource archive and the sound data of your own ROM into ordinary files:

```bash
make extract            # all three versions, or: python3 tools/extract.py us --only sprites,audio
```

These files are for looking and listening. The ones the ROM is built from are in `data/`, see [building.md](building.md).

It needs `Pillow` and `numpy`. Output goes to `extracted/<ver>/<kind>/`, about 130 MB per version. Git ignores it, and it
must not be committed. Each folder has an `index.json` with ids, ROM references and descriptions.

| Kind | Output |
|---|---|
| `palettes` | PNG swatch and JASC `.pal` for all 361 palettes, with the banks and rooms that use them |
| `sprites` | every animation bank: assembled frames, strips, GIFs, raw tiles, and `metasprites.json` with each hardware sprite's position, size and first tile |
| `backgrounds` | every layer of every room in full, single-screen rooms put together, tilesets, fonts |
| `audio` | 39 songs as MIDI, a SoundFont for them, 370 samples and 245 sound effects as WAV, instrument records |
| `text` | every string in every language as `.txt` and JSON |
| `levels` | per room: terrain lines, paths, bananas and placed objects as JSON, and a map picture with all of them drawn in |
| `raw` | every archive entry unpacked to `.bin` |

`python3 tools/extract_audio.py us --render --songs 2` also mixes songs to WAV. Five of them were compared with sound recorded
from the game in an emulator. Notes and timing line up; loudness and voice limits are only approximate.

## Metasprites

Banks are described in [`notes.md`](notes.md#animation-banks). A frame is a list of up to 21 hardware sprites. Each is
placed relative to the one before it, and the first is in front where they overlap. The JSON gives positions relative to the
sprite's origin, which is the actor's position in the game. Tiles run in 1D order.

What the pictures cannot show: code sets the playback speed, so GIFs all run at 15 frames a second, and code can replace the
palette (`palette` in the JSON is the bank's own).

## Backgrounds

A room record names up to four layers. Each has a map (type 3), blocks (type 2) and tiles (type 4).

* Map: `u16 width, u16 height`, then `u16` block numbers.
* Blocks: `u16 count`, then nine `u16` per block of 3 x 3 tiles. Without bit 15 in the count, these are GBA map entries. With
  it, they are tile numbers that can go past 1,023, and nine more bytes per block follow after them: palette row in the high
  nibble, `0x04` horizontal flip, `0x08` vertical flip.
* Layer byte `+7` is the priority; lower is in front.

Rooms use one 256-colour palette. Levels have no combined picture because their layers scroll at different speeds.

## Fonts

| Type 4 entry | Contents | US | EU | JP |
|---|---|---|---|---|
| 0 | 8 x 8 font | yes | yes | yes |
| 1 | text box frame | yes | yes | yes |
| 2 | 8 x 32 font | yes | yes | yes |
| 3 | 8 x 8 Latin and kana | yes, unused | no | yes |
| 4 | 8 x 16 kana | yes, unused | no | yes |

## Text

A bank (type 8) is a `u32` offset table whose last entry is the bank size. A string is `u32 flags`, then characters. Flag `1`
marks dialogue. US and EU use one byte per character (Windows-1252, 0 at the end). The Japanese version sets flag `0x20` for
strings of 16-bit characters: `0xFFFF` new line, `0xFFFE` new page, `0xFFFD` end. Codes below `0x80` are cells of the 8 x 8
font. Kana start at `0x80`; a high byte of `0x0E` adds a dakuten and `0x0F` a handakuten.

Some shapes stand for two characters, such as he and ri in hiragana and katakana. `extract_text.py` picks one from the
characters around it, and the JSON keeps the original codes. The first bank's ids start at 0 and the second's at 10000.

## Terrain

An object list (type 5) is `u16 zone count`, `s16` bounds x0, y0, x1, y1, then 16 bytes per zone:

| Offset | Meaning |
|---|---|
| `+0x00` | type |
| `+0x02` | s16 x0, y0, x1, y1, a rectangle around the zone |
| `+0x0A` | s16 x, y of the first corner |
| `+0x0E` | u8 number of lines |
| `+0x0F` | u8 flags |

After the zones come `s8 dx, dy` steps to the next corner, in units of 2 pixels. Each zone has one step fewer than lines,
because the last line leads back to the first corner.

## Paths

A path entry (type 7) is `u16 node count`, then nodes. Each starts with `u16 kind, s16 x, s16 y`:

| Kind | Rest of the node | Used by |
|---|---|---|
| 0 | s16 map spot or -1, two s16 neighbours or -1 | the Kongs on the world map (`MapWalker_*`) |
| 1 | s16 id or -1, s16 next node or -1, u16 speed (`0x100` = 1 pixel per frame) | Croctopus, millstones, track and fuel platforms, butterflies, title screen creatures (`PathFollower_*`) |
| 2 | s16 stage | the snow levels: the storm enters the stage once the camera passes x |

An object names a path by the id of its first node. Entries 0 to 6 are the world maps, chosen by the world table
(entry 0 is Kong Island); the others are named by the room record.
