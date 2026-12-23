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
| 177 (`0xB1`) | `BR SELECTION` | Has backgrounds but no object or placement list. Fails to load as a level; whether another mode uses it is open |
| 187 (`0xBB`) | `SCROLLING LEAVES` | One background layer and nothing else. The menu backdrop looks like this, but the link is not confirmed |

## Developer text

* Every room record points to an internal name. The names include spelling slips such as `Platfrom Peril` and
  `BR - Torchligh Trouble`, and boss room 34 is called ` Very Gnawty Beaver`, with a leading space. No code that displays
  them has been found.
* The sound driver carries 32 assert messages that begin with `AUDIO ERROR` (US `0x080330FC`, EU `0x08033B14`, JP
  `0x08033ACC`). No literal pool in the code points at them.

## Sequencer events

The music driver implements events 4, 9 and 12, but none of the 292 tracks uses them.

## Hidden, but reachable

The sound player is a cheat, not unused content. On the file-select screen, hold Select and press B, A, L, L, A, Down.
Checked in all three versions.
