/* zxcore.c - cycle-exact ZX Spectrum 128K core with a built-in profiler, for
 * the 128K and the grey +2 as well as for the +2A and the +3.  Driven from
 * Python through ctypes, see zxprof.py.
 *
 * Timing model
 *   228 T/line, 311 lines, 70908 T/frame, INT low for the first 36 T.
 *   Every bus cycle is accounted for separately, in the order the Z80 does
 *   them.  A cycle whose address lies in a contended 16K slot first waits for
 *   the ULA (delay[frame T]), then takes its nominal length.  "Idle" cycles
 *   (no MREQ, but an address on the bus) are contended one T at a time.
 *   +2A and +3: banks 4-7 are contended, not the odd ones, with other delays;
 *   idle cycles and ports never are.  INT lasts 32 T, the picture begins 3 T
 *   later.  Nothing of what the ULA fetches can be seen on the data bus.
 *
 * T-states inside the frame ("ft") are kept separate from the frame counter;
 * absolute time is frame * 70908 + ft.  ft may run a few T past the end of the
 * frame inside an instruction and is wrapped at the next instruction boundary.
 */

#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#if defined(__BYTE_ORDER__) && __BYTE_ORDER__ != __ORDER_LITTLE_ENDIAN__
#error "zxcore.c assumes a little-endian host"
#endif

#define T_FRAME 70908u
#define T_LINE  228u
#define T_CONT  14361u /* first contended T-state of the frame */
#define T_FETCH 14362u /* origin of the ULA fetch pattern (floating bus) */
#define T_LATER 3u     /* so much later on the +2A and +3 */

/* What the television shows: 40 cells of 8 pixels x 240 lines, i.e. the picture
 * and a border of 32 pixels and 24 lines around it. */
#define VIEW_W 40u
#define VIEW_H 240u

#define PAGE    0x4000u
#define N_PAGES 12u /* physical pages: RAM 0-7, then ROM 0, ROM 1; +2A and +3: ROM 0-3 */

#define ALWAYS_INLINE static inline __attribute__((always_inline))
#define EXPORT __attribute__((visibility("default")))

typedef struct { uint64_t t, n, c; } prof_rec;  /* T-states, executions, contention */

typedef struct {        /* one logged port or memory write */
    uint64_t t;
    uint16_t pc, addr;
    uint8_t  value, page;
    uint16_t pad;
} event;

typedef struct {
    event   *buf;
    uint64_t n, cap;    /* entries stored / allocated */
    uint64_t total;     /* entries seen, stored or not */
    uint64_t max;       /* never store more than this */
} event_log;

typedef struct zx {
    /* ---- mirrored by class _State in zxprof.py; keep the two in step ---- */
    union {             /* r8[code ^ 1] is the register with Z80 code 0-5, 7 */
        uint8_t r8[8];
        struct { uint8_t c, b, e, d, l, h, a, f; };
        struct { uint16_t bc, de, hl; };
    };
    uint16_t ix, iy, sp, pc;
    uint16_t bc_, de_, hl_;
    uint8_t  a_, f_;
    uint16_t memptr;
    uint8_t  i, r, r7;  /* r counts M1 cycles, r7 holds bit 7 as last loaded */
    uint8_t  iff1, iff2, im, halted;
    uint8_t  q;         /* F if the last instruction set flags, else 0 */
    uint8_t  p7ffd, locked, fe;
    uint8_t  ay_sel, ay[16], keys[8];
    uint8_t  prof_on, log_ports, watching;
    uint8_t  int_hold;  /* ignore /INT until the next frame or EI (snapshot just loaded) */
    uint8_t  ear;       /* signal of a tape recorder: 1 low, 2 high; 0: none is connected */
    uint32_t ft;        /* T-states into the frame */
    int32_t  ei_at;     /* ft at which EI last finished, -1 if not relevant */
    int32_t  ldair_at;  /* same for LD A,I and LD A,R */
    uint64_t frame;
    uint64_t int_t, int_n, int_c; /* interrupt acknowledge: T, count, contention */
    event_log ports, writes;
    /* ---- private ---- */
    uint8_t *rp[4], *wp[4];     /* read / write pointer of each 16K slot */
    uint8_t  cont[4];           /* slot contended? */
    uint8_t  idle[4];           /* its idle and port cycles, too? */
    uint8_t  plus3;             /* a +2A or +3 */
    uint8_t  p1ffd;             /* its second paging port */
    uint32_t t_int;             /* length of the /INT pulse */
    const uint8_t *delay;       /* delays[plus3] */
    const uint32_t *cell_t;     /* cell_ts[plus3] */
    uint8_t  page[4];           /* physical page in each slot */
    uint32_t io_c;              /* contention of the last port access */
    prof_rec *prof;             /* N_PAGES * PAGE records */
    uint16_t bp[65536];         /* bit p set: stop here if page p is mapped */
    uint16_t watch[65536];      /* bit p set: report writes landing in page p */
    uint8_t  rom_sink[PAGE];    /* swallows writes to ROM */
    uint32_t view_t;            /* when the beam reaches the next cell; UINT32_MAX: not before the next frame */
    uint16_t view_at;           /* number of that cell */
    uint8_t  view_on;
    uint8_t  view[VIEW_H * VIEW_W][2];  /* what the beam drew: pixels and attribute of every cell */
    uint8_t  mem[N_PAGES * PAGE];
} zx;

static uint8_t delays[2][T_FRAME + 1024];       /* ULA delay at each frame T-state: 128K and +2, +2A and +3 */
static uint8_t sz53[256], sz53p[256], parity[256];
static uint32_t cell_ts[2][VIEW_H * VIEW_W + 1];        /* when the ULA fetches each cell of the view (border: draws it) */

enum { FC = 1, FN = 2, FP = 4, F3 = 8, FH = 16, F5 = 32, FZ = 64, FS = 128 };

__attribute__((constructor)) static void init_tables(void)
{
    static const uint8_t pattern[2][8] = { { 6, 5, 4, 3, 2, 1, 0, 0 }, { 1, 0, 7, 6, 5, 4, 3, 2 } };

    for (unsigned k = 0; k < 2; k++) {
        for (unsigned line = 0; line < 192; line++)
            for (unsigned x = 0; x < 128; x++)
                delays[k][T_CONT + line * T_LINE + x] = pattern[k][x & 7];

        for (unsigned line = 0; line < VIEW_H; line++)
            for (unsigned x = 0; x < VIEW_W; x++) {
                int c = (int)x - 4, in = line >= 24 && line < 216 && c >= 0 && c < 32;
                cell_ts[k][line * VIEW_W + x] = T_FETCH + k * T_LATER + ((int)line - 24) * (int)T_LINE + 4 * c + (in && (c & 1) ? 0 : 2);
            }
        cell_ts[k][VIEW_H * VIEW_W] = UINT32_MAX;
    }

    for (unsigned v = 0; v < 256; v++) {
        parity[v] = __builtin_parity(v) ? 0 : FP;
        sz53[v]   = (v & (FS | F5 | F3)) | (v ? 0 : FZ);
        sz53p[v]  = sz53[v] | parity[v];
    }
}

/* ------------------------------------------------------------------ paging */

