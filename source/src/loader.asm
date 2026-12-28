; Loader for the tape (DISK = 0) and for the disk of a Spectrum +3 (DISK = 1).  Its code travels in the first line of the BASIC program, copies itself to
; 8000h and never goes back to BASIC.
; Memory while it runs:
;   4000h  the title picture
;   5B00h  system variables and the BASIC program.  The ROM needs the variables as long as there is something to load, so this memory
;          gets its contents after the last block, with interrupts off
;   7E00h  buffers (SCRATCH to 7FFFh)
;   8000h  this code, then its stack up to BUFFER
;   BUFFER one block of the tape at a time.  It is loaded so that it ends at BFFFh, then its parts are unpacked.  The very last part
;          belongs into this same memory: its packed data are at the end of it, and are only written over after they have been read
; The disk system of the +3 (+3DOS) works in bank 7.  So on the disk that bank is in the last block, with the memory of the system variables, and is
; unpacked when everything has been read.  +3DOS gets no other bank: no cache, no RAM disk.
; Block = number, parts.   Part = value for port 7FFDh (bit 7: last part of the block), first page, packed list of filters, packed memory.
; The game does not need anything in SCRATCH..SCREND when it starts; that memory is cleared at the end.
; tape.py and disk.py fill the table of blocks and define DISK, NBLOCKS, START, GAMESP, GAMEI, SCRATCH, SCREND and
; NFACE, and fill in the message.
LDBYTES equ 0556h               ; ROM: load IX, DE bytes, A = type of the block
BANKM   equ 5B5Ch               ; system variables: what is in port 7FFDh and in port 1FFDh (its bit 3 is the motor).  +3DOS goes back to that
BANK678 equ 5B67h
DOSOPEN equ 0106h               ; +3DOS: file B, C = 1: read, DE = 2: it has to exist, from its first byte on, HL = name -> carry: all right
DOSABAN equ 010Ch               ; forget file B
DOSCLOS equ 0109h               ; close file B
DOSREAD equ 0112h               ; read DE bytes of file B to HL, C = bank at C000h -> carry: all right
DOSMEM  equ 013Fh               ; buffers for the cache: first D, number E; for the RAM disk: first H, number L
DOSMSG  equ 014Eh               ; A = 0: tell me about errors, not the person
DOSMOTO equ 019Ch               ; motors off
ERRSP   equ 5C3Dh               ; system variable: where the ROM finds the address that it jumps to after an error
MSG     equ SCRATCH             ; line of text: 8 rows of pixels and the attributes
LIST    equ SCRATCH+120h        ; filters of the part, one byte per page
HALF    equ SCRATCH+180h        ; 128 bytes, all in one page

        org 8000h
; On a +2A or +3 the ROM's interrupt handler pages in bank 7, counts down the time until the disk motor stops in byte E600h, and then pages in what system
; variable 5B5Ch says.  While BASIC's stack is not paged in that is a crash (one loading in five), and later it would change a byte of the game.  It does so
; only in the 128K mode of BASIC: bit 4 of FLAGS
LOADER: di
        res 4,(iy+1)
        ld h,b                  ; USR leaves the address of this code in BC
        ld l,c
 if DISK = 0
        ld bc,1FFDh             ; +2A and +3: disk motor off, ROM 3.  On a 128K or +2 this is port 7FFDh, which gets its value back below
        ld a,4
        out (c),a
        ld de,0FFFFh            ; are there two different banks?  On a 48K machine, or with the paging locked: "4 Out of memory"
        ld b,7Fh
        ld a,11h
        out (c),a
        ld (de),a
        dec a
        out (c),a
        ld (de),a
        inc a
        out (c),a
        ld a,(de)
        cp 11h
        jr z,LO1
        ei
        rst 8
        db 3
 endif
LO1:    ld de,LOADER
        ld bc,LOADEND-LOADER
        ldir
        jp MAIN

; ------------------------------------------------------------ the message for later
MAIN:   ld sp,BUFFER
 if DISK = 0
        ld hl,TAPEERR           ; an error report of the ROM (SPACE was pressed) also ends there.  The address has to be on the stack: the ROM
        push hl                 ; uses the memory below it before it goes there
        ld (ERRSP),sp
 endif
        ld hl,TEXT
        ld de,MSG
MA1:    ld a,(hl)               ; number of the letter in our own typeface
        inc hl
        push hl
        ld l,a
        ld h,0
        add hl,hl
        add hl,hl
        add hl,hl
        ld bc,FACE
        add hl,bc
        ld b,8
MA2:    ld a,(hl)
        inc hl
        ld (de),a
        ld a,e
        add a,32
        ld e,a
        djnz MA2
        inc e
        pop hl
        bit 5,e
        jr z,MA1
        inc d
        ld b,32
MA3:    dec e
        ld a,57h                ; white on red
        ld (de),a
        djnz MA3
        ld hl,5AC0h             ; CLS has made everything black on black except the two lowest lines.  They would show the pixels of the title
MA4:    ld (hl),b               ; before its colours are there
        inc l
        jr nz,MA4
; ------------------------------------------------------------ load a block
 if DISK
OPEN:   ld sp,BUFFER-2
        call DOSIN
        ld de,0                 ; all banks but 7 are ours
        ld h,d
        ld l,e
        call DOSMEM
        xor a
        call DOSMSG
        ld b,0
        ld hl,FILE
        ld de,2
        ld c,1
        call DOSOPEN
        jp nc,DISKERR
 endif
