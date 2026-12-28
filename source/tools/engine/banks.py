"""Images of the memory banks: tables and map data for the Z80 engine, all derived from the tables of the reference renderer."""
import os, subprocess, sys
from gen import *
from level import *
from ref import MINLEV, NEARLOG, EXPN, slope, wall_end, KEEP, SLIVL, SLIVR
import sprites as SP
HERE = os.path.dirname(os.path.abspath(__file__)); BUILD = HERE + '/../../build'; SRC = HERE + '/../../src'
lo = lambda v: v & 255
hi = lambda v: v >> 8 & 255
class Bank:
    def __init__(self, n): self.n, self.m, self.used, self.late = n, bytearray(16384), [False] * 16384, []      # late: bytes in gaps of the code
    def put(self, a, data):
        o = a & 0x3FFF; data = bytes(data); assert not any(self.used[o:o + len(data)]) and o + len(data) <= 16384, f"bank {self.n}: {a:04x}+{len(data)} overlaps"
        self.m[o:o + len(data)] = data; self.used[o:o + len(data)] = [True] * len(data)
    def split(self, alo, ahi, vals): self.put(alo, map(lo, vals)); self.put(ahi, map(hi, vals))
COLS = (2, 30); FMAX = max(FM[b][c] for b in range(96) for c in range(*COLS)) + 2      # FM - FMAX is negative: adding it gives a carry if the result is not negative; and never FFh
REAL = 0xF700                                                             # bank 6: by number, the room itself, or the room behind a shutter
PAIRS = 0x5B00                                                            # bank 5: a page for each material without rows
TOPS, TOPCODE, TOPAT = tops(0xFB50)                                       # bank 7, before the picture of the weapon: code for the sloped upper edges of walls
EDGE = edges()                                                            # tables for sloped edges
EXPU0 = 0xE400 + 192                                                      # texture offset table: address of log 0
def row_hi(y): r = y - 64; return 0x40 | (r & 0xC0) >> 3 | r & 7
def row_lo(y): return (y & 0x38) << 2
def bank0(sym):
    """Walls: scales and edges"""
    b = Bank(0); small0(b, sym); things0(b, sym); b.split(0xCC00, 0xCE00, LCOS2); b.split(0xE000, 0xE400, E16); b.split(0xDC00, 0xDC40, LH); b.split(0xDC80, 0xDD80, [v + 4 * U for v in LSIN[:96]])
    for n in range(96): a = 0xC000 + (n >> 3) * 256 + (n & 7) * 32; b.split(a, a + 0x1000, S16[n])
    return b
def bank6(verts, secs, lists=0xF400, end=0xF900):
    """Map and sector walk"""
    b = Bank(6); n = len(verts); assert n <= 63 and len(secs) <= 32 and all(0 <= c < 128 for v in verts for c in v)
    for f in range(16): b.split(0xC000 + 512 * f, 0xC100 + 512 * f, slog(f))
    b.put(0xE000, map(lo, ATAN)); b.put(0xE700, map(hi, ATAN[:256])); b.put(0xE800, XTAB); b.put(0xEC00, bytes(256 * 3)); b.put(0xEF00, [v[0] for v in verts]); b.put(0xF000, [v[1] for v in verts])
    b.put(0xF200, LCAT); a = lists
    def loop(ws):
        d = [len(ws), ws[0].v1]
        for w in ws: d += [w.v2, w.nb & 255, w.n8, w.texno | w.endL << 3 | w.endR << 5 | (0 if w.axis else 128), w.uo, w.p[w.axis == 'y'] if w.axis else w.v1]
        return d
    def place(parts):                                                     # a loop never crosses a page
        nonlocal a; start = None; first = True
        for p in parts:
            if (a & 255) + len(p) > 256:
                assert first, "split the list"                            # (only the first loop can be moved)
                a = (a + 255) & ~255
            start = a if start is None else start; b.put(a, p); a += len(p); first = False
        b.put(a, [0]); a += 1; return start
    def lst(s, pil):
        nonlocal a; box = lambda P: [0x82] + [f(w.p[k] for w in P) for k in (0, 1) for f in (min, max)]      # things in front of each pillar and in front of the walls
        parts = [box(P) + loop(P) for P in pil] + [([0x83] if pil else []) + loop(s.walls)]
        if (a & 255) + sum(map(len, parts)) + 1 > 256: a = (a + 255) & ~255
        return place(parts)
    b.put(REAL, [s.real for s in secs])
    for i, s in enumerate(secs):
        if s.door: continue
        if len(s.pillars) == 2:
            alt = lst(s, s.pillars[::-1]); n = sum(7 + 6 * len(P) for P in s.pillars) + 3 + 6 * len(s.walls) + 5
            if (a & 255) + n > 256: a = (a + 255) & ~255
            p = a; b.put(a, [0x80 | s.paxis, s.psep, lo(alt), hi(alt)]); a += 4; assert lst(s, s.pillars) == p + 4
        else: p = lst(s, s.pillars)
        b.put(0xF180 + i, [lo(p)]); b.put(0xF1C0 + i, [hi(p)])
    assert a <= end, "map too large"; return b, a
