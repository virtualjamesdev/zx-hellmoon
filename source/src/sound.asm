; Last part of the interrupt handler: the music player in bank 1.  The last byte of every bank holds 50h + its number, so we know which one was there.
        org SOUND
        push bc
        push de
        push ix
        ld a,(SCRB)
        ld e,a
        ld a,(0FFFFh)
        or e
        push af
        ld a,e
SNDBK:  or 51h                  ; (+2A and +3: 54h, see src/model.asm)
        out (0FDh),a
        call MUSICV
        pop af
        out (0FDh),a
        pop ix
        pop de
        pop bc
        ret
