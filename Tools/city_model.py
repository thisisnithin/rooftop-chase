"""Step 2 of the city, run inside Blender without a window:
    blender -b --factory-startup -P Tools/city_model.py
Turns Saved/Chase/city.json into real towers: a glass core with floor slabs and window piers standing out from it, a parapet and roof gear.
Writes FBX files to Saved/Chase/City/ and list.json, which build_city.py brings into Unreal.

Every face carries two sets of UVs. On glass: UV0 counts windows and floors, so each window can have its own room. Elsewhere UV0 is in metres.
UV1 is (style, seed), the same all over one building."""
import bpy, json, math, os, random, re, sys
from mathutils import Vector
from mathutils.geometry import tessellate_polygon
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'Saved', 'Chase', 'City'); os.makedirs(OUT, exist_ok=True)
data = json.load(open(os.path.join(ROOT, 'Saved', 'Chase', 'city.json')))
def inside(x, y, p):
    hit = False
    for i in range(len(p)):
        (x1, y1), (x2, y2) = p[i - 1], p[i]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1: hit = not hit
    return hit
grounded = []                                                    # the map gives some towers only their upper part: with nothing under it, take it down to the street
for i, b in enumerate(data['buildings']):
    if b['base'] > 1:
        x, y = sum(q[0] for q in b['p']) / len(b['p']), sum(q[1] for q in b['p']) / len(b['p'])
        if not any(o is not b and o['base'] < b['base'] and o['h'] >= b['base'] - 2 and inside(x, y, o['p']) for o in data['buildings']): b['base'] = 0; grounded.append(i)
print('GROUNDED', len(grounded))
WALL, GLASS, ROOF, METAL, GLOW, FRONT, FRONTMETAL = range(7)      # the two fronts and the glass make way when the real front comes near (ChaseCity.cpp)
SLOTS = ['Wall', 'Glass', 'Roof', 'Metal', 'Glow', 'Front', 'FrontMetal']
SPAN = {'grid': 2, 'ribbon': 1, 'fins': 3, 'curtain': 3, 'house': 2}      # windows to a room; the same in ChaseCity.cpp and M_Glass
# name: bay width, floor height, slab height, how far slabs and piers stand out, pier width
STYLES = {
    'grid':    (2.4, 3.6, 1.25, 0.45, 0.45, 0.95),      # pale concrete, small square windows, as in the film
    'ribbon':  (3.6, 3.8, 1.55, 0.50, 0.30, 0.25),      # long bands of glass
    'fins':    (1.8, 3.7, 0.55, 0.20, 0.60, 0.40),      # tall ribs
    'curtain': (1.6, 3.9, 0.22, 0.08, 0.10, 0.10),      # dark glass block
    'house':   (2.2, 3.4, 1.50, 0.15, 0.15, 1.10),      # low old buildings
}
ORDER = list(STYLES)

class Mesh:
    def __init__(self): self.v, self.f, self.m, self.uv, self.tag = [], [], [], [], []; self.id = (0.0, 0.0)
    def face(self, pts, mat, uvs):
        n = len(self.v); self.v += pts; self.f.append(tuple(range(n, n + len(pts)))); self.m.append(mat); self.uv += uvs; self.tag += [self.id] * len(pts)
    def box(self, cx, cy, z, sx, sy, sz, yaw, mat, bottom=False):
        c, s = math.cos(yaw), math.sin(yaw); q = [(cx + u * c - v * s, cy + u * s + v * c) for u, v in ((-sx / 2, -sy / 2), (sx / 2, -sy / 2), (sx / 2, sy / 2), (-sx / 2, sy / 2))]
        for i in range(4):
            a, b = q[i], q[(i + 1) % 4]; l = math.dist(a, b)
            self.face([(*a, z), (*b, z), (*b, z + sz), (*a, z + sz)], mat, [(0, 0), (l, 0), (l, sz), (0, sz)])
        self.face([(*p, z + sz) for p in q], mat, q)
        if bottom: self.face([(*p, z) for p in reversed(q)], mat, q)
    def save(self, name):
        me = bpy.data.meshes.new(name); me.from_pydata(self.v, [], self.f)
        me.polygons.foreach_set('material_index', self.m)
        for key, src in (('UV0', self.uv), ('UV1', self.tag)):
            me.uv_layers.new(name=key).data.foreach_set('uv', [c for p in src for c in p])
        for s in SLOTS: me.materials.append(bpy.data.materials.get(s) or bpy.data.materials.new(s))
        ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob); return ob

