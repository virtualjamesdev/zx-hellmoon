"""Turns the scores of songs.py and the sound effects below into bytes for src/music.asm -> build/music.inc (addresses), pieces of memory.
Every bar is stored once, however often and at whatever pitch it is played: a channel is a list of numbers of bars.
The pieces lie in bank 1 where the map has cells that nobody ever looks at; what only the title needs lies in the memory of the picture cache.
usage: music.py      sizes"""
import os, re, sys
import songs as S
from songs import note
CLOCK = 1773450; HIGHEST = 95; LOWEST = 6; PER_AT = 0xDD00; TITLE_AT = 0x7200; TITLE_LEN = 0xC00; TITLE_DATA = TITLE_AT
PERIODS = [round(CLOCK / 16 / (27.5 * 2 ** (i / 12))) for i in range(HIGHEST + 1)]
# ------------------------------------------------------------ instruments
def macro(s):
    out, loop = [], None
    for w in s.split():
        if w in ('T', 'N', 'TN', 'X'): out.append(0xA0 + {'TN': 0, 'N': 1, 'T': 2, 'X': 3}[w])
        elif w == '.': out.append(0xA4)
        elif w == '[': loop = len(out)
        elif w == ']': out += [0xA6, loop - len(out) - 1 & 255]
        elif w[0] in '+-': assert -32 <= int(w) < 32; out.append(0xE0 + int(w))
        elif w[0] == 'v': v, n = (w[1:].split('*') + ['1'])[:2]; assert 1 <= int(n) <= 8 and int(v) < 16, w; out.append(int(n) - 1 << 4 | int(v))
        elif w[0] == 'n': out.append(0x80 + int(w[1:]))
        elif w[0] == 'w': out += [0xA5, int(w[2:])]
        elif w[0] == 'p': k = int(w[1:]); assert k < 4096; out += [0xB0 + (k >> 8), k & 255]
        elif w[:5] == 'buzz:': out += [0xA7, int(w[5:])]
        elif w[0] == '~': out += [0xA8, int(w[1:]) & 255]
        else: raise ValueError(w)
    return out