static void map_slot(zx *m, int slot, int page)
{
    m->rp[slot]   = m->mem + page * PAGE;
    m->wp[slot]   = page < 8 ? m->mem + page * PAGE : m->rom_sink;
    m->cont[slot] = page < 8 && (m->plus3 ? page >> 2 : page & 1);
    m->idle[slot] = m->cont[slot] && !m->plus3;
    m->page[slot] = page;
}

static void update_paging(zx *m)
{
    static const uint8_t all_ram[4][4] = { { 0, 1, 2, 3 }, { 4, 5, 6, 7 }, { 4, 5, 6, 3 }, { 4, 7, 6, 3 } };

    if (m->p1ffd & 1) {         /* (always 0 on a 128K) */
        for (int k = 0; k < 4; k++) map_slot(m, k, all_ram[m->p1ffd >> 1 & 3][k]);
        return;
    }
    map_slot(m, 0, 8 + ((m->p7ffd >> 4) & 1) + (m->p1ffd >> 1 & 2));
    map_slot(m, 1, 5);
    map_slot(m, 2, 2);
    map_slot(m, 3, m->p7ffd & 7);
}

/* Force a value into the paging latch, whether or not it is locked. */
EXPORT void zx_set_7ffd(zx *m, int value)
{
    m->p7ffd  = value;
    m->locked = (value >> 5) & 1;
    update_paging(m);
}

/* The same for the second one of the +2A and +3. */
EXPORT void zx_set_1ffd(zx *m, int value)
{
    m->p1ffd = m->plus3 ? value : 0;
    update_paging(m);
}

EXPORT uint8_t zx_get_1ffd(const zx *m) { return m->p1ffd; }

/* plus3 = 0: 128K, +2 (as after zx_new), 1: +2A, +3 */
EXPORT void zx_model(zx *m, int plus3)
{
    m->plus3  = plus3 != 0;
    m->t_int  = m->plus3 ? 32 : 36;
    m->delay  = delays[m->plus3];
    m->cell_t = cell_ts[m->plus3];
    zx_set_1ffd(m, 0);
}

/* -------------------------------------------------------------------- view */

/* Draw everything that the beam has passed up to and including time ft.  Called
 * in front of every change that the beam could see: writes to contended memory,
 * the border, the choice of the screen, the end of the frame. */
static __attribute__((noinline)) void view_draw(zx *m, uint32_t ft)
{
    const uint8_t *scr = m->mem + ((m->p7ffd & 8) ? 7 : 5) * PAGE;
    unsigned n = m->view_at;
    for (; m->cell_t[n] <= ft; n++) {
        unsigned line = n / VIEW_W - 24, c = n % VIEW_W - 4;   /* both wrap in the border */
        if (line < 192 && c < 32) {
            m->view[n][0] = scr[((line & 0xC0) << 5) | ((line & 7) << 8) | ((line & 0x38) << 2) | c];
            m->view[n][1] = scr[0x1800 + (line >> 3) * 32 + c];
        } else {
            m->view[n][0] = 0;
            m->view[n][1] = (m->fe & 7) << 3;
        }
    }
    m->view_at = n;
    m->view_t = m->cell_t[n];
}

/* on = 1: draw as the beam does from the next frame on. */
EXPORT void zx_view_on(zx *m, int on)
{
    m->view_on = on;
    m->view_t = UINT32_MAX;
}

/* The picture that was drawn last, 320 x 240 palette indices (8-15 bright).
 * Complete at the start of a frame. */
EXPORT void zx_view(const zx *m, uint8_t *out)
{
    const uint8_t flash = (m->frame - 1) >> 4 & 1 ? 0xFF : 0;
    for (unsigned n = 0; n < VIEW_H * VIEW_W; n++) {
        const uint8_t a = m->view[n][1], bits = m->view[n][0] ^ (a & 0x80 ? flash : 0);
        const uint8_t br = a >> 3 & 8, ink = (a & 7) | br, paper = (a >> 3 & 7) | br;
        uint8_t *o = out + n / VIEW_W * VIEW_W * 8 + n % VIEW_W * 8;
        for (int k = 0; k < 8; k++) o[k] = bits & (0x80 >> k) ? ink : paper;
    }
}

/* ------------------------------------------------------------------- ports */

static void log_event(event_log *l, uint64_t t, uint16_t pc, uint16_t addr,
                      uint8_t value, uint8_t page)
{
    l->total++;
    if (l->n >= l->max) return;
    if (l->n == l->cap) {
        uint64_t cap = l->cap ? l->cap * 2 : 4096;
        event *buf = realloc(l->buf, cap * sizeof *buf);
        if (!buf) return;
        l->buf = buf;
        l->cap = cap;
    }
    l->buf[l->n++] = (event){ t, pc, addr, value, page, 0 };
}

ALWAYS_INLINE uint64_t abs_t(const zx *m, uint32_t ft)
{
    return m->frame * T_FRAME + ft;
}

/* What the ULA leaves on the data bus while it is fetching the display. */
static uint8_t floating_bus(const zx *m, uint32_t ft)
{
    if (ft < T_FETCH || m->plus3) return 0xFF;
    uint32_t line = (ft - T_FETCH) / T_LINE, x = (ft - T_FETCH) % T_LINE;
    if (line >= 192 || x >= 128 || (x & 7) < 2 || (x & 7) > 5) return 0xFF;

    const uint8_t *scr = m->mem + ((m->p7ffd & 8) ? 7 : 5) * PAGE;
    uint32_t col = (x >> 3) * 2 + ((x & 7) >= 4);
    if (x & 1) return scr[0x1800 + (line >> 3) * 32 + col];             /* attribute */
    return scr[((line & 0xC0) << 5) | ((line & 7) << 8) | ((line & 0x38) << 2) | col];
}

static void ay_write(zx *m, uint8_t v)
{
    static const uint8_t mask[16] = {
        0xFF, 0x0F, 0xFF, 0x0F, 0xFF, 0x0F, 0x1F, 0xFF,
        0x1F, 0x1F, 0x1F, 0xFF, 0xFF, 0x0F, 0xFF, 0xFF };
    m->ay[m->ay_sel] = v & mask[m->ay_sel];
}

static uint8_t ay_read(const zx *m)
{
    if (m->ay_sel == 14) return (m->ay[7] & 0x40) ? (0xBF & m->ay[14]) : 0xBF;
    if (m->ay_sel == 15 && !(m->ay[7] & 0x80)) return 0xFF;
    return m->ay[m->ay_sel];
}

static void write_7ffd(zx *m, uint8_t v)
{
    if (m->locked) return;
    m->p7ffd  = v;
    m->locked = (v >> 5) & 1;
    update_paging(m);
}

/* ULA wait for an I/O cycle at ft; also counts it as contention. */
ALWAYS_INLINE uint32_t io_wait(zx *m, uint32_t ft)
{
    uint32_t d = m->plus3 ? 0 : m->delay[ft];
    m->io_c += d;
    return ft + d;
}

/* The 4 T-states of a port access: 1 T, then the ULA/port decode part. */
ALWAYS_INLINE uint32_t io_early(zx *m, uint16_t port, uint32_t ft)
{
    if (m->idle[port >> 14]) ft = io_wait(m, ft);
    return ft + 1;
}

