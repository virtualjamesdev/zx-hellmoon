"""Second round of templates: improved pedestals (from the first result), icons (from the hand-drawn ones)"""
from zx import *
import icons
def ped2():
    import hud_parts as HP
    p = load('native/ped1.png'); m = p.max(2) > 110; col = [list('WWWWWWWW') for _ in range(8)]
    small = [r.strip() for r in """
..####..
.######.
########
#..##..#
#..##..#
###..###
.######.
.#.##.#.""".strip().splitlines()]
    out = np.zeros((64, 64), bool)
    for o in (0, 32):
        q = m[:, o:o + 32].copy(); q[13:36, 7] = False; q[13:37, 24] = False; q[:, 31] = False; q[38:48, 8:24] = False
        for i in (0, 1): q[39:47, 8 + 8 * i:16 + 8 * i] = [[c == '#' for c in r] for r in small]
        q[1:7, 1:31] = True; q[8:13] = False; q[8:10, 3:29] = True; q[10:13, 5:27] = True                    # slab, moulding
        q[10:13, 8:26:4] = False
        q[49:55, 1:31] = True; q[56:64, 0:32] = True; q[56:64, 31] = False
        for x in ((10, 22) if o == 0 else (8, 20)): q[49:55, x] = False
        for x in ((5, 16, 26) if o == 0 else (6, 15, 27)): q[56:60, x] = False
        q[60, 0:31] = False
        for x in ((11, 21) if o == 0 else (10, 22)): q[61:64, x] = False
        out[:, o:o + 32] = q
    for r, c in ((2, 0), (3, 0), (3, 3), (4, 3), (2, 4), (3, 4), (3, 7), (4, 7)): col[r][c] = 'Y'
    a = paint(out, col); 
    for x0, y0, y1 in ((0, 31, 40), (24, 39, 48), (32, 31, 40), (56, 39, 48)): b = a[y0:y1, x0:x0 + 8]; b[(b[..., 0] > 0)] = PAL['W']      # candle tops white
    return a
VIAL = ("WWRR", """
.....######.....
......#..#......
.....######.....
......#..#......
......#..#......
.....#....#.....
....#......#....
...#........#...
..############..
.##.##########..
.#.############.
.#.############.
.#############..
..############..
...##########...
.....######.....
""")
HEART = ("RRRR", """
................
..####....####..
.######..######.
##...##########.
#..############.
#.#############.
###############.
###############.
.#############..
.#############..
..###########...
...#########....
....#######.....
.....#####......
......###.......
.......#........
""")
LANT = ("WWMM", """
......####......
.....#....#.....
......####......
.....######.....
...##########...
..############..
.##############.
................
.#...#....#...#.
.#...##...#...#.
.#..###.#.#...#.
.#..#.####.#..#.
.#..#.##.###..#.
.#...######...#.
................
.##############.
""")
def iconsheet():
    o = np.zeros((64, 64, 3), np.uint8); L = [icons.ICONS[n] for n in ('blade', 'bullet', 'shell', 'bomb', 'soul')] + [HEART, VIAL, LANT, icons.ICONS['blade']]
    for i, (k, t) in enumerate(L):
        x, y = 4 + 20 * (i % 3), 4 + 20 * (i // 3); a = paint(ascii_mask(t), [k[:2], k[2:]]); o[y:y + 16, x:x + 16] = a[:, ::-1] if i == 8 else a
    return o
if __name__ == "__main__":
    os.makedirs(os.path.join(HERE, 'up'), exist_ok=True); A = dict(ped3=(ped2(), 16), icons=(iconsheet(), 16))
    for n, (a, k) in A.items(): save(a, f'tmp/{n}_tpl.png'); big(a, k).save(os.path.join(HERE, 'up', n + '.png'), optimize=True)
    show([big(A['ped3'][0], 10), big(A['icons'][0], 10)], 'tmp/tpl2.png', cols=2)
