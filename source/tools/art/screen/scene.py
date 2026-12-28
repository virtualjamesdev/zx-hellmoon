"""The picture of the title, HELLMOON: puts the drawings (native/*.png, one pixel per block) together and gives every cell of 8 x 2 pixels - the title
program changes the colours on every second line - a material and a class: how far it is from the moon, or how high above the fire.
scene.py -> tmp/show.png"""
from zx import *
import moon_tpl, letters, font
W, H = 256, 192; MX, MY, MR = 128, 94, 40                                            # the moon
FLAMES = 76                                                                          # the 16 strips of the fire itself, lines 152 to 183
TEXT = 92                                                                            # the four strips of the line of text
MATS = ['sky', 'horn', 'face', 'hair', 'arm', 'wing', 'fire', 'word', 'moon', 'edge']  # edge: the border of the television picture
NC = 32                                                                              # classes of distance
BLACK, BLUE, RED, MAGENTA, GREEN, CYAN, YELLOW, WHITE = range(8)
def letters_of(name): return hue(np.asarray(Image.open(os.path.join(HERE, 'native', name + '.png')).convert('RGB')).astype(float))
B8 = np.array([[0,32,8,40,2,34,10,42],[48,16,56,24,50,18,58,26],[12,44,4,36,14,46,6,38],[60,28,52,20,62,30,54,22],[3,35,11,43,1,33,9,41],[51,19,59,27,49,17,57,25],[15,47,7,39,13,45,5,37],[63,31,55,23,61,29,53,21]]) / 64
PART = dict(horn='horn', face='face', hair='hair', wing='wing', hand='arm', arm='arm', armour='arm', spike='arm', collar='arm')
def distance(x, y): return np.hypot(x - MX, y - MY)
def classes():
    """class of distance of every cell.  The light spreads from the line of the eye, upwards and downwards, in the shape of a flat arrow: from one cell to the next its
    front moves by one strip of two lines.  So a border between two colours is a straight, slightly slanted line and never a stair of 8 pixels"""
    s, c = np.mgrid[0:96, 0:32]; return np.clip((np.abs(s - MY // 2) + np.abs(np.where(c < 16, 15 - c, c - 16))) // 2, 0, NC - 1).astype(int)
def moonclass(s, c, n=32):
    """light on the moon: 0 at its lower edge, n - 1 at the upper one; flat arcs, as if it were lit from above and below"""
    return int(np.clip((1 - (s * 2 + 1 - MY) / (MR - (c * 8 + 4 - MX) ** 2 / 140)) / 2 * n, 0, n - 1))
def fireclass(s, c, n=17):
    """height above the ground, in relation to the height of the tongues there"""
    import fire; return int(np.clip((91 - s) / fire.low(c * 8 + 4), 0, n - 1))
def scene(flames=None, look=0):
    """look: picture of the eye -> pixels [192][256], material [96][32] (-1: nothing in the cell), class [96][32]"""
    import eye
    y, x = np.mgrid[0:H, 0:W]; d = distance(x + .5, y + .5); moon = d <= MR
    fig = np.full((H, W), 'k'); fig[48:] = letters_of('queen'); w = np.full((H, W), 'k'); w[48:] = letters_of('wings'); fig[fig == 'M'] = 'k'; fig[(w == 'M')] = 'M'; fig[fig == 'Y'] = 'k'
    part = np.full((H, W), '', object); part[48:] = np.char.strip(moon_tpl.scene().part); part[part == 'moon'] = ''
    body = np.isin(fig, ('W', 'M')); solid = grow(body | (part != ''), 2, True)                                         # a black line of two pixels around the figure
    word = np.zeros((H, W), bool); word[:48] = letters_of('word')[48:96] == 'Y'; hull = np.zeros((H, W), bool); hull[:48] = letters.mask(); hull = grow(hull, 3, True)
    for m_, top in ((font.tiny('VER'), 18), (font.number(17), 24)): h, w_ = m_.shape; word[top:top + h, 200 - w_ // 2:200 - w_ // 2 + w_] |= m_      # the number of the version in the last O
    clouds = letters_of('clouds') == 'W'; halo = (d > MR + 3) & (np.clip(1.12 - (d - MR) / 21, 0, 1) > B8[y & 7, x & 7]); sky = (clouds | halo) & (d > MR + 3)
    sky &= ~((y > 136) & (np.abs(x + .5 - MX) < 64))                                                                      # no clouds in the small gaps between head and arms
    bits = (sky & ~solid & ~hull) | body; bits[:48] = (sky & ~hull)[:48] | word[:48]
    disc = np.zeros((H, W), bool); disc[MY - MR:MY + MR, MX - MR:MX + MR] = eye.frames()[0][look]; bits |= disc & moon & ~solid
    bits[TEXT * 2:] = False; hot = np.zeros((96, 32)); fire_ = np.zeros((96, 32), bool)
    if flames is not None:                                                                                                # cells that belong to the fire: at least a third of them burns, on average over the loop
        f = np.zeros((len(flames), H, W), bool); f[:, FLAMES * 2:FLAMES * 2 + 32] = flames; hot = f.reshape(len(flames), 96, 2, 32, 8).mean((0, 2, 4)); fire_ = burning(hot); bits = np.where(np.repeat(np.repeat(fire_, 2, 0), 8, 1), f[0], bits)
    part[(part == '') & (d > MR) & (d < MR + 12) & ~(moon & disc)] = 'horn'                                              # the glow between the moon and the horns
    mat = np.full((96, 32), -1); cls = classes(); m = {k: i for i, k in enumerate(MATS)}
    for s in range(96):
        for c in range(32):
            q = slice(s * 2, s * 2 + 2), slice(c * 8, c * 8 + 8); b = bits[q]
            if not b.any(): continue
            n = {}
            if fire_[s, c]: mat[s, c] = m['fire']; continue
            whose = np.array([['moon' if o else PART.get(a, 'sky') for a, o in zip(*z)] for z in zip(part[q], (disc & moon & ~solid)[q])], object); whose[word[q]] = 'word'
            for k in whose[b]: n[k] = n.get(k, 0) + (1 if k == 'sky' else 4)
            k = max(n, key=n.get); mat[s, c] = m[k]; bits[q] &= whose == k                                                # what does not get its own colour becomes part of the black lines
            if k == 'face': cls[s, c] = 14                                                                               # one tone
    return bits, mat, cls
def burning(hot):
    """the cells that belong to the fire: everything below the highest strip in which a tongue burns for some time.  In there nothing else is drawn"""
    o = np.zeros(hot.shape, bool)
    for c in range(32): o[min(np.nonzero(hot[:, c] > .12)[0]):TEXT, c] = True
    return o
def fire_pictures(F):
    """the lines of the fire with what is behind it -> [8][32][256]"""
    bits, mat, _ = scene(F); q = slice(FLAMES * 2, FLAMES * 2 + 32); f = np.repeat(np.repeat(mat == MATS.index('fire'), 2, 0), 8, 1)[q]; hot = np.zeros((96, 32)); hot[FLAMES:FLAMES + 16] = F.reshape(len(F), 16, 2, 32, 8).mean((0, 2, 4)); f |= np.repeat(np.repeat(burning(hot), 2, 0), 8, 1)[q]; return np.array([np.where(f, p, bits[q]) for p in F])
# colours by class.  Digits: colour, + 8 bright.  The sky glows from white over yellow, red and magenta to blue, the armour is steel in moonlight
def ramp(*p):
    """(class, colour) ... -> colour of all classes"""
    o = np.zeros(NC, int)
    for a, q in p: o[a:] = q
    return o
HELL = dict(sky=ramp((0, 15), (1, 14), (6, 10), (12, 11), (17, 3), (21, 9), (26, 1)), horn=ramp((0, 14), (14, 10)), face=ramp((0, 14)), hair=ramp((0, 10), (8, 2)),
    arm=ramp((0, 15), (4, 13), (14, 5), (16, 9), (25, 1)), wing=ramp((0, 14), (6, 10), (11, 11), (18, 3), (21, 9), (26, 1)), fire=ramp((0, 15), (4, 14), (11, 10)))
def rgb(i): v = 255 if i & 8 else 205; return (v if i & 2 else 0, v if i & 4 else 0, v if i & 1 else 0)
def paint8x2(bits, ink, paper=None):
    o = np.zeros((H, W, 3), np.uint8); T = np.array([rgb(i) for i in range(16)], np.uint8); i = np.repeat(np.repeat(ink, 2, 0), 8, 1); p = np.zeros_like(i) if paper is None else np.repeat(np.repeat(paper, 2, 0), 8, 1); return np.where(bits[..., None], T[i], T[p])
LAVA = [15] * 3 + [14] * 7 + [10] * 7 + [11] * 5 + [3] * 2
def lava(p): return LAVA[max(0, min(23, p))]
def moonink(s, c): k = moonclass(s, c); return 10 if k < 4 else 14 if k < 13 else 15
def inks(mat, cls, R=HELL):
    ink = np.zeros((96, 32), int)
    for s in range(96):
        for c in range(32):
            k = mat[s, c]
            if k >= 0: n = MATS[k]; ink[s, c] = lava(s + (c >> 1) // 4 - 1) if n == 'word' else moonink(s, c) if n == 'moon' else R[n][fireclass(s, c)] if n == 'fire' else R[n][cls[s, c]]
    return ink
if __name__ == "__main__":
    import fire; b, m, c = scene(np.array(fire.frames())); o = paint8x2(b, inks(m, c)); show([o], 'tmp/show.png', 5); print({k: int((m == i).sum()) for i, k in enumerate(MATS)})
