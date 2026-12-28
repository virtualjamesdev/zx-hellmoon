; Bank 1, part of logic.asm: the six weapons
; WEAP = the one in his hands (0..5), WNEXT = the one he wants, OWNED = a bit for each that he has
; AMMO = five counters: the first one belongs to the blade and stays 0; bullets, shells, bombs, souls
; WOFF = cells it has been lowered (7: out of sight), WTIM = television frames until it can be used again
; WPIC = picture: 0 at rest, 1 flash, 2 a second one (the shotgun is loaded again)
; Record of a weapon (level.inc): ammunition, how much of it, pause;  flash while WTIM >= this, second picture while WTIM < this and >= this;
;   damage near, farther away, far;  range;  0 one target, 1 all around it, 2 all that he sees;  sound
WRECLEN equ 12
NWEAP   equ 6
; ------------------------------------------------------------ once per picture
ARSENAL:ld ix,(WREC)
        ld hl,WTIM
        ld a,(DT)
        ld c,a
        ld a,(hl)
        sub c
        jr nc,AR1
        xor a
AR1:    ld (hl),a
        ld b,a                  ; B = pause that is left
        ld hl,WEAP
        ld a,(WNEXT)
        cp (hl)
        jr z,AR3
        ld a,b                  ; another one: first this shot has to be finished, then the weapon goes down
        or a
        jr nz,ARPIC
        call LOWER
        ret nz
        ld a,(WNEXT)
        ld (WEAP),a
        ld a,S_ARM
        call SOUND1
        jp WLOAD
AR3:    ld hl,WOFF              ; it comes up
        ld a,(hl)
        or a
        jr z,AR5
        cp 7
        call z,WLREST           ; still out of sight: the rest of its pictures
        ld hl,WOFF
        ld a,(DT)
        ld c,a
        ld a,(hl)
        sub c
        jr nc,AR4
        xor a
AR4:    ld (hl),a
        ret
AR5:    or b
        jr nz,ARPIC
        ld a,(KEYS)
        and 10h
        call nz,SHOOT
        ld ix,(WREC)
ARPIC:  ld a,(WTIM)
        ld b,0
        cp (ix+3)
        jr c,AR6
        inc b
        jr AR7
AR6:    cp (ix+4)
        jr nc,AR7
        cp (ix+5)
        jr c,AR7
        ld b,2
AR7:    ld a,b
        ld (WPIC),a
        ret
; C = cells: the weapon goes down -> Z: it is out of sight
LOWER:  xor a
        ld (WPIC),a
        ld hl,WOFF
        ld a,(hl)
        add a,c
        cp 7
        jr c,LW1
        ld a,7
LW1:    ld (hl),a
        cp 7
        ret
; ------------------------------------------------------------ the trigger.  IX -> record
SHOOT:  ld e,(ix+0)
        ld d,0
        ld hl,AMMO
        add hl,de
        ld a,(hl)
        sub (ix+1)
        jr c,SHEMPTY
        ld (hl),a
        ld a,2
        ld (AMMOD),a
        ld a,(ix+2)
        ld (WTIM),a
        ld a,(ix+11)
        call SOUND1
        ld a,(ix+10)
        or a
        jr z,HIT
        dec a
        jp z,BOMB
; the soul lamp burns everything that he sees
        ld hl,STATE*256+8
SO1:    ld a,l
        ld iyl,a
        ld iyh,high(THINGS)
        bit 7,(iy+6)
        call nz,HITL
        ld a,iyl
        add a,8
        ld l,a
        ld h,STATE
        cp LASTJ
        jr nz,SO1
        ret
SHEMPTY:ld a,S_EMPTY            ; nothing left: the best one of the others that works
        call SOUND1
        ld a,10
        ld (WTIM),a
        ld hl,BESTW
SE1:    ld a,(hl)
        inc hl
        push hl
        call AVAIL
        pop hl
        jr c,SE1                ; (the blade always works)
        ld a,c
        ld (WNEXT),a
        ret
BESTW:  db 2,3,1,0
; the nearest creature in the middle of the picture gets it
HIT:    ld a,(TARGET)
        or a
        ret z
        ld l,a
        ld h,STATE
; L = thing: damage by its distance, if it is in range
HITL:   push hl
        call FAR                ; C = distance
        pop hl
        ld a,c
        cp (ix+9)
        ret nc
        cp 9
        ld c,(ix+6)
        jr c,DAMAGE
        cp 18
        ld c,(ix+7)
        jr c,DAMAGE
        ld c,(ix+8)
; HL -> state of a thing, C = strength of the hit
DAMAGE: ld a,(hl)
        dec a
        cp HURTS
        ret nc                  ; not alive
        push ix
        ld a,l
        ld ixl,a
        ld ixh,high(THINGS)
        inc l
        ld (hl),7               ; so long it is hurt
        inc l
        ld a,(hl)
        sub c
        jr c,DM1
        ld (hl),a
        jr z,DM1
        dec l
        dec l
        ld (hl),HURTS
        ld a,(ix+6)             ; it glows white
        or 7
        ld (ix+6),a
        ld a,S_PAIN
        jr DM2
DM1:    dec l
        ld (hl),WITHER
        dec l
        ld (hl),LYING
        call DEADPIC
        ld hl,KILLS
        inc (hl)
        ld a,S_FALL
DM2:    pop ix
        jp SOUND1
; the bomb: everything around the target, also himself if he stands too close
BOMB:   ld a,(TARGET)
        or a
        ret z
        ld l,a
        ld h,STATE
        push hl
        call FAR
        pop hl
        ld a,c
        cp (ix+9)
        ret nc
        cp BLAST/2
        jr nc,BO3
        neg                     ; the closer the worse
        add a,BLAST/2
        add a,a
        add a,a
        push hl
        call OUCH
        pop hl
BO3:    ld a,l
        or 4
        ld l,a
        ld e,(hl)               ; E, D = its cell
        inc l
        ld d,(hl)
        ld hl,STATE*256+8
BO4:    push de
        push hl
        call FARDE              ; C = distance from there
        pop hl
        ld a,c
        cp BLAST
        jr nc,BO5
        add a,a
        neg
        add a,(ix+6)
        ld c,a
        push hl
        call DAMAGE
        pop hl
BO5:    pop de
        ld a,l
        add a,8
        ld l,a
        cp LASTJ
        jr nz,BO4
        ret
BLAST   equ 7                   ; so many cells
; HL -> state of a thing -> C = |dx| + |dy| in cells, D = |dx|, E = |dy|, B: bit 0: the player is on the side of smaller x, bit 1: of smaller y
FAR:    ld de,(PCX)
FARDE:  ld a,l                  ; the same from cell E, D
        or 4
        ld l,a
        ld b,0
        ld a,e
        sub (hl)
        jr nc,FA1
        neg
        inc b
FA1:    ld e,a
        inc l
        ld a,d
        sub (hl)
        jr nc,FA2
        neg
        set 1,b
FA2:    ld d,e
        ld e,a
        add a,d
        ld c,a
        ret
; ------------------------------------------------------------ choosing.  (WKEY) = number key 1..6, 7 = the next one that works
CHOOSE: ld a,(WKEY)
        or a
        ret z
        cp 7
        jr z,CH3
        dec a
        call AVAIL
        ret c
CH1:    ld a,c
        ld (WNEXT),a
        ret
CH3:    ld a,(WNEXT)
CH4:    inc a
        cp NWEAP
        jr c,CH5
        xor a
CH5:    call AVAIL
        jr nc,CH1
        ld a,c
        jr CH4
; A = weapon -> carry: he does not have it, or nothing to load it with;  C = A
AVAIL:  ld c,a
        ld b,a
        inc b
        ld a,(OWNED)
AV1:    rra
        djnz AV1
        ccf
        ret c
        ld a,c
        call RECORD
        ld e,(hl)
        ld d,0
        inc hl
        ld b,(hl)
        ld hl,AMMO
        add hl,de
        ld a,(hl)
        cp b
        ret
; A = weapon -> HL = its record
RECORD: add a,a
        add a,a
        ld e,a
        add a,a
        add a,e
        ld e,a
        ld d,0
        ld hl,WRECS
        add hl,de
        ret
; ------------------------------------------------------------ the pictures of the weapon -> buffer in bank 7: first the one at rest,
WLOAD:  ld a,2
        ld (WSELD),a
        ld (AMMOD),a
        ld a,(WEAP)
        push af
        call RECORD
        ld (WREC),hl
        pop af
        add a,a
        ld e,a
        ld hl,WPACKED
        add hl,de
        ld a,(hl)
        inc hl
        ld h,(hl)
        ld l,a
        ld de,WBUF
        ld bc,WHEADL
        call WLD
        ld hl,SCRATCH           ; where the cells of the three pictures are, and their outlines
        ld de,WPTR
        ld bc,WHEADL
        ldir
        xor a                   ; draw it completely on both screens
        ld (SHOWN),a
        ld (SHOWN+1),a
        ld (VBTP),a
        ret