ALWAYS_INLINE uint32_t io_late(zx *m, uint16_t port, uint32_t ft)
{
    if (!(port & 1)) return io_wait(m, ft) + 2;
    if (!m->idle[port >> 14]) return ft + 2;
    ft = io_wait(m, ft) + 1;
    ft = io_wait(m, ft) + 1;
    return io_wait(m, ft);
}

/* Both port functions advance m->ft and leave the contention in m->io_c. */
static __attribute__((noinline)) uint8_t port_in(zx *m, uint16_t port)
{
    uint32_t t;
    uint8_t v = 0xFF, driven = 0;

    m->io_c = 0;
    t = io_late(m, port, io_early(m, port, m->ft));

    if (!(port & 1)) {                              /* ULA: keyboard, EAR */
        driven = 1;
        v = (m->ear ? m->ear == 2 : (m->fe & 0x10) && !m->plus3) ? 0xFF : 0xBF;
        for (int row = 0; row < 8; row++)
            if (!(port & (0x100 << row))) v &= m->keys[row];
    }
    if ((port & (m->plus3 ? 0x8002 : 0xC002)) == (m->plus3 ? 0x8000 : 0xC000)) {    /* AY register read */
        driven = 1;
        v &= ay_read(m);
    }
    if (!driven) v = floating_bus(m, t);

    /* On the 128K a read that decodes to 7FFD latches the bus value. */
    if (!(port & 0x8002) && !m->plus3) write_7ffd(m, v);

    m->ft = t + 1;
    return v;
}

static __attribute__((noinline)) void port_out(zx *m, uint16_t port, uint8_t v, uint16_t pc)
{
    m->io_c = 0;
    uint32_t t = io_early(m, port, m->ft);

    if (m->log_ports) log_event(&m->ports, abs_t(m, t), pc, port, v, m->page[pc >> 14]);
    if (t >= m->view_t) view_draw(m, t);
    if (!(port & 1)) m->fe = v;
    if ((port & (m->plus3 ? 0xC002 : 0x8002)) == (m->plus3 ? 0x4000 : 0)) write_7ffd(m, v);
    if (m->plus3 && (port & 0xF002) == 0x1000 && !m->locked) zx_set_1ffd(m, v);
    if ((port & 0xC002) == 0xC000) m->ay_sel = v & 15;
    if ((port & 0xC002) == 0x8000) ay_write(m, v);

    m->ft = io_late(m, port, t) + 1;
}

/* --------------------------------------------------------------------- ALU */

#define A  (m->a)
#define F  (m->f)
#define B  (m->b)
#define C  (m->c)
#define D  (m->d)
#define E  (m->e)
#define H  (m->h)
#define L  (m->l)
#define BC (m->bc)
#define DE (m->de)
#define HL (m->hl)
#define SP (m->sp)
#define WZ (m->memptr)
#define IR ((uint16_t)((m->i << 8) | (m->r7 & 0x80) | (m->r & 0x7F)))

ALWAYS_INLINE void set_f(zx *m, uint8_t f) { m->f = m->q = f; }

ALWAYS_INLINE void add8(zx *m, uint8_t v, unsigned carry)
{
    unsigned a = A, r = a + v + carry;
    A = r;
    set_f(m, sz53[r & 0xFF] | (r >> 8) | ((a ^ v ^ r) & FH) | ((((a ^ r) & (v ^ r)) >> 5) & FP));
}

ALWAYS_INLINE void sub8(zx *m, uint8_t v, unsigned carry)
{
    unsigned a = A, r = a - v - carry;
    A = r;
    set_f(m, sz53[r & 0xFF] | ((r >> 8) & FC) | FN | ((a ^ v ^ r) & FH) | ((((a ^ v) & (a ^ r)) >> 5) & FP));
}

ALWAYS_INLINE void cp8(zx *m, uint8_t v)    /* bits 3 and 5 come from the operand */
{
    unsigned a = A, r = a - v;
    set_f(m, (sz53[r & 0xFF] & (FS | FZ)) | (v & (F5 | F3)) | ((r >> 8) & FC) | FN
             | ((a ^ v ^ r) & FH) | ((((a ^ v) & (a ^ r)) >> 5) & FP));
}

ALWAYS_INLINE void and8(zx *m, uint8_t v) { A &= v; set_f(m, sz53p[A] | FH); }
ALWAYS_INLINE void xor8(zx *m, uint8_t v) { A ^= v; set_f(m, sz53p[A]); }
ALWAYS_INLINE void or8 (zx *m, uint8_t v) { A |= v; set_f(m, sz53p[A]); }

ALWAYS_INLINE uint8_t inc8(zx *m, uint8_t v)
{
    v++;
    set_f(m, (F & FC) | sz53[v] | ((v & 15) ? 0 : FH) | (v == 0x80 ? FP : 0));
    return v;
}

ALWAYS_INLINE uint8_t dec8(zx *m, uint8_t v)
{
    uint8_t h = (v & 15) ? 0 : FH;
    v--;
    set_f(m, (F & FC) | FN | sz53[v] | h | (v == 0x7F ? FP : 0));
    return v;
}

ALWAYS_INLINE uint16_t add16(zx *m, uint16_t x, uint16_t v)
{
    unsigned r = x + v;
    WZ = x + 1;
    set_f(m, (F & (FS | FZ | FP)) | (r >> 16) | ((r >> 8) & (F5 | F3)) | (((x ^ v ^ r) >> 8) & FH));
    return r;
}

ALWAYS_INLINE void adc16(zx *m, uint16_t v)
{
    unsigned x = HL, r = x + v + (F & FC);
    WZ = x + 1;
    HL = r;
    set_f(m, ((r >> 16) & FC) | ((r >> 8) & (FS | F5 | F3)) | (((x ^ v ^ r) >> 8) & FH)
             | (HL ? 0 : FZ) | ((((x ^ r) & (v ^ r)) >> 13) & FP));
}

ALWAYS_INLINE void sbc16(zx *m, uint16_t v)
{
    unsigned x = HL, r = x - v - (F & FC);
    WZ = x + 1;
    HL = r;
    set_f(m, ((r >> 16) & FC) | FN | ((r >> 8) & (FS | F5 | F3)) | (((x ^ v ^ r) >> 8) & FH)
             | (HL ? 0 : FZ) | ((((x ^ v) & (x ^ r)) >> 13) & FP));
}

static void daa(zx *m)
{
    uint8_t add = 0, carry = F & FC;
    if ((F & FH) || (A & 15) > 9) add = 6;
    if (carry || A > 0x99) add |= 0x60;
    if (A > 0x99) carry = FC;
    if (F & FN) sub8(m, add, 0); else add8(m, add, 0);
    set_f(m, (F & ~(FC | FP)) | carry | parity[A]);
}

