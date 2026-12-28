"""Tape image of the game: BASIC program with the loader (src/loader.asm), title picture, packed memory -> build/hellmoon.tap
usage: tape.py        build it
       tape.py test   also load it on the cycle-exact core, from the reset of the machine through the ROM's own routine, compare every byte and play"""
import ctypes as ct, struct
from hellmoon import *
from pack import filtered, pack, pack_in_place
CLOCK = 3546900
TOP = FLATSC                                                              # end of the display list and what belongs to it
PIECES = (0, 0, 64), (1, 0, 64), (3, 0, 32), (3, 32, 32), (4, 0, 32), (4, 32, 32), (6, 0, 64), (7, 0, 64)      # bank, first page, pages: what is loaded to C000h.  (In banks 3 and 4 the packed game waits behind the title)
ERROR = 'TAPE ERROR: REWIND A LITTLE BIT', 'DISK ERROR: PRESS A KEY'         # on the tape, on the disk
NAME = bytes([22, 1, 0, 23, 31, 0]).ljust(10)                              # AT 1,0  TAB 31: the name wipes out what the ROM prints when it has found the program, because that is in the machine's own typeface
# Seconds that the loader may use between two blocks.  There are 2.97 s of pause and leader, and the ROM wants to hear 1.3 s of the leader; the rest is
# for tape decks that run too fast and for emulators and players with a shorter pause
GAP = 1.0
# Memory that may differ from machine(title=True) when the game starts (first address, end): 5 bytes of the free part of the game's stack, just below its
# stack pointer.  The last two instructions of the loader run there, because they clear all other memory that it has used; the first calls of the game
# write over them
excluded = lambda m: [(m.regs.sp - 5, m.regs.sp)]
def stop(text): raise SystemExit("tape.py: " + text)
def image():
    """What has to be in the memory: machine, symbols of the game"""
    _, m, y, _ = machine(title=True); a, e = y['LISTEND'], TOP; r = m.regs
    if r.pc != y['TITLE0'] or r.iff1 or r.iff2 or r.im != 2 or m.port7ffd & 0xB8 != 0x10: stop(f"the loader cannot make this state: {m}")
    if a & 255 or a + 0x200 > 0x8000 or e & 255 or any(m.read(a, e - a)): stop(f"{a:04X}-{e - 1:04X} has to be empty when the game starts, the loader lives there")
    if any(any(m.read(a, e - a)) for a, e in excluded(m)): stop("the game's stack is not empty, the end of the loader needs 5 bytes of it")
    return m, y
# ------------------------------------------------------------ blocks
def columns(scr):
    """Screen -> the order that PICTURE in loader.asm wants: columns from top to bottom, then the attributes.  A quarter shorter than in screen order"""
    return bytes(scr[(r & 0xC0) << 5 | (r & 7) << 8 | (r & 0x38) << 2 | c] for c in range(32) for r in range(192)) + bytes(scr[6144:6912])
def part(port, adr, d, packer=pack):
    kinds, d = filtered(d); return bytes([port, adr >> 8]) + pack(bytes(kinds) + b'\x80') + packer(d)
def join(number, parts): return bytes([number]) + b''.join(parts[:-1]) + bytes([parts[-1][0] | 0x80]) + parts[-1][1:]
def seconds(code, q, parts):
    """How long the loader needs to unpack these parts"""
    m = ZX128(); m.write(0x8000, code); m.write(q['BUFFER'], join(0, parts)[1:]); r = m.regs; r.pc = q['PART']; r.hl = q['BUFFER']; r.sp = q['BUFFER'] - 2
    return m.t / CLOCK if m.run_until(q['LOAD'], 5 * CLOCK) else 5
def divisions(l):
    """All ways to divide a list into groups"""
    if not l: yield []; return
    for d in divisions(l[1:]):
        yield [l[:1]] + d
        for i, g in enumerate(d): yield d[:i] + [l[:1] + g] + d[i + 1:]
