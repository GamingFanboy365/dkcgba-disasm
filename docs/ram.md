# RAM

Addresses are the same in all three versions. Every RAM address the code uses has a name in `symbols/<ver>.sym`; this
page explains the layout and the larger structures. Names come from reading the code that uses each address. The heap,
the frame counters, pausing, the camera and the sound settings were also checked in an emulator (US version).

In the generated source, an address inside a structure is written with the field's name, for example
`gGameState+GameState_levels`. The full field lists, including those of structures this page only mentions, are in
`symbols/structs.txt`, see [structs.md](structs.md). Sizes are listed for structures and arrays; "→" marks a pointer to a block on the heap.

## Memory map

| Range | Contents |
|---|---|
| `0x02000000`-`0x0203FFFF` | EWRAM: one heap, nothing else |
| `0x03000000`-`0x030040B3` | static variables |
| `0x03002B40`-`0x03003F2B` | in the middle of them: the ARM sound code, copied from ROM by `Snd_Init` (`gSndArmRam`) |
| `0x030040B4`-`0x030077FF` | second heap, for data that must be fast |
| `0x03007800` | guard bytes `11 33 55 77`. Nothing checks them |
| up to `0x03007F00` | main stack |
| up to `0x03007FA0` | interrupt stack |
| `0x03007FFC` | interrupt vector |

## Heap

`Alloc(size, flags)` returns memory from one of the two heaps.

| Flag | Meaning |
|---|---|
| `2` | keep the block when `Heap_ReleaseRoom` frees everything else between modes |
| `4` | use the IWRAM heap |
| `8` | clear the block |

Every block has an 8-byte header. Sizes are in words and include the header.

| Offset | Meaning |
|---|---|
| `+0x00` | size of the block before, 0 in the first |
| `+0x02` | size of this block, 0 in the last |
| `+0x04` | `1` used, `2` keep |
| `+0x06` | checksum: the three fields above + `0xABAB` |

`Alloc` picks the smallest free block that fits. Requests above `0x7FFF` bytes are searched from the end of the heap.
In Jungle Hijinxs about half of the EWRAM heap is in use. `Free`, `Heap_SetKeep` and `Heap_ClearKeep` do nothing if a block's
checksum is wrong. The separate check in `Heap_CheckBlock` is empty.

## Timing and flow

