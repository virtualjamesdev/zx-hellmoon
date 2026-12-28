"""Template of the whole panel, 256 x 64 real pixels: flat areas in the colour that every cell will have. -> tmp/hud_tpl.png
Rows of cells: 0 rail with thorns, 1 horns of the beast, 2 to 5 windows in their frames and the beast's skull, 6 lettering, 7 chain and plinth"""
from zx import *
import hud_parts as HP
W, H = 256, 64; CX = 128
WIN = dict(health=(7, 19, 3, 2), ammo=(21, 19, 3, 2), ammo_icon=(25, 19, 2, 2), key=(15, 17, 2, 2), fps=(15, 22, 4, 1), nums=(13, 20, 6, 1), heart=(5, 19, 2, 2), hl=(5, 22, 6, 1), al=(22, 22, 4, 1), fl=(12, 22, 3, 1))
def P(pts, wd=None): return shape(W, H, pts, wd)
def mir(m): return m | m[:, ::-1]
def R(pts, wd=None): return mir(P([(CX + x, y) for x, y in pts], wd))
def box(x0, y0, x1, y1): m = np.zeros((H, W), bool); m[max(y0, 0):y1 + 1, max(x0, 0):x1 + 1] = True; return m
def add(m, a, gap=1): m &= ~grow(a, gap, gap > 1); m |= a
def frame(m, x0, y0, x1, y1, t=2, g=2): m &= ~box(x0 - g - t - 1, y0 - g - t - 1, x1 + g + t + 1, y1 + g + t + 1); m |= box(x0 - g - t, y0 - g - t, x1 + g + t, y1 + g + t) & ~box(x0 - g, y0 - g, x1 + g, y1 + g)
def beast(m):
    horn = R(curve([(30, 11.6), (44, 12), (58, 11.4), (70, 12), (80, 11.6), (88, 8.6)]), list(np.linspace(8.4, 1.4, 51))); add(m, horn & box(0, 8, 255, 15))
    sk = R([(0, 8), (32, 8), (35.6, 10), (36, 14), (31.6, 18), (31, 24), (28, 30), (30, 34), (29, 41), (23, 43), (20, 48), (0, 48)]) & box(0, 8, 255, 47); add(m, sk, 1)
    m &= ~R([(29, 17), (24, 16.4), (14, 22), (13.6, 28), (18, 30.6), (24, 29), (27.6, 24)])              # sockets below heavy brows
    m &= ~R([(1.6, 41.6), (5, 41.6), (6, 44.6), (3, 45)])                                                # nostrils
    for x in (8.6, 12.6, 16.6): m &= ~R([(x, 44), (x, 48)], .9)
def panel(windows=True):
    m = np.zeros((H, W), bool); r = box(32, 0, 223, 2)
    for x in range(36, 224, 8): r |= P([(x - 2.4, 2), (x + 2.4, 2), (x, 8)])
    beast(m); m |= r & box(32, 0, 223, 7)
    frame(m, 40, 24, 79, 39); frame(m, 168, 24, 215, 39); frame(m, 120, 8, 135, 23)
    b = np.zeros((H, W), bool)
    for x in range(36, 224, 8): b |= P(ell(x, 60, 4.6, 2.8)) & ~P(ell(x, 60, 2.6, 1.0)) if (x // 8) % 2 else P([(x - 4.4, 60), (x + 4.4, 60)], 1.8)
    add(m, b, 0)
    pm, pc = HP.pedestals(); m[:, :32] = pm[:, :32]; m[:, 224:] = pm[:, 32:]
    for k in WIN:
        c, y, w, h = WIN[k]; m[(y - 16) * 8:(y - 16 + h) * 8, c * 8:(c + w) * 8] = False
    col = [list('w' * 32) for _ in range(8)]
    for y in range(8): col[y][:4], col[y][28:] = pc[y][:4], pc[y][4:]
    for y in range(1, 6):
        for c in range(11, 20): col[y][c] = 'R'
    for c in range(4, 28): col[1][c] = 'R'; col[7][c] = 'w'
    return m, col
def ell(x, y, a, b): return [(x + a * np.cos(t), y + b * np.sin(t)) for t in np.linspace(0, 2 * np.pi, 24, endpoint=False)]
if __name__ == "__main__":
    m, c = panel(); a = paint(m, c); save(a, 'tmp/hud_tpl.png'); c2 = [[{'R': 'r'}.get(x, x) if 4 <= i < 28 else x for i, x in enumerate(r)] for r in c]; b = paint(m, c2)
    sys_ = __import__('sys'); sys_.path.insert(0, os.path.join(HERE, 'tmp')); from hud_drafts import mock
    show([mock(a, 'tmp/_a.png')[88:], mock(b, 'tmp/_b.png')[88:]], 'tmp/hud_tpl_4.png', 4)
