#!/usr/bin/env python3
"""Compare zxprof with the Fuse emulator (fuse-sdl 1.6.0) at breakpoints.

Usable on any program, not only on the tests in this folder:

    python3 tests/fuse.py game.szx 0x8123 0x8200 --frames 200

runs the snapshot in both emulators and checks that every arrival at the given
addresses happens at the same T-state with the same CPU registers.  With
ZXMODEL=plus3 in the environment both of them are a +3 (also: plus2, plus2a).
"""

import argparse
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from zxprof import MODEL, MODELS, T_FRAME, ZX128  # noqa: E402

# What is read at each breakpoint: (Fuse debugger expression, same from zxprof).
# The debugger computes in 32 bits, so several values fit in one print.  Keep
# the expressions short: all commands have to fit in one 128K argument.
_FIELDS = [
    ("spectrum:frames*131072+ula:tstates", lambda m, r: m.frame << 17 | m.frame_t),
    ("z80:pc*65536+z80:sp",      lambda m, r: r.pc << 16 | r.sp),
    ("z80:af*65536+z80:bc",      lambda m, r: r.af << 16 | r.bc),
    ("z80:de*65536+z80:hl",      lambda m, r: r.de << 16 | r.hl),
    ("z80:ix*65536+z80:iy",      lambda m, r: r.ix << 16 | r.iy),
    ("z80:af'*65536+z80:bc'",    lambda m, r: r.af_ << 16 | r.bc_),
    ("z80:de'*65536+z80:hl'",    lambda m, r: r.de_ << 16 | r.hl_),
    ("z80:wz*65536+z80:i*256+z80:r", lambda m, r: r.memptr << 16 | r.i << 8 | r.r),
    ("z80:q*65536+ula:mem7ffd*256+z80:im*16+z80:iff1*2+z80:iff2",
     lambda m, r: m._s.q << 16 | m.port7ffd << 8 | r.im << 4 | r.iff1 << 1 | r.iff2),
]
_NAMES = [None, ("pc", "sp"), ("af", "bc"), ("de", "hl"), ("ix", "iy"),
          ("af'", "bc'"), ("de'", "hl'"), ("memptr", "ir"), ("q", "7ffd/im/iff")]


class FuseError(RuntimeError):
    pass


def fuse_trace(breaks, snapshot=None, frames=100, stop=None, full=True, every=1, options=(), timeout=50):
    """Run Fuse and return one tuple per breakpoint hit.

    breaks holds addresses, or strings in Fuse's own syntax such as "p w 1:0"
    (any write to an even port).  Ends after the given number of frames, or
    right after the first arrival at the address stop.  With full=False only
    the time and PC/SP are recorded.  every=N, a power of two, records only in
    each N-th frame: a long run with a short trace.  options are passed on to
    fuse-sdl."""
    fields = _FIELDS if full else _FIELDS[:2]
    prints = "\n".join(f"pr {f[0]}" for f in fields)
    breaks = list(dict.fromkeys(breaks))
    cond = f" if (spectrum:frames&{every - 1})==0" if every > 1 else ""
    dbg = []
    for k, b in enumerate(breaks, 1):
        end, c = ("exit 0", "") if b == stop else ("co", cond)
        dbg.append(f"br {b if isinstance(b, str) else hex(b)}{c}\ncom {k}\n{prints}\n{end}\nend")
    dbg.append(f"br ti 40 if spectrum:frames >= {frames}\ncom {len(breaks) + 1}\nexit 0\nend")
    cmd = ["timeout", "-s", "KILL", str(timeout), "fuse-sdl", "--no-confirm-actions", "--no-sound",
           "--machine", MODELS[MODEL][4], "--speed", "100000", "--debugger-command", "\n".join(dbg), *options]
    if snapshot:
        cmd += ["--snapshot", snapshot]
    # SDL's dummy video driver needs no X server and changes nothing else
    env = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
    try:
        p = subprocess.run(cmd, env=env, capture_output=True, text=True)
    except OSError as e:
        raise FuseError(str(e)) from e
    if p.returncode:
        raise FuseError(f"fuse-sdl failed ({p.returncode}): {(p.stderr or p.stdout).strip()[-300:]}")
    v = [int(x, 16) for x in p.stdout.split() if x.startswith("0x")]
    n = len(fields)
    if len(v) % n:
        raise FuseError(f"unexpected output, {len(v)} values")
    return [tuple(v[i:i + n]) for i in range(0, len(v), n)]


