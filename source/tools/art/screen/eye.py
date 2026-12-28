"""The moon of the title is a living eye, its pupil a crescent moon.  Makes the pictures of its life from the three drawings in native/moon.png:
0 asleep, 1 a slit, 2 half open, 3 almost, 4 awake, 5 looks to the left, 6 to the right.   eye.py -> tmp/eye.png
Only the middle 56 lines of the disc change.  A cell of 8 x 2 pixels has either a colour of its own or that of the moon's skin (SKIN)"""
from zx import *
import scene as S
R, TOP, ROWS = S.MR, 12, 56                                               # the disc is 80 x 80; the lines that change
SKIN = 255
def drawing(i): x = (42, 128, 214)[i]; return S.letters_of('moon')[72 - R:72 + R, x - R:x + R]
Y, X = np.mgrid[0:80, 0:80]; X = X + .5 - 40; Y = Y + .5 - 40
def lens(w, h): u = X / (w / 2); return (np.abs(u) < 1) & (np.abs(Y) <= h / 2 * np.clip(1 - u * u, 0, 1) ** .8)
def moon():
    """the disc with closed lids: craters from the awake drawing, between them the cracks of the sleeping one -> lit pixels"""
    a, b = drawing(2) == 'Y', drawing(0) == 'Y'; hole = lens(80, 56); disc = X * X + Y * Y <= R * R
    skin = b.copy()                                                       # the sleeping drawing without its craters and without the line of the lid (it looked like a smile)
    for cx, cy, r in ((-18, -26, 9), (24, -18, 8), (-34, -13, 5), (6, -22, 4), (0, -36, 5), (15, -30, 6), (-35, 13, 4), (-22, 21, 8), (23, 20, 5), (9, 22, 5)): skin |= np.hypot(X - cx, Y - cy) < r
    u = X / 33; skin |= (np.abs(u) < 1.12) & (np.abs(Y - 9 * (1 - np.clip(u * u, 0, 1))) < 2.6); return np.where(hole, skin, a | (drawing(2) != 'k') & hole) & disc
CRACK = [(-37, 1), (-31, -1), (-27, 1.5), (-20, 0), (-16, 2.4), (-9, .4), (-4, 2.6), (2, .6), (7, 2.4), (13, -.4), (18, 1.8), (25, -.6), (30, 1), (37, -1)]
def eyeball(dx=0):
    """white of the eye and iris (moved by dx) -> lit pixels, belongs to the iris"""
    d = drawing(2); lit = d == 'W'; iris = np.hypot(X, Y) < 18.6; lit[iris] = True; o = d == 'R'; o[~iris] = False; ring = np.hypot(X - dx, Y); m = ring < 18.6; o = np.roll(o, dx, 1); o[~m] = False
    lit = np.where(m, o & (ring < 17.2), lit); return lit, ring < 17.8
def frames():
    """-> lit pixels [7][80][80], colours of the cells [7][40][10]"""
    skin = moon(); P = []; C = []
    for h, dx in ((0, 0), (9, 0), (21, 0), (32, 0), (43, 0), (43, -8), (43, 8)):
        c = np.full((40, 10), SKIN)
        if h == 0: P.append(skin & ~shape(80, 80, [(40 + p, 40 + q) for p, q in CRACK], 1.3, .4)); C.append(c); continue
        o = lens(74, h); lit, iris = eyeball(dx); lid = lens(82, h + 11) & ~lens(78, h + 8.5); a = np.where(grow(o, 2, True), lit & o, skin & ~(lid & (np.abs(X) < 30)))
        for s in range(40):
            for k in range(10):
                q = slice(s * 2, s * 2 + 2), slice(k * 8, k * 8 + 8); n = int((a & o)[q].sum())
                if not n: continue
                if n < (a & ~o)[q].sum(): a[q] &= ~o[q]; continue                                                        # one colour per cell: what does not have it becomes part of the black lines
                a[q] &= o[q]; moon_ = np.abs(X - dx - 1) < 9; moon_ &= np.abs(Y) < 8                                       # the pupil is golden, the iris red, the white lies in the shadow of the lid
                if (a & iris)[q].sum() * 2 >= n: g = (a & iris & moon_)[q].sum() * 2 >= (a & iris)[q].sum(); a[q] &= iris[q] & (moon_[q] == g); c[s, k] = 14 if g else 10
                else: a[q] &= ~iris[q]; c[s, k] = 13 if s < 19 else 15
        P.append(a & (X * X + Y * Y <= R * R)); C.append(c)
    return np.array(P), np.array(C)
if __name__ == "__main__":
    P, C = frames(); o = []
    for p, c in zip(P, C):
        ink = np.where(c == SKIN, 14, c); o.append(big(np.where(p[..., None], np.array([S.rgb(i) for i in range(16)])[np.repeat(np.repeat(ink, 2, 0), 8, 1)], 0).astype(np.uint8), 5))
    W = Image.new('RGB', (4 * 410, 2 * 410), (70, 70, 70))
    for i, q in enumerate(o): W.paste(q, (i % 4 * 410, i // 4 * 410))
    W.save(HERE + '/tmp/eye.png'); print([int((P[i] != P[0]).any(1).sum()) for i in range(7)], [np.nonzero((P[i] != P[0]).any(1))[0][[0, -1]].tolist() for i in range(1, 7)], [int((C[i] != C[max(0, i - 1)]).sum()) for i in range(7)])
