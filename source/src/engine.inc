; Memory map and constants shared by all parts.
; Bank 2 (always at 8000h): display list, scalers, masks, draw handlers, arrays, stack, interrupt handler
; Bank 6 (C000h): map, sector walk.   Bank 0: walls.   Bank 4: texture columns.
; Banks 5 and 7: the two screens, and textures behind them.  Bank 7 stays paged in while drawing.
LONGW   equ 0F0h                ; in a page of MASKS: 16 rows of slope for the weapon
WEDGET  equ 087D0h              ; slopes beside the weapon (arsenal.asm, gap.asm): 48 bytes
LISTTOP equ 087D0h              ; the display list grows down from here to 8000h; the 512 bytes below that are kept free as
LISTEND equ 07E00h              ; a reserve for extreme views (contended memory, a bit slower)
LISTMIN equ 08070h              ; no further walls once the list has grown down to this address
FLATSC  equ 08800h              ; scaler for materials that change only across the wall: upper page, lower page
LINES   equ 08A00h              ; code of lines.asm: lower ends of the columns, sloped edges
EDGES   equ 08E00h              ; tables for sloped edges, texture of the steps
SCALERS equ 09400h
SCALE0  equ SCALERS             ; two rows for each row of the texture
MASKS   equ 0B400h              ; two pages: pixels on the left / right side of a slope
HANDLERS equ 0B600h
WPAGE   equ 0BAh                ; what is known about the columns of each screen buffer (one page each):
CT      equ 0                   ;   everything above this row is black
CB      equ 20h                 ;   clean floor from this row on
AI      equ 60h                 ;   all cells between the top and CB have this attribute; bit 7: only those above row AE; 80h = unknown;
                                ;   bit 3: (while the list is made) a step covers the lower end of this column;
                                ;   0: (while the list is made) a lintel hangs in this column
AE      equ 40h
SECOBJ  equ 0BA80h              ; by sector: its nearest thing (low byte of the address in THINGS), 0 = none
SECFL   equ 0BB80h              ; by sector: height of the floor; 40h further: of the ceiling
THINGS  equ 07100h              ; 32 things of 8 bytes: x, y (in DU), sector, picture * 16, ink (bit 7: has been seen, bit 6: can be a target), next one in the same sector
                                ; (0 = none).  Number 0 is not used
CELLS   equ 070C0h              ; by number of the thing: x, y in whole map units
SLOTS   equ 07200h              ; cache for the pictures of things: 3 KB
FPAGE   equ 0BCh                ; window of each column in this frame:
WB      equ 0                   ;   its end; bit 0: something nearer covers a part of the column;  1 = closed
WT      equ 20h                 ;   its first row
VBTL    equ 40h                 ;   (low byte of the next one)
VBT     equ 0BC40h              ;   end of the view by column (above HUD and weapon), 1 outside
VARS    equ 0BD00h
QUEUE   equ VARS+80h            ; sectors to visit: sector, x1, x2, - (22 entries)
MAINSP  equ VARS+0D8h
ISTACK  equ 0BF40h              ; (BE00h..BF00h: interrupt vector table)
STACK   equ 0BFBEh