def state(m, full=True):
    """The current state of a ZX128 in the format of fuse_trace()."""
    return tuple(f[1](m, m.regs) for f in (_FIELDS if full else _FIELDS[:2]))


def zxprof_trace(m, pcs, count, full=True, every=1, max_t=200 * T_FRAME):
    """The same trace from zxprof.  Like Fuse, a breakpoint on the very first
    instruction counts as an arrival.  Unlike Fuse, zxprof stops only once at a
    HALT, not on every refetch, so do not put breakpoints on HALT."""
    pcs = frozenset(pcs)
    out = [state(m, full)] if m.regs.pc in pcs and not m.frame & (every - 1) else []
    while len(out) < count and m.run_until(pcs, max_t) is not None:
        if not m.frame & (every - 1):
            out.append(state(m, full))
    return out


def describe(rec):
    s = [f"frame={rec[0] >> 17} T={rec[0] & 0x1FFFF}"]
    for (hi, lo), v in zip(_NAMES[1:], rec[1:]):
        s.append(f"{hi}={v >> 16:04X} {lo}={v & 0xFFFF:04X}")
    return " ".join(s)


def first_difference(fuse, mine):
    """None if the traces agree, else a readable description."""
    for k, (a, b) in enumerate(zip(fuse, mine)):
        if a != b:
            prev = f"\n    last equal: {describe(fuse[k - 1])}" if k else ""
            return f"record {k} of {len(fuse)}{prev}\n    fuse:       {describe(a)}\n    zxprof:     {describe(b)}"
    if len(fuse) != len(mine):
        return f"fuse has {len(fuse)} records, zxprof {len(mine)}"
    return None


def time_of(rec):
    """Absolute T-states of a record."""
    return (rec[0] >> 17) * T_FRAME + (rec[0] & 0x1FFFF)


def pc_of(rec):
    return rec[1] >> 16


def compare(pcs, snapshot=None, machine=None, full=True, every=1, **kw):
    """Run both emulators.  Returns (Fuse's trace, difference or None).

    machine: a ZX128 already in the right state; by default one is created and
    loads the snapshot."""
    trace = fuse_trace(pcs, snapshot, full=full, every=every, **kw)
    if machine is None:
        machine = ZX128()
        if snapshot:
            machine.load(snapshot)
    return trace, first_difference(trace, zxprof_trace(machine, pcs, len(trace), full, every))


def main():
    ap = argparse.ArgumentParser(description="Compare zxprof with Fuse at the given addresses.")
    ap.add_argument("snapshot", help=".szx or .sna; it is handed to Fuse as a .szx")
    ap.add_argument("pc", nargs="+", type=lambda s: int(s, 0))
    ap.add_argument("--frames", type=int, default=100)
    a = ap.parse_args()
    m = ZX128()
    m.load(a.snapshot)
    with tempfile.TemporaryDirectory() as tmp:
        # Fuse takes a 128K .sna for a Pentagon, so never pass it one
        szx = os.path.join(tmp, "x.szx")
        m.save_szx(szx)
        trace, diff = compare(a.pc, szx, frames=a.frames)
    if not trace:
        print(f"none of the addresses was reached in {a.frames} frames")
        return 1
    print(f"{'DIFFERENT' if diff else 'identical'}: {len(trace)} arrivals in {a.frames} frames")
    if diff:
        print(diff)
    return 1 if diff else 0


if __name__ == "__main__":
    sys.exit(main())
