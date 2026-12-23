# Actors

Everything that moves or can be touched in a room is an actor: the Kongs, enemies, barrels, items, platforms, bosses and
the fish in Funky's Fishing. Addresses below are for the US version; see `symbols/<ver>.sym`
for the others.

The 269 classes and their names are listed in [`symbols/actor_classes.txt`](../symbols/actor_classes.txt). A leading `?`
marks a tentative name (none at the moment).

```bash
tools/actors.py us              # classes placed in each room
tools/actors.py us --by-class   # rooms that use each class
tools/actors.py us --classes    # the class table
```

## Class table

`gActorClasses` holds 24-byte records.

| Version | Address |
|---|---|
| US | `0x0853BB28` |
| EU | `0x0855F37C` |
| JP | `0x0853ED08` |

| Offset | Meaning |
|---|---|
| `+0x00` | animation bank, `0xFFFF` = no sprite |
| `+0x04` | hitbox, an index into `gHitboxDefs`. `Actor_Spawn` passes it to `Actor_SetHitbox` |
| `+0x08` | init(actor) |
| `+0x0C` | update(actor), called once a frame |
| `+0x10` | destroy(actor) |
| `+0x14` | size of a placement entry, 0 for classes that are only spawned by code |

## Actor structure

`gActors` (`0x03000E18`) points to an array of `0x9C`-byte structures. `gActorCapacity` is its size, `gActorCount` the
number in use.

| Offset | Meaning |
|---|---|
| `+0x00`, `+0x04` | position, 24.8 fixed point |
| `+0x08`, `+0x0C` | previous position |
| `+0x10` | serial number, unique per spawn |
| `+0x14` | flags: `4` faces left, `0x10` hidden, `0x40` screen coordinates, `0x80` animation runs backwards, `0x200` never despawns. Others partly understood |
| `+0x18` | placement entry it came from, or 0 |
| `+0x1C` | class, -1 = free slot |
| `+0x1E` | animation bank |
| `+0x20` | palette override, -1 = the bank's own |
| `+0x28`, `+0x2A` | scale, `0x100` = 1 |
| `+0x2D` | despawn range, an index into `gBoxShapeTests` |
| `+0x2E`, `+0x30` | animation, and frame in 8.8 fixed point |
| `+0x34`, `+0x38` | position in an animation sequence |
| `+0x3D` | drawing priority |
| `+0x40`-`+0x46` | margins used by the off-screen check |
| `+0x48` | current state function |
| `+0x50` | state timer or step |
| `+0x54` | type seen by whatever touches it. Classes can share one |
| `+0x58` | hit signal, set from outside |
| `+0x5C`, `+0x68` | contacts this frame: count, and a list of `0x10`-byte records (flags, actor index, type) |
| `+0x5D` | up to 10 sensor groups that it reacts to |
| `+0x70`, `+0x80` | hitbox, and the same in world coordinates |
| `+0x90`, `+0x92` | terrain flags, and terrain contact result |
| `+0x98` | class-specific data on the heap |

Most enemies follow one pattern. Update calls a `CheckHit` function that may switch the state at `+0x48`, runs the state,
then follows the terrain. Typical states are walk, turn and defeated.

## Placement lists

Archive type 6, selected by the room table. A list is a u16 count followed by entries of the size given in the class table:

| Offset | Meaning |
|---|---|
| `+0x00` | flags: `1` direction, `2` done (collected or defeated), `4` spawned, `8` member of a group, bits 11-15 spawn range |
| `+0x02` | class |
| `+0x04`, `+0x06` | x, y in pixels |
| `+0x08` | class fields. For enemies and items the first is the score |

`Placements_SpawnInRange` creates actors as they come into range and `Actors_DespawnOutOfRange` removes them. The three
versions have the same 4,493 entries.

See [`player.md`](player.md) for the Kongs, [`bosses.md`](bosses.md) for the bosses and
[`background_animals.md`](background_animals.md) for the harmless animals that decorate the levels.

What the class fields mean for each type is in `symbols/structs.txt`: the `...Placement` structures, and the `placement`
lines that say which actors use them. A few words of the rope entries are copied but never used.

Movement fields are read by `Motion_InitFromPlacement`. Its types: 0 horizontal patrol, 1 vertical patrol, 2 hovering,
3 circle, 4 no patrol, 5 jump, 6 hop.

## Bananas

Bananas are not actors. `Bananas_LoadRoom` picks one layout per room with a switch, and `Bananas_Update` draws and collects them.
The layouts (`gBananaLayouts`) sit between functions in the code area: 102 rooms, 5,883 single bananas and 85 bunches, the same in every version.

| Part | Contents |
|---|---|
| Layout | u16 group count, u16 item count, a pointer per group |
| Group | s16 x0, x1, y0, y1, u16 count, then the items |
| Item | u8 dx, u8 dy from x0, y0; u16 id: bit 0 = bunch, the rest is its slot in the list of collected items |

Ropey Rampage counts 61 items but has only 55. In rooms 40 to 43 part of the layout stays hidden until the prize is taken
(`Bananas_GetSecretRect`).

## Bonus entrances

Breakable walls and invisible exits (classes 103-114, 122-125, 211 and 230) store the destination room at `+0x0A` and an
entrance number at `+0x0C`. Class 240 is an invisible barrel at the spot where the Kongs come back. It shoots them out and
opens the wall that leads to the room they came from (read from the code, not seen running).

Class 122 in Jungle Hijinxs leads to DK's Treehouse (115) and The Banana Hoard (152).

`BonusRoom_SpawnController` picks the controller for a bonus room from its room number (see [`bonus.md`](bonus.md)). Prizes are class numbers as well.

## Game mode flags

`gGameState + 0x48` changes how several classes behave:

| Bit | Mode | Evidence |
|---|---|---|
| `0x02` | DK Attack | the time bonuses (classes 255-258) delete themselves without it |
| `0x10` | Hero Mode | `Placements_ApplyHeroMode` turns every DK Barrel (65) into a plain barrel (66), and Continue Barrels (14) delete themselves |

The modes were identified by their effect: Hero Mode has no DK Barrels or checkpoints.
