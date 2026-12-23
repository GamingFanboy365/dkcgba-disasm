# Technical notes

Addresses are GBA bus addresses for the **US** version unless stated. "Tentative" marks an inference that has not been
confirmed. Everything else was read from the code or seen in an emulator.

## ROM layout

| | US | EU | JP |
|---|---|---|---|
| End of code | `0x08099FC0` | `0x0809ACD8` | `0x0809AA34` |
| `EEPROM_V122` string | `0x0809B944` | `0x0809C66C` | `0x0809C3BC` |
| Resource archive directory | `0x0809BAC8` | `0x0809C7F0` | `0x0809C540` |
| Room table | `0x08536D0C` | `0x0855A560` | `0x08539EEC` |
| Song table | `0x0853EDFC` | `0x08562668` | `0x085420BC` |

All three are 8 MiB, software version 0. The code is almost all Thumb. ARM is used for startup, the interrupt dispatcher,
three small math helpers near `0x0804F39C` and the sound engine.

## Startup and main loop

* `crt0_Start` (`0x080000C0`) sets the interrupt and system stacks, stores the interrupt vector and calls `GameMain`.
* `GameMain` (`0x08000248`) sets WAITCNT to `0x4014`, initialises the subsystems, seeds the random generator with
  `0x3407C7A5` and enters `GameLoop`.
* `InitInterrupts` fills `gIrqTable` (`0x03000E20`) and copies the dispatcher to IWRAM `0x03000210`.
* `UpdateKeys` soft-resets when A, B, Start and Select are held.

`GameLoop` (`0x0800B7BC`) reads `gNextGameMode` (`0x030000D4`), writes -1 back and jumps through a 16-entry table:

| Mode | Handler | What it is |
|---|---|---|
| 0 | `0x0800BBE8` | logos, title and menus |
| 1 | `0x08018C68` | level; the room comes from `gRoomToEnter` (`0x03000078`) |
| 2 | `0x0802075C` | world map |
| 3 | `0x080928E0` | Funky's fishing minigame |
| 4 | `0x08092A68` | two-player fishing over the link cable, see [fishing.md](fishing.md) |
| 5 | `0x0801F774` | nothing: the handler is empty |
| 6 | `0x0802578C` | Candy's dance minigame |
| 7 | `0x08029000` | hut scene |
| 8 | `0x08096D6C` | bonus room, from `gBonusRoom`. Shows its goal first |
| 9 | `0x0802803C` | scrapbook, 19 pages |
| 10 | `0x08025494` | two-player dance over the link cable |
| 11 | `0x080173D0` | only shows the main-menu backdrop when forced |
| 12 | `0x08017478` | opening story, or Cranky's talk at the start of Hero Mode |
| 13 | `0x08028718` | statistics page |
| 14 | `0x0801F778` | game over |
| 15 | `0x0802D278` | ending on the galleon |

Identified by writing each number to `gNextGameMode` in an emulator. Modes 4 and 10 show nothing when forced this way
because they wait for a second machine. See [menus.md](menus.md) and [bonus.md](bonus.md).

The variables and structures in RAM are described in [ram.md](ram.md), the tables in ROM in [data.md](data.md).

## Resource archive

`GetResource(type, index)` at `0x0800069C`:

```
sub   = base + dir[type]
count = u32(sub)
entry = base + u32(sub + 4 + index * 4)
```

`LoadResource` handles entries with a BIOS-style header (method in bits 4-7, unpacked size in bits 8-31): stored, LZ77,
Huffman and run-length.

| Type | US | EU | JP | Contents |
|---|---|---|---|---|
| 0 | 361 | 361 | 361 | palettes |
| 1 | 297 | 323 | 298 | animation banks |
| 2 | 108 | 108 | 108 | background blocks of 3x3 tiles |
| 3 | 276 | 276 | 276 | background maps, made of those blocks |
| 4 | 111 | 109 | 111 | background tiles; entries 0-4 hold fonts |
| 5 | 155 | 155 | 155 | room object lists (record field `+6`) |
| 6 | 150 | 150 | 150 | actor placement lists (record field `+8`) |
| 7 | 23 | 23 | 23 | paths: world map, moving objects, snow stages (record field `+0xA`) |
| 8 | 2 | 10 | 2 | text, two entries per language |