LOAD:   ld sp,BUFFER-2
POS:    ld hl,TABLE
        ld e,(hl)
        inc hl
        ld d,(hl)
        ld a,d
        or e
        jp z,FINISH
        ld hl,0C000h
        sbc hl,de               ; (no carry)
        push hl
 if DISK
        push hl
        call DOSIN
        pop hl
        ld bc,7                 ; file 0
        call DOSREAD
        jp nc,DISKERR
        ld hl,(POS+1)           ; was that the last one?  Then +3DOS has done its work
        inc hl
        inc hl
        ld a,(hl)
        inc hl
        or (hl)
        jr nz,LO2
        ld b,a
        call DOSCLOS
        call DOSMOTO
        ld bc,1FFDh             ; the state in which the tape version leaves this port: ROM 3, motor off
        ld a,4
        di
        out (c),a
LO2:    di
        pop hl
 else
        push hl
        pop ix
        ld a,0FFh
        scf
        call LDBYTES
        di                      ; (the ROM has switched interrupts on)
        pop hl
        jr nc,TAPEERR
 endif
        ld a,(POS+1)            ; every block begins with the low byte of its place in TABLE: somebody who has wound the tape
 if DISK = 0
        cp (hl)                 ; back too far gets the wrong ones first
        jr nz,TAPEERR
 endif
        inc hl
        add a,2
        ld (POS+1),a
 if DISK = 0
        ld a,(SHOWN)
        or a
        call nz,SWAP            ; the message disappears
 endif
; ------------------------------------------------------------ unpack its parts
PART:   ld a,(hl)
        inc hl
        ld d,(hl)
        inc hl
        push af
        push de
        and 7Fh
        ld bc,7FFDh
        out (c),a
        ld de,LIST
        call UNPACK
        pop de
        push de
        ld e,0
        call UNPACK
        ex (sp),hl              ; H = first page
        call FILTERS
        pop hl
        pop af
        rlca
        jr nc,PART
        jr LOAD
 if DISK
; ------------------------------------------------------------ ROM 2 and bank 7 for +3DOS, and interrupts, which look after the motor
DOSIN:  di
        ld a,(BANK678)
        or 4                    ; upper half of the ROMs: 2 and 3
        ld (BANK678),a
        ld bc,1FFDh
        out (c),a
        ld a,7
        ld (BANKM),a
        ld bc,7FFDh
        out (c),a
        ei
        ret
; ------------------------------------------------------------ the disk could not be read (+3DOS has tried it ten times): say so, wait for a key and begin again
DISKERR:ld b,0
        call DOSABAN
        call DOSMOTO
        di
        ld sp,BUFFER-2
        call SWAP
DE1:    xor a                   ; first no key, then one
        in a,(0FEh)
        cpl
        and 1Fh
        jr nz,DE1
DE2:    xor a
        in a,(0FEh)
        cpl
        and 1Fh
        jr z,DE2
        call SWAP
        ld hl,TABLE
        ld (POS+1),hl
        jp OPEN
FILE:   db "HELLMOON.DAT",0FFh
 else
; ------------------------------------------------------------ the tape could not be read: say so and wait for the same block again
TAPEERR:di
        ld sp,BUFFER-2
        ld a,(SHOWN)
        or a
        call z,SWAP
        jr LOAD
 endif
; exchange the last line of the screen and the message
SWAP:   push hl
        cpl
        ld (SHOWN),a
        ld hl,50E0h
        ld de,MSG
SW1:    ld b,32
SW2:    ld c,(hl)
        ld a,(de)
        ld (hl),a
        ld a,c
        ld (de),a
        inc de
        inc l
        djnz SW2
        ld l,0E0h
        inc h
        ld a,h
        cp 58h
        jr c,SW1
        ld h,5Ah                ; the attributes
        jr z,SW1
        pop hl
        ret
; ------------------------------------------------------------ everything is there: clear the memory that the loader has used and start the game.  The
; last two instructions cannot be in that memory, so they are put into the free part of the game's stack
FINISH: ld a,GAMEI
        ld i,a
        im 2
        ld sp,GAMESP
        ld hl,LAST
        ld de,GAMESP-5
        ld bc,5
        ldir
        ld hl,SCRATCH
        ld de,SCRATCH+1
        ld bc,SCREND-SCRATCH-1
        ld (hl),0
        jp GAMESP-5
LAST:   ldir
        jp START

        include "unpack.asm"
; the title: columns from top to bottom, then the attributes -> screen
PICTURE:ld l,0
        ld de,4000h
PI1:    push de
        ld b,192
PI2:    ld a,(hl)
        inc hl
        ld (de),a
        inc d
        ld a,d
        and 7
        jr nz,PI3
        ld a,e
        add a,32
        ld e,a
        jr c,PI3
        ld a,d
        sub 8
        ld d,a
PI3:    djnz PI2
        pop de
        inc e
        bit 5,e
        jr z,PI1
        ld de,5800h
        ld bc,768
        ldir
        ret

SHOWN:  db 0                    ; 0FFh: the message is on the screen
TEXT:   ds 32                   ; the message: numbers of its letters
FACE:   ds 8*NFACE              ; and their pictures, in our own typeface
TABLE:  ds 2*NBLOCKS+2          ; lengths of the blocks, then 0
LOADEND:
 if DISK
BUFFER  equ LOADEND+200         ; (+3DOS wants a stack of 100 bytes, and there is the interrupt handler)
 else
BUFFER  equ LOADEND+80          ; (the ROM's interrupt handler needs almost half of this stack)
 endif
