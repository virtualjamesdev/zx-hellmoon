; Bank 0: set-up of a wall: scales, edges, masks for sloped edges, openings with other heights.
; Mirrors wall(), edge(), masks(), higher() and drop() of tools/engine/ref.py.  Everything works from the far end of the wall to its near end.
; IX = where to go on after a routine that adds to the display list (SP is its end, so nothing may stay on the stack meanwhile).
E16PG   equ 0E0h                ; 2^x as 8.8: 1024 low bytes, 1024 high bytes
S16PG   equ 0C0h                ; by direction and column: log scale at the far end of the wall relative to its centre: 12 pages low bytes, high bytes 16 pages further
LCOSPG  equ 0CCh                ; -log2(cos): 512 low bytes, 512 high bytes
LHPG    equ 0DCh                ; log2 of a height (00/40)
LSNPG   equ 0DCh                ; 80h: by direction of the wall: -log2(sin) + 4 * 128, low bytes; next page: high bytes
ROWPG0  equ 0FCh                ; by row (40h..BFh): screen address low, next page: high; two pages further: other buffer
FMPG0   equ 0C0h                ; first page of the direction tables in bank 4
EDGPG   equ 0DEh                ; tables for sloped edges by kind * 16 + direction * 8 + rows - 2: address low; 40h: high; 80h: rows with the line below it
SLN     equ 0C0h                ;   by slope: rows - 2
KTOP    equ 0                   ; kinds: upper edge of a wall, lower edge, edge of a floor, edge of a step
KWALL   equ 10h
KBRINK  equ 20h
KSTEP   equ 30h
ENTPG   equ 0FCh
BLKT    equ 0F7h                ; + 1..8: handlers for black rows
BRKT    equ 0FDC0h              ; line at a brink by its row in the cell / 2: address
MIXPG   equ 0FEh
MIXO    equ 0C0h                ; entries into the loops that mix a table into the picture, by row and scale
MIXF    equ 0E0h                ;   the same for edges of the floor
MIXK    equ 0                   ;   the same for sloped feet of walls
KEEPL   equ 0FDC8h              ; pixels of a column to keep: left end of the wall at bit 0..7, corner or silhouette
KEEPR   equ 0FDD8h              ;   right end after bit n (0: 8)
SLIVL   equ 0FDE8h              ; pixels of a sliver from bit n on
SLIVR   equ 0FDF0h              ;   before bit n (0: all)

        jp SETB0
        jp PORT1

ADR0    macro lab               ; L = row -> HL = screen address in column C
lab:    ld h,ROWPG0
        ld a,(hl)
        add a,c
        inc h
        ld h,(hl)
        ld l,a
        endm

; HL = log + 128 -> DE = 2^log as 8.8, at most 7EFFh
EXPHL   macro
        local big,done
        ld a,h
        cp 4
        jr nc,big
        or E16PG
        ld h,a
        ld e,(hl)
        set 2,h
        ld d,(hl)
        jr done
big:    call EXPBIG
done:
        endm
EXPBIG: or a
        jp m,EXPNEG
        ld de,7EFFh
        ret
EXPNEG: add a,4
        jr nc,EXPZ
        or E16PG+4
        ld h,a
        ld e,(hl)
        ld d,0
        ret
EXPZ:   ld de,0
        ret

; ------------------------------------------------------------ start of a frame: tables of the back buffer
SETB0:  ld a,(BUF)
        or a
        ld bc,WPAGE*256+ROWPG0
        jr z,SB1
        ld bc,WPAGE*256+ROWPG0+102h
SB1:    ld a,c
        ld (RB2+1),a
        ld (RB4+1),a
        ld (RB5+1),a
        ld (RB6+1),a
        ld (RB7+1),a
        ld (RB8+1),a
        ld (RB9+1),a
        ld (RB10+1),a
        ld (RB11+1),a
        ld (RB12+1),a
        ld (RB13+1),a
        ld a,b
        ld (WB2+1),a
        ld (WB3+1),a
        ld (WB4+1),a
        ld (WB7+1),a
        ld (WB5+1),a
        ld (WB6+1),a
        rrca                    ; WPAGE is even: carry = buffer
        ld a,16h                ; address of the attributes / 1024
        jr nc,SB2
        ld a,36h
SB2:    ld (TAT+1),a
        ld (TAT2+1),a
        ld a,(LOD)              ; too slow for all details?
        or a
        ld a,STEEP
        jr nz,SB3
        inc a
SB3:    ld (STEEPV),a
        ld (EDLOD+1),a
        ld hl,FCNT+1            ; number of the frame
        inc (hl)
        jp THSET

; ------------------------------------------------------------ a wall.  DE = log distance, C = direction of its normal, B = texture offset
WALLIN: ld a,c
        rlca
        rlca
        and 3
        add a,low(UQ)
        ld l,a
        ld h,high(UQ)
        ld a,(hl)
        add a,b
        ld (TPUF),a
        ld a,d                  ; at least 4 * 128 + 4
        cp 2
        jr nc,WA3
WA2:    ld de,516
WA3:    jr nz,WA4
        ld a,e
        cp 4
        jr c,WA2
WA4:    ld hl,1280
        or a
        sbc hl,de               ; HL = log scale at the centre + 128
        srl d
        rr e
        ld a,e
        add a,low(EXPU0)
        ld (TPLD),a
        ld a,d
        adc a,high(EXPU0)
        ld (TPLD+1),a
        srl d
        rr e
        ld a,SBASE              ; 368 + FMAX - log / 4
        sub e
        ld (TPSB),a
        srl d
        rr e
        srl e
        ld a,e                  ; log / 16 * 3 / 8
        add a,a
        add a,e
        rrca
        rrca
        rrca
        and 1Fh
        ld (TPLC),a
        ld a,(TPB8)
        ld b,a
        or a
        jp p,WA5
        neg
WA5:    cp 96
        jr c,WA6
        ld a,95
WA6:    ld c,a                  ; C = direction of the wall relative to the view, 0..95
        add a,80h
        ld e,a
        ld d,LSNPG
        ld a,(de)               ; step of the scale per column
        cpl
        scf
        adc a,l
        ld (ELT+1),a
        inc d
        ld a,(de)
        cpl
        adc a,h
        ld (ELT+2),a
        ld a,b
        and 80h
WDIR:   cp 1
        jr z,WD2
        ld (WDIR+1),a           ; other direction than the last wall
        rlca
        ld e,a
        or 0Ch                  ; INC C or DEC C
        ld (MXDIR),a
        ld (MXD1),a
        ld (HDIR),a
        ld (DDIR),a
        ld a,e
        rlca                    ; 8: edges above the horizon fall to the right, 0: those below it
        rlca
        rlca
        ld (EPN1+1),a
        ld (EPF2+1),a
        xor 8
        ld (EPF1+1),a
        ld (EPN2+1),a
WD2:    ld de,(C1)              ; which columns, from the far end to the near end
        ld a,d
        sub e
        inc a
        bit 7,b
        jr nz,WD3
        ld d,a
        ld (WFAR),de            ; and WN
        ld a,e
        jp WD4
WD3:    ld e,d
        ld d,a
        ld (WFAR),de
        ld a,e
        xor 1Fh
WD4:    ld e,a                  ; row in the tables by direction: here and in bank 4
        ld a,c
        and 7
        rrca
        rrca
        rrca
        or e
        ld e,a
        ld a,c
        rrca
        rrca
        rrca
        and 0Fh
        ld d,a
        ld c,a
        add a,a
        add a,c
        add a,FMPG0
        ld c,e
        ld b,a
        ld (TPROW),bc
        ld a,d
        add a,S16PG
        ld d,a
        ld a,(de)               ; scale at the nearer boundary of the farthest column
        add a,l
        ld (ELS+1),a
        set 4,d
        ld a,(de)
        adc a,h
        ld (ELS+2),a
        ld a,(NB)
        inc a
        jp nz,PORTAL

; ------------------------------------------------------------ solid wall
        jp SPECS
WS0:    ld a,(HC)
        neg
        ld l,a
        ld h,0
        ld (TPH),hl
        ld a,h
        ld (TSLN),a
        ld a,(HC)
        call EDGET
        ld b,a
        ld (WST+1),bc           ; slope of the upper edge, its direction
        ld a,(HF)
        dec a
        jp p,WSUP
        inc a
        call EDGEB
WSD:    ld b,a
        ld (WS1+1),bc
        ld bc,(WST+1)
        or b
        jr z,WS3                ; both are level
        call WSHGT
WST:    ld bc,0
        ld a,b
        or a
        ld ix,WS1
        jp nz,MIXTS
WS1:    ld bc,0
        ld a,b
        or a
        ld ix,WS2
        ld e,KWALL
        jp nz,MIXB
        ld l,a
        ld h,a
WS4:    ld a,255
        ld (WSH),a
        jr WS5
WSH:    db 255                  ; (255: another kind of edge)
WS3:    ld l,a
        ld h,a
WS5:    ld (BSLOPE),hl
        ld hl,EBOT+1            ; from the first row below it to its last row
        dec (hl)
        ld hl,TSOLID
        jp SW4

; ------------------------------------------------------------ an opening with other heights
PORTAL: ld hl,0
        ld (FSPEC),hl
        ld a,(HNC)
        ld b,a
        ld a,(HC)
        sub b
        jr z,PORT2              ; ceilings level
        jp m,HIGHER
        ld a,b                  ; wall above the opening: the last row of the texture is at its lower edge
        or a
        jp m,PL2                ; (with a margin, because scales are rounded up)
        rrca
        rrca
        rrca
        and 1Fh
        ld c,a
        ld a,b
        sub c
PL2:    add a,32
        cpl
        ld l,a
        ld h,-4
        ld (TPH),hl
        ld a,40h                ; (its lower edge is never sloped)
        ld (EDLOD+1),a
        ld a,(HNC)
        call EDGEB
        ld a,(STEEPV)
        ld (EDLOD+1),a
        ld a,(HC)
        call EDGET
        jp nz,MIXTL
