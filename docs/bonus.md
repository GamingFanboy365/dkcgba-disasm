# Mine carts and bonus rooms

Addresses are for the US version.

## Mine carts

`Room_IsMineCart` is true for rooms 6 (Mine Cart Carnage) and 26 (Mine Cart Madness). The two levels use separate code.

| Class | Name | Room | States |
|---|---|---|---|
| 88 | `MineCart` | 6 | wait, ride, fall, jump |
| 244 | `KrashA` | 6 | ride, fall |
| 246, 260 | `MineCartB`, `MineCartC` | 26 | appear, wait, ride, fall, fall off |

* The cart in Mine Cart Carnage has a jump state of its own. The ones in Mine Cart Madness do not.
* `MineCart_FollowSlope` reads the tilt of the rail. The slope tables are `gMineCartSlopeAccel` and `gMineCartSlopeSpeed`.
* `MineCart_CarryKongs` moves the Kongs with the cart, and `MineCart_ThrowKongs` throws them out in a crash.
* `MineCart_SpawnSparks` keeps up to ten spark sprites per cart.

All states of 88, 246 and 260 were seen running. The two `KrashA` states come from the code only.

## Bonus rooms

Bonus rooms run in game mode 8. `RoomScene_Init` first shows a goal screen, picked by room number:

| Goal text | Rooms |
|---|---|
| `FIND THE EXIT!` | 45, 46, 48, 51, 58, 63, 69, 73, 77, 80, 82, 88, 99, 100, 103, 107, 108, 109 |
| `STOP THE BARREL!` | 44, 47, 55, 60, 66, 67, 78, 83, 84, 87, 89, 92, 97, 101, 102, 104, 106, 111 |
| `COLLECT THE BANANAS!` | 49, 50, 56, 72, 75, 76, 86, 91, 96, 98 |
| `BASH THE BADDIES!` | 62, 70, 85, 93, 105 |
| `COLLECT THE PRIZES!` | 52, 53, 57, 59, 65, 68, 71, 90, 95 |
| `SPELL IT OUT!` | 61, 64, 74, 79, 81, 94, 110, 113 |
| `RAMBI`, `EXPRESSO`, `ENGUARDE`, `WINKY BONUS!` | 40, 41, 42, 43 |
| `LEVEL WARP!` | 131 |

Room 54, a Bouncy Bonanza bonus room, has no goal screen. It only holds a Winky crate.

`BonusRoom_GetIndex` turns a room into the bit that `BonusRoom_MarkFound` sets. The four animal bonus rooms do not count.
`BonusRoom_KeepsAnimal` lists the 14 rooms an animal buddy can enter.

### The games

`BonusRoom_SpawnController` creates one controller actor for the room.

| Classes | Name | How it runs |
|---|---|---|
| 189-192, 204, 252 | `RouletteBarrel` | spins through prizes, then wins or loses on the one shown |
| 184, 186-188, 205 | `PickBarrels` | shuffles, waits for a barrel to be hit, blinks 100 frames, then wins or loses |
| 206, 207 | `SpellSlot`, `SpellLetter` | letters circle the word. Touching one fills in a letter, except type 14, which ends the game, and higher types, which only make the ring spin faster |
| 195-199 | `BonusReward` | waits for the goal, clears the enemies, drops the prize and waits until it is collected |
| 202, 203 | `TossedBanana`, `TossedBunch` | thrown out when an enemy is hit |

`STOP THE BARREL!` covers both the roulette and the shuffle rooms.

The `Kongs_Request*` functions act on the leading Kong. They call a `DK_` or `Diddy_` version, chosen by `gGameState + 0x58`:
1 = DK leads, 2 = Diddy leads.

Seen running: the roulette spin, both ways `PickBarrels` starts and a win, a lost spelling game, and the thrown bananas.
The roulette win and loss, the spelling win and the lost shuffle come from the code only.
