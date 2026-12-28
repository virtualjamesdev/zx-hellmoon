"""Tests of the title on the cycle-exact core.
check.py         every picture of the whole title has to begin at the same moment (the television beam does not wait), and everything has to be done before the
                 next interrupt; then the demonstration has to begin.  And after a key the game has to start in exactly the state that it has without the title.
                 A machine without slow memory gets the simple title.  The environment variable ZXMODEL chooses the machine: 128 (default), plus2, plus2a, plus3"""
from title import *
import hellmoon, zxprof
def times(m, q, n=2304):
    a, b = [], []; m.run_until(q['FRAME'], 100 * 70908)
    for i in range(n):
        f = m.frame; assert m.run_until(BEAM, 80000), i; a.append(m.frame_t + (m.frame - f) * 70908)
        if i < n - 1: assert m.run_until(q['VWAIT'], 80000), i; b.append(m.frame_t + (m.frame - f) * 70908); assert m.run_until(q['FRAME'], 80000), i; assert m.frame == f + 1, f'frame {i} takes too long'
    return np.array(a), np.array(b)
def same(m, g, y, demo):
    """The game after the title and the game without it: the same memory?"""
    bad = []; free = [(2, y['DEMOF'] & 0x3FFF, 1), (2, g.regs.sp - 5 & 0x3FFF, 5)]
    for k in range(8):
        d = np.flatnonzero(m.bank(k) != g.bank(k)); d = [i for i in d if not any(k == b and a <= i < a + n for b, a, n in free)]
        if k == (4 if m.plus3 else 1): d = [i for i in d if not y['L_MUSIC'] <= 0xC000 + i < 0xDB00]           # variables of the music
        if d: bad.append(f'bank {k}: {len(d)} bytes, {d[0] + 0xC000:04X} to {d[-1] + 0xC000:04X}')
    r, s = m.regs, g.regs; k = [(n, getattr(r, n), getattr(s, n)) for n in ('pc', 'sp', 'i', 'im', 'iff1') if getattr(r, n) != getattr(s, n)] + ([('port', m.port7ffd, g.port7ffd)] if m.port7ffd != g.port7ffd else [])
    assert not bad and not k and m.read(y['DEMOF'], 1)[0] == demo, (bad, k, m.read(y['DEMOF'], 1)[0])
if __name__ == "__main__":
    s, g, y, org = hellmoon.machine(); s, m, y, org = hellmoon.machine(title=True); q = {k[2:]: a for k, a in y.items() if k[:2] == 'T_'}; start = y['START']
    a, b = times(m, q); r = np.arange(len(b)) % 6; print(f'{len(a)} pictures, their first line begins at {a.min()} to {a.max()}; all done, by frame in the row, at', [int(b[r == k].max()) for k in range(6)], 'of 70908')
    assert a.max() - a.min() < 60; f = m.frame; assert m.run_until(start, 300 * 70908), 'the demonstration does not begin'; print(f'demonstration after {(m.frame - f) / 50:.1f} s more'); same(m, g, y, 1)
    for wait, key in ((60, 'space'), (777, 'enter'), (1500, 'q')):
        s, m, y, org = hellmoon.machine(title=True); m.set_keys([key]); m.run_frames(wait); assert m.regs.pc < 0xC000 and m.read(q['RELEASED'], 1)[0] == 0; m.set_keys([]); m.run_frames(3); f = m.frame; m.set_keys([key]); assert m.run_until(start, 300 * 70908), key; same(m, g, y, 0); print(f'{key} after {wait} frames: the game starts {(m.frame - f) / 50:.1f} s later, in the same state')
    if not m.plus3:                                                      # a clone or a simple emulator: no memory is slow
        d = zxprof._view(zxprof._lib.zx_contention(0), np.uint8, 70908); old = d.copy(); d[:] = 0; s, m, y, org = hellmoon.machine(title=True); assert m.run_until({q['TB2'], q['PLAIN']}, 100 * 70908) == q['PLAIN'], 'the great title cannot work there'
        m.run_frames(200); m.set_keys(['space']); assert m.run_until(start, 300 * 70908), 'the game does not start'; same(m, g, y, 0); d[:] = old; print('without slow memory: the simple title, then the game in the same state')
