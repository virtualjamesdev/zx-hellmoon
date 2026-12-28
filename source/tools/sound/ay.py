"""Sound of the AY chip from the port writes of the emulated machine -> samples, WAV files, pictures of the spectrum"""
import ctypes, os, subprocess, wave
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); BUILD = os.path.join(HERE, '../../build'); CPU = 3546900
def _lib():
    so, c = os.path.join(BUILD, 'ay.so'), os.path.join(HERE, 'ay.c'); os.makedirs(BUILD, exist_ok=True)
    if not os.path.exists(so) or os.path.getmtime(so) < os.path.getmtime(c): tmp = f'{so}.{os.getpid()}'; subprocess.run(['gcc', '-O2', '-shared', '-fPIC', '-o', tmp, c], check=True); os.replace(tmp, so)
    L = ctypes.CDLL(so); p = ctypes.c_void_p; L.ay_render.restype = ctypes.c_long; L.ay_render.argtypes = [p, p, p, ctypes.c_long, ctypes.c_int64, ctypes.c_int64, ctypes.c_double, p, ctypes.c_long]; return L
def writes(log):
    """[(t, pc, port, value)] -> [(t, register, value)]"""
    out, r = [], 0
    for t, _, port, v in log:
        if port & 0xC002 == 0xC000: r = v & 15
        elif port & 0xC002 == 0x8000: out.append((t, r, v))
    return out
def render(ev, t0, t1, rate=44100, over=4):
    """-> samples x 3 channels, 0..1.  Rendered 4 times faster and then filtered, so that high tones do not fold back"""
    t = np.array([e[0] for e in ev], np.int64); r = np.array([e[1] for e in ev], np.uint8); v = np.array([e[2] for e in ev], np.uint8); n = int((t1 - t0) / CPU * rate * over) + 16; out = np.zeros((n, 3), np.float32)
    k = _lib().ay_render(t.ctypes, r.ctypes, v.ctypes, len(t), t0, t1, float(rate * over), out.ctypes, n); out = out[:k]; m = np.arange(-24, 25); h = np.sinc(m / over * .92) * np.blackman(51)[1:-1]; h /= h.sum()
    return np.stack([np.convolve(out[:, c], h, 'same')[::over] for c in range(3)], 1)
def mix(ch, weights=((1, 1, 1),)):
    """channels -> one or two mixed channels without the constant part, -1..1"""
    out = []
    for w in weights:
        x = ch @ np.array(w, np.float32) / 3; y = np.empty_like(x); a = .9985; p = q = 0.
        # one-pole high pass, in blocks: y[i] = a * (y[i-1] + x[i] - x[i-1])
        d = np.diff(x, prepend=x[:1]); k = 256; pw = a ** np.arange(1, k + 1); M = np.array([[a ** (i - j + 1) if j <= i else 0 for j in range(k)] for i in range(k)], np.float64); n = len(x); pad = np.zeros(-n % k); D = np.concatenate([d, pad]).reshape(-1, k); Y = D @ M.T; last = 0.
        for i in range(len(Y)): Y[i] += last * pw; last = Y[i, -1]
        out.append(Y.reshape(-1)[:n])
    return np.stack(out, 1)
def save(path, x, rate=44100, gain=1.6):
    s = (np.clip(x * gain, -1, 1) * 32767).astype('<i2')
    with wave.open(path, 'wb') as f: f.setnchannels(s.shape[1]); f.setsampwidth(2); f.setframerate(rate); f.writeframes(s.tobytes())
if __name__ == "__main__":                                                # check: A = 440 Hz has a period of 252, the loudest frequency has to be there
    x = mix(render([(0, 7, 0x3E), (0, 0, 252), (0, 1, 0), (0, 8, 15)], 0, CPU)); f = np.abs(np.fft.rfft(x[:, 0])); print('440 Hz ->', np.argmax(f) * 44100 / len(x))
    x = mix(render([(0, 7, 0x3F), (0, 8, 16), (0, 11, 94), (0, 12, 0), (0, 13, 8)], 0, CPU)); f = np.abs(np.fft.rfft(x[:, 0])); print('envelope 94 ->', np.argmax(f) * 44100 / len(x), 'should be', CPU / 2 / 256 / 94)
