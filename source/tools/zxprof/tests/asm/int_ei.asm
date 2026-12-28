; EI at random positions around the /INT pulse: the one-instruction delay,
; interrupts lost behind DI, and P/V after LD A,I and LD A,R (NMOS bug)
        include "common.inc"
        ld hl,handler
        ld (VEC*256+255),hl
        ld a,VEC
        ld i,a
        im 2
        ld c,0
loop:   di
        ld hl,(seed)            ; random delay from a 16-bit LFSR, or else the
        add hl,hl               ; loop would fall into step with the frame
        jr nc,l0
        ld a,l
        xor 2dh
        ld l,a
l0:     ld (seed),hl
        ld a,h
        and 31
        inc a
        ld b,a
l1:     djnz l1
        ei
        nop
        ei
        inc hl
        ei
        ei
        di
        ld b,3
l2:     djnz l2
        ei
        ld a,i
        ld d,a
        ld a,r
        ld e,a
        ld a,i
        ld a,i
        ld a,r
        push af
        pop de
        ei
        ld a,i
        nop
        ld a,r
        inc c
        ld a,c
        and 31
        jr nz,loop
mark1:  jr loop
handler:
markh:  ld (hl_save+1),hl
        pop hl
        push hl
        ld (hl_ret),hl
hl_save: ld hl,0
        ret po                  ; interrupted after LD A,I: leave them disabled
        ei
        ret
hl_ret: dw 0
seed:   dw 1
