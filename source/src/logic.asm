; Bank 1: the game.  Runs once per picture, before the geometry phase; everything is scaled with the number of television frames
; that the last picture has taken (DT = 1..5).
; Positions of the player are kept in 1/512 map units (x and y: 16 bits), things stand on whole DU (1/16 of a map unit).
; The heights of floors and ceilings live in SECFL.  Doors are shutters on the line between two rooms: two more entries, one for each side, whose ceiling moves.
COSPG   equ 0DEh                ; 112 * cosine by direction
STATE   equ 0DFh                ; 8 bytes for every thing, at the same low address as its record in THINGS: state, timer, strength, direction, cell x, cell y, step,
                                ;   0: ghoul, 40h: matron
GRID    equ 0E0h                ; 128 x 64 cells of one map unit: room, shutter beside it, 0FFh = solid.  Its first bytes, by number: the room of such a cell

; states
ASLEEP  equ 1                   ; creature: has not seen the player yet
WALKING equ 2
STRIKES equ 3                   ; raises its arms, then hits or throws thorns
HURTS   equ 4
LYING   equ 5
BOX_    equ 8                   ; things to pick up: ammunition, health, the key, a weapon (their third byte: which one)
VIAL    equ 9
SKEY    equ 10
GUN     equ 11

WITHER  equ 9                   ; a dead creature is gone after so many of its turns (one turn: as many pictures as there are creatures)
; pictures * 16 of a creature: 0 and 10h = steps
P_STRIK equ 20h
P_LYING equ 30h
; messages
M_NONE  equ 0
M_DEMO  equ 1
M_BOX   equ 2                   ; four kinds of ammunition
M_VIAL  equ 6
M_KEY   equ 7
M_SEAL  equ 8
M_GUN   equ 9                   ; six weapons

WAKEUP  equ 17                  ; a sleeping creature wakes up when he is so many cells away
SPACEV  equ 14                  ; height that a body needs
STEPV   equ 4                   ; highest step

        jp LOGIC1
        jp START1
        jp MUSIC
; ------------------------------------------------------------ start of the program
START1: xor a
        out (0FEh),a            ; black border
        ld (FLIP),a
        ld (SCRB),a
        inc a
        ld (BUF),a              ; screen 0 is visible, draw to screen 1 first
        ld bc,1Fh               ; is there a Kempston joystick?  Its three upper bits are 0
        ld e,0
        ld d,32
ST1:    in a,(c)
        or e
        ld e,a
        dec d
        jr nz,ST1
        and 0E0h
        ld a,0
        jr nz,ST2
        inc a
ST2:    ld (KEMP),a
ST5:    ld hl,(TICKS)
        ld a,r
        or 1
        ld h,a
        ld (SEED),hl
        jp RESET
; ------------------------------------------------------------ a new game
RESET:  ld hl,DEMOF
        ld a,(hl)
        or a
        jr z,RS0
        ld (hl),1               ; the demonstration: always the same chance.  Its first picture: no key, one television frame
        xor a
        inc hl
        ld (hl),a
        inc hl
        inc a
        ld (hl),a
        ld hl,DEMOSEED
        ld (SEED),hl
RS0:    ld a,8
        ld (CRTURN),a
        ld a,low(DOORTAB)
        ld (DOORN),a
        ld (DOACT),a
        ld hl,ITHINGS           ; things and their states
        ld de,THINGS
        ld bc,256
        ldir
        ld de,STATE*256
        ld bc,256
        ldir
        push hl
        ld hl,STATE*256+4       ; the renderer needs their cells, too
        ld de,CELLS
        ld b,32
RS5:    ld a,(hl)
        ld (de),a
        inc l
        inc e
        ld a,(hl)
        ld (de),a
        inc e
        ld a,l
        add a,7
        ld l,a
        djnz RS5
        pop hl
        ld de,SECFL             ; floors and ceilings, first thing of every sector (32 of each: there is code between these tables)
        ld bc,32
        ldir
        ld e,low(SECFL)+40h
        ld c,32
        ldir
        ld de,SECOBJ
        ld c,32
        ldir
        ld de,POSX              ; the player
        ld bc,PLEND-POSX
        ldir
        ld hl,DOORTAB0
        ld de,DOORTAB
        ld bc,7*NDOORS
        ldir
        ld a,STARTEYE
        ld (EYE),a
        ld a,STARTSEC
        ld (SEC),a
        ld a,(DIR+1)
        ld (TH),a
        ld a,1
        ld (DT),a
        call PLACE
        ld hl,WPAGE*256         ; nothing is known about the two screens
        ld b,2
RS1:    ld l,CT
        ld c,32
RS2:    ld (hl),64
        inc l
        dec c
        jr nz,RS2
        ld l,CB
        ld c,32
RS3:    ld (hl),192
        inc l
        dec c
        jr nz,RS3
        ld l,AI
        ld c,32
RS4:    ld (hl),80h
        inc l
        dec c
        jr nz,RS4
        inc h
        djnz RS1
        ld a,(TICKS)
        ld (LASTT),a
        ld (LASTF),a
        add a,100               ; the moon waits for two seconds: the beginning has enough to do
        ld (MNEXT),a
        ld a,2
        ld (SKYR),a
        ld a,50h                ; all details
        ld (LOD),a
        ld a,128
        ld (MEANT),a
        xor a
        ld (NFR),a
        ld (TARGET),a
        call NOMSG
        ld a,1
        call TUNE
        jp WLOAD
; tune A shall be played, if he wants to hear music
SETTUNE:ld hl,MUTE
        and (hl)
        ld (MWANT),a
        ret
MKEY:   db 4
MUTE:   db 0FFh                 ; 0: he does not
; tune A begins at the next interrupt
TUNE:   call SETTUNE
        ld a,0FFh
        ld (MMODE),a
        ret

; ------------------------------------------------------------ one picture
LOGIC1: ld a,(TICKS)
        ld hl,LASTT
        ld b,(hl)
        ld (hl),a
        sub b
        jr nz,LO1
        inc a
LO1:    cp 6
        jr c,LO2
        ld a,5
LO2:    ld (DT),a
; the running mean of these times decides about the details: below 21 pictures per second the black slivers beside openings are left out,
; above 23 they come back
        cp 3
        jr c,LO5
        ld a,3
LO5:    add a,a
        add a,a
        add a,a
        add a,a
        ld c,a
        ld hl,MEANT             ; 3/4 of the old mean + 16 * DT
        ld a,(hl)
        rrca
        rrca
        and 3Fh
        ld b,a
        ld a,(hl)
        sub b
        add a,c
        ld (hl),a
        ld hl,LOD
        cp 155
        jr c,LO6
        ld (hl),0
