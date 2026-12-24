"""Step 2 of the city. Turn the map's roads into a real street network. Plain Python, no Unreal or Blender. Run after city_plan.py.
Reads the road map and Saved/Chase/city.json, writes Saved/Chase/streets.json: carriageways, junctions, painted markings, traffic lights,
the lanes the cars drive (AChaseTraffic), the water, and where everything that lines a street stands. Metres, in the level's own axes: x north, y east."""
import json, math, os, random, time
from collections import defaultdict
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); T0 = time.time()
exec(open(os.path.join(HERE, 'city_plan.py'), encoding='utf8').read().split('world = json.load')[0])        # place(), inside(), to_seg(), off_route() and the route
city = json.load(open(os.path.join(ROOT, 'Saved', 'Chase', 'city.json'))); rng = random.Random(21)
LW, GUTTER = 3.3, 0.45                  # width of a lane, and what is left between the outer lanes and the kerb
WALK = 3.0                              # a pedestrian crossing is this deep
RAISED, SLOPE = 7.0, 0.05               # height of a flyover, and how steeply roads climb to it
PAVE = 11.0                             # pavement and planting beside the road
CLASS = {'motorway': 5, 'trunk': 4, 'primary': 4, 'secondary': 3, 'tertiary': 2, 'residential': 1, 'unclassified': 1}

# --- the road map as nodes and pieces -----------------------------------------------------------------
P, segs = {}, []                        # segs: from node, to node, way
ways = [e for e in json.load(open(os.path.join(CITY, 'singapore_cbd_roads_osm.json'), encoding='utf8'))['elements'] if 'highway' in e.get('tags', {}) and e['tags'].get('tunnel', 'no') == 'no']
for i, e in enumerate(ways):
    t = e['tags']; ns, gs = e['nodes'], e['geometry']; kind = t['highway'].replace('_link', '')
    if t.get('oneway') == '-1': ns, gs = ns[::-1], gs[::-1]
    one = t.get('oneway') in ('yes', '-1') or kind == 'motorway'; n = int(number(t.get('lanes'))) or (2 if kind != 'residential' or not one else 1)
    ahead = n if one else int(number(t.get('lanes:forward'))) or max(1, n // 2); back = 0 if one else int(number(t.get('lanes:backward'))) or max(1, n - ahead)
    turns = lambda k: [q.split(';') for q in t[k].split('|')] if k in t else None
    e['road'] = {'ahead': ahead, 'back': back, 'cls': CLASS[kind], 'link': '_link' in t['highway'], 'name': t.get('name', ''), 'turn': turns('turn:lanes') if one else turns('turn:lanes:forward'), 'turn_back': turns('turn:lanes:backward'), 'bus': 'lanes:bus' in t or 'busway:left' in t, 'layer': int(t.get('layer', 0)), 'bridge': 'bridge' in t}
    for q, g in zip(ns, gs): P[q] = place(g)
    segs += [(a, b, i) for a, b in zip(ns, ns[1:]) if math.dist(P[a], P[b]) > .05]
touch = defaultdict(list)
for k, (a, b, w) in enumerate(segs): touch[a].append(k); touch[b].append(k)

class Grid:
    """Finds what lies near a point without looking at everything."""
    def __init__(self, size=40): self.size, self.cells = size, defaultdict(list)
    def add(self, thing, x0, y0, x1, y1):
        for i in range(math.floor(x0 / self.size), math.floor(x1 / self.size) + 1):
            for j in range(math.floor(y0 / self.size), math.floor(y1 / self.size) + 1): self.cells[i, j].append(thing)
    def at(self, p): return self.cells.get((math.floor(p[0] / self.size), math.floor(p[1] / self.size)), ())

# --- flyovers: a road that crosses over another is lifted, and the roads that lead to it climb -------------------
def cross(p, q, r, s):
    d = lambda a, b, c: (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]); return d(p, q, r) * d(p, q, s) < 0 and d(r, s, p) * d(r, s, q) < 0
grid, Z, todo = Grid(60), defaultdict(float), []
for k, (a, b, w) in enumerate(segs): p, q = P[a], P[b]; grid.add(k, min(p[0], q[0]), min(p[1], q[1]), max(p[0], q[0]), max(p[1], q[1]))
for c in grid.cells.values():
    for u in c:
        for v in c:
            (a, b, w), (d, e, x) = segs[u], segs[v]
            if ways[w]['road']['layer'] > ways[x]['road']['layer'] and len({a, b, d, e}) == 4 and cross(P[a], P[b], P[d], P[e]): todo += [(RAISED * ways[w]['road']['layer'], a), (RAISED * ways[w]['road']['layer'], b)]
