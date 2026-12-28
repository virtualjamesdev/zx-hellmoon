; Bank 0, second part (included by walls.asm): things that always face the player.  Mirrors sprite() of tools/engine/ref.py.
; A picture exists in 8 sizes (two per octave) and 2 horizontal positions.  It is copied from bank 3 into a cache that can be seen
; while drawing: [first column] [number of columns] { [first row] [end row] [address of row 0] } { columns }
THTAB   equ 0FBh                ; small tables:  by scale n = 0..23:  00h: size * 2, 20h: page of the scaler, 40h: page of the row table,
                                ;   60h: offset in it;  C0h: by size * 2: left border / 4 (+ position: middle / 4 of the picture);  F8h: by end AND 7: handler of the column
CTAGS   equ 0FB80h              ; what is in the cache (16 entries): picture * 16 + size * 2 + position, 0FFh = nothing
                                ;   90h: where it begins, in units of 16 bytes, A0h: where it ends, B0h: frame in which it has been used
CHEAD   equ 0FBE0h              ; the next picture goes here
CNEXT   equ 0FBE1h              ; the entry that was filled last
CSIZE   equ 192                 ; size of the cache in units
PICT    equ 0F5h                ; by picture * 16 + size * 2 + position (12 pictures): address in bank 3 / 16, next page: its two highest bits + length / 16 * 4
                                ;   pictures 1 and 5 are 0 and 4 seen in a mirror: they are turned round while they are copied
OCTT    equ 0F6C0h              ; by octant of the view: 3 instructions for OBT1..OBT3
WALLEND:
; ------------------------------------------------------------ start of a frame
THSET:  ld hl,(PX)              ; position in map units
        add hl,hl
        add hl,hl
        add hl,hl
        ld a,h
        ld (OBSX+1),a
        ld hl,(PY)
        add hl,hl
        add hl,hl
        add hl,hl
        ld a,h
        ld (OBSY+1),a
        ld a,(LOD)              ; black slivers beside openings, or is this too much for the moment?
        ld (PCLOD+1),a
        ld a,(TH)               ; things: which of them are behind the player
        rrca
        rrca
        rrca
        and 1Ch
        add a,low(OCTT)
        ld l,a
        ld h,high(OCTT)
        ld a,(hl)
        ld (OBT1),a
        inc l
        ld a,(hl)
        ld (OBT2),a
        inc l
        ld a,(hl)
        ld (OBT3),a
        jp SW4F
; ------------------------------------------------------------ which one is the next?
; a sector with things: (PEND) = the first one, C = first byte of its wall list
; All of them that are not behind the player -> PEND, the nearest one first, ends with 0
OBSEC:  ld a,c
        ld (OBC2+1),a
        ld hl,PEND              ; HL -> end of the list
        ld a,(hl)
        ld (hl),0
OBS1:   ld ixl,a
        ld ixh,high(THINGS)
        ld (OBSE+1),hl
        rrca
        rrca
        or low(CELLS)
        ld l,a
        ld h,high(CELLS)
        ld a,(hl)
OBSX:   sub 0
        ld d,a                  ; D, E = position relative to the player in map units
        inc l
        ld a,(hl)
OBSY:   sub 0
        ld e,a
OBT1:   ld a,e                  ; +/- main axis of the octant +/- half of the other one >= -2
        sra a
OBT2:   nop
        add a,2
OBT3:   add a,d
        jp pe,OBS0
        jp p,OBS0
        ld hl,(OBSE+1)          ; behind him
        jr OBS7
OBS0:   ld a,d                  ; distance: |x| + |y|
        or a
        jp p,OBS2
        neg
OBS2:   ld b,a
        ld a,e
        or a
        jp p,OBS3
        neg
OBS3:   add a,b
        ld c,a                  ; C = distance
        ld hl,(OBSE+1)
OBS4:   ld a,l                  ; insert it behind all that are not farther away
        cp low(PEND)
        jr z,OBS5
        dec l
        ld b,(hl)
        ld a,l
        add a,PKEY-PEND
        ld l,a
        ld a,c
        cp (hl)
        jr nc,OBS6
        ld a,(hl)
        inc l
        ld (hl),a
        ld a,l
        sub PKEY-PEND
        ld l,a
        ld (hl),b
        dec l
        jr OBS4
