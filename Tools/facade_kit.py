"""Run inside Blender without a window:  blender -b --factory-startup -P Tools/facade_kit.py
The pieces every nearby building is put together from: one window bay per style, blinds, and furnished rooms to stand behind the glass.
Writes FBX files to Saved/Chase/Kit/. Metres. x runs along the wall from the left, -y points out to the street, z=0 is the bottom of the floor.
y=0 is the glass. Rooms are 4.8 m wide, 5.5 m deep and 3.6 m high and get stretched a little to fit."""
import bpy, bmesh, math, os, random
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); OUT = os.path.join(ROOT, 'Saved', 'Chase', 'Kit'); os.makedirs(OUT, exist_ok=True)
for o in list(bpy.data.objects): bpy.data.objects.remove(o)

class Piece:
    def __init__(self, slots): self.slots, self.v, self.f, self.m = slots, [], [], []
    def box(self, x0, x1, y0, y1, z0, z1, mat, round_=0.0, turn=0.0, about=None):
        """round_ cuts the edges at 45 degrees, so they catch light as real edges do."""
        b = bmesh.new(); bmesh.ops.create_cube(b, size=1)
        for v in b.verts: v.co = ((x0 + x1) / 2 + v.co.x * (x1 - x0), (y0 + y1) / 2 + v.co.y * (y1 - y0), (z0 + z1) / 2 + v.co.z * (z1 - z0))
        if round_: bmesh.ops.bevel(b, geom=b.edges[:], offset=round_, segments=1, affect='EDGES')
        self.take(b, mat, turn, about or ((x0 + x1) / 2, (y0 + y1) / 2))
    def rod(self, x, y, z0, z1, r, mat, n=12, r2=None):
        b = bmesh.new(); bmesh.ops.create_cone(b, cap_ends=True, segments=n, radius1=r, radius2=r if r2 is None else r2, depth=z1 - z0)
        for v in b.verts: v.co.x += x; v.co.y += y; v.co.z += (z0 + z1) / 2
        self.take(b, mat, 0, (0, 0))
    def take(self, b, mat, turn, about):
        n = len(self.v); c, s = math.cos(turn), math.sin(turn); b.verts.index_update()
        for v in b.verts: x, y = v.co.x - about[0], v.co.y - about[1]; self.v.append((about[0] + x * c - y * s, about[1] + x * s + y * c, v.co.z))
        for f in b.faces: self.f.append(tuple(n + v.index for v in f.verts)); self.m.append(self.slots.index(mat))
        b.free()
    def save(self, name):
        me = bpy.data.meshes.new(name); me.from_pydata(self.v, [], self.f); me.polygons.foreach_set('material_index', self.m); uv = me.uv_layers.new(name='UV0')
        for s in self.slots: me.materials.append(bpy.data.materials.get(s) or bpy.data.materials.new(s))
        for p in me.polygons:
            ax = max(range(3), key=lambda i: abs(p.normal[i])); u, w = ((1, 2), (0, 2), (0, 1))[ax]
            for li in p.loop_indices: q = me.vertices[me.loops[li].vertex_index].co; uv.data[li].uv = (q[u], q[w])
        ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob); bpy.ops.object.select_all(action='DESELECT'); ob.select_set(True); bpy.context.view_layer.objects.active = ob
        bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + '.fbx'), use_selection=True, object_types={'MESH'}, mesh_smooth_type='FACE', add_leaf_bones=False, bake_anim=False); print('PIECE', name, len(self.f))

# --- one window bay, one floor high ---------------------------------------------------------
# bay, floor, bottom band height, band depth, pier depth, pier width, panes across, crossbar height (0 for none)
BAYS = {'grid': (2.4, 3.6, 1.25, .45, .45, .95, 1, .72), 'ribbon': (3.6, 3.8, 1.55, .50, .30, .25, 3, 0), 'fins': (1.8, 3.7, .55, .20, .60, .40, 1, .30),
        'curtain': (1.6, 3.9, .22, .08, .10, .10, 1, .28), 'house': (2.2, 3.4, 1.50, .15, .15, 1.10, 2, .70)}
