# How the engine works

A sector engine (rooms with different floor and ceiling heights, openings, steps, moving shutters, creatures) for an unmodified
ZX Spectrum 128K: Z80 at 3.5469 MHz, 1 bit per pixel, one colour pair per 8 x 8 cell, no hardware help of any kind.

* View: 24 x 16 cells = **192 x 128 pixels, every pixel row is drawn**. A wall edge can be at any row, sloped edges are drawn
  pixel by pixel, textures show pixel detail at all distances.
* Speed: 26.0 pictures per second on average over the recorded playthrough, 20.7 in the slowest second (see [EXPERIMENTS.md](EXPERIMENTS.md)).

## The budget

One television frame has 70,908 clock cycles (T). 20 pictures per second leave 177,000 T for a picture, 26 leave 136,000 T.
The view has 3,072 bytes. Merely copying them with `LDIR` costs 64,500 T, reading, shifting and masking single pixels many times
the whole budget. A ray caster that divides and multiplies for every column has nothing left for drawing. So the rules were:

1. never handle a single pixel,
2. never multiply or divide,
3. never draw what will be hidden,
4. never draw what is on the screen already.

## 1. Bytes that contain finished pixels

The unit of the picture is a **byte column**: 8 pixels wide, 1 pixel high. The usual way to get there is to give up horizontal
detail (blocks of 8 or 4 pixels). Here the detail is in the data: a texture is stored as **slices**, and a slice holds what 8
neighbouring pixels of the wall look like, already scaled horizontally, shifted and dithered. There are 5 horizontal scales
(each half as large as the one before) with 4 to 32 positions each, and up to 4 vertical sizes. Equal slices are stored once.

Every texture row has **two bytes, for even and odd screen rows**. This keeps the dither pattern locked to the screen at any
scale, and it is exactly what `POP BC` delivers:

```
        POP  BC         ; next texture row                10 T
        LD   (HL),C     ; even row                         7
        INC  H          ;                                  4
        LD   (HL),B     ; odd row                          7
        INC  H          ;                                  4
        ...             ; more pairs of the same texture row at large scales, no POP
        LD H,D / LD A,L / ADD A,E / LD L,A                ; next character cell, every 8 rows
```

This is unrolled for 22 vertical scales (6 per octave): **13 to 18 T per byte including texture lookup, scaling and dithering**, less
than the 21 T of a plain `LDIR` (waiting for the video chip adds about 10 % to both). The scales are drawn from the horizon outwards in both
directions, so a column needs no start value calculated for its texture: an entry table gives the address in the code and the matching offset in
the slice for each first row. The end is a patch: `JP (IX)` is written into the code and removed by the next column.

Three of the five materials (abbey stone, red ribs, iron gate) change only across the wall, never upwards. They need a tenth of the memory, no `POP`,
and one scaler for all distances.

## 2. The stack pointer walks through a display list

Geometry and drawing are separated by a list of commands that lives where the stack is:

* The geometry pushes commands with `PUSH`, nearest things first.
* Drawing starts with `SP` at the end of the list. Each command begins with the address of its routine, so **`RET` is the dispatcher**
  (10 T), and parameters are taken with `POP`.
* A stack gives everything back in reverse order. So far parts are drawn first and near edges last, although the geometry works
  from near to far, which it needs to leave out everything hidden.

While a scaler reads a texture, `SP` points into that texture. An interrupt at this moment writes its return address there. The handler
repairs this: the two bytes it destroyed are always the ones that `BC` holds, so `PUSH BC` puts them back. Interrupts stay on all
the time, which the music, the clock and the change of the visible screen need.

## 3. Geometry with logarithms

All distances, scales and texture positions are handled as base-2 logarithms with 128 steps per octave. Multiplying becomes `ADD HL,DE`,
dividing `SBC HL,DE`:

| Step | How |
| --- | --- |
| direction of a vertex | log dx - log dy -> arc tangent table; its pixel column from another table |
| logs of dx and dy | all vertices are on whole map units, so for one picture there is one page of 256 logs for x and one for y |
| distance of a wall | log of the distance to its line; for walls parallel to an axis that is a single lookup, for diagonal ones the log distance of a vertex plus the log cosine of its angle |
| height of the wall in a column | log distance + a table [direction of the wall, column] |
| upper and lower edge | straight lines: exact at the far end, then one 16-bit addition per column |
| texture position in a column | foot point of the wall + 2^(log distance + log tangent), both from tables |

Compared with exact mathematics at 245,000 edge positions, the result is off by 0.31 pixel rows (root mean square), where rounding to
whole rows alone gives 0.29, and never by more than 0.9 rows.

## 4. Rooms instead of rays

Sectors are visited from near to far through their openings. Each byte column has a window (first and last free row) that only gets smaller,
and a counter knows how many columns are still open, so what lies behind a wall never enters the list. Openings with hardly any visible rows stay
dark instead of leading to another room. Pillars and creatures are ordered by which side of a line they are on. A creature that stands on the floor
closes the window of its columns at its head: the wall behind it is not drawn. Shutters have no thickness: they are a line between two rooms with a
wall that moves up.

## 5. Only what has changed

Two screens are used in turn, a finished one is shown by the interrupt. For each screen and column the engine remembers

* from which row on it holds clean floor, down to which row it is black,
* which colour its cells have and down to which row that is valid.

So floor, sky and colours are written only where the edge of a wall has moved into another cell. The floor is a fixed dither
pattern, so clean floor never has to be drawn again. (In the first game made with this engine that saved 24,000 T per picture.)

## 6. Lines instead of cells

A cell can show two colours only, and one of them is black here. The first version of the engine therefore gave every cell to one wall and left the
rest of it black. That avoids any colour clash, but the black areas have the shape of the cells: stairs of 8 x 8 blocks along every sloped edge.

Now the edges are **lines that follow the real edge**, 2 rows thick at steps and brinks, 4 at the foot of a wall, and both sides reach the line:

* The texture of a column stops at an even row, then one of 8 short routines draws what is left of the cell: perhaps one more row of texture, the
  black line, and the first rows of the floor. There is one routine for each row at which the line can start, so nothing is decided while drawing.
* An edge that falls by 2 or more rows per column is mixed into the picture with a table of masks, pixels to keep and pixels to set, from code
  that is entered in the middle according to its first row. A table exists for each slope from 2 to 8 rows per column; steeper ones repeat its rows.
* The colours still change with the cells, so there is one more rule: **every cell at a border belongs to one side alone**, and where the other side
  reaches into it, its pixels stay black. At the sloped foot of a wall the colours change next to the middle of the slope: above that row the floor
  stays black, below it the wall does. The loop for the first part only takes pixels away, the one for the second part only sets them. At the
  lower edge of a wall above an opening the line goes on to the end of its cell. So the black line gets a little thicker here and there, and
  nothing is ever seen in its neighbour's colour. Over the recorded demonstration 0.09 of the 24,576 pixels of a picture have a wrong colour (16 in the
  worst picture); before this rule it was 5.4.
* The front of a step has the colour of the floor and is drawn as stripes, so it needs no change of colours at all.
* Vertical corners get a black line of two pixels, also inside a byte.

Creatures and items stand in a black area of cells, which keeps their colours clean. Its stair steps are filled with **black slopes**: 6 or 8 rows
of masks, stretched to 1, 2 or 4 screen rows each, on both sides, at the top and between columns of different height. So the box becomes a
thick black outline with round shoulders. The weapon in front gets the same treatment.

## 7. The sky and the living moon

Above the walls stands a red moon, and sparks rise. Both depend only on the direction of the view, so they stand still while the
walls go by, which makes them look infinitely far away. They live in the cells above the wall's upper edge and nowhere else. The engine relies on black
there, so before the walls are drawn everything that will change is taken away, and afterwards it is put back where it is visible. As long as the
view does not turn and no wall comes into the way, nothing is done.

The moon is alive: it burns behind its shadow, waxes, opens a yellow eye whose pupil is a crescent, looks around, blinks, falls asleep and wanes, a round of
32 seconds that goes on only while the moon can be seen.