while todo:
    todo.sort(); h, n = todo.pop()
    if h <= Z[n] or h <= 0: continue
    Z[n] = h
    for k in touch[n]: a, b, w = segs[k]; m = b if a == n else a; todo.append((h - SLOPE * math.dist(P[a], P[b]), m))

# --- join the pieces into carriageways that run from junction to junction ------------------------------------------
def road(k): return ways[segs[k][2]]['road']
def through(n):
    """At this node one road simply goes on."""
    if len(touch[n]) != 2: return False
    a, b = touch[n]; one = lambda k: road(k)['back'] == 0
    if one(a) != one(b) or road(a)['link'] != road(b)['link']: return False
    if one(a): return (segs[a][1] == n) != (segs[b][1] == n)
    return True
left, chains = set(range(len(segs))), []
def follow(k, n):
    """All pieces after piece k, leaving by node n."""
    out = []
    while through(n):
        m = [q for q in touch[n] if q != k][0]
        if m not in left: break
        left.discard(m); a, b, _ = segs[m]; back = b == n; n = a if back else b; out.append((m, back, n)); k = m
    return out
for k in range(len(segs)):
    if k not in left: continue
    left.discard(k); a, b, _ = segs[k]; fore = follow(k, b); aft = follow(k, a)
    run = [(q, not back) for q, back, _ in reversed(aft)] + [(k, False)] + [(q, back) for q, back, _ in fore]; nodes = [aft[-1][2] if aft else a]; bits = []
    for q, back in run: x, y, _ = segs[q]; nodes.append(x if back else y); r = road(q); bits.append((r['back'], r['ahead'], r, True) if back else (r['ahead'], r['back'], r, False))
    chains.append({'n': nodes, 'bits': bits})

def bend(p, i): a, b, c = p[i - 1], p[i], p[i + 1]; u, v = math.atan2(b[1] - a[1], b[0] - a[0]), math.atan2(c[1] - b[1], c[0] - b[0]); return abs((v - u + math.pi) % math.tau - math.pi)
class Road:
    """A carriageway: points every few metres, each with its height and its lanes ahead (a) and back (b)."""
    def __init__(self, c):
        self.a_node, self.b_node = c['n'][0], c['n'][-1]; raw = [P[n] for n in c['n']]; r = max((b[2] for b in c['bits']), key=lambda q: q['cls']); self.cls, self.link, self.name = r['cls'], r['link'], r['name']; self.bus = r['bus']; self.one = c['bits'][0][1] == 0
        self.turn, self.turn_back = (c['bits'][-1][2]['turn_back' if c['bits'][-1][3] else 'turn']), (c['bits'][0][2]['turn' if c['bits'][0][3] else 'turn_back'])
        self.p, self.s, self.z, self.fa, self.fb = [], [], [], [], []; run = 0.0
        for i in range(len(raw) - 1):
            a, b = raw[i], raw[i + 1]; l = math.dist(a, b); n = max(1, math.ceil(l / 5)); za, zb = Z[c['n'][i]], Z[c['n'][i + 1]]
            for k in range(n + (i == len(raw) - 2)): t = k / n; self.p.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)); self.s.append(run + l * t); self.z.append(za + (zb - za) * t); self.fa.append(float(c['bits'][i][0])); self.fb.append(float(c['bits'][i][1]))
            run += l
        self.long = run; self.lanes = (min(b[0] for b in c['bits']), min(b[1] for b in c['bits'])); self.end = (int(c['bits'][-1][0]), int(c['bits'][-1][1])); self.begin = (int(c['bits'][0][0]), int(c['bits'][0][1]))
        for _ in range(2):                                       # corners of the map line become curves
            q = list(self.p)
            for i in range(1, len(q) - 1): q[i] = tuple((self.p[i - 1][k] + 2 * self.p[i][k] + self.p[i + 1][k]) / 4 for k in (0, 1))
            self.p = q
        for key in ('fa', 'fb', 'z'):                            # and a lane that starts or ends does it over some 25 m
            f = getattr(self, key); setattr(self, key, [sum(v for v, s in zip(f, self.s) if abs(s - t) <= 13) / sum(abs(s - t) <= 13 for s in self.s) for t in self.s] if key != 'z' else f)
        self.w = [(a + b) * LW + 2 * GUTTER for a, b in zip(self.fa, self.fb)]; self.up = max(self.z) > .3
    def at(self, s, off=0.0):
        """Point, height and heading s metres along, off metres to the right of the middle."""
        s = max(0.0, min(self.long, s)); i = 0; lo, hi = 0, len(self.s) - 1
        while hi - lo > 1: m = (lo + hi) // 2; lo, hi = (m, hi) if self.s[m] <= s else (lo, m)
        l = self.s[hi] - self.s[lo] or 1; t = (s - self.s[lo]) / l; (x0, y0), (x1, y1) = self.p[lo], self.p[hi]; yaw = math.atan2(y1 - y0, x1 - x0); mix = lambda f: f[lo] + (f[hi] - f[lo]) * t
        a0, a1 = self.head(lo), self.head(hi); nx, ny = -math.sin(a0) * (1 - t) - math.sin(a1) * t, math.cos(a0) * (1 - t) + math.cos(a1) * t; q = math.hypot(nx, ny) or 1
        return (x0 + (x1 - x0) * t + nx / q * off, y0 + (y1 - y0) * t + ny / q * off), mix(self.z), yaw, mix(self.fa), mix(self.fb)
    def head(self, i): a, b = self.p[max(0, i - 1)], self.p[min(len(self.p) - 1, i + 1)]; return math.atan2(b[1] - a[1], b[0] - a[0])
    def half(self, s): _, _, _, a, b = self.at(s); return (a + b) * LW / 2 + GUTTER
    def lane(self, s, k, back=False):
        """How far right of the middle lane k lies, counted from the left-hand kerb of those who drive in it."""
        _, _, _, a, b = self.at(s); n = a + b; return (n / 2 - k - .5) * LW if back else (k + .5 - n / 2) * LW
