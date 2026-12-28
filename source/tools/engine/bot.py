"""Plays Hellmoon with the cycle-exact core: walks the whole level, fights with all weapons, finds the skull key and leaves through the gate.
It presses keys like a player and only looks at the machine's memory.  Every picture is measured, so this is also the speed test of the real game.
It steers like a person: it looks ahead along a smooth route, begins to turn only when it is clearly off, does a turn in one go, and after a turn to one side
it does not press the key for the other side for half a second.  steering() counts what comes out.
usage: bot.py [SECONDS] [prof] [shots]     prof: time by routine, shots: a picture every two seconds -> build/bot_NN.png
env: SEED, OUT, ROOM (profile only what is drawn while the player is in this room)"""
import collections, math, random, re
from hellmoon import *
BLADE, PISTOL, SHOTGUN, RIPPER, MORTAR, SOUL = range(6); KEY = 6
# the route: points of a curve.  At the end of a part he picks something up and turns round on the spot; things on the way: (x, y): he does not go on before he has them
ROUTE = [([(1.5, 32.5), (6, 31), (10, 28.5), (13.6, 26.2)], SHOTGUN),
         ([(13.6, 26.2), (12.6, 29), (12.8, 32.5), (15, 35.8), (18.5, 38.5), (21.5, 42), (26, 43.6), (31, 43.6), (36, 43.5), (38.6, 42), (39.5, 38.5), (39.5, 30), (39.3, 22), (39, 17.5), (39.2, 11.5), (40.6, 8.2), (44.5, 6.6), (52, 6.4), (60, 6), (68, 6), (72.8, 7.2),
           (74.4, 11), (73, 14.8), (69, 16), (63.5, 15.2), (59, 11.5), (55.8, 8), (52, 6.5), (45, 6.5), (40.9, 7.9), (39.2, 12), (39, 19), (40.2, 22), (44, 23.6), (48.5, 27), (51.5, 32.5), (54, 38), (57.6, 42), (58.8, 46), (58.8, 50.5), (57, 54.6), (53.5, 56), (50.6, 55.4), (50, 52),
           (49.4, 48.8), (45.5, 47.9), (42.2, 49), (40.6, 52), (40.6, 55.3)], KEY),
         ([(40.6, 55.3), (41.6, 51), (44.5, 48.2), (48, 48.2), (50, 51), (50.8, 54.8), (54, 56), (57.4, 54), (58.8, 50), (59, 45), (58.2, 36), (57.4, 29), (58, 25), (60.8, 23.1), (66, 23), (74, 23), (79, 23), (81, 25.3), (81.2, 30), (81.5, 34), (83.2, 36.6), (86.8, 37),
           (90, 34), (91.4, 29), (93, 24.6), (96, 22.8), (98.3, 25.2), (98.3, 31), (97, 36.5), (97.8, 39.7), (101, 40), (106, 39.5)], None)]
SHOW = [SHOTGUN, PISTOL, BLADE, SHOTGUN, SHOTGUN, MORTAR, RIPPER, SOUL, SHOTGUN, RIPPER, MORTAR, SOUL, RIPPER]      # for the first enemy, the second one ...: everything gets its turn
STEP = .25; LOOK = 5.; KEEP = 80                                          # samples of the route; how far he looks ahead, in map units; so long he keeps a weapon (television frames)
def curve(points):
    """A smooth curve through the points (centripetal Catmull-Rom), a sample every STEP"""
    p = [np.array(q, float) for q in points]; p = [2 * p[0] - p[1]] + p + [2 * p[-1] - p[-2]]; out = []
    for q in zip(p, p[1:], p[2:], p[3:]):
        k = [0.]
        for a, b in zip(q, q[1:]): k.append(k[-1] + np.linalg.norm(b - a) ** .5)
        for t in np.linspace(k[1], k[2], 40, endpoint=False):
            f = lambda i, j, A, B: ((k[j] - t) * A + (t - k[i]) * B) / (k[j] - k[i]); A = [f(i, i + 1, q[i], q[i + 1]) for i in range(3)]; out.append(f(1, 2, f(0, 2, A[0], A[1]), f(1, 3, A[1], A[2])))
    out = np.array(out + [p[-2]]); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(out, axis=0), axis=1))]); s = np.append(np.arange(0, L[-1], STEP), L[-1]); return np.stack([np.interp(s, L, out[:, i]) for i in (0, 1)], 1)
class Bot:
    def __init__(self, m, y, seed=1):
        R = self.R = random.Random(seed); self.m, self.y, self.keys, self.arm = m, y, [], None
        self.grid = C.grid(*C.level()); self.route = [(curve(p), q) for p, q in ROUTE]; self.leg = self.at = 0                 # where he is on it
        self.ahead, self.off, self.react = LOOK + R.uniform(-.6, .6), R.uniform(7, 9), R.randint(9, 15)      # how far he looks, how far off he has to be before he turns, how fast he reacts
        self.turning = self.was = 0; self.began = self.ended = -99                             # the key he holds: 1 left, -1 right; the last one; when that was
        self.foe = None; self.noticed = {}; self.pause = 0; self.kills = 0; self.choice = None; self.still = 0; self.last = None; self.back = 0; self.hist = []; self.fetch = None; self.armed = -99
    def look(self):
        m, y = self.m, self.y; P = m.read(y['PX'], 7); b1 = home(m, 1); L = lambda n, k=0: int(b1[(y['L_' + n] & 0x3FFF) + k]); self.x, self.yy, self.th, self.sec = (P[0] | P[1] << 8) / 32, (P[2] | P[3] << 8) / 32, P[4], P[6]; self.now = m.frame
        self.health, self.ammo, self.target = L('HEALTH'), [L('AMMO', k) for k in range(5)], m.read(y['TARGET'], 1)[0]; self.skull = L('SKULLS'); self.weapon, self.wanted, self.owned = L('WEAP'), L('WNEXT'), L('OWNED'); self.dead = L('KILLS'); self.dt = max(1, L('DT')); self.turnt = L('TURNT')
        T, S = m.read(y['THINGS'], 256), b1[C.STATE & 0x3FFF:][:256]; self.foes, self.items = {}, {}
        for a in range(8, 256, 8):
            if 8 <= S[a] < 12: self.items[a] = ((T[a] | T[a + 1] << 8) / 16, (T[a + 2] | T[a + 3] << 8) / 16, S[a] == 9)
            if T[a + 6] & 0x40 and 0 < S[a] < 5: fx, fy = (T[a] | T[a + 1] << 8) / 16, (T[a + 2] | T[a + 3] << 8) / 16; self.foes[a] = (math.hypot(fx - self.x, fy - self.yy), fx, fy, T[a + 6] >> 7 and self.sees(fx, fy) or S[a] > 1 and math.hypot(fx - self.x, fy - self.yy) < 9 and self.sees(fx, fy, 128), S[a + 7] > 0)      # (he hears those that are awake and near)
    def sees(self, x, y, wide=32):
        """Is it in front of him, with no wall between?"""
        n = int(4 * math.hypot(x - self.x, y - self.yy)) + 1; return abs(self.error(x, y)) <= wide and all(self.grid[int(self.yy + (y - self.yy) * i / n) * 128 + int(self.x + (x - self.x) * i / n)] != 255 for i in range(n))
    def works(self, w): r = arsenal.WEAPONS[list(arsenal.WEAPONS)[w]]; return self.owned >> w & 1 and self.ammo[r['ammo']] >= r['cost']
    def may(self, now): return now - self.armed > KEEP or not self.works(self.weapon)      # (nobody takes another weapon as soon as he has got one)
    def error(self, x, y): return ((math.atan2(y - self.yy, x - self.x) * 128 / math.pi) - self.th + 128) % 256 - 128
    def steer(self, e, enough, gap=26):
        """e: how far he has to turn (+ = left).  -> 1, 0, -1: the key he holds"""
        step = self.dt * (1 if self.turnt < 7 else 2.6)
        if self.turning:
            if self.turning * e > step / 2 or self.now - self.began < 4: return self.turning
            self.was, self.turning, self.ended = self.turning, 0, self.now; return 0
        side = 1 if e > 0 else -1; since = self.now - self.ended
        if abs(e) <= enough or since < (8 if side == self.was else gap if abs(e) < 45 else gap // 2): return 0
        self.turning, self.began = side, self.now; return side
    def choose(self, near):
        """The weapon for these enemies [(distance, address, strong)]"""
        d, _, strong = near[0]; crowd = sum(q[0] < 25 for q in near) > 1; w = RIPPER if strong and self.dead > 7 else SHOW[min(self.dead, len(SHOW) - 1)]
        if self.health > 30 and self.works(w) and not (w == MORTAR and d < 5): return w
        order = ([SOUL] if crowd or strong else []) + ([MORTAR] if (strong or crowd) and d > 5 else []) + ([SHOTGUN] if d < 9 else [RIPPER]) + [SHOTGUN] * (d < 16) + [RIPPER, PISTOL, SHOTGUN, BLADE]
        return next(w for w in order if self.works(w))
    def think(self):
        """-> keys to hold for the next picture"""
        self.look(); now = self.now; self.arm = None; path, item = self.route[self.leg]
        for a, q in self.foes.items():
            if q[3] and q[0] < 17: self.noticed.setdefault(a, now); self.noticed[a, 'last'] = now
        for a in [a for a in self.noticed if isinstance(a, int) and (a not in self.foes or now - self.noticed[a, 'last'] > 40)]: del self.noticed[a]
        if self.dead != self.kills: self.kills = self.dead; self.foe = None; self.pause = now + self.R.randint(10, 18); self.choice = now + self.R.randint(16, 30)      # he has got one: a moment later he goes on, and takes another weapon
        known = [a for a in self.noticed if isinstance(a, int) and now - self.noticed[a] > self.react]
        if self.foe not in known: self.foe = None
        near = sorted((self.foes[a][0], a, self.foes[a][4]) for a in known)
        if near and (self.foe is None or near[0][0] < .6 * self.foes[self.foe][0]): self.foe = near[0][1]
        k = set(); moved = (round(self.x, 1), round(self.yy, 1)) != self.last; self.last = (round(self.x, 1), round(self.yy, 1))
        if self.foe is not None:
            d, fx, fy, seen, big = self.foes[self.foe]; e = self.error(fx, fy); width = min(9, math.atan2(.85, max(d, .5)) * 128 / math.pi); blade = self.weapon == BLADE
            if self.weapon == self.wanted and (self.choice is None or now > self.choice) and self.may(now):
                w = self.choose(near); self.choice = now + 70
                if w != self.weapon: self.arm = w; self.armed = now
            s = self.steer(e, max(2.2, width * .8))
            if abs(e) <= width + 1 and self.weapon == self.wanted and d < (5.5 if blade else 22): k.add('space')
            if d < (1.8 if blade else 4.5): self.back = now + 12
            if now < self.back: k.add('a')
            elif abs(e) < 24 and d > (3.6 if blade else 7): k.add('q')          # towards it, firing as soon as it is near enough
            if 'q' in k and d > 13: k.discard('space')
            self.still = 0
        else:
            i = int(self.at); seg = path[max(0, i - 16):i + 40]; self.at = max(0, i - 16) + int(np.argmin(np.hypot(seg[:, 0] - self.x, seg[:, 1] - self.yy))); end = len(path) - 1
            got = item is not None and (self.owned | bool(self.skull) << 6) >> item & 1
            if got and math.hypot(*(path[-1] - (self.x, self.yy))) < 2.5 and self.leg + 1 < len(self.route): self.leg += 1; self.at = 0; path, item = self.route[self.leg]; self.pause = now + 8; end = len(path) - 1
            gx, gy = path[min(end, self.at + int(self.ahead / STEP))]
            if self.fetch and (self.fetch[0] not in self.items or now > self.fetch[1]): self.fetch = None
            if not self.fetch:                                            # something useful close to the way: he takes it with him
                useful = [(math.hypot(q[0] - self.x, q[1] - self.yy), a) for a, q in self.items.items() if (not q[2] or self.health <= 85) and abs(self.error(q[0], q[1])) < 26 and self.sees(q[0], q[1])]
                if useful and min(useful)[0] < 6: self.fetch = min(useful)[1], now + 75
            if self.fetch: gx, gy = self.items[self.fetch[0]][:2]
            e = self.error(gx, gy)
            if now < self.pause: s = self.steer(0, 99)
            else:
                s = self.steer(e, self.off)
                if abs(e) < 32: k.add('q')
                if self.choice and now > self.choice and self.may(now):  # on the way: the weapon for the next one
                    self.choice = None; w = SHOW[min(self.dead, len(SHOW) - 1)]
                    if w != self.weapon and self.works(w) and self.weapon == self.wanted: self.arm = w; self.armed = now
            self.still = self.still + self.dt if 'q' in k and not moved else 0
            if self.still > 90: self.back = now + 14; self.still = 0
            if now < self.back: k = {'a'}
        if s: k.add('o' if s > 0 else 'p')
        return [q for q in ('q', 'a', 'o', 'p', 'space') if q in k]
    def decide(self):
        """Once per picture -> keys; self.arm = another weapon or None"""
        k = self.think(); self.hist.append((self.now, ('o' in k) - ('p' in k))); return k
    def tick(self, frame):
        k = self.decide()
        if self.arm is not None: k = k + [str(self.arm + 1)]
        if k != self.keys: self.keys = k; self.m.set_keys(k)
def steering(hist):
    """[(television frame, 1 left, 0, -1 right)] -> how does he steer?  How often he presses a key for turning, and how often the other one soon afterwards"""
    seg = []
    for (f, d), (g, _) in zip(hist, hist[1:]):
        if seg and seg[-1][2] == d: seg[-1][1] = g
        else: seg.append([f, g, d])
    T = [q for q in seg if q[2]]; gaps = [b[0] - a[1] for a, b in zip(T, T[1:]) if a[2] != b[2]]; s = (hist[-1][0] - hist[0][0]) / 50.02
    return dict(seconds=round(s, 1), turns=len(T), per_minute=round(60 * len(T) / s), other_side=len(gaps), within_half_a_second=sum(g < 25 for g in gaps), within_a_quarter=sum(g < 12 for g in gaps))
class Run:
    """Runs the game picture by picture"""
    def __init__(self, m, y): self.m, self.y = m, y; self.pcs = [y['MAINLP'], y['GEO'], y['ML1'], y['DRAWF'], y['HALT_'] if 'HALT_' in y else y['MAINLP']]; m.run_until([y['MAINLP']], 2_000_000)
    def picture(self):
        """-> (logic, geometry, waiting, drawing) in T-states"""
        m, y = self.m, self.y; t = [m.t]; m.step()
        for k in ('GEO', 'ML1', 'DRAWF', 'MAINLP'): m.run_until([y[k]], 3_000_000); t.append(m.t)
        return [b - a for a, b in zip(t, t[1:])]
def report(name, F):
    """fps of a list of pictures: average, and of the slowest second"""
    tot = [sum(f) for f in F]; n = len(tot); q = sorted(tot)
    if n: print(f"{name:10s} {n:5d} pictures  {3546900 * n / sum(tot):5.1f} fps average  {3546900 / q[n * 9 // 10]:5.1f} for the slowest tenth, {3546900 / q[-1]:5.1f} worst | T: logic {sum(f[0] for f in F) // n:6d} geometry {sum(f[1] for f in F) // n:6d} wait {sum(f[2] for f in F) // n:5d} draw {sum(f[3] for f in F) // n:6d} = {sum(tot) // n}")
def slowest_second(F):
    """lowest number of pictures in any window of one second"""
    tot = [sum(f) for f in F]; best = 99.; j = 0; t = 0
    for i, a in enumerate(tot):
        t += a
        while t - tot[j] >= 3546900: t -= tot[j]; j += 1
        if t >= 3546900: best = min(best, (i - j + 1) * 3546900 / t)
    return best
if __name__ == "__main__":
    secs = next((float(a) for a in sys.argv[1:] if a[0].isdigit()), 60); s, m, y, org = machine(); run = Run(m, y); bot = Bot(m, y, int(os.environ.get('SEED', 1))); F, rooms = [], {}; out = os.environ.get('OUT', BUILD + '/bot_'); shot = 0; t0 = m.t; end = None
    npro = 0
    while m.t - t0 < secs * 3546900:
        bot.tick(m.frame); here = s[m.read(y['SEC'], 1)[0]].name; count = here == os.environ.get('ROOM', here); m.prof_enable('prof' in sys.argv and count); f = run.picture(); F.append(f); rooms.setdefault(here, []).append(f); npro += count
        if 'shots' in sys.argv and (m.t - t0) / 7093800 > shot: m.screenshot(f'{out}{shot:02d}.png'); shot += 1
        if bot.health == 0 or s[bot.sec].name == C.EXIT: end = end or m.t + 7093800
        if end and m.t > end: break
    bot.look(); print(f"{(m.t - t0) / 3546900:.0f} s; at {bot.x:.1f}, {bot.yy:.1f} in {s[bot.sec].name}, part {bot.leg + 1} of the route; health {bot.health} ammunition {bot.ammo[1:]} kills {home(m, 1)[y['L_KILLS'] & 0x3FFF]}")
    for k, q in rooms.items(): report(k, q)
    report('ALL', F); print(f"slowest second: {slowest_second(F):.1f} fps"); print('steering:', steering(bot.hist))
    if 'prof' in sys.argv:
        from prof import symbols
        n = npro; top = int(os.environ.get('TOP', 40))
        for bank, part, src in ((1, 'logic', ('logic',)), (3, 'copy', ('copy',)), (6, 'walk', ('walk',)), (0, 'walls', ('walls', 'things')), (4, 'columns', ('columns',))):
            rows = sorted(((t, k, c) for k, t, c, _ in m.prof_by_symbol(symbols(part, *src), bank=bank) if not k.startswith('<')), reverse=True); print(f"--- bank {bank} {part}: {sum(q[0] for q in rows) // n} T per picture"); print('  '.join(f"{k}:{t // n}/{c / n:.1f}" for t, k, c in rows[:top]))
        lab = {k: a for k, a in y.items() if k.startswith('H_') or k in ('DRAW', 'TRET', 'COLC')}; lab['SCALERS'] = y['SCALERS']; rows = collections.Counter()
        for k, t, c, _ in m.prof_by_symbol(lab, bank=7): rows[re.sub(r'(H_BLK)\d', r'\1n', k)] += t
        print('--- draw'); print('  '.join(f"{k}:{t // n}" for k, t in rows.most_common(20)))
