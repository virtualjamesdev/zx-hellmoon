"""The complete Z80 engine against the reference renderer: geometry + draw phase, every byte of both screens and what is known about each column.
usage: geotest.py SEED FRAMES [weapon] [things] [game] | geotest.py path [weapon] [things]
game: the level of the game with moving doors, otherwise the test level"""
import sys, os, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE + '/../zxprof')
from zxprof import ZX128
from selftest import *; from banks import *; from ref import Thing, LOW, HIDE
import content, sky; pics = content.pictures(); CROWD = int(os.environ.get('CROWD', 9))
GAPS = [(0x5E00, 0x70C0), (0xDB00, 0xF440)]                            # (a rare texture column reads a few rows too far: zeros follow)
w16 = lambda q: bytes([q & 255, q >> 8 & 255])
HOLES4 = ((0xE780, 0xE800), (0xEBA0, 0xEC00), (0xED2B, 0xED40), (0xEE2B, 0xEE40), (0xEEC0, 0xEF00), (0xEF2B, 0xEF40), (0xEFC0, 0xF040), (0xF0C0, 0xF100), (0xF1E8, 0xF200))      # bank 4: code between the tables
def rowadr(y, c, buf): return row_hi(y) << 8 | row_lo(y) | c | (0x8000 if buf else 0)
def load(v, s, names, ink, E, poses_=None, pics=(), extra=()):
    """Assemble all parts, fill the banks -> machine, symbols.  extra: data for bank 3, their addresses are y['EXTRA']"""
    for x in s:
        for w in [w for P in x.pillars for w in P] + x.walls: w.texno = names.index(w.tex)
    m = ZX128(); main, y = assemble('main', 'HANDLERS', 'main.asm'); lines, q = assemble('lines', 'LINES', 'lines.asm', {k: y[k] for k in ('COLC', 'TRET', 'LST', 'RIM')}, limit=EDGES); y.update({k: a for k, a in q.items() if k not in y}); gap, q = assemble('gap', 'GAPC', 'gap.asm', limit=0x10000); y.update({k: a for k, a in q.items() if k not in y}); H = {k: q for k, q in y.items() if k.startswith(('H_', 'SW', 'ATTRE', 'MO1', 'MF1', 'MW', 'DUMMY'))}
    b0 = bank0(y); b6, end = bank6(v, s); b4, pool, adr = bank4(names, [ink[t] for t in names], E, GAPS, y); org = {'main': (y['HANDLERS'], len(main))}
    H['SBASE'] = 368 + FMAX & 255; H['EXPU0'] = EXPU0; H['DARK'] = E.dark; H['LOWROOM'] = LOW; H['REAL'] = REAL; H['HIDE'] = HIDE; H['NEARSB'] = 367 + FMAX - (NEARLOG >> 2) & 255
    for n, (b, name, src, top) in {'WALLC': (b0, 'walls', 'walls.asm', 0xFFFF), 'WALKC': (b6, 'walk', 'walk.asm', 0xFFFF), 'TEXC': (b4, 'columns', 'columns.asm', 0xFFFF)}.items():
        code, q = assemble(name, n, src, H | {'HEND': y['HEND']}, top, {'TEXC': 'HEND', 'WALLC': 'MIXB'}.get(n))
        if n == 'WALLC':                                                  # GE_xxxx: end of a piece at xxxx, in a gap between the tables
            low = q['MIXB']
            for k, e_ in q.items():
                if k[:3] == 'GE_': a = int(k[3:], 16); b.put(a, code[a - low:e_ - low]); org['walls ' + k[3:].lower()] = (a, e_ - a)
            code = code[q[n] - low:q['WEND'] - low]; assert q['WEND'] <= 0xF500, hex(q['WEND'])
        if n == 'TEXC':                                                   # some pieces of it lie in the gaps between the tables and in bank 2
            for a, z in HOLES4: b.put(a, code[a - y['HEND']:z - y['HEND']])
            code2 = code[:q['C2END'] - y['HEND']]; org['columns2'] = (y['HEND'], q['C2END'] - y['HEND']); assert q['C2END'] <= y['WPAGE'] * 256; code3 = code[q['SCB4'] - y['HEND']:q['SCB4E'] - y['HEND']]; code = code[q[n] - y['HEND']:q['CEND'] - y['HEND']]
        b.put(q[n], code); org[name] = (q[n], len(code))
        for a, d in b.late: assert not b.m[a & 0x3FFF], hex(a); b.m[a & 0x3FFF] = d
        y.update({k: a for k, a in q.items() if k not in y}); H.update({k: q[k] for k in ('WALLIN', 'WALLDG', 'TFIX', 'SPRITE', 'OBSEC', 'OBFIRST', 'OBNEXT') if k in q})
    b1 = Bank(1); code, q = assemble('game', 'GAMEC', 'game.asm', H, 0xFFFF); b1.put(q['GAMEC'], code); org['game'] = (q['GAMEC'], len(code)); y.update({k: a for k, a in q.items() if k not in y})
    if poses_: b1.put(q['PATH'], b''.join(w16(x) + w16(yy) + bytes([a, e & 255, sec]) for x, yy, a, e, sec in poses_) + b'\xff' * 7)
    for b in (b0, b1, b4, b6): b.put(0xFFFF, [0x50 | b.n]); m.bank(b.n)[:] = np.frombuffer(bytes(b.m), np.uint8)
    m.write(SCALERS, scalers()); m.write(FLATSC, flat_scaler()); m.write(y['LINES'], lines); m.write(EDGES, EDGE[0]); m.write(y['MASKS'], EDGE[1]); org['lines'] = (y['LINES'], len(lines)); assert y['STEPTX'] == EDGE[3] and y['STEPLEN'] == EDGE[4] and y['SHADEP'] == PAIRS >> 8 and all(y[k] >> 8 == y['H_L40'] >> 8 for k in y if k[:3] == 'H_L') and y['MO8'] >> 8 == y['MO1'] >> 8 and all(y[k] >> 8 == y['MF1'] >> 8 for k in ('MK1', 'MK2', 'MW1', 'MW2'))
    assert y['HEND'] <= y['WPAGE'] * 256 and y['TEND'] <= y['VARS'], (hex(y['HEND']), hex(y['TEND'])); m.write(y['HANDLERS'], main); m.write(y['HEND'], code2); code, q = assemble('sound', 'SOUND', 'sound.asm', limit=0xBB00); m.write(q['SOUND'], code); y['SNDBK'] = q['SNDBK']; org['sound'] = (q['SOUND'], len(code)); assert y['SCB4'] >= q['SOUND'] + len(code) and y['SCB4E'] <= 0xBB00; m.write(y['SCB4'], code3); m.write(0xBE00, b'\xBF' * 257); m.regs.i = 0xBE; m.regs.im = 2; m.regs.iff = 1
    b3, y['EXTRA'], end = bank3(pics, b0, extra); org['bank 3'] = (0xC000, end - 0xC000); code, q = assemble('copy', 'COPYC', 'copy.asm', H, 0xFFFF); b3.put(q['COPYC'], code); b3.put(0xFFFF, [0x53]); m.bank(3)[:] = np.frombuffer(bytes(b3.m), np.uint8); org['copy'] = (q['COPYC'], len(code))
    for a, d in sky.columns()[0].items(): b = m.bank(6)[a & 0x3FFF:(a & 0x3FFF) + 32]; assert not b.any(), hex(a); b[:] = np.frombuffer(d, np.uint8)      # the pictures of the moon
    assert not m.bank(6)[sky.BLANK & 0x3FFF:(sky.BLANK & 0x3FFF) + 32].any()
    put_heights(s, m, y); m.write(y['SECOBJ'], bytes(32)); m.bank(0)[:] = np.frombuffer(bytes(b0.m), np.uint8); m.port7ffd = 0x57
    for a, d in pool.mem.items(): m.write(a, d)
    sky.include(BUILD); code, q = assemble('sky', 'SKYC', 'sky.asm', {'SKYC2': y['GAPC'] + len(gap)}, 0xFFFF); n = q['SKYEND'] - q['SKYC']; org['sky'] = (q['SKYC'], n); org['sky2'] = (q['SKYC2'], q['SKYEND2'] - q['SKYC2']); assert q['SKYEND'] <= TOPS, f"sky: {q['SKYEND'] - TOPS}"
    wrong = [(k, hex(q[k])) for k, n_ in dict(MOON0=148, MOON1=149, MOONX=59, SPARKX=128, SPARKT=32, SKB=128).items() if q[k] >> 8 != q[k] + n_ - 1 >> 8]; assert not wrong, f'sky: tables that cross a page: {wrong}'
    m.write(q['SKYC'], code[:n]); m.write(q['SKYC2'], code[q['SKYC2'] - q['SKYC']:]); y.update({k: a for k, a in q.items() if k not in y})
    m.write(y['GAPC'], gap); org['gap'] = (y['GAPC'], len(gap)); m.write(TOPS, TOPCODE); org['tops'] = (TOPS, len(TOPCODE))
    m.write(0xFFFF, bytes([0x57]));  E.expt = list(b4.m[0x2400:0x3000]); E.wpage = y['WPAGE'] * 256; mem = bytearray(65536)
    for a, d in pool.mem.items(): mem[a:a + len(d)] = d
    mem[0xFFFF] = 0x57; E.texmem = (mem, lambda i: adr[i]); return m, y, pool, org
def sync(E, m, y):
    """Copy the reference's screens and per-column state into the machine"""
    for b, bank in ((0, 5), (1, 7)):
        M = m.bank(bank); M[0x1800:0x1A00] = E.at[b].reshape(-1)
        for r_ in range(128): a = rowadr(r_ + 64, 0, 0) & 0x3FFF; M[a:a + 32] = E.fb[b][r_]
        w = E.wpage + 256 * b; m.write(w, bytes(E.CT[b]) + bytes(E.CB[b])); m.write(w + 0x60, b'\x80' * 32)
    E.cache = q = SP.Cache(); M = m.bank(0); M[0x3B80:0x3BC0] = q.tag + q.pos + q.end + q.used; M[0x3BE0:0x3BE2] = q.head, q.next; M[y['FCNT'] + 1 & 0x3FFF] = E.n & 255      # both picture caches are empty
def compare(E, m, b):
    M = m.bank(7 if b else 5); fb = np.array([M[(a := rowadr(q + 64, 0, 0) & 0x3FFF):a + 32] for q in range(128)]); at = M[0x1800:0x1A00].reshape(16, 32); w = np.array(list(m.read(E.wpage + 256 * b, 64)))
    ink = np.array([E.fb[b][q * 8:q * 8 + 8].any(0) for q in range(16)]); return np.argwhere(fb != E.fb[b]), np.argwhere((at != E.at[b]) & ink), np.argwhere((w.reshape(2, 32) != np.array([E.CT[b], E.CB[b]]))[:, 2:30]) + (0, 2), fb
def decode(m, y, a):
    """Display list -> readable commands, in the order of execution"""
    name = {q: k for k, q in y.items() if k.startswith('H_')} | {q: f'H_TOP{n}' + 'LR'[r_] for (n, r_), q in TOPAT.items()}; w = lambda: (m.read(a, 2)[0] | m.read(a, 2)[1] << 8); out = []
    row = lambda p: ((p >> 8 & 0x18) << 3 | (p >> 8 & 7) | (p >> 2 & 0x38)) + 64
    while len(out) < 2000:
        h = w(); a += 2; k = name.get(h, hex(h)); n = {'H_BLK': 2, **dict.fromkeys(('H_WU1', 'H_WU2', 'H_WU4', 'H_WD1', 'H_WD2', 'H_WD4'), 3), 'H_ANDC': 2, **{q: 1 for q in name.values() if q[:5] == 'H_TOP'}, 'H_FLR': 2, 'H_ATTR': 3, 'H_SET': 2, 'H_MAX': 2, 'H_THG': 2, 'H_SETH': 2, 'H_GRN': 2, 'H_BRK': 2, 'H_RIM': 1, 'H_RIM2': 2, 'H_MIX': 4}.get(k, 1 if 'BLK' in k else 4 if k[:3] in ('H_C', 'H_L') else 0); p = []
        for _ in range(n): p.append(w()); a += 2
        if k == 'H_WEDG': out.append((k,)); continue
        if k[:3] in ('H_C', 'H_L'): out.append((k, 'exit', hex(p[0]), 'tex', hex(p[1]), 'entry', hex(p[2]), 'row', row(p[3]), 'col', p[3] & 31))
        elif k in ('H_ATTR', 'H_GRN'): out.append((k, 'cell', (p[0] & 0x3FF) >> 5, 'col', p[0] & 31, *((hex(p[1] >> 8), 'n', (y['ATTRE'] + 1 - p[2]) // 2) if k == 'H_ATTR' else ('n', p[1] >> 8))))
        elif k == 'H_SETH': out.append((k, 'CB', p[1] >> 8, 'col', p[0] & 31))
        elif k in ('H_SET', 'H_MAX', 'H_THG'): out.append((k, 'CB' if p[0] & 32 else 'CT', p[1] & 255, 'col', p[0] & 31))
        elif k[:3] == 'H_W': out.append((k, 'row', row(p[0]), 'col', p[0] & 31, 'mask', hex(p[1]), 'cells', p[2] >> 8))
        elif k == 'H_MIX': out.append((k, 'entry', hex(p[0]), 'cells', (p[1] >> 8) + 1, 'table', hex(p[3]), 'row', row(p[2]), 'col', p[2] & 31))
        elif k == 'H_BRK': out.append((k, 'line', hex(p[0]), 'row', row(p[1]), 'col', p[1] & 31))
        elif k[:5] == 'H_RIM': out.append((k, hex(p[0] & 255)))
        else: out.append((k, 'row', row(p[0]) if p else '', 'col', p[0] & 31 if p else '', *map(hex, p[1:])))
        if k == 'H_END' or n == 0: return out
def poses(s, args):
    if args[0] == 'path':
        for x, yy, a in path(WAY): x, yy, a = int(x * 16) * 2 + 1, int(yy * 16) * 2 + 1, int(a / 16) & 255; yield x, yy, a, locate(s, x / 32, yy / 32)
    else:
        for x, yy, a, sec in walk(s, int(args[1]), int(args[0]), **s[0].walk): yield int(x * 32), int(yy * 32), a, sec
def scene(game=False):
    """-> vertices, sectors, texture names, textures, inks, pictures"""
    if not game: v, s = build(TEST, TEST_PILLARS); s[0].walk = {}; names = list(art0.TEX)[:5]; return v, s, names, {k: q if i < 2 else np.tile(q.mean(0), (len(q), 1)) for i, k in enumerate(names) for q in [art0.TEX['tech' if k == 'comp' else k]]}, art0.INK, pics
    import content as C
    v, s = C.level(); q = [p for x in s for p in x.poly]; s[0].walk = dict(box=(min(p[0] for p in q), min(p[1] for p in q), max(p[0] for p in q), max(p[1] for p in q)), start=(C.START[0] + 1 / 32, C.START[1] + 1 / 32))
    return v, s, C.NAMES, {k: C.TEX[k] for k in C.NAMES}, C.INK, C.pictures()
def move_doors(s, R, px, py):
    """Doors open and close at random, but like in the game those near the player are open"""
    for x, y in zip([x for x in s if x.door][::2], [x for x in s if x.door][1::2]):      # (seen from both sides)
        if all(abs((x.poly[0][k] + x.poly[1][k]) / 2 - q / 32) < 6 for k, q in ((0, px), (1, py))): x.goal = x.ceil = x.top
        else:
            if R.random() < .03 or not hasattr(x, 'goal'): x.goal = R.choice((x.low, x.top, x.top, R.randrange(x.low, x.top + 1)))
            x.ceil += max(-2, min(2, x.goal - x.ceil))
        y.ceil = x.ceil
def put_heights(s, m, y): m.write(y['SECFL'], bytes([lo(x.floor) for x in s])); m.write(y['SECFL'] + 64, bytes([lo(x.ceil) for x in s]))
def setup(weapon=False, poses_=None, game=False):
    v, s, names, tex, ink, pics = scene(game); bot = [192 - 8 * (0, 0, 2, 3, 4, 4, 3, 2)[c - 10] if 10 <= c < 18 else 192 for c in range(32)] if weapon else None
    E = Engine(v, s, tex, ink, bottom=bot); E.pictures = pics; m, y, pool, org = load(v, s, names, ink, E, poses_ and poses_(s), pics); sync(E, m, y)
    m.write(y['VBT'], bytes([E.VB[c] if 2 <= c < 30 else 1 for c in range(32)])); m.write(y['VX1'], bytes([16, 240])); return s, E, m, y, org
def by_sector(s, L):
    out = {}
    for t in L: out.setdefault(locate(s, t.x / 16, t.y / 16), []).append(t)
    return {k: q for k, q in out.items() if k >= 0}
def put_things(E, m, y):
    a = y['THINGS'] + 8; so = bytearray(32); E.where = {}
    for sec, L in E.things.items():
        so[sec] = a & 255
        for t, nxt in zip(L, L[1:] + [None]): m.write(a, w16(t.x) + w16(t.y) + bytes([sec, t.num << 4, t.ink | (64 if t.alive else 0), a + 8 & 255 if nxt else 0])); E.where[t] = a & 255; m.write(y['CELLS'] + (a & 255) // 4, bytes([t.x >> 4, t.y >> 4])); a += 8
    m.write(y['SECOBJ'], bytes(so)); m.write(y['TARGET'], b'\0')
def crowd(s, seed, pics, n=CROWD):
    """Random things that stay clear of the walls"""
    R = random.Random(seed); L = []; box = s[0].walk.get('box', (10, 36, 124, 76))
    while len(L) < n:
        x, yy = R.uniform(box[0], box[2]), R.uniform(box[1], box[3])
        if all(locate(s, x + p, yy + q) >= 0 for p, q in ((2, 0), (-2, 0), (0, 2), (0, -2))): k = R.randrange(len(pics)); L.append(Thing(int(x * 16), int(yy * 16), pics[k], R.randrange(1, 8), k))
    return L
def place(m, y, x, yy, a, e, sec, b, fine=True):
    """What the main program does before the geometry phase"""
    m.write(y['LOD'], b'\x50' if fine else b'\x00'); m.write(y['PX'], w16(x) + w16(yy) + bytes([a, e & 255, sec, b])); m.write(y['LISTTOP'] - 2, w16(y['H_END'])); m.write(y['LISTT'], w16(y['LISTTOP'] - 2)); m.regs.sp = 0xBFBE
class Eye:
    """Eye level: follows the floor with a delay, and now and then it is low for a while, like the view of a player who has fallen (4 above the floor)"""
    def __init__(self, vary=True): self.e = 11; self.R = random.Random(1); self.up = 11; self.vary = vary
    def __call__(self, x):
        if self.vary and self.R.random() < .03: self.up = self.R.choice((11, 11, 4, 4, 5, 6, 8, 14))
        self.e = min(max(self.e + max(-3, min(3, x.floor + self.up - self.e)), x.floor + 4), max(x.ceil - 2, x.floor + 4)); return self.e
if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a not in ('weapon', 'things', 'game')]; crew = 'things' in sys.argv; game = 'game' in sys.argv; s, E, m, y, org = setup('weapon' in sys.argv, game=game); print({k: (hex(a), n, hex(a + n)) for k, (a, n) in org.items()})
    eye = Eye(); bad = 0; G, D = [], []; R = np.random.default_rng(1); size = guard = 0; t0 = time.time(); L = []; shown = 0; RD = random.Random(7); cost = {}
    for x, yy, a, sec in poses(s, args):
        sec = max(sec, 0); e = eye(s[sec]); m.frame_t = int(R.integers(70908))
        if game: move_doors(s, RD, x, yy); put_heights(s, m, y)
        if crew:
            if len(G) % 40 == 0: L = crowd(s, len(G), E.pictures)
            E.things = by_sector(s, L); put_things(E, m, y)
        E.fine = crew is False and args[0] == 'path' or RD.random() < .75; E.frame(x, yy, a, e, sec); b = E.b; shown += E.st['thcols']; place(m, y, x, yy, a, e, sec, b, E.fine); err = ''; lp = y['LISTTOP']
        try: g = m.call(y['GEO'], 400000); lp = m.read(y['LISTP'], 2); lp = lp[0] | lp[1] << 8; d_ = m.call(y['DRAWF'], 400000); G.append(g); D.append(d_); cost.setdefault(s[sec].name, []).append(g + d_); size = max(size, y['LISTTOP'] - lp)
        except Exception as ex: err = repr(ex)[:300]
        if not err and y['LISTTOP'] - lp >= y['LISTTOP'] - y['LISTMIN']: guard += 1; sync(E, m, y); continue      # list guard: far walls left out on purpose
        d, da, dw, fb = compare(E, m, b)
        if crew and not err:
            tg = m.read(y['TARGET'], 1)[0]; vis = {t for t, q in E.where.items() if m.read(y['THINGS'] + q + 6, 1)[0] & 128}
            if tg != (E.where[E.target] if E.target else 0) or vis != E.seen: err = f"target {tg}, want {E.target and E.where[E.target]}; seen {len(vis)}, want {len(E.seen)}"
        if err or len(d) or len(da) or len(dw):
            bad += 1
            if bad <= int(os.environ.get('SHOW', 3)):
                print(f"frame {E.n} pose {(x, yy, a, e, sec)} buffer {b}: bytes differ {len(d)} {[(int(r_) + 64, int(c)) for r_, c in d[:5]]}, attributes {len(da)} {da[:5].tolist()}, CT/CB {len(dw)} {[('CT' if k == 0 else 'CB', int(c), int(m.read(E.wpage + 256 * b + 32 * k + c, 1)[0]), (E.CT, E.CB)[k][b][c]) for k, c in dw[:4]]} {err}")
                if len(d) or len(dw) or len(da):
                    c_ = (d[0] if len(d) else da[0] if len(da) else dw[0])[1]; M = m.bank(7 if b else 5)
                    if len(d): r_ = d[0][0]; print('  want', hex(E.fb[b][r_, c_]), 'got', hex(fb[r_, c_]))
                    elif len(da): r_ = da[0][0]; print(f'  attribute row {r_ * 8 + 64} column {c_}: want', hex(E.at[b][r_, c_]), 'got', hex(M[0x1800 + 32 * r_ + c_]))
                    short = lambda q: [v for v in q if not isinstance(v, np.ndarray)]
                    print('  ref:', *[short((q[0], *q[2:])) for q in reversed(E.cmds) if q[1] == c_], sep='\n     '); print('  z80:', *([q for q in decode(m, y, lp) if 'col' in q and q[q.index('col') + 1] == c_] if not err else ()), sep='\n     ')
            if err: break
            sync(E, m, y)
    n = max(1, len(D)); print(f"{len(D)} frames, {bad} mismatches, {guard} with a full list; geometry avg {sum(G) // max(1, len(G))} max {max(G + [0])}, draw avg {sum(D) // n} max {max(D + [0])}, both avg {(sum(G) + sum(D)) // n} max {max([p + q for p, q in zip(G, D)] + [0])}; list max {size}; thing columns {shown / n:.1f}; {time.time() - t0:.0f}s")
    if game: print('cost by room (frames, average, 90%):', {k: (len(q), sum(q) // len(q), sorted(q)[len(q) * 9 // 10]) for k, q in cost.items()})
    sys.exit(bad > 0)