PL3:    ld hl,EBOT+1
        dec (hl)
        ld hl,TLINTEL
        jp SW4
PORT1:                          ; back from bank 4
PORT2:  ld a,(HNF)
        ld b,a
        ld a,(HF)
        sub b
        jp z,SW6W               ; floors level
        jp p,DROP
        ld a,b                  ; wall below the opening
        dec a
        add a,a
        ld a,40h                ; above the eye: this edge is not sloped, there is no floor to be seen behind it
        jr nc,PS1
        ld a,(STEEPV)
PS1:    ld (EDLOD+1),a
        ld a,b
        call EDGET
        ld (SLROWS),a
        jr z,PS3
        ld b,a                  ; sloped: bank 4 needs the table
        srl a
        ld (SLHALF),a
        ld a,b
        ld e,KSTEP
        call MIXPAR
        ld (SLROWS),a
        ld (SLTAB),hl
        ld a,b
        ld (SLSH),a
PS3:    ld a,(STEEPV)
        ld (EDLOD+1),a
        ld a,(HF)
        call EDGEB
        ld ix,PS4
        ld e,KBRINK
        jp nz,MIXB
PS4:    ld hl,EBOT+1
        dec (hl)
        ld hl,TSTEP
        jp SW4

; ------------------------------------------------------------ edge at height A relative to the eye (0 counts as below)
; -> row * 256 one step before the farthest column, step per column; A = slope in rows per column, Z: level; C = page of its masks
; HL = distance from the horizon at the farthest column (rows * 256), DE = step, A = slope
EDLOG:  ld l,a
        ld h,LHPG
        ld c,(hl)
        set 6,l
        ld b,(hl)
ELT:    ld hl,0
        add hl,bc
        EXPHL
        ld a,d
        cp 3Fh                  ; limited, so that nothing can overflow while the edge is visible
        jr c,ED1
        ld de,3EFFh
ED1:    push de
ELS:    ld hl,0
        add hl,bc
        EXPHL
        ex de,hl
        pop de
        ld a,d
EDLOD:  cp STEEP
        jr c,ED2
        ld a,e
        add a,a                 ; rounded
        ld a,d
        adc a,0
        ret
ED2:    ld b,d                  ; almost level: use the middle of the column
        ld c,e
        srl b
        rr c
        or a
        sbc hl,bc
        jr nc,ED3
        ld hl,0
ED3:    xor a
        ret
EDDOWN  macro var               ; below the horizon
        add a,81h
        add a,h
        ld h,a
        or a
        sbc hl,de
        ld (var),hl
        ld (var+2),de
        endm
EDUP    macro var               ; above it
        ld a,h
        xor 7Fh
        ld h,a
        ld a,l
        cpl
        ld l,a
        add hl,de
        ld (var),hl
        xor a
        sub e
        ld l,a
        sbc a,a
        sub d
        ld h,a
        ld (var+2),hl
        endm
EDGET:  or a                    ; upper edge of a wall piece
        jr z,ET1
        jp p,ET2
        neg
ET1:    call EDLOG
        ld b,a
        neg                     ; the tip is at the far end of each column
        EDDOWN ETOP
EPF1:   ld c,0
        ld a,b
        or a
        ret
ET2:    call EDLOG
        ld b,a
        EDUP ETOP
EPN1:   ld c,0
        ld a,b
        or a
        ret
EDGEB:  or a                    ; lower edge of a wall piece
        jr z,EB1
        jp p,EB2
        neg
EB1:    call EDLOG
        ld b,a
        xor a
        EDDOWN EBOT
EPN2:   ld c,0
        ld a,b
        or a
        ret
EB2:    call EDLOG
        ld b,a
        ld a,h
        sub b
        ld h,a
        EDUP EBOT
EPF2:   ld c,0
        ld a,b
        or a
        ret

; ------------------------------------------------------------ sloped edges: the rows of a table are mixed into the picture
; A = slope, C = direction, E = kind -> HL = table, A = its rows on the screen, B = 0..3: log2 of the rows on the screen for each of its rows
MIXPAR: ld b,0
        cp 9
        jr c,MP1
        inc b
        cp 17
        jr c,MP1
        inc b
        cp 33
        jr c,MP1
        inc b
MP1:    or SLN
        ld l,a
        ld h,EDGPG
        ld a,(hl)
        or c
        or e
        ld l,a
        ld e,(hl)
        set 6,l
        ld d,(hl)
        res 6,l
        set 7,l
        ld a,(hl)
        ex de,hl
        bit 0,b
        jr z,MP2
        add a,a
MP2:    bit 1,b
        ret z
        add a,a
        add a,a
        ret
; upper edge of a wall piece: rows from the edge on.  IX = where to go on
MIXT:   ld (MXEND+1),ix
        exx
        ld hl,(ETOP)
        ld de,(ETOPS)
        exx
        ld e,KTOP
        call MIXPAR
        push hl
        pop ix                  ; the table
        dec a
        ld (MXK4+1),a
        ld a,21h                ; LD HL,nn
        ld (MXCT),a
        xor a
        ld (MXK3+1),a
        ld a,0D9h
        ld (MXFR+2),a
        ld hl,7CD9h             ; EXX / LD A,H / EXX: the rows above the edge stay as they are (they count as black from now on)
        ld (MXFR),hl
        ld hl,MO1+MIXO
        ld c,0
        jr MIXS
