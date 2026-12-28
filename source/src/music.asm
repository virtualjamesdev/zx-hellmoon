; Bank 1: music and sound effects for the AY-3-8912.  MUSIC is called by the interrupt handler, 50 times a second.
; A song is a list of bars for each of the three channels; a bar is a pattern of notes, and every note starts the macro of an instrument: volumes, pitch,
; noise, envelope, frame by frame.  Guitar: channel A (volume by the envelope generator, so fast that it is a tone: the distortion), second guitar and
; lead: channel B, drums with the bass below them: channel C.
; Effects use the voice of the second guitar, one after the other: first the shot, a moment later the cry.  Its music goes on in silence meanwhile.  The riff
; is never interrupted, the drums hardly ever (see SOUND1).  Songs and effects: tools/engine/songs.py, tools/engine/music.py
C_WAIT  equ 0                   ; channel: television frames until its macro goes on
C_MAC   equ 1                   ;   and where
C_LEN   equ 3                   ;   rows until the next event of its pattern
C_PAT   equ 4                   ;   and where that is
C_ORD   equ 6                   ;   list of patterns
C_DUR   equ 8                   ;   length of the notes
C_INS   equ 9                   ;   macro of the instrument
C_NOTE  equ 11                  ;   semitones above the A with 27.5 Hz
C_TRA   equ 12                  ;   added to all notes
C_REG   equ 13                  ;   its volume register: 8, 9, 10
C_BIT   equ 14                  ;   its bit in the mixer: 1, 2, 4
C_PER   equ 15                  ;   period of the tone
CHLEN   equ 17
F_T     equ 0                   ; effect: frames left of this part, 0 = none
F_FLAG  equ 1                   ;   bit 7: tone, bit 6: noise
F_REG   equ 2                   ;   volume register
F_VOL   equ 3                   ;   volume * 16, slide
F_DV    equ 4
F_PER   equ 5                   ;   period of the tone, slide
F_DP    equ 7
F_NOI   equ 8                   ;   period of the noise * 8, slide
F_DN    equ 9
F_NEXT  equ 10                  ;   the next part
F_PRIO  equ 12
F_CLR   equ 13                  ;   its two bits in the mixer

MUSIC:  ld c,0FDh
        ld a,(MWANT)            ; another tune?
        ld hl,MMODE
        cp (hl)
        call nz,SECTION
        ld hl,ROWT
        dec (hl)
        jr nz,MU3
        ld hl,CHA+C_LEN         ; a new row
        dec (hl)
        call z,EVENT
        ld hl,CHB+C_LEN
        dec (hl)
        call z,EVENT
        ld hl,CHC+C_LEN
        dec (hl)
        call z,EVENT
        ld a,(SPEED)
        ld (ROWT),a
MU3:    ld hl,CHA
        dec (hl)
        call z,PLAYM
        ld hl,HOLDB
        ld a,(hl)
        or a
        jr z,MU6
        dec (hl)
MU6:    ld a,(WAITP)
        or a
        call nz,LATER
        ld hl,FXB
        ld a,(hl)
        or a
        jr nz,MU4
        ld hl,CHB
        dec (hl)
        call z,PLAYM
        jr MU5
MU4:    call EFFECT
MU5:    ld hl,FXC
        ld a,(hl)
        or a
        jp nz,EFFECT
        ld hl,CHC
        dec (hl)
        ret nz

; ------------------------------------------------------------ the macro of an instrument goes on.  HL -> channel
PLAYM:  push hl
        pop ix
        ld l,(ix+C_MAC)
        ld h,(ix+C_MAC+1)
MA1:    ld a,(hl)
        inc hl
        or a
        jp m,MA3
        ld e,a                  ; 0dddvvvv: volume for d + 1 frames
        rrca
        rrca
        rrca
        rrca
        and 7
        inc a
        ld (ix+C_WAIT),a
        ld a,e
        and 15
        ld e,(ix+C_REG)
        ld b,0FFh
        out (c),e
        ld b,0BFh
        out (c),a
MA2:    ld (ix+C_MAC),l
        ld (ix+C_MAC+1),h
        ret
MA3:    cp 0C0h
        jp nc,MA10
        sub 0A0h
        jr nc,MA4
        and 1Fh                 ; 80h + n: period of the noise
        ld e,6
        call AYW
        jr MA1
MA4:    cp 4
        jr nc,MA6
        ld b,a                  ; A0h + bits: tone off, noise off
        ld d,(ix+C_BIT)
        ld a,d
        add a,a
        add a,a
        add a,a                 ; its bit for the noise
        ld e,a
        bit 1,b
        jr nz,MA5
        ld e,0
