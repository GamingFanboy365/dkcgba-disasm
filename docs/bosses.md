# Bosses

Addresses are for the US version. The state order below was followed in an emulator by forcing the hit state, so hits did
not come from the player. The parts noted as code only were read but not seen.

| Room | Name in the ROM | Class |
|---|---|---|
| 33 | `Gangplank Galleon` | 247 `KingKRool`, 248 crown, 249 cannonballs |
| 34 | ` Very Gnawty Beaver` | 156 `VeryGnawty` |
| 35 | `Necky's Nuts` | 157 `MasterNecky`, 232 nut |
| 36 | `Bumble B Rumble` | 159 `QueenB`, 233 Zingers |
| 37 | `Really Gnawty Rampage` | 222 `ReallyGnawty`, 160 stalactites |
| 38 | `Boss Dumb Drum` | 158 `DumbDrum` |
| 39 | `Necky's Revenge` | 157 and 231 `MasterNecky` |

## Very Gnawty and Really Gnawty

Both use the same states: crouch, jump, land, rest. Each hit moves to the next set of jump speeds, and the fifth hit
defeats them. `GnawtyBoss_StateAfterHit` runs for both, but Really Gnawty's version is longer: he stomps, the screen shakes
and stalactites come down.

Really Gnawty also has a cameo. Class 259 (`GnawtyTreehouse`) appears in DK's Treehouse (room 115) once after Really Gnawty
Rampage is beaten, and jumps across the room. `BonusRoom_SpawnController` creates it when game flag `0x10` is clear, then
sets the flag. Seen in the emulator with the level marked as beaten, and absent with it unbeaten.

## Master Necky

Enter, spit, linger, leave, then pick a side again. `MasterNecky_PickSide` never picks one side three times in a row. In
Necky's Revenge two of them share the code. Hitting one freezes the other until the hit is over.

## Queen B.

Each hit starts a new round. She goes back to her start point, gathers five Zingers (`QueenB_StateGatherZingers`), and
cannot be hurt until they are gone. The formation changes each round: rounds 1 to 4 each have a `Gather` and an `Update`
function. She starts the fight without any.

## Dumb Drum

Each round it comes down in the middle and drops two pairs of enemies, then waits above the screen until they are gone. After
that it drops a TNT barrel and keeps slamming down until it is hit. The state table `gDumbDrumStates` (`0x087F0274`) gives the order of the
rounds: Kritters, Slippas, Klap Traps, Klumps, Armies.

## King K. Rool

He follows the list `gKingKRoolStates` (`0x087F13EC`), and each hit moves to the next part.

1. Throws his crown and catches it. He can be hit while it is away.
2. After the first three hits he runs across the deck: once, then twice, then three times, each run faster.
3. After the next three hits he jumps, and a last big jump brings down cannonballs.
4. After the seventh hit he falls down and the fake credits play (`KingKRool_StateFakeCredits`).
5. He gets up and crosses the deck in short jumps, with more of them after each hit, until he is defeated.

Game flag `0x0F` is set by the fake credits. If it is already set when the room loads, he starts at step 5 (code only).
