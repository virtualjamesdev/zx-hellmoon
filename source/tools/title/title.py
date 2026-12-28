"""The title of HELLMOON: turns the drawings into lists of cells, colours and the course of the light, and builds it with src/title.asm.
title.py show FILE frame ...   pictures of these television frames, as the television shows them"""
import os, sys, re, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, '..', '..')
sys.path[:0] = [os.path.join(ROOT, 'tools', p) for p in ('art/screen', 'engine', 'zxprof')]
import eye, fire, font, scene as show, sparks
from banks import assemble, BUILD
REPORT = os.environ.get('REPORT') or __name__ == '__main__'                # say how much memory and time is left
def say(*a):
    if REPORT: print(*a)
BEAM, BLOCK, LISTS, RAMPS, LTAB, FIFOS, HIST, EMBERQ, FIRES, FIREC, PAINT, NPAINT, EMBERS, GLYPHS = 0x8000, 73, 0xC000, 0x7400, 0x7B00, 0x7D00, 0x7F00, 0x7E80, 0xDB00, 0xA800, 0xB100, 64, 0xB190, 0xFB00
FIREY = show.FLAMES * 2
MODELC = 0x9000; ROUNDS = 957, 922, 903                                   # src/model.asm: rounds of its loop in a television frame: fast bank, slow bank of a 128K or +2, of a +2A or +3
def operand(s, c): return BEAM + BLOCK * s + 3 + (15 - c // 2) * 4 + 1 + (c & 1)
def border(s): return BEAM + BLOCK * s + 70
def att(q): return (q & 7) | (64 if q & 8 else 0)
# ------------------------------------------------------------ channels: name, classes, materials (None: the values are colours), step every n frames, phase
RADIAL = ['sky', 'horn', 'face', 'arm', 'wing', 'edge']
class Channel:
    def __init__(self, name, k, page, every, phase): self.name, self.k, self.page, self.every, self.phase = name, k, page, every, phase; self.cells = [[] for _ in range(k)]
def channels(mat, cls):
    """-> list of channels with their cells: [class][material] -> list of operands"""
    M = show.MATS; R = Channel('R', 32, RAMPS >> 8, 1, 0); WA = Channel('WA', 55, None, 2, 0); WB = Channel('WB', 55, None, 2, 1); MO = Channel('MO', 32, (RAMPS >> 8) + 6, 2, 0); FI = Channel('FI', 17, (RAMPS >> 8) + 6, 2, 1); TX = Channel('TX', 32, None, 2, 0); TX.cells = [[[]] for _ in range(32)]
    R.cells = [[[] for _ in RADIAL] for _ in range(32)]; W = [[[]] for _ in range(55)]; MO.cells = [[[]] for _ in range(32)]; FI.cells = [[[]] for _ in range(17)]
    for s in range(96):
        for c in range(32):
            if mat[s, c] < 0: continue
            n, a = M[mat[s, c]], operand(s, c)
            if n in RADIAL: R.cells[cls[s, c]][RADIAL.index(n)].append(a)
            elif n == 'word': W[s + c][0].append(a)
            elif n == 'moon': MO.cells[show.moonclass(s, c)][0].append(a)
            elif n == 'fire': FI.cells[show.fireclass(s, c)][0].append(a)
        d = abs(s * 2 + 1 - show.MY)                                      # border: thin lines of light, fewer and fewer above and below the moon
        if int(f'{s & 15:04b}'[::-1], 2) < 13 - d * .15: R.cells[int(np.clip(22 + d / 98 * 9, 0, 31))][5].append(border(s))
    for s in range(4):
        for c in range(32): TX.cells[c][0].append(operand(show.TEXT + s, c))                        # every letter has one colour
    WA.cells = WB.cells = W; return [R, WA, WB, MO, FI, TX]
LOOP = 153, 139; REST = 55; MORE = 125                                                 # T of an edge without its cells: with ramp, without; behind the list; even frames have a channel more
END = PAINT + 2 * NPAINT + 4                                              # code behind the last material of a list: POP DE / ADD IY,DE / JP (IX)
def lists(chs):
    """-> memory of the lists, tables of their addresses.  A list: for every material the entry into PAINT and the cells; END, - T that all this takes"""
    mem = bytearray(); lo, hi = [], []; w = lambda v: mem.extend((v & 0xFFFF).to_bytes(2, 'little')); done = {}
    for ch in chs:
        if id(ch.cells) in done: ch.base, ch.cost = done[id(ch.cells)]; continue
        ch.base = len(lo); ch.cost = []
        for groups in ch.cells:
            n = [len(g) for g in groups]; assert max(n) <= NPAINT, (ch.name, n); lo.append(LISTS + len(mem) & 255); hi.append(LISTS + len(mem) >> 8); cost = LOOP[ch.page is None] + sum(17 * i + 25 for i in n) + REST; ch.cost.append(cost)
            for g in groups:
                w(PAINT + 2 * (NPAINT - len(g)))
                for q in g: w(q)
            w(END); w(-cost)
        done[id(ch.cells)] = ch.base, ch.cost
    return mem, lo, hi
def code(chs, budget):
    """The F part of all channels, and what is done for them in the V part"""
    o = [];
    def f(ch):
        n = ch.name; ramp = ch.page is not None
        o.append(f"""        ld a,({n}_CNT)
        or a
        jr z,{n}_NO
        exx
        ld b,a
        exx
        ld ix,{n}_END
        ld hl,({n}_HEAD)
        ld ({n}_NEXT+1),hl
{n}_NEXT: ld hl,0
{n}_SUB: ld a,0
        sub (hl)
        ld b,a
        inc l
        ld a,(hl)
        inc l
        res 5,l
        ld ({n}_NEXT+1),hl
""" + ("        add a,b\n        ld e,a\n" if ramp else "        ld c,a\n") + f"""        ld a,b
        add a,{ch.base}
        ld l,a
        ld h,{LTAB >> 8}
        ld a,(hl)
        inc h
        ld h,(hl)
        ld l,a
        ld sp,hl
""" + (f"        ld d,{ch.page}\n        ld a,(de)\n" if ramp else "        ld a,c\n") + f"""        pop hl
        jp (hl)
{n}_END: exx
        dec b
        exx
        jp nz,{n}_NEXT
        jr {n}_DONE
{n}_NO: ld b,5
        djnz $
{n}_DONE:
""")
    even, odd = [[c for c in chs if c.every == 1 or c.phase == p] for p in (0, 1)]; o.append(f"        ld iy,{budget}\n")
    for c in chs:
        if c.every == 1: f(c)
    o.append(f"        ld a,(NFRAME)\n        rra\n        jp c,CH_ODD\n        ld de,{-MORE}\n        add iy,de\n"); assert len(even) == len(odd) + 1
    for c in even:
        if c.every == 2: f(c)
    o.append("        jp CH_DONE\nCH_ODD:\n")
    for c in odd:
        if c.every == 2: f(c)
    o.append("CH_DONE:\n"); v = ["CHNEXT:\n"] + [f"        call {c.name}_V\n" for c in chs if c.every == 1] + ["        ld a,(NFRAME)\n        rra\n        jr c,CHN1\n"] + [f"        call {c.name}_V\n" for c in even if c.every == 2] + ["        ret\nCHN1:\n"] + [f"        call {c.name}_V\n" for c in odd if c.every == 2] + ["        ret\n"]
    for i, c in enumerate(chs):
        n = c.name; q = FIFOS + 64 * i; assert not q & 32
        v.append(f"""{n}_V:  ld hl,{n}_NOW
        inc (hl)
        ld a,(hl)
        ld ({n}_SUB+1),a
        ld c,a
""" + ("""        ld hl,(R_SCR)           ; remember what the moon does (for the lightning)
        dec hl
        dec hl
        ld b,(hl)
        ld h,high(HIST)
        ld l,a
        ld (hl),b
""" if n == 'R' else '') + f"""        ld hl,({n}_HEAD)        ; is the oldest edge out of the picture?
        ld a,({n}_CNT)
        or a
        jr z,{n}_V1
        ld a,c
        sub (hl)
        cp {c.k}
        jr c,{n}_V1
        inc l
        inc l
        res 5,l
        ld ({n}_HEAD),hl
        ld hl,{n}_CNT
        dec (hl)
{n}_V1: ld hl,{n}_WAIT
        dec (hl)
        ret nz
        ld de,({n}_SCR)         ; the source changes: value, steps until the next change
        ld a,(de)
        ld b,a
        inc de
        ld a,(de)
        inc de
        ld (hl),a
        ld ({n}_SCR),de
""" + ("""        ld h,high(HIST)
        ld l,c
        ld (hl),b
""" if n == 'R' else '') + f"""        ld hl,({n}_TAIL)
        ld (hl),c
        inc l
        ld (hl),b
        inc l
        res 5,l
        ld ({n}_TAIL),hl
        ld hl,{n}_CNT
        inc (hl)
        ret
{n}_NOW: db 255
{n}_CNT: db 0
{n}_WAIT: db 1
{n}_HEAD: dw {q}
{n}_TAIL: dw {q}
{n}_SCR: dw SCORE_{n}
""")
    v.append("CHSTART equ CHNEXT\n"); return ''.join(o), ''.join(v)
# ------------------------------------------------------------ the eye of the moon.  A step leads from one of its pictures to another, in two halves: lines of pixels that
# change, then cells with colours of the eye, then cells that get the colour of the skin (depends on what the light does with the moon at that moment)
EYEROWS, EYEPIX = 0x5B00, 0x5B80
STEPS = [(0, 1), (1, 0), (1, 2), (2, 3), (3, 4), (4, 5), (5, 4), (4, 6), (6, 4), (4, 2), (2, 0), (0, 2), (2, 4), (4, 3), (3, 2), (2, 1)]
def screen(l): return (0x4000 if l & 2 == 0 else 0xC000) + ((l & 0xC0) << 5 | (l & 7) << 8 | (l & 0x38) << 2)
def eyes(chs, mat, at):
    """-> pixels for EYEPIX, table EYEROWS, records of the steps for bank 4 (address 0 based), where they begin"""
    y0, c0 = show.MY - show.MR + eye.TOP, (show.MX - show.MR) // 8; pix = [np.packbits(show.scene(None, i)[0][y0:y0 + eye.ROWS, c0 * 8:c0 * 8 + 80], axis=1) for i in range(7)]; _, C = eye.frames(); kl = {a: k for c in chs if c.name == 'MO' for k, g in enumerate(c.cells) for a in g[0]}
    mem = bytearray(); at_ = []; w = lambda v: mem.extend(int(v).to_bytes(2, 'little')); s0 = y0 // 2; assert y0 % 2 == 0
    for a, b in STEPS:
        at_.append(len(mem))
        for h in (0, 1):
            r0 = h * eye.ROWS // 2; d = [r for r in range(r0, r0 + eye.ROWS // 2) if (pix[a][r] != pix[b][r]).any()]; f, n = (d[0], d[-1] + 1 - d[0]) if d else (0, 0)
            G = {}; skin = []
            for r in range(r0 // 2, r0 // 2 + eye.ROWS // 4):
                for k in range(10):
                    o = operand(s0 + r, c0 + k); q, z = C[b][eye.TOP // 2 + r][k], C[a][eye.TOP // 2 + r][k]
                    if o not in kl or q == z: continue
                    if q == eye.SKIN: skin.append((o, kl[o]))
                    else: G.setdefault(att(q), []).append(o)
            w(EYEROWS + 2 * f); w(EYEPIX + 560 * b + 10 * f); mem.extend([n, len(G)])
            for q, l in G.items():
                mem.extend([len(l), q])
                for o in l: w(o)
            mem.extend([0, len(skin)])
            for o, k in skin: w(o); w((RAMPS >> 8) + 6 << 8 | k)
    return b''.join(p.tobytes() for p in pix), b''.join((screen(y0 + i) + c0).to_bytes(2, 'little') for i in range(eye.ROWS)), bytes(mem), at_
# ------------------------------------------------------------ colours.  A mood has 40 entries: 8 that only boosted light reaches, then one per class
MOODS = ['moonlight', 'hell', 'spirit', 'blood', 'flash', 'night']
def ramp(*p, n=40, first=-8):
    o = [0] * n
    for a, q in p: o[max(0, a - first):] = [att(q)] * (n - max(0, a - first))
    return o
R_ = dict(
    moonlight=dict(sky=ramp((-8, 15), (-3, 13), (3, 5), (8, 9), (16, 1)), horn=ramp((-8, 15), (-1, 13), (10, 5)), face=ramp((-8, 15), (4, 13), (8, 5)), arm=ramp((-8, 15), (0, 13), (9, 5), (13, 9), (19, 1)), wing=ramp((-8, 13), (-2, 5), (4, 9), (17, 1)), edge=ramp((-8, 13), (12, 9), (17, 1), (21, 0))),
    hell=dict(sky=ramp((-8, 15), (1, 14), (6, 10), (12, 11), (17, 3), (21, 9), (26, 1)), horn=ramp((-8, 15), (-2, 14)), face=ramp((-8, 15), (8, 14)), arm=ramp((-8, 15), (4, 13), (14, 5), (16, 9), (25, 1)), wing=ramp((-8, 15), (-3, 14), (6, 10), (11, 11), (18, 3), (21, 9), (26, 1)), edge=ramp((-8, 14), (12, 10), (16, 3), (19, 1), (22, 0))),
    spirit=dict(sky=ramp((-8, 15), (1, 13), (6, 5), (10, 9), (15, 11), (21, 3), (26, 1)), horn=ramp((-8, 15), (-2, 13)), face=ramp((-8, 15), (7, 13)), arm=ramp((-8, 15), (5, 12), (13, 4), (16, 13), (20, 5)), wing=ramp((-8, 15), (-3, 13), (5, 5), (9, 9), (15, 11), (20, 3), (24, 9)), edge=ramp((-8, 13), (12, 12), (15, 9), (19, 1), (22, 0))),
    blood=dict(sky=ramp((-8, 15), (-3, 14), (3, 10), (10, 2), (22, 3), (27, 1)), horn=ramp((-8, 15), (-4, 14), (-1, 10)), face=ramp((-8, 15), (5, 14), (9, 10)), arm=ramp((-8, 15), (0, 14), (8, 11), (15, 3)), wing=ramp((-8, 14), (0, 10), (13, 2)), edge=ramp((-8, 14), (10, 10), (16, 2), (22, 0))),
    flash=dict(sky=ramp((-8, 15), (14, 13), (22, 5)), horn=ramp((-8, 15)), face=ramp((-8, 15)), arm=ramp((-8, 15), (18, 13)), wing=ramp((-8, 15), (8, 13), (16, 14), (22, 11)), edge=ramp((-8, 15), (20, 13), (26, 5), (30, 1))),
    night={k: [0] * 40 for k in RADIAL})
def V(mood, boost=0): return 40 * MOODS.index(mood) + 8 - boost
MOON = {'dark': ramp((0, 0), n=32, first=0), 'blue': ramp((0, 9), (22, 1), n=32, first=0), 'pale': ramp((0, 1), (3, 5), (9, 13), (14, 15), (24, 13), (30, 5), n=32, first=0), 'full': ramp((0, 10), (4, 14), (13, 15), n=32, first=0), 'gold': ramp((0, 2), (3, 10), (8, 14), n=32, first=0), 'red': ramp((0, 2), (8, 10), (20, 14), n=32, first=0)}
FIRE_ = {'out': [0] * 24, 'fire': ramp((0, 15), (4, 14), (12, 10), (19, 2), n=24, first=0), 'ghost': ramp((0, 15), (4, 13), (12, 9), (19, 1), n=24, first=0)}
def pages():
    """-> 7 pages: one for every material of the light, one for moon and fire; where each state of moon and fire begins"""
    P = [sum((R_[m][k] for m in MOODS), []) for k in RADIAL]; q = []; at = {}
    for k, r in [*MOON.items(), *FIRE_.items()]: at[k] = len(q); q += r
    return b''.join(bytes(p).ljust(256, b'\0') for p in P + [q]), at
# ------------------------------------------------------------ the course of the light
import songs, music
def drums():
    """[row] -> letter of the drum that begins there"""
    o = []
    for _, a, b, c in songs.TITLE[1:]:
        n = a.count('|'); d = [w for w in c.split() if w[0] not in '=@|']; assert len(d) % 16 == 0; o += (d * 99)[:16 * n]
    return o
def edges(values):
    """a value per step -> bytes: value, steps until the next change"""
    o = []; i = 0
    while i < len(values):
        n = 1
        while i + n < len(values) and values[i + n] == values[i] and n < 255: n += 1
        o += [int(values[i]), n]; i += n
    return bytes(o)
def load(v, ch):
    """T per step that a channel needs for these values of its source"""
    e = np.cumsum([0] + list(edges(v)[1::2]))[:-1]; o = np.zeros(len(v) + ch.k, int)      # (long times without a change have edges, too)
    for k in range(ch.k): np.add.at(o, e + k, ch.cost[k])
    return o[:len(v)]
def score(at, chs):
    D = drums(); N = 6 * len(D); bar = lambda b: 96 * (b - 1); C = {c.name: c for c in chs}
    word = np.zeros(N, int); lava = [14, 14, 14, 10, 10, 10, 11, 11, 3, 11, 11, 10, 10, 10, 14, 14, 14, 15]
    for n in range(N):
        if n >= bar(2): word[n] = lava[(n // 6) % len(lava)]
    for r in range(0, len(D), 32): word[6 * r + 1:6 * r + 5] = 15 if 6 * r >= bar(2) else 0
    moon = np.full(N, at['blue']); moon[1:] = at['pale']; moon[bar(3):] = at['red']; moon[bar(4) + 24:] = at['full']; moon[bar(13) - 66:] = at['pale']; moon[bar(17) - 66:] = at['gold']; moon[bar(21) - 66:] = at['full']; moon[bar(24) + 60:] = at['blue']
    text = np.zeros(N, int)                                               # a gap of darkness runs through the line, behind it comes the new text (TEXTS), lights run over it
    for i, (r, _) in enumerate(TEXTS):
        n = 6 * r; e = 6 * TEXTS[i + 1][0] - 24 if i + 1 < len(TEXTS) else N; q = {'hell': 14, 'spirit': 13, 'blood': 10}[('blood' if n < bar(5) else 'hell' if n < bar(13) else 'spirit' if n < bar(17) else 'blood' if n < bar(21) else 'hell')]; text[n:e] = q
        for g in range(n + 8, e - 8, 48): text[g:g + 4] = 15; text[g - 4:g] = text[g + 4:g + 8] = {14: 10, 13: 9, 10: 14}[q]
    fire_ = np.full(N, at['out']); rng = np.random.default_rng(5); f = np.repeat(rng.integers(0, 5, N // 8 + 1), 8)[:N]; fire_[bar(3):] = at['fire'] + f[bar(3):]; fire_[bar(13):bar(17)] = at['ghost'] + f[bar(13):bar(17)]; fire_[bar(24) + 60:] = at['out']
    S = {'WA': np.array([att(q) for q in word[0::2]]), 'WB': np.array([att(q) for q in word[1::2]]), 'MO': moon[0::2], 'FI': fire_[1::2], 'TX': np.array([att(q) for q in text[0::2]])}
    room = np.full(N, BUDGET - 60); room[0::2] -= MORE                                        # what the other channels leave for the light of the moon
    for k, x in S.items(): room[C[k].phase::2] -= load(x, C[k])
    mood = np.full(N, 'night', object); mood[bar(3):] = 'blood'; mood[bar(5):] = 'hell'; mood[bar(13):] = 'spirit'; mood[bar(17):] = 'blood'; mood[bar(21):] = 'hell'; mood[bar(24) + 40:] = 'moonlight'
    v = np.array([V(m) for m in mood]); P = []                            # pulses: how important, where, what
    for r, d in enumerate(D):
        n = 6 * r + 1
        if n < bar(3):
            if d in 'XK' and r % 16 == 0: P.append((0, n, [('moonlight', 8, 5), ('moonlight', 3, 8), ('moonlight', 0, 16)]))
        elif d == 'X': P.append((0, n, [('flash', 0, 3), (None, 8, 4), (None, 4, 6)]))
        elif d == 'S': P.append((1 + (r % 4 != 0), n, [(None, 8, 3), (None, 3, 4)]))
        elif d == 'K': P.append((2 + (r % 4 != 0), n, [(None, 5, 5)]))
        elif d in '123': P.append((3, n, [(None, 8, 4)]))
    used = left = 0
    for _, n, p in sorted(P, key=lambda q: q[:2]):
        w = v.copy(); a = n
        for m, b, k in p: w[a:a + k] = V(m if m else mood[min(n, N - 1)], b); a += k
        if (w[n:a] != v[n:a]).any() and (load(w, C['R']) <= room).all(): v = w; used += 1
        else: left += 1
    say(f"pulses of light: {used}, no time for {left}; fullest frame: {(load(v, C['R']) - room).max() + BUDGET - 60} T of {BUDGET - 60}")
    return {'R': edges(v), 'WA': edges(S['WA']), 'WB': edges(S['WB']), 'MO': edges(S['MO']), 'FI': edges(S['FI']), 'TX': edges(S['TX'])}
EYE_ = [(60, '01'), (61, '10'), (62, '01'), (63, '12'), (64, '23 34'), (78, '45'), (88, '54'), (92, '46'), (106, '64'), (112, '42 20 02 24'), (124, '45'), (132, '54 46'), (144, '64'), (152, '42 24'), (160, '46'), (168, '64'), (177, '43 32 20'), (190, '02 24'),
    (208, '45'), (216, '54'), (224, '42 20 02 24'), (232, '46'), (238, '64'), (241, '43 32 20'), (254, '02 24'), (272, '46'), (280, '64 45'), (292, '54'), (300, '42 24'), (305, '43 32 20'), (318, '02 24'), (330, '45'), (338, '54 46'), (346, '64'), (356, '42 20 02 24'), (374, '43 32 20')]
TEXTS = [(26, 'THE MOON IS WAKING'), (46, 'PRESS A KEY TO DESCEND INTO HELL'), (72, 'IT HAS OPENED ITS EYE'), (100, 'MOVE: QAOP + ZX   FIRE: SPACE'), (132, 'ARMS: 1-6 OR ENTER   MUSIC: M'), (164, 'PRESS A KEY TO DESCEND INTO HELL'), (196, 'THE DEAD REMEMBER YOUR NAME'), (228, 'MOVE: QAOP + ZX   FIRE: SPACE'),
    (260, 'PRESS A KEY TO DESCEND INTO HELL'), (296, 'SIX WEAPONS.  ONE GATE.'), (324, 'PRESS A KEY TO DESCEND INTO HELL'), (362, 'NOBODY CAME.  WATCH...')]
BYE = 'THE MOON IS WATCHING YOU'                                          # while the game is unpacked
def texts():
    """-> glyphs, lines of text as numbers of glyphs, script: rows of the music to wait, number of the line"""
    lines = sorted(set(q for _, q in TEXTS)) + [BYE]; u = sorted(set(''.join(lines))); o = []; last = 0
    for r, q in TEXTS: o += [r - last, lines.index(q)]; last = r
    return b''.join(font.glyph(c) for c in u), b''.join(bytes(u.index(c) for c in q.center(32)) for q in lines), bytes(o + [255, 0])
STRIKES = [(63, 0), (65, 2), (95, 1), (97, 3), (127, 1), (129, 0), (143, 2), (159, 3), (161, 1), (191, 0), (193, 2), (207, 2), (223, 1), (225, 3), (239, 3), (255, 2), (257, 0), (287, 0), (289, 3), (319, 1), (321, 2), (335, 3), (351, 0), (353, 2), (375, 1)]     # lightning: row of the music, which bolt
BOLTS = [((60, 47), (56, 108), 1), ((72, 46), (52, 110), 2), ((196, 47), (200, 108), 3), ((184, 46), (204, 110), 7)]
def particles(bits, mat, cls, adr, embers=32):
    """-> bytes for address adr: paths of the embers, first steps of all embers, bolts; addresses of these"""
    P = sparks.paths(mat); mem = bytearray(); w = lambda v: mem.extend(int(v).to_bytes(2, 'little')); steps = []
    size = [4 * len(p) + 4 for p in P]; at = [adr + sum(size[:i]) for i in range(len(P))]
    for i, p in enumerate(P):
        for s, c, m in p: steps.append(adr + len(mem)); w(screen(s * 2) + c); w(m)
        w(0); w(at[(i + 7) % len(P)])
    first = adr + len(mem); chain = []; i = 0
    for _ in P: a = at[i]; chain += [q for q in steps if a <= q < a + size[i]]; i = (i + 7) % len(P)
    for k in range(embers): w(chain[int(k * len(chain) / embers)])
    B = [sparks.bolt(bits, mat, *b) for b in BOLTS]; ba = []
    for b in B:
        ba.append(adr + len(mem)); mem.extend([0, len(b)])
        for s, c, v, x in b:
            n = show.MATS[mat[s, c]] if mat[s, c] >= 0 else 'sky'; w(screen(s * 2) + c); mem.extend([v, x]); w(operand(s, c)); mem.extend([int(cls[s, c]), (RAMPS >> 8) + RADIAL.index(n if n in RADIAL else 'sky')])
    say('steps of embers', len(steps), 'cells of the bolts', [len(b) for b in B]); return bytes(mem), first, ba
def strikes():
    """(In the frame of the program that draws or removes a bolt there is no time to write a new line of text, nor for two bolts)"""
    o = []; last = 0; busy = [r + i for r, _ in TEXTS for i in range(-1, 8)]
    for r, k in STRIKES: assert r - last > 1 and not {r, r + 1} & set(busy), (r, busy); o += [r - last, k]; last = r
    return bytes(o + [255, 0])
def looks():
    """-> bytes: rows of the music to wait, number of the step"""
    l = [(r + i, STEPS.index((int(s[0]), int(s[1])))) for r, q in EYE_ for i, s in enumerate(q.split())]; o = []; last = 0; now = 0
    for (r, k) in l: assert STEPS[k][0] == now and r >= last, (r, STEPS[k]); now = STEPS[k][1]; o += [r - last, k]; last = r
    assert max(o[2::2]) and all(o[2::2]); return bytes(o + [255, 0])
def db(name, d): return f'{name}:\n' + ''.join('        db ' + ','.join(map(str, d[i:i + 24])) + '\n' for i in range(0, len(d), 24))
BUDGET = 13440
def still(bits, mat):
    """Colours of the picture for 8 x 8 pixels: a material has one colour or two with a level border (the moon: in its crack), so there are no stairs of blocks"""
    n = bits.reshape(96, 2, 32, 8).sum((1, 3)); o = np.zeros((24, 32), np.uint8)
    q = dict(sky=(4, 9, 3), word=(3, 14, 10), moon=(12, 15, 14), horn=(0, 0, 14), face=(0, 0, 14), arm=(18, 13, 9), wing=(14, 10, 11), fire=(22, 14, 15))      # row where the lower colour begins, upper colour, lower colour
    for r in range(23):
        for c in range(32):
            w = np.zeros(len(show.MATS))
            for s in range(4 * r, 4 * r + 4):
                if mat[s, c] >= 0: w[mat[s, c]] += n[s, c]
            if w.any(): b, u, l = q[show.MATS[int(w.argmax())]]; o[r, c] = att(u if r < b else l)
    o[23] = att(14); return o
def build(m, y, leave=b'', mask=0):
    """Puts the title into the machine m that has the game's music in bank 1 (symbols y)"""
    F = np.array(fire.frames()); bits, mat, cls = show.scene(F); chs = channels(mat, cls); mem, lo, hi = lists(chs); pg, at = pages(); S = score(at, chs); os.makedirs(BUILD, exist_ok=True)
    f, v = code(chs, BUDGET); open(f'{BUILD}/channels.inc', 'w').write(f); pix, rows, steps, first = eyes(chs, mat, at); sc = EYEPIX + len(pix); S['EYE'] = looks(); g, tl, S['TEXT'] = texts(); S['BOLT'] = strikes(); L4 = LISTS + len(mem); lowest = FIREC; place = {}
    for k in S:                                                           # the scores: behind the pictures of the eye, what does not fit there in front of FIREC
        if sc + len(S[k]) <= 0x7200: place[k] = sc; sc += len(S[k])
        else: lowest -= len(S[k]); place[k] = lowest
    names = ''.join(f'SCORE_{k} equ {a}\n' for k, a in place.items()); mem = bytes(mem) + steps
    em, ember0, bolts_ = particles(bits, mat, cls, EMBERS); m.write(EMBERS, em); assert EMBERS + len(em) <= 0xBE00, hex(EMBERS + len(em)); m.bank(7)[GLYPHS & 0x3FFF:(GLYPHS & 0x3FFF) + len(g + tl)] = np.frombuffer(g + tl, np.uint8); assert GLYPHS + len(g + tl) < 0xFFFF; names += f'GLYPHS equ {GLYPHS}\nTLINES equ {GLYPHS + len(g)}\nEMBER0 equ {ember0}\nNEMBER equ 32\nBYELINE equ {len(set(q for _, q in TEXTS))}\nEYEROW equ {S["EYE"][0]}\nTEXTROW equ {S["TEXT"][0]}\nBOLTROW equ {S["BOLT"][0]}\nBOLTAB: dw ' + ','.join(map(str, bolts_)) + '\n'
    open(f'{BUILD}/score.inc', 'w').write(v + names + 'EYESTEP:' + ''.join(f'        dw {L4 + a}\n' for a in first) + f'EYEROWS equ {EYEROWS}\nEYELINES equ {eye.ROWS}\nEYETO:' + ''.join(f'        dw {EYEPIX + 560 * b}\n' for _, b in STEPS)); m.write(EYEROWS, rows); m.write(EYEPIX, pix); [m.write(place[k], d) for k, d in S.items()]
    exitat = GLYPHS + len(g + tl); assert exitat + len(leave) <= 0xFFFF; m.bank(7)[exitat & 0x3FFF:(exitat & 0x3FFF) + len(leave)] = np.frombuffer(leave, np.uint8)
    c, q = assemble('title', 0x9B80, 'title.asm', dict(EXITAT=exitat, EXITLEN=len(leave), BEAM=BEAM, FIREY=FIREY, FIRES=FIRES, FIREC=FIREC, PAINT=PAINT, NPAINT=NPAINT, HIST=HIST, EMBERQ=EMBERQ, TUNE=y['L_TUNE'], MUSIC=y['MUSICV'], MODELC=MODELC)); m.write(0x9B80, c)
    model, _ = assemble('model', MODELC, 'model.asm', {k: q[k] for k in ('TB2', 'PLAIN', 'VKEMP', 'TP1', 'TP2', 'TP3', 'TP4', 'TP5', 'TP6')} | dict(MODELC=MODELC, EXMASK=exitat + mask, FAST=ROUNDS[0], SLOW=ROUNDS[2], SLOWN=ROUNDS[1] - ROUNDS[2])); m.write(MODELC, model); assert MODELC + len(model) <= 0x9B80
    say('title code', len(c), 'ends', hex(0x9B80 + len(c)), 'scores from', hex(lowest), {k: len(d) for k, d in S.items()}, 'end of the others', hex(sc), 'embers end', hex(EMBERS + len(em)), 'glyphs end', hex(exitat), 'unpacker ends', hex(exitat + len(leave)), 'lists and eye', len(mem)); assert 0x9B80 + len(c) <= lowest, 'no room for the scores behind the code'
    m.bank(4)[:len(mem)] = np.frombuffer(bytes(mem), np.uint8); m.write(RAMPS, pg); m.write(LTAB, bytes(lo).ljust(256, b'\0') + bytes(hi).ljust(256, b'\0'));  m.write(music.TITLE_DATA, y['TITLE_TUNE']); assert music.TITLE_DATA + len(y['TITLE_TUNE']) <= RAMPS
    whole = np.packbits(bits, axis=1); scr = m.bank(5)
    for l in range(192): a = (l & 0xC0) << 5 | (l & 7) << 8 | (l & 0x38) << 2; scr[a:a + 32] = whole[l]
    scr[6144:6912] = still(bits, mat).ravel()
    b7 = m.bank(7); g = show.fire_pictures(F); b7[FIRES & 0x3FFF:(FIRES & 0x3FFF) + 8192] = np.packbits(g, axis=2).ravel()
    r = m.regs; r.pc = 0x9B80; r.iff1 = r.iff2 = 0; r.im = 1; m.frame_t = 0; m.port7ffd = 0x10; q['cost'] = chs; return q
# ------------------------------------------------------------ the game behind the title
import hashlib
from pack import filtered, pack, pack_in_place
def part(d, packer=pack):
    """-> packed list of filters, packed data (kept in build/, because this takes some seconds)"""
    f = f'{BUILD}/packed/{hashlib.sha256(d + packer.__name__.encode() + open(sys.modules["pack"].__file__, "rb").read()).hexdigest()[:20]}'
    if not os.path.exists(f): kinds, w = filtered(d); os.makedirs(os.path.dirname(f), exist_ok=True); o = pack(bytes(kinds) + b'\x80') + packer(w); tmp = f + f'.{os.getpid()}'; open(tmp, 'wb').write(o); os.replace(tmp, f)
    return open(f, 'rb').read()
def install(m, y):
    """Machine with the game, ready to start -> machine with the title, ready to start; the game waits in banks 3 and 4 and starts in the same state as before"""
    r = m.regs; b = lambda n, a=0, e=0x4000: m.bank(n)[a:e].tobytes(); assert m.bank(7)[:6912].tobytes() == m.bank(5)[:6912].tobytes() and not any(m.read(0x7E00, 0xA00)) and not any(m.read(r.sp - 5, 5)), 'the title cannot leave this state behind'
    P7, P5, P2, P3, P4 = part(b(7)), part(b(5, 0x1B00, 0x3E00)), part(b(2, 0x800)), part(b(3), pack_in_place), part(b(4), pack_in_place); three = P7 + P5 + P2; free = 0x4000 - len(three) - len(P3); assert free >= 0, f'bank 3: {-free} bytes too much'
    disc = [int((np.hypot(np.arange(88, 128) + .5 - show.MX, l + .5 - show.MY) > show.MR).sum()) for l in range(48, 94)]; os.makedirs(BUILD, exist_ok=True); open(f'{BUILD}/disc.inc', 'w').write(db('DISC', disc))
    import hellmoon; leave, x = assemble('exit', 0x8000, 'exit.asm', {k: y[k] for k in hellmoon.NAMES2} | {k[2:]: y[k] for k in hellmoon.NAMES1} | dict(P7=0xC000, N7=len(P7), P5=0xC000 + len(P7), P2=0xC000 + len(P7 + P5), N2=len(P2), P3=0x10000 - len(P3), P4=0x10000 - len(P4), GAMESP=r.sp, GAMEI=r.i, GAMEPORT=m.port7ffd, GAMESTART=y['START']))
    sp, i = r.sp, r.i
    for n in (2, 3, 4, 5, 7): m.bank(n)[:] = 0
    q = build(m, y, leave, x['BANK'] + 2 - 0x8000); used = np.flatnonzero(m.bank(4))[-1] + 1; assert used <= 0x4000 - len(P4), f'bank 4: {used - 0x4000 + len(P4)} bytes too much'
    m.bank(3)[:] = np.frombuffer(three + bytes(free) + P3, np.uint8); m.bank(4)[0x4000 - len(P4):] = np.frombuffer(P4, np.uint8); say(f'the game behind the title: {len(three + P3 + P4)} bytes, bank 3 has {free} left, bank 4 {0x4000 - len(P4) - used}')
    r.sp, r.i, r.im = sp, i, 2; y['TITLE0'] = r.pc; y.update({'T_' + k: a for k, a in q.items() if isinstance(a, int)}); return q
if __name__ == "__main__":
    import hellmoon
    s, m, y, org = hellmoon.machine(); q = install(m, y); m.view_on()
    if sys.argv[1:2] == ['show']:
        from PIL import Image
        t = m.frame; m.run_until(q['FRAME'], 20 * 70908); f0 = m.frame; W = [int(k) for k in sys.argv[3:]]; pics = []
        for k in W: m.run_frames(f0 + k + 1 - m.frame); pics.append(m.view())
        pal = np.array([show.rgb(i) for i in range(16)], np.uint8); cols = 3; rows = (len(pics) + cols - 1) // cols; o = Image.new('RGB', (cols * 648, rows * 488), (60, 60, 60))
        for i, p in enumerate(pics): o.paste(Image.fromarray(pal[p]).resize((640, 480), Image.NEAREST), (i % cols * 648 + 4, i // cols * 488 + 4))
        o.save(sys.argv[2])