; variables
PX      equ VARS+0              ; position in half DU, always odd
PY      equ VARS+2
TH      equ VARS+4              ; view direction, 256 per turn
EYE     equ VARS+5              ; eye height
SEC     equ VARS+6              ; sector of the player
BUF     equ VARS+7              ; back buffer 0/1
X1V     equ VARS+8              ; position in DU + 1
Y1V     equ VARS+10
UQ      equ VARS+12             ; texture offset by wall direction (4)
QHEAD   equ VARS+16
QTAIL   equ VARS+18
HC      equ VARS+20             ; heights relative to the eye: own ceiling, own floor, neighbour's ceiling and floor
HF      equ VARS+21
HNC     equ VARS+22
HNF     equ VARS+23
C1      equ VARS+28             ; first and last open column of the wall
C2      equ VARS+29
XL      equ VARS+30             ; the wall's pixel range
XR      equ VARS+31
NB      equ VARS+32
WTEX    equ VARS+33             ; texture, wall ends
A2SAV   equ VARS+34
LISTP   equ VARS+36             ; finished display list
WX1     equ VARS+40             ; window of the sector
WX2     equ VARS+41
; parameters of a wall for bank 4
TPB8    equ VARS+42             ; relative direction of the wall
TPSB    equ VARS+43             ; log scale, 32 per octave
TPUF    equ VARS+44             ; texture offset at the foot point
TPLC    equ VARS+45             ; level constant
TPLD    equ VARS+46             ; log distance / 2 + table base
TPUL    equ VARS+48             ; texture offset of a diagonal wall: address in the table of bank 4
TPH     equ VARS+50             ; row of the texture at the horizon, negative; next byte: constant that is added
WFAR    equ VARS+52             ; the wall's farthest open column
WN      equ VARS+53             ; number of columns
FSPEC   equ VARS+54             ; farthest and nearest column: 0 normal, 1 with a line, 80h leave it open, 81h black out our part
NSPEC   equ VARS+55
FMASK   equ VARS+56             ; pixels to keep
NMASK   equ VARS+57
ETOP    equ VARS+58             ; upper edge: row * 256 (one step before the farthest column), step per column
ETOPS   equ VARS+60
EBOT    equ VARS+62             ; lower edge
EBOTS   equ VARS+64
FSTAMP  equ VARS+66
LOD     equ VARS+24             ; details: 50h = all of them, 0 = no black slivers beside openings, and edges are sloped only from STEEP+1 on
STEEPV  equ VARS+25             ;   STEEP or STEEP+1
TPROW   equ VARS+68             ; position in the direction tables of bank 4
OLDX    equ VARS+70             ; position of the last frame
OLDY    equ VARS+72
VX1     equ VARS+74             ; the view: first pixel, last pixel + 1
VX2     equ VARS+75
LISTT   equ VARS+76             ; the walk goes on below the commands that are in the list already
TICKS   equ VARS+78             ; counts television frames
FLIP    equ VARS+79             ; 1: the back buffer is finished, show it with the next interrupt
PEND    equ VARS+84             ; things of the current sector that are still to be drawn (8), 0 = end
PKEY    equ VARS+100            ;   and how far away they are
OBBOX   equ VARS+94             ; the pillar in question: x0, x1, y0, y1;  FFh = none
OBLIST  equ VARS+98             ; the walk goes on here
TARGET  equ VARS+81             ; the nearest thing in the middle of the view (low byte of its address), 0 = none
SCRB    equ VARS+80             ; visible screen: 0 or 8 (bit 3 of the paging port)
TPLIT   equ VARS+116            ; 40h: this wall is bright
BSLOPE  equ VARS+124            ; its lower edge is sloped: number of cells above its end that have the colour of the floor, else 0;  next byte: 1 = but level in the farthest column
SLPK    equ VARS+126            ;   from which row on its table hides the texture: last row of the wall + first byte, AND second byte
TSLN    equ VARS+117            ; the upper edge of a solid wall is sloped: rows in a column (2..8), + 8 if it falls to the right, else 0
SLROWS  equ VARS+118            ; the upper edge of a step is sloped: rows of its table on the screen, else 0
SLHALF  equ VARS+119            ;   half its height in a column
SLSH    equ VARS+120            ;   0..3: 1, 2, 4 or 8 rows on the screen for each row of the table
SLTAB   equ VARS+122            ;   the table
SOUND   equ 0BAC0h              ; second part of the interrupt handler: music
FLUSH   equ 0
CORNER  equ 1
SILH    equ 2
WALKC   equ 0F900h              ; code of bank 6
WALLC   equ 0E800h              ; code of bank 0
TEXC    equ 0F400h              ; code of bank 4
GAMEC   equ 0C000h              ; code of bank 1
LOGIC   equ GAMEC
GAME0   equ GAMEC+3
DEMOWAIT equ 2304              ; so many television frames after the title has appeared the demonstration begins
MUSICV  equ GAMEC+6             ; called by the interrupt handler
WALLRET6 equ WALKC+3
WPORT1  equ WALLC+3
COPYC   equ 0FE00h              ; code of bank 3
TFRAME  equ TEXC
TSOLID  equ TEXC+3
TLINTEL equ TEXC+6
TSTEP   equ TEXC+9
STEEP   equ 2                   ; an edge that falls by so many rows in a byte column is drawn as a sloped line
SHADEP  equ 05Bh                ; bank 5: pairs of bytes for materials without rows; its last words: mean brightness of the others
STEPLEN equ 132                 ; texture of the steps: for edges in even rows, then for those in odd rows
STEPTX  equ SCALERS-4-2*STEPLEN
GAPC    equ 0FE10h              ; bank 7: code of gap.asm
SKYC    equ 0F440h              ; bank 7: the sky, code and tables;  second piece: behind gap.asm
SKYT    equ VARS+112            ; the sky: bit 7: sparks, bit 6: moon, bits 0..5: how far the sparks have risen
DEMOF   equ VARS+108            ; the demonstration: 0 = nobody is watching it, 1 = it is about to begin, 2 = it is running
DEMOK   equ VARS+109            ;   the keys of the next picture
DEMOT   equ VARS+110            ;   and how many television frames it lasts
DEMOC   equ 0F71Dh              ; code of bank 6 for it, between two tables
DEMOTIME equ 0F041h             ;   and the times
SKYNEW  equ VARS+113            ;   not 0: a wall has coloured a whole column, also the cells above it
SKYR    equ VARS+114            ;   for so many pictures nothing is known about the moon on the screen
; the moon (moon.asm).  (0E0h..0FFh)
MIDS    equ VARS+0E0h           ; numbers of the 4 columns of its picture, between two blank ones
MFL     equ VARS+0E6h           ;   which columns have cells in the colour of the iris
MJK     equ VARS+0E7h           ;   the next column that is made: 0..8, 9 = all of them are finished, 10 = it can be seen
MOLD    equ VARS+0E8h           ;   the same for the last picture (MIDS + 8)
MDST    equ VARS+0EEh           ;   where the next one goes
MJB     equ VARS+0F0h           ; what WALK has to do: number of bytes, 0 = nothing
MJS     equ VARS+0F1h           ;   0: two halves, 4: a whole column
MJC     equ VARS+0F2h           ;   colour of the middle cells, number of cells
MJD     equ VARS+0F4h           ;   where to
MJL     equ VARS+0F6h           ;   last byte of the left one, of the right one
MJR     equ VARS+0F8h
MSCR    equ VARS+0FAh           ; what it will do next
MNEXT   equ VARS+0FCh           ;   and when
SKYM    equ VARS+0FDh           ; so many screens still show the old picture
MDIR    equ VARS+0FEh           ; direction of the view in the last picture
FLOORC  equ 2                   ; colour of the floor (tables.py)
