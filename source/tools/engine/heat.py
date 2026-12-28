"""How expensive is the view from every place of the level?  Runs the Z80 renderer while the player turns once around on every second map unit.
Doors near the player are open, the others are closed, as in the game.  Without creatures and logic.
usage: heat.py [STEP]      env: VIEW = columns of the view, MAPS=0: only the table"""
from geotest import *
import content as C
from multiprocessing import Pool
VIEW = int(os.environ.get('VIEW', 24))
def job(cells):
    s, E, m, y, org = setup(game=True); v0 = 16 - VIEW // 2; out = []
    m.write(y['VBT'], bytes([192 if v0 <= c < 32 - v0 else 1 for c in range(32)])); m.write(y['VX1'], bytes([8 * v0, 256 - 8 * v0])); n = 0
    for cx, cy, sec in cells:
        x, yy = cx * 32 + 17, cy * 32 + 17; T = []; sec = s[sec].real
        for d in s:
            if d.door: near = all(abs(sum(p[k] for p in d.poly) // 2 - q) <= C.DOORDIST for k, q in ((0, cx), (1, cy))); d.ceil = d.top if near else d.low
        put_heights(s, m, y)
        for th in range(0, 256 + 12, 6): place(m, y, x, yy, th & 255, s[sec].floor + 11, sec, n & 1); n += 1; g = m.call(y['GEO'], 900000); d_ = m.call(y['DRAWF'], 900000); T.append((g, d_))
        out.append((cx, cy, sec, T[2:]))
    return out
if __name__ == "__main__":
    step = int(sys.argv[1]) if len(sys.argv) > 1 else 2; v, s = C.level(); g = C.grid(v, s); free = lambda x, y_: g[y_ * 128 + x] < 255
    cells = [(x, y_, g[y_ * 128 + x]) for y_ in range(1, 63, step) for x in range(1, 127, step) if all(free(x + a, y_ + b) for a in (-1, 0, 1) for b in (-1, 0, 1))]
    with Pool(4) as p: res = [q for part in p.map(job, [cells[i::4] for i in range(4)]) for q in part]
    rooms = {}; M = {}
    for x, y_, sec, T in res: t = [a + b for a, b in T]; rooms.setdefault(sec, []).extend(T); M[x, y_] = (sum(t) / len(t), max(t))
    if os.environ.get('MAPS') != '0':
        for k, name in ((0, 'average'), (1, 'worst direction')):
            print(f"--- {name}, in units of 10000 T"); xs = sorted({q[0] for q in M}); print('\n'.join(f"{y_:2d} " + ''.join(f"{M[x, y_][k] / 1e4:3.0f}" if (x, y_) in M else '  .' for x in range(min(xs), max(xs) + 1, step)) for y_ in sorted({q[1] for q in M}, reverse=True)))
    al = []
    for sec, T in sorted(rooms.items()): t = sorted(a + b for a, b in T); al += t; print(f"{s[sec].name:9s} {len(t) // 43:4d} places  average {sum(t) // len(t):6d} (geometry {sum(a for a, _ in T) // len(T):6d} draw {sum(b for _, b in T) // len(T):6d})  90% {t[len(t) * 9 // 10]:6d}  worst {t[-1]:6d}")
    al.sort(); print(f"ALL       average {sum(al) // len(al)}  50% {al[len(al) // 2]}  90% {al[len(al) * 9 // 10]}  98% {al[len(al) * 98 // 100]}")