# ------------------------------------------------------------ effects: importance, kind (voices or other things), parts.  A part: frames, volume and its change per frame (1/16), tone: period, change; noise: period, change (1/8)
P = lambda n, v, dv=0, tone=None, noise=None: (n, v, dv, tone, noise)
SILENCE = lambda n: P(n, 0)
EFFECTS = dict(
    S_CRY=(3, 'voice', [P(9, 0x50, 0x12, (1900, -50), (160, -6)), P(16, 0xF0, -0x0D, (1450, 60), (110, 6))]),
    S_PAIN=(2, 'voice', [P(3, 0xD0, 0, (760, 60), (90, 6)), P(6, 0xC0, -0x1C, (980, 90), (120, 8))]),
    S_FALL=(4, 'voice', [P(9, 0xF0, -6, (520, 80), (120, 6)), P(4, 0xE0, -0x10, (1800, 127), (240, 0)), P(9, 0x90, -0x10, None, (200, 5))]),
    S_OUCH=(5, 'voice', [P(4, 0xF0, 0, (640, -34)), P(8, 0xE0, -0x18, (520, 62), (90, 8))]),
    S_TAKE=(1, 'thing', [P(4, 0xB0, -4, (189, 0)), P(12, 0xD0, -0x10, (126, 0))]),
    S_DOOR=(2, 'thing', [P(24, 0x68, 2, (2600, -22), (232, 0)), P(5, 0xD0, -0x24, (3300, 90), (248, 0))]),
    S_EMPTY=(1, 'thing', [P(1, 0xB0, 0, None, (12, 0)), SILENCE(3), P(1, 0x80, 0, None, (8, 0))]),
    S_BLADE=(3, 'thing', [P(4, 0x50, 0x20, None, (56, -5)), P(6, 0xD0, -0x18, None, (32, 5)), P(8, 0x70, -0x0D, (71, 0))]),
    S_PISTOL=(4, 'thing', [P(2, 0xF0, 0, (190, 90), (36, 24)), P(3, 0xE0, -0x18, (520, 110), (84, 12)), P(8, 0x90, -0x12, None, (150, 8))]),
    S_SHOTGUN=(6, 'thing', [P(4, 0xF0, 0, (420, 125), (110, 20)), P(11, 0xE0, -0x11, None, (190, 5)), P(2, 0xC0, -0x10, None, (24, 0)), SILENCE(8), P(3, 0xD0, -0x28, None, (56, -8))]),
    S_RIPPER=(3, 'thing', [P(2, 0xF0, -0x10, (170, 120), (44, 16)), P(4, 0xA0, -0x26, None, (110, 10))]),
    S_MORTAR=(7, 'thing', [P(5, 0xF0, 0, (300, 127), (90, 30)), P(5, 0xF0, 0, (1500, 127), (248, 0)), P(34, 0xE0, -6, None, (216, 1))]),
    S_SOUL=(6, 'thing', [P(7, 0xB0, 9, (90, 26)), P(7, 0xF0, 0, (272, -24)), P(7, 0xF0, -4, (104, 32)), P(18, 0xD0, -0x0B, (330, 24), (120, 6))]),
    S_SHRIEK=(3, 'voice', [P(6, 0x70, 0x14, (470, -38)), P(6, 0xF0, 0, (242, 14)), P(16, 0xE0, -0x0E, (326, 22), (60, 4))]),
    S_STRIKE=(4, 'voice', [P(5, 0x60, 0x18, None, (90, -10)), P(8, 0xE0, -0x1A, (800, 90), (60, 14))]),
    S_KEY=(5, 'thing', [P(5, 0xC0, -4, (189, 0)), P(5, 0xC0, -4, (159, 0)), P(5, 0xD0, -4, (126, 0)), P(20, 0xE0, -0x0B, (94, 0))]),
    S_SEALED=(2, 'thing', [P(5, 0xC0, 0, (2700, 0)), SILENCE(3), P(7, 0xC0, -0x0C, (2900, 0))]),
    S_ARM=(2, 'thing', [P(1, 0x90, 0, None, (30, 0)), SILENCE(3), P(2, 0xA0, -0x20, (900, 0), (16, 0))]),
)
def effect(q):
    prio, kind, parts = q; out = [prio | 0x80 * (kind == 'voice')]
    for n, v, dv, tone, noise in parts:
        out += [n | 0x80 * (tone is not None) | 0x40 * (noise is not None), v, dv & 255]; assert 0 < n < 64 and abs(dv) < 128 and 0 <= v + dv * (n - 1) < 256, (q, n, v + dv * (n - 1))
        if tone: out += [tone[0] & 255, tone[0] >> 8, tone[1] & 255]; assert abs(tone[1]) < 128 and 0 < tone[0] + tone[1] * n < 4096, (q, tone)
        if noise: out += [noise[0], noise[1] & 255]; assert 0 <= noise[0] < 256 and -8 < noise[0] + noise[1] * n < 270, (q, noise)
    return out + [0]
# ------------------------------------------------------------ scores -> bars -> patterns
def rows(text):
    """A channel of a part as rows: None = goes on, ('off',), (instrument, note or None)"""
    out, one, two, below = [], None, None, None
    for w in text.replace('|', ' | ').split():
        if w == '|': assert len(out) % 16 == 0, (text[:80], len(out) % 16)
        elif w[0] == '@': one, _, two = w[1:].partition('/'); two = two or one
        elif w[0] == '=': below = note(w[1:])
        elif w == '.': out.append(None)
        elif w == '-': out.append(('off',))
        elif w in S.DRUMS: out.append((S.DRUMS[w], below))
        else: out.append((two if w[0].islower() else one, note(w)))
    assert len(out) % 16 == 0, (text[:80], len(out)); return out
