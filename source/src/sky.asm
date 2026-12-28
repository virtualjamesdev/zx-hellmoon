; Bank 7: the sky above the walls: the moon and rising sparks.  They depend only on the direction of the view, so they stand still while the walls
; go by.  Only cells above the cell of the wall's upper edge (WPAGE: CT) are used.  Whatever is drawn there is taken away again before the next
; commands for the same screen: the walls rely on black pixels there, and on cells in the colour that they have noted (WPAGE: AI).
; (SKYT), from the game logic: bit 7: sparks, bit 6: moon, bits 0..5: how many rows the sparks have risen.
; The moon lives: its present picture stands in two buffers, MOON0 and MOON1 (moon.asm).
; Tables: tools/engine/sky.py
        include "../build/sky.inc"
; what is on each screen: 64 bytes
SB_T    equ 0                   ; SKYT and direction of the view when the sparks were drawn, their number
SB_N    equ 2
SB_P    equ 3                   ; the moon: 2 * column + picture, FFh = none
SB_L    equ 4                   ;   for each of its 5 columns the row where the wall begins
SB_C    equ 9                   ;   number of its cells that can be seen
SB_NE   equ 12+2*NSPARK         ; end of the list of sparks: their addresses.  (There are two bytes for the interrupt handler below each list)
SB_CE   equ SB_NE+2+2*NMOON     ; end of the list of cells: low byte of the address, colour

        org SKYC
        jp SKY1                 ; before the display list
        jp SKY2                 ; after it

; Before the walls are drawn, but when all of their edges are known: take away what will change
SKY1:   ld (SK13+1),sp
        ld hl,SKB
        ld de,WPAGE*256+40h
        ld a,(BUF)
        or a
        jr z,SK1
        ld l,low(SKB)+64
        ld de,WPAGE*256+1C0h
SK1:    ld a,l
        ld (SK20+1),a
        ld a,d
        ld (SK31+1),a
        ld a,e
        ld (SK25+1),a
        ld (SK16+1),a
        ld (SK33+1),a
        or 18h
        ld (SK7+1),a
        ld (SK12+1),a
        ld (SK24+1),a
        ld (SK34+1),a
; sparks: has the view turned, or have they risen?
        ld a,(SKYT)
        cp (hl)
        ld (hl),a
        inc l
        jr nz,SK2
        rla
        jr nc,SK3               ; none there, none wanted
        ld a,(TH)
        cp (hl)
        jr z,SK3
SK2:    ld a,(TH)
        ld (hl),a
        inc l
        ld a,(hl)               ; the old ones become black
        or a
        jr z,SK5
        ld (hl),0
        ld b,a
        ld c,l
        ld a,l
        add a,SB_NE-SB_N
        sub b
        sub b
        ld l,a
        ld sp,hl
SK14:   pop hl
        xor a
        ld (hl),a
        inc h
        ld (hl),a
        ld a,l
        and 1Fh
        or AI
        ld e,a
        ld a,(de)
        and 77h
SK12:   ld h,58h
        ld (hl),a
        djnz SK14
        ld l,c
        ld h,high(SKB)
SK5:    ld a,1
        jr SK4
SK3:    inc l
        xor a
SK4:    ld (SKF2+1),a
        inc l
; the moon: where does it stand?
        ld e,0FFh
        ld a,(SKYT)
        and 40h
        jr z,SK6
        ld a,(TH)
        sub MOONDIR-MOONRIM
        cp 2*MOONRIM+1
        jr nc,SK6
        add a,low(MOONX)
        ld c,a
        ld b,high(MOONX)
        ld a,(bc)
        ld e,a
SK6:    ld a,(SKYR)             ; a new game: the walls will make everything black
        or a
        jr z,SK8
        dec a
        ld (SKYR),a
        inc a
SK8:    ld c,a                  ; C: does it have to be drawn again?
        ld a,e
        cp (hl)                 ; does it stand somewhere else than before?
        ld (hl),a
        jr z,SK9
        inc c
SK9:    inc l
        inc a
        jr z,SK10
        srl e
        call SKLIM              ; or has a wall come into its way, or has one gone?
        jr SK15
SK10:   ld a,l
        add a,5
        ld l,a
SK15:   ld a,c
        or a
        jr nz,SK17
        ld a,(SKYM)             ; no, but it has a new picture: that covers the old one completely
        or a
        jr z,SK17
        dec a
        ld (SKYM),a
        ld a,1
        ld (SKF1+1),a
        jr SK13
SK17:   ld (SKF1+1),a
        or a
        jr z,SK13
        ld a,(hl)               ; its old cells become black
        or a
        jr z,SK13
        ld (hl),0
        ld b,a
        ld a,l
        add a,SB_CE-SB_C
        sub b
        sub b
        ld l,a
        ld sp,hl
SK11:   pop hl
SK16:   ld h,40h
        xor a
        rept 7
        ld (hl),a
        inc h
        endm
        ld (hl),a
        ld a,l
        and 1Fh
        or AI
        ld e,a
        ld a,(de)
        and 77h
SK7:    ld h,58h
        ld (hl),a
        djnz SK11
SK13:   ld sp,0
        ret
; the rows where the walls begin in the 5 columns of the moon.  D = page of this screen, E = first column, HL -> the old ones.  C is increased if they
; have changed
SKLIM:  ld b,5
SKL1:   ld a,(de)
        inc e
        and 0F8h
        cp MOONLOW
        jr c,SKL2
        ld a,MOONLOW
SKL2:   cp (hl)
        jr z,SKL3
        ld (hl),a
        inc c
