; What else there is in Jungle Hijinxs: Rambi's crate, loose ground, walls, the tire, small animals, the game with the three
; barrels, and the places where something happens when a Kong gets there
INCLUDE "common.inc"

DEF LEADER EQUS "wActors"

SECTION "things", ROM0

; ---- is something near?

; bc = object: remember its place
Target:
    FIELD A_X + 1
    ld a, [hl+]
    ld [wTarget], a
    ld a, [hl+]
    ld [wTarget + 1], a
    inc l
    ld a, [hl+]
    ld [wTarget + 2], a
    ld a, [hl]
    ld [wTarget + 3], a
    ret

; bc = object, d and e = reach to each side and up and down -> carry set if the leader's feet are in there
NearLeader:
    call Target
    ld hl, wPoint
; the same for the place hl and wTarget
Near:
    push bc
    ld a, [wTarget]
    ld b, a
    ld a, [wTarget + 1]
    ld c, a
    call .axis
    jr nc, .no
    ld a, [wTarget + 2]
    ld b, a
    ld a, [wTarget + 3]
    ld c, a
    ld d, e
    call .axis
.no
    pop bc
    ret
.axis
    ld a, [hl+]
    sub b
    ld b, a
    ld a, [hl+]
    sbc c
    ld c, a
    ld a, b
    add d
    ld b, a
    ld a, c
    adc 0
    jr nz, .far
    sla d
    ld a, b
    cp d
    ret
.far
    and a
    ret

; bc = object -> carry set if both hands of Donkey Kong come down on it
Slapped::
    ld a, [wSlap]
    or a
    ret z
    call Target
    ld d, 18
    ld e, 14
    ld hl, wSlapPoint
    jr Near

; where the leader is, and the place in front of him that his hands reach
Points:
    ld hl, LEADER + A_X + 1
    ld de, wPoint
    ld a, [hl+]
    ld [de], a
    inc de
    ld a, [hl+]
    ld [de], a
    inc de
    inc l
    ld a, [hl+]
    ld [de], a
    ld [wSlapPoint + 2], a
    inc de
    ld a, [hl]
    ld [de], a
    ld [wSlapPoint + 3], a
    xor a
    ld [wSlap], a
    ld a, [LEADER + A_STATE]
    cp KONG_SLAP
    ret nz
    ld a, [LEADER + A_POS]
    cp SLAP_FROM
    ret c
    cp SLAP_TO
    ret nc
    ld a, 1
    ld [wSlap], a
    ld a, [LEADER + A_FLIP]
    or a
    ld de, 20
    jr z, .right
    ld de, -20
.right
    ld hl, wPoint
    ld a, [hl+]
    add e
    ld [wSlapPoint], a
    ld a, [hl]
    adc d
    ld [wSlapPoint + 1], a
    ret

; -> carry set if the leader comes down on something. Keeps bc, d, e
ComesDown:
    ld a, [LEADER + A_STATE]
    cp KONG_AIR
    jr nz, .no
    ld a, [LEADER + A_VY + 1]
    bit 7, a
    jr nz, .no
    scf
    ret
.no
    and a
    ret

; bc = object: it flies in a bow and stays where it lands
PopFlight::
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
    ld a, POP_GRAVITY
    call Fall
    call MoveX
    call MoveY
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
    FIELD A_VX
    xor a
    REPT 4
        ld [hl+], a
    ENDR
    FIELD A_STATE
    ld [hl], OBJ_NORMAL
    ret

; bc = object, de = speed sideways: up out of the ground
PopUp:
    FIELD A_VX
    ld a, e
    ld [hl+], a
    ld a, d
    ld [hl+], a
    ld a, LOW(-POP_JUMP)
    ld [hl+], a
    ld [hl], HIGH(-POP_JUMP)
    FIELD A_STATE
    ld [hl], OBJ_POP
    ret

; ---- Rambi's crate

Crate::
    call Slapped
    jr c, .breaks
    ld d, 14
    ld e, 40
    call BarrelNear
    jr nc, .no_barrel
    xor a
    call UseBarrel
    jr .breaks
.no_barrel
    call ComesDown
    ret nc
    ld d, 20
    ld e, 24
    call TouchLeader
    ret nc
    call BounceLeader
.breaks
    SOUND SFX_BREAK
    ; the crate is there again in the next life only
    FIELD A_OBJ
    ld e, [hl]
    ld [hl], $FF
    ld d, 0
    ld hl, wObjectFlags
    add hl, de
    ld [hl], OBJECT_LIFE
    FIELD A_FLIP
    ld [hl], 0
    ld a, TYPE_RAMBI
    ld [bc], a
    ld a, GUEST_RAMBI
    call GiveColours
    ld a, CLIP_RAMBI_IDLE
    jp StartClip

; bc = free slot: Rambi, already with somebody on his back
NewRambi::
    call ClearActor
    ld a, TYPE_RAMBI
    ld [bc], a
    call GiveTiles
    FIELD A_OBJ
    ld [hl], $FF
    ld a, GUEST_RAMBI
    call GiveColours
    ld a, CLIP_RAMBI_IDLE
    jp StartClip

; ---- things to pick up

Token::
    ld d, 16
    ld e, 14
    call TouchLeader
    ret nc
    SOUND SFX_LETTER
    ld a, [wRoomNumber]
    cp ROOM_GROVE
    jr nz, .gone
    ; the prize of the barrel game
    ld a, DOOR_FROM_BONUS
    ld [wGoDoor], a
    ld e, 230
    ld a, KONG_WIN
    call EndGame
    ld a, SONG_WON
    call Music_Play
    ld a, $FF
    ld [wRoomSong], a
.gone
    ld a, OBJECT_USED
    jp Release

Bunch::
    ld d, 14
    ld e, 12
    call TouchLeader
    ret nc
    ld a, 10
    call GiveBananas
    ld a, OBJECT_USED
    jp Release

; ---- loose ground: somebody who comes down from high enough opens it

Straw::
    ld a, [wLanded]
    cp STRAW_FALL
    ret c
    ld d, 19
    ld e, 12
    call NearLeader
    ret nc
    call BounceLeader
    SOUND SFX_BREAK
    ; a barrel or a steel keg was in it
    FIELD A_EXTRA
    ld a, [hl]
    ld de, POP_SPEED
    bit 1, a
    jr nz, .right
    ld de, -POP_SPEED
.right
    push af
    call PopUp
    pop af
    rra
    ld a, TYPE_BARREL
    ld e, CLIP_BARREL
    jr nc, .plain
    ld a, GUEST_KEG
    call GiveColours
    ld a, TYPE_KEG
    ld e, CLIP_KEG
.plain
    ld [bc], a
    ld a, e
    jp StartClip

; ---- walls in front of a bonus room

Wall::
    ld d, 22
    ld e, 44
    call BarrelNear
    jr nc, .no_barrel
    ld a, 1
    call UseBarrel
    jr .opens
.no_barrel
    ld a, [wRiding]
    or a
    ret z
    ld d, 22
    ld e, 24
    call NearLeader
    ret nc
    ; the horn
    push bc
    ld bc, LEADER
    ld a, CHARGE_TIME
    ld [wCharge], a
    ld a, RIDECHARGE
    call KongClipAgain
    pop bc
.opens
    FIELD A_EXTRA
    ld a, [hl]
    ld hl, wWalls
    or [hl]
    ld [hl], a
Bursts:
    SOUND SFX_BREAK
    FIELD A_STATE
    ld [hl], OBJ_POOF
    ld a, CLIP_POOF
    jp StartClip

; the one that hides where the way back from the cave comes out
Cliff::
    ld a, [wWalls]
    and 4
    ret z
    jr Bursts

; ---- the tire in the tree house