LO6:    cp 132
        jr nc,LO7
        ld (hl),50h
LO7:    call INPUT
        ld a,(DEMOF)
        or a
        call nz,PLAYBACK
        jr c,NEWGAME
LO9:        ld a,(HEALTH)
        or a
        jr z,DEAD
        ld a,(SEC)
        cp EXITSEC
        jr z,WON
        ld a,1                  ; the song of the level
        call SETTUNE
        ld a,7Fh                ; M: music on and off
        in a,(0FEh)
        and 4
        ld hl,MKEY
        cp (hl)
        ld (hl),a
        jr z,LO11
        or a
        jr nz,LO11
        inc hl
        ld a,(hl)
        cpl
        ld (hl),a
LO11:
        call PLAYER
        call DOORS
        call CHOOSE
        call ARSENAL
        call PICKUP
LO3:    call CREATURES
LO4:    xor a                   ; (the renderer looks for the next one)
        ld (TARGET),a
        call FPS
        call BORDER
        call MOON
        call MSGTIME
        jp SHOW

; he has left through the gate
WON:    ld a,4
        call SETTUNE
        call ENDING
        jr c,NEWGAME
        jr LO4
; the player is down: the view sinks to the ground, then SPACE begins a new game
DEAD:   ld a,3
        call SETTUNE
        ld a,(DT)
        ld c,a
        call LOWER
        call ENDING
        jr c,NEWGAME
        ld a,(FLOORB)
        sub 80h-4
        ld c,a
        call EYETO
        jr LO3
NEWGAME:call RESET
        xor a
        ld (KEYS),a
        ld (WKEY),a
        jp LO9
; The demonstration: keys and time of every picture come from a recording, src/demo.asm.
; DEMOK: keys, or 3 + 4 * weapon, or 0FFh = end.  -> carry: begin a new game
PLAYBACK:
        ld a,(KEYS)             ; does somebody want to play?
        ld b,a
        xor a
        in a,(0FEh)
        cpl
        and 1Fh
        or b
        jr nz,PLB1
        ld a,(DEMOT)
        ld (DT),a
        ld a,(DEMOK)
        cp 0FFh                 ; the end: once more
        scf
        ret z
        ld c,a
        and 3                   ; left and right at the same time: the other bits choose a weapon
        cp 3
        ld a,c
        ld c,0
        jr nz,PLB2
        xor 3
        rrca
        rrca
        ld c,a
        xor a
PLB2:   ld (KEYS),a
        ld a,c
        ld (WKEY),a
        or a
        ret
PLB1:   xor a
        ld (DEMOF),a
        scf
        ret
; -> carry: SPACE has been pressed after a while
ENDING: ld hl,DEADT
        ld a,(DT)
        add a,(hl)
        jr nc,DE1
        ld a,255
DE1:    ld (hl),a
        cp 75
        ccf
        ret nc
        ld a,(KEYS)
        and 10h
        ret z
        scf
        ret

; ------------------------------------------------------------ keys -> KEYS: bit 0 right, 1 left, 2 back, 3 forward, 4 fire, 5 step left, 6 step right
INPUT:  ld e,0
        ld bc,0FBFEh            ; Q forward
        in a,(c)
        rra
        jr c,IN1
        set 3,e
IN1:    ld b,0FDh               ; A back
        in a,(c)
        rra
        jr c,IN2
        set 2,e
IN2:    ld b,0DFh               ; P right, O left
        in a,(c)
        rra
        jr c,IN3
        set 0,e
IN3:    rra
        jr c,IN4
        set 1,e
IN4:    ld b,7Fh                ; SPACE
        in a,(c)
        rra
        jr c,IN5
        set 4,e
IN5:    ld b,0FEh               ; Z, X: sideways
        in a,(c)
        rra
        ex af,af'               ; (carry: CAPS SHIFT is not pressed)
        ld b,0FEh
        in a,(c)
        rra
        rra
        jr c,IN6
        set 5,e
IN6:    rra
        jr c,IN7
        set 6,e
IN7:    ld b,0F7h               ; numbers: D = keys 1 to 5, A = 0, 9, 8, 7, 6
        in a,(c)
        cpl
        ld d,a
        ld b,0EFh
        in a,(c)
        cpl
        rra
        jr nc,IN8
        set 4,e                 ; 0: fire
IN8:    ld b,a
        ex af,af'
        ld a,b
        ld b,0
        jr c,IN20
        bit 4,d                 ; with CAPS SHIFT they are cursor keys: 5 left, 6 back, 7 forward, 8 right
        jr z,IN9
        set 1,e
IN9:    bit 1,a
        jr z,IN10
        set 0,e
IN10:   bit 2,a
        jr z,IN11
        set 3,e
IN11:   bit 3,a
        jr z,IN22
        set 2,e
        jr IN22
IN20:   and 8                   ; without: 1 to 6 choose a weapon
        ld b,6
        jr nz,IN22
        ld b,5
IN21:   bit 4,d
        jr nz,IN22
        sla d
        djnz IN21
IN22:   ld a,0BFh               ; ENTER: the next weapon
        in a,(0FEh)
        rra
        ld hl,ENTERP
        ld a,(hl)
        ld (hl),0
        jr c,IN23
        ld (hl),1
        or a
        jr nz,IN23              ; (it has to be released first)
        ld b,7
IN23:   ld a,b
        ld (WKEY),a
IN12:   ld a,(KEMP)
        or a
        jr z,IN13
        in a,(1Fh)
        and 1Fh
        or e
        ld e,a
IN13:   ld a,e
        ld (KEYS),a
        ret

; ------------------------------------------------------------ the player moves
PLAYER: ld a,(KEYS)
        ld c,a
        and 3                   ; turn: slowly at first, so that one can aim
        jr z,PT3
        cp 3
        jr z,PT3
        rra                     ; carry: right
        ld hl,TURNT
        ld a,(hl)
        jr nc,PT1
        ld de,-256
        cp 7
        jr c,PT2
        ld de,-660
        jr PT2
PT1:    ld de,256
        cp 7
        jr c,PT2
        ld de,660
PT2:    ld a,(DT)
        ld b,a
        add a,(hl)
        jr c,PT4
        ld (hl),a
PT4:    ld hl,(DIR)
PT5:    add hl,de
        djnz PT5
        ld (DIR),hl
        ld a,h
        ld (TH),a
        jr PM0
