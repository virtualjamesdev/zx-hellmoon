"""Writes the ten masters (8-bit grey, black = nothing there) from the drawings in drawings.py, and sheet.png.   finish.py

The drawings are written down on the engine's own grid: 24 rows (pick-ups 12), one letter = one screen pixel at the second size.  fitted() then moves the edges by
fractions of a pixel, so that after the loader's smoothing the dither pattern gives no stray dots; it uses art.CREATURE_ROWS, art.CREATURE_WIDTH and sprites.DITH as
they are now, so run this file again if one of them changes."""
from lib import *
from drawings import D
# taken over from the sketch books hand.py and hand_items.py: dict(ghoul_walk='GW11', ghoul_attack='GA10', ghoul_dead='GD2', matron_walk='MW22', matron_attack='MA22', matron_dead='MD7', box='box1', gun='gun18', vial='vial9', key='key9')
ITEM = ('box', 'gun', 'vial', 'key')
LIMIT = lambda n: 1950 if n.endswith('walk') else 2250 if n.endswith('attack') else 1000 if n.endswith('dead') else 960
INK = dict(ghoul=(0, 255, 0), matron=(255, 255, 0), box=(0, 255, 255), gun=(255, 255, 255), vial=(255, 255, 255), key=(255, 255, 0))
def drawing(n): return text(D[n], 32, 12) if n in ITEM else text(D[n])
if __name__ == "__main__":
    total = 0; ims = []; bad = []
    for n in D:
        g = drawing(n); a = fitted(g); Image.fromarray(a).save(P(n + '.png'), optimize=True); S = engine(a); c = cost(S); total += c; ys, xs = np.nonzero(a); item = n in ITEM
        high = ys[-1] - ys[0] + 1; faults = [t for t, f in (('TOO MANY BYTES', c > LIMIT(n)), ('NOT ON THE FLOOR', ys[-1] != a.shape[0] - 1), ('TOO HIGH', n.endswith('dead') and high > 80), ('TOO WIDE', item and xs.max() - xs.min() + 1 > 88)) if f]; bad += faults
        print(f"{n:14s} {a.shape[1]}x{a.shape[0]}  {c:5d} bytes (at most {LIMIT(n)}) {' '.join(faults) or 'ok'}  columns {columns(S)}  lines {high}, last {ys[-1]}, x {xs.min()}..{xs.max()}  stray dots by size {dots(a, g)}")
        ink = INK[n.split('_')[0]]; m = Image.fromarray(a).convert('RGB'); m = m.resize((m.width * (3 if item else 2), m.height * (3 if item else 2)), Image.NEAREST)
        ims.append(label(stack([m, strip(a, ink, levels=(0, 1, 2, 3, 5), z=4, item=item)], cols=2), f"{n}: {c} bytes; the master, then the sizes 0, 1, 2, 3 and 5 as the game shows them"))
    print('together', total, 'bytes (at most 14000)', 'TOO MUCH' if total > 14000 else 'ok'); print('faults:', bad or 'none'); stack(ims, P('sheet.png'), cols=2)
