; Bank 4: texture columns of one wall piece, from its far end to its near end.  Mirrors solid(), lintel() and riser() of tools/engine/ref.py.
; SP is the end of the display list.
; Main set: C = column, B = first row, DE -> log scale of the column (next two pages: position along the wall), IYL = columns left.
; Alternate set: HL = upper edge (row * 256), DE = its step;  IX = last row of the piece * 256, BC = its step.
FMPG    equ 0C0h                ; 3 pages for 8 directions: log scale - FMAX, position along the wall lo, hi
SI8PG   equ 0ECh                ; log scale -> scale index + 18
SIPG    equ 0EDh                ; by scale index + 18: page of the scaler; next pages: first log scale that needs the next one; 0C0h + mip * 8
ROWPG4  equ 0EDh                ; by row (40h..BFh): screen address low, next page: high; two pages further: other buffer
CMPG    equ 0EDh                ; C0h: AND mask by mip * 8 + level, E0h: offset
LEVPG   equ 0F1h                ; scale index + 18 + level constant -> level;  small tables, see banks.py:
TINK    equ 80h                 ;   by texture: ink
TPAGE   equ 88h                 ;     page of its slice addresses, or (below 80h) of its pairs of bytes: a material that changes only across the wall
TBLK    equ 90h                 ;   handlers for 1..8 black rows
TOFS    equ 98h                 ;   by texture: offset of its slice addresses in their page
TSHD    equ 0A0h                ;     half the offset of a pair with its mean brightness (page SHADEP)
TSTB    equ 0B0h                ;   lower end of a step by its last row & 7
FAND    equ 0B8h                ;   materials with pairs, by level: bits of the position
FOR     equ 0C0h                ;     offset
TMIX    equ 0C8h                ;   loops for sloped edges: entry by row of the cell, 4 * 8
PTRPG   equ 0F2h                ; slice addresses: low page, high page
ENDPG   equ 0F4h                ; by last row of a wall (40h..BFh): value for CB; next pages: lower end of the column; exit row / 2
GONE    equ 0F800h              ; a lower edge that has left the view

; ------------------------------------------------------------ building blocks
ADR     macro lab               ; L = row -> HL = screen address in column C
lab:    ld h,ROWPG4
        ld a,(hl)
        add a,c
        inc h
        ld h,(hl)
        ld l,a
        endm
GSTEPM  macro rim               ; next column: step both edges.  An edge that has left the view stays outside
        local a1,b1
        exx
        add hl,de
        add ix,bc
        ld a,h
        sub 64
        cp 129
        jr c,a1
        cp 192                  ; above or below the view?
        ld de,0
        ld hl,0FF00h
        jr c,a1
        ld h,40h
        if rim
        call SGOUT
        endif
a1:     ld a,ixh
        sub 63
        cp 129
        jr c,b1
        cp 192
        ld bc,0
        ld ix,GONE
        jr c,b1
        ld ix,3F00h
b1:     exx
        endm
FIRSTM  macro                   ; A = value of CB -> H = end of the cells in the colour of the floor, A = the first one of them
        ld h,a
        and 7
        add a,a
        add a,a
        add a,a
        ld l,a
        ld a,h
        and 0F8h
        ld h,a
        sub l
        endm
STRIP   macro lab1,lab2         ; black rows A .. B-1 (A < B)
        local long,done
        ld iyh,a
        ld l,a
        ld a,b
        dec a
        xor l
        and 0F8h
        jr nz,long
        ADR lab1                ; inside one cell
        push hl
        ld a,b
        sub iyh
        add a,TBLK-1
        ld l,a
        ld h,LEVPG
        ld l,(hl)
        ld h,high(H_BLK1)
        push hl
        jr done
long:   ld a,b
        sub iyh
        ld h,a
        ld l,0
        push hl
        ld a,iyh
        ld l,a
        ADR lab2
        push hl
        ld hl,H_BLK
        push hl
done:
        endm
FLOORM  macro lab               ; floor from row B to row A (multiples of 8)
        sub b
        rrca
        rrca
        rrca
        ld h,a
        ld l,55h
        push hl
        ld l,b
        ADR lab
        push hl
        ld hl,H_FLR
        push hl
        endm
ATTRM   macro lab               ; our attribute for the cells from row B to row A (multiples of 8)
        sub b
        rrca
        rrca
        ld l,a                  ; 2 * cells
        ld a,low(ATTRE+1)
        sub l
        ld l,a
        ld h,high(ATTRE)
        push hl
        ld a,(SINK+1)
        ld h,a
        push hl
        ld a,b
        sub 64
        ld l,a
lab:    ld h,16h
        add hl,hl
        add hl,hl
        ld a,l
        or c
        ld l,a
        push hl
        ld hl,H_ATTR
        push hl
        endm

        jp FRAME4
        jp CSOLID
        jp CLINT
        jp CSTEP
; a column whose lower edge is sloped: the texture ends where the cells begin that have the colour of the floor, next to the middle of the slope
MSLP:   ld h,FPAGE
        ld l,c
        ld a,ixh                ; last row of the wall
        cp (hl)
        jp nc,SCUT              ; the window ends first
MSK:    add a,0
MSM:    and 0F8h
        jp p,MIDRET+3           ; (that is above the horizon: the usual end)
        cp 192
        jp nc,MIDRET+3          ; (or at the end of the view)
        ld (hl),1
        ld b,a
        sra a
        ld l,a
        ld a,(SPG2+1)
        ld h,a
        ld l,(hl)
        push hl                 ; exit
        ld hl,H_L0
        push hl
        ld a,ixh
        or 7
        inc a
        ld l,a                  ; end of its last cell
        sub b
        rrca
        rrca
        rrca
        or l
        ld b,a
        jp MSL9
        ds ENDPG*256+40h-$      ; (table)
        ds 80h
        ds ENDPG*256+0C0h-$     ; (table)
; ------------------------------------------------------------ start of a frame
FRAME4: ld a,(BUF)
        or a
        ld bc,16h*256+ROWPG4    ; 5800h / 4
        ld d,WPAGE
        jr z,F41
        ld bc,36h*256+ROWPG4+2  ; D800h / 4
        inc d
