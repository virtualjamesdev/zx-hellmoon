; A handler that ends within the 36 T /INT pulse is entered again
        include "common.inc"
        ld hl,handler
        ld (VEC*256+255),hl
        ld a,VEC
        ld i,a
        im 2
        ei
mark1:  ld b,250
l1:     inc hl
        nop
        ld a,(DATA)
        djnz l1
        jr mark1
handler:
markh:  ei
        ret