for style, (bay, floor, band, out, deep, pier, panes, cross) in BAYS.items():
    g = Piece(['Concrete', 'Frame', 'Rubber']); solid = 'Frame' if style == 'curtain' else 'Concrete'; r = .008 if style == 'curtain' else .02
    joint = .012                                                                       # the dark gap between cast panels
    g.box(joint, bay - joint, -out, .12, joint, band, solid, r)
    if style != 'curtain':
        g.box(joint * 2, bay - joint * 2, -out - .05, -out + .10, band - .07, band + .015, solid, .012)       # sill that throws the rain clear
        g.box(0, bay, -out + .06, .10, 0, floor, 'Rubber') if False else None
        g.box(0, bay, -out + .05, .05, 0, joint * 2, 'Rubber')
    for x0, x1 in ((0, pier / 2), (bay - pier / 2, bay)):
        g.box(x0, x1, -deep, .12, joint, floor, solid, r)
    a, b, z0, z1 = pier / 2, bay - pier / 2, band, floor                              # the opening
    t, y0, y1 = .055, -.075, .045
    for q in ((a, a + t, z0, z1), (b - t, b, z0, z1), (a, b, z0, z0 + t), (a, b, z1 - t, z1)): g.box(q[0], q[1], y0, y1, q[2], q[3], 'Frame', .006)
    for k in range(1, panes): x = a + (b - a) * k / panes; g.box(x - .028, x + .028, y0 - .02, y1, z0, z1, 'Frame', .006)
    if cross: z = z0 + (z1 - z0) * cross; g.box(a, b, y0 - .01, y1, z - .026, z + .026, 'Frame', .006)
    for q in ((a + t, a + t + .012, z0 + t, z1 - t), (b - t - .012, b - t, z0 + t, z1 - t), (a + t, b - t, z0 + t, z0 + t + .012), (a + t, b - t, z1 - t - .012, z1 - t)): g.box(q[0], q[1], -.02, .02, q[2], q[3], 'Rubber')
    g.save('SM_Bay_' + style)

g = Piece(['Cloth', 'Frame']); g.box(0, 1, .10, .108, -1, 0, 'Cloth'); g.box(0, 1, .092, .116, -1.02, -1, 'Frame'); g.save('SM_Blind')     # 1 m square, hung from the top

# --- rooms ---------------------------------------------------------------------------------
W, D, H, FLOOR, CEIL = 4.8, 5.5, 3.6, .30, 3.34
S = ['Paint', 'Carpet', 'Tiles', 'Light', 'Wood', 'White', 'Black', 'Screen', 'Leaf', 'Colour']
def desk(g, x, y, turn, rng):
    c = (x, y); a = dict(turn=turn, about=c)
    g.box(x - .8, x + .8, y - .38, y + .38, FLOOR + .71, FLOOR + .74, 'Wood', .004, **a)
    for u in (-.74, .74): g.box(x + u - .025, x + u + .025, y - .34, y + .34, FLOOR, FLOOR + .71, 'White', **a)
    for u in rng.choice(((-.3, .33), (0,))):
        g.box(x + u - .29, x + u + .29, y + .12, y + .145, FLOOR + .86, FLOOR + 1.21, 'Black', .004, **a); g.box(x + u - .275, x + u + .275, y + .117, y + .121, FLOOR + .875, FLOOR + 1.195, 'Screen', **a); g.box(x + u - .03, x + u + .03, y + .14, y + .17, FLOOR + .74, FLOOR + .95, 'Black', **a)
    g.box(x - .22, x + .22, y - .16, y - .02, FLOOR + .74, FLOOR + .76, 'Black', **a)
    if rng.random() < .7: u = rng.uniform(.45, .65); g.box(x + u - .11, x + u + .11, y - .25, y + .05, FLOOR + .74, FLOOR + .74 + rng.uniform(.03, .16), 'White', **a)
    chair(g, x + rng.uniform(-.15, .15) + math.sin(turn) * .62, y - math.cos(turn) * .62, turn + rng.uniform(-.7, .7))
def chair(g, x, y, turn):
    a = dict(turn=turn, about=(x, y)); g.box(x - .24, x + .24, y - .24, y + .24, FLOOR + .44, FLOOR + .51, 'Black', .02, **a); g.box(x - .22, x + .22, y - .27, y - .21, FLOOR + .58, FLOOR + 1.08, 'Black', .02, **a)
    g.rod(x, y, FLOOR + .08, FLOOR + .44, .03, 'White', 8)
    for k in range(5): g.box(x - .02, x + .02, y, y + .28, FLOOR + .04, FLOOR + .08, 'Black', turn=k * 1.257, about=(x, y))
def cabinet(g, x, w, h, rng):
    g.box(x, x + w, D - .47, D - .05, FLOOR, FLOOR + h, 'White', .006)
    for k in range(1, int(h / .4)): g.box(x + .01, x + w - .01, D - .476, D - .468, FLOOR + k * .4 - .006, FLOOR + k * .4 + .006, 'Black')
def shelf(g, x, w, rng):
    for z in (0, .42, .84, 1.26, 1.68, 2.1): g.box(x, x + w, D - .38, D - .05, FLOOR + z, FLOOR + z + .025, 'Wood')
    for u in (0, w - .025): g.box(x + u, x + u + .025, D - .38, D - .05, FLOOR, FLOOR + 2.12, 'Wood')
    for z in (0, .42, .84, 1.26, 1.68):
        u = .05
        while u < w - .15:
            b = rng.uniform(.03, .08); h = rng.uniform(.22, .34)
            if rng.random() < .85: g.box(x + u, x + u + b * .92, D - .33, D - .12, FLOOR + z + .025, FLOOR + z + .025 + h, rng.choice(('Colour', 'White', 'Black', 'Colour')))
            u += b
def plant(g, x, y, rng):
    g.rod(x, y, FLOOR, FLOOR + .38, .15, 'White', 14, .19)
    for k in range(26):
        a, tilt, l = rng.uniform(0, 6.28), rng.uniform(.15, .9), rng.uniform(.5, 1.0); n = len(g.v); c, s = math.cos(a), math.sin(a); w = rng.uniform(.03, .06); px, py, z = x, y, FLOOR + .36; prev = None
        for j in range(5):
            t = j / 4; o = l * tilt * t * t; q = [(x + c * o - s * w * math.sin(3.0 * t + .14) * e, y + s * o + c * w * math.sin(3.0 * t + .14) * e, z + l * t * (1 - .35 * tilt * t)) for e in (-1, 1)]; g.v += q
            if j: i = n + j * 2; g.f.append((i - 2, i - 1, i + 1, i)); g.m.append(S.index('Leaf'))
def shell(g, left, right, door, rng, lights):
    g.box(0, W, .02, D, FLOOR - .1, FLOOR, 'Carpet'); g.box(0, W, .16, D, CEIL, CEIL + .1, 'Tiles'); g.box(0, W, D, D + .1, FLOOR, CEIL, 'Paint'); g.box(0, W, D - .02, D, FLOOR, FLOOR + .1, 'White')
    g.box(0, W, .05, .16, CEIL - .02, H, 'White')                                                   # box the blinds roll up into
    if left: g.box(0, .06, .16, D, FLOOR, CEIL, 'Paint')
    if right: g.box(W - .06, W, .16, D, FLOOR, CEIL, 'Paint')
    if door: x = door; g.box(x, x + .95, D - .03, D + .01, FLOOR, FLOOR + 2.1, 'Wood', .004); g.box(x + .8, x + .9, D - .08, D - .02, FLOOR + 1.0, FLOOR + 1.03, 'White')
    for x, y, a, b in lights:                                                                        # lamp set in the ceiling with a metal rim
        g.box(x - a / 2 - .03, x + a / 2 + .03, y - b / 2 - .03, y + b / 2 + .03, CEIL - .012, CEIL + .01, 'White'); g.box(x - a / 2, x + a / 2, y - b / 2, y + b / 2, CEIL - .02, CEIL - .005, 'Light')
    for x, y in ((1.2, 3.6), (3.6, 1.9)): g.rod(x, y, CEIL - .03, CEIL, .07, 'White', 12)
