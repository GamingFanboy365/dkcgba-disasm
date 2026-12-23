# Regional differences

Found by comparing the three ROMs. Release dates: Europe June 6, 2003, USA June 9,
2003, Japan December 12, 2003.

## Summary

| | US | EU | JP |
|---|---|---|---|
| Title | Donkey Kong Country | Donkey Kong Country | Super Donkey Kong |
| Languages | English | English, French, German, Spanish, Italian | Japanese |
| Header title padding | spaces | zero bytes | zero bytes |
| Text entries (archive type 8) | 2 | 10 | 2 |
| Animation banks | 297 | 323 | 298 |
| Background tile entries | 111 | 109 | 111 |
| Leftover bytes at the end ([unused.md](unused.md#the-end-of-the-rom)) | 54,060 | 2,140 | 41,068 |
| Sound engine size | `0x10A0` | `0x1098` | `0x10A0` |
| Music sequence data | 544,058 bytes | 450,461 bytes | 544,058 bytes |

Identical in all three: palettes, placement lists, archive types 2, 3 and 7, and the order and names of all 195 rooms. The
US and JP room records are the same apart from the name pointers. EU ones differ only in tile ids, which shift by two
because EU has two fewer background tile entries: it leaves out the two kana fonts. The US ROM still has them.

The 269 actor classes are in the same order in all three. Only animation bank numbers differ: some move up by one in Japan
and by eight in Europe, because those versions have extra banks before them.

## Seen on screen

* The Japanese title logo reads "Super Donkey Kong" and its menus are in Japanese.
* The pause graphic says "PAUSED" in US and EU. In Japan it says "PAUSE" on a parchment scroll.
* The European name-entry screen adds the letter Ñ.
* The hidden sound player works in all three, with the same button code and English track names.

## Europe uses a different music format

In US and JP, an event that needs a MIDI channel (note, controller, program, pitch bend) stores it in a separate byte. The
EU engine packs both into one: the event is the low four bits and the channel the high four.

| | US address | EU address |
|---|---|---|
| Event fetch | `0x0803196C` | `0x08032388`, plus `lsr #4` and `bic #0xF0` |

The songs have the same number of each kind of event everywhere. There are 93,597 events that carry a channel, and EU's
data is exactly 93,597 bytes smaller. DKC3 uses the packed form too. Making room for five languages is a likely
reason, but that is a guess.

## Code that changed

Found by comparing the sizes of named functions, then reading the ones below.

| Where | US | EU | JP |
|---|---|---|---|
| Language | `gLanguage` exists but stays 0 | `gLanguage` changes on the file select screen and is saved: 0 English, 1 French, 2 German, 3 Italian, 4 Spanish | saved and loaded like in Europe, but nothing changes it |
| `Text_Get` | one text block | picks one of five by language | one text block |
| `StrLen` and the other string functions | 8-bit characters | same as US | also handle 16-bit characters ending in `0xFFFD` |
| `Dance_ShowPerfect`, `Dance_ShowHit`, `Dance_ShowMiss` | one sprite each | one per language | one sprite each |
| Link cable buffers | allocated by `LinkSio_Init` for each link game, freed by `LinkSio_Free` | allocated once in the menus by `LinkMem_Alloc`, reused by `LinkSio_Init` | same as EU |
| File select commands | drawn once by `FileSelect_Init` | own function, `FileSelect_CreateCommandText`, because a language change redraws them | same as US |
| 16-bit text | none | none | `Text_DrawGlyphWideA`, `Text_DrawGlyphWideB`, `Text_CopyGlyphWide`, and lookup tables from bytes and back |
| Score popups (`struct DefeatChain`) | 13 at once | 20 at once | 20 at once |
| Title letters (`Frontend_titleLetters`) | 10 | 10 | 12, plus a third piece of the logo |
| Pause graphic | one sprite | one sprite | two sprites, in the levels, fishing and the dance game |
| Save slot | layout in [ram.md](ram.md#save-data) | fields in another order | same as EU |
| Save markers | `D117`, `G120` | `D118`, `G121` | same as EU |
| Score numbers for enemies defeated in a row | 13 at once | 20 | 20 |
| `memset` | not linked in | not linked in | linked in |
| Thrown junk in two-player fishing | lands after 82 frames, hits within 25 pixels | 55 frames, 40 pixels | 55 frames, 40 pixels |
| Zero score of the fishing game | `Score 0000000`, `Level 00`, `YOU` built into the code | only the digits; the words come from the text archive | same as US |
| Font tables | font A has no Á, Í, Ñ, Ó or Ú | added | same as US |
| Banners in the fishing game | one set | chosen by language | one set |

`FileSelect_Update`, `PauseMenu_Update`, `StatsPage_Update` and the DK Attack screens also differ in size. Those were not read
line by line.

The three button codes are the same everywhere, and so is the score table of the fishing game.

The tables for enemies, bosses, fish, bonus games and animations hold the same values everywhere (pointers aside). Cranky's hints use text numbers
that are one lower in Europe.

All variables have the same addresses in the three versions. Three work areas differ in size: `gDefeatChain`, `gFrontend` (larger in
Japan) and `gFishing` (4 bytes more in Japan).

## Level data that changed

Three room object lists differ. These hold zone rectangles and collision data.

| List | Room | Which version stands apart |
|---|---|---|
| 101 | 32, Platform Perils | EU: one zone (type 16) reaches 96 pixels higher; the room's upper bound is raised to match |
| 110 | 98, a Mine Cart Madness bonus room | EU: three of the four zones have different edges |
| 115 | 9, Millstone Mayhem | US: two zones are smaller than in EU and JP, and the upper bound is lower |

What these changes do in play has not been tested.

## Archive entries unique to a region

By content: entries whose data appears in no other position of the other version.

| Compared | Type | First only | Second only |
|---|---|---|---|
| US / JP | animation banks | 234, 263 | 178, 235, 264 |
| US / JP | background tiles | 3 | 3 |
| US / EU | animation banks | 263 | 217-220, 225-228, 271, 305-322 |
| US / EU | background tiles | 0, 3, 4 | 0 |

`python3 tools/archive.py us eu` reproduces this list.
