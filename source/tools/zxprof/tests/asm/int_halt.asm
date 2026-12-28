; HALT, also as the last byte of a 16K slot next to one with other contention.
; Needs CODE above 0C000h so that 7FFFh-8000h and BFFFh-C000h are free.
        include "common.inc"
        ld hl,handler
        ld (VEC*256+255),hl
        ld a,VEC
        ld i,a
        im 2
        ld a,76h
        ld (7fffh),a
        ld (0bfffh),a
        ld a,0c9h
        ld (8000h),a
        ld (0c000h),a
        ei
loop:   halt                    ; no mark here: Fuse stops on every refetch
mark1:  call 7fffh
mark2:  call 0bfffh
mark3:  ld b,c
        inc c
l1:     djnz l1
        ld a,r
        jr loop
handler: push af
markh:  pop af
        ei
        reti