def ccw(p):
    a = sum(p[i - 1][0] * p[i][1] - p[i][0] * p[i - 1][1] for i in range(len(p)))
    return p if a > 0 else p[::-1]
def grow(p, d):
    """Push every side of the outline out by d metres."""
    out = []
    for i in range(len(p)):
        a, b, c = Vector(p[i - 1]), Vector(p[i]), Vector(p[(i + 1) % len(p)])
        u, w = (b - a).normalized(), (c - b).normalized(); n1, n2 = Vector((u.y, -u.x)), Vector((w.y, -w.x)); m = n1 + n2
        k = m.dot(n1); m = m / k if k > 0.35 else n1 + n2
        q = b + m * d; out.append((q.x, q.y))
    return out
def cap(g, p, z, mat):
    for t in tessellate_polygon([[Vector((x, y, 0)) for x, y in p]]):
        q = [p[i] for i in t]
        if (q[1][0] - q[0][0]) * (q[2][1] - q[0][1]) - (q[1][1] - q[0][1]) * (q[2][0] - q[0][0]) < 0: q.reverse()
        g.face([(*a, z) for a in q], mat, q)
def ring(g, inner, outer, z, h, mat, under=True):
    """A band around the building: outside face, top and underside."""
    run = 0
    for i in range(len(inner)):
        a, b, c, d = outer[i - 1], outer[i], inner[i - 1], inner[i]; l = math.dist(a, b)
        g.face([(*a, z), (*b, z), (*b, z + h), (*a, z + h)], mat, [(run, z), (run + l, z), (run + l, z + h), (run, z + h)])
        g.face([(*a, z + h), (*b, z + h), (*d, z + h), (*c, z + h)], mat, [a, b, d, c])
        if under: g.face([(*c, z), (*d, z), (*b, z), (*a, z)], mat, [c, d, b, a])
        run += l

