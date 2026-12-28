"""Shared tools for the monsters and pick-ups of HELLMOON.

Real pixels.  A monster is designed on a canvas of 64 x 64 real pixels; its feet stand on row 56, its head may reach row 8, so it is
48 rows high, and only columns 7..56 exist in the master (50 pixels).  One real pixel is 5.07 master pixels wide and 4.67 lines high:
exactly one Spectrum pixel at the second largest of the eight sizes, half a one two sizes further away, and so on.
Two real rows make one row of the engine, four rows make one at the middle distances: eyes and other important things start on row 8 + 4 * n.
A pick-up is designed on 32 x 32 real pixels: rows 4..27 (24 rows of 4 lines) and columns 4..27 (3.56 master pixels each)."""
import os, sys
for _v in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS'): os.environ.setdefault(_v, '1')     # small matrices: one thread is much faster
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'engine'))
import art, sprites as SP
HERE = os.path.dirname(os.path.abspath(__file__)); P = lambda *n: os.path.join(HERE, *n)
MW, MH = 256, 224; IW, IH = 128, 96
KX = 4 / 2 ** (1 / 6) / (round(256 * 192 / 224 * art.CREATURE_WIDTH / 2) * 2 / 256)     # master pixels per real pixel across: monsters
IX = 4 / 2 ** (1 / 6)                                                                    # the same for pick-ups
# ---------------------------------------------------------------- real pixels -> master
def spread(n, edges):
    """matrix [len(edges) - 1][n]: how much of master cell j lies in real cell i"""
    m = np.zeros((len(edges) - 1, n))
    for i in range(len(edges) - 1):
        a, b = edges[i], edges[i + 1]
        for j in range(max(0, int(np.floor(a))), min(n, int(np.ceil(b)))): m[i, j] = max(0, min(b, j + 1) - max(a, j))
    return m
def master(g, hard=False):
    """g: float [48][64] in 0..1 (rows 8..55 of the canvas) -> uint8 [224][256]"""
    X = spread(MW, 128 + (np.arange(65) - 32) * KX); Y = spread(MH, np.arange(49) * MH / 48)
    a = Y.T @ g @ X; a = np.where(a > .5, 1., 0.) if hard else a; return np.clip(np.round(a * 255), 0, 255).astype(np.uint8)
def master_item(g):
    """g: float [24][32] -> uint8 [96][128]"""
    X = spread(IW, 64 + (np.arange(33) - 16) * IX); Y = spread(IH, np.arange(25) * 4.); return np.clip(np.round(Y.T @ g @ X * 255), 0, 255).astype(np.uint8)
# ---------------------------------------------------------------- the same, but fitted to the dither pattern of the engine
_F = {}
def _get(item):
    """the loader's smoothing as matrices (columns first, then lines, both cut off at 0 and 1; pick-ups are not smoothed), and by size: rows, columns, columns of the ideal way"""
    if item in _F: return _F[item]
    mw, mh, n = (IW, IH, 32) if item else (MW, MH, 64); h = mh if item else art.CREATURE_ROWS * 8; H, V, out = np.eye(mw), np.eye(mh), []
    if not item:
        w = round(MW * h / MH * art.CREATURE_WIDTH / 2) * 2; f = lambda n, m: np.asarray(Image.fromarray(np.eye(n, dtype=np.float32)).resize((m, n), Image.LANCZOS), float).T
        H = np.zeros((MW, MW)); x = (MW - w) // 2; H[x:x + w] = f(MW, w); V = f(MH, h)
    over = lambda e, n: np.array([[max(0, min(q, j + 1) - max(p, j)) for j in range(n)] for p, q in zip(e[:-1], e[1:])])
    for lv in range(6):
        z = 2 ** ((4 - 3 * lv) / 6); m = 1 << (lv >> 1); e = (np.arange(97) - 48) * 4 / z     # the edges of the screen pixels, in texels from the middle
        out.append((np.repeat(np.eye(h // 8 // m), 8 * m, axis=1) / (8 * m), over(np.clip(e + mw / 2, 0, mw), mw) * z / 4, m, over(np.clip(e / IX + n / 2, 0, n), n) * IX * z / 4))
    _F[item] = H, V, out; return _F[item]
isitem = lambda g: g.shape == (24, 32)
def ideal(g): return [g[::2].reshape(-1, m, g.shape[1]).mean(axis=1) @ I.T for _, _, m, I in _get(isitem(g))[2]]     # grey values of the drawing itself at the sizes 0..5
def seen(v):
    """the same values after loader and engine; v: master 0..1"""
    H, V, F = _get(v.shape == (IH, IW)); q = np.clip(V @ np.clip(v @ H.T, 0, 1), 0, 1); return [A @ q @ S.T for A, S, _, _ in F]
def wanted(g):
    """per size and scan line: should the screen pixel be white (1) or black (-1)?  Like the dither pattern of the engine, but at the nearest size, whose pixels do not
    meet the drawing's pixels, an edge between pure black and pure white is given to the nearer side, so that it becomes smooth instead of toothed"""
    out = []; pure = ((g[::2] == 0) | (g[::2] == 1)).astype(float); I = (_get(isitem(g))[2][0][3] > 0) * 1.; clean = (pure @ I.T) >= I.sum(axis=1) - 1e-9
    for lv, W in enumerate(ideal(g)): T = [np.where(W > np.tile(D, 12), 1., -1.) for D in SP.DITH]; out.append([np.where(clean, np.where(W >= .5 - 1e-6, 1., -1.), t) for t in T] if lv == 0 else T)
    return out
def fitted(g, steps=800, weight=(.02, 2, 2, 2, .5, .5), value=(.25, 1, 2, 2, .5, .5), margin=.02):
    """The same as master() and master_item(), but the edges are moved by fractions of a pixel until, after the loader's smoothing and the engine's scaling, every grey
    value lies on the right side of its dither threshold (by `margin`), as far as possible, at the sizes 0..5.  Without this the gaps and edges get stray dots.
    weight: pull of each size, value: how bad one wrong dot is there"""
    item = isitem(g); H, V, F = _get(item); n = lambda a: np.linalg.norm(a, 2) ** 2; T = [np.tile(D, 12) for D in SP.DITH]; want = wanted(g)
    M = Y = (master_item if item else master)(g) / 255.; k = 1 / (2 * n(H) * n(V) * sum(u * n(A) * n(S) for u, (A, S, _, _) in zip(weight, F))); q = 1.; best = (1e9, M)
    for i in range(steps):
        a = Y @ H.T; b = np.clip(a, 0, 1); c = V @ b; d = np.clip(c, 0, 1); G = 0; loss = 0
        for u, v, (A, S, _, _), s in zip(weight, value, F, want):
            p = A @ d @ S.T; e = sum(-w * np.maximum(0, np.minimum(margin, np.where(w > 0, 1 - t, t)) - w * (p - t)) for w, t in zip(s, T)); loss += v * sum((w * (p - t) <= 0).sum() for w, t in zip(s, T)); G = G + u * A.T @ e @ S
        if loss < best[0]: best = (loss, Y)
        G = V.T @ (G * ((c > 0) & (c < 1) | (c <= 0) & (G < 0) | (c >= 1) & (G > 0))); G = (G * ((a > 0) & (a < 1) | (a <= 0) & (G < 0) | (a >= 1) & (G > 0))) @ H
        N = np.clip(Y - k * G, 0, 1); p = (1 + (1 + 4 * q * q) ** .5) / 2; Y = np.clip(N + (q - 1) / p * (N - M), 0, 1); M, q = N, p
    return np.round(best[1] * 255).astype(np.uint8)
def dots(a, g):
    """scan line pixels that differ from the wanted picture, sizes 0..5"""
    return [int(sum(((p > np.tile(D, 12)) != (w > 0)).sum() for D, w in zip(SP.DITH, W))) for p, W in zip(seen(a / 255.), wanted(g))]
# ---------------------------------------------------------------- what the engine makes of it (the same steps as in check_art.py)
def engine(a):
    im = Image.fromarray(a)
    if im.size == (256, 224):
        h = art.CREATURE_ROWS * 8; w = round(256 * h / 224 * art.CREATURE_WIDTH / 2) * 2; q = np.zeros((h, 256)); x = (256 - w) // 2
        q[:, x:x + w] = np.asarray(im.resize((w, h), Image.LANCZOS), float) / 255; t = q.reshape(art.CREATURE_ROWS, 8, 256).mean(axis=1); g = .7
    else: t = (np.asarray(im, float) / 255).reshape(12, 8, 128).mean(axis=1); g = .85
    t = np.vstack([np.zeros((32 - len(t), 256)), np.pad(t, ((0, 0), ((256 - t.shape[1]) // 2,) * 2))]); return SP.make(t, g)
def cost(S): return sum(len(SP.pack(Q)) for Q in S.values())
def columns(S, sh=0): return [len(S[l, sh].cols) for l in range(8)]
def paint(S, lv, sh=0, ink=(255, 255, 255), w=None, back='wall', rows=None):
    """The thing at its true size on a stand-in for wall and floor -> RGB array, two lines of floor below its feet"""
    Q = S[lv, sh]; m = lv >> 1; k = 2 ** ((4 - 3 * lv) / 6 + m); hh = int(round((32 >> m) * k)) * 2; w = w or 104; H = rows or hh + 6; a = np.zeros((H, w, 3), np.uint8); yy, xx = np.mgrid[0:H, 0:w]
    base = H - 4 - hh; hor = H - 4 - int(hh * .5)
    if back == 'wall':
        a[(yy < hor) & ((yy + 1) % 8 > 0) & (((xx + (yy // 8) * 6) % 16) > 0) & ((xx + yy * 2) % 4 == 0)] = (205, 0, 0); a[(yy >= hor) & ((xx + 2 * yy) % 4 == 0)] = (205, 0, 0)
    left = w // 2 + SP.left_of(lv) - 4 * sh + 8 * Q.left
    for c, (top, end, by) in enumerate(Q.cols):
        for r in range(top, end):
            for y in range(int(round(r * k)) * 2, int(round((r + 1) * k)) * 2):
                bits = np.unpackbits(by[r][y & 1:(y & 1) + 1]); x = left + c * 8
                if 0 <= x and x + 8 <= w and 0 <= y + base < H: a[y + base, x:x + 8] = np.where(bits[:, None], ink, 0)
    return a
WIDTHS = {0: 80, 1: 64, 2: 48, 3: 40, 4: 32, 5: 24}
def strip(a, ink=(255, 255, 255), levels=(0, 1, 2, 3, 5), z=4, back='wall', sh=0, item=False):
    S = engine(a); ims = [paint(S, l, sh, ink, WIDTHS[l] if not item else WIDTHS[l] // 2 + 16, back) for l in levels]
    if item: ims = [i[-(len(i) // 2 + 4):] for i in ims]
    H = max(len(i) for i in ims); W = Image.new('RGB', (sum(i.shape[1] + 4 for i in ims) * z, H * z), (60, 60, 60)); x = 0
    for i in ims: W.paste(Image.fromarray(i).resize((i.shape[1] * z, len(i) * z), Image.NEAREST), (x, (H - len(i)) * z)); x += (i.shape[1] + 4) * z
    return W
def label(im, text):
    W = Image.new('RGB', (im.width, im.height + 14), (60, 60, 60)); W.paste(im, (0, 14)); ImageDraw.Draw(W).text((2, 1), text, fill=(255, 255, 255)); return W
def stack(ims, path=None, cols=1, gap=6):
    rows = [ims[i:i + cols] for i in range(0, len(ims), cols)]; W = Image.new('RGB', (max(sum(i.width + gap for i in r) for r in rows), sum(max(i.height for i in r) + gap for r in rows)), (60, 60, 60)); y = 0
    for r in rows:
        x = 0
        for i in r: W.paste(i, (x, y)); x += i.width + gap
        y += max(i.height for i in r) + gap
    if path: W.save(path)
    return W
def big(g, z=8, grid=True, step=4):
    """real pixels enlarged, with ticks every four rows and columns"""
    a = np.clip(np.asarray(g, float) * 255, 0, 255).astype(np.uint8); im = Image.fromarray(a).convert('RGB').resize((a.shape[1] * z, a.shape[0] * z), Image.NEAREST)
    if grid:
        d = ImageDraw.Draw(im)
        for y in range(0, a.shape[0] + 1, step): d.line([(0, y * z), (im.width, y * z)], fill=(0, 90, 140))
        for x in range(0, a.shape[1] + 1, step): d.line([(x * z, 0), (x * z, im.height)], fill=(0, 90, 140) if x != a.shape[1] // 2 else (200, 0, 0))
        for y in range(0, a.shape[0], step): d.text((1, y * z), str(y), fill=(0, 255, 0))
        for x in range(0, a.shape[1], step): d.text((x * z + 1, 1), str(x), fill=(255, 200, 0))
    return im
# ---------------------------------------------------------------- drawing templates
class Canvas:
    """White on black; every new part gets a black edge of `gap` pixels, so that parts stay apart"""
    S = 8
    def __init__(self, w=64, h=64): self.w, self.h = w, h; self.m = np.zeros((h, w), bool)
    def poly(self, pts, wd=None, mirror=False):
        im = Image.new('L', (self.w * self.S, self.h * self.S)); d = ImageDraw.Draw(im); q = [(x * self.S, y * self.S) for x, y in pts]
        if wd is None: d.polygon(q, fill=255)
        else:
            wd = wd if isinstance(wd, (list, tuple)) else [wd] * len(q)
            for i in range(len(q) - 1):
                (x0, y0), (x1, y1) = q[i], q[i + 1]; n = 40
                for k in range(n + 1): t = k / n; x, y, r = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, (wd[i] + (wd[i + 1] - wd[i]) * t) * self.S / 2; d.ellipse([x - r, y - r, x + r, y + r], fill=255)
        a = np.asarray(im.resize((self.w, self.h), Image.BOX)) > 127; return a | a[:, ::-1] if mirror else a
    @staticmethod
    def grow(a, n=1):
        for _ in range(n): b = a.copy(); b[1:] |= a[:-1]; b[:-1] |= a[1:]; b[:, 1:] |= a[:, :-1]; b[:, :-1] |= a[:, 1:]; a = b
        return a
    def add(self, pts, wd=None, gap=1, mirror=False): a = self.poly(pts, wd, mirror) if not isinstance(pts, np.ndarray) else pts; self.m &= ~self.grow(a, gap) if gap else True; self.m |= a; return a
    def cut(self, pts, wd=None, mirror=False): a = self.poly(pts, wd, mirror) if not isinstance(pts, np.ndarray) else pts; self.m &= ~a; return a
    def save(self, name, z=16): Image.fromarray(np.where(self.m, 255, 0).astype(np.uint8)).convert('RGB').resize((self.w * z, self.h * z), Image.NEAREST).save(P('tpl', name + '.png'), optimize=True)
def curve(pts, n=8):
    """Catmull-Rom spline through the points"""
    p = np.array(pts, float); p = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]]); out = []
    for i in range(1, len(p) - 2):
        for t in np.arange(n) / n: out.append(tuple(.5 * (2 * p[i] + (p[i + 1] - p[i - 1]) * t + (2 * p[i - 1] - 5 * p[i] + 4 * p[i + 1] - p[i + 2]) * t ** 2 + (3 * p[i] - p[i - 1] - 3 * p[i + 1] + p[i + 2]) * t ** 3)))
    return out + [tuple(p[-2])]
# ---------------------------------------------------------------- pictures of the image model: one block per real pixel
def read(path, w=64, h=64):
    im = Image.open(path).convert('L'); a = np.asarray(im, float); bx, by = im.width / w, im.height / h
    return np.array([[np.median(a[int((y + .3) * by):int((y + .7) * by) + 1, int((x + .3) * bx):int((x + .7) * bx) + 1]) for x in range(w)] for y in range(h)]) / 255
def gridsize(path):
    """in how many real pixels did the model really draw?  -> share of edges that lie on a grid of 64, of 128"""
    a = np.asarray(Image.open(path).convert('L'), float) > 128; e = np.flatnonzero((a[:, 1:] != a[:, :-1]).sum(axis=0) > 3) + 1; n = (a[:, 1:] != a[:, :-1]).sum(axis=0); tot = n.sum()
    return [round(sum(n[k * s - 1 + d] for k in range(1, 1024 // s) for d in (-1, 0, 1)) / tot, 2) for s in (16, 8)]
# ---------------------------------------------------------------- pictures written down by hand: one letter per real pixel, one line per row of the engine
LEVEL = {'#': 1., '.': 0., '+': .5, '-': .25, '*': .75}
def text(t, w=64, rows=24):
    """lines of an even length, centred -> float [rows * 2][64] (a line of text = two real rows); fewer lines stand at the bottom"""
    L = [l.replace(' ', '') for l in t.strip('\n').split('\n')]; n = len(L[0]); g = np.zeros((rows, w)); x = (w - n) // 2
    for i, l in enumerate(L):
        assert len(l) == n and not n & 1, f"line {i}: {len(l)} letters instead of {n}: {l}"
        g[rows - len(L) + i, x:x + n] = [LEVEL[c] for c in l]
    return np.repeat(g, 2, axis=0)
def show(items, path, levels=(0, 1, 2, 3, 4), z=5, k=6, cols=1, width=None, item=False):
    """items: [(name, float [48][64] or [24][32])]"""
    ims = []
    for n, g in items:
        a = master_item(g) if item else master(g)
        if width: x = int(round(width.get(n, 24) * KX)); a[:, :128 - x] = 0; a[:, 128 + x:] = 0
        S = engine(a); ims.append(label(stack([big(g, k), strip(a, levels=levels, z=z, item=item)], cols=2), f"{n}: {cost(S)} bytes  {columns(S)} {columns(S, 1)}"))
    return stack(ims, path, cols=cols)
