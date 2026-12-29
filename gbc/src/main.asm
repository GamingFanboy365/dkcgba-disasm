; Start, main loop and the order of the scenes
INCLUDE "common.inc"

SECTION "vblank vector", ROM0[$40]
    jp VBlank

SECTION "header", ROM0[$100]
    nop
    jp Start
    ds $150 - @, 0

SECTION "main", ROM0
Start:
    di
    ld sp, $D000
    cp $11                          ; not a Game Boy Color: nothing to see here
    jr z, .colour
.stop
    halt
    nop
    jr .stop
.colour
    ld a, $01
    ld [rROMB], a
    xor a
    ld [rROMBH], a
    ldh [rIF], a
    ldh [rIE], a
    ; double speed
    ldh a, [rSPD]
    bit 7, a
    jr nz, .fast
    ld a, $30
    ldh [rP1], a
    ld a, 1
    ldh [rSPD], a
    stop
    nop
.fast
    call ScreenOff
    ld hl, $C000
    ld bc, $0FF0                    ; everything but the stack
    call ClearMemory
    ld hl, $FF80
    ld c, $7E
    xor a
.clear
    ld [hl+], a
    dec c
    jr nz, .clear
    ld hl, OamDmaCode
    ld de, hOamDma
    ld c, OamDmaCode.end - OamDmaCode
.copy
    ld a, [hl+]
    ld [de], a
    inc de
    dec c
    jr nz, .copy
    ld a, 1
    ldh [hBank], a
    call Sound_Init
    ld a, 1
    ldh [rIE], a
    ei

; the scenes, one after another
Scenes:
    call Title
    call NewGame
.level
    call Level
    ld a, [wOutcome]
    cp OUTCOME_LOST
    jr nz, Scenes
    ld a, [wLives]
    or a
    jr z, Scenes
    dec a
    ld [wLives], a
    jr .level

OamDmaCode:
    ld a, HIGH(wOam)
    ldh [rDMA], a
    ld a, 40
.wait
    dec a
    jr nz, .wait
    ret
.end

; hl = start, bc = length
ClearMemory::
    xor a
    ld [hl+], a
    dec bc
    ld a, b
    or c
    jr nz, ClearMemory
    ret

; hand the finished frame to the interrupt and wait until the next one starts
NextFrame::
    ld a, 1
    ldh [hReady], a
.wait
    ldh a, [hReady]
    or a
    jr z, .started
    halt
    nop
    jr .wait
.started
    xor a
    ldh [hQueued], a
    ld a, UPLOAD_BUDGET
    ldh [hBudget], a
    ld hl, hFrames
    inc [hl]

; buttons
    ld a, $20
    ldh [rP1], a
    ldh a, [rP1]
    ldh a, [rP1]
    cpl
    and $0F
    swap a
    ld b, a
    ld a, $10
    ldh [rP1], a
    REPT 6
        ldh a, [rP1]
    ENDR
    cpl
    and $0F
    or b
    ld b, a
    ld a, $30
    ldh [rP1], a
    ldh a, [hHeld]
    xor b
    and b
    ldh [hNew], a
    ld a, b
    ldh [hHeld], a
    ret

; a = frames
WaitFrames::
    push af
    call NextFrame
    pop af
    dec a
    jr nz, WaitFrames
    ret

; ---- title

Title:
    call ScreenOff
    call ClearSprites
    ; 360 tiles: 128 to $9000, 128 to $8800, the rest to $9000 of the other bank
    USEBANK TitleTiles_BANK
    xor a
    ldh [rVBK], a
    ld hl, TitleTiles
    ld de, $9000
    ld a, 128 - 1
    call CopyTiles
    ld de, $8800
    ld a, 128 - 1
    call CopyTiles
    ld a, 1
    ldh [rVBK], a
    ld de, $9000
    ld a, 104 - 1
    call CopyTiles
    USEBANK TitleAttributes_BANK
    ld hl, TitleAttributes
    ld de, $9800
    ld bc, 0                        ; number of the tile
.row
    ld a, 20
