; Floating bus: port xxFFh read at drifting phases.  The high byte of the port
; is A, so contended and uncontended addresses alternate.  Both screens.
        include "common.inc"
        ld hl,0
        ld e,BANK+10h
mark1:  ld d,64
l1:     in a,(0ffh)
        add a,l
        rlca
        ld l,a
        xor h
        ld h,a
        ld bc,0ffh
        in a,(c)
        xor l
        ld l,a
        dec d
        jr nz,l1
        ld a,e
        xor 8
        ld e,a
        ld bc,7ffdh
        out (c),a
        jr mark1
