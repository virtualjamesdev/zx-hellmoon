# Experiments and measurements

All times are clock cycles (T) of a Spectrum 128K, including the delays by the video chip, for one complete picture. 20 pictures per
second = 177,000 T.

## Result

A program plays the level from the start to the gate with the keys a person has: walking, turning, opening shutters, fighting with all six weapons,
picking things up, finding the key. It sees what is on the screen, reacts after a quarter of a second and turns like a person (see ENGINE.md, section 13).

| Playthrough | Pictures per second, average | Slowest second | It ends |
| --- | --- | --- | --- |
| 41 with different random seeds | 25.9 to 26.4 | 18.8 to 20.7, half of them above 19.9 | all in the gate, health never below 44 |
| recorded demonstration | 26.0 | 20.7 | in the gate, health 89 |

An earlier automatic player, which reacted faster and turned all the time, saw more expensive views: 25.7 to 26.1 on average, 16.5 to 20.1 in the slowest second.

"Slowest second" is the worst of all windows of one second. Single pictures can take longer: the worst one in the recorded demonstration stands for
0.08 s (12 per second), typically when a shutter rises right in front of the player while creatures attack. The average picture of the demonstration
takes 13,400 T for the logic, 66,600 T for the geometry and 55,400 T for drawing; the rest is waiting for the change of the screens.

**Check with an independent emulator.** `film.py` lets Fuse 1.6.0 film title and demonstration at 100 % speed and looks for changes of the
view in the film, 116 s of real time. Result up to the last visible change: 26.0 pictures per second on
average, 20 in the slowest second. All 1,304 changes in the film happen in exactly the television frame that the cycle counter of `tools/zxprof`
predicts (the other 169 pictures look the same as the one before, for example while standing still). The title, which lives from changing colours at the right cycle,
looks the same in both: 2,497 of 2,499 television frames agree in all 76,800 pixels, one differs in 8 of them, and the very first one was begun at another moment.

**Other models.** The same demonstration, with the same end, on all machines with 128 KB:

| | Pictures per second, average | Slowest second | Title in the film from Fuse |
| --- | --- | --- | --- |
| 128K | 26.0 | 20.7 | 2,497 of 2,499 television frames as in the core |
| +2 | 26.0 | 20.7 | not filmed |
| +2A | 26.1 | 20.8 | not filmed |
| +3 | 26.1 | 20.8 | 2,498 of 2,499 |

Fuse's film of the demonstration on a +3 shows 26.1 pictures per second and 20 in the slowest second; none of its 1,303 changes comes in another television frame than the core predicts.
Before the program moved its parts into the fast banks of these machines, a +3 needed 5 % more time than a 128K. The sound chip gets the same values on both: all 8,246 writes in
40 s of the title song, and all 6,440 in 30 s of the level's song.

**Tape.** `tape.py test` plays the tape image to the cycle-exact core as a signal, from the reset of the machine through the loading routine of its ROM,
and compares all 128 KB with the snapshot. It also passes with a tape that is 5 % too fast and with six kinds of errors in every block. The first picture
of the title appears after 39 s, the title itself starts 393 s after the start of the tape. All of it runs with the ROMs of a 128K and of a +3, and starts the loader at 143 different
moments of a television frame.

**Disk.** `disk.py test` does the same with the disk for the +3. The core has no disk drive, so the test answers the loader's calls of the disk system, uses up the stack and the
memory that the real one may use, compares all 128 KB and lets the disk fail three times. In Fuse, with the ROMs of a +3 and an emulated drive, the first picture of the title appears
after 5 s and the title starts 13.7 s after ENTER in the menu. With a sector that cannot be read the message appears, and a key begins the loading again.

**Not checked:** a real Spectrum. Fuse and the core used here agree cycle by cycle, but no hardware was available.

## How the speed developed

### The renderer

The same flight of 152 pictures through a test level, 28 columns, renderer only (no game logic, no creatures), measured again with
each state of the project:

| State | Geometry | Drawing | Sum | Pictures/s |
| --- | --- | --- | --- | --- |
| estimate from the Python prototype | 43,300 | 57,000 | 100,300 | 35.4 |
| first complete Z80 version | 154,600 | 62,800 | 217,400 | 16.3 |
| one tight loop per wall instead of several passes per column | 114,300 | 58,900 | 173,100 | 20.5 |
| signed log tables, sector walk in its own bank | 107,900 | 58,900 | 166,800 | 21.3 |
| masks of sloped edges end by their own length | 106,700 | 59,000 | 165,600 | 21.4 |
| openings with hardly any visible rows stay dark | 98,100 | 58,600 | 156,700 | 22.6 |
| finished engine, now with creatures, shutters, instruments | 96,600 | 57,400 | 154,000 | 23.0 |
| the same with 24 columns, as in the game | 88,800 | 48,800 | 137,600 | 25.8 |

The estimate for drawing was right, the one for the geometry was too low by a factor of 3.5: it counted the arithmetic but not the
bookkeeping (what is open, what is known already, which special case is it). Nearly all later work went there.

### The game

Everything that makes it look and sound better costs time, and most of that had to be won back elsewhere. Pictures per second of a whole playthrough:

| State | Average | Slowest second |
| --- | --- | --- |
| first game on the engine: black cells as outlines, one weapon, one kind of creature, no sky | 28.0 | 21.5 |
| real black lines instead of black cells, start court with triangular terraces | 27.4 | 17.5 |
| faster loop for sloped edges (445 -> 333 T per column) | 27.4 | 20.4 |
| Hellmoon: bigger level, two kinds of monsters in rounded black boxes, six weapons | 24.8 | 14.7 |
| shutters without thickness, new layout planned with the cost map | 26.6 | 18.9 to 20.8 |
| sloped upper edges drawn by code instead of tables (420 T less for each), texture columns end at the slope | 27.3 | 19.3 to 21.5 |
| sky | about 26.5 | |
| music and effects, low walls everywhere, wider way into the catacomb | 25.8 | 18.8 to 20.2 |
| new music (2.5 % of the time), calmer automatic player on a longer route | 26.5 | 19.0 to 21.1 |
| living moon, no colour clash at the edges of walls, light on their upper edges | 26.1 | 18.4 to 20.9 |
| windows with a pointed arch | 26.1 | 18.8 to 20.7 |

(The levels and the routes differ, so only neighbouring lines can be compared.)

## What worked

| Idea | Effect |
| --- | --- |
| Slices with finished pixels, two bytes per texture row for `POP BC` | 13 to 18 T per byte for scaled, dithered textures |
| `SP` as program counter of a display list | 10 T per command dispatch, reversed order for free |
| Interrupt handler that repairs the texture bytes it destroyed | interrupts can stay on, no lost sound or time |
| Drawing only what has changed | 124,700 instead of 148,800 T in the first game |
| One routine for each row in the cell where a wall can end | black line of 4 rows and floor in the same cell without any decision while drawing |
| Slopes from tables of masks, entered in the middle | an edge that follows the real line pixel by pixel for 220 T + 45 T per row |
| Every cell at a border belongs to one side, the black line covers what the other one loses | pixels in a wrong colour: 0.09 instead of 5.4 per picture. Together with the living moon it costs 1.5 % of the speed |
| Colours remembered down to a row, not only for whole columns | stairs and creatures no longer force a rewrite above them |
| Steps drawn as striped fronts in the colour of the floor | no texture lookup for surfaces that are small anyway, no change of colours |
| Black slopes in the stair steps of the boxes around creatures | clean colours and round shoulders. Outlines without a box looked worse: the wall behind changed its colour in whole cells |
| Materials that change only across the wall | a tenth of the memory, no `POP`, one scaler for all distances |
| Creatures close the window behind them | walls behind a creature are not drawn |
| Rooms behind a shutter stay dark until it is almost open | two half-open shutters close to the player were the most expensive views (240,000 to 280,000 T) |
| Sleeping creatures wake up one after the other | slowest second 17.4 to 18.8 instead of below 15: never four of them in one picture |
| Low walls under the open sky | cheaper to draw, and more sky to see |
| Moon made of columns, at most one new column per picture | 15 pictures of a living moon for 960 bytes and hardly any time |
| A new weapon unpacked in two steps | no hitch when the player changes the weapon |
| Title: colours as operands of a program that runs in step with the television beam | 96 rows of 32 colour pairs instead of 24, whole width |
| Title: light that runs outwards from the moon, so that only the cells at an edge change | 3,072 cells seem to move in 13,000 T |
| Title: borders between colours as flat arrows | no stairs of blocks in the light |
| 24 columns instead of 28 | 25.5 instead of 23.0 pictures per second in the first game |
| Level planned with the cost map (`heat.py`) | slowest tenth of all views: 143,000 instead of 168,000 T in the first game; slowest second 19 to 21 instead of 14.7 in this one |
| Details that follow the speed | 7 to 8 % less in expensive pictures |

## What did not work, or was not worth it

| Idea | Why not |
| --- | --- |
| Black rest of every cell a wall touches | the first version. No colour clash at all and the fastest way, but every sloped edge turned into stairs of 8 x 8 blocks |
| Two masks per sloped edge (wall side and background side) in that version | twice the work, and the thin line between them did not hide the colour clash |
| Textured steps | surfaces of a few rows need as much set-up as a whole wall |
| Drawing the sky anew in every picture | 5 % of the time. Remembering what is there and taking away only what changes costs 3 % |
| A sky with a picture all over it | every cell above every wall would have to be drawn when the view turns. Single things on black look just as far away |
| A limit for dark openings that depends on the cost of the walls behind them | eight settings tried, no measurable difference (100,500 to 100,600 T on average over the level) |
| Every second or every third sector on a track of the disk, so that the processor has time in between | 2.3 and 5.1 s slower. A +3 can read one sector after the other |
| Slopes only from 5 or 8 rows per column on | 2.6 and 4.5 % less in expensive pictures, but visible steps |
| Narrower creatures | hardly any difference in the slowest second, so they kept their size |
| Large generated pictures reduced to the Spectrum's pixels | faces and hands turn to noise. Pictures that are drawn at the true resolution from the start look right |
| A wall of skulls in the catacomb | from close up a row of the texture is 8 rows high, so everything round turns into blocks. The fangs that replaced them have steep outlines only |
| Church windows with a round arch | good from afar, a heap of blocks from close up. Now the arch is pointed and so tall that its sides are steep everywhere |
| An iris in its own colour wherever it is | a cell with red and yellow in it shows only one of them. Now it is yellow only where nothing red shares its cells |
| Side figures in pure white | they draw more attention than the game between them. In dark red, gold and magenta they stay a frame |

## Tests that found something

* **Comparison byte by byte** with the second renderer in Python (`geotest.py`): the final version shows no difference in the 152 pictures
  of the test flight and in random walks, with and without things and weapon (tens of thousands of pictures during development).
* **Endurance test** (`fuzz.py`): random games with deaths, wins and restarts. It found a step front whose lower edge ran past row 255 when the eye
  was low and that wrote into texture memory, and a message with the colours of old cells. In twelve runs of 90 s with
  the final version (29,000 pictures, every seventh drawn again from scratch) all 4,148 checked pictures were right.
* **What does the engine believe?** (`known.py`): the engine draws only what has changed, so it has to know what is on both screens. This test compares its notes with
  the screens after every picture. It found cells that kept a wrong colour for a moment, because something nearer had closed the window before the wall
  behind it was finished: the 8 x 8 blocks that used to flash now and then.
* **Interrupts anywhere**: every picture of the comparison starts at a random moment of the television frame, so the interrupt hits the
  drawing code at all kinds of places, also while the stack pointer is inside a texture.
* **Comparison of the music with its score**, register by register: the first player had two faults that no other test could see and that made every tune
  sound bad. The noise generator was mixed into every note all the time (a flag was lost by a rotation), and every loop in a macro began one step too
  early. A sound classifier (YAMNet) had described those tunes as noise, vibration and engine; it hears music in the new ones.
* **Loudness of every single note**: a sawtooth chopped by a tone of the same pitch is up to 17 dB quieter from one note to the next, depending on how the
  two happen to meet. The guitar now uses the sawtooth alone, or a tone a fifth higher, where the difference is at most 1 dB.
* **Counting which voice an effect takes**, television frame by television frame during a whole playthrough: a shot and the cry of the creature it hits begin at the
  same moment, so the cry pushed out the drums, 24 % of the time and mostly in fights. Now the cry comes when the attack of the shot is over: 1 %.
* **The tape on a +3** (`tape.py test` with `ZXMODEL=plus3`): a tape that is 5 % too fast crashed the machine. The speed had nothing to do with it, only the moment at which
  the loader started. On a +2A or +3 the ROM's interrupt handler changes the memory banks, which is fatal for a program that has just paged in another one: 30 of 143
  starting moments ended in a reset, and earlier tests had simply been lucky. Six kinds of errors in every block then showed that the same handler counts down in a byte
  of the game. Now the test starts the loader at every phase of a television frame, on both kinds of machines.
* **Making the film** found what the tests had missed: since the six weapons came in, no creature could hurt the player any more (a distance was read from
  the wrong two bytes), and the demonstration could not choose weapons (two bits too many in the number). Now the endurance test fails if nobody
  hurts the player, and the test of the demonstration fails if one of the weapons does not appear.
