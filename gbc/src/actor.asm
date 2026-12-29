; Movement, animation and drawing that all actors share. bc = the actor throughout
INCLUDE "common.inc"

SECTION "actors", ROM0

; ---- animation

; a = CLIP_*: start it, unless it runs already
SetClip::
    ld e, a
    FIELD A_CLIP
    ld a, [hl]
    cp e
    ret z
    ld a, e
; a = CLIP_*: start it from the beginning
StartClip::
    ld e, a
    FIELD A_CLIP
    ld a, e
    ld [hl+], a
    xor a
    ld [hl+], a                     ; A_POS
    ld [hl], a                      ; A_TICK
    FIELD A_END
    ld [hl], 0
    call ClipAddress
    inc hl
    inc hl
    ld e, [hl]
    push hl
    FIELD A_SPEED
    ld [hl], e
    pop hl
    inc hl
    jr SetFrame

; -> hl = the clip: steps, step to go on from or $FF, speed, pictures
ClipAddress:
    USEBANK Clips_BANK
    FIELD A_CLIP
    ld l, [hl]
    ld h, 0
    add hl, hl
    ld de, Clips
    add hl, de
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    ret

; hl = address of the picture number
SetFrame:
    ld a, [hl+]
    ld d, [hl]
    ld e, a
    FIELD A_FRAME
    ld a, e
    ld [hl+], a
    ld [hl], d
    ret

; one frame of the animation
Animate::
    FIELD A_TICK
    ld a, [hl+]
    add [hl]                        ; A_SPEED
    dec l
    ld [hl], a
    ret nc
    call ClipAddress
    ld a, [hl+]                     ; steps
    ld d, a
    ld a, [hl+]                     ; where to go on
    ld e, a
    inc hl
    push hl
    FIELD A_POS
    ld a, [hl]
    inc a
    cp d
    jr c, .set
    ld a, e
    inc a
    jr nz, .again
    ; over: stay on the last picture
    FIELD A_END
    ld [hl], 1
    pop hl
    ret
.again
    dec a
.set
    push af
    FIELD A_POS
    pop af
    ld [hl], a
    pop hl
    ld e, a
    ld d, 0
    add hl, de
    add hl, de
    jr SetFrame

; ---- movement

; x += speed
MoveX::
    FIELD A_VX
    ld a, [hl+]
    ld e, a
    ld d, [hl]
    FIELD A_X
    jr AddSpeed
; y += speed
MoveY::
    FIELD A_VY
    ld a, [hl+]
    ld e, a
    ld d, [hl]
    FIELD A_Y
AddSpeed:
    ld a, [hl]
    add e
    ld [hl+], a
    ld a, [hl]
    adc d
    ld [hl+], a
    ld a, 0
    adc 0
    bit 7, d
    jr z, .plus
    dec a
.plus
    add [hl]
    ld [hl], a
    ret

; bring the speed at hl nearer to de, by a at most
Approach::
    push bc
    ld [wStep], a
    ld a, [hl+]
    ld c, a
    ld b, [hl]                      ; bc = speed
    ld a, e
    sub c
    ld c, a
    ld a, d
    sbc b
    ld b, a                         ; bc = what is missing
    bit 7, b
    jr nz, .down
    or a
    jr nz, .up_step
    ld a, [wStep]
    cp c
    jr nc, .reach
.up_step
    dec hl
    ld a, [wStep]
    add [hl]
    ld [hl+], a
    jr nc, .end
    inc [hl]
    jr .end
.down
    xor a
    sub c
    ld c, a
    ld a, 0
    sbc b
    jr nz, .down_step
    ld a, [wStep]
    cp c
    jr nc, .reach
.down_step
    dec hl
    ld a, [wStep]
    ld c, a
    ld a, [hl]
    sub c
    ld [hl+], a
    jr nc, .end
    dec [hl]
    jr .end
.reach
    ld [hl], d
    dec hl
    ld [hl], e
.end
    pop bc
    ret

; add gravity a to the vertical speed, up to the fastest fall
Fall::
    ld e, a
    FIELD A_VY
    ld a, [hl]
    add e
    ld [hl+], a
    ld e, a
    ld a, [hl]
    adc 0
    ld [hl], a
    bit 7, a
    ret nz
    cp HIGH(MAX_FALL)
    ret c
    jr nz, .most
    ld a, e
    cp LOW(MAX_FALL)
    ret c
.most
    ld a, HIGH(MAX_FALL)
    ld [hl-], a
    ld [hl], LOW(MAX_FALL)
    ret

; ---- ground

; de = x -> hl = what is in that pixel column: solid ground, two ledges (255 = none), ceiling (0 = none)
GroundAt::
    bit 7, d
    jr nz, .edge
    ; not beyond the room
    ld a, [wRoom + ROOM_RIGHT]
    ld l, a
    ld a, [wRoom + ROOM_RIGHT + 1]
    ld h, a
    ld a, e
    sub l
    ld a, d
    sbc h
    jr nc, .right
    ld a, [wRoom + ROOM_CAMERA_LEFT]
    ld l, a
    ld a, [wRoom + ROOM_CAMERA_LEFT + 1]
    ld h, a
    ld a, e
    sub l
    ld a, d
    sbc h
    jr nc, .ok
    jr .left
.edge
    ld a, [wRoom + ROOM_CAMERA_LEFT]
    ld l, a
    ld a, [wRoom + ROOM_CAMERA_LEFT + 1]
    ld h, a
.left
    ld d, h
    ld e, l
    jr .ok
.right
    dec hl
    ld d, h
    ld e, l
.ok
    ; 4096 columns to a bank
    ld a, d
    swap a
    and $0F
    add Ground_BANK
    ldh [hBank], a
    ld [rROMB], a
    ld a, d
    and $0F
    ld h, a
    ld l, e
    add hl, hl
    add hl, hl
    set 6, h
    ret

; the ground under someone who stands: a surface within 6 pixels of the feet -> carry set, a = height
GroundNear::
    FIELD A_X + 1
    ld a, [hl+]
    ld e, a
    ld d, [hl]
    call GroundAt
    push hl
    FIELD A_Y + 1
    ld a, [hl]
    pop hl
    sub 6
    ld e, a
    ld d, 3
.look
    ld a, [hl+]
    cp 255
    jr z, .next
    sub e
    cp 13
    jr c, .found
.next
    dec d
    jr nz, .look
    and a
    ret
.found
    add e
    scf
    ret

; someone falls from height wOldY: is there a surface on the way? -> carry set, a = height
GroundPassed::
    FIELD A_Y + 2
    ld a, [hl-]
    or a
    jr nz, .none                    ; above the picture
    ld a, [hl]
    ld [wNewY], a
    FIELD A_X + 1
    ld a, [hl+]
    ld e, a
    ld d, [hl]
    call GroundAt
    ld a, [wOldY]
    sub 4
    jr nc, .ok
    xor a
.ok
    ld d, a                         ; from here ...
    ld a, [wNewY]
    ld e, a                         ; ... to here
    push bc
    ld bc, $FF03                    ; b = highest surface so far
.look
    ld a, [hl+]
    cp 255
    jr z, .next
    cp d
    jr c, .next
    cp e
    jr z, .hit
    jr nc, .next
.hit
    cp b
    jr nc, .next
    ld b, a
.next
    dec c
    jr nz, .look
    ld a, b
    pop bc
    cp 255
    ret                             ; carry unless nothing was found
.none
    and a
    ret

; is there a wall in the way? de = how far ahead to look (signed) -> carry set
WallAhead::
    FIELD A_X + 1
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    add hl, de
    ld d, h
    ld e, l
    call GroundAt
    ld e, [hl]                      ; the solid ground there
    FIELD A_Y + 2
    ld a, [hl-]
    or a
    jr nz, .above
    ld a, [hl]
    sub 8
    jr c, .free
    cp e
    jr z, .free
    jr c, .free
    scf
    ret
.above
    ld a, e
    cp 2                            ; only what reaches up to the edge of the level
    ret
.free
    and a
    ret

; ---- drawing

; everything, from front to back
DrawAll::
    xor a
    ldh [hOamPos], a
    call DrawCounters
    ld a, [wHidden]
    or a
    jr nz, .hidden
    call SetCurtain
    ld a, [wBlink]
    and 4
    ld bc, wActors
    call z, DrawActor
    ; Rambi comes between the two Kongs
    ld a, [wRiding]
    or a
    jr z, .partner
    call SlotAddress
    ld b, h
    ld c, l
    call DrawActor
.partner
    ld bc, wActors + ACTOR_SIZE
    call DrawActor
    xor a
    ldh [hCurtain], a
.hidden
    ; the objects change places every frame, so that none is always the one that is left out of a crowded line
    ldh a, [hFrames]
    rra
    jr c, .backwards
    ld bc, wActors + 2 * ACTOR_SIZE
.forward
    push bc
    call DrawObject
    pop bc
    ld hl, ACTOR_SIZE
    add hl, bc
    ld b, h
    ld c, l
    ld a, l
    cp LOW(wActors + ACTOR_COUNT * ACTOR_SIZE)
    jr nz, .forward
    call DrawBananas
    jr .end
.backwards
    call DrawBananas
    ld bc, wActors + (ACTOR_COUNT - 1) * ACTOR_SIZE
.back
    push bc
    call DrawObject
    pop bc
    ld hl, -ACTOR_SIZE
    add hl, bc
    ld b, h
    ld c, l
    ld a, l
    cp LOW(wActors + ACTOR_SIZE)
    jr nz, .back
.end
    ; hide the sprites that are not used
    ldh a, [hOamPos]
    ld l, a
    ld h, HIGH(wOam)
.hide
    ld a, l
    cp 160
    ret nc
    ld [hl], 0
    add 4
    ld l, a
    jr .hide

; doors: where on the screen the pictures of the Kongs end
SetCurtain:
    ld a, [wCurtain]
    ldh [hCurtain], a
    or a
    ret z
    ld hl, wCameraX
    ld a, [wCurtainX]
    sub [hl]
    ld e, a
    inc hl
    ld a, [wCurtainX + 1]
    sbc [hl]
    jr z, .on_screen
    ld e, 0
    jr c, .on_screen
    ld e, 160
.on_screen
    ld a, e
    add 4                           ; the middle of a piece, with the hardware's offset
    ldh [hCurtainX], a
    ret

; the Rambi who carries the Kongs is drawn together with them
DrawObject:
    FIELD A_STATE
    ld a, [hl]
    cp OBJ_RIDDEN
    ret z
; bc = actor (a = 0 types are skipped)
DrawActor:
    FIELD A_TYPE
    ld a, [hl]
    or a
    ret z
    call ScreenPlace
    ret nc
    FIELD A_TYPE
    ld a, [hl]
    cp TYPE_LETTER
    jp z, .letter
    cp TYPE_NUT
    jp z, .nut
    cp TYPE_BUNCH
    jp z, .bunch
    ; is the wanted picture in video memory?
    FIELD A_FRAME
    ld a, [hl+]
    ld e, a
    ld a, [hl+]
    ld d, a
    ld a, [hl+]
    cp e
    jr nz, .load
    ld a, [hl]
    cp d
    jr nz, .load
.show
    ; de = picture to draw
    call FrameEntry                 ; -> a = bank, hl = tiles, e = pieces
    ldh [hBank], a
    ld [rROMB], a
    ld a, e
    or a
    ret z
    ldh [hDrawCount], a
    swap a
    add a                           ; pieces * 32: the layout comes after the tiles
    ld e, a
    ld d, 0
    jr nc, .near
    inc d
.near
    add hl, de
    push hl
    FIELD A_TILE
    ld a, [hl+]
    ldh [hDrawTile], a
    ld a, [hl+]
    or [hl]                         ; A_FLIP
    ldh [hDrawAttr], a
    pop hl
    jp DrawPieces

.load
    push de
    call FrameEntry
    ld [wLoadBank], a
    push hl
    FIELD A_TILE
    ld a, [hl+]
    ld e, a
    ld a, [hl]                      ; bit 3: video bank
    rrca
    rrca
    rrca
    and 1
    ld b, a
    ld h, 0
    ld l, e
    REPT 4
        add hl, hl
    ENDR
    set 7, h                        ; $8000 + tile * 16
    pop de
    ld a, [wLoadBank]
    ld c, a
    ld a, [wLoadPieces]
    add a
    call Upload
    pop de
    push af
    call CurrentActor
    pop af
    jr nc, .busy
    FIELD A_SHOWN
    ld a, e
    ld [hl+], a
    ld [hl], d
    jr .show
.busy
    ; no time left in this frame: show the picture that is there
    FIELD A_SHOWN
    ld a, [hl+]
    ld e, a
    ld d, [hl]
    and d
    inc a
    ret z
    jr .show

.letter
    ldh a, [hDrawY + 1]
    or a
    ret nz
    FIELD A_EXTRA
    ld a, [hl]
    and 3
    add STILL_LETTER_K
    jp DrawStill
.nut
    ld e, STILL_NUT
    jr .still
.bunch
    ld e, STILL_BUNCH
.still
    ldh a, [hDrawY + 1]
    or a
    ret nz
    ld a, e
    jp DrawStill

; bc = the actor that is being drawn
CurrentActor::
    ld a, [wActorPointer]
    ld c, a
    ld a, [wActorPointer + 1]
    ld b, a
    ret

; de = picture -> a = ROM bank, hl = its tiles, e and wLoadPieces = number of pieces
FrameEntry:
    USEBANK Frames_BANK
    ld h, d
    ld l, e
    add hl, hl
    add hl, hl
    ld de, Frames
    add hl, de
    ld a, [hl+]
    ld d, a
    ld a, [hl+]
    ld e, a
    ld a, [hl+]
    ld l, [hl]
    ld h, a
    ld a, l
    ld [wLoadPieces], a
    ld l, e
    ld e, a
    ld a, d
    ret

; where the actor is on the screen, for DrawPieces -> carry set if it may be visible
ScreenPlace:
    ld a, c
    ld [wActorPointer], a
    ld a, b
    ld [wActorPointer + 1], a
    FIELD A_X + 1
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    ld de, wCameraX
    ld a, [de]
    cpl
    ld c, a
    inc de
    ld a, [de]
    cpl
    ld d, a
    ld e, c
    inc de                          ; de = -camera
    add hl, de
    ld de, 8
    add hl, de
    ld a, l
    ldh [hDrawX], a
    ld a, h
    ldh [hDrawX + 1], a
    ; -40 to 215 is near enough
    ld de, 40
    add hl, de
    ld a, h
    or a
    jr nz, .far
    call CurrentActor
    FIELD A_Y + 1
    ld a, [hl+]
    ld d, [hl]
    ld e, a
    ld a, [wCameraY]
    ld l, a
    ld a, e
    sub l
    ld e, a
    jr nc, .same
    dec d
.same
    ld a, e
    add 16
    ldh [hDrawY], a
    ld a, d
    adc 0
    ldh [hDrawY + 1], a
    scf
    ret
.far
    call CurrentActor
    and a
    ret

; a = STILL_* at hDrawX, hDrawY: pictures that are always in video memory
DrawStill::
    ld l, a
    USEBANK Stills_BANK
    ld h, 0
    add hl, hl
    ld de, Stills
    add hl, de
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    ld b, [hl]
    inc hl
.piece
    ldh a, [hOamPos]
    cp 160
    ret nc
    ld c, a
    ld a, [hl+]
    ld e, a
    ldh a, [hDrawY]
    add e
    ld e, a                         ; y; the callers make sure that these are on the screen or beyond by little
    ld a, [hl+]
    push hl
    ld l, a
    rla
    sbc a
    ld h, a
    ldh a, [hDrawX]
    add l
    ld l, a
    ldh a, [hDrawX + 1]
    adc h
    ld a, l
    pop hl
    jr nz, .skip
    cp 168
    jr nc, .skip
    ld d, a
    ld a, e
    cp 160
    jr nc, .skip
    push bc
    ld b, HIGH(wOam)
    ld [bc], a
    inc c
    ld a, d
    ld [bc], a
    inc c
    ld a, [hl+]
    ld [bc], a
    inc c
    ld a, [hl+]
    ld [bc], a
    inc c
    ld a, c
    ldh [hOamPos], a
    pop bc
    dec b
    jr nz, .piece
    ret
.skip
    inc hl
    inc hl
    dec b
    jr nz, .piece
    ret

; hl = layout: y, x, palette per piece
DrawPieces:
    ldh a, [hOamPos]
    ld c, a
    ld b, HIGH(wOam)
.piece
    ld a, c
    cp 160
    jr nc, .full
    ; y
    ld a, [hl+]
    ld e, a
    rla
    sbc a
    ld d, a
    ldh a, [hDrawY]
    add e
    ld e, a
    ldh a, [hDrawY + 1]
    adc d
    jr nz, .skip
    ld a, e
    cp 160
    jr nc, .skip
    ld [bc], a
    ; x
    ld a, [hl]
    ld e, a
    ldh a, [hDrawAttr]
    and $20
    jr z, .right
    ld a, -8
    sub e
    ld e, a
.right
    ld a, e
    rla
    sbc a
    ld d, a
    ldh a, [hDrawX]
    add e
    ld e, a
    ldh a, [hDrawX + 1]
    adc d
    jr nz, .skip
    ldh a, [hCurtain]
    or a
    jr z, .open
    dec a
    ldh a, [hCurtainX]
    jr z, .to_the_right
    cp e
    jr nc, .skip
    jr .open
.to_the_right
    cp e
    jr c, .skip
.open
    ld a, e
    cp 168
    jr nc, .skip
    inc c
    ld [bc], a
    inc c
    ldh a, [hDrawTile]
    ld [bc], a
    inc c
    inc hl
    ldh a, [hDrawAttr]
    or [hl]
    ld [bc], a
    inc c
    inc hl
    jr .next
.skip
    ; the entry was not finished: hide it, the next piece takes it
    xor a
    ld [bc], a
    inc hl
    inc hl
.next
    ldh a, [hDrawTile]
    add 2
    ldh [hDrawTile], a
    ldh a, [hDrawCount]
    dec a
    ldh [hDrawCount], a
    jr nz, .piece
.full
    ld a, c
    ldh [hOamPos], a
    ret

SECTION "actor list", WRAM0, ALIGN[8]
wActors::       ds ACTOR_COUNT * ACTOR_SIZE
SECTION "actor variables", WRAM0
wActorPointer:: dw
wStep:          db
wOldY::         db
wNewY::         db
wLoadBank:      db
wLoadPieces:    db