Tire::
    FIELD A_TIMER
    ld a, [hl]
    or a
    jr nz, .somebody
    call ComesDown
    ret nc
    ld d, 13
    ld e, 13
    call NearLeader
    ret nc
    FIELD A_TIMER
    ld [hl], 15
    ld a, CLIP_TIRE_BOUNCE
    call StartClip
    jr .holds
.somebody
    ld d, 13
    ld e, 30
    call NearLeader
    jr c, .holds
    FIELD A_TIMER
    ld [hl], 0
    ret
.holds
    ; he sinks in and is thrown up again
    FIELD A_Y + 1
    ld a, [hl]
    sub 9
    ld hl, LEADER + A_Y
    ld [hl], 0
    inc l
    ld [hl], a
    ld [wFallTop], a
    ld de, 0
    call .throws
    ld de, -TIRE_HIGH
    ldh a, [hHeld]
    and KEY_A
    jr nz, .away
    FIELD A_TIMER
    dec [hl]
    ret nz
    ld de, -TIRE_LOW
.away
    FIELD A_TIMER
    ld [hl], 0
    push de
    ld a, CLIP_TIRE_BOUNCE
    call StartClip
    push bc
    ld bc, LEADER
    ld a, JUMP
    call KongClipAgain
    pop bc
    SOUND SFX_JUMP
    pop de
.throws
    ld hl, LEADER + A_VY
    ld a, e
    ld [hl+], a
    ld [hl], d
    ret

; ---- small animals of the scenery

; from point to point, with a rest at each
Butterfly::
    FIELD A_TIMER
    ld a, [hl]
    or a
    jr z, .next
    cp 255                          ; on its way out of the picture
    jr z, .flies
    dec [hl]
.flies
    call MoveX
    jp MoveY
.next
    FIELD A_FLAGS
    ld a, [hl]
    xor 1
    ld [hl], a
    jr z, .rests
    USEBANK Legs_BANK
    FIELD A_EXTRA
    ld a, [hl]
    inc [hl]
    ld l, a
    ld h, 0
    add hl, hl
    add hl, hl
    add hl, hl
    ld de, Legs
    add hl, de
    ld d, h
    ld e, l
    FIELD A_VX
    REPT 4
        ld a, [de]
        inc de
        ld [hl+], a
    ENDR
    ld a, [de]
    ld e, a
    FIELD A_TIMER
    ld [hl], e
    FIELD A_VX + 1
    ld a, [hl]
    and $20                         ; the sign, as the flip bit
    ld e, a
    FIELD A_FLIP
    ld [hl], e
    FIELD A_SPEED
    ld [hl], 128
    ret
.rests
    FIELD A_VX
    xor a
    REPT 4
        ld [hl+], a
    ENDR
    FIELD A_TIMER
    ld [hl], 60
    FIELD A_SPEED
    ld [hl], 32
    ret

; to the left, up and down a little
Bird::
    FIELD A_TIMER
    inc [hl]
    ld a, [hl]
    and 16
    ld de, $1A
    jr z, .down
    ld de, -$1A
.down
    FIELD A_VY
    ld a, e
    ld [hl+], a
    ld [hl], d
    call MoveX
    jp MoveY

Lizard::
    call KeepWay
    jp MoveX

; ---- the barrel that shoots, high up

Blast::
    ld a, [LEADER + A_STATE]
    cp KONG_SLAP
    ret nc                          ; not on Rambi, not on the way out
    ld d, 16
    ld e, 14
    call TouchLeader
    ret nc
    push bc
    ld hl, LEADER + A_X + 1
    ld a, c
    or A_X + 1
    ld c, a
    REPT 5
        ld a, [bc]
        ld [hl+], a
        inc c
    ENDR
    ld de, -$34D
    ld hl, LEADER + A_VX
    ld a, e
    ld [hl+], a
    ld a, d
    ld [hl+], a
    ld a, e
    ld [hl+], a
    ld [hl], d
    ld bc, LEADER
    ld a, $20
    ld [LEADER + A_FLIP], a
    call EmptyHands
    ld a, 15
    ld [wShotLock], a
    ld a, 2
    ld [wShotFloat], a
    SOUND SFX_LETTER
    ld a, 10
    call InBarrel
    pop bc
    ret

; ---- STOP THE BARREL!

; each barrel shows a picture, all change together. A head from below stops one; three of the same win
Reel::
    ld a, [wReelEnd]
    or a
    jp nz, .over
    FIELD A_EXTRA
    ld a, [hl]
    or a
    jr nz, .shows
    ; the first one keeps the time
    ld hl, wReelClock
    inc [hl]
    ld a, [hl]
    cp 20
    jr c, .shows
    ld [hl], 0
    ld hl, wReelIndex
    inc [hl]
.shows
    FIELD A_FLAGS
    ld a, [hl]
    or a
    ret nz                          ; stopped
    ld a, [wReelIndex]
    ld e, a
    FIELD A_EXTRA
    ld a, [hl]
    add e
    and 3
    ld [wReelShows], a
    add CLIP_REEL_0
    call SetClip
    ld a, [LEADER + A_STATE]
    cp KONG_AIR
    ret nz
    ld d, 13
    ld e, 4
    call TouchLeader
    ret nc
    FIELD A_FLAGS
    ld [hl], 1
    ld hl, LEADER + A_VY            ; he bumps his head
    xor a
    ld [hl+], a
    ld [hl], a
    SOUND SFX_BLOCKED
    ld hl, wReelStops
    ld a, [hl]
    inc [hl]
    or a
    ld a, [wReelShows]
    ld hl, wReelPrize
    jr z, .first
    cp [hl]
    jr nz, .lost
    ld a, [wReelStops]
    cp 3
    ret nz
    ld a, 34                        ; won: the outer ones move to the middle
    ld [wReelSlide], a
    ld a, 2
    ld [wReelEnd], a
    ret
.first
    ld [hl], a
    ret
.lost
    ld a, 1
    ld [wReelEnd], a
    ld a, DOOR_FROM_BONUS
    ld [wGoDoor], a
    ld e, 240
    ld a, KONG_SAD
    jp EndGame
.over
    dec a
    jp z, Bursts
    FIELD A_EXTRA
    ld a, [hl]
    cp 1
    jr nz, .outer
    ld hl, wReelSlide
    dec [hl]
    ret nz
    ; the middle one turns into what it shows
    SOUND SFX_BREAK
    ld a, TYPE_TOKEN
    ld [bc], a
    FIELD A_STATE
    ld [hl], OBJ_POP
    ld a, [wReelPrize]
    add CLIP_TOKEN_0
    jp StartClip
.outer
    ld de, $100
    or a
    jr z, .right
    ld de, -$100
.right
    FIELD A_VX
    ld a, e
    ld [hl+], a
    ld [hl], d
    ld a, [wReelSlide]
    cp 2
    jp c, Bursts
    jp MoveX

; ---- places without a picture: doors, buried things, the hidden barrel

UpdateSpots::
    call Points
    ld a, [wRoom + ROOM_SPOTS]
    or a
    ret z
    ld b, a
    ld a, [wRoom + ROOM_FIRST_SPOT]
    ld c, a
.next
    push bc
    ld a, c
    ld [wSpot], a
    ld l, a
    ld h, 0
    add hl, hl
    add hl, hl
    add hl, hl
    ld de, Spots
    add hl, de
    USEBANK Spots_BANK
    ld a, [hl+]
    ld [wTarget], a
    ld a, [hl+]
    ld [wTarget + 1], a
    ld a, [hl+]
    ld [wTarget + 2], a
    xor a
    ld [wTarget + 3], a
    ld a, [hl+]
    ld [wSpotKind], a
    ld a, [hl+]
    ld [wSpotDoor], a
    ld a, [hl+]
    ld d, a
    ld e, [hl]
    ld a, [wSpotKind]
    cp SPOT_BURIED
    ld hl, wPoint
    jr nz, .feet
    ld a, [wSlap]
    or a
    jr z, .far
    ld hl, wSlapPoint