OBS6:   ld a,l
        sub PKEY-PEND-1
        ld l,a
OBS5:   ld a,ixl
        ld (hl),a
        ld a,l
        add a,PKEY-PEND
        ld l,a
        ld (hl),c
OBSE:   ld hl,0
        inc l
        ld (hl),0
        ld a,l
        cp low(PEND+8)
        jr z,OBC2
OBS7:   ld a,(ix+7)
        or a
        jr nz,OBS1
OBC2:   ld a,0                  ; first byte of the wall list
        rla
        jr c,OBDONE             ; there are pillars: wait for the records in the list
        ld a,0FFh
        ld (OBBOX),a
OBFIRST:
        ld hl,PEND
OBL1:   ld a,(hl)
        or a
        jr z,OBDONE
        dec a
        jr z,OBL2               ; (1 = done)
        inc a
        ld ixl,a
        ld ixh,high(THINGS)
        ld a,(OBBOX)
        inc a
        jr z,OBGO
        call BEFORE
        jr nc,OBL2
OBGO:   ld (hl),1
        ld (OBNEXT+1),hl
        jp SW6W
OBNEXT: ld hl,0                 ; the thing is done
OBL2:   inc l
        jr OBL1
OBDONE: ld ixl,0
        jp SW6W
; is there a line parallel to an axis with the thing and the player on one side and the pillar on the other?  -> carry: yes.  Keeps HL
BEFORE: push hl
        ld a,ixl
        rrca
        rrca
        or low(CELLS)
        ld l,a
        ld h,high(CELLS)
        ld e,(hl)
        ld a,(OBSX+1)
        ld d,a
        ld bc,(OBBOX)
        call BEF1
        jr nz,BEF2
        inc l
        ld e,(hl)
        ld a,(OBSY+1)
        ld d,a
        ld bc,(OBBOX+2)
        call BEF1
        jr nz,BEF2
        scf                     ; (inside the box)
        pop hl
        ret
BEF2:   ccf
        pop hl
        ret
; ------------------------------------------------------------ draw it
; DE = log distance, BC = direction, IX -> thing
SPRITE:
        ld a,(TH)               ; angle to the right of the middle of the view
        ld l,a
        ld h,0
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,hl
        or a
        sbc hl,bc
        ld a,h
        and 0Fh
        ld h,a
        cp 8
        ex af,af'               ; carry: on the right side
        ld a,h
        cp 8
        jr c,TS1
        xor a
        sub l
        ld l,a
        ld a,10h
        sbc a,h
        ld h,a
TS1:    ld a,l
        sub 0C0h
        ld a,h
        sbc a,2
        jr nc,OBNEXT              ; more than 62 degrees
        push de
        push hl
        ex de,hl
        call LCOSDE
        pop de
        push hl                 ; -log cos
        ld hl,1024
        or a
        sbc hl,de
        ex de,hl
        call LCOSDE             ; -log sin
        ex de,hl
        pop hl
        push hl
        or a
        sbc hl,de
        ld de,896
        add hl,de
        EXPHL                   ; 64 * tangent
        sla e
        rl d                    ; D = distance from the middle in pixels
        ex af,af'
        ld a,130
        jr nc,TS3
        add a,d
        rra
        srl a
        jr TS4
TS3:    sub d
        rra
        sra a
TS4:    ld (TX4+1),a            ; (x + 2) / 4
        pop de
        pop hl
        or a
        sbc hl,de               ; HL = log of the depth
        ld d,h
        ld e,l
        add hl,hl
        add hl,de
        ld a,0A0h               ; scale = (2720 - 3 * log) / 64
        sub l
        ld l,a
        ld a,0Ah
        sbc a,h
        ld h,a
        add hl,hl
        add hl,hl
        ld a,5
        sub h
        jp p,TS5
        xor a                   ; very near
TS5:    cp 24
        jp nc,OBNEXT              ; too far away
        ld l,a
        ld h,THTAB
        ld b,(hl)               ; B = size * 2
        set 5,l
        ld a,(hl)
        ld (TPG1+1),a
        inc a
        ld (TPG2+1),a
        res 5,l
        set 6,l
        ld a,(hl)
        ld (TYP+1),a
        set 5,l
        ld c,(hl)
        ld a,b
        add a,0C0h
        ld l,a
TX4:    ld a,0
        sub (hl)
        ld d,a                  ; x of the left border / 4
        sra a
        ld (TCO+1),a
        ld a,d
        and 1
        or b
        or (ix+5)
        ld e,a                  ; E = tag
        ld a,(HF)               ; row of the picture at the horizon: rows - 2 * height of the eye above the floor / size of a row
        neg
        ld h,a
        ld a,b
        rrca
        rrca
        and 3
        ld b,0
        jr nz,TV1
        ld a,h
        add a,a
        ld h,a
        ld a,32
        ld b,40h                ; near things are bright
        jr TV4
TV1:    dec a
        ld a,16
        jr z,TV4
        ld a,h
        bit 2,e
        jr z,TV2                ; sizes 4 and 5
        add a,2
        sra a
        sra a
        ld h,a
        ld a,4
        jr TV4
TV2:    inc a
        sra a
        ld h,a
        ld a,8
TV4:    ld l,a
        sub h
        ld d,a                  ; D = that row
        ld a,c
        sub d
        ld (TYO+1),a
        ld (TYO2+1),a
        add a,l
        ld (TFI+1),a            ; its last row
        ld a,(ix+6)
        and 7
        or b
        ld (TINK+1),a
        ld a,d
        add a,a
        ld (TVH+1),a
; --- find the picture in the cache
        ld a,e
        ld (TTAG+1),a
        ld hl,CTAGS
        ld bc,16
        cpir
        jr nz,TNEW
        dec l
        ld a,l
        or 30h
        ld l,a
FCNT:   ld (hl),0
        res 5,l
        ld a,(hl)
        call CADDR
        jp TDRAW
; It is not there.  The cache is a ring: a new picture goes behind the last one.  Older ones that are in the way are dropped,
; but not those that belong to this frame.
TNEW:   ld a,(FCNT+1)
        ld c,a                  ; C = this frame
        ld hl,CNEXT
        ld b,16
TN1:    ld a,(hl)               ; an entry that is not in use
        inc a
        and 15
        ld (hl),a
        or 0B0h
        ld l,a
        ld a,(hl)
        cp c
        jr nz,TN2
        ld l,low(CNEXT)
        djnz TN1
        jp OBNEXT               ; (16 different pictures)
TN2:    ld a,l
        and 8Fh
        ld (TNE+1),a
        ld l,a
        ld (hl),0FFh
        ld a,(TTAG+1)
        ld l,a
        ld h,PICT+1
        ld a,(hl)
        rrca
        rrca
        and 3Fh
        ld (TNL+1),a
        ld iyl,2
        ld hl,CHEAD
        ld a,(hl)
TN3:    ld d,a                  ; D = begin
TNL:    add a,0
        cp CSIZE+1
        jr c,TN4
        dec iyl
        jp z,OBNEXT             ; no space
        xor a
        jr TN3
TN4:    ld e,a                  ; E = end
        ld l,low(CTAGS)
        ld b,16
TN5:    ld a,(hl)
        inc a
        jr z,TN7                ; nothing there
        set 4,l
        ld a,(hl)
        cp e
        jr nc,TN6               ; begins behind our end
        res 4,l
        set 5,l
        ld a,d
        cp (hl)
        jr nc,TN6               ; ends before our beginning
        set 4,l
        ld a,(hl)
        cp c
        jr z,TN8
        ld a,l                  ; it is in the way
        and 8Fh
        ld l,a
        ld (hl),0FFh
TN6:    ld a,l
        and 8Fh
        ld l,a
TN7:    inc l
        djnz TN5
TNE:    ld l,0                  ; the entry
TTAG:   ld a,0
        ld (hl),a
        set 4,l
        ld (hl),d
        res 4,l
        set 5,l
        ld (hl),e
        set 4,l
        ld (hl),c
        ld l,low(CHEAD)
        ld (hl),e
        ex af,af'
        ld a,d
        call CADDR
        ld (TFIX+1),hl
        jp TNCOPY
