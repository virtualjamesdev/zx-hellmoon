; Which machine is this?  Runs once, before the title, in the memory that BEAM gets afterwards.  What counts is not the name of the machine but how fast its memory
; is: how often does a loop that reads from a bank run in one television frame?
;   128K, +2    70908 T per frame, banks 1, 3, 5 and 7 are slow while the picture is drawn
;   +2A, +3     70908 T per frame, banks 4, 5, 6 and 7 are slow
; If bank 4 is slower than bank 1, banks 1 and 4 change places, and 3 and 6 (this exchanges bits 0 and 2 of their numbers).  Then everything that has to be fast is
; in fast memory there, too, and all program code that names one of these banks gets the new number: the title here, the game at the end of src/exit.asm.
; The title needs a frame of 70908 T, and it writes into both screens in time with the beam, so banks 5 and 7 have to be as slow as they are on these machines.
; That is all: the ULA of a +2A or +3 makes the processor wait in another rhythm and the picture begins 3 T later, but BEAM falls into step with that by itself.
; Other machines (clones, simple emulators) get PLAIN, a title without tricks.
; tools/title/title.py defines MODELC, the places in the title and in the unpacker that name a bank, and the numbers of rounds: FAST, SLOW to SLOW+SLOWN
MBUF    equ 8000h               ; 2 KB
PORT    equ 7FFDh
TIMETAB equ 0BE00h
        org MODELC
MODEL:  ld hl,TIMETAB           ; interrupts, for the title as well: every vector is 0BFBFh, there is a JP
        ld de,TIMETAB+1
        ld bc,256
        ld (hl),0BFh
        ldir
        ld a,0C3h
        ld (0BFBFh),a
        ld a,high(TIMETAB)
        ld i,a
        im 2
        ld bc,1Fh               ; is there a Kempston joystick?  Its three upper bits are 0.  Without one the port reads 0FFh, or what the ULA fetches at that
        ld de,2000h             ; moment: 32 readings take several lines of the picture, so some of them fall into the border, where it is 0FFh, too
MO3:    in a,(c)
        or e
        ld e,a
        dec d
        jr nz,MO3
        cp 20h
        jr c,MO4
        ld hl,0FF3Eh            ; LD A,0FFh
        ld (VKEMP),hl
MO4:
        ld a,11h
        call ROUNDS
        ld (N1),hl
        ld a,14h
        call ROUNDS
        ld (N4),hl
        ld a,17h
        call ROUNDS
        ld (N7),hl
        ld hl,(N1)
        ld de,(N4)
        or a
        sbc hl,de
        jr nc,MO1
        ld (N1),de              ; the faster one
        jr MO2
MO1:    ld de,8
        or a
        sbc hl,de
        call nc,CHANGE
MO2:    ld bc,PORT              ; (as the title wants it)
        ld a,17h
        out (c),a
        ld hl,(N1)
        ld de,-(FAST-2)
        add hl,de
        ld de,5
        or a
        sbc hl,de
        jp nc,PLAIN
        ld hl,(N7)
        ld de,-(SLOW-5)
        add hl,de
        ld de,SLOWN+11
        or a
        sbc hl,de
        jp nc,PLAIN
        jp TB2
N1:     dw 0
N4:     dw 0
N7:     dw 0
; A = value for the port -> HL = number of rounds in one television frame
ROUNDS: ld bc,PORT
        out (c),a
        ld hl,RO1
        ld (0BFC0h),hl
        ei
        halt
RO1:    pop hl                  ; (where the interrupt has come from)
        ld hl,RO3
        ld (0BFC0h),hl
        ld hl,0
        ld de,0C000h
        ei
RO2:    rept 8
        ld a,(de)
        endm
        inc hl
        jr RO2
RO3:    pop de
        ret
; the banks change places (takes 0.8 s)
CHANGE: ld a,11h
        call SWAP
        ld a,13h
        call SWAP
        ld hl,PLACES
        ld b,NPLACE
CH1:    ld e,(hl)
        inc hl
        ld d,(hl)
        inc hl
        ld a,(de)
        xor 5
        ld (de),a
        djnz CH1
        ld bc,PORT              ; the unpacker for the game still waits in bank 7
        ld a,17h
        out (c),a
        ld a,5
        ld (EXMASK),a
        ret
SWAP:   ld hl,0C000h
SW1:    ld de,MBUF
        call FROM
        xor 5
        ld de,MBUF+400h
        call FROM
        ld de,MBUF
        call TO
        xor 5
        ld de,MBUF+400h
        call TO
        inc h
        inc h
        inc h
        inc h
        jr nz,SW1
        ret
; 1 KB, bank A: from HL to DE / from DE to HL.  Keep HL and A
FROM:   push hl
        ld bc,PORT
        out (c),a
        ld bc,400h
        ldir
        pop hl
        ret
TO:     push hl
        ld bc,PORT
        out (c),a
        ld bc,400h
        ex de,hl
        ldir
        pop hl
        ret
PLACES: dw TP1+1,TP2+1,TP3+1,TP4+1,TP5+1,TP6+1
NPLACE  equ ($-PLACES)/2
MODEND:
