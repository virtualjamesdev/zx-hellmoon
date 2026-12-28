"""Hellmoon: everything that is specific to the game.  Map, textures, pictures of the things.
Map units (mu) are 16 DU, heights are in hu (4 DU).  The map has to fit into 128 x 64 mu.  Openings between sectors are parallel to an axis
or run at 45 degrees from grid point to grid point."""
import os, sys
import numpy as np
import art, arsenal, sprites as SP
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'art', 'screen'))
import font
from level import rect, build, inside, locate
from ref import LOW
DEMO = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../assets/demo.bin')       # recorded by demo.py: one byte per picture [television frames - 1 : 2][keys, or 3 + 4 * weapon : 6]
# ------------------------------------------------------------ map: name, floor, ceiling, texture, polygon
# Shaped by measurement (heat.py, bot.py): openings are at the corners of the rooms (one wall piece less), shutters keep the views short, stone screens
# behind the doors hide most of a hall, neighbouring ceilings are level (nothing to draw above an opening), and nothing lies in front of a door.
SKY = 16                                                                  # height of all walls under the open sky: low ones show more of it and are cheaper
POLYS = [
    ("court",   -4, SKY, "tile",  [(0, 24), (8, 24), (16, 32), (8, 40), (0, 40)]),     # the start: a sunken court between triangular terraces
    ("terrace", -1, SKY, "tile",  [(16, 32), (16, 40), (8, 40)]),
    ("ledge",   -1, SKY, "tile",  [(8, 24), (16, 24), (16, 32)]),
    ("crypt",   -1, SKY, "brick", rect(16, 32, 36, 46)),
    ("aisle",   -4, SKY, "glass", rect(36, 20, 42, 46)),
    ("nave",    -4, SKY, "glass", rect(42, 20, 62, 46)),
    ("step",    -2, SKY, "tile",  rect(36, 14, 42, 20)),
    ("landing",  0, SKY, "tile",  rect(36, 4, 52, 14)),
    ("gallery",  0, SKY, "tile",  rect(52, 4, 76, 18)),
    ("catacomb", -6, 14, "roots", rect(38, 46, 62, 58)),
    ("cloister", -4, SKY, "brick", rect(62, 20, 79, 26)),
    ("chapel",   0, SKY, "tile",  rect(79, 20, 101, 43)),
    ("gate",     0, SKY, "glass", rect(101, 35, 109, 43)),
]
STEPTEX = "roots"                                                         # colour of all walls below an opening
PILLARS = [("catacomb", "roots", rect(52, 46, 54, 54)), ("catacomb", "roots", rect(46, 50, 48, 58)), ("chapel", "glass", rect(83, 23, 85, 34))]      # at least 2 wide: bodies are tested at their corners
OPEN = [("court", "terrace"), ("court", "ledge"), ("step", "landing"), ("aisle", "nave", (42, 20), (42, 26))]      # openings: all of the common edge, or a part of it
# Doors are shutters on the line between two rooms.  They rise up to the lower one of the two ceilings.  Last value: locked?
DOORS = [("terrace", "crypt", (16, 32), (16, 40), False), ("crypt", "aisle", (36, 41), (36, 46), False), ("aisle", "step", (36, 20), (42, 20), False),
         ("landing", "gallery", (52, 4), (52, 9), False), ("nave", "catacomb", (56, 46), (62, 46), False), ("nave", "cloister", (62, 20), (62, 26), True),
         ("cloister", "chapel", (79, 20), (79, 26), False), ("chapel", "gate", (101, 37), (101, 43), False)]
