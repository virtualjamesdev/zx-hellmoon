; Bank 7, behind the textures: commands that are needed seldom.  This bank is paged in while the display list is drawn.
; --- one character   [address] [picture]
H_CHR:  ld ix,CHR2
CHR1:   pop hl
        pop de
        rept 7
        ld a,(de)
        ld (hl),a
        inc h
        inc de
        endm
        ld a,(de)
        ld (hl),a
        jp (ix)
CHR2:   ret
; --- one character, its picture stands in the list   [address] [8 bytes]
H_CHI:  pop hl
        rept 4
        pop de
        ld (hl),e
        inc h
        ld (hl),d
        inc h
        endm
        ret
; --- the same twice as high, only in the upper third of the screen: its upper cell is yellow, the lower one red
H_BIG:  pop hl
        ld bc,246h
HBI1:   rept 2
        pop de
        ld (hl),e
        inc h
        ld (hl),e
        inc h
        ld (hl),d
        inc h
        ld (hl),d
        inc h
        endm
        ld a,h
        add a,10h               ; 48h -> 58h, C8h -> D8h
        ld h,a
        ld (hl),c
        ld c,42h
        sub 18h
        ld h,a
        ld a,l
        add a,32
        ld l,a
        djnz HBI1
        ret
; --- a column of the moon's next picture   [address] [colour of its two middle cells, number of cells] [8 bytes for each cell]
H_MCOL: pop hl
        pop bc
HMC1:   ld (hl),42h
        bit 1,b
        jr z,HMC2
        ld (hl),c
HMC2:   rept 4
        inc l
        pop de
        ld (hl),e
        inc l
        ld (hl),d
        endm
        inc l
        djnz HMC1
        ret
; --- cells with their own colours, one below the other, all in the middle third   [address] [picture: 8 bytes and the attribute of each cell] [B = cells]
H_PIC:  pop hl
        pop de
        pop bc
HPI1:   rept 7
        ld a,(de)
        ld (hl),a
        inc h
        inc de
        endm
        ld a,(de)
        ld (hl),a
        inc de
        ld a,h
        add a,10                ; 4Fh -> 59h, CFh -> D9h
        ld h,a
        ld a,(de)
        ld (hl),a
        inc de
        ld a,h
        sub 17
        ld h,a
        ld a,l
        add a,32
        ld l,a
        djnz HPI1
        ret
; --- slopes beside the stair steps of the weapon: WEDGET = { [address of the lowest of 8 rows, low byte] [address of the masks] } 0
H_WEDG: ld a,(BUF)
        rrca
        or 4Fh
        ld (HWE2+1),a
        ld de,WEDGET
HWE1:   ld a,(de)
        or a
        ret z
        ld l,a
HWE2:   ld h,4Fh
        inc e
        ld a,(de)
        ld c,a
        inc e
        ld a,(de)
        ld b,a
        inc e
        rept 8
        ld a,(bc)
        and (hl)
        ld (hl),a
        dec h
        inc c
        endm
        jr HWE1
; --- black out the sliver of a wall that covers less than half of a byte column   [address] [B = rows, C = pixels to keep]
H_ANDC:
        pop hl
        pop bc
        ld a,h
        and 7
        jr z,ANDW
ANDH:   ld a,(hl)               ; rows up to the next cell
        and c
        ld (hl),a
        inc h
        dec b
        ret z
        ld a,h
        and 7
        jr nz,ANDH
ANDX:   ld a,l
        add a,32
        ld l,a
        jr c,ANDW
        ld a,h
        sub 8
        ld h,a
ANDW:   ld a,b                  ; whole cells
        sub 8
        jr c,ANDT
        ld b,a
        rept 8
        ld a,(hl)
        and c
        ld (hl),a
        inc h
        endm
        inc b
        dec b
        jr nz,ANDX
        ret
ANDT:   inc b                   ; the rest
        dec b
        ret z
ANDU:   ld a,(hl)
        and c
        ld (hl),a
        inc h
        djnz ANDU
        ret
