"""Does the Fuse emulator show the title in the same way as the cycle-exact core?  Compares the film build/demo.fmf (film.py shoot) with the core, pixel by pixel,
with the border: 320 x 240 pixels of every television frame of the title.     compare.py [PICTURE.png]"""
from title import *
from multiprocessing import Pool
import film, hellmoon
RGB = np.array([[(v if i & 2 else 0), (v if i & 4 else 0), (v if i & 1 else 0)] for v in (192, 255) for i in range(8)], float)
LUM = RGB @ [.299, .587, .114]; YUV = np.stack([LUM, (RGB[:, 2] - LUM) * .564 + 128, (RGB[:, 0] - LUM) * .713 + 128], 1)
def colours(f):
    """a frame of the film -> numbers of colours, with black = 0"""
    k = f.shape[2] // 320; g = f[:, ::k, ::k].reshape(3, -1).astype(np.int64); key = g[0] << 16 | g[1] << 8 | g[2]; u, inv = np.unique(key, return_inverse=True)
    c = np.stack([u >> 16, u >> 8 & 255, u & 255], 1).astype(float); n = ((c[:, None] - YUV[None]) ** 2).sum(2).argmin(1); n[n == 8] = 0; return n[inv.reshape(-1)].reshape(240, 320).astype(np.uint8)
if __name__ == "__main__":
    s, m, y, org = hellmoon.machine(title=True); m.view_on(); core = []
    for i in range(2700): m.run_frames(1); v = m.view(); v[v == 8] = 0; core.append(v.copy())
    F = [];
    for i, f in enumerate(film.frames()):
        if i >= 2600: break
        F.append(colours(f))
    n = len(F); score = {d: np.mean([(F[i] == core[i + d]).mean() for i in range(300, 340)]) for d in range(-6, 7)}; d = max(score, key=score.get); L = range(max(0, -d), min(n, 2500)); e = np.array([int((F[i] != core[i + d]).sum()) for i in L])
    print(f'{len(e)} television frames compared (shift {d}): {int((e == 0).sum())} are the same in all 76,800 pixels; the greatest difference is {e.max()} pixels, on average {e.mean():.1f}'); w = np.argsort(-e)[:8]; print('worst:', [(int(L[k]), int(e[k])) for k in w])
    if sys.argv[1:]:
        from PIL import Image
        k = L[int(e.argmax())]; pal = np.array([show.rgb(i) for i in range(16)], np.uint8); o = np.concatenate([pal[F[k]], pal[core[k + d]], np.repeat((F[k] != core[k + d])[..., None] * np.uint8(255), 3, 2)], 1); Image.fromarray(o).resize((1920, 480), Image.NEAREST).save(sys.argv[1])
