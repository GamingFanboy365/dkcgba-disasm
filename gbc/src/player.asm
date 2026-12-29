; The two Kongs: the one the player steers and the one that follows
INCLUDE "common.inc"

DEF LEADER EQUS "wActors"
DEF PARTNER EQUS "wActors + ACTOR_SIZE"

SECTION "kongs", ROM0

; a = index, followed by a table of addresses: go to one of them. Changes hl, de
JumpTable::
    pop hl
    add a
    ld e, a
    ld d, 0
    add hl, de
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    jp hl

; how the Kongs move, in 1/256 pixels per frame: walking (speed, gain per frame, gain when turning), running, jump
KongMoves:
    dw 384 * 2 / 3
    db 30 * 2 / 3, 90 * 2 / 3
    dw 608 * 2 / 3
    db 40 * 2 / 3, 255 * 2 / 3
    dw -(1280 * 2 / 3)
    ds 6
    dw 400 * 2 / 3
    db 33 * 2 / 3, 93 * 2 / 3
    dw 656 * 2 / 3
    db 45 * 2 / 3, 255 * 2 / 3
    dw -(1360 * 2 / 3)
    ds 6
    ; on Rambi
    dw 384 * 2 / 3
    db 30 * 2 / 3, 60 * 2 / 3
    dw 608 * 2 / 3
    db 40 * 2 / 3, 80 * 2 / 3
    dw -RIDE_JUMP
    ds 6

; a = offset in the table -> hl. Changes de
KongMove::
    ld e, a
    ld a, [wRiding]
    or a
    ld a, 2
    jr nz, .row
    ld a, [wLeadKong]
.row
    swap a
    add e
    ld e, a
    ld d, 0
    ld hl, KongMoves
    add hl, de
    ret

; a = IDLE...: the leading Kong's clip, unless it runs already
KongClip::
    call KongClipNumber
    jp SetClip
KongClipNumber::
    ld e, a
    ld a, [wLeadKong]
    or a
    ld a, e
    ret z
    add KONG_CLIPS
    ret
KongClipAgain::
    call KongClipNumber
    jp StartClip

; ---- a new life

PlaceKongs::
    ld hl, wActors
    ld bc, ACTOR_COUNT * ACTOR_SIZE
    call ClearMemory
    ld hl, wHeld
    ld bc, wPlayerEnd - wHeld
    call ClearMemory
    ld hl, wReel
    ld bc, wReelsEnd - wReel
    call ClearMemory
    ; objects that were about come back; what was used up stays away
    ld hl, wObjectFlags
    ld c, OBJECT_COUNT
.object
    ld a, [hl]
    cp OBJECT_HERE
    jr z, .away
    cp OBJECT_LEFT
    jr nz, .next
.away
    ld [hl], OBJECT_AWAY
.next
    inc hl
    dec c
    jr nz, .object

    ld bc, LEADER
    FIELD A_TYPE
    ld [hl], TYPE_KONG
    FIELD A_FLIP
    ld a, [wWay + WAY_FLIP]
    ld [hl], a
    FIELD A_X + 1
    ld a, [wWay + WAY_X]
    ld e, a
    ld [hl+], a
    ld a, [wWay + WAY_X + 1]
    ld d, a
    ld [hl], a
    ld a, [wWay + WAY_Y]
    or a
    jr nz, .height
    call GroundAt
    call HighestGround
.height
    ld e, a
    FIELD A_Y + 1
    ld [hl], e
    call Unload
    FIELD A_Y + 1
    ld a, [hl]
    ld [wTakeOff], a
    ld a, IDLE
    call KongClipAgain
    ld a, [wPartner]
    or a
    call nz, JoinPartner
    call MountAgain
    jp ComeIn
; the other Kong appears where the leader is, or where bc says
JoinPartner::
    ld a, 1
    ld [wPartner], a
    ld hl, LEADER
    ld de, PARTNER
    ld c, ACTOR_SIZE
.copy
    ld a, [hl+]
    ld [de], a
    inc e
    dec c
    jr nz, .copy
    ld bc, PARTNER
    FIELD A_TILE
    ld [hl], 32
    FIELD A_STATE
    ld [hl], KONG_GROUND
    call Unload
    xor a
    ld [wTrail], a
    ld a, IDLE
    jp PartnerClip

; bc = actor: its picture has to be loaded again
Unload::
    FIELD A_SHOWN
    ld a, $FF
    ld [hl+], a
    ld [hl], a
    ret

; hl = three heights -> a = the highest place
HighestGround:
    ld d, 255
    ld e, 3
.look
    ld a, [hl+]
    cp d
    jr nc, .lower
    ld d, a
.lower
    dec e
    jr nz, .look
    ld a, d
    ret

; ---- the leader

