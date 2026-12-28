"""All lookup tables shared by the Python reference renderer and the Z80 build (integers only).

Units: 1 map unit (mu) = 16 DU, 1 height unit (hu) = 4 DU, focal length 128 px (90 degrees over 256 px).
Player position: odd number of half DU, so no distance is ever zero.
Angles: 4096 per turn for vertices, 256 per turn for the player and for wall directions.
Logs are base 2 with U = 128 steps per octave (UT = 64 for texture offsets).
Screen rows are biased: Y = row + 64, so the horizon is 128 and a visible row is 64..191."""
import math
U, UT, HOR = 128, 64, 128
FLOORC = 2                                                                 # colour of the floor (engine.inc)
r = lambda v: int(math.floor(v + .5))
# --- stage A: vertex -> angle -> x, wall -> log scale at both ends
LOG = [max(0, r(math.log2(n + .5) * U)) for n in range(1024)]                    # log2(distance in DU), index = half DU >> 1
def log_du(h):
    n, k = h >> 1, 0
    while n >= 1024: n >>= 1; k += U
    return LOG[n] + k
ATAN = [r(math.atan(2 ** (-i / U)) * 4096 / 2 / math.pi) for i in range(13 * U)]
XTAB = [max(1, min(255, r(128 + 128 * math.tan((i - 512) * 2 * math.pi / 4096)))) for i in range(1024)]
LCOS2 = [min(12 * U, r(-math.log2(max(1e-9, math.cos((2 * i + .5) * 2 * math.pi / 4096))) * U)) for i in range(512)]
def lcos(a): return LCOS2[min(a, 1023) >> 1]                              # -log2(cos), a = 0..1024 (a quarter turn)
ALPHA = [math.atan((i * 8 - 128) / 128) for i in range(33)]                # angle of each byte-column boundary
ALPHA12 = [r(a * 4096 / 2 / math.pi) for a in ALPHA]
LALPHA = [r(-math.log2(math.cos(a)) * U) for a in ALPHA]
KS = 9 * U                                                                # log2(128 px * 4 DU): px per hu at 1 DU
LH = [0] + [r(math.log2(h) * U) for h in range(1, 64)]
LSIN = [32 * U] + [r(-math.log2(math.sin(i * math.pi / 128)) * U) for i in range(1, 97)]   # by |relative wall direction|
# --- exponentials for edges: 8.8 fixed point, index = log + U, saturated at 7EFFh so that 8100h + value stays within 16 bits
E16 = [min(0x7EFF, r(2 ** ((i - U) / U) * 256)) for i in range(8 * U)]
def exp16(l):
    i = l + U
    return 0x7EFF if i >= 1024 else E16[i] if i >= 0 else E16[i + 1024] >> 8 if i >= -1024 else 0
# --- stage B: rows for |relative wall direction| 0..96 (of 256): log scale at the nearer boundary, log|tan| at the centre
ALPHC = [math.atan((i * 8 + 4 - 128) / 128) for i in range(32)]
BMAX = 96
S16 = [[0] * 32] + [[LALPHA[c + 1] - lcos(abs(ALPHA12[c + 1] - 16 * b)) for c in range(32)] for b in range(1, 96)]    # log scale at the nearer boundary relative to the centre
LCAT = [lcos(ATAN[i]) for i in range(512)]                                # log of hypotenuse / longer side, by difference of the logs of the sides
assert not any(lcos(ATAN[i]) for i in range(512, len(ATAN)))
def slog(f): return [log_du(2 * (e if e >= 0 else ~e)) for e in (16 * (k - 256 if k > 127 else k) + f for k in range(256))]   # log distance of 16 * k + f DU, k = -128..127
def row_f(b, c):
    v = math.cos(ALPHA[c + 1] - b * math.pi / 128) / math.cos(ALPHA[c + 1]); return max(-5 * U, r(math.log2(v) * U)) if v > 0 else -5 * U
def row_t(b, c):
    d = ALPHC[c] - b * math.pi / 128
    if abs(d) >= math.pi / 2 - 1e-3: return (d < 0, 12 * UT - 1)
    t = abs(math.tan(d)); return (d < 0, max(-7 * UT, min(12 * UT - 1, r(math.log2(t) * UT))) if t > 1e-6 else -7 * UT)
FM = [[r(row_f(b, c) / 4) for c in range(32)] for b in range(BMAX + 1)]; TC = [[row_t(b, c) for c in range(32)] for b in range(BMAX + 1)]
def expu(l): return r(2 * 2 ** (l / UT)) & 255 if l > -4 * UT else 0       # half DU, modulo 256
# --- vertical scales: pairs of lines per texel row, rounded up so that a texture never runs out
OCT = 6
SCALES = [2 ** (k / OCT) for k in range(4 * OCT + 1)]
KFINE = 5                                                                 # above this only every second scale exists
def _si(ls):
    i = max(-3 * OCT, min(4 * OCT, math.ceil((ls - U) * OCT / U - 1e-9))); return i + (i & 1) if i > KFINE else i
LS0 = 320                                                                 # bias of the 8-bit log scale (32 steps per octave)
SI8 = [_si(4 * i - LS0 + 7) for i in range(256)]                          # rounded up: a texture must never run out of rows
KPAGES = [k for k in range(4 * OCT + 1) if k <= KFINE or not k & 1]
def scale_mip(i):
    if i >= 0: return 0, i
    m = (-i + OCT - 1) // OCT; return m, i + m * OCT
ROWS = [[int(j / p + 1e-9) for j in range(32)] for p in SCALES]           # texel rows passed after j line pairs
# --- horizontal levels: texture pixels per DU.  v = scale_index(half the log of px per DU, shifted) picks the level
LEVELS = (2, 1, .5, .25, .125); POSBITS = (4, 5, 4, 3, 2)                 # slices per 32 DU: 16, 32, 16, 8, 4
FLATBITS = (6, 5, 4, 3, 2)                                                # the same for materials without rows
LEVBIAS = 26
def level_by(v): return 0 if v > 2 else 1 if v > -1 else 2 if v > -4 else 3 if v > -7 else 4      # v = 3 * log2(px per DU) + 1: the nearest level
def level_of(si, ld): return level_by(si + ((ld >> 4) * 3 >> 3) - LEVBIAS)    # px per DU along the wall = scale^2 * distance: si / 3 + log2(distance) - 9
if __name__ == "__main__":
    print(len(KPAGES), "scalers", SI8[0], SI8[255], end="")
    print("\nsizes: LOG", len(LOG) * 2, "ATAN", len(ATAN) * 2, "XTAB", len(XTAB), "LCOS", len(LCOS2) * 2, "E16", len(E16) * 2, "rows", (BMAX + 1) * 128)
