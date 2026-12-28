"""HELLMOON's own typeface, 8 x 8 pixels: small blackletter capitals, forged like the logo - split heads, feet that end in a point.
glyph(c) -> 8 bytes, text(s) -> pixels.   font.py -> tmp/font.png
With flat=True: a flat one, 6 pixels high, for the labels of the status bar: they keep their distance from the line of messages below them."""
from zx import *
G, F = {}, {}
def put(names, art, G=G, high=8):
    rows = [r for r in art.strip('\n').split('\n')]; assert len(rows) == high, names; rows += [''] * (8 - high)
    for i, n in enumerate(names.split()): G[n] = [''.join('X' if q == 'X' else '.' for q in r[i * 9:i * 9 + 8].ljust(8)) for r in rows]
put("A B C D E F G", """
..XXX..  XXXXXX.  ..XXXX.  XXXXX..  XXXXXXX  XXXXXXX  ..XXXX.
.XX.XX.  .XX..XX  .XX..XX  .XX.XX.  .XX...X  .XX...X  .XX..XX
XX...XX  .XX..XX  XX....X  .XX..XX  .XX.X..  .XX.X..  XX....X
XX...XX  .XXXXX.  XX.....  .XX..XX  .XXXX..  .XXXX..  XX.....
XXXXXXX  .XX..XX  XX.....  .XX..XX  .XX.X..  .XX.X..  XX..XXX
XX...XX  .XX..XX  XX....X  .XX..XX  .XX...X  .XX....  XX...XX
XX...XX  XXXXXX.  .XX..XX  .XX.XX.  XXXXXXX  .XX....  .XX..XX
X.....X  X......  ..XXXX.  XXXXX..  X.....X  .X.....  ..XXXX.
""")
put("H I J K L M N", """
X.....X  XXXXXX.  ..XXXXX  X....XX  XX.....  X.....X  X.....X
XX...XX  X.XX..X  ....XX.  XX..XX.  .XX....  XX...XX  XX...XX
XX...XX  ..XX...  ....XX.  XX.XX..  .XX....  XXX.XXX  XXX..XX
XXXXXXX  ..XX...  ....XX.  XXXX...  .XX....  XXXXXXX  XXXX.XX
XX...XX  ..XX...  ....XX.  XXXXX..  .XX....  XX.X.XX  XX.XXXX
XX...XX  ..XX...  XX..XX.  XX.XX..  .XX...X  XX...XX  XX..XXX
XX...XX  X.XX..X  XX..XX.  XX..XX.  .XX..XX  XX...XX  XX...XX
X.....X  .XXXXXX  .XXXX..  X....XX  XXXXXXX  X.....X  X.....X
""")
put("O P Q R S T U", """
..XXX..  XXXXXX.  ..XXX..  XXXXXX.  .XXXXX.  XXXXXXX  X.....X
.XX.XX.  .XX..XX  .XX.XX.  .XX..XX  XX...XX  X.XX..X  XX...XX
XX...XX  .XX..XX  XX...XX  .XX..XX  XX....X  ..XX...  XX...XX
XX...XX  .XX..XX  XX...XX  .XX..XX  .XXXX..  ..XX...  XX...XX
XX...XX  .XXXXX.  XX...XX  .XXXXX.  ...XXXX  ..XX...  XX...XX
XX...XX  .XX....  XX.X.XX  .XX.XX.  X....XX  ..XX...  XX...XX
.XX.XX.  .XX....  .XXXXX.  .XX..XX  XX...XX  ..XX...  .XX.XXX
..XXX..  .X.....  ..XX..X  .X....X  .XXXXX.  ..X....  ..XXX.X
""")
put("V W X Y Z ! ?", """
X.....X  X.....X  X.....X  X.....X  XXXXXXX  ..XX...  .XXXX..
XX...XX  XX...XX  XX...XX  XX...XX  X...XX.  ..XX...  XX..XX.
XX...XX  XX...XX  .XX.XX.  .XX.XX.  ...XX..  ..XX...  X...XX.
XX...XX  XX.X.XX  ..XXX..  ..XXX..  ..XX...  ..XX...  ...XX..
XX...XX  XXXXXXX  ..XXX..  ...XX..  .XX....  ..XX...  ..XX...
.XX.XX.  XXX.XXX  .XX.XX.  ...XX..  XX.....  ..X....  ..X....
..XXX..  XX...XX  XX...XX  ...XX..  XX...XX  .......  .......
...X...  X.....X  X.....X  ...X...  XXXXXXX  ..XX...  ..XX...
""")
put("0 1 2 3 4 5 6", """
..XXX..  ...XX..  .XXXX..  .XXXX..  ....XX.  XXXXXX.  ..XXXX.
.XX.XX.  ..XXX..  XX..XX.  XX..XX.  ...XXX.  XX...X.  .XX..X.
XX...XX  .XXXX..  X...XX.  ....XX.  ..XXXX.  XX.....  XX.....
XX.X.XX  ...XX..  ...XX..  ..XXX..  .XX.XX.  XXXXX..  XXXXX..
XX.X.XX  ...XX..  ..XX...  ....XX.  XX..XX.  ....XX.  XX..XX.
XX...XX  ...XX..  .XX....  X...XX.  XXXXXXX  X...XX.  XX..XX.
.XX.XX.  ...XX..  XX...X.  XX..XX.  ....XX.  XX..XX.  .XX.XX.
..XXX..  ..XXXX.  XXXXXX.  .XXXX..  ....X..  .XXXX..  ..XXX..
""")
put("7 8 9 . : - ,", """
XXXXXXX  .XXXX..  .XXX...  .......  .......  .......  .......
XX...XX  XX..XX.  XX.XX..  .......  ..XX...  .......  .......
....XX.  XX..XX.  XX..XX.  .......  ..XX...  .......  .......
...XX..  .XXXX..  XX..XX.  .......  .......  XXXXXX.  .......
...XX..  XX..XX.  .XXXXX.  .......  .......  .XXXXXX  .......
..XX...  XX..XX.  ....XX.  .......  ..XX...  .......  ..XX...
..XX...  XX..XX.  X..XX..  ..XX...  ..XX...  .......  ..XX...
..X....  .XXXX..  .XXX...  ..XX...  .......  .......  .XX....
""")
put("' / + * [ ]", """
..XX...  ......X  .......  .......  ..XXXX.  .XXXX..
..XX...  .....XX  ...X...  ...X...  ..XX...  ...XX..
.XX....  ....XX.  ...X...  .X.X.X.  ..XX...  ...XX..
.......  ...XX..  .XXXXX.  ..XXX..  ..XX...  ...XX..
.......  ..XX...  ...X...  .XXXXX.  ..XX...  ...XX..
.......  .XX....  ...X...  ..XXX..  ..XX...  ...XX..
.......  XX.....  .......  .X.X.X.  ..XX...  ...XX..
.......  X......  .......  ...X...  ..XXXX.  .XXXX..
""")
put("A E F H L M O", """
..XXX..  XXXXXXX  XXXXXXX  X.....X  XX.....  X.....X  ..XXX..
.XX.XX.  .XX...X  .XX...X  XX...XX  .XX....  XX...XX  .XX.XX.
XX...XX  .XXXX..  .XXXX..  XXXXXXX  .XX....  XXX.XXX  XX...XX
XXXXXXX  .XX....  .XX....  XX...XX  .XX...X  XX.X.XX  XX...XX
XX...XX  .XX...X  .XX....  XX...XX  .XX..XX  XX...XX  .XX.XX.
X.....X  XXXXXXX  .X.....  X.....X  XXXXXXX  X.....X  ..XXX..
""", F, 6)
put("P S T 0 1 2 3", """
XXXXXX.  .XXXXX.  XXXXXXX  ..XXX..  ...XX..  .XXXX..  .XXXX..
.XX..XX  XX...XX  X.XX..X  .XX.XX.  ..XXX..  XX..XX.  XX..XX.
.XX..XX  .XXXX..  ..XX...  XX...XX  .X.XX..  ...XX..  ..XXX..
.XXXXX.  ...XXXX  ..XX...  XX...XX  ...XX..  ..XX...  ....XX.
.XX....  XX...XX  ..XX...  .XX.XX.  ...XX..  .XX..X.  XX..XX.
.X.....  .XXXXX.  ..X....  ..XXX..  ..XXXX.  XXXXXX.  .XXXX..
""", F, 6)
put("4 5 6 7 8 9 .", """
...XXX.  XXXXXX.  ..XXXX.  XXXXXXX  .XXXX..  .XXXX..  .......
..XXXX.  XX...X.  .XX....  X...XX.  XX..XX.  XX..XX.  .......
.XX.XX.  XXXXX..  XXXXX..  ...XX..  .XXXX..  XX..XX.  .......
XXXXXXX  ....XX.  XX..XX.  ..XX...  XX..XX.  .XXXXX.  .......
....XX.  XX..XX.  XX..XX.  ..XX...  XX..XX.  ....XX.  ..XX...
....X..  .XXXX..  .XXXX..  ..X....  .XXXX..  .XXXX..  ..XX...
""", F, 6)
G[' '] = F[' '] = ['........'] * 8
def glyph(c, flat=False): return bytes(int(r.replace('X', '1').replace('.', '0'), 2) for r in (F if flat else G)[c])
def text(s, flat=False): return np.unpackbits(np.array([list(glyph(c, flat)) for c in s.upper()], np.uint8)[:, :, None], axis=2).transpose(1, 0, 2).reshape(8, -1).astype(bool)
# ------------------------------------------------------------ the number of this version of the game, from the file VERSION: on the title in the last O, in the
# status bar carved into the stone at the right
VERSION = open(os.path.join(HERE, '..', '..', '..', 'VERSION')).read().strip()
TINY = dict(zip('0123456789.VER', (g.split() for g in """### #.# #.# #.# ###|.#. ##. .#. .#. ###|##. ..# .#. #.. ###|##. ..# .#. ..# ##.|#.# #.# ### ..# ..#|### #.. ##. ..# ##.|.## #.. ### #.# ###
### ..# .#. .#. .#.|### #.# ### #.# ###|### #.# ### ..# ##.|. . . . #|#.# #.# #.# #.# .#.|### #.. ##. #.. ###|##. #.# ##. #.# #.#""".replace('\n', '|').split('|'))))
def close(parts): return np.concatenate([np.pad(p, ((0, 0), (0, 1))) for p in parts], 1)[:, :-1]
def tiny(s): return close([np.zeros((5, 2), bool) if c == ' ' else np.array([[q == '#' for q in r] for r in TINY[c]]) for c in s])
def number(width):
    """in the typeface of the game, letters side by side without gaps; tiny, but twice as high, if that is too wide"""
    p = [np.pad(np.ones((2, 2), bool), ((6, 0), (0, 0))) if c == '.' else text(c) for c in VERSION]; m = close([q[:, np.flatnonzero(q.any(0))[0]:np.flatnonzero(q.any(0))[-1] + 1] for q in p])
    return m if m.shape[1] <= width else tiny(VERSION).repeat(2, 0)[1:9]
def slab():
    """a slab of stone with the number in it -> pixels [8][32]"""
    m = np.zeros((8, 32), bool); m[:7, 1:31] = True; m[(0, 0, 6, 6), (1, 30, 1, 30)] = False; q = tiny('VER ' + VERSION); q = q if q.shape[1] <= 26 else tiny('V' + VERSION); x = 16 - q.shape[1] // 2; m[1:6, x:x + q.shape[1]] &= ~q; return m
if __name__ == "__main__":
    L = ["ABCDEFGHIJKLMNOPQRSTUVWXYZ  ", "0123456789 .:-,!?'/+*[]     ", "  PRESS FIRE TO DESCEND     ", "HELL KEEPS YOU   SPACE: PLAY", "MOVE Q A O P  STRAFE Z X    ", "THE SOUL LANTERN  26.5      ", "BLOOD OF THE MARTYRS  LOST  "]
    p = np.concatenate([np.concatenate([text(l), np.zeros((3, 8 * 28), bool)]) for l in L]); big(np.where(p[..., None], np.array([255, 200, 90]), 0), 6).save(os.path.join(HERE, 'tmp', 'font.png')); print(len(G), 'characters')
