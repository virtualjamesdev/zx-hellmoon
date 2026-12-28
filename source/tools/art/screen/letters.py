"""The word HELLMOON in our own letterforms: every stroke is a forged blade with a forked head and a pointed foot, the two O are moons - a waxing and a
waning crescent, each closed to a ring by its thin rim.  mask() -> [48][256]"""
from zx import *
W, H = 256, 48
TOP, BASE = 9, 40                                                                    # head and foot of an ordinary stroke
MOONS = (166, 25), (203.4, 25)                                                       # middle of the two O
def poly(*p): return shape(W, H, p)
def stem(x, w=8, y0=TOP, y1=BASE, l=2.4, r=2.4, tip=5, lean=0):
    """upright blade from x to x + w: forked head (horns of the length l and r), waist, foot with a point"""
    m = (y0 + y1) / 2; return poly((x - l, y0 - 2 - (l > 3)), (x + w * .45, y0 + 2.4), (x + w + r, y0 - 2 - (r > 3)), (x + w + .2, y0 + 6), (x + w - .6, m), (x + w + .8, y1 - 5), (x + w * .5 + lean, y1 + tip), (x - .8, y1 - 5), (x + .6, m), (x - .2, y0 + 6))
def arm(x0, y, x1, t=7, up=3, down=3):
    """level blade from x0 to its point side x1, the end cut like a spear with a barb up and one down"""
    s = 1 if x1 > x0 else -1; return poly((x0, y), (x1 - s * 5, y + .8), (x1 - s * 1.5, y - up), (x1, y + t * .45), (x1 - s * 2, y + t + down), (x1 - s * 6, y + t - .8), (x0, y + t))
def letters():
    L = {}
    # H: its outer stroke ends in a horn, the bar carries a thorn
    horn = poly((5.4, 24), (4.6, 15), (2.2, 9), (.6, 4), (1, -1), (4.4, 5), (9, 9.4), (13.6, 12), (13.4, 24))
    L['H'] = horn | poly((5.4, 20), (13.4, 20), (12.8, 30), (13.6, 37), (9.6, 47.4), (4.4, 37), (5.6, 30)) | stem(20.5, 8, l=2, r=2, tip=5) | poly((11, 21), (17, 22.6), (22, 21), (22, 28), (17.6, 27), (17, 32), (15.4, 27), (11, 28))
    # E
    x = 32.6; L['E'] = stem(x, 8, l=2, r=0, tip=3) | arm(x + 4, TOP - .5, x + 21.5, 6.5, 2.5, 3.5) | arm(x + 4, 21, x + 18, 6, 2.6, 2.6) | poly((x + 2, 34.6), (x + 15, 34), (x + 21.4, 28.6), (x + 21.8, 37), (x + 17, 42), (x + 9, 41.6), (x + 5, 46), (x + 2, 42))
    # L, L
    for i, x in ((1, 56.4), (2, 79.8)): L[f'L{i}'] = stem(x, 8, l=2.2, r=2.2, tip=3) | poly((x + 2, 34.6), (x + 14, 34), (x + 20.4, 27), (x + 21.4, 37), (x + 16.6, 42), (x + 9, 41.6), (x + 5, 46), (x + 2, 42))
    # M: a dagger hangs from its valley
    L['M'] = np.roll(stem(108.5, 8, l=2.4, r=0, tip=5) | stem(139.5, 8, l=0, r=2.4, tip=5) | poly((108.6, 8), (117, 8.6), (128, 24.6), (139, 8.6), (147.4, 8), (147.4, 15), (132.6, 34), (131, 39), (128, 47), (125, 39), (123.4, 34), (108.6, 15)), -5, 1)
    # O, O: two moons that look at each other
    for i, s in ((1, 1), (2, -1)):
        cx, cy = MOONS[i - 1]; L[f'O{i}'] = (ellipse(W, H, cx, cy, 17.2, 17.6) & ~ellipse(W, H, cx + s * 4.2, cy, 10.8, 13.4)) | poly((cx - s * 9, cy - 13), (cx - s * 5, cy - 23.6), (cx - s * 1, cy - 15)) | poly((cx - s * 9, cy + 13), (cx - s * 5, cy + 22.6), (cx - s * 1, cy + 15)) | poly((cx - s * 15, cy - 5), (cx - s * 20.4, cy - 11), (cx - s * 13, cy - 11))
    # N: its outer stroke is the counterpart of the one of the H
    w = lambda *p: shape(W, H, [(256 - a, b) for a, b in p])
    L['N'] = stem(228.6, 7.4, l=1.6, r=0, tip=5) | w((5.4, 24), (4.6, 15), (2.2, 9), (.6, 4), (1, -1), (4.4, 5), (8, 9.4), (11.8, 12), (12, 24)) | w((5.4, 20), (12, 20), (12, 30), (12.8, 37), (9, 47.4), (4.4, 37), (5.6, 30)) | poly((229, 8), (235.6, 9.6), (247, 33), (246, 41), (242.4, 38), (229, 17))
    return L
def mask():
    m = np.zeros((H, W), bool)
    for l in letters().values(): m &= ~grow(l, 2, False); m |= l
    return m
def colours(): return ['W' * 32] * 2 + ['Y' * 32] * 2 + ['R' * 32] * 2
if __name__ == "__main__":
    a = paint(mask(), colours()); show([big(a, 4), big(a, 2)], 'tmp/letters.png', gap=12)
