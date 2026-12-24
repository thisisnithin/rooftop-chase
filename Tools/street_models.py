"""Run inside Blender without a window:  blender -b --factory-startup -P Tools/street_models.py
Makes the covered linkway that lines a Singapore pavement. Writes it to Saved/Chase/Models/. Trees are in tree_models.py, people in people_models.py.
Sizes in metres. Everything stands on 0. It runs along X."""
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

g = Mesh(['Metal', 'Light', 'Concrete'])                                                                               # 6 m of covered linkway
prof = [(-1.6, 2.72), (-1.0, 2.86), (0, 2.92), (1.0, 2.86), (1.6, 2.72)]
g.loft([[(x, y, z) for y, z in prof] + [(x, y, z - .07) for y, z in reversed(prof)] for x in (-3.02, 3.02)], 0)
for x in (-1.5, 1.5):
    for y in (-1.25, 1.25): g.tube([(x, y, 0), (x, y, 2.76)], .055, 0, 12); g.tube([(x, y, 0), (x, y, .12)], .10, 0, 12)
    g.box((x, 0, 2.72), (.09, 2.7, .10), 0)
g.box((0, 0, 2.80), (2.4, .10, .05), 1); g.box((0, -1.62, 2.70), (6.04, .10, .12), 0); g.box((0, 1.62, 2.70), (6.04, .10, .12), 0); g.box((0, 0, .06), (6.04, 3.0, .12), 2); g.save('SM_Linkway')
