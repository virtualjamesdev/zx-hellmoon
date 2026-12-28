"""Generated Z80 data: compiled scalers, tables for sloped edges, texture slices.  Everything is derived from the tables of the reference renderer.

A scaler is two pages.  Upper page (rows 64..127): table, then code right-aligned to the end of the page so that it falls
through into the lower page (rows 128..191): code, then table.  For a row y, L = y SRA 1 points at the entry offset of its
line pair (after the optional POP) and L XOR 32 at the matching texture offset relative to the row at the horizon.
A run to row 192 needs no exit patch: the code ends there with JP (IX).
Materials that change only across the wall have a scaler without POPs: the same pair of bytes in all rows."""
import numpy as np
from tables import *
from ref import MD, SL, TABLES, PAD, WEDGE, STRIPE, FLOORP
FLATSC, EDGES, SCALERS, MASKS = 0x8800, 0x8E00, 0x9400, 0xB400
LONGW = 0xF0                                                              # (in engine.inc, too)
PAGE = {k: (SCALERS >> 8) + 2 * i for i, k in enumerate(KPAGES)}          # scale index -> upper page
POPBC, EVEN, ODD, CROSS, HORIZON = [0xC1], [0x71, 0x24], [0x70, 0x24], [0x62, 0x7D, 0x83, 0x6F], [0x54, 0x7D, 0x83, 0x6F]
def compiled(up_, lo_, offs):
    """Two pages of code: up_(i), lo_(j): is there a POP before line pair i / j?  offs: texture offsets for both halves"""
    up, us, lo, ls = [], [], [], []
    for i in range(32):
        if up_(i): up += POPBC
        us.append(len(up)); up += EVEN + ODD
        if i % 4 == 3: up += CROSS if i < 31 else HORIZON
    for j in range(32):
        if lo_(j): lo += POPBC
        ls.append(len(lo)); lo += EVEN + ODD
        if j % 4 == 3 and j < 31: lo += CROSS
    lo += [0xDD, 0xE9]
    assert len(up) <= 192 and len(lo) <= 192, (len(up), len(lo))
    U_, L_ = bytearray(256), bytearray(256); U_[256 - len(up):] = bytes(up); L_[:len(lo)] = bytes(lo)
    for i in range(32): U_[32 + i] = 256 - len(up) + us[i]; U_[i] = offs[0][i] & 255; L_[192 + i] = ls[i]; L_[224 + i] = offs[1][i] & 255
    return bytes(U_ + L_)
def scaler(k):
    R = ROWS[k]; return compiled(lambda i: i and R[31 - i] != R[32 - i], lambda j: not j or R[j] != R[j - 1], ([-2 - 2 * R[31 - i] for i in range(32)], [2 * R[i] for i in range(32)]))
def flat_scaler(): return compiled(lambda i: 0, lambda j: 0, ([0] * 32,) * 2)
def scalers(): return b"".join(scaler(k) for k in KPAGES)
KINDS = dict(top=0x00, wall=0x10, brink=0x20, step=0x30)
def edges():
    """Tables for sloped edges -> page(s) at EDGES, two pages at MASKS, {(kind, rows, right): address}, texture of the steps: address, length.
    A row is a pair of bytes: pixels to keep, pixels to set.  Seven rows that finish the character cell follow each table.
    MASKS begins with the slopes that round off black boxes: only pixels to keep, for each direction one page: 6 and 8 rows of slopes above
    a box (from the lowest row up), 6 and 8 rows of slopes below it.  At its end: 16 rows of slope for the weapon (from the lowest row up)"""
    out = bytearray(); mk = [bytearray(), bytearray()]; at = {}; wedge = {}
    row = lambda kind, q: bytes([q[0], q[1] & FLOORP[0] if kind in ('wall', 'brink') else q[1]])
    data = lambda kind, n, r_: b"".join(row(kind, q) for q in TABLES[kind, n, r_] + [PAD[kind]] * 7)
    for kind in ('step', 'wall', 'brink'):
        for n in range(2, MD + 1):
            for r_ in (False, True): at[kind, n, r_] = EDGES + len(out); out += data(kind, n, r_)
    pat = EDGES + len(out); steps = [bytes([0, 0, 255, STRIPE]) + bytes([STRIPE]) * 128, bytes([0, 0, 0, 255]) + bytes([STRIPE]) * 128]; out += steps[0] + steps[1]
    assert len(out) <= SCALERS - EDGES, len(out)
    for r_ in (False, True):
        for n in (6, 8): wedge['up', n] = len(mk[r_]); mk[r_] += bytes(WEDGE[n, r_][::-1])
        for n in (6, 8): wedge['down', n] = len(mk[r_]); mk[r_] += bytes(255 - q for q in WEDGE[n, r_])
        assert wedge == {('up', 6): 0, ('up', 8): 6, ('down', 6): 14, ('down', 8): 20}      # (these numbers are in things.asm)
        for n in range(2, MD + 1): at['top', n, r_] = MASKS + 256 * r_ + len(mk[r_]); mk[r_] += data('top', n, r_)
        assert len(mk[r_]) <= LONGW; mk[r_] = mk[r_].ljust(LONGW, b"\0") + bytes(q for q in WEDGE[8, r_][::-1] for _ in (0, 1))
    return bytes(out), b"".join(bytes(q).ljust(256, b"\0") for q in mk), at, pat, len(steps[0]), wedge
def tops(end):
    """Code that draws the sloped upper edges of walls, 2..8 rows (bank 7), ends at address end -> its address, code, {(rows, right): address of the command}
    The command's argument is the address of the first row.  Each row: the pixels above the edge become black, those on it are set.  A slope
    that crosses into the next cell (always in the upper third of the screen): one INC H becomes ADD HL,DE for that moment"""
    def make(org):
        w = lambda q: [q & 255, q >> 8]; at = {}; XJ = org + 24
        out = bytearray([0xD1, 0xED, 0x53, *w(XJ + 1), 0xEE, 7, 0x4F, 0x87, 0x87, 0x87, 0x91, 0xC6, 2, 0x83, 0x4F, 0x8A, 0x91, 0x47, 0x3E, 0x19, 0x02, 0x11])      # POP DE; LD (XJ+1),DE; BC = DE + 2 + 7 * (7 - A); LD (BC),ADD HL,DE
        out = out[:-1] + bytearray([0x11, 0x20, 0xF9]); assert len(out) == 25; XJ = org + len(out); out[3:5] = bytes(w(XJ + 1))
        out += bytes([0xCD, 0, 0, 0x3E, 0x24, 0x02, 0xC9])                # CALL (the rows); LD (BC),INC H; RET
        for n in range(2, MD + 1):
            for r_ in (False, True):
                T = TABLES['top', n, r_]; at[n, r_] = org + len(out); assert T[0][0] == T[0][1] and T[-1][0] == 255
                out += bytes([0xE1, 0x7C, 0xE6, 7, 0xFE, 9 - n, 0xD4, *w(org), 0x36, T[0][1], 0x24]) + b"".join(bytes([0x7E, 0xE6, k, 0xF6, q, 0x77, 0x24]) for k, q in T[1:-1]) + bytes([0x7E, 0xF6, T[-1][1], 0x77, 0xC9])
        return bytes(out), at
    n = len(make(0)[0]); return end - n, *make(end - n)
class Pool:
    """Texture memory: free gaps in banks 5 and 7.  A slice never crosses a page."""
    def __init__(self, gaps): self.gaps = [list(g) for g in gaps]; self.mem = {}; self.seen = {}; self.used = 0
    def add(self, data):
        data = bytes(data)
        if data in self.seen: return self.seen[data]
        n = len(data)
        for g in self.gaps:
            a = (g[0] + n - 1) // n * n
            if a + n <= g[1]:
                if a > g[0]: self.gaps.insert(self.gaps.index(g), [g[0], a])
                g[0] = a + n; self.mem[a] = data; self.used += n
                for i in range(0, 256 // n * n if False else n, n): self.seen[data] = a
                return a
        raise MemoryError(f"textures too large: {self.used} bytes placed")
def textures(sl, gaps):
    """-> pool, {(tex, level, mip): [address per position]}"""
    pool, ptr = Pool(gaps), {}
    for mip in range(4):                                                  # biggest slices first
        for t in sl:
            for li in range((0, 2, 3, 4)[mip], 5):
                npos, arr = sl[t][li, mip]; ptr[t, li, mip] = [pool.add(arr[j].tobytes()) for j in range(npos)]
    return pool, ptr
FLATAND, FLATOR = (0x3F, 0x3E, 0x3C, 0x38, 0x30), (0x00, 0x40, 0x41, 0x43, 0x47)      # material without rows: number of its pair of bytes = position & FLATAND | FLATOR, by level
SHADES = (0x4F, 0x5F, 0x6F, 0x7F)                                         # these numbers are free: mean brightness of materials with rows
def pair_page(levels):
    """Material without rows: its pairs of bytes by level and position"""
    b = bytearray(256)
    for li, L in enumerate(levels):
        for p in range(64): i = p & FLATAND[li] | FLATOR[li]; b[2 * i:2 * i + 2] = bytes(L[p >> 6 - FLATBITS[li]])
    return b
if __name__ == "__main__":
    b = scalers(); print("scalers", len(b), hex(SCALERS + len(b))); o, m, at, pat, n, w = edges(); print("edges", len(o), "of", SCALERS - EDGES, "steps at", hex(pat), n, "wedges", w)