MA5:    or d
        bit 0,b
        ld b,a                  ; both
        ld a,e
        jr z,MA11
        or d
MA11:   ld e,a
        ld a,b
        call MIXER
        jr MA1
MA6:    jr z,MA7                ; A4h: this was the end
        cp 10h
        jr nc,MA12
        sub 6
        jr z,MA8
        jr nc,MA9
        ld a,(hl)               ; A5h n: wait
        inc hl
        ld (ix+C_WAIT),a
        jr MA2
MA7:    dec hl
        ld (ix+C_WAIT),255
        jr MA2
MA8:    ld e,(hl)               ; A6h n: n bytes back
        ld d,0FFh
        add hl,de
        jr MA1
MA9:    dec a
        jr nz,MA15
        ld e,(ix+C_PER)         ; A7h s: volume by envelope s, whose pitch is that of the note
        ld a,(ix+C_PER+1)
        ex de,hl
        ld h,a
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,hl
        ld a,l
        rla
        ld a,h
        adc a,0
        ex de,hl
        ld e,11
        call AYW
        inc e
        xor a
        call AYW
        inc e
        ld a,(hl)
        inc hl
        call AYW
        ld e,(ix+C_REG)
        ld a,10h
        call AYW
        jp MA1
MA15:   ld a,(hl)               ; A8h d: a little lower (or higher)
        inc hl
        push hl
        ld e,a
        rla
        sbc a,a
        ld d,a
        ld l,(ix+C_PER)
        ld h,(ix+C_PER+1)
        add hl,de
        jr MA16
MA12:   and 15                  ; B0h + high part, low part: this period, whatever the note is
        ld d,a
        ld e,(hl)
        inc hl
        push hl
        ex de,hl
        jr MA19
MA10:   sub 0E0h                ; C0h + n: n - 32 semitones above the note
        add a,(ix+C_NOTE)
        push hl
        add a,a
        ld l,a
        ld h,high(PERIODS)
        ld a,(hl)
        inc l
        ld h,(hl)
        ld l,a
MA19:   ld (ix+C_PER),l
        ld (ix+C_PER+1),h
MA16:   ld a,(ix+C_REG)
        add a,a
        sub 16
        ld e,a
        ld b,0FFh
        out (c),e
        ld b,0BFh
        out (c),l
        inc e
        ld b,0FFh
        out (c),e
        ld b,0BFh
        out (c),h
        pop hl
        jp MA1
; mixer: the bits in A become those in E
MIXER:  push hl
        ld hl,MIXM
        cpl
        and (hl)
        or e
        ld (hl),a
        pop hl
        ld e,7
; register E of the sound chip becomes A.  C = 0FDh; changes B
AYW:    ld b,0FFh
        out (c),e
        ld b,0BFh
        out (c),a
        ret

; ------------------------------------------------------------ sound effect in one of the two slots.  HL -> slot
EFFECT: dec (hl)
        jr z,EFNEXT
EF5:    inc l
        ld d,(hl)               ; D = flags
        inc l
        ld e,(hl)
        inc l
        ld a,(hl)
        rrca
        rrca
        rrca
        rrca
        and 15
        ld b,0FFh
        out (c),e
        ld b,0BFh
        out (c),a
        ld a,(hl)
        inc l
        add a,(hl)
        dec l
        ld (hl),a
        inc l
        inc l
        bit 7,d
        jr z,EF8
        ld a,e                  ; the tone
        add a,a
        sub 16
        ld e,a
        ld a,(hl)
        ld b,0FFh
        out (c),e
        ld b,0BFh
        out (c),a
        inc e
        inc l
        ld a,(hl)
        ld b,0FFh
        out (c),e
        ld b,0BFh
        out (c),a
        inc l
        ld a,(hl)
        ld e,a
        rla
        sbc a,a
        ld b,a
        dec l
        dec l
        ld a,(hl)
        add a,e
        ld (hl),a
        inc l
        ld a,(hl)
        adc a,b
        ld (hl),a
        dec l
EF8:    bit 6,d
        ret z
        inc l
        inc l
        inc l
        ld a,(hl)               ; the noise
        rrca
        rrca
        rrca
        and 1Fh
        ld e,6
        ld b,0FFh
        out (c),e
        ld b,0BFh
        out (c),a
        ld a,(hl)
        inc l
        add a,(hl)
        dec l
        ld (hl),a
        ret
