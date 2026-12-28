; From the title to the game: unpacks the game that has been waiting in banks 3 and 4.  Runs at 8000h, in memory that the game does not need when it
; starts, takes 2.7 seconds; meanwhile the picture of the title fades until only the moon is left, and a gong dies away (its sound comes from the
; envelope generator of the AY, nobody has to do anything for that).
; tools/title/title.py defines where the packed parts are: P7, P5, P2, P3, P4 (addresses at C000h), N7, N2 (bytes)
LIST    equ 7F00h
HALF    equ 7F80h
EXSTACK equ 8800h
TEMP7   equ 8800h               ; where packed data can be read while another bank is there
TEMP2   equ 6000h
ROM1    equ 10h                 ; port 7FFDh: screen 0 is visible

        org 8000h
EXIT0:  ld sp,EXSTACK
        ld (EXDEMO+1),a         ; 1: the demonstration
        ld a,ROM1+3
        call BANK
        ld hl,P7
        ld de,TEMP7
        ld bc,N7
        ldir
        ld a,ROM1+7
        call BANK
        ld hl,TEMP7
        ld d,0C0h
        call EXPART
        ld a,2                  ; darker
        call DYE
        ld a,ROM1+3
        call BANK
        ld hl,P2
        ld de,TEMP2
        ld bc,N2
        ldir
        ld hl,TEMP2
        ld d,88h
        call EXPART
        xor a                   ; only the moon
        call DYE
        call ROUND
        ld a,42h
        call DYEMOON
        ld hl,P5
        ld d,5Bh
        call EXPART
        ld hl,P3                ; (these two end where their packed data end)
        ld d,0C0h
        call EXPART
        ld a,2
        call DYEMOON
        ld a,ROM1+4
        call BANK
        ld hl,P4
        ld d,0C0h
        call EXPART
        ld a,ROM1+7             ; the picture of the game is in both screens
        call BANK
        ld hl,0C000h
        ld de,4000h
        ld bc,1B00h
        ldir
        ld a,(BANK+2)           ; a +2A or +3: banks 1 and 4 have changed places, and 3 and 6.  Now the game gets their numbers
        or a
        jr z,EXDEMO
        ld bc,7FFDh
        ld hl,OWN
EX1:    ld a,(hl)
        inc hl
        or a
        jr z,EX2
        out (c),a
        ld (0FFFFh),a           ; the last byte of every bank says which one it is
        jr EX1
EX2:    ld a,ROM1+1
        call BANK
        ld b,NNAME
EX3:    ld e,(hl)
        inc hl
        ld d,(hl)
        inc hl
        ld a,(de)
        xor 5
        ld (de),a
        djnz EX3
EXDEMO: ld a,0
        ld (DEMOF),a
        ld a,GAMEPORT
        call BANK
        ld a,GAMEI
        ld i,a
        im 2
        ld sp,GAMESP
        ld hl,EXLAST
        ld de,GAMESP-5
        ld bc,5
        ldir
        ld hl,7E00h
        ld de,7E01h
        ld bc,0A00h-1
        ld (hl),0
        jp GAMESP-5
EXLAST: ldir
        jp GAMESTART
; page A in.  On a +2A or +3 bits 0 and 2 change places, src/model.asm writes a 5 here
BANK:   ld b,a
        and 0
        ld a,b
        jp pe,BA1
        xor 5
BA1:    ld bc,7FFDh
        out (c),a
        ret
OWN:    db 51h,53h,54h,56h,0
        dw BK2+1,BK3+1,BK5+1,BK7+1,BK9+1,BK10+1,BK11+1,SNDBK+1,WLBK3+1,WLBK1+1
NNAME   equ ($-OWN-5)/2
; packed list of filters, packed data at HL -> page D
EXPART: push de
        ld de,LIST
        call UNPACK
        pop de
        push de
        ld e,0
        call UNPACK
        pop hl
        jp FILTERS
; all colours of the picture
DYE:    ld hl,5800h
        ld de,5801h
        ld bc,2FFh
        ld (hl),a
        ldir
        ret
DYEMOON:ld hl,5800h+6*32+11
        ld b,11
DM1:    ld c,10
DM2:    ld (hl),a
        inc hl
        dec c
        jr nz,DM2
        ld de,22
        add hl,de
        djnz DM1
        ret
; clears all pixels around the disc of the moon in lines 48 to 135, columns 11 to 20
ROUND:  ld b,48
RO1:    ld a,b                  ; pixels that are not on the disc, on both sides: the same above and below the middle
        cp 94
        jr c,RO2
        ld a,139
        sub b
        jr RO3
RO2:    sub 48
RO3:    ld hl,DISC
        add a,l
        ld l,a
        jr nc,RO4
        inc h
RO4:    ld c,(hl)
        ld a,b                  ; HL = left end of the line, DE = right end
        and 0C0h
        rrca
        rrca
        rrca
        or 40h
        ld h,a
        ld a,b
        and 7
        or h
        ld h,a
        ld d,a
        ld a,b
        and 38h
        rlca
        rlca
        add a,11
        ld l,a
        add a,9
        ld e,a
RO5:    ld a,c
        sub 8
        jr c,RO6
        ld c,a
        xor a
        ld (hl),a
        ld (de),a
        inc l
        dec e
        jr RO5
RO6:    push bc
        ld b,c
        inc b
        ld c,0FFh
        ld a,c
        jr RO8
RO7:    srl c
        add a,a
RO8:    djnz RO7
        ex de,hl
        and (hl)
        ld (hl),a
        ex de,hl
        ld a,c
        and (hl)
        ld (hl),a
        pop bc
        inc b
        ld a,b
        cp 136
        jr nz,RO1
        ret
        include "unpack.asm"
PICTURE:ret                     ; (not used here)
        include "../build/disc.inc"
EXEND:
