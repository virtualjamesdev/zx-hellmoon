; SIETCH Next boot. Lives in bank 16 at C000h. The NEX loader maps that bank
; and jumps here. Shows the Layer 2 title, waits for a key, then starts the game.

        org 0C000h
BOOT:   di
        ld sp,0BFFEh
        ; 28 MHz
        ld bc,243Bh
        ld a,07h
        out (c),a
        ld bc,253Bh
        ld a,3
        out (c),a
        ; Layer 2 at bank 12, 256x192
        ld bc,243Bh
        ld a,12h
        out (c),a
        ld bc,253Bh
        ld a,12
        out (c),a
        ld bc,243Bh
        ld a,70h
        out (c),a
        ld bc,253Bh
        xor a
        out (c),a
        ; Layer 2 palette
        ld bc,243Bh
        ld a,43h
        out (c),a
        ld bc,253Bh
        ld a,10h                ; Layer 2 first palette, auto increment
        out (c),a
        ld bc,243Bh
        ld a,40h
        out (c),a
        ld bc,253Bh
        xor a
        out (c),a
        ld hl,PALETTE
        ld de,256
PAL1:   ld bc,243Bh
        ld a,41h
        out (c),a
        ld bc,253Bh
        ld a,(hl)
        out (c),a
        inc hl
        dec de
        ld a,d
        or e
        jr nz,PAL1
        ; show Layer 2
        ld bc,243Bh
        ld a,69h
        out (c),a
        ld bc,253Bh
        ld a,80h
        out (c),a
        ; ROM must be visible before interrupts are enabled
        ld bc,243Bh
        ld a,50h
        out (c),a
        ld bc,253Bh
        ld a,0FFh
        out (c),a
        ld bc,243Bh
        ld a,51h
        out (c),a
        ld bc,253Bh
        ld a,0FFh
        out (c),a
        im 1
        ei
WAIT:   ld d,8
        ld b,0FEh
        ld c,0FEh
WKEY:   in a,(c)
        and 1Fh
        cp 1Fh
        jr nz,GOTKEY
        ld a,b
        scf
        rla
        ld b,a
        dec d
        jr nz,WKEY
        jr WAIT
GOTKEY:
        di
        ld bc,243Bh
        ld a,69h
        out (c),a
        ld bc,253Bh
        ld a,80h
        out (c),a
        ; NEX entry leaves bank 16 in the top slot. Put the 128K map back
        ; before the game runs: ROM, bank 5, bank 2, bank 0.
        ld bc,243Bh
        ld a,50h
        out (c),a
        ld bc,253Bh
        ld a,0FFh
        out (c),a
        ld bc,243Bh
        ld a,51h
        out (c),a
        ld bc,253Bh
        ld a,0FFh
        out (c),a
        ld hl,5253h
        ld d,10
        call SETMMU
        ld hl,5455h
        ld d,4
        call SETMMU
        ; this code lives in bank 16, so the last remap cannot run here
        ld hl,TRAMP
        ld de,5B00h
        ld bc,TRAMPEND-TRAMP
        ldir
        ld hl,UNHOOK
        ld de,5B40h
        ld bc,UNHOOKEND-UNHOOK
        ldir
        jp 5B00h

TRAMP:  ; 4000h stays bank 5 and 8000h stays bank 2. Only the ROM slots and the
        ; bank at C000h go back to the normal 128K paging, because the engine
        ; switches that bank with port 7FFDh. No absolute calls: this copy runs
        ; at 5B00h, and slot 6 stops being bank 16 as soon as it is set to FF.
        ld e,50h
        ld d,4
TR1:    ld bc,243Bh
        ld a,e
        out (c),a
        ld bc,253Bh
        ld a,0FFh
        out (c),a
        inc e
        ld a,e
        cp 52h
        jr nz,TR2
        ld e,56h
TR2:    dec d
        jr nz,TR1
        ld bc,7FFDh
        ld a,50h
        out (c),a
        jp 0B8D3h
TRAMPEND:

; Copied to 5B40h. The main loop calls this after the Layer 2 hook returns.
UNHOOK: ld bc,243Bh
        ld a,56h
        out (c),a
        ld bc,253Bh
        ld a,0FFh
        out (c),a
        ld bc,243Bh
        ld a,57h
        out (c),a
        ld bc,253Bh
        ld a,0FFh
        out (c),a
        ld a,(0BBEBh)           ; BK8+1, the bank DRAWF left selected
        out (0FDh),a
        ret
UNHOOKEND:

SETMMU: ld bc,243Bh
        ld a,h
        out (c),a
        ld bc,253Bh
        ld a,d
        out (c),a
        ld bc,243Bh
        ld a,l
        out (c),a
        ld bc,253Bh
        ld a,d
        inc a
        out (c),a
        ret

; 256 Layer 2 colours, filled by the build if the title palette is separate.
; The build overwrites this table with title.pal.
PALETTE:
        ds 256,0
