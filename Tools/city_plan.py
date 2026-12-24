"""Step 1 of the city. Turn the Singapore map into a list of buildings, roads and water around the chase. Plain Python, no Unreal or Blender.
Reads ArtSource/City/*.json and Saved/Chase/plan.json, writes Saved/Chase/city.json. All sizes in metres, in the level's own axes."""
import json, math, os, random, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CITY = os.path.join(ROOT, 'ArtSource', 'City')
LAT, LON = 1.2835, 103.853              # middle of the map
TURN, SHIFT = 10, (-400, -300)          # how the route lies on the map: most towers close by, fewest empty stretches
CLEAR = 30                              # no map building comes nearer to the running line than this
NEAR = 130                              # buildings this close get their own model, the rest are joined into tiles
FLOOR = 3.6
random.seed(5)

plan = json.load(open(os.path.join(ROOT, 'Saved', 'Chase', 'plan.json')))
line = [(0.0, 0.0)] + [tuple(p) for q in plan for p in (q['near'], q['far'])]
last = plan[-1]; a = math.radians(last['yaw'])
line.append((last['far'][0] + 90 * math.cos(a), last['far'][1] + 90 * math.sin(a)))
mids = []
for q in plan:
    (x1, y1), (x2, y2) = q['from'], q['far']; mids += [(x1 + (x2 - x1) * k / 3, y1 + (y2 - y1) * k / 3) for k in range(3)]
CX, CY = sum(p[0] for p in mids) / len(mids), sum(p[1] for p in mids) / len(mids)
C, S = math.cos(math.radians(TURN)), math.sin(math.radians(TURN))

def place(g):
    """Map degrees to the level: x north, y east, then turned so the route lies on it."""
    n = (g['lat'] - LAT) * 110574 - SHIFT[0]; e = (g['lon'] - LON) * 111320 * math.cos(math.radians(LAT)) - SHIFT[1]
    return n * C + e * S + CX, -n * S + e * C + CY
def number(s): return float((re.findall(r'[\d.]+', s or '') or ['0'])[0])
def area(p): return sum(p[i - 1][0] * p[i][1] - p[i][0] * p[i - 1][1] for i in range(len(p))) / 2
def middle(p): return sum(q[0] for q in p) / len(p), sum(q[1] for q in p) / len(p)
def inside(pt, p):
    hit = False
    for i in range(len(p)):
        (x1, y1), (x2, y2) = p[i - 1], p[i]
        if (y1 > pt[1]) != (y2 > pt[1]) and pt[0] < (x2 - x1) * (pt[1] - y1) / (y2 - y1) + x1: hit = not hit
    return hit
def to_seg(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]; t = max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / ((dx * dx + dy * dy) or 1)))
    return math.hypot(p[0] - a[0] - dx * t, p[1] - a[1] - dy * t)
def off_route(p): return min(to_seg(p, a, b) for a, b in zip(line, line[1:]))
def shape_off_route(p):
    d = min(off_route(q) for q in p)
    for i in range(len(p)): d = min(d, min(to_seg(q, p[i - 1], p[i]) for q in line))
    return 0 if any(inside(q, p) for q in line) else d
def tidy(p):
    """Drop repeated points, tiny edges and points on a straight line."""
    p = p[:-1] if math.dist(p[0], p[-1]) < 0.01 else p; again = True
    while again and len(p) > 3:
        again = False
        for i in range(len(p)):
            a, b, c = p[i - 1], p[i], p[(i + 1) % len(p)]
            if math.dist(a, b) < 1.0 or to_seg(b, a, c) < 0.25: p = p[:i] + p[i + 1:]; again = True; break
    return p if area(p) > 0 else p[::-1]

world = json.load(open(os.path.join(CITY, 'singapore_cbd_osm.json'), encoding='utf8'))['elements']
raw = []
for e in world:
    t = e.get('tags', {}); rings = [e['geometry']] if 'geometry' in e else [m['geometry'] for m in e.get('members', []) if m.get('role') == 'outer' and 'geometry' in m]
    for r in rings:
        if len(r) < 4: continue
        p = tidy([place(g) for g in r])
        if len(p) < 3 or abs(area(p)) < 40: continue
        tall = number(t.get('height')) or number(t.get('building:levels')) * FLOOR
        raw.append({'p': p, 'h': tall, 'base': number(t.get('min_height')), 'part': 'building:part' in t, 'name': t.get('name', ''), 'kind': t.get('building', '')})
parts = [b for b in raw if b['part']]
keep, dropped = [], 0
for b in raw:
    if not b['part'] and b['h'] > 20 and sum(inside(middle(q['p']), b['p']) for q in parts) >= 2: continue      # its parts are drawn instead
    big = abs(area(b['p']))
    if not b['h']: b['h'] = random.choice((10.8, 14.4)) if big < 500 else random.uniform(18, 40)
    if b['h'] - b['base'] < 3: continue
    d = shape_off_route(b['p'])
    if d < CLEAR: dropped += 1; continue
    if d > 1100: continue
    b['d'] = d; keep.append(b)

# Where the map leaves an empty stretch beside the route, add towers like its neighbours.
def free(p, gap=9):
    for b in keep:
        if math.dist(middle(b['p']), middle(p)) > 160: continue
        if any(inside(q, b['p']) for q in p) or any(inside(q, p) for q in b['p']): return False
        if min(min(to_seg(q, b['p'][i - 1], b['p'][i]) for i in range(len(b['p']))) for q in p) < gap: return False
    return True
filled = 0
for (x1, y1), (x2, y2) in zip(line, line[1:]):
    n = max(1, int(math.dist((x1, y1), (x2, y2)) / 24)); yaw = math.atan2(y2 - y1, x2 - x1)
    for k in range(n):
        for side in (-1, 1):
            for away in (CLEAR + 20, CLEAR + 75):
                w, l = random.uniform(22, 38), random.uniform(24, 42); off = side * (away + w / 2 + random.uniform(-6, 10))
                cx, cy = x1 + (x2 - x1) * k / n - math.sin(yaw) * off, y1 + (y2 - y1) * k / n + math.cos(yaw) * off; c, s = math.cos(yaw), math.sin(yaw)
                p = [(cx + u * c - v * s, cy + u * s + v * c) for u, v in ((-l / 2, -w / 2), (l / 2, -w / 2), (l / 2, w / 2), (-l / 2, w / 2))]
                d = shape_off_route(p)
                if d < CLEAR or not free(p): continue
                keep.append({'p': p, 'h': random.uniform(38, 95) if away < 60 else random.uniform(70, 190), 'base': 0, 'part': False, 'name': '', 'kind': 'filled', 'd': d}); filled += 1

roads, water = [], []
extra = os.path.join(CITY, 'singapore_cbd_roads_osm.json')
wide = {'motorway': 16, 'trunk': 15, 'primary': 14, 'secondary': 12, 'tertiary': 10, 'residential': 8, 'unclassified': 8}
for e in json.load(open(extra, encoding='utf8'))['elements']:
    t = e.get('tags', {})
    if 'highway' in t:
        roads.append({'p': [place(g) for g in e['geometry']], 'w': number(t.get('lanes')) * 3.4 or wide[t['highway'].replace('_link', '')], 'oneway': t.get('oneway') == 'yes', 'bridge': t.get('bridge', 'no') != 'no', 'tunnel': t.get('tunnel', 'no') != 'no'})
    else:
        for r in [e['geometry']] if 'geometry' in e else [m['geometry'] for m in e.get('members', []) if m.get('role') == 'outer' and 'geometry' in m]:
            p = [place(g) for g in r]
            if len(p) > 3: water.append({'p': p, 'closed': math.dist(p[0], p[-1]) < 0.5})
# --- where a road runs under a building: open the ground floors on columns (a void deck), or drop the building if it was only filled in -----------
DECK, SPACE = 7.2, 8.0                  # clear height, and metres between columns
widths = [int(m) for m in re.findall(r"^\s+\('\w+',\s*\d+,\s*\d+,\s*(\d+),", open(os.path.join(ROOT, 'Tools', 'build_chase.py')).read(), re.M)]
ground = [(a, b, r['w'] / 2) for r in roads if not r['tunnel'] for a, b in zip(r['p'], r['p'][1:])]
def deck(p, share=1.0, inner=True):
    """None if no road runs under this outline, otherwise where its columns, lift core and ceiling lights go."""
    x0, y0, x1, y1 = min(q[0] for q in p), min(q[1] for q in p), max(q[0] for q in p), max(q[1] for q in p); near_ = [(a, b, h) for a, b, h in ground if min(a[0], b[0]) - h - 9 < x1 and max(a[0], b[0]) + h + 9 > x0 and min(a[1], b[1]) - h - 9 < y1 and max(a[1], b[1]) + h + 9 > y0]
    def under(a, b, h):
        l = math.dist(a, b) or 1; nx, ny = (a[1] - b[1]) / l, (b[0] - a[0]) / l
        return any(inside((a[0] + (b[0] - a[0]) * s / l + nx * o * h * share, a[1] + (b[1] - a[1]) * s / l + ny * o * h * share), p) for s in [k * 1.5 for k in range(int(l / 1.5) + 1)] for o in (-1, -.5, 0, .5, 1))
    if not any(under(*g) for g in near_): return None
    clear = lambda q, room: all(to_seg(q, a, b) > h + room for a, b, h in near_); posts, turn = [], 1 if area(p) > 0 else -1
    for i in range(len(p)):                                      # along the edges, just inside them
        a, b = p[i - 1], p[i]; l = math.dist(a, b); n = max(1, round(l / SPACE)); ux, uy = (b[0] - a[0]) / l, (b[1] - a[1]) / l
        for k in range(n + 1): s = min(l - .9, max(.9, l * k / n)); posts.append((a[0] + ux * s - uy * turn * .9, a[1] + uy * s + ux * turn * .9))
    a, b = max(zip(p, p[1:] + p[:1]), key=lambda e: math.dist(*e)); yaw = math.atan2(b[1] - a[1], b[0] - a[0]); c, s = math.cos(yaw), math.sin(yaw); mx, my = middle(p); grid = [(mx + u * SPACE * c - v * SPACE * s, my + u * SPACE * s + v * SPACE * c) for u in range(-9, 10) for v in range(-4, 5)]
    edge = lambda q: min(to_seg(q, p[i - 1], p[i]) for i in range(len(p))); posts += [q for q in grid if inside(q, p) and edge(q) > 5]; out_ = []
    for q in posts:
        if inside(q, p) and clear(q, .9) and all(math.dist(q, o) > 3 for o in out_): out_.append(q)
    cores = [q for q in grid if inside(q, p) and edge(q) > 4.5 and clear(q, 14.5)]; core = min(cores, key=lambda q: math.dist(q, (mx, my))) if cores else None
    if core: out_ = [q for q in out_ if math.dist(q, core) > 5]
    lights = [(q[0] + SPACE / 2 * c, q[1] + SPACE / 2 * s) for q in grid]; return {'high': DECK, 'yaw': yaw, 'world': list(out_), 'posts': out_, 'core': core, 'lights': [q for q in lights if inside(q, p) and edge(q) > 2 and (not core or math.dist(q, core) > 5)]}
decks, solid = {}, []
for i, (q, w) in enumerate(zip(plan, widths)):
    a = math.radians(q['yaw']); c, s = math.cos(a), math.sin(a); blocks = [('Route_%02d' % i, (q['near'][0] + q['far'][0]) / 2, (q['near'][1] + q['far'][1]) / 2, q['len'], w)]
    if q['kind'][:4] == 'wall': u, v = -q['gap'] / 2, -13 if q['kind'] == 'wall_l' else 13; blocks.append(('Wall_%02d' % i, q['near'][0] + u * c - v * s, q['near'][1] + u * s + v * c, q['gap'] + 10, 16))
    for name, mx, my, l, w in blocks:
      p = [(mx + u * c - v * s, my + u * s + v * c) for u, v in ((-l / 2, -w / 2), (l / 2, -w / 2), (l / 2, w / 2), (-l / 2, w / 2))]; solid.append(p); d = deck(p)
      if d:                                                        # these are modelled lying straight around their own middle
        to = lambda q: ((q[0] - mx) * c + (q[1] - my) * s, -(q[0] - mx) * s + (q[1] - my) * c); d.update(yaw=d['yaw'] - a, core=d['core'] and to(d['core']), posts=[to(q) for q in d['posts']]); decks[name] = d
off = 0
for b in keep:
    if b['d'] >= NEAR and b['kind'] != 'filled': continue
    d = deck(b['p'], 1.0 if b['kind'] == 'filled' else .6)
    if d and b['kind'] == 'filled': b['off'] = True; off += 1
    elif d and b['h'] > 16 and b['base'] < 1: b['deck'] = d
print('decks: chase', len(decks), sorted(decks), 'others', sum('deck' in b for b in keep), 'filled towers taken off roads', off)
out = {'decks': decks, 'solid': solid, 'buildings': keep, 'roads': [r for r in roads if not r['tunnel']], 'water': water, 'route': plan, 'line': line, 'near': NEAR}
json.dump(out, open(os.path.join(ROOT, 'Saved', 'Chase', 'city.json'), 'w'))
print('buildings', len(keep), 'near', sum(b['d'] < NEAR for b in keep), 'filled in', filled, 'left out for the route', dropped, 'tallest', max(b['h'] for b in keep), 'roads', len(out['roads']), 'water', len(water), 'closed', sum(w['closed'] for w in water))
