; IM 2 interrupts over mixed code, block copies and HALT
        include "common.inc"
        ld hl,handler
        ld (VEC*256+255),hl
        ld a,VEC
        ld i,a
        im 2
        ei
        ld hl,DATA
        ld de,DATA+800h
mark1:  ld bc,700
        ldir
        ld h,DATA/256
        ld d,DATA/256+8
mark2:  ld b,200
l1:     ld a,(hl)
        inc l
        xor b
        ld (de),a
        inc de
        push de
        pop de
        djnz l1
mark3:  di
        ld b,20
l2:     add hl,bc
        djnz l2
        ei
        ld h,DATA/256
        halt
mark4:  jp mark1
handler: push af
        push hl
        ld hl,(count)
        inc hl
        ld (count),hl
        pop hl
        ld a,(count)
        out (0feh),a
        pop af
markh:  ei
        reti
count:  dw 0
