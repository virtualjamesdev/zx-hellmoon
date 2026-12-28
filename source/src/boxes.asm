; Bank 0, included by walls.asm.  Mirrors round_off() of tools/engine/ref.py.
; ------------------------------------------------------------ in a gap between the tables: the stair steps of the black box around
; a thing become slopes.  A = flags of the column: left neighbour higher, right one higher, left one lower, right one lower
; C = column, E = row of its first cell, B = end of its last one, D has to be kept -> IXH = end of the last cell that is touched
        org 0DF00h
WTAB:   db 6,low(H_WU1),20,low(H_WD1)           ; 8 rows: masks, handler above the box, the same below it
        db 6,low(H_WU2),20,low(H_WD2)           ; 16 rows
        db 0,low(H_WU4),14,low(H_WD4)           ; 24 rows
TROUND: ld (TRF1+1),a
        ld (TRF2+1),a
        ld l,a
        ld a,d
        ld (TRD+1),a
        ld a,l
        and 0C0h
        jp z,TRLO
        ld h,FPAGE
        ld l,c
        set 5,l
        ld a,e
        sub (hl)                ; rows between it and the beginning of the window
        jp z,TRLO
        ld (TRR1+1),a
        ld a,(TRF1+1)
        rla                     ; carry: left neighbour
        ld a,(TYO+1)
        exx                     ; HL' -> the next column
        jr nc,TRU1
        ld e,a
        ld a,l
        sub 8
        ld c,a
        ld a,h
        sbc a,0
        ld b,a
        ld a,(bc)
        add a,e
        jr TRU2
TRU1:   add a,(hl)
TRU2:   ld e,a
        ld a,(de)               ; first row of the neighbour
        exx
        and 0F8h
        ld l,a
        ld a,e
        sub l                   ; height of the step
        jr z,TRLO
        cp 25
        jr c,TRU3
        ld a,24
TRU3:   ld d,a
TRR1:   ld a,0
        cp d
        jr c,TRU4
        ld a,d
TRU4:   rrca
        rrca
        rrca
        ld h,a
        push hl                 ; cells
        ld a,d
        rrca
        add a,low(WTAB)-4
        ld l,a
        ld h,high(WTAB)
        ld d,(hl)
        inc l
        ld a,(hl)
        ld (TRH1+1),a
TRF1:   ld a,0
        rlca                    ; left neighbour higher: the slope falls to the right
        and 1
        add a,high(MASKS)
        ld h,a
        ld l,d
        push hl                 ; masks
        ld l,e
        dec l
        ADR0 RB12
        push hl                 ; the row above the box
TRH1:   ld l,0
        ld h,high(H_WU1)
        push hl
TRLO:   ld a,(TRF2+1)
        and 30h
        jr z,TRX
        ld h,FPAGE
        ld l,c
        ld a,(hl)
        and 0F8h
        sub b                   ; rows between it and the end of the window
        jr z,TRX
        ld (TRR2+1),a
        ld a,(TRF2+1)
        and 20h                 ; NZ: left neighbour
        ld a,(TYO+1)
        exx
        jr z,TRL1
        ld e,a
        ld a,l
        sub 7
        ld c,a
        ld a,h
        sbc a,0
        ld b,a
        ld a,(bc)
        add a,e
        jr TRL2
TRL1:   inc hl
        add a,(hl)
        dec hl
TRL2:   ld e,a
        ld a,(de)               ; end of the neighbour
        exx
        add a,7
        and 0F8h
        sub b
        jr z,TRX
        cp 25
        jr c,TRL3
        ld a,24
TRL3:   ld d,a
TRR2:   ld a,0
        cp d
        jr c,TRL4
        ld a,d
TRL4:   ld h,a
        add a,b
        ld ixh,a
        ld a,h
        rrca
        rrca
        rrca
        ld h,a
        push hl                 ; cells
        ld a,d
        rrca
        add a,low(WTAB)-2
        ld l,a
        ld h,high(WTAB)
        ld d,(hl)
        inc l
        ld a,(hl)
        ld (TRH2+1),a
TRF2:   ld a,0
        rrca                    ; right neighbour lower: the slope falls to the right
        rrca
        rrca
        rrca
        and 1
        add a,high(MASKS)
        ld h,a
        ld l,d
        push hl                 ; masks
        ld l,b
        ADR0 RB13
        push hl                 ; the row below the box
TRH2:   ld l,0
        ld h,high(H_WD1)
        push hl
TRX:
TRD:    ld d,0
        jp TFLAT
GE_DF00:
; ------------------------------------------------------------ in another gap: two routines of things.asm
        org 0FCC8h
; E = thing, D = player, C = lower, B = upper limit -> NZ: the thing is outside of them, carry: and the player is not on the same side
BEF1:   ld a,e
        cp c
        jr nc,BE1
        ld a,d
        cp c
        ccf
        jr BE2
BE1:    cp b
        jr nc,BE3
        xor a                   ; between the two
        ret
BE3:    ld a,d
        cp b
BE2:    ld a,1
        inc a
        ret                     ; (INC keeps the carry)
; A = position in units of 16 bytes -> HL = address
CADDR:  ld l,a
        ld h,0
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,hl
        ld bc,SLOTS
        add hl,bc
        ret
GE_FCC8:
; ------------------------------------------------------------ in two more gaps: the last cells of the window belong to a nearer step.
; Those that have the colour of the floor already keep it
        org 0FC30h
TSHAR:  ld a,c
        or CB
        ld l,a
        ld a,(WB6+1)
        ld h,a
        ld a,(hl)
        jp TSHA2
GE_FC30:
        org 0DDE0h
TSHA2:  ld l,d
        call FIRSTF
        ld d,l
        cp b
        jr nc,TSHA3
        ld b,a
TSHA3:  ld a,e
        cp b
        jp c,TATT
        jp TATT2                ; none is left
; A = what is known about the floor of a column: end + number of cells above it that have its colour -> A = the first one of them, D is lost
FIRSTF: ld d,a
        and 7
        rlca
        rlca
        rlca
        neg
        add a,d
        and 0F8h
        ret
GE_DDE0:
; in another gap: the picture that is needed next (things.asm) is copied from bank 3.  HL = where it goes, A' = its tag
        org 0F700h
TNCOPY: ex de,hl                ; DE = where it goes
        ex af,af'
        push af
        and 0Fh
        add a,0C0h
        ld l,a
        ld h,THTAB
        ld c,(hl)               ; C = its middle / 4
        pop af
        ld l,a
        ld h,PICT+1
        ld b,(hl)
        dec h
        ld l,(hl)
        ld h,b
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,hl
        ld a,h
        or 0C0h
        ld h,a                  ; HL = where it is
        srl b
        srl b                   ; B = length / 16
        ld a,(TTAG+1)
        and 0B0h
        cp 10h                  ; Z: in a mirror
        jp SW3
GE_F700:
