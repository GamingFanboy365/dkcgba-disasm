INCLUDE "hardware.inc"
INCLUDE "data.inc"
INCLUDE "sound.inc"

; ---- buttons, as in hHeld and hNew
DEF KEY_A      EQU $01
DEF KEY_B      EQU $02
DEF KEY_SELECT EQU $04
DEF KEY_START  EQU $08
DEF KEY_RIGHT  EQU $10
DEF KEY_LEFT   EQU $20
DEF KEY_UP     EQU $40
DEF KEY_DOWN   EQU $80

; ---- actors: the Kongs and every object that is about. Positions are 24 bits: fraction, pixel (low, high)
DEF ACTOR_SIZE  EQU 32
DEF ACTOR_COUNT EQU 10          ; 0 leading Kong, 1 following Kong, 2-9 objects
RSRESET
DEF A_TYPE   RB 1               ; TYPE_*, 0 = free
DEF A_STATE  RB 1
DEF A_X      RB 3
DEF A_Y      RB 3               ; the feet
DEF A_VX     RW 1               ; speed in 1/256 pixels per frame
DEF A_VY     RW 1
DEF A_CLIP   RB 1               ; CLIP_*
DEF A_POS    RB 1               ; step of the clip
DEF A_TICK   RB 1               ; fraction of a step
DEF A_SPEED  RB 1               ; steps per frame in 1/256
DEF A_FRAME  RW 1               ; picture wanted
DEF A_SHOWN  RW 1               ; picture that is in video memory, $FFFF = none
DEF A_TILE   RB 1               ; first tile
DEF A_ATTR   RB 1               ; video memory bank as in the sprite attributes
DEF A_FLIP   RB 1               ; $20 = faces left
DEF A_OBJ    RB 1               ; number in the level's list, $FF = none
DEF A_LEFT   RW 1               ; walks between these two
DEF A_RIGHT  RW 1
DEF A_TIMER  RB 1
DEF A_EXTRA  RB 1               ; meaning depends on the type
DEF A_FLAGS  RB 1
DEF A_END    RB 1               ; 1 when a clip that plays once is over
    ASSERT _RS == ACTOR_SIZE

; ---- movement in 1/256 pixels: two thirds of the values in the GBA game
DEF MAX_FALL     EQU $580 * 2 / 3
DEF GRAVITY_HELD EQU 52 * 2 / 3     ; rising with A held
DEF GRAVITY      EQU 70 * 2 / 3
DEF BRAKE        EQU 50 * 2 / 3
DEF ROLL_SPEED   EQU 896 * 2 / 3
DEF ROLL_SLOW    EQU 128 * 2 / 3    ; without a direction
DEF ROLL_ACCEL   EQU 60 * 2 / 3
DEF ROLL_BRAKE   EQU 80 * 2 / 3
DEF ROLL_FLOAT   EQU 8              ; frames without falling after rolling off a ledge
DEF ROLL_FASTER  EQU $440 * 2 / 3   ; for a while after an enemy was hit
DEF BOUNCE       EQU $560 * 2 / 3
DEF DEAD_JUMP    EQU $300 * 2 / 3
DEF DEAD_GRAVITY EQU $28 * 2 / 3
DEF INVULNERABLE EQU 130
DEF FOLLOW_STEPS EQU 22             ; steps the partner is behind while the leader moves
DEF FOLLOW_NEAR  EQU 13             ; pixels, when he stands

; states of the leading Kong
RSRESET
DEF KONG_GROUND RB 1
DEF KONG_AIR    RB 1
DEF KONG_ROLL   RB 1
DEF KONG_CROUCH RB 1
DEF KONG_PICKUP RB 1
DEF KONG_THROW  RB 1
DEF KONG_SLAP   RB 1               ; both hands on the ground
DEF KONG_RIDE   RB 1               ; on Rambi
DEF KONG_LEAP   RB 1               ; on Rambi, in the air
DEF KONG_SHOT   RB 1               ; in a barrel that shoots, or on the way out of it
DEF KONG_LOST   RB 1               ; from here on nothing can happen to him
DEF KONG_WIN    RB 1
DEF KONG_FLY    RB 1               ; the partner on his way to the leader
DEF KONG_WALKS  RB 1               ; by himself, through a door
DEF KONG_SAD    RB 1               ; the bananas are gone, or a game is lost

DEF OUTCOME_LOST EQU 1
DEF OUTCOME_DONE EQU 2
DEF OUTCOME_ROOM EQU 3             ; into another room: wGoDoor

; what the converter writes down about a room
RSRESET
DEF ROOM_CAMERA_LEFT  RW 1         ; also the left edge of the room
DEF ROOM_CAMERA_RIGHT RW 1
DEF ROOM_RIGHT        RW 1
DEF ROOM_FIRST_COLUMN RW 1
DEF ROOM_LAST_COLUMN  RW 1         ; where the columns in video memory may start at most
DEF ROOM_COLOURS      RW 1
DEF ROOM_FIRST_OBJECT RB 1
DEF ROOM_OBJECTS      RB 1
DEF ROOM_FIRST_BANANA RB 1
DEF ROOM_BANANAS      RB 1
DEF ROOM_FIRST_SPOT   RB 1
DEF ROOM_SPOTS        RB 1
DEF ROOM_SONG         RB 1
DEF ROOM_SIZE         EQU 24

