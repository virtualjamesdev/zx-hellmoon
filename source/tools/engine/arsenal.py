"""The six weapons: what they do, and their pictures the way src/arsenal.asm wants them.
A picture has 8 x 7 cells and stands at the lower edge of the view.  At rest every column is opaque from its first cell with something in it down to the edge;
the other pictures (flash, second) only bring the cells that are different: one run of rows per column."""
import os, sys
import art, lz
COLS, ROWS = 8, 7
AMMO = ('none', 'bullets', 'shells', 'bombs', 'souls')                    # what a weapon eats
# pause between two shots, how long the flash lasts, when the second picture is seen (from, to), all in television frames; damage up to 9, 18 and more cells away
# (a ghoul has 12 points, a matron 36); reach in cells; kind: 0 one target, 1 everything around it, 2 everything that he sees; what comes with a weapon that is found
WEAPONS = {
    'blade':   dict(ammo=0, cost=0, pause=18, flash=9,  second=(0, 0),   hit=(8, 8, 8),    reach=6,  kind=0, sound='S_BLADE',   gift=0),
    'pistol':  dict(ammo=1, cost=1, pause=16, flash=6,  second=(0, 0),   hit=(5, 4, 4),    reach=44, kind=0, sound='S_PISTOL',  gift=0),
    'shotgun': dict(ammo=2, cost=1, pause=44, flash=7,  second=(16, 32), hit=(15, 9, 4),   reach=40, kind=0, sound='S_SHOTGUN', gift=8),
    'ripper':  dict(ammo=1, cost=1, pause=6,  flash=3,  second=(0, 0),   hit=(4, 3, 3),    reach=44, kind=0, sound='S_RIPPER',  gift=40),
    'mortar':  dict(ammo=3, cost=1, pause=50, flash=8,  second=(0, 0),   hit=(18, 18, 18), reach=44, kind=1, sound='S_MORTAR',  gift=4),
    'soul':    dict(ammo=4, cost=5, pause=40, flash=14, second=(0, 0),   hit=(16, 13, 10), reach=40, kind=2, sound='S_SOUL',    gift=20),
}
BOXES = dict(bullets=20, shells=8, bombs=4, souls=20)
BUFFER = 0xFB50                                                           # bank 7: the pictures of the weapon in his hands
BUFLEN = 0xFE10 - BUFFER
def record(k):
    w = WEAPONS[k]; p = w['pause']; a, b = w['second']; return f" db {w['ammo']},{w['cost']},{p},{p - w['flash'] + 1},{p - a + 1 if b else 0},{p - b + 1 if b else 0},{','.join(map(str, w['hit']))},{w['reach']},{w['kind']},{w['sound']}\n"
def pictures(k):
    """-> outlines [[(first row, end) of 8 columns] for the 3 pictures], [cells of the pictures]"""
    P = [art.cells(f'weapon/{k}_{n}.png') if n == 'idle' or os.path.exists(os.path.join(art.ASSETS, f'weapon/{k}_{n}.png')) else None for n in ('idle', 'fire', 'pump')]
    cell = lambda q, c, r: bytes(q[0][r * 8:r * 8 + 8, c]) + bytes([q[1][r, c] if q[0][r * 8:r * 8 + 8, c].any() else 7]); top = lambda q, c: next((r for r in range(ROWS) if q[0][r * 8:r * 8 + 8, c].any()), ROWS)
    t0 = [top(P[0], c) for c in range(COLS)]; out = [[(t, ROWS) for t in t0]]; data = [b''.join(cell(P[0], c, r) for c in range(COLS) for r in range(t0[c], ROWS))]
    for q in P[1:]:
        rows = []; d = b''
        for c in range(COLS):
            use = [r for r in range(ROWS) if q and r >= min(top(q, c), t0[c]) and (r < t0[c] or cell(q, c, r) != cell(P[0], c, r))]; f, e = (min(use), max(use) + 1) if use else (ROWS, ROWS); rows.append((f, e)); d += b''.join(cell(q, c, r) for r in range(f, e))
        out.append(rows); data.append(d)
    return out, data
def slopes(rows):
    """8-row slopes beside the stair steps of an outline"""
    t = [ROWS, *rows, ROWS]; return sum(0 if a == b else 1 if abs(a - b) == 1 else 2 for a, b in zip(t, t[1:]))
def packed(k):
    o, d = pictures(k); a = BUFFER; head = b''
    for q in d: head += bytes([a & 255, a >> 8]); a += len(q)
    assert a <= BUFFER + BUFLEN, f"{k}: {a - BUFFER} bytes of pictures"; tops = [[min(p[0], q[0]) for p, q in zip(o[0], x)] for x in o]
    n = max(slopes([min(ROWS, t + s) for t in x]) for x in tops for s in range(8)); assert 3 * n + 1 <= 48, f"{k}: {n} slopes"
    return lz.pack(head + bytes(v for x in o for p in x for v in p) + d[0]) + lz.pack(d[1] + d[2]), a - BUFFER      # (they are unpacked in two steps)
def inc(P, at):
    """Text for level.inc.  P: {name: packed()}, at: addresses in bank 3"""
    db = lambda b: ''.join('        db ' + ','.join(map(str, b[i:i + 32])) + '\n' for i in range(0, len(b), 32))
    out = f"WBUF equ {BUFFER}\nWHEADL equ 54\nWRECS:\n" + ''.join(map(record, WEAPONS)) + "WPACKED: dw " + ','.join(map(str, at)) + '\n'
    out += "GIFTS: db " + ','.join(f"{w['ammo']},{w['gift']}" for w in WEAPONS.values()) + "\nBOXES: db " + ','.join(str(BOXES[a]) for a in AMMO[1:]) + '\n'
    return out
if __name__ == "__main__":
    tot = 0
    for k in WEAPONS: p, n = packed(k); o, d = pictures(k); tot += len(p); print(f"{k:8s} cells {[len(q) // 9 for q in d]}, {n + 54} bytes, packed {len(p)}, slopes {[slopes([min(a[0], b[0]) for a, b in zip(o[0], x)]) for x in o]}")
    print('packed', tot)
