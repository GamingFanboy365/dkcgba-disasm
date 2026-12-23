# Unused and leftover content

Room numbers are indexes into the room table ([notes.md](notes.md#room-table)) and are the same in every version.

## Test rooms

Three rooms are named as tests. No map node, menu or constant that selects them has been found so far, but not every path
into `gRoomToEnter` has been traced.

| Room | Name | What happens when forced |
|---|---|---|
| 139 (`0x8B`) | `James Test Map` | Runs as a level: a jungle map with stacked dirt paths. Checked in US, EU and JP |
| 140 (`0x8C`) | `SPRITE GRID` | Loads a plain grid background with the level HUD |
| 141 (`0x8D`) | `Trevors Test Map` | Runs as a level: a small jungle map with a Kremling and a tire. Enemies can defeat you. Checked in US |

The finished game still treats two of them as real levels. `Room_IsMainLevel` (`0x0801B030`) returns true for rooms 0-39,
139 and 141, and five functions call it.

To visit one in the US version, write the room number to `0x03000078` (16-bit) and `1` to `0x030000D4` (32-bit) from a
menu. The second write asks the main loop for the level mode.

## Other rooms

| Room | Name | Notes |
|---|---|---|
| 122 (`0x7A`) | `UNUSED` | Empty record: every resource id is `0xFFFF`. Forcing it gives a blank screen |

Rooms 177 (`BR SELECTION`) and 187 (`SCROLLING LEAVES`) were listed here before. Both are used: they are the backdrops of
the Extras menu and of the file select screen. Only the name of 177 looks like a leftover.

## Empty game mode

The main loop has a mode 5, but its handler (`0x0801F774`) does nothing.

## Developer text

* Every room record points to an internal name. The names include spelling slips such as `Platfrom Peril` and
  `BR - Torchligh Trouble`, and boss room 34 is called ` Very Gnawty Beaver`, with a leading space. No code that displays
  them has been found.
* The sound driver carries 32 assert messages that begin with `AUDIO ERROR` (US `0x080330FC`, EU `0x08033B14`, JP
  `0x08033ACC`). No literal pool in the code points at them.

## Actor classes

These classes have working code but no room places them, and no code or prize table that spawns them was found.

| Class | Name | Notes |
|---|---|---|
| 21 | `CrateEmpty` | A fifth animal crate. Swapped into Jungle Hijinxs in the US version, it appears, breaks and leaves nothing behind. The Rambi and Winky crates tested the same way release their animal |
| 77 | `LetterTile` | Gold letter tiles D, E, I, M and R, picked by a placement field |
| 131 | `PlatformStoneY` | Vertical version of the stone platform. The still (76) and horizontal (130) ones are used |
| 211 | `BonusWallMineL` | Left-hand version of a mine bonus wall. The right-hand one (230) is used |
| 243 | `SwitchWallCaveA` | Twin of 262, which is used |

Class 21 may be a leftover of the Squawks crate. In the SNES game,
Squawks comes out of a crate in Torchlight Trouble. The other four crates
here are Winky, Expresso, Enguarde and Rambi, and Squawks has no crate class. Nothing in the ROM names it, so this is a guess.

Class 259 was listed here before. It is used: see [`bosses.md`](bosses.md).

Classes 58, 59, 71 and 73 are blank records, and 102 has a bank number but no code.

## Standing on an object

Both Kongs have a state for standing on top of an object: `DK_StateStandOnObject` and `Diddy_StateStandOnObject`. A Kong enters it
by falling onto an object with contact type `0x3C`, stays where the landing happened and jumps off with A. It has its own
animation for each Kong, and the partner code copies it. No code gives any object that contact type, so it never happens.

Tested in the US version by setting the type of the DK Barrel in Jungle Hijinxs to `0x3C`: Diddy lands on the barrel, stands on it
and jumps off. The state does not move the Kong along with the object.

## Functions nothing uses

58 functions are never called in any version, and no pointer to them was found. Their comment in `symbols/<ver>.sym` says
so. Two of them are helpers that only another unused function calls.

| Group | Functions |
|---|---|
| Animation over part of a sequence | `ObjSprite_AdvanceAnimRange`, `ObjSprite_LoopAnimRange`, `ObjSprite_PingPongAnimRange`, `Actor_LoopAnimRange` |
| Sprite graphics | `SharedGfx_GetFrameTile` and its helpers `AnimData_GetAnim` and `AnimData_GetFrame`, `AnimBank_IsCompressed`, `AnimBank_IsLoaded`, `ObjSprite_GetTile`, `ObjSprite_GetAnimData`, `ObjSprite_GetFrameData`, `AnimFrame_GetPieces`, `AnimFrame_GetPieceCount`, `OamBuffer_PutRaw`, `Sprites_Free`, `Sprites_ForgetGfx` |
| Palettes, resources, backgrounds | `ObjPalettes_RefreshFollowFade`, `ObjPalette_ReleaseId`, `Resource_GetCompression`, `GetResourceSize`, `BgLayers_EnableAll` |
| Actors, terrain, camera | `Actor_DestroyByIndex`, `Terrain_FindSurfaceB` and `CameraLimits_ContainsPoint` (near copies of functions in use), `BoxShape_Always`, `PlatformDip_Stop` |
| Kongs | `Player_IsStandingOnObject`, `Partner_IsCrouching`, `Partner_IsJumping`, `PlayerHistory_StepBack`, and five spare copies of `StateJump` for each partner |
| Checkpoints and bonus counters | `LevelBonus_FindRoom`, `Checkpoint_IsBehindReached`, `Checkpoint_IsBeyondSaved` |
| Sound | `LoopSfx_ResetPitch`, `LoopSfx_WobblePitch`, `LoopSfx_Clear`, `Snd_SetTempo`, `Snd_GetSfxVolume`, `Sfx_PlayB` |
| Interrupts | `EnableIrq`, `DisableIrq` |
| Text and link cable | `TextSprite_Measure`, `LinkSio_CheckEcho` |
| Empty | `Heap_EmptyCheck`, `HeroMode_Empty`, `DKPartner_EmptyHook`, `DiddyPartner_EmptyHook` |

Three more functions run but do nothing: `Heap_Check`, `Heap_CheckBlock` and `StackGuard_Check`. Their bodies are empty, so
they look like debug checks that were compiled out.

## Animation data nothing uses

After each walking sequence for a carried barrel (`gSeqBarrelDKWalk` and the nine others) come two more sequences of four or five
steps that no code refers to. The Kongs' barrel jump and landing have about as many steps, so they may be meant for those, but
that is a guess. One more sequence without a user, 12 steps long, follows `gSeqWinkyIdle`.

## Variables nothing reads

`gSaveBusy` and `gSaveIoActive` are set while the EEPROM is in use, but no code checks them. `gUnused1388` is only cleared.
Seven bytes at `gGameState+0x1BF` are cleared for a new game, saved and loaded, and not used anywhere else that was found. The guard bytes
below the stack (`gStackGuard`) are written but never checked.

Fields that are only written have names starting with `unused` in `symbols/structs.txt`. Two groups came from the level data:
the last two words of each rope entry (classes that swing or slide) are copied into the actor, and nothing reads them.

## Sequencer events

The music driver implements events 4, 9 and 12, but none of the 379 tracks uses them. No song uses the
controllers for one or several notes at a time (126 and 127) either. The output buffers have room for a second speaker that is
never filled; see [sound.md](sound.md).

## Japanese fonts in the US version

The US ROM contains the two kana fonts of the Japanese version (archive type 4, entries 3 and 4). No code in it loads them.
The European ROM leaves them out. `tools/extract.py us --only backgrounds` writes them to `fonts/`.

## Level data nothing uses

* Banana layout 85 (US `0x08056A90`): two groups with 22 bananas. `Bananas_LoadRoom` picks it for no room.
* One entry of placement list 141 has an older, shorter form than its class reads.

## The end of the ROM

After the last table come bytes that no code or table points to. They are left over from other builds. The build keeps them as
`data/<ver>/leftover.bin`.

| Version | From | Bytes | Contents |
|---|---|---|---|
| US | `0x087F2CD4` | 54,060 | The end of an earlier US build: its last tables, with pointers `0x2E00` away from the final ones, then sound data |
| EU | `0x087FF7A4` | 2,140 | Song events in the European format. They match none of the finished songs |
| JP | `0x087F5F94` | 41,068 | A piece of the US ROM: the same bytes as in the US version from `0x087DF8F4` on |

The US sound data holds the end of sound effect 155 and the start of 159 as in the finished game. The 32,257 bytes between them,
where the finished game has 156 to 158 in 25,122 bytes, match none of its recordings. So they look like earlier versions of those three.

## Text behind the text

38 strings of the Japanese text bank are followed by the end of an older English string, for example `vel somewhere!`. The game
stops reading at the end mark before it. `text/ja_main.json` keeps these pieces as `leftover`.

## Hidden, but reachable

The sound player, a 50-life start and the room called `ANIMAL BONUS CHEAT` (190) open with button codes on the file select
screen. They are cheats, not unused content. See [`menus.md`](menus.md#button-codes).
