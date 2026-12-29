; The Kongs on Rambi, in barrels that shoot, on their way through doors, and with both hands on the ground
INCLUDE "common.inc"

DEF LEADER EQUS "wActors"
DEF PARTNER EQUS "wActors + ACTOR_SIZE"

SECTION "rides", ROM0

; ---- into a room: PlaceKongs has put both where the way says

ComeIn::
    ld bc, LEADER
    ld a, [wWay + WAY_MODE]
    cp COMES_STAND
    ret z
    ld de, wWay + WAY_VX
    FIELD A_VX
    REPT 4
        ld a, [de]
        inc de
        ld [hl+], a
    ENDR
    ld a, [wWay + WAY_MODE]
    cp COMES_SHOT
    jr z, .shot
    ; he runs in from the side
    FIELD A_STATE
    ld [hl], KONG_WALKS
    FIELD A_TIMER
    ld a, [wWay + WAY_WAIT]
    ld [hl], a
    ld a, RUN
    jr WalkingClip
.shot
    ld a, [de]
    inc de
    ld [wShotLock], a
    ld a, [de]
    ld [wShotFloat], a
    ld a, [wWay + WAY_WAIT]
; bc = leader, a = frames in hiding: he is in a barrel that shoots. Speed, wShotLock and wShotFloat are set
InBarrel::
    ld [wShotWait], a
    ld a, 1
    ld [wHidden], a
    FIELD A_STATE
    ld [hl], KONG_SHOT
    FIELD A_Y + 1
    ld a, [hl]
    ld [wFallTop], a
    ld a, [wRiding]
    or a
    ld a, BALL
    jp z, KongClipAgain
    ld a, RIDEJUMP
    jp KongClipAgain

; a = WALK or RUN: on his own feet or on Rambi's
WalkingClip:
    ld e, a
    ld a, [wRiding]
    or a
    ld a, e
    jr z, .set
    ld a, RIDEWALK
.set
    call KongClip
    FIELD A_SPEED
    ld [hl], 80
    ret

Shot::
    ld hl, wShotWait
    ld a, [hl]
    or a
    jr z, .flies
    dec [hl]
    ret nz
    xor a
    ld [wHidden], a
    ld [wTrail], a
    SOUND SFX_THROW
    ret
.flies
    call MoveAlong
    ld hl, wShotFloat
    ld a, [hl]
    or a
    jr z, .falls
    dec [hl]
    jr .up
.falls
    ld a, GRAVITY
    call Fall
.up
    call MoveY
    call Ceiling
    ld hl, wShotLock
    ld a, [hl]
    or a
    jr z, .free
    dec [hl]
    jp Landing
.free
    ; from now on he can steer
    ldh a, [hHeld]
    and KEY_LEFT | KEY_RIGHT
    jp z, Landing
    ld a, [wRiding]
    or a
    ld e, KONG_AIR
    jr z, .state
    ld e, KONG_LEAP
.state
    FIELD A_STATE
    ld [hl], e
    jp Landing

; ---- doors

; a = DOOR_*, wTarget = where it is: the leader walks into it
EnterDoor::
    ld [wGoDoor], a
    ld bc, LEADER
    cp DOOR_DONE
    ld e, 64
    jr nz, .time
    ld a, SONG_DONE
    call Music_Play
    ld e, 150
.time
    FIELD A_TIMER
    ld [hl], e
    ld a, 1
    ld [wLeaves], a
    call EmptyHands
    jr z, .no_barrel
    push bc
    call SlotAddress
    ld b, h
    ld c, l
    call DropBarrel
    pop bc
.no_barrel
    ; to the left or to the right?
    ld hl, wTarget
    ld de, wCurtainX
    ld a, [hl+]
    ld [de], a
    inc de
    ld a, [hl]
    ld [de], a
    FIELD A_X + 1
    ld a, [wTarget]
    sub [hl]
    inc l
    ld a, [wTarget + 1]
    sbc [hl]
    ld de, DOOR_SPEED
    ld a, 1
    ld l, 0
    jr nc, .right
    ld de, -DOOR_SPEED
    ld a, 2
    ld l, $20
