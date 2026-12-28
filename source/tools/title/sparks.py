"""Embers and lightning of the title.  Everything is worked out here, pixel by pixel, because the picture behind them is known: the program only needs
to follow lists.  Embers glow in front of the dark sky and are black flakes of ash in front of everything that is lit.  A bolt has a black outline and turns
the cells it crosses white.  All bytes are exclusive-ored, so doing the same again brings the old picture back"""
import numpy as np, scene as S
from zx import grow
def paths(mat, seed=4, n=16):
    """-> list of paths, each a list of (strip, column, mask)"""
    r = np.random.default_rng(seed); M = S.MATS; out = []; stop = [M.index(k) for k in ('word', 'moon', 'face')]
    starts = [14, 238, 34, 222, 78, 176, 6, 250, 58, 198, 24, 232, 92, 160, 46, 210][:n]
    for i, x0 in enumerate(starts):
        up = [2, 3, 2, 3, 1, 2][i % 6]; s = 77 + int(r.integers(0, 4)); ph = r.uniform(0, 6.28); amp = r.uniform(4, 10); drift = r.uniform(-.3, .3); p = []; t = 0
        while s >= 25 and len(p) < 23:
            x = int(np.clip(x0 + drift * t * up + amp * np.sin(t * .2 * up + ph) * min(1, t / 8), 1, 253)); c = x // 8
            if mat[s, c] in stop: break
            p.append((s, c, ((0b111 if t < 6 else 0b11) << 5 - min(x % 8, 5 if t < 6 else 6) if t < 6 else 0b11 << 6 - min(x % 8, 6)) & 255)); s -= up; t += 1
        if len(p) > 5: out.append(p)
    return out
def bolt(bits, mat, a, b, seed, wild=9):
    """lightning from a to b -> list of (strip, column, two bytes to exclusive-or)"""
    r = np.random.default_rng(seed); P = [np.array(a, float), np.array(b, float)]
    for k in range(4):
        Q = [P[0]]
        for p, q in zip(P, P[1:]): d = q - p; Q += [(p + q) / 2 + np.array([-d[1], d[0]]) / max(1, np.hypot(*d)) * r.uniform(-1, 1) * wild * .55 ** k, q]
        P = Q
    y, x = np.mgrid[0:192, 0:256]; x = x + .5; y = y + .5; core = np.zeros((192, 256), bool)
    def line(P, w0, w1):
        n = len(P) - 1
        for i, (p, q) in enumerate(zip(P, P[1:])):
            d = q - p; L = max(1e-6, d @ d); t = np.clip(((x - p[0]) * d[0] + (y - p[1]) * d[1]) / L, 0, 1); w = w0 + (w1 - w0) * (i + t) / n; core[np.hypot(x - p[0] - t * d[0], y - p[1] - t * d[1]) < w] = True
    line(P, 1.5, 1.0)
    for i, l, s in ((5, 15, 1), (10, 11, -1)): p = P[i]; e = p + np.array([s * l * r.uniform(.7, 1.1), l * r.uniform(.5, 1)]); m = (p + e) / 2 + r.uniform(-3, 3, 2); line([p, m, e], .9, .6)
    new = (bits & ~grow(core, 1, True)) | core; o = []; k = [S.MATS.index(q) for q in ('word', 'moon', 'face')]
    for s in range(96):
        for c in range(32):
            q = slice(s * 2, s * 2 + 2), slice(c * 8, c * 8 + 8)
            if core[q].any() and mat[s, c] not in k: v = np.packbits(new[q] ^ bits[q], axis=1)[:, 0]; o.append((s, c, int(v[0]), int(v[1])))
    return o
