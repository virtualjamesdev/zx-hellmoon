"""Toolbox for the pictures of the screen: exact Spectrum colours, shapes at the true resolution, reading of native pixel art, fitting to the colour cells.
Colour letters: capital = bright (255), small = normal (205):  R r red, M m magenta, W w white, Y y yellow, B b blue;  k = black"""
import os, numpy as np
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__)); os.makedirs(os.path.join(HERE, 'tmp'), exist_ok=True)         # native/: tiles of the image model, one pixel per block; tmp/: previews
def _c(v, r, g, b): return (v * r, v * g, v * b)
PAL = {'k': (0, 0, 0)}
for l, rgb in dict(b=(0, 0, 1), r=(1, 0, 0), m=(1, 0, 1), y=(1, 1, 0), w=(1, 1, 1)).items(): PAL[l], PAL[l.upper()] = _c(205, *rgb), _c(255, *rgb)
S = 8                                                                               # shapes are drawn 8 times too large and then counted per pixel
def shape(w, h, pts, wd=None, level=.5):
    """polygon, or a line with the width wd (one number, or one per point), in pixels -> mask [h][w]"""
    im = Image.new('L', (w * S, h * S)); d = ImageDraw.Draw(im); q = [(x * S, y * S) for x, y in pts]
    if wd is None: d.polygon(q, fill=255)
    else:
        ws = list(wd) if isinstance(wd, (list, tuple)) else [wd] * len(q)
        for i in range(len(q) - 1):
            (x0, y0), (x1, y1) = q[i], q[i + 1]; n = max(2, int(max(abs(x1 - x0), abs(y1 - y0)) / 2))
            for k in range(n + 1): t = k / n; x, y, r = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, (ws[i] + (ws[i + 1] - ws[i]) * t) * S / 2; d.ellipse([x - r, y - r, x + r, y + r], fill=255)
    return np.asarray(im.resize((w, h), Image.BOX)) > 255 * level
def ellipse(w, h, cx, cy, rx, ry=None):
    y, x = np.mgrid[0:h, 0:w]; ry = ry or rx; return ((x + .5 - cx) / rx) ** 2 + ((y + .5 - cy) / ry) ** 2 <= 1
def curve(pts, n=10):
    """smooth curve through the points (Catmull-Rom)"""
    p = [pts[0]] + list(pts) + [pts[-1]]; out = []
    for i in range(1, len(p) - 2):
        a, b, c, d = (np.array(q, float) for q in p[i - 1:i + 3])
        for k in range(n): t = k / n; out.append(tuple(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)))
    return out + [tuple(map(float, pts[-1]))]
def grow(m, n=1, diag=False):
    for _ in range(n):
        g = m.copy(); g[1:] |= m[:-1]; g[:-1] |= m[1:]; g[:, 1:] |= m[:, :-1]; g[:, :-1] |= m[:, 1:]
        if diag: g[1:, 1:] |= m[:-1, :-1]; g[:-1, :-1] |= m[1:, 1:]; g[1:, :-1] |= m[:-1, 1:]; g[:-1, 1:] |= m[1:, :-1]
        m = g
    return m
def ascii_mask(text):
    """rows of '#' and '.' -> mask"""
    rows = [r.strip() for r in text.strip().splitlines()]; w = max(map(len, rows)); return np.array([[c in '#X@' for c in r.ljust(w, '.')] for r in rows])
def paint(mask, cells):
    """mask + one colour letter per cell (list of strings) -> picture"""
    h, w = mask.shape; o = np.zeros((h, w, 3), np.uint8)
    for r in range(h // 8):
        for c in range(w // 8): q = slice(r * 8, r * 8 + 8), slice(c * 8, c * 8 + 8); o[q][mask[q]] = PAL[cells[r][c]]
    return o
def load(p): return np.asarray(Image.open(os.path.join(HERE, p)).convert('RGB')).copy()
def save(a, p): Image.fromarray(np.asarray(a, np.uint8)).save(os.path.join(HERE, p), optimize=True)
def big(a, k): return Image.fromarray(np.asarray(a, np.uint8)).resize((a.shape[1] * k, a.shape[0] * k), Image.NEAREST)
def grid(a, k, path=None, x0=0, y0=0):
    """enlarged with lines and numbers of the 8 x 8 cells"""
    im = big(a, k).convert('RGB'); d = ImageDraw.Draw(im)
    for x in range(0, a.shape[1], 8): d.line([(x * k, 0), (x * k, im.height)], fill=(0, 90, 90)); d.text((x * k + 2, 0), str((x + x0) // 8), fill=(0, 255, 0))
    for y in range(0, a.shape[0], 8): d.line([(0, y * k), (im.width, y * k)], fill=(0, 90, 90)); d.text((2, y * k + 1), str((y + y0) // 8), fill=(0, 255, 0))
    if path: im.save(os.path.join(HERE, path))
    return im
def read(path, w, h):
    """native pixel art of the image model: one block per pixel -> median colour of the middle of every block, and how clean the blocks are (0..1)"""
    a = np.asarray(Image.open(os.path.join(HERE, path)).convert('RGB')).astype(float); bx, by = a.shape[1] / w, a.shape[0] / h; o = np.zeros((h, w, 3)); bad = 0
    for y in range(h):
        for x in range(w):
            q = a[int((y + .2) * by):int(np.ceil((y + .8) * by)), int((x + .2) * bx):int(np.ceil((x + .8) * bx))].reshape(-1, 3); o[y, x] = np.median(q, axis=0); bad += np.abs(q - o[y, x]).max(1).mean() > 40
    return o, 1 - bad / (w * h)
def lit(a, level=110): return a.max(2) > level
def hue(a):
    """nearest of the bright house colours k R M Y W B per pixel"""
    K = 'kRMYWB'; P = np.array([PAL[x] for x in K], float); return np.array(list(K))[np.argmin(((a[:, :, None] - P) ** 2).sum(3), axis=2)]
def show(items, path, k=4, gap=8, cols=1):
    """pictures below each other (or in columns), enlarged"""
    ims = [i if isinstance(i, Image.Image) else big(i, k) for i in items]; rows = [ims[i:i + cols] for i in range(0, len(ims), cols)]
    W = Image.new('RGB', (max(sum(i.width + gap for i in r) for r in rows), sum(max(i.height for i in r) + gap for r in rows)), (60, 60, 60)); y = 0
    for r in rows:
        x = 0
        for i in r: W.paste(i, (x, y)); x += i.width + gap
        y += max(i.height for i in r) + gap
    W.save(os.path.join(HERE, path)); return W
def check_cells(a, name=''):
    """list of cells that break the rules"""
    bad = []
    for r in range(a.shape[0] // 8):
        for c in range(a.shape[1] // 8):
            u = {tuple(p) for p in a[r * 8:r * 8 + 8, c * 8:c * 8 + 8].reshape(-1, 3).tolist()}; br = {max(p) for p in u if max(p)}
            if len(u) > 2 or len(br) > 1 or any(p not in PAL.values() for p in u): bad.append((r, c))
    return bad
