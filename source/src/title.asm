; The title of HELLMOON.  It has the machine for itself, in banks 2, 4, 5 and 7, while the game waits, packed up, in banks 3 and 4.
; Every line of the picture may have 32 colours, new ones for every second line: BEAM writes the colours of the next two lines into the screen that is not
; shown and then shows it, 96 times per picture, in step with the television beam (456 T for every strip of two lines).  The colours are operands in this code.
; Everything that changes them has a place in a television frame:
;   F  from the interrupt to the first line, 13.9 thousand T: light.  Has to take always the same time: IY is what is left, the rest is waited for
;   V  from the last line to the interrupt, 13.2 thousand T: music, pixels, and what the light needs to know for the next frame
; Light runs outwards from the moon.  Every cell of 8 x 2 pixels has a class, its distance; a channel is a source of light that changes in time, and every
; change of the source (an edge) moves on by one class per step.  So only the cells at an edge get new colours.  The same is done for the lettering
; (classes: diagonals), the disc of the moon (its phases), the fire (height) and the line of text.  tools/title/title.py makes the lists of cells, the
; colours and the course of the light, in time with the music
BLOCK   equ 73                  ; bytes of a strip in BEAM
BEAMEND equ BEAM+96*BLOCK
TIMETAB equ 0BE00h              ; IM 2: 257 bytes 0BFh
TSTACK  equ 0BFBEh
PORT    equ 7FFDh
P_MUSIC equ 19h                 ; bank 1 at C000h, screen 1 stays visible   (on a +2A or +3 src/model.asm exchanges
P_LIGHT equ 1Ch                 ; bank 4: the lists of cells                 these two at all places that are called TPn)
P_PIXEL equ 1Fh                 ; bank 7: the second screen and the pictures of the fire

TITLE0: di
        ld sp,TSTACK
        xor a
        out (0FEh),a
        ld bc,PORT
        ld a,17h
        out (c),a
; the lines of the odd strips belong into the other screen
        ld hl,4200h
        ld b,6
TI1:    push bc
        push hl
        ld d,h
        ld e,l
        set 7,d
        ld bc,200h
        ldir
        pop hl
        inc h
        inc h
        inc h
        inc h
        pop bc
        djnz TI1
        jp MODELC               ; can the beam be followed on this machine?  Then it goes on here, else at PLAIN
TB2:    xor a
        ld hl,5800h             ; dark
        ld de,5801h
        ld bc,2FFh
        ld (hl),a
        ldir
        ld hl,0D800h
        ld de,0D801h
        ld bc,2FFh
        ld (hl),0
        ldir
; ------------------------------------------------------------ write BEAM
        ld de,BEAM
        ld hl,5820h             ; end of the row of colours
        ld b,96
TI2:    push bc
        ld a,31h                ; LD SP,nn
        call TIP
        ld a,l
        call TIP
        ld a,h
        call TIP
        ld c,16
TI3:    ld a,21h                ; LD HL,nn / PUSH HL
        call TIP
        call TIP0
        call TIP
        ld a,0E5h
        call TIP
        dec c
        jr nz,TI3
        ld a,0EDh               ; OUT (C),D: show screen 0 / OUT (C),E: screen 1
        call TIP
        ld a,h
        rlca                    ; (carry: the strip belongs to screen 1)
        ld a,51h
        jr nc,TI4
        ld a,59h
TI4:    call TIP
        ld a,3Eh                ; LD A,n / OUT (0FEh),A
        call TIP
        call TIP0
        ld a,0D3h
        call TIP
        ld a,0FEh
        call TIP
        ld a,h
        xor 80h
        ld h,a
        pop bc
        ld a,b                  ; a new row after four strips
        dec a
        and 3
        jr nz,TI5
        push bc
        ld bc,32
        add hl,bc
        pop bc
TI5:    djnz TI2
        ld a,0C3h
        call TIP
        ld a,low(VPART)
        call TIP
        ld a,high(VPART)
        call TIP
; cells of two lines without a pixel get the colour of the embers that pass there: yellow, further up red, then magenta
        ld ix,BEAM+4
        ld b,0                  ; line
TI20:   ld a,b
        call LINEADR
        ld a,b
        ld c,46h
        cp 124
        jr nc,TI21
        ld c,42h
        cp 76
        jr nc,TI21
        ld c,43h
