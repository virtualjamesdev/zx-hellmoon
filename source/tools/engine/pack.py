"""Packer for the tape image; src/loader.asm unpacks.

Memory is packed in two steps.  First every page of 256 bytes gets the filter that makes it easiest to pack, a sum of
  1  differences between neighbours           2  the same once more
  4  differences to the byte 32 places before, for tables with rows of 32 (also together with 1)
  8  first the left halves of all pairs of bytes, then the right ones: the dither patterns repeat every four pixels, so this finds twice as much
The unpacker undoes them in this order.  Then the result is written as copies of what was there before.  Bits come from the highest to the lowest, a
byte of bits stands where the unpacker needs its first bit.  Number = its binary digits after the first 1, each with a 1 before it, then 0.
  after a copy (at the start without the first bit):  0 number n, n bytes      bytes that are not packed
  after such bytes:                                   0 number n               n more bytes from the same distance as before
  after both:                                         1 distance, number n     n + 1 bytes from a new distance
  distance - 1 = (number - 1) * 64 + 6 bits
The number of the last copy has 17 digits, that is how the unpacker finds the end; there n is always the number of bytes."""
import zlib
import numpy as np
KINDS = 0, 1, 3, 4, 5, 8
COST = 2 * np.floor(np.log2(np.maximum(np.arange(16386), 1))).astype(np.int32) + 1      # bits of a number
INF = 1 << 29
# ------------------------------------------------------------ filters
def differences(a, n): b = a.copy(); b[n:] -= a[:-n]; return b
def apply(kind, d):
    a = np.frombuffer(d, np.uint8)
    if kind & 8: l, r = a[::2], a[1::2]; a = np.concatenate([l & 0xF0 | r >> 4, l << 4 | r & 15])
    for bit, n in (4, 32), (2, 1), (1, 1):
        if kind & bit: a = differences(a, n)
    return a.tobytes()
def filtered(d):
    """-> list of filters, filtered data.  How well a page can be packed is estimated with zlib, which is fast and turned out to choose as well as the
    packer below"""
    kinds = []; out = b''
    for p in range(0, len(d), 256):
        def size(w): z = zlib.compressobj(9, zlib.DEFLATED, -15, 9, zlib.Z_FIXED, out[-4096:] or bytes(1)); return len(z.compress(w) + z.flush())
        _, k, w = min((size(w), k, w) for k in KINDS for w in [apply(k, d[p:p + 256])]); kinds.append(k); out += w
    return kinds, out
# ------------------------------------------------------------ copies
class Bits:
    def __init__(self): self.out = bytearray(); self.at = self.n = 0
    def bit(self, b):
        if self.n == 0: self.at = len(self.out); self.out.append(0); self.n = 8
        self.n -= 1; self.out[self.at] |= b << self.n
    def digits(self, v, n):
        for i in range(n - 1, -1, -1): self.bit(1); self.bit(v >> i & 1)
    def number(self, v): self.digits(v, v.bit_length() - 1); self.bit(0)
class Parser:
    """The cheapest list of tokens for every beginning of the data.  All distances are looked at together: for each of them it knows the cheapest way that
    ends with a copy from there, because the next copy may use the same distance again"""
    def __init__(self, d):
        self.d = d = bytes(d); n = len(d); D = np.frombuffer(d, np.uint8); R = D[::-1]; full = lambda v: np.full(n + 1, v, np.int32)
        far = 7 + COST[(np.maximum(np.arange(n + 1) - 1, 0) >> 6) + 1]    # bits for a new distance
        # by distance: cheapest way that ends with a copy, where it ends, does that copy use the old distance?  Last place where the bytes are
        # equal, where this row of equal bytes began, cheapest way that ends there with bytes that are not packed (so that the distance is still known)
        cost = full(INF); end = full(0); rep = np.zeros(n + 1, bool); last = full(-1); begin = full(0); again = full(INF)
        # by position: cheapest way that ends with a copy, that ends with other bytes, the better one of both; start of these bytes
        self.M = M = full(INF); self.L = L = full(INF); self.best = best = full(INF); self.lits = full(0); X = full(INF); M[0] = best[0] = 0; X[0] = -1
        self.how = [None] * (n + 1); self.old = [None] * (n + 1)          # for the way back: last copy to a position, what was known where a row began
        for i in range(n):
            k = np.flatnonzero(R[n - i:] == D[i]) + 1
            if len(k):
                new = k[last[k] != i - 1]
                if len(new):
                    e = end[new]; c = cost[new]; self.old[i] = new, e, begin[new], rep[new]
                    again[new] = np.where(c < INF, c + 1 + COST[i - e] + 8 * (i - e), INF); begin[new] = i
                last[k] = i; b = begin[k]; m = i + 1 - b; c = again[k] + 1 + COST[m]; r = np.ones(len(k), bool); q = int(m.max())
                if q > 1:                                                 # W: cheapest start of a copy to here by its greatest possible length
                    W = np.empty(q + 1, np.int32); W[:2] = INF; np.minimum.accumulate(best[i + 1 - q:i][::-1] + COST[1:q], out=W[2:])
                    f = W[m] + far[k]; r = c <= f; c = np.minimum(c, f)
                cost[k] = c; end[k] = i + 1; rep[k] = r; j = int(c.argmin()); M[i + 1] = c[j]; self.how[i + 1] = int(k[j]), int(b[j]), bool(r[j])
            s = max(0, i - 2047); f = X[s:i + 1] + COST[i + 1 - s:0:-1]; j = int(f.argmin()); L[i + 1] = f[j] + 8 * (i + 1); self.lits[i + 1] = s + j
            X[i + 1] = M[i + 1] + 1 - 8 * (i + 1); best[i + 1] = min(M[i + 1], L[i + 1])
    def tokens(self, e):
        """The cheapest way to position e: (distance or 0, bytes, is it a new distance?)"""
        out = []; copy = self.M[e] <= self.L[e]
        while e:
            if not copy: s = int(self.lits[e]); out.append((0, e - s, False)); e = s; copy = True; continue
            k, b, r = self.how[e]
            while r:                                                      # same distance as before: this copy, other bytes, the copy before them
                out.append((k, e - b, False)); new, p, b0, r0 = self.old[b]; j = int(np.searchsorted(new, k)); e = int(p[j]); out.append((0, b - e, False)); b, r = int(b0[j]), bool(r0[j])
            m = np.arange(2, e - b + 1); m = int(m[(self.best[e - m] + COST[m - 1]).argmin()]); out.append((k, m, True)); e -= m; copy = self.M[e] <= self.L[e]
        return out[::-1]
    def code(self, e):
        """First e bytes, packed -> data, number of bytes that they unpack to, how far the unpacked ones can be ahead of the packed ones"""
        T = self.tokens(e); i = ahead = 0; w = Bits()
        if not T[-1][0]: T.append((1, 1, False))                          # the last token has to be a copy: one byte too much
        for j, (k, n, new) in enumerate(T):
            if j: w.bit(1 if new else 0)
            if new:
                w.number((k - 1 >> 6) + 1)
                for b in range(5, -1, -1): w.bit(k - 1 >> b & 1)
            if j == len(T) - 1: w.digits(n, 16)
            else: w.number(n - new)
            if not k: w.out += self.d[i:i + n]
            i += n
            if j < len(T) - 1: ahead = max(ahead, i - len(w.out))
        return bytes(w.out), i, ahead
def pack(d):
    """(Unpacking may write one byte too much.)"""
    return Parser(d).code(len(d))[0]
def pack_in_place(d):
    """For data that are unpacked to the memory that ends where the packed data end: a few bytes at the end may have to stay as they are"""
    p = Parser(d)
    for e in range(len(d), 1, -1):
        c, i, ahead = p.code(e)
        if i == e and ahead <= e - len(c): return c + p.d[e:]
    raise SystemExit("pack.py: these data cannot be packed in place")
