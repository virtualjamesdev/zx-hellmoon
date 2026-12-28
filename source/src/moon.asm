; Bank 1: the life of the moon in the sky.  Its pictures are made of columns that lie in bank 6 (tools/engine/sky.py).  Two buffers in bank 7 hold the present
; picture, one for places on a byte, one for those 4 pixels further to the right.  Every frame makes at most one column of the next picture: this
; chooses it, WALK puts its bytes into the display list, H_MCOL stores them.  Columns that stay as they are cost nothing.
; MPICS: 5 bytes for each picture: numbers of its columns, which columns of the buffers have cells in the colour of the iris;  MSCR0: what it does
        include "../build/moon.inc"
MOON:   xor a
        ld (MJB),a
        ld a,(SKYT)             ; not under a roof
        add a,a
        ret p
        ld a,(DIR+1)            ; can it be seen?
        sub MOONDIR-MOONRIM
        cp 2*MOONRIM+1
        ret nc
        ld hl,MJK
MN1:    ld a,(hl)               ; column 0..3: first buffer, 4..8: second one
        cp 9
        jr nc,MN6
        inc (hl)
        dec l                   ; (MFL)
        sla (hl)                ; is there a piece of the iris in it?
        ld bc,442h              ; four cells, red
        jr nc,MN2
        ld c,46h
MN2:    ld hl,(MDST)
        ld d,31                 ; the last row
        sub 4
        jr nz,MN3
        ld hl,MOON1
        ld b,2                  ; the outer ones of the second buffer have two cells only
MN3:    cp 4
        jr nz,MN4
        ld b,2
MN4:    ld (MJC),bc
        inc l
        ld (MJD),hl
        ld e,a
        ld a,b                  ; bytes
        add a,a
        add a,a
        add a,a
        ld (MJB),a
        add a,b
        add a,l
        ld l,a
        ld (MDST),hl            ; there the next one follows
        bit 1,b
        jr z,MN9
        ld d,23
MN9:    ld b,d
        ld a,e
        ld c,4
        add a,5                 ; first buffer: the column itself
        jr c,MN5
        sub 5                   ; second one: the right half of the column on its left and its own left half
        ld c,0
MN5:    add a,low(MIDS)
        ld l,a
        ld h,high(MIDS)
        ld a,c
        ld (MJS),a
        call MPTR
        ld (MJL),de
        ld e,a
        ld a,c
        ld c,e
        or a
        jr nz,MN10
        inc l
MN10:   call MPTR
        ld (MJR),de
        or c
        ret nz
        ld (MJB),a              ; nothing new here
        ld hl,MJK
        jr MN1
; HL -> number of a column in the new picture, B = its last row: DE -> its last byte, A <> 0 if the old picture has another one here
MPTR:   ld a,(hl)
        or 0E0h
        ld d,a
        ld a,(hl)
        and 0E0h
        or b
        ld e,a
        ld a,(hl)
        set 3,l
        xor (hl)
        res 3,l
        ret
; the picture is complete
MN6:    jr nz,MN7
        inc (hl)
        ld a,2                  ; both screens have to show it
        ld (SKYM),a
        ret
MN7:    ld hl,MDIR              ; the next one does not begin while he turns: a moon that wanders would show old and new columns
        ld a,(DIR+1)
        cp (hl)
        ld (hl),a
        ret nz
        ld hl,MNEXT             ; is it time for it?
        ld a,(TICKS)
        sub (hl)
        ret m
        ld hl,(MSCR)
MN8:    ld a,(hl)               ; picture, time in 16 television frames
        inc hl
        or a
        jr nz,MN11
        ld hl,MLOOP
        jr MN8
MN11:   ld (MSCR),hl
        ld c,a
        and 0F0h
        ld hl,TICKS
        add a,(hl)
        ld (MNEXT),a
        ld a,c
        and 0Fh
        cp MOONLK
        jr nz,MN12
        ld a,(DIR+1)            ; the eye looks to the middle of the view
        sub MOONDIR
        rla
        ld a,MOONL
        adc a,0
MN12:   ld c,a
        add a,a
        add a,a
        add a,c
        ld c,a
        ld b,0
        ld hl,MPICS
        add hl,bc
        ld de,MIDS+1
MN13:   ld a,(de)               ; the new one becomes the old one
        set 3,e
        ld (de),a
        res 3,e
        ld a,(hl)
        ld (de),a
        inc hl
        inc e
        ld a,e
        cp low(MIDS)+5
        jr nz,MN13
        ld a,(hl)
        ld (MFL),a
        ld hl,MOON0
        ld (MDST),hl
        xor a
        ld (MJK),a
        ret
