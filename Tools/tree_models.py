"""Run inside Blender without a window:  blender -b --factory-startup -P Tools/tree_models.py -- [--look]
Grows Singapore rain trees: short dark trunk, wide flat umbrella crown. The branches reach for light (space colonization) and are as thick as the twigs they carry.
Writes the bare wood as Saved/Chase/Trees/SM_Wood_N.fbx and where each scanned twig sits as Trees/twigs_N.json. make_trees.py joins them inside Unreal. Metres, standing on 0."""
import bpy, json, math, os, random, sys
from mathutils import Vector, kdtree
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); OUT = os.path.join(ROOT, 'Saved', 'Chase', 'Trees'); os.makedirs(OUT, exist_ok=True)
TREES = [dict(seed=3, tall=14.0, wide=8.6, fork=4.2), dict(seed=11, tall=12.0, wide=7.4, fork=3.6), dict(seed=23, tall=15.5, wide=9.6, fork=4.8)]      # wide: radius of the crown
STEP, REACH, KILL, TIP, POWER = .30, 2.6, .62, .011, 2.35      # metres a branch grows at a time, how far it senses light, how near uses it up, radius of the thinnest wood, how branch thicknesses add up
def crown(t, r):
    """Points of light in a wide dome, mostly near its upper skin."""
    out = []
    while len(out) < 2600:
        a, d = r.uniform(0, math.tau), math.sqrt(r.random()); lump = 1 + .13 * math.sin(a * 3 + t['seed']) + .08 * math.sin(a * 5 + 2 * t['seed']); top = t['tall'] * (1 - .30 * d ** 2.2); low = t['fork'] + (t['tall'] - t['fork']) * (.34 + .16 * d)
        z = top - (top - low) * r.random() ** 1.7; out.append(Vector((math.cos(a) * d * t['wide'] * lump, math.sin(a) * d * t['wide'] * lump, z)))
    return out
def grow(t):
    r = random.Random(t['seed']); light = crown(t, r); pos, up = [Vector((0, 0, -.4))], [-1]; lean = Vector((r.uniform(-.06, .06), r.uniform(-.06, .06), 1))
    while pos[-1].z < t['fork']: pos.append(pos[-1] + (lean + Vector((r.gauss(0, .05), r.gauss(0, .05), 0))).normalized() * STEP); up.append(len(pos) - 2)
    base = len(pos) - 1
    for i in range(6):                                         # the big limbs that make its open vase shape
        a = math.tau * (i + r.uniform(-.25, .25)) / 6; last = base - r.randrange(3); d = Vector((math.cos(a), math.sin(a), r.uniform(.75, 1.15))).normalized()
        for k in range(r.randrange(8, 12)):
            d = (d + Vector((r.gauss(0, .10), r.gauss(0, .10), r.gauss(-.015, .06)))).normalized(); pos.append(pos[last] + d * STEP); up.append(last); last = len(pos) - 1
    way = [None] * len(pos); alive = list(range(len(light)))
    for _ in range(90):
        tree = kdtree.KDTree(len(pos)); [tree.insert(p, i) for i, p in enumerate(pos)]; tree.balance(); pull, left = {}, []
        for i in alive:
            p, n, d = tree.find(light[i])
            if d < KILL: continue
            left.append(i)
            if d < REACH or _ < 4: pull.setdefault(n, []).append((light[i] - p).normalized())
        alive = left
        if not pull or not alive: break
        added = 0
        for n, ds in pull.items():
            d = sum(ds, Vector()) / len(ds); back = (pos[n] - pos[up[n]]).normalized() if up[n] >= 0 else Vector((0, 0, 1)); d = (d.normalized() + back * .55 + Vector((r.gauss(0, .16), r.gauss(0, .16), r.gauss(.03, .12)))).normalized(); q = pos[n] + d * STEP
            if tree.find(q)[2] < STEP * .45: continue
            pos.append(q); up.append(n); added += 1
        if not added: break
    return r, pos, up
def wood(n, t):
    r, pos, up = grow(t); kids = [[] for _ in pos]; [kids[u].append(i) for i, u in enumerate(up) if u >= 0]; thick = [0.0] * len(pos); ends = [0] * len(pos)
    for i in reversed(range(len(pos))):                        # children always come after their parent
        thick[i] = (sum(thick[k] ** POWER for k in kids[i]) ** (1 / POWER)) if kids[i] else TIP; ends[i] = max((ends[k] + 1 for k in kids[i]), default=0)
    scale = .40 * t['wide'] / 8.6 / thick[1]; thick = [TIP + (x - TIP) * scale if x > TIP else x for x in thick]
    for _ in range(2): pos = [p if up[i] < 0 or not kids[i] else p * .5 + (pos[up[i]] + pos[max(kids[i], key=lambda k: thick[k])]) * .25 for i, p in enumerate(pos)]
    v, f, uv, starts = [], [], [], [(0, None)]
    while starts:                                              # one tube from every fork to a tip, always along the thickest child
        i, frm = starts.pop(); path = ([frm] if frm is not None else []) + [i]
        while kids[path[-1]]:
            last = path[-1]; main = max(kids[last], key=lambda k: thick[k]); starts += [(k, last) for k in kids[last] if k != main]; path.append(main)
        if len(path) < 2: continue
        first = thick[path[1]] if frm is not None else thick[path[0]]; sides = 20 if first > .2 else 12 if first > .07 else 7 if first > .03 else 5; a = None; along = r.uniform(0, 9); at = len(v); turns = max(1, round(math.tau * first / .55))
        for j, q in enumerate(path):
            p = pos[q]; d = (pos[path[min(j + 1, len(path) - 1)]] - pos[path[max(j - 1, 0)]]).normalized(); a = (a - d * a.dot(d)).normalized() if a else d.orthogonal().normalized(); b = d.cross(a); rad = min(thick[q], first * 1.05) if frm is not None else thick[q]
            if j: along += (p - pos[path[j - 1]]).length
            for k in range(sides + 1):
                q2 = math.tau * k / sides; root = 1 + (.75 * max(0, 1 - p.z / 1.1) ** 2 * (.7 + .5 * math.sin(q2 * 5 + 1)) if frm is None else 0); knot = 1 + .05 * math.sin(q2 * 3 + along * 1.7) + .03 * math.sin(q2 * 7 - along * 3); v.append(p + (a * math.cos(q2) + b * math.sin(q2)) * rad * root * knot); uv.append((k / sides * turns, along / 1.1))
            if j: f += [(at + (j - 1) * (sides + 1) + k, at + (j - 1) * (sides + 1) + k + 1, at + j * (sides + 1) + k + 1, at + j * (sides + 1) + k) for k in range(sides)]
    me = bpy.data.meshes.new('SM_Wood_%d' % n); me.from_pydata(v, [], f); me.polygons.foreach_set('use_smooth', [True] * len(f)); me.materials.append(bpy.data.materials.get('Bark') or bpy.data.materials.new('Bark')); lay = me.uv_layers.new(name='UV0')
    lay.data.foreach_set('uv', [c for l in me.loops for c in uv[l.vertex_index]]); ob = bpy.data.objects.new(me.name, me); bpy.context.scene.collection.objects.link(ob); bpy.ops.object.select_all(action='DESELECT'); ob.select_set(True); bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, me.name + '.fbx'), use_selection=True, object_types={'MESH'}, mesh_smooth_type='FACE', add_leaf_bones=False, bake_anim=False)
    twigs = []
    for i, p in enumerate(pos):
        if ends[i] > 3 or up[i] < 0 or p.z < t['fork'] + .8: continue
        d = (p - pos[up[i]]).normalized()
        for k in range(r.choice((2, 2, 3)) if ends[i] else 4):
            w = (d * r.uniform(.3, 1) + Vector((r.gauss(0, .55), r.gauss(0, .55), r.gauss(.28, .3)))).normalized(); twigs.append([round(c, 3) for c in (*p, *w, r.uniform(0, 360), r.uniform(1.0, 1.65))] + [r.randrange(5)])      # place, way it points, roll, size, which twig
    json.dump(twigs, open(os.path.join(OUT, 'twigs_%d.json' % n), 'w')); print('TREE', n, 'nodes', len(pos), 'wood faces', len(f), 'twigs', len(twigs), 'top', round(max(p.z for p in pos), 1), 'radius', round(max(math.hypot(p.x, p.y) for p in pos), 1)); return ob, twigs
for n, t in enumerate(TREES): wood(n, t)
