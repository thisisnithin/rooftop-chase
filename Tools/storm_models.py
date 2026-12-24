"""Run inside Blender without a window:  blender -b --factory-startup -P Tools/storm_models.py
Makes the helicopter, its rotors, the raindrops, the splashes and the rooftop gear. Writes FBX files to Saved/Chase/Models/.
Sizes in metres. The helicopter faces +X and its skids sit where ChaseHelicopter.cpp puts the bars he grabs: 1.3 m out, 2.1 m down."""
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

# --- helicopter ---------------------------------------------------------------
PAINT, GLASS, DARK, LAMP = range(4); SL = ['Paint', 'Glass', 'Dark', 'Lamp']
def curve(keys, x):
    """Smooth line through (x, values...) keys, falling x."""
    for i in range(len(keys) - 1):
        a, b = keys[i], keys[i + 1]
        if b[0] <= x <= a[0]:
            t = (a[0] - x) / (a[0] - b[0]); p, n = keys[max(0, i - 1)], keys[min(len(keys) - 1, i + 2)]; out = []
            for k in range(1, len(a)):
                m1 = (b[k] - p[k]) / max(p[0] - b[0], 1e-6) * (a[0] - b[0]); m2 = (n[k] - a[k]) / max(a[0] - n[0], 1e-6) * (a[0] - b[0])
                out.append((2 * t**3 - 3 * t * t + 1) * a[k] + (t**3 - 2 * t * t + t) * m1 + (3 * t * t - 2 * t**3) * b[k] + (t**3 - t * t) * m2)
            return out
    return keys[-1][1:]
def shell(keys, power, n, k):
    rings = []
    for i in range(n + 1):
        s = i / n; x = keys[0][0] + (keys[-1][0] - keys[0][0]) * (1 - math.cos(s * math.pi / 2) if s < .5 else (1 - math.cos(math.pi / 4)) + (s - .5) * 2 * math.cos(math.pi / 4))
        w, h, z = curve(keys, x); r = []
        for j in range(k):
            a = math.tau * j / k; c, d = math.cos(a), math.sin(a)
            r.append((x, w * math.copysign(abs(c) ** (2 / power), c), z + h * math.copysign(abs(d) ** (2 / power), d)))
        rings.append(r)
    return rings
BODY = [(3.35, .06, .06, -.42), (3.2, .38, .32, -.40), (2.8, .74, .68, -.28), (2.1, 1.02, 1.05, -.08), (1.2, 1.17, 1.30, .05), (0, 1.2, 1.36, .10), (-1.1, 1.1, 1.2, .2), (-1.9, .78, .82, .44), (-2.6, .46, .5, .6), (-3.3, .31, .34, .66), (-5.5, .24, .26, .74), (-8.95, .15, .17, .88)]
def skin(p):
    if not -0.75 < p.x < 3.05: return PAINT
    w, h, z = curve(BODY, p.x); up = (p.z - z) / h
    if p.x > 1.35: return PAINT if abs(p.y) < .05 or abs(p.x - 1.42) < .07 or up < -.42 + .25 * (3 - p.x) or up > .93 else GLASS     # windscreen
    if .05 < up < .80 and any(a < p.x < b for a, b in ((.30, 1.2), (-.68, .14))): return GLASS                                          # doors
    return PAINT
h = Mesh(SL); h.loft(shell(BODY, 2.5, 150, 72), skin)
COWL = [(1.25, .1, .06, 1.38), (.95, .42, .30, 1.42), (.2, .60, .46, 1.46), (-.9, .60, .48, 1.42), (-1.8, .48, .42, 1.25), (-2.7, .2, .22, 1.02)]
h.loft(shell(COWL, 2.8, 40, 32), lambda p: DARK if .45 < p.x < .85 and abs(p.y) > .3 else PAINT)
for s in (-1, 1):
    h.tube([(-1.5, .42 * s, 1.5), (-1.9, .58 * s, 1.62), (-2.25, .74 * s, 1.68)], .15, DARK, 16)                                         # exhausts
    h.tube([(2.75, 1.3 * s, -1.80), (2.55, 1.3 * s, -2.0), (2.25, 1.3 * s, -2.1), (0, 1.3 * s, -2.1), (-2.5, 1.3 * s, -2.1)], .06, DARK, 12)  # skids: he hangs from these
    for x in (1.15, -1.2): h.tube([(x, .35 * s, -1.12), (x, .75 * s, -1.22), (x, 1.08 * s, -1.55), (x, 1.3 * s, -2.08)], .05, DARK, 12)
    h.box((-6.9, .85 * s, .83), (.75, 1.5, .06), PAINT); h.box((-6.9, 1.6 * s, .9), (.8, .05, .5), PAINT)
    h.box((-.1, 1.21 * s, .1), (.03, .03, 1.7), DARK); h.box((1.3, 1.19 * s, -.35), (.16, .05, .05), DARK)
h.box((-8.85, 0, 1.55), (1.1, .1, 1.7), PAINT, .55, -.45); h.box((-8.6, 0, .35), (.8, .08, .8), PAINT, 1.5, .1)
h.tube([(-8.8, .05, 1.3), (-8.8, .32, 1.3)], .07, DARK); h.tube([(0, 0, 1.75), (0, 0, 2.12)], .11, DARK, 16)
h.tube([(1.2, 0, -1.28), (1.2, 0, -1.42)], .1, DARK); h.tube([(1.0, 0, -1.55), (1.42, 0, -1.6)], .2, DARK, 20); h.tube([(1.42, 0, -1.6), (1.44, 0, -1.6)], .18, LAMP, 20)   # searchlight
h.tube([(-.6, 0, -1.2), (-.6, 0, -1.5)], .015, DARK, 6); h.tube([(-4.2, 0, 1.0), (-4.3, 0, 1.35)], .012, DARK, 6)
h.save('SM_Helicopter')
def blades(name, n, radius, chord, thick, axis):
    g = Mesh(SL)
    for i in range(n):
        a = math.tau * i / n; rings = []
        for s in range(9):
            r = .18 + (radius - .18) * s / 8; c = chord * (.45 if s == 0 else 1); droop = .10 * (r / radius) ** 2 * (radius > 2); pts = []
            for u, w in ((.5, 0), (.25, .5), (-.1, .45), (-.5, 0), (-.1, -.3), (.25, -.35)):
                x, y, z = r, u * c, w * thick + droop; p = (x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a), z); pts.append(p if axis == 'z' else (p[0], p[2], p[1]))
            rings.append(pts)
        g.loft(rings, DARK)
    hub = [(0, 0, -.1), (0, 0, .12)] if axis == 'z' else [(0, -.08, 0), (0, .08, 0)]; g.tube(hub, .2 if radius > 2 else .09, DARK, 16); g.save(name)
blades('SM_Rotor', 4, 5.4, .30, .05, 'z'); blades('SM_TailRotor', 2, .95, .16, .03, 'y')

# --- rain and splashes ---------------------------------------------------------
# Tiny squares. The material throws each one to its place: UV0 is the corner, UV1 and UV2 the drop's own place from 0 to 1 and a random number.
def drops(name, n, each=1):        # each: drops that share one place and one moment, thrown up by the same raindrop
    g, a, b, c = Mesh(['Water']), [], [], []
    for i in range(n):
        if i % each == 0: x, y, z = (random.random() for _ in range(3))
        w = random.random(); u, v = i % 200 * .05, i // 200 * .05; g.add([(u - .01, v, 0), (u + .01, v, 0), (u + .01, v, .02), (u - .01, v, .02)], [(0, 1, 2, 3)], 0)      # side by side: thousands in one spot choke the importer
        a += [(0, 0), (1, 0), (1, 1), (0, 1)]; b += [(x, y)] * 4; c += [(z, w)] * 4
    g.save(name, [a, b, c])
drops('SM_Rain', 16000); drops('SM_Splashes', 35000, 7)

g, a = Mesh(['Bolt']), []                                                                                  # a lightning bolt, 900 m tall, with forks that thin out
rb = random.Random(11)
def fork(at, to, thick, level):
    n = 26 if level == 0 else 11; pts = []
    for i in range(n + 1):
        k = i / n; sway = (1 - abs(2 * k - 1)) * .5 + .35; j = sway * math.dist(at, to) * .055
        pts.append(tuple(at[q] + (to[q] - at[q]) * k + (rb.uniform(-j, j) if 0 < i < n else 0) for q in range(3)))
    for i in range(n):
        p, q, w, v = pts[i], pts[i + 1], thick * (1 - .6 * i / n * (level > 0)), thick * (1 - .6 * (i + 1) / n * (level > 0))
        for c in range(3):
            e, f = math.tau * c / 3, math.tau * (c + 1) / 3
            g.add([(p[0] + math.cos(e) * w, p[1] + math.sin(e) * w, p[2]), (p[0] + math.cos(f) * w, p[1] + math.sin(f) * w, p[2]), (q[0] + math.cos(f) * v, q[1] + math.sin(f) * v, q[2]), (q[0] + math.cos(e) * v, q[1] + math.sin(e) * v, q[2])], [(0, 1, 2, 3)], 0); a.extend([(level / 2, 0)] * 4)
        if level < 2 and i > 2 and rb.random() < (.34 if level == 0 else .2):
            turn, far = rb.uniform(0, math.tau), rb.uniform(90, 260) / (level + 1); fork(p, (p[0] + math.cos(turn) * far, p[1] + math.sin(turn) * far, max(0, p[2] - far * rb.uniform(.5, 1.1))), thick * .5, level + 1)
fork((60, -40, 900), (0, 0, 0), 1.6, 0); g.save('SM_Bolt', [a])

# --- rooftop gear ----------------------------------------------------------------
T = ['Metal', 'Dark', 'Paint', 'Glow']
g = Mesh(T); g.tube([(0, 0, 1.5), (0, 0, 4.0)], 1.35, 0, 40); g.tube([(0, 0, 4.0), (0, 0, 4.12), (0, 0, 4.4)], 1.39, 0, 40)              # water tank
for z in (1.9, 2.75, 3.6): g.tube([(0, 0, z), (0, 0, z + .07)], 1.38, 1, 40)
for x in (-.9, .9):
    for y in (-.9, .9): g.box((x, y, .75), (.14, .14, 1.5), 1)
    g.box((x, 0, 1.44), (.12, 2.2, .14), 1)
g.tube([(1.45, 0, 0), (1.45, 0, 3.9)], .06, 1); g.save('SM_WaterTank')
g = Mesh(T); g.box((0, 0, 1.1), (3.4, 2.2, 1.9), 2); g.box((0, 0, .08), (3.5, 2.3, .16), 1)                                              # chiller
for k in range(14): g.box((-1.55 + k * .238, -1.12, 1.1), (.05, .05, 1.6), 1); g.box((-1.55 + k * .238, 1.12, 1.1), (.05, .05, 1.6), 1)
for x in (-.85, .85):
    g.tube([(x, 0, 2.05), (x, 0, 2.3)], .72, 1, 32); g.tube([(x, 0, 2.3), (x, 0, 2.31)], .12, 0, 16)
    for a in range(6): g.box((x + .35 * math.cos(a * 1.047), .35 * math.sin(a * 1.047), 2.32), (.1, .1, .02), 0)
g.save('SM_Chiller')
g = Mesh(T); g.box((0, 0, 1.35), (3.2, 2.6, 2.7), 2); g.box((0, 0, 2.78), (3.6, 3.0, .16), 1); g.box((0, -1.32, 1.05), (1.0, .06, 2.1), 1); g.box((0, -1.45, 2.42), (.5, .16, .12), 3); g.save('SM_StairRoom')
g = Mesh(T)                                                                                                                               # pipes along an edge
for y, r, z in ((0, .16, .42), (.42, .11, .38), (.72, .08, .36)): g.tube([(-5, y, z), (5, y, z)], r, 0, 16)
for k in range(5): g.box((-4.4 + k * 2.2, .35, .13), (.12, 1.2, .26), 1)
g.save('SM_Pipes')
g = Mesh(T); g.tube([(0, 0, 0), (0, 0, 9)], .07, 1, 8); g.tube([(0, 0, 9), (0, 0, 13)], .03, 1, 8)                                        # aerial
for z, l in ((5.5, 1.2), (6.6, .9), (7.7, .7)): g.tube([(-l, 0, z), (l, 0, z)], .025, 1, 6); g.tube([(0, -l, z + .3), (0, l, z + .3)], .025, 1, 6)
g.box((0, 0, 13.1), (.22, .22, .22), 3); g.save('SM_Aerial')
g = Mesh(T); g.box((0, 0, .5), (.12, .12, 1.0), 1); g.box((0, 0, 1.05), (.34, .34, .16), 1); g.box((0, 0, 1.0), (.26, .26, .1), 3); g.save('SM_RoofLamp')   # low lamp by the edge
g = Mesh(T); g.box((0, 0, 3.6), (9, .25, 2.6), 1); g.box((0, -.14, 3.6), (8.7, .05, 2.3), 3)                                                # lit sign on legs
for x in (-3.5, 0, 3.5): g.box((x, .3, 1.8), (.14, .14, 3.6), 1)
g.save('SM_Sign')