def tower(g, outline, base, top, style, rng, inward=False, gear=True, lip=.45, detail=True, kit=None, hull=False, home=0):
    """inward keeps every part inside the outline, for buildings he touches. kit is filled with what the real front needs. hull makes only the plain solid shape he runs on."""
    bay, floor, slab_h, slab_d, pier_d, pier_w = STYLES[style]
    if inward: slab_d, pier_d = min(slab_d, 0.35), min(pier_d, 0.35)
    p = ccw(outline); deep = max(slab_d, pier_d)
    core = grow(p, -deep) if inward else p
    face = grow(core, slab_d)
    floors = max(1, round((top - base) / floor)); fh = (top - base) / floors; wide = grow(core, deep)
    seed = rng.random(); g.id = ((ORDER.index(style) + 8 * home) / 64.0, seed); shift = rng.randrange(0, 40) * 8; count = shift
    if hull:                                                    # as wide as the front stands out, so his hands and feet meet what he sees
        o = p if inward else wide
        for i in range(len(o)): u, v = o[i - 1], o[i]; g.face([(*u, base), (*v, base), (*v, top + lip), (*u, top + lip)], WALL, [(0, 0)] * 4)
        if lip:
            q = grow(face, -.35)
            for i in range(len(q)): u, v = q[i], q[i - 1]; g.face([(*u, top), (*v, top), (*v, top + lip), (*u, top + lip)], WALL, [(0, 0)] * 4); g.face([(*o[i - 1], top + lip), (*o[i], top + lip), (*q[i], top + lip), (*q[i - 1], top + lip)], WALL, [(0, 0)] * 4)
        cap(g, o, top, ROOF); base > 0 and soffit(g, o, base)
    if kit is not None:
        kit.update(style=ORDER.index(style), seed=seed, home=home, base=base, floor=fh, floors=floors, thin=deep / max(STYLES[style][3] + (0 if style == 'curtain' else .05), STYLES[style][4]), sides=[])
        for i in range(len(core)):
            a, b, e = core[i - 1], core[i], core[(i + 1) % len(core)]; l, l2 = math.dist(a, b), math.dist(b, e); n1, n2 = ((b[1] - a[1]) / l, (a[0] - b[0]) / l), ((e[1] - b[1]) / l2, (b[0] - e[0]) / l2)
            if (b[0] - a[0]) * (e[1] - b[1]) - (b[1] - a[1]) * (e[0] - b[0]) > 0:          # fill the outer corner between two fronts
                q = [(b[0] + n1[0] * deep, b[1] + n1[1] * deep), wide[i], (b[0] + n2[0] * deep, b[1] + n2[1] * deep)]
                for u, v in ((q[0], q[1]), (q[1], q[2])): lw = math.dist(u, v); g.face([(*u, base), (*v, base), (*v, top), (*u, top)], METAL if style == 'curtain' else WALL, [(0, base), (lw, base), (lw, top), (0, top)])
    for i in range(len(core)):                                  # glass, and the piers in front of it
        if hull: break
        a, b = core[i - 1], core[i]; l = math.dist(a, b); n = max(1, round(l / bay)); count = math.ceil(count / SPAN[style]) * SPAN[style]      # rooms start at whole numbers of rooms
        kit is not None and kit['sides'].append([a[0], -a[1], b[0], -b[1], n, count])
        g.face([(*a, base), (*b, base), (*b, top), (*a, top)], GLASS, [(count, 0), (count + n, 0), (count + n, floors), (count, floors)]); count += n
        if not detail or l < 1.2: continue
        ux, uy = (b[0] - a[0]) / l, (b[1] - a[1]) / l; nx, ny = uy, -ux; w = min(pier_w, l / n * 0.5)
        for k in range(n + 1):
            m = k * l / n; s, e = max(0, m - w / 2), min(l, m + w / 2)
            q = [(a[0] + ux * s, a[1] + uy * s), (a[0] + ux * s + nx * pier_d, a[1] + uy * s + ny * pier_d), (a[0] + ux * e + nx * pier_d, a[1] + uy * e + ny * pier_d), (a[0] + ux * e, a[1] + uy * e)]
            at = FRONTMETAL if style == 'curtain' else FRONT
            for u, v, o in ((q[0], q[1], 0), (q[1], q[2], s), (q[2], q[3], 0)):
                lw = math.dist(u, v); g.face([(*u, base), (*v, base), (*v, top), (*u, top)], at, [(o, base), (o + lw, base), (o + lw, top), (o, top)])
    if detail and not hull:
        for k in range(floors): ring(g, core, face, base + k * fh, slab_h if k else slab_h * 1.6, FRONTMETAL if style == 'curtain' else FRONT)
    if lip and not hull:                                                     # parapet, then the roof behind it
        ring(g, grow(face, -0.35), face, top - 0.4, lip + 0.4, WALL)
        q = grow(face, -0.35)
        for i in range(len(q)):
            a, b = q[i], q[i - 1]; l = math.dist(a, b); g.face([(*a, top), (*b, top), (*b, top + lip), (*a, top + lip)], WALL, [(0, 0), (l, 0), (l, lip), (0, lip)])
    if not hull: cap(g, face, top, ROOF)
    if not gear: return
    xs, ys = [q[0] for q in p], [q[1] for q in p]; cx, cy = sum(xs) / len(p), sum(ys) / len(p); size = min(max(xs) - min(xs), max(ys) - min(ys))
    long = max(range(len(p)), key=lambda i: math.dist(p[i - 1], p[i])); yaw = math.atan2(p[long][1] - p[long - 1][1], p[long][0] - p[long - 1][0])
    if size > 12:
        g.box(cx, cy, top, size * 0.36, size * 0.26, 4.6, yaw, WALL); c, s = math.cos(yaw), math.sin(yaw)
        for k in range(rng.randrange(3, 8)):
            u, v = rng.uniform(-0.34, 0.34) * size, rng.choice((-1, 1)) * rng.uniform(0.2, 0.3) * size
            g.box(cx + u * c - v * s, cy + u * s + v * c, top, rng.uniform(1.5, 3), rng.uniform(1.5, 3), rng.uniform(1.2, 2.4), yaw, METAL)
    if top > 90 and not hull:
        h = rng.uniform(8, 20); g.box(cx, cy, top + 4.6, 0.3, 0.3, h, 0, METAL); g.id = (0.9, 0.0); g.box(cx, cy, top + 4.6 + h, 0.9, 0.9, 0.9, 0, GLOW, True)
        for q in grow(face, -0.6)[::max(1, len(face) // 4)]: g.box(q[0], q[1], top + lip, 0.45, 0.45, 0.45, 0, GLOW, True)
    if top > 120 and not hull and rng.random() < 0.55:                        # a lit crown
        g.id = (0.5, rng.random()); ring(g, face, grow(face, 0.06), top - 2.2, 0.5, GLOW)

def stilts(g, d):
    """The open ground floors under a building that a road runs through: ceiling, columns, lift core."""
    g.id = (0.0, 0.37); fix = lambda q: (q[0], -q[1])
    for q in d['posts']:
        x, y = fix(q); ring_ = [(x + .42 * math.cos(math.tau * k / 14), y + .42 * math.sin(math.tau * k / 14)) for k in range(14)]
        for k in range(14): a, b = ring_[k - 1], ring_[k]; g.face([(*a, 0), (*b, 0), (*b, d['high']), (*a, d['high'])], WALL, [(k * .19, 0), (k * .19 + .19, 0), (k * .19 + .19, d['high']), (k * .19, d['high'])])
    if d['core']: x, y = fix(d['core']); g.box(x, y, 0, 7.0, 5.0, d['high'], -d['yaw'], WALL)
def soffit(g, p, z):
    n = len(g.f); cap(g, ccw(p), z, WALL)
    for k in range(n, len(g.f)): g.f[k] = tuple(reversed(g.f[k]))
def style_for(b, rng):
    if b['h'] < 16: return 'house'
    if b['h'] < 40: return rng.choice(('grid', 'ribbon', 'grid', 'curtain'))
    return rng.choice(('grid', 'grid', 'ribbon', 'fins', 'curtain'))
def flip(p): return [(x, -y) for x, y in p]                       # Unreal's y points the other way

out = []
def send(ob, kind):
    bpy.ops.object.select_all(action='DESELECT'); ob.select_set(True); bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, ob.name + '.fbx'), use_selection=True, object_types={'MESH'}, mesh_smooth_type='FACE', add_leaf_bones=False, bake_anim=False, use_tspace=False)
    out.append({'name': ob.name, 'kind': kind, 'faces': len(ob.data.polygons), 'at': list(ob.location)}); bpy.data.objects.remove(ob)
def centred(g, name, x, y, kind):
    g.v = [(a - x, b - y, c) for a, b, c in g.v]; ob = g.save(name); send(ob, kind); out[-1]['at'] = [x, -y, 0]

for o in list(bpy.data.objects): bpy.data.objects.remove(o)
only = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else ['houses', 'route', 'solid']
HOMES = {'apartments', 'hotel', 'residential', 'shophouse', 'house'}
block = lambda l, w: [(-l / 2, -w / 2), (l / 2, -w / 2), (l / 2, w / 2), (-l / 2, w / 2)]
def edge(g, l, w, top):
    for x, y, sx, sy in ((0, w / 2 - .15, l, .3), (0, -w / 2 + .15, l, .3), (l / 2 - .15, 0, .3, w - .6), (-l / 2 + .15, 0, .3, w - .6)): g.box(x, y, top, sx, sy, 0.1, 0, METAL)
def house(i, b, **how):
    """One building of the map, always the same for the same number."""
    rng = random.Random(i * 7 + 3); g, p, d = Mesh(), flip(b['p']), b.get('deck'); tower(g, p, d['high'] if d else b['base'], b['h'], style_for(b, rng), rng, home=int(b['kind'] in HOMES or (b['h'] < 60 and i % 5 == 0)), detail=b['d'] < 550 or b['h'] > 90, **how); d and stilts(g, d); d and not how.get('hull') and soffit(g, p, d['high'])
    return g
if 'houses' in only:
    for i, b in enumerate(data['buildings']):
        if b.get('off'): continue
        k = {}; g = house(i, b, kit=k); x, y = sum(q[0] for q in b['p']) / len(b['p']), -sum(q[1] for q in b['p']) / len(b['p'])
        for u in k['sides']: u[0] -= x; u[2] -= x; u[1] += y; u[3] += y
        centred(g, 'SM_House_%04d' % i, x, y, 'house'); out[-1]['kit'] = k
widths = [int(m) for m in re.findall(r"^\s+\('\w+',\s*\d+,\s*\d+,\s*(\d+),", open(os.path.join(ROOT, 'Tools', 'build_chase.py')).read(), re.M)]
if 'route' in only:                                             # these sit exactly on the boxes he runs on
    def fit(name, l, w, top, style, rng, d, kind, **how):
        g, k = Mesh(), {}; tower(g, block(l, w), d['high'] if d else 0, top, style, rng, inward=True, gear=False, kit=k, **how)
        if d: stilts(g, d); soffit(g, block(l, w), d['high'])
        if kind == 'route': edge(g, l, w, top)
        send(g.save(name), kind); out[-1]['kit'] = k; out[-1]['deck'] = d['high'] if d else 0
        if d: g = Mesh(); stilts(g, d); send(g.save(name.replace('SM_', 'SM_Hard_')), 'stilts')
    for i, (q, w) in enumerate(zip(data['route'], widths)):
        rng = random.Random(i + 90); fit('SM_Route_%02d' % i, q['len'], w, q['top'], ('grid', 'ribbon', 'grid', 'fins')[i % 4], rng, data['decks'].get('Route_%02d' % i), 'route', lip=0)
        if q['kind'] in ('wall_l', 'wall_r'): fit('SM_Wall_%02d' % i, q['gap'] + 10, 16, data['route'][i - 1]['top'] + 26, 'grid', rng, data['decks'].get('Wall_%02d' % i), 'wall', lip=0.9)
if 'solid' in only:
    """What can be touched, in plain shapes and never drawn: every building of the map, and trunks, posts and roofs along the streets."""
    street, tiles, T = json.load(open(os.path.join(ROOT, 'Saved', 'Chase', 'streets.json'))), {}, 200; tile = lambda x, y: tiles.setdefault((math.floor(x / T), math.floor(y / T)), Mesh())
    def post(x, y, r, z, h, n=6):
        g = tile(x, -y); q = [(x + r * math.cos(math.tau * k / n), -y + r * math.sin(math.tau * k / n)) for k in range(n)]
        for k in range(n): g.face([(*q[k - 1], z), (*q[k], z), (*q[k], z + h), (*q[k - 1], z + h)], WALL, [(0, 0)] * 4)
        g.face([(*a, z + h) for a in q], WALL, q)
    for i, b in enumerate(data['buildings']):
        if not b.get('off'): p = flip(b['p']); g, h = tile(sum(q[0] for q in p) / len(p), sum(q[1] for q in p) / len(p)), house(i, b, hull=True); n = len(g.v); g.v += h.v; g.f += [tuple(n + v for v in f) for f in h.f]; g.m += h.m; g.uv += h.uv; g.tag += h.tag
    for x, y, yaw, size, *_ in street['put']['tree']: post(x, y, .34 * size, .15, 4.2)
    for x, y, *_ in street['put']['lamp']: post(x, y, .10, .15, 8.9, 5)
    for x, y, z, *_ in street['poles']: post(x, y, .10, z + .15, 5.8, 5)
    for x, y, yaw, *_ in street['put']['linkway']:
        a = -math.radians(yaw); g = tile(x, -y); g.box(x, -y, 2.80, 6.04, 3.34, .16, a, METAL, True); [g.box(x + u * math.cos(a) - v * math.sin(a), -y + u * math.sin(a) + v * math.cos(a), .15, .11, .11, 2.65, a, METAL) for u in (-1.5, 1.5) for v in (-1.25, 1.25)]
    for (tx, ty), g in tiles.items(): centred(g, 'SM_Hard_%d_%d' % (tx + 50, ty + 50), tx * T + T / 2, ty * T + T / 2, 'solid')
listing = os.path.join(OUT, 'list.json'); old = {} if len(only) > 2 else {o['name']: o for o in json.load(open(listing))}
old.update({o['name']: o for o in out}); json.dump(list(old.values()), open(listing, 'w'))
print('CITY', len(out), 'meshes', sum(o['faces'] for o in out), 'faces, biggest', max(o['faces'] for o in out))
