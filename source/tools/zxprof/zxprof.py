#!/usr/bin/env python3
"""zxprof - scriptable, cycle-exact ZX Spectrum 128K / +2 / +2A / +3 emulator
and profiler.

See README.md for the API and its conventions.  The emulator itself is
zxcore.c, which is compiled on first use.
"""

import argparse
import bisect
import ctypes as C
import os
import re
import shlex
import struct
import subprocess
import sys
import tempfile
import zlib

import numpy as np

__all__ = ["ZX128", "ZXTimeout", "load_sym", "build", "CPU_HZ", "T_LINE", "T_FRAME", "MODEL", "MODELS"]

HERE = os.path.dirname(os.path.abspath(__file__))
ROM_DIR = "/usr/share/spectrum-roms"
CFLAGS = ["-O3", "-std=gnu11", "-Wall", "-Wextra", "-shared", "-fPIC", "-fvisibility=hidden"]

CPU_HZ = 3546900
T_LINE = 228
T_FRAME = 70908
PAGE = 0x4000
N_PAGES = 12                    # RAM banks 0-7, ROM 0, ROM 1 (+2A and +3: ROM 0-3)
RETURN_ADDR = 0x0000            # sentinel pushed by ZX128.call()

# model: (is it a +2A / +3?, name of its ROM files, their number, its number in .szx files, its name in Fuse)
MODELS = {"128": (0, "128", 2, 2, "128"), "plus2": (0, "plus2", 2, 3, "plus2"),
          "plus2a": (1, "plus3", 4, 4, "plus2a"), "plus3": (1, "plus3", 4, 5, "plus3")}
MODEL = os.environ.get("ZXMODEL", "128")        # what ZX128() creates if nothing else is said


class ZXTimeout(RuntimeError):
    """ZX128.call() ran out of T-states before the routine returned."""


# --------------------------------------------------------------------- C side

_u8, _u16, _u32, _u64, _i32 = C.c_uint8, C.c_uint16, C.c_uint32, C.c_uint64, C.c_int32


class _Log(C.Structure):
    _fields_ = [("buf", C.c_void_p), ("n", _u64), ("cap", _u64), ("total", _u64), ("max", _u64)]


class _State(C.Structure):      # the public head of struct zx in zxcore.c
    _fields_ = (
        [(r, _u8) for r in "cbedlhaf"]
        + [(r, _u16) for r in ("ix", "iy", "sp", "pc", "bc_", "de_", "hl_")]
        + [("a_", _u8), ("f_", _u8), ("memptr", _u16)]
        + [(r, _u8) for r in ("i", "r", "r7", "iff1", "iff2", "im", "halted", "q",
                              "p7ffd", "locked", "fe", "ay_sel")]
        + [("ay", _u8 * 16), ("keys", _u8 * 8)]
        + [(r, _u8) for r in ("prof_on", "log_ports", "watching", "int_hold", "ear")]
        + [("ft", _u32), ("ei_at", _i32), ("ldair_at", _i32), ("frame", _u64)]
        + [("int_t", _u64), ("int_n", _u64), ("int_c", _u64)]
        + [("ports", _Log), ("writes", _Log)])


_EVENT = np.dtype([("t", "<u8"), ("pc", "<u2"), ("addr", "<u2"),
                   ("value", "u1"), ("page", "u1"), ("pad", "<u2")])
_PROF = np.dtype([("t", "<u8"), ("n", "<u8"), ("c", "<u8")])


def build(force=False):
    """Compile zxcore.c if the shared library is missing or out of date."""
    src, lib = os.path.join(HERE, "zxcore.c"), os.path.join(HERE, "zxcore.so")
    if force or not os.path.exists(lib) or os.path.getmtime(lib) < os.path.getmtime(src):
        fd, tmp = tempfile.mkstemp(suffix=".so", dir=HERE)
        os.close(fd)
        try:                    # build aside and rename: safe with parallel runs
            subprocess.run([*shlex.split(os.environ.get("CC", "gcc")), *CFLAGS, "-o", tmp, src], check=True)
            os.chmod(tmp, 0o755)
            os.replace(tmp, lib)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)
    return lib


def _load():
    lib = C.CDLL(build())    # not PyDLL: the GIL is released while emulating
    st, u16p = C.POINTER(_State), C.POINTER(_u16)
    for name, res, args in [
            ("zx_new", st, []), ("zx_free", None, [st]), ("zx_reset", None, [st]),
            ("zx_run", None, [st, _u64]),
            ("zx_run_until", C.c_int, [st, u16p, u16p, C.c_int, _u64]),
            ("zx_watch", None, [st, _u32, _u32, _u16]),
            ("zx_set_7ffd", None, [st, C.c_int]), ("zx_page", _u8, [st, C.c_int]),
            ("zx_mem", C.c_void_p, [st]), ("zx_prof", C.c_void_p, [st]),
            ("zx_prof_reset", None, [st]), ("zx_contention", C.c_void_p, [C.c_int]),
            ("zx_model", None, [st, C.c_int]), ("zx_set_1ffd", None, [st, C.c_int]), ("zx_get_1ffd", _u8, [st]),
            ("zx_view_on", None, [st, C.c_int]), ("zx_view", None, [st, C.c_void_p]),
            ("zx_floating_bus", _u8, [st, _u32]), ("zx_state_size", _u32, [])]:
        fn = getattr(lib, name)
        fn.restype, fn.argtypes = res, args
    if lib.zx_state_size() != C.sizeof(_State):
        raise ImportError("zxprof.py and zxcore.c disagree about struct zx")
    return lib


_lib = _load()


def _view(address, dtype, count, owner=None):
    """numpy array over C memory.  The array keeps owner alive."""
    dtype = np.dtype(dtype)
    raw = (C.c_char * (dtype.itemsize * count)).from_address(address)
    raw.owner = owner
    return np.frombuffer(raw, dtype=dtype, count=count)


class _Machine:
    """Owns a struct zx; freed once no ZX128 and no array view uses it."""

    def __init__(self):
        self.ptr = _lib.zx_new()
        if not self.ptr:
            raise MemoryError

    def __del__(self, free=_lib.zx_free):
        if getattr(self, "ptr", None):
            free(self.ptr)


# ------------------------------------------------------------------ registers

class Regs:
    """CPU registers as attributes.

    16-bit: pc sp af bc de hl ix iy af_ bc_ de_ hl_ memptr
    8-bit:  a f b c d e h l ixh ixl iyh iyl i r im iff1 iff2
    iff reads IFF1 and writes both flip-flops; halted is True inside a HALT.
    """
    __slots__ = ("_s",)

    def __init__(self, state):
        object.__setattr__(self, "_s", state)

    def __repr__(self):
        w = " ".join(f"{n}={getattr(self, n):04X}" for n in
                     ("pc", "sp", "af", "bc", "de", "hl", "ix", "iy", "af_", "bc_", "de_", "hl_"))
        return f"<{w} i={self.i:02X} r={self.r:02X} im={self.im} iff={self.iff}{' HALT' if self.halted else ''}>"


def _add_registers():
    def prop(get, set_, bits):
        def setter(self, v):
            set_(self._s, int(v) & ((1 << bits) - 1))
        return property(lambda self: get(self._s), setter)

    def field(n):
        return (lambda s: getattr(s, n)), (lambda s, v: setattr(s, n, v))

    def pair(hi, lo):
        def set_(s, v):
            setattr(s, hi, v >> 8)
            setattr(s, lo, v & 255)
        return (lambda s: getattr(s, hi) << 8 | getattr(s, lo)), set_

    def half(rr, shift):
        def set_(s, v):
            setattr(s, rr, (getattr(s, rr) & (0xFF00 >> shift)) | v << shift)
        return (lambda s: getattr(s, rr) >> shift & 255), set_

    for n in ("a", "f", "b", "c", "d", "e", "h", "l", "i", "im", "iff1", "iff2"):
        setattr(Regs, n, prop(*field(n), 8))
    for n in ("ix", "iy", "sp", "bc_", "de_", "hl_", "memptr"):
        setattr(Regs, n, prop(*field(n), 16))
    for n, hi, lo in (("af", "a", "f"), ("bc", "b", "c"), ("de", "d", "e"), ("hl", "h", "l"),
                      ("af_", "a_", "f_")):
        setattr(Regs, n, prop(*pair(hi, lo), 16))
    for rr in ("ix", "iy"):
        setattr(Regs, rr + "h", prop(*half(rr, 8), 8))
        setattr(Regs, rr + "l", prop(*half(rr, 0), 8))

    def set_pc(s, v):
        s.pc, s.halted = v, 0

    def set_r(s, v):
        s.r = s.r7 = v

    def set_iff(s, v):
        s.iff1 = s.iff2 = 1 if v else 0

    Regs.pc = prop(lambda s: s.pc, set_pc, 16)
    Regs.r = prop(lambda s: s.r & 0x7F | s.r7 & 0x80, set_r, 8)
    Regs.iff = prop(lambda s: s.iff1, set_iff, 8)
    Regs.halted = property(lambda self: bool(self._s.halted))


_add_registers()


# ------------------------------------------------------------------- keyboard

_KEY_ROWS = ["caps z x c v", "a s d f g", "q w e r t", "1 2 3 4 5",
             "0 9 8 7 6", "p o i u y", "enter l k j h", "space sym m n b"]
_KEYS = {k: (row, 1 << bit) for row, keys in enumerate(_KEY_ROWS)
         for bit, k in enumerate(keys.split())}
_KEY_ALIASES = {"shift": "caps", "capsshift": "caps", "cs": "caps", " ": "space",
                "symbol": "sym", "symbolshift": "sym", "ss": "sym", "return": "enter", "\n": "enter"}


# -------------------------------------------------------------------- symbols

def load_sym(path):
    """Read a pasmo symbol file ("name EQU 0ABCDH" lines) into {name: value}."""
    syms = {}
    with open(path) as f:
        for line in f:
            m = re.match(r"(\S+)\s+EQU\s+([0-9A-Fa-f]+)H?\s*$", line)
            if m:
                syms[m.group(1)] = int(m.group(2), 16)
    if not syms:
        raise ValueError(f"no symbols found in {path}")
    return syms


# ------------------------------------------------------------------- emulator

class ZX128:
    """A 128K Spectrum, or one of its successors: model is "128", "plus2",
    "plus2a" or "plus3" (default: the environment variable ZXMODEL, else
    "128").  Everything runs synchronously; time only advances in run(),
    run_until(), run_frames(), step() and call()."""

    def __init__(self, rom_dir=ROM_DIR, model=None):
        self.model = model or MODEL
        if self.model not in MODELS:
            raise ValueError(f"model {self.model!r} is not one of {', '.join(MODELS)}")
        self.plus3, roms, n_roms = MODELS[self.model][:3]
        owner = _Machine()
        self._m = owner.ptr
        self._s = self._m.contents
        self._mem = _view(_lib.zx_mem(self._m), np.uint8, N_PAGES * PAGE, owner)
        prof = _view(_lib.zx_prof(self._m), _PROF, N_PAGES * PAGE, owner)
        self.regs = Regs(self._s)
        self.prof_t, self.prof_n, self.prof_c = prof["t"], prof["n"], prof["c"]
        self._bp_key = self._bp = None
        _lib.zx_model(self._m, self.plus3)
        for k in range(n_roms):
            with open(os.path.join(rom_dir, f"{roms}-{k}.rom"), "rb") as f:
                self.bank(8 + k)[:] = np.frombuffer(f.read(), np.uint8)

    def __repr__(self):
        return f"<ZX128 frame={self.frame} frame_t={self.frame_t} 7ffd={self.port7ffd:02X} {self.regs!r}>"

    def reset(self):
        """Power-on reset: RAM cleared, PC=0, ROM 0 paged in, time zero."""
        _lib.zx_reset(self._m)

    # ---- time

    @property
    def frame(self):
        """Frame counter since reset or snapshot load."""
        return self._s.frame

    @property
    def frame_t(self):
        """T-states since the start of the frame, 0-70907."""
        return self._s.ft

    @frame_t.setter
    def frame_t(self, v):
        if not 0 <= v < T_FRAME:
            raise ValueError("frame_t must be 0-70907")
        self._s.ft, self._s.ei_at, self._s.ldair_at = v, -1, -1

    @property
    def t(self):
        """Absolute T-states: frame * 70908 + frame_t."""
        return self._s.frame * T_FRAME + self._s.ft

    # ---- memory

    def bank(self, n):
        """Writable uint8 view of a 16K physical page (0-7 RAM, 8-9 ROM 0-1;
        +2A and +3: 8-11 ROM 0-3)."""
        if not 0 <= n < N_PAGES:
            raise ValueError("bank must be 0-7 (RAM) or 8-11 (ROM)")
        return self._mem[n * PAGE:(n + 1) * PAGE]

    def page_at(self, addr):
        """Physical page currently mapped at a CPU address (0-7 RAM, 8-11 ROM)."""
        return _lib.zx_page(self._m, addr >> 14)

    def phys(self, addr, bank=None):
        """Index into the profile arrays for a CPU address.  For C000-FFFF pass
        the bank, else the one paged in now is used."""
        if bank is None or addr < 0xC000:
            bank = self.page_at(addr)
        return bank * PAGE + (addr & (PAGE - 1))

    def _chunks(self, addr, n):
        if not (0 <= addr <= 0xFFFF and 0 <= n <= 0x10000 - addr):
            raise ValueError(f"range {addr:#x}+{n:#x} is outside the 64K address space")
        while n:
            k = min(n, PAGE - (addr & (PAGE - 1)))
            yield self.phys(addr), k
            addr, n = addr + k, n - k

    def read(self, addr, n=1):
        """n bytes as the CPU sees them now.  Takes no emulated time."""
        return b"".join(self._mem[p:p + k].tobytes() for p, k in self._chunks(addr, n))

    def write(self, addr, data):
        """Poke bytes (or one int) through the current paging, no time passes."""
        data = np.frombuffer(bytes([data]) if isinstance(data, int) else bytes(data), np.uint8)
        done = 0
        for p, k in list(self._chunks(addr, len(data))):
            if p >= 8 * PAGE:
                raise ValueError(f"write to ROM at {addr + done:#06x}")
            self._mem[p:p + k] = data[done:done + k]
            done += k

    def peek16(self, addr):
        return self.read(addr)[0] | self.read((addr + 1) & 0xFFFF)[0] << 8

    @property
    def port7ffd(self):
        """Last value latched by the paging port.  Assigning ignores the lock."""
        return self._s.p7ffd

    @port7ffd.setter
    def port7ffd(self, v):
        _lib.zx_set_7ffd(self._m, v & 0xFF)

    @property
    def port1ffd(self):
        """The second paging port of the +2A and +3 (else always 0)."""
        return _lib.zx_get_1ffd(self._m)

    @port1ffd.setter
    def port1ffd(self, v):
        _lib.zx_set_1ffd(self._m, v & 0xFF)

    @property
    def ear(self):
        """Signal of a tape recorder: 0 low, 1 high, None: none is connected."""
        return self._s.ear - 1 if self._s.ear else None

    @ear.setter
    def ear(self, v):
        self._s.ear = 0 if v is None else 2 if v else 1

    @property
    def border(self):
        return self._s.fe & 7

    # ---- running

    def run(self, t):
        """Run for at least t T-states, stopping at the first instruction
        boundary from there on.  Returns the T-states actually used."""
        t0 = self.t
        _lib.zx_run(self._m, max(0, int(t)))
        return self.t - t0

    def step(self):
        """One instruction (or one interrupt acknowledge).  Returns its T-states."""
        return self.run(1)

    def run_frames(self, n=1):
        """Run to the start of the n-th next frame.  An interrupt that is due
        there has not been accepted yet."""
        return self.run(n * T_FRAME - self.frame_t)

    def run_until(self, pcs, max_t):
        """Run until an instruction at one of pcs is about to execute.

        pcs is an address, a (bank, address) pair for code paged at C000, or
        any iterable of those.  At least one instruction is executed, so
        calling this in a loop goes from hit to hit.  Returns the address, or
        None once max_t T-states have passed."""
        if self._bp_key is None or pcs is not self._bp_key:
            self._bp = self._breakpoints(pcs)
            self._bp_key = pcs if isinstance(pcs, frozenset) else None  # immutable: reuse as is
        hit = _lib.zx_run_until(self._m, *self._bp, max(0, int(max_t)))
        return self._s.pc if hit else None

    @staticmethod
    def _breakpoints(pcs):
        """run_until()'s pcs as C arrays: (addresses, page masks, count)."""
        if isinstance(pcs, (int, np.integer)):
            pcs = (pcs,)
        elif isinstance(pcs, tuple) and len(pcs) == 2 and 0 <= pcs[0] < N_PAGES and pcs[1] >= PAGE:
            pcs = (pcs,)
        pcs = list(pcs)
        addr = [p[1] if isinstance(p, tuple) else p for p in pcs]
        mask = [1 << p[0] if isinstance(p, tuple) else 0xFFFF for p in pcs]
        if not all(0 <= a <= 0xFFFF for a in addr):
            raise ValueError("breakpoint outside the 64K address space")
        n = len(pcs)
        return (_u16 * n)(*addr), (_u16 * n)(*mask), n

    def call(self, addr, max_t=50 * T_FRAME, **regs):
        """Call a routine and return the T-states from its first instruction up
        to and including its final RET (the CALL itself is not counted).

        Keyword arguments set registers first, e.g. call(plot, a=5, hl=0x4000).
        PC is restored afterwards.  Interrupts are left as they are: with IFF
        set, any handler that runs is part of the result.  Raises ZXTimeout if
        the routine does not return within max_t."""
        r = self.regs
        for k, v in regs.items():
            setattr(r, k, v)
        pc, sp = r.pc, r.sp
        r.sp = sp - 2
        self.write(r.sp, struct.pack("<H", RETURN_ADDR))
        r.pc = addr
        t0 = self.t
        if self.run_until(RETURN_ADDR, max_t) is None:
            raise ZXTimeout(f"call({addr:#06x}) still running after {max_t} T: {r!r}")
        used = self.t - t0
        if r.sp != sp:
            raise RuntimeError(f"call({addr:#06x}) returned with SP={r.sp:04X}, expected {sp:04X}")
        r.pc = pc
        return used

    # ---- keyboard

    def set_keys(self, keys=()):
        """Hold down exactly these keys: letters, digits, 'space', 'enter',
        'caps', 'sym'.  A string of single characters works too: set_keys('qa')."""
        rows = [0xFF] * 8
        for k in keys:
            k = k.lower()
            k = _KEY_ALIASES.get(k, k)
            if k not in _KEYS:
                raise ValueError(f"unknown key {k!r}")
            row, bit = _KEYS[k]
            rows[row] &= ~bit
        self._s.keys[:] = rows

    # ---- logs

    @staticmethod
    def _events(log):
        if not log.n:
            return np.empty(0, _EVENT)
        return _view(log.buf, _EVENT, log.n).copy()

    @staticmethod
    def _tuples(ev):
        return list(zip(ev["t"].tolist(), ev["pc"].tolist(), ev["addr"].tolist(), ev["value"].tolist()))

    def log_ports(self, on=True):
        """Start logging OUTs with an empty log, or stop and keep the log."""
        if on:
            self._s.ports.n = self._s.ports.total = 0
        self._s.log_ports = 1 if on else 0

    @property
    def port_log(self):
        """Port writes as [(abs_t, pc, port, value)]."""
        return self._tuples(self._events(self._s.ports))

    def watch_writes(self, lo, hi=None, bank=None, log=True):
        """Log and count CPU writes to lo <= address < hi, dropping any earlier
        watch.  With bank, only writes that land in that RAM bank (or 8/9 for
        attempts to write to ROM).  log=False just counts.  lo=None stops."""
        w = self._s.writes
        if lo is None:
            _lib.zx_watch(self._m, 0, 0, 0)
            return
        w.n = w.total = 0
        w.max = 1 << 24 if log else 0
        _lib.zx_watch(self._m, lo, lo + 1 if hi is None else hi, 0xFFFF if bank is None else 1 << bank)

    @property
    def write_log(self):
        """Watched writes as [(abs_t, pc, addr, value)]."""
        return self._tuples(self._events(self._s.writes))

    @property
    def write_log_array(self):
        """The same as a structured array with fields t, pc, addr, value, page."""
        return self._events(self._s.writes)[["t", "pc", "addr", "value", "page"]]

    @property
    def write_count(self):
        """Watched writes seen since watch_writes(), logged or not."""
        return self._s.writes.total

    # ---- profiler

    def prof_enable(self, on=True):
        self._s.prof_on = 1 if on else 0

    def prof_reset(self):
        """Zero all counters.  The arrays stay valid."""
        _lib.zx_prof_reset(self._m)

    @property
    def prof_int(self):
        """(T-states, count, contention T) of interrupt acknowledge cycles."""
        return self._s.int_t, self._s.int_n, self._s.int_c

    @property
    def prof_total(self):
        """All T-states profiled so far, interrupt acknowledge included."""
        return int(self.prof_t.sum()) + self._s.int_t

    def _symbol_tables(self, syms, bank, ignore):
        """Normalise the syms argument of report() to [(addresses, names, bank)]."""
        if syms is None:
            syms = []
        elif isinstance(syms, (str, os.PathLike, dict)):
            syms = [syms]
        elif isinstance(syms, tuple) and len(syms) == 2 and not isinstance(syms[1], (str, os.PathLike, dict, tuple)):
            syms = [syms]
        skip = re.compile(ignore) if isinstance(ignore, str) else None
        tables = []
        for item in syms:
            item, b = item if isinstance(item, tuple) else (item, bank)
            b = self.page_at(0xC000) if b is None else b
            d = item if isinstance(item, dict) else load_sym(item)
            pairs = sorted((v, n) for n, v in d.items()
                           if PAGE <= v <= 0xFFFF                       # not a small constant
                           and not re.fullmatch(r"[0-9A-F]{8}", n)      # pasmo LOCAL label
                           and not (skip and skip.search(n)))
            tables.append(([v for v, _ in pairs], [n for _, n in pairs], b))
        return tables

    def prof_by_symbol(self, syms=None, bank=None, ignore=None):
        """Profile totals per symbol: [(name, T, calls, contention T)], most
        expensive first.  Arguments as for report()."""
        tables = self._symbol_tables(syms, bank, ignore)
        out = {}

        def add(name, t, calls, c):
            o = out.setdefault(name, [0, 0, 0])
            o[0] += t
            o[1] += calls
            o[2] += c

        for i in np.flatnonzero(self.prof_n).tolist():
            page, off = divmod(i, PAGE)
            t, n, c = int(self.prof_t[i]), int(self.prof_n[i]), int(self.prof_c[i])
            if page >= 8:
                add(f"<ROM {page - 8}>", t, 0, c)
                continue
            addr = {5: 0x4000, 2: 0x8000}.get(page, 0xC000) + off
            best = None         # nearest symbol at or below addr over all tables
            for addrs, names, b in tables:
                if addr >= 0xC000 and page != b:
                    continue
                k = bisect.bisect_right(addrs, addr) - 1
                if k >= 0 and (best is None or addrs[k] > best[0]):
                    best = addrs[k], names[k]
            if best is None:
                add(f"<bank {page}>", t, 0, c)
            else:
                add(best[1], t, n if addr == best[0] else 0, c)
        if self._s.int_n:
            add("<interrupt acknowledge>", *self.prof_int)
        return sorted(((k, *v) for k, v in out.items()), key=lambda r: -r[1])

    def report(self, syms=None, top=40, bank=None, ignore=None):
        """Text table of the profile by symbol.

        syms    a pasmo .sym path, a {name: address} dict, a (path_or_dict, bank)
                pair, or a list of any of these.
        bank    RAM bank that C000-FFFF symbols without an explicit bank belong
                to; default is the bank paged in now.
        ignore  regex of symbol names to skip, e.g. loop labels, so that their
                time counts towards the routine they are in.

        Time is attributed to the nearest symbol at or below each instruction.
        "calls" is how often the instruction at the symbol itself executed."""
        rows = self.prof_by_symbol(syms, bank, ignore)
        total = sum(r[1] for r in rows)
        cont = sum(r[3] for r in rows)
        if not total:
            return "profile is empty (use prof_enable(True) before running)"
        width = max([len(r[0]) for r in rows[:top]] + [6])
        out = [f"{'symbol':<{width}} {'T-states':>13} {'%':>6} {'calls':>10} {'T/call':>10} {'cont%':>6}"]
        for name, t, calls, c in rows[:top]:
            avg = f"{t / calls:10.1f}" if calls else f"{'-':>10}"
            out.append(f"{name:<{width}} {t:13d} {100 * t / total:6.2f} {calls or '-':>10} {avg} "
                       f"{100 * c / t if t else 0:6.2f}")
        rest = rows[top:]
        if rest:
            t, c = sum(r[1] for r in rest), sum(r[3] for r in rest)
            label = f"({len(rest)} more)"
            out.append(f"{label:<{width}} {t:13d} {100 * t / total:6.2f} {'':>10} {'':>10} {100 * c / t if t else 0:6.2f}")
        out.append(f"{'total':<{width}} {total:13d} {100:6.2f} {'':>10} {'':>10} {100 * cont / total:6.2f}"
                   f"   = {total / T_FRAME:.2f} frames")
        return "\n".join(out)

    # ---- screen

    def framebuffer(self, screen=None, flash=None):
        """The 192x256 picture as palette indices 0-15 (8-15 bright)."""
        if screen is None:
            screen = 7 if self.port7ffd & 8 else 5
        mem = self.bank(screen)
        y = np.arange(192)
        rows = (y & 0xC0) << 5 | (y & 7) << 8 | (y & 0x38) << 2
        bits = np.unpackbits(mem[rows[:, None] + np.arange(32)], axis=1)
        attr = np.repeat(mem[0x1800 + (y >> 3)[:, None] * 32 + np.arange(32)], 8, axis=1)
        if flash is None:
            flash = self.frame >> 4 & 1
        ink, paper, bright = attr & 7, attr >> 3 & 7, attr >> 3 & 8
        on = bits ^ (attr >> 7 & (1 if flash else 0))
        return np.where(on, ink, paper) | bright

    def view_on(self, on=True):
        """From the next frame on, record what the beam draws: colours changed
        in the middle of the picture, switched screens and border stripes."""
        _lib.zx_view_on(self._m, bool(on))

    def view(self):
        """The 240x320 picture (with border) that the beam drew last, as palette
        indices.  Needs view_on(); complete at the start of a frame."""
        out = np.empty((240, 320), np.uint8)
        _lib.zx_view(self._m, out.ctypes.data)
        return out

    def screenshot(self, path, screen=None, scale=2, border=False, flash=None, beam=False):
        """Write a PNG of screen 5 or 7, or of the one displayed now.  This is
        the screen memory at this moment, unless beam is set: then it is what the
        beam drew last (see view_on).  flash forces the FLASH phase (0 or 1),
        else it follows the frame counter."""
        if beam:
            img = self.view()
            if not border:
                img = img[24:216, 32:288]
        else:
            img = self.framebuffer(screen, flash)
            if border:
                img = np.pad(img, ((24, 24), (32, 32)), constant_values=self.border)
        img = np.repeat(np.repeat(img, scale, axis=0), scale, axis=1).astype(np.uint8)
        _write_png(path, img, _PALETTE)

    # ---- snapshots

    def load(self, path):
        """Load an .sna or .szx snapshot."""
        (self.load_szx if str(path).lower().endswith(".szx") else self.load_sna)(path)

    def _loaded(self):
        # Like Fuse: no interrupt before the next frame starts, unless EI runs.
        self._s.int_hold = 1

    def load_sna(self, path):
        """Load a 48K or 128K .sna.  Time restarts at frame 0, T 0.  48K files
        run with the 48K ROM and paging locked, PC popped from the stack."""
        with open(path, "rb") as f:
            d = f.read()
        if len(d) not in (49179, 131103, 147487):
            raise ValueError(f"{path}: {len(d)} bytes is not a 48K or 128K .sna")
        self.reset()
        r, s = self.regs, self._s
        (i, r.hl_, r.de_, r.bc_, r.af_, r.hl, r.de, r.bc, r.iy, r.ix, iff, rr, r.af, r.sp,
         im, border) = struct.unpack("<B9HBBHHBB", d[:27])
        r.i, r.r, r.im, r.iff, s.fe = i, rr, im & 3, iff & 4, border & 7
        self.bank(5)[:] = np.frombuffer(d, np.uint8, PAGE, 27)
        self.bank(2)[:] = np.frombuffer(d, np.uint8, PAGE, 27 + PAGE)
        top = np.frombuffer(d, np.uint8, PAGE, 27 + 2 * PAGE)
        if len(d) == 49179:
            self.bank(0)[:] = top
            self.port7ffd = 0x30
            r.pc = self.peek16(r.sp)
            r.sp = r.sp + 2
        else:
            r.pc, p7ffd = struct.unpack_from("<HB", d, 49179)
            self.bank(p7ffd & 7)[:] = top
            pos = 49183
            for b in range(8):
                if b not in (5, 2, p7ffd & 7):
                    self.bank(b)[:] = np.frombuffer(d, np.uint8, PAGE, pos)
                    pos += PAGE
            self.port7ffd = p7ffd
        self._loaded()

    def save_sna(self, path):
        """Save a 128K .sna.  The format has no T-state counter.  Note that Fuse
        opens every 128K .sna as a Pentagon; use save_szx() for Fuse."""
        r, cur = self.regs, self.port7ffd & 7
        d = [struct.pack("<B9HBBHHBB", r.i, r.hl_, r.de_, r.bc_, r.af_, r.hl, r.de, r.bc, r.iy, r.ix,
                         4 if r.iff2 else 0, r.r, r.af, r.sp, r.im, self.border)]
        d += [self.bank(b).tobytes() for b in (5, 2, cur)]
        d.append(struct.pack("<HBB", r.pc, self.port7ffd, 0))
        d += [self.bank(b).tobytes() for b in range(8) if b not in (5, 2, cur)]
        with open(path, "wb") as f:
            f.write(b"".join(d))

    def load_szx(self, path):
        """Load a .szx (Fuse, Spectaculator), T within the frame included.  It
        has to be one of the same kind of machine: 128K / +2 or +2A / +3."""
        with open(path, "rb") as f:
            d = f.read()
        if d[:4] != b"ZXST" or d[6] not in ((4, 5) if self.plus3 else (2, 3)):
            raise ValueError(f"{path}: not a {'+2A or +3' if self.plus3 else '128K or +2'} .szx")
        self.reset()
        r, s, pos = self.regs, self._s, 8
        while pos + 8 <= len(d):
            tag, size = struct.unpack_from("<4sI", d, pos)
            b = d[pos + 8:pos + 8 + size]
            pos += 8 + size
            if tag == b"Z80R":
                (r.af, r.bc, r.de, r.hl, r.af_, r.bc_, r.de_, r.hl_, r.ix, r.iy, r.sp, r.pc,
                 r.i, r.r, r.iff1, r.iff2, r.im, ft, _, flags, r.memptr) = struct.unpack("<12H5BIBBH", b[:37])
                self.frame_t = ft % T_FRAME
                s.ei_at = s.ft if flags & 1 else -1
                s.halted = flags >> 1 & 1
                s.q = r.f if flags & 4 else 0
            elif tag == b"SPCR":
                self.port7ffd, self.port1ffd = b[1], b[2]
                s.fe = b[3] & 0xF8 | b[0] & 7
            elif tag == b"AY\0\0":
                s.ay_sel, s.ay[:] = b[1] & 15, b[2:18]
            elif tag == b"RAMP" and b[2] < 8:
                raw = zlib.decompress(b[3:]) if b[0] & 1 else b[3:]
                self.bank(b[2])[:] = np.frombuffer(raw, np.uint8, PAGE)
        self._loaded()

    def save_szx(self, path):
        """Save a .szx.  Unlike .sna this keeps the T-state within the frame,
        and Fuse opens it as the right machine."""
        r, s = self.regs, self._s
        flags = (s.ei_at == s.ft) | s.halted << 1 | (s.q != 0) << 2
        z80 = struct.pack("<12H5BIBBH", r.af, r.bc, r.de, r.hl, r.af_, r.bc_, r.de_, r.hl_, r.ix, r.iy, r.sp,
                          r.pc, r.i, r.r, r.iff1, r.iff2, r.im, s.ft, 0, flags, r.memptr)
        blocks = [(b"Z80R", z80), (b"SPCR", bytes([s.fe & 7, s.p7ffd, self.port1ffd, s.fe, 0, 0, 0, 0])),
                  (b"AY\0\0", bytes([0, s.ay_sel, *s.ay]))]
        blocks += [(b"RAMP", struct.pack("<HB", 1, b) + zlib.compress(self.bank(b).tobytes())) for b in range(8)]
        with open(path, "wb") as f:
            f.write(b"ZXST" + bytes([1, 4, MODELS[self.model][3], 0]))
            for tag, body in blocks:
                f.write(tag + struct.pack("<I", len(body)) + body)


# ------------------------------------------------------------------------ PNG

# colour bits are G R B (4 2 1); 0xCD at normal and 0xFF at high brightness
_PALETTE = bytes(v * (c >> k & 1) for v in (0xCD, 0xFF) for c in range(8) for k in (1, 2, 0))


def _write_png(path, img, palette):
    def chunk(tag, body):
        return struct.pack(">I", len(body)) + tag + body + struct.pack(">I", zlib.crc32(tag + body))
    h, w = img.shape
    raw = np.zeros((h, w + 1), np.uint8)        # filter byte 0 in front of each row
    raw[:, 1:] = img
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 3, 0, 0, 0))
                + chunk(b"PLTE", palette) + chunk(b"IDAT", zlib.compress(raw.tobytes(), 9)) + chunk(b"IEND", b""))


# ------------------------------------------------------------------------ CLI

def _sym_arg(s):
    path, _, bank = s.rpartition("@")
    return (path, int(bank)) if path and bank.isdigit() else (s, None)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="zxprof.py", description="Run a snapshot on a cycle-exact 128K Spectrum.")
    ap.add_argument("--model", choices=sorted(MODELS), help=f"default: {MODEL}")
    ap.add_argument("snapshot", help=".sna or .szx file")
    ap.add_argument("-n", "--frames", type=int, default=50, help="frames to run (default 50)")
    ap.add_argument("-s", "--skip", type=int, default=0, help="frames to run first, before profiling")
    ap.add_argument("-p", "--profile", action="store_true", help="print a profile (implied by --sym)")
    ap.add_argument("--sym", action="append", type=_sym_arg, metavar="FILE[@BANK]",
                    help="pasmo symbol file, with the RAM bank of its C000+ symbols; repeatable")
    ap.add_argument("--ignore", metavar="REGEX", help="symbols to fold into the routine before them")
    ap.add_argument("--top", type=int, default=40, help="lines in the profile (default 40)")
    ap.add_argument("--keys", default="", help="keys held down throughout, e.g. q,space")
    ap.add_argument("-o", "--screenshot", metavar="PNG", help="save the screen at the end")
    ap.add_argument("--screen", type=int, choices=(5, 7), help="which one, default: the one displayed")
    ap.add_argument("--scale", type=int, default=2, help="PNG pixels per pixel (default 2)")
    ap.add_argument("--border", action="store_true", help="include the border")
    a = ap.parse_args(argv)

    m = ZX128(model=a.model)
    try:
        m.load(a.snapshot)
        m.set_keys([k for k in a.keys.split(",") if k])
    except (OSError, ValueError) as e:
        sys.exit(f"zxprof.py: {e}")
    if a.skip:
        m.run_frames(a.skip)
    m.prof_enable(a.profile or bool(a.sym))
    m.run_frames(a.frames)
    print(m)
    if a.profile or a.sym:
        print(m.report([(p, b) for p, b in a.sym or []], top=a.top, ignore=a.ignore))
    if a.screenshot:
        m.screenshot(a.screenshot, screen=a.screen, scale=a.scale, border=a.border)


if __name__ == "__main__":
    sys.exit(main())
