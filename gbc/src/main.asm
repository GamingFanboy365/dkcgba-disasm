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
    call Darken
    call ScreenOn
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

; ---- pictures that fill the screen

Title:
    xor a
    ld e, SONG_TITLE
    call ShowPicture
.wait
    call NextFrame
    ldh a, [hNew]
    and KEY_A | KEY_START
    jr z, .wait
    SOUND SFX_LETTER
    call Music_Stop
    jp FadeOut

; what to do in a bonus room. a = number of the picture
Goal:
    ld e, SONG_GOAL
    cp 3
    jr nz, .song
    ld e, SONG_WARPGOAL
.song
    call ShowPicture
.wait
    call NextFrame
    ldh a, [hNew]
    and KEY_A | KEY_B | KEY_START
    jr z, .wait
    ld a, $FF                       ; the room's music starts afresh
    ld [wRoomSong], a
    jp FadeOut

; a = number of the picture, e = song
ShowPicture:
    push de
    ld c, a
    add a
    add a
    add a
    add c
    ld e, a
    ld d, 0
    USEBANK Pictures_BANK
    ld hl, Pictures
    add hl, de
    ld de, wPicture
    ld c, 9
.entry
    ld a, [hl+]
    ld [de], a
    inc de
    dec c
    jr nz, .entry
    call ClearSprites
    ; 360 tiles: 128 to $9000, 128 to $8800, the rest to $9000 of the other bank
    ld hl, wPicture
    ld a, [hl+]
    ld c, a
    ld a, [hl+]
    ld e, a
    ld d, [hl]
    ld hl, $9000
    ld b, 0
    ld a, 128
    call LoadTiles
    ld hl, $8800
    ld a, 128
    call LoadTiles
    ld hl, $9000
    ld b, 1
    ld a, 104
    call LoadTiles
    ; which tile goes where: 18 rows of 32
    ld de, PictureMap
    ld c, PictureMap_BANK
    ld hl, $9800
    ld b, 0
    ld a, 36
    call LoadTiles
    ld hl, wPicture + 3
    ld a, [hl+]
    ld c, a
    ld a, [hl+]
    ld e, a
    ld d, [hl]
    ld hl, $9800
    ld b, 1
    ld a, 36
    call LoadTiles
    call NextFrame
    xor a
    ldh [hScrollX], a
    ldh [hScrollY], a
    ld hl, wPicture + 6
    ld a, [hl+]
    ld [wFadeBank], a
    ld a, [hl+]
    ld [wFadeTable], a
    ld a, [hl+]
    ld [wFadeTable + 1], a
    pop de
    ld a, e
    call Music_Play
    jp FadeIn

NewGame:
    ld a, 5
    ld [wLives], a
    xor a
    ld [wBananas], a
    ld [wLetters], a
    ld [wLeadKong], a
    ld [wPartner], a
    ld [wCheckpoint], a
    ld [wWalls], a
    ld [wRideOn], a
    ld hl, wObjectFlags
    ld bc, OBJECT_COUNT
    call ClearMemory
    ld hl, wSpotUsed
    ld bc, SPOT_COUNT
    call ClearMemory
    ld hl, wBananaTaken
    ld bc, BANANA_COUNT
    jp ClearMemory

; ---- the level: runs until it is over and leaves OUTCOME_* in wOutcome

Level:
    ld a, $FF
    ld [wRoomSong], a
    ; what was used up for this life only is there again
    ld hl, wObjectFlags
    ld c, OBJECT_COUNT
.flag
    ld a, [hl]
    cp OBJECT_USED
    jr z, .stays
    ld [hl], OBJECT_AWAY
.stays
    inc hl
    dec c
    jr nz, .flag
    ; a life starts at the tree house or at the continue barrel
    ld a, DOOR_START
    ld [wGoDoor], a
    call LoadWay
    ld a, [wCheckpoint]
    or a
    jr z, .room
    ld a, [wCheckpointX]
    ld [wWay + WAY_X], a
    ld a, [wCheckpointX + 1]
    ld [wWay + WAY_X + 1], a
    xor a
    ld [wWay + WAY_Y], a            ; wherever the ground is
    ld [wWay + WAY_FLIP], a
    ld [wWay + WAY_MODE], a
    ASSERT COMES_STAND == 0
.room
    call ClearSprites
    xor a
    ld [wOutcome], a
    ld [wPaused], a
    ld a, [wWay + WAY_ROOM]
    call LoadRoom
    call LoadLevelPictures
    call PlaceKongs
    call CameraJump
    call FillColumns
    ld a, 1
    ld [wSpawnAll], a
    call SpawnObjects
    xor a
    ld [wSpawnAll], a
    ld a, RoomColours_BANK
    ld [wFadeBank], a
    ld a, [wRoom + ROOM_COLOURS]
    ld [wFadeTable], a
    ld a, [wRoom + ROOM_COLOURS + 1]
    ld [wFadeTable + 1], a
    ; the music goes on unless the room has its own
    ld a, [wRoom + ROOM_SONG]
    ld hl, wRoomSong
    cp [hl]
    ld [hl], a
    call nz, Music_Play
    call DrawAll
    call FadeIn
.frame
    call LevelFrame
    ld a, [wOutcome]
    or a
    jr z, .frame
    push af
    call FadeOut
    pop af
    cp OUTCOME_ROOM
    ret nz
    call LoadWay
    ld a, [wWay + WAY_GOAL]
    or a
    call nz, Goal
    jr .room

; read what the converter wrote down about the way wGoDoor
LoadWay:
    USEBANK Doors_BANK
    ld a, [wGoDoor]
    swap a
    ld e, a
    ld d, 0                         ; less than 16 of them, 16 bytes each
    ld hl, Doors
    add hl, de
    ld de, wWay
    ld c, WAY_SIZE
.copy
    ld a, [hl+]
    ld [de], a
    inc de
    dec c
    jr nz, .copy
    ret

; a = ROOM_*: read what the converter wrote down about it
LoadRoom:
    ld [wRoomNumber], a
    add a
    add a
    add a
    ld e, a
    add a
    add e                           ; * ROOM_SIZE
    ld e, a
    ld d, 0
    USEBANK Rooms_BANK
    ld hl, Rooms
    add hl, de
    ld de, wRoom
    ld c, ROOM_SIZE
.copy
    ld a, [hl+]
    ld [de], a
    inc de
    dec c
    jr nz, .copy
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
    call UpdateSpots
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
wRoomNumber::   db
wGoDoor::       db                  ; DOOR_*: where OUTCOME_ROOM leads
wWay::          ds WAY_SIZE         ; how the Kongs come in
wPicture:       ds 9
wWalls::        db                  ; 1, 2: that wall is open, 4: the one over the way back from the cave
wRoomSong::     db
wRoom::         ds ROOM_SIZE
wObjectFlags::  ds OBJECT_COUNT     ; OBJECT_*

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
hCurtain::      db                  ; wCurtain while the Kongs are drawn
hCurtainX::     db
hTemp::         ds 4
