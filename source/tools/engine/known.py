"""Is it true what the renderer believes about each column?  Rows above CT are black, rows from CB on are clean floor, and the cells between them have the
colours they should have.  The comparison with the Z80 engine cannot find mistakes that both have in common; this one can.
usage: known.py SEED FRAMES [game] [things] [weapon]"""
import random, sys
words = sys.argv[3:]
from geotest import *
def check(E):
    """-> list of (what, column, row) that are not as the renderer believes"""
    b = E.b; fb, out = E.fb[b], []
    for c in range(*E.cols):
        ct, cb = E.CT[b][c], E.CB[b][c]; end, n = cb & ~7, cb & 7
        r = np.flatnonzero(fb[:max(0, ct - 64), c])
        if len(r): out.append(('not black', c, int(r[-1]) + 64))
        if end >= 128:
            q = np.where(np.arange(end, 192) & 1, FLOORP[1], FLOORP[0]); r = np.flatnonzero(fb[end - 64:, c] != q)
            if len(r): out.append(('no clean floor', c, int(r[0]) + end))
            for a in range(max(end // 8 - n, 16), 24):                    # cells with the colour of the floor
                if E.at[b][a - 8, c] != (FLOORC if a < 20 else 0x40 | FLOORC): out.append(('colour', c, a * 8)); break
    return out
if __name__ == "__main__":
    game, crew = 'game' in words, 'things' in words; v, s, names, tex, ink, pics = scene(game); seed, n = int(sys.argv[1]), int(sys.argv[2])
    E = Engine(v, s, tex, ink, cols=(4, 28) if game else (2, 30), bottom=[192 - 8 * (0, 0, 2, 3, 4, 4, 3, 2)[c - 10] if 10 <= c < 18 else 192 for c in range(32)] if 'weapon' in words else None); E.pictures = pics
    eye, RD, L, bad, k = Eye(), random.Random(7), [], 0, 0
    for x, yy, a, sec in poses(s, [str(seed), str(n)]):
        sec = max(sec, 0); e = eye(s[sec])
        if game: move_doors(s, RD, x, yy)
        if crew:
            if k % 40 == 0: L = crowd(s, k, pics)
            E.things = by_sector(s, L)
        k += 1; E.fine = RD.random() < .75; E.frame(x, yy, a, e, sec); w = check(E)
        if w:
            bad += 1
            if bad < 6: print(f"picture {E.n}, pose {(x, yy, a, e, sec)}: {w[:4]}")
            E.reset() if bad < 200 else sys.exit("too many")
    print(f"{k} pictures, {bad} in which something is not as the renderer believes"); sys.exit(bad > 0)
