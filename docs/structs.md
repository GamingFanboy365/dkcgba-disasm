# Structures

`symbols/structs.txt` describes 290 structures: the actors and the data of each actor class, level data entries, menus,
minigames, the camera, the records of the ROM tables and so on. `tools/fields.py` uses it to show field names in the generated source:

```
	ldr r0, [r4, #Actor_stateTimer]
	movs r2, #0x1c
	ldrsh r0, [r4, r2] @ Actor_class
	.word gGameState+GameState_levels
```

The names are constants in `asm/<ver>/structs.inc`. Where an instruction has no room for the name, it is in a comment.

## How a name is found

The tool follows the registers of every function and works out which structure each one points to. It starts from:

* globals with a declared type, such as `gCamera` or `gActors`
* the functions of the actor classes, which get an actor whose `+0x98` is the data of that class
* state functions, which get the actor and its data
* fields and function results that are declared as pointers
* archive entries, by the type passed to `AllocLoadResource` or `GetResource`
* heap blocks that a function sets up, and hardware registers

Types then spread through calls. If two callers disagree, or a value comes from somewhere unknown, the tool shows the plain number and
`make progress` counts it as unnamed. For those places `symbols/structs.txt` has `use` lines at its end, found by reading the code:

```
use AnimBank_GetFrameGfx r4=AnimBank*
```

says what register 4 holds in that function. Some code is shared by two cases that touch different structures. The source then shows
both names, for example `ShipScene_waitTimer or ShipScene_objectIndex`.

The ARM code of the sound driver is followed too, with one simplification: adding an unknown number to a channel pointer counts
as moving to another channel, because the driver does nothing else.

A few forms need explaining:

| Source | Meaning |
|---|---|
| `Actor_SIZE+Actor_type` | the field of the next actor in the array |
| `Move_SIZE*50` | the end of an array of 50 |
| `NeckyData_motion+Motion_velX` | a field of a structure inside another one |

## The file

```
struct TokenHud 0x3C
0 s16 active
c s32 tokens[3]
18 s16 objSprites[3]

global gTokenHud TokenHud
class NeckyData 39 40 117 118 141 142
func Dancer_* Dancer*
returns MapKong_Create MapKong*
returns GetResource(1) AnimResource*
alloc ShipScene_SpawnObject ShipObject
cast Tire_CheckBounce Actor_data Player*
```

Offsets and sizes are hexadecimal, class numbers and array lengths decimal. The comment at the top of the file lists every form.

A `cast` is for fields that can point to several things: a Kong's last barrel is a cannon in one state and a blast barrel in
another. Inside ROM data, `offset<X>` is a distance from the start of the structure to an X, and a structure marked `chain`
has a length that varies.

Versions can differ. `@jp` or `@eu,jp` at the end of a line limits it to those versions, and `shift N` moves everything
below it by N bytes, which is how the title screen's two extra Japanese letters are described.

## Checking

```bash
python3 tools/fields.py us
```

prints each structure with its named uses and lists any offsets without a name. `python3 tools/fields.py us Actor` lists one
structure. Names never change the bytes, so `make` must still report a match.

Fields were named from the code that reads and writes them. A field that is only written is called `unused` plus its offset.
