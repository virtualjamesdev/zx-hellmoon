"""Builds the game Hellmoon -> build/hellmoon.szx
usage: hellmoon.py            build it
       hellmoon.py play KEYS  play a list of keys with the cycle-exact core, e.g. "q:2.5 q+o:1 space:.3 -:1" (seconds), one picture per item"""
from geotest import *
import arsenal, art, content as C, music
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'title'))
VIEW = 24                                                                 # columns of the view: 4..27
# On a +2A or +3 other banks are slow, so there banks 1 and 4 change places, and 3 and 6 (src/model.asm).  These operands name them, in bank 2 and in bank 1; src/exit.asm changes them
NAMES2, NAMES1 = ('BK2', 'BK3', 'BK5', 'BK7', 'BK9', 'BK10', 'BK11', 'SNDBK'), ('L_WLBK1', 'L_WLBK3')
def home(m, n):
    """The bank that holds what a 128K has in bank n"""
    return m.bank(n ^ 5 if m.plus3 and n in (1, 3, 4, 6) else n)
def exchange(m, y):
    """The game for a 128K in the machine m -> for a +2A or +3, as the title leaves it behind"""
    for k in NAMES2: m.bank(2)[y[k] + 1 & 0x3FFF] ^= 5
    for k in NAMES1: m.bank(1)[y[k] + 1 & 0x3FFF] ^= 5
    for a in (1, 3): b = m.bank(a).copy(); m.bank(a)[:] = m.bank(a ^ 5); m.bank(a ^ 5)[:] = b
    for a in (1, 3, 4, 6): m.bank(a)[-1] = 0x50 | a
    m.port7ffd = 0x54
