#!/usr/bin/env python3
"""Regression tests for zxprof.  Most of them compare it with Fuse 1.6.0.

    python3 tests/run_tests.py                   everything
    python3 tests/run_tests.py api timing        only these groups
    python3 tests/run_tests.py mix --seed 9 --rounds 5     more random programs
    python3 tests/run_tests.py timing -k stack   only tests whose name matches

The environment variable ZXMODEL chooses the machine: 128 (default), plus2,
plus2a or plus3.

Groups
    api      the Python API by itself, without Fuse
    boot     the 128K ROM from power-on to the menu
    sna      .sna files as Fuse reads them
    timing   asm/*.asm (written per topic) in up to 20 placements of code, data, stack
    int      interrupts: IM 2, HALT, EI delay, lost and repeated interrupts
    ports    floating bus, reading 7FFD, time stamps of the port and write logs
    sweep    every opcode, prefixed and undocumented ones included, in 4 placements
             (except HALT, which is in int, and ED FB, a trap in Fuse)
    mix      random instruction mixes, with and without interrupts
    speed    emulated T-states per second

A comparison covers the time (frame and T-state) and all CPU registers at every
arrival at a checkpoint.
"""

import argparse
import concurrent.futures as cf
import itertools
import os
import random
import re
import struct
import subprocess
import sys
import tempfile
import time
import zlib

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fuse  # noqa: E402
import z80gen  # noqa: E402
import zxprof  # noqa: E402
from zxprof import T_FRAME, ZX128, ZXTimeout, load_sym  # noqa: E402


class Failure(Exception):
    pass


def check(cond, text):
    if not cond:
        raise Failure(text)


def randomize(m, seed):
    """Fill RAM with reproducible random bytes."""
    r = np.random.default_rng(seed)
    for b in range(8):
        m.bank(b)[:] = r.integers(0, 256, 0x4000, dtype=np.uint8)


def assemble(name, tmp, **equ):
    """Assemble asm/name.asm with pasmo.  Returns (code, symbols, symbol file)."""
    out, sym = os.path.join(tmp, "a.bin"), os.path.join(tmp, "a.sym")
    cmd = ["pasmo", "--bin"]
    for k, v in equ.items():
        cmd += ["--equ", f"{k}={v}"]
    p = subprocess.run(cmd + [name + ".asm", out, sym], cwd=os.path.join(HERE, "asm"), capture_output=True, text=True)
    check(p.returncode == 0, f"pasmo: {p.stderr}")
    with open(out, "rb") as f:
        return f.read(), load_sym(sym), sym


def expect_same(result, least=20):
    trace, diff = result
    check(not diff, diff)
    check(len(trace) >= least, f"only {len(trace)} records, the test did not run as intended")
    return trace


# ------------------------------------------------------------ directed tests

BANK2, BANK5, TOP = 0x8000, 0x6000, 0xE000      # places for the code
SCREEN, PAGED = 0x4000, 0xC000                  # places for the data
PLACES = ([(c, d, b) for c in (BANK2, BANK5) for d, b in ((SCREEN, 0), (PAGED, 7), (PAGED, 0))]
          + [(TOP, d, b) for b in (0, 7) for d in (SCREEN, PAGED)])


def place_name(code, data, bank, stack):
    return (f"code {'bank 2' if code == BANK2 else 'bank 5' if code == BANK5 else f'C000/{bank}'}, "
            f"data {'bank 5' if data == SCREEN else f'C000/{bank}'}, stack bank {5 if stack < 0x8000 else 2}")


def load_test(name, tmp, code, data, bank, stack):
    """Assemble a test and return (snapshot path, symbols)."""
    vec = 0x5D if stack < 0x8000 else 0xBD      # the vector shares the stack's bank
    other = 0xA000 if data == SCREEN or bank & 1 else 0x5000
    m = ZX128()
    binary, sym, _ = assemble(name, tmp, CODE=code, DATA=data, OTHER=other, BANK=bank, STACK=stack, VEC=vec, A14=0x40 * m.plus3)
    randomize(m, zlib.crc32(name.encode()))
    # I in ROM, bank 5, bank 2 and C000 in turn
    m.regs.i = (0x3F, 0x5B, 0xBE, 0xFE)[((code >> 13) + (data >> 14) + bank + (stack < 0x8000)) % 4]
    m.port7ffd = 0x10 | bank
    m.write(code, binary)
    m.regs.pc, m.regs.sp = code, stack
    path = os.path.join(tmp, "t.szx")
    m.save_szx(path)
    return path, sym


def directed(name, code, data, bank, stack, frames, every=1):
    """Compare the marks of asm/name.asm over a number of frames."""
    with tempfile.TemporaryDirectory() as tmp:
        path, sym = load_test(name, tmp, code, data, bank, stack)
        marks = {v: k for k, v in sym.items() if k.startswith("mark")}
        trace = expect_same(fuse.compare(marks, path, frames=frames, every=every))
    # agreeing on a crashed program proves little: all parts must run to the end
    last = {fuse.pc_of(r): r[0] >> 17 for r in trace}
    for pc, k in marks.items():
        check(last.get(pc, -1) >= frames - 10, f"{k} was last reached in frame {last.get(pc)} of {frames}")
    return f"{len(trace)} arrivals"


TIMING = ["fill", "stack", "block", "exchange", "index", "cb", "arith16", "jumps", "ports", "edges"]


def group_timing(a):
    for name in TIMING:
        for (code, data, bank), stack in itertools.product(PLACES, (0xBF00, 0x5F00)):
            if name == "edges" and (code == BANK2 or data == PAGED):
                continue                        # its data is at the page edges only
            yield (f"{name}: {place_name(code, data, bank, stack)}", directed,
                   (name, code, data, bank, stack, a.frames // 64 * 64 + 1, 64))


def group_int(a):
    for name in ("im2", "int_short", "int_ei", "int_halt"):
        for (code, data, bank), stack in itertools.product(PLACES, (0xBF00, 0x5F00)):
            if name == "int_halt" and code != TOP:
                continue                        # needs 7FFF/8000 and BFFF/C000 free
            yield (f"{name}: {place_name(code, data, bank, stack)}", directed,
                   (name, code, data, bank, stack, 150))


# --------------------------------------------------------------------- ports

def group_ports(a):
    for code, bank, stack in ((BANK2, 0, 0xBF00), (BANK5, 7, 0xBF00), (TOP, 7, 0x5F00)):
        yield (f"floating: {place_name(code, SCREEN, bank, stack)}", directed,
               ("floating", code, SCREEN, bank, stack, 200))
    yield "reading port 7FFD writes the bus value back to it (but not on a +3)", read_7ffd, ()
    yield "two devices answering the same IN", shared_ports, ()
    yield "port_log time stamps", port_times, ()
    yield "write_log time stamps", write_times, ()


def read_7ffd():
    values = set()
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "t.szx")
        starts = [100, 60000] + [14341 + 228 * k + k for k in range(16)]
        for port, t in itertools.product((0x7FFD, 0x3FFD), starts):         # contended and not
            m = ZX128()
            randomize(m, t)
            for b in (5, 7):
                m.bank(b)[:] &= 0xDF            # screen bytes that do not lock the paging
            # ld bc,port : in a,(c) : 8005: ld hl,0c000h : ld e,(hl) : 8009: jr 8009
            m.write(0x8000, b"\x01" + struct.pack("<H", port) + bytes.fromhex("ed78 2100c0 5e 18fe"))
            m.regs.pc, m.regs.sp, m.port7ffd, m.frame_t = 0x8000, 0xBF00, 0x10, t
            m.save_szx(path)
            trace = fuse.fuse_trace([0x8005, 0x8009], path, frames=1, stop=0x8009)
            check(len(trace) == 2, f"{len(trace)} records")
            m = ZX128()
            m.load(path)
            diff = fuse.first_difference(trace, fuse.zxprof_trace(m, [0x8005, 0x8009], 2))
            check(not diff, f"port {port:04X}, start T {t}: {diff}")
            values.add(m.port7ffd)
    check(values == {0x10} if m.plus3 else len(values) > 5, f"only the values {values} were seen")
    return f"{len(values)} different values latched"


def shared_ports():
    """Even ports with A15=A14=1 and A1=0 select both the ULA and the AY.  (+3:
    without them; in Fuse only one of the two answers there.)"""
    m = ZX128()
    code = b"\xF3\x11\x00\x40"                                      # di : ld de,4000h
    for reg, val in ((0, 0x5A), (7, 0x40), (14, 0x33), (15, 0x0F)):
        code += bytes([0x01, 0xFD, 0xFF, 0x3E, reg, 0xED, 0x79])    # select AY register
        code += bytes([0x06, 0xBF, 0x3E, val, 0xED, 0x79])          # write it
        for port in (0xFFFD, 0xFFFC, 0xC0FC, 0xBFFD, 0xBFFC, 0x7FFE, 0xFFFE, 0x001F):
            if m.plus3 and port & 0x8003 == 0x8000:
                continue
            code += b"\x01" + struct.pack("<H", port) + b"\xED\x78"  # in a,(c)
            code += b"\xAB\x07\x82\x5F\x57"                         # mix A into DE
    end = 0x8000 + len(code)
    m.write(0x8000, code + b"\x18\xFE")
    m.regs.pc, m.regs.sp, m.port7ffd = 0x8000, 0xBF00, 0x10
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "t.szx")
        m.save_szx(path)
        expect_same(fuse.compare([end], path, frames=2, stop=end), least=1)
    return "same values"


