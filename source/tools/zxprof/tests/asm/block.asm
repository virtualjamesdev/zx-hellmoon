; LDI runs, LDIR, LDD, LDDR and the compare instructions.  OTHER is contended
; when DATA is not, and the other way round, so it shows which of the two
; pointers is on the bus during the internal T-states.
        include "common.inc"
        ld hl,DATA+100h
        ld de,OTHER+80h
mark1:  REPT 6
        ldi
        ENDM
        ld bc,33
        ldir
        ex de,hl
        REPT 6
        ldi
        ENDM
        ld bc,20
        ldir
        ld bc,1
        ldir
        ex de,hl
mark2:  ldd
        ld bc,20
        lddr
        ex de,hl
        ldd
        ld bc,20
        lddr
        ex de,hl
mark3:  push de                 ; both in the same kind of memory
        ld de,DATA+1000h
        ldi
        ld bc,10
        ldir
        pop de
mark4:  ld bc,30
        ld a,(hl)
        inc a
        cpir
        cpi
        ld bc,9
        cpdr
        cpd
        ex de,hl
        ld bc,12
        cpir
        cpd
        ex de,hl
        ld a,h
        and 7
        add a,DATA/256
        ld h,a
        ld a,d
        and 7
        add a,OTHER/256
        ld d,a
        jp mark1
