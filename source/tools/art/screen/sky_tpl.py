"""Template for the sky behind the figure, 256 x 192 real pixels: bands of storm clouds that turn around the place of the moon.  -> up/sky_tpl.png"""
from zx import *
W, H = 256, 192; MX, MY = 128, 94
def clouds():
    y, x = np.mgrid[0:H, 0:W]; dx, dy = x + .5 - MX, (y + .5 - MY) * 1.15; r = np.hypot(dx, dy); a = np.arctan2(dy, dx)
    rng = np.random.default_rng(5); n = sum(np.sin(a * k + r * f + p) * w for k, f, p, w in zip((2, 5, 9, 14, 21), (.05, -.04, .07, .1, -.13), rng.uniform(0, 6.28, 5), (.5, .45, .35, .28, .2)))
    band = np.sin(3 * a - r * .062 + 1.1) + .55 * n; m = (band > .1) & (r > 47)
    return m, r
def picture():
    m, r = clouds(); o = np.zeros((H, W, 3), np.uint8); o[m] = PAL['W']; o[ellipse(W, H, MX, MY, 40)] = PAL['Y']; return o
if __name__ == "__main__":
    os.makedirs(os.path.join(HERE, 'up'), exist_ok=True); p = picture(); big(p, 16).save(os.path.join(HERE, 'up/sky_tpl.png'), optimize=True)