TI21:   ld a,l                  ; columns from right to left, always two
        or 1Fh
        ld l,a
        push bc
        ld b,16
TI22:   ld a,(hl)
        inc h
        or (hl)
        jr nz,TI23
        ld (ix+1),c
TI23:   dec l
        ld a,(hl)
        dec h
        or (hl)
        jr nz,TI24
        ld (ix+0),c
TI24:   dec l
        ld de,4
        add ix,de
        djnz TI22
        ld de,BLOCK-64
        add ix,de
        pop bc
        inc b
        inc b
        ld a,b
        cp 192
        jr nz,TI20
; ------------------------------------------------------------ code that copies the fire: 512 times POP HL / LD (nn),HL
        ld de,FIREC
        ld b,FIREY
TI6:    push bc
        ld a,b
        call LINEADR
        ld c,16
TI7:    ld a,0E1h
        call TIP
        ld a,22h
        call TIP
        ld a,l
        call TIP
        ld a,h
        call TIP
        inc l
        inc l
        dec c
        jr nz,TI7
        pop bc
        inc b
        ld a,b
        cp FIREY+16
        jr z,TI8
        cp FIREY+32
        jr nz,TI6
TI8:    ld a,0C3h
        call TIP
        ld a,low(FIRER)
        call TIP
        ld a,high(FIRER)
        call TIP
        ld a,b
        cp FIREY+32
        jr nz,TI6
; ------------------------------------------------------------ code that colours cells: POP HL / LD (HL),A
        ld hl,PAINT
        ld b,NPAINT
TI9:    ld (hl),0E1h
        inc hl
        ld (hl),77h
        inc hl
        djnz TI9
        ld (hl),14h             ; the next material: INC D / LD A,(DE) / POP HL / JP (HL)
        inc hl
        ld (hl),1Ah
        inc hl
        ld (hl),0E1h
        inc hl
        ld (hl),0E9h
        inc hl
        ex de,hl
        ld hl,LASTMAT
        ld bc,5
        ldir
        call TITLE1
        call CHSTART
        ld hl,EMBER0            ; the embers
        ld de,EMBERQ
        ld bc,2*NEMBER
        ldir
        ld hl,EMBERQ
        ld b,NEMBER
TI10:   ld e,(hl)
        inc l
        ld d,(hl)
        inc l
        push hl
        ex de,hl
        ld e,(hl)
        inc hl
        ld d,(hl)
        inc hl
        ld a,(de)
        xor (hl)
        ld (de),a
        inc d
        ld a,(de)
        xor (hl)
        ld (de),a
        pop hl
        djnz TI10
        jp VWAIT
; ------------------------------------------------------------ interrupts (src/model.asm has prepared them) and music
TITLE1:
FRAMEV: ld hl,FRAME
        ld (0BFC0h),hl
        ld bc,PORT
TP1:    ld a,P_MUSIC
        out (c),a
        ld a,5
        call TUNE
        ld bc,PORT
        ld a,P_PIXEL
        out (c),a
        ret
; line A -> address of its first byte, in the screen that shows it
LINEADR:ld l,a
        and 2
        rrca
        rrca
        or 40h                  ; (bit 7: screen 1)
        ld h,a
        ld a,l
        and 0C0h
        rrca
        rrca
        rrca
        or h
        ld h,a
        ld a,l
        and 7
        or h
        ld h,a
        ld a,l
        rlca
        rlca
        and 0E0h
        ld l,a
        ret
LASTMAT: pop de                  ; behind the last material
        add iy,de
        jp (ix)
TIP0:   xor a
TIP:    ld (de),a
        inc de
        ret

; ============================================================ the simple title for machines with other timing (+2A, +3, clones): the picture with one colour
; for 8 x 8 pixels, music, text, and rings of light run out from the moon on every beat
PLAIN:  ld a,52h                ; all lines of the text into screen 0
        ld (LETB+1),a
        ld a,56h
        ld (LETD+1),a
        ld de,PCELLS            ; for all cells: distance from the moon and own colour
        ld hl,5800h
        ld b,4                  ; line
PL1:    ld c,4                  ; pixel
PL2:    ld a,b
        sub 94
        jr nc,PL3
        neg
PL3:    ld ixl,a
        ld a,c
        sub 128
        jr nc,PL4
        neg
