"""Run inside Blender without a window:  blender -b --factory-startup -P Tools/umbrella_model.py
An open umbrella, held at 0: eight ribs, cloth that sags between them, stretchers, steel shaft, bent handle. Metres. Writes Saved/Chase/Models/SM_Umbrella.fbx."""
import bpy, math, os
from mathutils import Vector
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); OUT = os.path.join(ROOT, 'Saved', 'Chase', 'Models'); R, TOP, DROP, RIBS = .56, .86, .27, 8
v, f, m, smooth = [], [], [], []
def skin(rings, mat, shut=True):
    n, k = len(v), len(rings[0]); v.extend(p for r in rings for p in r)
    for i in range(len(rings) - 1):
        for j in range(k if shut else k - 1): f.append((n + i * k + j, n + i * k + (j + 1) % k, n + (i + 1) * k + (j + 1) % k, n + (i + 1) * k + j)); m.append(mat); smooth.append(True)
def tube(path, r, mat, k=8):
    path = [Vector(p) for p in path]; rings = []
    for i, p in enumerate(path):
        t = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized(); a = t.cross(Vector((0, 0, 1)) if abs(t.z) < .9 else Vector((1, 0, 0))).normalized(); b = t.cross(a); rings.append([p + (a * math.cos(q) + b * math.sin(q)) * r for q in (math.tau * j / k for j in range(k))])
    skin(rings, mat)
def dome(t, a):
    """The cloth: tight over the ribs, hollow between them, scalloped at the edge."""
    between = abs(math.sin(a * RIBS / 2)); r = R * t * (1 - .055 * between ** 2 * t * t); return Vector((math.cos(a) * r, math.sin(a) * r, TOP - DROP * t ** 2.1 - .020 * between ** 2 * math.sin(math.pi * min(1, t)) + .012 * between ** 2 * t ** 6))
skin([[dome(max(.012, i / 18), math.tau * j / 96) for j in range(96)] for i in range(19)], 0)
for i in range(RIBS):
    a = math.tau * i / RIBS; tube([dome(max(.02, t / 14), a) - Vector((0, 0, .006)) for t in range(15)], .0022, 1, 5); q = dome(.52, a) - Vector((0, 0, .008)); tube([(math.cos(a) * .012, math.sin(a) * .012, TOP - .30), q], .002, 1, 5); e = dome(1, a); tube([e, e + (e - dome(.94, a)).normalized() * .018], .0035, 1, 6)
tube([(0, 0, -.06), (0, 0, TOP + .045)], .0055, 1, 10); tube([(0, 0, TOP - .325), (0, 0, TOP - .275)], .013, 2, 10)
tube([(0, 0, .10), (0, 0, -.10)] + [(.032 - .032 * math.cos(q), 0, -.10 - .032 * math.sin(q)) for q in (math.pi * i / 10 for i in range(1, 11))] + [(.064, 0, -.075)], .0125, 2, 12)
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
me = bpy.data.meshes.new('SM_Umbrella'); me.from_pydata([tuple(p) for p in v], [], f); [me.materials.append(bpy.data.materials.new(n)) for n in ('Umbrella', 'Metal', 'Handle')]; me.polygons.foreach_set('material_index', m); me.polygons.foreach_set('use_smooth', smooth); uv = me.uv_layers.new(name='UV0')
for l in me.loops: p = me.vertices[l.vertex_index].co; uv.data[l.index].uv = (p.x, p.y)
o = bpy.data.objects.new('SM_Umbrella', me); bpy.context.scene.collection.objects.link(o); o.select_set(True); bpy.context.view_layer.objects.active = o
bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, 'SM_Umbrella.fbx'), use_selection=True, object_types={'MESH'}, mesh_smooth_type='FACE', add_leaf_bones=False, bake_anim=False); print('MODEL umbrella', len(f))
