; Jumps, calls and loops, taken and not taken; dispatch by JP (HL) and by RET
        include "common.inc"
        ld c,1
mark1:  ld ix,l1
        jp (ix)
        nop
l1:     ld iy,l2
        jp (iy)
        nop
l2:     ld hl,l3
        jp (hl)
        nop
l3:     push hl
        ld hl,l4
        ex (sp),hl
        ret
        nop
l4:
mark2:  ld b,5
l5:     nop
        djnz l5
        inc c
        bit 0,c
        jr z,l6
        jr nz,l7
        nop
l6:     jr c,l7
        jr nc,l7
        nop
l7:     jr l8
        nop
l8:     jp z,l9
        jp po,l9
        jp m,l9
        jp l9
        nop
l9:
mark3:  ld a,c
        rrca
        call c,subr1
        call nc,subr1
        call subr2
        or a
        call z,subr1
        call m,subr2
        call p,subr2
mark4:  jp mark1
subr1:    ret c
        ret z
        ret
subr2:   ret m
        ret pe
        ret nc
        ret