R = [Road(c) for c in chains]; strips = Grid(30)
for i, r in enumerate(R):
    for k in range(len(r.p) - 1): a, b = r.p[k], r.p[k + 1]; m = max(r.w[k], r.w[k + 1]) / 2 + PAVE + 2; strips.add((i, k), min(a[0], b[0]) - m, min(a[1], b[1]) - m, max(a[0], b[0]) + m, max(a[1], b[1]) + m)
def on_road(p, skip=(), more=0.0, z=0.0):
    """Is this point on a carriageway at about this height?"""
    for i, k in strips.at(p):
        r = R[i]
        if i in skip or abs(r.z[k] - z) > 3: continue
        if to_seg(p, r.p[k], r.p[k + 1]) < (r.w[k] + r.w[k + 1]) / 4 + more: return True
    return False

# --- junctions ------------------------------------------------------------------------------------------------
ends = defaultdict(list)                # node: (road, which end)
for i, r in enumerate(R): ends[r.a_node].append((i, 0)); ends[r.b_node].append((i, 1))
def out_of(i, e):
    """Heading of road i as it leaves the junction at its end e, seen 9 m out."""
    r = R[i]; d = min(9, r.long); p, q = (r.at(0)[0], r.at(d)[0]) if e == 0 else (r.at(r.long)[0], r.at(r.long - d)[0]); return math.atan2(q[1] - p[1], q[0] - p[0])
swing = lambda a: (a + math.pi) % math.tau - math.pi
def crossing(n):
    """Do roads cross here, or does one only join or leave another?"""
    if len(ends[n]) < 3: return False
    h = [out_of(*e) for e in ends[n]]; k, m = max(((i, j) for i in range(len(h)) for j in range(i)), key=lambda q: abs(swing(h[q[0]] - h[q[1]])))
    return any(.6 < abs(swing(a - h[k])) < math.pi - .6 for i, a in enumerate(h) if i not in (k, m))
boss = {n: n for n in ends if crossing(n)}
def top(n):
    while boss[n] != n: n = boss[n]
    return n
for i, r in enumerate(R):                # the two halves of a wide road, and what lies between them, are one junction
    if r.a_node in boss and r.b_node in boss and r.long < 34: boss[top(r.a_node)] = top(r.b_node)
inner = {i for i, r in enumerate(R) if r.a_node in boss and r.b_node in boss and top(r.a_node) == top(r.b_node) and r.long < 60}
places_ = defaultdict(list)
for i, r in enumerate(R):
    if i in inner: continue
    for e, n in ((0, r.a_node), (1, r.b_node)): places_[top(n) if n in boss else n].append((i, e))
def clear(i, e):
    """How far from the end of road i its whole width is free of other roads."""
    r = R[i]; n = r.a_node if e == 0 else r.b_node; h = out_of(i, e); skip = {i}
    if n not in boss: skip |= {j for j, f in ends[n] if abs(swing(out_of(j, f) - h)) > 2.4}
    far = 0
    for s in range(0, int(min(45, r.long * .5)) + 1):
        w = r.half(s if e == 0 else r.long - s)
        if any(on_road(r.at(s if e == 0 else r.long - s, o * w)[0], skip, .4, r.z[0 if e == 0 else -1]) for o in (-.95, -.5, 0, .5, .95)): far = s + 1
    return far