F41:    ld a,c
        ld (RA1+1),a
        ld (RA2+1),a
        ld (RA3+1),a
        ld (RA4+1),a
        ld (RA5+1),a
        ld (RA6+1),a
        ld (RA7+1),a
        ld (RA12+1),a
        ld (RA13+1),a
        ld (RA14+1),a
        ld (RA15+1),a
        ld (RA16+1),a
        ld (RA17+1),a
        ld (RA18+1),a
        ld (RA19+1),a
        ld a,d
        ld (WA1+1),a
        ld (WA2+1),a
        ld (WA3+1),a
        ld (WA4+1),a
        ld (WA5+1),a
        ld (WA6+1),a
        ld (WA7+1),a
        ld (WA8+1),a
        ld (WA9+1),a
        ld (WA10+1),a
        ld (WA11+1),a
        ld (WA12+1),a
        ld (WA17+1),a
        ld (WA18+1),a
        ld (WA19+1),a
        ld (WA20+1),a
        ld a,b
        ld (AT2+1),a
        ld (AT3+1),a
        ld (AT4+1),a
        jp SW6
        ds ENDPG*256+1C0h-$     ; (table)
; ------------------------------------------------------------ set-up of a wall piece
CSET:   ld a,(TPSB)
        ld (SSB1+1),a
        ld (SSB2+1),a
        ld a,(TPLC)
        ld (SLC+1),a
        ld (SLCF+1),a
        ld hl,(TPLD)
        ld a,l
        ld (SLD1+1),a
        ld a,h
        ld (SLD2+1),a
        ld a,(TPUF)
        ld (SUF+1),a
        ld a,(WTEX)
        and 87h
CTEX:   cp 0FFh
        jp nz,CSTEX             ; other texture than the last piece, or a diagonal wall
CS1:    ld a,(TPLIT)            ; bright or dim by its direction
SIB:    or 0
        ld (SINK+1),a
        ld a,3Ch                ; INC A: there is light on the upper edge
        ld (SRIM),a
        ld a,(HF)               ; 1, or 0: the floor is above the eye, so the column ends in the upper half of the scaler
        dec a
        rlca
        and 1
CFLAT:  jp CS3                  ; (CFL2 for materials with rows)
CS2:    ld a,(TPB8)
        and 80h
CDIR:   cp 1
        jp nz,CSDIR             ; other direction than the last piece
CS4:    ld de,(TPROW)
        ld bc,(WFAR)            ; and WN
        ld iyl,b
        xor a                   ; the first column looks up its scaler
        ld (STHR+1),a
        exx
        ld hl,(ETOP)
        ld de,(ETOPS)
        ld ix,(EBOT)
        ld bc,(EBOTS)
        exx
        ret
CS3:    add a,high(FLATSC)
        ld (SPG2+1),a
        jr CS2
        ds ENDPG*256+2C0h-$     ; (table)
CSTEX:  ld c,a
        rla
        jr nc,CT1
        ld hl,(TPUL)            ; diagonal wall
        ld a,(hl)
        ld (SUF+1),a
CT1:    ld a,c
        and 7
        ld (CTEX+1),a
        or TINK
        ld l,a
        ld h,LEVPG
        ld a,(hl)
        ld (SIB+1),a
        set 3,l
        ld a,(hl)               ; page of its slices or pairs
        or a
        jp m,CTROWS
        call SFLAT              ; only pairs of bytes
        ld hl,SNFLAT
        ld (SNCLS+1),hl
        ld a,high(FLATSC)
        ld (SPG1+1),a
        ld a,255
        ld (SCMF+1),a
        ld hl,CS3
        ld (CFLAT+1),hl
        jp CS1
CTROWS: ld (SPTP+1),a
        ld a,l
        add a,TOFS-TPAGE
        ld l,a
        ld a,(hl)
        ld (STH+1),a
        ld hl,(TPH)
        ld a,l
        ld (SHH+1),a
        ld a,h
        ld (SHK+1),a
        call SROWS
        ld hl,CFL2
        ld (CFLAT+1),hl
        ld a,255                ; (the height of the wall may be another one: always look at this again)
        ld (CTEX+1),a
        jp CS1
CFL2:   or a
        jr z,CFL3
        ld a,3Ch
CFL3:   ld (SNINC),a
        jp CS2
SFLAT:  ld h,a                  ; ADD A,A / LD L,A / LD H,page / JR SPUSH
        ld l,26h
        ld (SPT+2),hl
        ld hl,6F87h
        ld (SPT),hl
        ld hl,0418h
        ld (SPT+4),hl
        ret
SROWS:  ld hl,266Fh             ; LD L,A / LD H,page / LD A,(HL) / INC H / LD H,(HL)
        ld (SPT),hl
SPTP:   ld a,PTRPG
        ld l,a
        ld h,7Eh
        ld (SPT+2),hl
        ld hl,6624h
        ld (SPT+4),hl
        ld hl,SNTEX
        ld (SNCLS+1),hl
        ld a,255
        ld (SCMB+1),a
        ret

; ------------------------------------------------------------ solid wall
CSOLID: call CSET
        ld hl,(HC)              ; L = ceiling, H = floor: on both sides of the eye?
        ld a,l
        dec a
        cpl
        and h
        rla
        ld a,0DAh               ; JP C: only touched columns take the general way
        jr c,CO0
        ld a,0C3h               ; JP: all columns
CO0:    ld (SV),a
        ld hl,FPAGE*256+26h     ; LD H,FPAGE / LD L,C: the usual end of a column
        ld (MIDRET),hl
        ld a,69h
        ld (MIDRET+2),a
        ld hl,MIDRET+2
        ld (KPX+1),hl
        ld hl,(BSLOPE)          ; is the lower edge sloped, but not in the farthest column?
        dec l
        jr nz,CO1
        ld a,(SLPK)
        ld (MSK+1),a
        ld (SLK+1),a
        ld a,0F8h
        ld (MSM+1),a
        dec h
        call nz,CSLB
        jr nz,CO2
CO1:    ld a,69h                ; LD L,C / SET 5,L
        ld hl,0EDCBh
        call CSLA
CO2:    call TSLSET             ; is the upper edge sloped?
        ld a,(FSPEC)
        ld hl,BSLOPE+1
        or (hl)
        jr nz,COFAR
COMID:  ld a,(BSLOPE)
        or a
        jr z,CO3
        call CSLB
        ld (MIDRET),a           ; JP MSLP
        ld hl,MSLP
        ld (MIDRET+1),hl
        ld (KPX+1),hl
CO3:    ld a,(NSPEC)
        or a
        jr nz,CONEAR
        jp SLOOP
COFAR:  ld hl,COF2              ; the farthest column is special
        ld (SDONE+1),hl
        ld iyl,1
        ld a,(FSPEC)
        and 0BFh
        jp z,SLOOP              ; (its lower end is level)
        jp m,SKIPF
        ld a,(FMASK)
        jp KCOL
CORST:  ld a,STPN-STPK-2
        ld (STPK+1),a
        ld hl,SW6W
        ld (SDONE+1),hl
        ld hl,26E5h             ; PUSH HL / LD H,FPAGE
        ld (SPUSH),hl
        ld a,FPAGE
        ld (SPUSH+2),a
        ret
COEND:  call CORST
        call KEND
        jp SW6W
COF2:   call CORT               ; back to the texture
        call KEND
        ld a,(WN)
        dec a
        jp z,SW6W
        ld iyl,a
        jp COMID
CONEAR: ld hl,CON2              ; the nearest column is special
        ld (SDONE+1),hl
        dec iyl
        jp nz,SLOOP
CON2:   ld hl,COEND
        ld (SDONE+1),hl
        ld iyl,1
        ld a,(NSPEC)
        or a
        jp m,SKIPN
        ld a,(NMASK)
; a column that contains the end of the wall: the texture gets a black line, A = pixels to keep.  Its pair of bytes is a word in the display list
KCOL:   ld (KM1+1),a
        ld (KM2+1),a
        ld (KRIM+1),a
        ld (KMSK+1),a
        push hl                 ; (space for the pair)
        ld (KPTR+1),sp
        ld hl,0FFh              ; later the light on the edge is complete again
        push hl
        ld hl,H_RIM2
        push hl
        xor a
        ld (STPK+1),a
        inc a
        ld (KUSED+1),a
        ld a,0C3h               ; JP KPAIR
        ld (SPUSH),a
        ld hl,KPAIR
        ld (SPUSH+1),hl
        ld a,(SPT)
        cp 87h
        jp z,SLOOP
        jp KROWS
; the general way: something nearer covers a part of this column, or both edges are on the same side of the horizon
SGEN:   GSTEPM 1
        ld h,FPAGE
        ld l,c
        ld a,(hl)
        cp 2
        jp c,SNEXT              ; closed
        ld iyh,a
        and 2
        call nz,SGCELL          ; its last cells belong to something nearer
        ld a,iyh
        and 0F8h
        ld (hl),a
        ld b,a                  ; end of the window
        ld a,ixh
        cp b
        jr nc,SG1               ; the texture is cut off there
        ld l,a
        ld h,ENDPG+2
        ld a,(hl)
        add a,a
        ld b,a                  ; end of the texture
        ld l,c
        ld h,FPAGE
SG1:    set 5,l
        exx
        ld a,h
        exx
        cp (hl)
        jp nc,SG3T
        ld a,(hl)
SG3:    cp b
        jp nc,SGNONE
        ld b,a
        or a
        jp p,SG3B
        xor a                   ; it begins below the horizon: no short cut any more (MSLP)
        ld (MSM+1),a
SG3B:
        ld a,iyh
        and 2
        ld a,b
        jp z,SJOIN
        ld a,ixh                ; does the wall reach them?
SGT:    cp 0
        ld a,b
        jp c,SJOIN
        xor a
        ld (MSM+1),a
        ld hl,SJCELL            ; then nothing changes for them
        ld (SJ5+1),hl
        ld a,0C3h
        ld (SJ5),a
        ld a,b
        jp SJOIN
SJCELL:
SJR1:   ld a,0
        ld (SJ5),a
SJR2:   ld hl,0
        ld (SJ5+1),hl
SJFILL: ld l,c                  ; B = value for CB: these cells keep their colour, but the wall may end above the last of them
        set 5,l
WA5:    ld h,WPAGE
        ld a,b
        xor (hl)
        and 0F8h
        jp z,SJ6
        ld a,(hl)
        FIRSTM
        ld b,a
        ld a,h
        FLOORM RA17
        ld l,c
        set 5,l
        ld a,(WA5+1)
        ld h,a
        jp SJ6
; the ceiling reaches another row than the last time in this buffer.  A = B = first row, HL -> CT
SCT:    jr c,SCT2               ; it has shrunk: only remember that
        ld a,(hl)
        ld (hl),b
        STRIP RA4,RA5
        jp SJ2
SCT2:   ld (hl),a
        jp SJ2

; ---------------- main loop
SLOOP:  ld h,FPAGE
        ld l,c
        ld a,(hl)
        rra
SV:     jp c,SGEN
        exx
        add hl,de
        add ix,bc
        ld a,h
        cp 64
STJ:    jp c,STOUT              ; (JP STOPX: the upper edge is sloped)
ST1:    exx
SJOIN:  ld b,a                  ; ceiling
        ld l,c
WA3:    ld h,WPAGE
        cp (hl)
        jr nz,SCT
SJ2:    ld a,(de)               ; scaler
STHR:   cp 0
        jp nc,SNEW
SJ3:    ld l,b
        ADR RA6
        push hl                 ; screen address
        ld a,b
SPG1:   ld h,0
        sra a
        ld l,a
        jp m,SLOW1
        ld a,(hl)
        res 5,l
        ld b,(hl)               ; B = offset in the texture
SJ4:    jr nc,SRIM
        add a,2
SRIM:   inc a                   ; (the light on the upper edge replaces the first LD.  NOP: that edge is above the view)
        ld l,a
        push hl                 ; entry into the scaler
        inc d
        ld a,(de)               ; position along the wall
SLD1:   add a,0
        ld l,a
        inc d
        ld a,(de)
SLD2:   adc a,0
        ld h,a
        dec d
        dec d
SUF:    ld a,0
SADD:   add a,(hl)
SMSK:   and 0
SOFS:   or 0
SPT:    ld l,a                  ; (six other bytes for materials without rows)
        ld h,PTRPG
        ld a,(hl)
        inc h
        ld h,(hl)
        add a,b
SVH:    add a,0
        ld l,a
SPUSH:  push hl                 ; address in the texture
MIDRET: ld h,FPAGE              ; (lintels leave here)
        ld l,c
        ld a,ixh                ; last row of the wall
        cp (hl)
        jr nc,SCUT
        ld (hl),1               ; this column is closed now
        ld l,a
        ld h,ENDPG
        ld b,(hl)
MIDR2:  inc h
        ld a,(hl)
        inc h
        ld l,(hl)
SPG2:   ld h,0
        ld l,(hl)
        push hl                 ; exit
        ld l,a
        ld h,high(H_L40)
        push hl
SJ5:    ld l,c                  ; floor.  B = what is known about it: end of the last cell + number of cells above it in the colour of the floor
        set 5,l
WA4:    ld h,WPAGE
        ld a,b
        cp (hl)
        jp nz,SCB
SJ6:    set 6,l                 ; attribute
        ld a,(hl)
SINK:   cp 0
        jp nz,SATT
SNEXT:  inc e
SDIR:   inc c
        dec iyl
        jp nz,SLOOP
SDONE:  jp SW6W

SCUT:   cp 192                  ; the texture ends with the window
        jr c,SCUT1
        exx                     ; the lower edge has left the view
        ld bc,0
        ld ix,GONE
        exx
SCUT1:  ld a,(hl)
        ld (hl),1
        ld b,a
        ld hl,DUMMY
        cp 192
        jr z,SCUT3              ; (the scaler ends there by itself)
        sra a
        ld l,a
        ld a,(SPG1+1)
        ld h,a
        jp p,SCUT2
        inc h
SCUT2:  ld l,(hl)
SCUT3:  push hl
        ld hl,H_C0
        push hl
        jp SJ5

; another scaler.  A = log scale of the column, keep BC and DE
SNEW:
SSB1:   add a,0
        jr c,SN1
        xor a
SN1:    ld l,a
        ld h,SI8PG
        ld l,(hl)
        ld h,SIPG+1
        ld a,(hl)               ; up to which log scale?
SSB2:   sub 0
        jr c,SN2
        ld a,255
SN2:    ld (STHR+1),a
SNCLS:  jp SNTEX
SNTEX:  dec h
        ld a,(hl)
        ld (SPG1+1),a
SNINC:  inc a                   ; (NOP: the floor is above the eye)
        ld (SPG2+1),a
        inc h
        inc h
        ld a,(hl)
        ld iyh,a                ; 0C0h + mip * 8
        ld a,l
SLC:    add a,0
        ld l,a
        ld h,LEVPG
        ld a,(hl)
        add a,iyh
SCMB:   cp 0
        jp z,SJ3                ; same resolution of the texture
        ld (SCMB+1),a
        ld l,a
        ld h,CMPG
        ld a,(hl)
        ld (SMSK+1),a
        set 5,l
        ld a,(hl)
STH:    or 0
        ld (SOFS+1),a
        ld a,iyh                ; row of the texture at the horizon
        ld l,a
SHH:    ld a,0
        bit 3,l
        jr z,SN3
        sra a
SN3:    bit 4,l
        jr z,SN4
        sra a
        sra a
SN4:    neg
        add a,a
SHK:    add a,0
        ld (SVH+1),a
        jp SJ3

; the floor begins in another cell than the last time in this buffer.  B = new value, HL -> CB
SCB:    ld a,(hl)
        ld (hl),b
        FIRSTM
        ld (SCB2+1),a           ; first cell that had the colour of the floor
        ld a,h
        ld (SCB1+1),a           ; end of the cells above clean floor
        ld a,b
        FIRSTM
        ld b,a
SCB1:   ld a,0
        cp b
        jr c,SCB3
        jr z,SCB3
        FLOORM RA7
SCB3:   ld a,c
        or AI
        ld l,a
WA6:    ld h,WPAGE
        ld a,(SINK+1)
        cp (hl)
        jp nz,SCB4
SCB2:   ld a,0                  ; the wall reaches farther down: more cells for its attribute
        cp b
        jp nc,SNEXT
        ld l,a
        ld a,b
        ld b,l
        jp SATT3
; other attribute than the last time.  HL -> AI
SATT1:  ld a,(hl)
SATT:   or a
        jr z,SATOWN
        and 77h
        ld b,a
        ld a,(SINK+1)
        ld (hl),a
        cp b                    ; Z: it is our colour, but only down to row AE
        res 5,l
        ld b,(hl)               ; (AI is at 60h, AE at 40h)
        jr z,SATT2
        ld b,64                 ; all cells from the top
        ld a,b
        ld (SKYNEW),a
SATT2:  ld a,c                  ; it ends with the first cell in the colour of the floor
        or CB
        ld l,a
        ld a,(hl)
        FIRSTM
        ld iyh,a
        ld a,c
        or AE
        ld l,a
WA9:    ld h,WPAGE
        ld a,iyh
        ld (hl),a
        cp b
        jp z,SNEXT
        jp c,SNEXT
SATT3:  ATTRM AT2
        jp SNEXT
SATOWN: ld a,(SINK+1)           ; a lintel hangs in this column: only our own cells
        ld (hl),a
        ld l,c
        ld a,(hl)
        and 0F8h
        ld b,a
        jr SATT2

GSTEP:  GSTEPM 1
        ret
STRIPS: ld (STRR+1),hl          ; black rows A .. B-1, then on to HL
        STRIP RA2,RA3
STRR:   jp 0

; ------------------------------------------------------------ wall above an opening
CLINT:  call CSET
        ld hl,LBOT
        ld (MIDRET+1),hl
        ld a,0C3h
        ld (MIDRET),a
LLOOP:  call GSTEP
        ld h,FPAGE
        ld l,c
        ld a,(hl)
        cp 2
        jp c,LNEXT              ; closed
        and 0F8h
        ld b,a                  ; end of the window
        set 5,l
        ld a,ixh
        cp (hl)
        jp c,LNEXT              ; the piece ends above the window
        dec a
        and 0FEh
        cp b
        jr nc,LL2
        ld b,a                  ; end of the texture
LL2:    exx
        ld a,h
        exx
        cp (hl)
        jr nc,LL3
        ld a,(hl)
LL3:    cp b
        jp nc,LNEXT
        ld iyh,a
        ld a,b
        add a,9
        and 0F8h
        ld b,a
        res 5,l
        ld a,(hl)
        and 0F8h
        cp b
        jr c,LL4
        ld a,b
LL4:    ld h,a                  ; end of the last cell that it touches
        ld a,iyh
        ld b,a                  ; black above row B.  What is known above it has to be restored after this frame
        ld l,a
        push hl
        ld l,c
WA7:    ld h,WPAGE
        push hl
        ld hl,H_SET
        push hl
        ld l,c
WA10:   ld h,WPAGE
        ld a,(hl)
        ld (hl),b
        cp b
        jp nc,SJ2
        ld hl,SJ2
        jp STRIPS
LCUT:   ld a,b                  ; the window ends first
        ld iyh,a
        ld hl,DUMMY
        cp 192
        jr z,LC2
        sra a
        ld l,a
        ld a,(SPG1+1)
        ld h,a
        jp p,LC1
        inc h
LC1:    ld l,(hl)
LC2:    push hl
        ld hl,H_C0
        push hl
        ld a,iyh
        jr LB2
LBOT:   ld h,FPAGE
        ld l,c
        ld a,(hl)
        and 0F8h
        ld b,a
        ld a,ixh
        dec a
        cp b
        jr nc,LCUT
        and 0FEh
        ld iyh,a                ; IYH = end of the texture
        sra a
        ld l,a
        ld a,(SPG1+1)
        ld h,a
        jp p,LB1
        inc h
LB1:    ld l,(hl)
        push hl                 ; exit
        ld hl,H_L26             ; two black rows, or four or six down to the end of the cell: it belongs to this wall completely
        ld a,iyh
        and 6
        sub 2
        jr z,LB5
        sub 2
        jr nz,LB6
        ld l,low(H_L44)
        jr LB6
LB5:    ld l,low(H_L6)
LB6:    push hl
        ld a,iyh
        add a,7                 ; its colour for every cell that contains a row of it
        and 0F8h
LB2:    ld b,a                  ; end of its cells
        ld l,c
        ld h,FPAGE
        bit 1,(hl)              ; the last cells of the window belong to something nearer
        jr z,LB3
        call SGCELL
        ld a,(SGT+1)
        cp b
        jr nc,LB3
        ld b,a
LB3:    ld l,c
WA11:   ld h,WPAGE
        ld a,(hl)
        and 0F8h
        cp b
        jr nc,LB4
        ld l,a
        ld a,b
        ld b,l
        ATTRM AT3
LB4:    ld a,iyh
        and 0F8h
        ld b,a                  ; the window begins with the cell that contains its lower edge
        ld h,FPAGE
        ld l,c
        set 5,l
        ld (hl),a
        res 5,l
        ld a,(hl)
        and 0F8h
        cp b
        jr z,LCLOSE
        set 0,(hl)
WA12:   ld h,WPAGE
LW2:    ld a,b
        cp (hl)
        jp c,LTHIN              ; it begins below the top of that cell
        ld (hl),b
LW3:    ld a,l
        or AI
        ld l,a
        ld (hl),0
LNEXT:  inc e
LDIR1:  inc c
        dec iyl
        jp nz,LLOOP
        jp SW0
LCLOSE: ld (hl),1               ; nothing is left of it
        ld a,(WA12+1)
        ld h,a
        set 5,l
        ld (hl),b
        res 5,l
        jr LW2

; ------------------------------------------------------------ wall below an opening, in the colour of the floor: two black rows, the bright edge,
; stripes, two black rows, the floor in front of it
CSTEP:  ld a,(TPB8)
        rlca
        and 1
        or 0Ch                  ; INC C or DEC C
        ld (RDIR),a
        ld hl,R8
        ld (RFX+1),hl
        ld a,(SLROWS)           ; rows of the table for its upper edge on the screen
        or a
        ld hl,RFAST             ; (this edge is level)
        jr z,RSET
        add a,7
        ld (RSL3+1),a
        ld a,(SLHALF)
        ld (RSL4+1),a
        ld hl,(SLTAB)
        ld a,l
        ld (RSL6+1),a
        ld a,h
        ld (RSL7+1),a
        ld a,(SLSH)             ; 0..3: 1, 2, 4 or 8 rows of the picture for each row of the table
        ld b,a
        add a,a
        add a,a
        add a,a
        add a,TMIX
        ld (RSL8+1),a
        ld de,0087h             ; ADD A,A / NOP
        ld hl,02FFh             ; H = height of the line, L = mask
        dec b
        jp m,RSE1
        ld e,d                  ; NOP / NOP
        ld hl,04FEh
        jr z,RSE1
        ld e,0Fh                ; RRCA / NOP
        ld hl,08FCh
        dec b
        jr z,RSE1
        ld d,e                  ; RRCA / RRCA
        ld hl,10F8h
RSE1:   ld a,l
        ld (RSL1+1),a
        ld a,h
        ld (RSL2+1),a
        ld (RSL5),de
        ld hl,RSLOPE
RSET:   ld (RSL+1),hl
        ld bc,(WFAR)            ; and WN
        ld iyl,b
        exx
        ld hl,(ETOP)
        ld de,(ETOPS)
        ld ix,(EBOT)
        ld bc,(EBOTS)
        exx
        jr RLOOP
RSKIP:  cp 193                  ; it stays below the view
        jp nc,SW6W
        ld a,ixh                ; hidden by something: the lower edge must not run past 255 meanwhile
        cp 192
        jr c,RNEXT
        exx
        ld bc,0
        ld ix,GONE
        exx
RNEXT:
RDIR:   inc c
        dec iyl
        jp z,SW6W
RLOOP:  ld h,FPAGE
        ld l,c
        ld a,(hl)
        and 0F8h
        ld b,a                  ; B = end of the window, 0 = closed
        set 5,l
        exx
        add hl,de
        add ix,bc
        ld a,h
        exx
        cp b
        jr nc,RSKIP             ; the edge lies below the window
        ld e,a                  ; E = row of the edge
        dec a
        dec a                   ; the black line above it begins here
        cp (hl)
        jp c,RCLIP              ; or above it
RSL:    jp RFAST                ; (sloped edge: RSLOPE)
RFUP:   pop hl                  ; an edge above the horizon: it may lie above the wall behind it, so that is known to be black and coloured only
RFUP2:  ld a,e                  ; down to its cell
        and 0F8h
        ld l,a
        ld h,0
        push hl
        ld l,c
WA17:   ld h,WPAGE
        push hl
        ld hl,H_THG
        push hl
RLEV0:  ld a,ixh
        sub e
        jr nc,RLEV
        xor a
RLEV:   inc a                   ; at least the edge itself remains
        cp 3
        ld a,ixh
        jr nc,R1
        ld a,e
        add a,2
R1:     call RBOT
        ld hl,STEPTX
        ld a,e
        rra
        jr nc,R2
        ld hl,STEPTX+STEPLEN
R2:     ld a,e
        dec a
        dec a
        jp RFACE
R8:     ld a,e                  ; the picture behind it ends with the cell that contains the edge
        and 0F8h
        ld d,a                  ; D = first cell in the colour of the floor
        xor e
        cp 3
        ld e,d                  ; E = end of the window + number of its cells in this colour
        jr c,RTAIL
        ld a,d
        add a,9
        ld e,a
