; Bank 6: walks the sectors front to back.  Mirrors frame() and vert() of tools/engine/ref.py.
; SP is the end of the display list all the time.  Calls and balanced pushes are fine, because the list grows downwards, but nothing
; may stay on the stack while something is added to the list.
; Map coordinates are whole map units (16 DU), so the distance to a vertex is 16 * k + f DU with the same f for the whole frame.
SLOGPG  equ 0C0h                ; log2 of |16 * k + f| by k = -128..127: page 2 * f: low bytes, 2 * f + 1: high bytes
ATANPG  equ 0E0h                ; arc tangent by difference of logs, low bytes
ATNHPG  equ 0E7h                ; high bytes of its first 256 entries
XTABPG  equ 0E8h                ; view angle -> x
LCATPG  equ 0F2h                ; log2 of sqrt(1 + 2^-2d) by difference of logs, 512 bytes
VSTAMP  equ 0ECh                ; per vertex: stamp, direction as seen from here lo, hi, x, y
VXPG    equ VSTAMP+3
NOVERT  equ 63                  ; so many vertices at most;  the space behind them belongs to the moon
SECPG   equ 0F1h                ; per sector: wall list lo (80), hi (C0)

        jp WALK
WALLRV: jp WALLRET              ; (or OBJBACK)

; ------------------------------------------------------------ direction of a vertex as seen from the player, 4096 per turn
; H = VSTAMP, L = vertex.  Keeps BC and HL
XDIR    macro k,neg_            ; HL = difference of logs -> direction k * 1024 +/- arc tangent
        local near
        ld a,h
        or a
        jr z,near
        add a,ATANPG
        ld h,a
        if neg_
        xor a
        sub (hl)
        ld e,a
        ld a,k*4
        sbc a,0
        ld d,a
        else
        ld e,(hl)
        ld d,k*4
        endif
        jp XFEND
near:   ld h,ATANPG
        if neg_
        xor a
        sub (hl)
        ld e,a
        ld h,ATNHPG
        ld a,k*4
        sbc a,(hl)
        ld d,a
        else
        ld e,(hl)
        ld h,ATNHPG
        ld a,(hl)
        if k
        add a,k*4
        endif
        ld d,a
        endif
        jp XFEND
        endm
XQUAD   macro k1,n1,k2,n2       ; DE = log x, BC = log y
        local ybig
        ex de,hl
        or a
        sbc hl,bc
        jr c,ybig
        XDIR k1,n1
ybig:   xor a
        sub l
        ld l,a
        sbc a,a
        sub h
        ld h,a
        XDIR k2,n2
        endm
XFORM:  push bc
XFST:   ld (hl),0
        ld a,l
        ex af,af'
        ld h,VXPG
        ld a,(hl)
XFQX:   sub 0
        ld e,a
        inc h
        ld a,(hl)
XFQY:   sub 0
        ld l,a
XFYP:   ld h,0
        ld c,(hl)
        inc h
        ld b,(hl)               ; BC = log of the y distance
        ld a,l
        ld l,e
XFXP:   ld h,0
        ld e,(hl)
        inc h
        ld d,(hl)               ; DE = log of the x distance
XFOBJ:  or a
        jp m,XFYN
        bit 7,l
        jp nz,XFXN
        XQUAD 0,0,1,1           ; x >= 0, y >= 0
XFXN:   XQUAD 2,1,1,0           ; x < 0, y >= 0
XFYN:   bit 7,l
        jp nz,XFNN
        XQUAD 4,1,3,0           ; x >= 0, y < 0
XFNN:   XQUAD 2,0,3,1           ; x < 0, y < 0
XFEND:  ex af,af'
        ld l,a
        ld h,VSTAMP+1
        ld (hl),e
        inc h
        ld (hl),d
        dec h
        dec h
        pop bc
        ret

; ------------------------------------------------------------ frame
WALK:   ld a,(DEMOF)
        or a
        call nz,DEMOC
        ld (MAINSP),sp
        ld sp,(LISTT)
        ld a,(MJB)              ; a column of the moon's next picture?
        or a
        jp nz,MOONCOL
WK4:    ld hl,(PX)              ; has the player moved?
        ld de,(OLDX)
        or a
        sbc hl,de
        jr nz,WK1
        ld hl,(PY)
        ld de,(OLDY)
        or a
        sbc hl,de
        jp z,WK3
WK1:    ld hl,(PX)
        ld (OLDX),hl
        ld a,l
        ld (UQ+1),a             ; texture offset by wall direction: -py, px, py, -px
        neg
        ld (UQ+3),a
        ld a,l
        cpl
        and 1Eh
        or SLOGPG
        ld (XFXP+1),a
        ld (SUXP+1),a
        ld (DGXP+1),a
        add hl,hl
        add hl,hl
        add hl,hl
        ld a,h
        inc a
        ld (XFQX+1),a
        ld (SUQX+1),a
        ld (DGQX+1),a
        ld hl,(PY)
        ld (OLDY),hl
        ld a,l
        ld (UQ+2),a
        neg
        ld (UQ),a
        ld a,l
        cpl
        and 1Eh
        or SLOGPG
        ld (XFYP+1),a
        ld (SUYP+1),a
        ld (DGYP+1),a
        add hl,hl
        add hl,hl
        add hl,hl
        ld a,h
        inc a
        ld (XFQY+1),a
        ld (SUQY+1),a
        ld (DGQY+1),a
        ld hl,(PX)              ; position in DU + 1, for things
        srl h
        rr l
        inc hl
        ld (X1V),hl
        ld hl,(PY)
        srl h
        rr l
        inc hl
        ld (Y1V),hl
        ld hl,FSTAMP            ; vertices computed at this position carry its stamp
        inc (hl)
        jr nz,WK2
        inc (hl)
        ld hl,VSTAMP*256
        ld de,VSTAMP*256+1
        ld bc,NOVERT
        ld (hl),0
        ldir
WK2:    ld a,(FSTAMP)
        ld (GS1+1),a
        ld (GS2+1),a
        ld (XFST+1),a
WK3:    ld a,(TH)               ; angle on the screen: direction of the view * 16 + 512 - direction of the vertex
        ld l,a
        ld h,0
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,hl
        ld a,l
        ld (T0L1+1),a
        ld (T0L2+1),a
        ld a,h
        add a,2
        ld (T0H1+1),a
        ld (T0H2+1),a
        ld hl,VBT+2             ; windows
        ld de,FPAGE*256+WB+2
        rept 28
        ldi
        endm
        ld a,0FFh               ; stops the search for open columns
        ld (de),a
        ld hl,FPAGE*256+WT+2
        ld a,64
        rept 27
        ld (hl),a
        inc l
        endm
        ld (hl),a
        ld hl,QUEUE
        ld (QHEAD),hl
        ld a,(SEC)
        ld (hl),a
        inc l
        ld a,(VX1)
        ld (hl),a
        inc l
        ld a,(VX2)
        ld (hl),a
        ld a,low(QUEUE)+4
        ld (QTAIL),a

; ------------------------------------------------------------ next sector
NEXTSEC:
        ld hl,(QHEAD)
        ld a,(QTAIL)
        cp l
        jp z,WALKEND
        ld c,(hl)
        inc l
        ld d,(hl)
        inc l
        ld e,(hl)
        inc l
        inc l
        ld (QHEAD),hl
        ld ixl,255-DARK         ; rows that can still be seen through it, added over its columns: an overflow is enough
        ld a,d
        rrca
        rrca
        rrca
        and 1Fh
        ld l,a
        ld a,e
        dec a
        rrca
        rrca
        rrca
        and 1Fh
        sub l
        ld b,a
        inc b
        ld h,FPAGE
NS1:    ld a,(hl)
        and 0F8h
        jr z,NS3                ; closed
        set 5,l
        sub (hl)
        res 5,l
        add a,ixl
        jr c,NS2
        ld ixl,a
NS3:    inc l
        djnz NS1
        jr NEXTSEC              ; closed or too small: whatever is left of it stays dark
NS2:    ld a,d
        ld (WX1),a
        ld (CX1+1),a
        ld (CX1B+1),a
        ld a,e
        ld (WX2),a
        ld (CX2+1),a
        ld (CX2B+1),a
        ld a,(EYE)
        ld b,a
        ld a,c
        or low(SECFL)
        ld l,a
        ld h,high(SECFL)
        ld a,(hl)
        sub b
        ld (HF),a
        set 6,l
        ld a,(hl)
        sub b
        ld (HC),a
        ld h,SECPG
        ld d,(hl)
        res 6,l
        ld e,(hl)
        ld h,high(SECOBJ)       ; things in this sector?
        ld a,(hl)
        ld (PEND),a
        ex de,hl
        or a
        jp nz,OBJECTS
NEXTLOOP:
        ld a,(hl)               ; number of walls of a closed loop, 0 = end
        inc hl
        or a
        jp z,NEXTSEC
        jp m,RECORDS
        ld b,a
        ld a,(hl)
        inc l
        exx
        ld l,a
        ld h,VSTAMP
        ld a,(hl)
GS1:    cp 0
        call nz,XFORM
        inc h
T0L1:   ld a,0
        sub (hl)
        ld c,a
        inc h
T0H1:   ld a,0
        sbc a,(hl)
        and 0Fh
        ld b,a
        exx
; ------------------------------------------------------------ next wall: HL -> end vertex, B = walls left, BC' = angle of its left end
WALL:   ld a,(hl)
        exx
        ld l,a
        ld h,VSTAMP
        ld a,(hl)
GS2:    cp 0
        call nz,XFORM
        inc h
T0L2:   ld a,0
        sub (hl)
        ld e,a
        inc h
T0H2:   ld a,0
        sbc a,(hl)
        and 0Fh
        ld d,a                  ; DE = angle of its right end
        ld a,e
        sub c
        ld a,d
        sbc a,b
        jr c,WRAP
        cp 8
        jr nc,SKIP              ; seen from behind
        ld a,b
        cp 4
        jr nc,SKIP              ; left end beyond the right edge of the screen
        or XTABPG
        ld h,a
        ld l,c
        ld a,(hl)
CX1:    cp 0                    ; clip against the window of the sector
        jr nc,CL1
CX1B:   ld a,0
CL1:    ld c,a
        ld a,d
        cp 4
        jr nc,CX2B
        or XTABPG
        ld h,a
        ld l,e
        ld a,(hl)
CX2:    cp 0
        jr c,CL2
CX2B:   ld a,0
CL2:    ld b,a
        dec a
        cp c
        jr nc,SEEN
SKIP:   ld b,d
        ld c,e
        exx
SKIP2:  ld a,l
        add a,6
        ld l,a
        djnz WALL
        inc hl
        dec hl
        jr NEXTLOOP
WRAP:   cp 0F8h
        jr nc,SKIP
        ld a,(CX1B+1)           ; left end beyond the left edge
        jp CL1
SEEN:   ld (A2SAV),de
        ld (XL),bc
        rrca                    ; A = last pixel -> column
        rrca
        rrca
        and 1Fh
        ld e,a
        ld a,c
        rrca
        rrca
        rrca
        and 1Fh
        ld l,a
        ld h,FPAGE
FO1:    ld a,(hl)               ; first and last open column
        dec a
        jr nz,FO2
        ld a,l
        cp e
        jr z,NEXTW3
        inc l
        jr FO1
NEXTW3: ld bc,(A2SAV)           ; everything there is closed: HL and B are still valid
        exx
        jr SKIP2
FO2:    ld d,l
        ld l,e
FO3:    ld a,(hl)
        dec a
        jr nz,FO4
        dec l
        jr FO3
FO4:    ld e,d
        ld d,l
        ld (C1),de
        ld hl,-LISTMIN          ; display list almost full: leave out everything that is farther away
        add hl,sp
        jp nc,WFULL
        exx
        ld (RECP),hl
        ld a,b
        ld (WCNT),a
        inc l
        ld a,(hl)               ; what is behind it?
        ld (NB),a
        inc a
        jp z,SETUP
        dec a
        ex de,hl
        or low(SECFL)
        ld l,a
        ld h,high(SECFL)
        ld a,(EYE)
        ld b,a
        ld a,(hl)
        sub b
        ld c,a
        ld (HNF),a
        set 6,l
        ld a,(hl)
        sub b
        ld b,a
        ld (HNC),a
        ex de,hl
        sub c                   ; closed door = solid wall
        jr z,CLOSED
        jp m,CLOSED
        ld a,(HC)
        cp b
        jp nz,SETUP
        ld a,(HF)
        cp c
        jp nz,SETUP
        call PUSHQ              ; same heights: just look through
        jr NEXTW1
CLOSED: ld a,0FFh
        ld (NB),a
        jp SETUP
WALLRET:                        ; the wall is done
        ld a,(NB)
        inc a
        jr z,NEXTW1
        ld de,(C1)              ; still open?  then the neighbour is next in the queue
        ld h,FPAGE
        ld l,e
WR1:    ld a,(hl)
        dec a
        jr nz,WR2
        ld a,l
        cp d
        jr z,NEXTW1
        inc l
        jr WR1
WR2:    call PUSHQL
NEXTW1: exx
        ld bc,(A2SAV)
        exx
        ld hl,(RECP)
        ld a,(WCNT)
        ld b,a
        jp SKIP2
RECP:   dw 0
WCNT:   db 0

; put what is behind the opening NB into the queue, with the pixel range XL..XR
PUSHQL: ld a,(HNC)              ; a shutter that has only begun to open: dark behind it
        ld hl,HNF
        sub (hl)
        cp LOWROOM
        ret c
PUSHQ:  ld bc,(XL)              ; C = left, B = right
        ld a,(NB)               ; the room itself, or the room behind a shutter
        ld l,a
        ld h,high(REAL)
        ld e,(hl)
        ld hl,(QHEAD)
        ld a,(QTAIL)
        ld d,a
PQ1:    ld a,l
        cp d
        jr z,PQNEW
        ld a,(hl)
        cp e
        jr nz,PQ2
        inc l
        ld a,b                  ; ranges touch: e1 <= right and left <= e2 ?
        cp (hl)
        jr c,PQ3
        inc l
        ld a,(hl)
        cp c
        jr c,PQ4
        ld a,(hl)               ; join
        cp b
        jr nc,PQ5
        ld (hl),b
PQ5:    dec l
        ld a,c
        cp (hl)
        ret nc
        ld (hl),c
        ret
PQ4:    dec l
PQ3:    dec l
PQ2:    ld a,l
        add a,4
        ld l,a
        jr PQ1
PQNEW:  ld (hl),e
        inc l
        ld (hl),c
        inc l
        ld (hl),b
        inc l
        inc l
        ld a,l
        ld (QTAIL),a
        ret

; two pillars: the line "coordinate = sep" decides which one is nearer.  [80h + axis] [sep] [other list]
RECORDS:
        cp 82h
        jp nc,OBJREC
        ld c,(hl)
        inc hl
        ld e,(hl)
        inc hl
        ld d,(hl)
        inc hl
        rrca
        ld a,(XFQX+1)
        jr nc,PL1
        ld a,(XFQY+1)
PL1:    dec a
        cp c
        jp c,NEXTLOOP
        ex de,hl
        jp NEXTLOOP

; ------------------------------------------------------------ things.  They are nearer than the outer walls of their sector.
; Pillars: [82h] [x0] [x1] [y0] [y1] in front of each pillar: things that it cannot hide come first; [83h] in front of the outer walls
; Bank 0 decides which one is the next (IX, IXL = 0: no more), here we look up its direction and distance, bank 0 draws it.
OBJECTS:
        ld c,(hl)
        ld de,OBSEC
OBR3:   ld (OBLIST),hl
        ld hl,OBJBACK
        ld (WALLRV+1),hl
        ex de,hl
        jp SW0W
OBJREC: rra
        ld a,(PEND)
        jr c,OBR2
        or a
        jr z,OBR1
        ld de,OBBOX
        ldi
        ldi
        ldi
        ldi
        ld de,OBFIRST
        jr OBR3
OBR1:   inc hl                  ; nothing here
        inc hl
        inc hl
        inc hl
        jp NEXTLOOP
OBR2:   or a
        jp z,NEXTLOOP
        ld a,0FFh               ; all that are left
        ld (OBBOX),a
        ld de,OBFIRST
        jr OBR3
OBJBACK:
        ld a,ixl
        or a
        jr nz,OBJECT
        ld hl,WALLRET
        ld (WALLRV+1),hl
        ld hl,(OBLIST)
        jp NEXTLOOP
OBJFULL:
        ld hl,OBNEXT
        jp SW0W
; direction and distance of the thing at IX
OBJECT: ld hl,-LISTMIN          ; no space left in the display list?
        add hl,sp
        jr nc,OBJFULL
        ld l,(ix+2)
        ld h,(ix+3)
        ld de,(Y1V)
        or a
        sbc hl,de
        call OLOG
        push de                 ; log y
        push hl                 ; H: sign
        ld l,(ix+0)
        ld h,(ix+1)
        ld de,(X1V)
        or a
        sbc hl,de
        call OLOG
        ld a,NOVERT             ; (a vertex that does not exist)
        ex af,af'
        ld l,h
        pop af                  ; sign of y
        pop bc                  ; log y
        push de
        push bc
        ld (OBH+1),hl
        ld hl,OBJ1
        push hl
        push bc
OBH:    ld hl,0
        jp XFOBJ                ; -> direction, as for vertices
OBJ1:   pop bc
        pop de
        ld h,d
        ld l,e
        or a
        sbc hl,bc               ; HL = log x - log y
        jr nc,OBJ2
        ld d,b
        ld e,c                  ; DE = the larger one
        xor a
        sub l
        ld l,a
        sbc a,a
        sub h
        ld h,a
OBJ2:   ld a,h                  ; + log(hypotenuse / larger one)
        cp 2
        jr nc,OBJ3
        add a,LCATPG
        ld h,a
        ld l,(hl)
        ld h,0
        add hl,de
        ex de,hl                ; DE = log distance
OBJ3:   ld hl,VSTAMP*256+100h+NOVERT
        ld c,(hl)
        inc h
        ld b,(hl)               ; BC = direction
        ld hl,SPRITE
        jp SW0W
; HL = distance in DU -> DE = its log, H = distance / 16
OLOG:   ld a,l
        and 0Fh
        add a,a
        or SLOGPG
        ld d,a
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,hl
        ld e,h
        ld a,(de)
        ld l,a
        inc d
        ld a,(de)
        ld d,a
        ld e,l
        ret
WALKEND:                        ; is a column still open?  (an opening that stays dark, or a narrow gap between two walls)
        ld hl,FPAGE*256+WB+2
        xor a
        ld b,7
WE1:    rept 4
        or (hl)
        inc l
        endm
        djnz WE1
        cp 2
        jr nc,WFULL
WEDONE: ld (LISTP),sp
        ld sp,(MAINSP)
        ret
WFULL:                          ; the list is full, or some columns are not finished: everything that is still open becomes black
        ld l,1
GF1:    ld h,FPAGE
GF2:    inc l
        ld a,(hl)
        and 0F8h
        jr z,GF2                ; closed
        ld c,l
        ld d,a                  ; (the entry behind the last column is always open)
        ld a,l
        cp 30
        jr z,WEDONE
        ld a,d
        set 5,l
        ld b,(hl)
        sub b
        ld h,a
        ld l,0
        push hl
        ld a,b                  ; address of row B
        sub 64
        ld l,a
        rrca
        rrca
        rrca
        and 18h
        ld h,a
        ld a,l
        and 7
        or h
        or 40h
        ld h,a
        ld a,(BUF)
        rrca
        or h
        ld h,a
        ld a,l
        add a,a
        add a,a
        and 0E0h
        or c
        ld l,a
        push hl
        ld hl,H_BLK
        push hl
        ld a,(BUF)
        add a,WPAGE
        ld h,a
        ld l,c
        ld (hl),b
        set 5,l
        ld (hl),d
        set 6,l
        ld (hl),80h
        ld l,c
        jp GF1

