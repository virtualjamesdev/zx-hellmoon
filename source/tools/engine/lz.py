"""Packs small blocks of data; WLCODE in src/arsenal.asm unpacks them.
Stream: numbers as pairs of bits (1, next bit) ... 0, the leading one is not stored; distances and plain bytes stand between the bytes of bits.
  number n (1 to 255): n plain bytes; then a bit: 0 = number: copy again with the last distance, 1 = [256 - distance, 0 = the end] number + 1: copy;
  after a copy a bit: 0 = plain bytes follow, 1 = copy with a new distance.  The first distance is 1."""
import hashlib, os, pickle
gamma = lambda n: 2 * n.bit_length() - 1
def parse(d):
    """Cheapest way to write d -> list of (kind, length, distance)"""
    n = len(d); INF = 1 << 30; best = [dict() for _ in range(n + 1)]                    # best[i][after a copy?, last distance] = (bits, came from, step)
    same = [[0] * 256 for _ in range(n + 1)]                                            # how many bytes from i on are the same as those o bytes before?
    for i in range(n - 1, 0, -1):
        for o in range(1, min(i, 255) + 1):
            if d[i] == d[i - o]: same[i][o] = same[i + 1][o] + 1
    some = lambda m: range(1, m + 1) if m <= 20 else [*range(1, 17), *(k for k in (24, 32, 48, 64, 96, 128, 192, 256) if k < m), m]       # lengths worth trying
    best[0][True, 1] = (-1, None, None)                                                 # (the first run of plain bytes has no bit in front of it)
    def put(i, key, bits, src, step):
        if bits < best[i].get(key, (INF,))[0]: best[i][key] = (bits, src, step)
    for i in range(n):
        if not best[i]: continue
        low = min(v[0] for v in best[i].values()); best[i] = {k: v for k, v in best[i].items() if v[0] <= low + 11}
        for (copied, o), (bits, _, _) in list(best[i].items()):
            if copied:
                for k in range(1, min(n - i, 255) + 1): put(i + k, (False, o), bits + 1 + gamma(k) + 8 * k, (i, (copied, o)), ('plain', k, 0))
            else:
                for k in some(min(same[i][o], 255)): put(i + k, (True, o), bits + 1 + gamma(k), (i, (copied, o)), ('again', k, o))
        if i:
            key = min(best[i], key=lambda q: best[i][q][0]); bits = best[i][key][0]
            for o in range(1, min(i, 255) + 1):
                if same[i][o] > 1:
                    for k in some(min(same[i][o], 256)):
                        if k > 1: put(i + k, (True, o), bits + 9 + gamma(k - 1), (i, key), ('copy', k, o))
    i, key = n, min(best[n], key=lambda q: best[n][q][0]); out = []
    while i or best[i][key][1]: _, src, step = best[i][key]; out.append(step); i, key = src
    return out[::-1]
def pack(d):
    d = bytes(d); name = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../build/lz-' + hashlib.sha1(d).hexdigest()[:16])
    if os.path.exists(name): return open(name, 'rb').read()
    out = bytearray(); bitpos = [0, 0]                                                    # where the current byte of bits stands, bits in it
    def bit(b):
        if not bitpos[1]: bitpos[0] = len(out); out.append(0); bitpos[1] = 8
        bitpos[1] -= 1; out[bitpos[0]] |= b << bitpos[1]
    def num(n):
        for k in range(n.bit_length() - 2, -1, -1): bit(1); bit(n >> k & 1)
        bit(0)
    i = 0; first = True
    for kind, k, o in parse(d):
        if kind == 'plain':
            if not first: bit(0)
            num(k); out += d[i:i + k]
        elif kind == 'again': bit(0); num(k)
        else: bit(1); out.append(256 - o); num(k - 1)
        i += k; first = False
    bit(1); out.append(0); assert i == len(d) and unpack(out) == d
    os.makedirs(os.path.dirname(name), exist_ok=True); open(name + f'.{os.getpid()}', 'wb').write(out); os.replace(name + f'.{os.getpid()}', name); return bytes(out)
def unpack(p):
    out = bytearray(); pos = 0; a = [0, 0]
    def bit():
        nonlocal pos
        if not a[1]: a[0], a[1] = p[pos], 8; pos += 1
        a[1] -= 1; return a[0] >> a[1] & 1
    def num():
        n = 1
        while bit(): n = 2 * n | bit()
        return n
    o = 1; plain = True
    while True:
        if plain:
            k = num(); out += p[pos:pos + k]; pos += k
            if not bit(): k = num(); [out.append(out[-o]) for _ in range(k)]; plain = not bit(); 
            else: plain = False
            if plain: continue
        q = p[pos]; pos += 1
        if not q: return bytes(out)
        o = 256 - q; k = num() + 1; [out.append(out[-o]) for _ in range(k)]; plain = not bit()
if __name__ == "__main__":
    import random, time
    R = random.Random(1); t = time.time()
    for n in (1, 2, 5, 60, 250):
        for kind in range(4):
            d = [bytes(n), bytes(R.randrange(256) for _ in range(n)), bytes(R.choice((0, 255, 15)) for _ in range(n)), bytes(i % 9 * 7 & 255 for i in range(n))][kind]; print(n, kind, len(pack(d)), end='; ')
    print(f'{time.time() - t:.1f} s')