free = {(i, e): clear(i, e) for i in range(len(R)) for e in (0, 1)}
lights, box = {}, {}                    # junction: does it have traffic lights
for n, q in places_.items():
    if n in boss: lights[n] = sum(R[i].cls >= 2 for i, _ in q) >= 2 and sum(R[i].cls >= 3 for i, _ in q) >= 1 and len(q) >= 3
def junction(i, e): n = R[i].a_node if e == 0 else R[i].b_node; return top(n) if n in boss else None

# --- paint --------------------------------------------------------------------------------------------------------
paint = {'white': [], 'yellow': []}     # flat shapes: lists of (x, y, z)
def bar(r, s0, s1, off, wide, colour='white', step=5.0):
    """A line along the road, off metres right of the middle: a number, or a function of s."""
    f = off if callable(off) else lambda s: off; n = max(1, math.ceil((s1 - s0) / step)); q = []
    for k in range(n + 1): s = s0 + (s1 - s0) * k / n; (a, z, *_), (b, *_) = r.at(s, f(s) - wide / 2), r.at(s, f(s) + wide / 2); q.append((a, b, z))
    for (a, b, z), (c, d, y) in zip(q, q[1:]): paint[colour].append([(*a, z), (*b, z), (*d, y), (*c, y)])
def dashes(r, s0, s1, off, wide, on=3.0, gap=6.0, colour='white'):
    s = s0
    while s + on <= s1: bar(r, s, s + on, off, wide, colour, 3); s += on + gap
def across(r, s, deep, o0, o1, colour='white'):
    a, z, *_ = r.at(s - deep / 2, o0); b = r.at(s - deep / 2, o1)[0]; c = r.at(s + deep / 2, o1)[0]; d = r.at(s + deep / 2, o0)[0]; paint[colour].append([(*a, z), (*b, z), (*c, z), (*d, z)])
def arrow(r, s, off, turns, back):
    """A lane arrow 4 m long: a stem, and a head for each way the lane may go."""
    d = -1 if back else 1
    def put(shape): paint['white'].append([(*r.at(s + d * u, off + d * v)[0], r.at(s)[1]) for u, v in shape])
    turns = {'left' if 'left' in t else 'right' if 'right' in t else 'through' for t in turns}; side = [q for q in ('left', 'right') if q in turns]; go = 'through' in turns or not side
    put([(-2, -.08), (-2, .08), (.9 if go else .55, .08), (.9 if go else .55, -.08)])
    if go: put([(.9, -.32), (.9, .32), (2.1, 0)])
    for q in side:
        m = -1 if q == 'left' else 1; b = -.3 if go else .4; put([(b, .08 * m), (b + .16, .08 * m), (b + .42, .48 * m), (b + .26, .48 * m)]); put([(b - .02, .46 * m), (b + .70, .46 * m), (b + .42, .98 * m)])
