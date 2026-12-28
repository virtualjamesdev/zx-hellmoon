; Draw phase.  SP walks through the display list; every command starts with the address of its handler,
; so RET is the dispatcher.  The geometry phase pushed the list front to back, it is executed back to front.
; Row addresses always point into the back buffer.
; While SP walks through a texture the interrupt handler repairs the two bytes that it clobbers (see isr.asm).

; --- texture column; the last 0..6 rows of its lowest cell are black (other ends: lines.asm)   [exit slot] [texture] [entry] [screen address]
H_C6:   ld ix,TAIL6
        jp COLC
H_C4:   ld ix,TAIL4
        jp COLC
H_C2:   ld ix,TAIL2
        jp COLC
H_C0:   ld ix,TRET
COLC:   ld hl,2471h             ; undo the previous exit patch: LD (HL),C / INC H
UNP:    ld (DUMMY),hl
        pop hl
        ld (UNP+1),hl
        ld (hl),0DDh            ; JP (IX)
        inc l
        ld (hl),0E9h
        pop hl
        pop iy
        pop de
        ld (LST+1),sp
        di                      ; BC must match the pair below SP before an interrupt may come
        ld sp,hl
        pop bc
        ei
        ex de,hl
        ld a,h
        and 0F8h
        ld d,a
        ld e,32
RIM:    ld (hl),0FFh            ; the light along the upper edge of walls (the scaler begins after its first LD; for things it writes this row again)
        jp (iy)
TAIL6:  ld (hl),0
        inc h
        ld (hl),0
        inc h
TAIL4:  ld (hl),0
        inc h
        ld (hl),0
        inc h
TAIL2:  ld (hl),0
        inc h
        ld (hl),0
TRET:
LST:    ld sp,0
        ret
DUMMY:  dw 0

; --- n black rows inside one character cell   [address of the first row]
BLKN    macro n
        pop hl
        if n > 1
        xor a
        rept n-1
        ld (hl),a
        inc h
        endm
        ld (hl),a
        else
        ld (hl),0
        endif
        ret
        endm
H_BLK1: BLKN 1
H_BLK2: BLKN 2
H_BLK3: BLKN 3
H_BLK4: BLKN 4
H_BLK5: BLKN 5
H_BLK6: BLKN 6
H_BLK7: BLKN 7
H_BLK8: BLKN 8

; --- what is known about the column after this frame   [address in the W page] [E = value, D = state of the attributes]
SETE:   ld (hl),e
        ld a,l
        or AI
        ld l,a
        ld (hl),d
        ret
H_MAX:  pop hl
        pop de
        ld a,(hl)
        cp e
        ret nc
        jr SETE

; a thing in this column: rows E .. D-1   [address in the W page] [E, D]
H_THG:  pop hl
        pop de
        ld a,(hl)
        cp e
        jr c,HTH1
        ld (hl),e
HTH1:   set 5,l
        ld b,(hl)
        ld a,b                  ; (what was known about the cells above its end is not true any more)
        and 0F8h
        cp d
        jr nc,HTH2
        ld a,d
HTH2:   ld (hl),a
        ld a,e
        and 0F8h
        ld e,a
        set 6,l
        bit 7,(hl)
        jr nz,HTH3
        set 7,(hl)              ; the colour of the cells above it stays valid, down to those in the colour of the floor
        ld a,b
        and 7
        add a,a
        add a,a
        add a,a
        ld d,a
        ld a,b
        and 0F8h
        sub d
        res 5,l
        cp e
        jr c,HTH4
        ld a,e
HTH4:   ld (hl),a
        ret
HTH3:   res 5,l
        ld a,(hl)
        cp e
        ret c
        ld (hl),e
        ret

; --- run a list: HL = its lowest address
DRAW:
        ld (DRSP+1),sp
        ld sp,hl
        ret
H_END:
DRSP:   ld sp,0
        ret
        ds HANDLERS+100h-$                ; (the groups of handlers must not cross a page)

; --- black slope in a stair step of the box around a thing: whole cells, 1, 2 or 4 rows per mask, from the box away
;     [its row next to the box] [masks] [B = cells]
WROW    macro                   ; one row
        ld a,(de)
        and (hl)
        ld (hl),a
        endm
WROW2   macro                   ; one more row with the same mask
        ld a,c
        and (hl)
        ld (hl),a
        endm
H_WD1:  pop hl                  ; downwards.  8 rows: always one cell
        pop de
        pop bc
        rept 7
        WROW
        inc e
        inc h
        endm
        WROW
        ret
H_WD2:  pop hl                  ; 16 rows
        pop de
        pop bc
WD2L:   rept 4
        ld a,(de)
        ld c,a
        and (hl)
        ld (hl),a
        inc h
        WROW2
        inc h
        inc e
        endm
        dec b
        ret z
        ld a,l
        add a,32
        ld l,a
        jr c,WD2L
        ld a,h
        sub 8
        ld h,a
        jr WD2L
H_WD4:  pop hl                  ; 24 rows
        pop de
        pop bc
WD4L:   rept 2
        ld a,(de)
        ld c,a
        and (hl)
        ld (hl),a
        rept 3
        inc h
        WROW2
        endm
        inc h
        inc e
        endm
        dec b
        ret z
        ld a,l
        add a,32
        ld l,a
        jr c,WD4L
        ld a,h
        sub 8
        ld h,a
        jr WD4L
; --- floor cells with their attributes (always in the middle third)   [address of the top row] [B = cells, C = 55h]
H_FLR:
        pop hl
        pop bc
        ld e,0
        ld d,h
FLRL:   rept 4
        ld (hl),c
        inc h
        ld (hl),e
        inc h
        endm
        ld a,h
        add a,9                 ; 50h -> 59h, D0h -> D9h
        ld h,a
        ld a,l                  ; the four rows of cells next to the horizon are dim
        rrca
        and 40h
        or FLOORC
        ld (hl),a
        ld h,d
        ld a,l
        add a,32
        ld l,a
        djnz FLRL
        ret
; --- attributes of one column   [address] [A = attribute] [entry in ATTRC]
H_ATTR:
        pop hl
        pop af
        ld de,32
        ret
ATTRC:  rept 15
        ld (hl),a
        add hl,de
        endm
        ld (hl),a
ATTRE:  ret
        ds HANDLERS+200h-$
H_WU1:  pop hl                  ; upwards.  8 rows: always one cell
        pop de
        pop bc
        rept 7
        WROW
        inc e
        dec h
        endm
        WROW
        ret
H_WU2:  pop hl                  ; 16 rows
        pop de
        pop bc
WU2L:   rept 4
        ld a,(de)
        ld c,a
        and (hl)
        ld (hl),a
        dec h
        WROW2
        dec h
        inc e
        endm
        dec b
        ret z
        ld a,l
        sub 32
        ld l,a
        jr c,WU2L
        ld a,h
        add a,8
        ld h,a
        jr WU2L
H_WU4:  pop hl                  ; 24 rows
        pop de
        pop bc
WU4L:   rept 2
        ld a,(de)
        ld c,a
        and (hl)
        ld (hl),a
        rept 3
        dec h
        WROW2
        endm
        dec h
        inc e
        endm
        dec b
        ret z
        ld a,l
        sub 32
        ld l,a
        jr c,WU4L
        ld a,h
        add a,8
        ld h,a
        jr WU4L

; --- any number of black rows   [address] [B = rows, C = 0]
H_BLK:
        pop hl
        pop bc
        ld a,h
        and 7
        jr z,BLKC
BLKH:   ld (hl),c               ; rows up to the next cell
        inc h
        dec b
        ret z
        ld a,h
        and 7
        jr nz,BLKH
BLKX:   ld a,l                  ; HL is 8 rows too far
        add a,32
        ld l,a
        jr c,BLKC
        ld a,h
        sub 8
        ld h,a
BLKC:   ld a,b                  ; whole cells
        sub 8
        jr c,BLKT
        ld b,a
        rept 8
        ld (hl),c
        inc h
        endm
        jr nz,BLKX
        ret
BLKT:   inc b                   ; the rest
        dec b
        ret z
BLKU:   ld (hl),c
        inc h
        djnz BLKU
        ret
; --- the program starts here
START:  di
        ld sp,STACK
        ld a,0BEh
        ld i,a
        im 2
        ei
        BANK 1,BK9
        call GAME0
        jp MAINLP
; --- what is known about the floor after this frame   [address in the W page] [D = value]
H_SETH: pop hl
        pop de
        ld (hl),d
        set 6,l
        set 7,(hl)
        res 3,(hl)
        ret
; the same for a wall that hangs above an opening   [address of CT] [E = CT, D = end of the last cell that it touches: no clean floor before that]
H_SET:  pop hl
        pop de
        ld (hl),e
        set 5,l
        ld a,(hl)
        and 0F8h
        cp d
        jr nc,HS1
        ld a,d
HS1:    ld (hl),a
        set 6,l
        ld (hl),80h
        ret
