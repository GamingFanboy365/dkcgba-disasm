; Enemies, barrels and everything that can be collected
INCLUDE "common.inc"

SECTION "objects", ROM0

; ---- which objects are about

; look through the level's list: some entries per frame are enough
SpawnObjects::
    ld a, [wSpawnAll]
    or a
    ld a, [wRoom + ROOM_OBJECTS]
    ld c, a
    jr nz, .next
    ld c, 6
.next
    push bc
    ld hl, wSpawnIndex
    ld a, [wRoom + ROOM_OBJECTS]
    ld e, a
    ld a, [hl]
    inc a
    cp e
    jr c, .index
    xor a
.index
    ld [hl], a
    ld hl, wRoom + ROOM_FIRST_OBJECT
    add [hl]
    call SpawnOne
    pop bc
    dec c
    jr nz, .next
    ret

; a = number in the list
SpawnOne:
    ld e, a
    ld d, 0
    ld hl, wObjectFlags
    add hl, de
    ld a, [hl]
    ld [wFlag], a
    cp OBJECT_HERE
    ret z
    cp OBJECT_USED
    ret z
    cp OBJECT_LIFE
    ret z
    push hl
    push de
    USEBANK Objects_BANK
    ld h, d
    ld l, e
    add hl, hl
    add hl, hl
    add hl, hl
    ld de, Objects
    add hl, de
    push hl
    inc hl
    ld a, [hl+]
    ld e, a
    ld d, [hl]
    ld hl, 48
    call InView
    pop hl
    pop de
    pop bc                          ; bc = the flag's address
    jr c, .visible
    xor a                           ; its place is out of sight: from now on it can come back
    ld [bc], a
    ret
.visible
    ld a, [wFlag]
    or a
    ret nz
    push hl
    push bc
    call FreeSlot
    pop hl
    jr nc, .full
    ld [hl], OBJECT_HERE
    ld a, e
    pop de                          ; de = the entry in the list
    jr Create
.full
    pop hl
    ret

; de = x, hl = margin on the left -> carry set if x lies between camera - margin and camera - margin + 256
InView::
    add hl, de
    ld a, [wCameraX]
    cpl
    ld e, a
    ld a, [wCameraX + 1]
    cpl
    ld d, a
    inc de
    add hl, de
    ld a, h
    cp 1
    ret

; -> carry set, bc = a free actor; de stays
FreeSlot::
    ld bc, wActors + 2 * ACTOR_SIZE
    ld l, ACTOR_COUNT - 2
.look
    ld a, [bc]
    or a
    jr z, .found
    ld a, c
    add ACTOR_SIZE
    ld c, a
    jr nc, .same
    inc b
.same
    dec l
    jr nz, .look
    and a
    ret
.found
    scf
    ret

; bc = free actor, a = its number, de = entry: type, x, y, extra, speed, way left, way right
Create:
    push af
    call ClearActor
    ld a, [de]
    inc de
    ld [bc], a
    ld [wType], a
    FIELD A_X + 1
    ld a, [de]
    inc de
    ld [hl+], a
    ld a, [de]
    inc de
    ld [hl+], a
    inc l
    ld a, [de]
    inc de
    ld [hl], a
    FIELD A_EXTRA
    ld a, [de]
    inc de
    ld [hl], a
    FIELD A_OBJ
    pop af
    ld [hl], a
    ; it walks to the left at first, or to the right if bit 7 of the extra is set
    FIELD A_EXTRA
    ld a, [hl]
    rla
    FIELD_KEEP A_VX
    ld a, [de]
    inc de
    jr c, .to_the_right
    cpl
    inc a
    ld [hl+], a
    jr z, .faces
    ld [hl], $FF
.faces
    ; only the enemies, the bird and the lizard face left, everything else is as it was drawn
    ld a, [bc]
    cp TYPE_BIRD
    jr z, .left
    cp TYPE_LIZARD
    jr z, .left
    cp TYPE_GNAWTY
    jr c, .directed
    cp TYPE_NECKY + 1
    jr nc, .directed
.left
    FIELD A_FLIP
    ld [hl], $20
    jr .directed
.to_the_right
    ld [hl], a
.directed
    ; the ends of its way
    push bc
    push de
    FIELD A_X + 1
    ld a, [hl+]
    ld d, [hl]
    ld e, a
    pop hl
    ld a, [hl+]
    push hl
    ld h, a
    ld a, e
    sub h
    ld l, a
    ld a, d
    sbc 0
    ld h, a
    ld a, l
    ld [wEnds], a
    ld a, h
    ld [wEnds + 1], a
    pop hl
    ld a, [hl]
    add e
    ld [wEnds + 2], a
    ld a, d
    adc 0
    ld [wEnds + 3], a
    pop bc
    FIELD A_LEFT
    ld de, wEnds
    REPT 4
        ld a, [de]
        inc de
        ld [hl+], a
    ENDR
    call GiveTiles
; bc = object: the picture and the colours of its kind
Dress::
    ld a, [bc]
    ld e, a
    ld d, 0
    ld hl, TypeClips
    add hl, de
    ld a, [hl]
    cp $FF
    ret z
    push af
    call TypeColours
    pop af
    ld e, a
    ; some have a picture for each kind
    ld a, [bc]
    cp TYPE_BALLOON                 ; the red one is kind 1
    jr z, .balloon
    cp TYPE_SIGN
    jr z, .kinds
    cp TYPE_REEL
    jr nz, .clip
    jr .kinds
.balloon
    dec e
.kinds
    FIELD A_EXTRA
    ld a, [hl]
    and 3
    add e
    ld e, a
.clip
    ld a, e
    jp StartClip

; bc = actor: palette 5 or 6, if his kind needs one
TypeColours:
    ld a, [bc]
    cp TYPE_BALLOON
    jr z, .balloon
    ld e, a
    ld d, 0
    ld hl, TypeGuests
    add hl, de
    ld a, [hl]
    cp $FF
    ret z
    jp GiveColours
.balloon
    FIELD A_EXTRA
    ld a, [hl]
    and 3
    sub 2
    ret c
    add GUEST_GREENBALLOON
    jp GiveColours

ClearActor::
    ld h, b
    ld l, c
    ld a, ACTOR_SIZE
.clear
    ld [hl], 0
    inc l
    dec a
    jr nz, .clear
    jp Unload

; every slot has its own tiles in the second bank
GiveTiles::
    ld a, b
    sub HIGH(wActors)
    ld h, a
    ld l, c
    ; (slot * 32 - 64) / 2
    srl h
    rr l
    ld a, l
    sub 32
    ld e, a
    FIELD A_TILE
    ld a, e
    ld [hl+], a
    ld [hl], $08
    ret

TypeClips:
    db $FF, $FF, CLIP_GNAWTY, CLIP_KRITTER, CLIP_KLUMP, CLIP_NECKY, $FF, CLIP_BARREL, CLIP_DKBARREL, CLIP_CONTINUE, CLIP_BALLOON, $FF
    db CLIP_SIGN_A, CLIP_KEG, $FF, CLIP_RAMBI_IDLE, CLIP_CRATE, CLIP_TOKEN_0, CLIP_STRAW, CLIP_WALL, CLIP_WALL_CLIFF, CLIP_TIRE
    db CLIP_HOARDSIGN, CLIP_CRITTER_BUTTERFLY, CLIP_CRITTER_BIRD, CLIP_CRITTER_LIZARD, CLIP_BLAST, CLIP_WARP, CLIP_REEL_0
TypeGuests:                         ; whose colours they need
    db $FF, $FF, GUEST_GNAWTY, GUEST_KRITTER, GUEST_KLUMP, GUEST_NECKY, $FF, $FF, $FF, $FF, $FF, $FF
    db $FF, GUEST_KEG, $FF, GUEST_RAMBI, $FF, $FF, $FF, $FF, $FF, GUEST_TIRE
    db $FF, GUEST_CRITTER, GUEST_CRITTER, GUEST_CRITTER, $FF, $FF, $FF

; bc = actor: it goes, a = what happens to its place in the list
Release::
    ld e, a
    FIELD A_OBJ
    ld a, [hl]
    cp $FF
    jr z, .no_place
    push de
    ld e, a
    ld d, 0
    ld hl, wObjectFlags
    add hl, de
    pop de
    ld [hl], e
.no_place
    call SlotNumber
    ld hl, wThrown
    cp [hl]
    jr nz, .other
    ld [hl], 0
.other
    xor a
    ld [bc], a
    ret

; bc = actor -> a = its slot
SlotNumber::
    ld a, c
    swap a
    srl a
    and 7
    ld l, a
    ld a, b
    sub HIGH(wActors)
    add a
    add a
    add a
    or l
    ret

; ---- every frame

UpdateObjects::
    ld bc, wActors + 2 * ACTOR_SIZE
.next
    ld a, [bc]
    or a
    jr z, .free
    push bc
    call UpdateObject
    pop bc
.free
    ld hl, ACTOR_SIZE
    add hl, bc
    ld b, h
    ld c, l
    ld a, l
    cp LOW(wActors + ACTOR_COUNT * ACTOR_SIZE)
    jr nz, .next
    ret

UpdateObject:
    ld a, [bc]
    cp TYPE_RAMBI
    jp z, Rambi
    FIELD A_STATE
    ld a, [hl]
    cp OBJ_HELD
    jp z, Held
    ; out of sight?
    FIELD A_X + 1
    ld a, [hl+]
    ld e, a
    ld d, [hl]
    ld hl, 60
    call InView
    jr c, .near
    dec h                           ; some more room on the right than where objects start
    ld a, OBJECT_LEFT
    jr nz, Release
    ld a, l
    cp 32
    ld a, OBJECT_LEFT
    jr nc, Release
.near
    FIELD A_Y + 2
    ld a, [hl]
    cp 1
    ld a, OBJECT_USED
    jp z, Release
    call Animate
    FIELD A_STATE
    ld a, [hl]
    cp OBJ_DEAD
    jp z, Dead
    cp OBJ_POOF
    jp z, Poof
    cp OBJ_POP
    jp z, PopFlight
    ld a, [bc]
    call JumpTable
    dw .none, .none, Walker, Walker, Walker, Necky, Nut, Barrel, Barrel, Continue, Balloon, Letter, .none
    dw Barrel, Bunch, .none, Crate, Token, Straw, Wall, Cliff, Tire, .none, Butterfly, Bird, Lizard, Blast, .none, Reel
.none
    ret

Dead:
    ld a, DEAD_GRAVITY
    call Fall
    call MoveX
    jp MoveY

Poof:
    FIELD A_END
    ld a, [hl]
    or a
    ret z
    ld a, OBJECT_USED
    jp Release

; bc = object, d = reach to both sides, e = its height -> carry set if the leader touches it,
; wDepth = how deep his feet are below its top
TouchLeader::
    push bc
    FIELD A_X + 1
    ld a, [wActors + A_X + 1]
    sub [hl]
    ld c, a
    inc l
    ld a, [wActors + A_X + 2]
    sbc [hl]
    jr z, .right
    inc a
    jr nz, .no
    ; to the left: 1-256 pixels
    xor a
    sub c
    jr z, .no
    ld c, a
.right
    ld a, c
    cp d
    jr nc, .no
    pop bc
    push bc
    FIELD A_Y + 2
    ld a, [wActors + A_Y + 2]
    or [hl]
    jr nz, .no
    dec l
    ld a, [wActors + A_Y + 1]
    sub [hl]
    jr c, .above
    ; the feet are lower than those of the object
    ld b, a
    ld a, [wActors + A_STATE]
    cp KONG_LEAP
    jr z, .jumps
    cp KONG_AIR
.jumps
    ld c, 11
    jr nz, .small
    ld c, 21
.small
    ld a, b
    cp c
    jr nc, .no
    add e
    jr .yes
.above
    add e                           ; carry: less than the height above
    jr nc, .no
.yes
    ld [wDepth], a
    pop bc
    scf
    ret
.no
    pop bc
    and a
    ret

; ---- enemies

EnemySizes:                         ; reach, height, how deep the feet may be in it for a jump on its head
    db 14, 11, 8                    ; Gnawty
    db 13, 19, 14                   ; Kritter
    db 15, 25, 18                   ; Klump
    db 15, 12, 9                    ; Necky

Walker:
    FIELD A_STATE
    ld a, [hl]
    cp OBJ_HIT
    jr nz, .walks
    FIELD A_TIMER
    dec [hl]
    ret nz
    FIELD A_STATE
    ld [hl], OBJ_NORMAL
    ld a, CLIP_KLUMP
    call StartClip
.walks
    call Stand
    jr c, .on_ground
    call Drop
    jr .way
.on_ground
    call KeepWay
.way
    call MoveAlong
    call c, TurnBack
    jp Contact

; bc = object: it turns round at the ends of its way
KeepWay::
    FIELD A_LEFT
    ld a, [hl+]
    ld e, a
    ld a, [hl+]
    ld d, a
    ld a, [hl+]
    cp e
    jr nz, .has_way
    ld a, [hl]
    cp d
    ret z                           ; both the same: it simply walks on
.has_way
    FIELD A_VX + 1
    bit 7, [hl]
    jr nz, .left
    FIELD A_RIGHT
    ld a, [hl+]
    ld e, a
    ld d, [hl]
.left
    ; de = the end it walks to
    FIELD A_X + 1
    ld a, [hl+]
    sub e
    ld a, [hl]
    sbc d
    rra                             ; carry (x < end) to bit 7
    FIELD_KEEP A_VX + 1
    xor [hl]
    bit 7, a
    ret nz
    jr TurnRound

; the wall stopped it: MoveAlong set the speed to 0, take it from the flip and the list
TurnBack:
    FIELD A_TICK                    ; keep walking the other way with the speed of the list
    call ListSpeed
    ld e, a
    FIELD A_FLIP
    ld a, [hl]
    xor $20
    ld [hl], a
    ld d, 0
    jr z, .right
    xor a
    sub e
    ld e, a
    ld d, $FF
.right
    FIELD A_VX
    ld a, e
    ld [hl+], a
    ld [hl], d
    ret

; -> a = speed from the level's list
ListSpeed:
    USEBANK Objects_BANK
    FIELD A_OBJ
    ld l, [hl]
    ld h, 0
    add hl, hl
    add hl, hl
    add hl, hl
    ld de, Objects + 5
    add hl, de
    ld a, [hl]
    ret

TurnRound:
    FIELD A_VX
    xor a
    sub [hl]
    ld [hl+], a
    ld a, 0
    sbc [hl]
    ld [hl], a
    FIELD A_FLIP
    ld a, [hl]
    xor $20
    ld [hl], a
    ret

; fall and land
Drop::
    FIELD A_Y + 1
    ld a, [hl]
    ld [wOldY], a
    ld a, GRAVITY
    call Fall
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
    FIELD A_VY
    xor a
    ld [hl+], a
    ld [hl], a
    scf
    ret

; an enemy and what may touch it: first a barrel that was thrown, then the leading Kong
Contact:
    call HitByBarrel
    ret c
    ld a, [bc]
    cp TYPE_GNAWTY
    jr nz, .no_slap
    call Slapped
    jp c, Kill
.no_slap
    FIELD A_STATE
    ld a, [hl]
    cp OBJ_HIT
    ret z
    ld a, [bc]
    sub TYPE_GNAWTY
    ld e, a
    add a
    add e
    ld e, a
    ld d, 0
    ld hl, EnemySizes
    add hl, de
    ld d, [hl]
    inc hl
    ld e, [hl]
    inc hl
    ld a, [hl]
    ld [wHead], a
    ld a, [wRiding]
    or a
    jr z, .on_foot
    push de
    ld a, d                         ; as far as Rambi's horn reaches
    add 12
    ld d, a
    ld a, e
    add 7
    ld e, a
    call TouchLeader
    pop de
    ret nc
    jr .touched
.on_foot
    call TouchLeader
    ret nc
.touched
    ld a, [wActors + A_STATE]
    cp KONG_LOST
    ret nc
    ld a, [wRiding]
    or a
    jr nz, .meets_rambi
    ld a, [wActors + A_STATE]
    cp KONG_ROLL
    jp z, .rolled
    cp KONG_AIR
    jp nz, .hurts
    ld a, [wDepth]
    ld hl, wHead
    cp [hl]
    jp nc, .hurts
    call BounceLeader
    ld a, [bc]
    cp TYPE_KLUMP
    jp nz, Kill
    ld a, [wLeadKong]
    or a
    jp z, Kill
    ; Diddy is too light for Klump's helmet: he is thrown back
    ld hl, wActors + A_VX + 1
    bit 7, [hl]
    ld de, -($200 * 2 / 3)
    jr z, .to_the_left
    ld de, $200 * 2 / 3
.to_the_left
    ld a, d
    ld [hl-], a
    ld [hl], e
    ld hl, wActors + A_VY
    ld a, LOW(-($300 * 2 / 3))
    ld [hl+], a
    ld [hl], HIGH(-($300 * 2 / 3))
    FIELD A_STATE
    ld [hl], OBJ_HIT
    FIELD A_TIMER
    ld [hl], 40
    SOUND SFX_BLOCKED
    ld a, CLIP_KLUMP_HIT
    jp StartClip
.meets_rambi
    ; the horn is in front
    FIELD A_X + 1
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    ld a, [wActors + A_X + 1]
    ld e, a
    ld a, l
    sub e
    ld a, [wActors + A_X + 2]
    ld e, a
    ld a, h
    sbc e
    sbc a                           ; $FF: the enemy is on the left
    ld hl, wActors + A_FLIP
    xor [hl]
    and $20
    jr nz, .behind
    call Kill
    ld de, -CHARGE_HIT
    ld a, RIDECHARGE
    jr .up
.behind
    ; the horn is not there: only the rider himself can touch. From above he wins against all of them
    call TouchLeader
    ret nc
    ld a, [wActors + A_STATE]
    cp KONG_LEAP
    jr nz, .hurts
    ld a, [wDepth]
    ld hl, wHead
    cp [hl]
    jr nc, .hurts
    call Kill
    ld de, -RIDE_JUMP
    ld a, RIDEJUMP
.up
    push bc
    ld bc, wActors
    call RambiUp
    pop bc
    ret
.hurts
    ld a, [bc]
    cp TYPE_NECKY                   ; he only throws, touching him does no harm
    ret z
    jp HurtLeader
.rolled
    call RollOn
; bc = enemy
Kill::
    SOUND SFX_STOMP
    FIELD A_STATE
    ld [hl], OBJ_DEAD
    FIELD A_VX
    xor a
    ld [hl+], a
    ld [hl+], a
    ld a, LOW(-DEAD_JUMP)
    ld [hl+], a
    ld [hl], HIGH(-DEAD_JUMP)
    FIELD A_CLIP
    ld a, [bc]
    ld e, a
    ld d, 0
    ld hl, TypeClips
    add hl, de
    ld a, [hl]
    inc a                           ; the falling clip follows the walking one
    jp StartClip

; bc = enemy -> carry set if a barrel hit it, thrown or in the hands
HitByBarrel:
    ld d, 12
    ld e, 34
    call BarrelNear
    ret nc
    xor a
    call UseBarrel
    call Kill
    scf
    ret

; bc = object, d = how far below it a barrel may be, e = that and how far above -> carry set if one is there,
; thrown or in the hands
BarrelNear::
    ld a, [wThrown]
    or a
    jr nz, .barrel
    ld a, [wHeld]
    or a
    ret z
.barrel
    ld [wHitting], a
    push de
    call SlotAddress
    ld a, l
    add A_X + 1
    ld l, a
    push hl
    FIELD A_X + 1
    ld d, h
    ld e, l
    pop hl
    ; hl = the barrel's x, de = the object's x
    ld a, [de]
    sub [hl]
    ld [wNear], a
    inc e
    inc l
    ld a, [de]
    sbc [hl]
    ld a, [wNear]
    jr nc, .right
    cpl
    inc a
.right
    cp 16
    jr nc, .no
    inc e
    inc e
    inc l
    inc l
    ld a, [de]
    sub [hl]
    pop de
    add d
    cp e
    ret
.no
    pop de
    and a
    ret

; the barrel that BarrelNear found hit something. a = 1: something so hard that even a plain barrel breaks
UseBarrel::
    ld [wHard], a
    push bc
    ld a, [wHitting]
    call SlotAddress
    ld b, h
    ld c, l
    ld a, [bc]
    cp TYPE_KEG                     ; steel does not break
    jr z, .out
    ld a, [wHitting]
    ld hl, wHeld
    cp [hl]
    jr z, .in_hands
    ; a plain barrel rolls on, the one with the other Kong breaks
    ld a, [wHard]
    or a
    jr nz, .breaks
    ld a, [bc]
    cp TYPE_DKBARREL
    jr nz, .out
    jr .breaks
.in_hands
    ld [hl], 0
    ld a, [wActors + A_STATE]
    cp KONG_PICKUP
    jr z, .free
    cp KONG_THROW
    jr nz, .breaks
.free
    ld a, KONG_GROUND
    ld [wActors + A_STATE], a
.breaks
    call BreakBarrel
.out
    pop bc
    ret

; he stands on his ledge, looks to the left and throws nuts
Necky:
    FIELD A_FLAGS
    ld a, [hl]
    or a
    jr nz, .begun
    inc [hl]
    FIELD A_TIMER
    ld [hl], NECKY_THIRD + 1        ; he only waits at first
.begun
    FIELD A_TIMER
    ld a, [hl]
    ld de, -NUT_SPEED
    or a
    jr z, .throws
    ld de, 0
    cp NECKY_SECOND
    jr z, .throws
    ld de, NUT_SPEED
    cp NECKY_THIRD
    jr nz, .count
.throws
    push de
    ld a, CLIP_NECKY
    call StartClip
    pop de
    call ThrowNut
.count
    FIELD A_TIMER
    inc [hl]
    ld a, [hl]
    cp NECKY_CYCLE
    jp nz, Contact
    ld [hl], 0
    jp Contact

; bc = Necky, de = speed sideways
ThrowNut:
    push bc
    push bc
    call FreeSlot
    pop hl
    jr nc, .full
    push de
    push hl
    call ClearActor
    pop de                          ; Necky
    ld a, TYPE_NUT
    ld [bc], a
    FIELD A_X
    ld a, e
    or A_X
    ld e, a
    REPT 6
        ld a, [de]
        inc e
        ld [hl+], a
    ENDR
    pop de
    ld a, e
    ld [hl+], a                     ; A_VX
    ld a, d
    ld [hl+], a
    ld a, LOW(-NUT_JUMP)
    ld [hl+], a
    ld [hl], HIGH(-NUT_JUMP)
    FIELD A_OBJ
    ld [hl], $FF
.full
    pop bc
    ret

Nut:
    FIELD A_STATE
    ld a, [hl]
    or a
    jr nz, .bounced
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
    ld a, NUT_GRAVITY
    call Fall
    call MoveX
    call MoveY
    FIELD A_VY + 1
    bit 7, [hl]
    jr nz, .harm
    call GroundPassed
    jr nc, .harm
    FIELD A_STATE
    ld [hl], OBJ_HIT
    FIELD A_VY
    ld a, LOW(-NUT_BOUNCE)
    ld [hl+], a
    ld [hl], HIGH(-NUT_BOUNCE)
    ret
.bounced
    ld a, DEAD_GRAVITY
    call Fall
    call MoveX
    call MoveY
    FIELD A_VX
    ld a, [hl+]
    or [hl]
    ret nz                          ; only the one that goes straight up is still dangerous
.harm
    ld d, 11
    ld e, 5
    call TouchLeader
    ret nc
    jp HurtLeader

; ---- barrels

; where the barrel is in the hands: forward, up. One pair per step of the clip or per two frames of the throw
PickUpDK:
    db 10,2, 10,2, 12,4, 13,6, 14,9, 15,12, 15,15, 17,18, 15,21, 7,23, 5,24, 5,24
PickUpDiddy:
    db 8,3, 8,3, 7,5, 6,4, 5,4
ThrowDK:
    db 3,25, -1,27, -6,28, -11,27, -15,26, -19,23, -18,23, -17,23, -15,24, -14,25, -11,27, -4,30, 5,29
ThrowDiddy:
    db 4,5, 3,5, 1,5, -1,5, -4,5, -7,5, -10,5, -11,5

Held:
    ld a, [wActors + A_STATE]
    cp KONG_THROW
    jr z, .throw
    cp KONG_PICKUP
    ld a, [wActors + A_POS]
    jr z, .pick_up
    ld a, 255
.pick_up
    ld e, a
    ld a, [wLeadKong]
    or a
    ld hl, PickUpDK
    ld d, 11
    jr z, .least
    ld hl, PickUpDiddy
    ld d, 4
    jr .least
.throw
    ld a, [wActors + A_TIMER]
    ld e, a
    ld a, [wLeadKong]
    or a
    ld hl, ThrowDK
    ld a, 24
    ld d, 12
    jr z, .dk
    ld hl, ThrowDiddy
    ld a, 15
    ld d, 7
.dk
    sub e
    srl a
    ld e, a
.least
    ld a, e
    cp d
    jr c, .index
    ld a, d
.index
    add a
    ld e, a
    ld d, 0
    add hl, de
    ld a, [hl+]
    ld e, a
    ld a, [hl]
    ld [wUp], a
    ld a, [wActors + A_FLIP]
    or a
    jr z, .right
    xor a
    sub e
    ld e, a
.right
    ld a, e
    rla
    sbc a
    ld d, a
    ld a, [wActors + A_X + 1]
    ld l, a
    ld a, [wActors + A_X + 2]
    ld h, a
    add hl, de
    ld d, h
    ld e, l
    FIELD A_X + 1
    ld a, e
    ld [hl+], a
    ld [hl], d
    ld a, [wUp]
    ld e, a
    ld a, [wActors + A_Y + 1]
    sub e
    ld e, a
    ld a, [wActors + A_Y + 2]
    sbc 0
    ld d, a
    FIELD A_Y + 1
    ld a, e
    ld [hl+], a
    ld [hl], d
    ret

; bc = barrel that falls out of the hands of a Kong who was hit
DropBarrel::
    call SlotNumber
    ld [wThrown], a
    FIELD A_STATE
    ld [hl], OBJ_THROWN
    FIELD A_VX
    xor a
    ld [hl+], a
    ld [hl], 1
    inc l
    ld [hl+], a
    ld [hl], a
    FIELD A_TIMER
    ld [hl], a
; bc = barrel: the picture of its kind when it rolls
RollClip::
    ld a, [bc]
    cp TYPE_KEG
    ld a, CLIP_BARREL_ROLL
    jp nz, SetClip
    ld a, CLIP_KEG_ROLL
    jp SetClip

Barrel:
    FIELD A_STATE
    ld a, [hl]
    cp OBJ_THROWN
    ret nz
    FIELD A_TIMER
    inc [hl]
    jr nz, .slower
    dec [hl]
.slower
    ; down to the speed it keeps
    FIELD A_VX + 1
    ld a, [hl-]
    ld de, BARREL_ROLLS
    bit 7, a
    jr z, .right
    cpl
    ld de, -BARREL_ROLLS
.right
    cp HIGH(BARREL_ROLLS)
    ld a, BARREL_BRAKE
    call nc, Approach
    ; A_FLAGS = 1: it rolls on the ground
    FIELD A_FLAGS
    ld a, [hl]
    or a
    jr z, .flies
    call Stand
    jr c, .along
    FIELD A_FLAGS
    ld [hl], 0
.flies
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
    ld a, BARREL_GRAVITY
    call Fall
    call MoveY
    FIELD A_VY + 1
    bit 7, [hl]
    jr nz, .along
    call GroundPassed
    jr nc, .along
    ld e, a
    FIELD A_Y
    xor a
    ld [hl+], a
    ld [hl], e
    call Fragile
    jr z, BreakBarrel
    ; back up with half the speed
    FIELD A_VY + 1
    srl [hl]
    dec l
    rr [hl]
    ld a, [hl+]
    cp $40
    ld a, [hl]
    sbc 0
    jr c, .rolls
    dec l
    xor a
    sub [hl]
    ld [hl+], a
    ld a, 0
    sbc [hl]
    ld [hl], a
    jr .along
.rolls
    xor a
    ld [hl-], a
    ld [hl], a
    FIELD A_FLAGS
    ld [hl], 1
.along
    ld a, [bc]
    cp TYPE_KEG
    jr z, .keg
    call MoveAlong
    ret nc
    jr BreakBarrel
.keg
    ; a wall sends it back
    FIELD A_VX
    ld a, [hl+]
    ld e, a
    ld d, [hl]
    push de
    call MoveAlong
    pop de
    ret nc
    FIELD A_VX
    ld a, e
    ld [hl+], a
    ld [hl], d
    jp TurnRound

; -> zero flag set if the barrel breaks on the ground: the one with the other Kong, but not at once
Fragile:
    FIELD A_TIMER
    ld a, [hl]
    cp 5
    jr c, .no
    ld a, [bc]
    cp TYPE_DKBARREL
    ret
.no
    or 1
    ret

; bc = barrel: it bursts
BreakBarrel::
    SOUND SFX_BREAK
    FIELD A_STATE
    ld [hl], OBJ_POOF
    xor a
    ld [wThrown], a
    ld a, [bc]
    cp TYPE_DKBARREL
    ld a, CLIP_POOF
    jp nz, StartClip
    call StartClip
    ld a, [wPartner]
    or a
    ret nz
    ld a, [wActors + A_STATE]
    cp KONG_LOST
    ret nc
    ; the other Kong flies out of it to the leader
    FIELD A_X + 1
    ld a, [hl+]
    ld d, [hl]
    ld e, a
    push de
    FIELD A_Y + 1
    ld a, [hl+]
    ld d, [hl]
    ld e, a
    push de
    call JoinPartner
    ld hl, wActors + ACTOR_SIZE + A_Y + 1
    pop de
    ld a, e
    ld [hl+], a
    ld [hl], d
    ld hl, wActors + ACTOR_SIZE + A_X + 1
    pop de
    ld a, e
    ld [hl+], a
    ld [hl], d
    SOUND SFX_LETTER
    jp FlyTo

; ---- things to touch

Continue:
    ld d, 16
    ld e, 14
    call TouchLeader
    ret nc
    ld a, 1
    ld [wCheckpoint], a
    FIELD A_X + 1
    ld a, [hl+]
    ld [wCheckpointX], a
    ld a, [hl]
    ld [wCheckpointX + 1], a
    SOUND SFX_CHECKPOINT
    FIELD A_STATE
    ld [hl], OBJ_POOF
    ld a, CLIP_POOF
    jp StartClip

Balloon:
    ld d, 15
    ld e, 14
    call TouchLeader
    ret nc
    FIELD A_EXTRA
    ld a, [hl]
    and 3
    call GiveLives
    ld a, OBJECT_USED
    jp Release

; a = number
GiveLives::
    ld hl, wLives
    add [hl]
    cp 100
    jr c, .ok
    ld a, 99
.ok
    ld [hl], a
    ld a, 180
    ld [wShowCounters], a
    SOUND SFX_LIFE
    ret

Letter:
    ld d, 17
    ld e, 13
    call TouchLeader
    ret nc
    FIELD A_EXTRA
    ld a, [hl]
    and 3
    ld e, a
    ld a, 1
    jr z, .bit
.shift
    add a
    dec e
    jr nz, .shift
.bit
    ld hl, wLetters
    or [hl]
    ld [hl], a
    ld a, 180
    ld [wShowLetters], a
    SOUND SFX_LETTER
    ld a, [wLetters]
    cp 15
    ld a, 1
    call z, GiveLives
    ld a, OBJECT_USED
    jp Release

; ---- bananas

; hl = entry of banana number c -> carry set if it is there and near the screen, de = x from the left edge + 8
BananaPlace::
    ld a, [hl+]
    ld e, a
    ld a, [hl+]
    ld d, a
    push hl
    ld hl, 8
    call InView
    ld d, h
    ld e, l
    pop hl
    ret nc
    push hl
    ld h, HIGH(wBananaTaken)
    ld a, LOW(wBananaTaken)
    add c
    ld l, a
    ld a, [hl]
    pop hl
    cp 1
    ret

; -> hl = entry of the room's first banana, c = its number, b = how many there are; zero flag if none
FirstBanana:
    ld a, [wRoom + ROOM_FIRST_BANANA]
    ld c, a
    ld l, a
    ld h, 0
    add hl, hl
    add hl, hl
    ld de, BananaList
    add hl, de
    ld a, [wRoom + ROOM_BANANAS]
    ld b, a
    or a
    ret

UpdateBananas::
    USEBANK BananaList_BANK
    ld a, [wActors + A_STATE]
    cp KONG_LOST
    ret z
    cp KONG_WALKS                   ; perhaps far outside the picture
    ret z
    call FirstBanana
    ret z
.next
    call BananaPlace
    jr nc, .far
    ; de = x on the screen + 8
    ld a, [wActors + A_X + 1]
    ld d, a
    ld a, [wCameraX]
    ld [wNear], a
    push hl
    ld a, d
    ld hl, wNear
    sub [hl]
    pop hl
    add 8
    sub e
    jr nc, .right
    cpl
    inc a
.right
    cp 13
    jr nc, .far
    ld a, [wActors + A_Y + 2]
    or a
    jr nz, .far
    ld a, [wActors + A_Y + 1]
    add 6
    sub [hl]
    jr c, .far
    cp 36
    jr nc, .far
    ; taken
    push hl
    push bc
    ld a, [hl+]
    ld d, [hl]
    ld h, HIGH(wBananaTaken)
    ld a, LOW(wBananaTaken)
    add c
    ld l, a
    ld [hl], 1
    ld a, d
    or a
    ld a, 1
    jr z, .one
    ld a, 10
.one
    call GiveBananas
    pop bc
    pop hl
.far
    inc hl
    inc hl
    inc c
    dec b
    jr nz, .next
    ret

; a = number
GiveBananas::
    ld hl, wBananas
    add [hl]
    ld [hl], a
    ld a, 120
    ld [wShowCounters], a
    SOUND SFX_BANANA
    ld a, [hl]
    sub 100
    ret c
    ld [hl], a
    ld a, 1
    jp GiveLives

DrawBananas::
    USEBANK BananaList_BANK
    ldh a, [hFrames]
    rrca
    rrca
    rrca
    and 3
    add STILL_BANANA0
    ld [wBananaStill], a
    call FirstBanana
    ret z
.next
    call BananaPlace
    jr nc, .far
    ld a, e
    cp 176
    jr nc, .far
    ldh [hDrawX], a
    xor a
    ldh [hDrawX + 1], a
    ld a, [wCameraY]
    ld d, a
    ld a, [hl]
    sub d
    jr c, .far
    add 16
    jr c, .far
    ldh [hDrawY], a
    push hl
    push bc
    inc hl
    ld a, [hl]
    or a
    ld a, STILL_BUNCH
    jr nz, .bunch
    ld a, [wBananaStill]
.bunch
    call DrawStill
    USEBANK BananaList_BANK
    pop bc
    pop hl
.far
    inc hl
    inc hl
    inc c
    dec b
    jr nz, .next
    ret

; ---- counters at the top: shown for a while when something changes, and during a pause

UpdateCounters::
    ld hl, wShowCounters
    ld a, [hl]
    or a
    jr z, .letters
    dec [hl]
.letters
    ld hl, wShowLetters
    ld a, [hl]
    or a
    ret z
    dec [hl]
    ret

DrawCounters::
    xor a
    ldh [hDrawX + 1], a
    ldh [hDrawY + 1], a
    ld a, [wPaused]
    ld hl, wShowCounters
    or [hl]
    jr z, .letters
    ld a, 32
    ldh [hDrawY], a
    ld a, 20
    ldh [hDrawX], a
    ld a, STILL_BANANA0
    call DrawStill
    ld a, 34
    ldh [hDrawX], a
    ld a, [wBananas]
    call DrawNumber
    ld a, 136
    ldh [hDrawX], a
    ld a, STILL_HEAD
    call DrawStill
    ld a, 150
    ldh [hDrawX], a
    ld a, [wLives]
    call DrawNumber
.letters
    ld a, [wPaused]
    ld hl, wShowLetters
    or [hl]
    ret z
    ld a, 36
    ldh [hDrawY], a
    ld b, 4
    ld a, [wLetters]
    ld c, a
    ld d, 62
.letter
    push bc
    push de
    srl c
    jr nc, .missing
    ld a, d
    ldh [hDrawX], a
    ld a, STILL_LETTER_G + 1
    sub b
    call DrawStill
.missing
    pop de
    pop bc
    srl c
    ld a, d
    add 17
    ld d, a
    dec b
    jr nz, .letter
    ret

; a = 0-99 at hDrawX, hDrawY
DrawNumber:
    ld e, 0
.tens
    cp 10
    jr c, .ones
    sub 10
    inc e
    jr .tens
.ones
    push af
    ld a, e
    add STILL_DIGIT0
    call DrawStill
    ldh a, [hDrawX]
    add 9
    ldh [hDrawX], a
    pop af
    add STILL_DIGIT0
    jp DrawStill

SECTION "banana flags", WRAM0, ALIGN[6]
wBananaTaken::  ds BANANA_COUNT
SECTION "object variables", WRAM0
wSpawnAll::     db
wSpawnIndex:    db
wFlag:          db
wType::         db
wEnds:          ds 4
wDepth:         db
wNear::         db
wUp:            db
wHead:          db
wHitting:       db
wHard:          db
wBananaStill:   db
wShowCounters:: db
wShowLetters::  db
