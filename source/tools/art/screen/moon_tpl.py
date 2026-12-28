"""Template of the title picture below the lettering, 256 x 144 real pixels (screen lines 48 to 191): flat areas with black edges, one colour letter per
pixel.  The demoness holds the hell moon between her horns and conjures it with both hands. -> tmp/moon_tpl.png, up/moon_tpl.png"""
from zx import *
W, H = 256, 144; CX = 128; TOP = 48                                                  # all y below are lines of the screen
MOON = 128, 94, 40                                                                   # middle, radius
def P(pts, wd=None): return shape(W, H, [(x, y - TOP) for x, y in pts], wd)
def mir(m): return m | m[:, ::-1]
def R(pts, wd=None): return mir(P([(CX + x, y) for x, y in pts], wd))
def disc(cx, cy, r): return ellipse(W, H, cx, cy - TOP, r)
class Canvas:
    """colour letter and name of the part per pixel; later things cover earlier ones and get a black edge"""
    def __init__(s): s.a = np.full((H, W), 'k'); s.part = np.full((H, W), '      ')
    def add(s, m, c, name, edge=2):
        if edge: g = grow(m, edge, edge > 1); s.a[g] = 'k'; s.part[g] = ''
        s.a[m] = c; s.part[m] = name
    def cut(s, m): s.a[m] = 'k'
def scene(moon=True):
    C = Canvas()
    # wings: arm with a claw, membrane between five fingers, all the way to the edge of the picture
    C.add(R([(30, 176), (34, 158), (44, 148), (55, 128), (66, 104), (78, 84), (90, 70), (95, 55), (99, 70), (110, 82), (122, 100), (127.6, 118), (127.6, 150), (122, 143), (116, 158), (107, 150), (98, 170), (88, 160), (78, 178), (66, 170), (52, 184), (40, 186)]), 'M', 'wing', 2)
    for q in ([(92, 70), (112, 98), (122, 142)], [(92, 71), (106, 108), (107, 149)], [(91, 72), (95, 118), (88, 159)], [(90, 73), (82, 122), (66, 169)], [(88, 74), (70, 116), (46, 168)]): C.cut(R(curve(q, 8), 1.5))
    # moon
    if moon: C.add(disc(*MOON), 'Y', 'moon', 2)
    # hair, falling behind the collar
    C.add(R([(8, 136), (14, 140), (18, 156), (20, 176), (12, 172), (9, 160)]), 'W', 'hair', 1); C.cut(R([(12, 142), (14.6, 158), (15.6, 172)], 1.1))
    # breastplate
    C.add(R([(0, 166), (18, 164), (27, 170), (28, 192), (0, 192)]), 'W', 'armour', 2)
    # upper arms, elbows, forearms raised, gauntlets with spread claws
    C.add(R([(47, 176), (60, 182), (69, 176)], [15, 15, 13]), 'W', 'arm', 2)
    C.add(R([(70, 176), (74, 160), (75, 146)], [13, 12, 9]), 'W', 'arm', 2); C.add(R([(64, 184), (70, 190), (80, 180), (75, 170), (66, 174)]), 'W', 'arm', 1)
    C.add(R([(69, 150), (80.6, 149), (83, 143), (67, 144)]), 'W', 'arm', 1)
    hand = R([(70, 143), (80, 143), (82, 134), (79, 128), (71, 128), (67.6, 134)])
    for q, w in (([(71, 130), (67, 121), (68.6, 111)], [4, 3.4, 1.2]), ([(74, 128), (73, 117), (76, 106)], [4, 3.4, 1.2]), ([(77.6, 128), (80, 118), (84.6, 109)], [4, 3.4, 1.2]), ([(80.6, 131), (86, 123), (91.6, 117)], [4, 3.2, 1.2]), ([(69, 137), (62.4, 133), (58, 126)], [4, 3.4, 1.2])): hand |= R(curve(q, 6), [w[0] + (w[1] - w[0]) * i / 6 if i <= 6 else w[1] + (w[2] - w[1]) * (i - 6) / 6 for i in range(13)])
    C.add(hand, 'W', 'hand', 2)
    # shoulder armour with spikes
    for a, b, c in (((24, 166), (29, 147), (36, 163)), ((37, 163), (47, 143), (49, 166)), ((49, 168), (65, 154), (59, 176))): C.add(R([a, b, c]), 'W', 'spike', 1)
    C.add(R([(18, 170), (27, 162), (41, 160), (54, 166), (61, 177), (58, 189), (49, 184), (40, 189), (30, 185), (20, 180)]), 'W', 'armour', 2)
    # high collar
    C.add(R([(0, 160), (8, 159), (17, 148), (20, 162), (13, 173), (0, 178)]), 'W', 'collar', 2)
    # head
    C.add(R([(0, 131), (7.6, 132), (11.6, 137), (11.8, 148), (9, 156), (3.4, 163), (0, 164)]), 'W', 'face', 2)
    # horns: from the temples around the moon
    C.add(R(curve([(5, 136), (20, 141), (38, 133), (49, 116), (52.6, 96), (49.6, 76), (41, 61), (33, 53)]), [12 - 10.8 * (i / 70) ** 1.25 for i in range(71)]), 'W', 'horn', 2)
    for x, y, u, v in ((18, 140, 1, 6), (26, 139, 3, 6), (34, 135, 4.6, 5), (41, 128, 5.4, 3.4), (46, 119, 5.6, 2), (49.6, 109, 5.4, .8), (51, 98, 5, -.4), (50.6, 87, 4.6, -1.4)): C.cut(R([(x - u, y - v), (x + u, y + v)], 1.))
    # brow band with a crescent, eyes, nose, mouth
    C.cut(R([(3, 146), (10, 142.4), (10.4, 145.6), (4, 148.6)])); C.cut(R([(0, 158), (4, 157.6), (4, 158.8), (0, 159.2)])); C.cut(R([(1, 153), (2, 153), (2, 154), (1, 154)])); C.cut(R([(0, 140.6), (6, 137.6), (11, 138.4), (11, 139.4), (6, 138.8), (0, 142)]))
    return C
def picture(C): return np.array([[PAL[k] for k in r] for r in C.a], np.uint8)
if __name__ == "__main__":
    C = scene(); a = picture(C); os.makedirs(os.path.join(HERE, 'up'), exist_ok=True); save(a, 'tmp/moon_tpl.png'); big(a, 5).save(os.path.join(HERE, 'tmp/moon_tpl_5.png')); big(a, 16).save(os.path.join(HERE, 'up/moon_tpl.png'), optimize=True)
