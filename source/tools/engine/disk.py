"""Disk image of the game for the Spectrum +3: BASIC program with the loader (src/loader.asm, DISK = 1) and the packed memory -> build/hellmoon-plus3.dsk
usage: disk.py        build it
       disk.py test   also start the loader on the cycle-exact core behind the ROMs of the +3, answer its calls of the disk system, compare every byte and play
The disk has two files.  DISK is the program that "Loader" in the menu of a +3 looks for.  HELLMOON.DAT has the packed parts one behind the other, without
a header.  The format is the usual one of the +3: 40 tracks of 9 sectors of 512 bytes on one side, the first track is reserved, blocks of 1 KB."""
import tape
from tape import *
TRACKS, SECTORS, SIZE = 40, 9, 512
ORDER = range(1, 10)                                                      # of the sectors on a track
DATA = 'HELLMOON.DAT'
def program(d, line=10):
    """BASIC program that starts itself -> file with the header that +3DOS wants"""
    h = b'PLUS3DOS\x1A\1\0' + struct.pack('<IBHHHB', len(d) + 128, 0, len(d), line, len(d), 0); h = h.ljust(127, b'\0'); return h + bytes([sum(h) & 255]) + d
def sectors(files):
    """Files {name: contents} -> contents of all sectors"""
    out = bytearray(b'\xE5' * TRACKS * SECTORS * SIZE); reserved = SECTORS * SIZE; block = 2; entries = []
    out[:SIZE] = bytes([0, 0, TRACKS, SECTORS, 2, 1, 3, 2, 0x2A, 0x52]).ljust(SIZE, b'\0')      # what kind of disk this is.  (The sum of this sector must not be 3, or the +3 would start it as a program)
    for name, d in files.items():
        n, _, e = name.partition('.')
        for x, a in enumerate(range(0, len(d), 16384)):
            p = d[a:a + 16384]; k = -(-len(p) // 1024); entries.append(bytes([0]) + n.ljust(8).encode() + e.ljust(3).encode() + bytes([x, 0, 0, -(-len(p) // 128)]) + bytes(range(block, block + k)).ljust(16, b'\0'))
            at = reserved + 1024 * block; out[at:at + len(p)] = p; block += k
    if len(entries) > 64 or reserved + 1024 * block > len(out): stop("the disk is full")
    d = b''.join(entries); out[reserved:reserved + len(d)] = d; return bytes(out)
def dsk(s, order=ORDER):
    """Sectors -> image file as emulators and floppy writers know it"""
    out = b'MV - CPCEMU Disk-File\r\nDisk-Info\r\n'.ljust(0x30, b'\0') + struct.pack('<BBH', TRACKS, 1, 256 + SECTORS * SIZE); out = out.ljust(256, b'\0'); at = lambda t, n: (t * SECTORS + n - 1) * SIZE
    for t in range(TRACKS):
        h = b'Track-Info\r\n'.ljust(16, b'\0') + bytes([t, 0, 0, 0, 2, SECTORS, 0x52, 0xE5]) + b''.join(bytes([t, 0, n, 2, 0, 0, 0, 0]) for n in order)
        out += h.ljust(256, b'\0') + b''.join(s[at(t, n):at(t, n) + SIZE] for n in order)
    return out
def build_disk():
    """-> files of the disk, machine to compare with, symbols of the game"""
    (prog, *data), m, y = build(disk=True); return {'DISK': program(prog), DATA: b''.join(data)}, m, y
# ------------------------------------------------------------ the test
DOS = {0x0106: 'open', 0x0109: 'close', 0x010C: 'abandon', 0x0112: 'read', 0x013F: 'memory', 0x014E: 'messages', 0x019C: 'motor off'}
def ready(files):
    """The ROMs of a +3 get the BASIC program from a tape -> machine when the loader begins, and what is needed to come back to this moment"""
    m = ZX128(); m.run_frames(200); m.set_keys(['enter']); m.run_frames(10); m.set_keys([]); d = files['DISK'][128:]; level = 0; t = m.t
    for b in [b'\0\0' + NAME + struct.pack('<HHH', len(d), 10, len(d)), b'\xFF' + d]:
        b += bytes([parity(b)]); bits = np.unpackbits(np.frombuffer(b, np.uint8))
        for n in [2168] * (8063 if b[0] < 128 else 3223) + [667, 735] + np.repeat(np.where(bits, 1710, 855), 2).tolist() + [CLOCK if b[0] < 128 else 250]: level ^= 1; t += n; m.ear = level; m.run(t - m.t)
    if m.run_until(0x5CD0, CLOCK) is None: stop(f"the loader does not start: {m}")
    s = m._s; return m, ct.string_at(ct.byref(s), type(s).ports.offset), m._mem[:8 * 16384].copy(), m.port7ffd, m.port1ffd
def start(begin, files, y, at=None, faults=()):
    """The loader is on its own.  What it wants from the disk system comes from here: the core has no disk drive.  at: moment of the television frame,
    faults: numbers of the calls that fail.  -> machine at the start of the game, list of the calls, number of error messages"""
    m, regs, mem, p7, p1 = begin; s = m._s; m._mem[:8 * 16384] = mem; m.port7ffd = p7; ct.memmove(ct.byref(s), regs, type(s).ports.offset); m.port1ffd = p1; r = m.regs; rng = np.random.default_rng(1); calls = []; pos = None; waits = 0
    if at is not None: m.frame_t = at
    while True:
        if m.run_until({(10, a) for a in DOS} | {(2, y['TITLE0'])}, 6 * CLOCK) is None:
            if bytes(m.read(0x5AE0, 32)) != b'\x57' * 32 or waits > 9: stop(f"the title does not start: {m}, calls {calls}")
            waits += 1; m.set_keys(['space']); continue                                                      # the message is there: press a key until something happens
        m.set_keys([])
        if r.pc == y['TITLE0']: return m, calls, waits
        what = DOS[r.pc]; fail = len(calls) in faults; calls.append(what); sp = r.sp
        if m.port7ffd & 0x17 != 7 or m.port1ffd & 7 != 4 or not m.regs.iff1 or m.read(0x5B5C, 1)[0] != 7 or m.read(0x5B67, 1)[0] != m.port1ffd: stop(f"{what}: the memory is not as +3DOS wants it: {m}")
        if what == 'open':
            name = bytes(m.read(r.hl, 16)).split(b'\xFF')[0].decode(); fail |= name not in files or r.bc != 1 or r.de != 2; pos = None if fail else 0
        if what == 'read':
            if pos is None or r.bc >> 8 or r.hl < 0x8000 or r.hl + r.de > 0xC000: stop(f"read: wrong call {m}")
            p = files[DATA][pos:pos + r.de]; p = p[:len(p) // 2 if fail else None]; m.write(r.hl, p); pos += len(p); fail |= len(p) < r.de
        if what in ('close', 'abandon'): pos = None
        if what == 'motor off': m.write(0x5B67, bytes([m.port1ffd & ~8])); m.port1ffd &= ~8
        # +3DOS may use 100 bytes of the stack, and its own memory in bank 7
        back = m.read(sp, 2); m.write(sp - 100, rng.bytes(100)); m.bank(7)[0x1B00:0x2600] = np.frombuffer(rng.bytes(0xB00), np.uint8)
        for n in ('af', 'bc', 'de', 'hl', 'ix'): setattr(r, n, int(rng.integers(65536)))
        r.af = r.af & 0xFFFE | (not fail); r.sp = sp + 2; r.pc = back[0] | back[1] << 8
def test_disk(files, ref, y):
    if not ref.plus3: stop("this test needs the environment variable ZXMODEL=plus3")
    begin = ready(files); m, calls, _ = start(begin, files, y); compare(m, ref); n = calls.count('read')
    if m.port1ffd != 4: stop(f"port 1FFD is {m.port1ffd}, not 4 as after loading from the tape")
    print(f"calls of +3DOS: {', '.join(calls)}: all banks, both paging ports, stack pointer and interrupt state are right")
    for at in range(0, 70908, 7001): m, _, _ = start(begin, files, y, at); compare(m, ref)
    print("the same from 11 moments spread over a television frame")
    # The file is not there, then its second part cannot be read, then its last one
    k = calls.index('open'); again = k + 3; faults = {k, k + again + 2, k + again + 2 + 3 + k + n}; m, c, w = start(begin, files, y, faults=faults); compare(m, ref)
    if w != 3 or c.count('open') != 4 or c.count('read') != 0 + 2 + 2 * n: stop(f"errors: {w} messages, calls {c}")
    print(f"three errors of the disk: a message and a key each, and then the game is complete"); a, b = play(m, y), play(ref, y); print(f"pictures in the first 5 seconds of the game: {a}, without the disk {b}")
    if a < 10 or abs(a - b) > 2: stop("the game does not run as it should")
if __name__ == "__main__":
    t0 = time.time(); files, ref, y = build_disk(); path = os.path.abspath(f'{BUILD}/hellmoon-plus3.dsk'); d = dsk(sectors(files)); open(path, 'wb').write(d)
    print(f"{path}: {len(d)} bytes, " + ', '.join(f"{n} {len(f)}" for n, f in files.items()) + f" (built in {time.time() - t0:.0f} s)")
    if sys.argv[1:] == ['test']: test_disk(files, ref, y)