; the new window of the column, what is known about it, the floor in front of the step.  D = first cell that needs the colour of the floor, IYH = end of
; its last cell
RTAIL:  ld h,FPAGE
        ld l,c
        set 5,l
        ld a,e
        and 0F8h
        ld b,a
        cp (hl)
        res 5,l
        jp z,RCLOSE
        xor e
        add a,a
        inc a                   ; flags
        or b
        ld (hl),a
        ld a,b
RT0:    cp d                    ; known after this frame: its end and (up to 7) cells above it that have the colour of the floor
        jr c,RT1
        ld a,d
RT1:    ld l,a
        ld a,iyh
        sub l
        rrca
        rrca
        rrca
        cp 8
        jr c,RT2
        ld a,7
RT2:    or iyh
        ld b,a
        ld a,c
        or CB
        ld l,a
WA20:   ld h,WPAGE
        push bc                 ; (B)
        push hl
        ld a,(hl)
        ld (hl),e               ; CB: here the step begins
        ld hl,H_SETH
        push hl
        FIRSTM
        ld b,h                  ; B = here the clean floor began
        ld e,a                  ; E = first cell that had its colour
        ld a,c
        or AI
        ld l,a
WA18:   ld h,WPAGE
        ld a,(hl)
        or a                    ; the colour of the cells above it stays valid (0: a lintel hangs in this column, 80h and more: limited already)
        jr z,RT5
        set 3,(hl)              ; and what is behind it must not colour the cells that they share
        add a,a
        jr c,RT5
        set 7,(hl)
        res 5,l
        ld (hl),e
RT5:    ld a,e
        cp iyh
        jr c,RT3
        ld a,iyh
RT3:    sub d
        jr c,RT4
        jr z,RT4
        rrca                    ; more cells need the colour of the floor (something behind it may be seen in the first one)
        rrca
        rrca
        ld h,a
        push hl
        ld a,d
        sub 64
        ld l,a
AT4:    ld h,16h
        add hl,hl
        add hl,hl
        ld a,l
        or c
        ld l,a
        push hl
        ld hl,H_GRN
        push hl
RT4:    ld a,iyh
        cp b
        jp nc,RNEXT
        ld a,b
        ld b,iyh
        FLOORM RA13
        jp RNEXT
RCLOSE: ld (hl),1               ; nothing is left of it
WA19:   ld h,WPAGE
        ld (hl),a
        ld a,l
        or AI
        ld l,a
        ld (hl),80h
        ld a,b
        jp RT0
; lower end of a step: A = its last row, B = end of the window -> IYH = end of its last cell
RBOT:   cp b
        jr nc,RB1
        ld l,a
        dec a
        ld (RXR+1),a
        ld a,l
        or 7
        inc a
        ld iyh,a
        ld a,l
        and 7
        or TSTB
        ld l,a
        ld h,LEVPG
        ld a,(hl)
        ld (RSTB+1),a
        ret
RB1:    cp 192                  ; it is cut off
        jr c,RB2
        exx
        ld bc,0
        ld ix,GONE
        exx
RB2:    ld a,b
        ld iyh,a
        ld (RXR+1),a
        ld a,low(H_L0)
        ld (RSTB+1),a
        ret
; its visible part: rows from A on, HL = texture
RFACE:  ld (RTX+1),hl
        ld d,a
        ld l,a
        ADR RA12
        push hl                 ; screen address
        ld a,d
        ld h,high(SCALE0)
        sra a
        ld l,a
        jp p,RF1
        inc h
RF1:    ld a,(hl)
        jr nc,RF2
        add a,2
RF2:    ld l,a
        push hl                 ; entry into the scaler
RTX:    ld hl,0
        push hl
RXR:    ld a,0                  ; end of the texture
        ld hl,DUMMY
        cp 192
        jr z,RF4
        ld h,high(SCALE0)
        sra a
        ld l,a
        jp p,RF3
        inc h
RF3:    ld l,(hl)
RF4:    push hl
RSTB:   ld hl,H_L0
        push hl
RFX:    jp R8
; stripes from row E on (multiple of 8), or only the line at the lower end.  Goes on at (RFX)
RPLAIN: ld a,e
        cp b
        jr z,RP3
        ld a,ixh
        cp b
        jr nc,RP2
        cp e
        jr c,RP3                ; it ends above this row
        jr z,RP1
        dec a
        and 0FEh
        cp e
        jr z,RP1
RP2:    ld a,ixh
        call RBOT
        ld hl,STEPTX+4
        ld a,e
        jp RFACE
RP1:    ld a,e                  ; only black rows
        add a,8
        ld iyh,a
        ld l,e
        ADR RA14
        push hl
        ld hl,H_BLK8
        push hl
        jr RP4
RP3:    ld a,e
        ld iyh,a
RP4:    ld hl,(RFX+1)
        jp (hl)
; sloped edge: a table is mixed into clean floor.  E = its highest row, B = end of the window
RSLOPE: ld a,e
RSL1:   and 0FFh
RSL2:   sub 2
        jp p,RSL4               ; (above the horizon: there is no floor)
        ld d,a                  ; D = first row of the table
RSL3:   add a,0
        jr nc,RS5
        ld a,255
RS5:    and 0F8h
        ld h,a                  ; H = end of its last cell
        ld a,ixh
        cp b
        jr nc,RS1
        and 0F8h
        cp h
        jr nc,RS2
        jp RSL4
RS1:    ld a,h
        cp b
        jr c,RS2
        ld h,b
RS2:    ld e,h                  ; E = there the stripes begin
        ld a,d
        ld (RSY+1),a
        ld hl,RS3
        ld (RFX+1),hl
        jr RPLAIN
RS3:    ld hl,R8
        ld (RFX+1),hl
        ld h,FPAGE
        ld l,c
        set 5,l
RSY:    ld a,0
        ld b,a
        cp (hl)
        jr nc,RS4
        ld a,(hl)               ; the window cuts off some rows
RS4:    ld d,a
        sub b
RSL5:   add a,a
        nop
RSL6:   add a,0
        ld l,a
RSL7:   ld a,0
        adc a,0
        ld h,a
        push hl                 ; table
        ld l,d
        ADR RA15
        push hl                 ; address of the first row
        ld a,d
        and 7
        ld b,a
        ld a,d
        and 0F8h
        ld d,a                  ; D = its first cell
        ld a,e
        sub d
        rrca
        rrca
        rrca
        ld h,a
        dec h
        ld l,32
        push hl                 ; cells - 1
        ld a,b
