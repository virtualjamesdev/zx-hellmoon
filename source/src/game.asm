; Bank 1: what happens between two pictures.
        jp FRAME
        jp SETUP1
        ret                     ; no music
; ------------------------------------------------------------ start of the program
SETUP1: xor a
        ld (FLIP),a
        ld (SCRB),a
        inc a
        ld (BUF),a              ; screen 0 is visible, draw to screen 1 first
        ld hl,PATH
        ld (PPTR),hl
        ret
; ------------------------------------------------------------ a frame.  The commands that are written here are drawn last, on top of the view
FRAME:  ld (FRSP+1),sp
        ld sp,LISTTOP
        ld hl,H_END
        push hl
        ld hl,NFR               ; pictures per second, twice a second
        inc (hl)
        ld a,(TICKS)
        ld hl,LASTT
        sub (hl)
        cp 100
        jr c,FR1
        ld a,(TICKS)
        ld (hl),a
        ld a,(NFR)              ; pictures in two seconds -> tens, ones, tenths
        ld e,0
        srl a
        jr nc,FR2
        ld e,5
FR2:    ld d,a
        ld a,e
        ld (DIGITS+2),a
        ld a,d
        ld e,0FFh
FR3:    inc e
        sub 10
        jr nc,FR3
        add a,10
        ld (DIGITS+1),a
        ld a,e
        ld (DIGITS),a
        xor a
        ld (NFR),a
        ld a,2                  ; both screens
        ld (DIRTY),a
FR1:    ld a,(DIRTY)
        or a
        jr z,FR4
        dec a
        ld (DIRTY),a
        ld ix,DIGITS
        ld a,(BUF)
        rrca                    ; 80h for the other screen
        or 50h
        ld d,a
        ld e,42h
        ld b,3
FR5:    ld a,(ix+0)
        inc ix
        add a,a
        add a,a
        add a,a
        add a,80h               ; 3D80h: digits in the ROM
        ld l,a
        ld h,3Dh
        push hl
        push de
        ld hl,H_CHR
        push hl
        inc e
        djnz FR5
FR4:    ld hl,(PPTR)            ; next position of the path
        ld de,PX
        ld bc,7
        ldir
        ld a,(hl)
        cp 0FFh
        jr nz,FR6
        ld hl,(LOOPS)
        inc hl
        ld (LOOPS),hl
        ld hl,PATH
FR6:    ld (PPTR),hl
        ld (LISTT),sp
FRSP:   ld sp,0
        ret
PPTR:   dw 0
LOOPS:  dw 0
NFR:    db 0
LASTT:  db 0
DIRTY:  db 0
DIGITS: db 0,0,0
PATH:
