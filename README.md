# Hellmoon

A first-person shooter for the **ZX Spectrum 128, +2, +2A and +3**: textured walls, steps, monsters, six weapons and a living moon in the sky.
About 26 pictures per second on an unmodified 3.5 MHz machine.

Hellmoon is an original game. Its story, creatures, weapons, pictures, level, sounds and music were all made for it.

![Title screen](screenshots/title.png)

## Download

**[⬇ Download hellmoon.tap](https://github.com/slvslvslv/zx-hellmoon/raw/main/hellmoon.tap)** (version 1.1, 64 KB, one tape for all four machines)

**[⬇ Download hellmoon-plus3.dsk](https://github.com/slvslvslv/zx-hellmoon/raw/main/hellmoon-plus3.dsk)** (version 1.1, disk image for the Spectrum +3)

## In motion

Recorded at true speed: the GIFs show every picture for exactly as long as the Spectrum does.

| | |
|---|---|
| ![The moon on the title screen wakes and opens its eye](gifs/title.gif) The moon wakes, 50 pictures per second | ![From the start court through a door to the first ghouls](gifs/crypt.gif) From the start court into the red crypt |
| ![A ghoul attacks between tall windows](gifs/aisle.gif) The reaping hook, between the church windows | ![The mortar hits a ghoul](gifs/mortar.gif) The mortar, below the waking moon |
| ![The soul lantern burns a winged matron](gifs/lantern.gif) The soul lantern against a winged matron | ![A fight with three weapons](gifs/chapel.gif) The chapel, and the moon looks on |

## How to start it

1. Open `hellmoon.tap` in a ZX Spectrum emulator, for example [Fuse](https://fuse-emulator.sourceforge.net/).
2. Set the machine to **Spectrum 128**, **+2**, **+2A** or **+3**. The game does not run on a 48K.
3. Choose **Tape Loader** in the Spectrum's menu (**Loader** on a +2A or +3), if the emulator does not start the tape by itself.
4. Press **Space** on the title screen. The game begins about three seconds later.

At true tape speed loading takes six and a half minutes; most emulators can load faster.

On a **Spectrum +3**, insert `hellmoon-plus3.dsk` in drive **A:** and choose **Loader** from the +3 menu. This takes about 14 seconds.

## The game

An abbey has sunk into hell. You are the lone bell-ringer who goes down after it, in black iron gauntlets.
Fight your way past ghouls and winged matrons, find the skull key in the catacomb and leave through the gate.
You begin with the reaping hook and the pistol. Shotgun, ripper, mortar and soul lantern lie somewhere in the level.

| | |
|---|---|
| ![Steps, a door and the burning moon above it](screenshots/court.png) The start court | ![A ghoul in front of the shotgun](screenshots/crypt.png) The shotgun in the red crypt |
| ![A ghoul between tall windows](screenshots/aisle.png) The reaping hook in the aisle | ![The mortar fires below a red moon](screenshots/mortar.png) The mortar |
| ![A ghoul attacks between walls of fangs](screenshots/ripper.png) The ripper in the catacomb | ![A winged matron behind the soul lantern](screenshots/lantern.png) The soul lantern |
| ![A golden key with a skull](screenshots/key.png) The skull key | ![A winged matron in the chapel](screenshots/matron.png) A winged matron |
| ![The moon with an open yellow eye](screenshots/eye.png) The moon has opened its eye | ![The words: You leave hell behind](screenshots/gate.png) The gate |

## Controls

| Action | Keys |
|---|---|
| Walk forward and back | Q A, cursor keys or Kempston joystick |
| Turn | O P, cursor keys or Kempston joystick |
| Step sideways | Z X |
| Use the weapon | Space, 0 or joystick button |
| Choose a weapon | 1 to 6, or Enter for the next one |
| Music on and off | M |

## Source code

The Z80 source, the pictures and all the tools are in [source](source). It compiles with pasmo and Python.
[How the engine works](source/docs/ENGINE.md) and [what was tried and measured](source/docs/EXPERIMENTS.md) are described there.

## Good to know

- Speed: about 26 pictures per second on average, 20 in the slowest second of a whole playthrough, the same on all four machines.
  With several monsters and a door close by it is slower for a moment.
- The 3D view has 192 × 128 pixels, and every row of them is drawn.
- There is one level so far. If you press no key on the title screen, the game shows itself after 46 seconds.
- Tested in emulators only, not yet on a real Spectrum.

## Changes

What is new in each version: [CHANGELOG.md](CHANGELOG.md).

## Licence

[MIT](LICENSE): use, change and share the game and its source as you like.