; the others with the next picture, while it is still out of sight
WLREST: ld hl,(WREST)
        ld de,(WPTR+2)
        ld bc,0
; HL = packed data in bank 3: without the first BC bytes they go to DE in bank 7
WLD:    push hl
        ld hl,SCRATCH
        add hl,bc
        exx                     ; HL' = first byte, DE' = where it goes
        ld hl,WLCODE            ; bank 1 is not there meanwhile: this runs in the memory of the display list
        ld de,8000h
        ld bc,WLCEND-WLCODE
        ldir
        pop hl
        call 8000h
        ld (WREST),hl           ; the next packed data
        ret
PAGEIN  macro n,lab
        di
        ld a,(SCRB)
lab:    or 50h+n
        out (0FDh),a
        ei
        endm
; next bit of a number that says whether it goes on -> carry
GOESON  macro
        local GO1
        add a,a
        jr nz,GO1
        ld a,(hl)               ; the next eight bits
        inc hl
        rla
GO1:
        endm
WLCODE: PAGEIN 3,WLBK3
        ld de,SCRATCH           ; unpack (lz.py)
        ld bc,-1
        ld (WL3+1-WLCODE+8000h),bc
        ld a,80h                ; (no bits yet)
WL1:    ld bc,1                 ; so many bytes as they are
        GOESON
        call c,WL6-WLCODE+8000h
        ldir
        add a,a
        jr c,WL4
        ld c,1                  ; copy with the last distance
        GOESON
        call c,WL6-WLCODE+8000h
WL2:    push hl
WL3:    ld hl,-1
        add hl,de
        ldir
        pop hl
        add a,a
        jr nc,WL1
WL4:    ld c,(hl)               ; new distance, 0 = end
        inc hl
        inc c
        dec c
        jr z,WL7
        dec b
        ld (WL3+1-WLCODE+8000h),bc
        ld bc,1
        GOESON
        call c,WL6-WLCODE+8000h
        inc bc
        jr WL2
WL6:    add a,a                 ; the rest of a number (up to 255)
        rl c
        GOESON
        jr c,WL6
        ret
WL7:    push hl
        push de
        PAGEIN 7,WLBK7
        exx
        pop bc                  ; end of the data
        ld a,c
        sub l
        ld c,a
        ld a,b
        sbc a,h
        ld b,a
WL8:    rept 9                  ; (whole cells)
        ldi
        endm
        jp pe,WL8-WLCODE+8000h
        PAGEIN 1,WLBK1
        pop hl
        ret
WLCEND:
        if WLCEND-WLCODE > 256
        error 'WLCODE'
        endif
SCRATCH equ 8100h
; ------------------------------------------------------------ last part of SHOW: the weapon on the screen
WSHOW:  pop hl
        ld (WSR+1),hl
        ld a,(WOFF)             ; what should be seen: 1 + picture + 4 * cells
        add a,a
        add a,a
        ld hl,WPIC
        add a,(hl)
        inc a
        ld hl,VBTP
        cp (hl)
        jr z,WS1
        ld (hl),a
        call WPROF
WS1:    ld hl,H_WEDG            ; the slopes beside it lie over the view, so they are drawn in every picture
        push hl
        ld a,(VBTP)
        ld c,a
        ld a,(BUF)
        ld e,a
        ld d,0
        ld hl,SHOWN
        add hl,de
        ld a,(hl)               ; what is there, 0 = something else
        cp c
        jr z,WSR
        ld (hl),c
        ld (WS5+1),a
        ld a,e
        add a,WPAGE             ; its columns and their neighbours: nothing is known about the floor
        ld h,a
        ld d,high(VBT)
        ld l,CB+WEAPX-1
WS2:    ld a,l
        add a,VBTL-CB
        ld e,a
        ld a,(de)
        ld (hl),a
        set 6,l                 ; CB -> AI
        ld (hl),80h
        res 6,l
        inc l
        ld a,l
        cp CB+WEAPX+WEAPW+1
        jr nz,WS2
        dec c
        ld a,c
        ld (WS6+1),a
        and 3
        jr z,WS5
        call WHERE              ; flash or second picture: its own cells lie over the picture at rest, so they are drawn last
        push ix
        pop iy
        call WCELLS
WS5:    ld a,0                  ; what was there?
        ld iy,WHEAD
        or a
        jr z,WS7
        dec a
        ld b,a