DOORDIST = 4                                                              # they open when the player is at most so many map units away
START = (1, 32, 0)                                                        # x, y, direction (256 per turn, 0 = +x, 64 = +y)
EXIT = "gate"
# creatures and things to pick up: kind, x, y
THINGS = [
    ("shotgun", 14, 25), ("ghoul", 31, 37), ("bullets", 20, 43), ("ghoul", 25, 42),
    ("ghoul", 39, 30), ("ghoul", 57, 29), ("ripper", 51, 33), ("vial", 58, 22), ("bullets", 45, 44), ("shells", 38, 17),
    ("vial", 39, 6), ("ghoul", 48, 11), ("ghoul", 69, 7), ("ghoul", 63, 14), ("mortar", 73, 15), ("shells", 74, 6),
    ("ghoul", 60, 54), ("matron", 40, 48), ("key", 40, 56), ("soul", 50, 56),
    ("ghoul", 73, 24), ("matron", 84, 38), ("ghoul", 96, 24), ("vial", 98, 22), ("bombs", 97, 41), ("matron", 94, 38),
]
# ------------------------------------------------------------ textures and pictures
NAMES = ["tile", "brick", "glass", "roots", "door"]
TEX, INK = art.TEX, art.INK
PICTURES = [f'{k}_{p}' for k in art.CREATURES for p in ('walk', 'mirror', 'attack', 'dead')] + list(art.ITEMS)
def pad(t): return np.vstack([np.zeros((32 - len(t), 256)), np.pad(t, ((0, 0), ((256 - t.shape[1]) // 2,) * 2))])       # the last row stands on the floor
def pictures():
    out = []
    for i, k in enumerate(PICTURES): out.append(SP.mirror(out[i - 1]) if SP.mirrored(i) else SP.make(pad(art.THING[k]), .7 if i < 8 else .85))
    return out
def level():
    """-> vertices, sectors.  After the rooms follow two entries for each door: its shutter as it is seen from the first room, and from the second one:
    door = True, real = room behind it, floor of that room, ceil = lower end of the shutter, top = ceil when it is open, low = when it is closed"""
    from level import Sector
    polys = [(name, fl, ce, tex, pts, {(p, q): 'door' for a, b, p, q, _ in DOORS if name in (a, b)}) for name, fl, ce, tex, pts in POLYS]
    v, s = build(polys, PILLARS, OPEN + [d[:4] for d in DOORS]); n = {x.name: i for i, x in enumerate(s)}; rooms = list(s)
    for x in rooms: assert x.ceil - x.floor >= LOW, f"{x.name} is so low that it would stay dark"
    for a, b, p, q, _ in DOORS:
        for x, y in ((s[n[a]], s[n[b]]), (s[n[b]], s[n[a]])):
            d = Sector(); d.name, d.door, d.real, d.floor, d.poly, d.walls, d.pillars, d.tex = f"{x.name}>{y.name}", True, y.real, y.floor, [p, q], [], [], 'door'
            d.top = d.ceil = min(x.ceil, y.ceil); d.low = min(x.floor, y.floor); assert d.top - max(x.floor, y.floor) >= LOW, f"{d.name} is too low"
            next(w for w in x.walls if {w.p, w.q} == {p, q}).nb = len(s); s.append(d)
    assert len(s) <= 32, "too many rooms and doors"
    for x in rooms:
        for w in x.walls:
            assert w.nb < 0 or w.axis or abs(w.p[0] - w.q[0]) == abs(w.p[1] - w.q[1]), f"opening of {x.name} is neither parallel to an axis nor diagonal"
            if w.nb >= 0 and s[w.nb].floor > x.floor and not s[w.nb].door: w.tex = STEPTEX
    return v, s
def diagonals(s):
    """Openings at 45 degrees -> [(sector, sign, k, neighbour)]: beyond the line x + sign * y = k lies the neighbour.  The grid cells that such a line cuts belong to the sector"""
    out = []
    for i, x in enumerate(s):
        for w in x.walls:
            if w.nb >= 0 and not w.axis:
                sg = 1 if (w.p[0] - w.q[0]) * (w.p[1] - w.q[1]) < 0 else -1; k = w.p[0] + sg * w.p[1]
                if all(p[0] + sg * p[1] <= k for p in x.poly): out.append((i, sg, k, w.nb))
    return out
# ------------------------------------------------------------ the level as the game code wants it (bank 1)
GRID, COS, STATE = 0xE000, 0xDE00, 0xDF00
VIEWCELL = lambda c, r, line=0: 0x4000 | (r & 0x18) << 8 | line << 8 | (r & 7) << 5 | c
WEAPX = 12                                                                # first column of the weapon, its last row is row 15
def grid(v, s):
    """One byte per map unit: room, number of a shutter or FFh"""
    g = bytearray([255]) * 8192; D = diagonals(s)
    for i, x in enumerate(s):
        if x.door: continue
        xs, ys = [p[0] for p in x.poly], [p[1] for p in x.poly]
        for cy in range(min(ys), max(ys)):
            for cx in range(min(xs), max(xs)):
                if inside(x.poly, cx + .5, cy + .5) and not any(min(w.p[0] for w in P) <= cx < max(w.p[0] for w in P) and min(w.p[1] for w in P) <= cy < max(w.p[1] for w in P) for P in x.pillars):
                    if any(b == i and cx + .5 + sg * (cy + .5) == k and inside(s[a].poly, cx + .5, cy + .5) for a, sg, k, b in D): continue     # cut by a diagonal opening: belongs to the other side
                    assert g[cy * 128 + cx] == 255; g[cy * 128 + cx] = i
    for i, x in enumerate(s):                                              # both sides of a shutter: its number (looking into the room of the cell), so that nobody walks through it
        if x.door:
            (x0, y0), (x1, y1) = sorted(x.poly)
            for k in range(max(x1 - x0, y1 - y0)):
                for cx, cy in ((x0, y0 + k), (x0 - 1, y0 + k)) if x0 == x1 else ((x0 + k, y0), (x0 + k, y0 - 1)):
                    if g[cy * 128 + cx] == x.real: g[cy * 128 + cx] = i
    return g
KEYPIC = ("................" "................" "..#..........#.." ".##..........##." ".###.######.###." "..############.." "...##########..." "...#...##...#..." "...#...##...#..." "...####..####..." "....########...." "....#.#..#.#...." "....#.####.#...." "......####......" "................" "................")
def signs():
    """Pictures for the instruments, 16 bytes for every 8 x 16 pixels: digits, blank, the skull key, ammunition"""
    k = [KEYPIC[i:i + 8] for i in range(0, 256, 8)]; key = lambda h: bytes(int(q.replace('.', '0').replace('#', '1'), 2) for q in k[h::2])
    return bytes(art.digits().reshape(-1)) + bytes(16) + key(0) + key(1) + b''.join(art.halves(f'icons/{n}.png')[0] for n in art.ICONS)
MESSAGES = ["", "DEMO - PRESS A KEY", "BULLETS", "SHELLS", "BOMBS", "LOST SOULS", "BLOOD OF THE MARTYRS", "THE SKULL KEY", "THE GATE IS SEALED",
    "THE REAPING HOOK", "THE PISTOL", "THE SHOTGUN", "THE RIPPER", "THE MORTAR", "THE SOUL LANTERN"]
ENDINGS = dict(MSGDEAD=("HELL KEEPS YOU", "SPACE: TRY AGAIN"), MSGWON=("YOU LEAVE HELL BEHIND", "SPACE: PLAY AGAIN"))
def typeface():
    """The characters of our own typeface (tools/art/screen/font.py) that the game needs: 8 bytes each, numerals first -> their pictures, function text -> numbers.
    Numerals and stop are only used for the speed: they are flat like the labels of the status bar"""
    assert not set('0123456789.') & set(''.join(MESSAGES) + ''.join(sum(ENDINGS.values(), ()))); used = '0123456789' + ''.join(sorted(set('. ' + ''.join(MESSAGES) + ''.join(sum(ENDINGS.values(), ()))) - set('0123456789'))); return b''.join(font.glyph(q, q in '0123456789.') for q in used), lambda t: bytes(map(used.index, t))
BOXINK = dict(bullets=6, shells=2, bombs=7, souls=3)
def level_inc(v, s, addr, guns_, face):
    """Constants and initial values for logic.asm.  addr: address of the signs (bank 7), guns_: arguments for arsenal.inc(), face: address of the typeface (bank 1)"""
    n = {x.name: i for i, x in enumerate(s)}; guns = list(arsenal.WEAPONS); boxes = list(arsenal.AMMO)      # state, picture, colour, third byte of the state, last byte
    kinds = dict(ghoul=(1, 0, 0x44, 12, 0), matron=(1, 4, 0x46, 36, 0x40), vial=(9, 9, 5, 0, 0), key=(10, 10, 6, 0, 0)) | {k: (8, 8, q, boxes.index(k), 0) for k, q in BOXINK.items()} | {k: (11, 11, 7, guns.index(k), 0) for k in guns}
    th, st, first = bytearray(256), bytearray(256), bytearray(32); alive = lambda q: q[0] in art.CREATURES; assert len(THINGS) <= 31 and len(s) <= 32
    for i, (k, x, y) in enumerate(sorted(THINGS, key=lambda q: not alive(q)), 1):         # creatures first
        sec = locate(s, x, y); assert sec >= 0, (k, x, y); state, pic, ink, val, last = kinds[k]; a = 8 * i; X, Y = x * 16 + 8, y * 16 + 8
        th[a:a + 8] = bytes([X & 255, X >> 8, Y & 255, Y >> 8, sec, pic << 4, ink, first[sec]]); first[sec] = a; st[a:a + 8] = bytes([state, 0, val, 0, x, y, 0, last])
    db = lambda b: '\n'.join('        db ' + ','.join(map(str, b[i:i + 32])) for i in range(0, len(b), 32)) + '\n'; dw = lambda *w: '        dw ' + ','.join(map(str, w)) + '\n'
    F = art.HUD_FIELDS; equ = dict(DOORDIST=DOORDIST, LASTJ=8 + 8 * sum(map(alive, THINGS)), WEAPX=WEAPX, WEAPW=arsenal.COLS, EXITSEC=n[EXIT], DIGITS=addr, ICONS=13, SKYH=SKY)
    equ |= {k: VIEWCELL(*F[f][:2]) for k, f in dict(HEALTHA='health', AMMOA='ammo', ICONA='icon', KEYA='key', FPSA='fps', TEXTA='text').items()} | {k: 0x5800 + F[f][1] * 32 + F[f][0] for k, f in dict(ICONATT='icon', WNUMATT='weapons').items()}
    out = ''.join(f"{k} equ {q}\n" for k, q in equ.items()) + "ICONINK:\n" + db(b''.join(art.halves(f'icons/{k}.png')[1] for k in art.ICONS))
    shut = [x for x in s if x.door][::2]; door = lambda x, d: bytes([0xC0 | s.index(x), x.low & 255, x.low & 255, x.top & 255, sum(p[0] for p in x.poly) // 2, sum(p[1] for p in x.poly) // 2, int(d[4])])
    D = diagonals(s); out += f"NDIAG equ {len(D)}\nDIAGTAB:\n" + ''.join(f" db {a},{int(sg < 0)}\n dw {k * 32}\n db {b}\n" for a, sg, k, b in D); assert D
    out += "DOORTAB0:\n" + db(b''.join(map(door, shut, DOORS)))
    code = typeface()[1]
    for name, text in ENDINGS.items(): out += f"{name}:\n" + ''.join(f" dw {VIEWCELL(16 - len(t) // 2, 2 + 3 * i)}\n" + db(code(t) + b'\0') for i, t in enumerate(text)) + " dw 0\n"
    out += f"FSTOP equ {code('.')[0]}\nFSPACE equ {code(' ')[0]}\nFONT equ {face}\n"; at = 0; tab = []; txt = ''
    for m in MESSAGES: assert len(m) <= 24; tab.append(at); at += len(m) + 2; txt += db(bytes([(24 - len(m)) // 2]) + code(m) + b'\0')
    assert at < 256; out += "MSGTAB:\n" + db(bytes(tab)) + "MSGS:\n" + txt + arsenal.inc(*guns_)
    out += "ITHINGS:\n" + db(th) + db(st) + db(bytes([x.floor & 255 for x in s]).ljust(32, b'\0') + bytes([(x.low if x.door else x.ceil) & 255 for x in s]).ljust(32, b'\0')) + db(first)
    x, y, d = START; sec = locate(s, x, y); f = s[sec].floor
    player = dict(FLOORB=f + 128 & 255, HEALTH=100, SKULLS=0, KILLS=0, TURNT=0, DEADT=0, REDT=0, WANTED=0, SKULLB=0, WEAP=1, WNEXT=1, OWNED=3, WOFF=7, WTIM=0, WPIC=0, AMMO0=0, AMMO1=40, AMMO2=0, AMMO3=0, AMMO4=0, HEALTHD=2, SKULLD=2, FPSD=0, AMMOD=2, WSELD=2, SHOWN0=0, SHOWN1=0)
    out += dw(x * 512 + 256, y * 512 + 256, d * 256 + 128) + db(bytes(player.values())) + f"        if PLEND-POSX-{6 + len(player)}\n        .error the block of the player has another length\n        endif\nSTARTEYE equ {f + 11}\nSTARTSEC equ {sec}\n"
    return out, signs()
def demo(rec=None):
    """The demonstration as src/demo.asm wants it -> 32 kinds of input + [pictures - 1 : 3][kind : 5], bits of the times"""
    if rec is None: rec = open(DEMO, 'rb').read() if os.path.exists(DEMO) else b''
    keys = [q & 63 for q in rec] + [255]; kinds = sorted(set(keys)); assert len(kinds) <= 32, f"{len(kinds)} kinds of input"; runs = []
    for k in keys:
        if runs and runs[-1][1] == k and runs[-1][0] < 8: runs[-1][0] += 1
        else: runs.append([1, k])
    bits = ''.join({0: '10', 1: '0', 2: '11'}[q >> 6] for q in rec) + '0' * 16
    return bytes(kinds).ljust(32, b'\xff') + bytes(n - 1 << 5 | kinds.index(k) for n, k in runs), bytes(int(bits[i:i + 8], 2) for i in range(0, len(bits) // 8 * 8, 8))
def bank1(b, v, s):
    """Tables of the logic at fixed addresses"""
    import math
    b.put(COS, [int(math.floor(112 * math.cos(i * math.pi / 128) + .5)) & 255 for i in range(256)]); g = grid(v, s)
    assert min(g[:256]) == 255; g[:len(s)] = bytes(x.real for x in s); b.put(GRID, g[:-1])      # (rooms begin at y = 3) by number: the room itself, or the room behind a shutter
def spare(v, s, near=2, least=12):
    """Cells of the grid that nobody ever looks at, because they are more than NEAR cells away from every room -> [(address in bank 1, length)].  The game looks one cell ahead"""
    g = grid(v, s); used = bytearray(8192)
    for i, q in enumerate(g):
        if q != 255:
            for dy in range(-near, near + 1):
                for dx in range(-near, near + 1):
                    if 0 <= i // 128 + dy < 64 and 0 <= i % 128 + dx < 128: used[i + 128 * dy + dx] = 1
    used[:len(s)] = bytes([1]) * len(s); used[-1] = 1; out = []; a = 0          # (its first bytes belong to the list of rooms, the last one is the number of the bank)
    for i in range(1, 8193):
        if i == 8192 or used[i] != used[i - 1]:
            if not used[i - 1] and i - a >= least: out.append((GRID + a, i - a))
            a = i
    return out
if __name__ == "__main__":
    v, s = level(); print(len(v), "vertices", len(s), "sectors", sum(len(x.walls) for x in s), "walls"); [print(i, x.name, x.floor, x.ceil, getattr(x, 'top', ''), [(w.p, w.q, w.nb, w.tex) for w in x.walls]) for i, x in enumerate(s)]
