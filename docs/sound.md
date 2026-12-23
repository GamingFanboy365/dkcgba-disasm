# Sound driver

The driver mixes in software: the CPU adds up all notes and sound effects once per frame, and DMA 1 feeds the result to sound FIFO A.
The part that has to be fast is ARM code. `Snd_Init` copies it from `SndArm_StartChannel` (`0x080311A8` in the US version) to
IWRAM at `gSndArmRam`; the word before it, `gSndArmCodeSize`, is its size. The rest is Thumb code (`Snd_*`, `Sfx_*`). The RAM is
listed in [ram.md](ram.md#sound-driver).

Most of this page comes from reading the code. What was checked in an emulator (US version only) says so.

## One frame

`Snd_Update` does this in order. Steps 3 to 5 are skipped while the music is paused or no song plays, step 9 only while it is paused.

| | Function | What it does |
|---|---|---|
| 1 | `Snd_Update` | starts the requested song |
| 2 | `SndMix_ClearBuffer` | empties the 16-bit mix buffer |
| 3 | `SndArm_UpdateSong` | reads the events of every track that are due |
| 4 | `Snd_UpdateVibratoPhases` | moves the vibrato of each track on |
| 5 | `SndArm_UpdateEnvelopes` | volume envelopes of the music |
| 6 | `Snd_UpdateTimedSfx` | releases sound effects whose time is up |
| 7 | `SndArm_UpdateSfxEnvelopes` | volume envelopes of the sound effects |
| 8 | `SndArm_Mix` | mixes, then clips to 8 bits |
| 9 | `SndArm_AdvanceChannel` | moves every music channel on by one frame |
| 10 | `SndArm_AdvanceSfxChannels` | the same for the sound effects |

`Snd_VBlankSwapBuffers` starts the DMA on the frame that was mixed last and swaps the two buffers.

The mix rate is 13,379 Hz, or `0xE0` samples per frame. `Snd_SetMixRate` also has settings for 10,512, 18,157 and
21,024 Hz. Nothing asks for them, and the function refuses any rate above 13,379.

**The output is mono.** Each buffer pointer list has a second entry, as if for the other speaker, and nothing fills or plays it. In
the emulator both second halves stayed zero in four songs.

## Channels

Music has 16 tracks of 6 channels, sound effects have 5 channels. All are a `SndChannel` (`0x28` bytes):

| Offset | Field | Meaning |
|---|---|---|
| `+0x00` | `state` | `0x10` free, `0x11` playing, `0x12` released |
| `+0x01` | `loopType` | 1 and 3 stop at the end of the sample, 2 and 4 go back by `loopLength` |
| `+0x02` | `key` | key as written in the song; a note off looks for it |
| `+0x03` | `volume` | velocity + 1, or the volume of the effect |
| `+0x04` | `envPhase` | see below |
| `+0x05` | `note` | key that sets the pitch. In a drum kit it is the base note of the drum, so drums are never transposed |
| `+0x06` | `track` | signed. -1 = sound effect, which has no track volume, bend or vibrato |
| `+0x08` | `step` | how far to move per sample. 0 = work it out |
| `+0x0C`, `+0x10` | `position`, `fraction` | place in the sample; the fraction has 23 bits |
| `+0x14`, `+0x18`, `+0x1C` | `envLevel`, `envStep`, `envSustain` | envelope, `0x80000` = full |
| `+0x20` | `instrument` | `SndInstrument` |
| `+0x24` | `pitch` | 16.16, `0x10000` = as recorded |

A new note takes the first free channel of its track, else the first released one. If all six are playing, the note is dropped.

`SndArm_Mix` mixes at most `gSndMaxChannels` channels, which `Snd_Init` sets to 8. It takes them in this order: playing effects,
released effects, playing notes, released notes. The rest are silent for that frame but still move on.

The volume of a channel is master volume × track volume × note volume × envelope. Samples are 8-bit, with straight-line
interpolation between neighbours.

## Envelopes

`SndArm_UpdateOneEnvelope` jumps through `gSndEnvPhaseTable`:

| Phase | Label | What happens |
|---|---|---|
| 0 | `SndArm_EnvStartAttack` | works out the attack step, then goes on with 1 |
| 1 | `SndArm_EnvAttack` | rises to `0x80000` |
| 2 | `SndArm_EnvStartDecay` | works out the sustain level and the decay step, then goes on with 3 |
| 3 | `SndArm_EnvDecay` | falls to the sustain level. A channel that gets very quiet here is freed |
| 4 | `SndArm_EnvSustain` | waits for the release |
| 5 | `SndArm_EnvStartRelease` | works out the release step, then goes on with 6 |
| 6 | `SndArm_EnvRelease` | falls to 0, then frees the channel |

Phases 1, 3 and 4 jump to 5 as soon as the state is "released". An instrument gives attack, decay, sustain and release as numbers
from 0 to 99. `gSndEnvelopeTimeTable` turns decay and release into frames, from 254 for 0 down to no time at all for 99.

## Songs

There are 39 songs and 379 tracks. A song header (`SndSong`) is `{track count, ticks per quarter note, track list, program map,
instrument table}`. Most songs have 480 ticks per quarter note; the dance songs, Simian Segue and Funky's Fugue have 384.

`SndArm_UpdateSong` reads one event at a time and jumps through `gSndSongEventTable`:

| Event | Label | Operand bytes | Meaning |
|---|---|---|---|
| 0 | `SndArm_SongEvTempo` | 3 | microseconds per quarter note |
| 1, 2, 3 | `SndArm_SongEvWait8`, `Wait16`, `Wait24` | 1, 2, 3 | ticks to wait |
| 4, 5 | `SndArm_SongEvNoteOn` | 2 | key, velocity |
| 6 | `SndArm_SongEvNoteOff` | 2 | key, velocity (ignored) |
| 7 | `SndArm_SongEvControl` | 2 | controller, value |
| 8 | `SndArm_SongEvProgram` | 1 | instrument, through the program map of the song |
| 9 | `SndArm_SongEvSkip1` | 1 | nothing |
| 10 | `SndArm_SongEvPitchBend` | 2 | `0x2000` = none; the range is up to the instrument |
| 11 | `SndArm_SongEvEndTrack` | 0 | end of the track. The song is over when all tracks have ended |
| 12 | `SndArm_SongEvNop` | 0 | nothing |

Events 4, 9 and 12 exist in the driver, but no song uses them. How the MIDI channel is stored depends on the version: see
[regional.md](regional.md). `tools/songs.py` parses every track to its end event in all three versions.

| Controller | Effect | Used by |
|---|---|---|
| 1 | vibrato depth | 8 songs |
| 7 | track volume | all songs |
| 100 | stored in `gSndTrackPan` | the 6 dance songs, one per world |
| 102 | remember this place as the loop point | 25 songs |
| 103 | go back to the loop point | the same 25 |
| 126, 127 | one note at a time, several notes | no song |

Any other controller is skipped. One song has a few events for controller 2, which does nothing.

**Controller 100 is the beat of the dance game.** The mixer never reads `gSndTrackPan`, so it does not pan anything. The six songs that
use it write a 1 on channel 15, and the dance code looks for it every frame and clears it: each one is a beat. The events
are the same in number in all three versions.

## Instruments

A `SndInstrument` is `0x44` bytes. `type` is `0x20` or `0x21` for a sample, `0x22` for a drum kit and `0x23` for a key split. The last
two pick another instrument for each key: `parts[keyMap[key]]`.

## Mistakes in the original code

* `SndArm_AdvanceOneChannel` ends a sample that does not loop by writing "free" to the address in `r8`, which holds something else at
  that point, instead of to the channel. This path is only reached when a sound ends while it is one of those left out of the mix.
  With the limit forced down to 3 channels in the emulator, it was reached and wrote to an address with no memory behind it. With the
  normal limit it did not happen in four songs. The mixer frees the channel later, if it gets to it.

The other mistake found next to this code is in `SumBytes16`, which the link cable uses: see
[fishing.md](fishing.md#link-cable-driver).