def port_times():
    with tempfile.TemporaryDirectory() as tmp:
        path, _ = load_test("ports", tmp, BANK5, PAGED, 7, 0xBF00)
        want = [fuse.time_of(r) for r in fuse.fuse_trace(["p w 1:0", "p w 1:1"], path, frames=20, full=False)]
        m = ZX128()
        m.load(path)
        m.log_ports()
        m.run_frames(21)
        got = [t for t, *_ in m.port_log][:len(want)]
    check(len(want) > 1000 and got == want, "times differ from Fuse")
    return f"{len(want)} OUTs"


def write_times():
    """Every kind of write: LD, INC (HL), PUSH, LDIR, (IX+d), EX (SP),HL, interrupts."""
    table = zxprof._view(zxprof._lib.zx_contention(ZX128().plus3), np.uint8, T_FRAME + 1024)
    total = 0
    for name, (code, data, bank), stack in (
            ("fill", (BANK2, SCREEN, 0), 0xBF00), ("cb", (BANK2, PAGED, 7), 0xBF00), ("stack", (BANK5, SCREEN, 0), 0x5F00),
            ("stack", (BANK2, PAGED, 0), 0xBF00), ("block", (BANK2, SCREEN, 0), 0xBF00), ("block", (TOP, PAGED, 0), 0xBF00),
            ("index", (BANK5, PAGED, 7), 0x5F00), ("arith16", (BANK2, SCREEN, 0), 0x5F00), ("im2", (BANK2, PAGED, 0), 0x5F00)):
        with tempfile.TemporaryDirectory() as tmp:
            path, _ = load_test(name, tmp, code, data, bank, stack)
            m = ZX128()
            m.load(path)
            m.watch_writes(0x4000, 0x10000)
            m.run_frames(40)
            log = m.write_log_array
            seen = np.unique(log["addr"])               # up to 60 of the addresses, evenly spread
            some = seen[::-(-len(seen) // 60)]
            log = log[np.isin(log["addr"], some)]
            frames = max(1, min(39, 40 * 4000 // len(log)))     # Fuse needs a while per record
            trace = fuse.fuse_trace([f"w {a}" for a in some.tolist()], path, frames=frames, full=False)
        # Fuse stops at the start of the write cycle, the log has its end.  Whether
        # the ULA delays it depends on the address, which Fuse does not tell.
        want = [fuse.time_of(r) + 3 + (int(table[r[0] & 0x1FFFF]) if e["page"] & (4 if m.plus3 else 1) else 0)
                for r, e in zip(trace, log)]
        got = log["t"][:len(trace)].tolist()
        check(len(want) > 100 and got == want, f"{name}: times differ from Fuse")
        total += len(want)
    return f"{total} writes"


# ---------------------------------------------------------------------- boot

def boot(frames):
    # interrupt handler, printing, key scan, editor, menu: 0x0038 comes once a frame
    pcs = [0x0038, 0x0010, 0x0028, 0x0048, 0x02BF, 0x15F2, 0x0B24]
    return f"{len(expect_same(fuse.compare(pcs, frames=frames, machine=ZX128(model='128')), 300))} arrivals"


def group_boot(a):
    if zxprof.MODEL == "128":
        yield "128K ROM from power-on", boot, (400,)


# ----------------------------------------------------------------------- .sna

def sna(ctx, bank):
    """Fuse takes a 128K .sna for a Pentagon, with other timings, so only the
    registers and a checksum of all RAM banks can be compared."""
    prog = z80gen.Program("sna", z80gen.CONTEXTS[ctx], opcodes=[(b"", 0)] * 8, passes=1).build()
    m, r = prog.machine, prog.machine.regs
    m.port7ffd = 0x10 | bank
    r.af_, r.bc_, r.de_, r.hl_, r.ix, r.iy, r.i, r.r = 0x1122, 0x3344, 0x5566, 0x7788, 0x99AA, 0xBBCC, 0x3D, 0xEE
    roms = [x for k, n in enumerate((0, 1, 1)) for x in (f"--rom-pentagon-{k}", f"{zxprof.ROM_DIR}/128-{n}.rom")]
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "t.sna")
        m.save_sna(path)
        trace = fuse.fuse_trace(prog.checkpoints, path, frames=200, stop=prog.done, options=roms)
        n = ZX128()
        n.load(path)
    mine = fuse.zxprof_trace(n, prog.checkpoints, 9)
    check(len(trace) == len(mine) == 9 and trace[-1][0] != mine[-1][0], "the program did not finish")
    diff = fuse.first_difference([(0, *t[1:]) for t in trace], [(0, *t[1:]) for t in mine])
    check(not diff, diff)
    return "registers and all banks"


def group_sna(a):
    if zxprof.MODEL != "128":
        return
    for ctx, bank in ((0, 0), (0, 5), (0, 2), (3, 7)):
        yield f"written by zxprof, read by Fuse, bank {bank} paged", sna, (ctx, bank)


# ----------------------------------------------------------- random programs

def run_program(prog):
    prog.build()
    with tempfile.TemporaryDirectory() as tmp:
        roms = []
        for k in range(zxprof.MODELS[zxprof.MODEL][2]):
            rom = os.path.join(tmp, f"rom{k}")
            with open(rom, "wb") as f:
                f.write(prog.machine.bank(8 + k).tobytes())
            roms += [f"--rom-{zxprof.MODELS[zxprof.MODEL][4]}-{k}", rom]
        path = os.path.join(tmp, "t.szx")
        prog.machine.save_szx(path)
        trace = fuse.fuse_trace(prog.checkpoints, path, frames=prog.frames + 20, stop=prog.done, options=roms)
    mine = fuse.zxprof_trace(prog.machine, prog.checkpoints, len(trace))
    diff = fuse.first_difference(trace, mine)
    if diff:
        k = next((i for i, (x, y) in enumerate(zip(trace, mine)) if x != y), 0) % (prog.n)
        raise Failure(f"{diff}\n    {prog.text[k]}")
    check(trace and fuse.pc_of(trace[-1]) == prog.done, "the program did not finish in Fuse")
    return f"{prog.n} slots, {len(trace)} checkpoints, {prog.frames} frames"


def sweep(ctx, seed, part, parts, passes):
    ops = z80gen.all_opcodes()
    random.Random(seed).shuffle(ops)
    ops = ops[part::parts]
    prog = z80gen.Program(f"{seed}.{part}", z80gen.CONTEXTS[ctx], opcodes=ops, passes=passes)
    check(prog.n == len(ops), "opcodes left out")
    return run_program(prog)


def mix(ctx, seed, interrupts, passes):
    return run_program(z80gen.Program(seed, z80gen.CONTEXTS[ctx], interrupts=interrupts,
                                      slot=64, n_ins=8, passes=passes))


def group_sweep(a):
    parts = -(-len(z80gen.all_opcodes()) // 220)
    for r, (c, ctx), p in itertools.product(range(a.rounds), enumerate(z80gen.CONTEXTS), range(parts)):
        yield f"seed {a.seed + r}, part {p + 1}/{parts}, code in {ctx.name}", sweep, (c, a.seed + r, p, parts, a.passes)


def group_mix(a):
    for r, (c, ctx), i in itertools.product(range(a.rounds), enumerate(z80gen.CONTEXTS), (False, True)):
        yield (f"seed {a.seed + r}, {'with interrupts' if i else 'no interrupts'}, code in {ctx.name}",
               mix, (c, a.seed + r, i, a.passes))


# ----------------------------------------------------------------------- API

def demo_machine(tmp, name="im2"):
    path, sym = load_test(name, tmp, BANK2, PAGED, 7, 0xBF00)
    m = ZX128()
    m.load(path)
    return m, sym


def full_state(m):
    return fuse.state(m), m._s.fe, bytes(m._s.ay), [m.bank(b).tobytes() for b in range(8)]


def api_snapshots():
    with tempfile.TemporaryDirectory() as tmp:
        m, _ = demo_machine(tmp)
        m.run(1234567)
        p = os.path.join(tmp, "x")
        for ext in (".szx", ".sna"):
            for ram in range(8):
                m.port7ffd = 0x10 | ram | 8 * (ram & 1)
                getattr(m, "save_" + ext[1:])(p + ext)
                n = ZX128()
                n.load(p + ext)
                want, got = full_state(m), full_state(n)
                if ext == ".sna":       # keeps neither time, MEMPTR, Q nor the AY
                    check(want[0][1:7] == got[0][1:7] and want[3] == got[3], f".sna bank {ram}")
                    check((n.regs.i, n.regs.r, n.regs.im, n.regs.iff, n.port7ffd, n.border)
                          == (m.regs.i, m.regs.r, m.regs.im, m.regs.iff, m.port7ffd, m.border), ".sna registers")
                    check(os.path.getsize(p + ext) == (147487 if ram in (2, 5) else 131103), ".sna size")
                else:
                    check(got[0][1:] == want[0][1:] and got[1:] == want[1:], f".szx bank {ram}")
                    check(n.frame_t == m.frame_t, ".szx time")
        # a 48K .sna: registers in the header, PC on the stack
        ram = bytearray(0xC000)
        ram[0x9000 - 0x4000:0x9002 - 0x4000] = b"\x34\x82"
        head = struct.pack("<B9HBBHHBB", 0x3F, 1, 2, 3, 4, 5, 6, 7, 8, 9, 4, 0x85, 0x1234, 0x9000, 1, 2)
        with open(p + "48.sna", "wb") as f:
            f.write(head + ram)
        n = ZX128()
        n.load(p + "48.sna")
        r = n.regs
        check((r.pc, r.sp, r.af, r.hl, r.ix, r.iy, r.bc_, r.r, r.iff, r.im, n.border, n.port7ffd)
              == (0x8234, 0x9002, 0x1234, 5, 9, 8, 3, 0x85, 1, 1, 2, 0x30), "48K .sna")
    return ".sna and .szx round trips"


def api_slicing():
    """However a run is cut up, and with every observer on, it is the same run."""
    with tempfile.TemporaryDirectory() as tmp:
        a, sym = demo_machine(tmp)
        b, _ = demo_machine(tmp)
        r = random.Random(5)
        a.run(3000000)
        b.prof_enable()
        b.log_ports()
        b.watch_writes(0xC000, 0x10000)
        while b.t < a.t:
            left = a.t - b.t
            if r.random() < 0.5:
                b.run(min(left, r.randrange(1, 3000)))
            else:
                b.run_until({sym["mark2"], sym["markh"]}, min(left, r.randrange(1, 90000)))
        check(full_state(a) == full_state(b) and a.t == b.t, "a sliced run differs")
        check(b.prof_total == b.t, f"profile sums to {b.prof_total}, elapsed {b.t}")
        check(b.prof_int[1] == b.frame and b.prof_int[0] == 19 * b.frame + b.prof_int[2], "interrupt accounting")
        check(b.write_count == len(b.write_log) > 1000 and len(b.port_log) == b.frame + 1, "log sizes")
    return "sliced, profiled and logged runs agree"


def api_ear():
    """The signal of a tape recorder can be read at bit 6 of port FE."""
    m = ZX128()
    m.write(0x8000, bytes.fromhex("af d3 fe db fe c9"))     # xor a : out (0FEh),a : in a,(0FEh) : ret
    for ear in (0, 1, 1, 0, 1):
        m.ear = ear
        m.regs.sp = 0xBF00
        m.call(0x8000)
        check(m.regs.a == 0xBF | ear << 6 and m.ear == ear, "tape signal")
    m.ear = None
    m.call(0x8000)
    check(m.regs.a == 0xBF and m.ear is None, "no tape recorder")
    return "a tape recorder's signal is heard"


def api_calls():
    m = ZX128()
    m.regs.sp = 0xBF00
    m.write(0x8000, bytes.fromhex("06 05 10 fe c9"))        # ld b,5 : djnz $ : ret
    check(m.call(0x8000) == 7 + 4 * 13 + 8 + 10, "T-states of a call")
    check(m.regs.sp == 0xBF00 and m.regs.pc == 0, "call() must restore SP and PC")
    m.write(0x8100, bytes.fromhex("72 24 73 c9"))           # ld (hl),d : inc h : ld (hl),e : ret
    check(m.call(0x8100, hl=0xC000, de=0x1234) == 7 + 4 + 7 + 10, "call() with registers")
    check(m.read(0xC000) == b"\x12" and m.read(0xC100) == b"\x34", "result of the call")
    # the same with the write contended: at T 14361 the ULA makes it wait
    m.frame_t = 14361 - 4                                   # ld (hl),d writes at 14361, ld (hl),e at 14378
    check(m.call(0x8100, hl=0x4000) == 7 + 6 + 4 + 7 + 5 + 10, "contended call")
    m.write(0x8200, b"\x18\xFE")
    try:
        m.call(0x8200, 5000)
        check(False, "call() must time out")
    except ZXTimeout:
        pass
    m.regs.pc = 0x8200
    check(m.run_until(0x9000, 1000) is None and m.run_until({0x8200}, 1000) == 0x8200, "run_until")
    for bank in (3, 4):
        m.port7ffd = bank
        m.write(0xC000, b"\x18\xFE")
        m.regs.pc = 0xC000
        check((m.run_until((4, 0xC000), 1000) is None) == (bank != 4), "breakpoint in one bank")
    check(m.step() == 12, "step")
    return "call, run_until, step"


def api_logs():
    m = ZX128()
    m.regs.sp, m.regs.pc = 0xBF00, 0x8000
    # ld a,17h : ld bc,7ffdh : out (c),a : ld hl,0c000h : ld (hl),a : ld a,2 : out (0feh),a : jr $
    m.write(0x8000, bytes.fromhex("3e17 01fd7f ed79 2100c0 77 3e02 d3fe 18fe"))
    m.log_ports()
    m.watch_writes(0xC000, bank=7)
    m.run(1000)
    check(m.port_log == [(17 + 8 + 1, 0x8005, 0x7FFD, 0x17), (17 + 12 + 10 + 7 + 7 + 7 + 1, 0x800D, 0x02FE, 2)], str(m.port_log))
    check(m.write_log == [(17 + 12 + 10 + 7, 0x800A, 0xC000, 0x17)], str(m.write_log))
    check(m.write_log_array["page"].tolist() == [7] and m.border == 2 and m.bank(7)[0] == 0x17, "page and border")
    m.watch_writes(0xC000, bank=0, log=False)
    m.regs.pc = 0x8000
    m.run(1000)
    check(m.write_count == 0, "the write went to bank 7, not 0")
    return "port and write logs"


def api_profile():
    with tempfile.TemporaryDirectory() as tmp:
        binary, sym, symfile = assemble("jumps", tmp, CODE=0xC000, DATA=0x4000, BANK=1, STACK=0xBF00, VEC=0xBD)
        m = ZX128()
        m.port7ffd = 0x11
        m.write(0xC000, binary)
        m.regs.pc, m.regs.sp = 0xC000, 0xBF00
        m.prof_enable()
        m.run(500000)
        m.run_until(sym["mark1"], 5000)                     # whole loops only
        used = m.t
        i = m.phys(sym["mark1"], bank=1)
        check(i == 0x4000 + sym["mark1"] - 0xC000 and m.prof_n[i] > 100, "physical index")
        check(m.prof_total == used, "profile total")
        rows = {r[0]: r for r in m.prof_by_symbol(symfile, bank=1)}
        check(sum(r[1] for r in rows.values()) == used and rows["mark1"][2] == m.prof_n[i], "profile by symbol")
        check(rows["l5"][2] == 5 * rows["mark2"][2] > 0, "calls of a loop label")
        check(rows["l5"][3] > 0, "contention in bank 1")
        folded = {r[0]: r for r in m.prof_by_symbol([(symfile, 1)], ignore=r"^l\d")}
        check("l5" not in folded and sum(r[1] for r in folded.values()) == used, "ignored labels")
        text = m.report((symfile, 1))
        check("mark2" in text and "mark2" not in m.report(symfile, bank=0), text)   # symbols of another bank
        check(len(m.report(symfile, bank=1, top=3).splitlines()) == 1 + 3 + 1 + 1, "header, 3 rows, rest, total")
        m.prof_reset()
        check(m.prof_total == 0 and not m.prof_n.any(), "prof_reset")
        m.prof_enable(False)
        m.run(1000)
        check(m.prof_total == 0, "prof_enable(False)")
        # HALT counts once, however long it lasts
        m.write(0x8000, b"\xF3\x76")
        m.regs.pc = 0x8000
        m.prof_enable()
        m.run(200000)
        i = m.phys(0x8001)
        check(m.prof_n[i] == 1 and m.prof_t[i] > 190000, "HALT")
    return "profile arrays and report"


def api_contention():
    """prof_t - prof_c is, for every instruction, its time without the ULA's waits."""
    table = zxprof._view(zxprof._lib.zx_contention(ZX128().plus3), np.uint8, T_FRAME + 1024)
    saved, share = table.copy(), []
    for name in TIMING[:-1]:
        with tempfile.TemporaryDirectory() as tmp:
            path, sym = load_test(name, tmp, BANK5, PAGED, 7, 0x5F00)
            runs = []
            try:
                for on in (1, 0):
                    table[:] = saved * on
                    m = ZX128()
                    m.load(path)
                    m.prof_enable()
                    for _ in range(400):
                        check(m.run_until(sym["mark1"], T_FRAME), name)
                    runs.append(m)
            finally:
                table[:] = saved
        a, b = runs
        check((a.prof_n == b.prof_n).all() and not b.prof_c.any(), f"{name}: the two runs differ")
        check((a.prof_t - a.prof_c == b.prof_t).all(), f"{name}: wrong contention share")
        share.append(100 * int(a.prof_c.sum()) // a.prof_total)
    check(min(share) >= 5, str(share))
    return f"{len(share)} programs, {min(share)}-{max(share)}% contention"


def api_garbage():
    """A crashed program must not take the emulator with it."""
    r = np.random.default_rng(3)
    fills = [0xDD, 0xFD, 0xED, 0xCB, 0x00, 0xFF, 0x76, 0xC5] + [None] * 60
    for fill in fills:
        m = ZX128()
        for b in range(10):
            m.bank(b)[:] = r.integers(0, 256, 0x4000, dtype=np.uint8) if fill is None else fill
        m.regs.pc, m.regs.iff, m.regs.im = 0x5F00, 1, 2
        m.prof_enable()
        m.watch_writes(0, 0x10000, log=False)
        m.run_frames(30)
        check(m.frame == 30 and m.prof_total == m.t, f"memory full of {fill}")
    return f"{len(fills)} images"


def api_keyboard():
    """Use the ROM: pick 48 BASIC from the menu, then type BORDER 2."""
    m = ZX128()
    m.run_frames(150)

    def press(*keys):
        m.set_keys(keys)
        m.run_frames(6)
        m.set_keys()
        m.run_frames(12)

    for _ in range(3):
        press("caps", "6")                                  # cursor down
    press("enter")
    m.run_frames(60)
    check(m.port7ffd & 0x30 == 0x30, "the menu did not start 48 BASIC")
    for k in ("enter", "b", "2", "enter"):
        press(k)
    check(m.border == 2, f"border is {m.border}")
    seen = set()
    for row, keys in enumerate(zxprof._KEY_ROWS):           # the whole matrix, one key at a time
        for bit, k in enumerate(keys.split()):
            m.set_keys([k])
            for half in range(8):
                m.write(0x8000, bytes([0x3E, 0xFF ^ (1 << half), 0xDB, 0xFE, 0x18, 0xFE]))
                m.regs.pc, m.regs.iff = 0x8000, 0
                m.run(40)
                got = m.regs.a & 0x1F
                check(got == (0x1F ^ (1 << bit) if half == row else 0x1F), f"key {k}, half row {half}")
            seen.add((row, bit))
    check(len(seen) == 40, "40 keys")
    return "typed BORDER 2 in 48 BASIC; 40 keys"


def api_screenshot():
    def pixels(path):
        with open(path, "rb") as f:
            d = f.read()
        w, h = struct.unpack(">II", d[16:24])
        pal = d[d.index(b"PLTE") + 4:][:48]
        k = d.index(b"IDAT")
        raw = np.frombuffer(zlib.decompress(d[k + 4:k + 4 + int.from_bytes(d[k - 4:k], "big")]), np.uint8)
        return np.frombuffer(pal, np.uint8).reshape(16, 3)[raw.reshape(h, w + 1)[:, 1:]]

    m = ZX128()
    m.write(0x4925, 0x80)                                   # line 73, column 5, leftmost pixel
    m.write(0x5800 + 9 * 32 + 5, 0x40 | 2)                  # bright, paper 0, ink 2
    m.write(0x5800, 0x80 | 4 << 3 | 1)                      # flash, paper 4, ink 1
    m.bank(7)[0x1800:0x1B00] = 6 << 3
    m._s.fe = 5
    with tempfile.TemporaryDirectory() as tmp:
        p = os.path.join(tmp, "s.png")
        m.screenshot(p, scale=1)
        img = pixels(p)
        check(img.shape == (192, 256, 3), str(img.shape))
        check((img[73, 40] == (255, 0, 0)).all() and np.count_nonzero(img[72:80].any(axis=2)) == 1, "bright red pixel")
        check((img[:8, :8] == (0, 0xCD, 0)).all() and not img[8:72].any(), "green paper")
        m.screenshot(p, scale=1, flash=1)
        check((pixels(p)[0, 0] == (0, 0, 0xCD)).all(), "flashing")
        m.screenshot(p, screen=7, scale=3, border=True)
        img = pixels(p)
        check(img.shape == (240 * 3, 320 * 3, 3) and (img[0, 0] == (0, 0xCD, 0xCD)).all()
              and (img[360, 480] == (0xCD, 0xCD, 0)).all(), "screen 7 with border")
        m.port7ffd = 8
        m.screenshot(p, scale=1)
        check((pixels(p)[0, 0] == (0xCD, 0xCD, 0)).all(), "displayed screen")
    return "PNG pixels"


def api_cli():
    with tempfile.TemporaryDirectory() as tmp:
        path, _ = load_test("fill", tmp, BANK2, SCREEN, 0, 0xBF00)
        png = os.path.join(tmp, "o.png")
        p = subprocess.run([sys.executable, zxprof.__file__, path, "-n", "20", "--sym", os.path.join(tmp, "a.sym"),
                            "-o", png, "--border"], capture_output=True, text=True)
        check(p.returncode == 0 and "mark1" in p.stdout and os.path.getsize(png) > 100, p.stdout + p.stderr)
    return "command line"


def api_readme():
    """The first example in README.md prints what the README says."""
    with open(os.path.join(HERE, "..", "README.md")) as f:
        code, table = re.findall(r"^```(?:python)?\n(.*?)^```", f.read(), re.S | re.M)[:2]
    with tempfile.TemporaryDirectory() as tmp:
        p = subprocess.run([sys.executable, "-c", code], cwd=tmp, capture_output=True, text=True,
                           env=dict(os.environ, PYTHONPATH=os.path.join(HERE, "..")))
        check(p.stdout == "204\n207\n" + table and os.path.exists(os.path.join(tmp, "out.png")), p.stdout + p.stderr)
    return "README example"


def group_api(a):
    for fn in (api_snapshots, api_slicing, api_ear, api_calls, api_logs, api_profile, api_contention, api_garbage, api_keyboard,
               api_screenshot, api_cli, api_readme):
        yield fn.__name__[4:], fn, ()


# --------------------------------------------------------------------- speed

def speed(profile):
    out = []
    for name, kw in (("random mix", {}), ("LD (HL),r runs", {"name": "fill"}), ("LDIR and loops", {"name": "im2"})):
        with tempfile.TemporaryDirectory() as tmp:
            if kw:
                m, sym = demo_machine(tmp, **kw)
                alive = sym["mark1"]
            else:
                prog = z80gen.Program(1, z80gen.CONTEXTS[0], interrupts=True, slot=64, n_ins=8, passes=1500).build()
                m, alive = prog.machine, prog.checkpoints[0]
        m.prof_enable(profile)
        m.run_frames(100)
        t0 = time.perf_counter()
        used = m.run_frames(1000)
        out.append((used / (time.perf_counter() - t0) / 1e6, name))
        check(m.run_until(alive, 5 * T_FRAME), f"{name}: ended during the measurement")
    check(min(out)[0] >= 100, f"{min(out)[0]:.0f} million T/s is below 100")
    return ", ".join(f"{name} {v:.0f}" for v, name in out) + " million T/s"


def group_speed(a):
    yield "profiling on", speed, (True,)
    yield "profiling off", speed, (False,)


# -------------------------------------------------------------------- runner

GROUPS = {"api": group_api, "boot": group_boot, "sna": group_sna, "timing": group_timing, "int": group_int, "ports": group_ports,
          "sweep": group_sweep, "mix": group_mix, "speed": group_speed}


def run_one(job):
    group, name, fn, args = job
    try:
        return group, name, True, fn(*args)
    except Exception as e:      # noqa: BLE001 - any error is a failed test
        text = str(e) if isinstance(e, Failure) else f"{type(e).__name__}: {e}"
        return group, name, False, text


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("groups", nargs="*", metavar="group", help=" ".join(GROUPS))
    ap.add_argument("-j", type=int, default=3, help="parallel processes (default 3)")
    ap.add_argument("-k", default="", help="only tests whose name contains this")
    ap.add_argument("-v", action="store_true", help="list passed tests too")
    ap.add_argument("-x", action="store_true", help="stop at the first failure")
    ap.add_argument("--seed", type=int, default=1, help="first seed for sweep and mix")
    ap.add_argument("--rounds", type=int, default=1, help="number of seeds")
    ap.add_argument("--passes", type=int, default=20, help="loops per random program")
    ap.add_argument("--frames", type=int, default=128, help="frames per timing test, each 64th is recorded")
    a = ap.parse_args()
    if set(a.groups) - set(GROUPS):
        ap.error(f"groups are: {' '.join(GROUPS)}")
    jobs = [(g, *t) for g in GROUPS if not a.groups or g in a.groups for t in GROUPS[g](a) if a.k in t[0]]
    alone = [j for j in jobs if j[0] == "speed"]            # not while other tests use the CPU
    jobs = [j for j in jobs if j[0] != "speed"]
    total, failed, t0 = {}, 0, time.time()

    def show(res):
        nonlocal failed
        group, name, ok, info = res
        total.setdefault(group, [0, 0])[0 if ok else 1] += 1
        failed += not ok
        if a.v or not ok or group == "speed":
            print(f"{'pass' if ok else 'FAIL'}  {group:6}  {name}: {info}", flush=True)

    pool = cf.ProcessPoolExecutor(a.j)
    for res in itertools.chain(pool.map(run_one, jobs), map(run_one, alone)):
        show(res)
        if failed and a.x:
            break
    pool.shutdown(cancel_futures=True)
    print(f"{'group':8} passed failed   ({time.time() - t0:.0f} s)")
    for g, (ok, bad) in total.items():
        print(f"{g:8} {ok:6} {bad:6}")
    print("FAILED" if failed else "all passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