UpdateLeader::
    ld bc, LEADER
    ld hl, wBlink
    ld a, [hl]
    or a
    jr z, .seen
    dec [hl]
.seen
    ; remember where the feet were
    FIELD A_Y + 1
    ld a, [hl+]
    ld e, a
    ld a, [hl]
    or a
    jr z, .inside
    ld e, 0
.inside
    ld a, e
    ld [wOldY], a
    xor a
    ld [wLanded], a
    ; deep down?
    FIELD A_Y + 1
    ld a, [hl+]
    ld e, a
    ld a, [hl]
    cp 1
    jr nz, .safe
    FIELD A_STATE
    ld a, [hl]
    cp KONG_LOST
    jr z, .safe
    xor a
    ld [wPartner], a                ; both are gone
    ld [wActors + ACTOR_SIZE + A_TYPE], a
    call EmptyHands
    call LoseRambi
    call LoseLife
.safe
    call Animate
    call .moves
; nobody gets out of the room at the sides, except through a door
KeepInside:
    FIELD A_STATE
    ld a, [hl]
    cp KONG_WALKS
    ret z
    ld hl, wRoom + ROOM_CAMERA_LEFT
    ld a, [hl+]
    ld d, [hl]
    add 9
    ld e, a
    jr nc, .left
    inc d
.left
    call .compare
    jr c, .stop
    ld hl, wRoom + ROOM_RIGHT
    ld a, [hl+]
    ld d, [hl]
    sub 7
    ld e, a
    jr nc, .right
    dec d
.right
    call .compare
    ret c
.stop
    FIELD A_X
    xor a
    ld [hl+], a
    ld a, e
    ld [hl+], a
    ld [hl], d
    FIELD A_VX
    xor a
    ld [hl+], a
    ld [hl], a
    ret
; carry set if he is to the left of de
.compare
    FIELD A_X + 1
    ld a, [hl+]
    sub e
    ld a, [hl]
    sbc d
    ret
UpdateLeader.moves
    FIELD A_STATE
    ld a, [hl]
    call JumpTable
    dw OnGround, Air, Roll, Crouch, PickUp, Throw, Slap, Ride, Leap, Shot, Lost, Won, Lost, Walks, Won

OnGround:
    ldh a, [hNew]
    bit 0, a                        ; A
    jp nz, StartJump
    bit 2, a                        ; SELECT
    call nz, SwapKongs
    ldh a, [hHeld]
    bit 1, a                        ; B
    jr z, .no_b
    call FindBarrel
    jp c, StartPickUp
    ld a, [wHeld]
    or a
    jr nz, .no_b
    ldh a, [hNew]
    bit 1, a
    jr z, .no_b
    ldh a, [hHeld]
    bit 7, a
    jp z, StartRoll
    ld a, [wLeadKong]
    or a
    jp z, StartSlap
    jp StartRoll
.no_b
    ; a barrel is carried while B is held
    ld a, [wHeld]
    or a
    jr z, .free
    ldh a, [hHeld]
    bit 1, a
    jp z, StartThrow
    jr .walk
.free
    ldh a, [hHeld]
    bit 7, a                        ; down
    jr z, .walk
    and KEY_LEFT | KEY_RIGHT
    jr nz, .walk
    FIELD A_STATE
    ld [hl], KONG_CROUCH
    ld a, CROUCH
    jp KongClip
.walk
    call Steer
    call MoveAlong
    call Stand
    jp nc, StartFall
; the picture that goes with the speed
WalkClip:
    call Speed                      ; -> hl
    ld a, h
    or l
    jr nz, .moving
    ld a, [wHeld]
    or a
    ld a, CARRY
    jr nz, .set
    ; let the landing play to its end
    call IsLanding
    ret c
    ld a, IDLE
.set
    jp KongClip
.moving
    push hl
    ld a, [wHeld]
    or a
    ld a, CARRYWALK
    jr nz, .walk
    ld a, h
    cp 1
    jr c, .slow
    ld a, l
    cp 24
    jr c, .slow
    ld a, RUN
    call KongClip
    pop hl
    ; 3/8 of the speed
    ld d, h
    ld e, l
    add hl, hl
    add hl, de
    jr .eighth
.slow
    ld a, WALK
.walk
    call KongClip
    pop hl
    ; 7/16
    ld d, h
    ld e, l
    add hl, hl
    add hl, hl
    add hl, hl
    ld a, l
    sub e
    ld l, a
    ld a, h
    sbc d
    ld h, a
    srl h
    rr l
.eighth
    REPT 3
        srl h
        rr l
    ENDR
    ld a, l
    cp 24
    jr nc, .set_speed
    ld a, 24
.set_speed
    ld e, a
    FIELD A_SPEED
    ld [hl], e
    ret

