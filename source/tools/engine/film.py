"""Films the self-running demonstration in the Fuse emulator (100 % speed) and counts the pictures per second in the film.  The environment variable
ZXMODEL chooses the machine: 128 (default), plus2, plus2a, plus3.
Needs fuse-sdl, xvfb-run and fmfconv (packages fuse-emulator-sdl, xvfb, fuse-emulator-utils) and ffmpeg.
usage: film.py shoot [SECONDS]    -> build/demo.fmf  (in real time: 49 s of title, then the demonstration)
       film.py count              pictures per second in the film, and the same by the cycle-exact core
       film.py video OUT.mp4      -> a video with sound, double size
       film.py gif OUT.gif START SECONDS       film.py still OUT.png START"""
import signal
from demo import *
import zxprof
MODEL, FUSE = zxprof.MODEL, zxprof.MODELS[zxprof.MODEL][4]; NAME = '' if MODEL == '128' else '_' + MODEL
FMF = f'{BUILD}/demo{NAME}.fmf'; SNAP = f'{BUILD}/hellmoon{NAME}.szx'; W_, H_ = 320, 240
def shoot(secs):
    import shutil
    env = dict(os.environ, SDL_AUDIODRIVER='dummy')
    if os.path.exists(FMF): os.remove(FMF)
    p = subprocess.Popen(['xvfb-run', '-a', '-s', '-screen 0 1024x768x24', 'fuse-sdl', '--machine', FUSE, '--speed', '100', '--rate', '1', '--no-confirm-actions', '--movie-compr', 'Lossless', '--movie-start', FMF, '--snapshot', SNAP], env=env, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    t = time.time(); time.sleep(secs); q = subprocess.run(['pgrep', '-g', str(os.getpgid(p.pid)), '-f', 'fuse-sdl --machine'], capture_output=True, text=True).stdout.split()
    for k in q:
        if 'xvfb' not in open(f'/proc/{k}/cmdline').read(): os.kill(int(k), signal.SIGTERM)
    p.wait(20); print(f"{time.time() - t:.0f} s of real time, {os.path.getsize(FMF)} bytes")
def frames():
    """All television frames of the film as arrays (brightness, two colour channels)"""
    p = subprocess.Popen(['fmfconv', '-Y', '--yuv-format', '444', '-f', 'raw', '-i', FMF, '-o', '/dev/stdout', '-y'], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL); head = p.stdout.readline().decode(); w, h = (int(re.search(k + r'(\d+)', head)[1]) for k in ('W', 'H'))
    while p.stdout.readline():
        d = p.stdout.read(w * h * 3)
        if len(d) < w * h * 3: break
        yield np.frombuffer(d, np.uint8).reshape(3, h, w)
def changes():
    """Television frames in which another picture of the view appears"""
    last, out, n = None, [], 0
    for n, f in enumerate(frames()):
        k = f.shape[2] // 320; v = f[:, 24 * k:(24 + 128) * k, (32 + 32) * k:(32 + 32 + 192) * k]
        if last is not None and not np.array_equal(v, last): out.append(n)
        last = v
    return out, n + 1
def flips(n):
    """Television frames in which the game switches to the other screen, by the cycle-exact core"""
    s, m, y, org = machine(title=True); m.run_until(y['START'], 60 * 3546900); m.log_ports(); out, last = [], 0
    for i in range(m.frame, n):
        m.run_frames(1)
        for t, pc, port, v in m.port_log:
            if not port & 0x8002 and v & 8 != last: last = v & 8; out.append(i)
        m.log_ports()
    return out
def compare(c, n):
    """Do the pictures in the film change exactly when the core switches the screens?"""
    f = flips(n + 3); f = f[:len(open(C.DEMO, 'rb').read())]; S = set(f); c = [x for x in c if f[0] - 4 < x < f[-1] - 4]          # (only the demonstration: not the title before it, nor the new game after it)
    d = max(range(-3, 4), key=lambda q: sum(x - q in S for x in c)); wrong = [x for x in c if x - d not in S]; a, b = f[0], c[-1] - d; k = [x for x in f if x <= b]
    print(f"{len(c)} changes in the film, {len(k)} pictures by the core ({len(k) - len(c) + len(wrong)} of them look like the one before); {len(wrong)} changes at other times {wrong[:5]}")
    g = np.array(k); print(f"pictures per second: {50.0208 * (len(k) - 1) / (g[-1] - g[0]):.1f} on average, {min(np.searchsorted(g, x + 50) - np.searchsorted(g, x) for x in range(g[0], g[-1] - 50))} in the slowest second")
def video(out, start=0.0, secs=None):
    """The film as a video in double size with sound; start, secs: only this part"""
    wav = f'{BUILD}/demo{NAME}.wav'; subprocess.run(['fmfconv', '-w', '-i', FMF, '-o', wav, '-y'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    p = subprocess.Popen(['fmfconv', '-Y', '--yuv-format', '444', '-f', 'raw', '-i', FMF, '-o', '/dev/stdout', '-y'], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL); part = ['-ss', str(start)] + (['-t', str(secs)] if secs else [])
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'yuv4mpegpipe', '-i', '-'] + (['-i', wav] if os.path.exists(wav) else []) + part + ['-vf', 'scale=iw*2:ih*2:flags=neighbor', '-c:v', 'libx264', '-crf', '20', '-preset', 'fast', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '96k', '-movflags', '+faststart', out], stdin=p.stdout, check=True); p.wait()
    print(out, os.path.getsize(out), 'bytes')
def pictures(start, secs):
    """The screen without its border as colour numbers, for every television frame of a part of the film"""
    rgb = [(i >> 1 & 1, i >> 2 & 1, i & 1) for i in range(8)]; pal = [tuple(v * q for q in c) for v in (192, 255) for c in rgb]; P = np.array(pal, float)     # number = colour + 8 * bright, as on the Spectrum
    lum = P @ [.299, .587, .114]; yuv = np.stack([lum, (P[:, 2] - lum) * .564 + 128, (P[:, 0] - lum) * .713 + 128], 1)
    for n, f in enumerate(frames()):
        if n < start * 50.02: continue
        if n >= (start + secs) * 50.02: return
        k = f.shape[2] // 320; g = f[:, 24 * k:216 * k:k, 32 * k:288 * k:k].reshape(3, -1).T; u, inv = np.unique(g, axis=0, return_inverse=True)
        yield pal, np.array([((yuv - c) ** 2).sum(1).argmin() for c in u.astype(float)], np.uint8)[inv.reshape(-1)].reshape(192, 256)
def gif(out, start, secs, scale=2):
    """An animated GIF.  Every picture stands exactly as long as on the machine: 1, 2 or 3 television frames of 0.02 s"""
    from PIL import Image
    ims, dur, last = [], [], None
    for pal, q in pictures(start, secs):
        if last is not None and np.array_equal(q, last): dur[-1] += 20; continue
        im = Image.fromarray(np.kron(q, np.ones((scale, scale), np.uint8)), 'P'); im.putpalette(sum(pal, ())); ims.append(im); dur.append(20); last = q
    ims[0].save(out, save_all=True, append_images=ims[1:], duration=dur, loop=0, optimize=False, disposal=1); print(out, len(ims), 'pictures', sum(dur) / 1000, 's', os.path.getsize(out), 'bytes')
def still(out, start):
    from PIL import Image
    pal, q = next(pictures(start, 1)); im = Image.fromarray(np.kron(q, np.ones((2, 2), np.uint8)), 'P'); im.putpalette(sum(pal, ())); im.save(out)
if __name__ == "__main__":
    if sys.argv[1] == 'shoot': machine(title=True)[1].save_szx(SNAP); shoot(float(sys.argv[2]) if len(sys.argv) > 2 else 64)
    if sys.argv[1] == 'count':
        c, n = changes(); print(f"film: {n} television frames, {len(c)} changes of the view, the first ones at {c[:6]}"); np.save(f'{BUILD}/film_changes{NAME}.npy', np.array(c)); compare(c, n)
    if sys.argv[1] == 'video': video(sys.argv[2], *map(float, sys.argv[3:5]))
    if sys.argv[1] == 'gif': gif(sys.argv[2], float(sys.argv[3]), float(sys.argv[4]))
    if sys.argv[1] == 'still': still(sys.argv[2], float(sys.argv[3]))
