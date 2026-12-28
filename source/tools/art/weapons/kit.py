"""Small helpers for the hand-finished pictures: text maps + colour maps -> picture."""
from lib import *
def rows(t): return t.strip('\n').split('\n')
def bars(t):
    """puts '|' between the cells of a text map (for reading and editing)"""
    return '\n'.join(l[:3] + '|'.join(l[3:].replace('|', '')[i:i + 8] for i in range(0, len(l[3:].replace('|', '')), 8)) for l in rows(t))
def merge(art, *parts):
    """text parts (with row numbers, from column x0 on) over a text map: only their '#' count"""
    d = {l[:2]: list(l[3:].replace('|', '')) for l in rows(art)}
    for x0, t in parts:
        for l in rows(t):
            q = d.setdefault(l[:2], ['.'] * 32)
            for i, k in enumerate(l[3:].replace('|', '')):
                if k == '#': q[x0 + i] = '#'
    return '\n'.join(n + ' ' + ''.join(d[n]) for n in sorted(d))
def flip(t): return '\n'.join(l[::-1] for l in rows(t))
def sym(t):
    """left half (32 columns) -> whole width"""
    out = []
    for i, l in enumerate(rows(t)): assert len(l) == 32, (i, len(l), l); out.append(l + l[::-1])
    return '\n'.join(out)
def paint(cmap, art):
    """'#' = first colour of the cell, '.' = second one (black if there is none); every line of art: number of the row, blank, 64 pixels (or 32: mirrored)"""
    m = cellmap(cmap); a = np.zeros((H, W, 3), np.uint8)
    for r in range(7):
        for c in range(8): a[r * 8:r * 8 + 8, c * 8:c * 8 + 8] = COL[m[r][c][1]]
    bad = [l for l in rows(art) if len(l.split(' ', 1)[1].replace('|', '')) not in (32, 64) or any(len(q) != 8 for q in l.split(' ', 1)[1].split('|')) and '|' in l]
    if bad: raise SystemExit('wrong length:\n' + '\n'.join(f"{l}   {[len(q) for q in l.split(' ', 1)[1].split('|')]}" for l in bad))
    for l in rows(art):
        n, l = l.split(' ', 1); y = int(n); l = l.replace('|', ''); l = l + l[::-1] if len(l) == 32 else l
        for x, k in enumerate(l):
            if k == '#': a[y, x] = COL[m[y >> 3][x >> 3][0]]
    return a
def patch(a, x, y, t, ink, paper='.'):
    """text block over the picture: '#' ink, '.' paper, blank = leave"""
    a = a.copy()
    for j, l in enumerate(rows(t)):
        for i, k in enumerate(l):
            if 0 <= y + j < H and 0 <= x + i < W and k in '#.': a[y + j, x + i] = COL[ink if k == '#' else paper]
    return a
def look(items, name, z=12, cols=3, bg=None):
    """big view with cell lines + the mock view at 3x"""
    os.makedirs('tmp', exist_ok=True); view(items, f'tmp/{name}.png', z=z, cols=cols); sc = [scene(a)[48:] for _, a in items]; k = 3; sc += [np.zeros_like(sc[0])] * (-len(sc) % k)
    g = np.vstack([np.hstack(sc[i:i + k]) for i in range(0, len(sc), k)]); Image.fromarray(g).resize((g.shape[1] * 3, g.shape[0] * 3), Image.NEAREST).save(f'tmp/{name}_3x.png')
def cellcheck(a, name=''):
    """more than two colours or normal beside bright in a cell?"""
    bad = []
    for r in range(7):
        for c in range(8):
            q = {tuple(int(v) for v in p) for p in a[r * 8:r * 8 + 8, c * 8:c * 8 + 8].reshape(-1, 3)}; lit = [p for p in q if any(p)]
            if len(q) > 2 or len({max(p) for p in lit}) > 1: bad.append((c, r, len(q)))
    if bad: print(name, 'CELL CONFLICT', bad)
    return not bad
def repaint(a, cmap, art):
    """new picture out of the idle one: only the cells named in cmap ('-' = keep) are painted from the text map (rows that are missing in it are empty)"""
    m = [l.split() for l in rows(cmap)]; m += [['-'] * 8] * (7 - len(m)); full = '\n'.join(' '.join('.' if k == '-' else k for k in l) for l in m); n = paint(full, art); a = a.copy()
    for r in range(7):
        for c in range(8):
            if m[r][c] != '-': q = np.s_[r * 8:r * 8 + 8, c * 8:c * 8 + 8]; a[q] = n[q]
    return a
def untext(a, cmap, r0=0, r1=6):
    """the way back: picture -> text map for the cells of cmap"""
    m = [l.split() for l in rows(cmap)]; m += [['-'] * 8] * (7 - len(m)); out = []
    for y in range(r0 * 8, r1 * 8 + 8):
        l = []
        for c in range(8):
            k = m[y >> 3][c]; q = a[y, c * 8:c * 8 + 8]
            l.append('        ' if k == '-' else ''.join('#' if (p == COL[k[0]]).all() and any(COL[k[0]]) else '.' for p in q))
        out.append(f'{y:02d} ' + '|'.join(l))
    return '\n'.join(out)
def iron(a, idle=None, ink='w'):
    """black iron: of every plate only the two upper rows stay lit, the third one is half lit, the rest is black (cells that are the same as in the idle picture stay the same)"""
    o = a.copy(); m = (a == np.array(COL[ink])).all(2); up = np.zeros(m.shape, int); y, x = np.mgrid[0:H, 0:W]
    for j in range(H): up[j] = np.where(m[j], (up[j - 1] if j else 0) + 1, 0)
    o[m & ((up > 3) | (up == 3) & ((x + y) % 2 == 0))] = 0
    if idle is not None:
        for r in range(7):
            for c in range(8):
                q = np.s_[r * 8:r * 8 + 8, c * 8:c * 8 + 8]
                if (a[q] == idle[q]).all(): o[q] = idle[q]
    return o