.right
    ld [wCurtain], a
    ld a, l
    push af
    FIELD A_FLIP
    pop af
    ld [hl], a
    FIELD A_VX
    ld a, e
    ld [hl+], a
    ld a, d
    ld [hl+], a
    FIELD A_STATE
    ld [hl], KONG_WALKS
    ld a, WALK
    jp WalkingClip

Walks::
    FIELD A_TIMER
    dec [hl]
    ld a, [wLeaves]
    or a
    jr nz, .leaves
    FIELD A_TIMER
    ld a, [hl]
    or a
    jp nz, MoveX
    ; he has come in
    ld a, [wWay + WAY_MODE]
    cp COMES_SAD
    jr z, .sad
    ld a, [wRiding]
    or a
    jp z, StartFall
    FIELD A_VY
    xor a
    ld [hl+], a
    ld [hl], a
    FIELD A_STATE
    ld [hl], KONG_LEAP
    ret
.sad
    ld a, DOOR_FROM_HOARD
    ld [wGoDoor], a
    ld e, 250
    ld a, KONG_SAD
    jp EndGame
.leaves
    FIELD A_TIMER
    ld a, [hl]
    or a
    jp nz, MoveX                        ; the curtain hides him bit by bit
    ld a, 1
    ld [wHidden], a
    ld a, [wGoDoor]
    cp DOOR_DONE
    ld a, OUTCOME_DONE
    jr z, .outcome
    ; Rambi comes along into the cave and back, but not into the other rooms
    ld hl, wRideOn
    ld [hl], 0
    ld a, [wGoDoor]
    cp DOOR_CAVE
    jr z, .rambi
    cp DOOR_FROM_CAVE
    jr nz, .room
    ld a, [wWalls]                  ; the way back breaks through the wall above
    or 4
    ld [wWalls], a
.rambi
    ld a, [wRiding]
    ld [hl], a
.room
    ld a, OUTCOME_ROOM
.outcome
    ld [wOutcome], a
    ret

; ---- both hands on the ground: only Donkey Kong can do that

StartSlap::
    FIELD A_VX
    xor a
    ld [hl+], a
    ld [hl], a
    FIELD A_STATE
    ld [hl], KONG_SLAP
    FIELD A_TIMER
    ld [hl], 1
    ld a, SLAP
    jp KongClipAgain

Slap::
    call Stand
    jp nc, StartFall
    FIELD A_POS
    ld a, [hl]
    cp SLAP_FROM
    jr c, .early
    FIELD A_TIMER
    ld a, [hl]
    or a
    jr z, .early
    ld [hl], 0
    ld a, 20
    ld [wShake], a
    SOUND SFX_STOMP
.early
    FIELD A_END
    ld a, [hl]
    or a
    ret z
    FIELD A_STATE
    ld [hl], KONG_GROUND
    ret

; ---- on Rambi

; a = slot of the Rambi, who takes the leader on his back
Mount::
    ld [wRiding], a
    push bc
    call SlotAddress
    ld b, h
    ld c, l
    FIELD A_STATE
    ld [hl], OBJ_RIDDEN
    FIELD A_X
    ld de, LEADER + A_X
    REPT 6
        ld a, [hl+]
        ld [de], a
        inc e
    ENDR
    xor a
    REPT 4                          ; no speed
        ld [de], a
        inc e
    ENDR
    ld [wCharge], a
    ld bc, LEADER
    FIELD A_STATE
    ld [hl], KONG_RIDE
    ld a, RIDE
    call KongClipAgain
    SOUND SFX_LETTER
    pop bc
    ret

Ride::
    ldh a, [hNew]
    bit 2, a                        ; SELECT
    jp nz, Dismount
    bit 0, a                        ; A
    jr nz, .jump
    bit 1, a                        ; B
    jr nz, .charge
    call Steer
    call MoveAlong
    call Stand
    jr c, .picture
    FIELD A_Y + 1
    ld a, [hl]
    ld [wFallTop], a
    ld de, 0
    ld a, RIDEJUMP
    jr RambiUp
.jump
    SOUND SFX_JUMP
    ld de, -RIDE_JUMP
    ld a, RIDEJUMP
    jr RambiUp
.charge
    call Charge
    ld de, -CHARGE_HOP
    ld a, RIDECHARGE
    jr RambiUp
.picture
    ld hl, wCharge
    ld a, [hl]
    or a
    jr z, .no_charge
    dec [hl]
    ret
.no_charge
    call Speed
    ld a, h
    or l
    ld a, RIDE
    jp z, KongClip
    push hl
    ld a, RIDEWALK
    call KongClip
    pop hl
    ; 3/16 of the speed
    ld d, h
    ld e, l
    add hl, hl
    add hl, de
    REPT 4
        srl h
        rr l
    ENDR
    ld e, l
    FIELD A_SPEED
    ld [hl], e
    ret

Charge:
    ld a, CHARGE_TIME
    ld [wCharge], a
    SOUND SFX_ROLL
    ret

; bc = leader on Rambi, de = speed, a = clip: up they go
RambiUp::
    push af
    FIELD A_VY
    ld a, e
    ld [hl+], a
    ld [hl], d
    FIELD A_STATE
    ld [hl], KONG_LEAP
    pop af
    jp KongClipAgain

Leap::
    ldh a, [hNew]
    bit 2, a
    jr nz, Dismount
    bit 1, a
    jr z, .no_charge
    call Charge
    ld a, RIDECHARGE
    call KongClipAgain
.no_charge
    ld hl, wCharge
    ld a, [hl]
    cp 2                            ; it lasts until he is down
    jr c, .steer
    dec [hl]
.steer
    call Steer
    call MoveAlong
    FIELD A_VY + 1
    bit 7, [hl]
    ld a, GRAVITY
    jr z, .fall
    ldh a, [hHeld]
    and KEY_A
    ld a, GRAVITY
    jr z, .fall
    ld a, RIDE_HELD
.fall
    call Fall
    call MoveY
    call Ceiling
    jp Landing

; the leader jumps off, Rambi stays
Dismount:
    call LeaveRambi
    ld bc, LEADER
OffHeGoes:
    ld a, 1
    ld [wNoMount], a
    xor a
    ld [wTrail], a
    ld de, -DISMOUNT
    FIELD A_VY
    ld a, e
    ld [hl+], a
    ld [hl], d
    FIELD A_STATE
    ld [hl], KONG_AIR
    SOUND SFX_JUMP
    ld a, JUMP
    jp KongClipAgain

; -> bc = Rambi, who stands by himself now; zero flag if there is none
LeaveRambi:
    ld hl, wRiding
    ld a, [hl]
    ld [hl], 0
    or a
    ret z
    call SlotAddress
    ld b, h
    ld c, l
    FIELD A_STATE
    ld [hl], OBJ_NORMAL
    ld a, CLIP_RAMBI_IDLE
    call SetClip
    or 1
    ret

; an enemy hits them: nobody is lost, but Rambi runs away
ThrownOff::
    SOUND SFX_HURT
    call LeaveRambi
    FIELD A_STATE
    ld [hl], OBJ_HIT
    FIELD A_TIMER
    ld [hl], 30
    ld a, CLIP_RAMBI_HURT
    call SetClip
    ld a, THROWN_OFF
    ld [wBlink], a
    ld bc, LEADER
    jr OffHeGoes

; into a pit with him
LoseRambi::
    call LeaveRambi
    ret z
    xor a
    ld [bc], a
    ld bc, LEADER
    ret

; after a change of rooms: Rambi came along
MountAgain::
    ld hl, wRideOn
    ld a, [hl]
    ld [hl], 0
    or a
    ret z
    ld a, 2
    ld [wRiding], a
    ld bc, wActors + 2 * ACTOR_SIZE
    call NewRambi
    FIELD A_STATE
    ld [hl], OBJ_RIDDEN
    ld bc, LEADER
    FIELD A_STATE
    ld [hl], KONG_RIDE
    ld a, RIDE
    jp KongClipAgain

