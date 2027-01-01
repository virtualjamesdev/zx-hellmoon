; Bank 16, second 8K, mapped at E000h while a picture is finished.
; Converts the Spectrum screen just drawn into Layer 2, paints a desert sky,
; and puts the sandworm on the horizon, rising out of the dunes.

        org 0E000h
HOOK:   di
        ld a,(0BD07h)           ; BUF, the screen DRAWF has just finished
        ld (WHICH),a
        or a
        jr z,SCR0
        ld bc,243Bh             ; shadow screen: bank 7 into slot 6, code stays at E000h
        ld a,56h
        out (c),a
        ld bc,253Bh
        ld a,14
        out (c),a
        ld hl,0C000h
        ld de,0D800h
        jr SCR1
SCR0:   ld hl,4000h
        ld de,5800h
SCR1:   ld (PIXBASE),hl
        ld (ATRBASE),de
        ld a,(WHICH)
        ld hl,0BA00h
        or a
        jr z,CT0
        ld hl,0BB00h
CT0:    ld (CTBASE),hl
        call FINDWORM

        xor a
        ld (ROW),a
ROWLP:  ld a,(ROW)
        call ULAADR
        ld (BITPTR),hl          ; ULAATR uses DE, so the bitmap pointer is saved
        ld a,(ROW)
        call ULAATR
        ld (ATRPTR),hl
        ld de,(BITPTR)

        ld a,(ROW)
        ld c,a
        and 3Fh
        ld h,a
        ld l,0
        ld (L2PTR),hl
        ld a,c
        and 0C0h                ; bits 7..6 pick the 16K third of the 256x192 screen
        or 3                    ; write map, and keep Layer 2 visible
        ld bc,123Bh
        out (c),a

        ld a,32
        ld (COLS),a
COLLP:  ld a,(de)
        inc de
        ld c,a                  ; bits, high bit first
        ld hl,(ATRPTR)
        ld a,(hl)
        inc hl
        ld (ATRPTR),hl
        call CELLCOL
        ld hl,(L2PTR)
        ld b,8
BITLP:  ld a,(PAPC)
        rl c
        jr nc,BPAP
        ld a,(INKC)
BPAP:   ld (hl),a
        inc hl
        djnz BITLP
        ld (L2PTR),hl

        ld a,(COLS)
        dec a
        ld (COLS),a
        jp nz,COLLP

        ld a,(ROW)
        cp 128
        call c,SKYROW
        ld a,(ROW)
        inc a
        ld (ROW),a
        cp 192
        jp c,ROWLP

        call DRAWWORM

        ld bc,123Bh
        ld a,2                  ; Layer 2 stays visible, ROM returns to 0000h
        out (c),a
        ; slot 6 can go back now. Slot 7 still holds this code, so bank 2 restores it.
        ld bc,243Bh
        ld a,56h
        out (c),a
        ld bc,253Bh
        ld a,0FFh
        out (c),a

        ld hl,0BD07h
        ld a,(hl)
        xor 1
        ld (hl),a
        ld a,1
        ld (0BD4Fh),a
        ei
        ret

; A = row. Bitmap address from the classic layout, plus the screen base.
ULAADR: ld c,a
        and 0C0h
        rrca
        rrca
        rrca
        ld b,a
        ld a,c
        and 7
        or b
        ld b,a
        ld a,(PIXBASE+1)
        or b
        ld h,a
        ld a,c
        and 38h
        rlca
        rlca
        ld l,a
        ret

; A = row. Attribute address: 5800h or D800h, plus (row / 8) * 32.
ULAATR: ld c,a
        and 0F8h
        ld l,a
        ld h,0
        add hl,hl
        add hl,hl
        ld de,(ATRBASE)
        add hl,de
        ld a,c
        and 7                   ; kept so the caller still sees the row in A if needed
        ld a,c
        ret

; Place the sandworm from the view direction. The engine moon picture is only
; a cue for the original sky, and Layer 2 keeps the worm on the horizon.
FINDWORM:
        xor a
        ld (WSEEN),a
        ld a,(0BD70h)           ; SKYT, bit 6 set while the sky is open
        and 40h
        ret z
        ld a,(0BD05h)           ; TH high byte, the direction of the view
        sub 248                 ; the worm stands where the moon stood
        ld c,a
        jp p,FWPOS
        cp 227                  ; more than 29 steps to the left
        ret c
        jr FWGOT
FWPOS:  cp 30
        ret nc
