# Funky's Fishing and the link cable

Addresses are for the US version; the functions have the same names in `symbols/eu.sym` and `symbols/jp.sym`.

## Rooms and modes

Rooms 124-129 (`Room_IsFishing`). Game mode 3 is the one-player game and game mode 4 the two-player game over the link
cable. Mode 4 was listed here as a results screen before; it runs the whole game.

`gFishing` points to the state, one block on the heap (`0x430` bytes; `0x434` in the Japanese version, where most fields sit 4
bytes later).

| Offset (US, EU) | Meaning |
|---|---|
| `+0x00C` | state, 0-11: intro, start, play, time up, pause, link error |
| `+0x2BC` | points |
| `+0x320` | time left in frames, in the games with a time bar |
| `+0x33C` | Funky's challenge 0-5, or -1 in the free games |
| `+0x340`, `+0x344`, `+0x348` | the Kong, the hook, the boat |
| `+0x34C` | 1 in a link game |
| `+0x34E` | own player number |
| `+0x3E8` | power, 0-6, link games only |

`gGameState + 0x25C` picks the free game: 0 is 3 minutes, 1 is 5 minutes, 2 is endurance.

## How a throw works

1. Up and Down move the hook (`FishingHook_StateLowered`). What touches it goes from `StateSwim` to `StateHooked`.
2. `FishingHook_StateReel` pulls the line up faster and faster.
3. At the surface `FishingHook_StateToss` throws everything into the air. Each catch is now in `StateLifted`.
4. A catch that touches the boat while the hook is falling counts (`Fishing_AddCatch`). One that falls back into the sea
   does not (`Fishing_AddDropped`).
5. When the hook is back in the water, `Fishing_ScoreThrow` adds up the throw.

`FishingBitesize_StateHooked` goes back to swimming if the fish loses the hook. The other fish stay on.

## Points

Values per catch in the free games, from `gFishValues` (`0x087F24E4`). It is the same in all three versions.

| Catch | Points | Time in frames |
|---|---|---|
| Squidge | 1000 | 100 |
| Bitesize, type 1 / 2 / 3 / 4 | 300 / 400 / 750 / 500 | 40 / 40 / 50 / 40 |
| Bitesize, type 11 | 100 | 20 |
| Croctopus | 1000 | 50 |
| Chomps | 2000 | 50 |
| Chomps Jr. | 1000 | 50 |
| Bottle | 0 | -300 |
| Mincer | 0 | -500 |
| Crab | 20000 at once; in an endurance game, power +2 instead | |

Several of one kind in a throw make a "KOMBO". `n` of a kind score `n × points × m`, with `m` = 3 for two, then 4, 5, 6,
7, 8 and 9, and 16 for nine or more. Time is multiplied by 1.5, 2, 3, 4, 4.3, 5, 5.3 and 6. A Bitesize of type 11 joins
the first other small fish of the throw and makes its combo longer.

The point rules were tested in the US version by writing catches into memory and letting the hook land: 1, 2, 3 and 9
Chomps gave 2000, 12000, 24000 and 288000. The time values come from the table only. The six challenges use their own
values, in records of `0x90` bytes in `gFishingChallenges` (`0x087F2728`).

## The two-player game

A combo raises the power by its size minus one (`LinkFishing_AddPower`). B spends all of it (`LinkFishing_UsePower`):

| Power | Effect | In an endurance game |
|---|---|---|
| 1 | +1000 points | +300 frames |
| 2 | throws a bottle: -2500 points for the other player | -500 frames |
| 3 | +4000 points | +700 frames |
| 4 | throws a sink: -6000 points | -1000 frames |
| 5 | +8000 points | +1500 frames |
| 6 | throws a washing machine: -12000 points | -2000 frames |

What each power does was tested by switching on the link flag in a one-player game: 1, 3 and 5 added these points, and
2, 4 and 6 threw something. The effect on the other player comes from reading `LinkFishing_ApplyJunk`.

Junk can be dodged: it only counts if the Kong is near the spot where it lands. In the US version it takes 82 frames
and hits within 25 pixels. In the European and Japanese versions it takes 55 frames and hits within 40.

Every frame both machines send 8 bytes (`LinkFishing_Exchange`): one event and the sender's score or time.

| Event | Meaning |
|---|---|
| 0, 4 | the other player has gone |
| 1 | nothing |
| 2, 3 | pause, resume |
| 5 | time is up |
| 6, 7, 8 | bottle, sink, washing machine |

## Link cable driver

`LinkSio_*`, `0x0802BF90`-`0x0802CA98`. `gLinkSio` points to the state, and the interrupt handler runs from IWRAM. The same
driver serves the two-player dance (game mode 10).

| Function | Purpose |
|---|---|
| `LinkSio_Init`, `LinkSio_Free` | set up and shut down |
| `LinkSio_Connect`, `LinkSio_Handshake` | find the other machine, then compare a fixed string |
| `LinkSio_Send`, `LinkSio_Receive` | queue a block, read a player's block |
| `LinkSio_VBlank` | swaps the buffers |
| `LinkSio_SetIrqHandler` | replaces one interrupt handler and returns the old one |

The checksum of a message has a mistake: `SumBytes16` adds the third of its 16 bytes twice and leaves out the fourth, so an error in
the fourth byte goes unnoticed. Changing one byte at a time in the emulator confirmed it, and the code is the same in all three
versions.

None of this has been run with two linked machines, so the names come from the code only.
`LinkSio_IsAllocated`, `LinkSio_StopExchange` and `LinkSio_CompareValue` have no caller that was found.