* Its 15 pictures have 32 x 32 pixels. Each consists of 4 columns, and the drawings share as many of them as possible: 30 different columns, 960 bytes, lie in the
  gaps between tables in bank 6.
* A picture is never unpacked at once. Two buffers in bank 7 hold the present one, for places on a byte and 4 pixels beside it. From one picture to
  the next at most one of their columns changes, so a picture of the game never pays for more than 32 bytes of moon.
* The iris is yellow only in cells that hold nothing red.

Sky and moon together cost 4,300 T per picture on average (3 %). They are switched off under a roof, and the sparks are left out while the machine is too slow.

## 8. The frame is part of the budget

The instruments take the lower third of the screen, two armoured demonesses four columns on each side. What looks like
decoration limits the view to 24 columns and to the upper two thirds. The step from 28 to 24 columns alone made the first version 11 % faster.

## 9. Details follow the speed

A running mean of the picture times switches the finest details off (slopes of exactly 2 rows per column, black slivers beside openings, sparks) when
the speed falls below 21 pictures per second, and on again above 24.

Work that comes rarely is spread over several pictures. A new weapon, for example, has up to three drawings to unpack: the first one is unpacked when the
player chooses it, the others with the next picture, while the weapon is still out of sight.

## 10. A level shaped by measurement

`heat.py` computes the cost of every position and direction in a level within seconds. The rules that came out of it: openings
belong into corners (one wall piece less), shutters between rooms keep views short, neighbouring ceilings are level, stone screens behind doors hide
most of a hall, and all walls under the open sky are 16 units high, because low walls are cheap and show more sky.

The start room is a sunken court between two triangular terraces: two diagonal openings with a step each, which show off what the engine
can do at once, in a room that is small enough to be cheap.

Materials follow from what a slanted wall does to a drawing. A texture row covers up to 8 rows of the screen close up, and a level line on it becomes a
stair. So everything runs upwards: pillars, ribs, bars, tall windows whose pointed arch takes half of the wall, and in the catacomb fangs that hang from the
vault and stand on the floor. From one row of the texture to the next, the sides of a window move by four texels at most, a sixteenth of a map unit.

## 11. The title

![A flash of lightning beside the open eye of the moon](img/title.png)

The title has the machine for itself: the game waits, packed, in banks 3 and 4 until it is needed. That makes room for what the game cannot have, a new
set of colours for every second line, over the whole width of the picture: **cells of 8 x 2 pixels instead of 8 x 8**.

* `BEAM` is a program of 96 equal pieces, 456 T each, exactly two lines of the television picture. A piece pushes the 32 colours of the next two lines into
  the colour memory of the screen that is shown at that moment and shows the other one, so the beam always finds finished colours. It writes one stripe
  of the border, too. The program writes itself when the title starts. The colours are the operands of its instructions, so changing the picture
  means changing the program.
* What is left of a television frame are 13,900 T before the first line and 13,200 T after the last one. The first part belongs to the **light**,
  the second to pixels and music.
* Every cell has a class, its distance from the moon. Light runs outwards: a change at the source moves on by one class per frame, and only
  the cells at such an edge get new colours. The classes have the shape of a flat arrow, so the border between two colours is always a straight, slightly
  slanted line and never a stair. The lettering (lava that runs through it along the diagonal), the disc of the moon, the height of the fire and the line of
  text are further channels of the same kind.
* `title.py` works out beforehand how many cycles every frame of the song will need, and leaves out those pulses of light that would not fit. The
  most expensive of the 2,304 frames needs 13,328 of 13,380 T.
* The second part draws the fire (8 pictures of 256 x 32 pixels), 32 embers on paths that are known in advance (they glow before the dark sky and
  turn to flakes of ash before everything that is lit), four bolts of lightning, the text, and the eye of the moon, which opens and looks around. Drums and
  light come from the same score, so the flash and the lightning fall on the beat.