SIX = [(x, y, .3, 1.2) for x in (1.2, 3.6) for y in (1.1, 2.9, 4.6)]; SQUARE = [(x, y, .6, .6) for x in (1.2, 3.6) for y in (1.3, 3.9)]
R = random.Random(12)
g = Piece(S); shell(g, 0, 0, 3.4, R, SIX); [desk(g, x, y, t, R) for x, y, t in ((1.0, 1.3, 0), (3.3, 1.3, 0), (1.0, 3.2, math.pi), (3.3, 3.2, math.pi))]; cabinet(g, .3, 1.8, 1.2, R); g.save('SM_Room_0')            # open office
g = Piece(S); shell(g, 0, 0, 0, R, SIX); [desk(g, x, y, t, R) for x, y, t in ((1.3, 1.6, math.pi / 2), (3.5, 1.7, -math.pi / 2), (1.3, 3.6, math.pi / 2))]; shelf(g, .5, 2.4, R); plant(g, 4.4, 4.9, R); g.save('SM_Room_1')
g = Piece(S); shell(g, 1, 1, .5, R, SQUARE); g.box(1.0, 3.8, 2.0, 3.3, FLOOR + .71, FLOOR + .75, 'Wood', .01); g.box(1.8, 3.0, 2.4, 2.9, FLOOR, FLOOR + .71, 'Black')                                               # meeting room
[chair(g, x, y, t) for x in (1.3, 2.4, 3.5) for y, t in ((1.6, 0), (3.7, math.pi))]; g.box(1.7, 3.5, D - .07, D - .02, FLOOR + .95, FLOOR + 1.98, 'Black', .006); g.box(1.72, 3.48, D - .075, D - .069, FLOOR + .97, FLOOR + 1.96, 'Screen'); plant(g, .45, .8, R); g.save('SM_Room_2')
g = Piece(S); shell(g, 1, 0, 0, R, SQUARE); desk(g, 2.2, 2.3, math.pi, R); chair(g, 1.7, 3.6, math.pi); chair(g, 2.8, 3.6, math.pi); shelf(g, .3, 1.6, R); shelf(g, 2.1, 1.6, R); plant(g, 4.3, .7, R); g.box(.065, .09, 2.2, 3.6, FLOOR + 1.1, FLOOR + 2.0, 'Colour'); g.save('SM_Room_3')      # manager
def sofa(g, x, y, turn, w=2.0):
    a = dict(turn=turn, about=(x, y)); g.box(x - w / 2, x + w / 2, y - .42, y + .42, FLOOR + .08, FLOOR + .30, 'Colour', .03, **a); g.box(x - w / 2, x + w / 2, y + .22, y + .46, FLOOR + .25, FLOOR + .84, 'Colour', .05, **a)
    for e in (-1, 1): g.box(x + e * w / 2 - .10, x + e * w / 2 + .10, y - .43, y + .46, FLOOR + .08, FLOOR + .62, 'Colour', .04, **a)
    n = max(1, round(w / .8)); p = (w - .24) / n
    for k in range(n): u = x - w / 2 + .12 + k * p; g.box(u + .01, u + p - .01, y - .43, y + .22, FLOOR + .30, FLOOR + .47, 'Colour', .04, **a); g.box(u + .05, u + p - .05, y + .06, y + .24, FLOOR + .45, FLOOR + .82, 'White' if k % 2 else 'Colour', .05, **a)
def table(g, x, y, w, d, h, turn=0, top='Wood'):
    a = dict(turn=turn, about=(x, y)); g.box(x - w / 2, x + w / 2, y - d / 2, y + d / 2, FLOOR + h - .035, FLOOR + h, top, .008, **a)
    for u in (-1, 1):
        for v in (-1, 1): g.box(x + u * (w / 2 - .06) - .02, x + u * (w / 2 - .06) + .02, y + v * (d / 2 - .06) - .02, y + v * (d / 2 - .06) + .02, FLOOR, FLOOR + h - .035, 'Black', **a)
def pendant(g, x, y, z, r=.19):
    g.rod(x, y, z + .2, CEIL, .008, 'Black', 6); g.rod(x, y, z, z + .2, r, 'White', 20, r * .45); g.rod(x, y, z - .006, z + .002, r * .86, 'Light', 20)
def standing(g, x, y):
    g.rod(x, y, FLOOR, FLOOR + .03, .15, 'Black', 16); g.rod(x, y, FLOOR, FLOOR + 1.45, .013, 'Black', 8); g.rod(x, y, FLOOR + 1.42, FLOOR + 1.70, .19, 'Light', 20, .13)
def picture(g, x, z, w, h): g.box(x - w / 2, x + w / 2, D - .035, D - .001, z - h / 2, z + h / 2, 'Black', .004); g.box(x - w / 2 + .04, x + w / 2 - .04, D - .04, D - .03, z - h / 2 + .04, z + h / 2 - .04, 'Colour')
def curtains(g):
    for x0, x1 in ((.05, .75), (W - .75, W - .05)):
        n = 14
        for k in range(n): u = x0 + (x1 - x0) * k / n; g.box(u, u + (x1 - x0) / n * 1.05, .20 + .035 * (k % 2), .24 + .035 * (k % 2), FLOOR + .02, CEIL - .04, 'White' if k % 7 == 3 else 'Colour')
    g.box(.03, W - .03, .20, .29, CEIL - .05, CEIL - .02, 'White')
