# Level effects

Weather, light, water and moving backgrounds. Addresses are for the US version; the functions have the same names in
`symbols/eu.sym` and `symbols/jp.sym`. The room numbers are the same in all three.

`RoomFx_Init` (`0x08002960`) is one switch on the room number. It may set the blending registers, tile animations, a
per-frame hook (`0x03001384`, run by `RoomFx_RunHook`) and a VBlank callback for effects that change from line to line.
`RoomFx_Free` only has to stop the wind sound of the snow rooms.

`Room_InitEffects` and `Room_UpdateEffects` are a second pair of switches, for effects tied to the level's own logic.

## By room

| Rooms | Effect | Functions |
|---|---|---|
| 0, 4, 11, 14, 21, 44 | one translucent or distant layer scrolls sideways at a fixed speed | `RoomFxJungleHijinxs_Frame`, `RoomFxCanyon_Frame`, `RoomFxTreeTopTown_Frame`, `RoomFxOrangutanGang_Frame` |
| 1, 46, 47 Ropey Rampage | rain: BG3 scrolls diagonally. Rain sound, thunder at random | `RoomFxRopeyRampage_Frame` |
| 30 Misty Mine | fog layer, twice as fast as the layers above | `RoomFxMistyMine_Frame` |
| 3, 15, 19, 25, 42 | under water: parallax and ripple per line, bubbles | `RoomFxWater_Frame`, `RoomFx<level>_VBlank` |
| 16, 18 | snow with changing weather | `RoomFxSnow_FrameStorm` |
| 40, 76-78, 82, 83 | snow, always the same | `RoomFxSnow_FrameBonus` |
| 118 Gorilla Glacier map | snow | `RoomFxSnow_FrameMap` |
| 17, 79-81 Slipslide Ride | glints on the ice | `RoomFxIceGlint_*` |
| 20, 84, 85 Torchlight Trouble | the beam of Squawks' lantern | `RoomFxTorch_VBlank*` |
| 5, 8, 23, 26, 28, 31, 32, 53, 92, 97, 108, 109, 111 | room for a pool of light under a swinging lamp | `RoomFxLamp_VBlank` |
| 33 Gangplank Galleon | waves, the rocking ship, one of five sounds every 3 to 8 seconds | `RoomFxGalleon_VBlank`, `Room_UpdateRandomSfx` |
| 114, 117, 119, 121 maps | animated tiles | `RoomFxMap*_Frame` |
| 8, 27, 31 and their bonus rooms | the lights go on and off by timer | `Room_UpdateEffects` |

## Snow

`RoomFxSnow_FrameStorm` is a small state machine at `0x03001324` (`+0x10` state, `+0x04` triggers already used). The
state changes when the camera passes a trigger point stored with the room:

| Room | Starts in | Triggers: camera x, new state |
|---|---|---|
| 16 Snow Barrel Blast | 0 | 1247 → 1, 1617 → 2, 3220 → 3, 5028 → 4 |
| 18 Ice Age Alley | 9 | 1057 → 5, 1730 → 6, 2420 → 7, 3069 → 8 |

| State | What it does |
|---|---|
| 0 | nothing |
| 1 | fades the palette to a grey sky |
| 2 | light snow, wind at volume 100 |
| 3 | fades again, wind at volume 70 |
| 4, 9 | full storm: drifting snow layer, large flakes as sprites, wind at volume 127 |
| 5 | still snowing, without the drift and the large flakes, wind back to 100 |
| 6 | snow layer goes behind more of the scenery and the palette fades, wind at 70 |
| 7 | snow off, wind stops |
| 8 | fades the palette back |

So the storm builds up through the first level and dies down through the second. In the storm the wind's pitch follows the
drift of the snow. The trigger lists were read from memory in an emulator, and each state was forced in room 16 to look
at it.

## Light

The Game Boy Advance has no layer that can be shaped freely, so the game draws light with a trick. A background holds a
stack of rows, each lit for a different width. For every screen line, HBlank DMA picks the row and shifts it sideways:

* `HBlankDma_FillLight` builds the round pool of light under a lamp, on BG3. `GreenLamp_Update` moves it.
* `HBlankDma_FillBeam` builds the beam in Torchlight Trouble, on BG2, from two edges (`HBlankDma_FillBeamEdge`).

`HBlankDma_FillBeam` was called `HBlankDma_FillSkyGradient` in earlier versions of this repo. That was a wrong guess.

## Water

* `HBlankDma_FillParallax`: scroll speed changes evenly from the top line to the bottom line.
* `HBlankDma_FillRipple`, `HBlankDma_FillRipple2`: shift every eighth pair of lines by one pixel, and move that pattern
  down the screen. The first handles one layer, the second two.
* `HBlankDma_FillWave`: a moving sine wave, used on the galleon.
* `Bubbles_*`: up to 20 bubbles, allocated by `Bubbles_Alloc`.

## Tanked Up Trouble's hidden reward

`Room_UpdateEffects` (room 28) remembers the fuel platform the Kongs rode. If the platform falls without them, or gets more
than 256 pixels ahead, while the leader stands or walks on solid ground, the game queues an extra life with
`ExtraLife_Queue`. This is checked in two stretches of the level: up to x = `0xC80`, and from x = `0xE3B` to `0x201E`. Each
pays once. This comes from reading the code and has not been tried in an emulator.
