"""Fly the reference renderer along a path: contact sheet, GIF and cost statistics."""
import sys, math
from level import *; from ref import *; import art0
WAY = [(14, 52, 0), (24, 53, 0), (36, 52, 0), (44, 52, 0), (56, 52, 0), (66, 52, 0), (72, 46, 700), (80, 44, 1100), (90, 50, 700), (92, 52, 0), (99, 52, 0), (108, 50, 300), (116, 56, 2048)]
def path(way, step=1.0, turn=48):
    x, y, a = way[0]; yield x, y, a
    for tx, ty, ta in way[1:]:
        n = max(1, int(max(math.hypot(tx - x, ty - y) / step, abs(ta - a) / turn))); x0, y0, a0 = x, y, a
        for i in range(1, n + 1): f = i / n; x, y, a = x0 + (tx - x0) * f, y0 + (ty - y0) * f, a0 + (ta - a0) * f; yield x, y, a
def run(E, s, pts):
    sec, eye = 0, None
    for x, y, a in pts:
        x, y = (int(x * 16) + .5) / 16, (int(y * 16) + .5) / 16
        if not inside(s[sec].poly, x, y): sec = max(0, locate(s, x, y))
        want = s[sec].floor + 11; eye = want if eye is None else eye + max(-2, min(2, want - eye))
        yield (x, y, a), E.frame(int(x * 16) * 2 + 1, int(y * 16) * 2 + 1, int(a / 16) & 255, eye, sec)
def sheet(frames, path, n=10):
    from PIL import Image
    W = Image.new("RGB", (520 + 512, 264 * ((n + 1) // 2)))
    for i in range(n): W.paste(to_img(*frames[i * (len(frames) - 1) // (n - 1)]), ((i % 2) * 520, (i // 2) * 264))
    W.save(path)
if __name__ == "__main__":
    out = sys.argv[1]; cols = tuple(map(int, sys.argv[2].split(','))) if len(sys.argv) > 2 else (2, 30)
    v, s = build(TEST, TEST_PILLARS); E = Engine(v, s, art0.TEX, art0.INK, cols); F = []
    for p, f in run(E, s, path(WAY)): F.append(f)
    sheet(F, out + ".png"); ims = [to_img(*f) for f in F]; ims[0].save(out + ".gif", save_all=True, append_images=ims[1:], duration=40, loop=0)
