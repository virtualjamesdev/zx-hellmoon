; Two pointer sets switched by EXX and EX, as in a dual-source inner loop
        include "common.inc"
        ld hl,DATA+80h
        ld de,1101h
        ld bc,2202h
        exx
        ld hl,DATA+1000h
        ld de,0103h
        ld bc,3303h
mark1:  REPT 8
        ld a,(hl)
        exx
        ld (hl),a
        inc l
        exx
        ex af,af'
        add hl,de
        ex de,hl
        ex de,hl
        ex af,af'
        exx
        inc hl
        exx
        ENDM
mark2:  ld a,h
        and 7
        add a,DATA/256+16
        ld h,a
        exx
        ld a,h
        and 7
        add a,DATA/256
        ld h,a
        exx
        jr mark1
