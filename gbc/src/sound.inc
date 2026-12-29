; Numbers for Music_Play and Sfx_Play
IF !DEF(SOUND_INC)
DEF SOUND_INC EQU 1

DEF SONG_LEVEL     EQU 0
DEF SONG_TITLE     EQU 1
DEF SONG_LOST      EQU 2        ; plays once
DEF SONG_DONE      EQU 3        ; plays once
DEF SONG_BONUS     EQU 4        ; bonus rooms, treehouse, banana hoard
DEF SONG_BRIDGE    EQU 5
DEF SONG_GOAL      EQU 6        ; the picture before a bonus room
DEF SONG_WARPGOAL  EQU 7
DEF SONG_WON       EQU 8        ; plays once

; Of two effects asked for in one frame, the higher number wins.
DEF SFX_ROLL       EQU 1
DEF SFX_JUMP       EQU 2
DEF SFX_THROW      EQU 3
DEF SFX_SWAP       EQU 4        ; the Kongs change places
DEF SFX_BLOCKED    EQU 5        ; metal clank
DEF SFX_STOMP      EQU 6
DEF SFX_BANANA     EQU 7
DEF SFX_BREAK      EQU 8        ; barrel shatters
DEF SFX_HURT       EQU 9
DEF SFX_LETTER     EQU 10
DEF SFX_CHECKPOINT EQU 11
DEF SFX_LIFE       EQU 12

DEF SFX_STRONG     EQU SFX_HURT ; from here on, a lower number cannot cut the effect short

ENDC
