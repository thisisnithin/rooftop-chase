"""Run inside Blender on a finished simulation:  blender -b CACHE/splash.blend -P Tools/splash_frames.py -- NAME
Writes the simulated water, frame by frame from the moment the foot lands, to Saved/Chase/Water/NAME/. The still layer is left out: the roof has its own water.
UV1 and UV2 hold how fast each point moves, metres a second, so the game can fill in between two frames."""
import bpy, os, sys
import numpy as np
import openvdb
NAME = sys.argv[-1]; HIT, MOST = {'step': (4, 80000), 'blast': (1, 220000)}[NAME]; LEVEL = None; REAL = 3.14159 * 1.2 ** 2 * .0133 * 1000      # REAL: litres in the stomp, from swept and depth in splash_sim.py; first frame wanted, most triangles in one frame
CACHE = os.path.dirname(bpy.data.filepath);
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); OUT = os.path.join(ROOT, 'Saved', 'Chase', 'Water', NAME); os.makedirs(OUT, exist_ok=True)
for f in os.listdir(OUT): os.remove(os.path.join(OUT, f)) if f.startswith('SM_Water_') else None
s = bpy.context.scene; dom = bpy.data.objects['Domain']; wet = bpy.data.materials.new('SimWater'); box = [[q.co[k] for q in dom.data.vertices] for k in range(3)]; low = np.array([min(b) for b in box]); edge = [min(box[0]), max(box[0]), min(box[1]), max(box[1])];      # not bound_box: that is only as big as the water
total = 0
for fr in range(HIT, s.frame_end + 1):
    s.frame_set(fr); e = dom.evaluated_get(bpy.context.evaluated_depsgraph_get()); m = e.to_mesh(); m.calc_loop_triangles(); n = len(m.vertices)
    v = np.empty(n * 3, 'f'); m.vertices.foreach_get('co', v); v = v.reshape(-1, 3); t = np.empty(len(m.loop_triangles) * 3, 'i'); m.loop_triangles.foreach_get('vertices', t); t = t.reshape(-1, 3)
    g = openvdb.read(os.path.join(CACHE, 'data', 'fluid_data_%04d.vdb' % fr), 'velocity'); h = g.transform.voxelSize()[0]; size = [k + 2 for k in g.evalActiveVoxelBoundingBox()[1]]; a = np.zeros((*size, 3), 'f'); g.copyToArray(a)
    at = np.clip(((v - low) / h).astype(int), 0, np.array(size) - 1); sp = a[at[:, 0], at[:, 1], at[:, 2]] * h * 2.5      # the solver counts cells per 0.4 s; checked by moving one frame onto the next
    if NAME == 'blast':      # the drawn surface sits a little outside the water itself, so draw it in until it holds no more than there is
        LEVEL = .004
        for _ in range(4):
            q = v[t]; c = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]); litres = float(np.einsum('ij,ij->i', q[:, 0], c).sum() / 6 * 1000); area = float(np.linalg.norm(c, axis=1).sum() / 2)
            if litres <= REAL * 1.01: break
            out = np.zeros_like(v); [np.add.at(out, t[:, k], c) for k in range(3)]; v = v - out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-12) * min((litres - REAL) / 1000 / area, h * .25)
    if LEVEL is None: far = (np.abs(v[:, 0] - edge[0]) < (edge[1] - edge[0]) * .15) & (v[:, 2] > h * .7); LEVEL = float(np.percentile(v[far, 2], 95)) + h * .35; print('LEVEL', round(LEVEL, 4), flush=True)      # just above the still water
    v[:, 2] -= LEVEL; r = .06; ok = (v[:, 0] > edge[0] + r) & (v[:, 0] < edge[1] - r) & (v[:, 1] > edge[2] + r) & (v[:, 1] < edge[3] - r); t = t[(v[t, 2].max(1) > .002) & ok[t].all(1)]
    keep, back = np.unique(t, return_inverse=True); v, sp, t = v[keep], sp[keep], back.reshape(-1, 3); e.to_mesh_clear()
    if len(t) > MOST:      # fewer triangles where the surface is smooth, then the speeds again for the points that are left
        q = bpy.data.meshes.new('q'); q.from_pydata(v.tolist(), [], t.tolist()); o = bpy.data.objects.new('q', q); s.collection.objects.link(o); d = o.modifiers.new('d', 'DECIMATE'); d.ratio = MOST / len(t); z = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh(); z.calc_loop_triangles()
        v = np.empty(len(z.vertices) * 3, 'f'); z.vertices.foreach_get('co', v); v = v.reshape(-1, 3); t = np.empty(len(z.loop_triangles) * 3, 'i'); z.loop_triangles.foreach_get('vertices', t); t = t.reshape(-1, 3); bpy.data.objects.remove(o)
        at = np.clip(((v + (0, 0, LEVEL) - low) / h).astype(int), 0, np.array(size) - 1); sp = a[at[:, 0], at[:, 1], at[:, 2]] * h * 2.5
    name = 'SM_Water_%s_%02d' % (NAME, fr - HIT); me = bpy.data.meshes.new(name); me.from_pydata(v.tolist(), [], t.tolist()); me.materials.append(wet); me.polygons.foreach_set('use_smooth', [True] * len(t)); at = t.reshape(-1)
    for k, uv in enumerate((np.stack([v[at, 0], v[at, 1]], 1), np.stack([sp[at, 0], 1 + sp[at, 1]], 1), np.stack([sp[at, 2], 0 * at], 1))): me.uv_layers.new(name='UV%d' % k).data.foreach_set('uv', uv.astype('f').reshape(-1))      # Unreal turns V round and mirrors Y
    ob = bpy.data.objects.new(name, me); s.collection.objects.link(ob); bpy.ops.object.select_all(action='DESELECT'); ob.select_set(True); bpy.context.view_layer.objects.active = ob; total += len(t)
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + '.fbx'), use_selection=True, object_types={'MESH'}, mesh_smooth_type='FACE', add_leaf_bones=False, bake_anim=False); bpy.data.objects.remove(ob)
    away = np.hypot(v[:, 0], v[:, 1]); wall = away[v[:, 2] > .12]
    if fr % 4 == 0: print('FRAME', fr, 'litres', round(litres, 1) if NAME == 'blast' else '-', 'ring at', np.percentile(wall, [50, 90]).round(2) if len(wall) else 0, 'highest', round(float(v[:, 2].max()), 2), len(t), 'triangles, fastest m/s', round(float(np.abs(sp).max()), 1) if len(sp) else 0)
print('TOTAL', total)