EFNEXT: push hl
        pop ix
        ld l,(ix+F_NEXT)        ; the next part: [bit 7 tone, bit 6 noise, frames] [volume, slide] [period of the tone, slide] [noise, slide]
        ld h,(ix+F_NEXT+1)
        ld a,(hl)
        inc hl
        ld (ix+F_FLAG),a
        ld d,a
        and 3Fh
        jr z,EFEND
        ld (ix+F_T),a
        ld a,(hl)
        inc hl
        ld (ix+F_VOL),a
        ld a,(hl)
        inc hl
        ld (ix+F_DV),a
        ld e,(ix+F_CLR)
        rl d
        jr nc,EF1
        ld a,(hl)
        inc hl
        ld (ix+F_PER),a
        ld a,(hl)
        inc hl
        ld (ix+F_PER+1),a
        ld a,(hl)
        inc hl
        ld (ix+F_DP),a
        ld a,e
        and 38h
        ld e,a
EF1:    rl d
        jr nc,EF2
        ld a,(hl)
        inc hl
        ld (ix+F_NOI),a
        ld a,(hl)
        inc hl
        ld (ix+F_DN),a
        ld a,e
        and 7
        ld e,a
EF2:    ld (ix+F_NEXT),l
        ld (ix+F_NEXT+1),h
        ld a,(ix+F_CLR)
        call MIXER
        push ix
        pop hl
        jp EF5
EFEND:  ld (ix+F_PRIO),a        ; silence until the next note
        ld (ix-(CHLEN-C_MAC)),low(MSILENT)
        ld (ix-(CHLEN-C_MAC-1)),high(MSILENT)
        ld (ix-CHLEN),1
        ld e,(ix+F_REG)
        jp AYW

; ------------------------------------------------------------ the next event of a pattern.  HL -> channel + C_LEN
EVENT:  dec hl
        dec hl
        dec hl
        push hl
        pop ix
        ld l,(ix+C_PAT)
        ld h,(ix+C_PAT+1)
EV1:    ld a,(hl)
        inc hl
        cp 40h
        jr c,EV5
        cp 60h
        jr nc,EV2
        sub 3Fh                 ; 40h + n: from now on notes are n + 1 rows long
        ld (ix+C_DUR),a
        jr EV1
EV2:    cp 80h
        jr nc,EV3
        sub 60h                 ; 60h + n: instrument
        call INSTR
        jr EV1
EV3:    sub 0A0h
        jr z,EV6                ; A0h: silence
        jr c,EV4
        dec a
        jr z,EV7                ; A1h: the note goes on
        dec a
        jr z,EV8
        ld a,(hl)               ; A3h n: the note below the drums
        inc hl
        add a,(ix+C_TRA)
        ld (ix+C_NOTE),a
        jr EV1
EV8:    ld l,(ix+C_ORD)         ; A2h: end of the pattern.  The list: number of a pattern, C0h + semitones to add, E0h + frames per row, or 0FFh and where it goes on
        ld h,(ix+C_ORD+1)
EV9:    ld a,(hl)
        inc hl
        cp 0A0h
        jr c,EV10
        cp 0FFh
        jr z,EV12
        cp 0E0h
        jr nc,EV11
        sub 0C0h
        ld (ix+C_TRA),a
        jr EV9
EV11:   sub 0E0h
        ld (SPEED),a
        jr EV9
EV12:   ld a,(hl)
        inc hl
        ld h,(hl)
        ld l,a
        jr EV9
EV10:   ld (ix+C_ORD),l
        ld (ix+C_ORD+1),h
        ld hl,PATTAB
        call WORD
        jr EV1
EV4:    add a,20h               ; 80h + n: a drum: instrument n
        call INSTR
        jr EV13
EV5:    add a,(ix+C_TRA)        ; a note
        ld (ix+C_NOTE),a
EV13:   ld a,(ix+C_INS)
        ld (ix+C_MAC),a
        ld a,(ix+C_INS+1)
        ld (ix+C_MAC+1),a
EV14:   ld (ix+C_WAIT),1
EV7:    ld a,(ix+C_DUR)
        ld (ix+C_LEN),a
        ld (ix+C_PAT),l
        ld (ix+C_PAT+1),h
        ret
EV6:    ld (ix+C_MAC),low(MSILENT)
        ld (ix+C_MAC+1),high(MSILENT)
        jr EV14
INSTR:  ex de,hl
        ld hl,INSTAB
        call WORD
        ld (ix+C_INS),l
        ld (ix+C_INS+1),h
        ex de,hl
        ret
; HL -> table, A = number -> HL = the word there
WORD:   add a,a
        add a,l
        ld l,a
        jr nc,WD1
        inc h
WD1:    ld a,(hl)
        inc hl
        ld h,(hl)
        ld l,a
        ret

; ------------------------------------------------------------ tune A begins.  HL -> MMODE
SECTION:ld (hl),a
        ld e,a                  ; three words: list of patterns for each channel
        add a,a
        add a,e
        add a,a
        ld hl,TUNES
        add a,l
        ld l,a
        jr nc,SECT0
        inc h
SECT0:  ld a,1
        ld (ROWT),a
        ld ix,CHA
        ld b,3
SECT1:  ld a,(hl)
        inc hl
        ld (ix+C_ORD),a
        ld a,(hl)
        inc hl
        ld (ix+C_ORD+1),a
        ld (ix+C_LEN),1
        ld (ix+C_TRA),0
        ld (ix+C_PAT),low(PATEND)
        ld (ix+C_PAT+1),high(PATEND)
        ld de,CHLEN
        add ix,de
        ld a,b                  ; (between the channels B and C lies the slot of an effect)
        cp 2
        jr nz,SECT2
        ld de,FXLEN
        add ix,de
SECT2:  djnz SECT1
        ret
FXLEN   equ 14

; ------------------------------------------------------------ effect A begins.  Every effect wants the voice of the second guitar.  It gets it if that is free, if it is at
; least as important as what sounds there, or if the attack of that is over: 2 frames for each step of importance.  Otherwise a weapon takes the voice of the
; drums, and everything else waits: creatures and the player until the attack is over, doors and things until the voice is free.  Keeps everything but AF
SOUND1: push hl
        push de
        push bc
        add a,a
        ld e,a
        ld d,0
        ld hl,FXTAB
        add hl,de
        ld e,(hl)
        inc hl
        ld d,(hl)
        ld a,(de)               ; [bit 7: creatures and the player's voice, bits 0-6: importance]
        inc de
        ld c,a
        and 7Fh
        ld b,a
        ld hl,FXB+F_PRIO
        ld a,(hl)
        and 7Fh
        jr z,SN2                ; free
        dec a
        cp b
        jr c,SN2                ; more important, or just as much
        ld a,b
        cp 3
        ccf
        ld a,c
        jr c,SN1                ; a weapon or a voice
        rla
        jr nc,SN3               ; doors and things wait
SN1:    ld a,(HOLDB)
        or a
        jr z,SN2                ; it has sounded long enough
        bit 7,c
        jr nz,SN3               ; a voice waits
        ld hl,FXC+F_PRIO        ; a weapon cannot
        di
        call BEGIN
        jr SN5
SN2:    di
        call BEGINB
        jr SN5
SN3:    ld hl,WAITP             ; only one of them can wait, the more important one
        ld a,(hl)
        and 7Fh
        dec a
        jp m,SN4
        cp b
        jr nc,SN6
SN4:    di
        ld (hl),c
        ld (WAITA),de
SN5:    ei
SN6:    pop bc
        pop de
        pop hl
        ret
; the interrupt: one waits.  A = its kind and importance
LATER:  ld c,a
        rla
        ld a,(HOLDB)
        jr c,LA1
        ld a,(FXB+F_PRIO)
LA1:    or a
        ret nz
        ld (WAITP),a
        ld de,(WAITA)
BEGINB: ld a,c
        add a,a
        ld (HOLDB),a
        ld hl,FXB+F_PRIO
; effect C, DE begins in the slot HL - F_PRIO
BEGIN:  ld (hl),c
        dec l
        ld (hl),d
        dec l
        ld (hl),e
        ld a,l
        sub F_NEXT
        ld l,a
        ld (hl),1
        ret
HOLDB:  db 0                    ; frames until the attack of the effect on channel B is over
WAITP:  db 0                    ; the one that waits: kind and importance, 0 = none
WAITA:  dw 0

MSILENT:db 0,0A4h               ; volume 0
PATEND: db 0A2h
CHA:    db 1
        dw MSILENT
        db 1
        dw PATEND,0
        db 1
        dw 0
        db 0,0,8,1
        dw 0
CHB:    db 1
        dw MSILENT
        db 1
        dw PATEND,0
        db 1
        dw 0
        db 0,0,9,2
        dw 0
FXB:    db 0,0,9,0,0
        dw 0
        db 0,0,0
        dw 0
        db 0,12h
CHC:    db 1
        dw MSILENT
        db 1
        dw PATEND,0
        db 1
        dw 0
        db 0,0,10,4
        dw 0
FXC:    db 0,0,10,0,0
        dw 0
        db 0,0,0
        dw 0
        db 0,24h
MMODE:  db 0FFh                 ; the tune that is playing
MWANT:  db 0                    ; the one that should
SPEED:  db 1                    ; television frames per row
ROWT:   db 1
MIXM:   db 3Fh
