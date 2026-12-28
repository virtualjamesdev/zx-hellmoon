# HELLMOON: pictures

All designs in this directory (lettering, figures, monsters, weapons, wall materials, instruments, numerals, typeface) are original to this project. No
photographs and no material of others is contained. The scripts and templates behind them are in `tools/art`; `tools/engine/art.py` loads the files
and checks their formats.

## How they were made

An image model (Nano Banana 3) drew some of them, but **at the true resolution of the Spectrum, not as large pictures that are reduced afterwards**:
a flat template of ours, for example 32 x 128 pixels, was enlarged with hard edges, the model filled in the details on the same grid, and the result was
read back one block per pixel. Then every 8 x 8 cell was fitted to its two colours and the pixels were cleaned up.

| Pictures | Origin |
| --- | --- |
| the two gate demonesses in the frame | drawn by the image model on our templates (`tools/art/frames`), fitted to the cells; coloured by hand, no white |
| title: queen, wings, clouds, moon, lettering | drawn by the image model on our templates with one block per pixel (`tools/art/screen/*_tpl.py`), read back into `tools/art/screen/native/*.png`. `scene.py` puts them together and says for every 8 x 2 pixels which material they are. The word HELLMOON has our own letterforms (`letters.py`) |
| title: fire, embers, lightning, steps of the eye | drawn by scripts (`fire.py`, `eye.py`, `tools/title/sparks.py`) |
| moon in the sky of the game | drawn by a script (`smallmoon.py`), 15 pictures made of columns that are shared as often as possible |
| typeface for all texts | drawn by hand (`font.py`): blackletter capitals and flat numerals. The Spectrum's own typeface is not used anywhere |
| instrument panel | beast skull and pedestals filled in by the image model on our templates; windows, lettering, numerals and heart by hand |
| weapons | first drawn by the image model on our templates, then finished pixel by pixel; the final pictures are the text maps in `tools/art/weapons` |
| monsters, things to pick up | drawn by hand on the engine's own rows (`tools/art/things/drawings.py`); generated pictures served only as models for the designs |
| walls, numerals, icons | drawn by scripts or by hand, nothing generated |

## Files

| File | Size, format | What it is |
| --- | --- | --- |
| `walls/tile.png` | 128 x 32, 8-bit grey | abbey stone, white: thick pillars with thin shafts between them |
| `walls/brick.png` | same | ribs with black flesh between them, red |
| `walls/glass.png` | same | tall pointed windows with lead lines and fire behind them, yellow |
| `walls/roots.png` | same | the maw: fangs that hang from the vault and stand on the floor, magenta |
| `walls/door.png` | same | iron gate, blue |
| `things/ghoul_*.png`, `matron_*.png` | 256 x 224, 8-bit grey | horned ghoul (green) and winged matron (yellow): walking, attacking, dead |
| `things/box.png`, `gun.png`, `vial.png`, `key.png` | 128 x 96, 8-bit grey | ammunition, weapon on its stone, Blood of the Martyrs, skull key |
| `weapon/*_idle.png`, `*_fire.png`, `shotgun_pump.png` | 64 x 56, Spectrum colours | the six weapons in the hands of the player |
| `hud.png` | 256 x 64, Spectrum colours | instrument panel, screen lines 128 to 191; its windows are listed in `HUD_FIELDS` |
| `frame_left.png`, `frame_right.png` | 32 x 128, Spectrum colours | the two gate demonesses in dark red armour, with horns, golden hair, folded wings and sword |
| `icons/*.png` | 16 x 16, Spectrum colours | hook, bullets, shells, bombs, souls for the ammunition window |
| `digits.png` | 80 x 16, 1 bit | numerals 0 to 9, 8 x 16 pixels each |
| `moon.png` | 480 x 32, red and yellow | the moon above the walls, 15 pictures beside each other: burning, waxing, asleep, opening its eye, looking left and right |
| `demo.bin` | one byte per picture | the recorded demonstration: duration, keys, weapon (`tools/engine/demo.py`) |

Walls: 4 pixels per unit across, 4 units per row, so the picture looks squashed to a quarter of its height. A texture
is 32 units wide and 128 high and repeats sideways only. A material whose rows are all equal (stone, ribs, iron gate) takes a tenth of the memory and is
drawn faster. Everything runs upwards, and outlines are steep, because a level line on a slanted wall would show steps.

Monsters and pick-ups: 4 pixels per unit in both directions, feet on the lowest line, black means "nothing there".
The loader averages 8 lines to one row of 2 units, so details should be at least 8 lines high and start on a multiple of 8.

Colour pictures: only the 15 colours of the Spectrum (205 or 255 per channel), at most two per cell of 8 x 8 pixels,
never a normal beside a bright one. `art.cells()` raises an error otherwise.