; ------------------------------------------------------------ distance of the wall.  HL -> neighbour byte
SETUP:  inc l
        ld c,(hl)               ; direction of the normal
        ld a,c
        cpl
        and 40h
        ld (TPLIT),a            ; bright or dim
        ld a,(TH)
        sub c
        ld (TPB8),a
        inc l
        ld a,(hl)
        ld (WTEX),a
        rla
        inc l
        ld b,(hl)               ; texture offset
        inc l
        ld a,(hl)
        jr c,DIAG
        bit 6,c                 ; faces x or y?
        jr nz,SUQY
SUQX:   sub 0
        ld l,a
SUXP:   ld h,0
        ld e,(hl)
        inc h
        ld d,(hl)
        ld hl,WALLIN
        jp SW0W
SUQY:   sub 0
        ld l,a
SUYP:   ld h,0
        ld e,(hl)
        inc h
        ld d,(hl)               ; DE = log distance, C = direction, B = texture offset
        ld hl,WALLIN
        jp SW0W
; a wall that is not parallel to an axis: A = its first vertex
; -> BC = log distance of the vertex, DE = angle between it and the normal, carry: negative
DIAG:   ld l,a
        ex af,af'
        ld a,c
        ld (DGN+1),a
        ld h,VXPG
        ld a,(hl)
DGQX:   sub 0
        ld e,a
        inc h
        ld a,(hl)
DGQY:   sub 0
        ld l,a
DGYP:   ld h,0
        ld c,(hl)
        inc h
        ld b,(hl)
        ld l,e
DGXP:   ld h,0
        ld e,(hl)
        inc h
        ld d,(hl)
        ld h,b
        ld l,c
        or a
        sbc hl,de               ; HL = log y - log x
        jr nc,DG1
        ld b,d
        ld c,e                  ; BC = the larger one
        xor a
        sub l
        ld l,a
        sbc a,a
        sub h
        ld h,a
DG1:    ld a,h                  ; + log(hypotenuse / larger one)
        cp 2
        jp nc,DG2
        add a,LCATPG
        ld h,a
        ld l,(hl)
        ld h,0
        add hl,bc
        ld b,h
        ld c,l
DG2:    ex af,af'
        ld l,a
        ld h,VSTAMP+1
        ld e,(hl)
        inc h
        ld d,(hl)
DGN:    ld l,0                  ; direction of the vertex - direction of the normal
        ld h,0
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,hl
        ex de,hl
        or a
        sbc hl,de
        ld a,h
        and 0Fh
        ld h,a
        cp 8
        ex de,hl
        ccf
        jr nc,DG3
        xor a
        sub e
        ld e,a
        ld a,10h
        sbc a,d
        ld d,a
        scf
DG3:    ld hl,WALLDG
        jp SW0W
; A column of the moon's next picture -> display list, executed after the walls (moon.asm).  In the first buffer it is a column of the picture, in the
; second one the right half of a column and the left half of the next one
MOONCOL:ld ixl,a
        ld de,(MJL)
        ld hl,(MJR)
        ld a,(MJS)
        ld (MCL2+1),a
MCL1:   ld a,(de)               ; from below
        xor (hl)
        and 0Fh
        xor (hl)
MCL2:   jr MCL3
MCL3:   rrca
        rrca
        rrca
        rrca
        push af
        inc sp
        dec e
        dec l
        dec ixl
        jr nz,MCL1
        ld hl,(MJC)
        push hl
        ld hl,(MJD)
        push hl
        ld hl,H_MCOL
        push hl
        jp WK4
