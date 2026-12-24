"""Run inside Blender without a window:  blender -b --factory-startup -P Tools/vehicle_models.py
Makes the traffic: car, taxi, SUV, van and double-decker bus. Writes FBX files to Saved/Chase/Models/.
Sizes in metres. They face +X and stand on 0. Every lamp is its own slot, so each one can shine on its own."""
import bpy, math, os, random
from mathutils import Vector
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); OUT = os.path.join(ROOT, 'Saved', 'Chase', 'Models'); os.makedirs(OUT, exist_ok=True)
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
random.seed(4)

class Mesh:
    def __init__(self, slots): self.slots, self.v, self.f, self.m, self.smooth = slots, [], [], [], []
    def add(self, verts, faces, mat, smooth=True):
        n = len(self.v); self.v += [tuple(p) for p in verts]; self.f += [tuple(i + n for i in f) for f in faces]
        self.m += mat if isinstance(mat, list) else [mat] * len(faces); self.smooth += [smooth] * len(faces)
    def loft(self, rings, mat, close=True):
        """rings: lists of points of equal length. mat may be a function of a face middle."""
        k = len(rings[0]); v = [p for r in rings for p in r]; f, m = [], []
        for i in range(len(rings) - 1):
            for j in range(k):
                q = (i * k + j, i * k + (j + 1) % k, (i + 1) * k + (j + 1) % k, (i + 1) * k + j); f.append(q)
                m.append(mat(sum((Vector(v[a]) for a in q), Vector()) / 4) if callable(mat) else mat)
        if close:
            f += [tuple(reversed(range(k))), tuple(range((len(rings) - 1) * k, len(rings) * k))]; m += [m[0], m[-1]]
        self.add(v, f, m)
    def tube(self, path, r, mat, k=10):
        path = [Vector(p) for p in path]; rings = []
        for i, p in enumerate(path):
            t = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized(); a = t.cross(Vector((0, 0, 1)) if abs(t.z) < .9 else Vector((1, 0, 0))).normalized(); b = t.cross(a)
            rings.append([p + (a * math.cos(u) + b * math.sin(u)) * r for u in (math.tau * j / k for j in range(k))])
        self.loft(rings, mat)
    def box(self, c, s, mat, taper=1.0, skew=0.0):
        x, y, z = c; a, b, h = s[0] / 2, s[1] / 2, s[2] / 2; v = []
        for dz, t, sk in ((-h, 1, 0), (h, taper, skew)): v += [(x + u * a * t + sk, y + w * b, z + dz) for u, w in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        self.add(v, [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], mat, False)
    def save(self, name, uvs=None):
        me = bpy.data.meshes.new(name); me.from_pydata(self.v, [], self.f); me.polygons.foreach_set('material_index', self.m); me.polygons.foreach_set('use_smooth', self.smooth)
        for s in self.slots: me.materials.append(bpy.data.materials.get(s) or bpy.data.materials.new(s))
        for i, layer in enumerate(uvs or []): me.uv_layers.new(name='UV%d' % i).data.foreach_set('uv', [c for p in layer for c in p])
        if not uvs:
            uv = me.uv_layers.new(name='UV0')
            for p in me.polygons:
                n = p.normal; ax = max(range(3), key=lambda i: abs(n[i]))
                for li in p.loop_indices: w = me.vertices[me.loops[li].vertex_index].co; uv.data[li].uv = (w[(ax + 1) % 3], w[(ax + 2) % 3])
        ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
        bpy.ops.object.select_all(action='DESELECT'); ob.select_set(True); bpy.context.view_layer.objects.active = ob
        if not uvs:
            import bmesh
            bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
        bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + '.fbx'), use_selection=True, object_types={'MESH'}, mesh_smooth_type='FACE', add_leaf_bones=False, bake_anim=False)
        print('MODEL', name, len(self.f)); return ob

S = ['Paint', 'Glass', 'Dark', 'Trim', 'Head', 'Tail', 'Left', 'Right', 'Sign', 'Cabin']
PAINT, GLASS, DARK, TRIM, HEAD, TAIL, LEFT, RIGHT, SIGN, CABIN = range(10)
def at(keys, x):
    for (a, *p), (b, *q) in zip(keys, keys[1:]):
        if a <= x <= b: t = (x - a) / (b - a); t = t * t * (3 - 2 * t); return [u + (v - u) * t for u, v in zip(p, q)]
    return list(keys[0][1:] if x < keys[0][0] else keys[-1][1:])
def ring(x, half, lo, hi, lean=0.0, power=.42, n=28):
    out = []
    for i in range(n):
        a = math.tau * (i + .5) / n; c, s = math.cos(a), math.sin(a); y = math.copysign(abs(c) ** power, c); z = math.copysign(abs(s) ** power, s)
        out.append((x, y * half * (1 - lean * (z + 1) / 2), (lo + hi) / 2 + z * (hi - lo) / 2))
    return out
def wheels(g, xs, half, r):
    for x in xs:
        for s in (-1, 1):
            g.tube([(x, s * (half - .20), r), (x, s * (half + .01), r)], r, DARK, 20); g.tube([(x, s * (half - .02), r), (x, s * (half + .02), r)], r * .62, TRIM, 12)
            g.tube([(x, s * (half - .26), r * 1.02), (x, s * (half + .004), r * 1.02)], r * 1.17, DARK, 20)          # the dark arch around it
def lamps(g, front, back, y, zh, zt, w=.36, h=.13):
    for s in (-1, 1):
        amber = LEFT if s > 0 else RIGHT                            # left of a car that faces +X is +Y here
        g.box((front, s * y, zh), (.10, w, h), HEAD, .9); g.box((front - .02, s * (y + w * .5 + .02), zh - .01), (.16, .07, h * .9), amber)
        g.box((back, s * y, zt), (.08, w, h), TAIL, .9); g.box((back + .01, s * (y + w * .5 + .02), zt), (.12, .07, h), amber)
def car(name, length, half, belt, roof, cabin, taxi=False, nose=.62):
    g = Mesh(S); f, b = length / 2, -length / 2
    body = [(b, half * .80, .42, belt * .86), (b + .12, half * .92, .30, belt * .98), (b + .7, half, .24, belt), (0, half, .22, belt), (cabin[3] - .1, half, .22, belt * .97), (f - .55, half * .97, .24, belt * .84), (f - .12, half * .88, .30, nose + .12), (f, half * .74, .40, nose)]
    g.loft([ring(x, *at(body, x)) for x in [b + length * i / 36 for i in range(37)]], PAINT)
    x0, x1, x2, x3 = cabin; top = [(x0, belt - .06), (x1, roof - .03), ((x1 + x2) / 2, roof), (x2, roof - .04), (x3, belt - .06)]
    pillars = [x1 + .02, (x1 + x2) / 2 - .05, x2 + .05]
    def skin(m):
        z = at(top, m.x)[0]
        if m.z > z - .055 and x1 - .12 < m.x < x2 + .12: return PAINT
        if abs(m.y) > half * .55 and any(abs(m.x - q) < .05 for q in pillars): return PAINT
        return GLASS
    xs = sorted({round(x0 + (x3 - x0) * i / 44, 4) for i in range(45)}); g.loft([ring(x, half * .90, belt - .10, max(belt - .08, at(top, x)[0]), .24, .5) for x in xs], skin)
    wheels(g, (b + length * .19, f - length * .19), half - .02, .33); lamps(g, f - .13, b + .03, half * .66, nose + .06, belt * .80)
    g.box((f - .03, 0, .46), (.10, half * 1.1, .16), DARK); g.box((b + .03, 0, .44), (.10, half * 1.3, .16), DARK); g.box((f + .015, 0, .45), (.02, .5, .11), TRIM); g.box((b - .015, 0, .62), (.02, .5, .11), TRIM)
    g.box((b + .05, 0, belt * .84), (.06, half * .5, .035), TAIL)                                                      # the high brake lamp bar
    for s in (-1, 1): g.box((x2 + .32, s * (half + .06), belt + .03), (.10, .20, .13), PAINT, .8)
    if taxi: g.box(((x1 + x2) / 2, 0, roof + .10), (.18, .62, .17), SIGN, .85)
    g.save(name)
car('SM_Car', 4.60, .91, .96, 1.45, (-1.95, -1.05, .35, 1.25)); car('SM_Taxi', 4.60, .91, .96, 1.47, (-1.95, -1.05, .35, 1.25), True); car('SM_Suv', 4.65, .94, 1.12, 1.70, (-2.22, -1.85, .35, 1.15), nose=.76)

g = Mesh(S)                                                         # van
prof = [(-2.6, .90, .34, 1.96), (-2.45, .95, .28, 2.04), (.95, .95, .26, 2.05), (1.35, .95, .26, 1.92), (2.1, .94, .28, 1.12), (2.5, .88, .32, .92), (2.6, .78, .40, .74)]
g.loft([ring(x, *at(prof, x), power=.30) for x in [-2.6 + 5.2 * i / 52 for i in range(53)]], lambda m: GLASS if 1.30 < m.x < 2.02 and m.z > 1.05 and abs(m.y) < .86 or .55 < m.x < 1.45 and 1.12 < m.z < 1.72 and abs(m.y) > .8 else PAINT)
wheels(g, (-1.65, 1.70), .93, .35); lamps(g, 2.50, -2.60, .66, .78, .95, .28, .20); g.box((2.58, 0, .44), (.10, 1.3, .16), DARK); g.box((-2.61, 0, .44), (.08, 1.6, .16), DARK); g.save('SM_Van')

g = Mesh(S); zs = [.36, 1.15, 1.22, 2.10, 2.16, 2.72, 2.78, 3.66, 3.74, 4.25]; H = 1.25       # double-decker bus
def deck(x, k=1.0): return [(x, -H * k, z) for z in zs] + [(x, -H * k * .88, 4.38), (x, H * k * .88, 4.38)] + [(x, H * k, z) for z in reversed(zs)]
xs = [-5.95]
while xs[-1] < 5.8: xs += [xs[-1] + .10, xs[-1] + 1.45]
def wrap(m):
    pane = 1.22 < m.z < 2.10 or 2.78 < m.z < 3.66; post = min(abs(m.x - x - .05) for x in xs[::2]) < .06
    return CABIN if pane and not post and abs(m.y) > 1.2 else DARK if pane and abs(m.y) > 1.2 else PAINT
g.loft([deck(x, .985 if i in (0, len(xs) - 1) else 1) for i, x in enumerate(xs)], wrap); F, B = xs[-1], xs[0]
g.box((F + .02, 0, 1.72), (.06, 2.2, 1.25), GLASS); g.box((F + .02, 0, 3.22), (.06, 2.2, .90), CABIN); g.box((B - .02, 0, 3.22), (.06, 1.9, .80), CABIN); g.box((F + .04, 0, 2.56), (.06, 1.7, .26), SIGN); g.box((B - .03, .5, 2.5), (.05, .6, .24), SIGN)
wheels(g, (-3.3, 3.5), H, .48); lamps(g, F + .02, B - .02, .92, .74, 1.0, .30, .20)
for s in (-1, 1): g.box((B - .02, s * 1.05, 3.95), (.05, .16, .16), TAIL); g.box((F + .30, s * 1.42, 2.2), (.10, .16, .42), DARK)
g.save('SM_Bus'); print('BUS', F, B)