/* CB-prefixed operations 0-7: RLC RRC RL RR SLA SRA SLL SRL */
ALWAYS_INLINE uint8_t shift8(zx *m, unsigned op, uint8_t v)
{
    uint8_t r, c;
    switch (op) {
    case 0:  c = v >> 7; r = (v << 1) | c;            break;
    case 1:  c = v & 1;  r = (v >> 1) | (c << 7);     break;
    case 2:  c = v >> 7; r = (v << 1) | (F & FC);     break;
    case 3:  c = v & 1;  r = (v >> 1) | (F << 7);     break;
    case 4:  c = v >> 7; r = v << 1;                  break;
    case 5:  c = v & 1;  r = (v >> 1) | (v & 0x80);   break;
    case 6:  c = v >> 7; r = (v << 1) | 1;            break;
    default: c = v & 1;  r = v >> 1;                  break;
    }
    set_f(m, sz53p[r] | c);
    return r;
}

/* BIT n: bits 3 and 5 of F come from "xy" (operand, or high byte of WZ) */
ALWAYS_INLINE void bit8(zx *m, unsigned n, uint8_t v, uint8_t xy)
{
    uint8_t r = v & (1 << n);
    set_f(m, (F & FC) | FH | (xy & (F5 | F3)) | (r ? 0 : FZ | FP) | (r & FS));
}

/* CB operations that write their result back (everything except BIT) */
ALWAYS_INLINE uint8_t cb_modify(zx *m, unsigned y, uint8_t v)   /* y = opcode >> 3 */
{
    if (y < 8) return shift8(m, y, v);
    if (y < 24) return v & ~(1 << (y & 7));
    return v | (1 << (y & 7));
}

/* Flags of LDI/LDD(R) and of INI/IND/OUTI/OUTD(R) */
ALWAYS_INLINE void ldx_flags(zx *m, uint8_t v)
{
    uint8_t n = v + A;
    set_f(m, (F & (FC | FZ | FS)) | (BC ? FP : 0) | (n & F3) | ((n & 2) ? F5 : 0));
}

ALWAYS_INLINE void iox_flags(zx *m, uint8_t v, uint8_t add)
{
    unsigned k = v + add;
    set_f(m, ((v & 0x80) ? FN : 0) | (k > 255 ? FH | FC : 0) | parity[(k & 7) ^ B] | sz53[B]);
}

/* ------------------------------------------------------------- interpreter */

/* Runs whole instructions while ft < limit.  Returns 1 if it stopped in front
 * of a breakpoint, else 0.  "skip" suppresses the breakpoint check for the
 * first instruction.  prof and dbg are compile-time constants: each call site
 * below gets its own specialised copy. */
ALWAYS_INLINE int exec(zx *m, uint32_t limit, int skip, const int prof, const int dbg)
{
    const uint8_t *const delay = m->delay;
    uint32_t t = m->ft, t0 = t, wait = 0;
    uint16_t pc = m->pc, pc0;
    prof_rec *rec = NULL;
    uint8_t op, last_q;
    int hit = 0;

/* --- bus cycles --- */
#define SLOT(a)  ((uint16_t)(a) >> 14)
#define PEEK(a)  (m->rp[SLOT(a)][(a) & (PAGE - 1)])
#define WAIT(a)  do { if (m->cont[SLOT(a)]) { uint32_t d_ = delay[t]; t += d_; if (prof) wait += d_; } } while (0)
#define M1(a)    __extension__({ const uint16_t a_ = (a); WAIT(a_); t += 4; m->r++; PEEK(a_); })
#define RD(a)    __extension__({ const uint16_t a_ = (a); WAIT(a_); t += 3; PEEK(a_); })
#define WR(a, v) do { \
        const uint16_t a_ = (a); const uint8_t v_ = (v); \
        WAIT(a_); t += 3; \
        if (t - 2 >= m->view_t && m->cont[SLOT(a_)]) view_draw(m, t - 2); \
        if (dbg && (m->watch[a_] >> m->page[SLOT(a_)]) & 1) \
            log_event(&m->writes, abs_t(m, t), pc0, a_, v_, m->page[SLOT(a_)]); \
        m->wp[SLOT(a_)][a_ & (PAGE - 1)] = v_; \
    } while (0)
#define IDLE(a, n) do { \
        const uint16_t a_ = (a); \
        if (m->idle[SLOT(a_)]) \
            for (int k_ = 0; k_ < (n); k_++) { uint32_t d_ = delay[t]; t += d_ + 1; if (prof) wait += d_; } \
        else t += (n); \
    } while (0)
#define IN_(port)     __extension__({ m->ft = t; uint8_t v_ = port_in(m, (port)); t = m->ft; if (prof) wait += m->io_c; v_; })
#define OUT_(port, v) do { m->ft = t; port_out(m, (port), (v), pc0); t = m->ft; if (prof) wait += m->io_c; } while (0)

/* --- operand fetches and stack --- */
#define IMM8()       RD(pc++)
#define IMM16(dst)   do { uint8_t lo_ = IMM8(); uint8_t hi_ = IMM8(); (dst) = lo_ | (hi_ << 8); } while (0)
#define PUSH(v)      do { const uint16_t w_ = (v); SP--; WR(SP, w_ >> 8); SP--; WR(SP, w_ & 0xFF); } while (0)
#define POP(dst)     do { uint8_t lo_ = RD(SP); SP++; uint8_t hi_ = RD(SP); SP++; (dst) = lo_ | (hi_ << 8); } while (0)
#define LD_MEM16(v)  do { uint16_t n_; IMM16(n_); const uint16_t w_ = (v); WR(n_, w_ & 0xFF); WZ = n_ + 1; WR(WZ, w_ >> 8); } while (0)
#define LD_R16M(dst) do { uint16_t n_; IMM16(n_); uint8_t l_ = RD(n_); WZ = n_ + 1; uint8_t h_ = RD(WZ); (dst) = l_ | (h_ << 8); } while (0)
#define EX_SP(rr)    do { \
        uint8_t lo_ = RD(SP); uint8_t hi_ = RD(SP + 1); IDLE(SP + 1, 1); \
        WR(SP + 1, (rr) >> 8); WR(SP, (rr) & 0xFF); IDLE(SP, 2); \
        (rr) = WZ = lo_ | (hi_ << 8); } while (0)

