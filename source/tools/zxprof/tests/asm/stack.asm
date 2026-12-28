; POP / PUSH block copy with SP as data pointer, then ordinary stack use
        include "common.inc"
loop:   ld (restore+1),sp
offset: ld sp,DATA+200h
mark1:  pop af
        pop bc
        pop de
        pop hl
        exx
        pop bc
        pop de
        pop hl
        pop ix
        pop iy
        ld sp,DATA+1010h
mark2:  push iy
        push ix
        push hl
        push de
        push bc
        exx
        push hl
        push de
        push bc
        push af
restore: ld sp,0
mark3:  push hl
        ex (sp),hl
        ex (sp),ix
        ex (sp),iy
        call subr1
        pop de
        ld hl,offset+1
        inc (hl)
        inc (hl)
        jp loop
subr1:    push bc
        pop bc
        ret nz
        ret
