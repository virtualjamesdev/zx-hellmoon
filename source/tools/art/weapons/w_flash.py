"""Flashes: star shapes in layers (outside to core), fitted to the two colours that every cell may have."""
from kit import *
def burst(cx, cy, tips, inner, wide=1.0):
    """star; tips: (angle in degrees, 0 = right, 90 = up; length); between two tips the outline falls back to 'inner' (number or function of the angle); wide stretches sideways"""
    t = sorted(tips); P = []; f = inner if callable(inner) else lambda a: inner
    for i, (a, r) in enumerate(t):
        b, s = t[(i + 1) % len(t)]; b += 360 * (i + 1 == len(t)); m = (a + b) / 2; q = f(m)
        for g, d in ((a, r), ((a + m) / 2, r * .3 + q * .7), (m, q), ((b + m) / 2, s * .3 + q * .7)): g = np.radians(g); P.append((cx + d * np.cos(g) * wide, cy - d * np.sin(g)))
    return poly(P)
def sided(tips):
    """tips given for the right side (angle -90..90) -> both sides"""
    return sorted({(a, r) for a, r in tips} | {(180 - a, r) for a, r in tips})
def cells(t):
    """rows of 8 cells -> {(column, row): colours}; '-' = the cell keeps its picture"""
    return {(c, r): k for r, l in enumerate(rows(t)) for c, k in enumerate(l.split()) if k != '-'}
def flash(base, layers, cmap, order='.RYW'):
    """layers: (mask, colour) from the outside to the core; cmap: {(c, r): 'WY'}; every pixel takes the hotter colour of its cell if a layer at least as hot covers it"""
    a = base.copy(); heat = np.zeros((H, W), int); o = {x: i for i, x in enumerate(order)}
    for m, k in layers: heat[m] = o[k]
    for (c, r), k in cmap.items():
        q = np.s_[r * 8:r * 8 + 8, c * 8:c * 8 + 8]; lo, hi = sorted(o[x] for x in (k + '.')[:2])
        a[q] = np.where((heat[q] >= hi if lo else heat[q] > 0)[..., None], COL[order[hi]], COL[order[lo]])
    return a
