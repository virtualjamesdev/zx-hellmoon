/* AY-3-8912 as it sits in the Spectrum 128 (1.77345 MHz): register writes -> samples.  One step = 8 clocks of the chip = 16 T-states of the CPU.
   out: per sample the three channels (after the logarithmic converter, 0..1), averaged over the steps that fall into it */
#include <stdint.h>
#include <stddef.h>
static const float VOL[16] = {0.f, .0137f, .0205f, .0291f, .0424f, .0618f, .0847f, .1369f, .1691f, .2647f, .3527f, .4499f, .5704f, .6873f, .8482f, 1.f};
typedef struct { int r[16], cnt[3], tone[3], nc, ec, es, hold, att, alt, still, level; uint32_t lfsr; int64_t now; double acc[3], next, step; } ay_chip;
void ay_reset(ay_chip *a, int64_t now, double rate) {
    __builtin_memset(a, 0, sizeof *a); a->hold = 1; a->lfsr = 1; a->r[7] = 0x3F; a->now = now; a->next = 3546900.0 / rate;
    for (int c = 0; c < 3; c++) a->tone[c] = 1;
}
/* the next piece of the sound, up to the T-state t1.  n events (T-state, register, value), sorted by time; returns the number of samples */
long ay_go(ay_chip *a, const int64_t *t, const uint8_t *reg, const uint8_t *val, long n, int64_t t1, double rate, float *out, long max) {
    long e = 0, s = 0; int *r = a->r;
    for (; a->now < t1 && s < max; a->now += 16) {
        while (e < n && t[e] <= a->now) {
            int q = reg[e] & 15, v = val[e]; r[q] = v; e++;
            if (q == 13) { a->att = v & 4 ? 15 : 0; a->alt = v >> 1 & 1; a->hold = v & 1; if (!(v & 8)) { a->alt = a->att != 0; a->hold = 1; } a->es = 15; a->ec = 0; a->level = a->es ^ a->att; a->still = 0; }
        }
        for (int c = 0; c < 3; c++) { int p = r[2 * c] | (r[2 * c + 1] & 15) << 8; if (++a->cnt[c] >= (p ? p : 1)) { a->cnt[c] = 0; a->tone[c] ^= 1; } }
        { int p = r[6] & 31; if (++a->nc >= 2 * (p ? p : 1)) { a->nc = 0; a->lfsr = a->lfsr >> 1 | ((a->lfsr ^ a->lfsr >> 3) & 1) << 16; } }
        { int p = r[11] | r[12] << 8; if (!a->still && ++a->ec >= 2 * (p ? p : 1)) { a->ec = 0; if (--a->es < 0) { if (a->alt) a->att ^= 15; if (a->hold) { a->still = 1; a->es = 0; } else a->es = 15; } a->level = a->es ^ a->att; } }
        for (int c = 0; c < 3; c++) { int on = (a->tone[c] | (r[7] >> c & 1)) & ((a->lfsr & 1) | (r[7] >> (c + 3) & 1)); int v = r[8 + c] & 16 ? a->level : r[8 + c] & 15; if (on) a->acc[c] += VOL[v]; }
        a->step += 1;
        if (a->step * 16 >= a->next) { for (int c = 0; c < 3; c++) { out[3 * s + c] = (float)(a->acc[c] / a->step); a->acc[c] = 0; } s++; a->next += 3546900.0 / rate - a->step * 16; a->step = 0; }
    }
    return s;
}
/* everything from t0 to t1 at once */
long ay_render(const int64_t *t, const uint8_t *reg, const uint8_t *val, long n, int64_t t0, int64_t t1, double rate, float *out, long max) {
    ay_chip a; ay_reset(&a, t0, rate); return ay_go(&a, t, reg, val, n, t1, rate, out, max);
}