WS6:    xor 0
        and 0FCh
        jr nz,WS7               ; it has moved
        ld a,b
        and 3
        jr z,WSR                ; at rest
        call WHERE              ; only the cells that were covered by that picture
        push ix
        pop iy
WS7:    xor a
        call WHERE
        call WCELLS
WSR:    jp 0
; A = picture -> IX = its outline, DE = its cells in bank 7.  Keeps IY, B
WHERE:  add a,a
        ld e,a
        ld d,0
        ld hl,WPTR
        add hl,de
        add a,a
        add a,a
        add a,a
        ld e,(hl)
        inc hl
        ld d,(hl)
        push de
        ld e,a
        ld d,0
        ld ix,WHEAD
        add ix,de
        pop de
        ret
; Cells of the picture IX, DE in the rows of the picture IY -> commands
WCELLS: pop hl
        ld (WCR+1),hl
        ld a,(WOFF)
        ld (WC5+1),a
        neg
        add a,7
        ld (WC3+1),a
        ld (WC4+1),a
        ld a,(BUFBIT)
        or 48h
        ld (WC6+1),a
        ld c,WEAPX+20h          ; C = address of row 0 on the screen, low byte
WC1:    ld h,(ix+0)
        ld a,(iy+0)
        cp h
        jr nc,WC2
        ld a,h
WC2:    ld b,a                  ; B = first row
        ld a,(iy+1)
WC3:    cp 0
        jr c,WC7
WC4:    ld a,0
WC7:    sub b
        jr z,WC8
        jr c,WC8
        push af                 ; cells
        ld a,b
        sub h
        ld l,a                  ; * 9
        add a,a
        add a,a
        add a,a
        add a,l
        ld l,a
        ld h,0
        add hl,de
        push hl                 ; where they are
        ld a,b
WC5:    add a,0
        rrca
        rrca
        rrca
        add a,c
        ld l,a
WC6:    ld h,48h
        push hl                 ; and where they go
        ld hl,H_PIC
        push hl
WC8:    ld a,(ix+1)             ; next column
        sub (ix+0)
        ld l,a
        add a,a
        add a,a
        add a,a
        add a,l
        ld l,a
        ld h,0
        add hl,de
        ex de,hl
        inc ix
        inc ix
        inc iy
        inc iy
        inc c
        ld a,c
        cp WEAPX+20h+WEAPW
        jr nz,WC1
WCR:    jp 0
; The outline of the picture that is wanted -> end of the view by column, and a table of slopes for its stair steps
WPROF:  ld ix,WHEAD
        ld a,(WPIC)
        add a,a
        add a,a
        add a,a
        add a,a
        ld e,a
        ld d,0
        ld iy,WHEAD
        add iy,de
        ld hl,VBT+WEAPX
        ld a,(WOFF)
        ld e,a
WP1:    ld a,(iy+0)             ; the higher one of the two pictures
        ld d,a
        ld a,(ix+0)
        cp d
        jr c,WP2
        ld a,d
WP2:    add a,e
        cp 7
        jr c,WP3
        ld a,7
WP3:    add a,a
        add a,a
        add a,a
        add a,136
        ld (hl),a
        inc ix
        inc ix
        inc iy
        inc iy
        inc l
        ld a,l
        cp VBTL+WEAPX+WEAPW
        jr nz,WP1
        ld de,WEDGET            ; [address of the lowest of 8 rows, low byte] [masks lo] [hi]
        ld l,VBTL+WEAPX-1
WP4:    ld b,(hl)
        inc l
        ld c,l
        ld a,(hl)
        sub b                   ; this column and the next one
        jr z,WP8
        jr c,WP5
        ld b,(hl)               ; the next one is lower: the slope is in its column and falls to the right
        ld iyl,MASKS/256+1
        jr WP6
WP5:    neg
        dec c
        ld iyl,MASKS/256
WP6:    push af                 ; height of the step
        ld a,b
        add a,a
        add a,a
        add a,c
        sub 32+VBTL
        ld b,a                  ; the row above it
        pop af
        cp 16
        ld c,6                  ; masks of a slope of 8 rows
        jr c,WP7
        ld c,LONGW              ; 16 rows: the lower half first
        call WPU
        ld a,b
        sub 32
        ld b,a
        ld a,c
        add a,8
        ld c,a
WP7:    call WPU
WP8:    ld a,l
        cp VBTL+WEAPX+WEAPW
        jr nz,WP4
        xor a
        ld (de),a
        ret
WPU:    ld a,b
        ld (de),a
        inc e
        ld a,c
        ld (de),a
        inc e
        ld a,iyl
        ld (de),a
        inc e
        ret
