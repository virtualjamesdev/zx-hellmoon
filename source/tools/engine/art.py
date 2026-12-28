"""Loads the finished pictures from assets/ (art0.py holds the stand-ins of the test level).

Greyscale material for the 3D view, one ink each, dithered by slices.py:
  TEX[name]      float [32][128]   32 rows of 4 units, 4 pixels per unit, repeats in x      INK[name]
  THING[name]    float [24][256] (creatures) or [12][128] (things to pick up)   rows of 2 units, 4 pixels per unit, black = nothing
Colour pictures: cells(path) -> bitmap bytes and attributes."""
import os
import numpy as np
from PIL import Image
ASSETS = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'assets'))
def grey(name, w, h, rows):
    """Greyscale picture of w x h pixels -> float [rows][w] in 0..1, box-filtered in y"""
    im = Image.open(os.path.join(ASSETS, name)); assert im.mode == 'L' and im.size == (w, h), f"{name}: {im.mode} {im.size}, expected L {(w, h)}"
    return (np.asarray(im, float) / 255).reshape(rows, h // rows, w).mean(axis=1)
PAL = [(v * (i >> 1 & 1), v * (i >> 2 & 1), v * (i & 1)) for v in (205, 255) for i in range(8)]     # colours 0..7 normal, 8..15 bright (0 = 8 = black)
def cells(path):
    """Colour picture in exact Spectrum colours -> (bitmap bytes [height][width / 8], attributes [height / 8][width / 8]), both uint8.
    path: relative to assets/, or absolute.  The darker colour of a cell becomes the paper; a cell of one colour c is ink c
    on black with all bits set (black: ink 7, no bits).  Raises ValueError for foreign colours, more than two colours in a cell, or normal beside bright."""
    im = np.asarray(Image.open(os.path.join(ASSETS, path)).convert('RGB')).astype(int); h, w, _ = im.shape
    if h & 7 or w & 7: raise ValueError(f"{path}: {w} x {h} is not a multiple of 8")
    key = im[..., 0] << 16 | im[..., 1] << 8 | im[..., 2]; idx = np.full((h, w), -1)
    for i, (r, g, b) in enumerate(PAL): idx[key == (r << 16 | g << 8 | b)] = i & 7 if i in (0, 8) else i
    if (idx < 0).any(): y, x = np.argwhere(idx < 0)[0]; raise ValueError(f"{path}: pixel {x},{y} has the colour {tuple(im[y, x])}, which the Spectrum does not have")
    bits, attr = np.zeros((h, w), bool), np.zeros((h // 8, w // 8), np.uint8)
    for r in range(h // 8):
        for c in range(w // 8):
            q = idx[r * 8:r * 8 + 8, c * 8:c * 8 + 8]; col = sorted(set(q.ravel().tolist()), key=lambda i: i & 7)
            if len(col) > 2: raise ValueError(f"{path}: cell {c},{r} has {len(col)} colours: {col}")
            br = {i >> 3 for i in col if i}
            if len(br) > 1: raise ValueError(f"{path}: cell {c},{r} mixes a normal and a bright colour")
            paper, ink = col if len(col) == 2 else (0, col[0] or 7)
            bits[r * 8:r * 8 + 8, c * 8:c * 8 + 8] = q == ink; attr[r, c] = (max(br) if br else 0) << 6 | (paper & 7) << 3 | ink & 7
    return np.packbits(bits, axis=1), attr
# --- walls: every texture has its own colour
TEX = {k: grey(f'walls/{k}.png', 128, 32, 32) for k in ('tile', 'brick', 'glass', 'roots', 'door')}
INK = dict(tile=7, brick=2, glass=6, roots=3, door=1)
# --- creatures: drawn 56 units high, feet on the bottom edge, middle at column 128; in the game they are smaller (that saves time where it counts, in fights)
CREATURE_ROWS, CREATURE_WIDTH = 24, .82                                   # rows of the picture; a little slimmer than drawn: every column costs time
def _creature(name):
    im = Image.open(os.path.join(ASSETS, 'things', name + '.png')); assert im.mode == 'L' and im.size == (256, 224); h = CREATURE_ROWS * 8; w = round(256 * h / 224 * CREATURE_WIDTH / 2) * 2
    q = np.zeros((h, 256)); x = (256 - w) // 2; q[:, x:x + w] = np.asarray(im.resize((w, h), Image.LANCZOS), float) / 255; return q.reshape(CREATURE_ROWS, 8, 256).mean(axis=1)
CREATURES = ('ghoul', 'matron')                                           # weak and frequent; strong
THING = {f'{k}_{p}': _creature(f'{k}_{p}') for k in CREATURES for p in ('walk', 'attack', 'dead')}
# --- things to pick up: 24 units high, bottom row on the floor, middle at column 64
ITEMS = ('box', 'vial', 'key', 'gun')
THING |= {k: grey(f'things/{k}.png', 128, 96, 12) for k in ITEMS}
# --- instrument panel (hud.png is the screen from row 16 down): empty black windows as (column, row, width, height) in cells of the whole screen
HUD_FIELDS = dict(health=(7, 19, 3, 2), ammo=(21, 19, 3, 2), icon=(25, 19, 2, 2), key=(15, 17, 2, 2), fps=(16, 22, 4, 1), weapons=(13, 20, 6, 1), text=(4, 23, 24, 1))
ICONS = ('blade', 'bullet', 'shell', 'bomb', 'soul')
def digits():
    """0..9 as uint8 [10][16], one byte per line"""
    im = Image.open(os.path.join(ASSETS, 'digits.png')); assert im.mode == '1' and im.size == (80, 16); return np.packbits(np.asarray(im), axis=1).T.copy()
def halves(path):
    """Picture of 16 x 16 pixels -> its left and its right half, 16 bytes each; the attributes of its four cells"""
    b, a = cells(path); assert b.shape == (16, 2), path; return bytes(b[:, 0]) + bytes(b[:, 1]), bytes(a.reshape(-1))
