"""Run inside Blender without a window:  blender -b --factory-startup -P Tools/chunk_model.py
A broken lump of concrete, 1 m across, for what his stomp knocks loose."""
import bpy, bmesh, os, random
from mathutils import Vector, noise
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'Saved', 'Chase', 'Models', 'SM_Chunk.fbx')
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
random.seed(5); b = bmesh.new(); bmesh.ops.create_icosphere(b, subdivisions=4, radius=.5)
for k in range(11):                                        # cut flat faces, as concrete breaks
    n = Vector([random.gauss(0, 1) for _ in range(3)]).normalized(); d = random.uniform(.24, .40)
    for v in b.verts:
        over = v.co.dot(n) - d
        if over > 0: v.co -= n * over
for v in b.verts: v.co += v.co.normalized() * noise.noise(v.co * 9) * .025; v.co.z *= .7
me = bpy.data.meshes.new('SM_Chunk'); b.to_mesh(me); me.materials.append(bpy.data.materials.new('Concrete')); uv = me.uv_layers.new(name='UV0')
for p in me.polygons:
    for li in p.loop_indices: q = me.vertices[me.loops[li].vertex_index].co; uv.data[li].uv = (q.x + q.z * .5, q.y + q.z * .5)
ob = bpy.data.objects.new('SM_Chunk', me); bpy.context.scene.collection.objects.link(ob); ob.select_set(True); bpy.context.view_layer.objects.active = ob
bpy.ops.export_scene.fbx(filepath=OUT, use_selection=True, object_types={'MESH'}, mesh_smooth_type='FACE', add_leaf_bones=False, bake_anim=False); print('MODEL', len(me.polygons))