MIXS:   ld a,h
        ld (MXP+1),a
        ld a,b                  ; 1, 2, 4 or 8 rows
        add a,a
        add a,a
        add a,a
        add a,l
        ld (MXE+1),a
        ld de,0087h             ; ADD A,A / NOP
        ld h,0FFh               ; whole rows of the table
        dec b
        jp m,MXS1
        ld e,d                  ; NOP / NOP
        ld h,0FEh
        jr z,MXS1
        ld e,0Fh                ; RRCA / NOP
        ld h,0FCh
        dec b
        jr z,MXS1
        ld d,e                  ; RRCA / RRCA
        ld h,0F8h
MXS1:   ld (MXSH),de
        ld a,h
        ld (MXK2+1),a
        ld (MXK5+1),a
        cpl
        and c                   ; lower edges: rounded up
        ld (MXK1+1),a
        ld bc,(WFAR)            ; C = column, B = number
        ld a,(MXK4+1)           ; rows of the table - 1
        ld hl,WSH
        cp (hl)
        ld hl,(FSPEC)           ; a column that stays open gets nothing
        jr c,MXS0
        set 7,l
MXS0:
        ld a,h
        or l
        jp p,MX1
        bit 7,h
        jr z,MXS2
        dec b
MXS2:   bit 7,l
        jr z,MXS3
        dec b
        exx
        add hl,de
        ld a,h
        exx
        sub 64
        cp 129
        jp nc,MXEND
MXD1:   inc c
MXS3:   ld a,b
        or a
        jp z,MXEND
; the columns.  First the usual case: the whole table is inside the window; everything else at MXSL
MX1:    exx
        add hl,de
        ld a,h
        exx
MXK1:   add a,0
MXK2:   and 0FFh
MXK3:   sub 0
        ld e,a                  ; E = first row of the table
        ld l,c
        ld h,FPAGE
MXK4:   add a,0
        jr c,MXSL
        or 7
        cp (hl)
MXJN:   jp nc,MXSL              ; (JP: thin lintels)
        set 5,l
        ld d,a                  ; D = last row of its last cell
MXFR:   ld a,e
        nop
        nop
        cp (hl)
        jp c,MXSL
        ld e,a                  ; E = first row that is drawn
        push ix                 ; the table
MXPA:   ld l,a
        ADR0 RB2
        push hl                 ; address of the first row
MXCT:   ld hl,MXFOOT            ; (JP: sloped foot of a wall)
        ld a,d
        sub e
        rrca
        rrca
        rrca
        and 1Fh
        ld h,a
        ld l,32
        push hl                 ; number of cells - 1
        ld a,e
MXC2:   and 7
MXE:    add a,0
        ld l,a
        ld h,MIXPG
        ld l,(hl)
MXP:    ld h,0
        push hl                 ; entry into the loop
        ld hl,H_MIX
        push hl
MXDIR:  inc c
        djnz MX1
MXEND:  jp 0
MXSL:   exx
        ld a,h
        exx
        cp 64
        jr c,MXL
        cp 193
        jr c,MXS5
MXL:    ld b,1                  ; the edge leaves the view: last column
MXS5:   cp e
        jr nc,MXS6
        ld e,0                  ; (the table begins above the picture)
MXS6:   ld l,c
        ld a,(hl)
        and 0F8h
        ld d,a                  ; D = end of the window
        ld a,(MXK4+1)
        add a,e
        jr c,MX3
        or 7
        inc a
        jr z,MX3
        cp d
        jr nc,MX3
        ld d,a                  ; D = end of the last cell
MX3:    set 5,l
        ld a,(hl)
        cp e
        jr z,MXS8
        jp nc,MXS9              ; the window begins inside the table
MXS8:   ld a,(MXFR)
        cp 7Bh
        ld a,e
        jp z,MXS9
        exx
        ld a,h
        exx
        jp MXS9
MXROWS: ld a,0
        ret
MXLR2:  ld a,0D2h               ; JP NC
        ld (MXJN),a
        jp PL3

; ------------------------------------------------------------ the ceiling behind is higher: only the rest of our cells becomes black
HIGHER: ld a,(HC)
        ld b,a
        ld a,40h                ; (this edge is never sloped)
        ld (EDLOD+1),a
        ld a,b
        call EDGET
        ld a,(STEEPV)
        ld (EDLOD+1),a
        exx
        ld hl,(ETOP)
        ld de,(ETOPS)
        exx
        ld bc,(WFAR)            ; C = column, B = number
HI2:    exx
        add hl,de
        ld a,h
        exx
        cp 64
        jp c,PORT2              ; the edge has left the view
        cp 193
        jp nc,HIOUT
HI3:    ld e,a                  ; E = row
        ld h,FPAGE
        ld l,c
        ld a,(hl)
        and 0F8h
        jr z,HIN                ; closed
        ld d,a                  ; D = end of the window
        set 5,l
        ld a,(hl)
        cp e
        jr nc,HIN               ; above the window
        ld a,e
        cp d
        jr c,HI4
        ld e,d                  ; it hides the whole window
        jr HI5
HI4:    dec a
        and 7
        add a,BLKT+1            ; black rows in the cell of the edge (1..8)
        ld l,a
        ld h,ENTPG
        ld a,(hl)
        ld iyl,a
        ld a,e
        dec a
        and 0F8h
        ld l,a
        ld e,a
        ADR0 RB4
        push hl
        ld a,iyl
        ld l,a
        ld h,high(H_BLK1)
        push hl
        ld h,FPAGE
        ld l,c
        set 5,l
HI5:    ld a,e                  ; the window begins with this cell
        cp (hl)
        jr z,HIN                ; (as before)
        ld (hl),a
        res 5,l
        cp d
        jr z,HICLS
        set 0,(hl)              ; something nearer covers a part of this column
WB2:    ld h,WPAGE
HI6:    ld a,(hl)
        cp e
        jr nc,HIN               ; black already
        ld (hl),e
HI8:    ld d,a                  ; D = first row
        ld l,a
        ld a,e
        dec a
        xor d
        and 0F8h
        jr nz,HI7
        ADR0 RB5
        push hl
        ld a,e
        sub d
        add a,BLKT
        ld l,a
        ld h,ENTPG
        ld l,(hl)
        ld h,high(H_BLK1)
        push hl
HIN:
HDIR:   inc c
        djnz HI2
        jp PORT2
HI7:    ld a,e
        sub d
        ld h,a
        ld l,0
        push hl
        ld l,d
        ADR0 RB6
        push hl
        ld hl,H_BLK
        push hl
        jr HIN
HIOUT:  exx                     ; everything we see is below our ceiling: stays so
        ld hl,0FF00h
        ld d,l
        ld e,l
        exx
        ld a,255
        jp HI3
HICLS:  ld (hl),1               ; it hides everything
        ld a,(WB2+1)
        ld h,a
        set 5,l
        ld (hl),d
        set 6,l
        ld (hl),80h
        ld l,c
        ld a,(hl)               ; it is black only down to the end of the window: something nearer covers the rest
        ld (hl),e
        cp e
        jr c,HI8
        jr HIN

; ------------------------------------------------------------ the floor behind is lower: black line at the brink, then our floor
DROP:   ld a,(HF)
        call EDGEB
        ld hl,0C301h            ; JP DRLEV (level edge)
        ld de,0FE03h            ; AND 0FEh;  ADD A,3
        jr z,DR1
        ld ix,DR0
        ld e,KBRINK
        jp MIXB
DR0:    call MXROWS             ; rows of its table
        ld l,a
        ld h,0DAh               ; JP C: never
        srl a
        neg
        add a,4
        ld e,a
        ld d,0FFh
DR1:    ld a,h
        ld (DRLV),a
        ld a,l
        ld (DRM+1),a
        ld a,d
        ld (DREV+1),a
        ld a,e
        ld (DRH+1),a
        exx
        ld hl,(EBOT)
        ld de,(EBOTS)
        exx
        ld bc,(WFAR)
DR2:    exx
        add hl,de
        ld a,h
        exx
        cp 193
        jp nc,DROUT
        cp 64
        jp c,DRTOP
DR3:
DREV:   and 0FEh
        ld e,a                  ; E = row
        ld h,FPAGE
        ld l,c
        ld a,(hl)
        and 0F8h
        jp z,DRN                ; closed
        ld d,a                  ; D = end of the window
        set 5,l
        cp e
        jp c,DRLOW              ; the edge lies below it
        ld a,e
        add a,7
        and 0F8h
        cp (hl)
        jp z,DRALL
        jp c,DRALL
        ld d,a                  ; D = end of the edge's cell
        ld a,b
        ld (DRB+1),a
        or a
DRLV:   jp DRLEV
DR4:    ld a,e
DRH:    add a,3
        and 0F8h
        jp m,DRH2
        ld a,80h                ; (there is no floor above the horizon)
DRH2:   ld h,FPAGE
        ld l,c
        set 5,l
        cp (hl)
        jr nc,DR5
        ld a,(hl)
DR5:    cp d
        jr c,DR6
        ld a,d
DR6:    ld e,a                  ; E = first cell in the colour of our floor
        res 5,l
        bit 1,(hl)
        jp nz,DRSH
DR7:    ld a,d
        sub e
        rrca
        rrca
        rrca
        or d
        ld h,a                  ; known after this frame: its end and the cells above it that have the colour of our floor
        ld (DRV+1),a
        push hl
        ld a,c
        or CB
        ld l,a
WB3:    ld h,WPAGE
        push hl
        ld hl,H_SETH
        push hl
        ld l,a
WB4:    ld h,WPAGE
        ld a,(hl)
        ld h,a                  ; -> B = end, A = first of the cells that had this colour
        and 7
        add a,a
        add a,a
        add a,a
        ld l,a
        ld a,h
        and 0F8h
        ld b,a
        sub l
        ld (DRFO+1),a
        cp d
        jr c,DR8
        ld a,d