.cell
    push af
    ld a, 1
    ldh [rVBK], a
    ld a, b
    add a
    add a
    add a
    or [hl]
    ld [de], a
    inc hl
    xor a
    ldh [rVBK], a
    ld a, c
    ld [de], a
    inc de
    inc bc
    pop af
    dec a
    jr nz, .cell
    ld a, e
    add 12
    ld e, a
    adc d
    sub e
    ld d, a
    ld a, d
    cp HIGH($9800 + 18 * 32)
    jr c, .row
    ld a, e
    cp LOW($9800 + 18 * 32)
    jr c, .row
    xor a
    ldh [hScrollX], a
    ldh [hScrollY], a
    ld a, TitleColours_BANK
    ld [wFadeBank], a
    ld a, LOW(TitleColours)
    ld [wFadeTable], a
    ld a, HIGH(TitleColours)
    ld [wFadeTable + 1], a
    ld a, SONG_TITLE
    call Music_Play
    call ScreenOn
    call FadeIn
.wait
    call NextFrame
    ldh a, [hNew]
    and KEY_A | KEY_START
    jr z, .wait
    SOUND SFX_LETTER
    call Music_Stop
    jp FadeOut

NewGame:
    ld a, 5
    ld [wLives], a
    xor a
    ld [wBananas], a
    ld [wLetters], a
    ld [wLeadKong], a
    ld [wPartner], a
    ld [wCheckpoint], a
    ld hl, wObjectFlags
    ld bc, OBJECT_COUNT
    call ClearMemory
    ld hl, wBananaTaken
    ld bc, BANANA_COUNT
    jp ClearMemory

; ---- the level: runs until it is over and leaves OUTCOME_* in wOutcome

Level:
    call ScreenOff
    call ClearSprites
    xor a
    ld [wOutcome], a
    ld [wPaused], a
    call LoadLevelPictures
    call PlaceKongs
    call CameraJump
    call FillColumns
    ld a, 1
    ld [wSpawnAll], a
    call SpawnObjects
    xor a
    ld [wSpawnAll], a
    ld a, LevelColours_BANK
    ld [wFadeBank], a
    ld a, LOW(LevelColours)
    ld [wFadeTable], a
    ld a, HIGH(LevelColours)
    ld [wFadeTable + 1], a
    ld a, SONG_LEVEL
    call Music_Play
    call DrawAll
    call ScreenOn
    call FadeIn
.frame
    call LevelFrame
    ld a, [wOutcome]
    or a
    jr z, .frame
    call FadeOut
    ret

LevelFrame:
    call NextFrame
    ldh a, [hNew]
    and KEY_START
    jr z, .no_pause
    ld a, [wPaused]
    xor 1
    ld [wPaused], a
.no_pause
    ld a, [wPaused]
    or a
    jr nz, .still
    ld a, [wFreeze]
    or a
    jr z, .moves
    call FrozenFrame
    jr .still
.moves
    call UpdateLeader
    call RecordStep
    call UpdateFollower
    call UpdateObjects
    call SpawnObjects
    call UpdateBananas
    call UpdateCounters
    call UpdateCamera
.still
    call StreamColumns
    jp DrawAll

SECTION "sprite list", WRAM0[$C000]
wOam::          ds 160
SECTION "variables", WRAM0
wLives::        db
wBananas::      db                  ; 0-99
wLetters::      db                  ; a bit per letter
wLeadKong::     db                  ; 0 Donkey Kong, 1 Diddy Kong
wPartner::      db                  ; 1 = the other one follows
wCheckpoint::   db                  ; 1 = the continue barrel was touched
wOutcome::      db
wPaused::       db
wObjectFlags::  ds OBJECT_COUNT     ; 0 away, 1 is an actor now, 2 used up

SECTION "fast variables", HRAM
hOamDma::       ds OamDmaCode.end - OamDmaCode
hBank::         db                  ; ROM bank of the main program
hReady::        db                  ; 1 = a frame waits for the interrupt
hFrames::       db
hHeld::         db
hNew::          db
hScrollX::      db
hScrollY::      db
hQueued::       db                  ; copies in the upload queue
hBudget::       db                  ; tiles that may still be uploaded in this frame
hDrawX::        dw                  ; where a sprite goes, with the hardware's offsets
hDrawY::        dw
hDrawTile::     db
hDrawAttr::     db
hDrawCount::    db
hOamPos::       db
hTemp::         ds 4
