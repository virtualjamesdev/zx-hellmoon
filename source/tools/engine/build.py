"""Build the program that flies along the test path -> build/path.szx
usage: build.py [run]     run: also measure it with the cycle-exact core"""
from geotest import *
def track(s):
    eye = Eye(False); return [(x, yy, a, eye(s[max(sec, 0)]), max(sec, 0)) for x, yy, a, sec in poses(s, ['path'])]
if __name__ == "__main__":
    s, E, m, y, org = setup(poses_=track); print({k: (hex(a), n, hex(a + n)) for k, (a, n) in org.items()})
    for b in (5, 7): M = m.bank(b); M[0x1A00:0x1B00] = 0x47; M[0x1000:0x1800] = 0; M[0x1800:0x1B00].reshape(24, 32)[:16, [0, 1, 30, 31]] = 0
    for b in (0, 1): m.write(y['WPAGE'] * 256 + 256 * b, b'\x80' * 128)
    m.regs.pc = y['START']; m.regs.sp = 0xBFBE; m.regs.iff1 = m.regs.iff2 = 0; m.port7ffd = 0x51; m.frame_t = 0; m.save_szx(f'{BUILD}/path.szx'); print("written", f'{BUILD}/path.szx')
    if 'run' in sys.argv:
        m.run_frames(50); m.log_ports(); m.run_frames(1500); shown = [v & 8 for t, pc, port, v in m.port_log if not port & 0x8002]; flips = sum(a != b for a, b in zip(shown, shown[1:]))
        print(f"{flips} pictures in 1500 television frames: {flips / 1500 * 50.02:.2f} fps, loops {m.peek16(y['LOOPS'])}"); m.screenshot(sys.argv[2] if len(sys.argv) > 2 else f'{BUILD}/path.png')