/* --- control flow --- */
#define RET_()    do { POP(pc); WZ = pc; } while (0)
#define CALL_()   do { IDLE(pc - 1, 1); PUSH(pc); pc = WZ; } while (0)
#define JR_(cond) do { \
        int8_t d_ = RD(pc); \
        if (cond) { IDLE(pc, 5); pc += d_ + 1; WZ = pc; } else pc++; } while (0)

    while (t < limit) {
        if (dbg && ((m->bp[pc] >> m->page[pc >> 14]) & 1) && !skip && !m->halted) {
            hit = 1;
            break;
        }
        skip = 0;
        pc0 = pc;
        if (prof) {
            rec = &m->prof[m->page[pc >> 14] * PAGE + (pc & (PAGE - 1))];
            t0 = t;
            wait = 0;
        }
        last_q = m->q;
        m->q = 0;
        op = M1(pc);
        pc++;

    dispatch:
        switch (op) {

        /* ---- 00-3F ---- */
#define R16_OPS(base, RR) \
        case base + 0x01: IMM16(RR); break; \
        case base + 0x03: IDLE(IR, 2); RR++; break; \
        case base + 0x09: IDLE(IR, 7); HL = add16(m, HL, RR); break; \
        case base + 0x0B: IDLE(IR, 2); RR--; break;
        R16_OPS(0x00, BC) R16_OPS(0x10, DE) R16_OPS(0x20, HL) R16_OPS(0x30, SP)

#define R8_OPS(code, R) \
        case code * 8 + 4: R = inc8(m, R); break; \
        case code * 8 + 5: R = dec8(m, R); break; \
        case code * 8 + 6: R = IMM8(); break;
        R8_OPS(0, B) R8_OPS(1, C) R8_OPS(2, D) R8_OPS(3, E) R8_OPS(4, H) R8_OPS(5, L) R8_OPS(7, A)

        case 0x00: break;                                                   /* NOP */
        case 0x02: WZ = ((BC + 1) & 0xFF) | (A << 8); WR(BC, A); break;     /* LD (BC),A */
        case 0x12: WZ = ((DE + 1) & 0xFF) | (A << 8); WR(DE, A); break;     /* LD (DE),A */
        case 0x0A: WZ = BC + 1; A = RD(BC); break;                          /* LD A,(BC) */
        case 0x1A: WZ = DE + 1; A = RD(DE); break;                          /* LD A,(DE) */
        case 0x22: LD_MEM16(HL); break;                                     /* LD (nn),HL */
        case 0x2A: LD_R16M(HL); break;                                      /* LD HL,(nn) */
        case 0x32: {                                                        /* LD (nn),A */
            uint16_t n; IMM16(n);
            WZ = ((n + 1) & 0xFF) | (A << 8);
            WR(n, A);
            break; }
        case 0x3A: { uint16_t n; IMM16(n); WZ = n + 1; A = RD(n); break; }  /* LD A,(nn) */

        case 0x07: A = (A << 1) | (A >> 7);                                 /* RLCA */
            set_f(m, (F & (FS | FZ | FP)) | (A & (F5 | F3 | FC))); break;
        case 0x0F: { uint8_t c = A & 1; A = (A >> 1) | (c << 7);            /* RRCA */
            set_f(m, (F & (FS | FZ | FP)) | (A & (F5 | F3)) | c); break; }
        case 0x17: { uint8_t c = A >> 7; A = (A << 1) | (F & FC);           /* RLA */
            set_f(m, (F & (FS | FZ | FP)) | (A & (F5 | F3)) | c); break; }
        case 0x1F: { uint8_t c = A & 1; A = (A >> 1) | (F << 7);            /* RRA */
            set_f(m, (F & (FS | FZ | FP)) | (A & (F5 | F3)) | c); break; }
        case 0x27: daa(m); break;
        case 0x2F: A = ~A;                                                  /* CPL */
            set_f(m, (F & (FS | FZ | FP | FC)) | (A & (F5 | F3)) | FH | FN); break;
        case 0x37:                                                          /* SCF */
            set_f(m, (F & (FS | FZ | FP)) | (((last_q ^ F) | A) & (F5 | F3)) | FC); break;
        case 0x3F:                                                          /* CCF */
            set_f(m, (F & (FS | FZ | FP)) | (((last_q ^ F) | A) & (F5 | F3)) | ((F & FC) ? FH : FC)); break;

        case 0x08: { uint8_t a = A, f = F; A = m->a_; F = m->f_; m->a_ = a; m->f_ = f; break; } /* EX AF,AF' */
        case 0x10: IDLE(IR, 1); B--; JR_(B); break;                         /* DJNZ */
        case 0x18: JR_(1); break;
        case 0x20: JR_(!(F & FZ)); break;
        case 0x28: JR_(F & FZ); break;
        case 0x30: JR_(!(F & FC)); break;
        case 0x38: JR_(F & FC); break;

        case 0x34: { uint8_t v = RD(HL); IDLE(HL, 1); v = inc8(m, v); WR(HL, v); break; }  /* INC (HL) */
        case 0x35: { uint8_t v = RD(HL); IDLE(HL, 1); v = dec8(m, v); WR(HL, v); break; }  /* DEC (HL) */
        case 0x36: { uint8_t v = IMM8(); WR(HL, v); break; }                /* LD (HL),n */

        /* ---- 40-7F: LD r,r' and HALT ---- */
#define LD_R(code, R) \
        case 0x40 + code * 8: R = B; break; \
        case 0x41 + code * 8: R = C; break; \
        case 0x42 + code * 8: R = D; break; \
        case 0x43 + code * 8: R = E; break; \
        case 0x44 + code * 8: R = H; break; \
        case 0x45 + code * 8: R = L; break; \
        case 0x46 + code * 8: R = RD(HL); break; \
        case 0x47 + code * 8: R = A; break;
        LD_R(0, B) LD_R(1, C) LD_R(2, D) LD_R(3, E) LD_R(4, H) LD_R(5, L) LD_R(7, A)
        case 0x70: WR(HL, B); break;
        case 0x71: WR(HL, C); break;
        case 0x72: WR(HL, D); break;
        case 0x73: WR(HL, E); break;
        case 0x74: WR(HL, H); break;
        case 0x75: WR(HL, L); break;
        case 0x77: WR(HL, A); break;

        case 0x76:                                                          /* HALT */
            /* The CPU refetches the HALT every 4 T until an interrupt. */
            pc--;
            if (prof && m->halted) rec->n--;    /* count the instruction once */
            m->halted = 1;
            if (!m->cont[pc >> 14] && t < limit) {
                uint32_t n = (limit - t + 3) / 4;
                t += 4 * n;
                m->r += n;
            }
            break;

        /* ---- 80-BF and the immediate forms ---- */
#define ALU_OPS(base, OP, ...) \
        case base + 0: OP(m, B __VA_ARGS__); break; \
        case base + 1: OP(m, C __VA_ARGS__); break; \
        case base + 2: OP(m, D __VA_ARGS__); break; \
        case base + 3: OP(m, E __VA_ARGS__); break; \
        case base + 4: OP(m, H __VA_ARGS__); break; \
        case base + 5: OP(m, L __VA_ARGS__); break; \
        case base + 6: { uint8_t v = RD(HL); OP(m, v __VA_ARGS__); break; } \
        case base + 7: OP(m, A __VA_ARGS__); break; \
        case base + 0x46: { uint8_t v = IMM8(); OP(m, v __VA_ARGS__); break; }
#define COMMA ,
        ALU_OPS(0x80, add8, COMMA 0)
        ALU_OPS(0x88, add8, COMMA F & FC)
        ALU_OPS(0x90, sub8, COMMA 0)
        ALU_OPS(0x98, sub8, COMMA F & FC)
        ALU_OPS(0xA0, and8)
        ALU_OPS(0xA8, xor8)
        ALU_OPS(0xB0, or8)
        ALU_OPS(0xB8, cp8)

        /* ---- C0-FF ---- */
#define CC_OPS(code, cond) \
        case 0xC0 + code * 8: IDLE(IR, 1); if (cond) RET_(); break; \
        case 0xC2 + code * 8: IMM16(WZ); if (cond) pc = WZ; break; \
        case 0xC4 + code * 8: IMM16(WZ); if (cond) CALL_(); break; \
        case 0xC7 + code * 8: IDLE(IR, 1); PUSH(pc); pc = WZ = code * 8; break;  /* RST */
        CC_OPS(0, !(F & FZ)) CC_OPS(1, F & FZ)
        CC_OPS(2, !(F & FC)) CC_OPS(3, F & FC)
        CC_OPS(4, !(F & FP)) CC_OPS(5, F & FP)
        CC_OPS(6, !(F & FS)) CC_OPS(7, F & FS)

        case 0xC3: IMM16(WZ); pc = WZ; break;                               /* JP nn */
        case 0xC9: RET_(); break;
        case 0xCD: IMM16(WZ); CALL_(); break;
        case 0xE9: pc = HL; break;                                          /* JP (HL) */

        case 0xC1: POP(BC); break;
        case 0xD1: POP(DE); break;
        case 0xE1: POP(HL); break;
        case 0xF1: F = RD(SP); SP++; A = RD(SP); SP++; break;               /* POP AF */
        case 0xC5: IDLE(IR, 1); PUSH(BC); break;
        case 0xD5: IDLE(IR, 1); PUSH(DE); break;
        case 0xE5: IDLE(IR, 1); PUSH(HL); break;
        case 0xF5: IDLE(IR, 1); PUSH((A << 8) | F); break;
        case 0xF9: IDLE(IR, 2); SP = HL; break;                             /* LD SP,HL */
        case 0xE3: EX_SP(HL); break;

        case 0xEB: { uint16_t w = DE; DE = HL; HL = w; break; }             /* EX DE,HL */
        case 0xD9: {                                                        /* EXX */
            uint16_t w;
            w = BC; BC = m->bc_; m->bc_ = w;
            w = DE; DE = m->de_; m->de_ = w;
            w = HL; HL = m->hl_; m->hl_ = w;
            break; }

        case 0xD3: {                                                        /* OUT (n),A */
            uint8_t n = IMM8();
            WZ = ((n + 1) & 0xFF) | (A << 8);
            OUT_(n | (A << 8), A);
            break; }
        case 0xDB: {                                                        /* IN A,(n) */
            uint16_t p = IMM8() | (A << 8);
            WZ = p + 1;
            A = IN_(p);
            break; }

        case 0xF3: m->iff1 = m->iff2 = 0; break;                            /* DI */
        case 0xFB: m->iff1 = m->iff2 = 1; m->ei_at = t; m->int_hold = 0; break; /* EI */

        /* ---- CB prefix ---- */
        case 0xCB: {
            uint8_t cb = M1(pc);
            unsigned y = cb >> 3;
            pc++;
            if ((cb & 7) != 6) {
                uint8_t *r = &m->r8[(cb & 7) ^ 1];
                if ((y >> 3) == 1) bit8(m, y & 7, *r, *r);
                else *r = cb_modify(m, y, *r);
            } else {
                uint8_t v = RD(HL);
                IDLE(HL, 1);
                if ((y >> 3) == 1) bit8(m, y & 7, v, WZ >> 8);
                else { v = cb_modify(m, y, v); WR(HL, v); }
            }
            break; }

        /* ---- DD / FD prefix ---- */
        case 0xDD:
        case 0xFD: {
            /* A crash into memory full of prefixes would never end, and run
             * off the contention table: let such a prefix be a 4 T NOP. */
            if (t > T_FRAME + 512) break;
            uint16_t *xy = op == 0xDD ? &m->ix : &m->iy;
            uint8_t *xl = (uint8_t *)xy, *xh = xl + 1;
            op = M1(pc);
            pc++;
/* address of (IX+d): fetch d, 5 idle T, leave the address in WZ */
#define EA()  do { int8_t d_ = RD(pc); IDLE(pc, 5); pc++; WZ = *xy + d_; } while (0)
            switch (op) {
            case 0x09: IDLE(IR, 7); *xy = add16(m, *xy, BC); break;
            case 0x19: IDLE(IR, 7); *xy = add16(m, *xy, DE); break;
            case 0x29: IDLE(IR, 7); *xy = add16(m, *xy, *xy); break;
            case 0x39: IDLE(IR, 7); *xy = add16(m, *xy, SP); break;
            case 0x21: IMM16(*xy); break;
            case 0x22: LD_MEM16(*xy); break;
            case 0x2A: LD_R16M(*xy); break;
            case 0x23: IDLE(IR, 2); ++*xy; break;
            case 0x2B: IDLE(IR, 2); --*xy; break;
            case 0x24: *xh = inc8(m, *xh); break;
            case 0x25: *xh = dec8(m, *xh); break;
            case 0x26: *xh = IMM8(); break;
            case 0x2C: *xl = inc8(m, *xl); break;
            case 0x2D: *xl = dec8(m, *xl); break;
            case 0x2E: *xl = IMM8(); break;
            case 0x34: { EA(); uint8_t v = RD(WZ); IDLE(WZ, 1); v = inc8(m, v); WR(WZ, v); break; }
            case 0x35: { EA(); uint8_t v = RD(WZ); IDLE(WZ, 1); v = dec8(m, v); WR(WZ, v); break; }
            case 0x36: {                                                    /* LD (IX+d),n */
                int8_t d = IMM8();
                uint8_t v = RD(pc);
                IDLE(pc, 2);
                pc++;
                WZ = *xy + d;
                WR(WZ, v);
                break; }

#define LD_XY(code, R) \
            case 0x44 + code * 8: R = *xh; break; \
            case 0x45 + code * 8: R = *xl; break; \
            case 0x46 + code * 8: EA(); R = RD(WZ); break;
            LD_XY(0, B) LD_XY(1, C) LD_XY(2, D) LD_XY(3, E) LD_XY(7, A)
            case 0x66: EA(); H = RD(WZ); break;
            case 0x6E: EA(); L = RD(WZ); break;
            case 0x60: *xh = B; break;
            case 0x61: *xh = C; break;
            case 0x62: *xh = D; break;
            case 0x63: *xh = E; break;
            case 0x64: break;
            case 0x65: *xh = *xl; break;
            case 0x67: *xh = A; break;
            case 0x68: *xl = B; break;
            case 0x69: *xl = C; break;
            case 0x6A: *xl = D; break;
            case 0x6B: *xl = E; break;
            case 0x6C: *xl = *xh; break;
            case 0x6D: break;
            case 0x6F: *xl = A; break;
            case 0x70: EA(); WR(WZ, B); break;
            case 0x71: EA(); WR(WZ, C); break;
            case 0x72: EA(); WR(WZ, D); break;
            case 0x73: EA(); WR(WZ, E); break;
            case 0x74: EA(); WR(WZ, H); break;
            case 0x75: EA(); WR(WZ, L); break;
            case 0x77: EA(); WR(WZ, A); break;

#define ALU_XY(base, OP, ...) \
            case base + 4: OP(m, *xh __VA_ARGS__); break; \
            case base + 5: OP(m, *xl __VA_ARGS__); break; \
            case base + 6: { EA(); uint8_t v = RD(WZ); OP(m, v __VA_ARGS__); break; }
            ALU_XY(0x80, add8, COMMA 0)
            ALU_XY(0x88, add8, COMMA F & FC)
            ALU_XY(0x90, sub8, COMMA 0)
            ALU_XY(0x98, sub8, COMMA F & FC)
            ALU_XY(0xA0, and8)
            ALU_XY(0xA8, xor8)
            ALU_XY(0xB0, or8)
            ALU_XY(0xB8, cp8)

            case 0xE1: POP(*xy); break;
            case 0xE3: EX_SP(*xy); break;
            case 0xE5: IDLE(IR, 1); PUSH(*xy); break;
            case 0xE9: pc = *xy; break;
            case 0xF9: IDLE(IR, 2); SP = *xy; break;

            case 0xCB: {        /* DD CB d op: d and op are plain reads, not M1 */
                int8_t d = RD(pc);
                pc++;
                uint8_t cb = RD(pc);
                unsigned y = cb >> 3;
                IDLE(pc, 2);
                pc++;
                WZ = *xy + d;
                uint8_t v = RD(WZ);
                IDLE(WZ, 1);
                if ((y >> 3) == 1) { bit8(m, y & 7, v, WZ >> 8); break; }
                v = cb_modify(m, y, v);
                if ((cb & 7) != 6) m->r8[(cb & 7) ^ 1] = v;
                WR(WZ, v);
                break; }

            default:            /* prefix has no effect on this opcode */
                last_q = 0;
                goto dispatch;
            }
            break; }

        /* ---- ED prefix ---- */
        case 0xED: {
            uint8_t ed = M1(pc);
            pc++;
            switch (ed) {
#define ED_IO(code, R) \
            case 0x40 + code * 8: WZ = BC + 1; R = IN_(BC); set_f(m, (F & FC) | sz53p[R]); break; \
            case 0x41 + code * 8: WZ = BC + 1; OUT_(BC, R); break;
            ED_IO(0, B) ED_IO(1, C) ED_IO(2, D) ED_IO(3, E) ED_IO(4, H) ED_IO(5, L) ED_IO(7, A)
            case 0x70: { WZ = BC + 1; uint8_t v = IN_(BC); set_f(m, (F & FC) | sz53p[v]); break; } /* IN F,(C) */
            case 0x71: WZ = BC + 1; OUT_(BC, 0); break;                     /* OUT (C),0 (NMOS) */

#define ED_R16(base, RR) \
            case base + 0x02: IDLE(IR, 7); sbc16(m, RR); break; \
            case base + 0x0A: IDLE(IR, 7); adc16(m, RR); break; \
            case base + 0x03: LD_MEM16(RR); break; \
            case base + 0x0B: LD_R16M(RR); break;
            ED_R16(0x40, BC) ED_R16(0x50, DE) ED_R16(0x60, HL) ED_R16(0x70, SP)

            case 0x44: case 0x4C: case 0x54: case 0x5C:
            case 0x64: case 0x6C: case 0x74: case 0x7C:                     /* NEG */
                { uint8_t v = A; A = 0; sub8(m, v, 0); break; }
            case 0x45: case 0x4D: case 0x55: case 0x5D:
            case 0x65: case 0x6D: case 0x75: case 0x7D:                     /* RETN, RETI */
                m->iff1 = m->iff2; RET_(); break;
            case 0x46: case 0x4E: case 0x66: case 0x6E: m->im = 0; break;
            case 0x56: case 0x76: m->im = 1; break;
            case 0x5E: case 0x7E: m->im = 2; break;

            case 0x47: IDLE(IR, 1); m->i = A; break;                        /* LD I,A */
            case 0x4F: IDLE(IR, 1); m->r = m->r7 = A; break;                /* LD R,A */
            case 0x57:                                                      /* LD A,I */
                IDLE(IR, 1);
                A = m->i;
                set_f(m, (F & FC) | sz53[A] | (m->iff2 ? FP : 0));
                m->ldair_at = t;
                break;
            case 0x5F:                                                      /* LD A,R */
                IDLE(IR, 1);
                A = (m->r & 0x7F) | (m->r7 & 0x80);
                set_f(m, (F & FC) | sz53[A] | (m->iff2 ? FP : 0));
                m->ldair_at = t;
                break;
            case 0x67: {                                                    /* RRD */
                uint8_t v = RD(HL);
                IDLE(HL, 4);
                WR(HL, (A << 4) | (v >> 4));
                A = (A & 0xF0) | (v & 15);
                set_f(m, (F & FC) | sz53p[A]);
                WZ = HL + 1;
                break; }
            case 0x6F: {                                                    /* RLD */
                uint8_t v = RD(HL);
                IDLE(HL, 4);
                WR(HL, (v << 4) | (A & 15));
                A = (A & 0xF0) | (v >> 4);
                set_f(m, (F & FC) | sz53p[A]);
                WZ = HL + 1;
                break; }

/* Block instructions.  "dir" is +1 or -1; bit 4 of the opcode means repeat. */
#define LDX(dir) do { \
                uint8_t v = RD(HL); \
                WR(DE, v); IDLE(DE, 2); \
                BC--; ldx_flags(m, v); \
                if ((ed & 0x10) && BC) { IDLE(DE, 5); pc -= 2; WZ = pc + 1; } \
                HL += dir; DE += dir; } while (0)
#define CPX(dir) do { \
                uint8_t v = RD(HL), r = A - v, h = (A ^ v ^ r) & FH, n = r - (h ? 1 : 0); \
                IDLE(HL, 5); \
                BC--; \
                set_f(m, (F & FC) | FN | (BC ? FP : 0) | h | (r ? 0 : FZ) | (r & FS) \
                         | (n & F3) | ((n & 2) ? F5 : 0)); \
                if ((ed & 0x10) && BC && r) { IDLE(HL, 5); pc -= 2; WZ = pc + 1; } else WZ += dir; \
                HL += dir; } while (0)
#define INX(dir) do { \
                IDLE(IR, 1); \
                uint8_t v = IN_(BC); \
                WR(HL, v); \
                WZ = BC + dir; B--; \
                iox_flags(m, v, C + dir); \
                if ((ed & 0x10) && B) { IDLE(HL, 5); pc -= 2; } \
                HL += dir; } while (0)
#define OUTX(dir) do { \
                IDLE(IR, 1); \
                uint8_t v = RD(HL); \
                B--; WZ = BC + dir; \
                OUT_(BC, v); \
                HL += dir; \
                iox_flags(m, v, L); \
                if ((ed & 0x10) && B) { IDLE(BC, 5); pc -= 2; } } while (0)
            case 0xA0: case 0xB0: LDX(1); break;
            case 0xA8: case 0xB8: LDX(-1); break;
            case 0xA1: case 0xB1: CPX(1); break;
            case 0xA9: case 0xB9: CPX(-1); break;
            case 0xA2: case 0xB2: INX(1); break;
            case 0xAA: case 0xBA: INX(-1); break;
            case 0xA3: case 0xB3: OUTX(1); break;
            case 0xAB: case 0xBB: OUTX(-1); break;

            default: break;     /* every other ED opcode is an 8 T NOP */
            }
            break; }
        }

        if (prof) {
            rec->t += t - t0;
            rec->c += wait;
            rec->n++;
        }
    }

    m->ft = t;
    m->pc = pc;
    return hit;
}

/* Accept a maskable interrupt.  The data bus floats at 0xFF, so IM 0 executes
 * RST 38 and IM 2 fetches its vector from I*256 + 255. */
static void interrupt(zx *m)
{
    const int prof = 0, dbg = 1;    /* for the bus cycle macros */
    const uint8_t *const delay = m->delay;
    uint32_t t = m->ft, wait = 0, c0 = 0;
    uint16_t pc0 = m->pc, ret = m->pc + m->halted;

    /* NMOS bug: LD A,I / LD A,R reports IFF2 = 0 if interrupted right after. */
    if (m->ldair_at == (int32_t)t) F &= ~FP;

    m->halted = 0;
    m->iff1 = m->iff2 = 0;
    m->r++;
    t += 7;
    PUSH(ret);
    c0 = 7 + 6;
    if (m->im == 2) {
        uint16_t v = (m->i << 8) | 0xFF;
        uint8_t lo = RD(v);
        uint8_t hi = RD(v + 1);
        m->pc = lo | (hi << 8);
        c0 += 6;
    } else
        m->pc = 0x38;
    WZ = m->pc;
    m->q = 0;
    (void)wait;

    if (m->prof_on) {
        m->int_t += t - m->ft;
        m->int_c += t - m->ft - c0;
        m->int_n++;
    }
    m->ft = t;
}

