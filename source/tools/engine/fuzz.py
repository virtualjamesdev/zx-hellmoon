"""Endurance test of the finished game: random keys, sudden deaths, wins and restarts.  Usage: fuzz.py SEED SECONDS
After every picture: the stack is balanced, the player and all creatures stand on solid ground in the sector they are listed in, every thing
is in exactly one list, the display list has kept its distance from the slots below it, constant memory is untouched.
Every 7th picture is drawn a second time from scratch, into a buffer full of rubbish: it has to look like the one that was only updated."""
import random
import ctypes as ct
from hellmoon import *
from zxprof import _State
KEYS = 'qaopzx'; ARMS = ['1', '2', '3', '4', '5', '6', 'enter']; DEATHS = float(os.environ.get('DEATHS', .12))              # part of the jumps that kill instead
class State:
    """Everything the machine consists of"""
    def __init__(self, m): self.regs = ct.string_at(ct.byref(m._s), _State.ports.offset); self.mem = m._mem[:8 * 16384].copy(); self.port = m.port7ffd
    def restore(self, m): m._mem[:8 * 16384] = self.mem; m.port7ffd = self.port; ct.memmove(ct.byref(m._s), self.regs, _State.ports.offset)
class Fuzz:
    def __init__(self, seed):
        self.s, self.m, self.y, self.org = machine(); self.diag = C.diagonals(self.s); self.R = random.Random(seed); m, y = self.m, self.y; m.run_until([y['MAINLP']], 2_000_000); self.sp = m.regs.sp; self.n = 0; self.seen = set(); self.bad = []; self.low = y['LISTTOP']; self.deaths = self.wins = self.redrawn = self.changing = 0
        self.start = self.things(); self.const = self.constants(); self.wounds = 0; self.life = 100; self.held = self.fresh = 0; self.cols = range(16 - VIEW // 2, 16 + VIEW // 2)
    def L(self, name, n=1): a = self.y['L_' + name] & 0x3FFF; return home(self.m, 1)[a:a + n].tolist()
    def poke(self, name, *v): a = self.y['L_' + name] & 0x3FFF; home(self.m, 1)[a:a + len(v)] = v
    def things(self): m, y = self.m, self.y; return bytes(m.read(y['THINGS'], 256)) + bytes(home(m, 1)[C.STATE & 0x3FFF:][:256]) + m.read(y['SECOBJ'], 32) + m.read(y['SECFL'], 32) + m.read(y['SECFL'] + 64, 32)
    def constants(self):
        """Memory that never changes: scalers, masks, textures, pictures, map, tables (the pieces of code between them change themselves)"""
        m, y = self.m, self.y; code = {0: [q for k, q in self.org.items() if k[:5] == 'walls'], 4: [(a, z - a) for a, z in HOLES4], 3: [self.org['copy']], 7: [self.org[k] for k in ('gap', 'tops', 'sky', 'sky2')]}
        def bank(b, a=0xC000, e=0xFFFF):
            d = home(m, b)[a & 0x3FFF:e & 0x3FFF].copy()
            for q, n in code.get(b, ()): d[max(0, q - a):max(0, q - a + n)] = 0
            return bytes(d)
        return dict(scalers=None, masks=m.read(y['MASKS'], 512), tex5=m.read(0x5D00, 0x13C0), tex7=bank(7, 0xDB00, arsenal.BUFFER), gap7=bank(7, y['GAPC']), pictures=bank(3), map6=bank(6, 0xC000, 0xEC00), tables0=bank(0, 0xC000, 0xE800), tables4=bank(4, 0xC000, 0xF200), grid=bank(1, C.GRID), cos=bank(1, C.COS, C.COS + 256), moon=b''.join(bytes(home(m, 6)[a & 0x3FFF:(a & 0x3FFF) + 32]) for a in sky.HOLES))
    def fail(self, *a): self.bad.append((self.n,) + a)
    def check(self):
        m, y, s = self.m, self.y, self.s; self.n += 1
        if m.regs.sp != self.sp: self.fail('stack', hex(m.regs.sp))
        grid = home(m, 1)[C.GRID & 0x3FFF:]; T = m.read(y['THINGS'], 256); S = home(m, 1)[C.STATE & 0x3FFF:][:256]; cell = lambda x, q: int(grid[int(grid[q * 128 + x])]) if grid[q * 128 + x] < 255 else 255; P = m.read(y['PX'], 7); px, py = (P[0] | P[1] << 8) >> 5, (P[2] | P[3] << 8) >> 5
        X, Y = P[0] | P[1] << 8, P[2] | P[3] << 8; here = cell(px, py)
        for a, sg, k, b in self.diag:
            if here == a and X + sg * Y >= 32 * k: here = b
            if X + sg * Y == 32 * k and a in (here, P[6]): self.fail('on a line', X, Y)
        if here != P[6]: self.fail('player', px, py, here, P[6])
        h = self.L('HEALTH')[0]; self.wounds += h < self.life; self.life = h      # (somebody has hit him)
        if not 0 < h <= 100 and not self.L('DEADT')[0] and self.L('HEALTH')[0]: self.fail('health', self.L('HEALTH'))
        if max(self.L('AMMO', 5)) > 199 or self.L('AMMO')[0]: self.fail('ammunition', self.L('AMMO', 5))
        if self.L('WEAP')[0] > 5 or not self.L('OWNED')[0] >> self.L('WEAP')[0] & 1 or self.L('WOFF')[0] > 7: self.fail('weapon', self.L('WEAP'), self.L('OWNED'), self.L('WOFF'))
        where = {}
        for i in range(len(s)):
            a = m.read(y['SECOBJ'] + i, 1)[0]; k = 0
            while a:
                if a & 7 or a in where or T[a + 4] != i: self.fail('list of', s[i].name, a, where.get(a)); break
                where[a] = i; a = T[a + 7]; k += 1
        for a in range(8, 256, 8):
            if (S[a] != 0) != (a in where): self.fail('thing', a, int(S[a]), where.get(a))
            if S[a]:
                x, q = (T[a] | T[a + 1] << 8) >> 4, (T[a + 2] | T[a + 3] << 8) >> 4
                if cell(x, q) != T[a + 4] or (x, q) != (S[a + 4], S[a + 5]): self.fail('stands in', a, x, q, cell(x, q), T[a + 4], int(S[a + 4]), int(S[a + 5]))
                if (x, q) != tuple(m.read(y['CELLS'] + a // 4, 2)): self.fail('cell for the renderer', a, x, q)
        F = m.read(y['SECFL'], 128); i8 = lambda v: v - 256 if v > 127 else v
        for i, x in enumerate(s):
            if i8(F[i]) != x.floor or (not x.low <= i8(F[64 + i]) <= x.top if x.door else i8(F[64 + i]) != x.ceil): self.fail('heights', x.name, F[i], F[64 + i])
        self.seen.add(P[6])
    def view(self, bank):
        """What can be seen: pixels, and the colours of the cells that have any"""
        M = self.m.bank(bank); rows = [rowadr(q + 64, 0, 0) & 0x3FFF for q in range(128)]; fb = np.array([M[a:a + 32] for a in rows]); ink = np.array([fb[q * 8:q * 8 + 8].any(0) for q in range(16)]); return fb, np.where(ink, M[0x1800:0x1A00].reshape(16, 32), 0)
    def picture(self, twice):
        m, y = self.m, self.y; m.step(); m.run_until([y['GEO']], 3_000_000)
        if twice: m.bank(7)[(y['SKB'] & 0x3FFF) + 64 * (m.read(y['BUF'], 1)[0] != 0)] = 0xFF; before = State(m)      # (sparks are drawn again only now and then: here they must be)
        m.run_until([y['ML1']], 3_000_000); self.low = min(self.low, (q := m.read(y['LISTP'], 2))[0] | q[1] << 8); m.run_until([y['DRAWF']], 3_000_000); m.run_until([y['MAINLP']], 3_000_000)
        if not twice: return
        after = State(m); b = before.mem[2 * 16384 + (y['BUF'] & 0x3FFF)]; bank = 7 if b else 5; want = self.view(bank); before.restore(m); w = y['WPAGE'] * 256 + 256 * int(b); shown = list(m.read(y['VBT'], 32)); M = m.bank(bank)     # (the weapon covers the rest of its columns)
        m.write(w, b'\x40' * 32 + bytes(shown)); m.write(w + 0x60, b'\x80' * 32); m.write(y['SKYR'], b'\1')
        for c in self.cols:
            for r in range(64, shown[c]): M[rowadr(r, c, 0) & 0x3FFF] = self.R.randrange(256)
            for r in range(0, (shown[c] - 64) // 8): M[0x1800 + r * 32 + c] = self.R.randrange(1, 8)
        m.run_until([y['MAINLP']], 6_000_000); got = self.view(bank); self.redrawn += 1
        A = m.read(w, 128)                                                # (columns whose opening stays dark: a sloped edge of the floor can reach into a cell above, whose colour nobody has set)
        for c in self.cols:
            if A[96 + c] == 0x80: want[1][:(A[32 + c] >> 3) - 8, c] = got[1][:(A[32 + c] >> 3) - 8, c]
        S = m.bank(7)[(y['SKB'] & 0x3FFF) + 64 * int(b):][:5]           # (the moon was drawn before a shutter came down in front of it: the next picture draws it again)
        if S[4] == 255 and S[3] != 255:
            for c in range(S[3] >> 1, (S[3] >> 1) + 5): want[0][:max(0, A[c] - 64), c] = got[0][:max(0, A[c] - 64), c]
        if S[3] != 255 and m.read(y['MJK'], 1)[0] <= 9:                  # (its next picture is being made, or has just become complete: the screen still shows the old one)
            self.changing += 1
            for c in range(S[3] >> 1, min(32, (S[3] >> 1) + 5)):
                for k, n in ((0, 32), (1, 4)): want[k][:n, c] = got[k][:n, c]
        for k, name in ((0, 'pixels'), (1, 'colours')):
            d = np.argwhere(want[k] != got[k])
            if len(d): self.fail('redraw', name, len(d), 'first at', tuple(int(q) for q in d[0]), 'pos', *[hex(q) for q in m.read(y['PX'], 7)])
        after.restore(m)
    def play(self, seconds):
        m, y, R = self.m, self.y, self.R; t0 = m.t; keys = []; nxt = 0; event = m.frame + 700; F = []
        while m.t - t0 < seconds * 3546900 and len(self.bad) < 12:
            if m.frame >= nxt:
                nxt = m.frame + R.choice((3, 8, 20, 45)); keys = [k for k in KEYS if R.random() < (.55 if k == 'q' else .22)] + ['space'] * (R.random() < .4) + [R.choice(ARMS)] * (R.random() < .2); m.set_keys(keys)
            if m.frame >= event:                                           # a jump to another place, now and then the end of the game
                event = m.frame + R.randrange(150, 700); k = R.random()
                if k < DEATHS: self.poke('HEALTH', 0); self.life = 0; self.deaths += 1
                else: self.jump(R)
            t = m.t; self.picture(self.n % 7 == 0); F.append(m.t - t); self.check()
            d = self.L('DEADT')[0]
            if d < self.held:                                              # a new game has begun: is everything as it was at the very beginning?
                self.fresh += 1; a, b = [bytes(v & 127 if i < 256 and i & 7 == 6 else v for i, v in enumerate(q)) for q in (self.things(), self.start)]
                if a != b or self.L('HEALTH')[0] != 100 or self.L('AMMO', 5) != [0, 40, 0, 0, 0] or self.L('SKULLS')[0] or self.L('OWNED')[0] != 3 or self.L('WEAP')[0] != 1: self.fail('new game', [hex(i) for i in range(len(a)) if a[i] != b[i]][:8])
            self.held = d
        return F
    def jump(self, R):
        """Put the player into the middle of any room (not into a door), sometimes with the key or with weapons"""
        s = self.s; i = R.choice([i for i, x in enumerate(s) if not x.door]); x = s[i]
        if x.name == C.EXIT: self.wins += 1
        for _ in range(200):
            xs, ys = [p[0] for p in x.poly], [p[1] for p in x.poly]; cx, cy = R.randrange(min(xs) + 1, max(xs) - 1), R.randrange(min(ys) + 1, max(ys) - 1); g = home(self.m, 1)[C.GRID & 0x3FFF:]
            if all(int(g[(cy + b) * 128 + cx + a]) == i for a in (-1, 0, 1) for b in (-1, 0, 1)): break
        else: return
        a, b = cx * 512 + 256, cy * 512 + 256; self.poke('POSX', a & 255, a >> 8, b & 255, b >> 8); self.poke('FLOORB', x.floor + 128 & 255); self.m.write(self.y['SEC'], bytes([i])); self.m.write(self.y['EYE'], bytes([x.floor + 11 & 255])); self.m.write(self.y['PX'], w16(a >> 4 | 1) + w16(b >> 4 | 1))
        if R.random() < .5: self.poke('SKULLS', 1)
        if R.random() < .5: self.poke('OWNED', self.L('OWNED')[0] | R.randrange(64)); self.poke('AMMO', 0, *[R.randrange(200) if R.random() < .5 else R.randrange(6) for _ in range(4)])
if __name__ == "__main__":
    seed, secs = int(sys.argv[1]), float(sys.argv[2]); f = Fuzz(seed); F = f.play(secs); c = f.constants(); [f.fail('constant memory', k) for k in c if c[k] != f.const[k]]; f.wounds or f.fail('nobody has hurt the player')
    print(f"seed {seed}: {f.n} pictures, {f.redrawn} drawn twice ({f.changing} with a moon that was just changing), {len(f.seen)} of {sum(not x.door for x in f.s)} rooms, {f.deaths} deaths, {f.wounds} wounds, {f.wins} wins, {f.fresh} new games, display list down to {f.low:04X}, {3546900 * len(F) / sum(F):.1f} fps; {len(f.bad)} errors"); [print('  ', *b) for b in f.bad[:12]]
    sys.exit(len(f.bad) > 0)
