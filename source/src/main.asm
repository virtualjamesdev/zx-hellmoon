; Bank 2: draw handlers, bank switching between the parts of the geometry phase
; The bank number has to be loaded with interrupts off, because the interrupt handler changes the visible screen in all of
; these LD A,n at the same time.  Bit 6 makes the short OUT work on every model.  (32 T without interrupts, INT lasts 36.)
BANK    macro n,lab
        di
lab:    ld a,50h+n
        out (0FDh),a
        ei
        endm
        include "draw.asm"
; These switches fill the holes behind the tables by sector (a level has at most 32 sectors).
HEND:   ds SECOBJ+32-$
; geometry phase of one frame -> (LISTP)
GEO:    BANK 0,BK1              ; tables of the back buffer
        jp WALLC
SW4F:   BANK 4,BK2
        jp TFRAME
SW6:    BANK 6,BK3
        jp WALKC
        ds SECFL+32-$
; bank 6 -> bank 0: a wall, HL = WALLIN or WALLDG
SW0W:   BANK 0,BK4
        jp (hl)
; bank 0 -> bank 4: a wall piece, HL = routine
SW4:    BANK 4,BK5
        jp (hl)
; bank 4 -> bank 0: the lower part of an opening
SW0:    BANK 0,BK6
        jp WPORT1
; bank 0 -> bank 3: copy a picture
SW3:    BANK 3,BK11
        jp COPYC
        ds SECFL+96-$
; the wall is done -> bank 6
SW6W:   BANK 6,BK7
        jp WALLRET6
; draw phase
DRAWF:  BANK 7,BK8
        call SKYC               ; what changes in the sky becomes black
        ld hl,(LISTP)
        call DRAW
        jp SKYC+3               ; the sky above the new walls
        ds 0BC60h-$

; ------------------------------------------------------------ main loop
; Logic and geometry only write to the display list, so they can run while the finished picture still waits for its turn.
MAINLP: BANK 1,BK10
        call LOGIC
        call GEO
ML1:    ld a,(FLIP)             ; the other buffer is still being shown?
        or a
        jr nz,ML1
        call DRAWF
        ld hl,BUF
        ld a,(hl)
        xor 1
        ld (hl),a
        ld a,1
        ld (FLIP),a
        jr MAINLP
; every interrupt.  May change AF and HL
TICK:   ld hl,TICKS
        inc (hl)
        ld a,(FLIP)
        or a
        jp z,SOUND
        xor a
        ld (FLIP),a
FLIPB   macro lab
        ld hl,lab+1
        ld a,(hl)
        xor 8
        ld (hl),a
        endm
        FLIPB BK1               ; all the places that switch banks have to select the same screen
        FLIPB BK2
        FLIPB BK3
        FLIPB BK4
        FLIPB BK5
        FLIPB BK6
        FLIPB BK7
        FLIPB BK8
        FLIPB BK10
        FLIPB BK11
        ld a,(SCRB)
        xor 8
        ld (SCRB),a
        ld hl,0FFFFh            ; the last byte of every bank holds 50h + its number
        or (hl)
        out (0FDh),a
        jp SOUND
TEND:
        include "isr.asm"