stops, crossings = {}, []
for i, r in enumerate(R):
    if i in inner: continue
    c0, c1 = free[i, 0], free[i, 1]; j0, j1 = junction(i, 0), junction(i, 1); room_ = r.long - c0 - c1
    lines = [0.0, r.long]                # where the painted part of the road begins and ends
    for e, c, j in ((0, c0, j0), (1, c1, j1)):
        if j is None: lines[e] = c if e == 0 else r.long - c; continue
        d = 1 if e == 0 else -1; edge = c + .6 if e == 0 else r.long - c - .6; h = r.half(edge)
        if room_ > 26:                                          # a crossing for people, then the stop line
            if lights[j]:
                for q in (0, WALK):
                    o = -h + .3
                    while o < h - .3: across(r, edge + d * q, .15, o, min(h - .2, o + .5)); o += .9
            elif r.cls >= 2:
                o = -h + .35
                while o < h - .5: across(r, edge + d * WALK / 2, WALK, o, o + .55); o += 1.1
            crossings.append((i, edge, d, h, bool(lights[j]))); stop = edge + d * (WALK + 1.6)
        else: stop = edge + d * .6
        lines[e] = stop; a, b = (r.fa[-1], 0) if e == 1 else (0, r.fb[0]); n = r.fa[0 if e == 0 else -1] + r.fb[0 if e == 0 else -1]
        if e == 1: across(r, stop, .3, -n / 2 * LW + .1, (r.fa[-1] - n / 2) * LW - .15)
        elif not r.one: across(r, stop, .3, (r.fa[0] - n / 2) * LW + .15, n / 2 * LW - .1)
        stops[i, e] = stop
    s0, s1 = lines
    if s1 - s0 < 6: continue
    near = [min(28, (s1 - s0) * .4) if j is not None else 0 for j in (j0, j1)]; na, nb = r.lanes
    split = lambda s: r.lane(s, 0) + (r.at(s)[3] - .5) * LW
    for k in range(1, na):                                      # between the lanes that go ahead: broken, and unbroken before a stop line
        f = lambda s, k=k: r.lane(s, k) - LW / 2; m = s1 - near[1]; dashes(r, s0 + 1, m, f, .12)
        if near[1] and s1 - m > 3: bar(r, m, s1 - .2, f, .12)
    for k in range(1, nb):
        f = lambda s, k=k: r.lane(s, k, True) + LW / 2; m = s0 + near[0]; dashes(r, m, s1 - 1, f, .12)
        if near[0] and m - s0 > 3: bar(r, s0 + .2, m, f, .12)
    if not r.one:
        for o in (-.13, .13) if r.cls >= 2 else (0,):
            if r.cls >= 2: bar(r, s0, s1, lambda s, o=o: split(s) + o, .1)
            else: dashes(r, s0, s1, lambda s: split(s), .1, 2.0, 4.0)
    for side in (-1, 1):                                        # two yellow lines along the kerb: no stopping
        for o in (.22, .42):
            if r.cls < 5: run = [s for s in [s0 + k * 2.0 for k in range(int((s1 - s0) / 2) + 1)]]; start = None
            else: bar(r, s0, s1, lambda s: side * (r.half(s) - .3), .15); break
            for s in run + [None]:
                good = s is not None and not on_road(r.at(s, side * (r.half(s) + .5))[0], {i}, 0, r.at(s)[1])
                if good and start is None: start = s
                if not good and start is not None:
                    if prev - start > 3: bar(r, start, prev, lambda s, o=o: side * (r.half(s) - o), .09, 'yellow')
                    start = None
                prev = s
    if r.bus and r.one and na >= 3 and r.cls >= 3 and s1 - s0 > 60: bar(r, s0 + 2, s1 - near[1] - 25, lambda s: r.lane(s, 1) - LW / 2 - .22, .15, 'yellow')
    for e, turns, n, back in ((1, r.turn, r.end[0], False), (0, r.turn_back, r.begin[1], True)):
        if junction(i, e) is None or n == 0 or s1 - s0 < 24: continue
        if not turns or len(turns) != n: turns = None
        for k in range(n):
            t = turns[k] if turns else None
            if t is None or not [q for q in t if q not in ('', 'none')]: continue
            for far in (9, 34):
                if far + 8 < s1 - s0: s = s1 - far if e == 1 else s0 + far; arrow(r, s, r.lane(s, k, back), t, back)

# --- lanes to drive in, and the ways across each junction -------------------------------------------------------------
lanes_, into, outof = [], defaultdict(list), defaultdict(list)      # a lane: points, speed, which signal stops it, where it leads
def add_lane(pts, speed, kind, **more): lanes_.append(dict({'p': [[round(v, 2) for v in q] for q in pts], 'v': speed, 'kind': kind, 'next': [], 'odds': [], 'light': -1}, **more)); return len(lanes_) - 1
for i, r in enumerate(R):
    if i in inner: continue
    fast = {5: 19.0, 4: 14.0, 3: 13.0, 2: 11.0, 1: 8.0}[r.cls]
    for back in (False, True):
        n = r.lanes[1 if back else 0]
        for k in range(n):
            cut = {}
            for e in (0, 1):
                leaving = (e == 1) != back; j = junction(i, e); c = free[i, e]
                cut[e] = abs(stops[i, e] - (0 if e == 0 else r.long)) + 1.0 if leaving and (i, e) in stops else min(r.long * .3, c + 2) if j is not None else min(r.long * .3, max(c, 6 if len(ends[r.a_node if e == 0 else r.b_node]) > 1 else 0))
            s0, s1 = cut[0], r.long - cut[1]
            if s1 - s0 < 4: s0, s1 = r.long * .4, max(r.long * .6, r.long * .4 + 1)
            m = max(2, math.ceil((s1 - s0) / 5) + 1); ss = [s0 + (s1 - s0) * q / (m - 1) for q in range(m)]; ss = ss[::-1] if back else ss
            pts = []
            for s in ss: p, z, *_ = r.at(s, r.lane(s, k, back)); pts.append((*p, z))
            l = add_lane(pts, fast, 'road', road=i, k=k, n=n); a, b = ((r.b_node, 1), (r.a_node, 0)) if not back else ((r.a_node, 0), (r.b_node, 1))
            into[top(a[0]) if a[0] in boss else a[0]].append((l, i, a[1])); outof[top(b[0]) if b[0] in boss else b[0]].append((l, i, b[1]))