static __attribute__((noinline)) int exec_fast(zx *m, uint32_t limit, int skip) { return exec(m, limit, skip, 0, 0); }
static __attribute__((noinline)) int exec_dbg(zx *m, uint32_t limit, int skip)  { return exec(m, limit, skip, 0, 1); }
static __attribute__((noinline)) int exec_prof(zx *m, uint32_t limit, int skip) { return exec(m, limit, skip, 1, 0); }
static __attribute__((noinline)) int exec_both(zx *m, uint32_t limit, int skip) { return exec(m, limit, skip, 1, 1); }

/* Run for at least max_t T-states, i.e. up to the first instruction boundary
 * at or after that time.  With use_bp, also stop in front of an instruction
 * that has a breakpoint, except for the very first one executed.
 * Returns 1 for a breakpoint, 0 when the time is up. */
static int run(zx *m, uint64_t max_t, int use_bp)
{
    const uint64_t now0 = abs_t(m, m->ft);
    const uint64_t target = max_t > UINT64_MAX - now0 ? UINT64_MAX : now0 + max_t;
    const int dbg = use_bp || m->watching;
    int (*const fn)(zx *, uint32_t, int) =
        m->prof_on ? (dbg ? exec_both : exec_prof) : (dbg ? exec_dbg : exec_fast);
    int skip = 1;

    for (;;) {
        if (m->ft >= T_FRAME) {
            if (m->view_on) { if (m->view_t != UINT32_MAX) view_draw(m, T_FRAME); m->view_at = 0; m->view_t = m->cell_t[0]; }
            m->ft -= T_FRAME;
            m->frame++;
            m->int_hold = 0;
            m->ei_at -= T_FRAME;    /* harmless if already negative */
            m->ldair_at -= T_FRAME;
            if (m->ei_at < 0) m->ei_at = -1;
            if (m->ldair_at < 0) m->ldair_at = -1;
        }
        uint64_t now = abs_t(m, m->ft);
        if (now >= target) return 0;

        if (m->ft < m->t_int && m->iff1 && !m->int_hold && m->ei_at != (int32_t)m->ft) {
            interrupt(m);
            skip = 0;
            continue;
        }

        /* While /INT is low it has to be sampled after every instruction. */
        uint32_t limit = m->ft < m->t_int ? m->ft + 1 : T_FRAME;
        if (target - now < limit - m->ft) limit = m->ft + (uint32_t)(target - now);

        if (fn(m, limit, skip)) return 1;
        skip = 0;
    }
}

EXPORT void zx_run(zx *m, uint64_t max_t)
{
    run(m, max_t, 0);
}

/* Run until execution reaches one of n breakpoints.  mask[i] has bit p set if
 * pcs[i] should trigger while physical page p is mapped there. */
EXPORT int zx_run_until(zx *m, const uint16_t *pcs, const uint16_t *mask, int n, uint64_t max_t)
{
    for (int k = 0; k < n; k++) m->bp[pcs[k]] |= mask[k];
    int hit = run(m, max_t, 1);
    for (int k = 0; k < n; k++) m->bp[pcs[k]] = 0;
    return hit;
}

/* Report writes to lo <= address < hi landing in a page of page_mask. */
EXPORT void zx_watch(zx *m, uint32_t lo, uint32_t hi, uint16_t page_mask)
{
    memset(m->watch, 0, sizeof m->watch);
    for (uint32_t a = lo; a < hi && a < 65536; a++) m->watch[a] = page_mask;
    m->watching = page_mask && lo < hi;
}

/* -------------------------------------------------------------- lifecycle */

EXPORT uint8_t *zx_mem(zx *m) { return m->mem; }
EXPORT prof_rec *zx_prof(zx *m) { return m->prof; }
EXPORT uint8_t zx_page(const zx *m, int slot) { return m->page[slot & 3]; }
EXPORT const uint8_t *zx_contention(int plus3) { return delays[plus3 != 0]; }
EXPORT uint32_t zx_state_size(void) { return offsetof(zx, rp); }
EXPORT uint8_t zx_floating_bus(const zx *m, uint32_t ft) { return floating_bus(m, ft); }

EXPORT void zx_prof_reset(zx *m)
{
    memset(m->prof, 0, N_PAGES * PAGE * sizeof *m->prof);
    m->int_t = m->int_n = m->int_c = 0;
}

/* Power-on state.  RAM is cleared; ROMs, logs, watches and profile survive. */
EXPORT void zx_reset(zx *m)
{
    m->bc = m->de = m->hl = m->bc_ = m->de_ = m->hl_ = 0;
    m->a = m->f = m->a_ = m->f_ = 0xFF;
    m->ix = m->iy = m->pc = m->memptr = 0;
    m->sp = 0xFFFF;
    m->i = m->r = m->r7 = m->iff1 = m->iff2 = m->im = m->halted = m->q = 0;
    m->ay_sel = 0;
    memset(m->ay, 0, sizeof m->ay);
    memset(m->keys, 0xFF, sizeof m->keys);
    memset(m->mem, 0, 8 * PAGE);
    m->fe = 0x10 | 7;           /* EAR reads high until the first OUT */
    m->ear = 0;
    m->ft = 0;
    m->frame = 0;
    m->ei_at = m->ldair_at = -1;
    m->int_hold = 0;
    m->p1ffd = 0;
    zx_set_7ffd(m, 0);
}

EXPORT zx *zx_new(void)
{
    zx *m = calloc(1, sizeof *m);
    if (!m) return NULL;
    m->prof = calloc(N_PAGES * PAGE, sizeof *m->prof);
    if (!m->prof) { free(m); return NULL; }
    m->ports.max = m->writes.max = 1u << 24;
    zx_model(m, 0);
    zx_reset(m);
    return m;
}

EXPORT void zx_free(zx *m)
{
    if (!m) return;
    free(m->ports.buf);
    free(m->writes.buf);
    free(m->prof);
    free(m);
}