DR8:    sub e
        jr c,DR12
        jr z,DR12
        rrca                    ; more cells need it, but something behind it is seen there, too
        rrca
        rrca
        ld h,a
        push hl
        ld a,e
        sub 64
        ld l,a
TAT2:   ld h,16h
        add hl,hl
        add hl,hl
        ld a,l
        or c
        ld l,a
        push hl
        ld hl,H_GRN
        push hl
DR12:   ld a,b                  ; new floor below the edge
        sub d
        jr c,DR9
        jr z,DR9
        rrca
        rrca
        rrca
        ld h,a
        ld l,55h
        push hl
        ld l,d
        ADR0 RB8
        push hl
        ld hl,H_FLR
        push hl
DR9:    ld a,c
        or AI
        ld l,a
WB7:    ld h,WPAGE
        ld a,(hl)
        or a                    ; the colour of the cells above it stays valid (0: a lintel hangs in this column, 80h and more: limited already)
        jr z,DR10
        set 3,(hl)              ; and what is behind it must not colour the cells that they share
        add a,a
        jr c,DR10
        set 7,(hl)
        res 5,l
DRFO:   ld (hl),0
        set 5,l
DR10:   res 6,l
DRV:    ld (hl),0
        ld h,FPAGE              ; the window ends there
        res 5,l
        ld b,1
        ld a,e
        cp d
        jr z,DR11
        ld b,3                  ; and its last cells are ours
DR11:   ld a,d
        set 5,l
        cp (hl)
        res 5,l
        jr z,DRCLS
        or b
        ld (hl),a
DRB:    ld b,0
DRN:
DDIR:   inc c
        dec b
        jp nz,DR2
        jp SW6W
DRSH:   ld a,(WB4+1)            ; the last cells of the window belong to something nearer: they still do
        ld h,a
        set 5,l
        ld a,(hl)
        ld h,a
        and 7
        add a,a
        add a,a
        add a,a
        ld l,a
        ld a,h
        and 0F8h
        sub l
        cp e
        jp nc,DR7
        ld e,a
        jp DR7
DRLEV:  ld a,e
        sub 2
        ld l,a
        ld b,a
        ADR0 RB7
        push hl
        ld a,b
        and 6
        add a,low(BRKT)
        ld l,a
        ld h,high(BRKT)
        ld a,(hl)
        inc l
        ld h,(hl)
        ld l,a
        push hl
        ld hl,H_BRK
        push hl
        jp DR4
DRALL:  ld d,(hl)               ; nothing but floor in this window
        ld e,d
        ld a,b
        ld (DRB+1),a
        jp DR7
DRLOW:  ld a,e
DRM:    sub 1
        jr c,DRL2
        cp d
        jr nc,DRN
DRL2:   ld a,b
        ld (DRB+1),a
        jp DR4
DROUT:  ld b,1                  ; the edge leaves the view: last column
        jp DR3
DRTOP:  exx                     ; everything we see is floor: stays so
        ld hl,4000h
        ld d,l
        ld e,l
        exx
        ld a,64
        jp DR3
DRCLS:  ld (hl),1
        ld a,(WB4+1)
        ld h,a
        ld (hl),d
        ld a,l
        or AI
        ld l,a
        ld (hl),80h
        jr DRB

; ------------------------------------------------------------ ends of a solid wall that lie inside a byte column
; -> FSPEC, NSPEC, FMASK, NMASK
SPECS:  ld hl,0
        ld (FSPEC),hl
        ld a,(WTEX)
        and 78h
        jp z,WS0                ; no lines at its ends
        ld e,a                  ; E: bit 3 corner, 4 silhouette on the left, 5 and 6 on the right
        ld hl,(XL)              ; L = left, H = right end
        ld bc,8                 ; B = first pixel in its column, C = last one + 1
        ld a,(WX1)
        cp l
        jr nc,SP1               ; cut off by the window: no real end
        ld a,l
        and 7
        ld b,a
        ld a,l
        rrca
        rrca
        rrca
        and 1Fh
        ld l,a
        ld a,(C1)
        cp l
        jr z,SP2
        ld b,0                  ; (that column is closed)
SP1:    ld a,e
        and 60h
        ld e,a
SP2:    ld a,(WX2)
        cp h
        jr z,SP3
        ld a,h
        dec a
        ld l,a
        and 7
        inc a
        ld c,a
        ld a,l
        rrca
        rrca
        rrca
        and 1Fh
        ld l,a
        ld a,(C2)
        cp l
        jr z,SP4
        ld c,8
SP3:    ld a,e
        and 18h
        ld e,a
SP4:    ld a,e
        or a
        jp z,WS0
        ld hl,(C1)
        ld a,l
        cp h
        jr z,SPONE
        ld a,e                  ; two columns: first the left one
        ld (SPE+1),a
        ld a,c
        ld (SPC+1),a
        ld c,8
        ld a,e
        and 18h
        ld e,a
        ld hl,FSPEC             ; is it the far end or the near end?
        ld a,(TPB8)
        rla
        jr nc,SP5
        inc l
