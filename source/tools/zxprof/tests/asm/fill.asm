; LD (HL),r / INC H runs as in an unrolled column renderer, and row fills
        include "common.inc"
        ld hl,DATA
        ld bc,1234h
        ld de,5678h
mark1:  REPT 8
        ld (hl),d
        inc h
        ld (hl),e
        inc h
        ENDM
mark2:  ld a,h
        sub 16
        ld h,a
        REPT 6
        ld (hl),b
        inc l
        ld (hl),a
        inc hl
        ENDM
mark3:  ld a,(hl)
        and 0fh
        or c
        ld (hl),a
        inc (hl)
        dec l
        dec (hl)
        ld (hl),55h
        ld a,h
        and 1
        add a,DATA/256
        ld h,a
        jp mark1
