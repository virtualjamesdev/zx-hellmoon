"""Templates for the moon of the title, 256 x 144 real pixels: three discs of 80 pixels - asleep, waking, awake.  The hell moon is a living eye whose
pupil is itself a crescent moon.  -> up/eye_tpl.png; and the word, 256 x 48 in the middle of 256 x 144 -> up/word_tpl.png"""
from zx import *
import letters
W, H = 256, 144; R = 40; MID = (42, 72), (128, 72), (214, 72)
def lens(cx, cy, w, h, tilt=0):
    """opening between two lids: w wide, h high"""
    y, x = np.mgrid[0:H, 0:W]; u = (x + .5 - cx) / (w / 2); a = np.clip(1 - u * u, 0, 1); return (np.abs(u) < 1) & (np.abs(y + .5 - cy) <= h / 2 * a ** .8)
def crescent(cx, cy, r, s=1): return ellipse(W, H, cx, cy, r) & ~ellipse(W, H, cx + s * r * .55, cy, r * .92)
def eyes():
    a = np.full((H, W), 'k')
    for i, (cx, cy) in enumerate(MID):
        d = ellipse(W, H, cx, cy, R); a[d] = 'Y'; h = (0, 20, 42)[i]
        if h == 0: a[shape(W, H, [(cx - 33 + 66 * t, cy + 9 * (1 - (2 * t - 1) ** 2)) for t in np.linspace(0, 1, 25)], 2.2)] = 'k'; continue
        o = lens(cx, cy, 72, h); a[grow(o, 2, True) & d] = 'k'; a[o] = 'W'; iris = ellipse(W, H, cx, cy, 17) & o; a[grow(ellipse(W, H, cx, cy, 17), 1) & o] = 'k'; a[iris] = 'R'; a[grow(crescent(cx, cy, 8.6), 1, True) & iris] = 'k'; a[crescent(cx, cy, 8.6) & o] = 'k'
    return a
def pic(a): return np.array([[PAL[k] for k in r] for r in a], np.uint8)
if __name__ == "__main__":
    os.makedirs(os.path.join(HERE, 'up'), exist_ok=True); e = pic(eyes()); w = np.zeros((H, W, 3), np.uint8); m = letters.mask(); w[48:96][m] = PAL['Y']
    big(e, 16).save(os.path.join(HERE, 'up/eye_tpl.png'), optimize=True); big(w, 16).save(os.path.join(HERE, 'up/word_tpl.png'), optimize=True); show([big(e, 4), big(w, 4)], 'tmp/eye_word.png')