PT3:    xor a
        ld (TURNT),a
        ld a,80h                ; next turn begins in the middle of a step
        ld (DIR),a
PM0:    ld hl,0
        ld (VX),hl
        ld (VY),hl
        ld a,(DIR+1)            ; forward, back, left, right
        bit 3,c
        call nz,ADDV
        ld a,(DIR+1)
        add a,80h
        bit 2,c
        call nz,ADDV
        ld a,(DIR+1)
        add a,40h
        bit 5,c
        call nz,ADDV
        ld a,(DIR+1)
        sub 40h
        bit 6,c
        call nz,ADDV
        ld hl,(POSX)
        ld (OLDPX),hl
        ld hl,(POSY)
        ld (OLDPY),hl
        ld a,(FLOORB)
        ld (OLDF),a
        ld hl,(VX)              ; first along x, then along y: slides along walls
        ld a,h
        or l
        jr z,PM2
        call TIMESDT
        ld de,(POSX)
        add hl,de
        ld de,(POSY)
        call BOX
        jr c,PM2
        ld (POSX),hl
        ld (FLOORB),a
PM2:    ld hl,(VY)
        ld a,h
        or l
        jr z,PM3
        call TIMESDT
        ld de,(POSY)
        add hl,de
        ex de,hl
        ld hl,(POSX)
        call BOX
        jr c,PM3
        ld (POSY),de
        ld (FLOORB),a
PM3:
; where is he now?
PLACE:  ld hl,(POSX)
        ld a,h
        srl a
        ld (PCX),a
        call HALFDU
        ld (PX),hl
        ld hl,(POSY)
        ld a,h
        srl a
        ld (PCY),a
        call HALFDU
        ld (PY),hl
        ld a,(PCX)
        ld l,a
        ld a,(PCY)
        call CELL
        ld a,(hl)
        cp 0FFh
        jr z,PL1
        ld l,a                  ; (in front of a shutter: the room of this cell)
        ld h,GRID
        ld a,(hl)
        ld (SEC),a
PL1:    ld hl,DIAGTAB           ; a cell that is cut by a diagonal opening belongs to one side of it: is he on the other one?
        ld b,NDIAG
PD1:    ld a,(SEC)
        cp (hl)
        inc hl
        push hl
        jr nz,PD5
        ld a,(hl)
        inc hl
        ld e,(hl)
        inc hl
        ld d,(hl)               ; DE = where the line is
        inc hl
        ld c,(hl)               ; C = what lies beyond
        ld hl,(PX)
        push de
        ld de,(PY)
        rra                     ; x - y or x + y?  (carry: minus)
        jr nc,PD2
        xor a
        sbc hl,de
        jr PD3
PD2:    add hl,de
PD3:    pop de
        or a
        sbc hl,de
        jr nz,PD4
        ld hl,(PX)              ; never exactly on the line: from there one could not look through
        inc hl
        inc hl
        ld (PX),hl
        ld h,a
PD4:    bit 7,h
        jr nz,PD5
        ld a,c
        ld (SEC),a
PD5:    pop hl
        ld de,4
        add hl,de
        djnz PD1
        ld a,(FLOORB)           ; the eye follows the floor
        sub 80h-11
        ld c,a
EYETO:  ld a,(EYE)              ; at most one unit per television frame, C = goal
        ld e,a
        ld a,c
        sub e
        jr z,EY3
        ld b,a
        ld a,(DT)
        jp m,EY1
        cp b
        jr c,EY2
        ld a,b
        jr EY2
EY1:    neg
        cp b                    ; both negative
        jr nc,EY2
        ld a,b
EY2:    add a,e
        ld e,a
EY3:    ld a,(SEC)              ; stay below the ceiling
        or low(SECFL)+40h
        ld l,a
        ld h,high(SECFL)
        ld a,(hl)
        sub 2
        ld d,a
        sub e
        jp p,EY4
        ld e,d
EY4:    ld a,e
        ld (EYE),a
        ret
; position in 1/512 -> half DU, odd
HALFDU: rept 4
        srl h
        rr l
        endm
        set 0,l
        ret
; A = cell y, L = cell x -> HL = address in the grid
CELL:   srl a
        jr nc,CE1
        set 7,l
CE1:    or GRID
        ld h,a
        ret
; add a step in direction A
ADDV:   ld l,a
        ld h,COSPG
        ld a,(hl)
        ld e,a
        rla
        sbc a,a
        ld d,a
        ld a,l
        ld hl,(VX)
        add hl,de
        ld (VX),hl
        sub 40h                 ; sine
        ld l,a
        ld h,COSPG
        ld a,(hl)
        ld e,a
        rla
        sbc a,a
        ld d,a
        ld hl,(VY)
        add hl,de
        ld (VY),hl
        ret
TIMESDT:ld a,(DT)
        ld b,a
        ex de,hl
        ld hl,0
TD1:    add hl,de
        djnz TD1
        ret
; Can the player stand at HL, DE?  Looks at the four cells around him, one map unit away.  -> carry: no;  A = highest floor + 80h.  Keeps HL, DE
BOX:    push hl
        push de
        ld a,h
        srl a
        ld l,a
        ld a,d
        srl a
        call CELL
        ld de,-129
        add hl,de
        ld bc,00FFh             ; B = highest floor, C = lowest ceiling (+ 80h)
        call BOX1
        inc hl
        inc hl
        call BOX1
        ld de,254
        add hl,de
        call BOX1
        inc hl
        inc hl
        call BOX1
        ld a,c                  ; enough space?
        sub b
        jr c,BOXNO
        cp SPACEV
        jr c,BOXNO
        ld a,(FLOORB)           ; step too high?
        add a,STEPV
        cp b
        ld a,b
        pop de
        pop hl
        ret
BOX1:   ld a,(hl)
        cp 0FFh
        jr z,BOXSOL
        or low(SECFL)
        ld e,a
        ld d,high(SECFL)
        ld a,(de)
        add a,80h
        cp b
        jr c,BX1
        ld b,a
BX1:    ld a,e
        or 40h
        ld e,a
        ld a,(de)
        add a,80h
        cp c
        ret nc
        ld c,a
        ret
BOXSOL: pop de                  ; return address
BOXNO:  pop de
        pop hl
        scf
        ret

