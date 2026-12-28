"""Pre-scaled, pre-shifted, pre-dithered texture slices.
A slice is what one 8-pixel-wide screen byte shows of a texture: for every texel row a PAIR of bytes
(even and odd pixel line), so ordered dithering stays locked to the screen at any scale."""
import numpy as np
D4 = np.array([[0, 4, 1, 5], [6, 2, 7, 3]]) / 8 + 1 / 16
DITH = np.tile(D4, (1, 2))                                   # 2 lines x 8 pixels
class Level: pass
def make(tex, q_list, posbits, rows=32):
    """tex: rows x W float, W = 4 px/DU over 32 DU (one repeat).  -> {(level, mip): (npos, array[npos][rows>>mip][2])}"""
    out = {}; W = tex.shape[1]
    cs = np.concatenate([[[0.]] * tex.shape[0], np.cumsum(np.tile(tex, (1, 6)), axis=1)], axis=1)
    for li, q in enumerate(q_list):
        n = int(round(32 * q)); npos = 1 << posbits[li]
        e = np.arange(0, 2 * n + 9) * (4 / q)                     # source position of every pixel edge
        i0 = np.floor(e).astype(int); f = e - i0
        c = cs[:, i0] * (1 - f) + cs[:, i0 + 1] * f
        px = (c[:, 1:] - c[:, :-1]) / (4 / q)                 # box-filtered scanline of n+8 pixels, periodic
        for mip in range(4):
            r = rows >> mip; p = px.reshape(r, 1 << mip, -1).mean(axis=1)
            arr = np.zeros((npos, r, 2), np.uint8)
            for j in range(npos):
                o = (j * 2 + 1) * n // (2 * npos) - 4 & (n - 1); s = p[:, o:o + 8]       # the byte's centre is at the middle of position j
                for l in range(2):
                    arr[j, :, l] = np.packbits(s > DITH[l], axis=1)[:, 0]
            out[li, mip] = (npos, arr)
    return out
def is_flat(tex): return bool((tex == tex[:1]).all())                       # a material that changes only across the wall
def pairs(tex, q_list, posbits):
    """Material without rows -> [level][position] = the bytes of even and odd lines"""
    S = make(tex, q_list, posbits); return [[tuple(int(v) for v in arr[j][0]) for j in range(npos)] for npos, arr in (S[li, 0] for li in range(len(q_list)))]
MINMIP = (0, 2, 3, 4)                                                     # the first light level that uses each size (gen.py: textures)
def merge(sl, save, most=.6):
    """Slices of one material, level and size that hardly differ share their memory: saves so many bytes.  most: differing pixels per byte"""
    pop = np.array([bin(i).count('1') for i in range(256)]); cand = []
    for t in sl:
        for mip in range(4):
            for li in range(MINMIP[mip], 5):
                npos, arr = sl[t][li, mip]; n = arr[0].size
                cand += [(int(pop[arr[i] ^ arr[j]].sum()) / n, -n, t, li, mip, i, j) for i in range(npos) for j in range(i + 1, npos) if n >= 32]
    count = {}
    for t in sl:
        for mip in range(4):
            for li in range(MINMIP[mip], 5):
                for a in sl[t][li, mip][1]: count[a.tobytes()] = count.get(a.tobytes(), 0) + 1
    done = set()
    for d, n, t, li, mip, i, j in sorted(c for c in cand if 0 < c[0] <= most):
        if save <= 0: break
        arr = sl[t][li, mip][1]
        if (t, li, mip, i) in done or (t, li, mip, j) in done: continue
        a, b = arr[i].tobytes(), arr[j].tobytes()
        if a == b: continue
        if count[b] > 1: i, j, a, b = j, i, b, a                          # the one that is used nowhere else goes
        if count[b] > 1: continue
        done |= {(t, li, mip, i), (t, li, mip, j)}; count[b] -= 1; count[a] += 1; arr[j] = arr[i]; save += n
    assert save <= 0, f"{save} bytes could not be saved"