## Room table

`gRoomTable` has 195 records of `0x60` bytes, in the same order in every version. A room number is used everywhere as an
index into it, and the current one is at `gBackground + 6`.

| Offset | Type | Meaning |
|---|---|---|
| `+0x00` | ptr | developer name for the room |
| `+0x04` | u16 | palette id |
| `+0x06` | u16 | object list (archive type 5), `0xFFFF` = none |
| `+0x08` | u16 | placement list (archive type 6), `0xFFFF` = none |
| `+0x0A` | u16 | paths (archive type 7), `0xFFFF` = none |
| `+0x0C` | u8 | background streaming mode (0-2) |
| `+0x10` | 4 x 0x14 | background layers: blocks (type 2), tiles (type 4), map (type 3), flags, then scroll values. First id `0xFFFF` = layer off |

Groups: 0-32 levels, 33-39 bosses, 40-43 animal bonus stages, 44-111 and 113 bonus rooms, 114-121 maps and the treehouse,
124-129 fishing, 130-138 huts and similar, 139-141 test rooms, 142-151 picture rooms, 153-169 and 191-192 scrapbook pages.
Run `tools/rooms.py us` for the full list.

Helpers: `Room_IsMainLevel` (`0x0801B030`), `Room_IsBoss` (`0x0801B054`, rooms 33-39), `Room_IsMineCart` (`0x0801B068`,
rooms 6 and 26).

An object list starts with a u16 zone count and an 8-byte bounding box. 16-byte zones follow, then the
corner points of their outlines. [`assets.md`](assets.md#terrain) has the details, and the background, font and text formats.

## Actors

See [actors.md](actors.md).

## Animation banks

Archive type 1. A bank is `{u16 default palette, u8 animation count, u8 video memory to reserve in blocks of 8 tiles,
u32 offset[count + 1]}`. An animation is a u32 frame count, then `count + 1` pairs of offsets (graphics, sprite pieces). A piece is `{s8 dx, s8 dy, u8 tiles, u8 shape and
size}`, placed relative to the piece before it.

A frame can be compressed on its own, inside a bank that is stored plain. It is if its graphics take fewer bytes than its
tiles need. Reading such a frame as plain pixels gives a scrambled picture. 427 of the 4,383 US frames are like this.

`tools/anims.py us render 27` draws a bank from your own ROM.

## Sound

`Snd_Init` (`0x08032294`) copies the ARM engine from `0x080311A8` to IWRAM (`gSndArmRam`). The size is the word before it.

There are 39 songs and 379 tracks. A song header is `{track count, ticks per quarter note, track list, program map,
instrument table}`. Most songs have 480 ticks per quarter note; the dance songs, Simian Segue and Funky's Fugue have 384.
`SndArm_UpdateSong` reads one event at a time and jumps through `gSndSongEventTable`:

| Event | Operand bytes | Meaning |
|---|---|---|
| 0 | 3 | tempo |
| 1, 2, 3 | 1, 2, 3 | wait |
| 5, 6 | 2 | note on, note off |
| 7 | 2 | controller |
| 8 | 1 | program change |
| 10 | 2 | pitch bend |
| 11 | 0 | end of track |

Events 4, 9 and 12 exist in the driver, but no song uses them. How the MIDI channel is stored depends on the
version: see [regional.md](regional.md). `tools/songs.py` parses every track to its end event in all three versions.

## Relation to Donkey Kong Country 3

The two games share a code base. Comparing this ROM with DKC3 (US), 87 functions have a unique, instruction-identical
counterpart, mainly in the sound driver, heap, string, random-number, EEPROM and BIOS-wrapper code. Names that came from
such a match say so in the symbol file, and `DKC3 match 0.xx` gives the similarity of near-identical ones.