; ------------------------------------------------------------ doors: [sector] [cell x] [cell y] [locked] [floor] [height when open]
; Record: [its ceiling: low byte of the address in SECFL] [where it is going] [floor] [top] [x] [y] [locked].   (The table does not cross a page.)
DOORS:  ld a,(DOORN)            ; two of them look for the player, all others only go on moving
        call DOLOOK
        call DOLOOK
        ld (DOORN),a
        ld a,(DT)               ; four units per television frame: the pictures with a half open shutter are the most expensive ones
        add a,a
        add a,a
        ld (DOSP1+1),a
        ld (DOSP2+1),a
        ld hl,DOACT             ; does one of them move?
        ld a,(hl)
        or a
        ret z
        ld (hl),0
        ld hl,DOORTAB
        ld d,high(SECFL)
        ld b,NDOORS
DO1:    ld e,(hl)
        inc l
        ld a,(de)
        cp (hl)
        jr nz,DOMOVE
DO2:    ld a,l
        add a,6
        ld l,a
        djnz DO1
        ret
DOMOVE: sub (hl)
        jp m,DOUP
        ld c,a                  ; C = how far down
DOSP1:  ld a,0
        cp c
        jr c,DO3
        ld a,c
DO3:    neg
        jr DO5
DOUP:   neg
        ld c,a
DOSP2:  ld a,0
        cp c
        jr c,DO5
        ld a,c
DO5:    ld c,a
        ld (DOACT),a
        ld a,(de)
        add a,c
        ld (de),a               ; as it is seen from both rooms
        inc e
        ld (de),a
        jr DO2
; is the player near?  A = low byte of a record -> A = the next one
DOLOOK: ld c,a
        add a,4
        ld l,a
        ld h,high(DOORTAB)
        ld a,(PCX)
        sub (hl)
        add a,DOORDIST
        cp 2*DOORDIST+1
        jr nc,DLSHUT
        inc l
        ld a,(PCY)
        sub (hl)
        add a,DOORDIST
        cp 2*DOORDIST+1
        jr nc,DLSHUT
        inc l
        ld a,(hl)
        or a
        jr z,DLOPEN
        ld a,(SKULLS)
        or a
        jr z,DLLOCK
        ld (hl),0
DLOPEN: ld l,c
        ld e,(hl)
        ld d,high(SECFL)
        inc l
        ld b,l
        inc l
        ld a,(de)               ; it begins to open
        cp (hl)
        inc l
        ld a,(hl)
        ld l,b
        jr nz,DL1
        cp (hl)
        jr z,DLNEXT
        ld (hl),a
        ld a,S_DOOR
        call SOUND1
        jr DL2
DL1:    cp (hl)
        jr z,DLNEXT
        ld (hl),a
DL2:    ld a,1
        ld (DOACT),a
        jr DLNEXT
DLLOCK: ld a,8                  ; the key is missing: its window blinks for some pictures
        ld (WANTED),a
        ld a,(MSGN)
        cp M_SEAL
        jr z,DLSHUT
        ld a,M_SEAL
        call SAY
        ld a,S_SEALED
        call SOUND1
DLSHUT: ld l,c
        inc l
        ld b,l
        inc l
        ld a,(hl)
        ld l,b
        jr DL1
DLNEXT: ld a,c
        add a,7
        cp low(DOORTAB)+7*NDOORS
        ret nz
        ld a,low(DOORTAB)
        ret

; ------------------------------------------------------------ all creatures.  They are the first things in the list
CREATURES:
        ld hl,STATE*256+8
        ld de,8
        ld b,LASTJ/8-1
CR1:    ld a,(hl)
        sub WALKING
        cp HURTS-WALKING+1
        jr c,CRACT              ; awake
CRNX:   add hl,de
        djnz CR1
        ld a,(CRTURN)           ; all others take turns, one in each picture
        add a,8
        cp LASTJ
        jr nz,CRT1
        ld a,8
CRT1:   ld (CRTURN),a
        ld l,a
        ld ixl,a
        ld ixh,high(THINGS)
        ld a,(hl)
        dec a
        jr z,CRSLEEP
        cp LYING-1
        ret nz
        inc l                   ; dead: it dries up, then it is gone
        dec (hl)
        ld a,(hl)
        cp 2
        jr nz,CRT2
        ld (ix+6),2
        ret
CRT2:   or a
        ret nz
        dec l
        ld (hl),a
        jp UNLINK
CRSLEEP:bit 7,(ix+6)            ; asleep: it wakes up when he sees it and is not far away.  So they come one after the other
        ret z
        res 7,(ix+6)
        push hl
        call FAR
        pop hl
        ld a,c
        cp WAKEUP
        ret nc
        ld (hl),WALKING
        inc l
        ld (hl),0
        ld a,l                  ; its voice
        or 7
        ld l,a
        ld a,(hl)
        or a
        ld a,S_CRY
        jp z,SOUND1
        ld a,S_SHRIEK
        jp SOUND1
CRACT:  ld e,a
        ld a,l
        ld ixl,a
        ld ixh,high(THINGS)
        ld a,e
        or a
        jp z,CRWALK
        dec a
        jr z,CRSTRIKE
; it has been hit
        inc l
        ld a,(DT)
        ld c,a
        ld a,(hl)
        sub c
        ld (hl),a
        jr nc,CRNEXT
CRWAKE: ld (hl),0               ; HL -> timer
        dec l
        ld (hl),WALKING
        xor a
        call ITSPIC
CRNEXT: res 7,(ix+6)
        ld a,ixl
        ld l,a
        ld h,STATE
        ld a,LASTJ
        sub l
        rrca
        rrca
        rrca
        ld b,a
        ld de,8
        jp CRNX
; the arms are up
CRSTRIKE:
        inc l
        ld a,(DT)
        ld c,a
        ld a,(hl)
        sub c
        ld (hl),a
        jr nc,CRNEXT
        push hl
        dec l
        call FAR
        ld b,0
        ld a,d
        cp 4
        jr nc,CS1
        ld a,e
        cp 4
        ld b,8                  ; a blow
        jr c,CS2
CS1:    bit 7,(ix+6)            ; it throws bones or fire: only if it sees him, and not always
        jr z,CS3
        call RND
        and 31
        cp c
        jr c,CS3
        ld b,3
CS2:    ld a,ixl
        or 7
        ld l,a
        ld h,STATE
        ld a,(hl)               ; a matron hits harder
        rrca
        rrca
        rrca
        rrca
        add a,b
        ld b,a
        call RND
        and 3
        add a,b
        call OUCH
CS3:    pop hl
        jr CRWAKE
; on its way
CRWALK: inc l
        ld a,(DT)
        ld c,a
        ld a,(hl)
        sub c
        ld (hl),a
        jr nc,CW1
        call AIM                ; new direction, perhaps an attack
        ld a,ixl
        ld l,a
        ld h,STATE
        ld a,(hl)
        cp WALKING
        jr nz,CRNEXT
CW1:    ld a,ixl                ; stands still when it is close enough, and nobody can walk through it
        ld l,a
        ld h,STATE
        call FAR
        ld a,d
        or e
        cp 4
        jr nc,CW4
        cp 3
        call c,BUMP
        jp CRNEXT
CW4:    ld a,ixl
        or 6
        ld l,a
        ld h,STATE
        ld a,(DT)               ; two pictures
        add a,(hl)
        ld (hl),a
        and 8
        add a,a
        inc l
        or (hl)
        dec l
        ld (ix+5),a
        ld a,l
        xor 5                   ; -> direction
        ld l,a
        ld a,(hl)
        add a,a
        add a,a
        ld e,a
        ld d,0
        ld hl,WAYS
        add hl,de
        ld a,(DT)
        ld e,a
        bit 0,(hl)              ; diagonal?
        inc hl
        push hl
        ld hl,SPEEDS
        jr z,CW2
        ld hl,SPEEDD
CW2:    add hl,de
        ld c,(hl)               ; C = DU
        pop hl
        ld b,0                  ; B: has it moved?
        ld a,(hl)               ; x: 1, 0, -1
        inc hl
        push hl
        or a
        call nz,GOX
        pop hl
        ld a,(hl)
        or a
        call nz,GOY
        ld a,b
        or a
        jr nz,CW3
        ld a,ixl                ; stuck: try another direction soon
        inc a
        ld l,a
        ld h,STATE
        ld (hl),6
        inc l
        inc l
        call RND
        and 7
        ld (hl),a
CW3:    jp CRNEXT

; one step along x.  A = 1 or -1, C = distance
GOX:    ld l,(ix+0)
        ld h,(ix+1)
        call AHEAD              ; -> HL = new position, D = cell in front of it, E = new cell
        push hl
        ld a,ixl
        or 5
        ld l,a
        ld h,STATE
        ld a,(hl)               ; cell y
        ld l,d
        call CELL
        call PASS
        pop hl
        ret c
        ld (ix+0),l
        ld (ix+1),h
        inc b
        ld a,ixl
        or 4
        ld l,a
        ld h,STATE
        jr GO1
GOY:    ld l,(ix+2)
        ld h,(ix+3)
        call AHEAD
        push hl
        ld a,ixl
        or 4
        ld l,a
        ld h,STATE
        ld a,(hl)               ; cell x
        ld l,a
        ld a,d
        call CELL
        call PASS
        pop hl
        ret c
        ld (ix+2),l
        ld (ix+3),h
        inc b
        ld a,ixl
        or 5
        ld l,a
        ld h,STATE
GO1:    ld a,(hl)
        cp e
        ret z
        ld (hl),e               ; another cell: also another sector?
        ld a,l
        and 1
        ld d,a
        ld a,ixl
        rrca
        rrca
        or d
        or low(CELLS)
        ld l,a
        ld h,high(CELLS)
        ld (hl),e
        ld h,STATE
        ld a,ixl
        or 4
        ld l,a
        ld e,(hl)
        inc l
        ld a,(hl)
        ld l,e
        call CELL
        ld a,(hl)
        cp 0FFh
        ret z
        ld l,a
        ld h,GRID
        ld a,(hl)
        cp (ix+4)
        ret z
; IX goes to sector A
RELINK: ld e,a
        call UNLINK
        ld (ix+4),e
        ld a,e
        or low(SECOBJ)
        ld l,a
        ld h,high(SECOBJ)
        ld a,(hl)
        ld (ix+7),a
        ld a,ixl
        ld (hl),a
        ret
UNLINK: ld a,(ix+4)
        or low(SECOBJ)
        ld l,a
        ld h,high(SECOBJ)
        ld d,ixl
UL1:    ld a,(hl)
        cp d
        jr z,UL2
        or 7
        ld l,a
        ld h,high(THINGS)
        jr UL1
UL2:    ld a,(ix+7)
        ld (hl),a
        ret
; HL = position, A = 1 or -1, C = distance -> HL = new position, D = cell 12 DU in front of it, E = its own cell.  Keeps BC
AHEAD:  rla
        jr c,AH1
        ld e,c
        ld d,0
        add hl,de
        push hl
        ld de,12
        jr AH2
AH1:    ld a,c
        neg
        ld e,a
        ld d,0FFh
        add hl,de
        push hl
        ld de,-12
AH2:    push hl
        add hl,de
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,hl
        ld d,h
        pop hl
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,hl
        ld e,h
        pop hl
        ret
; may a creature enter the cell at HL?  -> carry: no.  Keeps BC, DE
PASS:   ld a,(hl)
        cp 0FFh
        scf
        ret z
        cp (ix+4)               ; same sector
        ret z
        push de
        or low(SECFL)
        ld l,a
        ld h,high(SECFL)
        ld d,(hl)               ; D = its floor
        set 6,l
        ld a,(hl)
        sub d
        cp SPACEV               ; too low, or a closed door
        jr c,PA1
        ld a,(ix+4)
        or low(SECFL)
        ld l,a
        ld a,(hl)
        sub d
        add a,STEPV
        cp 2*STEPV+1            ; it neither climbs nor jumps
        ccf
PA1:    pop de
        ret
; the player and the creature stand close together: has he come nearer?  Then he stays where he was
BUMP:   ld hl,(OLDPX)
        ld de,(OLDPY)
        call GAP
        push hl
        ld hl,(POSX)
        ld de,(POSY)
        call GAP
        pop de
        or a
        sbc hl,de
        ret nc
        ld hl,(OLDPX)
        ld (POSX),hl
        ld hl,(OLDPY)
        ld (POSY),hl
        ld a,(OLDF)
        ld (FLOORB),a
        jp PLACE
; HL, DE = position -> HL = |dx| + |dy| to the thing at IX, in 1/512 map units
GAP:    push de
        ld e,(ix+0)
        ld d,(ix+1)
        call GAP1
        pop de
        push hl
        ex de,hl
        ld e,(ix+2)
        ld d,(ix+3)
        call GAP1
        pop de
        add hl,de
        ret
GAP1:   ex de,hl
        rept 5
        add hl,hl
        endm
        ex de,hl
        or a
        sbc hl,de
        ret nc
        xor a
        sub l
        ld l,a
        sbc a,a
        sub h
        ld h,a
        ret

; ------------------------------------------------------------ where to?  Every now and then a creature looks for the player
AIM:    ld a,ixl
        ld l,a
        ld h,STATE
        call FAR
        ld a,d                  ; close enough for a blow?
        or e
        cp 4
        jr c,AIMHIT
        bit 7,(ix+6)
        jr z,AIM1
        call RND
        and 63
        add a,c
        cp 36
        jr nc,AIM1
AIMHIT: ld a,ixl
        ld l,a
        ld h,STATE
        ld (hl),STRIKES
        inc l
        ld (hl),14
        ld a,S_STRIKE
        call SOUND1
        ld a,P_STRIK
        jr ITSPIC
DEADPIC:ld a,P_LYING
        call ITSPIC
        res 6,(ix+6)
        ret
; IX -> creature: picture A of its kind, in its own colour
ITSPIC: ld c,a
        ld a,ixl
        or 7
        ld l,a
        ld h,STATE
        ld b,(hl)
        ld a,b
        add a,c
        ld (ix+5),a
        ld a,b
        rlca
        rlca
        rlca
        add a,44h               ; ghouls are green, matrons yellow, and it can be a target
        ld c,a
        ld a,(ix+6)
        and 80h
        or c
        ld (ix+6),a
        ret
AIM1:   ld a,d                  ; |dx| >= 2 * |dy|: straight along x
        srl a
        cp e
        jr nc,AIMX
        ld a,e
        srl a
        cp d
        jr nc,AIMY
        ld hl,DIAGS
        ld e,b
        ld d,0
        add hl,de
        ld e,(hl)
        jr AIM2
AIMX:   ld e,0
        bit 0,b
        jr z,AIM2
        ld e,4
        jr AIM2
AIMY:   ld e,2
        bit 1,b
        jr z,AIM2
        ld e,6
AIM2:   call RND                ; sometimes a little to the side
        ld d,a
        and 7
        ld a,e
        jr nz,AIM3
        bit 3,d
        jr z,AIM4
        inc a
        inc a
AIM4:   dec a
        and 7
AIM3:   ld e,a
        ld a,ixl
        inc a
        ld l,a
        ld h,STATE
        ld a,d
        and 15
        add a,10
        ld (hl),a
        inc l
        inc l
        ld (hl),e
        ret
DIAGS:  db 1,3,7,5
WAYS:   db 0,1,0,0              ; diagonal?, x, y
        db 1,1,1,0
        db 0,0,1,0
        db 1,-1,1,0
        db 0,-1,0,0
        db 1,-1,-1,0
        db 0,0,-1,0
        db 1,1,-1,0
SPEEDS: db 0,1,2,4,5,6          ; DU by number of television frames
SPEEDD: db 0,1,2,3,3,4

; ------------------------------------------------------------ things to pick up: those in the sector of the player
PICKUP: ld a,(SEC)
        or low(SECOBJ)
        ld l,a
        ld h,high(SECOBJ)
PK0:    ld a,(hl)
        or a
        ret z
        ld l,a
        ld h,STATE
        ld c,(hl)
        bit 3,c
        jr z,PKNEXT
        or 4
        ld l,a
        ld a,(PCX)              ; |dx| < 2 and |dy| < 2
        sub (hl)
        inc a
        cp 3
        jr nc,PKNEXT
        inc l
        ld a,(PCY)
        sub (hl)
        inc a
        cp 3
        jr c,PKHERE
PKNEXT: ld a,l
        or 7
        ld l,a
        ld h,high(THINGS)
        jr PK0
PKHERE: ld a,l
        and 0F8h
        ld ixl,a
        ld ixh,high(THINGS)
        or 2
        ld l,a
        ld h,STATE
        ld b,(hl)               ; B = which kind
        ld a,c
        sub BOX_
        jr z,PKBOX
        dec a
        jr z,PKVIAL
        dec a
        jr z,PKKEY
        ld a,b                  ; a weapon: he takes it into his hands
        ld (WNEXT),a
        ld c,a
        inc b
        ld a,80h
PK1:    rlca
        djnz PK1
        ld hl,OWNED
        or (hl)
        ld (hl),a
        ld a,2
        ld (WSELD),a
        ld a,c
        add a,M_GUN
        call SAY
        ld a,c
        add a,a
        ld e,a
        ld d,0
        ld hl,GIFTS
        add hl,de
        ld b,(hl)               ; there is something in it
        inc hl
        ld a,(hl)
        jr PKAMMO
PKBOX:  ld a,b
        add a,M_BOX-1
        call SAY
        ld e,b
        ld d,0
        ld hl,BOXES-1
        add hl,de
        ld a,(hl)
PKAMMO: ld e,b                  ; A = how much, B = of which ammunition
        ld d,0
        ld hl,AMMO
        add hl,de
        add a,(hl)
        cp 200
        jr c,PK2
        ld a,199
PK2:    ld (hl),a
        ld a,2
        ld (AMMOD),a
        jr PKDONE
PKVIAL: ld hl,HEALTH
        ld a,(hl)
        cp 100
        ret nc                  ; not needed
        add a,25
        cp 100
        jr c,PK3
        ld a,100
PK3:    ld (hl),a
        ld a,2
        ld (HEALTHD),a
        ld a,M_VIAL
        jr PKSAY
PKKEY:  ld hl,SKULLS
        inc (hl)
        ld a,2
        ld (SKULLD),a
        ld a,M_KEY
        call SAY
        ld a,S_KEY
        jr PKSND
PKSAY:  call SAY
PKDONE: ld a,S_TAKE
PKSND:  call SOUND1
        ld a,ixl
        ld l,a
        ld h,STATE
        ld (hl),0
        jp UNLINK

; ------------------------------------------------------------ messages in the lowest line.  A = number.  Keeps BC
SAY:    ld (MSGN),a
        ld a,100
        ld (MSGT),a
SAY2:   ld a,2
        ld (MSGD),a
        ret
MSGTIME:ld hl,MSGT              ; after two seconds it is gone
        ld a,(hl)
        or a
        ret z
        ld a,(DT)
        ld c,a
        ld a,(hl)
        sub c
        jr c,NOMSG
        ld (hl),a
        ret nz
NOMSG:  xor a
        ld (MSGT),a
        ld a,(DEMOF)
        or a
        jr z,NM1
        ld a,M_DEMO
NM1:    ld (MSGN),a
        jr SAY2

