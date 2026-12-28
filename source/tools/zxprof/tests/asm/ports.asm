; IN and OUT to 7FFD, the ULA and the AY, with every kind of port address
        include "common.inc"
        ld e,0
mark1:  ld bc,7ffdh
        ld a,BANK+18h
        out (c),a
        ld a,BANK+10h+A14       ; (A14 = 40h on the +2A and +3: port 1xFDh is another one there)
        out (c),a
        ld l,BANK
        out (c),l
        out (0fdh),a
mark2:  ld a,e
        inc e
        out (0feh),a
        ld c,0feh
        out (c),e
        out (c),d
        ld b,40h
        out (c),e
        ld b,0c0h
        out (c),e
        ld b,e
        out (c),b
mark3:  in a,(0feh)
        ld bc,7ffeh
        in d,(c)
        ld b,0bfh
        in a,(c)
        in a,(0ffh)
        ld bc,40ffh
        in h,(c)
        ld b,0ffh
        in l,(c)
mark4:  ld bc,0fffdh
        ld a,e
        and 15
        out (c),a
        in a,(c)
        ld b,0bfh
        out (c),e
        ld b,0ffh
        in a,(c)
mark5:  ld hl,DATA+400h
        ld bc,02feh
        outi
        ini
        outd
        ind
        ld bc,34feh
        outi
        ld b,3
        otir
        ld b,3
        inir
        ld bc,3ffh
        otdr
        ld bc,3ffh
        indr
mark6:  ld bc,42feh             ; B, here in the contended range, is on the bus
        otir                    ; in the internal T-states of OTIR
        ld b,42h
        otdr
        ld bc,42ffh
        inir
        ld hl,DATA+600h
        jp mark1
