; Sound driver: one song on all four voices, effects on square 1 and noise.
;
; Sound_Init    call once with interrupts off
; Sound_Update  call once per frame from the VBlank interrupt; changes the ROM bank and all registers
; Music_Play    a = SONG_...   \
; Music_Stop                    } from the main program at any time; they change only af
; Sfx_Play      a = SFX_...    /
;
; A song is four addresses (square 1, square 2, wave, noise), each of a list of events of three bytes:
; note, sound, frames until the next event. Note 0 is silence, $FE waits on without a change, $FF goes on
; at the address in the next two bytes, or ends the voice if that is 0.

INCLUDE "hardware.inc"
INCLUDE "data.inc"
INCLUDE "sound.inc"

DEF NOTE_WAIT      EQU $FE
DEF NOTE_JUMP      EQU $FF
DEF WAVE_PERIODS   EQU Periods + 97 * 2 ; the wave channel's half of the table
DEF REQUEST_STOP   EQU $FF
DEF SILENT         EQU $08              ; volume 0 with the converter left on, which does not click

DEF VIBRATO_DELAY  EQU 20               ; frames a note is held before it starts to waver
DEF VIBRATO_OFF    EQU $FF
DEF VIBRATO_TOP    EQU $740             ; above this period value one step is too coarse


SECTION "sound variables", WRAM0

wMusicRequest:  db                      ; song + 1, REQUEST_STOP, or 0
wSfxRequest:    db                      ; effect, or 0
wSongBank:      db

; Voices of the song. Frames left (0 = ended), address of the next event, then:
; squares: frames the note is held, period; wave: note
DEF VOICE_SIZE EQU 6
wVoices:
wSquare1:       ds VOICE_SIZE
wSquare2:       ds VOICE_SIZE
wWave:          ds VOICE_SIZE
wNoise:         ds VOICE_SIZE

; Voices of the effects: effect (0 = none), frames left, address of the next step
wSfxSquare:     ds 4
wSfxNoise:      ds 4
wSoundEnd:


SECTION "sound", ROM0

Sound_Init::
    xor a
    ldh [rNR52], a                      ; off and on again clears every register
    ld hl, wMusicRequest
    ld b, wSoundEnd - wMusicRequest
.clear
    ld [hl+], a
    dec b
    jr nz, .clear
    ld a, $80
    ldh [rNR52], a

    ld hl, BassWave                     ; the wave channel is off, so its table can be written
    ld c, LOW(rWAVE)
.wave
    ld a, [hl+]
    ldh [c], a
    inc c
    bit 6, c                            ; $FF40 is the end
    jr z, .wave

    ld a, $80
    ldh [rNR30], a
    ldh [rNR11], a                      ; square 1: 50 %
    ld a, $40
    ldh [rNR21], a                      ; square 2: 25 %
    call SilenceVoices
    ld a, $FF
    ldh [rNR51], a                      ; all voices on both sides
    ld a, $77
    ldh [rNR50], a
    ret

; Mostly one sine, with a little of the octave so that small speakers carry it
BassWave:
    db $9B, $DE, $FF, $EE, $DC, $BB, $A9, $98, $76, $65, $44, $32, $11, $00, $12, $46


Music_Play::
    inc a
    ld [wMusicRequest], a
    ret

Music_Stop::
    ld a, REQUEST_STOP
    ld [wMusicRequest], a
    ret

Sfx_Play::
    push hl
    ld hl, wSfxRequest
    cp [hl]
    jr c, .keep
    ld [hl], a
.keep
    pop hl
    ret


Sound_Update::
    ld a, [wMusicRequest]
    or a
    call nz, StartSong
    ld hl, wSfxRequest
    ld a, [hl]
    or a
    jr z, .noEffect
    ld [hl], 0
    call StartEffect
.noEffect
    call UpdateSfxSquare
    call UpdateSfxNoise

    ld a, [wSongBank]
    ld [rROMB], a
    ld a, [wSfxSquare]
    ld d, a
    ld e, LOW(rNR12)
    ld hl, wSquare1
    call UpdateSquare
    ld de, LOW(rNR22)                   ; d = 0: no effect uses square 2
    ld hl, wSquare2
    call UpdateSquare
    call UpdateWave
    jp UpdateNoise


; ---- song ----

; a = request
StartSong:
    ld b, a
    xor a
    ld [wMusicRequest], a
    ld hl, wVoices                      ; stop what plays
    ld de, VOICE_SIZE
    ld c, 4
.stop
    ld [hl], a
    add hl, de
    dec c
    jr nz, .stop
    dec a
    ld [wSquare1 + 3], a                ; VIBRATO_OFF
    ld [wSquare2 + 3], a
    call SilenceVoices
    ld a, b
    inc a                               ; REQUEST_STOP
    ret z

    ld a, b                             ; Songs + (b - 1) * 3
    add a
    add b
    ld c, a
    ld b, 0
    ld hl, Songs - 3
    add hl, bc
    ld a, [hl+]
    ld [wSongBank], a
    ld [rROMB], a
    ld a, [hl+]
    ld h, [hl]
    ld l, a
    ld de, wVoices
    ld b, 4
.voice
    ld a, 1                             ; the first event comes this frame
    ld [de], a
    inc de
    ld a, [hl+]
    ld [de], a
    inc de
    ld a, [hl+]
    ld [de], a
    ld a, e
    add VOICE_SIZE - 2
    ld e, a
    adc d
    sub e
    ld d, a
    dec b
    jr nz, .voice
    ret

Songs:
    db SongLevel_BANK
    dw SongLevel
    db SongTitle_BANK
    dw SongTitle
    db SongLost_BANK
    dw SongLost
    db SongDone_BANK
    dw SongDone
    db SongBonus_BANK
    dw SongBonus
    db SongBridge_BANK
    dw SongBridge
    db SongGoal_BANK
    dw SongGoal
    db SongWarpgoal_BANK
    dw SongWarpgoal
    db SongWon_BANK
    dw SongWon

; Quiets all voices but those an effect uses. Leaves b, c and d alone.
SilenceVoices:
    xor a
    ldh [rNR32], a
    ld e, LOW(rNR22)
    call Silence
    ld a, [wSfxSquare]
    or a
    ld e, LOW(rNR12)
    call z, Silence
    ld a, [wSfxNoise]
    or a
    ret nz
    ld e, LOW(rNR42)

; e = volume register of a square or the noise. Changes hl.
Silence:
    ld h, HIGH(rNR12)
    ld l, e
    ld [hl], SILENT
    inc l
    inc l
    ld [hl], $80                        ; start, so that the volume is taken over
    ret


; hl = voice (kept). Carry: b = note, c = sound of an event that starts now
NextEvent:
    ld a, [hl]
    or a
    ret z                               ; the voice has ended
    dec [hl]
    ret nz
    inc hl
    ld e, [hl]
    inc hl
    ld d, [hl]
.read
    ld a, [de]
    inc de
    ld b, a
    ld a, [de]
    inc de
    ld c, a
    ld a, [de]
    inc de
    inc b                               ; NOTE_JUMP?
    jr z, .jump
    dec b
    ld [hl], d
    dec hl
    ld [hl], e
    dec hl
    ld [hl], a
    scf
    ret
.jump
    ld e, c
    ld d, a
    or a
    jr nz, .read
    dec hl                              ; the end: b = 0 is silence, and no frames are left
    dec hl
    scf
    ret

; b = note, hl = table. Returns the period in bc
GetPeriod:
    ld a, Periods_BANK
    ld [rROMB], a
    ld c, b
    ld b, 0
    add hl, bc
    add hl, bc
    ld c, [hl]
    inc hl
    ld b, [hl]
    ld a, [wSongBank]
    ld [rROMB], a
    ret

; hl = voice, e = its volume register, d = not 0 if an effect has the channel
UpdateSquare:
    push de
    call NextEvent
    pop de
    inc hl
    inc hl
    inc hl
    jr nc, Vibrato
    ld a, b
    cp NOTE_WAIT
    jr z, Vibrato
    ld [hl], VIBRATO_OFF
    inc d
    dec d
    ret nz
    or a
    jr z, Silence

    ld d, c
    push hl
    ld hl, Periods
    call GetPeriod
    pop hl
    ld a, c                             ; high notes stay without vibrato
    sub LOW(VIBRATO_TOP)
    ld a, b
    sbc HIGH(VIBRATO_TOP)
    jr nc, .high
    ld [hl], 0
.high
    inc hl
    ld [hl], c
    inc hl
    ld [hl], b
    ld h, HIGH(rNR12)
    ld l, e
    ld [hl], d
    inc l
    ld [hl], c
    inc l
    set 7, b                            ; start
    ld [hl], b
    ret

; Lets a long note waver. hl = frames the note is held, e = volume register of the channel
Vibrato:
    ld a, [hl]
    inc a
    ret z                               ; VIBRATO_OFF
    cp VIBRATO_DELAY + VibratoTable.end - VibratoTable
    jr c, .count
    ld a, VIBRATO_DELAY
.count
    ld [hl+], a
    sub VIBRATO_DELAY
    ret c
    push hl
    ld c, a
    ld b, 0
    ld hl, VibratoTable
    add hl, bc
    ld a, [hl]
    pop hl
    ld c, a                             ; bc = period + a, a signed
    add a
    sbc a
    ld b, a
    ld a, [hl+]
    add c
    ld c, a
    ld a, [hl]
    adc b
    ld h, HIGH(rNR12)
    ld l, e
    inc l
    ld [hl], c
    inc l
    ld [hl], a                          ; without bit 7: the note is not struck again
    ret

VibratoTable:
    db 0, 1, 1, 2, 1, 1, 0, -1, -1, -2, -1, -1
.end

UpdateWave:
    ld hl, wWave
    call NextEvent
    jr nc, .hold
    ld a, b
    cp NOTE_WAIT
    ret z
    ld [wWave + 3], a
    or a
    jr z, .mute
    ld a, c
    ldh [rNR32], a
    ld hl, WAVE_PERIODS
    call GetPeriod
    ld a, c
    ldh [rNR33], a
    ld a, b
    or $80
    ldh [rNR34], a
    ret
.hold                                   ; this channel has no envelope: a note struck twice is told apart by
    ld a, [hl+]                         ; a frame of silence before the second one
    dec a
    ret nz
    ld a, [hl+]
    ld d, [hl]
    ld e, a
    ld a, [de]
    inc hl
    cp [hl]
    ret nz
.mute
    xor a
    ldh [rNR32], a
    ret

UpdateNoise:
    ld hl, wNoise
    call NextEvent
    ret nc
    ld a, b
    cp NOTE_WAIT
    ret z
    ld a, [wSfxNoise]
    or a
    ret nz
    ld e, LOW(rNR42)
    or b
    jp z, Silence
    ld a, c
    ldh [rNR42], a
    ld a, b
    ldh [rNR43], a
    ld a, $80
    ldh [rNR44], a
    ret


; ---- effects ----

; a = effect
StartEffect:
    ld b, a
    add a
    add a
    ld e, a
    ld d, 0
    ld hl, Effects - 4
    add hl, de
    ld de, wSfxSquare
    call .channel
    ld de, wSfxNoise

; b = effect, hl = address of its script or 0, de = effect voice. Moves hl on
.channel
    ld a, [hl+]
    ld c, a
    ld a, [hl+]
    or a
    ret z
    push af
    ld a, [de]
    cp SFX_STRONG
    jr c, .take
    ld a, [de]
    cp b
    jr c, .take
    jr z, .take
    pop af
    ret
.take
    ld a, b
    ld [de], a
    inc de
    ld a, 1                             ; the first step comes this frame
    ld [de], a
    inc de
    ld a, c
    ld [de], a
    inc de
    pop af
    ld [de], a
    ret

; hl = effect voice. Returns nz with de = the step's registers and hl at the address if a step starts now;
; otherwise z, with carry if the effect has just ended
NextStep:
    ld a, [hl+]
    or a
    ret z
    dec [hl]
    jr nz, .wait
    inc hl
    ld a, [hl+]
    ld d, [hl]
    ld e, a
    dec hl
    ld a, [de]
    inc de
    or a
    jr z, .end
    dec hl
    ld [hl+], a
    ret
.end
    dec hl
    dec hl
    ld [hl], a
    scf
    ret
.wait
    xor a
    ret

UpdateSfxSquare:
    ld hl, wSfxSquare
    call NextStep
    jr z, .none
    ld a, VIBRATO_OFF                   ; the song's note is lost
    ld [wSquare1 + 3], a
    ld c, LOW(rNR10)
