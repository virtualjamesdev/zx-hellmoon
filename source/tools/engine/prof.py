"""Where does the time go?  Profile of the geometry and the draw phase by routine, in T-states per frame.
usage: prof.py path | prof.py SEED FRAMES     (add 'things' for a scene with creatures; TOP=n: number of lines per bank, RANGE=a,b: only frames a..b-1)"""
import re, collections
from geotest import *
def symbols(part, *src):
    lab = [q for f in src for q in re.findall(r"^(\w+):", open(f'{SRC}/{f}.asm').read(), re.M)]; t = {q[0]: int(q[2].rstrip('Hh'), 16) for q in (l.split() for l in open(f'{BUILD}/{part}.sym'))}; return {k: t[k] for k in lab if k in t}
if __name__ == "__main__":
    s, E, m, y, org = setup(); eye = Eye(False); n = 0; G, D = [], []; st = collections.Counter(); cnt = collections.Counter()
    lo_, hi_ = map(int, os.environ.get('RANGE', '0,99999').split(','))    # only these frames count
    crew = 'things' in sys.argv; args = [q for q in sys.argv[1:] if q != 'things']; L = []
    for i, (x, yy, a, sec) in enumerate(poses(s, args)):
        if i == hi_: break
        if i == lo_: m.prof_enable()
        if crew:
            if i % 40 == 0: L = crowd(s, i, E.pictures)
            E.things = by_sector(s, L); put_things(E, m, y)
        sec = max(sec, 0); e = eye(s[sec]); E.frame(x, yy, a, e, sec); place(m, y, x, yy, a, e, sec, E.b)
        g = m.call(y['GEO'], 400000); lp = m.read(y['LISTP'], 2)
        if i < lo_: m.call(y['DRAWF'], 400000); continue
        G.append(g)
        for q in decode(m, y, lp[0] | lp[1] << 8): cnt[re.sub(r'(H_BLK)\d', r'\1n', q[0])] += 1
        D.append(m.call(y['DRAWF'], 400000)); n += 1; st.update(E.st)
    print(f"{n} frames, geometry {sum(G) // n} T, draw {sum(D) // n} T, both {(sum(G) + sum(D)) // n} T = {70908 * 50.02 / ((sum(G) + sum(D)) / n):.1f} fps; per frame:", {k: round(q / n, 1) for k, q in st.items()}); tot = 0; top = int(os.environ.get('TOP', 70))
    for bank, part, src in ((3, 'copy', ('copy',)), (6, 'walk', ('walk',)), (0, 'walls', ('walls', 'things')), (4, 'columns', ('columns',))):
        rows = sorted(((t, k, c) for k, t, c, _ in m.prof_by_symbol(symbols(part, *src), bank=bank) if not k.startswith('<')), reverse=True); tot += sum(q[0] for q in rows)
        print(f"--- bank {bank} {part}: {sum(q[0] for q in rows) // n} T per frame"); print('  '.join(f"{k}:{t // n}/{c / n:.1f}" for t, k, c in rows[:top]))
    lab = {k: a for k, a in y.items() if k.startswith('H_') or k in ('DRAW', 'TRET', 'COLC')}; lab['SCALERS'] = y['SCALERS']; rows = collections.Counter()
    for k, t, c, _ in m.prof_by_symbol(lab, bank=7): rows[re.sub(r'(H_BLK)\d', r'\1n', k)] += t
    print('--- draw'); print('  '.join(f"{k}:{t // n}" for k, t in rows.most_common(20))); print('commands per frame:', {k: round(c / n, 1) for k, c in cnt.most_common()})