| Name | Meaning |
|---|---|
| `gVBlankCount`, `gFrameCount` | frames since the mode started; the second stops while paused |
| `gVBlankCallback`, `gRoomFxHook` | functions run in the VBlank interrupt and once a frame |
| `gNextGameMode`, `gRoomToEnter` | request to `GameLoop`, see [notes.md](notes.md#startup-and-main-loop) |
| `gLastLevelRoom`, `gLastSceneRoom` | last room run as a level (mode 1) and as a bonus room (mode 8) |
| `gBonusRoom`, `gBonusReturnMarker` | bonus room to enter, and the entrance to come back to |
| `gBonusExitEnabled` | set in bonus rooms without a goal. Only then can the Kongs simply walk out |
| `gPauseAllowed`, `gPaused` | START pause |
| `gFreezeRequest`, `gUnfreezeRequest`, `gWorldFrozen` | only the two Kongs move, for example while they swap or one is hurt |
| `gFreezeAllRequest`, `gAllFrozen` | actors stop, except animal tokens and the bonus room countdown (classes 15-18 and 223) |
| `gKeysHeld`, `gKeysNew` | buttons |
| `gRandomState`, `gRandomAux` | random number generator |

`Pause_Update` turns the three requests into the matching state once a frame.

## `gGameState` (`0x03000FC0`, `0x260` bytes)

The progress of the current game, plus scores and HUD state. Fields not listed were not identified.

| Offset | Meaning | Saved |
|---|---|---|
| `+0x00` | frames played, stops at 2,399 hours. Counts during pause | slot |
| `+0x04` | player name, 3 letters and a 0 | slot |
| `+0x08` | lives, at most 99 | slot, at least 5 |
| `+0x0A`-`+0x15` | lives counter: sprites, position, timer | |
| `+0x16` | a partner is present | |
| `+0x18`, `+0x1A` | partner has just joined, partner was just lost | |
| `+0x1C`, `+0x1E` | bananas; the level's bananas while a bonus room counts its own | |
| `+0x20`-`+0x31` | banana counter: sprites, position, timer | |
| `+0x32` | animal the leading Kong rides | |
| `+0x34`, `+0x36` | animal to bring into the next room, and its state | |
| `+0x38`, `+0x3A` | bananas still to be added to the counter, and the delay | |
| `+0x3E` | room of the last Continue Barrel, or -1 | |
| `+0x40`, `+0x42` | checkpoint that is furthest into the game, and the room of its barrel | slot |
| `+0x44`-`+0x47` | animal tokens: Rambi, Expresso, Enguarde, Winky | slot |
| `+0x48` | game type: `0x02` DK Attack, `0x10` Hero Mode, `0x40` team game | slot |
| `+0x4C`, `+0x50` | world, and position on its map | slot |
| `+0x54` | how the last room ended. 2 = beaten with DK leading, 3 = with Diddy; others are deaths, exits and time up | |
| `+0x58` | leading Kong: 1 DK, 2 Diddy | |
| `+0x5C` | do not record the leader's moves for the partner | |
| `+0x5D` | bonus rooms found, one bit each (`BonusRoom_IsFound`) | slot |
| `+0x67`, `+0x68`, `+0x70` | Funky's challenge: result, pointer to the rewards still to be handed out, catch | |
| `+0x6C` | level reached in the last fishing game, for the high score list | |
| `+0x74` | result of Candy's dance | |
| `+0x76` | levels, two bits each: 1 = not beaten, 2 = beaten with DK leading, 3 = with Diddy (`LevelState_Get`) | slot |
| `+0x83`, `+0x84`, `+0x85` | DK Attack timer: frames, minutes, seconds | |
| `+0x88` | DK Attack level chosen | |
| `+0x8A`-`+0xA3` | sprites of the DK Attack timer and score | |
| `+0xA4`, `+0x128` | DK Attack records for 33 levels: s32 scores, then names | shared |
| `+0x1AC` | name entered last, offered for the next record | |
| `+0x1B0`, `+0x1B4` | score as shown, and the real one. At most 500,000 | |
| `+0x1B8` | scrapbook pictures found, one bit each | slot |
| `+0x1BF` | 7 more bytes, cleared for a new game and saved. No other use was found | slot |
| `+0x1C6` | 24 game flags (`GameFlag_Get`) | slot |
| `+0x1C9`, `+0x1D0`, `+0x1E4` | fishing records, 5 places: a byte each, s32 scores, names | shared |
| `+0x1F8` | name entered last for a fishing record | |
| `+0x1FC` | 6 bytes for Funky's challenges | slot |
| `+0x204` | score of the last dance | |
| `+0x208`, `+0x220` | dance records, 6 places: s32 scores, then names | shared |
| `+0x238` | name entered last for a dance record | |
| `+0x23C` | levels with all K-O-N-G letters, one bit each | slot |
| `+0x243`, `+0x244`, `+0x248` | link cable in use; VBlank handler to restore | |
| `+0x246` | link game result: `1` this player won, `2` draw, `4` connection lost, `8` this is the second machine | |
| `+0x24C`, `+0x250` | scores of the two link players | |
| `+0x254`-`+0x25B` | two-player dance results, own then other: hits, perfects (a byte each), best combo (16 bits each) | |
| `+0x25C` | fishing game chosen, see [fishing.md](fishing.md) | |
| `+0x25E` | level that `gKongLetters` belongs to | |

## Save data

`gSaveSlotBuffer` is one slot being packed or unpacked. `gSaveSlots` points to the three slots as read from the EEPROM.
**Europe and Japan store the fields in another order than the US version.** The size is the same.

| US | EU, JP | Field of `gGameState` |
|---|---|---|
| `+0x00` | same | marker text |
| `+0x06` | same | u16 checksum |
| `+0x08` | same | game type: `1` Hero Mode, `2` team game |
| `+0x09` | same | name |
| `+0x0C` | same | frames played |
| `+0x10`, `+0x14` | `+0x14`, `+0x18` | world, map position |
| `+0x16` | `+0x19` | bonus rooms found |
| `+0x20` | `+0x23` | levels |
| `+0x2D` | `+0x30` | scrapbook pictures |
| `+0x34` | `+0x37` | the unused 7 bytes |
| `+0x3B` | `+0x3E` | game flags |
| `+0x3E` | `+0x41` | levels with all letters |
| `+0x43` | `+0x46` | Funky's challenges |
| `+0x49` | `+0x4C` | lives |
| `+0x4A`, `+0x4C` | `+0x10`, `+0x12` | checkpoint rooms |
| `+0x4E`-`+0x51` | `+0x4D`-`+0x50` | animal tokens |

`gSaveGlobal` points to the records all slots share. It has the same marker and checksum.

| Offset | Meaning |
|---|---|
| `+0x08`, `+0x4A` | DK Attack: 33 scores divided by 10, names |
| `+0xAD`, `+0xB4`, `+0xC8` | fishing: a byte each, scores, names |
| `+0xD8`, `+0xE4` | dance: 6 scores divided by 100, names |
| `+0xF6` | language. Europe and Japan only, although nothing in the Japanese game changes it |

`gSoundIrqDelay` keeps the sound driver out of the interrupts while the EEPROM is busy.

## `gCamera` (`0x030001A0`, `0x40` bytes)

Positions are 24.8 fixed point.

| Offset | Meaning |
|---|---|
| `+0x00`, `+0x08` | x, y now and one frame ago |
| `+0x10` | x, y movement of this frame |
| `+0x18` | x, y of the target |
| `+0x20` | x, y it wants to reach |
| `+0x28` | x, y offset (`Camera_SetOffset`) |
| `+0x30` | what it follows: 1 fixed point, 2 one actor, 3 the player with look-ahead, 4 world map |
| `+0x34` | how it moves: 0 jump there, 1 normal, 4 stand still, 7 aim point of a barrel. States set others |
| `+0x38` | → actor followed |
| `+0x3C`-`+0x3F` | four flags for the limits that were hit. Written, never read |

Related: `gCameraLimitZones`, `gCameraLimitEdges`, `gCameraLimitCount`, `gShakeX`, `gShakeY`.

## `gBackground` (→ `0x15C` bytes)

| Offset | Meaning |
|---|---|
| `+0x04` | from the room record. 0 = all tiles are in VRAM, 1 and 2 = that many layers copy blocks as they scroll in |
| `+0x06` | current room |
| `+0x08`, `+0x0A` | width and height in pixels. `Background_SetHeightLimit` can lower the second |
| `+0x0C` | four layers of `0x54` bytes |

In a layer, `+0x04` and `+0x08` point to its map and metatiles, and `+0x2C` and `+0x30` hold its scroll position. A layer
can share its data with another one.

`gBgTileQueueCount`, `gBgTileAnims` and `gBgTileAnimTimers` serve the map updates and animated tiles. `gMetatileBuffer`
exists only while a room loads.

## Actors and sprites

| Name | Contents |
|---|---|
| `gActors`, `gActorCount`, `gActorCapacity` | see [actors.md](actors.md#actor-structure) |
| `gUpdatingActorIndex`, `gNextActorSerial`, `gSpawnPlacement` | actor being updated, next serial number, placement entry of the actor being created |
| `gAttackBoxes`, `gAttackBoxCount` | → hitboxes of this frame |
| `gPlacementList` | `0x14` bytes: `+0x00` entry count, `+0x08` → entries |
| `gSavedPlacementList` | the level's list, kept during a bonus room so that collected things stay collected |
| `gObjSprites` | → `0x24` bytes each; `gObjSpriteCount`, `gObjSpriteCapacity`, `gObjSpriteOrder` (sorted by priority) |
| `gSprites` | → 100 × `0x3C`, a second kind of sprite for menus, maps and weather; `gSpriteListHead`, `gSpriteListTail`, `gSpriteCount` |
| `gOamBuffer` | → `0x400` bytes; `gOamBufferPos`, `gOamBufferEnd`, `gOamAffineCount` |
| `gSpriteGfxQueue` | → tile copies waiting for VBlank; `gSpriteGfxQueueCount`, `gSpriteGfxUseCpu` |
| `gLoadedAnimBanks` | → 40 × `{s16 bank or -1, pointer}` |
| `gObjVramUsed` | one bit per 8 tiles |
| `gTerrainZones`, `gTerrainEdges` | → collision data of the room |

## The Kongs

| Name | Meaning |
|---|---|
| `gLeaderActorIndex`, `gPartnerActorIndex` | their actors |
| `gPlayerHistory` | → 50 × `0x34`, the leader's recent moves; `gPlayerHistoryWrite`, `gPlayerHistoryRead`, `gRecordedMoves` |
| `gHurtTimer`, `gNoHitTimer` | frames without damage, with and without blinking |

## Palettes

| Name | Meaning |
|---|---|
| `gObjPalettes`, `gBgPalettes` | → colours as loaded, 32 bits each |
| `gObjPaletteOut`, `gBgPaletteOut` | → the same after fading, 16 bits each |
| `gObjPaletteIds`, `gObjPaletteDirty`, `gObjPaletteExempt` | per sprite palette: number loaded there, copy needed, not affected by fades |
| `gPaletteFade`, `gPaletteFadeExempt` | → fade in progress; palettes it leaves alone |

## HUD and items

`gKongLetters` (`0x6C` bytes) holds the letters and their display:

| Offset | Meaning |
|---|---|
| `+0x00`, `+0x02` | on screen, step of the animation |
| `+0x04` | K, O, N, G: not 0 when collected |
| `+0x14`, `+0x24` | the same four at the last Continue Barrel, and at the saved checkpoint |
| `+0x34`, `+0x3C` | sprites, timer |
| `+0x40`, `+0x50` | x and y of each letter |
| `+0x60`, `+0x64`, `+0x68` | movement per frame, letter on its way |

`gTokenHud` (`0x3C` bytes) works the same way for three equal animal tokens.

| Name | Contents |
|---|---|
| `gBananaLayout`, `gBananaFlags` | bananas of the room, and a byte for each one taken |
| `gFlyingBananas` | → 25 × `0x18`, bananas on their way to the counter |
| `gBananaCounterBlink`, `gShowBananaCounter` | the counter blinks for 90 frames, then the bananas are doubled |
| `gExtraLifeQueue` | → 6 × `{s16 count, u32 delay}` |
| `gTimePopups`, `gPicturePopups` | numbers for the DK Attack timer; scrapbook pictures |
| `gDefeatChain` | → enemies defeated in a row and their score numbers. 13 entries in the US version, 20 in the others |

## Work areas

One pointer each, allocated when the screen or effect starts. Sizes are for the US version.

| Name | Size | Used by |
|---|---|---|
| `gFrontend` | `0x344` (JP `0x360`) | menus |
| `gLevelState` | `0x84` | modes 1, 7 and 8: fades, pause menu, level logic |
| `gRoomScene` | `0x10` | goal shown before a bonus room |
| `gWorldMap`, `gMapReveal` | `0x64`, 2 × `0x34` | world map, new paths being drawn |
| `gHut`, `gHutPrizes` | `0x84`, `0x64` | Cranky, Candy and Funky |
| `gScrapbook`, `gStatsPage`, `gGameOver` | `0x2C`, `0xD0`, `0x30` | those screens |
| `gDance`, `gDanceCombo` | `0x234`, `0xC8` | dance game |
| `gFishing` | `0x430` (JP `0x434`) | fishing game |
| `gIntroScene` | `0x48` | opening story, Cranky's talk in Hero Mode |
| `gShipScene`, `gShipObjects` | `0xE0`, list | ending on K. Rool's ship |
| `gTransition` | `0x20` | screen wipes |
| `gSnow`, `gBubbles`, `gIceGlint` | `0x18`, `0x370`, `0x10` | [level effects](level_effects.md) |
| `gBossExplosion` | `0x1C` | explosions of a beaten boss |
| `gLinkSio` | `0x104` | link cable driver |
| `gHBlankDmaBuffer` | `0xA00` | one scroll value per line, in two halves |

`gPathData` is archive type 7, split into `gMapNodes`, `gRouteNodes` and `gSnowNodes`; see [assets.md](assets.md#paths).

## Sound driver

| Name | Contents |
|---|---|
| `gSndSong`, `gSndRequestedSong` | song playing and song asked for, -1 = none |
| `gSndTempo`, `gSndSongDivision`, `gSndTicksPerFrame` | microseconds per quarter note, ticks per quarter note, time per frame |
| `gSndTrackPos`, `gSndTrackLoopPos`, `gSndTrackWait`, `gSndTrackProgram` | per track, 16 entries: read position, loop point, time to the next event, instrument |
| `gSndTrackVolume`, `gSndTrackPan`, `gSndTrackMono`, `gSndTrackPitchBend`, `gSndTrackVibrato` | per track, 16 entries. The pan is only the beat signal of the dance game |
| `gSndMusicChannels` | 96 × `0x28` |
| `gSndSfxChannels`, `gSndSfxIds`, `gSndSfxTimers` | 5 sound effects at once: channel (`SndChannel`, `0x28`), id, frames left |
| `gSndSongVolume`, `gSndSfxVolume` | master volumes, `0x80` at the start |
| `gSndMixRate`, `gSndMixLength` | 13,379 Hz, `0xE0` samples per frame |
| `gSndMixBuffer`, `gSndOutBuffers` | 16-bit mix, then two 8-bit output buffers in turn. Each has a second half that stays empty |
| `gLoopSfx`, `gDelayedSfx` | → 5 looping sounds, 5 sounds that start later |

The fields of a channel and the way the driver works are in [sound.md](sound.md).

`Sfx_Play` clears the vibrato by counting down from the end, so the source shows `gSndTrackLoopPos+0x38` where the entry before
`gSndTrackVibrato` is meant.
