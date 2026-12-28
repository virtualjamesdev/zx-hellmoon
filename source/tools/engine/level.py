"""Map compiler.  A level is a set of convex polygons in map units (1 mu = 16 DU); shared edges become portals.
Convex solid pillars may stand inside a sector.  Wall ends are classified so the renderer knows how to
finish a byte column that a wall only partly covers:
  FLUSH      the same surface continues          -> draw the full byte, nobody will notice
  CORNER     concave corner with another wall    -> constant column: shade | black line | other shade
  SILHOUETTE something farther away shows beyond -> masked write over what is behind"""
import math
FLUSH, CORNER, SILHOUETTE = 0, 1, 2
class Wall: pass
class Sector: pass

def rect(x0, y0, x1, y1): return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
def _cw(p):
    a = sum(p[i][0] * p[(i + 1) % len(p)][1] - p[(i + 1) % len(p)][0] * p[i][1] for i in range(len(p)))
    return p[::-1] if a > 0 else list(p)
def _cross(a, b, c): return (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])

def _overlap(a, b, c, d):
    """The common part of the edges a-b and c-d, in the direction a -> b, or None"""
    if _cross(a, b, c) or _cross(a, b, d): return None
    t = lambda p: (p[0]-a[0])*(b[0]-a[0]) + (p[1]-a[1])*(b[1]-a[1]); lo, hi = sorted((c, d), key=t)
    lo, hi = lo if t(lo) > 0 else a, hi if t(hi) < t(b) else b; return (lo, hi) if t(lo) < t(hi) else None

def build(polys, pillars=(), links=None):
    """links: the openings between rooms: [(room, room)] = all of their common edge, or [(room, room, p, q)] = only the part p-q of it.  None: all common edges are open"""
    secs, verts, vlist, edges = [], {}, [], {}; outline = [_cw(p[4]) for p in polys]; names = [p[0] for p in polys]; holes = [{} for _ in polys]     # by room: {(p, q): neighbour}
    def vid(p):
        if p not in verts: verts[p] = len(vlist); vlist.append(p)
        return verts[p]
    ring = lambda o: list(zip(o, o[1:] + o[:1]))
    for i, j, part in ([(i, j, None) for i in range(len(polys)) for j in range(i)] if links is None else [(names.index(l[0]), names.index(l[1]), l[2:] or None) for l in links]):
        found = [o for a, b in ring(outline[i]) for c, d in ring(outline[j]) if (o := _overlap(a, b, c, d))]
        if part: found = [o for a, b in found if (o := _overlap(a, b, *part))]; assert len(found) == 1 and set(found[0]) == set(part), f"no common edge {part} of {names[i]} and {names[j]}"
        assert found or links is None, f"{names[i]} and {names[j]} have no common edge"
        for p, q in found: holes[i][p, q] = j; holes[j][q, p] = i
    def wall(p, q, tex):
        w = Wall(); w.v1, w.v2, w.nb, w.tex = vid(p), vid(q), -1, tex; w.p, w.q = p, q
        w.ang = round(math.atan2(q[1]-p[1], q[0]-p[0]) * 4096 / 2 / math.pi) & 4095
        w.axis = 'x' if p[0] == q[0] else 'y' if p[1] == q[1] else None
        w.n8 = ((w.ang + 1024 + 8) >> 4) & 255                            # direction of the normal pointing away from the viewer
        w.uo = {0: p[1], 64: -p[0], 128: -p[1], 192: p[0]}[w.n8] * 32 & 63 if w.axis else 0      # texture offset (half DU) that belongs to the wall
        w.endL = w.endR = SILHOUETTE; w.texL = w.texR = tex; w.pillar = False
        return w
    for si, (name, fl, ce, tex, _, *ov) in enumerate(polys):
        pts = outline[si]; n = len(pts); s = Sector()
        s.name, s.floor, s.ceil, s.tex, s.poly, s.walls, s.pillars, s.real, s.door = name, fl, ce, tex, pts, [], [], si, False
        ov = ov[0] if ov else {}; ends = {p for h in holes[si] for p in h}
        for i in range(n):
            a, b, c = pts[i], pts[(i + 1) % n], pts[(i + 2) % n]
            assert _cross(a, b, c) <= 0, f"sector {name} not convex at {b}"
            on = [p for p in ends if p not in (a, b) and _cross(a, p, b) == 0 and
                  0 < (p[0]-a[0])*(b[0]-a[0]) + (p[1]-a[1])*(b[1]-a[1]) < (b[0]-a[0])**2 + (b[1]-a[1])**2]
            on.sort(key=lambda p: (p[0]-a[0])**2 + (p[1]-a[1])**2)
            ch = [a] + on + [b]
            for p, q in zip(ch, ch[1:]):
                w = wall(p, q, ov.get((p, q), ov.get((q, p), tex))); s.walls.append(w); w.nb = holes[si].get((p, q), -1)
                assert (p, q) not in edges, f"edge {p}-{q} used twice ({name})"
                edges[p, q] = (si, w)
        secs.append(s)
    same = lambda a, b: secs[a].floor == secs[b].floor and secs[a].ceil == secs[b].ceil
    # classify wall ends: walk around the vertex through open portals until a solid wall is met
    def walk(si, w, right):
        s = secs[si]; ws = s.walls; i = ws.index(w); cur = si
        for _ in range(12):
            n = ws[(i + 1) % len(ws)] if right else ws[(i - 1) % len(ws)]
            if n.nb < 0: return n, cur
            t = secs[n.nb]; back = edges[n.q, n.p][1]; cur = n.nb; ws = t.walls; i = ws.index(back)
        return None, cur
    for si, s in enumerate(secs):
        for w in s.walls:
            for right in (True, False):
                n, _ = walk(si, w, right); kind = SILHOUETTE; tx = w.tex
                if n:
                    cr = _cross(w.p, w.q, n.q) if right else _cross(n.p, n.q, w.q)
                    tx = n.tex; kind = FLUSH if cr == 0 and n.tex == w.tex else CORNER if cr <= 0 else SILHOUETTE
                if right: w.endR, w.texR = kind, tx
                else: w.endL, w.texL = kind, tx
    for sname, tex, pts in pillars:
        s = next(x for x in secs if x.name == sname); pts = _cw(pts)[::-1]; n = len(pts); P = []
        for i in range(n):
            w = wall(pts[i], pts[(i + 1) % n], tex); w.pillar = True; P.append(w)
        s.pillars.append(P)
    for s in secs:                                                        # two pillars: a line x = sep or y = sep between them decides which one is nearer
        assert len(s.pillars) <= 2; s.paxis = s.psep = 0
        if len(s.pillars) == 2:
            lim = [[(min(w.p[k] for w in P), max(w.p[k] for w in P)) for k in (0, 1)] for P in s.pillars]
            for k in (0, 1):
                a, b = lim[0][k], lim[1][k]
                if b[1] <= a[0]: s.pillars.reverse(); a, b = b, a
                if a[1] <= b[0]: s.paxis, s.psep = k, a[1]; break
            else: raise ValueError(f"pillars overlap in {s.name}")
    return vlist, secs

def inside(poly, x, y):
    return all((b[0]-a[0])*(y-a[1]) - (b[1]-a[1])*(x-a[0]) <= 0 for a, b in zip(poly, poly[1:] + poly[:1]))
def locate(secs, x, y):
    for i, s in enumerate(secs):
        if inside(s.poly, x, y): return i
    return -1

TEST = [
    ("hall",     0, 32, "tech",  [(10, 40), (40, 40), (44, 44), (44, 60), (40, 64), (10, 64)]),
    ("door",     0, 22, "door",  rect(44, 48, 46, 56)),
    ("corr",     0, 24, "brick", rect(46, 48, 58, 56)),
    ("st1",     -2, 24, "brick", rect(58, 48, 60, 56)),
    ("st2",     -4, 24, "brick", rect(60, 48, 62, 56)),
    ("st3",     -6, 24, "brick", rect(62, 48, 64, 56)),
    ("pit",     -8, 24, "brick", [(64, 48), (72, 36), (88, 36), (96, 48), (96, 56), (88, 68), (72, 68), (64, 56)]),
    ("ledge",    2, 24, "comp",  rect(72, 68, 88, 76)),
    ("exit",    -8, 16, "tech",  rect(96, 48, 100, 56)),
    ("far",     -8, 20, "comp",  rect(100, 40, 124, 64)),
]
TEST_PILLARS = [("hall", "comp", rect(28, 56, 31, 59)), ("hall", "comp", rect(28, 45, 31, 48)), ("pit", "tech", rect(78, 50, 82, 54))]
