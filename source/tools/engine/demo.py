"""The self-running demonstration: the automatic player's keys and the time of every picture -> assets/demo.bin (one byte per picture).
Bits 6 and 7: time - 1, bits 0 to 5: keys, or 3 + 4 * weapon when another weapon is chosen.  content.demo() packs it for src/demo.asm.
The game takes both from this recording instead of the keyboard and the clock, so it runs the same way on every machine.
usage: demo.py               play it back and check it
       demo.py record        record a new one (needed after every change of level, creatures, movement, or time), then check it.  env: SEED (another playthrough)
       demo.py search A B    try the playthroughs A to B - 1 without keeping one"""
from bot import *
KEYBIT = {'p': 1, 'o': 2, 'a': 4, 'q': 8, 'space': 16}
SEED = 9                                                                 # the playthrough of the recording
def start():
    """The machine when the title picture has been there for a while: just before the first picture of the demonstration"""
    s, m, y, org = machine(title=True); m.run_until([y['MAINLP']], 200_000_000); return s, m, y
class Lost(Exception): pass
def record(seed, limit=100):
    """-> bytes of the recording, what happened"""
    old, C.DEMO = C.DEMO, ''; s, m, y = start(); C.DEMO = old              # (without an older recording: unpacking that takes time, too)
    bot = Bot(m, y, seed); out = bytearray(); end = None; t0 = m.t; m.step(); m.run_until([y['MAINLP']], 6_000_000); low = 100; arms = set()      # its first picture: no key
    while True:
        keys = bot.decide(); low = min(low, bot.health); arms.add(bot.weapon); m.step(); m.run_until([y['L_LO7']], 3_000_000); dt = min(int(home(m, 1)[y['L_DT'] & 0x3FFF]), 3)
        k = 0 if end else 3 + 4 * (bot.arm + 1) if bot.arm is not None else sum(KEYBIT[k] for k in keys); m.write(y['DEMOK'], bytes([k, dt])); out.append(dt - 1 << 6 | k); m.run_until([y['MAINLP']], 6_000_000)
        if bot.health == 0 or m.t - t0 > limit * 3546900: raise Lost(f"seed {seed}: {'he has died' if bot.health == 0 else 'he got lost'} after {(m.t - t0) / 3546900:.0f} s in {s[bot.sec].name}, {bot.dead} kills")
        if s[bot.sec].name == C.EXIT and end is None: end = m.t + int(3.5 * 3546900)
        if end and m.t > end: break
    keys, times = C.demo(bytes(out)); return bytes(out), dict(seed=seed, pictures=len(out), seconds=round((m.t - t0) / 3546900, 1), bytes=len(keys) + len(times), health=bot.health, lowest=low, ammunition=bot.ammo[1:], kills=bot.dead, weapons=len(arms))
def steers(data):
    """steering() of a recording"""
    f = 0; h = []
    for q in data: k = q & 63; h.append((f, 0 if k & 3 == 3 else (k >> 1 & 1) - (k & 1))); f += (q >> 6) + 1
    return steering(h + [(f, 0)])
def check(data):
    """Plays it back twice from the start -> times of all pictures"""
    s, m, y = start(); run = Run.__new__(Run); run.m, run.y = m, y; run.pcs = []; F = []; L = lambda n: int(home(m, 1)[y['L_' + n] & 0x3FFF]); ends = []; arms = set(); low = 100
    for lap in range(2):
        for i in range(len(data) + 1 - lap): F.append(run.picture()); arms.add(L('WEAP')); low = min(low, L('HEALTH'))            # (the picture after the last one of a lap is the first one of the next lap)
        P = m.read(y['PX'], 7); ends.append((P[0] | P[1] << 8, P[2] | P[3] << 8, P[4], s[P[6]].name, L('HEALTH'), L('OWNED'), L('KILLS'))); F.append(run.picture())
    assert ends[0] == ends[1] and ends[0][3] == C.EXIT, ends; assert arms == set(range(6)) and 0 < low < 100, (arms, low); first, F = F[0], F[1:len(data) + 1]      # (nothing can be seen before the first picture: the times between two pictures begin with the second one)
    report('demo', F); print(f"slowest second: {slowest_second(F):.1f} fps; first picture after {sum(first) / 3546900:.2f} s; the end:", ends[0]); return F
if __name__ == "__main__":
    if sys.argv[1:2] == ['search']:
        for seed in range(int(sys.argv[2]), int(sys.argv[3])):
            try: data, q = record(seed)
            except Lost as x: print(x, flush=True); continue
            print(q, {k: v for k, v in steers(data).items() if k in ('turns', 'other_side', 'within_half_a_second')}, flush=True)
        sys.exit()
    if 'record' in sys.argv: data, q = record(int(os.environ.get('SEED', SEED))); print('recorded:', q); open(C.DEMO, 'wb').write(data)
    data = open(C.DEMO, 'rb').read(); check(data); q = steers(data); print('steering:', q); assert q['within_half_a_second'] <= 1 and q['per_minute'] < 80, 'nobody plays like that'
