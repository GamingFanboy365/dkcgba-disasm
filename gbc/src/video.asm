; Everything that touches video memory
INCLUDE "common.inc"

SECTION "video", ROM0

; ---- once per frame

VBlank::
    push af
    push bc
    push de
    push hl
    ldh a, [hReady]
    or a
    jr z, .sound
    call hOamDma
    ldh a, [hScrollX]
    ldh [rSCX], a
    ldh a, [hScrollY]
    ldh [rSCY], a
    call FlushQueue
    ld a, [wColumnReady]
    or a
    call nz, WriteColumn
    ld a, [wFadeRequest]
    or a
    call nz, WriteColours
    ld a, [wGuestRequest]
    or a
    call nz, WriteGuestColours
    xor a
    ldh [hReady], a
    ldh a, [rLY]                    ; how close it was, for tests
    ld hl, wLatestLine
    cp 144
    jr c, .late
    cp [hl]
    jr c, .sound
    ld [hl], a
    jr .sound
.late
    ld [hl], $FF
.sound
    call Sound_Update
    ldh a, [hBank]
    ld [rROMB], a
    pop hl
    pop de
    pop bc
    pop af
    reti

; do the copies in the queue. An entry: ROM bank, source (high, low), target (high, low), video bank, length
FlushQueue::
    ldh a, [hQueued]
    or a
    ret z
    ld b, a
    ld hl, wQueue
.next
    ld a, [hl+]
    ld [rROMB], a
    ld a, [hl+]
    ldh [rVDMA1], a
    ld a, [hl+]
    ldh [rVDMA2], a
    ld a, [hl+]
    ldh [rVDMA3], a
    ld a, [hl+]
    ldh [rVDMA4], a
    ld a, [hl+]
    ldh [rVBK], a
    ld a, [hl+]
    ldh [rVDMA5], a
    inc l
    dec b
    jr nz, .next
    ret

; a = tiles, de = source, hl = target, c = ROM bank, b = video bank -> carry set if it was accepted
Upload::
    push af
    add 3
    ld [wCost], a
    ldh a, [hQueued]
    cp 31
    jr nc, .no
    ldh a, [hBudget]
    push hl
    ld hl, wCost
    sub [hl]
    pop hl
    jr c, .no
    ldh [hBudget], a
    push hl
    ldh a, [hQueued]
    add a
    add a
    add a
    ld l, a
    ld h, HIGH(wQueue)
    ld a, c
    ld [hl+], a
    ld a, d
    ld [hl+], a
    ld a, e
    ld [hl+], a
    pop de
    ld a, d
    ld [hl+], a
    ld a, e
    ld [hl+], a
    ld a, b
    ld [hl+], a
    pop af
    dec a
    ld [hl], a
    ld hl, hQueued
    inc [hl]
    scf
    ret
.no
    pop af
    and a
    ret

; screen off: at any time, waits for the end of the picture
ScreenOff::
    ldh a, [rLCDC]
    bit 7, a
    ret z
.wait
    ldh a, [rLY]
    cp 145
    jr nz, .wait
    xor a
    ldh [rLCDC], a
    ldh [hReady], a
    ldh [hQueued], a
    ld [wColumnReady], a
    ret

ScreenOn::
    xor a
    ld [wLatestLine], a
    ldh [rIF], a
    ld a, %10000111                 ; background tiles at $8800, sprites of 8 x 16
    ldh [rLCDC], a
    ret

; everything black: the scenes load in the dark and with the screen on, because a screen that is off is white
Darken::
    ld a, $80
    ldh [rBCPS], a
    ldh [rOCPS], a
    ld c, 64
    xor a
.colour
    ldh [rBCPD], a
    ldh [rOCPD], a
    dec c
    jr nz, .colour
    ret

; a = tiles, de = source, hl = target, c = ROM bank, b = video bank: load them, in as many frames as it takes.
; de and hl move on
LoadTiles::
    ld [wLeft], a
.part
    ld a, [wLeft]
    cp 64
    jr c, .size
    ld a, 64
.size
    push af
    push bc
    push de
    push hl
    call Upload
    pop hl
    pop de
    pop bc
    jr c, .done
    pop af
    push bc
    push de
    push hl
    call NextFrame
    pop hl
    pop de
    pop bc
    jr .part
.done
    pop af
    push bc
    ; tiles * 16
    ld c, a
    swap a
    ld b, a
    and $F0
    ld c, a
    ld a, b
    and $0F
    ld b, a
    add hl, bc
    ld a, e
    add c
    ld e, a
    ld a, d
    adc b
    ld d, a
    ; what is left
    ld a, c
    swap a
    ld c, a
    ld a, b
    swap a
    or c
    ld c, a
    ld a, [wLeft]
    sub c
    ld [wLeft], a
    pop bc
    jr nz, .part
    ret

ClearSprites::
    ld hl, wOam
    ld c, 160
    xor a
.loop
    ld [hl+], a
    dec c
    jr nz, .loop
    ret

; ---- colours: the tables hold eight steps from black to full

FadeIn::
    ld b, 1
.step
    ld a, b
    ld [wFadeRequest], a
    push bc
    ld a, 3
    call WaitFrames
    pop bc
    inc b
    ld a, b
    cp 9
    jr nz, .step
    ret

FadeOut::
    ld b, 7
.step
    ld a, b
    ld [wFadeRequest], a
    push bc
    ld a, 3
    call WaitFrames
    pop bc
    dec b
    jr nz, .step
    ret

WriteColours:
    dec a
    ld [wFadeStep], a
    ld b, a
    xor a
    ld [wFadeRequest], a
    ld a, [wFadeBank]
    ld [rROMB], a
    ld hl, wFadeTable
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    ; step * 128
    ld a, b
    srl a
    ld d, a
    ld a, 0
    rra
    ld e, a
    add hl, de
    ld a, $80
    ldh [rBCPS], a
    ldh [rOCPS], a
    ld c, LOW(rBCPD)
    REPT 64
        ld a, [hl+]
        ldh [c], a
    ENDR
    ld c, LOW(rOCPD)
    REPT 64
        ld a, [hl+]
        ldh [c], a
    ENDR
    ld a, 3
; palettes 5 and 6 of the sprites belong to whoever is about. a = which ones to write
WriteGuestColours:
    ld b, a
    xor a
    ld [wGuestRequest], a
    ld a, GuestColours_BANK
    ld [rROMB], a
    srl b
    push bc
    ld a, [wGuests]
    ld c, $80 | 5 * 8
    call c, .write
    pop bc
    srl b
    ret nc
    ld a, [wGuests + 1]
    ld c, $80 | 6 * 8
.write
    cp $FF
    ret z
    ld h, 0
    ld l, a
    ld a, c
    ldh [rOCPS], a
    ; guest * 64 + step * 8
    add hl, hl
    add hl, hl
    add hl, hl
    ld a, [wFadeStep]
    or l
    ld l, a
    add hl, hl
    add hl, hl
    add hl, hl
    ld de, GuestColours
    add hl, de
    ld c, LOW(rOCPD)
    REPT 8
        ld a, [hl+]
        ldh [c], a
    ENDR
    ret

; a = GUEST_*, bc = an actor who wears those colours: find him a palette
GiveColours::
    ld [wGuest], a
    ld hl, wGuests
    ld d, 1
    cp [hl]
    jr z, .mine
    inc hl
    inc d
    cp [hl]
    jr z, .mine
    ; one that nobody uses
    call ColoursUsed
    jr nc, .take
    dec d
    call ColoursUsed
    jr nc, .take
    ; the small animals of the scenery and the balloons make do with the colours of the bananas
    ld a, [wGuest]
    cp GUEST_CRITTER
    ret nc
    ; and give up theirs for somebody else
    ld a, [wGuests]
    cp GUEST_CRITTER
    jr nc, .evict
    inc d
    ld a, [wGuests + 1]
    cp GUEST_CRITTER
    jr nc, .evict
    cp GUEST_RAMBI
    jr nz, .take
    dec d
    jr .take
.evict
    ld hl, wActors + 2 * ACTOR_SIZE + A_ATTR
    ld e, ACTOR_COUNT - 2
.look
    ld a, [hl]
    and 3
    cp d
    jr nz, .other
    ld [hl], $08
.other
    call NextActor
    jr nz, .look
.take
    ld hl, wGuests
    ld a, d
    dec a
    add l
    ld l, a
    ld a, [wGuest]
    ld [hl], a
    ld hl, wGuestRequest
    ld a, [hl]
    or d
    ld [hl], a
.mine
    FIELD A_ATTR
    ld a, [hl]
    and $F8
    or d
    ld [hl], a
    ret