RSL8:   add a,TMIX
        ld l,a
        ld h,LEVPG
        ld l,(hl)
        ld h,high(MO1)
        push hl                 ; entry into the loop
        ld hl,H_MIX
        push hl
        ld b,d
        ld a,e
        FLOORM RA16
        ld a,d                  ; the window ends with the first cell of the edge
        ld d,e
        ld e,a
        jp RTAIL
CEND:
; ------------------------------------------------------------ gaps between the tables: parts of the code above
        org 0E780h
; the upper edge of a solid wall is sloped (see STOPX), in a column that something nearer has touched.  A = first row, not cut off, B = end of the texture
SG3T:   ld l,a
        ld a,(STJ)
        cp 0C3h
        ld a,l
        jr nz,SGT2              ; not sloped
SGTN:   add a,0
        cp b
        jr z,SGT1
        jr nc,SGT2              ; not all of its rows can be seen: none at all
SGT1:   ld hl,SGT2
        ld (STOPJ+1),hl
        exx
        ld a,h
        exx
        jp STOPY
SGT2:   ld hl,SJOIN
        ld (STOPJ+1),hl
        ld h,FPAGE
        ld l,c
        set 5,l
        exx
        ld a,h
        exx
        jp SG3
TSLSET: ld a,(TSLN)
        or a
        jr z,TSL0
        dec a
        ld l,a
        and 7
        inc a
        ld (SGTN+1),a
        ld (KMSK+2),a
        ld a,l
        add a,a
        add a,low(TOPT)
        ld l,a
        ld h,high(TOPT)
        ld a,(hl)
        inc l
        ld h,(hl)
        ld l,a
        ld (STOPH+1),hl
        ld a,(FSPEC)
        bit 6,a
        jr nz,TSL0              ; the wall's far end is lower than the slope: not in that column
TSLON:  ld a,0C3h
        ld hl,STOPX
        jr TSL1
TSL0:   ld a,0DAh
        ld hl,STOUT
TSL1:   ld (STJ),a
        ld (STJ+1),hl
        ret
; the lower ends of the columns: sloped (CSLB) or level
CSLB:   ld a,0C3h               ; JP SLOPEB
        ld hl,SLOPEB
CSLA:   ld (SJ5),a
        ld (SJ5+1),hl
        ld (SJR1+1),a
        ld (SJR2+1),hl
        ret
MSL9:   ld l,c
        set 5,l
        jp WA4
        ds 0E800h-$
TOPT    equ 0EB80h              ; addresses of the code for slopes by rows - 1, + 8: it falls to the right
        org 0EBA0h
; the upper edge of a solid wall is sloped: a command mixes its rows into the top of the texture (it has to be in the list before the column)
STOPX:  jr c,STOPO
        exx
        ld b,a                  ; its row
STOPY:  ld l,a
        ADR RA19
STPK:   jr STPN                 ; (JR STPK+2: a column with a black line.  That covers the light on the slope, too)
        push hl
KMSK:   ld hl,0                 ; rows of the slope, pixels to keep
        ex (sp),hl
        push hl
        push hl
        ld hl,H_ANDC
        ex (sp),hl
STPN:   push hl
STOPH:  ld hl,0                 ; the code for this slope
        push hl
        ld a,b
STOPJ:  jp SJOIN
STOPO:  call TSL0               ; it has left the view
        jp STOUT
SGOUT:  xor a                   ; the upper edge has left the view: no light on it, no slope
        ld (SRIM),a
        call TSL0
        ld hl,4000h
        ret
CORT:   ld a,(TSLN)
        or a
        ld a,(SRIM)
        jr z,CORT1
        or a
        call nz,TSLON           ; (0: it has left the view)
CORT1:  jp CORST
SGCELL: ld l,c                  ; the first one of them
        set 5,l
WA8:    ld h,WPAGE
        ld a,(hl)
        FIRSTM
        ld (SGT+1),a
        ld l,c
        ld h,FPAGE
        ret
        ds 0EC00h-$
        org 0ED2Bh
SNFLAT: ld a,l                  ; material without rows
SLCF:   add a,0
        ld l,a
        ld h,LEVPG
        ld a,(hl)
SCMF:   cp 0
        jp z,SJ3                ; same resolution
        ld (SCMF+1),a
        add a,FAND
        ld l,a
        jp SNFL2
        ds 0ED40h-$
        org 0EE2Bh
SNFL2:  ld a,(hl)
        ld (SMSK+1),a
        ld a,l
        add a,FOR-FAND
        ld l,a
        ld a,(hl)
        ld (SOFS+1),a
        jp SJ3
        ds 0EE40h-$
        org 0EEC0h
KPAIR:  ld a,(hl)
KM1:    and 0
        ld b,a
        inc l
        ld a,(hl)
KM2:    and 0
KPTR:   ld hl,0
        ld (hl),b
        inc hl
        ld (hl),a
        dec hl
        push hl                 ; address of the "texture"
        ld h,FPAGE
KPX:    jp MIDRET+2             ; (or MSLP)
KEND:   pop hl                  ; (return address)
        ld (KRET+1),hl
KUSED:  ld a,0
        or a
        jr z,KRET               ; it was no such column
KRIM:   ld hl,0
        push hl
        ld hl,H_RIM
        push hl
        dec a
        ld (KUSED+1),a
        jr z,KRET
        xor a                   ; the texture has rows
        ld (KUSED+1),a
        ld (STHR+1),a
        call SROWS
KRET:   jp 0
        ds 0EF00h-$
        org 0EF2Bh
STOUT:  ld hl,4000h             ; the upper edge has left the view
        ld d,l
        ld e,l
        xor a
        ld (SRIM),a
        ld a,h
        jp ST1
SLOW1:  inc h                   ; first row below the horizon
        ld a,(hl)
        set 5,l
        ld b,(hl)
        jp SJ4
        ds 0EF40h-$
        org 0EFC0h
KROWS:  ld a,SHADEP             ; a material with rows: its mean brightness
        call SFLAT
        xor a
        ld (SMSK+1),a
        dec a
        ld (STHR+1),a           ; (no other scaler)
        ld a,(WTEX)
        and 7
        or TSHD
        ld l,a
        ld h,LEVPG
        ld a,(hl)
        ld (SOFS+1),a
        ld hl,FLATSC/256*257
        ld a,l
        ld (SPG1+1),a
        ld a,(SNINC)
        or a
        jr z,KC1
        inc l
