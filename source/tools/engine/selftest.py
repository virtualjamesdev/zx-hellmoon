"""Random walks: incremental drawing must equal a full redraw over a buffer filled with noise."""
import random, sys, time
from fly import *
def walk(s, n, seed, box=(10, 36, 124, 76), start=(20.03125, 52.03125)):
    R = random.Random(seed); x, y = start; a = 0; sec = locate(s, x, y)
    for _ in range(n):
        a = (a + R.choice((-12, -5, -2, 0, 0, 2, 5, 12))) & 255; t = a * math.pi / 128; v = R.choice((0, .3, .6, .9))
        nx, ny = ((x + v * math.cos(t)) * 16 // 1 + .5) / 16, ((y + v * math.sin(t)) * 16 // 1 + .5) / 16; k = locate(s, nx, ny)
        if k >= 0 and s[k].ceil > s[k].floor + 11 and all(locate(s, nx + p, ny + q) >= 0 for p, q in ((1, 0), (-1, 0), (0, 1), (0, -1))) and \
           not any(min(p[0] for p in zip(*[(w.p[0],) for w in P])) - 1 < nx < max(w.p[0] for w in P) + 1 and min(w.p[1] for w in P) - 1 < ny < max(w.p[1] for w in P) + 1 for P in s[k].pillars): x, y, sec = nx, ny, k
        else: a = (a + 37) & 255
        if R.random() < .004:
            while True:
                x, y = (int(R.uniform(box[0], box[2]) * 16) + .5) / 16, (int(R.uniform(box[1], box[3]) * 16) + .5) / 16; sec = locate(s, x, y)
                if sec >= 0 and all(locate(s, x + p, y + q) >= 0 for p, q in ((1, 0), (-1, 0), (0, 1), (0, -1))): break
        yield x, y, a, sec
if __name__ == "__main__":
    seed = int(sys.argv[1]); v, s = build(TEST, TEST_PILLARS); bot = [192 - 8 * (0, 0, 2, 3, 4, 4, 3, 2)[c - 10] if 10 <= c < 18 else 192 for c in range(32)]
    A, B = [Engine(v, s, art0.TEX, art0.INK, bottom=bot) for _ in range(2)]
    rng = np.random.default_rng(seed); bad = 0; eye = 11; t0 = time.time(); n = 0
    for x, y, a, sec in walk(s, int(sys.argv[2]), seed):
        want = s[sec].floor + 11; eye += max(-2, min(2, want - eye)); args = (int(x * 32), int(y * 32), a, eye, sec)
        f, at = A.frame(*args); n += 1
        for k in (0, 1): B.fb[k][:] = rng.integers(0, 256, (128, 32), np.uint8); B.at[k][:] = 0x3F; B.CT[k] = [64] * 32; B.CB[k] = bot[:]
        g, bt = B.frame(*args); f[:, :2] = g[:, :2] = f[:, 30:] = g[:, 30:] = 0
        for c in range(32): f[bot[c] - 64:, c] = g[bot[c] - 64:, c] = 0
        d = np.argwhere(f != g)
        vis = np.zeros((16, 32), bool)                                    # attributes matter only where ink pixels are set
        for r_ in range(16): vis[r_] = f[r_ * 8:r_ * 8 + 8].any(0)
        da = np.argwhere((at != bt) & vis)
        if len(d) or len(da):
            bad += 1
            if bad <= 4: print("seed", seed, "frame", A.n, args, "pixel rows differ:", len(d), d[:3].tolist(), "attr:", len(da), da[:3].tolist())
    print(f"seed {seed}: {n} frames, {bad} mismatches, {A.holes} unfilled columns, {A.oob} texture columns too short  ({time.time()-t0:.0f}s)"); print("\n".join(map(str, A.ooblog[:5])))
