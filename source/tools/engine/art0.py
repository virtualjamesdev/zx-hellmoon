"""Quick stand-in textures: 32 DU x 128 DU, returned as float arrays 128 wide (4 px/DU) x 32 texel rows."""
import numpy as np
W, H = 128, 32
def blank(v): return np.full((H, W), float(v))
def tech():
    t = blank(.42)
    x = np.arange(W) / 4
    for c in (0,): t[:, (x >= c) & (x < c + 1.5)] = .02; t[:, (x >= c + 1.5) & (x < c + 3)] = .8
    t[:, (x >= 14) & (x < 18)] = .22
    t[0:2] = .75; t[2] = .05; t[14] = .05; t[15:17] = .7; t[17] = .05; t[29] = .05; t[30:] = .25
    for r in (5, 11, 20, 26):
        for c in (6, 26): t[r, (x >= c) & (x < c + 2)] = 1
    return t
def brick():
    t = blank(.5); x = np.arange(W) / 4; rng = np.random.default_rng(3)
    for r in range(8):
        off = 8 * (r % 2)
        for b in range(-1, 2):
            v = (.62, .4, .62)[b + 1] if r & 1 else (.5, .36, .5)[b + 1]; m = (x >= b * 16 + off) & (x < b * 16 + off + 16); t[r * 4:r * 4 + 4, m] = v
            t[r * 4:r * 4 + 4, (x >= b * 16 + off) & (x < b * 16 + off + 1.5)] = .03
        t[r * 4 + 3] = .03
    return t
def comp():
    t = blank(.18); x = np.arange(W) / 4; rng = np.random.default_rng(5)
    t[:, (x < 1.5) | (x >= 30.5)] = .8; t[0:2] = .6; t[-2:] = .6
    for r in range(4, 14):
        for c in range(5, 26, 4):
            if rng.random() < .55: t[r, (x >= c) & (x < c + 2.5)] = 1
    t[16] = .7; t[18:28, (x >= 5) & (x < 27)] = .55
    for r in range(19, 28, 2): t[r, (x >= 7) & (x < 25)] = .1
    return t
def door():
    t = blank(.6); x = np.arange(W) / 4
    t[:, (x < 1) | (x >= 31)] = .02; t[:, (x >= 1) & (x < 3)] = .9
    for r in range(3, 32, 6): t[r] = .1; t[r + 1] = .9
    return t
TEX = dict(tech=tech(), brick=brick(), comp=comp(), door=door())
INK = dict(tech=7, brick=6, comp=5, door=3)
