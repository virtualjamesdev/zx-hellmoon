"""The two sisters at the sides of the screen: shapes/left.png, right.png (our figures, 32 x 128 pixels, drawn at this resolution) -> assets/frame_left.png, frame_right.png
Every shape has one tone, and no white: horns of blood, faces and swords of gold, dark red armour, violet wings, red gowns.  The colour changes only where black
lines part the shapes, so that no colour cell shows.  Colour letters as in tools/art/screen/zx.py: capital = bright"""
import os, sys
import numpy as np
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.append(HERE + '/../screen')
from zx import PAL
HORN, FACE, ARMOUR, SWORD, WING, GOWN = 'R', 'Y', 'r', 'Y', 'm', 'R'
GOWNS = [[k] + [SWORD + GOWN] * 2 + [k] for k in [WING] * 2 + [GOWN] * 5]                  # two letters: the sword on the gown
CELLS = dict(left=[[HORN] * 4] * 2 + [[WING, FACE, FACE, WING]] * 2 + [[ARMOUR, FACE, FACE, ARMOUR]] + [[ARMOUR] * 4] * 3 + [[WING, SWORD, SWORD, WING]] + GOWNS,
             right=[[HORN] * 4] * 2 + [[WING, FACE, FACE, WING]] * 3 + [[ARMOUR] * 4] * 2 + [[WING, ARMOUR, ARMOUR, WING]] + [[WING, SWORD, SWORD, WING]] + GOWNS)
def colour(a, cells):
    out = np.zeros_like(a)
    for r, row in enumerate(cells):
        for c, k in enumerate(row):
            q = slice(r * 8, r * 8 + 8), slice(c * 8, c * 8 + 8); lit = a[q].max(2) > 0
            if len(k) == 2: out[q][lit] = PAL[k[1]]; lit = a[q][..., 1] > 0
            out[q][lit] = PAL[k[0]]
    return out
if __name__ == "__main__":
    for k, cells in CELLS.items():
        assert len(cells) == 16; o = colour(np.asarray(Image.open(f'{HERE}/shapes/{k}.png').convert('RGB')), cells); assert not (o.min(2) > 0).any(); Image.fromarray(o).save(f'{HERE}/../../../assets/frame_{k}.png', optimize=True)