All of it depends on the length of the television frame, 70,908 T, and on the moments at which the ULA makes the processor wait. All Spectrums with 128 KB can do it,
see [Other models](#other-models). A machine with another frame, such as most clones, gets a simpler title: one pair of colours for 8 x 8 pixels, rings of light
from the moon, music, texts and the eye.

## 12. Sound

The player in bank 1 is called 50 times per second by the interrupt handler and uses all of the AY chip. The songs are fast, heavy and built on riffs:

| Voice | What |
| --- | --- |
| A | guitar. The envelope generator runs as a sawtooth in the pitch of the note, and the tone of the voice, a fifth higher, chops it. Together they give root, fifth and the tone an octave below, much like the two strings of a power chord in a distorted amplifier. Damped strokes are the sawtooth alone, cut off after 60 ms |
| B | second guitar (arpeggios of root, fifth and octave, one tone per television frame), lead with vibrato, bell |
| C | drums from tone and noise; between two strokes the voice goes on as the bass |

The scores are text ([tools/engine/songs.py](../tools/engine/songs.py)): one word per sixteenth note. The song of the level has 64 bars (102 s) before it starts
over from its first riff, the title has 24; defeat and victory have their own short ones. `music.py` stores every bar only once, however often and at
whatever pitch it is played, so everything together takes 2.6 KB: it lies in cells of the collision map that nobody ever looks at, because they are more
than two steps away from every room.

18 effects borrow the voice of the second guitar and follow one another: first the shot, a tenth of a second later the cry. The more important a sound is, the longer
it has the voice for itself; doors and pick-ups wait until it is free. Only a weapon that collides with something even more important takes the voice of the
drums. The riff never stops, and the drums are missing for 1 % of the time. Everything together takes 1,700 T per television frame, 2.5 % of the time.

`listen.py check` plays every song twice, once with the Z80 code and once with a model that reads the scores, and compares all registers of the
chip after every television frame.

## 13. The demonstration

It is not a film but a recording of keys. `bot.py` plays with many different random seeds, `demo.py search` shows how each one went, and a good one is kept. The game is
deterministic if it also gets the recorded duration of each picture, so the same 1,564 pictures appear on any model, however fast it is. Packed as
runs of equal keys it takes 607 bytes for 60 seconds.

The automatic player is meant to look like a person. It follows a smooth curve through the level by looking five map units ahead, begins to turn only when it is clearly
off, does a turn in one go, and never presses the key for the other side right afterwards. It needs about a quarter of a second to notice a creature, turns to it, fires,
steps back when it comes too close, and changes the weapon on the way to the next fight. It picks up what lies near its way.
The test of the demonstration counts the turns: 61 in 60 seconds, and only one of them follows one to the other side within half a second.

## Order of events

```
bank 1   logic: keys, movement, doors, creatures, weapons, instruments, moon, music (13,000 T)   -> commands for instruments and weapon
bank 6   next sector, next wall: directions, distance, is it visible?  \
bank 0   set-up of the wall, its edges, masks; creatures                > 67,000 T   -> display list
bank 4   columns of the wall                                           /
bank 7   take away the old sky, run the display list on the hidden screen, draw the new sky (55,000 T)
         tell the interrupt to change the screens; go on at once, only the next drawing phase has to wait for it
```

## Memory

| Where | What |
| --- | --- |
| 5B00-7FFF (bank 5) | textures, things, cache for 3 KB of scaled creatures (behind the first screen) |
| 8000-BFFF (bank 2) | display list 2 KB, code for lines and sloped edges, scalers, masks, drawing routines, state of the columns, variables, interrupt handler |
| bank 0 | walls, creatures: code and tables |
| bank 1 | logic, weapons, level state, collision grid, music |
| bank 3 | creatures and items in 8 sizes, packed pictures of the weapons |
| bank 4 | texture columns: code, tables by direction of the wall |
| bank 6 | map, walk through the sectors, logarithms, pictures of the moon, recorded demonstration |
| bank 7 | second screen, textures, sky, weapon in the hand, digits |

## Other models

The grey +2 is a 128K in another case. The +2A and +3 have the same processor, the same clock, the same sound chip and a television frame of the same length,
but another ULA:

| | 128K, +2 | +2A, +3 |
| --- | --- | --- |
| slow while the picture is drawn | banks 1, 3, 5, 7 | banks 4, 5, 6, 7 |
| the processor waits, by its place in a group of 8 T | 6, 5, 4, 3, 2, 1, 0, 0 T | 1, 0, 7, 6, 5, 4, 3, 2 T |
| first pixel of the picture after the interrupt | 14,362 T | 14,365 T |

Everything that has to be fast is in banks 0, 2, 4 and 6. Two of them are slow on a +2A or +3, which used to make the game 5 % slower there. So `model.asm` measures
before the title begins how often a loop that reads from a bank runs in one television frame: 957 times in a fast bank, 922 times in a slow one of a 128K,
903 times in a slow one of a +3. If bank 4 turns out to be slower than bank 1, the two change places, and so do banks 3 and 6. That takes 0.8 s, and after it every
part of the program is in memory of the same kind as on a 128K. The code that names one of these banks gets the new number: 6 places in the title and, after unpacking,
10 in the game. While the game runs, nothing is different.

The beam program of the title did not have to be changed. It writes to the slow memory of the screens all the time, so it falls into step with whatever ULA there is, and every
change of the picture comes 65 T before the line that needs it, on a +3 exactly as on a 128K.

## Tape and disk

The memory has 128 KB, the tape image 64 KB. Every page of 256 bytes first gets the filter that makes it easiest to pack: differences to the byte before
or to the one 32 places before, or the left and right halves of the bytes sorted apart, because dither patterns repeat every 4 pixels.
Then `pack.py` searches the cheapest list of copies, looking at all distances at once. The unpacker has 93 bytes. Each block is unpacked during the pause
before the next one, so the tape never has to stop. After an error the loader waits until the same block comes again.

The loader uses the ROM's own routine, and on a +2A or +3 the ROM has a trap: its interrupt handler pages in bank 7 to see whether it is time to stop the disk motor, and
then the bank that BASIC believes in. While the loader has another one paged in, that is a crash. So it begins by switching interrupts off, and this handler, too.

The disk for the +3 has the same packed parts, one behind the other in one file, and the same loader with other routines for reading. The disk system of the +3 works in bank 7
and with BASIC's variables, so the parts that belong there are read last, and are unpacked when the drive is no longer needed. From the menu to the title it takes 14 s.
If something cannot be read, the loader says so, waits for a key and begins again. `disk.py` builds the image sector by sector.

The same packer puts the game away while the title runs. After a key it takes 2.8 seconds to come back; meanwhile everything goes dark except the moon.

Not one letter of the Spectrum's own typeface is meant to be seen. The ROM prints the name of a program that it finds on a tape, so the name of this one consists of control
codes that wipe that line out. Only the menu of the 128K itself, which appears before any program runs, cannot be changed.

## How it is checked

`tools/engine/ref.py` is a complete second renderer in Python with the same integer arithmetic. `geotest.py` runs both along a
path or on random walks and compares **every byte of both screens after every picture**; `fuzz.py` plays random games, and draws
pictures a second time from scratch to see whether the change-only drawing has missed something. `known.py` looks after every picture whether all that the
engine believes to be black, clean floor or a certain colour really is. The emulated machine under these tests
(`tools/zxprof`) counts clock cycles including the delays of contended memory and is checked against Fuse.

For the title, `tools/title/check.py` follows all 2,304 frames: each one has to reach the first line at the same moment and to be finished before the next interrupt, and the game has to
start in exactly the state that it has without the title. It does so once more on a machine without slow memory, where the simple title has to appear. `tools/title/compare.py` compares a film from Fuse with the core, all 76,800 pixels of every frame with the
border.

`tape.py test` lets the ROM of the machine load the tape image from its signal, `disk.py test` starts the loader of the disk behind the ROMs of a +3 and answers its calls of the disk
system. Both compare all 128 KB afterwards, and both make things go wrong on the way.

The environment variable `ZXMODEL` (`128`, `plus2`, `plus2a`, `plus3`) lets every one of these tools run on another machine. `make test` repeats the random games, the
demonstration, the title and the tape on a +3.
