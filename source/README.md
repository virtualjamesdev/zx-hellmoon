# Hellmoon – source code

Z80 assembly for the ZX Spectrum 128, +2, +2A and +3, for the assembler [pasmo](http://pasmo.speccy.org/),
and Python scripts that make the tables, the level, the graphics, the music, the tape and the disk.

**Everything:** `./build.sh` makes `release/hellmoon.tap`, `release/hellmoon-plus3.dsk` and `release/hellmoon.szx`,
a snapshot that starts at once in an emulator. It takes less than a minute.

**Tests:** `make -j4 test` compares the renderer with a second one in Python byte by byte and the music with its score,
plays random games, loads the tape and the disk, and checks the title and the recorded demonstration. It takes about a minute.

Both need Linux with Python 3, numpy and Pillow, gcc, make, pasmo and the ROMs of the Spectrum, which are not part of this repository.
On Ubuntu: `apt install pasmo spectrum-roms python3-numpy python3-pil gcc make`.

| Folder | |
|---|---|
| `src/` | the program: Z80 assembly; `main.asm` includes most of it, `engine.inc` has the memory map |
| `tools/engine/` | level, tables, pictures and songs (`songs.py` has the scores), tape and disk maker, reference renderer, tests, automatic player |
| `tools/title/` | the title screen: drawings and score become lists of cells and the course of the light |
| `tools/art/` | the scripts and templates behind the pictures |
| `tools/sound/` | the sound chip in software: listen to a song or an effect, compare the player with the scores |
| `tools/zxprof/` | a cycle-exact Spectrum 128K, +2, +2A and +3 with a profiler, for Python |
| `assets/` | the finished pictures and the recorded demonstration, see [assets/README.md](assets/README.md) |
| `docs/` | [how the engine works](docs/ENGINE.md), [experiments and measurements](docs/EXPERIMENTS.md) |

The level is described in `tools/engine/content.py` as a list of rooms.
`python3 tools/engine/heat.py` prints what every place in it costs.