def basic(code):
    """0 REM (loader)   10 BORDER 0: PAPER 0: INK 0: CLS : RANDOMIZE USR (PEEK 23635+256*PEEK 23636+5)"""
    num = lambda n: str(n).encode() + bytes([14, 0, 0, n & 255, n >> 8, 0]); line = lambda n, d: struct.pack('>H', n) + struct.pack('<H', len(d) + 1) + d + b'\r'
    return line(0, b'\xEA' + code) + line(10, b'\xE7' + num(0) + b':\xDA' + num(0) + b':\xD9' + num(0) + b':\xFB:\xF9\xC0(\xBE' + num(23635) + b'+' + num(256) + b'*\xBE' + num(23636) + b'+' + num(5) + b')')
def parity(b):
    x = 0
    for v in b: x ^= v
    return x
def build(disk=False):
    """-> blocks of the tape, machine to compare with, symbols of the game.  disk: the same for the disk of a +3, first the BASIC program, then the packed data"""
    m, y = image(); port = m.port7ffd; low, high = (0x5B00, y['LISTEND']), (TOP, 0xC000)
    text = ERROR[disk].center(32); used = ''.join(sorted(set(text + ' ')))
    code, q = assemble('diskloader' if disk else 'loader', 0x8000, 'loader.asm', dict(DISK=int(disk), NFACE=len(used), NBLOCKS=len(PIECES) + 2, START=m.regs.pc, GAMESP=m.regs.sp, GAMEI=m.regs.i, SCRATCH=y['LISTEND'], SCREND=TOP))
    if q['BUFFER'] > TOP or q['TABLE'] >> 8 != q['LOADEND'] - 1 >> 8: stop(f"the loader does not fit: {len(code)} bytes, table at {q['TABLE']:04X}")
    parts = {(b, a, n): [part(0x50 | b, 0xC000 + 256 * a, m.bank(b)[256 * a:256 * (a + n)].tobytes())] for b, a, n in PIECES}
    # The last block has all the time in the world.  At its end is the memory that the ROM needs for loading, and then the memory that the block itself is in
    parts['end'] = [part(port, low[0], bytes(m.read(low[0], low[1] - low[0]))), part(port, high[0], bytes(m.read(high[0], high[1] - high[0])), pack_in_place)]
    space = 0xC000 - q['BUFFER']; size = lambda g: 1 + sum(len(p) for b in g for p in parts[b]); time_ = {b: seconds(code, q, parts[b]) for b in PIECES}
    # Unpacking may write one byte too much, so the first half of a bank has to be there before its second half
    arranged = lambda d: sorted(d, key=lambda g: (g[-1] == 'end', max([p[1] for p in g if p != 'end'], default=0)))
    halves = lambda d, o: all(o.index(p) < o.index(q) for p in o for q in o if p[0] == q[0] and p[1] < q[1])
    fits = [d for d in divisions([*PIECES, 'end']) if all(size(g) <= space and (g[-1] == 'end' or disk or sum(time_[b] for b in g) <= GAP) for g in d) and halves(d, [p for g in arranged(d) for p in g if p != 'end'])
            and (not disk or any((7, 0, 64) in g and g[-1] == 'end' for g in d))]                       # (+3DOS needs bank 7 as long as there is something to read)
    if not fits: stop(f"this cannot be loaded: a block may have {space} bytes and take {GAP} s to unpack (the last one: as long as it likes); there are {[(b, size([b]), round(time_.get(b, 0), 2)) for b in parts]}")
    groups = arranged(min(fits, key=lambda d: (len(d), max(map(size, d)))))
    title = bytes([0x50, 0xC0]) + pack(b'\x10\x80') + pack(columns(m.bank(5))); data = []; code = bytearray(code); t = q['TABLE'] - 0x8000; a = q['TEXT'] - 0x8000; code[a:a + 32] = bytes(map(used.index, text)); a = q['FACE'] - 0x8000; code[a:a + 8 * len(used)] = b''.join(map(C.font.glyph, used))
    for i, g in enumerate([[title]] + [[p for b in g for p in parts[b]] for g in groups]): d = join(q['TABLE'] + 2 * i & 255, g); data.append(d); code[t + 2 * i:t + 2 * i + 2] = struct.pack('<H', len(d))
    prog = basic(bytes(code)); names = ', '.join(f"{'+'.join('5+2' if b == 'end' else str(b[0]) + ('' if b[2] == 64 else ' (half)') for b in g)} ({len(d)})" for g, d in zip(groups, data[1:]))
    if disk: print(f"blocks: BASIC and loader ({len(prog)} bytes), title ({len(data[0])}), bank {names}"); return [prog] + data, m, y
    blocks = [b'\0' + bytes([0]) + NAME + struct.pack('<HHH', len(prog), 10, len(prog))] + [b'\xFF' + d for d in [prog] + data]
    print(f"blocks: header, BASIC and loader ({len(prog)} bytes), title ({len(data[0])}), bank {names}")
    return [b + bytes([parity(b)]) for b in blocks], m, y