def cups(g, x, y, z, rng, n=5):
    for k in range(n): u, v = x + rng.uniform(-.4, .4), y + rng.uniform(-.2, .2); g.rod(u, v, z, z + .09, .035, rng.choice(('White', 'Colour')), 10)
BASE = [(x, y, .22, .22) for x in (1.0, 2.4, 3.8) for y in (1.2, 3.9)]
g = Piece(S); shell(g, 0, 1, 2.0, R, SQUARE); sofa(g, 1.3, 1.6, math.pi, 1.9); table(g, 1.3, 2.7, 1.0, .55, .40); sofa(g, 1.3, 3.8, 0, 1.9)                  # office pantry: sofas, counter, fridge, bar table
g.box(3.0, 4.7, D - .62, D - .05, FLOOR, FLOOR + .90, 'White', .01); g.box(2.98, 4.72, D - .64, D - .05, FLOOR + .90, FLOOR + .93, 'Black', .006); g.box(3.0, 4.7, D - .38, D - .05, FLOOR + 1.45, FLOOR + 2.15, 'Wood', .01); g.box(4.0, 4.68, 3.5, 4.2, FLOOR, FLOOR + 1.85, 'White', .02); cups(g, 3.8, D - .35, FLOOR + .93, R)
table(g, 3.5, 1.7, 1.3, .6, 1.05); cups(g, 3.5, 1.7, FLOOR + 1.05, R, 3); plant(g, 4.3, .75, R); pendant(g, 3.1, 1.7, FLOOR + 1.9); pendant(g, 3.9, 1.7, FLOOR + 1.9); picture(g, .95, FLOOR + 1.6, .9, .6); g.save('SM_Room_4')
g = Piece(S); shell(g, 1, 1, 3.7, R, BASE); sofa(g, 1.15, 2.7, math.pi / 2, 2.1); table(g, 2.3, 2.7, .6, 1.1, .38); g.box(4.3, 4.72, 1.8, 3.7, FLOOR, FLOOR + .45, 'Wood', .01); g.box(4.66, 4.71, 1.95, 3.55, FLOOR + .75, FLOOR + 1.68, 'Black', .006); g.box(4.652, 4.661, 1.98, 3.52, FLOOR + .78, FLOOR + 1.65, 'Screen')
g.box(1.6, 3.6, 1.7, 3.7, FLOOR, FLOOR + .012, 'Colour'); standing(g, .55, 4.3); plant(g, 4.35, 1.1, R); shelf(g, .3, 1.5, R); picture(g, 2.6, FLOOR + 1.6, 1.1, .75); curtains(g); g.save('SM_Room_5')                          # living room
g = Piece(S); shell(g, 1, 1, .4, R, BASE[:2]); g.box(1.6, 3.4, 2.9, 5.0, FLOOR + .10, FLOOR + .32, 'Wood', .02); g.box(1.62, 3.38, 2.92, 4.98, FLOOR + .32, FLOOR + .55, 'White', .06); g.box(1.58, 3.42, 2.86, 4.15, FLOOR + .42, FLOOR + .60, 'Colour', .06); g.box(1.5, 3.5, D - .10, D - .02, FLOOR, FLOOR + 1.15, 'Wood', .02)
for x in (2.05, 2.95): g.box(x - .34, x + .34, 4.45, 4.90, FLOOR + .54, FLOOR + .70, 'White', .06)
for x in (1.25, 3.75): g.box(x - .22, x + .22, 4.95, 5.4, FLOOR, FLOOR + .48, 'Wood', .01); g.rod(x, 5.15, FLOOR + .48, FLOOR + .70, .02, 'Black', 8); g.rod(x, 5.15, FLOOR + .68, FLOOR + .92, .14, 'Light', 18, .10)
g.box(4.15, 4.74, 1.0, 3.4, FLOOR, FLOOR + 2.3, 'Wood', .01); g.box(4.14, 4.15, 2.19, 2.21, FLOOR + .1, FLOOR + 2.2, 'Black'); picture(g, 2.5, FLOOR + 1.75, 1.2, .5); curtains(g); g.save('SM_Room_6')                       # bedroom
g = Piece(S); shell(g, 1, 0, 0, R, BASE); g.box(.06, .66, 1.6, 5.3, FLOOR, FLOOR + .88, 'White', .01); g.box(.06, .68, 1.58, 5.32, FLOOR + .88, FLOOR + .92, 'Black', .006); g.box(.06, .42, 1.6, 4.4, FLOOR + 1.45, FLOOR + 2.2, 'Wood', .01); g.box(.06, .72, .8, 1.5, FLOOR, FLOOR + 1.85, 'White', .02)
for k in range(1, 6): g.box(.655, .665, 1.6 + k * .62 - .004, 1.6 + k * .62 + .004, FLOOR + .08, FLOOR + .86, 'Black')
table(g, 2.9, 2.6, 1.7, .9, .75); [chair(g, x, y, t) for x in (2.45, 3.35) for y, t in ((1.9, 0), (3.3, math.pi))]; cups(g, 2.9, 2.6, FLOOR + .75, R, 6); [pendant(g, x, 2.6, FLOOR + 1.55) for x in (2.5, 3.3)]; cups(g, .4, 3.4, FLOOR + .92, R, 5); shelf(g, 2.0, 2.2, R); g.save('SM_Room_7')      # kitchen with a dining table

for name, arm in (('SM_Signal', 0), ('SM_SignalArm', 1)):       # traffic lights: the driver comes along +x and looks at them; the arm reaches out over the road to the driver's right
    g = Piece(['Frame', 'Black', 'Red', 'Amber', 'Green']); g.rod(0, 0, .15, 1.2, .09, 'Frame', 16); g.rod(0, 0, 1.2, 5.75 if arm else 3.65, .075 if arm else .055, 'Frame', 16, .06 if arm else .05); g.box(-.16, .16, -.16, .16, .15, .19, 'Frame', .01)
    heads = [(0, 2.95)] + ([(-4.6, 5.65)] if arm else [])
    if arm: g.box(-.05, .05, -5.0, .05, 5.60, 5.70, 'Frame', .015)
    for y, z in heads:
        g.box(-.34, -.10, y - .19, y + .19, z - .55, z + .55, 'Black', .03); g.box(-.115, -.10, y - .33, y + .33, z - .69, z + .69, 'Black', .004); g.box(-.10, .0, y - .03, y + .03, z - .4, z - .34, 'Frame'); g.box(-.10, .0, y - .03, y + .03, z + .34, z + .4, 'Frame')
        for k, colour in enumerate(('Red', 'Amber', 'Green')):
            c = z + .34 - k * .34; m = 20; n = len(g.v); g.v += [(-.352, y, c)] + [(-.345, y + .135 * math.cos(math.tau * i / m), c + .135 * math.sin(math.tau * i / m)) for i in range(m)]
            for i in range(m): g.f.append((n, n + 1 + (i + 1) % m, n + 1 + i)); g.m.append(g.slots.index(colour))
            for i in range(m // 2 + 1):                                                  # the hood that keeps rain and sun off
                n = len(g.v); a0, a1 = math.pi * i / (m // 2 + 1), math.pi * (i + 1) / (m // 2 + 1)
                for d in (0, .008): g.v += [(-.34, y + (.150 + d) * math.cos(a0), c + (.150 + d) * math.sin(a0)), (-.34, y + (.150 + d) * math.cos(a1), c + (.150 + d) * math.sin(a1)), (-.56, y + (.150 + d) * math.cos(a1), c + (.150 + d) * math.sin(a1)), (-.56, y + (.150 + d) * math.cos(a0), c + (.150 + d) * math.sin(a0))]
                g.f += [(n, n + 1, n + 2, n + 3), (n + 7, n + 6, n + 5, n + 4), (n + 3, n + 2, n + 6, n + 7)]; g.m += [g.slots.index('Black')] * 3
    g.save(name)

g = Piece(['Glass']); g.v, g.f, g.m = [(0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)], [(0, 1, 2, 3)], [0]; g.save('SM_PaneSheet')      # one sheet of window glass, stretched over a whole side
g = Piece(['Frame', 'Light']); g.rod(0, 0, 0, 1.1, .11, 'Frame', 16); g.rod(0, 0, 1.1, 9, .075, 'Frame', 16, .05); g.box(-.03, .03, -1.9, .05, 8.93, 8.99, 'Frame', .008); g.box(-.14, .14, -2.4, -1.7, 8.86, 8.97, 'Frame', .02); g.box(-.11, .11, -2.35, -1.8, 8.845, 8.862, 'Light'); g.save('SM_StreetLamp')
