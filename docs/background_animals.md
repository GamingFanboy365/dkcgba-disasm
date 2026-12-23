# Background animals

Eleven actor classes are small animals that only decorate a level. The Kongs cannot touch, beat or collect them: their hitbox
is entry 0 of `gHitboxDefs`, which has no size, and their code never looks for a hit.

The placements are the same in all three versions. Addresses are for the US version; the functions have the same names in
`symbols/eu.sym` and `symbols/jp.sym`. Movement and sounds below are read from the code.

## Where they appear

Numbers in brackets count the placements in a level.

| Animal | Class | Bank | Placed | Levels |
|---|---|---|---|---|
| Bat | 49 `CritterBat` | `0x83` | 65 | Loopy Lights (12), Reptile Rumble (11), Blackout Basement (10), Elevator Antics (9), Bouncy Bonanza (8), Torchlight Trouble (7), Manic Mincers (3), Misty Mine (3), Stop & Go Station (2) |
| Butterfly | 50 `CritterButterfly` | `0x84` | 20 | Orang-Utan Gang (6), Ropey Rampage (5), Barrel Cannon Canyon (4), Jungle Hijinxs (3), DK's Treehouse (2) |
| Green and blue bird | 51 `CritterBird` | `0x86` | 42 | Tree Top Town (13), Orang-Utan Gang (7), Rope Bridge Rumble (7), Barrel Cannon Canyon (4), Ropey Rampage (4), Vulture Culture (4), Jungle Hijinxs (3) |
| Rat | 52 `CritterRat` | `0x85` | 9 | Oil Drum Alley (4), Slipslide Ride (2), Stop & Go Station (2), Elevator Antics (1) |
| Frog | 53 `CritterFrog` | `0x89` | 4 | Forest Frenzy (3), Ropey Rampage (1) |
| Lizard | 54 `CritterLizardA` | `0x8A` | 2 | Jungle Hijinxs (1), Orang-Utan Gang (1) |
| Spider | 55 `CritterSpider` | `0x8C` | 4 | Bouncy Bonanza (2), Orang-Utan Gang (1), Tree Top Town (1) |
| Snake | 56 `CritterLizardB` | `0x8B` | 2 | Vulture Culture (2) |
| Orange fish | 34 `SmallFishA` | `0x80` | 29 | Clam City (9), Croctopus Chase (9), Poison Pond (8), Coral Capers (3) |
| Blue fish | 35 `SmallFishB` | `0x81` | 29 | Croctopus Chase (15), Clam City (8), Coral Capers (5), Poison Pond (1) |
| Tiny fish | 36 `SmallFishC` | `0x82` | 157 | Croctopus Chase (54), Coral Capers (46), Clam City (40), Poison Pond (17) |

Class 56 is called a lizard in the symbols, but its sprite has no legs, a raised head and a ripple that runs along the body. It
looks like a snake.

## What they do

* **Fish, bats and birds** cross in a straight line and never turn round. Bit 0 of the placement flags picks the direction: set is
  right, clear is left. A sine wave makes them bob, slowly for fish and quickly for bats and birds. Once such an animal and its
  starting point are both out of range it is removed, and it starts again when the starting point comes back into range.
* **Rat, frog, lizard, spider and snake** move back and forth between two limits from the placement. The rat, lizard and snake
  have an animation for turning round. The frog and spider just flip.
* **The rat** has a 1 in 120 chance each frame to stop, sit up on its hind legs and get down again.
* **The frog** has a 1 in 8 chance, on each frame of the pose before a hop, to sit still for a while.
* **The butterfly** flies along a path (see [`assets.md`](assets.md#paths)), rests for one second at each point and flies off to the
  upper left after the last one. Its placement gives the first and last point.

## Sounds

Volumes fall with the distance from the middle of the screen (`Sfx_GetDistanceVolume`). The spider, lizard, butterfly and tiny
fish are silent.

| Animal | Sound effect | When |
|---|---|---|
| Orange and blue fish | `0x1E` | every 32 frames, 1 chance in 4; random pitch |
| Bird | `0x8F` | the same |
| Bat | `0xA4` | the same |
| Frog | `0xA3` | at the start of each hop |
| Rat | `0xA5` | every 10 to 40 frames while it runs |
| Snake | `0xAD` | every 1 to 4 seconds |

`python3 tools/extract.py us --only sprites,audio` writes the pictures and the sounds.

## Code

| Functions | Classes | Address |
|---|---|---|
| `CritterButterfly_*` | 50 | `0x0805EEC4` |
| `CritterFlyer_*` | 49, 51 | `0x0805F0C0` |
| `CritterGround_*` | 52-56 | `0x0805F1E8` |
| `SmallFish_*` | 34-36 | `0x0805F4C4` |

`CritterGround_StateMove` tells its five animals apart by class number.

## Animals outside the levels

* **Title screen:** a parrot flies in now and then, sits for a while and flies off (`TitleScene_UpdateParrot`, `0x0800E618`). It is
  red, green and blue (bank `0x87`) or yellow and pink (bank `0x88`), and makes the same sound as the birds in the levels. It is not
  an actor.
* **Funky's Fishing** has tiny fish of its own that pass in the distance (`Fishing_UpdateSmallFish`). See
  [`fishing.md`](fishing.md).

## In the later games

The GBA versions of Donkey Kong Country 2 and 3 reuse these drawings.

| Animal | Donkey Kong Country 2 | Donkey Kong Country 3 |
|---|---|---|
| Fish, all three | placed in levels | placed in levels |
| Bat, butterfly, bird, rat, frog, spider | placed in levels | code only; the drawings are left in a 2005 prototype |
| Lizard, snake | drawings and code, never placed | code only; the drawings are left in a 2005 prototype |

In Donkey Kong Country 2 the bats, birds, fish and snake no longer make a sound. The frog there has two extra frames.
