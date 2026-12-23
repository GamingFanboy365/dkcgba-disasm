# Menus, world map and minigames

Addresses are for the US version. The functions have the same names in `symbols/eu.sym` and `symbols/jp.sym`.

## Frontend (game mode 0)

`gFrontend` (`0x03001404`) points at a `0x344`-byte work area.

| Offset | Meaning |
|---|---|
| `+0x04` | set on the first frame of a state |
| `+0x08` | previous state |
| `+0x0C` | state, 0-`0x3A` |
| `+0x10` | state to enter once the current one has faded out |
| `+0x14` | screen shown, 0-`0x14` |
| `+0x18` | game mode to start when the frontend ends |
| `+0x28` | menu cursor |
| `+0x170` | flag of the last button code |

`Frontend_Update` jumps through a table at `0x0800BFA4`. States 0-`0x0E` are the logos. An entry state calls the screen's
`_Init`. State `0x3A` then runs its `_Update` and `_Draw` every frame. The other states fade a screen out.

| State | Screen id | Screen | Functions |
|---|---|---|---|
| `0x11` | 0 | title menu: START, DK ATTACK, EXTRAS | `TitleMenu_*` |
| `0x12` | 1 | file select | `FileSelect_*` |
| `0x13` | 2 | name entry, new game | `NameEntry_*` |
| `0x14` | 5 | Extras | `ExtrasMenu_*` |
| `0x15` | 6 | one or two players, dance | `DancePlayers_*` |
| `0x16` | 3 | DK Attack level select | `DKAttackSelect_*` |
| `0x17` | 4 | DK Attack results | `DKAttackResults_*` |
| `0x18` | 8 | Candy's dance menu and high scores | `DanceMenu_*` |
| `0x19` | 9 | fishing: 3 minutes, 5 minutes, endurance | `FishingMenu_*` |
| `0x1A` | 7 | waiting for the link cable | `LinkWaitScreen_*` |
| `0x1B` | `0x0A` | link connection lost | `LinkLostScreen_*` |
| `0x1C` | `0x0B` | only two players allowed | `LinkTwoOnlyScreen_*` |
| `0x1D` | `0x0C` | two-player dance results | `DanceVersusResults_*` |
| `0x1E` | `0x0D` | Funky's high scores | `FishingHiscores_*` |
| `0x1F`, `0x20`, `0x21` | `0x0E`-`0x10` | name entry for a fishing, DK Attack or dance record | `NameEntry_*` |
| | `0x11` | saving | `SavingScreen_*` |
| `0x22` | `0x12` | sound player | `SoundPlayer_*` |
| `0x23` | `0x13` | 1 Player, 2 Player Team, 1 Player Hero | `GameTypeSelect_*` |
| `0x24` | `0x14` | dancing statistics | `DanceStats_*` |

The three link message screens and state `0x20` are named from the text they load. The others were seen in an emulator.
Writing a state number by hand skips the fade-out of the title screen, so its graphics stay mixed into the new screen.
That is a side effect of forcing it, not a bug in the game.

The backdrops are ordinary rooms: 179 (title), 177 (Extras) and 187 (leaves).

### Button codes

`CheatCode_Update` reads the D-pad, A and B while SELECT is held on the file select screen. The table is `gCheatCodes` (`0x0853DC00`).
All three codes were entered in US, EU and JP.

| Code | Flag | Effect |
|---|---|---|
| B, A, Left, Left, A, Down | 2 | opens the sound player |
| B, A, Right, Right, A, Left | 1 | the next game starts with 50 lives |
| B, Up, B, B, A | 4 | the next saved game opened starts in room 190, `ANIMAL BONUS CHEAT`, which leads to the animal bonus rooms |

Only the last code entered counts: its flag replaces the one before. The third one does nothing for a new game. It was tested by marking an empty slot as used, not with a real save.

### Game types

`StartNewGame`, `StartNewGameTeam` and `StartNewGameHero` set up `gGameState` (`0x03000FC0`). Bits of `+0x48`: `0x02`
DK Attack, `0x10` Hero Mode, `0x40` set for a team game.

`HeroMode_IsUnlocked` offers Hero Mode when any save has 90% or more, or is already a hero save. A hero game starts with
all 52 scrapbook pictures.

### Save data

`GameState_ToSave` and `GameState_FromSave` convert one slot; `SaveGlobal_Pack` and `SaveGlobal_Unpack` handle records
shared by all slots. `gSaveSlotStatus` holds one status word per slot, 0 when it is in use. The layouts are in
[ram.md](ram.md#save-data); Europe and Japan order the fields of a slot differently.

`GameState_GetCompletion` returns the percentage doubled.

## World map (game mode 2)

* `WorldMap_Init` and `WorldMap_Update` run rooms 114 and 116-121.
* The world table `gWorlds` (`0x087EED04`) has seven entries: `{node list, node count, path entry}`. A node is `0x1C` bytes, with
  its room at `+0x04`. The path entry (archive type 7) holds the roads the Kongs walk, see [assets.md](assets.md#paths).
* `LevelState_Get` returns two bits per level: 1 = reached, 2 or 3 = beaten.
* `WorldMap_StartReveal` draws the way to a newly opened level.
* `MapKongs_*` walk the Kongs along the paths. The follower copies the leader, as in levels.
* `MapMenu_*` is the START menu: save, call Funky, scrapbook, level statistics.
* The Monkey Mines, Vine Valley, Kremkroc and island maps bend one background per scanline with HBlank DMA.

## Other modes

| Mode | Functions | Notes |
|---|---|---|
| 3, 4 | `Fishing_*`, `LinkFishing_*` | see [fishing.md](fishing.md) |
| 5 | `Mode05_Empty` | the handler does nothing. Name entry is part of mode 0 |
| 6 | `Dance_*`, `Dancer_*` | step lists in `gDanceStepLists`. Rooms 132-137, one per world |
| 7 | `CrankyHut_*`, `FunkyHut_*`, `CandyHut_*` | rooms 130, 138 and 171-176 |
| 9 | `Scrapbook_*`, `Picture_*` | 52 pictures, each with a found and a seen bit |
| 10 | `Mode10_LinkDance` | the dance game for two players |
| 13 | `StatsPage_*` | bonus rooms found and KONG letters per level |
| 15 | `ShipScene_*` | the ending on the galleon, with Cranky |

## Shared helpers

* **Text:** `Text_Get(id)` returns a string from archive type 8. Ids from `0x2710` up come from a block shared by all
  languages. `TextSprite_*` draws a string as sprites and `Dialogue_*` runs the speech boxes.
* **Transitions:** `Transition_Start(kind, opening)`, then `Transition_Update` until it returns nonzero.
* **HBlank DMA:** `HBlankDma_*` feeds one register pair per scanline, from two buffers.
* **Link cable:** `LinkSio_*`, see [fishing.md](fishing.md#link-cable-driver).