SP5:    call PARTC
SPE:    ld a,0
        and 60h
        jp z,WS0
        ld e,a
SPC:    ld bc,0                 ; (B = 0)
        ld hl,NSPEC
        ld a,(TPB8)
        rla
        jr nc,SP6
        dec l
SP6:    call PARTC
        jp WS0
SPONE:  ld hl,FSPEC             ; one single column: both ends together
        call PARTC
        jp WS0
; B = first pixel, C = last pixel + 1, E = kinds of the ends -> (HL) = 0: draw it normally, 1: with a line, 80h: leave it open, 81h: but black out
; our part;  (HL+2) = pixels to keep
PARTC:  ld a,e
        or a
        ret z
        push hl
        ld a,c
        sub b
        cp 4
        jp c,PC4
        ld d,255
        ld h,high(KEEPL)
        ld a,e
        and 18h
        jr z,PC1
        add a,low(KEEPL)-8
        add a,b
        ld l,a
        ld d,(hl)
PC1:    ld a,e
        and 60h
        jp z,PC2
        rrca
        rrca
        add a,low(KEEPR)-8
        ld l,a
        ld a,c
        and 7
        add a,l
        ld l,a
        ld a,(hl)
        and d
        ld d,a
        jp PC2

        include "things.asm"
WEND:
; ------------------------------------------------------------ in another gap: lower edges
        org 0DCE0h
; lower edge of a wall piece or a floor, E = kind: the table ends at the edge
MIXB:   ld (MXEND+1),ix
        ld ixl,e
        exx
        ld hl,(EBOT)
        ld de,(EBOTS)
        exx
        call MIXPAR
        ld (MXROWS+1),a
        ld (MXK3+1),a
        ld c,a
        dec a
        ld (MXK4+1),a
        ld a,ixl
        push hl
        pop ix
        ld hl,007Bh             ; LD A,E / NOP / NOP
        ld (MXFR),hl
        cp KBRINK
        ld a,h
        ld (MXFR+2),a
        jr nz,MB1
        ld a,21h                ; LD HL,nn
        ld (MXCT),a
        ld hl,MF1+MIXF
        inc b
        dec b
        jr z,MB4
; a sloped foot of a wall (steep brinks are drawn in the same way).  Next to the middle of the slope the cells change from its colour to that of the
; floor; above that row the floor stays black, below it the wall does
MB1:    ld a,0C3h               ; JP
        ld (MXCT),a
        ld a,c                  ; that row: end of the wall + 4 - half of the rows, rounded down to a cell
        srl a
        cp 54                   ; (no more than 7 cells below it)
        jr c,MB2
        ld a,53
MB2:    cpl
        add a,5
        ld (MXFK+1),a
        ld a,b
        or a
        ld a,low(MW1)+2
        jr z,MB3
        ld a,low(MW2)+2
MB3:    ld (MXFW+1),a
        ld hl,H_POP4
        ld a,b
        sub 2
        jr c,MB5
        jr z,MB6
        ld hl,H_POP8
MB6:    ld (MXPP+1),hl          ; four or eight rows for each row of the table: two more commands around the columns
        ld hl,H_POP2
        push hl
        ld hl,(MXEND+1)
        ld (MXPE+1),hl
        ld hl,MXPP
        ld (MXEND+1),hl
MB5:    ld hl,MF1+MIXK          ; (MK1 and MK2 are in that page, too)
MB4:    ld c,0FFh
        jp MIXS
MXPP:   ld hl,0
        push hl
MXPE:   jp 0
GE_DCE0:
        org 0F5C0h
; its cells.  D = last row of the last cell, E = first row that is drawn
MXFOOT: exx
        ld a,h
        exx
        cp 193
        jr nc,MXF3              ; it ends below the view: the colours do not change here
MXFK:   add a,0
        and 0F8h
        or 80h                  ; (nor above the horizon)
        cp e
        jr nc,MXF2
        ld a,e                  ; the window begins below that row
MXF2:   ld h,a
        ld a,d
        inc a
        sub h
        jr c,MXF3
        rrca
        rrca
        rrca
        ld l,a                  ; cells below it
        ld a,h
        add a,7
        sub e
        rrca
        rrca
        rrca
        and 1Fh
        ld h,a                  ; cells above it
        push hl
        ld a,e
        jp nz,MXC2
MXFW:   ld l,0
        jp MXP
MXF3:   ld a,d
        inc a
        jr MXF2
GE_F5C0:
; ------------------------------------------------------------ in a gap between the tables: diagonal walls
        org 0F6E0h
WS2:    ld a,(MXFK+1)
        inc a
        ld (SLPK),a
        ld a,(MXK4+1)           ; rows of the table: too many for the farthest column?
        ld hl,WSH
        cp (hl)
        ccf
        ld hl,1
        rl h
        jp WS4
GE_F6E0:
        org 0F780h
; ------------------------------------------------------------ a wall that is not parallel to an axis
; BC = log distance of its first vertex, DE = angle between that vertex and the normal, carry: negative
WALLDG: ld a,0
        jr nc,WG2
        ld a,4                  ; second half of the offset table: negative values