head = lambda l, end: (lambda p, q: math.atan2(q[1] - p[1], q[0] - p[0]))(*(lanes_[l]['p'][-2:] if end else lanes_[l]['p'][:2]))
def curve(l, m):
    a, b = lanes_[l]['p'][-1], lanes_[m]['p'][0]; d = math.dist(a, b) * .42; u, v = head(l, True), head(m, False); c1, c2 = (a[0] + d * math.cos(u), a[1] + d * math.sin(u)), (b[0] - d * math.cos(v), b[1] - d * math.sin(v)); n = max(3, math.ceil(math.dist(a, b) / 2)); out = []
    for q in range(n + 1): t = q / n; s = 1 - t; out.append((*(s ** 3 * a[k] + 3 * s * s * t * c1[k] + 3 * s * t * t * c2[k] + t ** 3 * b[k] for k in (0, 1)), a[2] + (b[2] - a[2]) * t))
    return out
signals = []                            # one for each approach: junction cycle, when it turns green, for how long
for n in list(into):
    ways_in, ways_out = defaultdict(list), defaultdict(list)
    for l, i, e in into[n]: ways_in[i, e].append(l)
    for l, i, e in outof[n]: ways_out[i, e].append(l)
    phases = []
    for key, ls in sorted(ways_in.items()):
        ls.sort(key=lambda l: lanes_[l]['k']); h = head(ls[0], True)
        if n in boss and len(ways_in) > 1:
            mates = [q for q in phases if abs(swing(q[0] - h)) < .45]
            if mates: phase = mates[0]
            else: phase = [h, []]; phases.append(phase)
            phase[1] += ls
        fits = []
        for out_key, os_ in ways_out.items():
            if out_key[0] == key[0] and len(ways_out) > 1: continue
            os_.sort(key=lambda l: lanes_[l]['k']); a = lanes_[ls[0]]['p'][-1]; b = lanes_[os_[0]]['p'][0]; turn = swing(head(os_[0], False) - h)
            if abs(turn) < 2.5: fits.append((turn, os_))
        if not fits: continue
        main = min(fits, key=lambda q: abs(q[0]))
        for turn, os_ in fits:
            straight = abs(turn) < .65 or (turn, os_) == main and abs(turn) < .9
            pairs = []
            if straight:
                shift = 0 if len(ls) <= len(os_) else None; share = [q for q in fits if abs(q[0]) < .65]
                if len(share) > 1:                              # the road forks: the lanes on that side take that branch
                    share.sort(key=lambda q: q[0]); before = sum(len(q[1]) for q in share[:[q[1] for q in share].index(os_)]); total = sum(len(q[1]) for q in share); base = before if total <= len(ls) else round(before * (len(ls) - len(os_)) / max(1, total - len(os_)))
                    pairs = [(ls[min(len(ls) - 1, max(0, base + q))], os_[q]) for q in range(len(os_))]
                else: pairs = [(l, os_[min(len(os_) - 1, k)]) if len(ls) <= len(os_) else (l, os_[round(k * (len(os_) - 1) / max(1, len(ls) - 1))]) for k, l in enumerate(ls)]
            else: pairs = [(ls[0], os_[0])] if turn < 0 else [(ls[-1], os_[-1])]
            for l, m in dict.fromkeys(pairs):
                c = add_lane(curve(l, m), 6.5 if not straight else lanes_[l]['v'] * .85, 'turn'); lanes_[c]['next'] = [m]; lanes_[c]['odds'] = [1]; lanes_[l]['next'].append(c); lanes_[l]['odds'].append(1.0 if straight else .3)
        for l in ls:                                            # never leave a lane with nowhere to go
            if not lanes_[l]['next']: m = main[1][min(len(main[1]) - 1, lanes_[l]['k'])]; c = add_lane(curve(l, m), 6.5, 'turn'); lanes_[c]['next'] = [m]; lanes_[c]['odds'] = [1]; lanes_[l]['next'].append(c); lanes_[l]['odds'].append(1.0)
    if len(phases) > 1:
        size = max(math.dist(lanes_[phases[0][1][0]]['p'][-1][:2], lanes_[q[1][0]]['p'][-1][:2]) for q in phases[1:]); green = 13 if lights[n] else 7; gap = 3 + size / 11; cycle = len(phases) * (green + gap); start = rng.uniform(0, cycle)
        for k, (_, ls) in enumerate(phases):
            signals.append([round(cycle, 2), round((start + k * (green + gap)) % cycle, 2), green, bool(lights[n])])
            for l in ls: lanes_[l]['light'] = len(signals) - 1
poles = []                              # traffic lights: where, which way they face, which signal
for (i, e), stop in stops.items():
    mine = [l for l in lanes_ if l.get('road') == i and l['light'] >= 0 and (math.dist(l['p'][-1][:2], R[i].at(stop)[0]) < R[i].half(stop) + 4)]
    if not mine or not signals[mine[0]['light']][3]: continue
    r = R[i]; d = 1 if e == 1 else -1; h = r.half(stop); z = r.at(stop)[1]; yaw = r.at(stop)[2] + (0 if e == 1 else math.pi)
    for side in (-1, 1) if r.one and r.fa[-1] > 2 else (-1,): p = r.at(stop, d * side * (h + .7))[0]; not on_road(p, (), .2) and poles.append([round(p[0], 2), round(p[1], 2), round(z, 2), round(math.degrees(yaw), 1), mine[0]['light'], int(side < 0 and r.fa[-1 if e else 0] + r.fb[-1 if e else 0] > 2)])

# --- water: join the pieces of each shoreline until they close ---------------------------------------------------------
def rings(lines):
    lines, out = [list(q) for q in lines], []
    while lines:
        r = lines.pop(); again = True
        while again and math.dist(r[0], r[-1]) > .05:
            again = False
            for q in lines:
                for s in (q, q[::-1]):
                    if math.dist(s[0], r[-1]) < .05: r += s[1:]; lines.remove(q); again = True; break
                if again: break
        if len(r) > 3 and math.dist(r[0], r[-1]) < .05: out.append(r[:-1])
    return out
water, islands = [], []
for e in json.load(open(os.path.join(CITY, 'singapore_cbd_roads_osm.json'), encoding='utf8'))['elements']:
    t = e.get('tags', {})
    if 'highway' in t or t.get('natural') == 'coastline': continue
    if 'geometry' in e: water += rings([[place(g) for g in e['geometry']]])
    for role, into_ in (('outer', water), ('inner', islands)): into_ += rings([[place(g) for g in m['geometry']] for m in e.get('members', []) if m.get('role') == role and 'geometry' in m])
wet_grid = Grid(60)
for q in water: wet_grid.add(q, min(p[0] for p in q), min(p[1] for p in q), max(p[0] for p in q), max(p[1] for p in q))
def wet(p): return any(inside(p, q) for q in wet_grid.at(p)) and not any(inside(p, q) for q in islands)

sunk = 0                                # made-up towers may not stand in the water
for b in city['buildings']:
    if b['kind'] == 'filled' and not b.get('off') and any(wet(q) for q in b['p'] + [middle(b['p'])]): b['off'] = True; sunk += 1
json.dump(city, open(os.path.join(ROOT, 'Saved', 'Chase', 'city.json'), 'w'))
print('filled towers taken out of the water', sunk, 'chase blocks over water', [k for k, p in enumerate(city['solid']) if wet(middle(p))])

# --- what lines the streets --------------------------------------------------------------------------------------------
houses = Grid(40)
for k, p in enumerate(city['solid'] + [b['p'] for b in city['buildings'] if not b.get('off')]): houses.add(p, min(q[0] for q in p) - 12, min(q[1] for q in p) - 12, max(q[0] for q in p) + 12, max(q[1] for q in p) + 12)
def room(p):
    """Metres to the nearest building, 0 inside one."""
    best = 99
    for q in houses.at(p):
        if inside(p, q): return 0
        best = min(best, min(to_seg(p, q[i - 1], q[i]) for i in range(len(q))))
    return best
all_decks = list(city['decks'].values()) + [b['deck'] for b in city['buildings'] if 'deck' in b]; posts = Grid(10)
for d in all_decks:
    for q in d['world']: posts.add(q, q[0] - 6, q[1] - 6, q[0] + 6, q[1] + 6)
post = lambda p, far: any(math.dist(p, q) < far for q in posts.at(p))
class Spread(Grid):
    """Remembers where things stand, so they keep their distance."""
    def __init__(self): super().__init__(20)
    def ok(self, p, far): return all(math.dist(p, q) >= far for i in (-1, 0, 1) for j in (-1, 0, 1) for q in self.cells.get((math.floor(p[0] / 20) + i, math.floor(p[1] / 20) + j), ()))
    def note(self, p): self.add(p, *p, *p)
