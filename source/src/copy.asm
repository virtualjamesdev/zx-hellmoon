; Bank 3 holds the pictures of all things.  This copies one of them into the cache: HL -> DE, B * 16 bytes
        jr z,CPM
        ld a,b
CP1:    rept 16
        ldi
        endm
        dec a
        jp nz,CP1
CPX:    ld hl,TFIX
        jp SW0W
; The same in a mirror (Z): HL -> DE, C = middle of the picture / 4.  Columns in reverse order, their bytes turned round, neighbours swapped.  Keeps IX
; [first column] [columns] { [first row] [end] [flags * 1000h + offset of its bytes - 2 * first row] } { bytes }
CPM:    push ix
        ld (CPB+1),hl
        ld a,(hl)
        inc hl
        ld b,(hl)               ; B = columns
        add a,b
        neg
        add a,c
        ld (de),a
        inc de
        ld a,b
        ld (de),a
        inc de
        push de
        pop iy                  ; IY -> records of the copy
        add a,a
        add a,a
        ld l,a
        ld h,0
        push hl
        add hl,de
        ex de,hl                ; DE -> its bytes
        pop hl
        inc hl
        inc hl
        ld (CPO+1),hl           ; their offset
        dec hl
        dec hl
        push bc
        ld bc,(CPB+1)
        add hl,bc
        push hl
        pop ix                  ; IX -> behind the first half of the last record
        pop bc
CP2:    push bc
        ld a,(ix-2)
        ld (iy+0),a
        ld c,a
        ld b,0                  ; BC = first row
        ld a,(ix-1)
        ld (iy+1),a
        sub c
        ld (CPR+1),a            ; rows
        ld l,(ix+0)
        ld h,(ix+1)
        add hl,bc
        add hl,bc
        push hl                 ; flags, offset of the bytes
        ld a,h
        and 0F0h
        ld l,a
        and 0A0h
        rrca
        ld h,a
        ld a,l
        and 50h
        rlca
        or h
        ld h,a
        ld l,0                  ; new flags
        push de
CPO:    ld de,0
        add hl,de
        or a
        sbc hl,bc
        or a
        sbc hl,bc
        ld (iy+2),l
        ld (iy+3),h
        ld a,(CPR+1)
        add a,a
        ld l,a
        ld h,0
        add hl,de
        ld (CPO+1),hl
        pop de
        pop hl
        ld a,h
        and 0Fh
        ld h,a
CPB:    ld bc,0
        add hl,bc               ; HL -> bytes of the column
CPR:    ld a,0
        or a
        jr z,CP4
        ld b,high(REVERSE)
CP3:    ex af,af'
        rept 2
        ld c,(hl)
        inc hl
        ld a,(bc)
        ld (de),a
        inc de
        endm
        ex af,af'
        dec a
        jr nz,CP3
CP4:    ld bc,4
        add iy,bc
        ld bc,-4
        add ix,bc
        pop bc
        djnz CP2
        pop ix
        jp CPX
REVERSE equ 0FD00h              ; every byte with its bits in reverse order
