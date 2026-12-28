"""Creatures and other things that always face the player.
A picture is 64 DU wide and 64 DU high (32 rows of 2 DU, its last row stands on the floor).  It exists in eight sizes, two per
octave, and in two horizontal positions (0 or 4 pixels).  Every byte column is trimmed to the rows that contain something.
Scale index s = 6 * log2(line pairs per row): s = 0 at a distance of 128 DU."""
import numpy as np
from tables import *
from slices import DITH
SMAX, LVN = 5, 8                                                          # largest scale (72 DU away), number of sizes
MAXCOLS = 12                                                              # a picture must fit into a slot of the cache: 12 columns of 64 bytes
def scale_of(ld): return min(SMAX, (42 * 64 + 32 - 3 * ld) >> 6)
def size_of(s): return (SMAX - s) // 3                                     # size, and size >> 1 = mip
J = [[min(32, math.ceil(n * SCALES[k] - 1e-6)) for n in range(33)] for k in range(OCT)]     # line pairs from the horizon to row n
def check():
    for k in range(OCT):
        for n in range(33):
            j = next((j for j in range(32) if ROWS[k][j] >= n), 32); assert j == J[k][n], (k, n, j, J[k][n])
check()
class Picture:
    """cols: list of (first row, end row, bytes [rows][2]); left: column of cols[0] relative to the column of the picture's left border
    sides: by column (upper, lower): -1 / 1 = the box of its left / right neighbour goes farther up / down, 0 = none"""
    def finish(self):
        """Fill the notches of the box (never are both neighbours higher or both lower) and find the stair steps"""
        c = [[t, b, by] if b > t else [64, 0, by] for t, b, by in self.cols]; n = len(c); g = lambda i, k: c[i][k] if 0 <= i < n else (64, 0)[k]
        for i in range(n):
            t, b = max(g(i - 1, 0), g(i + 1, 0)), min(g(i - 1, 1), g(i + 1, 1))
            if c[i][1]: c[i][0] = min(c[i][0], t); c[i][1] = max(c[i][1], b)
            elif t < b: c[i][:2] = t, b
        side = lambda i, k, lower: 0 if not c[i][1] else next((s for s in (-1, 1) if (g(i + s, k) > c[i][k]) == lower and g(i + s, k) != c[i][k]), 0)
        self.sides = [(side(i, 0, False), side(i, 1, True)) for i in range(n)]; self.cols = [(t, b, by) if b else (0, 0, by) for t, b, by in c]; return self
def left_of(lv): z = 2 ** ((4 - 3 * lv) / 6); return -4 * math.ceil(28 * z / 4)     # left border relative to the middle, in pixels
def make(src, ground=1.):
    """src: float array [32][256], 4 texels per DU, middle at 128 -> {(size, shift): Picture}
    ground: a column that ends lower than this part of the height gets a black shadow down to the floor"""
    out = {}; cs = np.concatenate([np.zeros((32, 1)), np.cumsum(np.pad(src, ((0, 0), (512, 512))), axis=1)], axis=1)
    for lv in range(LVN):
        z = 2 ** ((4 - 3 * lv) / 6); m = lv >> 1; left = left_of(lv); n = -2 * left
        for sh in (0, 1):
            w = MAXCOLS * 8; e = 640 + (np.arange(w + 1) + left - 4 * sh) * 4 / z; e = np.clip(e, 0, cs.shape[1] - 1.001); i0 = np.floor(e).astype(int); f = e - i0
            c = cs[:, i0] * (1 - f) + cs[:, i0 + 1] * f; px = (c[:, 1:] - c[:, :-1]) * z / 4
            px = px.reshape(32 >> m, 1 << m, w).mean(axis=1); by = np.stack([np.packbits(px > np.tile(DITH[l], w // 8), axis=1) for l in (0, 1)], axis=2)     # [row][column][line]
            use = by.any(axis=2); cc = np.flatnonzero(use.any(axis=0)); P = Picture(); P.cols = []; P.left = 0
            if len(cc):
                P.left = int(cc[0])
                for q in range(cc[0], cc[-1] + 1):
                    r_ = np.flatnonzero(use[:, q]); t, b = (int(r_[0]), int(r_[-1]) + 1) if len(r_) else (0, 0); b = 32 >> m if b > ground * (32 >> m) else b; P.cols.append((t, b, by[:, q]))
            out[lv, sh] = P.finish()
    return out
mirrored = lambda k: k in (1, 5)                                          # these pictures are 0 and 4 in a mirror, turned round while they are copied into the cache
REV = np.array([int(f'{v:08b}'[::-1], 2) for v in range(256)], np.uint8)
def mirror(pic):
    """{(size, shift): Picture} -> the same seen in a mirror"""
    out = {}
    for (lv, sh), P in pic.items():
        Q = Picture(); n = max(1, len(P.cols)); Q.left = sh - left_of(lv) // 4 - P.left - n; Q.cols = [(t, b, None if by is None else REV[by]) for t, b, by in reversed(P.cols)]; Q.sides = [(-u, -l) for u, l in reversed(P.sides)]; out[lv, sh] = Q
    return out
def pack(P):
    """Picture as it stands in the cache: [first column] [columns] { [first row] [end] [address of row 0, relative to the picture] } { data }, padded to 16 bytes
    The four highest bits of an address tell which neighbours stick out: left one higher, right one higher, left one lower, right one lower"""
    n = max(1, len(P.cols)); cols = P.cols or [(0, 0, None)]; head = bytearray([P.left & 255, n]); a = 2 + 4 * n; body = bytearray()
    for (t, b, by), (up, lo) in zip(cols, P.sides or [(0, 0)]): q = a - 2 * t + ((up < 0) << 15 | (up > 0) << 14 | (lo < 0) << 13 | (lo > 0) << 12) & 0xFFFF; head += bytes([t, b, q & 255, q >> 8]); body += bytes(by[t:b].reshape(-1).tolist()) if b > t else b''; a += 2 * (b - t)
    return bytes(head + body) + bytes(-a & 15)
class Cache:
    """Ring of 192 units of 16 bytes, 16 entries"""
    def __init__(self): self.tag, self.pos, self.end, self.used, self.head, self.next = [255] * 16, [0] * 16, [0] * 16, [0] * 16, 0, 0
    def get(self, tag, n, frame):
        """-> is the picture there (after copying it, if need be)?"""
        if tag in self.tag: self.used[self.tag.index(tag)] = frame; return True
        for _ in range(16):
            self.next = self.next + 1 & 15
            if self.used[self.next] != frame: break
        else: return False
        e = self.next; self.tag[e] = 255; wraps = 2; d = self.head
        while True:
            z = d + n
            if z > 192:
                wraps -= 1; d = 0
                if not wraps: return False
                continue
            for i in range(16):
                if self.tag[i] == 255 or self.pos[i] >= z or d >= self.end[i]: continue
                if self.used[i] == frame: d = self.end[i]; break
                self.tag[i] = 255
            else: break
        self.tag[e], self.pos[e], self.end[e], self.used[e] = tag, d, z, frame; self.head = z; return True
def bank_data(pics):
    """pics: list of {(size, shift): Picture} -> [(tag, bytes)]"""
    out = []
    for i, p in enumerate(pics):
        for (lv, sh), P in p.items(): out.append((i << 4 | lv << 1 | sh, pack(P)))
    return out
def standin():
    """A round head with an eye slit on three legs, until the real pictures are there"""
    y, x = np.mgrid[0:32, 0:256]; X = (x - 127.5) / 4; Y = y * 2 + 1.; img = np.zeros((32, 256))
    img[(X / 17) ** 2 + ((Y - 26) / 16) ** 2 < 1] = .5; img[(X / 14) ** 2 + ((Y - 24) / 12) ** 2 < 1] = .8; img[(abs(X) < 9) & (abs(Y - 26) < 2)] = 0; img[(abs(X) < 6) & (abs(Y - 26) < 1.1)] = 1
    for k in (-1, 0, 1): img[(abs(X - k * (Y - 38) * .45) < 2.2) & (Y > 41)] = .7
    return img