put, trees, lit, roofed, walks = {k: [] for k in ('tree', 'hedge', 'tropic', 'linkway', 'lamp')}, Spread(), Spread(), Spread(), []
order = sorted(range(len(R)), key=lambda i: min(off_route(p) for p in R[i].p[::4]))
for i in order:
    r = R[i]
    if i in inner or r.long < 16 or r.cls == 5: continue
    away = min(off_route(p) for p in r.p[::4])
    for side in (-1, 1):
        at = lambda s, o: r.at(s, side * (r.half(s) + o))[0]
        def dry(s): return not (r.at(s)[1] > .15 or any(on_road(at(s + v, o), {i}, .3) for v in (-1, 1) for o in (.6, 4, 8)) or any(wet(at(s, o)) for o in (1, 9)))
        s0, s1 = free[i, 0] + 5, r.long - free[i, 1] - 5; good = [s for s in [s0 + k * 1.5 for k in range(int(max(0, s1 - s0) / 1.5))] if dry(s)]; ok = set(good); yaw = lambda s: r.at(s)[2]
        turn = lambda s: round(math.degrees(yaw(s)), 1)
        linked = away < 260 and side == 1 and i % 2 == 0; k = 0
        for s in good:
            if (n := int((s - s0) / 1.5)) % 8 == 3:
                p = at(s, 2.4)
                if room(p) > 5 and trees.ok(p, 8.5): trees.note(p); put['tree'].append([*p, rng.uniform(0, 360), rng.uniform(.78, .95), rng.randrange(3), away])
            if n % 2 == 0 and room(at(s, 2.7)) >= 1 and not post(at(s, 2.7), 1.4):
                put['hedge'].append([*at(s, 2.7), turn(s) + rng.choice((0, 180)), 1, 0, away])
                if rng.random() < .6: put['tropic'].append([*at(s, 1.7), turn(s) + rng.choice((0, 180)), rng.uniform(.8, 1.05), 0, away])
            if n % 4 == 1:
                p = at(s, 1.0)
                if room(p) > 1.5 and lit.ok(p, 25) and trees.ok(p, 3): lit.note(p); put['lamp'].append([*p, turn(s) + (180 if side > 0 else 0), r.w[0], 0, away, *at(s, -.9)])
            if linked and n % 4 == 0 and room(at(s, 6.2)) >= 2.4 and roofed.ok(at(s, 6.2), 5.5): roofed.note(at(s, 6.2)); put['linkway'].append([*at(s, 6.2), turn(s), 1, 0, away])
        if away > 330: continue
        for off, way in ((8.9, 1), (9.9, -1)) if linked else ((5.4, 1), (6.6, -1), (8.2, 1)):
            run = []
            for s in good + [None]:
                fine = s is not None and (not run or s - run[-1] < 1.6) and room(at(s, off)) > .7 and not post(at(s, off), .95)
                if fine: run.append(s); continue
                a, b = (at(run[0], off), at(run[-1], off)) if run else ((0, 0), (0, 0))
                if len(run) > 8 and max(to_seg(at(q, off), a, b) for q in run) < .5: walks.append([[a, b][::way], round(math.dist(a, b), 1), away])
                run = [s] if s is not None else []

out = {'roads': [{'p': r.p, 'w': r.w, 'z': r.z, 'up': r.up, 'cls': r.cls, 'inner': i in inner} for i, r in enumerate(R)], 'paint': paint, 'lanes': [{k: l[k] for k in ('p', 'v', 'kind', 'next', 'odds', 'light')} for l in lanes_], 'signals': signals, 'poles': poles, 'water': water, 'islands': islands, 'put': put, 'walks': walks, 'pave': PAVE}
json.dump(out, open(os.path.join(ROOT, 'Saved', 'Chase', 'streets.json'), 'w'))
print('carriageways', len(R), 'km', round(sum(r.long for r in R) / 1000, 1), 'raised', sum(r.up for r in R), 'inner', len(inner), 'junctions', len(lights), 'with lights', sum(lights.values()), 'paint', {k: len(v) for k, v in paint.items()}, 'lanes', len(lanes_), 'dead ends', sum(not l['next'] for l in lanes_), 'signals', len(signals), 'poles', len(poles), 'water', len(water), 'islands', len(islands), {k: len(v) for k, v in put.items()}, 'walks', len(walks), 'seconds', round(time.time() - T0, 1))