PL4:    ld ixh,a                ; distance = the greater one + half of the smaller one
        cp ixl
        jr nc,PL5
        ld a,ixl
        ld ixl,ixh
PL5:    ld ixh,a
        ld a,ixl
        srl a
        add a,ixh
        rrca
        rrca
        and 3Fh
        sub 11
        jr nc,PL6
        xor a                   ; the moon itself: all of it at once
PL6:    ld (de),a
        inc de
        ld a,(hl)
        inc hl
        ld (de),a
        inc de
        ld a,c
        add a,8
        ld c,a
        jr nc,PL2
        ld a,b
        add a,8
        ld b,a
        cp 188
        jr c,PL1
        ld hl,PRING             ; the light of the last 64 frames
        ld b,l
PL7:    ld (hl),b
        inc l
        jr nz,PL7
        ld hl,PFRAME
        ld (FRAMEV+1),hl
        call TITLE1
        jp VWAIT
PFRAME: ld sp,TSTACK
        ld bc,PORT
TP2:    ld a,P_MUSIC-8
        out (c),a
        call MUSIC
        ld bc,PORT
        ld a,P_PIXEL-8
        out (c),a
        ld hl,PNOW              ; a flash on every beat
        inc (hl)
        ld a,(hl)
        and 63
        ld (PL12+1),a
        ld h,high(PRING)
        ld l,a
        ld a,(PBEAT)
        inc a
        cp 24
        jr nz,PL8
        xor a
PL8:    ld (PBEAT),a
        ld (hl),47h
        cp 2
        jr c,PL9
        ld (hl),46h
        cp 6
        jr c,PL9
        ld (hl),0
PL9:    ld (PLSP+1),sp          ; one half of the picture
        ld a,(PNOW)
        rrca
        ld sp,PCELLS
        ld de,5800h
        ld iyl,384/2
        jr c,PL10
        ld sp,PCELLS+2*384
        ld de,5980h
        ld iyl,352/2            ; (not the line of text)
PL10:   ld h,high(PRING)
PL11:   pop bc
PL12:   ld a,0
        sub c
        and 63
        ld l,a
        ld a,(hl)
        or a
        jr nz,PL13
        ld a,b
PL13:   ld (de),a
        inc e
        pop bc
        ld a,(PL12+1)
        sub c
        and 63
        ld l,a
        ld a,(hl)
        or a
        jr nz,PL14
        ld a,b
PL14:   ld (de),a
        inc de
        dec iyl
        jp nz,PL11
PLSP:   ld sp,0
        ld a,(PNOW)             ; a light runs over the text
        srl a
        and 3Fh
        add a,0E0h
        ld l,a
        ld h,5Ah
        jr nc,PL15
        inc h
PL15:   bit 0,h
        jr nz,PL16
        ld (hl),47h
        dec l
        ld (hl),46h
PL16:   call VKEYS
        ld a,(INROW)
        inc a
        cp 6
        jr nz,PL17
        call VTEXT
        xor a
PL17:   ld (INROW),a
        cp 2
        call z,PEYE
        jp VWAIT
; once per row of the music: does the eye of the moon move?  Here is time for all of its lines at once, and all of them belong to screen 0
PEYE:   ld hl,EYEWAIT
        dec (hl)
        ret nz
        ld de,(EYESCR)
        ld a,(de)               ; step
        inc de
        add a,a
        ld c,a
        ld a,(de)               ; rows until the next one
        inc de
        ld (hl),a
        ld (EYESCR),de
        ld b,0
        ld hl,EYETO
        add hl,bc
        ld a,(hl)
        inc hl
        ld h,(hl)
        ld l,a
        ld (PEYESP+1),sp
        ld sp,EYEROWS
        ld a,EYELINES
PEYE1:  pop de
        res 7,d
        ld bc,10
        ldir
        dec a
        jr nz,PEYE1
PEYESP: ld sp,0
        ret
PCELLS  equ 8000h
PRING   equ 8700h
PNOW:   db 0
PBEAT:  db 255
; ============================================================ F: the light
FRAME:  ld sp,TSTACK
        ld bc,PORT
TP3:    ld a,P_LIGHT
        out (c),a
        include "../build/channels.inc"
; wait for the beam
        ld a,iyh
        ld h,a
        ld a,iyl
        ld l,a
        bit 7,h
        jr nz,FR2
        ld de,-23
FR1:    add hl,de
        jr c,FR1
FR2:    ld bc,PORT
        ld de,171Fh             ; the two screens, bank 7
        out (c),e
        jp BEAM

; ============================================================ V
VPART:  ld sp,TSTACK
        ld bc,PORT
TP4:    ld a,P_MUSIC
        out (c),a
        call MUSIC
        ld bc,PORT
        ld a,P_PIXEL
        out (c),a
        call VKEYS
        call CHNEXT
        ld hl,INROW             ; which frame of a row of the music is it?
        ld a,(hl)
        inc (hl)
        cp 5
        jr nz,VP1
        ld (hl),0
VP1:    add a,a
        ld l,a
        ld h,0
        ld de,VTASKS
        add hl,de
        ld a,(hl)
        inc hl
        ld h,(hl)
        ld l,a
        ld de,VWAIT
        push de
        jp (hl)
VWAIT:  ei
        halt
        jr VWAIT
; counts the pictures; the end of the song, or a key: the title is over
VKEYS:  ld hl,(NFRAME)
        inc hl
        ld (NFRAME),hl
        ld a,h                  ; the end of the song: the demonstration
        cp high(DEMOWAIT)
        jp z,LEAVE1
        xor a                   ; a key?
        in a,(0FEh)
        cpl
        and 1Fh
        ld c,a
VKEMP:  in a,(1Fh)              ; the Kempston joystick.  (If there is none, src/model.asm makes this LD A,0FFh)
        cp 20h
        jr nc,VP2
        or c
        ld c,a
VP2:    ld hl,RELEASED          ; it counts when it has been released since the start
        ld a,c
        or a
        jr nz,VP3
        ld (hl),1
        ret
VP3:    ld a,(hl)
        or a
        ret z
        jp LEAVE0
; ============================================================ the end: a flash, a gong, the picture in red; then the game is unpacked (src/exit.asm)
LEAVE1: ld a,1                  ; the demonstration
        jr LEAVE
LEAVE0: xor a
LEAVE:  ld (LEAVEA+1),a
        ld hl,GONG              ; registers of the AY
        ld e,0
LE1:    ld bc,0FFFDh
        out (c),e
        ld b,0BFh
        ld a,(hl)
        out (c),a
        inc hl
        inc e
        ld a,e
        cp 14
        jr nz,LE1
        ld a,7
        out (0FEh),a
        ld bc,PORT
        ld a,P_PIXEL-8          ; screen 0
        out (c),a
        ld a,3Fh
        call LEDYE
        ld a,0D2h               ; a last line of text
        ld (LETB+1),a
        ld a,0D6h
        ld (LETD+1),a
        ld a,BYELINE
        call NEWTEXT
        ld b,32
LE2:    push bc
        call LETTER
        pop bc
        djnz LE2
        ld hl,0C200h            ; all lines into screen 0
        ld b,6
LE3:    push bc
        push hl
        ld d,h
        ld e,l
        res 7,d
        ld bc,200h
        ldir
        pop hl
        inc h
        inc h
        inc h
        inc h
        pop bc
        djnz LE3
        xor a
        out (0FEh),a
        ld a,42h
        call LEDYE
        ld hl,EXITAT            ; the unpacker needs memory that the game does not
        ld de,8000h
        ld bc,EXITLEN
        ldir
LEAVEA: ld a,0
        jp 8000h
LEDYE:  ld hl,5800h
        ld de,5801h
        ld bc,2FFh
        ld (hl),a
        ldir
        ret
; three low tones that are not quite in tune, noise, all volumes follow the envelope: it falls once, for 2.4 s
GONG:   db 0A0h,0Dh, 60h,0Eh, 0F0h,06h, 1Fh, 30h, 10h,10h,10h, 0A0h,41h, 0
VTASKS: dw VZERO,VONE,VTWO,VTHREE,VFOUR,VFIVE
VZERO:  ld a,6
        jp EMBERS
VONE:   call VFIRE0
        ld a,6
        jp EMBERS
VTWO:   call VROW
        ld a,5
        jp EMBERS
VTHREE: call VTHR
        ld a,5
        jp EMBERS