.copy
    ld a, [de]
    inc de
    ldh [c], a
    inc c
    ld a, c
    cp LOW(rNR14) + 1
    jr nz, .copy
    jr StoreStep
.none
    ret nc
    xor a                               ; give the channel back
    ldh [rNR10], a
    ld a, $80
    ldh [rNR11], a
    ld e, LOW(rNR12)
    jp Silence

UpdateSfxNoise:
    ld hl, wSfxNoise
    call NextStep
    jr z, .none
    ld a, [de]
    inc de
    ldh [rNR42], a
    ld a, [de]
    inc de
    ldh [rNR43], a
    ld a, $80
    ldh [rNR44], a
    jr StoreStep
.none
    ret nc
    ld e, LOW(rNR42)
    jp Silence

StoreStep:
    ld [hl], e
    inc hl
    ld [hl], d
    ret


; Step of a square script: frames, sweep (NR10), duty 0-3, volume and envelope (NR12), Hz
MACRO tone
    db \1, \2, (\3) << 6, \4
    dw (2048 - 131072 / (\5)) | $8000
ENDM

; Step of a noise script: frames, volume and envelope (NR42), pitch (NR43)
MACRO hiss
    db \1, \2, \3
ENDM

; Square and noise script of each effect
Effects:
    dw 0, RollNoise
    dw JumpSquare, 0
    dw ThrowSquare, ThrowNoise
    dw SwapSquare, 0
    dw BlockedSquare, BlockedNoise
    dw StompSquare, StompNoise
    dw BananaSquare, 0
    dw 0, BreakNoise
    dw HurtSquare, 0
    dw LetterSquare, 0
    dw CheckpointSquare, 0
    dw LifeSquare, 0

RollNoise:                              ; swells, then fades: a body rushing past
    hiss 5, $39, $52
    hiss 5, $81, $44
    hiss 9, $71, $52
    db 0
JumpSquare:
    tone 11, $26, 2, $A2, 262
    db 0
ThrowSquare:
    tone 9, $1E, 1, $72, 880
    db 0
ThrowNoise:
    hiss 3, $69, $42
    hiss 8, $91, $34
    db 0
SwapSquare:
    tone 3, 0, 1, $A1, 659
    tone 3, 0, 1, $A1, 880
    tone 3, 0, 1, $A1, 659
    tone 9, 0, 1, $A1, 988
    db 0
BlockedSquare:                          ; two pitches that do not fit together ring like metal
    tone 2, 0, 0, $C1, 1480
    tone 12, 0, 0, $A1, 1109
    db 0
BlockedNoise:
    hiss 2, $D1, $0A
    hiss 10, $A1, $0B
    db 0
StompSquare:
    tone 9, $1C, 2, $D2, 392
    db 0
StompNoise:
    hiss 6, $A1, $54
    db 0
BananaSquare:
    tone 4, 0, 1, $A2, 1568
    tone 10, 0, 1, $B1, 2093
    db 0
BreakNoise:
    hiss 3, $F1, $34
    hiss 4, $C1, $53
    hiss 4, $E1, $43
    hiss 5, $A1, $62
    hiss 16, $82, $54
    db 0
HurtSquare:
    tone 7, $2D, 2, $C2, 740
    tone 14, $2D, 2, $C2, 587
    db 0
LetterSquare:
    tone 4, 0, 1, $B2, 1047
    tone 4, 0, 1, $B2, 1319
    tone 4, 0, 1, $B2, 1568
    tone 18, 0, 1, $C2, 2093
    db 0
CheckpointSquare:
    tone 6, 0, 2, $B2, 784
    tone 6, 0, 2, $B2, 587
    tone 6, 0, 2, $B2, 784
    tone 24, 0, 2, $C3, 1175
    db 0
LifeSquare:
    tone 6, 0, 1, $B2, 784
    tone 6, 0, 1, $B2, 1047
    tone 6, 0, 1, $B2, 1319
    tone 10, 0, 1, $C2, 1568
    tone 6, 0, 1, $B2, 1319
    tone 6, 0, 1, $B2, 1568
    tone 28, 0, 1, $C3, 2093
    db 0
