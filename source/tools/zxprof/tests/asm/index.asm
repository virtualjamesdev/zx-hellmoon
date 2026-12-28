; IX and IY: displacement forms, halves, 16-bit moves, DD CB
        include "common.inc"
        ld ix,DATA+80h
        ld iy,DATA+1100h
mark1:  ld a,(ix+1)
        ld (iy-3),a
        add a,(ix-128)
        ld (ix+127),b
        inc (iy+5)
        dec (ix+0)
        ld (iy+2),3ch
        cp (iy+7)
mark2:  ld b,ixh
        ld c,ixl
        inc iyl
        ld a,iyl
        xor ixl
        ld ixl,a
        ld de,0
        add ix,de
        inc ix
        dec iy
        inc iy
mark3:  push ix
        pop hl
        ld (DATA+1f00h),ix
        ld iy,(DATA+1f00h)
        ld a,iyh
        and 7
        add a,DATA/256+16
        ld iyh,a
        ld ixh,DATA/256
        ld (DATA+1f02h),iy
mark4:  bit 3,(ix+4)
        set 5,(iy+6)
        res 1,(ix-7)
        rl (iy+8)
        srl (ix+9)
        ld sp,ix
        ld sp,STACK
        jp mark1
