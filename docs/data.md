# Tables in ROM

Addresses are for the US version. All of these tables have names in `symbols/<ver>.sym`, and the generated source uses them.
Tables that only one part of the game uses are described on that part's page.

## Where things are

| US | EU | JP | Contents |
|---|---|---|---|
| `0x0809ABA4` | `0x0809B8BC` | `0x0809B618` | small constants and strings, right after the code |
| `0x0809BAC8` | `0x0809C7F0` | `0x0809C540` | resource archive (graphics, rooms, text), see [notes.md](notes.md#resource-archive) |
| `0x08536AD8` | `0x0855A32C` | `0x08539CB8` | main tables: rooms, actor classes, menus, fonts, sound |
| `0x087EED04` | `0x087FB7D4` | `0x087F1FC4` | tables of the map, minigames, actors, Kongs and bosses |

## Main tables

| Name | US | Contents |
|---|---|---|
| `gRoomTable` | `0x08536D0C` | 195 rooms |
| `gBgSizes` | `0x08536CEC` | the four background sizes |
| `gHopLow`, `gHopHigh`, `gHopMixed` | `0x0853B688` | y speed and gravity of hopping enemies. A placement's hop type picks one |
| `gHitboxDefs` | `0x0853B6C4` | contact boxes |
| `gActorClasses` | `0x0853BB28` | 269 actor classes, see [actors.md](actors.md) |
| `gSoundPlayerSongs` | `0x0853D800` | the 38 entries of the sound player: song and title |
| `gNameEntryKeys` | `0x0853D930` | keyboard of the name-entry screen: character, neighbours, position |
| `gCheatCodes` | `0x0853DC00` | the three button codes, see [menus.md](menus.md#button-codes) |
| `gFishingDefault…`, `gDanceDefault…` | `0x0853DC30` | high scores of a new save |
| `gRoomOrder` | `0x0853DC9C` | 104 rooms in the order of the game |
| `gLevelBonuses` | `0x0853DD6C` | bonus rooms of each of 33 levels |
| `gFontGlyphsA`, `gFontGlyphsB` | `0x0853E278`, `0x0853DEF8` | place and width of each character from `0x20` on |
| `gTextSpriteSizes` | `0x0853E5F8` | sprite shapes a line of text can use |
| `gSfxTable`, `gSongTable` | `0x0853EA28`, `0x0853EDFC` | 245 sound effects, 39 songs |
| `gWorlds` | `0x087EED04` | node list of each world map |
| `gDanceStepLists`, `gDanceStepSets` | `0x087EF6A4` | dance steps per world: a fixed list, or a set of buttons to draw from |
| `gScrapbookPages` | `0x087EF6EC` | 19 pages |
| `gCrankyHints` | `0x087EFAC8` | 37 records: world, scrapbook picture the hint is about, text number |

The parade in the ending uses `gCastBadGuys`, `gCastBadGuys2`, `gCastBosses`, `gCastGoodGuys` and `gCastGoodGuys2`
(`0x0809B1C0`-`0x0809B8DB`): 28 bytes per character with animation, speed, start position, pause and the line of the name.
`gCreditsQuickLines` marks the credits lines that follow the one before after a quarter of the usual wait.

## Record layouts

Every table whose entries have several fields is described in `symbols/structs.txt`, under the name in the second column. The
source uses those names, for example `ldr r0, [r0] @ LevelBonusRooms_level`. Offsets are the same in all three versions.

| Table | Structure | Fields of an entry |
|---|---|---|
| `gRoomTable` | `Room`, `0x60` | name, palette, terrain, placements, paths, four layers |
| `gActorClasses` | `ActorClass`, `0x18` | animation bank, contact box, three functions, size in level data |
| `gHitboxDefs` | `HitboxDef`, `0x8` | left, right, top, bottom |
| `gFontGlyphsA/B` | `FontGlyph`, `0x4` | tile, width |
| `gTextSpriteSizes` | `TextSpriteSize`, `0x10` | size and number of the sprite pieces, largest text that fits |
| `gNameEntryKeys` | `NameKey`, `0x18` | character or text number, key in each direction, position |
| `gCheatCodes` | `CheatCode`, `0x10` | up to seven buttons, flag |
| `gSoundPlayerSongs` | `SoundPlayerSong`, `0x8` | song, title |
| `gFrontendLevelList` | `AttackLevel`, `0xC` | room, name, scores to reach (DK Attack) |
| `gLevelBonuses` | `LevelBonusRooms`, `0xC` | level, list of bonus rooms, count, name |
| `gWorlds` | `World`, `0xC` | spots on the map (`MapNode`), count, path |
| `gScrapbookPages` | `ScrapbookPageDef`, `0x34` | background room, up to six pictures and their frames |
| `gCrankyHints` | `CrankyHint`, `0x8` | world, picture, text |
| `gDanceStepSets` | `DanceStepSet`, `0x8` | buttons to draw from, count |
| `gFishValues` | `FishValue`, `0x8` | points, extra time |
| `gFishingChallenges` | `FishingChallenge`, `0x90` | start time, number of each fish, their points and time, rewards |
| `gTimeChallengeRewards` | `FishingReward`, `0x8` | score needed, prize |
| `gRouletteBarrel…Prizes` | `RoulettePrize`, `0xC` | picture, offset, class of the object it gives |
| `gSpellWords` | `SpellWord`, `0xC` | letters, count, prize |
| `gCast…` | `ShipSpawn`, `0x1C` | animation, speed, start position, delay, line of the name |
| `gVeryGnawtyJumps`, `gReallyGnawtyJumps` | `GnawtyJump`, `0xC` | speed x and y, gravity |
| `gDumbDrumStates`, `gKingKRoolStates`, `gOilDrumStates…` | `BossStep`, `0x4` | state function |
| `gRopeBoxes`, `gRopeEndOffsets…` | `RopeBoxes`, `0x34`; `PointOffset`, `0x4` | count and boxes; x, y |

Archive entries are described the same way: `AnimBank`, `TextBank`, `BgMap`, `BgBlocks`, `TerrainList`, `BananaLayout`,
`PathData` and `PlacementFile`. So are songs (`SndSong`) and instruments (`SndInstrument`).

The other tables are plain lists of one kind of number.

## Animation sequences

Names starting with `gSeq` are animation sequences. A sequence says which animation to play and which frame each step shows:

| Offset | Type | Meaning |
|---|---|---|
| `+0x0` | s16 | animation in the actor's bank |
| `+0x2` | s16 | number of steps |
| `+0x4` | pointer | one byte per step: frame number |

`Actor_PlaySequence` runs one once and `Actor_LoopSequence` repeats it. The actor's position in the sequence is `+0x34`, in 8.8 fixed
point, so a faster Kong steps through his walk faster.

Some sequences are 12 bytes long and change the animation halfway: `+0x0` is the number of steps, `+0x4` the frame list and `+0x8` a
list with the animation of each step. `Actor_PlayAnimSequence` plays those. The Kongs' idle fidget and slip, and
the breaking crates, use them.

| Names | US | Used for |
|---|---|---|
| `gSeqRambi…`, `gSeqExpresso…`, `gSeqEnguarde…`, `gSeqWinky…`, `gSeqSquawks…` | `0x087EFDB4` | the animals |
| `gSeqBarrelDK…`, `gSeqBarrelDiddy…` and the same for vine barrel, steel keg, TNT barrel and DK barrel | `0x087EFFBC`, `0x087F0184` | a barrel while a Kong carries it |
| `gSeqCrate…Break` | `0x087F03B8` | animal crates |
| `gSeqDK…` | `0x087F09A4` | DK |
| `gSeqDiddy…` | `0x087F1100` | Diddy. Same list and order, without the ground slap |

The DK names were checked against the drawn frames. The Diddy names come from the matching place in his code.

Names ending in `Reversed` are for a Kong who faces the other way than the animal he rides.

## Kongs, bosses and objects

| Name | US | Contents |
|---|---|---|
| `gDK…BarrelX/Y`, `gDiddy…BarrelX/Y` | `0x087F03F4` | where the carried barrel sits, per frame |
| `gDumbDrumStates`, `gKingKRoolStates` | `0x087F0274`, `0x087F13EC` | the order of a boss fight, as a list of state functions |
| `gVeryGnawtyJumps`, `gReallyGnawtyJumps` | `0x087F031C`, `0x087F0358` | jump speed and gravity after each hit |
| `gCannonballColumnsA/B/C` | `0x087F1508` | x positions of K. Rool's 9, 17 and 25 cannonballs |
| `gOilDrumStates…` | `0x087F13A8` | burn, flicker or pulse |
| `gMankyKongThrowOffsets` | `0x087F15D4` | the barrel in his hands |
| `gMineCartSlopeAccel`, `gMineCartSlopeSpeed` | `0x087F1618` | acceleration and top speed by tilt |
| `gRopeBoxes`, `gRopeEndOffsets…` | `0x087F164C` | contact boxes and end of a rope, per frame |
| `gFish…`, `gFishing…` | `0x087F1DF8` | see [fishing.md](fishing.md) |
| `gRouletteBarrel…Prizes`, `gSpellWords` | `0x087F2A88`, `0x087F2C80` | bonus games, see [bonus.md](bonus.md) |
