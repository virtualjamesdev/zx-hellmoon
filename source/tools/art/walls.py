"""Draws the five wall materials of Hellmoon (own designs) -> assets/walls: 128 x 32 greyscale, 4 px per unit, one row = 1/32 of the wall's
reference height.  usage: walls.py

Everything runs vertically: the engine draws walls in columns of 8 pixels, so a level line on a slanted wall would show steps, an upright one never does.
Materials whose brightness changes only across the wall ("tile", "brick", "door") need no texture rows at all: they take a tenth of the memory and are
drawn faster.  Only two materials ("glass", "roots") may have rows."""
import os
import numpy as np
from PIL import Image
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'assets', 'walls')
W, H = 128, 32
lv = lambda k: k / 8                                                      # the eight levels of the dither pattern
def across(*runs):
    """(width, level) ... -> material without rows; 128 texels are two map units"""
    a = [v for n, v in runs for _ in range(n)]; assert W % len(a) == 0, len(a); return np.tile(np.array(a * (W // len(a))) / 8, (H, 1))
def tile():
    """Abbey stone: one thick round pillar, a deep joint, two thin shafts"""
    return across((2, 0), (3, 3), (5, 7), (8, 8), (8, 5), (7, 4), (5, 2), (4, 0),   (2, 3), (3, 7), (4, 3), (3, 0),   (2, 3), (3, 7), (3, 3), (2, 0))
def brick():
    """Ribs: heavy and light ones, black flesh between them"""
    return across((3, 0), (2, 2), (4, 6), (5, 8), (4, 5), (3, 2), (5, 0), (2, 2), (3, 5), (3, 7), (2, 3), (4, 0), (2, 3), (5, 8), (4, 5), (3, 2), (4, 0), (2, 3), (2, 6), (2, 2))
def door():
    """Iron gate: heavy bars with black gaps, a cold light behind them"""
    return across((9, 0), (2, 3), (5, 8), (6, 6), (6, 4), (4, 2))
def glass():
    """A tall pointed window with fire behind it, thin lead lines in front of it, black stone around it and a pillar between two windows.  Its sides are as
    steep as the fangs below: from one row of the texture to the next they move by four texels at most (a round arch turned into blocks from close up)"""
    a = np.zeros((H, W)); tip, spring = 2, 19
    for r in range(tip, H):
        half = 40 * (1 - (1 - min(1, (r + 1 - tip) / (spring - tip))) ** 1.8)
        for x in range(W):
            q = abs(x - 63.5)
            if q < half: a[r, x] = lv(8 if r > 23 - 3 * np.cos(x / 3.2) else 6 if r > 14 - 2.5 * np.cos(x / 2.7 + 1) else 5)
            if q < 3 and r > tip + 2 or 19 <= q < min(21, half - 3): a[r, x] = 0
    for i, v in enumerate((2, 3, 5, 6, 5, 4, 3, 2)):                      # the pillar
        for x in range(2): a[:, (2 * i + x - 8) % W] = lv(v)
    return a
def roots():
    """The maw: fangs as long as a man hang from the vault and stand on the floor, a black throat between them.  Only steep outlines: a row of the
    texture is four units high, so everything round or level shows steps from close up"""
    a = np.zeros((H, W))
    def fang(cx, wide, base, neck, tip, bend, glow):
        """from row base to row tip; as thick as at its base down to row neck; the tip is bent to one side"""
        d = 1 if tip > base else -1
        for r in range(base, tip, d):
            t = max(0., (d * (r - neck) + .5) / (d * (tip - neck))); half = wide / 2 * (1 - t) ** .75; c = cx + bend * t * t
            for x in range(int(c - half) - 1, int(c + half) + 2):
                q = (x + .5 - c) / max(half, .5)
                if abs(q) <= 1: a[r, x % W] = max(a[r, x % W], lv(round(max(1, glow * (1 - .75 * (q + .25) ** 2)))))
    # (the floor of the catacomb is at row 20)
    for cx, wide, neck, tip, bend, glow in ((16, 34, 3, 13, 3, 6), (49, 26, 2, 9, -3, 4), (81, 34, 4, 14, -3, 6), (113, 26, 2, 10, 3, 4)): fang(cx, wide, 0, neck, tip, bend, glow)
    for cx, wide, tip, bend, glow in ((33, 34, 7, 3, 8), (64, 26, 11, 2, 7), (97, 34, 8, -3, 8), (0, 26, 10, -2, 7)): fang(cx, wide, 31, 18, tip, bend, glow)
    return a
if __name__ == "__main__":
    for f in (tile, brick, glass, roots, door): Image.fromarray((np.clip(f(), 0, 1) * 255 + .5).astype(np.uint8)).save(f'{OUT}/{f.__name__}.png')