IsLanding:
    ld a, LAND
    call KongClipNumber
    ld e, a
    FIELD A_CLIP
    ld a, [hl]
    cp e
    jr nz, .no
    FIELD A_END
    ld a, [hl]
    cp 1
    ret                             ; carry while it plays
.no
    and a
    ret

; hl = how fast the Kong is, without the direction
Speed::
    FIELD A_VX
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    bit 7, h
    ret z
    xor a
    sub l
    ld l, a
    ld a, 0
    sbc h
    ld h, a
    ret

; change the speed as the buttons say
Steer::
    ldh a, [hHeld]
    and KEY_LEFT | KEY_RIGHT
    jr z, .none
    cp KEY_LEFT | KEY_RIGHT
    jr z, .none
    ldh a, [hHeld]
    and KEY_B
    jr z, .slow
    ld a, 4
    jr .speed
.slow
    xor a
.speed
    call KongMove
    ld a, [hl+]
    ld e, a
    ld a, [hl+]
    ld d, a
    ld a, [hl+]
    ld [wGain], a
    ld a, [hl]
    ld [wTurn], a
    ldh a, [hHeld]
    and KEY_LEFT
    push af
    FIELD A_FLIP
    pop af
    ld [hl], a                      ; KEY_LEFT is $20, the same as the flip bit
    jr z, .right
    xor a
    sub e
    ld e, a
    ld a, 0
    sbc d
    ld d, a
.right
    FIELD A_VX
    ld a, [hl+]
    or [hl]
    jr z, .same
    ld a, [hl]
    xor d
    bit 7, a
    jr z, .same
    ld a, [wTurn]
    jr .go
.same
    ld a, [wGain]
.go
    push af
    FIELD A_VX
    pop af
    jp Approach
.none
    ld a, [wRiding]
    or a
    ld e, BRAKE
    jr z, .brake
    ld e, RIDE_BRAKE
.brake
    ld d, e
    FIELD A_VX
    ld a, d
    ld de, 0
    jp Approach

; go sideways -> carry set if a wall or the end of the level stopped it
MoveAlong::
    FIELD A_VX
    ld a, [hl+]
    or [hl]
    ret z
    bit 7, [hl]
    ld de, 6
    jr z, .right
    ld de, -6
    FIELD A_X + 2
    ld a, [hl-]
    or a
    jr nz, .right
    ld a, [hl]
    cp 10
    jr c, .stop
.right
    call WallAhead
    jr c, .stop
    call MoveX
    and a
    ret
.stop
    FIELD A_VX
    xor a
    ld [hl+], a
    ld [hl], a
    scf
    ret

; keep the feet on the ground -> carry clear if there is none
Stand::
    call GroundNear
    ret nc
    ld e, a
    FIELD A_Y
    xor a
    ld [hl+], a
    ld [hl], e
    scf
    ret

StartFall::
    FIELD A_Y + 1
    ld a, [hl]
    ld [wFallTop], a
    FIELD A_VY
    xor a
    ld [hl+], a
    ld [hl], a
    FIELD A_STATE
    ld [hl], KONG_AIR
    ld a, [wHeld]
    or a
    ld a, CARRY
    jp nz, KongClip
    ld a, JUMP
    jp KongClipAgain

StartJump::
    ld a, 8
    call KongMove
    ld a, [hl+]
    ld e, a
    ld d, [hl]
    FIELD A_VY
    ld a, e
    ld [hl+], a
    ld [hl], d
    FIELD A_STATE
    ld [hl], KONG_AIR
    xor a
    ld [wJumpWanted], a
    SOUND SFX_JUMP
    ld a, [wHeld]
    or a
    ld a, CARRY
    jp nz, KongClip
    ld a, JUMP
    jp KongClipAgain

Air:
    ld a, [wHeld]
    or a
    jr z, .free
    ldh a, [hHeld]
    bit 1, a
    jr nz, .free
    ; throw it, the arms go on without a barrel
    call LetGo
    ld a, THROW
    call KongClipAgain
.free
    call Steer
    call MoveAlong
    ldh a, [hNew]
    and KEY_A
    jr z, .no_jump
    ld a, 8
    ld [wJumpWanted], a
.no_jump
    ld hl, wJumpWanted
    ld a, [hl]
    or a
    jr z, .fall
    dec [hl]
.fall
    FIELD A_VY + 1
    bit 7, [hl]
    ld a, GRAVITY
    jr z, .heavy
    ldh a, [hHeld]
    and KEY_A
    ld a, GRAVITY
    jr z, .heavy
    ld a, GRAVITY_HELD
.heavy
    call Fall
    call MoveY
    call Ceiling
; bc = a Kong: does he land? -> continues in the ground state
Landing::
    FIELD A_VY + 1
    bit 7, [hl]
    ret nz
    call GroundPassed
    ret nc
    ld e, a
    FIELD A_Y
    xor a
    ld [hl+], a
    ld [hl], e
    ; how far he fell
    ld a, [wFallTop]
    ld d, a
    ld a, e
    sub d
    jr nc, .fell
    xor a
.fell
    ld [wLanded], a
    FIELD A_VY
    xor a
    ld [hl+], a
    ld [hl], a
    ld [wNoMount], a
    ld a, [wRiding]
    or a
    ld a, KONG_RIDE
    jr nz, .on_rambi
    FIELD A_STATE
    ld [hl], KONG_GROUND
    ld a, [wJumpWanted]
    or a
    jp nz, StartJump
    ld a, [wHeld]
    or a
    ld a, CARRY
    jp nz, KongClip
    ld a, LAND
    jp KongClipAgain
.on_rambi
    ld e, a
    FIELD A_STATE
    ld [hl], e
    ret

; the head hits the ceiling; also remembers the highest place of the flight
Ceiling::
    FIELD A_VY + 1
    bit 7, [hl]
    ret z
    FIELD A_Y + 2
    ld a, [hl-]
    or a
    ld a, 0
    jr nz, .top
    ld a, [hl]
.top
    ld [wFallTop], a
    push hl
    FIELD A_X + 1
    ld a, [hl+]
    ld e, a
    ld d, [hl]
    call GroundAt
    inc hl
    inc hl
    inc hl
    ld a, [hl]
    pop hl
    or a
    ret z
    add 18
    cp [hl]
    ret c
    ld [hl], a
    FIELD A_VY
    xor a
    ld [hl+], a
    ld [hl], a
    ret

; ---- rolling

StartRoll:
    FIELD A_STATE
    ld [hl], KONG_ROLL
    ld a, ROLL_FLOAT
    ld [wFloat], a
    xor a
    ld [wRollEnd], a
    ld [wRollBoost], a
    SOUND SFX_ROLL
    ld a, ROLL
    jp KongClipAgain

; an enemy was hit: the roll starts over
RollOn::
    push bc
    ld bc, LEADER
    ld a, ROLL
    call KongClipAgain
    ld a, 18
    ld [wRollBoost], a
    ld a, 4
    ld [wFloat], a
    pop bc
    ret

Roll:
    ldh a, [hNew]
    bit 0, a
    jp nz, StartJump
    ldh a, [hHeld]
    bit 1, a
    jr nz, .held
    ld hl, wRollBoost
    ld a, [hl]
    or a
    jr z, .normal
    dec [hl]
.normal
    ld hl, wRollEnd
    inc [hl]
    ld a, [hl]
    cp 4
    jr nc, .over
    ld de, 0
    FIELD A_VX
    ld a, ROLL_BRAKE
    call Approach
    jr .move
.held
    call FindBarrel
    jp c, StartPickUp
    ld de, ROLL_FASTER
    ld hl, wRollBoost
    ld a, [hl]
    or a
    jr z, .no_boost
    dec [hl]
    jr .fast
.no_boost
    ldh a, [hHeld]
    and KEY_LEFT | KEY_RIGHT
    ld de, ROLL_SPEED
    jr nz, .fast
    ld de, ROLL_SLOW
.fast
    FIELD A_FLIP
    bit 5, [hl]
    jr z, .right
    xor a
    sub e
    ld e, a
    ld a, 0
    sbc d
    ld d, a
.right
    FIELD A_VX
    ld a, ROLL_ACCEL
    call Approach
.move
    call MoveAlong
    call Stand
    jr c, .on_ground
    ld hl, wFloat
    ld a, [hl]
    or a
    jp z, StartFall
    dec [hl]
    jr .ends
.on_ground
    ld a, ROLL_FLOAT
    ld [wFloat], a
.ends
    FIELD A_END
    ld a, [hl]
    or a
    ret z
.over
    FIELD A_STATE
    ld [hl], KONG_GROUND
    ret

; ---- crouching

Crouch:
    ldh a, [hNew]
    bit 0, a
    jp nz, StartJump
    ldh a, [hHeld]
    bit 1, a
    jr z, .no_b
    call FindBarrel
    jp c, StartPickUp
    ldh a, [hNew]
    bit 1, a
    jr z, .no_b
    ld a, [wLeadKong]
    or a
    jp z, StartSlap
.no_b
    ld de, 0
    FIELD A_VX
    ld a, BRAKE
    call Approach
    call MoveAlong
    call Stand
    jp nc, StartFall
    ldh a, [hHeld]
    bit 7, a
    ret nz
    FIELD A_STATE
    ld [hl], KONG_GROUND
    ld a, IDLE
    jp KongClip

; ---- barrels in hand