VFOUR:  call VFOU
        ld a,5
        jp EMBERS
; ------------------------------------------------------------ text and lightning
VFIVE:  call VTEXT
        jr c,VF4                ; (letters and lightning would take too long)
        jr VF3
; a new line of text?  Then four letters per row -> carry
VTEXT:  ld hl,TEXTWAIT
        dec (hl)
        jr nz,VF1
        ld de,(TEXTSCR)
        ld a,(de)
        inc de
        ld c,a                  ; number of the line * 32
        ld a,(de)
        inc de
        ld (hl),a
        ld (TEXTSCR),de
        ld a,c
        call NEWTEXT
VF1:    ld a,(TEXTX)
        cp 32
        ret nc
        ld b,4
VF2:    push bc
        call LETTER
        pop bc
        djnz VF2
        scf
        ret
VF3:    ld hl,(BOLTP)           ; the bolt of the last row goes away
        ld a,h
        or a
        jr z,VF4
        call UNBOLT
        ld hl,0
        ld (BOLTP),hl
VF4:    ld hl,BOLTWAIT
        dec (hl)
        ret nz
        ld de,(BOLTSCR)
        ld a,(de)
        inc de
        ld c,a
        ld a,(de)
        inc de
        ld (hl),a
        ld (BOLTSCR),de
        ld a,c
        add a,a
        ld l,a
        ld h,0
        ld de,BOLTAB
        add hl,de
        ld a,(hl)
        inc hl
        ld h,(hl)
        ld l,a
        ld (BOLTP),hl
; draw it: exclusive-or, white
        ld (BOLSP+1),sp
        ld sp,hl
        pop bc
VF5:    pop hl
        pop de
        ld a,e
        xor (hl)
        ld (hl),a
        inc h
        ld a,d
        xor (hl)
        ld (hl),a
        pop hl
        ld (hl),47h
        pop de
        djnz VF5
BOLSP:  ld sp,0
        ret
; the same pixels once more, and the colours that these cells would have now: what the moon did when the light left that is there now
UNBOLT: ld (UNSP+1),sp
        ld sp,hl
        ld a,(R_NOW)
        ld c,a
        exx
        ld h,high(HIST)
        exx
        ex af,af'
        pop af                  ; A = number of cells
        ld b,a
        ex af,af'
UN1:    pop hl
        pop de
        ld a,e
        xor (hl)
        ld (hl),a
        inc h
        ld a,d
        xor (hl)
        ld (hl),a
        pop hl
        pop de                  ; class, page of colours
        ld a,c
        sub e
        exx
        ld l,a
        ld a,(hl)
        exx
        add a,e
        ld e,a
        ld a,(de)
        ld (hl),a
        djnz UN1
UNSP:   ld sp,0
        ret
BOLTP:  dw 0
BOLTWAIT: db BOLTROW
BOLTSCR: dw SCORE_BOLT+1
TEXTX:  db 32
TEXTP:  dw 0
TEXTWAIT: db TEXTROW
TEXTSCR: dw SCORE_TEXT+1
; text A begins
NEWTEXT:ld l,a
        ld h,0
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,hl
        ld de,TLINES
        add hl,de
        ld (TEXTP),hl
        xor a
        ld (TEXTX),a
        ret
; one letter of the text
LETTER: ld hl,(TEXTP)
        ld a,(hl)
        inc hl
        ld (TEXTP),hl
        ld l,a
        ld h,0
        add hl,hl
        add hl,hl
        add hl,hl
        ld de,GLYPHS
        add hl,de
        ex de,hl
        ld hl,TEXTX
        ld a,(hl)
        inc (hl)
        add a,0E0h
        ld l,a
        ld h,50h                ; two lines on screen 0, two on screen 1 ...
        call LET1
LETB:   ld h,0D2h
        call LET1
        ld h,54h
        call LET1
LETD:   ld h,0D6h
LET1:   ld a,(de)
        ld (hl),a
        inc de
        inc h
        ld a,(de)
        ld (hl),a
        inc de
        ret
; ------------------------------------------------------------ A embers take their next step.  Path: address, mask ... 0, address of the next path
EMBERS: ld b,a
        ld (EMSP+1),sp
