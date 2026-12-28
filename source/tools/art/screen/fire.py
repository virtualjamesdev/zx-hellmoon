"""The fire in front of the title figure: a loop of 8 pictures, 256 x 32 pixels, exact to one pixel.  Every tongue is a leaning blade with a thin black
outline and a dark core line, tall ones stand behind short ones; height and lean swing with whole periods per loop.  fire.py -> tmp/fire.png"""
from zx import *
FW, FH, FN = 256, 32, 8
def tongue(x0, w, h, lean, t, ph, core):
    """one tongue -> filled, line"""
    a = 2 * np.pi * t / FN; hh = h * (.80 + .20 * np.sin(a + ph)); y, x = np.mgrid[0:FH, 0:FW]; up = FH - .5 - y; u = np.clip(up / hh, 0, 1)
    mid = x0 + lean * u ** 1.4 + (1. + 3.2 * u) * u * np.sin(a - u * 4.2 + ph * 1.7); d = (x + .5 - mid + FW / 2) % FW - FW / 2
    half = w / 2 * ((1 - u) ** .72) * (1 + .22 * np.sin(u * 7 - a + ph)) ; m = (np.abs(d) < half) & (up < hh); c = np.zeros_like(m)
    if core: uc = np.clip(up / (hh * .62), 0, 1); hc = w * .27 * (1 - uc) ** .8; e = (np.abs(d) < hc) & (up < hh * .62); c = grow(e, 1) & ~e & m
    return m, c
def low(x): """the fire is lower in front of the figure"""; return .56 + .5 * float(np.clip((abs(x - FW / 2) - 66) / 34, 0, 1))
def frames(seed=11, n=27):
    r = np.random.default_rng(seed); T = []
    for i in range(n): big_ = i % 3 == 0; T.append((i * FW / n + r.uniform(-3, 3), r.uniform(19, 25) if big_ else r.uniform(13, 18), r.uniform(29, 35) if big_ else r.uniform(16, 25), r.uniform(-4, 4), r.uniform(0, 6.28), big_ or i % 3 == 1))
    T = [(x, w * (.75 + .25 * low(x)), h * low(x), *q) for x, w, h, *q in T]; T.sort(key=lambda q: -q[2]); out = []
    for t in range(FN):
        o = np.zeros((FH, FW), bool)
        for x0, w, h, l, ph, core in T:
            m, c = tongue(x0, w, h, l, t, ph, core); g = np.roll(m, 1, 1) | np.roll(m, -1, 1) | m; g[:-1] |= m[1:]; o &= ~g; o |= m & ~c
        for i, (x0, w, h, l, ph, core) in enumerate(T[:12]):                                                             # sparks that tear off
            k = (t + i * 3) % FN
            if h > 20 and k < 3: x = int(x0 + l * 1.1 + k) % FW; y = 6 - 2 * k; o[y:y + 2, x:x + 2 - (k > 1)] = True
        o[-2:] = True; out.append(o)
    return out
if __name__ == "__main__":
    f = frames(); show([big(np.where(q[..., None], 255, 0) * np.array([1, .6, 0]), 4) for q in f[:4]], 'tmp/fire.png'); print([round(float(q.mean()), 2) for q in f])