KC1:    ld a,l
        ld (SPG2+1),a
        ld a,2
        ld (KUSED+1),a
        jp SLOOP
        ds 0F000h-$
SGNONE: res 5,l                 ; no texture to be seen: black down to the end of the lowest cell
        ld b,(hl)
        ld a,ixh
        or 7
        cp b
        jr nc,SG4
        inc a
        ld b,a
SG4:    set 5,l
        ld a,(hl)
        cp b
        jr c,SG5
        ld b,a
SG5:    res 5,l
        ld (hl),1
        ld a,iyh
        and 2
        jr z,SG6
        ld a,(SGT+1)            ; does it reach the last cells, which belong to something nearer?
        cp b
        sbc a,a
SG6:    ld (SG8+1),a
WA2:    ld h,WPAGE
        ld a,(hl)
        ld (hl),b
        cp b
        jr nc,SG8
        ld hl,SG8
        jp STRIPS
SG8:    ld a,0
        or a
        jp nz,SG9
        ld l,c
        set 5,l
        jp WA4
        ds 0F040h-$
        org 0F0C0h
CSDIR:  ld (CDIR+1),a
        or a
        ld hl,860Ch             ; ADD A,(HL) / INC C
        jr z,CD1
        ld hl,960Dh             ; near end on the left, mirrored: SUB (HL) / DEC C
CD1:    ld a,h
        ld (SADD),a
        ld a,l
        ld (SDIR),a
        ld (SDIR2),a
        ld (LDIR1),a
        jp CS4
; the edge is not in the window: only the part below it
RCLIP:  ld a,e
        cp 64
        jr nc,RC1
        exx                     ; it has left the view
        ld hl,4000h
        ld d,l
        ld e,l
        exx
RC1:    ld e,(hl)
        ld hl,RC2
        ld (RFX+1),hl
        jp RPLAIN
RC2:    ld hl,R8
        ld (RFX+1),hl
        ld d,e
        jp RTAIL
        ds 0F100h-$
        org 0F1E8h
; the same for columns that end with the window, and others.  B = end of the last cell
SLOPEB: ld a,ixh
SLK:    add a,0                 ; first cell in the colour of the floor
        and 0F8h
        or 80h                  ; (above the horizon: none)
        ld l,a
        ld a,b
        and 0F8h
        ld b,a
        sub l
        jr c,SLB1
        rrca
        rrca
        rrca
        or b
        ld b,a
SLB1:   jp MSL9
        ds 0F200h-$
; ------------------------------------------------------------ and behind the draw handlers in bank 2
        org HEND
; less than half of it: the column stays open
SKIPF:  ld hl,(FMASK)           ; L = pixels to keep
        jr SK0
SKIPN:  ld hl,(NMASK)
SK0:    ld h,a
        ld a,l
        ld (SKM+1),a
        ld a,h
        ld iyh,a
        call GSTEP
        ld a,iyh
        rra
        jr nc,SKX               ; its neighbour covers it
        ld h,FPAGE
        ld l,c
        ld a,(hl)
        and 0F8h
        jr z,SKX                ; closed
        ld b,a
        ld a,ixh
        cp b
        jr nc,SK1
        inc a
        ld b,a                  ; B = end
SK1:    set 5,l
        exx
        ld a,h
        exx
        cp (hl)
        jr nc,SK2
        ld a,(hl)
SK2:    cp b
        jr nc,SKX
        ld iyh,a                ; first row
        ld l,a
        ld a,b
        sub l
        ld h,a
SKM:    ld l,0
        push hl
        ld a,iyh
        ld l,a
        ADR RA1
        push hl
        ld hl,H_ANDC
        push hl
        ld a,b                  ; it may have damaged clean floor
        cp 129
        jr c,SKX
        add a,7
        and 0F8h
        ld l,a
        ld h,80h
        push hl
        ld a,c
        or CB
        ld l,a
WA1:    ld h,WPAGE
        push hl
        ld hl,H_MAX
        push hl
SKX:    inc e
SDIR2:  inc c
        ld hl,(SDONE+1)
        jp (hl)

RSL4:   ld a,0                  ; no space for the table of a sloped edge: a level one in the middle
        add a,e
        ld e,a
        cp b
        jp nc,RNEXT
        sub 2
        jp p,RFUP2
        jp RLEV0
SG9:    ld a,(WA2+1)
        ld h,a
        ld l,c
        ld a,(SGT+1)
        ld (hl),a               ; (it is black only down to them)
        jp SJFILL
LTHIN:  ld a,(hl)
        ld (hl),b
        ld l,b
        ld b,a
        ld a,l
        ld hl,LTH2
        jp STRIPS
LTH2:   ld a,(WA12+1)
        ld h,a
        ld l,c
        jp LW3
; column of a step whose upper edge is level.  A = first black row above that edge, E = its row, B = end of the window
RFAST:  ld d,a
        ld l,a
        ADR RA18
        push hl                 ; screen address
        ld a,d
        sra a
        jp p,RFUP
        ld l,a
        ld h,SCALE0/256+1
        ld l,(hl)
        jr c,RFODD
        push hl                 ; entry into the scaler
        ld hl,STEPTX
RFA1:   push hl
        ld a,ixh
        ld l,a
        sub e
        inc a
        cp 3
        jr c,RFTHIN
        ld a,l                  ; A = last row
RFA2:   cp b
        jr nc,RFCUT
        ld d,a
        or 7
        inc a
        ld iyh,a                ; end of its last cell
        ld a,d
        dec a
        sra a
        ld l,a
        ld h,SCALE0/256+1
        ld l,(hl)
        push hl                 ; exit
        ld a,d
        and 7
        or TSTB
        ld l,a
        ld h,LEVPG
        ld l,(hl)
        ld h,high(H_L0)
        push hl
        jp R8
RFODD:  inc l
        inc l
        push hl
        ld hl,STEPTX+STEPLEN
        jr RFA1
RFTHIN: ld a,e                  ; at least the edge itself remains
        add a,2
        jr RFA2
RFCUT:  call RB1                ; the window ends first
        jp RXR
C2END:
        org SOUND+1Dh           ; (behind sound.asm)
; the colour of a wall above a step that is nearer: it has given the colour of the floor to its cells, and they stay so.  B = first cell below the wall
SCB4:   bit 3,(hl)
        jp z,SATT1
        ld a,(SCB2+1)
        cp b
        jp nc,SATT1
        res 6,l                 ; AI -> CB
        ld (hl),a
        set 6,l
        jp SATT1
SCB4E:
