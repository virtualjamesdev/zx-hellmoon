; 16-bit arithmetic: the 7 internal T-states carry I*256+R on the bus, so I is
; pointed at contended and uncontended memory in turn
        include "common.inc"
        ld hl,1234h
        ld de,0fedh
        ld bc,8001h
mark1:  add hl,de
        add hl,bc
        add hl,hl
        adc hl,de
        sbc hl,bc
        adc hl,hl
        sbc hl,hl
        add hl,sp
mark2:  inc de
        dec bc
        inc hl
        dec hl
        ld (DATA+10h),hl
        ld hl,(DATA+11h)
        ld (DATA+12h),de
        ld de,(DATA+10h)
        ld (DATA+13h),bc
        ld a,(DATA+14h)
        ld (DATA+15h),a
mark3:  ld a,i
        add a,40h
        ld i,a
        ld a,r
        ld sp,hl
        ld sp,STACK
        push hl
        pop ix
        jp mark1