; a way into a room
RSRESET
DEF WAY_ROOM  RB 1
DEF WAY_GOAL  RB 1                 ; picture that is shown before, 0 = none
DEF WAY_X     RW 1
DEF WAY_Y     RB 1                 ; 0 = on the ground
DEF WAY_FLIP  RB 1
DEF WAY_MODE  RB 1                 ; COMES_*
DEF WAY_WAIT  RB 1                 ; frames of the run, or hidden before a shot
DEF WAY_VX    RW 1
DEF WAY_VY    RW 1
DEF WAY_LOCK  RB 1                 ; frames without steering
DEF WAY_FLOAT RB 1                 ; frames without falling
DEF WAY_SIZE  EQU 16

DEF DOOR_SPEED EQU $100 * 2 / 3
DEF UPLOAD_BUDGET EQU 88

; states of objects
DEF OBJ_NORMAL EQU 0
DEF OBJ_DEAD   EQU 1
DEF OBJ_HELD   EQU 2
DEF OBJ_THROWN EQU 3
DEF OBJ_POOF   EQU 4
DEF OBJ_HIT    EQU 5
DEF OBJ_RIDDEN EQU 6
DEF OBJ_POP    EQU 7                ; flies in a bow out of the ground
DEF OBJ_FLEES  EQU 8

; clip numbers within a Kong's set
DEF IDLE     EQU 0
DEF WALK     EQU 1
DEF RUN      EQU 2
DEF JUMP     EQU 3
DEF LAND     EQU 4
DEF ROLL     EQU 5
DEF CROUCH   EQU 6
DEF BALL     EQU 7
DEF DIE      EQU 8
DEF PICKUP   EQU 9
DEF CARRY    EQU 10
DEF CARRYWALK EQU 11
DEF THROW    EQU 12
DEF WIN      EQU 13
DEF SLAP     EQU 14
DEF RIDE     EQU 15
DEF RIDEWALK EQU 16
DEF RIDEJUMP EQU 17
DEF RIDECHARGE EQU 18
DEF LOSE     EQU 19

; Rambi
DEF RIDE_BRAKE   EQU 8 * 2 / 3
DEF RIDE_JUMP    EQU $480 * 2 / 3
DEF RIDE_HELD    EQU $2D * 2 / 3    ; gravity while A is held on the way up
DEF CHARGE_HOP   EQU $280 * 2 / 3
DEF CHARGE_HIT   EQU $400 * 2 / 3   ; the horn hit something
DEF CHARGE_TIME  EQU 26
DEF DISMOUNT     EQU $380 * 2 / 3
DEF RAMBI_FLEES  EQU $350 * 2 / 3
DEF THROWN_OFF   EQU 100            ; frames without harm

; things that come out of the ground
DEF POP_SPEED    EQU $60 * 2 / 3
DEF POP_JUMP     EQU $500 * 2 / 3
DEF POP_GRAVITY  EQU $3C * 2 / 3
DEF STRAW_FALL   EQU 120 * 2 / 3    ; pixels one has to fall onto it
DEF SLAP_FROM    EQU 12             ; pictures of the slap in which it works
DEF SLAP_TO      EQU 18

; the tire
DEF TIRE_LOW     EQU $300 * 2 / 3
DEF TIRE_HIGH    EQU $6C0 * 2 / 3

; hl = address of a field of the actor in bc
MACRO FIELD
    ld h, b
    ld a, c
    or \1
    ld l, a
ENDM

; select a ROM bank from the main program
MACRO USEBANK
    ld a, \1
    ldh [hBank], a
    ld [rROMB], a
ENDM

MACRO SOUND
    ld a, \1
    call Sfx_Play
ENDM

; places in the level

DEF BARREL_REACH EQU 18
DEF OBJECT_AWAY  EQU 0
DEF OBJECT_HERE  EQU 1
DEF OBJECT_USED  EQU 2
DEF OBJECT_LIFE  EQU 4              ; used up until the next life
DEF OBJECT_LEFT  EQU 3              ; went out of sight: comes back once its place is out of sight too

; Necky throws three nuts in turn: back, straight up and forward
DEF NECKY_CYCLE  EQU 169
DEF NECKY_SECOND EQU 40
DEF NECKY_THIRD  EQU 71
DEF NUT_SPEED    EQU $1C2 * 2 / 3
DEF NUT_JUMP     EQU $628 * 2 / 3
DEF NUT_GRAVITY  EQU $50 * 2 / 3
DEF NUT_BOUNCE   EQU $200 * 2 / 3

; barrels in flight
DEF BARREL_SPEED   EQU $800 * 2 / 3
DEF BARREL_BRAKE   EQU $3C * 2 / 3
DEF BARREL_ROLLS   EQU $260 * 2 / 3 ; the speed that stays
DEF BARREL_GRAVITY EQU $5A * 2 / 3

; where the leader rests on the screen
DEF CAMERA_RIGHT EQU 48             ; when he looks to the right
DEF CAMERA_LEFT  EQU 80
DEF CAMERA_FEET  EQU 103

; hl = address of a field, a is kept
MACRO FIELD_KEEP
    push af
    FIELD \1
    pop af
ENDM

; bc = address of a field of the actor in bc
MACRO FIELD_OF
    ld a, c
    or \1
    ld c, a
ENDM