EM1:    ld hl,(EMCUR)
        ld e,(hl)
        inc l
        ld d,(hl)
        ex de,hl
        ld sp,hl
        pop hl                  ; away with it
        pop de
        ld a,e
        xor (hl)
        ld (hl),a
        inc h
        ld a,e
        xor (hl)
        ld (hl),a
        pop hl
        ld a,h
        or a
        jr nz,EM2
        pop hl
        ld sp,hl
        pop hl
EM2:    pop de
        ld a,e
        xor (hl)
        ld (hl),a
        inc h
        ld a,e
        xor (hl)
        ld (hl),a
        ld hl,-4
        add hl,sp
        ex de,hl
        ld hl,(EMCUR)
        ld (hl),e
        inc l
        ld (hl),d
        inc l
        res 6,l
        ld (EMCUR),hl
        djnz EM1
EMSP:   ld sp,0
        ret
EMCUR:  dw EMBERQ
; ------------------------------------------------------------ once per row of the music: does the eye of the moon move?  Then this takes the time of
; the second picture of the fire
VROW:   ld hl,EYEWAIT
        dec (hl)
        jp nz,VFIRE1
        ld de,(EYESCR)
        ld a,(de)               ; step
        inc de
        push af
        ld a,(de)               ; rows until the next one
        inc de
        ld (hl),a
        ld (EYESCR),de
        pop af
        add a,a
        ld l,a
        ld h,0
        ld de,EYESTEP
        add hl,de
        ld a,(hl)
        inc hl
        ld h,(hl)
        ld l,a
        ld (EYEP),hl
        ld a,2
        ld (EYEHALF),a
        jp VFIRE1
VTHR:   ld a,(EYEHALF)
        or a
        jp z,VFIRE0
        jr VEYE
VFOU:   ld a,(EYEHALF)
        or a
        jp z,VFIRE1
; half of a step
VEYE:   dec a
        ld (EYEHALF),a
        ld (EYESP+1),sp
        ld bc,PORT
TP5:    ld a,P_LIGHT
        out (c),a
        ld sp,(EYEP)
        pop de                  ; where the lines are on the screens
        pop hl                  ; pixels
        pop bc                  ; C = lines, B = number of colours
        ld (EYEG+1),sp
        ex de,hl
        ld sp,hl
        ex de,hl
        ld a,b
        ld (EYEN+1),a
        ld a,c
        or a
        jr z,VE2
        ld bc,PORT
        ld d,P_PIXEL
        out (c),d
VE1:    pop de
        ldi
        ldi
        ldi
        ldi
        ldi
        ldi
        ldi
        ldi
        ldi
        ldi
        dec a
        jp nz,VE1
        ld bc,PORT
TP6:    ld a,P_LIGHT
        out (c),a
VE2:
EYEG:   ld sp,0
EYEN:   ld c,0
        inc c
VE3:    dec c
        jr z,VE5
        pop de                  ; E = number of cells, D = colour
        ld b,e
VE4:    pop hl
        ld (hl),d
        djnz VE4
        jr VE3
VE5:    pop bc                  ; B = cells of the skin
        ld a,b
        or a
        jr z,VE7
        ld hl,(MO_SCR)          ; what the light does with the moon now
        dec hl
        dec hl
        ld c,(hl)
VE6:    pop hl
        pop de
        ld a,e
        add a,c
        ld e,a
        ld a,(de)
        ld (hl),a
        djnz VE6
VE7:    ld (EYEP),sp            ; the other half follows
        ld bc,PORT
        ld a,P_PIXEL
        out (c),a
EYESP:  ld sp,0
        ret
EYEP:   dw 0
EYEHALF:db 0
EYEWAIT:db EYEROW
EYESCR: dw SCORE_EYE+1
; ------------------------------------------------------------ the fire: 16 lines
VFIRE1: ld (FIRESP+1),sp
        ld sp,(FIREP)
        jp FIREC+16*64+3
VFIRE0: ld (FIRESP+1),sp
        ld sp,(FIREP)
        jp FIREC
FIRER:  ld (FIREP),sp
FIRESP: ld sp,0
        ld a,(FIREP+1)
        cp high(FIRES+8*1024)
        ret nz
        ld hl,FIRES
        ld (FIREP),hl
        ret
FIREP:  dw FIRES
NFRAME: dw 0
RELEASED: db 0
INROW:  db 0
        include "../build/score.inc"
TITEND:
