"""The moon in the sky of the game, 32 x 32 pixels.  It burns behind its shadow, waxes, opens its eye - the pupil is a crescent moon - and looks around.
smallmoon.py -> ../../../assets/moon.png: 15 pictures beside each other, red and (the iris) yellow, and tmp/smallmoon.png to look at.
Each picture consists of 4 columns of 8 pixels, and as many of them as possible are the same in several pictures: only different ones cost memory"""
from zx import *
import random
N = 32; Y, X = np.mgrid[0:N, 0:N]; X = X - 15.5; Y = Y - 15.5; R = 14.6; NONE = np.zeros((N, N), bool)
DISC = np.hypot(X, Y) <= R; RIM = DISC & (np.hypot(X, Y) > R - 1.2)
def blob(*L): m = NONE.copy(); [m.__ior__(np.hypot((X - x) / rx, (Y - y) / ry) < 1) for x, y, rx, ry in L]; return m
# craters only in the outer part of the disc: the middle belongs to the eye
SKIN = DISC & ~(blob((-7, -9.5, 2.6, 2.1), (6.5, -10.4, 2.1, 1.6), (-8.6, 9.4, 2.2, 1.8), (1.5, 11.4, 2.8, 1.6), (8.6, 9, 2.1, 1.8), (-1.5, -12.6, 1.4, 1)) & ~blob((-6.5, -9, 1.1, .8), (1, 11.6, 1.1, .7), (9, 9.2, .8, .8)))
def lens(w, h, p=.8): u = X / (w / 2); return (np.abs(u) < 1) & (np.abs(Y) <= h / 2 * np.clip(1 - u * u, 0, 1) ** p)
def box(x0, x1): return (np.arange(N) >= x0) & (np.arange(N) < x1) & (np.abs(Y) < 8)                    # the two rows of cells in the middle
IRIS = np.array([[q == 'X' for q in r] for r in "..XXXX.. .X..XXX. X...XXXX X..XXXXX X..XXXXX X..XXXXX X..XXXXX X...XXXX .X..XXX. ..XXXX..".split()])
def iris(dx=0): b = NONE.copy(); b[11:21, 12 + dx:20 + dx] = IRIS; return b
ASLEEP = SKIN & ~(lens(26, 6.6) & ~lens(24, 3.4, 1) & (Y > 0)); SOCKET = SKIN & ~lens(28, 17, .62)
def flames(k):
    """the burning rim: k = 0, 1.  No flame crosses the border of a column, so that columns of both pictures fit together"""
    r = random.Random([11, 6][k]); a = RIM.copy(); t = np.degrees(np.arctan2(Y, X)); e = np.hypot(X, Y); col = (np.arange(N) >> 3)[None].repeat(N, 0)
    for i in range(16):
        w = i * 22.5 + r.uniform(-6, 6); l = r.choice((.8, 1.6, 2.6, 3.8)); d = np.abs((t - w + 180) % 360 - 180); x = int(np.clip(15.5 + R * np.cos(np.radians(w)), 0, 31)) >> 3
        a |= (e > R - 2.4) & (e < R + l) & (d < 6 * (1 - (e - R + 2.4) / (l + 3))) & (col == x)
    a[:8, :4] = a[:8, 28:] = a[24:, :4] = a[24:, 28:] = False; return a                                                  # (these cells do not exist when it stands 4 pixels further)
def half_shadow(k): t = np.sqrt(np.clip(R * R - Y * Y, 0, None)); return X > (1 - 2 * k) * t                               # the edge of the shadow is a curve
def frames():
    """-> [(name, red, yellow)]"""
    A, B = flames(0), flames(1); mix = lambda *q: np.concatenate([p[:, i * 8:i * 8 + 8] for i, p in enumerate(q)], 1); lit = lambda k, rim=A: ASLEEP & half_shadow(k) | rim & ~half_shadow(k) & ~(X > 0) | RIM & ~(X < 0)
    p1, p2, p4, p5 = (lit(k) for k in (.16, .33, .67, .84)); eye = lambda dx, x0, x1: (SOCKET & ~box(x0, x1), iris(dx)); O, OI = eye(0, 8, 24)
    slit = lens(17, 4.2, .6); crack = lens(15, 2.2, .5); H = SKIN & ~lens(28, 11, .7); hi = iris() & lens(26, 7, .6)
    L = [('burn0', A), ('burn1', mix(B, A, B, A)), ('burn2', B), ('burn3', mix(A, B, A, B)), ('wax1', mix(A, A, A, p1)), ('wax2', mix(A, A, p2, ASLEEP)), ('wax3', mix(A, A, ASLEEP, ASLEEP)), ('wax4', mix(A, p4, ASLEEP, ASLEEP)), ('wax5', mix(p5, ASLEEP, ASLEEP, ASLEEP)),
         ('asleep', ASLEEP), ('slit', mix(ASLEEP, ASLEEP & ~slit | crack & iris(), ASLEEP & ~slit | crack & iris(), ASLEEP)), ('half', mix(O, H | hi, H | hi, O)), ('awake', O, OI)]
    l, r = eye(-4, 4, 20), eye(4, 12, 28); L += [('left', mix(l[0], l[0], l[0], O), l[1]), ('right', mix(O, r[0], r[0], r[0]), r[1])]
    return [(q[0], q[1], q[2] if len(q) > 2 else NONE) for q in L]
if __name__ == "__main__":
    F = frames(); S = np.zeros((N, N * len(F), 3), np.uint8); cols = set()
    for i, (n, a, b) in enumerate(F):
        assert not (a & b).any(), n; S[:, i * N:i * N + N][a] = (255, 0, 0); S[:, i * N:i * N + N][b] = (255, 255, 0); new = {np.packbits((a | b)[:, c * 8:c * 8 + 8], 1).tobytes() for c in range(4)} - cols; cols |= new; print(n, len(new), end='  ')
    print('\n', len(cols), 'different columns'); Image.fromarray(S).save(HERE + '/../../../assets/moon.png')
    W = Image.new('RGB', (8 * 34 * 6, 2 * 34 * 6), (70, 70, 70)); [W.paste(big(S[:, i * N:i * N + N], 6), (i % 8 * 204, i // 8 * 204)) for i in range(len(F))]; W.save(HERE + '/tmp/smallmoon.png')