def score(song):
    """-> [(frames per row, three lists of rows)] of the parts, number of the part where the song begins again"""
    out, loop = [], None
    for part in song:
        if part == '*': loop = len(out); continue
        R = [rows(t or S.REST) for t in part[1:]]; n = max(map(len, R)); assert all(n % len(r) == 0 for r in R), [len(r) for r in R]; out.append((part[0], [r * (n // len(r)) for r in R]))
    return out, loop
DRUMSET = set(S.DRUMS.values()); BELOW = {k for k in DRUMSET if re.search(r'[+-]\d', S.INSTRUMENTS[k])}                 # drums that go on as the bass
class Book:
    """All patterns: every bar once"""
    def __init__(self): self.at, self.pat, self.ins = {}, [], []
    def instrument(self, k):
        if k not in self.ins: self.ins.append(k)
        return self.ins.index(k)
    def bar(self, q):
        """16 rows -> number of the pattern, semitones to add (None: it has no notes)"""
        ev = [(i, e) for i, e in enumerate(q) if e is not None]; ev = ([(0, ('on',))] if not ev or ev[0][0] else []) + ev; first = next((e[1] for _, e in ev if len(e) > 1 and e[1] is not None and (e[0] not in DRUMSET or e[0] in BELOW)), None)
        key = tuple((i, e[0], e[1] - first if len(e) > 1 and first is not None and e[1] is not None and (e[0] not in DRUMSET or e[0] in BELOW) else None) for i, e in ev)
        if key not in self.at:
            out, dur, cur, low = [], None, None, None
            for (i, e), j in zip(ev, [i for i, _ in ev[1:]] + [16]):
                if j - i != dur: dur = j - i; out.append(0x3F + dur)
                if e[0] == 'off': out.append(0xA0)
                elif e[0] == 'on': out.append(0xA1)
                elif e[0] in DRUMSET:
                    if e[0] in BELOW and e[1] != low: low = e[1]; out += [0xA3, low - LOWEST]; assert low >= LOWEST
                    out.append(0x80 + self.instrument(e[0]))
                else:
                    if e[0] != cur: cur = e[0]; out.append(0x60 + self.instrument(cur))
                    assert LOWEST <= e[1] < LOWEST + 64, e; out.append(e[1] - LOWEST)
            self.at[key] = len(self.pat), first; self.pat.append(out + [0xA2])
        k, base = self.at[key]; return k, None if first is None else first - base
def lists(song, book):
    """-> for each channel: bytes; the last two are the address where it goes on, as a distance from its start"""
    parts, loop = score(song); out = []
    for ch in range(3):
        l, tr, sp, back = [], None, None, 0
        for i, (speed, R) in enumerate(parts):
            if i == loop: back = len(l); tr = None; sp = None                   # (it comes here from two places)
            if ch == 0 and speed != sp: sp = speed; l.append(0xE0 + speed)
            for a in range(0, len(R[ch]), 16):
                k, d = book.bar(R[ch][a:a + 16]); assert k < 0xA0, 'too many patterns'
                if d is not None and d != tr: tr = d; assert -32 <= d + LOWEST < 31; l.append(0xC0 + d + LOWEST)       # (patterns count from LOWEST)
                l.append(k)
        out.append(l + [0xFF, back & 255, back >> 8])
    return out
# ------------------------------------------------------------ pieces of memory
class Room:
    """Free pieces [(address, length)]; every item goes where it leaves the smallest rest"""
    def __init__(self, free): self.free = [list(f) for f in free]; self.mem = []
    def put(self, n):
        f = min((f for f in self.free if f[1] >= n), key=lambda f: f[1], default=None); assert f, f'no room for {n} bytes'; a = f[0]; f[0] += n; f[1] -= n; return a
    def add(self, data, at=None): data = bytes(x & 255 for x in data); a = self.put(len(data)) if at is None else at; self.mem.append((a, data)); return a
def word(*n): return [q for x in n for q in (x & 255, x >> 8)]
def build(free):
    """free: unused pieces of bank 1 -> addresses, [(address, bytes)] for bank 1, the bytes for the title, sizes"""
    game, title = Book(), None; L = [lists(s, game) for s in S.SONGS[:-1]]; n = len(game.pat); L.append(lists(S.SONGS[-1], game)); room = Room(free); room.mem = []; T = Room([(TITLE_DATA, TITLE_LEN - 3)])     # bars from number n on: only in the title
    adr = {}; adr['PERIODS'] = room.add(word(*PERIODS), PER_AT); tab = {k: room.put(q) for k, q in (('PATTAB', 2 * len(game.pat)), ('EFFECTS', 2 * len(EFFECTS)), ('INSTAB', 2 * len(game.ins)), ('TUNES', 6 * len(L)))}
    items = [(('fx', i), effect(q)) for i, q in enumerate(EFFECTS.values())] + [(('ins', i), macro(S.INSTRUMENTS[k])) for i, k in enumerate(game.ins)] + [(('pat', i), p) for i, p in enumerate(game.pat[:n])] + [(('list', k, c), l) for k, q in enumerate(L[:-1]) for c, l in enumerate(q)]; at = {}
    def place(r, key, d):
        if key[0] == 'list': a = r.put(len(d)); r.add(d[:-2] + word(a + d[-2] + 256 * d[-1]), a)
        else: a = r.add(d)
        at[key] = a
    for key, d in sorted(items, key=lambda q: -len(q[1])): place(room, key, d)
    for i, p in enumerate(game.pat[n:], n): place(T, ('pat', i), p)
    for c, l in enumerate(L[-1]): place(T, ('list', len(L) - 1, c), l)
    word_ = lambda name, *w: room.add(word(*w), tab[name]); word_('PATTAB', *[at['pat', i] for i in range(len(game.pat))]); word_('EFFECTS', *[at['fx', i] for i in range(len(EFFECTS))]); word_('INSTAB', *[at['ins', i] for i in range(len(game.ins))]); word_('TUNES', *[at['list', k, c] for k in range(len(L)) for c in range(3)])
    adr |= dict(PATTAB=tab['PATTAB'], FXTAB=tab['EFFECTS'], INSTAB=tab['INSTAB'], TUNES=tab['TUNES']); size = lambda k, r=None: sum(len(d) for key, d in items if key[0] == k)
    blob = b''.join(d for a, d in sorted(T.mem)); assert all(a == TITLE_DATA + sum(len(d) for b, d in T.mem if b < a) for a, _ in T.mem)
    return adr, room.mem, blob, dict(instruments=(len(game.ins), size('ins')), bars=(n, size('pat')), lists=size('list'), effects=size('fx'), tables=sum(2 * k for k in (len(game.pat), len(EFFECTS), len(game.ins), 3 * len(L))), bank1=sum(len(d) for _, d in room.mem), left=sum(f[1] for f in room.free), title=(len(game.pat) - n, len(blob)))
def include(folder, adr):
    """Names for the assembler as a file in folder"""
    inc = ''.join(f'{k:9s} equ {i}\n' for i, k in enumerate(EFFECTS)) + ''.join(f'{k:9s} equ {a}\n' for k, a in adr.items())
    tmp = f'{folder}/music.inc.{os.getpid()}'; open(tmp, 'w').write(inc); os.replace(tmp, f'{folder}/music.inc')
def length(song): parts, loop = score(song); return sum(sp * len(R[0]) for sp, R in parts), sum(sp * len(R[0]) for sp, R in parts[loop:])
if __name__ == "__main__":
    for k, v in build([(0xD000, 0x2000)])[3].items(): print(f'{k:12s} {v}')
    for i, s in enumerate(S.SONGS): a, b = length(s); print(f'song {i}: {a / 50.02:.1f} s, then {b / 50.02:.1f} s again and again')