; d = palette, 1 or 2 -> carry set if an actor other than bc wears it
ColoursUsed:
    ld hl, wActors + 2 * ACTOR_SIZE + A_ATTR
    ld e, ACTOR_COUNT - 2
.look
    ld a, [hl]
    and 3
    cp d
    jr nz, .no
    ld a, l
    and $E0
    ld l, a
    cp c
    jr nz, .somebody
    ld a, h
    cp b
    jr z, .himself
.somebody
    ld a, [hl]                      ; A_TYPE
    or a
    jr z, .himself
    scf
    ret
.himself
    ld a, l
    or A_ATTR
    ld l, a
.no
    call NextActor
    jr nz, .look
    and a
    ret

; hl = field of an actor -> the same field of the next one, e counts down
NextActor:
    ld a, l
    add ACTOR_SIZE
    ld l, a
    jr nc, .same
    inc h
.same
    dec e
    ret

; ---- the level's background
; Video memory holds LOADED_COLUMNS columns of the level. Their tiles have fixed places, chosen by the converter so that
; tiles that can be there together never share one; wOwner* remember which tile is in each place.

LoadLevelPictures::
    ld de, StillTiles
    ld c, StillTiles_BANK
    ld hl, $8000 + FIRST_STILL * 16
    ld b, 0
    ld a, STILL_TILES
    call LoadTiles
    call NextFrame
    ld hl, wOwnerLow
    ld bc, $400
    ld d, $FF
.owner
    ld a, d
    ld [hl+], a
    dec bc
    ld a, b
    or c
    jr nz, .owner
    ld a, d
    ld [wGuests], a
    ld [wGuests + 1], a
    ret

; the column that should be the first one: one to the left of the screen. -> hl
FirstColumn:
    ld hl, wCameraX
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    REPT 3
        srl h
        rr l
    ENDR
    ; not beyond the room: next to it lies another one, whose tiles use the same places
    ld a, [wRoom + ROOM_FIRST_COLUMN]
    cp l
    jr nz, .inside
    ld a, [wRoom + ROOM_FIRST_COLUMN + 1]
    cp h
    ret z
.inside
    dec hl
    push de
    ld a, [wRoom + ROOM_LAST_COLUMN]
    ld e, a
    ld a, [wRoom + ROOM_LAST_COLUMN + 1]
    ld d, a
    ld a, l
    sub e
    ld a, h
    sbc d
    jr c, .ok
    ld h, d
    ld l, e
.ok
    pop de
    ret

; with the screen off: all columns around the camera
FillColumns::
    call FirstColumn
    ld a, l
    ld [wFirstColumn], a
    ld a, h
    ld [wFirstColumn + 1], a
    ld b, LOADED_COLUMNS
.column
    push bc
    push hl
    ld a, l
    ld [wColumn], a
    ld a, h
    ld [wColumn + 1], a
    xor a
    ld [wColumnRow], a
.again
    ld a, 32
    ld [wColumnTiles], a
    call ScanColumn
    ld a, [wColumnReady]
    push af
    call NextFrame
    pop af
    or a
    jr z, .again
    pop hl
    inc hl
    pop bc
    dec b
    jr nz, .column
    ld a, $FF
    ld [wColumnRow], a
    ret

; load what comes into view, some tiles per frame
StreamColumns::
    ld a, 11
    ld [wColumnTiles], a
    ld a, [wColumnRow]
    inc a
    jr nz, ScanColumn               ; one is under way
    call FirstColumn
    ld a, [wFirstColumn]
    ld e, a
    ld a, [wFirstColumn + 1]
    ld d, a
    ld a, l
    sub e
    ld b, a
    ld a, h
    sbc d
    ld c, a
    or b
    ret z
    bit 7, c
    jr nz, .left
    ld hl, LOADED_COLUMNS
    add hl, de
    inc de
    jr .start
.left
    dec de
    ld h, d
    ld l, e
.start
    ld a, e
    ld [wFirstColumn], a
    ld a, d
    ld [wFirstColumn + 1], a
    ld a, l
    ld [wColumn], a
    ld a, h
    ld [wColumn + 1], a
    xor a
    ld [wColumnRow], a

; go on with column wColumn at row wColumnRow
ScanColumn:
    ld hl, wColumn
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    ; bank: column / 128, address: the rest * 128
    add hl, hl
    ld a, h
    add Columns_BANK
    ldh [hBank], a
    ld [rROMB], a
    ld a, l
    srl a
    srl a
    ld h, a
    ld a, 0
    rra
    ld l, a
    ld a, h
    add HIGH(Columns)
    ld h, a
    ld a, [wColumnRow]
    or l
    ld l, a
.row
    ld e, [hl]                      ; place of the tile
    set 5, l
    ld a, [hl]
    and $08
    rrca
    rrca
    rrca
    ld b, a                         ; video bank
    add HIGH(wOwnerLow)
    ld d, a
    res 5, l
    set 6, l
    ld c, [hl]                      ; number of the tile, low byte
    ld a, [de]
    cp c
    jr nz, .load
    set 5, l
    inc d
    inc d
    ld a, [de]
    cp [hl]
    jr nz, .load_high
.same
    ld a, l
    and $80 | 31
    ld l, a
    inc l
    ld a, l
    and 31
    jr nz, .row
    jr .done

.load
    set 5, l
    inc d
    inc d
.load_high
    ; de = high byte of the owner, c = low byte of the number, [hl] = high byte
    ld a, [wColumnTiles]
    or a
    jr z, .pause
    ldh a, [hQueued]
    cp 24
    jr nc, .pause
    ld a, [wColumnTiles]
    dec a
    ld [wColumnTiles], a
    ldh a, [hBudget]
    sub 4
    ldh [hBudget], a
    ld a, [hl]
    ld [de], a
    dec d
    dec d
    ld a, c
    ld [de], a
    ld a, [hl]
    push hl
    push af
    ; the queue entry
    ldh a, [hQueued]
    add a
    add a
    add a
    ld l, a
    ld h, HIGH(wQueue)
    pop af
    ld d, a
    srl a
    srl a
    add Tiles_BANK
    ld [hl+], a
    ld a, d
    and 3
    swap a
    ld d, a
    ld a, c
    swap a
    and $0F
    or d
    add HIGH(Tiles)
    ld [hl+], a
    ld a, c
    swap a
    and $F0
    ld [hl+], a
    ; target: places 0-127 at $9000, 128-255 at $8800
    ld a, e
    swap a
    and $0F
    bit 7, e
    jr nz, .low_half
    or $10
.low_half
    or $80
    ld [hl+], a
    ld a, e
    swap a
    and $F0
    ld [hl+], a
    ld a, b
    ld [hl+], a
    ld [hl], 0
    ld hl, hQueued
    inc [hl]
    pop hl
    jr .same

.pause
    ld a, l
    and 31
    ld [wColumnRow], a
    ret

.done
    ; the whole column: its map entries go out in the same interrupt as the last tiles
    ld a, $FF
    ld [wColumnRow], a
    dec l
    ld a, l
    and $80
    ld l, a
    ld de, wColumnCells
    ld c, 64
.copy
    ld a, [hl+]
    ld [de], a
    inc e
    dec c
    jr nz, .copy
    ld a, [wColumn]
    and 31
    or $80
    ld [wColumnReady], a
    ret

WriteColumn:
    and 31
    ld l, a
    ld [wColumnPlace], a
    xor a
    ld [wColumnReady], a
    ldh [rVBK], a
    ld h, $98
    ld de, wColumnCells
    ld bc, 32
    REPT 32
        ld a, [de]
        ld [hl], a
        inc e
        add hl, bc
    ENDR
    ld a, 1
    ldh [rVBK], a
    ld a, [wColumnPlace]
    ld l, a
    ld h, $98
    REPT 32
        ld a, [de]
        ld [hl], a
        inc e
        add hl, bc
    ENDR
    ret

SECTION "upload queue", WRAM0, ALIGN[8]
wQueue::        ds 256
SECTION "tile owners", WRAM0, ALIGN[8]
wOwnerLow::     ds 512
wOwnerHigh::    ds 512
SECTION "video variables", WRAM0, ALIGN[6]
wColumnCells:   ds 64
wFirstColumn:   dw
wColumn:        dw
wColumnRow:     db                  ; $FF = no column under way
wColumnTiles:   db                  ; may still be loaded in this frame
wColumnReady::  db
wColumnPlace:   db
wCost:          db
wFadeRequest::  db                  ; step + 1
wFadeStep:      db
wFadeBank::     db
wFadeTable::    dw
wGuestRequest:: db
wGuest:         db
wLeft:          db
wGuests::       ds 2                ; GUEST_* who has palette 5 and 6, $FF = nobody
wLatestLine::   db