WG2:    ld (WGS+1),a
        push de
        ld hl,1024              ; offset along the wall: sine instead of cosine
        or a
        sbc hl,de
        jr nc,WG3
        ld hl,0
WG3:    ex de,hl
        call LCOSDE
        ld a,c
        sub l
        ld l,a
        ld a,b
        sbc a,h
        ld h,a
        sra h
        rr l
        ld de,192
        add hl,de               ; at least -192
        bit 7,h
        jr z,WG4
        ld hl,0
WG4:    ld de,EXPU0-192
        add hl,de
        ld a,h
WGS:    add a,0
        ld h,a
        ld (TPUL),hl            ; bank 4 looks it up
        pop de
        call LCOSDE
        ld a,c
        sub l
        ld e,a
        ld a,b
        sbc a,h
        ld d,a
        jp m,WA2                ; (vertex almost at the eye)
        cp 2
        jp c,WA2
        jp WA3
; DE = angle 0..1024 -> HL = -log2(cos)
LCOSDE: ld a,d
        cp 4
        jr c,LC1
        ld de,1023
LC1:    srl d
        rr e
        ld a,d
        or LCOSPG
        ld d,a
        ld a,(de)
        ld l,a
        set 1,d
        ld a,(de)
        ld h,a
        ret
WSHGT:  ld hl,(EBOT)            ; height of the wall in its farthest column: slopes that are higher are left out there
        ld de,(EBOTS)
        add hl,de
        ld b,h
        ld hl,(ETOP)
        ld de,(ETOPS)
        add hl,de
        ld a,b
        sub h
        ld (WSH),a
        ret
GE_F780:
; ------------------------------------------------------------ sloped upper edge of a wall above an opening: nothing may be drawn below the lower
; edge of that wall, so the loop asks for it in each column
        org 0FC00h
MXLIN:  exx
        add iy,bc
        ld a,iyh
        sub 2
        and 0FEh                ; end of its texture
        dec a
        cp h
        exx
        jr nc,MXLI1
        cp 61
        jp c,MXWR               ; the lower edge has run past row 255
        xor a                   ; it is not there
MXLI1:  or 7
        cp d
        jr nc,MXLI2
        inc a
        ld d,a                  ; D = end of the last cell
MXLI2:  set 5,l
        ld a,(hl)
        jp MX3+3
MXLRET: ld hl,0EDCBh            ; SET 5,L
        ld (MX3),hl
        ld a,7Eh                ; LD A,(HL)
        ld (MX3+2),a
        jp MXLR2
GE_FC00:
        org 0FBE2h
MIXTS:  cp 9                    ; upper edge of a solid wall: up to 8 rows per column are drawn by bank 4.  A = B = slope
        jp nc,MIXT
        add a,c
        ld (TSLN),a
        ld a,(WSH)
        cp b
        jr nc,MT1
        ld hl,FSPEC
        set 6,(hl)              ; its far end is lower than the slope: not in that column
MT1:    jp (ix)
GE_FBE2:
        org 0FD00h
MIXTL:  ld b,a
        ld iy,(EBOT)
        exx
        ld bc,(EBOTS)
        exx
        ld h,low(MXLIN)         ; JP MXLIN
        ld l,0C3h
        ld (MX3),hl
        ld a,high(MXLIN)
        ld (MX3+2),a
        ld a,l
        ld (MXJN),a             ; JP: every column needs the long way
        ld a,b
        ld ix,MXLRET
        jp MIXT
; (end of the slope loop's long way)
MXS9:   cp d
        jp nc,MXDIR             ; nothing to be seen
        dec d
        ld h,a
        sub e
MXK5:   and 0FFh
MXSH:   add a,a                 ; rows of the table that are cut off
        nop
        ld e,h
        push ix
        pop hl
        add a,l
        ld l,a
        jr nc,MXS7
        inc h
MXS7:   push hl
        ld a,e
        jp MXPA
GE_FD00:
        org 0FF00h
WSUP:   ld hl,0F900h            ; its floor is above the eye: something nearer hides the lower edge, so the wall fills its window
        ld (EBOT),hl
        ld h,l
        ld (EBOTS),hl
        xor a
        jp WSD
PC4:    ld h,high(SLIVL)
        ld a,b
        add a,low(SLIVL)
        ld l,a
        ld d,(hl)
        ld a,c
        and 7
        add a,low(SLIVR)
        ld l,a
        ld a,(hl)
        and d
        cpl
        ld d,a
        pop hl
        ld (hl),80h
        ld a,e
PCLOD:  and 50h                 ; a silhouette?  (AND 0: no time for that)
        jr z,PC3
        inc (hl)
        jr PC3
PC2:    pop hl
        ld a,d
        inc a
        ret z                   ; (a complete column)
        ld (hl),1
PC3:    inc l
        inc l
        ld (hl),d
        ret
MXWR:   exx
        ld iy,0F800h            ; it stays there
        ld bc,0
        exx
        jp MXLI2
GE_FF00:
        include "boxes.asm"