StartPickUp:
    ld [wHeld], a
    call SlotAddress
    ld de, A_STATE
    add hl, de
    ld [hl], OBJ_HELD
    FIELD A_VX
    xor a
    ld [hl+], a
    ld [hl], a
    FIELD A_STATE
    ld [hl], KONG_PICKUP
    ld a, PICKUP
    jp KongClipAgain

PickUp:
    call Stand
    FIELD A_END
    ld a, [hl]
    or a
    ret z
    FIELD A_STATE
    ld [hl], KONG_GROUND
    ld a, CARRY
    jp KongClip

StartThrow:
    ldh a, [hHeld]
    bit 7, a                        ; down: only put it in front of him
    jp nz, PutDown
    FIELD A_STATE
    ld [hl], KONG_THROW
    ; the frame in which the barrel leaves the hands
    ld a, [wLeadKong]
    or a
    ld e, 24
    jr z, .dk
    ld e, 15
.dk
    FIELD A_TIMER
    ld [hl], e
    ld a, THROW
    jp KongClipAgain

Throw:
    ld de, 0
    FIELD A_VX
    ld a, BRAKE
    call Approach
    call MoveAlong
    call Stand
    jr c, .standing
    call LetGo
    jp StartFall
.standing
    FIELD A_TIMER
    ld a, [hl]
    or a
    jr z, .thrown
    dec [hl]
    call z, LetGo
.thrown
    FIELD A_END
    ld a, [hl]
    or a
    jr nz, .over
    ; once the barrel is away the Kong may walk on
    FIELD A_TIMER
    ld a, [hl]
    or a
    ret nz
    ldh a, [hHeld]
    and KEY_LEFT | KEY_RIGHT
    jr nz, .over
    ldh a, [hNew]
    bit 0, a
    ret z
    jp StartJump
.over
    FIELD A_STATE
    ld [hl], KONG_GROUND
    ret

; the barrel leaves the hands: a throw
LetGo:
    call EmptyHands
    ret z
    ld [wThrown], a
    call SlotAddress
    push bc
    FIELD_OF A_FLIP
    ld a, [bc]
    ld de, BARREL_SPEED
    or a
    jr z, .right
    ld de, -BARREL_SPEED
.right
    ld b, h
    ld c, l
    FIELD A_STATE
    ld [hl], OBJ_THROWN
    FIELD A_VX
    ld a, e
    ld [hl+], a
    ld a, d
    ld [hl+], a
    xor a
    ld [hl+], a                     ; A_VY
    ld [hl], a
    FIELD A_TIMER
    ld [hl], a
    call RollClip
    SOUND SFX_THROW
    pop bc
    ret

; -> a = slot of the barrel that was held, zero flag if there was none
EmptyHands::
    ld hl, wHeld
    ld a, [hl]
    ld [hl], 0
    or a
    ret

PutDown:
    call EmptyHands
    call SlotAddress
    push bc
    push hl
    FIELD A_Y + 1
    ld a, [hl]
    pop bc
    push af
    FIELD A_STATE
    ld [hl], OBJ_NORMAL
    FIELD A_Y + 1
    pop af
    ld [hl], a
    pop bc
    ld a, CROUCH
    jp KongClip

; a = slot -> hl = the actor. Changes de
SlotAddress::
    swap a
    ld l, a
    ld h, 0
    add hl, hl                      ; slot * 32, slot < 16
    ld de, wActors
    add hl, de
    ret

; a barrel within reach -> carry set, a = its slot
FindBarrel:
    ld a, [wHeld]
    or a
    jr nz, .none
    ld hl, wActors + 2 * ACTOR_SIZE
    ld e, 2
.look
    ld a, [hl]
    cp TYPE_BARREL
    jr z, .barrel
    cp TYPE_DKBARREL
    jr z, .barrel
    cp TYPE_KEG
    jr nz, .next
.barrel
    push hl
    inc l
    ld a, [hl]
    or a                            ; OBJ_NORMAL
    jr nz, .skip
    push de
    push hl
    push bc
    dec l
    ld b, h
    ld c, l
    ld d, BARREL_REACH
    ld e, 20
    call TouchLeader
    pop bc
    pop hl
    pop de
    jr nc, .skip
    pop hl
    ld a, e
    scf
    ret
.skip
    pop hl
.next
    push de
    ld de, ACTOR_SIZE
    add hl, de
    pop de
    inc e
    ld a, e
    cp ACTOR_COUNT
    jr nz, .look
.none
    and a
    ret

; ---- bounce, get hurt, win: called by the objects

; the leader jumps off an enemy
BounceLeader::
    push bc
    ld bc, LEADER
    FIELD A_VY
    ld a, LOW(-BOUNCE)
    ld [hl+], a
    ld [hl], HIGH(-BOUNCE)
    FIELD A_STATE
    ld [hl], KONG_AIR
    ld a, [wHeld]
    or a
    jr nz, .carrying
    ld a, BALL
    call KongClipAgain
.carrying
    pop bc
    ret

; he was hit: everything stands still for a moment, then the partner takes over or a life is lost
HurtLeader::
    ld a, [wBlink]
    ld hl, wFreeze
    or [hl]
    ret nz
    push bc
    ld bc, LEADER
    FIELD A_STATE
    ld a, [hl]
    cp KONG_LOST
    jr nc, .out                     ; lost or won already
    ld a, [wRiding]
    or a
    jr z, .on_foot
    call ThrownOff
    pop bc
    ret
.on_foot
    ; the barrel falls
    call EmptyHands
    jr z, .hands_free
    call SlotAddress
    push bc
    ld b, h
    ld c, l
    call DropBarrel
    pop bc
.hands_free
    SOUND SFX_HURT
    ld a, DIE
    call KongClipAgain
    ld a, 1
    ld [wHurt], a
    ld a, [wPartner]
    or a
    jr z, .alone
    ld hl, LEADER
    call FlyTo
    pop bc
    ret
.alone
    ld a, 30
    ld [wFreeze], a
    ld a, SONG_LOST
    call Music_Play
.out
    pop bc
    ret

; the partner flies in a bow of 32 frames to the leader; the rest of the world waits
FlyTo::
    ld bc, PARTNER
    ld a, 32
    ld [wFreeze], a
    ; 1/32 of the way per frame
    ld a, [wActors + A_X + 1]
    ld e, a
    ld a, [wActors + A_X + 2]
    ld d, a
    FIELD A_X + 1
    call Times8
    push de
    ld a, [wActors + A_Y + 1]
    ld e, a
    ld a, [wActors + A_Y + 2]
    ld d, a
    FIELD A_Y + 1
    call Times8
    ld hl, -(FLY_GRAVITY * 16)
    add hl, de
    ld d, h
    ld e, l
    FIELD A_VY
    ld a, e
    ld [hl+], a
    ld [hl], d
    pop de
    FIELD A_VX
    ld a, e
    ld [hl+], a
    ld [hl], d
    FIELD A_STATE
    ld [hl], KONG_FLY
    ld a, BALL
    jp PartnerClip

; de = (de - word at hl) * 8
Times8:
    ld a, e
    sub [hl]
    ld e, a
    inc l
    ld a, d
    sbc [hl]
    ld d, a
    REPT 3
        sla e
        rl d
    ENDR
    ret

DEF FLY_GRAVITY EQU $33 * 2 / 3

; one frame of the time in which only the Kongs' change goes on
FrozenFrame::
    ld bc, PARTNER
    FIELD A_TYPE
    ld a, [hl]
    or a
    jr z, .no_partner
    call Animate
    FIELD A_STATE
    ld a, [hl]
    cp KONG_FLY
    jr nz, .no_partner
    call MoveX
    call MoveY
    ld a, FLY_GRAVITY
    call Fall
.no_partner
    ld hl, wFreeze
    dec [hl]
    ret nz
    ; it is over
    ld a, [wPartner]
    or a
    jr z, .alone
    ld bc, PARTNER
    FIELD A_STATE
    ld [hl], KONG_GROUND
    xor a
    ld [wTrail], a
    ld a, [wHurt]
    or a
    ret z

; the partner has arrived where the leader was hit
    xor a
    ld [wHurt], a
    ld [wPartner], a
    ld a, INVULNERABLE
    ld [wBlink], a
    ld hl, LEADER
    ld de, PARTNER
    ld c, ACTOR_SIZE
.copy
    ld a, [hl+]
    ld [de], a
    inc e
    dec c
    jr nz, .copy
    ld bc, PARTNER
    FIELD A_TILE
    ld [hl], 32
    call Unload
    ld de, -($600 * 2 / 3)
    call Knock
    ld a, [wLeadKong]
    xor 1
    ld [wLeadKong], a
    ld bc, LEADER
    call Unload
    FIELD A_VX
    xor a
    ld [hl+], a
    ld [hl], a
    jp StartJump
.alone
    ld a, [wHurt]
    or a
    ret z
    xor a
    ld [wHurt], a
    ld bc, LEADER
    ld de, -($400 * 2 / 3)
    ; continues

; bc = a Kong who was hit, de = speed up: away he flies, backwards
Knock:
    FIELD A_VY
    ld a, e
    ld [hl+], a
    ld [hl], d
    FIELD A_FLIP
    ld a, [hl]
    or a
    ld de, -($100 * 2 / 3)
    jr z, .right
    ld de, $100 * 2 / 3
