"""The sky above the walls: a living moon and sparks, both far away: they depend on the direction of the view only.  -> tables for src/sky.asm and src/moon.asm

The moon.  assets/moon.png holds its 15 pictures (tools/art/screen/smallmoon.py).  Each consists of 4 columns of 8 x 32 pixels; the different ones lie in bank 6, in
holes between the tables of the walk.  Bank 7 has two buffers with the present picture, one for places on a byte, one for those 4 pixels further to the right.
A column has the number (address & 0E0h) | (address >> 8 & 1Fh)."""
import math, os, random
import numpy as np
from PIL import Image
MOON = 248                                                                # direction of the moon
MOONW, ROWS = 32, 4                                                       # its picture in pixels, its height in cells
SPARKS = 7                                                                # so many can be seen at once: they stand 8 directions apart
NAMES = 'burn0 burn1 burn2 burn3 wax1 wax2 wax3 wax4 wax5 asleep slit half awake left right'.split(); LOOK = 15      # LOOK: left or right, towards the middle of the view
HOLES = [a for p in range(0xEC, 0xF0) for a in range(p * 256 + 64, p * 256 + 256, 32)] + [0xE680, 0xE6A0, 0xE6C0, 0xE6E0, 0xF1A0, 0xF1E0]
BLANK = 0xE7C0                                                            # 32 zeros in a table
# what it does: (picture, time in 16 television frames).  It goes on only while it can be seen
def script(): fire = [(f'burn{i}', 1) for i in range(4)]; wax = [(f'wax{i}', 1) for i in range(1, 6)]; opens = [('slit', 1), ('half', 1), ('awake', 4)]; look = [('look', 6), ('look', 5)]; blink = [('half', 1), ('slit', 1), ('half', 1), ('awake', 5)]; \
    return fire * 2, fire + wax + [('asleep', 3)] + opens + look + blink + look + [('awake', 4), ('half', 1), ('awake', 6)] + look + blink + look + [('half', 1), ('slit', 1), ('asleep', 5)] + wax[::-1]
X = lambda d: 128 + 128 * math.tan(d * math.tau / 256)                    # direction, seen from the middle of the view -> column of pixels
def pictures():
    """-> {name: (4 columns of 32 bytes, for which columns of the two buffers (4 + 5) the middle cells are yellow)}"""
    im = np.asarray(Image.open(os.path.dirname(os.path.abspath(__file__)) + '/../../assets/moon.png').convert('RGB')); assert im.shape == (32, 32 * len(NAMES), 3); out = {}
    for i, n in enumerate(NAMES):
        q = im[:, 32 * i:32 * i + 32]; lit = q[..., 0] > 0; iris = q[..., 1] > 0; yellow = []
        for s, w in ((0, 4), (4, 5)):
            a, b = (np.pad(v, ((0, 0), (s, 8 - s))) for v in (lit & ~iris, iris))
            for c in range(w):
                k = slice(c * 8, c * 8 + 8); y = b[:, k].any(); yellow.append(bool(y)); assert not (y and a[8:24, k].any()) and not b[:8].any() and not b[24:].any(), f'{n}: two colours in a cell of column {c}'
        assert not (lit[:8, :4].any() or lit[24:, :4].any() or lit[:8, 28:].any() or lit[24:, 28:].any()) and not yellow[0] and not yellow[8] and not yellow[4], n
        out[n] = [np.packbits(lit[:, c * 8:c * 8 + 8], 1).tobytes() for c in range(4)], yellow
    return out
def columns():
    """-> {address in bank 6: column}, bytes for each picture: numbers of its columns, which columns are yellow (the first one, 128, to the eighth)"""
    mem = {}; adr = {}; tab = []; num = lambda a: a & 0xE0 | a >> 8 & 0x1F
    for n, (cols, yellow) in pictures().items():
        for c in cols:
            if c not in adr: assert len(adr) < len(HOLES), 'the moon has too many different columns'; adr[c] = HOLES[len(adr)]; mem[adr[c]] = c
        tab.append([num(adr[c]) for c in cols] + [sum(128 >> i for i in range(8) if yellow[i])])
    return mem, tab, num(BLANK)
def moon(folder, adr):
    """build/moon.inc for src/moon.asm -> its tables, which stand at ADR: the columns of each picture, then what happens (once, and again and again)"""
    mem, tab, blank = columns(); a, b = script(); code = lambda q: bytes((LOOK if n == 'look' else NAMES.index(n)) | t << 4 for n, t in q); pics = bytes(sum(tab, [])); a, b = code(a), code(b) + b'\0'; first = adr + len(pics)
    write(folder + '/moon.inc', ''.join(f'{k:7s} equ {q}\n' for k, q in dict(MOONDIR=MOON, MOONRIM=RIM, MOONLK=LOOK, MOONL=NAMES.index('left'), MPICS=adr, MSCR0=first, MLOOP=first + len(a)).items())); return pics + a + b
def position(d):
    """Moon d directions right of the middle (the direction of the view is d greater) -> 2 * column + picture, or None"""
    x = X(d) - MOONW / 2; k = math.floor((x + 2) / 4); return k if 0 <= k < 56 else None
RIM = max(d for d in range(64) if position(d) is not None or position(-d) is not None)
def sparks():
    """By - direction / 8, that is from the left to the right: row (even), 80h = none there"""
    R = random.Random(7); return [0x80 if abs((-8 * i - MOON + 128 & 255) - 128) < 8 else 2 * R.randrange(32) for i in range(32)]
def group(k):
    """Sparks k directions right of the left edge, and every 8 from there on: column, pixels"""
    out = []
    for j in range(SPARKS): x = int(X(k + 8 * j - 26)); out += [x >> 3, 0xC0 >> min(x & 7, 6)]
    return out
def tables():
    """-> text for the assembler: the tables, each of them within a page"""
    db = lambda v: ''.join('        db ' + ','.join(map(str, v[i:i + 16])) + '\n' for i in range(0, len(v), 16))
    buf = lambda n, cells: f'MOON{n}:\n' + ''.join(f'        db {k}\n        ds {9 * k}\n' for k in cells)      # for each column: cells, then their colour and 8 bytes each
    pos = [position(i - RIM) for i in range(2 * RIM + 1)]
    return dict(moon0=buf(0, (4, 4, 4, 4)), moon1=buf(1, (2, 4, 4, 4, 2)), sparks='SPARKT:\n' + db(sparks()), groups='SPARKX:\n' + ''.join(db(group(k) + [0, 0]) for k in range(8)), pos='MOONX:\n' + db([255 if p is None else p for p in pos]), equ=f'MOONDIR equ {MOON}\nMOONRIM equ {RIM}\nNSPARK  equ {SPARKS}\nNMOON   equ 16\nMOONLOW equ {64 + 8 * ROWS}\n')
def write(path, text): tmp = f'{path}.{os.getpid()}'; open(tmp, 'w').write(text); os.replace(tmp, path)      # (several programs may build at the same time)
def include(folder):
    """sky.inc: constants, and a macro for each table"""
    t = tables(); write(folder + '/sky.inc', t['equ'] + ''.join(f'T_{k.upper():7s} macro\n{v}        endm\n' for k, v in t.items() if k != 'equ'))
if __name__ == "__main__":
    mem, tab, blank = columns(); print(len(mem), 'columns of', len(HOLES)); [print(n, ' '.join(f'{v:02X}' for v in q)) for n, q in zip(NAMES, tab)]; a, b = script(); print('first', sum(t for _, t in a) * .32, 's, then every', round(sum(t for _, t in b) * .32, 1), 's', len(a) + len(b) + 1, 'bytes')
