"""Step 4 of the city, run inside Blender without a window:  blender -b --factory-startup -P Tools/ground_model.py [-- look]
Cuts the whole ground of the map out of one sheet: asphalt, kerbs, paving, grass, and holes for the river and the bay with quay walls around them.
Reads Saved/Chase/streets.json and city.json, writes FBX tiles to Saved/Chase/Ground/ and ground.json. With "look" it also draws maps of it from above.
Heights in metres: asphalt 0, paving 0.15, water -1.6."""
import bpy, json, math, os, sys, time
from collections import defaultdict
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt, tessellate_polygon
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); OUT = os.path.join(ROOT, 'Saved', 'Chase', 'Ground'); os.makedirs(OUT, exist_ok=True); T0 = time.time()
S = json.load(open(os.path.join(ROOT, 'Saved', 'Chase', 'streets.json'))); city = json.load(open(os.path.join(ROOT, 'Saved', 'Chase', 'city.json')))
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
WIDE = (-1500.0, -2100.0, 4300.0, 3000.0)                        # all of the ground
KERB, WATER, BED, TILE, CORNER = .15, -1.6, -4.5, 320, 7.0       # CORNER: radius of the kerb at a junction
ROAD, PAVE, PLAZA, WET, LAND = range(5)
SLOTS = ['Asphalt', 'Paving', 'Plaza', 'Grass', 'Kerb', 'Quay', 'White', 'Yellow', 'Water', 'Steel']
ASPHALT, PAVING, PLAZA_, GRASS, KERB_, QUAY, WHITE, YELLOW, WATER_, STEEL = range(10)
def area(p): return sum(p[i - 1][0] * p[i][1] - p[i][0] * p[i - 1][1] for i in range(len(p))) / 2
def grow(p, d):
    p = p if area(p) > 0 else p[::-1]; out = []
    for i in range(len(p)):
        a, b, c = Vector(p[i - 1]), Vector(p[i]), Vector(p[(i + 1) % len(p)]); u, w = (b - a).normalized(), (c - b).normalized(); n1, n2 = Vector((u.y, -u.x)), Vector((w.y, -w.x)); m = n1 + n2; k = m.dot(n1); q = b + (m / k if k > .5 else m) * d; out.append((q.x, q.y))
    return out

# --- every shape that lies on the ground ---------------------------------------------------------------------------
shapes = []                                                     # (kind, outline)
def strip(r, more, kind, lift=.3):
    p, n = r['p'], len(r['p']); side = []
    for i in range(n):
        a, b = p[max(0, i - 1)], p[min(n - 1, i + 1)]; l = math.dist(a, b) or 1; nx, ny = -(b[1] - a[1]) / l, (b[0] - a[0]) / l; h = r['w'][i] / 2 + more; side.append(((p[i][0] + nx * h, p[i][1] + ny * h), (p[i][0] - nx * h, p[i][1] - ny * h)))
    keep = [0]                                                   # on a straight stretch only its ends matter
    for i in range(1, n - 1):
        j = keep[-1]; t = [math.dist(p[j], p[m]) for m in (i, i + 1)]; k = t[0] / (t[1] or 1)
        if (r['z'][i] > lift) != (r['z'][i + 1] > lift) or (r['z'][i] > lift) != (r['z'][i - 1] > lift) or any(math.dist((side[j][e][0] + (side[i + 1][e][0] - side[j][e][0]) * k, side[j][e][1] + (side[i + 1][e][1] - side[j][e][1]) * k), side[i][e]) > .04 for e in (0, 1)) or t[1] > 90: keep.append(i)
    keep.append(n - 1)
    for i, j in zip(keep, keep[1:]):
        if max(r['z'][i:j + 1]) > lift: continue
        q = [side[i][0], side[j][0], side[j][1], side[i][1]]
        if abs(area(q)) > .05: shapes.append((kind, q))
    for i in (0, n - 1):                                         # a round end, so roads meet without a notch
        if r['z'][i] <= lift: h = r['w'][i] / 2 + more; k = 16 if more else 12; shapes.append((kind, [(p[i][0] + h * math.cos(math.tau * j / k), p[i][1] + h * math.sin(math.tau * j / k)) for j in range(k)]))
for r in S['roads']: strip(r, 0, ROAD); r['cls'] < 5 and strip(r, S['pave'], PAVE)
for b in [b['p'] for b in city['buildings'] if not b.get('off') and b['base'] < 6] + city['solid']: shapes.append((PLAZA, grow(b, 9)))
for w in S['water']: shapes.append((WET, w))
for w in S['islands']: shapes.append((LAND, w))
x0, y0, x1, y1 = WIDE; grid = [(x, y) for x in range(int(x0), int(x1) + 1, 160) for y in range(int(y0), int(y1) + 1, 160)]
def cut(extra=()):
    v, f = [Vector(q) for q in grid], []
    for _, p in shapes + list(extra):
        p = p if area(p) > 0 else p[::-1]                         # the cutter fills to the left of each line
        f.append(list(range(len(v), len(v) + len(p)))); v += [Vector(q) for q in p]
    return delaunay_2d_cdt(v, [], f, 0, .004, False)
def within(x, y, p):
    hit = False
    for i in range(len(p)):
        (x1, y1), (x2, y2) = p[i - 1], p[i]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1: hit = not hit
    return hit
def kinds(res, all_):
    """What lies on top at the middle of every piece, and whether there is water below it."""
    cells, size, out, v = defaultdict(list), 25, [], res[0]
    for k, p in all_:
        xs, ys = [q[0] for q in p], [q[1] for q in p]; x0, y0, x1, y1 = min(xs), min(ys), max(xs), max(ys)
        for i in range(math.floor(x0 / size), math.floor(x1 / size) + 1):
            for j in range(math.floor(y0 / size), math.floor(y1 / size) + 1): cells[i, j].append((k, p, x0, y0, x1, y1))
    for c in cells.values(): c.sort(key=lambda q: q[0])
    for t in res[2]:
        x, y = sum(v[i].x for i in t) / len(t), sum(v[i].y for i in t) / len(t); found = set()
        for k, p, x0, y0, x1, y1 in cells.get((math.floor(x / size), math.floor(y / size)), ()):
            if k not in found and x0 <= x <= x1 and y0 <= y <= y1 and within(x, y, p): found.add(k)
        wet = WET in found and LAND not in found; out.append((ROAD if ROAD in found else WET if wet else PAVE if PAVE in found else PLAZA if PLAZA in found else LAND, wet))
    return out
def border(res, kind, test):
    """Closed lines around an area, with the area on the left."""
    v, f = res[0], res[2]; edge = {}
    for t, k in zip(f, kind):
        if test(k):
            for i in range(len(t)): edge[t[i - 1], t[i]] = 1
    nxt = defaultdict(list)
    for a, b in edge:
        if (b, a) not in edge: nxt[a].append(b)
    loops = []
    while nxt:
        a = next(iter(nxt)); run = [a]
        while True:
            to = nxt.get(run[-1])
            if not to: break
            if len(to) > 1 and len(run) > 1: p, q = v[run[-1]] - v[run[-2]], None; to.sort(key=lambda b: math.atan2(p.x * (v[b] - v[run[-1]]).y - p.y * (v[b] - v[run[-1]]).x, p.dot(v[b] - v[run[-1]])))        # keep to this shape
            b = to.pop()
            if not to: del nxt[run[-1]]
            if b == a: break
            run.append(b)
        if len(run) > 2: loops.append([(v[i].x, v[i].y) for i in run])
    return loops
def tidy(p, off=.03):
    out = []
    for i, q in enumerate(p):
        a, b = Vector(out[-1] if out else p[i - 1]), Vector(p[(i + 1) % len(p)]); d = b - a; c = Vector(q)
        if (c - a).length < .02 or d.length > .01 and abs(d.x * (c.y - a.y) - d.y * (c.x - a.x)) / d.length < off and (c - a).dot(d) > 0: continue
        out.append(q)
    return out
res = cut(); kind = kinds(res, shapes); print('first cut', len(res[0]), len(res[2]), round(time.time() - T0, 1))
rounds = []                                                     # at a junction the kerb turns the corner in a curve
for p in border(res, kind, lambda k: k[0] == ROAD):
    p = tidy(p, .12); n = len(p)
    for i in range(n):
        a, b, c = Vector(p[i - 1]), Vector(p[i]), Vector(p[(i + 1) % n]); u, w = a - b, c - b; lu, lw = u.length, w.length
        if min(lu, lw) < 1.5: continue
        u /= lu; w /= lw; turn = (-u).x * w.y - (-u).y * w.x; inner = math.acos(max(-1, min(1, u.dot(w))))
        if turn > -.35 or inner < .35 or inner > 2.75: continue        # only corners that stick out into the road
        far = min(CORNER / math.tan(inner / 2), lu * .48, lw * .48); r = far * math.tan(inner / 2)
        if r < .8: continue
        m = b + (u + w).normalized() * (r / math.sin(inner / 2)); s, e = b + u * far, b + w * far; a0, a1 = math.atan2(s.y - m.y, s.x - m.x), math.atan2(e.y - m.y, e.x - m.x); d = (a1 - a0 + math.pi) % math.tau - math.pi
        out_ = [q + (q - m).normalized() * .12 for q in (e, s)]; tip = b - (u + w).normalized() * .25      # reaches a little into the road, or a sliver of pavement is left along the edge
        rounds.append((ROAD, [tuple(out_[0]), tuple(tip), tuple(out_[1])] + [(m.x + r * math.cos(a0 + d * k / 7), m.y + r * math.sin(a0 + d * k / 7)) for k in range(8)]))
res = cut(rounds); shapes += rounds; kind = kinds(res, shapes); print('corners rounded', len(rounds), 'second cut', len(res[0]), len(res[2]), round(time.time() - T0, 1))

# --- the tiles --------------------------------------------------------------------------------------------------------
class Mesh:
    def __init__(self): self.v, self.f, self.m, self.uv = [], [], [], []
    def face(self, pts, mat, uv=None): n = len(self.v); self.v += pts; self.f.append(tuple(range(n, n + len(pts)))); self.m.append(mat); self.uv += uv or [(q[0], q[1]) for q in pts]
tiles = defaultdict(Mesh); tile = lambda x, y, what: tiles[what, math.floor(x / TILE), math.floor(y / TILE)]
LOOK = {ROAD: ASPHALT, PAVE: PAVING, PLAZA: PLAZA_, LAND: GRASS}; v = res[0]; stat = defaultdict(float)
for t, (k, wet) in zip(res[2], kind):
    p = [(v[i].x, v[i].y) for i in t]; x, y = sum(q[0] for q in p) / len(p), sum(q[1] for q in p) / len(p); stat[k] += abs(area(p))
    if k == WET or wet: tile(x, y, 'Water').face([(*q, WATER) for q in p], WATER_); tile(x, y, 'Ground').face([(*q, BED) for q in p], QUAY)
    if k == WET: continue
    z = 0 if k == ROAD else KERB; tile(x, y, 'Ground').face([(*q, z) for q in p], LOOK[k])
    if wet: tile(x, y, 'Ground').face([(*q, -.9) for q in reversed(p)], QUAY)                # the underside of a bridge
def wall(p, z0, z1, mat, what='Ground', flip=False, closed=True):
    run = 0.0
    for i in range(0 if closed else 1, len(p)):
        a, b = p[i - 1], p[i]; l = math.dist(a, b); q = [(*a, z0), (*b, z0), (*b, z1), (*a, z1)]; uv = [(run, z0), (run + l, z0), (run + l, z1), (run, z1)]
        if flip: q.reverse(); uv.reverse()
        tile((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, what).face(q, mat, uv); run += l
def shift(p, d):
    """The line moved d metres to its left."""
    out = []
    for i in range(len(p)):
        a, b, c = Vector(p[i - 1]), Vector(p[i]), Vector(p[(i + 1) % len(p)]); u, w = (b - a).normalized(), (c - b).normalized(); n = Vector((-u.y - w.y, u.x + w.x)); k = n.dot(Vector((-u.y, u.x))); q = b + (n / k if k > .5 else n * .5) * d; out.append((q.x, q.y))
    return out
def band(p, q, z, mat, flip=False):
    for i in range(len(p)): a, b, c, d = p[i - 1], p[i], q[i], q[i - 1]; f = [(*a, z), (*b, z), (*c, z), (*d, z)]; tile(*a, 'Ground').face(f[::-1] if flip else f, mat, [(0, 0)] * 4)
kerbs = 0
for p in border(res, kind, lambda k: k[0] == ROAD):             # granite kerb stones: a face to the road and a top
    p = tidy(p); q = shift(p, -.16)
    if len(p) < 3 or abs(area(p)) < .12 * sum(math.dist(p[i - 1], p[i]) for i in range(len(p))): continue      # thinner than a kerb stone
    wall(p, 0, KERB + .004, KERB_, flip=True); band(p, q, KERB + .004, KERB_, True); kerbs += sum(math.dist(p[i - 1], p[i]) for i in range(len(p)))
quay = 0
for p in border(res, kind, lambda k: k[0] == WET):              # quay wall, coping stone, and a railing where people walk
    p = tidy(p); q = shift(p, -.5)
    if len(p) < 3: continue
    wall(p, BED, KERB + .02, QUAY, flip=False); band(p, q, KERB + .02, KERB_, True); r = shift(p, -.28); quay += sum(math.dist(p[i - 1], p[i]) for i in range(len(p)))
    for i in range(len(r)):
        a, b = r[i - 1], r[i]; l = math.dist(a, b)
        if l < .3: continue
        ux, uy = (b[0] - a[0]) / l, (b[1] - a[1]) / l; g = tile(*a, 'Rail')
        def bar_(c, d, z, h, w):
            n = (-uy * w / 2, ux * w / 2); k = [(c[0] + n[0], c[1] + n[1]), (c[0] - n[0], c[1] - n[1]), (d[0] - n[0], d[1] - n[1]), (d[0] + n[0], d[1] + n[1])]
            for s in range(4): e, f = k[s - 1], k[s]; g.face([(*e, z), (*e, z + h), (*f, z + h), (*f, z)], STEEL)
            g.face([(*e, z + h) for e in reversed(k)], STEEL)
        bar_(a, b, KERB + 1.02, .05, .07)
        for h in (.25, .5, .75): bar_(a, b, KERB + h, .018, .018)
        for k in range(max(1, int(l / 1.8))): s = (k + .5) * l / max(1, int(l / 1.8)); c = (a[0] + ux * (s - .03), a[1] + uy * (s - .03)); d = (a[0] + ux * (s + .03), a[1] + uy * (s + .03)); bar_(c, d, KERB, 1.02, .06)
for key, mat in (('white', WHITE), ('yellow', YELLOW)):         # paint has a thickness of its own
    for q in S['paint'][key]: p = [(a, b, c + .006) for a, b, c in q]; p = p if area(p) > 0 else p[::-1]; tile(p[0][0], p[0][1], 'Paint').face(p, mat)
piers = 0
for r in S['roads']:                                            # flyovers: deck, parapets, crossheads and columns
    if not r['up']: continue
    p, n, run, next_ = r['p'], len(r['p']), 0.0, 10.0; ring = []
    for i in range(n):
        a, b = p[max(0, i - 1)], p[min(n - 1, i + 1)]; l = math.dist(a, b) or 1; ring.append((-(b[1] - a[1]) / l, (b[0] - a[0]) / l))
    for i in range(1, n):
        if max(r['z'][i], r['z'][i - 1]) <= .3: continue
        g = tile(*p[i], 'Ground'); cut_ = []
        for j in (i - 1, i):
            h, z, (nx, ny), (x, y) = r['w'][j] / 2, r['z'][j], ring[j], p[j]; at = lambda o, up: (x + nx * o, y + ny * o, max(.02, z + up)); cut_.append([at(-h, 0), at(h, 0), at(h, .9), at(h + .3, .9), at(h + .3, -.5), at(h * .55, -1.5), at(-h * .55, -1.5), at(-h - .3, -.5), at(-h - .3, .9), at(-h, .9)])
        a, b = cut_
        for k in range(10): m = (k + 1) % 10; g.face([a[k], b[k], b[m], a[m]], ASPHALT if k == 0 else QUAY)
        l = math.dist(p[i - 1], p[i]); run += l
        if run > next_ and r['z'][i] > 3.2:
            next_ = run + 28; x, y = p[i]
            if any(math.dist((x, y), q) < s['w'][j] / 2 + 2 for s in S['roads'] if s is not r for j, q in enumerate(s['p']) if s['z'][j] < r['z'][i] - 3): next_ = run + 5; continue
            top = r['z'][i] - 1.4; piers += 1; k = [(x + .9 * math.cos(math.tau * j / 14), y + .9 * math.sin(math.tau * j / 14)) for j in range(14)]; wall(k, 0, top, QUAY)
print('kerb km', round(kerbs / 1000, 1), 'quay km', round(quay / 1000, 1), 'piers', piers, 'hectares', {('road', 'paving', 'plaza', 'water', 'grass')[k]: round(a / 1e4) for k, a in stat.items()}, round(time.time() - T0, 1))

# --- out ----------------------------------------------------------------------------------------------------------------
listing, obs = [], []
for (what, tx, ty), g in tiles.items():
    ox, oy = tx * TILE + TILE / 2, ty * TILE + TILE / 2; name = 'SM_%s_%d_%d' % (what, tx + 20, ty + 20)
    me = bpy.data.meshes.new(name); me.from_pydata([(x - ox, -(y - oy), z) for x, y, z in g.v], [], [tuple(reversed(f)) for f in g.f]); used = sorted(set(g.m)); me.polygons.foreach_set('material_index', [used.index(k) for k in g.m])
    uv = me.uv_layers.new(name='UV0'); uv.data.foreach_set('uv', [c for l in me.loops for c in g.uv[l.vertex_index]])
    for k in used: me.materials.append(bpy.data.materials.get(SLOTS[k]) or bpy.data.materials.new(SLOTS[k]))
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob); obs.append((ob, (ox, -oy, 0))); listing.append({'name': name, 'kind': what, 'at': [ox, oy, 0], 'faces': len(g.f)})
if 'look' not in sys.argv:
    for old in os.listdir(OUT): old.endswith('.fbx') and os.remove(os.path.join(OUT, old))
    for ob, _ in obs: bpy.ops.object.select_all(action='DESELECT'); ob.select_set(True); bpy.context.view_layer.objects.active = ob; bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, ob.name + '.fbx'), use_selection=True, object_types={'MESH'}, mesh_smooth_type='FACE', add_leaf_bones=False, bake_anim=False, use_tspace=False)
    json.dump(listing, open(os.path.join(OUT, 'ground.json'), 'w'))
else:
    for ob, at in obs: ob.location = at
    colours = dict(Asphalt=(.05, .05, .055), Paving=(.42, .38, .33), Plaza=(.30, .29, .28), Grass=(.10, .25, .06), Kerb=(.7, .7, .7), Quay=(.35, .33, .30), White=(1, 1, 1), Yellow=(1, .7, 0), Water=(.03, .15, .30), Steel=(.8, .8, .8), House=(.55, .45, .42), Route=(.8, .1, .1), Lane=(0, .9, 1), Tree=(.02, .12, .02))
    for m in bpy.data.materials: m.diffuse_color = (*colours.get(m.name, (1, 0, 1)), 1)
    def flat(name, polys, z, mat):
        vs, fs = [], []
        for p in polys: fs.append(list(range(len(vs), len(vs) + len(p)))); vs += [(q[0], -q[1], z) for q in p]
        me = bpy.data.meshes.new(name); me.from_pydata(vs, [], fs); m = bpy.data.materials.new(mat); m.diffuse_color = (*colours[mat], 1); me.materials.append(m); bpy.context.scene.collection.objects.link(bpy.data.objects.new(name, me))
    flat('h', [b['p'] for b in city['buildings'] if not b.get('off') and 'deck' not in b], .3, 'House'); flat('t', [[(t[0] + .6 * math.cos(a), t[1] + .6 * math.sin(a)) for a in (0, 1.6, 3.1, 4.7)] for t in S['put']['tree']], .5, 'Tree')
    line = []
    for l in S['lanes']:
        for a, b in zip(l['p'], l['p'][1:]): d = math.dist(a[:2], b[:2]) or 1; n = (-(b[1] - a[1]) / d * .12, (b[0] - a[0]) / d * .12); line.append([(a[0] - n[0], a[1] - n[1]), (a[0] + n[0], a[1] + n[1]), (b[0] + n[0], b[1] + n[1]), (b[0] - n[0], b[1] - n[1])])
    flat('l', line, 9, 'Lane')
    sc = bpy.context.scene; sc.render.engine = 'BLENDER_WORKBENCH'; sc.display.shading.light = 'FLAT'; sc.display.shading.color_type = 'MATERIAL'; sc.view_settings.view_transform = 'Standard'; sc.render.resolution_x, sc.render.resolution_y = 1600, 1000
    c = bpy.data.cameras.new('c'); c.type = 'ORTHO'; c.clip_end = 3000; co = bpy.data.objects.new('c', c); sc.collection.objects.link(co); sc.camera = co
    for i, (x, y, w) in enumerate(((1150, 350, 3700), (1105, 335, 190), (560, 160, 260), (1700, 700, 700))): c.ortho_scale = w; co.location = (x, -y, 900); sc.render.filepath = os.path.join(OUT, 'map_%d.png' % i); bpy.ops.render.render(write_still=True)
print('GROUND', len(obs), 'tiles', sum(o['faces'] for o in listing), 'faces', round(time.time() - T0, 1), 's')