.right
    FIELD A_VX
    ld a, e
    ld [hl+], a
    ld [hl], d
    FIELD A_STATE
    ld [hl], KONG_LOST
    FIELD A_TIMER
    ld [hl], 0
    FIELD A_EXTRA
    ld [hl], 0
    ret

; the leader without a partner: he drops to the ground, bounces once and stays there
Lost:
    FIELD A_TIMER
    ld a, [hl]
    or a
    jr nz, .lies
    FIELD A_Y + 2
    ld a, [hl]
    cp 1
    jr z, .stop
    ld a, GRAVITY
    call Fall
    call MoveX
    call MoveY
    FIELD A_VY + 1
    bit 7, [hl]
    ret nz
    call GroundPassed
    ret nc
    ld e, a
    FIELD A_Y + 1
    ld [hl], e
    FIELD A_EXTRA
    ld a, [hl]
    inc [hl]
    or a
    jr nz, .stop
    FIELD A_VX + 1
    sra [hl]
    dec l
    rr [hl]
    FIELD A_VY
    ld a, LOW(-($240 * 2 / 3))
    ld [hl+], a
    ld [hl], HIGH(-($240 * 2 / 3))
    ret
.stop
    FIELD A_TIMER
    ld [hl], 80
    ret
.lies
    dec [hl]
    ret nz
    ld a, OUTCOME_LOST
    ld [wOutcome], a
    ret

; into a pit: both are gone
LoseLife:
    SOUND SFX_HURT
    ld a, SONG_LOST
    call Music_Play
    ld bc, LEADER
    FIELD A_STATE
    ld [hl], KONG_LOST
    FIELD A_TIMER
    ld [hl], 80
    ret

; fly through everything and out of the picture
KnockedOut:
    ld a, GRAVITY
    call Fall
    call MoveX
    FIELD A_Y + 2
    ld a, [hl]
    cp 1
    ret z                           ; far enough down
    jp MoveY

; a = KONG_WIN or KONG_SAD, e = frames: the end of a bonus game, then through the door wGoDoor
EndGame::
    push bc
    ld bc, LEADER
    push af
    FIELD A_STATE
    pop af
    ld [hl], a
    FIELD A_TIMER
    ld [hl], e
    call EmptyHands
    pop bc
    ret

Won:
    FIELD A_VX
    ld de, 0
    ld a, BRAKE
    call Approach
    call MoveAlong
    call Stand
    jr c, .standing
    ld a, GRAVITY
    call Fall
    call MoveY
    call GroundPassed
    ret nc
    ld e, a
    FIELD A_Y + 1
    ld [hl], e
.standing
    FIELD A_STATE
    ld a, [hl]
    cp KONG_WIN
    ld a, WIN
    jr z, .clip
    ld a, LOSE
.clip
    call KongClip
    FIELD A_TIMER
    dec [hl]
    ret nz
    ld a, OUTCOME_ROOM
    ld [wOutcome], a
    ret

; ---- the partner walks where the leader walked

SwapKongs:
    ld a, [wPartner]
    or a
    ret z
    ld a, [wHeld]
    or a
    ret nz
    ld a, [wLeadKong]
    xor 1
    ld [wLeadKong], a
    call Unload
    ld a, IDLE
    call KongClipAgain
    push bc
    ld bc, PARTNER
    call Unload
    ld a, IDLE
    call PartnerClip
    pop bc
    ld a, 24
    ld [wFreeze], a
    SOUND SFX_SWAP
    ret

; a = IDLE...
PartnerClip::
    ld e, a
    ld a, [wLeadKong]
    or a
    ld a, e
    jr nz, .set
    add KONG_CLIPS
.set
    jp SetClip

; which clip the partner plays for each of the leader's
PartnerClips:
    db IDLE, WALK, RUN, JUMP, IDLE, RUN, IDLE, JUMP, IDLE, IDLE, IDLE, WALK, IDLE, IDLE
    db IDLE, RIDE, RIDEWALK, RIDEJUMP, RIDECHARGE, IDLE

; write down where the leader is, if that changed
RecordStep::
    ld a, [wPartner]
    or a
    ret z
    xor a
    ld [wLeaderMoves], a
    ld bc, LEADER
    FIELD A_X + 1
    ld a, [wTrailHead]
    call TrailEntry                 ; -> de = the newest entry
    ld a, [de]
    cp [hl]
    jr nz, .moved
    FIELD A_Y + 1
    inc e
    inc e
    ld a, [de]
    cp [hl]
    jr nz, .moved
    ld a, [wTrail]
    or a
    ret nz
.moved
    ld a, 1
    ld [wLeaderMoves], a
    ld a, [wTrailHead]
    inc a
    and 31
    ld [wTrailHead], a
    call TrailEntry
    ld hl, wTrail
    inc [hl]
    FIELD A_X + 1
    ld a, [hl+]
    ld [de], a
    inc e
    ld a, [hl+]
    ld [de], a
    inc e
    inc l
    ld a, [hl+]
    ld [de], a
    inc e
    ld a, [hl]
    ld [de], a
    inc e
    FIELD A_CLIP
    ld a, [hl]
    cp KONG_CLIPS
    jr c, .dk
    sub KONG_CLIPS
.dk
    ld [de], a
    inc e
    FIELD A_FLIP
    ld a, [hl]
    ld [de], a
    inc e
    FIELD A_SPEED
    ld a, [hl]
    ld [de], a
    ret

; a = number of an entry -> de. Changes only a, de
TrailEntry:
    and 31
    add a
    add a
    add a
    ld e, a
    ld d, HIGH(wTrailList)
    ret

UpdateFollower::
    ld bc, PARTNER
    FIELD A_TYPE
    ld a, [hl]
    or a
    ret z
    call Animate
    FIELD A_STATE
    ld a, [hl]
    cp KONG_LOST
    jr nz, .follow
    call KnockedOut
    FIELD A_Y + 2
    ld a, [hl]
    cp 1
    ret nz
    FIELD A_TYPE
    ld [hl], 0
    ret
.follow
    ld a, [wRiding]
    or a
    jp nz, RideBehind
    ld a, [wTrail]
    or a
    jr z, .wait
    cp FOLLOW_STEPS + 1
    jr nc, .step
    ; close enough, but nobody waits in mid-air
    ld e, a
    ld a, [wTrailHead]
    sub e
    call TrailEntry
    ld a, e
    add 4
    ld e, a
    ld a, [de]
    cp JUMP
    jr z, .step
    cp BALL
    jr z, .step
    ; he comes up to the leader when that one stands
    ld a, [wLeaderMoves]
    or a
    jr nz, .wait
    FIELD A_X + 1
    ld a, [wActors + A_X + 1]
    sub [hl]
    ld e, a
    inc l
    ld a, [wActors + A_X + 2]
    sbc [hl]
    ld a, e
    jr nc, .right
    cpl
    inc a
.right
    cp FOLLOW_NEAR + 1
    jr nc, .step
.wait
    ld a, IDLE
    jp PartnerClip
.step
    ld hl, wTrail
    dec [hl]
    ld a, [wTrailHead]
    sub [hl]
    call TrailEntry
    FIELD A_X + 1
    ld a, [de]
    inc e
    ld [hl+], a
    ld a, [de]
    inc e
    ld [hl+], a
    inc l
    ld a, [de]
    inc e
    ld [hl+], a
    ld a, [de]
    inc e
    ld [hl], a
    FIELD A_FLIP
    push de
    inc e
    ld a, [de]
    ld [hl], a
    pop de
    push de
    ld a, [de]
    ld e, a
    ld d, 0
    ld hl, PartnerClips
    add hl, de
    ld a, [hl]
    push af
    call PartnerClip
    pop af
    pop de
    cp WALK
    jr z, .speed
    cp RUN
    ret nz
.speed
    inc e
    inc e
    ld a, [de]
    push af
    FIELD A_SPEED
    pop af
    ld [hl], a
    ret

SECTION "trail", WRAM0, ALIGN[8]
wTrailList:     ds 32 * 8           ; x, y (words), clip, flip, animation speed, -
SECTION "player variables", WRAM0
wHeld::         db                  ; slot of the barrel in the hands, 0 = none
wThrown::       db                  ; slot of the barrel that flies, 0 = none
wBlink::        db                  ; frames without harm
wJumpWanted:    db
wFloat:         db
wRollEnd:       db
wRollBoost:     db                  ; frames in which the roll may be faster
wFreeze::       db                  ; frames in which the world stands still
wHurt:          db                  ; the leader was hit
wTakeOff::      db                  ; height of the ground he stood on last, for the camera
wGain:          db
wTurn:          db
wTrail::        db                  ; steps the partner is behind
wTrailHead:     db
wLeaderMoves:   db
wRiding::       db                  ; slot of the Rambi he sits on, 0 = none
wNoMount::      db                  ; 1 = just got off
wCharge::       db                  ; frames of Rambi's charge that are left
wFallTop::      db                  ; highest place since he left the ground
wLanded::       db                  ; how far he fell, in the frame in which he lands
wHidden::       db                  ; 1 = the Kongs are in a barrel or behind a door
wCurtain::      db                  ; pictures of the Kongs end here: 1 = nothing to the right of it, 2 = to the left, 0 = none
wCurtainX::     dw
wShotWait::     db
wShotLock::     db
wShotFloat::    db
wLeaves::       db                  ; 1 = walks out of the room, 0 = into it
wShake::        db                  ; frames in which the ground trembles
wPlayerEnd:
wCheckpointX::  dw