; the partner sits behind the leader. bc = partner
RideBehind::
    ld de, LEADER + A_X
    FIELD A_X
    REPT 6
        ld a, [de]
        inc e
        ld [hl+], a
    ENDR
    ld a, [LEADER + A_FLIP]
    ld e, a
    FIELD A_FLIP
    ld [hl], e
    ld a, [LEADER + A_CLIP]
    cp KONG_CLIPS
    jr c, .dk
    sub KONG_CLIPS
.dk
    call PartnerClip
    ld a, [LEADER + A_SPEED]
    ld e, a
    FIELD A_SPEED
    ld [hl], e
    ret

; ---- Rambi himself, bc = his actor

Rambi::
    call Animate
    FIELD A_STATE
    ld a, [hl]
    cp OBJ_RIDDEN
    jr z, .ridden
    cp OBJ_HIT
    jp z, .startled
    cp OBJ_FLEES
    jp z, .flees
    ; he waits. Far away from the Kongs he goes back into his crate, so that somebody else can have his place
    FIELD A_X + 1
    ld a, [LEADER + A_X + 1]
    sub [hl]
    inc hl
    ld a, [LEADER + A_X + 2]
    sbc [hl]
    inc a                           ; $FE to $01: up to 512 pixels
    inc a
    cp 4
    jr nc, .back
    call Stand
    call nc, Drop
    ; somebody who comes down on him gets on his back
    ld a, [wNoMount]
    ld hl, wHeld
    or [hl]
    ld hl, wRiding
    or [hl]
    ret nz
    ld a, [LEADER + A_STATE]
    cp KONG_AIR
    ret nz
    ld a, [LEADER + A_VY + 1]
    bit 7, a
    ret nz
    ld d, 14
    ld e, 17
    call TouchLeader
    ret nc
    call SlotNumber
    jp Mount

.back
    xor a
    ld [bc], a
    ld hl, wObjectFlags
    ld e, OBJECT_COUNT
.flag
    ld a, [hl]
    cp OBJECT_LIFE
    jr nz, .other
    ld [hl], OBJECT_AWAY
.other
    inc hl
    dec e
    jr nz, .flag
    ret

.ridden
    ld de, LEADER + A_X
    FIELD A_X
    REPT 6
        ld a, [de]
        inc e
        ld [hl+], a
    ENDR
    ld a, [LEADER + A_FLIP]
    ld e, a
    FIELD A_FLIP
    ld [hl], e
    ld a, [LEADER + A_CLIP]
    cp KONG_CLIPS
    jr c, .dk
    sub KONG_CLIPS
.dk
    cp RIDE
    ld e, CLIP_RAMBI_IDLE
    jr z, .set
    cp RIDEJUMP
    ld e, CLIP_RAMBI_JUMP
    jr z, .set
    cp RIDECHARGE
    ld e, CLIP_RAMBI_CHARGE
    jr z, .set
    ld a, CLIP_RAMBI_WALK
    call SetClip
    ; his legs are faster than the Kong moves on his back
    ld a, [LEADER + A_SPEED]
    ld e, a
    add a
    jr c, .most
    add 24
    jr nc, .legs
.most
    ld a, 200
.legs
    ld e, a
    FIELD A_SPEED
    ld [hl], e
    ret
.set
    ld a, e
    jp SetClip

.startled
    call Stand
    call nc, Drop
    FIELD A_TIMER
    dec [hl]
    ret nz
    FIELD A_STATE
    ld [hl], OBJ_FLEES
    ld a, CLIP_RAMBI_WALK
    call SetClip
    FIELD A_SPEED
    ld [hl], 200
    ret
.flees
    FIELD A_FLIP
    ld a, [hl]
    or a
    ld de, RAMBI_FLEES
    jr z, .right
    ld de, -RAMBI_FLEES
.right
    FIELD A_VX
    ld a, 20
    call Approach
    call MoveX                      ; nothing stops him
    call Stand
    call nc, Drop
    FIELD A_X + 1
    ld a, [hl+]
    ld e, a
    ld d, [hl]
    ld hl, 48
    call InView
    ret c
    xor a
    ld [bc], a
    ret

SECTION "ride variables", WRAM0
wRideOn::       db                  ; Rambi goes along into the next room