def machine(title=False, start=None):
    """-> sectors, machine with the game at its start address, symbols, parts"""
    v, s, names, tex, ink, pics = scene(True); E = Engine(v, s, tex, ink)
    if start: C.START = start
    P = {k: arsenal.packed(k) for k in arsenal.WEAPONS}; m, y, pool, org = load(v, s, names, ink, E, None, pics, [p for p, _ in P.values()]); adr = max(a + len(d) for a, d in pool.mem.items())
    os.makedirs(BUILD, exist_ok=True); free = C.spare(v, s); face = C.typeface()[0]; big = max(free, key=lambda q: q[1]); more = face + sky.moon(BUILD, big[0] + len(face)); free[free.index(big)] = big[0] + len(more), big[1] - len(more)      # the largest hole in bank 1: typeface, moon
    inc, data = C.level_inc(v, s, adr, (P, y['EXTRA']), big[0]); assert adr + len(data) <= y['SKYC'] and TOPS + len(TOPCODE) == arsenal.BUFFER, f"bank 7: {adr + len(data) - y['SKYC']} bytes too much"; tmp = f'{BUILD}/level.{os.getpid()}.tmp'; open(tmp, 'w').write(inc); os.replace(tmp, BUILD + '/level.inc')     # (several programs may build at the same time)
    b1 = Bank(1); names_, pieces, tune, sizes = music.build([(music.PER_AT + 2 * len(music.PERIODS), C.COS - music.PER_AT - 2 * len(music.PERIODS))] + free); music.include(BUILD, names_); org['music'] = (names_['TUNES'], sizes['bank1'])
    H = {k: a for k, a in y.items() if k.startswith('H_') or k in ('ATTRE', 'MOON0', 'MOON1')} | {'NDOORS': len(C.DOORS)}; code, q = assemble('logic', 'GAMEC', 'logic.asm', H, music.PER_AT); b1.put(q['GAMEC'], code); C.bank1(b1, v, s); b1.put(0xFFFF, [0x51])
    for a, d in pieces + [(big[0], more)]: q_ = b1.m[a & 0x3FFF:(a & 0x3FFF) + len(d)]; assert len(q_) == len(d) and set(q_) <= {0, 255}, hex(a); b1.m[a & 0x3FFF:(a & 0x3FFF) + len(d)] = d
    keys, times = C.demo(); inc = ('DEMOTAB', keys[:32]), ('DEMOKEYS', keys[32:]); tmp = f'{BUILD}/demokeys.{os.getpid()}'; open(tmp, 'w').write(''.join(f'{k}:\n' + ''.join('        db ' + ','.join(map(str, d[i:i + 32])) + '\n' for i in range(0, len(d), 32)) for k, d in inc)); os.replace(tmp, f'{BUILD}/demokeys.inc')
    dc, dq = assemble('demo', 'DEMOC', 'demo.asm', limit=0xF900); org['demo'] = (dq['DEMOC'], len(dc)); org['demo times'] = (dq['DEMOTIME'], len(times)); assert dq['DEMOTIME'] + len(times) <= 0xF180, 'demo too long'
    for a, d in ((dq['DEMOC'], dc), (dq['DEMOTIME'], times)): assert not m.bank(6)[a & 0x3FFF:(a & 0x3FFF) + len(d)].any(), hex(a); m.bank(6)[a & 0x3FFF:(a & 0x3FFF) + len(d)] = np.frombuffer(d, np.uint8)
    m.bank(1)[:] = np.frombuffer(bytes(b1.m), np.uint8); m.bank(7)[adr & 0x3FFF:(adr & 0x3FFF) + len(data)] = np.frombuffer(data, np.uint8); org['logic'] = (q['GAMEC'], len(code)); org['signs'] = (adr, len(data)); y.update({'L_' + k: a for k, a in q.items()})
    assert y['GAPC'] >= arsenal.BUFFER + arsenal.BUFLEN and y['LONGW'] == LONGW; assert all(y[k] >> 8 == y[k] + n - 1 >> 8 for k, n in (('L_FXB', 14), ('L_FXC', 14))), 'music: a table crosses a page'
    hud, ha = art.cells('hud.png'); c, r_, w, h = art.HUD_FIELDS['text']; hud[(r_ - 16) * 8:, c:c + w] = 0; ha[r_ - 16:, c:c + w] = 0x46      # the line for messages
    hud[56:64, 28:32] = np.packbits(C.font.slab(), axis=1)                                                             # the number of the version
    scr = np.zeros(6912, np.uint8); put(scr, 0, 16, hud, ha); put(scr, 0, 0, *art.cells('frame_left.png')); put(scr, 28, 0, *art.cells('frame_right.png')); q = scr[6144:].reshape(24, 32)[:16]; q[:, 16 - VIEW // 2:16 + VIEW // 2] = FLOORC
    for b in (5, 7): m.bank(b)[:6912] = scr
    v0 = 16 - VIEW // 2; m.write(y['VBT'], bytes([192 if v0 <= c < 32 - v0 else 1 for c in range(32)])); m.write(y['VX1'], bytes([8 * v0, 256 - 8 * v0])); m.write(y['TICKS'], bytes(2))
    blank = [sky.columns()[2]] + [0] * 4 + [sky.columns()[2]]; m.write(y['MIDS'], bytes(blank)); m.write(y['MOLD'], bytes(blank)); m.write(y['MJK'], b'\x0a'); m.write(y['MSCR'], w16(big[0] + len(face) + 5 * len(sky.NAMES)))      # the moon: nothing to see yet
    m.regs.pc = y['START']; m.regs.sp = 0xBFBE; m.regs.iff1 = m.regs.iff2 = 0; m.port7ffd = 0x51; m.frame_t = 0; y['TITLE_TUNE'] = tune
    if title: import title as T; T.install(m, y)
    elif m.plus3: exchange(m, y)
    return s, m, y, org
def title_begins(m, y):
    """From power-on to the first frame of the title, which is also the first beat of its song.  Before that the program finds out on which machine it runs"""
    assert m.run_until([y['T_FRAME']], 200 * 70908) is not None
def put(scr, c, r_, bits, attr):
    """Colour picture -> screen memory at cell c, r_"""
    for y_ in range(len(bits)): a = rowadr(y_ + r_ * 8 + 64, c, 0) & 0x3FFF; scr[a:a + bits.shape[1]] = bits[y_]
    for y_ in range(len(attr)): a = 6144 + (r_ + y_) * 32 + c; scr[a:a + attr.shape[1]] = attr[y_]
if __name__ == "__main__":
    play = sys.argv[1:2] == ['play']; s, m, y, org = machine(title=not play); print({k: (hex(a), n, hex(a + n)) for k, (a, n) in org.items()}); m.save_szx(f'{BUILD}/hellmoon.szx')
    if play:
        out = os.environ.get('OUT', BUILD + '/play'); n = 0
        for item in sys.argv[2].split():
            k, t = item.split(':'); m.set_keys([] if k == '-' else k.split('+')); f = int(float(t) * 50); m.log_ports(); m.run_frames(f); shown = [v & 8 for _, _, port, v in m.port_log if not port & 0x8002]; flips = sum(a != b for a, b in zip(shown, shown[1:]))
            P = m.read(y['PX'], 7); px, py = P[0] | P[1] << 8, P[2] | P[3] << 8; L = lambda name, k=0: int(home(m, 1)[(y['L_' + name] & 0x3FFF) + k])
            print(f"{item:14s} x {px / 32:6.2f} y {py / 32:6.2f} dir {P[4]:3d} eye {P[5]:3d} {s[P[6]].name:8s} health {L('HEALTH')} weapon {L('WEAP')} ammo {[L('AMMO', q) for q in range(1, 5)]} skulls {L('SKULLS')} kills {L('KILLS')}  {flips / f * 50.02:.1f} fps"); m.screenshot(f'{out}{n:02d}.png'); n += 1