SKL3:   inc l
        djnz SKL1
        ret

SKY2:   ld h,high(SKB)
SK20:   ld l,low(SKB)
        ld a,l
        add a,SB_P
        ld l,a
        ld a,(hl)
        inc a
        jp z,SKF2
        dec a
        ld (SK29+1),a
        srl a
        ld e,a
        ld a,(SK31+1)
        ld d,a
        inc l
        ld c,0
        call SKLIM              ; (now also things may be in the way)
        ld a,(SK24+1)
        ld d,a
SKF1:   ld a,0                  ; does it have to be drawn?
        or a
        jr nz,SK29
        or c
        jr nz,SK18
        ld a,(SKYNEW)           ; no, but if a wall has coloured a whole column it needs its own colour again
        or a
        jp z,SKF2
        ld a,(hl)
        or a
        jp z,SKF2
        ld b,a
        ld a,l
        add a,SB_CE-SB_C
        sub b
        sub b
        ld l,a
SK19:   ld e,(hl)
        inc l
        ld a,(hl)
        inc l
        ld (de),a
        djnz SK19
        jp SKF2
SK18:   dec l                   ; a thing has come into its way: the next picture will have to draw it again
        ld (hl),0FFh
        jp SKF2
SK29:   ld e,0
        ld (SK27+1),sp
        ld a,l
        sub SB_C-SB_L
        exx
        ld l,a                  ; HL' = where the walls begin
        ld h,high(SKB)
        exx
        ld a,l
        add a,SB_CE-SB_C
        ld l,a
        ld sp,hl
        srl e
        ld c,e                  ; C = column
        ld de,MOON0
        ld ixh,4
        jr nc,SK22
        ld de,MOON1
        inc ixh
SK22:   exx
        ld a,(hl)
        inc l
        exx
        sub 64                  ; IXL = (row where the wall begins) * 4
        add a,a
        add a,a
        ld ixl,a
        ld a,(de)               ; cells in this column: 4, or 2 from the second one on
        inc e
        ld b,a
        cp 4
        ld l,c
        jr z,SK23
        set 5,l
SK23:   ld a,l
        cp ixl
        jr nc,SK28
        ld a,(de)               ; its colour
        inc e
        ld h,a
        push hl
SK24:   ld h,58h
        ld (hl),a
SK25:   ld h,40h
        rept 7
        ld a,(de)
        ld (hl),a
        inc e
        inc h
        endm
        ld a,(de)
        ld (hl),a
        inc e
        ld a,l
        add a,32
        ld l,a
        djnz SK23
        jr SK26
SK28:   ld a,b                  ; the rest is behind the wall
        add a,a
        add a,a
        add a,a
        add a,b
        add a,e
        ld e,a
SK26:   inc c
        dec ixh
        jr nz,SK22
        ld hl,0
        add hl,sp
SK27:   ld sp,0
        ld a,l                  ; how many are there?
        and 3Fh
        sub SB_CE
        neg
        rrca
        ld b,a
        ld a,l
        and 0C0h
        or SB_C
        ld l,a
        ld (hl),b

SKF2:   ld a,0                  ; do the sparks have to be drawn?
        or a
        ret z
        ld a,(SKYT)
        add a,a
        ret nc
        rra
        and 3Fh
        ld (SK32+1),a
        ld (SK37+1),sp
        ld a,(SK20+1)
        add a,SB_NE
        ld l,a
        ld h,high(SKB)
        ld sp,hl
        ld a,(TH)               ; the first one that can be seen
        cpl
        sub 18
        ld b,a
        rrca
        rrca
        rrca
        and 1Fh
        add a,low(SPARKT)
        ld e,a
        ld d,high(SPARKT)
        ld a,b                  ; 0..7 directions from the left edge
        cpl
        and 7
        add a,a
        add a,a
        add a,a
        add a,a
        add a,low(SPARKX)
        ld c,a
        ld b,high(SPARKX)
        ld ixl,NSPARK
SK30:   ld a,(de)
        or a
        jp m,SK38               ; there is none
SK32:   sub 0
        and 3Fh
        add a,71
        ld h,a
        ld a,(bc)               ; column
        ld l,a
        ld a,h
SK31:   ld h,WPAGE
        cp (hl)
        jr nc,SK38              ; behind the wall
        sub 71
        ld h,a
        and 38h
        add a,a
        add a,a
        or l
        ld l,a
        ld a,h
        and 6
SK33:   or 40h
SK34:   ld h,58h
        ld (hl),42h
        ld h,a
        push hl
        inc c
        ld a,(bc)
        inc c
        ld (hl),a
        inc h
        ld (hl),a
SK35:   ld a,e                  ; next one
        inc a
        and 1Fh
        or low(SPARKT)
        ld e,a
        dec ixl
        jp nz,SK30
        ld hl,0
        add hl,sp
SK37:   ld sp,0
        ld a,l                  ; how many are there?
        and 3Fh
        sub SB_NE
        neg
        rrca
        ld b,a
        ld a,l
        and 0C0h
        or SB_N
        ld l,a
        ld (hl),b
        ret
SK38:   inc c
        inc c
        jr SK35
SKYEND1:
        ds (-$) and 1Fh
        T_SPARKS
        ds (-$) and 0FFh
        T_MOON0
        T_POS
        ds (-$) and 7Fh
SKB:    ds 3
        db 0FFh
        ds 60+3
        db 0FFh
        ds 60
        T_GROUPS
SKYEND:
        org SKYC2
        T_MOON1
SKYEND2:
