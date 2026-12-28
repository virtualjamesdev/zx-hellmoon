"""Random but crash-free Z80 programs for comparing zxprof with Fuse.

A program is a loop over fixed-size slots.  Each slot loads the registers with
random values (pointers into data areas), executes one or more instructions
under test and jumps to the next slot.  The address right after the tested
instructions is a checkpoint, where the complete CPU state is compared.  After
the last pass a checksum over all RAM ends up in DE at the final checkpoint.

Placement is what matters for contention, so the code, the data, the stack and
the I register are spread over contended and uncontended memory: see CONTEXTS.

Slots that would wreck the program (overwrite code, lock the paging, run away)
are found by running the program in zxprof and are replaced by new random ones.
"""

import os
import random
import struct
import sys
from collections import namedtuple

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from zxprof import T_FRAME, ZX128  # noqa: E402

SYS = 0x400     # size of the system area: loop control, handler, vector, variables
ROM = (0x0000, 0x4000)

Context = namedtuple("Context", "name code sys bank paging data")
CONTEXTS = [
    #        code in                slots        system  C000  paging  data areas
    Context("bank 2, uncontended", (0x8000, 0xB800), 0xBC00, 0, True,
            [(0x4000, 0x8000)] * 3 + [(0xB800, 0xBC00)] + [(0xC000, 0x10000)] * 3 + [ROM]),
    Context("bank 5, contended", (0x6000, 0x7C00), 0x7C00, 0, True,
            [(0x4000, 0x6000)] * 2 + [(0x8000, 0xC000)] * 2 + [(0xC000, 0x10000)] * 2 + [ROM]),
    Context("bank 0 at C000, uncontended", (0xC000, 0xF800), 0xFC00, 0, False,
            [(0x4000, 0x8000)] * 3 + [(0x8000, 0xC000)] + [(0xF800, 0xFC00)] + [ROM]),
    Context("bank 7 at C000, contended", (0xC000, 0xF800), 0xFC00, 7, False,
            [(0x4000, 0x8000)] * 2 + [(0x8000, 0xC000)] * 2 + [(0xF800, 0xFC00)] + [ROM]),
]

# ---- opcode classes
JP = {0xC3} | {0xC2 + 8 * k for k in range(8)}
CALL = {0xCD} | {0xC4 + 8 * k for k in range(8)}
RET = {0xC9} | {0xC0 + 8 * k for k in range(8)}
RETN = {0x45 + 8 * k for k in range(8)}
JR = {0x10, 0x18, 0x20, 0x28, 0x30, 0x38}
IMM8 = {0x06 + 8 * k for k in range(8)} | {0xC6 + 8 * k for k in range(8)}
LD_NN = {0x01, 0x11, 0x21, 0x31}
MEM_NN = {0x22, 0x2A, 0x32, 0x3A}
ED_MEM_NN = {0x43 + 8 * k for k in range(8)}
PREFIXES = {0xCB, 0xDD, 0xED, 0xFD}
XY_DISP = ({0x34, 0x35} | {r * 8 + 0x46 for r in range(8) if r != 6}
           | {0x70 + r for r in range(8) if r != 6} | {a * 8 + 0x86 for a in range(8)})
FILLER = [0x00, 0x3C, 0x2F, 0x07, 0x37]     # one-byte instructions that touch only A and F


def all_opcodes():
    """Every opcode as (prefix, last byte), undocumented ones included."""
    base = [op for op in range(256) if op not in PREFIXES]
    ops = [(b"", op) for op in base]
    ops += [(b"\xCB", op) for op in range(256)]
    ops += [(b"\xED", op) for op in range(256) if op != 0xFB]   # ED FB is a Fuse extension
    for xy in (b"\xDD", b"\xFD"):
        ops += [(xy, op) for op in base]
        ops += [(xy + b"\xCB", op) for op in range(256)]
    # prefixes that cancel each other
    ops += [(b"\xDD\xFD", 0x21), (b"\xFD\xDD", 0x7E), (b"\xDD\xDD", 0x34), (b"\xFD\xFD\xDD", 0x19),
            (b"\xDD\xED", 0x5A), (b"\xFD\xED", 0xA0), (b"\xDD\xED", 0x22), (b"\xDD", 0x37), (b"\xFD", 0x3F)]
    # block instructions have two pointers, so more combinations to try
    ops += [(b"\xED", op) for op in range(0xA0, 0xC0) if op & 4 == 0] * 5
    return ops


class Program:
    """One test program.  After build(): machine is a ZX128 in the initial state,
    checkpoints the addresses to compare at, done the last of them, frames the
    running time and text[k] a description of slot k."""

    def __init__(self, seed, ctx, opcodes=None, interrupts=False, slot=32, n_ins=1, passes=40):
        self.rng = random.Random(f"{seed}/{ctx.name}/{interrupts}")
        self.ctx, self.interrupts, self.slot, self.n_ins, self.passes = ctx, interrupts, slot, n_ins, passes
        # keep room for the final JP; Fuse gets slow with many breakpoints
        n = min((ctx.code[1] - ctx.code[0]) // slot - 1, 224)
        self.opcodes = opcodes[:n] if opcodes else None     # opcode under test per slot, else random
        self.n = len(self.opcodes) if opcodes else n
        self.pool = all_opcodes()
        self.text = [None] * self.n         # instructions per slot, for error messages

    # ---- operands

    def byte(self):
        return self.rng.randrange(256)

    def data_addr(self, rom=True):
        """Random address in a data area, with a bias towards the edges: they
        are where an access can straddle contended and uncontended memory."""
        r = self.rng
        lo, hi = r.choice(self.ctx.data if rom else [d for d in self.ctx.data if d != ROM])
        if r.random() < 0.1:
            return r.choice([lo + r.randrange(4), hi - 1 - r.randrange(4)])
        return r.randrange(lo, hi)

    def in_port(self):
        """A port to read that does not decode to 7FFD (that would page in FFh)."""
        r = self.rng
        return r.choice([self.byte() << 8 | 0xFE, self.byte() << 8 | self.byte() | 3, 0xFFFD, 0xBFFD])

    def out_port(self):
        r = self.rng
        return r.choice([self.byte() << 8 | 0xFE, self.byte() << 8 | self.byte() | 3, 0xFFFD, 0xBFFD,
                         self.byte() << 8 | self.byte() & 0xFC | 2])

    def page_value(self, v=None):
        """Bank, screen and ROM bits.  Bit 5 would lock the paging, and the bank
        that holds the code must not appear at C000, where data is written."""
        v = self.rng.randrange(32) if v is None else v
        return v if v & 7 != {0x8000: 2, 0x6000: 5}.get(self.ctx.code[0]) else v | 7

    # ---- code

    def snippet(self, pc, pre, op):
        """Code that executes the instruction pre+op at a chosen place without
        losing control of the program.  Returns bytes, or None if not usable."""
        r, w = self.rng, lambda v: struct.pack("<H", v & 0xFFFF)
        ins = pre + bytes([op])
        last = pre[-1:]

        if last == b"\xCB":
            if len(pre) == 2:
                return pre + bytes([self.byte(), op])       # DD CB d op
            return ins

        if last == b"\xED":
            if op in RETN:
                return self._ret(pc, ins)
            if op & 0xC7 == 0x40:                           # IN r,(C)
                return b"\x01" + w(self.in_port()) + ins
            if op & 0xC7 == 0x41:                           # OUT (C),r
                if self.ctx.paging and r.random() < 0.4 and op != 0x49:
                    v = self.page_value()
                    if op == 0x41:
                        return b"\x01" + w(v << 8 | 0xFD) + ins
                    set_r = {0x51: b"\x16", 0x59: b"\x1E", 0x61: b"\x26", 0x69: b"\x2E", 0x79: b"\x3E"}.get(op)
                    return b"\x01\xFD\x7F" + (set_r + bytes([v]) if set_r else b"") + ins
                return b"\x01" + w(self.out_port()) + ins
            if op in ED_MEM_NN:
                return ins + w(self.data_addr())
            if op == 0x47 and self.interrupts:              # LD I,A must keep the vector
                return bytes([0x3E, (self.ctx.sys >> 8) + 1]) + ins
            if op & 0xE4 == 0xA0:                           # block instructions
                io = op & 2
                n = r.randrange(1, 6) if op & 0x10 else self.byte()
                if io and op & 0x10 and r.random() < 0.5:
                    n += 0x40                               # BC is on the bus: also try it contended
                bc = n << 8 | self.byte() | 2 if io else (n if op & 0x10 else self.byte() << 8 | n)
                return b"\x01" + w(bc) + ins
            return ins

        # unprefixed, or DD/FD in front of a base opcode
        xy = last in (b"\xDD", b"\xFD")
        if op == 0x76:                                      # HALT needs an interrupt to end
            return b"\xFB" + ins if self.interrupts and r.random() < 0.05 else None
        if op == 0xFB and not self.interrupts:              # EI: shut the door again at once
            return ins + b"\xF3"
        if op in LD_NN:
            return ins + w(self.data_addr())
        if op in MEM_NN:
            return ins + w(self.data_addr())
        if xy and op == 0x36:
            return ins + bytes([self.byte(), self.byte()])
        if xy and op in XY_DISP:
            return ins + bytes([self.byte()])
        if op in IMM8:
            return ins + bytes([self.byte()])
        if op in JR:
            fill = bytes(r.choice(FILLER) for _ in range(r.randrange(3)))
            ld_b = b"\x06\x01" if op == 0x10 and r.random() < 0.5 else b""  # DJNZ not taken
            return ld_b + ins + bytes([len(fill)]) + fill
        if op in JP or op in CALL:
            fill = bytes(r.choice(FILLER) for _ in range(r.randrange(3)))
            return ins + w(pc + len(ins) + 2 + len(fill)) + fill
        if op in RET:
            return self._ret(pc, ins)
        if op == 0xE9:                                      # JP (HL) / (IX) / (IY)
            ld = (last if xy else b"") + b"\x21"
            return ld + w(pc + len(ld) + 2 + len(ins)) + ins
        if op == 0xD3:                                      # OUT (n),A
            if self.ctx.paging and r.random() < 0.4:
                return bytes([0x3E, self.page_value()]) + ins + b"\xFD"
            return ins + bytes([self.byte() | 2])
        if op == 0xDB:                                      # IN A,(n)
            return ins + bytes([self.byte() | 2])
        return ins

    @staticmethod
    def _ret(pc, ins):
        """call sub / jr over / sub: RET... / over:"""
        return b"\xCD" + struct.pack("<H", pc + 5) + bytes([0x18, len(ins)]) + ins

    def make_slot(self, k):
        r, ctx = self.rng, self.ctx
        start = ctx.code[0] + k * self.slot
        code = b"\xFB" if self.interrupts else b"\xF3"
        loads = [b"\x01", b"\x11", b"\x21", b"\xDD\x21", b"\xFD\x21", b"\x31"]
        r.shuffle(loads)
        for ld in loads:
            if self.n_ins == 1 or r.random() < 0.85:        # in mixes, sometimes keep the old value
                sp = ld == b"\x31"
                code += ld + struct.pack("<H", self.data_addr(rom=not sp))
                if sp:
                    code += b"\xF1"                         # pop af: random A and flags
        room = self.slot - 2 - len(code)
        body, text = b"", []
        while len(text) < self.n_ins:
            pre, op = self.opcodes[k] if self.opcodes else r.choice(self.pool)
            s = self.snippet(start + len(code) + len(body), pre, op)
            if s is None:
                if self.opcodes:                            # not testable here: plain NOP
                    s = b"\x00"
                else:
                    continue
            if len(s) > room - len(body):
                break
            body += s
            text.append(s.hex())
        code += body
        end = start + len(code)
        code += bytes([0x18, start + self.slot - end - 2])  # JR to the next slot
        self.text[k] = f"slot {k} at {start:04X}: loads, then {' '.join(text)}"
        return code.ljust(self.slot, b"\x00"), end

    def system(self):
        """Loop control at sys+0, handler at +0x100, vector at +0x1FF, variables at +0x300."""
        w = lambda v: struct.pack("<H", v & 0xFFFF)     # noqa: E731
        s, ctx = self.ctx.sys, self.ctx
        passes, ints, itab, ptab = s + 0x300, s + 0x302, s + 0x304, s + 0x310
        c = b"\x31" + w(s + 0x400)                                  # ld sp,top
        c += b"\x2A" + w(passes) + b"\x2B\x22" + w(passes)          # passes -= 1
        c += b"\x7C\xB5"                                            # ld a,h : or l
        jp_finish = len(c) + 1
        c += b"\xCA\x00\x00"                                        # jp z,finish
        # ld a,l : and n : ld e,a : ld d,0 : ld hl,table : add hl,de : ld a,(hl)
        pick = lambda n, table: b"\x7D\xE6" + bytes([n]) + b"\x5F\x16\x00\x21" + w(table) + b"\x19\x7E"  # noqa: E731
        if ctx.paging:                                              # new bank, screen and ROM each pass
            c += pick(31, ptab) + b"\x01\xFD\x7F\xED\x79"          # ... : ld bc,7ffdh : out (c),a
        if not self.interrupts:                                     # new I each pass
            c += b"\x2A" + w(passes) + pick(3, itab) + b"\xED\x47" # ld hl,(passes) : ... : ld i,a
        c += b"\xC3" + w(ctx.code[0])                               # jp first slot
        finish = s + len(c)
        c = c[:jp_finish] + w(finish) + c[jp_finish + 2:]
        c += b"\xF3\xDD\x21\x00\x00\x11\x00\x00"                    # di : ld ix,0 : ld de,0
        bank_loop = len(c)
        if ctx.paging:
            c += b"\xDD\x7D\xF6\x10\x01\xFD\x7F\xED\x79"            # page bank ixl
        c += b"\x21" + w(0xC000 if ctx.paging else 0x4000)          # ld hl,start
        # sum: ld a,(hl) : xor e : rlca : add a,d : ld d,e : ld e,a : inc hl : ld a,h : or l : jr nz
        c += b"\x7E\xAB\x07\x82\x53\x5F\x23\x7C\xB5\x20\xF5"
        if ctx.paging:
            c += b"\xDD\x2C\xDD\x7D\xFE\x08\x20"                    # inc ixl : ld a,ixl : cp 8 : jr nz
            c += bytes([(bank_loop - len(c) - 1) & 0xFF])
        self.done = s + len(c)
        c += b"\x18\xFE"                                            # done: jr done
        assert len(c) <= 0x100

        # push af : push hl : ld hl,(ints) : inc hl : ld (ints),hl : pop hl : pop af : ei : reti
        h = b"\xF5\xE5\x2A" + w(ints) + b"\x23\x22" + w(ints) + b"\xE1\xF1\xFB\xED\x4D"
        area = bytearray(SYS)
        area[0:len(c)] = c
        area[0x100:0x100 + len(h)] = h
        area[0x1FF:0x201] = w(s + 0x100)
        area[0x300:0x302] = w(self.passes)
        area[0x304:0x308] = bytes([0x3F, 0x5B, 0xBE, 0xFE])         # I: ROM, bank 5, bank 2, C000
        area[0x310:0x330] = bytes(self.page_value(v) for v in range(32))
        return bytes(area)

    # ---- putting it together

    def _load(self, m, slots):
        """Bring a ZX128 into the initial state of the program."""
        ctx, r = self.ctx, random.Random(self.fill)
        m.reset()
        for b in range(8):
            m.bank(b)[:] = list(r.randbytes(0x4000))
        for b in (8, 9):                                            # test ROMs: RET at every RST
            rom = bytearray(r.randbytes(0x4000))
            rom[0:0x40:8] = b"\xC9" * 8
            if self.interrupts:
                rom[0x38:0x3A] = b"\xFB\xC9"                        # EI, RET: handler for IM 0 and 1
            m.bank(b)[:] = list(rom)
        m.port7ffd = 0x10 | ctx.bank
        m.write(ctx.code[0], b"".join(s for s, _ in slots))
        m.write(ctx.code[0] + self.n * self.slot, b"\xC3" + struct.pack("<H", ctx.sys))
        m.write(ctx.sys, self.system())
        g = m.regs
        g.pc, g.sp, g.im, g.i = ctx.code[0], ctx.sys + SYS, 2, (ctx.sys >> 8) + 1

    def build(self, max_rounds=5000):
        """Generate slots until the program runs all passes without damage."""
        self.fill = self.rng.random()
        slots = [self.make_slot(k) for k in range(self.n)]
        m = ZX128()
        for self.rounds in range(max_rounds):
            self._load(m, slots)
            bad = self._first_bad_slot(m, slots)
            if bad is None:
                break
            slots[bad] = self.make_slot(bad)
        else:
            raise RuntimeError("could not build a well-behaved program")
        self.frames = m.frame
        self.checkpoints = [end for _, end in slots] + [self.done]
        self._load(m, slots)
        self.machine = m
        return self

    def _first_bad_slot(self, m, slots):
        ctx, ends = self.ctx, {end: k for k, (_, end) in enumerate(slots)}
        stops = frozenset(ends) | {self.done}
        own = range(ctx.sys, ctx.sys + SYS)     # may be written by the system code only
        lo, hi = ctx.code[0], own.stop
        m.watch_writes(lo, hi)
        k = -1
        while True:
            # a slot is quick, but the checksum after the last pass takes a while
            pc = m.run_until(stops, (200 if k == self.n - 1 else 12) * T_FRAME)
            if pc == self.done:
                return None
            expected = (k + 1) % self.n
            if pc is None or ends[pc] != expected or m._s.locked:
                return expected
            k = expected
            if m.write_count:
                for _, wpc, addr, _ in m.write_log:
                    if wpc not in own and (addr < ctx.code[1] or addr in own):
                        return k
                m.watch_writes(lo, hi)
