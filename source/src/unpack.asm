; Unpacker for what tools/engine/pack.py has packed; used by the tape loader and by the title, behind which the game waits.
; Needs LIST: filters of the part, one byte per page (at most 65 bytes in one page), HALF: 128 bytes in one page, PICTURE: filter 16
; ------------------------------------------------------------ unpack HL -> DE.  See pack.py for the format.  A holds the next bits, then a 1, then zeros
UNPACK: ld a,80h
UN1:    call NUMBER             ; bytes that are simply copied
        ldir
        add a,a
        call z,NEXTB
        jr c,UN4
        call NUMBER             ; repeat something, same distance as before
UN2:    push hl
UN3:    ld hl,0
        add hl,de
        ldir
        pop hl
        add a,a
        call z,NEXTB
        jr nc,UN1
UN4:    call NUMBER             ; new distance: upper bits
        dec bc
        set 2,b                 ; 6 lower bits, then this 1 falls out
UN5:    add a,a
        call z,NEXTB
        rl c
        rl b
        jr nc,UN5
        push hl
        ld hl,0
        sbc hl,bc               ; (carry is set)
        ld (UN3+1),hl
        pop hl
        call NUMBER
        inc bc
        jr UN2
; number -> BC: 1, then pairs of bits: 1 and the next binary digit; 0 = end.  17 digits: the last copy.  Nothing is read after it, so
; the packed data may lie at the end of the memory that they are unpacked to
NUMBER: ld bc,1
NU1:    add a,a
        call z,NEXTB
        ret nc
        add a,a
        call z,NEXTB
        rl c
        rl b
        jr nc,NU1
        ex (sp),hl              ; (instead of the return address)
        ld hl,(UN3+1)
        add hl,de
        ldir
        pop hl
        ret
NEXTB:  ld a,(hl)
        inc hl
        rla
        ret

; ------------------------------------------------------------ undo the filters of all pages from H on (see pack.py)
FILTERS:ld ix,LIST
FI1:    ld c,(ix+0)
        inc ix
        bit 7,c
        ret nz
        srl c
        ld e,1
        call c,SUM
        srl c
        ld e,1
        call c,SUM
        srl c
        ld e,32
        call c,SUM
        srl c
        call c,HALVES
        srl c
        jr c,PICTURE
        inc h
        jr FI1
; add the byte that is E places before to every byte of the page
SUM:    ld l,e
        ld d,h
        ld e,0
SU1:    ld a,(de)
        add a,(hl)
        ld (hl),a
        inc e
        inc l
        jr nz,SU1
        ret
; 128 bytes with the left halves of pairs of bytes, 128 with the right halves -> pairs
HALVES: push bc
        ld l,0
        ld de,HALF
        ld bc,128
        ldir
        ld bc,HALF
        ld d,h
        ld e,0
HA1:    ld a,(bc)
        inc c
        rld                     ; A = first byte, (HL) = second one, its halves exchanged
        ld (de),a
        inc e
        ld a,(hl)
        inc l
        rrca
        rrca
        rrca
        rrca
        ld (de),a
        inc e
        jr nz,HA1
        pop bc
        ret