TN8:    res 4,l                 ; it is needed in this frame: go on behind it
        ld a,(hl)
        ld l,low(CHEAD)
        jp TN3
; back from bank 3: the addresses of the columns
TFIX:   ld hl,0
        ld a,h
        and 0Fh                 ; (the four highest bits of an address are the flags of the column)
        ld d,a
        ld e,l
        push hl
        inc hl
        ld b,(hl)
TX1:    inc hl
        inc hl
        inc hl
        ld a,(hl)
        add a,e
        ld (hl),a
        inc hl
        ld a,(hl)
        adc a,d
        ld (hl),a
        djnz TX1
        pop hl
; --- draw it
; HL = picture
TDRAW:
TCO:    ld a,0
        add a,(hl)
        ld c,a                  ; C = its first column, may be negative
        inc hl
        ld b,(hl)               ; B = columns
        inc hl
        ex de,hl
        ld a,(WX1)              ; clip it against the window of the sector
        rrca
        rrca
        rrca
        and 1Fh
        sub c
        jr z,TCL1
        jp m,TCL1
        ld l,a
        add a,c
        ld c,a
        ld a,b
        sub l
        jp z,OBNEXT
        jp c,OBNEXT
        ld b,a
        ld a,l
        add a,a
        add a,a
        add a,e
        ld e,a
        jr nc,TCL1
        inc d
TCL1:   ld a,(WX2)
        dec a
        rrca
        rrca
        rrca
        and 1Fh
        sub c
        jp c,OBNEXT
        inc a
        cp b
        jr nc,TCL2
        ld b,a
TCL2:   ld iyl,b                ; IYL = columns left
        push de
        exx
        pop hl                  ; HL' -> data of the column
TYP:    ld d,0                  ; D' = page of the row table
TFI:    ld e,0
        ld a,(de)
        ld (TFEET+1),a          ; screen row of the floor under its feet
        exx
        ld a,c
        ld (TFC+1),a
        ld (TSP+1),sp
TCOL:   ld h,FPAGE
        ld l,c
        ld a,(hl)
        and 0F8h
        jp z,TSKIP              ; closed
        ld b,a                  ; B = end of the window
        set 5,l
        ld d,(hl)               ; D = its first row
        exx
        ld a,(hl)
TYO:    add a,0
        ld e,a
        ld a,(de)               ; first row on the screen
        ex af,af'
        inc hl
        ld a,(hl)
TYO2:   add a,0
        ld e,a
        ld a,(de)               ; end
        inc hl
        exx
        ld iyh,a                ; IYH = its end, 255: cut off by the window
        cp b
        jr c,TC0
        ld iyh,255
        jr TC1
TC0:    ld b,a
TC1:    ex af,af'
        cp d
        jr nc,TC2
        ld a,d
TC2:    cp b
        jp nc,TSKIP2            ; nothing to be seen
        ld d,a                  ; rows D .. B-1
        ld l,a
        ADR0 RB9
        push hl
        ld a,d
TPG1:   ld h,0
        sra a
        ld l,a
        jp m,TLOW
        ld a,(hl)
        res 5,l
TC3:    ld e,(hl)               ; offset in the picture
        ld l,a
        push hl                 ; entry into the scaler
        ld a,e
TVH:    add a,0                 ; 2 * row
        exx
        add a,(hl)
        ld c,a
        inc hl
        ld a,(hl)
        ld (TFLG+1),a
        adc a,0
        and 0Fh
        or 70h                  ; (SLOTS = 7200h..7DFFh)
        ld b,a
        inc hl
        push bc                 ; address in the picture
        exx
        ld a,b
        cp 192
        jp z,TFULL
TPG2:   ld h,0
        sra a
        ld l,a
        jp m,TC4
        dec h
TC4:    ld l,(hl)
        push hl                 ; exit
        ld a,b
        or 0F8h
        ld l,a
        ld h,THTAB
        ld l,(hl)
        ld h,high(H_C0)
        push hl
        ld a,b
        add a,7
        and 0F8h
        ld b,a                  ; B = end of its lowest cell
TC5:    ld a,d
        and 7
        jr z,TC6
        add a,BLKT              ; black rows above it
        ld l,a
        ld h,ENTPG
        ld e,(hl)
        ld a,d
        and 0F8h
        ld l,a
        ADR0 RB10
        push hl
        ld l,e
        ld h,high(H_BLK1)
        push hl
TC6:    ld a,d
        and 0F8h
        ld e,a                  ; attributes of rows E .. B-1
        ld ixh,b                ; IXH = end of the cells that are touched
        ld l,c
        ld h,FPAGE
        bit 1,(hl)
        jp nz,TSHAR             ; the last cells of the window belong to a nearer step
TATT:   ld a,e
        sub b
        rra                     ; (there was a borrow)
        sra a                   ; - 2 * cells
        add a,low(ATTRE+1)
        ld l,a
        ld h,high(ATTRE)
        push hl
TINK:   ld h,0
        push hl
        ld a,e
        sub 64
        ld l,a
TAT:    ld h,16h
        add hl,hl
        add hl,hl
        ld a,l
        or c
        ld l,a
        push hl
        ld hl,H_ATTR
        push hl
TATT2:  ld b,ixh
TFLG:   ld a,0                  ; does the box of a neighbour stick out?
        and 0F0h
        jp nz,TROUND
TFLAT:  ld a,b
        sub e
        cp HIDE
        jr c,TOVER
        ld a,iyh
TFEET:  cp 0
        jr c,TOVER
; it stands on the floor and hides everything behind it: the window of this column ends at its head
        ld a,c
        or CB
        ld l,a
WB6:    ld h,WPAGE
        ld a,(hl)
        and 0F8h
        sub b
        jr z,TH1
        jr c,TH1
        rrca                    ; the floor in front of it
        rrca
        rrca
        ld h,a
        ld l,55h
        push hl
        ld l,b
        ADR0 RB11
        push hl
        ld hl,H_FLR
        push hl
        ld a,c
        or CB
        ld l,a
        ld a,(WB6+1)
        ld h,a
TH1:    ld b,ixh
        push bc                 ; what is known about the floor has to be restored after this frame
        push hl
        ld a,(hl)
        ld (hl),e
        set 6,l
        bit 7,(hl)
        jr nz,TH2
        set 7,(hl)
        res 5,l
        call FIRSTF
        ld (hl),a
TH2:    ld hl,H_SETH
        push hl
        ld h,FPAGE
        ld l,c
        set 5,l
        ld a,e
        cp (hl)
        res 5,l
        jr z,THCLS
        inc a
        ld (hl),a
        jr TNEXTC
THCLS:  ld (hl),1               ; nothing is left of the window
        ld a,(WB6+1)
        ld h,a
        ld (hl),e
        ld a,l
        or AI
        ld l,a
        ld (hl),80h
        jr TNEXTC
TOVER:  ld e,d
        ld d,ixh
        push de
        ld l,c
WB5:    ld h,WPAGE
        push hl
        ld hl,H_THG
        push hl
TNEXTC: inc c
        dec iyl
        jp nz,TCOL
TSP:    ld hl,0                 ; has a part of it been drawn?
        ld ixh,high(THINGS)
        or a
        sbc hl,sp
        jr z,TEND
        set 7,(ix+6)            ; it has been seen
        ld a,c
        cp 16
        jr c,TEND
TFC:    ld a,0
        cp 17
        jr nc,TEND
        bit 6,(ix+6)            ; the nearest living creature in the middle
        jr z,TEND
        ld hl,TARGET
        ld a,(hl)
        or a
        jr nz,TEND
        ld a,ixl
        ld (hl),a
TEND:   jp OBNEXT
TFULL:  ld hl,DUMMY             ; down to the end of the view: the scaler ends there by itself
        push hl
        ld hl,H_C0
        push hl
        jp TC5
TLOW:   inc h
        ld a,(hl)
        set 5,l
        jp TC3
TSKIP:  exx
        inc hl
        inc hl
        jr TSK3
TSKIP2: exx
TSK3:   inc hl
        inc hl
        exx
        jr TNEXTC
THEND:
