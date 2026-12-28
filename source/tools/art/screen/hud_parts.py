"""Templates of the two parts of the panel that the image model fills in: the beast skull (screen columns 12 to 19) and the two pedestals side by side, 64 x 64 real pixels each"""
from zx import *
N = 64
def P(pts, wd=None): return shape(N, N, pts, wd)
def mir(m): return m | m[:, ::-1]
def R(pts, wd=None): return mir(P([(32 + x, y) for x, y in pts], wd))
def add(m, a, gap=1): m &= ~grow(a, gap, gap > 1); m |= a
def box(x0, y0, x1, y1): m = np.zeros((N, N), bool); m[max(y0, 0):y1 + 1, max(x0, 0):x1 + 1] = True; return m
def skull(windows):
    """skull of a horned bull from the front; windows: with iron plates for the key, the six numerals and the speed"""
    m = np.zeros((N, N), bool)
    add(m, R(curve([(15, 10), (23, 11), (33, 14.5)]), list(np.linspace(13, 11.4, 21))))                  # roots of the horns
    add(m, R([(0, 1), (9, 1), (15, 3), (18, 8), (22, 14), (30, 17), (30.6, 21), (27, 28), (20, 32), (17, 38), (15.4, 43), (17, 48), (13, 52), (0, 53)]), 2)
    m &= ~R([(28, 18.6), (22, 18), (13.4, 23), (13, 28), (17, 30.6), (23, 28.6), (26.6, 24)])            # sockets at the sides below heavy brows
    m &= ~R([(1.4, 40), (4, 37), (8, 41), (9.6, 47), (6, 48), (2, 45)])                                  # nostrils
    m &= ~R([(17.4, 9), (22, 14.6), (27, 16)], 1.2)
    for x in (2.6, 6.6, 10.6): m &= ~R([(x + 1.6, 49.4), (x + 1.6, 53)], .9)                              # teeth
    if windows:
        m &= ~box(18, 2, 45, 29); m |= box(20, 4, 43, 27) & ~box(22, 6, 41, 25)                          # plates: key, numerals, speed
        m &= ~box(4, 29, 59, 42); m |= (box(5, 30, 58, 41) & ~box(7, 32, 56, 39)); m &= ~box(0, 48, 63, 55)
    return m
def pedestals():
    """left and right pedestal: slab, moulding, niche with a skull between two candles, step, base -> mask, colours"""
    m = np.zeros((N, N), bool); C = []
    for o, f in ((0, 1), (32, -1)):
        X = lambda x: o + (x if f > 0 else 32 - x); q = lambda *p: P([(X(a), b) for a, b in p])
        a = q((.6, 1), (31.4, 1), (31.4, 7), (.6, 7)) | q((3, 8.4), (29, 8.4), (27, 13), (5, 13)) | q((1, 49), (31, 49), (31, 55), (1, 55)) | q((.6, 56.4), (31.4, 56.4), (31.4, 64), (.6, 64)); add(m, a)
        y = 0 if f > 0 else 1
        add(m, q((11, 31 + y), (7.6, 28 + y), (7.4, 21 + y), (10, 16 + y), (16, 14 + y), (22, 16 + y), (24.6, 21 + y), (24.4, 28 + y), (21, 31 + y), (20.6, 37 + y), (11.4, 37 + y)))
        m &= ~q((9.6, 24 + y), (14.4, 24 + y), (14.6, 28 + y), (11.6, 29.4 + y), (9.4, 27.4 + y)); m &= ~q((22.4, 24 + y), (17.6, 24 + y), (17.4, 28 + y), (20.4, 29.4 + y), (22.6, 27.4 + y)); m &= ~q((16, 28.6 + y), (17.6, 31.6 + y), (14.4, 31.6 + y))
        for x in (13.6, 16, 18.4): m &= ~q((x - .5, 34 + y), (x + .5, 34 + y), (x + .5, 37.6 + y), (x - .5, 37.6 + y))
        add(m, q((9, 41), (11, 39.6), (13, 41), (22, 45), (24, 45.6), (23, 47.8), (21, 47), (12, 43), (9.4, 43.6)) | q((23, 41), (21, 39.6), (19, 41), (10, 45), (8, 45.6), (9, 47.8), (11, 47), (20, 43), (22.6, 43.6)), 1)
        for x, t in ((4, 26), (28.4, 34)):                                                                # candles: flame, body
            if f < 0: t = 60 - t
            add(m, q((x - 2.6, t + 6), (x + 2.6, t + 6), (x + 2.6, 48), (x - 2.6, 48))); add(m, q((x, t - 9.6), (x + 1.2, t - 5), (x + 2.6, t - 1), (x + 1.6, t + 3), (x - 1.6, t + 3), (x - 2.6, t - 1), (x - .8, t - 5)))
    col = [['w'] * 8 for _ in range(8)]
    for r in range(8):
        for c in range(8): col[r][c] = 'W'
    # flames: cells above the candle bodies
    for r, c in ((2, 0), (3, 0), (3, 3), (4, 3), (2, 4), (3, 4), (3, 7), (4, 7)): col[r][c] = 'Y'
    return m, col
if __name__ == "__main__":
    a = paint(skull(True), ['R' * 8] * 8); b = paint(skull(False), ['R' * 8] * 8); pm, pc = pedestals(); c = paint(pm, pc)
    for n, x in (('skull_w', a), ('skull', b), ('ped', c)): save(x, f'tmp/{n}_tpl.png')
    show([grid(x, 10) for x in (a, b, c)], 'tmp/parts_tpl.png', cols=3)
