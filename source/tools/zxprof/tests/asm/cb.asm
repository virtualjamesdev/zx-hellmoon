; CB prefix on registers and on (HL): shifting sprites, masks, 24-bit rotates
        include "common.inc"
        ld hl,DATA+300h
        ld de,0a55ah
mark1:  srl d
        rr e
        rr b
        sla c
        rl b
        sra a
        rlc d
        rrc e
        bit 7,d
        set 0,b
        res 6,c
mark2:  rl (hl)
        inc l
        rr (hl)
        inc l
        sla (hl)
        srl (hl)
        bit 4,(hl)
        inc l
        set 2,(hl)
        res 7,(hl)
        rlc (hl)
        rrc (hl)
        sra (hl)
mark3:  rlca
        rla
        rrca
        rra
        rld
        inc hl
        rrd
        ld a,h
        and 15
        add a,DATA/256
        ld h,a
        jr mark1
