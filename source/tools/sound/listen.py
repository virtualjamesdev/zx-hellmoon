"""Plays Hellmoon's songs and effects with the real Z80 code, without the rest of the game -> time per television frame, WAV file
usage: listen.py song N SECONDS OUT.wav | listen.py effect NAME|all OUT.wav | listen.py check (does the Z80 player do the same as the model below, frame by frame, in all songs?)"""
import os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, HERE + '/../engine']; os.chdir(HERE + '/../..')
import ay, music, songs
FRAME = 70908; TITLE = len(songs.SONGS) - 1                                # the last song belongs to the title
class Player:
    """The Z80 code.  The title's song is only there while the title is, and the title calls the player itself"""
    def __init__(self, title=False):
        from hellmoon import machine
        self.s, self.m, self.y, _ = machine(title=title); self.at = self.y['MUSICV' if title else 'SOUND']; self.m.port7ffd = 0x51; self.m.regs.sp = 0xBF40; self.n = 0; self.ev = []; self.cost = []; self.m.regs.iff1 = 0
    def tune(self, k): m, y = self.m, self.y; m.write(y['L_MWANT'], bytes([k])); m.write(y['L_MMODE'], b'\xff')
    def effect(self, k): self.m.call(self.y['L_SOUND1'], a=k); self.m.regs.iff1 = 0
    def frame(self):
        m = self.m; m.frame_t = 0; t = m.t; m.log_ports(); m.call(self.at); self.cost.append(m.t - t); self.ev += [(self.n * FRAME + a - t, r, v) for a, r, v in ay.writes(m.port_log)]; self.n += 1
    def samples(self, weights=((1, 1, 1),)): return ay.mix(ay.render(self.ev, 0, self.n * FRAME), weights)
class Model:
    """The same songs directly from the scores.  frames() -> register writes [(T-state, register, value)] of the first n television frames"""
    def __init__(self): self.ins = {k: self.macro(v) for k, v in songs.INSTRUMENTS.items()}
    @staticmethod
    def macro(s):
        out, loop = [], 0
        for w in s.split():
            if w == '[': loop = len(out)
            else: out.append(('jump', loop) if w == ']' else ('end',) if w == '.' else ('mix', 'T' in w, 'N' in w) if w in ('T', 'N', 'TN', 'X') else ('rel', int(w)) if w[0] in '+-' else ('vol', *map(int, (w[1:] + '*1').split('*')[:2])) if w[0] == 'v'
                             else ('wait', int(w[2:])) if w[0] == 'w' else ('buzz', int(w[5:])) if w[:5] == 'buzz:' else ({'n': 'noise', 'p': 'abs', '~': 'off'}[w[0]], int(w[1:])))
        return out
    def frames(self, song, n):
        parts, loop = music.score(song); seq = [(sp, [r[i] for r in R]) for sp, R in parts for i in range(len(R[0]))]; back = sum(len(R[0]) for _, R in parts[:loop]); ev = []; mix = 0x3F; f = 0; i = 0
        ch = [dict(wait=1 << 30, mac=[('end',)], pc=0, note=0, per=1) for _ in range(3)]
        while f < n:
            sp, row = seq[i]; i = i + 1 if i + 1 < len(seq) else back
            for c, e in zip(ch, row):
                if e is None: continue
                c.update(wait=1, pc=0, mac=[('vol', 0, 1), ('end',)] if e[0] == 'off' else self.ins[e[0]])
                if e[0] != 'off' and e[1] is not None: c['note'] = e[1]
            for _ in range(sp):
                t = f * FRAME; w = lambda r, v: ev.append((t, r, v & 255))
                for k, c in enumerate(ch):
                    c['wait'] -= 1
                    while c['wait'] == 0:
                        o = c['mac'][c['pc']]; c['pc'] += 1; q = o[0]
                        if q == 'vol': w(8 + k, o[1]); c['wait'] = o[2]
                        elif q == 'wait': c['wait'] = o[1]
                        elif q == 'end': c['pc'] -= 1; c['wait'] = 1 << 30
                        elif q == 'jump': c['pc'] = o[1]
                        elif q == 'mix': b = 1 << k; mix = mix & ~(9 * b) | (0 if o[1] else b) | (0 if o[2] else 8 * b); w(7, mix)
                        elif q == 'noise': w(6, o[1])
                        elif q == 'buzz': e = c['per'] + 8 >> 4; w(11, e); w(12, 0); w(13, o[1]); w(8 + k, 16)
                        else:
                            if q != 'off': c['per'] = o[1] if q == 'abs' else music.PERIODS[c['note'] + o[1]]
                            p = c['per'] + (o[1] if q == 'off' else 0); w(2 * k, p); w(2 * k + 1, p >> 8)
                f += 1
        return ev
def states(ev, n):
    """Registers at the end of every television frame, and how often the envelope has been started"""
    out = np.zeros((n, 15), int); r = [0] * 15; i = 0
    for f in range(n):
        while i < len(ev) and ev[i][0] < (f + 1) * FRAME:
            r[ev[i][1]] = ev[i][2]; r[14] += ev[i][1] == 13; i += 1
        out[f] = r
    return out
def check():
    M = Model()
    for k, s in enumerate(songs.SONGS):
        n = sum(music.length(s)) + 40; p = Player(k == TITLE); p.tune(k); [p.frame() for _ in range(n)]; a, b = states(p.ev, n), states(M.frames(s, n), n); a[:, 7] &= 63; b[:, 7] &= 63; bad = np.argwhere(a != b); c = np.array(p.cost)
        print(f"song {k}: {n} frames, {len(bad)} differences {bad[:3].tolist() if len(bad) else ''}; time {c.mean():.0f} T on average, at most {c.max()}"); assert not len(bad)
if __name__ == "__main__":
    what = sys.argv[1]
    if what == 'song':
        k = int(sys.argv[2]); p = Player(k == TITLE); p.tune(k); [p.frame() for _ in range(int(float(sys.argv[3]) * 50))]; x = p.samples(); c = np.array(p.cost); print(f"{p.n} frames, {c.mean():.0f} T on average, {np.sort(c)[-p.n // 100]:.0f} T for the slowest hundredth, at most {c.max()} T; loudness {x.std():.3f}, peak {abs(x).max():.2f}"); ay.save(sys.argv[4], x)
    elif what == 'effect':
        out = []
        for k in (sys.argv[2].split(',') if sys.argv[2] != 'all' else music.EFFECTS):
            q = Player(); q.effect(list(music.EFFECTS).index(k)); [q.frame() for _ in range(60)]; x = q.samples(); e = [float(np.sqrt((x[i:i + 1764, 0] ** 2).mean())) for i in range(0, len(x) - 1764, 1764)]; print(f"{k:10s} at most {max(q.cost):4d} T; loudness every 0.04 s: " + ' '.join(f'{v * 100:2.0f}' for v in e[:20])); out.append(x)
        ay.save(sys.argv[3], np.concatenate(out))
    elif what == 'check': check()