; ------------------------------------------------------------ the player loses A points
OUCH:   ld c,a
        ld hl,HEALTH
        ld a,(hl)
        or a
        ret z
        sub c
        jr nc,OU1
        xor a
OU1:    ld (hl),a
        ld a,2
        ld (HEALTHD),a
        ld a,8
        ld (REDT),a
        ld a,S_OUCH
        jp SOUND1
BORDER: ld hl,REDT              ; the border flashes red
        ld a,(DT)
        ld c,a
        ld a,(hl)
        sub c
        jr nc,BO1
        xor a
BO1:    ld (hl),a
        or a
        jr z,BO2
        ld a,2
BO2:    out (0FEh),a
        ret
RND:    push hl
        ld hl,(SEED)
        ld a,h
        rra
        ld a,l
        rra
        xor h
        ld h,a
        ld a,l
        rra
        ld a,h
        rra
        xor l
        ld l,a
        xor h
        ld h,a
        ld (SEED),hl
        pop hl
        ret

; ------------------------------------------------------------ pictures per second: counts for two seconds
FPS:    ld hl,NFR
        inc (hl)
        ld a,(TICKS)
        ld hl,LASTF
        sub (hl)
        cp 100
        ret c
        ld a,(TICKS)
        ld (hl),a
        ld hl,NFR
        ld a,(hl)
        ld (hl),0
        srl a
        ld c,0
        jr nc,FP1
        ld c,5
FP1:    ld b,0FFh
FP2:    inc b
        sub 10
        jr nc,FP2
        add a,10
        ld hl,FPSN
        ld (hl),b
        inc hl
        ld (hl),a
        inc hl
        ld (hl),c
        ld a,2
        ld (FPSD),a
        ret

; ------------------------------------------------------------ everything outside of the 3D view.  These commands are written first and drawn last
SHOW:   ld (SHSP+1),sp
        ld sp,LISTTOP
        ld hl,H_END
        push hl
        ld a,(BUF)
        rrca
        ld (BUFBIT),a           ; 80h: second screen
; the sky: sparks (not while the machine is too slow), moon.  Neither under a roof nor when the game is over
        ld b,0
        ld a,(DEADT)
        or a
        jr nz,SH30
        ld a,(SEC)
        add a,low(SECFL)+40h
        ld l,a
        ld h,high(SECFL)
        ld a,(hl)
        cp SKYH
        jr nz,SH30
        ld a,(TICKS)
        rrca                    ; the sparks rise by two rows every 8 television frames
        rrca
        and 3Eh
        or 0C0h
        ld b,a
        ld a,(LOD)              ; 50h or 0
        or a
        jr nz,SH30
        ld b,40h
SH30:   ld a,b
        ld (SKYT),a
; numbers
        ld a,(HEALTHD)
        or a
        jr z,SH1
        dec a
        ld (HEALTHD),a
        ld a,(HEALTH)
        ld de,HEALTHA
        call NUMBER
SH1:    ld a,(AMMOD)            ; ammunition of the weapon in his hands
        or a
        jr z,SH2
        dec a
        ld (AMMOD),a
        ld hl,(WREC)
        ld e,(hl)
        ld d,0
        ld hl,AMMO
        add hl,de
        ld b,(hl)
        ld a,e
        or a
        ld de,AMMOA
        jr z,SH20
        ld a,b
        call NUMBER
        jr SH2
SH20:   ld a,10                 ; the blade needs none
        call CHAR2
        ld a,10
        call CHAR2
        ld a,10
        call CHAR2
SH2:    ld a,(WSELD)            ; its picture, and the numbers of the weapons
        or a
        jp z,SH23
        dec a
        ld (WSELD),a
        ld hl,(WREC)
        ld a,(hl)
        add a,a
        add a,ICONS
        ld (SH21+1),a
        ld de,ICONA
        call CHAR2
SH21:   ld a,0
        inc a
        call CHAR2
        ld hl,(WREC)
        ld a,(hl)
        add a,a
        add a,a
        ld e,a
        ld d,0
        ld ix,ICONINK           ; its four cells have their own colours
        add ix,de
        ld hl,ICONATT
        ld a,(BUFBIT)
        or h
        ld h,a
        ld b,4
SH22:   ld de,ATTRE-1
        push de
        ld d,(ix+0)
        push de
        push hl
        ld de,H_ATTR
        push de
        inc ix
        inc l
        bit 0,b
        jr z,SH28
        ld de,30                ; the lower two
        add hl,de
SH28:   djnz SH22
        ld a,(BUFBIT)
        or high(WNUMATT)
        ld h,a
        ld l,low(WNUMATT)
        ld a,(OWNED)
        ld e,a
        ld a,(WEAP)
        ld c,a
        ld b,NWEAP
SH24:   ld d,1                  ; dark blue: he does not have it
        srl e
        jr nc,SH25
        ld d,47h
SH25:   ld a,c
        dec c
        or a
        jr nz,SH26
        ld d,46h                ; yellow: in his hands
SH26:   ld ix,ATTRE-1
        push ix
        push de
        push hl
        ld ix,H_ATTR
        push ix
        inc l
        djnz SH24
SH23:   ld hl,WANTED            ; the window of the key blinks when a gate asks for it
        ld a,(hl)
        or a
        jr z,SH3
        dec (hl)
        ld a,(TICKS)
SH3:    and 8
        ld b,a
        ld a,(SKULLS)
        or a
        jr z,SH4
        ld b,8
SH4:    ld a,(SKULLB)           ; does it have to change?
        cp b
        jr z,SH5
        ld a,b
        ld (SKULLB),a
        ld a,2
        ld (SKULLD),a
SH5:    ld a,(SKULLD)
        or a
        jr z,SH6
        dec a
        ld (SKULLD),a
        ld de,KEYA
        ld a,(SKULLB)
        or a
        ld a,10
        jr z,SH27
        ld a,11
        call CHAR2
        ld a,12
        call CHAR2
        jr SH6
SH27:   call CHAR2
        ld a,10
        call CHAR2
SH6:    ld a,(FPSD)
        or a
        jr z,SH7
        dec a
        ld (FPSD),a
        ld de,FPSA
        ld a,(FPSN)
        call CHAR1
        ld a,(FPSN+1)
        call CHAR1
        ld a,FSTOP
        call CHAR1
        ld a,(FPSN+2)
        call CHAR1
