; Bank 6: the demonstration.  Once per picture: what is pressed in the next one and how many television frames that lasts, from a recording.  So it
; runs in the same way on every machine, however fast that is.  DEMOF: 0 = somebody is playing, 1 = it is about to begin, 2 = it is running.
; DEMOTAB: 32 kinds of input, DEMOKEYS: [pictures - 1, kind], DEMOTIME: 0 = 2 frames, 10 = 1 frame, 11 = 3 frames.   demo.py writes them
        org DEMOC
        ld hl,DEMOF
        dec a
        jr nz,DM1
        inc (hl)
        inc a
        ld (DKN+1),a
        ld a,80h
        ld (DTB+1),a
        ld hl,DEMOKEYS
        ld (DKP+1),hl
        ld hl,DEMOTIME
        ld (DTP+1),hl
DM1:    ld hl,DKN+1             ; pictures that are left with this input
        dec (hl)
        jr nz,DM2
DKP:    ld de,0
        ld a,(de)
        inc de
        ld (DKP+1),de
        ld e,a
        rlca
        rlca
        rlca
        and 7
        inc a
        ld (hl),a
        ld a,e
        and 31
        ld e,a
        ld d,0
        ld hl,DEMOTAB
        add hl,de
        ld a,(hl)
        ld (DEMOK),a
DM2:    call DTB
        ld a,2
        jr nc,DM3
        call DTB
        ld a,1
        jr nc,DM3
        ld a,3
DM3:    ld (DEMOT),a
        ret
DKN:    ld a,0
; the next bit of the times -> carry
DTB:    ld a,80h                ; the bits that are left, and one more bit behind them
        add a,a
        jr nz,DTP2
DTP:    ld hl,0
        ld a,(hl)
        inc hl
        ld (DTP+1),hl
        adc a,a                 ; (carry is set: the bit behind)
DTP2:   ld (DTB+1),a
        ret
        include "../build/demokeys.inc"
DEMOEND:
