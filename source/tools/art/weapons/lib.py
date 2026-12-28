"""Tools for the weapons of the player: 64 x 56 pixels, 8 x 7 cells, at most two colours per cell.
Pic      a canvas of RGB pixels with shapes (drawn 8 times finer, then thresholded: hard pixels, no grey)
fit      any 64 x 56 picture -> exact Spectrum colours, with a colour map (one letter per cell: small = normal, capital = bright;
         a cell written as two letters "WY" holds white on yellow instead of white on black)
report   heights of the columns, number of cells, pixels that come closer than 2 to the outer edge of the used cells
view     enlarged picture with cell lines and numbers for working on single pixels"""
import os
import numpy as np
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__))
W, H, S = 64, 56, 8
COL = {'.': (0, 0, 0), 'k': (0, 0, 0)}
for _i, _c in enumerate('brmgcyw', 1): COL[_c] = tuple(205 * (_i >> s & 1) for s in (1, 2, 0)); COL[_c.upper()] = tuple(255 * (_i >> s & 1) for s in (1, 2, 0))

def cellmap(text):
    """rows separated by newlines or '/', cells by blanks or (if there are none) one letter each -> 7 x 8 list of (ink, paper)"""
    rows = [l.strip() for l in text.replace('/', '\n').strip().split('\n') if l.strip()]; out = []
    for l in rows:
        q = l.split() if ' ' in l else list(l); assert len(q) == 8, l
        out.append([(c[0], c[1] if len(c) > 1 else '.') for c in q])
    assert len(out) == 7, len(out); return out

def poly(pts):
    im = Image.new('L', (W * S, H * S)); ImageDraw.Draw(im).polygon([(x * S, y * S) for x, y in pts], fill=255); return np.asarray(im.resize((W, H), Image.BOX)) > 127
def line(pts, wd):
    """thick line; wd: one width or one per point"""
    im = Image.new('L', (W * S, H * S)); d = ImageDraw.Draw(im); wd = wd if isinstance(wd, (list, tuple)) else [wd] * len(pts)
    for i in range(len(pts) - 1):
        (x0, y0), (x1, y1) = pts[i], pts[i + 1]; n = int(max(abs(x1 - x0), abs(y1 - y0)) * 4) + 1
        for k in range(n + 1): t = k / n; x, y, r = (x0 + (x1 - x0) * t) * S, (y0 + (y1 - y0) * t) * S, (wd[i] + (wd[i + 1] - wd[i]) * t) * S / 2; d.ellipse([x - r, y - r, x + r, y + r], fill=255)
    return np.asarray(im.resize((W, H), Image.BOX)) > 127
def ell(cx, cy, rx, ry, rot=0):
    y, x = np.mgrid[0:H * S, 0:W * S]; x = (x + .5) / S - cx; y = (y + .5) / S - cy; a = np.radians(rot); u, v = x * np.cos(a) + y * np.sin(a), -x * np.sin(a) + y * np.cos(a)
    m = (u / rx) ** 2 + (v / ry) ** 2 <= 1; return m.reshape(H, S, W, S).mean((1, 3)) > .5
def curve(pts, n=12, closed=False):
    """smooth curve through the points (Catmull-Rom)"""
    p = [np.array(q, float) for q in pts]; p = [p[-1]] + p + [p[0], p[1]] if closed else [2 * p[0] - p[1]] + p + [2 * p[-1] - p[-2]]; out = []
    for i in range(1, len(p) - 2):
        a, b, c, d = p[i - 1:i + 3]
        for k in range(n): t = k / n; out.append(tuple(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)))
    if not closed: out.append(tuple(p[-2]))
    return out
def grow(m, n=1, diag=True):
    for _ in range(n):
        g = m.copy(); g[1:] |= m[:-1]; g[:-1] |= m[1:]; g[:, 1:] |= m[:, :-1]; g[:, :-1] |= m[:, 1:]
        if diag: g[1:, 1:] |= m[:-1, :-1]; g[:-1, :-1] |= m[1:, 1:]; g[1:, :-1] |= m[:-1, 1:]; g[:-1, 1:] |= m[1:, :-1]
        m = g
    return m
def mirror(m): return m[:, ::-1]

class Pic:
    def __init__(s, a=None): s.a = np.zeros((H, W, 3), np.uint8) if a is None else np.asarray(a, np.uint8).copy()
    def copy(s): return Pic(s.a)
    def add(s, m, c, gap=1, clip=None):
        """part in front of everything so far, with a black edge of 'gap' pixels around it"""
        if clip is not None: m = m & clip
        if gap: s.a[grow(m, gap, gap > 1)] = 0
        s.a[m] = COL[c]; return s
    def cut(s, m): s.a[m] = 0; return s
    def put(s, m, c): s.a[m] = COL[c]; return s
    def stamp(s, x, y, text, **colours):
        """letters are colours ('#' = colour given as hash=, '.' = black), anything else stays"""
        h = colours.get('hash', 'W')
        for j, l in enumerate(text.strip('\n').split('\n')):
            for i, k in enumerate(l):
                k = h if k == '#' else k
                if k in COL and 0 <= x + i < W and 0 <= y + j < H: s.a[y + j, x + i] = COL[k]
        return s

def fit(a, cmap):
    """every pixel takes the nearer one of the two colours of its cell"""
    a = np.asarray(a, float); out = np.zeros((H, W, 3), np.uint8)
    for r in range(7):
        for c in range(8):
            q = np.s_[r * 8:r * 8 + 8, c * 8:c * 8 + 8]; i, p = (np.array(COL[k], float) for k in cmap[r][c])
            if (i == p).all(): out[q] = i; continue
            if not p.any(): on = a[q].max(2) > 118          # on black: every lit pixel counts, whatever its colour
            else: on = ((a[q] - i) ** 2).sum(2) < ((a[q] - p) ** 2).sum(2)
            out[q] = np.where(on[..., None], i, p)
    return out
def read(path, w=64, h=64, top=8):
    """picture of the image model, one block per pixel -> the lower 56 rows, median of the middle of every block"""
    im = Image.open(path).convert('RGB'); a = np.asarray(im).astype(float); bx, by = im.width / w, im.height / h
    q = np.array([[np.median(a[int((y + .3) * by):int((y + .7) * by) + 1, int((x + .3) * bx):int((x + .7) * bx) + 1].reshape(-1, 3), axis=0) for x in range(w)] for y in range(h)]); return q[top:top + H]

def heights(a): return [max((7 - i for i in range(7) if a[i * 8:i * 8 + 8, c * 8:c * 8 + 8].any()), default=0) for c in range(8)]
def used(h): u = np.zeros((H, W), bool); [u.__setitem__(np.s_[(7 - n) * 8:, c * 8:c * 8 + 8], n > 0) for c, n in enumerate(h) if n]; return u
def close(a, n=2):
    """lit pixels nearer than n to the outer edge of the used cells (the bottom edge does not count)"""
    lit = a.any(2); u = np.pad(used(heights(a)), n); u[-n:] = u[-n - 1]; return lit & grow(~u, n)[n:-n, n:-n]
def changed(a, idle):
    """cells that a further picture costs (as counted by check_art.py)"""
    ha, hi = heights(a), heights(idle); return [(c, r) for c in range(8) for r in range(7 - ha[c], 7) if r < 7 - hi[c] or (a[r * 8:r * 8 + 8, c * 8:c * 8 + 8] != idle[r * 8:r * 8 + 8, c * 8:c * 8 + 8]).any()]
def report(name, a, idle=None):
    h = heights(a); y, x = np.nonzero(close(a)); print(f"{name}: heights {h} = {sum(h)}" + (f", changed {len(changed(a, idle))}" if idle is not None else '') + f"; {len(x)} pixels near the edge " + ' '.join(f"{i},{j}" for i, j in list(zip(x, y))[:14]))

def view(items, path, z=12, cols=3, grid=True):
    """items: list of (name, array 56 x 64 x 3)"""
    cw, ch = 64 * z + 34, 56 * z + 30; n = len(items); rows = (n + cols - 1) // cols; im = Image.new('RGB', (cw * min(cols, n), ch * rows), (70, 70, 70)); d = ImageDraw.Draw(im)
    for k, (name, a) in enumerate(items):
        x0, y0 = k % cols * cw + 26, k // cols * ch + 16; im.paste(Image.fromarray(np.asarray(a, np.uint8)).resize((64 * z, 56 * z), Image.NEAREST), (x0, y0))
        if grid:
            for i in range(9): d.line([(x0 + i * 8 * z, y0), (x0 + i * 8 * z, y0 + 56 * z)], fill=(0, 110, 160))
            for i in range(8): d.line([(x0, y0 + i * 8 * z), (x0 + 64 * z, y0 + i * 8 * z)], fill=(0, 110, 160))
        for i in range(0, 64, 4): d.text((x0 + i * z, y0 - 11), str(i), fill=(220, 220, 120))
        for i in range(0, 56, 4): d.text((x0 - 16, y0 + i * z), str(i), fill=(220, 220, 120))
        d.text((x0 + 4, y0 + 56 * z + 1), name, fill=(255, 255, 255))
    im.save(path)

def scene(a, floor=(205, 0, 0), wall=(205, 205, 205), box=True):
    """mock view of 192 x 128: grey wall, red dithered floor, the weapon at the bottom in the middle, opaque from the first used cell of every column down"""
    v = np.zeros((128, 192, 3), np.uint8); y, x = np.mgrid[0:128, 0:192]
    v[(y >= 64) & ((x + 2 * (y & 1)) % 4 == 0)] = floor; st = (y >= 20) & (y < 64); brick = ((y - 20) % 11 == 0) | ((x + ((y - 20) // 11 % 2) * 12) % 24 == 0); v[st & ((x + y) % 2 == 0) & ~brick] = wall
    u = used(heights(a)); p = v[72:, 64:128]; p[u] = a[u]; return v
def text(a):
    """the picture as letters, for patches"""
    inv = {v: k for k, v in COL.items() if k != 'k'}; return '\n'.join(''.join(inv[tuple(int(i) for i in p)] for p in l) for l in a)
def save(a, name): Image.fromarray(np.asarray(a, np.uint8)).save(os.path.join(HERE, name), optimize=True)
def load(name): return np.asarray(Image.open(os.path.join(HERE, name)).convert('RGB')).copy()
def template(a, name, z=16):
    """the picture at the bottom of a square of 64 x 64, enlarged for the image model"""
    q = np.zeros((64, 64, 3), np.uint8); q[8:] = a; Image.fromarray(q).resize((64 * z, 64 * z), Image.NEAREST).save(os.path.join(HERE, name), optimize=True)