SH7:    ld a,(MSGD)             ; a line of text at the bottom: 24 characters, the text in the middle
        or a
        jr z,SH14
        dec a
        ld (MSGD),a
        ld a,(MSGN)
        ld e,a
        ld d,0
        ld hl,MSGTAB
        add hl,de
        ld e,(hl)
        ld hl,MSGS
        add hl,de               ; (all of them within 256 bytes)
        ld de,TEXTA
        ld b,(hl)               ; B = spaces before it
        inc hl
        ld c,24
SH15:   ld a,b
        or a
        jr z,SH16
        dec b
        jr SH17
SH16:   ld a,(hl)
        or a
        jr z,SH17
        inc hl
        jr SH18
SH17:   ld a,FSPACE
SH18:   ld (SH19+1),hl
        call CHAR1
SH19:   ld hl,0
        dec c
        jr nz,SH15
SH14:   ld a,(DEADT)            ; a message
        or a
        jr z,SH8
        ld hl,MSGWON
        ld a,(HEALTH)
        or a
        jr nz,SH11
        ld hl,MSGDEAD
SH11:   call MESSAGE
SH8:    call WSHOW
SH9:    ld (LISTT),sp
SHSP:   ld sp,0
        ret
; A = 0..199 at DE, three digits
NUMBER: ld b,0FFh
NU1:    inc b
        sub 100
        jr nc,NU1
        add a,100
        ld c,0FFh
NU2:    inc c
        sub 10
        jr nc,NU2
        add a,10
        ld (NU3+1),a
        ld a,b
        or a
        jr nz,NU4
        ld b,10                 ; no leading zeros
        ld a,c
        or a
        jr nz,NU4
        ld c,10
NU4:    ld a,c
        ld (NU5+1),a
        ld a,b
        pop hl                  ; (return address: nothing may stay on the stack)
        ld (NU6+1),hl
        ld hl,NU7
        ld (C2R+1),hl
        jr CH2
NU7:    ld hl,NU8
        ld (C2R+1),hl
NU5:    ld a,0
        jr CH2
NU8:    ld hl,(NU6+1)
        ld (C2R+1),hl
NU3:    ld a,0
        jr CH2
NU6:    jp 0
; a picture of 8 x 16 pixels at DE: A = 0..9, 10: blank, 11, 12: the key, from 13 on: ammunition
CHAR2:  pop hl
        ld (C2R+1),hl
CH2:    ld l,a
        ld h,0
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,hl
        ld bc,DIGITS
        add hl,bc
        ld a,(BUFBIT)
        or d
        ld d,a
        push hl
        push de
        ld bc,H_CHR
        push bc
        ld bc,8
        add hl,bc
        push hl
        ld hl,32
        add hl,de
        push hl
        ld hl,H_CHR
        push hl
        inc e
C2R:    jp 0
; one character of 8 x 8 pixels in our own typeface: A = its number (0..9: numerals).  Its picture goes into the list
CHAR1:  pop hl
        ld (C1R+1),hl
        ld l,a
        ld h,0
        add hl,hl
        add hl,hl
        add hl,hl
        push bc
        ld bc,FONT+7
        add hl,bc
        ld a,(BUFBIT)
        or d
        ld d,a
        pop bc
        ld (C1B+1),bc
        rept 4
        ld b,(hl)
        dec hl
        ld c,(hl)
        dec hl
        push bc
        endm
C1B:    ld bc,0
        push de
C1H:    ld hl,H_CHI
        push hl
        inc e
C1R:    jp 0
; HL -> lines: address on the screen lo, hi, text, 0;  0, 0 = end
MESSAGE:pop de
        ld (MSR1+1),de
        ld de,H_BIG
        ld (C1H+1),de
MS1:    ld e,(hl)
        inc hl
        ld d,(hl)
        inc hl
        ld a,d
        or e
        jr z,MSR
MS2:    ld a,(hl)
        inc hl
        or a
        jr z,MS1
        ld (MS3+1),hl
        call CHAR1
MS3:    ld hl,0
        jr MS2
MSR:    ld de,H_CHI
        ld (C1H+1),de
MSR1:   jp 0

        include "arsenal.asm"
        include "moon.asm"
        include "../build/music.inc"
        include "music.asm"
; ------------------------------------------------------------ variables
        if ($ and 0FFh)+7*NDOORS > 255
        ds 100h-($ and 0FFh)
        endif
DOORTAB:ds 7*NDOORS
DOORN:  db low(DOORTAB)        ; the next one that looks for the player
DOACT:  db 1                    ; not 0: a door may be moving
CRTURN: db 8                    ; the creature whose turn it is
KEMP:   db 0
KEYS:   db 0
WKEY:   db 0                    ; 1..6: this weapon, 7: the next one
ENTERP: db 0                    ; ENTER is still pressed
BUFBIT: db 0                    ; 80h while pictures for the second screen are made
MSGN:   db 0                    ; message in the lowest line, how long it stays, on how many screens it has to be written
MSGT:   db 0
MSGD:   db 0
WREC:   dw 0                    ; record of the weapon
WPTR:   dw 0,0,0                ; the cells of its three pictures
WHEAD:  ds 48                   ; and their outlines
WREST:  dw 0                    ; the packed data of the second and third one
DEMOSEED equ 4711
DT:     db 0
LASTT:  db 0
LASTF:  db 0
MEANT:  db 128                  ; running mean of DT * 64
NFR:    db 0
FPSN:   db 0,0,0
SEED:   dw 1
VX:     dw 0
VY:     dw 0
OLDPX:  dw 0
OLDPY:  dw 0
OLDF:   db 0
VBTP:   db 0
PCX:    db 0                    ; cell of the player: two bytes in this order
PCY:    db 0
; these are copied from the level at the start of a game
POSX:   dw 0
POSY:   dw 0
DIR:    dw 0                    ; direction * 256
FLOORB: db 0                    ; height of the floor under the player + 80h
HEALTH: db 0
SKULLS: db 0                    ; he has the key
KILLS:  db 0
TURNT:  db 0
DEADT:  db 0
REDT:   db 0
WANTED: db 0
SKULLB: db 0
WEAP:   db 0                    ; the weapon in his hands, the one he wants, those that he has
WNEXT:  db 0
OWNED:  db 0
WOFF:   db 0                    ; how many cells it has been lowered
WTIM:   db 0
WPIC:   db 0
AMMO:   db 0,0,0,0,0
HEALTHD:db 0                    ; what has to be printed: on how many screens
SKULLD: db 0
FPSD:   db 0
AMMOD:  db 0
WSELD:  db 0
SHOWN:  db 0,0                  ; what the weapon looks like on each of the screens
PLEND:
        include "../build/level.inc"