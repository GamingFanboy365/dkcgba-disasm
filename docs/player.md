# The Kongs

Addresses are for the US version. State names come from reading the code; many were also seen running in an emulator, but
rare ones (bonus walls, level exits, some falls) were not; those names come from the code only.

## Four copies of the code

DK and Diddy each have their own copy of the player states, and each has a second set for when he is the partner:

| Prefix | Range | Class |
|---|---|---|
| `DK_` | `0x08067B4C`-`0x08070FFF` | 0, leading |
| `Diddy_` | `0x08077474`-`0x08080473` | 254, leading |
| `DKPartner_` | `0x08073DB8`-`0x0807626B` | 250, following |
| `DiddyPartner_` | `0x08080474`-`0x08082957` | 250, following |

The copies match almost one to one. DK alone has `DK_StateGroundSlap`. Functions both Kongs share are named `Player_`,
and those both partner sets share are named `Partner_`.

`gLeaderActorIndex` (`0x0300132C`) and `gPartnerActorIndex` (`0x03001370`) say which actor is which.

## A frame

DK and Diddy have their own copies of the update code. `DK_UpdateMain` (or `Diddy_UpdateMain`) reads the keys, then runs
either `DK_UpdateNormal` or a shorter scripted path. The normal path runs the state function at actor `+0x48`, follows the
terrain, and calls `Player_ResolveContacts`. That function is one large switch on the type (`+0x54`) of whatever the Kong is touching.

## Player data (actor `+0x98`)

| Offset | Meaning |
|---|---|
| `+0x18`, `+0x1C`, `+0x20` | x speed, y speed, gravity |
| `+0x30`, `+0x32` | keys held, keys newly pressed |
| `+0x38` | under water |
| `+0x3C` | animation sequence, see [data.md](data.md#animation-sequences) |
| `+0x54` | jump buffer |
| `+0x60` | last barrel entered |
| `+0x70` | rope |
| `+0x88` | mine cart |
| `+0xA0`, `+0xA4` | barrel in reach, barrel carried |
| `+0xF8`, `+0xFC`, `+0x100` | ridden animal: actor, serial, class |
| `+0xEC`, `+0xEE` | on a tire: low bounce, high bounce |
| `+0x104` | the Kong faces the other way than the ridden animal |
| `+0x138` | keys are overridden for one update (`Player_OverrideKeys`) |

The full list is `struct Player` in `symbols/structs.txt`.

Ridden animals are classes `0xD4` Rambi, `0xD5` Winky, `0xD6` Expresso and `0xD7` Enguarde. Each has its own set of player
states. `gGameState + 0x34` remembers the animal between rooms.

## How the partner follows

The leader records its position and an action number into a history buffer (`Player_RecordAction`, `PlayerHistory_Push`).
The partner reads the same buffer a little later, and `Partner_ReplaySnapshot` turns the action into one of his own states
through a jump table at `0x080736BC`. One record (`struct Move`, `0x34` bytes, 50 of them) also holds the keys, speed, gravity,
flags, terrain contact, distance moved and animation step of that frame. When the partner is more than 7 records behind,
`Partner_Follow` skips repeated records of actions 1, `0xB` and `0x2D` to catch up. For action `0x32` (throwing a barrel) the partner state is
empty, and for `0x38` (fell into a pit) it only sets his x speed to 0.

| Action | Leader is doing |
|---|---|
| 1 | standing |
| 2-5 | jumping |
| 7, 8 | falling off a ledge, off a rope |
| 9, `0xA` | rolling |
| `0xC`, `0xD` | crouching |
| `0xE`, `0xF` | bouncing off an enemy |
| `0x10`, `0x11` | knocked back |
| `0x12`, `0x13` | on ground with terrain flag 8 |
| `0x14`-`0x18` | riding Rambi |
| `0x19`-`0x1D` | riding Expresso |
| `0x1E`-`0x20` | riding Enguarde |
| `0x21`-`0x24` | riding Winky |
| `0x25` | on a rope |
| `0x26` | holding class 57 |
| `0x27`, `0x28` | in a barrel cannon, in a blast barrel |
| `0x29` | in class 240, returning from a bonus room |
| `0x2A` | shot out of a barrel |
| `0x2C`-`0x33` | carrying a barrel |
| `0x34` | entering a room |
| `0x35` | swimming |
| `0x38`, `0x39` | falling into a pit, the same in a mine cart |
| `0x3B` | inside a bonus or warp barrel |
| `0x3C`, `0x3D` | walking to a set position |
| `0x3E`-`0x41` | walking into a bonus wall |
| `0x42`, `0x43` | leaving the level |
| `0x44`-`0x47` | leaving the room |

When the leader is hit, `StateHit`-type code ends in the *other* Kong's `StateTakeOver`, which is why the two copies refer
to each other. A partner brought back by a DK Barrel goes through `StateAppear`. `StateRejoin` puts him back next to the
leader with a matching animation.

## Contact types

| Type | Object |
|---|---|
| `0x10` | barrels that can be carried |
| `0x11` | enemies that can be stomped |
| `0x12` | Neckies |
| `0x13`, `0x41` | hazards that cannot be stomped |
| `0x16`, `0x17` | opened bonus walls, left and right |
| `0x18`, `0x19` | room exits, left and right |
| `0x1A` | rolling Army |
| `0x1B` | pickups |
| `0x1C`, `0x34` | bonus barrel, warp barrel |
| `0x1D`, `0x1E` | level exit, Continue Barrel |
| `0x1F`, `0x20` | barrel cannon, blast barrel |
| `0x23` | class 57 |
| `0x24`, `0x27`, `0x28` | ropes |
| `0x2B` | mine cart |
| `0x2C`, `0x2D` | animal crates, animals |
| `0x30`-`0x33` | the Kong while riding Rambi, Expresso, Enguarde, Winky |
| `0x39` | class 240 |
| `0x3C` | something to stand on. No object has it, see [unused.md](unused.md#standing-on-an-object) |
| `0x3F`, `0x40` | Krusha and bosses |
