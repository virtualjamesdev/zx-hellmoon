"""Reference renderer = specification of the Z80 engine: same integers, same decisions, same bytes.
geometry walks the sectors front to back and emits draw commands; draw() executes them in reverse order.

Edges are black lines that follow the real edge row by row, never the grid of character cells:
  - the texture of a wall ends LINE rows above the floor; then a black line, then the floor itself, also inside the wall's last cell
  - steps, brinks and lintels have lines of SLINE rows
  - an edge that falls by two rows or more per byte column is mixed into the picture with a table: pixels to keep, pixels to set
Windows of the columns begin and end with character cells: the picture behind may be drawn too far, the nearer piece is drawn over it."""
import numpy as np
from tables import *
from level import FLUSH, CORNER, SILHOUETTE
import slices as SL, sprites as SP
FLOORP = (0x55, 0x00); STRIPE = 0xAA
LINE, SLINE = 4, 2                                                        # thickness of the black lines: below walls; at steps, brinks and lintels
MD = 8; MINLEV = (0, 2, 3, 4)
EXPN = 896                                                                # entries of the table for texture offsets, enough for 2048 DU along a wall (only a wall's very last column may look further: any texture will do there)
STEEP = 2                                                                 # from so many rows per byte column on an edge is drawn as a sloped line
def slope(m):
    s = 0
    while (m + (1 << s) - 1) >> s > MD: s += 1
    return (m + (1 << s) - 1) >> s, s                                     # rows of the table for the slope, log2 of the screen rows per table row
def ceil8(y): return y + 7 & ~7
def slope_border(yb, n):
    """A wall with a sloped foot of n rows that ends at row yb: from this row on (a multiple of 8, next to the middle of the slope) the cells have the colour of
    the floor.  Above it the floor stays black, below it the wall does, so no pixel is ever seen in the other one's colour.  256: no such cell"""
    y = yb - min(n >> 1, 53) + 4 & ~7; return y if y >= 128 and yb < 193 else 256      # (53: no more than 7 cells below it)
def bits(f): return sum(0x80 >> x for x in range(8) if f(x))
def edge_px(d, right): e = [(2 * x + 1) * d // 16 for x in range(8)]; return e if right else e[::-1]      # row of the edge by pixel; right: it falls to the right
def thick(d, w): return round(w * (1 + (d / 8) ** 2) ** .5)                # height of a line that is w thick
def edge_table(kind, d, right):
    """Rows of a sloped edge from its highest point down: (pixels to keep, pixels to set).  What follows until the end of the cell: see PAD"""
    e = edge_px(d, right); f = [max(e[x] + 1, q) for x, q in enumerate(e[1:] + [d] if right else [d] + e[:-1])]           # the line itself covers the rows e .. f-1
    if kind == 'top': return [(bits(lambda x: i >= e[x]), bits(lambda x: e[x] <= i < f[x])) for i in range(d)]
    if kind == 'step': L = thick(d, SLINE); return [(bits(lambda x: i < e[x]), bits(lambda x: e[x] + L <= i < f[x] + L) | bits(lambda x: i >= f[x] + L) & STRIPE) for i in range(d + L)]
    L = thick(d, LINE if kind == 'wall' else SLINE); return [(bits(lambda x: i < e[x]), bits(lambda x: i >= e[x] + L)) for i in range(d + L)]
PAD = dict(top=(0xFF, 0), step=(0, STRIPE), wall=(0, 0xFF), brink=(0, 0xFF))
TABLES = {(k, d, r_): edge_table(k, d, r_) for k in PAD for d in range(2, MD + 1) for r_ in (False, True)}
WEDGE = {(n, r_): [bits(lambda x: i < edge_px(n, r_)[x]) for i in range(n)] for n in (6, 8) for r_ in (False, True)}       # black below a line, for the stair steps of black boxes
# the lower end of a wall by (its last row + 1) & 7, starting at the even row where the texture stops: t = one more row of it, b = black, c = floor
TAILS = {0: "bbbbcbcb", 1: "bbbbcbcb", 2: "tbbbbb", 3: "tbbbbb", 4: "bbbb", 5: "tbbbbbcbcbcb", 6: "bbbbcbcbcb", 7: "tbbbbbcbcb"}
def wall_end(yb):
    """Lower edge of a wall at row yb -> row where its texture stops (even), tail, end of the last cell that is drawn, first cell with the colour of the floor"""
    y = 133 if 128 < yb < 133 else yb; x = y - LINE; b = x & ~7; i = x & 7     # (very far away: the texture has to reach the horizon)
    end = b + (8 if i < 5 else 16); return x & ~1, TAILS[i], end, end if end <= 128 else b + (0 if i < 2 else 8)      # (no floor above the horizon)
# corners and ends of walls inside a byte: pixels to keep
KEEP = {('L', CORNER): [~(0xC0 >> max(lo - 1, 0)) & 255 for lo in range(8)], ('L', SILHOUETTE): [0xFF >> min(8, max(lo - 1, 0) + 2) for lo in range(8)],
        ('R', CORNER): [~(0xC000 >> hi + 7) & 255 if hi < 8 else 255 for hi in range(9)], ('R', SILHOUETTE): [(0xFF << 9 - hi) & 255 if hi < 8 else 0xFC for hi in range(9)]}
SLIVL, SLIVR = [0xFF >> min(lo, 6) for lo in range(8)], [(0xFF << 8 - max(hi, 2)) & 255 for hi in range(9)]      # a wall that covers less than half of the byte is black there
NEARLOG = 5 * U + 64 + 4 * U
LOW = 16                                                                  # an opening lower than this stays dark: what is behind a shutter appears when that is almost open
HIDE = 40                                                                 # a thing that covers so many rows of a column down to the floor hides everything behind it
WMAX = 24                                                                 # height of the slopes that round off the black boxes of things
MERGED = 1024                                                             # bytes that similar texture slices give away for other things in bank 7
DARK = 96                                                                 # an opening with no more visible rows than this (added over its columns) stays dark
STEPMAX = 0x3EFF                                                          # steps are limited so that the 16-bit sums cannot overflow while an edge is visible
class Thing:
    """x, y in DU; pic: {(size, shift): Picture}, num: its number"""
    def __init__(self, x, y, pic, ink, num=0): self.x, self.y, self.pic, self.ink, self.num = x, y, pic, ink, num; self.alive = num < 8 and num & 3 != 3      # (two creatures: step, step in a mirror, blow, dead)
class Engine:
    def __init__(self, verts, secs, tex, ink, cols=(2, 30), bottom=None, dark=DARK):
        self.v, self.s, self.ink, self.cols = verts, secs, ink, cols; self.VB = bottom or [192] * 32
        self.flat = {k: SL.pairs(t, LEVELS, FLATBITS) for k, t in tex.items() if SL.is_flat(t)}              # materials without rows: only pairs of bytes
        self.sl = {k: SL.make(t, LEVELS, POSBITS) for k, t in tex.items() if k not in self.flat}; SL.merge(self.sl, MERGED)
        self.shade = {k: tuple(int(np.packbits(SL.DITH[l] < float(t.mean()))[0]) for l in (0, 1)) for k, t in tex.items()}
        self.expt = [expu(l) for l in range(-192, 832)] + [-expu(l) & 255 for l in range(-192, 832)] + [0] * 1024
        self.texmem = None; self.dark = dark; self.things = {}; self.reset()      # things: {sector: [Thing, ...]}
    def reset(self):
        self.fb = [np.zeros((128, 32), np.uint8) for _ in range(2)]; self.at = [np.full((16, 32), 0x40 | FLOORC, np.uint8) for _ in range(2)]
        for f, a in zip(self.fb, self.at): f[64::2, :] = FLOORP[0]; a[:12] = FLOORC
        self.fine = True                                                  # False: no black slivers beside openings (when the machine is too slow for them)
        self.CT = [[128] * 32 for _ in range(2)]; self.CB = [[128] * 32 for _ in range(2)]; self.n = 0; self.holes = self.oob = 0; self.ooblog = []; self.holelog = []; self.cache = SP.Cache()
    def logs(self, i):
        ex, ey = self.v[i][0] * 16 - self.X1, self.v[i][1] * 16 - self.Y1
        return log_du(2 * (ex if ex >= 0 else ~ex)), log_du(2 * (ey if ey >= 0 else ~ey)), ex >= 0, ey >= 0
    def vert(self, i):
        if i not in self.vc:
            self.st['verts'] += 1; lx, ly, px, py = self.logs(i)
            if lx >= ly: a = ATAN[lx - ly]; p = (a if py else -a) if px else (2048 - a if py else 2048 + a)
            else: a = ATAN[ly - lx]; p = (1024 - a if px else 1024 + a) if py else (3072 + a if px else 3072 - a)
            self.vc[i] = (self.th * 16 + 512 - p) & 4095
        return self.vc[i]
    def frame(self, px, py, th8, eye, sec):
        self.px, self.py, self.th, self.eye = px, py, th8, eye; self.X1, self.Y1 = (px >> 1) + 1, (py >> 1) + 1; self.vc = {}; self.cmds = []
        self.st = dict.fromkeys("sectors tests verts walls bounds flat tex keep andcol portal lintels steps mixes strips floors higher brinks solid things thcols wedges hide".split(), 0)
        self.b = self.n & 1; self.n += 1; b = self.b; c0, c1 = self.cols
        self.WT, self.WB = [64] * 32, [self.VB[c] if c0 <= c < c1 else 0 for c in range(32)]                 # window of each column
        self.SH = [None] * 32                                              # first of the last cells of the window that belong to something nearer
        self.later = []; q = [[sec, c0 * 8, c1 * 8]]; self.q = q; self.target = 0; self.seen = set()
        while q:
            si, x1, x2 = q.pop(0); s = self.s[si]
            if sum(max(0, self.WB[c] - self.WT[c]) for c in range(x1 >> 3, ((x2 - 1) >> 3) + 1)) <= self.dark: continue
            self.st['sectors'] += 1; P = list(s.pillars)
            if len(P) == 2 and (px, py)[s.paxis] >= s.psep * 32: P = P[::-1]
            T = sorted([t for t in self.things.get(si, ()) if self.ahead(t)][:8], key=lambda t: abs((t.x >> 4) - (px >> 5)) + abs((t.y >> 4) - (py >> 5))); loops = []      # the nearest one first, and before the first pillar that cannot hide it
            for p in P: F = [t for t in T if self.before(t, p)]; T = [t for t in T if t not in F]; loops += F + p
            for w in loops + T + s.walls:
                if isinstance(w, Thing): self.sprite(w, s, x1 >> 3, x2 - 1 >> 3); continue
                self.st['tests'] += 1; a1, a2 = self.vert(w.v1), self.vert(w.v2); d = a2 - a1
                if d >= 0:
                    if d >= 2048 or a1 >= 1024: continue
                    xl = XTAB[a1]
                else:
                    if d + 4096 >= 2048: continue
                    xl = 0
                xr = XTAB[a2] if a2 < 1024 else 255
                rl, rr = xl > x1, xr < x2; xl, xr = max(xl, x1), min(xr, x2)
                if xl >= xr: continue
                a, z = xl >> 3, (xr - 1) >> 3
                while a <= z and not self.open(a): a += 1
                if a > z: continue
                while not self.open(z): z -= 1
                nb = self.s[w.nb] if w.nb >= 0 else None                 # a room, or a shutter: its height, and the floor and the number of the room behind it
                if nb and nb.ceil <= nb.floor: nb = None
                if nb and nb.ceil == s.ceil and nb.floor == s.floor: self.push(nb.real, xl, xr); continue
                self.wall(s, w, nb, xl, xr, rl, rr, a, z)
                if nb and nb.ceil - nb.floor >= LOW and any(map(self.open, range(a, z + 1))): self.push(nb.real, xl, xr)
        for c in range(c0, c1):
            if self.open(c): self.emit('BLACK', c, self.WT[c], self.WB[c]); self.CT[b][c], self.CB[b][c] = self.WT[c], self.WB[c]; self.holes += 1; self.holelog.append((self.n, c))
        for t, c, v, *mx in reversed(self.later): t[c] = max(v, t[c]) if mx == ['max'] else max(v, t[c] & ~7) if mx == ['thing'] else min(v, t[c]) if mx else v                     # (the Z80 does this while it executes the display list, so the nearest piece wins)
        return self.draw()
    def open(self, c): return self.WT[c] < self.WB[c]
    def push(self, si, xl, xr):
        for e in self.q:
            if e[0] == si and e[1] <= xr and xl <= e[2]: e[1], e[2] = min(e[1], xl), max(e[2], xr); return
        self.q.append([si, xl, xr])
    def emit(self, *a): self.cmds.append(a)
    # ------------------------------------------------------------ things that face the player
    def ahead(self, t):
        """Not behind the player?  Half planes by octant of the view, wide enough for things up to 62 degrees from its middle"""
        dx, dy = (t.x >> 4) - (self.px >> 5), (t.y >> 4) - (self.py >> 5); o = self.th >> 5; a, b = (dx, dy) if o in (0, 3, 4, 7) else (dy, dx)      # main axis of the octant, other axis
        v = (~(b >> 1) if o in (2, 4, 5, 7) else b >> 1) + 2 + (-a if o in (3, 4, 5, 6) else a); return v >= 0 or v < -128
    def before(self, t, P):
        """Is there a line parallel to an axis with the thing and the player on one side and the pillar on the other?"""
        x0, x1 = min(w.p[0] for w in P), max(w.p[0] for w in P); y0, y1 = min(w.p[1] for w in P), max(w.p[1] for w in P); tx, ty, px, py = t.x >> 4, t.y >> 4, self.px >> 5, self.py >> 5
        return px < x0 if tx < x0 else px >= x1 if tx >= x1 else py < y0 if ty < y0 else py >= y1 if ty >= y1 else True
    def sprite(self, t, s, c1, c2):
        ex, ey = t.x - self.X1, t.y - self.Y1; lx, ly = log_du(2 * (ex if ex >= 0 else ~ex)), log_du(2 * (ey if ey >= 0 else ~ey)); self.st['things'] += 1
        if lx >= ly: a = ATAN[lx - ly]; p = (a if ey >= 0 else -a) if ex >= 0 else (2048 - a if ey >= 0 else 2048 + a)
        else: a = ATAN[ly - lx]; p = (1024 - a if ex >= 0 else 1024 + a) if ey >= 0 else (3072 + a if ex >= 0 else 3072 - a)
        d = (self.th * 16 - p + 2048 & 4095) - 2048; ad = abs(d)          # angle to the right of the middle
        if ad >= 704: return
        q = abs(lx - ly); ld = max(lx, ly) + (LCAT[q] if q < 512 else 0) - lcos(ad); sc = SP.scale_of(ld)
        if sc < -18: return
        h = exp16(lcos(ad) - lcos(1024 - ad) + 6 * U) >> 7; x = 128 + h if d >= 0 else 128 - h
        lv = SP.size_of(sc); m = lv >> 1; k = sc + OCT * m; x4 = x + SP.left_of(lv) + 2 >> 2; P = t.pic[lv, x4 & 1]
        if not self.cache.get(t.num << 4 | lv << 1 | x4 & 1, len(SP.pack(P)) >> 4, self.n & 255): return
        h2 = 2 * (self.eye - s.floor); vh = (32 >> m) - (h2 + (1 << m >> 1) >> m); feet = 32 >> m; Y = lambda r_: 128 + 2 * SP.J[k][min(32, r_ - vh)] if r_ >= vh else 128 - 2 * SP.J[k][min(32, vh - r_)]
        first = (x4 >> 1) + P.left; cmds = len(self.cmds)
        for n, (top, bot, data) in enumerate(P.cols):
            c = first + n
            if not c1 <= c <= c2 or not self.open(c) or top == bot: continue
            y0, y1 = max(self.WT[c], Y(top)), min(self.WB[c], Y(bot))
            if y0 >= y1: continue
            e1 = ceil8(y1); u = y0 & ~7; self.st['thcols'] += 1; low = self.round_off(c, P, n, Y, u, e1)
            self.black(c, u, y0); self.emit('SPR', c, y0, y1, e1, data, k, vh); self.emit('ATTR', c, y0 >> 3, e1 >> 3, t.ink | (0 if m else 0x40))
            if e1 - u >= HIDE and (Y(bot) >= Y(feet) or Y(bot) >= self.WB[c]):                                    # it stands on the floor: the rest of the view in this column ends at its head
                CB = self.CB[self.b]; self.floor(c, e1); self.later.append((CB, c, low)); CB[c] = self.WB[c] = u; self.st['hide'] += 1
                if u == self.WT[c]: self.CT[self.b][c] = u
            else: self.later += [(self.CT[self.b], c, y0, 'min'), (self.CB[self.b], c, low, 'thing')]
        if len(self.cmds) > cmds:                                         # it can be seen: the nearest living creature in the middle is the target
            self.seen.add(t)
            if not self.target and t.alive and max(first, c1) <= 16 and min(first + len(P.cols) - 1, c2) >= 15: self.target = t
    def round_off(self, c, P, n, Y, u, e1):
        """Black slopes in the stair steps of the box around a thing -> end of the last cell below it that is touched"""
        w0, w1 = self.WT[c], self.WB[c]; up, lo = P.sides[n]; low = e1
        if up and u > w0:                                                 # (its upper end is not cut off by the window)
            d = min(WMAX, u - (Y(P.cols[n + up][0]) & ~7))
            if d > 0: self.st['wedges'] += 1; self.emit('WEDGE', c, max(w0, u - d), u, u - d, d, up < 0, 0)
        if lo and e1 < w1:
            d = min(WMAX, ceil8(Y(P.cols[n + lo][1])) - e1)
            if d > 0: low = min(w1, e1 + d); self.st['wedges'] += 1; self.emit('WEDGE', c, e1, low, e1, d, lo > 0, 255)
        return low
    # ------------------------------------------------------------ set-up of a wall
    def wall(self, s, w, nb, xl, xr, rl, rr, c1, c2):
        """Columns are always processed from the far end of the wall to the near one, so every edge moves away from the horizon"""
        self.st['walls'] += 1; b8 = ((self.th - w.n8 + 128) & 255) - 128; ab = min(abs(b8), 95); self.light = 0 if w.n8 & 0x40 else 0x40      # walls are bright or dim by their direction
        if w.axis: v = w.p[w.axis == 'y'] * 16 - (self.Y1 if w.axis == 'y' else self.X1); ld = log_du(2 * (v if v >= 0 else ~v)); uf = (-self.py, self.px, self.py, -self.px)[w.n8 >> 6]
        else:
            lx, ly, *_ = self.logs(w.v1); lr = max(lx, ly) + lcos(ATAN[abs(lx - ly)]); g = (((self.th - w.n8) * 16 + 512 - self.vert(w.v1) + 2048) & 4095) - 2048
            ld = lr - lcos(abs(g)); uf = expu(max(-192, (lr - lcos(max(0, 1024 - abs(g)))) >> 1)); uf = -uf if g < 0 else uf
        ld = max(ld, 4 * U + 4); uf += w.uo; base = KS - ld; up = b8 >= 0     # up: the near end is on the right
        ls = base + S16[ab][c1 if up else 31 - c2]; lst = base - LSIN[ab] - 4 * U
        order = list(range(c1, c2 + 1)) if up else list(range(c2, c1 - 1, -1)); self.st['bounds'] += len(order)
        def edge(q, below, sloped=True):
            """An edge at map height q; the piece lies below or above it.
            -> outermost row of the piece by column (True: has been out of view before), slope in rows per column (0 = level), side of the tip (True = right)"""
            h = q - self.eye; e, d = exp16(ls + LH[abs(h)]), min(STEPMAX, exp16(lst + LH[abs(h)])); m = d + 128 >> 8 if d >= STEEP + (not self.fine) << 8 and sloped else 0
            tipfar = below == (h <= 0); v = e - (m << 8 if tipfar else 0) if m else max(0, e - (d >> 1)); ys, out = {}, None
            for c in order:
                y = out or (0x7FFF - v >> 8 if h > 0 else 0x8100 + v >> 8); ys[c] = y, out is not None; v += d
                if not out: out = 64 if y < 64 else 255 if y >= 193 else None
            return ys, m, up != tipfar
        cols = [c for c in order if self.open(c)]; X = {}; self.first = order[0]
        for c in cols:
            cc, sg = (c, 1) if up else (31 - c, -1); si = SI8[max(0, 368 - (ld >> 2) + FM[ab][cc])]; neg, t = TC[ab][cc]
            X[c] = (si, level_of(si, ld), (uf + sg * self.expt[(ld >> 1) + t + 192 + 1024 * neg]) & 63)
        if nb is None: return self.solid(s, w, cols, X, edge(s.ceil, 1), edge(s.floor, 0) if s.floor <= self.eye else ({c: (255, True) for c in order}, 0, False), xl, xr, rl, rr)      # (floor above the eye: something nearer hides the lower edge)
        self.st['portal'] += len(cols)
        if nb.ceil < s.ceil:                                              # wall above the opening
            h = nb.ceil - self.eye; self.lintel(w, cols, X, edge(s.ceil, 1), edge(nb.ceil, 0, False), 31 + h - (max(h, 0) >> 3))
        elif nb.ceil > s.ceil: self.higher(cols, edge(s.ceil, 1, False))
        cols = [c for c in cols if self.open(c)]
        if nb.floor > s.floor: self.riser(cols, edge(nb.floor, 1, nb.floor <= self.eye), edge(s.floor, 0))       # wall below the opening
        elif nb.floor < s.floor: self.drop(cols, edge(s.floor, 0))
    # ------------------------------------------------------------ passes
    def mix(self, c, kind, y0, m, right, y=0, end=256, border=None):
        """Sloped edge: the rows of a table are mixed into the picture from row y0 on, up to the end of the last cell"""
        n, sh = slope(m); T = TABLES[kind, n, right]; a, z = max(self.WT[c], y0, y), min(self.WB[c], end, ceil8(y0 + (len(T) << sh)))
        if a < z: self.st['mixes'] += 1; self.emit('MIX', c, a, z, y0, kind, n, right, sh, border)
    def rows(self, kind, m): n, sh = slope(m); return len(TABLES[kind, n, True]) << sh, sh
    def slopes(self, cols, top, bot, keep):
        """Sloped upper edge of a solid wall, up to 8 rows per column: only where all of it can be seen, exactly its rows.  The black line at the end of the wall covers the light on it"""
        ys, m, right = top
        for c in cols:
            y, out = ys[c]; x1 = self.WB[c] if bot[0][c][0] > self.WB[c] else wall_end(bot[0][c][0])[0]
            if not out and max(64, self.WT[c]) <= y and y + m <= x1:
                if keep[c] < 255: self.emit('ANDCOL', c, y, y + m, keep[c])
                self.st['mixes'] += 1; self.emit('MIX', c, y, y + m, y, 'top', m, not right, 0, None)
    def tops(self, cols, top, ends={}):
        ys, m, right = top
        for c in cols:
            if m and not ys[c][1]: self.mix(c, 'top', ys[c][0] & -(1 << slope(m)[1]), m, not right, ys[c][0], ends.get(c, 256))
    def bottoms(self, cols, bot, kind):
        ys, m, right = bot
        for c in cols:
            if m and not ys[c][1]: n, sh = self.rows(kind, m); self.mix(c, kind, max(0, (ys[c][0] + (1 << sh) - 1 & -(1 << sh)) - n), m, right, border=slope_border(ys[c][0], n) if kind == 'wall' or sh else None)      # (steep brinks in the same way)
    def black(self, c, y0, y1):
        if y0 < y1: self.st['strips'] += 1; self.emit('BLACK', c, y0, y1)
    def floor(self, c, end, first=None):
        """What lies below the piece.  CB: end = from here on there is clean floor, + number of cells above it that have the colour of the floor already (they contain the line).
        first: the first one of them.  Draw what has changed"""
        CB = self.CB[self.b]; first = end if first is None else first; old = CB[c] & ~7
        if first < old: self.st['floors'] += 1; self.emit('FLOOR', c, first, old)
        CB[c] = end | end - first >> 3
    def ceiling(self, c, s0):
        """Black from the top of the window down to row s0.  CT = everything above this row is known to be black"""
        self.black(c, self.CT[self.b][c], s0); self.CT[self.b][c] = s0
    def paint(self, c, w, X, s0, x1, h, up, tail, keep=255, rim=True):
        """The visible part of a wall in one column, rows s0 .. x1-1"""
        si, li, uc = X; self.st['flat' if keep < 255 or w.tex in self.flat else 'tex'] += 1
        if w.tex in self.flat or keep < 255:                              # no rows: the same two bytes all the way, and a bright line at the upper end
            pair = self.flat[w.tex][li][uc >> 6 - FLATBITS[li]] if w.tex in self.flat else self.shade[w.tex]
            self.st['keep'] += keep < 255; self.emit('FLAT', c, s0, x1, (pair[0] & keep, pair[1] & keep), keep if rim else pair[s0 & 1] & keep, tail)
        else:
            mip, k = scale_mip(si); li = max(li, MINLEV[mip]); j = uc >> 6 - POSBITS[li]; sl = self.sl[w.tex][li, mip][1][j]; vh = (h + 1 >> mip) - 1 if up else -(-h >> mip)
            rows = [vh + ROWS[k][(y - 128) >> 1] if y >= 128 else vh - 1 - ROWS[k][(127 - y) >> 1] for y in (s0, x1 - 1)]
            if rows[0] < 0 or rows[1] >= len(sl): self.oob += 1; self.ooblog.append((self.n, c, mip, k, h, up, rows, len(sl), s0, x1))
            self.emit('TEX', c, s0, x1, sl, k, vh, (w.tex, li, mip, j), tail, rim)
    def solid(self, s, w, cols, X, top, bot, xl, xr, rl, rr):
        full, keep = [], {}
        for c in cols:
            atl, atr = c == xl >> 3 and rl, c == (xr - 1) >> 3 and rr; lo = xl & 7 if atl else 0; hi = ((xr - 1) & 7) + 1 if atr else 8
            kl, kr = w.endL if atl else FLUSH, w.endR if atr else FLUSH
            if hi - lo < 4 and (kl or kr):                                # less than half of the byte: its neighbour owns it, or something farther away shows beyond our end
                y0, y1 = max(self.WT[c], top[0][c][0]), min(self.WB[c], bot[0][c][0])
                if SILHOUETTE in (kl, kr) and self.fine and y0 < y1:
                    self.st['andcol'] += 1; self.emit('ANDCOL', c, y0, y1, (SLIVL[lo] & SLIVR[hi]) ^ 0xFF)
                    if y1 > 128: self.later.append((self.CB[self.b], c, ceil8(y1), 'max'))
                continue
            keep[c] = (KEEP['L', kl][lo] if kl else 255) & (KEEP['R', kr][hi] if kr else 255); full.append(c)
        far = bot[0][self.first][0] - top[0][self.first][0]               # in its farthest column a wall may be lower than a slope: then it has none there
        steep = lambda kind, m: [c for c in full if c != self.first or far >= self.rows(kind, m)[0]] if m else full
        if top[1] > MD: self.tops(steep('top', top[1]), top)
        feet = steep('wall', bot[1]) if bot[1] else []; self.bottoms(feet, bot, 'wall')
        if 0 < top[1] <= MD: self.slopes(steep('top', top[1]), top, bot, keep)
        self.st['solid'] += len(full); n = self.rows('wall', bot[1])[0] if bot[1] else 0
        for c in full:
            w0, w1 = self.WT[c], self.WB[c]; yt, yb = top[0][c][0], bot[0][c][0]; s0 = max(w0, min(yt, w1))
            if yb > w1: x1, tail, end, first = w1, '', w1, w1             # the window ends first
            else: x1, tail, end, first = wall_end(yb)
            sh = self.SH[c]; sh = sh if sh is not None and yb - 1 >= sh else None      # it reaches cells that belong to something nearer, too
            if s0 >= x1: end = first = max(w0, min(end, w1)); self.ceiling(c, end); CT = self.CT[self.b]; CT[c] = min(CT[c], end if self.SH[c] is None else self.SH[c])        # nothing but the line
            else:
                self.ceiling(c, s0)
                if c in feet: first = min(end, slope_border(yb, n))        # the colours change next to the middle of the slope
            if sh is not None: first = min(end, sh)
            if s0 < x1: self.paint(c, w, X[c], s0, x1, s.ceil - self.eye, 0, tail, keep[c], yt >= 64 and not top[0][c][1]); self.emit('ATTR', c, s0 >> 3, first >> 3, self.ink[w.tex] | self.light)
            CB = self.CB[self.b]
            if sh is not None and end == CB[c] & ~7: CB[c] = end | end - first >> 3     # it covers those cells completely
            else: self.floor(c, end, first)
            self.WB[c] = 0
    def lintel(self, w, cols, X, top, bot, h):
        """Wall above an opening, with a black line of two rows at its lower edge.  If that begins in the middle of a cell it goes on to its end, so that the cell belongs to this wall alone"""
        CT = self.CT[self.b]; ends = {c: ceil8(x) if (x := bot[0][c][0] - SLINE & ~1) > top[0][c][0] else 0 for c in cols}; self.tops(cols, top, ends)      # (the slope ends with the wall)
        for c in cols:
            w0, w1 = self.WT[c], self.WB[c]; yt, yb = top[0][c][0], bot[0][c][0]; s0 = max(w0, min(yt, w1)); x1 = yb - SLINE & ~1; cut = x1 >= w1 or yb > 192      # (its lower edge leaves the view)
            if cut: x1 = w1
            if yb <= w0 or s0 >= x1: continue                             # not in this window
            self.st['lintels'] += 1; self.ceiling(c, s0); self.paint(c, w, X[c], s0, x1, h, 1, '' if cut else ('bb', 'bbbbbb', 'bbbb', 'bb')[x1 >> 1 & 3], rim=yt >= 64 and not top[0][c][1]); self.emit('ATTR', c, s0 >> 3, x1 + 7 >> 3, self.ink[w.tex] | self.light)
            self.later += [(CT, c, CT[c]), (self.CB[self.b], c, w1 if cut else min(w1, ceil8(x1 + SLINE)), 'thing')]; CT[c] = self.WT[c] = x1 & ~7      # what is behind it begins with the cell that contains the line
            if x1 & ~7 < s0: self.black(c, x1 & ~7, s0)                   # (it is thin: nothing may be seen above it)
            if self.WT[c] >= w1: self.CB[self.b][c] = w1
    def riser(self, cols, top, bot):
        """Wall below an opening in the colour of the floor: a black line above it, a bright edge, stripes, a black line below it"""
        CB = self.CB[self.b]; ys, m, right = top; self.bottoms(cols, bot, 'brink')
        for c in cols:
            w0, w1 = self.WT[c], self.WB[c]; yt, yb = ys[c][0], bot[0][c][0]
            if yt >= w1: continue                                         # not in this window
            self.st['steps'] += 1; slope_ = None
            if yt < w0 + SLINE: win = t = w0; yt = None                   # the edge is not in this window
            else:
                if m:                                                     # sloped edge: with the floor behind it
                    n, sh = self.rows('step', m); y0 = (yt & -(1 << sh)) - (SLINE << sh); z = ceil8(y0 + n)
                    if y0 >= 128 and (yb > w1 or z <= ceil8(yb) - 8): slope_ = y0, min(z, w1); win = t = max(w0, y0 & ~7); yt = None
                    else: yt += m >> 1
                if yt is not None:
                    if yt >= w1: continue
                    yb = max(yb, yt + SLINE + 1); t = yt & ~7; win = t + 8 if yt & 7 > SLINE else t
            if yt is not None and yt - SLINE < 128: self.later += [(self.CT[self.b], c, t, 'min'), (CB, c, 0, 'thing')]      # above the horizon it may cover rows that are black behind it
            a = slope_[1] if slope_ else t if yt is None else yt - SLINE; cut = yb > w1; end = w1 if cut else ceil8(yb); x1 = w1 if cut else yb - SLINE & ~1
            if a < x1: self.emit('STEP', c, a, end, yt, None if cut else yb)
            elif a < end: self.black(c, a, end)
            else: end = a
            if slope_: old = w1; self.WB[c] = slope_[1]; self.mix(c, 'step', slope_[0], m, not right); self.WB[c] = old; self.emit('FLOOR', c, win, slope_[1])
            self.SH[c] = t if t < win else None; self.emit('GREEN', c, t, end); self.floor(c, end); self.later.append((CB, c, end | min(7, end - t >> 3))); CB[c] = self.WB[c] = win
            if win == w0: self.CT[self.b][c] = w0
    def higher(self, cols, top):
        """Our ceiling ends, a higher one follows"""
        CT = self.CT[self.b]
        for c in cols:
            w0, w1 = self.WT[c], self.WB[c]; y = max(w0, min(top[0][c][0], w1))
            if y == w0: continue
            t = y - 1 & ~7; self.st['higher'] += 1; self.black(c, t, y)
            if y == w1: t = w1
            if t > w0:
                self.black(c, CT[c], t); CT[c] = max(CT[c], t) if t < w1 else t; self.WT[c] = t      # (something nearer covers the rows below the window)
                if t == w1: self.CB[self.b][c] = w1                       # it hides everything
    def drop(self, cols, bot):
        """Our floor ends, a lower one follows: black line at the brink, then our floor"""
        ys, m, _ = bot; CB = self.CB[self.b]; self.bottoms(cols, bot, 'brink'); n = self.rows('brink', m)[0] if m else SLINE
        for c in cols:
            w0, w1 = self.WT[c], self.WB[c]; y = ys[c][0] if m else ys[c][0] & ~1; self.st['brinks'] += 1
            if y > w1 and (ys[c][1] or not m or y - n >= w1): continue    # not in this window
            end = max(w0, min(ceil8(y), w1)); first = max(w0, min(end, max(128, y - (n >> 1) + 4 & ~7)))
            if not m and w0 < y <= w1: self.emit('BRINK', c, y - SLINE, max(y, end))
            if first < end: self.emit('GREEN', c, first, end)
            self.floor(c, end); self.later.append((CB, c, end | end - first >> 3)); CB[c] = self.WB[c] = end
            first = min(first, end if self.SH[c] is None else self.SH[c]); self.SH[c] = first if first < end else None
            if end == w0: self.CT[self.b][c] = w0
    # ------------------------------------------------------------ draw
    def texel(self, data, k, vh, y, ident, y0):
        j = (y - 128) >> 1 if y >= 128 else (127 - y) >> 1; row = vh + ROWS[k][j] if y >= 128 else vh - 1 - ROWS[k][j]
        if ident is None: assert row >= 0; return int(data[row][y & 1])
        if self.texmem:                                                   # the Z80 reads on in memory; only the low byte of the start address is computed
            a = self.texmem[1](ident); r0 = vh + ROWS[k][(y0 - 128) >> 1] if y0 >= 128 else vh - 1 - ROWS[k][(127 - y0) >> 1]
            return self.texmem[0][(a & 0xFF00 | a + 2 * r0 & 255) + 2 * (row - r0) + (y & 1) & 0xFFFF]
        return int(data[max(0, min(len(data) - 1, row))][y & 1])
    def draw(self):
        fb, at = self.fb[self.b], self.at[self.b]; green = lambda q: FLOORC if q < 20 else 0x40 | FLOORC
        def tail(c, y, codes, t):
            for i, k in enumerate(codes): fb[y - 64 + i, c] = {'t': t, 'b': 0, 'c': FLOORP[0]}[k]
        for op, c, y0, y1, *a in reversed(self.cmds):
            if op == 'FLAT':
                pair, rim, codes = a
                for y in range(y0, y1): fb[y - 64, c] = pair[y & 1]
                fb[y0 - 64, c] = rim                                      # the light on its upper edge
                tail(c, y1, codes, pair[0])
            elif op == 'TEX':
                data, k, vh, ident, codes, rim = a
                for y in range(y0, y1): fb[y - 64, c] = self.texel(data, k, vh, y, ident, y0)
                if rim: fb[y0 - 64, c] = 0xFF
                tail(c, y1, codes, self.texel(data, k, vh, y1, ident, y0) if codes[:1] == 't' else 0)
            elif op == 'SPR':
                e1, data, k, vh = a
                for y in range(y0, y1): fb[y - 64, c] = self.texel(data, k, vh, y, None, y0)
                fb[y1 - 64:e1 - 64, c] = 0
            elif op == 'BLACK': fb[y0 - 64:y1 - 64, c] = 0
            elif op == 'ANDCOL': fb[y0 - 64:y1 - 64, c] &= a[0]
            elif op == 'WEDGE':
                g, d, right, inv = a; n, sh = slope(d)
                for y in range(y0, y1): fb[y - 64, c] &= WEDGE[n, right][y - g >> sh] ^ inv
            elif op == 'MIX':
                g, kind, n, right, sh, border = a; T = TABLES[kind, n, right]
                for y in range(y0, y1):
                    i = y - g >> sh; k, o = T[i] if i < len(T) else PAD[kind]
                    if border: fb[y - 64, c] = fb[y - 64, c] & k if y < border else o & FLOORP[y & 1]
                    else: fb[y - 64, c] = fb[y - 64, c] & k | (o & FLOORP[y & 1] if kind == 'brink' else o)
            elif op == 'STEP':                                            # yt: row of the bright edge, yb: first row of the floor in front of it
                yt, yb = a; line = 999 if yb is None else yb - SLINE
                for y in range(y0, y1): fb[y - 64, c] = (0 if yt is not None and y < yt else 0xFF if y == yt else STRIPE) if y < line else 0 if y < line + SLINE else FLOORP[y & 1]
            elif op == 'GREEN':
                for q in range(y0 >> 3, y1 >> 3): at[q - 8, c] = green(q)
            elif op == 'BRINK':
                for y in range(y0, y1): fb[y - 64, c] = 0 if y < y0 + SLINE else FLOORP[y & 1]
            elif op == 'FLOOR':
                assert y0 >= 128, (self.n, c, y0, y1)
                for y in range(y0, y1): fb[y - 64, c] = FLOORP[y & 1]
                for q in range(y0 >> 3, y1 >> 3): at[q - 8, c] = green(q)
            elif op == 'ATTR': at[y0 - 8:y1 - 8, c] = a[0]
        return fb.copy(), at.copy()
PAL = [(0,0,0),(0,0,205),(205,0,0),(205,0,205),(0,205,0),(0,205,205),(205,205,0),(205,205,205)]
def to_img(fb, at, scale=2):
    from PIL import Image
    bits = np.unpackbits(fb, axis=1).astype(bool); a = np.repeat(np.repeat(at, 8, 0), 8, 1); pal = np.array(PAL)
    pal = np.stack([pal, np.where(pal, 255, 0)]); br = (a >> 6) & 1
    im = Image.fromarray(np.where(bits[..., None], pal[br, a & 7], pal[br, a >> 3 & 7]).astype(np.uint8))
    return im.resize((im.width * scale, im.height * scale), Image.NEAREST) if scale != 1 else im