MO = [[6 * r + 1 for r in range(8)], [11 * (r >> 1) + 5 * (r & 1) + 1 for r in range(8)], [21 * (r >> 2) + 5 * (r & 3) + 1 for r in range(8)], [5 * r + 1 for r in range(8)]]      # loops that mix a table into the picture:
MF = [[11 * (r >> 1) + 6 * (r & 1) + 1 for r in range(8)]]                # entry for row r of a cell
MK = [[5 * r + 1 for r in range(8)]] + [[9 * (r >> s) * s + 1 for r in range(8)] for s in (1, 2)] + [[1] * 8]
def mix_entries(sym, name, table): return [lo(sym[f'{name}{min(1 << s, 2) if name == "MK" else 1 << s}'] + v) for s, q in enumerate(table) for v in q]
def bank4(texnames, inks, E, gaps, sym):
    """Texture columns.  At most two materials with rows and three without"""
    b = Bank(4); rows, flat = [t for t in texnames if t in E.sl], [t for t in texnames if t in E.flat]; assert len(rows) <= 2 and len(flat) <= 3, (rows, flat)
    pool, ptr = textures({t: E.sl[t] for t in rows}, gaps)
    for g in range(12):
        for r_ in range(8):
            f, t = FM[g * 8 + r_], TC[g * 8 + r_]; a = 0xC000 + g * 0x300 + r_ * 32
            b.put(a, [f[c] - FMAX & 255 if COLS[0] <= c < COLS[1] else 128 for c in range(32)]); b.split(a + 256, a + 512, [v + (1024 if neg else 0) & 0xFFFF for neg, v in t])
    e = [0 if l < -128 else expu(l) for l in range(-192, EXPN - 192)]; b.put(0xE400, e); b.put(0xE800, [-v & 255 for v in e])
    b.put(0xEB80, sum(([lo(a), hi(a)] for a in (TOPAT.get((q % 8 + 1, q >= 8), 0) for q in range(16))), []))      # by rows - 1, + 8: the edge falls to the right
    b.put(0xEC00, [v + 18 for v in SI8]); mk = [scale_mip(s - 18) for s in range(43)]
    b.put(0xED00, [PAGE.get(k, 0) for m, k in mk]); b.put(0xEE00, [min([i for i in range(255) if SI8[i] + 18 > s], default=255) for s in range(43)]); b.put(0xEF00, [0xC0 + 8 * m for m, k in mk])
    combo = {(1, 0): 0x00, (0, 0): 0x01, (2, 0): 0x03, (2, 1): 0x40, (3, 0): 0x41, (3, 1): 0x45, (3, 2): 0x42, (4, 0): 0x46, (4, 1): 0x4E, (4, 2): 0x43, (4, 3): 0x4B}   # (level, mip) -> offset
    AND = lambda li: 63 >> (6 - POSBITS[li]) << (6 - POSBITS[li])
    for mip in range(4):
        for li in range(5): l = max(li, MINLEV[mip]); b.put(0xEDC0 + mip * 8 + li, [AND(l)]); b.put(0xEDE0 + mip * 8 + li, [combo[l, mip]])
    for k in (0, 1): b.put(0xED40 + 512 * k, [row_lo(y) for y in range(64, 192)]); b.put(0xEE40 + 512 * k, [row_hi(y) | 0x80 * k for y in range(64, 192)])
    b.put(0xF100, [level_by(v - 18 - LEVBIAS) for v in range(128)])
    # small tables of columns.asm (page LEVPG)
    page = [PAIRS + 256 * flat.index(t) >> 8 if t in flat else 0xF2 for t in texnames]; ofs = [0 if t in flat else 128 * rows.index(t) for t in texnames]; stub = lambda names: [lo(sym[f'H_L{x}']) for x in names]
    b.put(0xF180, inks); b.put(0xF188, page); b.put(0xF190, [lo(sym[f'H_BLK{n}']) for n in range(1, 9)]); b.put(0xF198, ofs); b.put(0xF1A0, [0 if t in flat else SHADES[rows.index(t)] for t in texnames])
    b.put(0xF1B0, stub((27, 20, 21, 22, 23, 24, 25, 26))); b.put(0xF1B8, FLATAND); b.put(0xF1C0, FLATOR); b.put(0xF1C8, mix_entries(sym, 'MO', MO))
    for i, t in enumerate(rows):
        def pt(a, p): b.put(0xF200 + 128 * i + a, [lo(p)]); b.put(0xF300 + 128 * i + a, [hi(p)])
        for (li, mip), o in combo.items():
            for j, p in enumerate(ptr[t, li, mip]): pt(j << 6 - POSBITS[li] | o, p)
    for y in range(65, 193):                                              # a wall by its last row y - 1: end of its last cell + number of cells in the colour of the floor, handler for its lower end, where its texture stops
        x1, tail, end, first = wall_end(y); q = (133 if 128 < y < 133 else y) - 4 & 7; b.late += [(0xF400 + y - 1, end | end - first >> 3), (0xF500 + y - 1, stub([(40, 40, 42, 42, 44, 45, 46, 47)[q]])[0]), (0xF600 + y - 1, (x1 if x1 < 128 else x1 - 256) >> 1 & 255)]
    pages = [pair_page(E.flat[t]) for t in flat] or [bytearray(256)]
    for i, t in enumerate(rows): pages[0][2 * SHADES[i]:2 * SHADES[i] + 2] = bytes(E.shade[t])
    for i, q in enumerate(pages): pool.mem[PAIRS + 256 * i] = bytes(q)
    return b, pool, {(t, li, mip, j): p for (t, li, mip), q in ptr.items() for j, p in enumerate(q)}
def small0(b, sym):
    """Small tables of bank 0: row addresses, sloped edges, black rows, ends of walls"""
    for k in (0, 1): b.put(0xFC40 + 512 * k, [row_lo(y) for y in range(64, 192)]); b.put(0xFD40 + 512 * k, [row_hi(y) | 0x80 * k for y in range(64, 192)])
    for (kind, n, r_), a in EDGE[2].items(): i = 0xDE00 + KINDS[kind] + 8 * r_ + n - 2; b.put(i, [lo(a)]); b.put(i + 64, [hi(a)]); b.put(i + 128, [len(TABLES[kind, n, r_])])
    b.put(0xDEC0, [slope(max(2, m))[0] - 2 for m in range(64)]); b.put(0xFEC0, mix_entries(sym, 'MO', MO)); b.put(0xFEE0, mix_entries(sym, 'MF', MF)); b.put(0xFE00, mix_entries(sym, 'MK', MK))
    b.put(0xFCF8, [lo(sym[f'H_BLK{n}']) for n in range(1, 9)])
    b.put(0xFDC0, sum(([lo(sym[f'L{x}']), hi(sym[f'L{x}'])] for x in (20, 22, 24, 26)), []))      # line at a brink by its row in the cell / 2
    for i, k in enumerate((CORNER, SILHOUETTE)): b.put(0xFDC8 + 8 * i, KEEP['L', k]); b.put(0xFDD8 + 8 * i, [KEEP['R', k][q or 8] for q in range(8)])
    b.put(0xFDE8, SLIVL); b.put(0xFDF0, [SLIVR[q or 8] for q in range(8)])
def things0(b, sym):
    """Tables for things that face the player: by scale n = 0..23, screen row by row of the picture"""
    k = [5 - n % 6 for n in range(24)]; T = 0xFB00; Y = 0xF800
    b.put(T, [n // 3 * 2 for n in range(24)]); b.put(T + 0x20, [PAGE[q] for q in k]); b.put(T + 0x40, [(Y >> 8) + (q >> 1) for q in k]); b.put(T + 0x60, [64 + (q & 1) * 128 for q in k])
    for lv in range(8): b.put(T + 0xC0 + 2 * lv, [-SP.left_of(lv) // 4, 1 - SP.left_of(lv) // 4])
    b.put(0xF6C0, sum(([(0x7B, 0x7A)[y], (0, 0x2F)[sn], (0x82, 0x83, 0x92, 0x93)[y + 2 * mn], 0] for y, mn, sn in ((0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 1, 0), (0, 1, 1), (1, 1, 1), (1, 1, 0), (0, 0, 1))), []))      # instructions by octant: LD A,E/D  NOP/CPL  ADD/SUB D/E
    b.put(T + 0x80, [255] * 16 + [0] * 48); b.put(T + 0xE0, [0, 0])       # (the cache is empty)
    for r_ in (0, 2, 4, 6): b.put(T + 0xF8 + r_, [lo(sym[f'H_C{-r_ & 7}'])])
    for q in range(6): b.put(Y + 128 * q, [128 + 2 * SP.J[q][min(32, i)] if i >= 0 else 128 - 2 * SP.J[q][min(32, -i)] for i in range(-64, 64)])
def bank3(pics, b0, extra=(), end=0xFD00, tail=(0xFF20, 0xFFF0)):
    """Pictures of the things.  Their addresses go to bank 0.  Those seen in a mirror are not stored.  tail: space behind the code of this bank for a few small ones.
    extra: more data for this bank -> bank, their addresses, end"""
    b = Bank(3); a = 0xC000; T = 0xF500; seen = {}; data = dict(SP.bank_data(pics)); b.put(end, [int(f'{v:08b}'[::-1], 2) for v in range(256)]); t0, t1 = tail
    data = {tag: data[tag - 16 if SP.mirrored(tag >> 4) else tag] for tag in data}
    for d in sorted(set(data.values()), key=lambda d: (-len(d), d)):
        if t0 + len(d) <= t1: seen[d] = t0; t0 += len(d); b.put(seen[d], d)
    for tag, d in data.items():
        assert len(d) < 1024 and tag < 0xC0
        if d not in seen: seen[d] = a; a += len(d); assert a <= end, "pictures too large"; b.put(seen[d], d)
        n = seen[d] - 0xC000 >> 4; b0.put(T + tag, [n & 255]); b0.put(T + 256 + tag, [n >> 8 | len(d) >> 4 << 2])
    at = []
    for d in extra: at.append(a); assert a + len(d) <= end, f"bank 3: {a + len(d) - end} bytes too much"; b.put(a, d); a += len(d)
    return b, at, a
def assemble(name, org, src, equ={}, limit=None, low=None):
    """Assemble one part with pasmo -> code, symbols.  low: the lowest address of a part that consists of several pieces"""
    os.makedirs(BUILD, exist_ok=True); p = f"{BUILD}/{name}-{os.getpid()}"
    open(p + '.asm', 'w').write("".join(f"{k} equ {v}\n" for k, v in equ.items()) + f' include "engine.inc"\n org {org}\n include "{src}"\n')
    q = subprocess.run(['pasmo', p + '.asm', p + '.bin', p + '.sym'], cwd=SRC, capture_output=True, text=True)
    if q.returncode: raise SystemExit(f"{src}: {q.stdout}{q.stderr}")
    code = open(p + '.bin', 'rb').read(); sym = {}
    for l in open(p + '.sym'):
        t = l.split()
        if len(t) >= 3 and t[1].upper() == 'EQU': sym[t[0]] = int(t[2].rstrip('Hh'), 16)
    for e in ('.asm', '.bin', '.sym'): os.replace(p + e, f"{BUILD}/{name}{e}")
    start = sym[org] if isinstance(org, str) else org
    if low is not None: start = sym[low]
    if limit and start + len(code) > limit: raise SystemExit(f"{src}: {start + len(code) - limit} bytes too long")
    return code, sym
