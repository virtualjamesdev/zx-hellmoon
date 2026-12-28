# zxprof

A scriptable, cycle-exact ZX Spectrum 128K emulator core with a profiler, for
measuring and regression-testing Z80 code from Python.  It can also be a grey
+2, a +2A or a +3 (without its disk drive): `ZX128(model="plus3")`, or the
environment variable `ZXMODEL=plus3` for everything that says only `ZX128()`.

* `zxcore.c` is the machine, `zxprof.py` the Python API and command line.
* `tests/run_tests.py` compares it with Fuse 1.6.0; `tests/fuse.py` does the
  same for any program of your own.

Needs gcc, Python 3 with numpy, and the ROMs `128-0.rom` and `128-1.rom` in
`/usr/share/spectrum-roms` (`plus3-0.rom` to `plus3-3.rom` for a +2A or +3). The C code is compiled on the first import (about
10 s) and again whenever `zxcore.c` changes. The tests also need `fuse-sdl` and
`pasmo`.

With the profiler on it emulates roughly 800 million T-states per second or
more, over 200 times the speed of the real machine.

## Example

```python
import sys
sys.path.insert(0, "tools/zxprof")
from zxprof import ZX128

m = ZX128()                                 # a 128K just reset, time 0
m.regs.sp = 0xBF00
# draw: ld b,8 / row: ld (hl),d : inc h : djnz row / ret
m.write(0x8000, bytes.fromhex("0608 72 24 10fc c9"))

print(m.call(0x8000, hl=0x4000, d=0xFF))    # 204 T: the ULA is not drawing yet
m.frame_t = 14361                           # from here on it is
print(m.call(0x8000, hl=0x4000, d=0xFF))    # 207 T: one wait, then the loop is in step

m.prof_enable()
for x in range(32):
    m.call(0x8000, hl=0x4000 + x, d=0xAA)
print(m.report({"draw": 0x8000, "row": 0x8002}))
m.write(0x5800, b"\x46" * 32)               # attributes: bright yellow ink
m.screenshot("out.png")
```

```
symbol      T-states      %      calls     T/call  cont%
row             6420  96.63        256       25.1   1.81
draw             224   3.37         32        7.0   0.00
total           6644 100.00                         1.75   = 0.09 frames
```

With a whole program and its pasmo symbol files:

```python
m = ZX128()
m.load("engine.sna")
m.set_keys({"q", "p"})                      # hold two keys
m.run_frames(100)                           # skip the start-up
m.prof_enable()
m.log_ports()
m.run_frames(500)
# main.sym covers 4000-BFFF, bank1.sym code that runs at C000 in bank 1
print(m.report(["main.sym", ("bank1.sym", 1)], ignore=r"_loop\d*$"))

shown = [v & 8 for t, pc, port, v in m.port_log if not port & 0x8002]
flips = sum(a != b for a, b in zip(shown, shown[1:]))
print("frames per second:", flips / (500 * 70908 / 3546900))
```

Command line:

```
python3 zxprof.py engine.sna -s 100 -n 500 --sym main.sym --sym bank1.sym@1 --keys q,p -o out.png
```

`-s` frames run before profiling starts, `-n` frames after that; `--help` lists
the rest.

## API

### Time

| | |
|---|---|
| `m.t` | T-states since reset or load: `frame * 70908 + frame_t` |
| `m.frame`, `m.frame_t` | frame number, T within the frame. `frame_t` can be assigned, to place a measurement at a certain beam position |
| `CPU_HZ`, `T_LINE`, `T_FRAME` | 3546900, 228, 70908 |

### Running

| | |
|---|---|
| `m.run(t)` | at least `t` T-states, up to the next instruction boundary. Returns the T-states used |
| `m.step()` | one instruction, or one interrupt acknowledge. Returns its T-states |
| `m.run_frames(n)` | to the start of the n-th next frame |
| `m.run_until(pcs, max_t)` | until an instruction at one of `pcs` is about to run. Returns its address, or `None` on timeout. `pcs` is an address, a `(bank, address)` pair, or a set or list of them |
| `m.call(addr, max_t, **regs)` | sets registers, calls a routine, returns its T-states |
| `m.reset()` | power-on state |

