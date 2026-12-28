; Accesses that straddle the 16K page edges 7FFFh/8000h and BFFFh/C000h, with
; different contention on either side.  CODE must leave those bytes free.
        include "common.inc"
mark1:  ld hl,1234h
        ld (7fffh),hl
        ld de,(7fffh)
        ld (0bfffh),de
        ld ix,(0bfffh)
        ld sp,7fffh
        ex (sp),hl
        ex (sp),ix
        pop bc
        push bc
        ld sp,0bfffh
        ex (sp),hl
        ex (sp),iy
        pop af
        push af
        ld sp,8001h
        push hl
        ld sp,0c001h
        push de
        pop de
mark2:  ld hl,7fffh
        inc (hl)
        inc hl
        dec (hl)
        rld
        ld ix,0bff0h
        inc (ix+15)
        set 3,(ix+16)
        ld bc,4                 ; HL and DE cross an edge
        ld hl,0bffeh
        ld de,7ffeh
        ldir
        ld bc,5
        ld hl,8002h
        ld de,0c001h
        lddr
        ld sp,STACK
        jp mark1