def tape_time(blocks):
    """Seconds at normal speed, with a pause of a second between the blocks"""
    t = -CLOCK
    for b in blocks: ones = sum(v.bit_count() for v in b); t += (8063 if b[0] < 128 else 3223) * 2168 + 667 + 735 + 1710 * (8 * len(b) + ones) + CLOCK
    return t / CLOCK
def write(blocks, path): open(path, 'wb').write(b''.join(struct.pack('<H', len(b)) + b for b in blocks))
def read(path):
    d = open(path, 'rb').read(); out = []
    while d: n = d[0] | d[1] << 8; out.append(d[2:2 + n]); d = d[2 + n:]
    return out
# ------------------------------------------------------------ the test
def listen(tape, ref, y, pause=1, speed=1):
    """Reset, ENTER ("Tape Loader" in the menu), and then the tape as the machine hears it, without a stop: all loading is done by the ROM.  None on the
    tape: somebody holds SPACE for half a second.  -> machine at the start of the game, seconds since the tape was started, what was on the screen at the
    end of the pause after each block (after the last one: at the start of the game): T title, E error message, - something else"""
    m = ZX128(); m.run_frames(200); m.set_keys(['enter']); m.run_frames(10); m.set_keys([]); t0 = t = m.t; level = 0; seen = ''; title = ref.read(0x4000, 6912)
    def signal(n):
        nonlocal t, level
        level ^= 1; t += n; m.ear = level; m.run(t - m.t)
    for i, b in enumerate(tape):
        if b:
            bits = np.unpackbits(np.frombuffer(b, np.uint8)); n = np.concatenate([[2168] * (8063 if b[0] < 128 else 3223) + [667, 735], np.repeat(np.where(bits, 1710, 855), 2)])
            for n in (n / speed).astype(int).tolist(): signal(n)
            signal(int(pause * CLOCK) if i < len(tape) - 1 else 250)
        else: m.set_keys(['space']); t += CLOCK // 2; m.run(t - m.t); m.set_keys([])
        if i == len(tape) - 1 and not m.run_until(ref.regs.pc, 10 * CLOCK): stop(f"the title does not start, the screen was {seen}: {m}")
        seen += 'E' if bytes(m.read(0x5AE0, 32)) == b'\x57' * 32 else 'T' if m.read(0x4000, 6912) == title else '-'
    return m, (m.t - t0) / CLOCK, seen
def phases(tape, step=499):
    """The first part of the loader runs while BASIC's interrupts are on.  Does it work from every moment of a television frame?  -> number of moments"""
    m = ZX128(); m.run_frames(200); m.set_keys(['enter']); m.run_frames(10); m.set_keys([]); rom = 11 if m.plus3 else 9; level = 0; t = m.t
    for i, b in enumerate(tape[:2]):
        bits = np.unpackbits(np.frombuffer(b, np.uint8))
        for n in [2168] * 3223 + [667, 735] + np.repeat(np.where(bits, 1710, 855), 2).tolist() + [CLOCK if i == 0 else 250]: level ^= 1; t += n; m.ear = level; m.run(t - m.t)
    if m.run_until(0x5CD0, CLOCK) is None: stop(f"the loader does not start: {m}")
    s = m._s; regs = ct.string_at(ct.byref(s), type(s).ports.offset); mem = m._mem[:8 * 16384].copy(); port = m.port7ffd; n = 0
    for at in range(0, 70908, step):
        m._mem[:8 * 16384] = mem; m.port7ffd = port; ct.memmove(ct.byref(s), regs, type(s).ports.offset); m.port1ffd = 4 * m.plus3; m.frame_t = at; n += 1
        if m.run_until({(rom, 0x0556)}, CLOCK) is None or m.regs.sp >> 8 != 0x82 or m.regs.iff1: stop(f"the loader crashes when it starts {at} T after an interrupt: {m}")
    return n
def compare(m, ref):
    bad = []; state = lambda m: {n: getattr(m.regs, n) for n in ('pc', 'sp', 'i', 'im', 'iff1', 'iff2')} | {'port 7FFD': m.port7ffd}
    for b in range(8):
        d = np.flatnonzero(m.bank(b) != ref.bank(b)) + {5: 0x4000, 2: 0x8000}.get(b, 0xC000)
        d = [i for i in d if b != 2 or not any(a <= i < e for a, e in excluded(ref))]
        if d: bad.append(f"bank {b}: {len(d)} wrong bytes, {d[0]:04X} to {d[-1]:04X}")
    if state(m) != state(ref): bad.append(f"state {state(m)}, not {state(ref)}")
    if bad: stop('; '.join(bad))
def play(m, y):
    """Press a key at the title -> number of pictures that the game shows in its first 5 seconds"""
    m.run_frames(100); m.set_keys(['space']); m.run_frames(10); m.set_keys([])      # (a +2A or +3 needs 40 frames before the title begins)
    if not m.run_until(y['START'], 10 * CLOCK): stop(f"the game does not start: {m}")
    m.log_ports(); m.run_frames(250)
    s = [v & 8 for _, _, port, v in m.port_log if not port & 0x8002]; return sum(a != b for a, b in zip(s, s[1:]))
def test(blocks, ref, y):
    def check(what, tape, screen, **how):
        m, s, seen = listen(tape, ref, y, **how); compare(m, ref)
        if seen != screen: stop(f"{what}: on the screen was {seen}, not {screen}")
        print(f"{what}: all banks, port 7FFD, stack pointer and interrupt state are right, the title starts {s:.1f} s after the tape"); return m
    print(f"the loader starts from {phases(blocks)} moments spread over a television frame")
    n = len(blocks) - 2; m = check("tape loaded by the ROM", blocks, '--' + 'T' * n)
    check("5 % too fast, pauses of half a second", blocks, '--' + 'T' * n, pause=0.5, speed=1.05)
    # Everything that can go wrong with a block: the signal ends, SPACE, no start (and then the rest of the block), wound back too far, wound back too far
    # and the wrong block has the right length, one wrong bit.  Then it comes once more as it should be
    trouble = lambda b, last: [b[:200], None, b'\xFE' + b[1:], last, b[:1] + bytes([b[1] ^ 2]) + b[2:-1] + bytes([b[-1] ^ 2]), b[:99] + bytes([b[99] ^ 4]) + b[100:], b]
    check("six errors in every block", blocks[:2] + [x for i in range(2, n + 2) for x in trouble(blocks[i], blocks[i - 1])], '--' + 'EEEEEET' * n)
    a, b = play(m, y), play(ref, y); print(f"pictures in the first 5 seconds of the game: {a}, without the tape {b}")
    if a < 10 or abs(a - b) > 2: stop("the game does not run as it should")
if __name__ == "__main__":
    t0 = time.time(); blocks, ref, y = build(); path = os.path.abspath(f'{BUILD}/hellmoon.tap'); write(blocks, path); s, s1 = tape_time(blocks), tape_time(blocks[:3])
    print(f"{path}: {os.path.getsize(path)} bytes, {int(s) // 60}:{int(s) % 60:02d} at normal tape speed, title after {s1:.0f} s (built in {time.time() - t0:.0f} s)")
    if sys.argv[1:] == ['test']: test(read(path), ref, y)