FWGOT:  ld a,c
        add a,32
        ld hl,XTAB
        add a,l
        ld l,a
        ld a,0
        adc a,h
        ld h,a
        ld a,(hl)
        cp 255
        ret z
        ld (WX),a
        ld a,1
        ld (WSEEN),a
        ; rise and sink, then open the maw, from the frame clock
        ld a,(0BD4Eh)           ; TICKS
        ld c,a
        and 63
        cp 32
        jr c,FWR1
        ld b,a
        ld a,63
        sub b
FWR1:   add a,a                 ; 0..62
        ld (WRIse),a
        ld a,c
        and 63
        cp 40
        ld a,0
        jr c,FWR2
        ld a,1
FWR2:   ld (WMAW),a
        ret
XTAB:   db 255,255,255,18,23,28,33,38,42,47,51,55,60,64,67,71,75,79,82,86,89,93,96,99,103,106,109,112,115,119,122,125,128,131,134,137,141,144,147,150,153,157,160,163,167,170,174,177,181,185,189,192,196,201,205,209,214,218,223,228,233,238,255,255

; A = attribute. Sets INKC and PAPC to Layer 2 colours.
CELLCOL:
        ld (ATTR),a
        and 7
        ld b,a
        ld a,(ATTR)
        and 40h
        ld a,b
        jr z,INKN
        add a,8
INKN:   ld hl,PAL
        add a,l
        ld l,a
        ld a,0
        adc a,h
        ld h,a
        ld a,(hl)
        ld (INKC),a
        ld a,(ATTR)
        rrca
        rrca
        rrca
        and 7
        ld b,a
        ld a,(ATTR)
        and 40h
        ld a,b
        jr z,PAPN
        add a,8
PAPN:   ld hl,PAL
        add a,l
        ld l,a
        ld a,0
        adc a,h
        ld h,a
        ld a,(hl)
        ld (PAPC),a
        ret

; Paint the desert sky over one converted view row, using the wall tops.
SKYROW: ld a,(ROW)
        ld c,a
        and 3Fh
        ld h,a
        ld l,0
        ld a,c
        and 0C0h
        or 3
        ld bc,123Bh
        out (c),a
        ld a,0
        ld (WX0),a
SPCOL:  ld hl,(CTBASE)
        ld a,(WX0)
        rrca
        rrca
        rrca
        and 31
        add a,l
        ld l,a
        ld a,(hl)
        sub 64
        jr c,SPNEXT
        jr z,SPNEXT
        ld c,a
        ld a,(ROW)
        cp c
        jr nc,SPNEXT
        ld a,(ROW)
        and 3Fh
        ld h,a
        ld a,(WX0)
        ld l,a
        ld (L2PTR),hl
        call SKYCOL
        ld hl,(L2PTR)
        ld b,8
SPPIX:  ld (hl),a
        inc hl
        djnz SPPIX
SPNEXT: ld a,(WX0)
        add a,8
        ld (WX0),a
        jr nz,SPCOL
        ret

; A = Layer 2 colour for a sky pixel. X is the low byte of L2PTR.
SKYCOL: ld a,(ROW)
        cp 22
        jr nc,SK1
        ld a,11
        jr SK2
SK1:    cp 44
        jr nc,SK3
        ld a,10
        jr SK2
SK3:    ld a,3
SK2:    ld (SKYCOLR),a
        ; twin suns, high in the hot sky
        ld a,(L2PTR)
        sub 70
        cp 14
        jr nc,SN2
        ld a,(ROW)
        sub 10
        cp 14
        jr nc,SN2
        ld a,6
        ret
SN2:    ld a,(L2PTR)
        sub 96
        cp 10
        jr nc,DUNE
        ld a,(ROW)
        sub 16
        cp 10
        jr nc,DUNE
        ld a,5
        ret
DUNE:   ; sand along the horizon, just above the wall in this column
        ld hl,(CTBASE)
        ld a,(L2PTR)
        rrca
        rrca
        rrca
        and 31
        add a,l
        ld l,a
        ld a,(hl)
        sub 64
        ld c,a                  ; wall top
        ld a,(ROW)
        ld b,a
        ld a,c
        sub b
        jr c,SKYP
        jr z,SKYP
        cp 7
        jr nc,SKYP
        cp 2
        ld a,4
        ret nc
        ld a,(L2PTR)
        and 7
        cp 4
        ld a,5                  ; sunlit crest
        ret c
        ld a,4
        ret
SKYP:   ld a,(SKYCOLR)
        ret

; Draw the sandworm on the horizon. Its base stays in the dune sand.
DRAWWORM:
        ld a,(WSEEN)
        or a
        ret z
        ld a,(WRIse)
        cp 3
        ret c
        ; height grows with the sky picture, and never leaves the sand
        ld a,(WRIse)
        srl a
        add a,12
        cp 32
        jr c,WH1
        ld a,32
WH1:    ld (WHGT),a
        ; horizon under the worm
        ld hl,(CTBASE)
        ld a,(WX)
        rrca
        rrca
        rrca
        and 31
        add a,l
        ld l,a
        ld a,(hl)
        sub 64
        cp 18
        ret c
        cp 120
        ret nc
        ld (WBASE),a
        ld a,(WBASE)
        ld b,a
        ld a,(WHGT)
        ld c,a
        ld a,b
        sub c
        ld (WTOP),a
WRY:    ld a,(WTOP)
        ld b,a
        ld a,(WBASE)
        cp b
        ret c
        ld a,(WTOP)
        ld (WROW),a
        ; half width: narrow at the head, wider where it meets the sand
        ld a,(WBASE)
        ld b,a
        ld a,(WROW)
        ld c,a
        ld a,b
        sub c
        ld b,a                  ; distance above the base
        ld a,(WHGT)
        sub b
        srl a
        add a,4
        cp 12
        jr c,WW1
        ld a,12
WW1:    ld (WHALF),a
        ld a,(WX)
        ld b,a
        ld a,(WHALF)
        ld c,a
        ld a,b
        sub c
        ld (WX0),a
        ld a,c
        add a,a
        inc a
        ld (WWID),a
WRX:    ld a,(WX0)
        cp 32
        jr c,WRN
        cp 224
        jr nc,WRN
        ; only in open sky, so a near wall still hides the worm
        ld hl,(CTBASE)
        ld a,(WX0)
        rrca
        rrca
        rrca
        and 31
        add a,l
        ld l,a
        ld a,(hl)
        sub 64
        ld c,a
        ld a,(WROW)
        cp c
        jr nc,WRN
        call WORMCOL
        call L2PLOT
WRN:    ld a,(WX0)
        inc a
        ld (WX0),a
        ld a,(WWID)
        dec a
        ld (WWID),a
        jr nz,WRX
        ld a,(WTOP)
        inc a
        ld (WTOP),a
        jr WRY

; colour of the worm pixel at WX0, WROW
WORMCOL:
        ld a,(WMAW)
        or a
        jr z,WBODY
        ; open maw in the upper half, where the moon opened its eye
        ld a,(WBASE)
        ld b,a
        ld a,(WHGT)
        srl a
        ld c,a
        ld a,b
        sub c
        ld c,a                  ; maw centre row
        ld a,(WROW)
        sub c
        jr nc,WM1
        neg
WM1:    cp 4
        jr nc,WBODY
        ld a,(WX0)
        ld b,a
        ld a,(WX)
        sub b
        jr nc,WM2
        neg
WM2:    cp 3
        jr nc,WBODY
        ld a,13
        ret
WBODY:  ld a,(WROW)
        and 3
        jr z,WRIDGE
        ld a,8
        ret
WRIDGE: ld a,9
        ret

; plot A at WX0, WROW in Layer 2
L2PLOT: ld (WPAL),a
        ld a,(WROW)
        ld c,a
        and 3Fh
        ld h,a
        ld a,(WX0)
        ld l,a
        ld a,c
        and 0C0h
        or 3
        ld bc,123Bh
        out (c),a
        ld a,(WPAL)
        ld (hl),a
        ret

PAL:    db 0,10,4,12,14,10,13,5,0,11,8,12,14,10,6,7

ROW:    db 0
BITS:   db 0
ATTR:   db 0
WHICH:  db 0
BITN:   db 0
COLS:   db 0
UCOL:   db 0
INKC:   db 0
PAPC:   db 0
BITPTR: dw 0
ATRPTR: dw 0
L2PTR:  dw 0
PIXBASE: dw 0
ATRBASE: dw 0
CTBASE: dw 0
SKYCOLR: db 0
WSEEN:  db 0
WRIse:  db 0
WMAW:   db 0
WBEST:  db 0
WBESTN: db 0
WX:     db 0
WCOL:   db 0
WHGT:   db 0
WBASE:  db 0
WTOP:   db 0
WROW:   db 0
WHALF:  db 0
WX0:    db 0
WWID:   db 0
WPAL:   db 0
