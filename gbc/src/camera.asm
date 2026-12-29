; The camera follows the leading Kong and stays within the limits of the level
INCLUDE "common.inc"

DEF CAMERA_FASTEST EQU $2C0         ; 1/256 pixels per frame

SECTION "camera", ROM0

; -> de = where it wants to be, sideways
WantedX:
    ld a, [wActors + A_FLIP]
    or a
    ld de, -CAMERA_RIGHT
    jr z, .right
    ld de, -CAMERA_LEFT
.right
    ld a, [wActors + A_X + 1]
    ld l, a
    ld a, [wActors + A_X + 2]
    ld h, a
    add hl, de
    ; within the room
    ld a, [wRoom + ROOM_CAMERA_LEFT]
    ld e, a
    ld a, [wRoom + ROOM_CAMERA_LEFT + 1]
    ld d, a
    bit 7, h
    ret nz
    ld a, l
    sub e
    ld a, h
    sbc d
    ret c
    ld a, [wRoom + ROOM_CAMERA_RIGHT]
    ld e, a
    ld a, [wRoom + ROOM_CAMERA_RIGHT + 1]
    ld d, a
    ld a, l
    sub e
    ld a, h
    sbc d
    ret nc
    ld d, h
    ld e, l
    ret

; -> a = where it wants to be, up and down
WantedY:
    ; it stays while he jumps, unless he comes down lower
    ld hl, wTakeOff
    ld a, [wActors + A_STATE]
    cp KONG_LEAP
    jr z, .jumps
    cp KONG_AIR
.jumps
    ld a, [wActors + A_Y + 1]
    jr nz, .follow
    ld a, [wActors + A_Y + 2]
    or a
    ld a, [hl]
    jr nz, .take
    ld a, [wActors + A_Y + 1]
    cp [hl]
    jr nc, .follow
    ld a, [hl]
.follow
    ld [hl], a
.take
    ld b, a
    sub CAMERA_FEET
    jr nc, .ok
    xor a
.ok
    ld c, a
    ; the limits at the middle of the screen
    USEBANK CameraTop_BANK
    ld hl, wCameraX
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    ld de, 80
    add hl, de
    REPT 3
        srl h
        rr l
    ENDR
    ld de, CameraTop
    add hl, de
    ld a, b                         ; who gets above the upper limit takes the camera with him
    cp [hl]
    ld a, c
    jr c, .low_enough
    cp [hl]
    jr nc, .low_enough
    ld a, [hl]
.low_enough
    ld de, CameraBottom - CameraTop
    add hl, de
    cp [hl]
    ret c
    ld a, [hl]
    ret

; at once, for the start of the level
CameraJump::
    call WantedX
    ld a, e
    ld [wCameraX], a
    ld a, d
    ld [wCameraX + 1], a
    call WantedY
    ld [wCameraY], a
    jr SetScroll

UpdateCamera::
    ld a, [wActors + A_STATE]
    cp KONG_LOST
    ret z
    cp KONG_WALKS
    ret z
    call WantedX
    ; the distance in 1/256 pixels, an eighth of it is done: 24 bits, a:h:l
    ld hl, wCameraXF
    ld a, [wActors + A_X]
    sub [hl]
    ld c, a
    inc hl
    ld a, e
    sbc [hl]
    ld b, a
    inc hl
    ld a, d
    sbc [hl]
    ld h, b
    ld l, c
    ld d, a                         ; the sign
    bit 7, a
    jr z, .right
    xor a
    sub l
    ld l, a
    ld a, 0
    sbc h
    ld h, a
    ld a, 0
    sbc d
.right
    or a
    jr nz, .fast
    ld a, h
    cp HIGH(CAMERA_FASTEST * 8)
    jr c, .slow
.fast
    ld hl, CAMERA_FASTEST * 8
.slow
    REPT 3
        srl h
        rr l
    ENDR
    ld a, h
    or l
    jr z, .vertical
    ld b, h
    ld c, l
    ld hl, wCameraXF
    bit 7, d
    jr nz, .left
    ld a, [hl]
    add c
    ld [hl+], a
    ld a, [hl]
    adc b
    ld [hl+], a
    jr nc, .vertical
    inc [hl]
    jr .vertical
.left
    ld a, [hl]
    sub c
    ld [hl+], a
    ld a, [hl]
    sbc b
    ld [hl+], a
    jr nc, .vertical
    dec [hl]
.vertical
    call WantedY
    ld hl, wCameraY
    sub [hl]
    jr z, SetScroll
    jr c, .up
    call UpStep
    add [hl]
    ld [hl], a
    jr SetScroll
.up
    cpl
    inc a
    call UpStep
    ld e, a
    ld a, [hl]
    sub e
    ld [hl], a
SetScroll:
    ld a, [wCameraX]
    ldh [hScrollX], a
    ; the ground trembles
    ld hl, wShake
    ld a, [hl]
    or a
    jr z, .still
    dec [hl]
    and 2
.still
    ld hl, wCameraY
    add [hl]
    ldh [hScrollY], a
    ret

; a = distance -> an eighth, 1 to 4
UpStep:
    rrca
    rrca
    rrca
    and 31
    inc a
    cp 5
    ret c
    ld a, 4
    ret

SECTION "camera variables", WRAM0
wCameraXF:      db                  ; fraction
wCameraX::      dw
wCameraY::      db