* `run_until()` executes at least one instruction before it looks at the
  breakpoints, so calling it in a loop goes from hit to hit.
* `call()` counts from the first instruction to the final `RET` inclusive, but
  not the 17 T of a `CALL`. It pushes the return address 0000, restores PC and
  checks SP. It raises `ZXTimeout` if the routine does not return. With
  interrupts enabled, handlers that run are part of the result; `m.regs.iff = 0`
  avoids that.
* The result of `call()` depends on `frame_t` whenever contended memory is used.
  Measure at several positions, or profile the whole program.

### Memory, registers, input

| | |
|---|---|
| `m.read(addr, n)`, `m.write(addr, data)` | bytes through the current paging. Writing to ROM raises `ValueError` |
| `m.peek16(addr)` | little-endian word |
| `m.bank(n)` | writable numpy view of 16K: RAM 0-7, ROM 8-9 (+2A, +3: 8-11) |
| `m.port7ffd`, `m.port1ffd` | paging latches (the second one: +2A, +3). Assigning works even when paging is locked |
| `m.page_at(addr)`, `m.phys(addr, bank=None)` | bank mapped at an address; index into the profile arrays |
| `m.regs` | `pc sp af bc de hl ix iy af_ bc_ de_ hl_`, the 8-bit halves `a f b c d e h l ixh ixl iyh iyl`, `i r im iff iff1 iff2 halted memptr`. `iff` sets both flip-flops |
| `m.border` | border colour |
| `m.ear` | signal of a tape recorder: 0 low, 1 high, `None` if none is connected |
| `m.set_keys(keys)` | holds exactly these keys: letters, digits, `space enter caps sym` |

### Logs

| | |
|---|---|
| `m.log_ports(True)`, `m.port_log` | port writes as `(t, pc, port, value)` |
| `m.watch_writes(lo, hi, bank=None, log=True)` | watches writes to `lo <= address < hi`, optionally only those landing in one RAM bank |
| `m.write_log`, `m.write_count` | `(t, pc, addr, value)`, and the number of writes. `log=False` only counts |
| `m.write_log_array` | the log as a numpy array that also has the `page` |

`t` is when the write takes effect: for `OUT` that is 1 T into the I/O cycle,
plus the wait, for memory the end of the write cycle. A log keeps the first 16.7
million entries. `watch_writes(None)` stops.

### Profiler

| | |
|---|---|
| `m.prof_enable(on)`, `m.prof_reset()` | switch, clear |
| `m.prof_t`, `m.prof_n`, `m.prof_c` | T-states, executions, and T-states lost to contention (included in `prof_t`), per instruction address. Live numpy arrays indexed by physical address: `bank * 16384 + offset`, ROMs as banks 8 and 9 |
| `m.prof_int` | the same three numbers for interrupt acknowledge cycles |
| `m.prof_total` | everything; equals the T-states that passed |
| `m.report(syms, top=40, bank=None, ignore=None)` | text table by symbol |
| `m.prof_by_symbol(...)` | the same as a list of `(name, T, calls, contention T)` |
| `load_sym(path)` | pasmo symbol file as a dict |

* `syms` is a pasmo `.sym` path, a `{name: address}` dict, a `(path_or_dict,
  bank)` pair, or a list of those. The bank applies to the symbols at C000 and
  above; without one, `bank` or else the bank paged in at that moment is used.
* Time goes to the nearest symbol at or before the instruction. So a loop label
  splits its routine in two, unless `ignore`, a regular expression, matches it.
  Labels made by `LOCAL` in pasmo macros, and symbols below 4000, are always left
  out. A constant of 4000 or more (`SCREEN equ 4000h`) looks like a label in the
  `.sym` file; `ignore` helps there too.
* "calls" counts executions of the instruction at the symbol itself. For a loop
  label that is the number of iterations.
* Called routines are not included in the time of the caller.
* `LDIR` counts one execution per byte. A `HALT` counts once, with all the time
  spent waiting.

### Screen and snapshots

| | |
|---|---|
| `m.screenshot(path, screen=None, scale=2, border=False, flash=None, beam=False)` | PNG of screen 5 or 7, or of the one displayed; with `beam` of what the beam drew last |
| `m.framebuffer(screen=None)` | 192 x 256 array of palette indices, 8-15 bright |
| `m.view_on(on=True)`, `m.view()` | records what the beam draws, from the next frame on; the last picture as a 240 x 320 array of palette indices, with the border |
| `m.load(path)` | `.sna` (48K or 128K) or `.szx` (of the same kind of machine), by extension |
| `m.save_sna(path)`, `m.save_szx(path)` | |

* Without `beam`, a screenshot shows the screen memory at that moment, not what
  the beam drew while it was changing. A program that changes colours, the visible
  screen or the border in the middle of a picture needs `view_on()`: then every
  byte of the picture is taken at the T-state at which the ULA reads it, and every
  8 pixels of the border at theirs. `view()` is complete at the start of a frame.
  A title with new colours on every second line looks the same in Fuse and here,
  pixel by pixel (`tools/title/compare.py`).
* Loading resets the machine first: time restarts, keys are released. Logs, the
  watch and the profile are kept. As in Fuse, no interrupt is accepted before the
  next frame starts, unless the program executes `EI`.

## What is modelled

Z80 with all undocumented opcodes and flags, MEMPTR, `EI` delay, IM 0/1/2, and the
NMOS bug that clears P/V when an interrupt follows `LD A,I`. 228 T x 311 lines;
/INT is low for the first 36 T of a frame, so a short handler can be entered
twice and a long `DI` loses an interrupt. RAM banks 1, 3, 5 and 7 are contended
from T 14361 on (pattern 6 5 4 3 2 1 0 0), for each bus cycle, internal cycles
and I/O included. Floating bus. Reading a port that decodes to 7FFD writes the
bus value into the paging latch, as on the real machine. AY registers can be
written and read back.

+2A and +3: banks 4 to 7 are contended (pattern 1 0 7 6 5 4 3 2 from T 14361 on),
but only when they are read or written: no internal cycles, no I/O. /INT is low
for 32 T, the picture begins 3 T later, there is no floating bus, and port 7FFD
needs A14 = 1. Port 1FFD chooses the ROM and the maps with RAM everywhere. The
disk controller and the printer port are missing.

Not modelled: sound, tape, NMI, the "snow" that appears when I points into
contended memory (keep it out of there on a real machine), and machines whose
ULA timing drifts by 1 T when warm (`--late-timings` in Fuse).

Two details follow Fuse where a real Z80 differs. `HALT` refetches its own
address instead of the byte after it, which only matters for a `HALT` in the last
byte of a 16K page. And when an interrupt hits in the middle of an `LDIR` or
another repeating instruction, the handler does not see the few flag bits that a
real Z80 changes between repeats.

## Comparing with Fuse

```
python3 tests/run_tests.py                          # everything, about a minute
python3 tests/run_tests.py api ports                # some groups; --help lists them
python3 tests/run_tests.py mix --seed 100 --rounds 5    # other random programs
python3 tests/fuse.py engine.sna 0x8123 0x8200 --frames 200
ZXMODEL=plus3 python3 tests/run_tests.py            # both emulators as a +3 (also: plus2, plus2a)
```

The last line runs a snapshot in both emulators and compares the time and all
registers at every arrival at the given addresses. Choose addresses that are
reached regularly, but not a `HALT`: Fuse stops there again on every refetch.

Two things to know when using Fuse 1.6.0 directly:

* It opens every 128K `.sna` as a Pentagon, whatever `--machine` says. That
  machine has other timings and no contention, and if its ROMs are not installed
  Fuse hangs in an error dialog. Give it an `.szx` made by `save_szx()`: it opens
  as a real 128K and also keeps the T-state within the frame.
* With `SDL_VIDEODRIVER=dummy` in the environment `fuse-sdl` needs no X server.
