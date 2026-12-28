"""The panel: middle part and pedestals filled in by the image model on our templates (native/hud1.png, native/ped3.png), finished by hand:
windows, muzzle, lettering, numerals, heart. -> hud.png"""
from zx import *
import font
W, H = 256, 64
WIN = dict(health=(7, 19, 3, 2), ammo=(21, 19, 3, 2), ammo_icon=(25, 19, 2, 2), key=(15, 17, 2, 2), fps=(16, 22, 4, 1))
# the chain in the last row repeats every two cells: a message printed over it is quickly put right again
CHAIN = """
................
..####..........
########........
#......####.####
#......####.####
########........
..####..........
................
"""
HEART = """
..............
..###....###..
.#####..#####.
##..#########.
#..###########
#.############
##############
##############
.############.
.############.
..##########..
...########...
....######....
.....####.....
......##......
......#.......
"""
# lower edge of the beast's skull, right half (mirrored to the left one), lines 40 to 47: nostrils, small teeth, a fang
MUZZLE = """
############################....
############################....
##..#####################.......
#....####################.......
#...####################........
##############.#########........
.##.##.##.###...#######.........
.#...#..#..#......###...........
"""
# the rail in the middle, with the upper bar of the key frame below it: the whole piece hangs in the rail
RAIL = """
.......#........#.......
########################
#.####################.#
########################
.######################.
.######################.
"""
def rows(t): return [r.strip() for r in t.strip().splitlines()]
def put(m, x, y, rs):
    for j, r in enumerate(rs):
        for i, c in enumerate(r): m[y + j, x + i] = c == '#'
def text(m, x, y, s, flat=False): m[y:y + 8, x:x + 8 * len(s)] = font.text(s, flat)  # the typeface of the whole game
def pedestals(m, src='native/ped3.png'):
    p = load(src).max(2) > 110; p[15:38, 8:24] = p[14:37, 8:24].copy(); p[13:16, 8:24] = p[13:16, 40:56] = False              # the skulls begin with their own cells
    for o, q in ((0, p[:, :32]), (224, p[:, 32:])): m[:, o:o + 32] = q
def frame(m, x0, y0, x1, y1, chips):
    """2 pixels of iron with rivets and thorns at the corners"""
    m[y0:y1, x0:x1] = True; m[y0 + 2:y1 - 2, x0 + 2:x1 - 2] = False
    for x, d in ((x0, 1), (x1 - 1, -1)):
        for y, e in ((y0, 1), (y1 - 1, -1)):
            m[y + e, x + d] = False
            for k in ((0, -1), (0, -2), (1, -1), (-1, 0), (-2, 0), (-1, 1)): m[y + e * k[1], x + d * k[0]] = True
    for x, y in chips: m[y, x] = False
def build(label='w'):
    a = load('native/hud1.png'); m = a.max(2) > 110; m[:, :32] = m[:, 224:] = False; pedestals(m)
    M = np.array([[c == '#' for c in r] for r in rows(MUZZLE)]); m[40:48, 128:160] = M; m[40:48, 96:128] = M[:, ::-1]
    m[16:20, 160:164] = False; m[8:9, 32:38] = m[8:9, 218:224] = False                                                          # stray pixels
    m[3, 32:224] |= m[2, 32:224]; m[0:6, 112:144] = False; m[0:6, 116:140] = [[c == '#' for c in r] for r in rows(RAIL)]; m[1:4, 112:116] = m[1:4, 140:144] = True
    frame(m, 36, 20, 84, 44, ((52, 21), (53, 20), (71, 43), (72, 42))); frame(m, 164, 20, 220, 44, ((177, 21), (178, 20), (205, 43), (206, 42)))
    for c, r, w, h in WIN.values(): m[(r - 16) * 8:(r - 16 + h) * 8, c * 8:(c + w) * 8] = False
    m[32:40, 104:152] = False; m[24:40, 40:56] = False; m[48:56, 32:224] = False
    put(m, 40, 24, rows(HEART))
    text(m, 104, 32, "123456"); text(m, 36, 48, "HEALTH", True); text(m, 176, 48, "AMMO", True); text(m, 96, 48, "FPS", True)
    for c in range(12): put(m, 32 + c * 16, 56, [r[8:] + r[:8] for r in rows(CHAIN)])
    col = [list('w' * 32) for _ in range(8)]
    for c in range(4, 28): col[1][c] = 'r'
    for r in range(1, 6):
        for c in range(11, 20): col[r][c] = 'r'
    for c in range(14, 18): col[0][c] = 'r'
    for c in range(13, 19): col[4][c] = 'W'
    for c in range(4, 28): col[6][c] = label
    for c in range(12, 15): col[6][c] = 'w'
    for r in (3, 4):
        for c in (5, 6): col[r][c] = 'R'
    for o in (0, 28):
        for r in range(2, 6):
            for c in range(4): col[r][o + c] = 'yr'[c in (0, 3)]                                                                 # old bones, candles of blood
    for r, c in ((2, 0), (3, 0), (3, 3), (4, 3), (2, 28), (3, 28), (3, 31), (4, 31)): col[r][c] = 'Y'
    return m, col
A = os.path.join(HERE, '..', '..', '..', 'assets', '')
def mock(hud, path=None, view=None):
    """the whole screen: sisters, black view, panel, with numbers in the windows"""
    D = np.asarray(Image.open(A + 'digits.png')); s = np.zeros((192, 256, 3), np.uint8); s[:128, :32] = load(A + 'frame_left.png'); s[:128, 224:] = load(A + 'frame_right.png'); s[128:] = hud
    if view is not None: s[:128, 32:224] = view
    g = lambda n: np.where(D[:, n * 8:n * 8 + 8, None], 255, 0).repeat(3, 2)
    for i, n in enumerate((1, 0, 0)): s[152:168, 56 + i * 8:64 + i * 8] = g(n)
    for i, n in enumerate((0, 2, 4)): s[152:168, 168 + i * 8:176 + i * 8] = g(n)
    s[152:168, 200:216] = load(A + 'icons/shell.png')
    if path: save(s, path)
    return s
if __name__ == "__main__":
    m, col = build(); a = paint(m, col); print('bad cells', check_cells(a)); save(a, 'hud.png')
    show([mock(a, 'tmp/mock.png')], 'tmp/hud_4.png', 4)
