; Bank 2, 8A00h: everything that draws the black lines along the edges.  The page before it is a scaler without texel rows (for materials that
; change only across the wall), the tables for sloped edges follow (see edges() in tools/engine/gen.py).
; A texture column stops at an even row.  Then its lower end follows: perhaps one more row of texture (T), the black line, the floor (rows of dots
; and empty rows) down to the end of the cell.  L4x: line of 4 rows below walls, x = row in the cell where it starts.  L2x: 2 rows, below steps.
; SP is still inside the texture here, so BC has to stay what the last POP has read: the interrupt handler repairs the texture with it.  A = 0: black.
FROW    macro                   ; two rows of the floor, from an even row on
        ld (hl),55h
        inc h
        ld (hl),a
        inc h
        endm
FEND    macro                   ; the last two rows of the cell
        ld (hl),55h
        inc h
        ld (hl),a
        jp TRET
        endm
BROW    macro                   ; black row
        ld (hl),a
        inc h
        endm
TROW    macro                   ; one more row of the texture
        ld (hl),c
        inc h
        endm
DOWN    macro                   ; next cell
        ld h,d
        ld a,l
        add a,e
        ld l,a
        xor a
        endm
H_L0:   ld ix,TRET
        jp COLC
H_L40:  ld ix,L40
        jp COLC
H_L42:  ld ix,L42
        jp COLC
H_L44:  ld ix,L44
        jp COLC
H_L45:  ld ix,L45
        jp COLC
H_L46:  ld ix,L46
        jp COLC
H_L47:  ld ix,L47
        jp COLC
H_L20:  ld ix,L20
        jp COLC
H_L21:  ld ix,L21
        jp COLC
H_L22:  ld ix,L22
        jp COLC
H_L23:  ld ix,L23
        jp COLC
H_L24:  ld ix,L24
        jp COLC
H_L25:  ld ix,L25
        jp COLC
H_L26:  ld ix,L26
        jp COLC
H_L27:  ld ix,L27
        jp COLC
H_L6:   ld ix,L6                ; six black rows: 2-7
        jp COLC
L40:    xor a                   ; line in rows 0-3 (or 1-4)
        BROW
        BROW
        BROW
        BROW
        FROW
        FEND
L6:     xor a                   ; 2-7
        BROW
        jr L42B
L42:    TROW                    ; 3-7
        xor a
L42B:   BROW
        BROW
        BROW
        BROW
        ld (hl),a
        jp TRET
L44:    xor a                   ; 4-7
        BROW
        BROW
        BROW
        ld (hl),a
        jp TRET
L45:    TROW                    ; 5-7 and 0
        xor a
        BROW
        BROW
        ld (hl),a
        DOWN
        BROW
        BROW
        FROW
        FROW
        FEND
L46:    xor a                   ; 6-7 and 0-1
        BROW
        ld (hl),a
        DOWN
        BROW
        BROW
        FROW
        FROW
        FEND
L47:    TROW                    ; 7 and 0-2
        xor a
        ld (hl),a
        DOWN
        BROW
        BROW
        BROW
        BROW
        FROW
        FEND
L20:    xor a                   ; 0-1
        BROW
        BROW
        FROW
        FROW
        FEND
L21:    TROW                    ; 1-2
        xor a
        BROW
        BROW
        BROW
        FROW
        FEND
L22:    xor a                   ; 2-3
        BROW
        BROW
        FROW
        FEND
L23:    TROW                    ; 3-4
        xor a
        BROW
        BROW
        BROW
        FEND
L24:    xor a                   ; 4-5
        BROW
        BROW
        FEND
L25:    TROW                    ; 5-6
        xor a
        BROW
        BROW
        ld (hl),a
        jp TRET
L26:    xor a                   ; 6-7
        BROW
        ld (hl),a
        jp TRET
L27:    TROW                    ; 7 and 0
        xor a
        ld (hl),a
        ld h,d
        ld a,l
        add a,e
        ld l,a
        jr nc,L27B
        ld a,d                  ; (rows 127 and 128, only with the eye very low: the next third of the screen)
        add a,8
        ld h,a
L27B:   xor a
        BROW
        BROW
        FROW
        FROW
        FEND
; --- edge of a floor that ends here: line of two rows, then our floor to the end of the cell   [L20, L22, L24 or L26] [address of the first row]
H_BRK:  pop ix
        pop hl
        ld (LST+1),sp
        jp (ix)
; --- corner of a wall: the light at the upper edge of the next column has gaps, and after it   [E = pixels];  [FFh] [pair of bytes for that column]
H_RIM:  pop de
        ld a,e
        ld (RIM+1),a
        ret
H_RIM2: pop de
        ld a,e
        ld (RIM+1),a
        pop de
        ret
; --- sloped edge: rows of a table are mixed into the picture, C = pixels to keep, B = pixels to set, down to the end of the last cell
;     [entry into the loop: row in the cell] [D = cells - 1, E = 32; at the feet of walls see MK1] [address of the first row] [table]
H_MIX:  pop iy
        pop de
        pop bc
        pop hl
        ld (MIXSP+1),sp
        di                      ; BC must match the pair below SP before an interrupt may come
        ld sp,hl
        ld h,b
        ld l,c
        pop bc
        ei
        xor a
        jp (iy)
MIXA    macro                   ; keep and set
        ld a,(hl)
        and c
        or b
        ld (hl),a
        inc h
        endm
MIXK    macro                   ; only keep
        ld a,(hl)
        and c
        ld (hl),a
        inc h
        endm
MIXN    macro loop              ; next cell
        local down
        dec d
        jp m,MIXSP
        ld a,l
        add a,e
        ld l,a
        jr c,down               ; (next third of the screen)
        ld a,h
        sub 8
        ld h,a
down:   jp loop
        endm
MIXSP:  ld sp,0
        ret
; --- cells in which our floor begins below the picture behind it: only their colour   [address of the first one] [B = cells]
H_GRN:  pop hl
        pop bc
        ld de,32
GRNL:   ld a,h                  ; the four rows of cells next to the horizon and all above it are dim
        rrca
        and l
        rrca
        and 40h
        or FLOORC
        ld (hl),a
        add hl,de
        djnz GRNL
        ret
; --- four or eight rows of the picture for each row of the table in the loops for sloped feet of walls (MK2, MW2), and back to two
H_POP2: ld a,0C1h               ; POP BC
        jr POPS8
H_POP8: xor a                   ; NOP
POPS8:  ld (MK2+18),a
        ld (MW2+11),a
        jr POPS4
H_POP4: xor a
POPS4:  ld (MK2+9),a
        ld (MK2+27),a
        ld (MW2+6),a
        ld (MW2+16),a
        ret
        ds LINES+200h-$
MO1:    rept 8                  ; one row of the picture for each row of the table, set in every row
        pop bc
        MIXA
        endm
        MIXN MO1
MO2:    rept 4                  ; two rows for each row
        pop bc
        MIXA
        MIXA
        endm
        MIXN MO2
MO4:    rept 2                  ; four
        pop bc
        MIXA
        MIXA
        MIXA
        MIXA
        endm
        MIXN MO4
MO8:    pop bc                  ; eight
        rept 8
        MIXA
        endm
        MIXN MO8
        ds LINES+300h-$
MF1:    rept 4                  ; the same for edges of a floor, which has dots only in even rows
        pop bc
        MIXA
        pop bc
        MIXK
        endm
        MIXN MF1
; --- sloped foot of a wall: no pixel is ever seen in the wrong colour.  D cells in the colour of the wall: the table only takes pixels away, the floor in
;     them stays black.  E cells in the colour of the floor (perhaps none): it only sets pixels, the wall in them is black.  A = 0
FOOTN   macro                   ; next cell: -> HL
        local down
        ld a,l
        add a,32
        ld l,a
        jr c,down               ; (next third of the screen)
        ld a,h
        sub 8
        ld h,a
down:
        endm
KEEP1   macro
        ld a,(hl)
        and c
        ld (hl),a
        inc h
        endm
MK1:    rept 8                  ; one row of the picture for each row of the table
        pop bc
        KEEP1
        endm
        FOOTN
        dec d
        jr nz,MK1
        inc e
        dec e
        jp z,MIXSP
MW1:    xor a
        rept 4
        pop bc
        ld (hl),b
        inc h
        pop bc
        ld (hl),a
        inc h
        endm
        dec e
        jp z,MIXSP
        FOOTN
        jr MW1
MK2:    rept 4                  ; two.  Four or eight: H_POP4 or H_POP8 have taken some of the POPs away
        pop bc
        KEEP1
        KEEP1
        endm
        FOOTN
        dec d
        jr nz,MK2
        inc e
        dec e
        jp z,MIXSP
MW2:    xor a
        rept 4
        pop bc
        ld (hl),b
        inc h
        ld (hl),a
        inc h
        endm
        dec e
        jp z,MIXSP
        FOOTN
        jr MW2
LEND:
