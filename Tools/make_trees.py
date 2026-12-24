"""Run inside Unreal after tree_models.py (Blender) and make_city_materials.py: joins the wood and the scanned twigs into SM_RainTree_N, and makes SM_Hedge (3 m run) and SM_Tropic (a clump of big leaves). Safe to run twice."""
import unreal, json, math, os, random
EAL = unreal.EditorAssetLibrary; T, V = unreal.Transform, unreal.Vector; KIT = '/Game/Krrish/City/Kit/'; MATS = '/Game/Krrish/City/Materials/'; SCANS = '/ProceduralVegetationEditor/SampleAssets/StarterContent/'
SRC = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()) + 'Chase/Trees/'; ONLY = globals().get('TREES_ONLY'); done = {}
def loose(path, light=False):
    """light: the 1,100 triangle version of a twig. The scan itself has 15,000, which makes a tree of 34 million."""
    m = unreal.DynamicMesh(); lod = unreal.GeometryScriptMeshReadLOD(); lod.lod_type = unreal.GeometryScriptLODType.RENDER_DATA if light else unreal.GeometryScriptLODType.SOURCE_MODEL; lod.lod_index = 0; unreal.GeometryScript_AssetUtils.copy_mesh_from_static_mesh(unreal.load_asset(path), m, unreal.GeometryScriptCopyMeshFromAssetOptions(), lod); return m
def place(p, way, roll, size):
    """Stand a twig at p (metres) so that its stem, which runs up Z, points along way."""
    x = unreal.MathLibrary.make_rot_from_zx(V(*way), V(math.cos(roll), math.sin(roll), .1)); return T(V(*[c * 100 for c in p]), x, V(size, size, size))
def join(name, parts, mats, wood=None):
    g = unreal.DynamicMesh()
    for src, places in parts:
        if places: unreal.GeometryScript_MeshEdits.append_mesh_transformed(g, src, places, T(), False, False)
    if wood: unreal.GeometryScript_Materials.remap_material_i_ds(wood, 0, 1); unreal.GeometryScript_MeshEdits.append_mesh(g, wood, T(), False)
    path = KIT + name; o = unreal.GeometryScriptCopyMeshToAssetOptions(); o.replace_materials = True; o.new_materials = [unreal.load_asset(MATS + n) for n in mats]; o.enable_recompute_normals = False; o.enable_recompute_tangents = True; o.apply_nanite_settings = True; n = unreal.MeshNaniteSettings(); n.enabled = True; n.shape_preservation = unreal.NaniteShapePreservation.PRESERVE_AREA; n.fallback_target = unreal.NaniteFallbackTarget.PERCENT_TRIANGLES; n.fallback_percent_triangles = min(1, 160000 / g.get_triangle_count());      # leaves grow as they get fewer; the light rays see the fallback, so it needs leaves too
    o.new_nanite_settings = n
    if not EAL.does_asset_exist(path):
        c = unreal.GeometryScriptCreateNewStaticMeshAssetOptions(); c.enable_nanite = True; c.enable_collision = False; unreal.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(parts[0][0], path, c)      # one twig, so that the whole is built only once
    unreal.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(g, unreal.load_asset(path), o, unreal.GeometryScriptMeshWriteLOD()); m = unreal.load_asset(path); EAL.save_loaded_asset(m, False); b = m.get_bounds(); done[name] = [g.get_triangle_count(), [round(c / 50, 1) for c in (b.box_extent.x, b.box_extent.y, b.box_extent.z)]]
twig = [loose(SCANS + 'DeciduousTree_01/Instances/Leaf_Twig_0%d' % k, True) for k in range(1, 6)]
for i in range(3):
    if ONLY and i not in ONLY: continue
    t = unreal.AssetImportTask(); o = unreal.FbxImportUI(); o.import_mesh, o.import_materials, o.import_textures, o.import_as_skeletal = True, False, False, False; o.mesh_type_to_import = unreal.FBXImportType.FBXIT_STATIC_MESH; o.static_mesh_import_data.set_editor_property('auto_generate_collision', False); o.static_mesh_import_data.set_editor_property('generate_lightmap_u_vs', False)
    t.filename, t.destination_path, t.automated, t.save, t.replace_existing, t.options = SRC + 'SM_Wood_%d.fbx' % i, KIT[:-1], True, False, True, o; unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    at = [[] for _ in twig]; [at[w[8]].append(place((w[0], -w[1], w[2]), (w[3], -w[4], w[5]), math.radians(w[6]), w[7])) for w in json.load(open(SRC + 'twigs_%d.json' % i))]
    join('SM_RainTree_%d' % i, list(zip(twig, at)), ('M_Leaf', 'M_Bark'), loose(KIT + 'SM_Wood_%d' % i)); EAL.delete_asset(KIT + 'SM_Wood_%d' % i)
if not ONLY:
    r = random.Random(5); at = [[] for _ in twig]
    for k in range(260):                                       # a clipped hedge: dense, 1 m high, 1 m deep
        x, y, z = r.uniform(-1.5, 1.5), r.uniform(-.42, .42), r.uniform(0, .72); at[r.randrange(5)].append(place((x, y, z), (r.gauss(0, .3), y * 1.6 + r.gauss(0, .3), r.uniform(.5, 1)), r.uniform(0, 6.28), r.uniform(.55, .85)))
    join('SM_Hedge', list(zip(twig, at)), ('M_Leaf', 'M_Bark')); leaf = [loose(SCANS + 'Plant_01/Instances/Leaf_0%d' % k, True) for k in range(1, 6)]; at = [[] for _ in leaf]
    for c in range(5):                                         # five rosettes of long, arching leaves
        cx, cy = r.uniform(-.9, .9), r.uniform(-.35, .35)
        for k in range(15): a = k * 2.4 + r.uniform(-.2, .2); tilt = r.uniform(.25, 1.15); at[r.randrange(5)].append(place((cx + .05 * math.cos(a), cy + .05 * math.sin(a), .02), (math.cos(a) * math.sin(tilt), math.sin(a) * math.sin(tilt), math.cos(tilt)), a, r.uniform(1.2, 2.1)))
    join('SM_Tropic', list(zip(leaf, at)), ('M_BigLeaf',))
json.dumps(done)