.feet
    call Near
    call c, SpotReached
.far
    pop bc
    inc c
    dec b
    jr nz, .next
    ret

SpotReached:
    ld a, [wSpot]
    ld e, a
    ld d, 0
    ld hl, wSpotUsed
    add hl, de
    ld a, [wSpotKind]
    cp SPOT_BURIED
    jr z, Buried
    cp SPOT_WARP
    jp z, Warp
    cp SPOT_WALL
    jr nz, .door
    ; only when the wall is open
    ld a, [wSpotDoor]
    cp DOOR_CAVE
    ld e, 1
    jr z, .which
    ld e, 2
.which
    ld a, [wWalls]
    and e
    ret z
.door
    ; whoever stands on the ground walks in
    ld a, [LEADER + A_STATE]
    cp KONG_RIDE
    jr z, .enter
    cp KONG_GROUND
    jr z, .enter
    cp KONG_ROLL
    ret nz
.enter
    ld a, [wSpotDoor]
    jp EnterDoor

; hl = its flag: out it comes, once
Buried:
    ld a, [hl]
    or a
    ret nz
    ld [hl], 1
    SOUND SFX_LETTER
    ; 79 bunches, 10 red, 7 green and 4 blue balloons out of a hundred
    ldh a, [rDIV]
    ld hl, hFrames
    add [hl]
    ld de, TYPE_BUNCH << 8
    cp 202
    jr c, .chosen
    ld de, TYPE_BALLOON << 8 | 1
    cp 228
    jr c, .chosen
    inc e
    cp 246
    jr c, .chosen
    inc e
.chosen
    call NewThing
    ret nc
    ld a, [bc]
    cp TYPE_BALLOON
    call z, Dress
    ld de, POP_SPEED
    jp PopUp

; d = type, e = extra -> bc = a new object at wTarget; carry clear if there is no room for it
NewThing:
    push de
    call FreeSlot
    pop de
    ret nc
    push de
    call ClearActor
    call GiveTiles
    pop de
    ld a, d
    ld [bc], a
    FIELD A_EXTRA
    ld [hl], e
    FIELD A_OBJ
    ld [hl], $FF
    ld de, wTarget
    FIELD A_X + 1
    ld a, [de]
    inc de
    ld [hl+], a
    ld a, [de]
    inc de
    ld [hl+], a
    inc l
    ld a, [de]
    ld [hl], a
    scf
    ret

; the hidden barrel that leads further on in the level
Warp:
    ld a, [LEADER + A_STATE]
    cp KONG_RIDE
    ret nc
    SOUND SFX_CHECKPOINT
    ld de, TYPE_WARP << 8
    call NewThing
    ld a, CLIP_WARP
    call c, StartClip
    ld a, 1
    ld [wHidden], a
    ld a, [wSpotDoor]
    call EnterDoor
    ; he stays in it
    ld bc, LEADER
    FIELD A_VX
    xor a
    ld [hl+], a
    ld [hl], a
    ret

SECTION "thing variables", WRAM0
wTarget::       ds 4                ; x and y of the place that is looked at
wPoint:         ds 4                ; the leader's feet
wSlapPoint:     ds 4                ; where his hands come down
wSlap:          db                  ; 1 = they do so now
wSpot:          db
wSpotKind:      db
wSpotDoor:      db
wSpotUsed::     ds SPOT_COUNT       ; 1 = dug out
wReel::
wReelClock:     db
wReelIndex:     db
wReelShows:     db
wReelStops:     db                  ; how many have stopped
wReelPrize:     db                  ; what they show
wReelSlide:     db
wReelEnd:       db                  ; 0 = goes on, 1 = lost, 2 = won
wReelsEnd::
