"""Run inside Unreal after people_models.py for Hero (Blender): builds his body on the skeleton his animations use, his skin, clothes, mask and coat, and gives them to BP_Hero. Safe to run twice."""
import unreal, json, struct, array
ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()); src = open(ROOT + 'Tools/make_city_materials.py', encoding='utf-8').read(); ONLY = None; exec(src[:src.index('# --- wet roof')])      # the material writer
PATH, SAVED, HAIR = '/Game/Krrish/Hero/Body', ROOT + 'Saved/Chase/People/Hero/', '/MetaHumanCharacter/Optional/Grooms/GroomAssets/Hair/'; TOOLS = unreal.AssetToolsHelpers.get_asset_tools(); LOOK = json.load(open(SAVED + 'look.json')); MANNY = unreal.load_asset('/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple')
# --- wet leather and cloth: grain, creases, drops that sit on it and runs of water --------------------------------
SURFACE = """
	struct S {
		static float2 panel(float2 p) { float side = min(p.x, 150 - p.x); float2 best = side < 76 - p.y ? float2(side, p.y) : float2(76 - p.y, p.x); float at[4] = { 11.0, 36.0, 54.5, 75.0 }; for (int i = 0; i < 4; ++i) { float d = side - at[i]; if (abs(d) < abs(best.x)) best = float2(d, p.y); } return best; }		// the edges, and the seams that come down from the upper half
		static float hash(float2 p) { return frac(sin(dot(p, float2(127.1, 311.7))) * 43758.5453); }
		static float noise(float2 p) { float2 i = floor(p), f = frac(p); f = f * f * (3 - 2 * f); return lerp(lerp(hash(i), hash(i + float2(1, 0)), f.x), lerp(hash(i + float2(0, 1)), hash(i + 1), f.x), f.y); }
		static float cell(float2 p) { float2 i = floor(p), f = frac(p); float a = 9, b = 9; for (int y = -1; y <= 1; ++y) for (int x = -1; x <= 1; ++x) { float2 o = float2(x, y); float d = length(o + float2(hash(i + o), hash(i + o + 57)) - f); if (d < a) { b = a; a = d; } else b = min(b, d); } return saturate((b - a) * 3); }
		static float bead(float2 p, float size, out float on) { float2 i = floor(p / size), f = frac(p / size) - 0.5; float r = 0.10 + 0.24 * hash(i + 3); float2 o = (float2(hash(i), hash(i + 91)) - 0.5) * (1 - 2 * r); float k = 1 - dot(f - o, f - o) / (r * r); on = step(0.45, hash(i + 17)) * saturate(k * 6); return sqrt(saturate(k)) * r * size * on; }
		static float crease(float2 p) { float2 q = p + float2(3.5 * noise(p * 0.11), 3 * noise(p * 0.13 + 5)); return 0.60 * noise(float2(q.x * 0.26, q.y * 0.070)) + 0.26 * noise(float2(q.x * 0.5 + q.y * 0.22, q.y * 0.26 - q.x * 0.1)) + 0.09 * noise(q * 0.95); }
		static float high(float2 p, float2 seam, float2 down, float grain, float weave, out float wet) {
			float a, b, c; float h = grain * (0.012 * cell(p * 5.5) + 0.05 * noise(p * 0.55) + 0.02 * noise(p * 1.7)); h += weave * 0.006 * (abs(frac(p.x * 9) - 0.5) + abs(frac(p.y * 9) - 0.5));
			h += Stitched * (0.035 * exp(-pow((seam.x - 0.5) / 0.06, 2)) * (step(abs(frac(seam.y / 0.42) - 0.5), 0.36) * 2 - 1) + 0.05 * exp(-pow((seam.x - 0.25) / 0.2, 2)));
			float w = bead(p, 0.55, a) + bead(p + 7.3, 0.31, b); float2 q = float2(down.x / 1.6, down.y / 34 + hash(float2(floor(down.x / 1.6), 5)) * 9); float2 f = frac(q); float across = (f.x - 0.5 - 0.12 * sin(down.y * 0.8 + floor(q.x) * 3)) / 0.10; c = saturate(1 - across * across) * step(0.62, hash(floor(q))) * smoothstep(0, 0.1, f.y) * smoothstep(1, 0.7, f.y);
			wet = saturate(a + b + c); return h + 0.55 * w + 0.03 * c; } };
	float w0, w1, w2; float2 p = Uv * Size; float2 v = Down; float2 dx = Dx * Size, dy = Dy * Size; float near = saturate(1.6 - 6 * max(length(dx), length(dy)));
	float h = S::high(p, SEAM(p), v, Grain, Weave, w0), hx = S::high(p + dx, SEAM(p + dx), v + VDx, Grain, Weave, w1) - h, hy = S::high(p + dy, SEAM(p + dy), v + VDy, Grain, Weave, w2) - h; Wet = w0 * near;
	float3 r1 = cross(Py, N), r2 = cross(N, Px); float d = dot(Px, r1); float3 g = sign(d) * (hx * r1 + hy * r2) * near; float3 n = abs(d) > 1e-9 ? normalize(abs(d) * N - g) : N; n = normalize(n + Broad - N);
	#if CREASED		// soft creases of worn leather, a few cm across. The upper half has its own baked in; without these the lower half looks like another material from three metres away
		float still = saturate(1.7 - 0.9 * max(length(dx), length(dy))); float c0 = S::crease(p), cx = S::crease(p + dx) - c0, cy = S::crease(p + dy) - c0; float3 e = sign(d) * (cx * r1 + cy * r2) * still * Creased; n = abs(d) > 1e-9 ? normalize(n - e / abs(d)) : n;
	#endif
	return n;
"""
def worn(name, colour, dry, grain, weave, seam=None, sewn=None, crease=0.0, **props):
    """seam: how far a point is from the nearest edge and how far along it, in cm. sewn: the pictures with every panel seam and stitch, drawn in Blender."""
    m = Mat(name, tangent_space_normal=False, used_with_skeletal_mesh=True, **props); uv = m.uv(0); pos, nor, rest = m.node('WorldPosition'), m.node('VertexNormalWS'), m.node('VertexInterpolator'); m.link(m.node('PreSkinnedPosition'), rest, ''); size = m.vector('Size', (100, 100, 0, 0)); d = []
    down = m.code(F2, 'return %s;' % ('float2(P.x + P.y * 0.6, -P.z)' if sewn else 'Uv * Size.xy'), P=rest, Uv=uv, Size=size)
    for a in (uv, pos, down):
        for k in ('DDX', 'DDY'): e = m.node(k); m.link(a, e, ''); d.append(e)
    broad, marks = nor, None
    if sewn:
        t = m.node('TextureSampleParameter2D', parameter_name='Sewn', texture=unreal.load_asset(PATH + '/' + sewn[0]), sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL); m.link(uv, t, 'UVs'); broad = m.node('Transform', transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_TANGENT, transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD); m.link(t, broad, '')
        marks = m.node('TextureSampleParameter2D', parameter_name='Marks', texture=unreal.load_asset(PATH + '/' + sewn[1]), sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_MASKS); m.link(uv, marks, 'UVs')
    elif crease: marks = m.code(F3, 'float2 p = Uv * Size.xy; float2 i = floor(p / 9), f = frac(p / 9); f = f * f * (3 - 2 * f); float4 h = frac(sin(float4(dot(i, float2(127.1, 311.7)), dot(i + float2(1, 0), float2(127.1, 311.7)), dot(i + float2(0, 1), float2(127.1, 311.7)), dot(i + 1, float2(127.1, 311.7)))) * 43758.5453); float n = lerp(lerp(h.x, h.y, f.x), lerp(h.z, h.w, f.x), f.y); return float3(0, 0.05 + 0.30 * n * n, 0.72 + 0.28 * n);', Uv=uv, Size=size)
    else: marks = m.node('Constant3Vector', constant=unreal.LinearColor(0, .15, 1, 1))
    body = SURFACE.replace('* Size', '* Size.xy').replace('Stitched', '1' if seam else '0').replace('CREASED', '1' if crease else '0').replace('Creased', '%.3f' % crease).replace('SEAM(', 'S::seam(').replace('static float hash(float2 p) {', 'static float2 seam(float2 p) { return %s; }\n\t\tstatic float hash(float2 p) {' % (seam or 'float2(9, 0)'), 1)
    c = m.code(F3, body, [('Wet', F1)], Uv=uv, Size=size, Dx=d[0], Dy=d[1], Px=d[2], Py=d[3], VDx=d[4], VDy=d[5], Down=down, N=nor, Broad=broad, Grain=m.node('Constant', r=grain), Weave=m.node('Constant', r=weave)); m.out(c, 'NORMAL', 'return')
    b = m.code(F3, 'return (C.rgb * (1 + 1.6 * M.y) + 0.010 * M.x) * lerp(0.55, 1, M.z) * lerp(1, 0.8, W);', C=m.vector('Colour', colour), W=(c, 'Wet'), M=marks); m.out(b, 'BASE_COLOR'); m.out(m.code(F1, 'return lerp(%s + 0.12 * M.x + 0.10 * M.y, 0.05, W);' % dry, W=(c, 'Wet'), M=marks), 'ROUGHNESS'); m.out(m.node('Constant', r=.5), 'SPECULAR'); m.done()
def picture(file, name, kind):
    t = unreal.AssetImportTask(); t.filename, t.destination_path, t.destination_name, t.automated, t.replace_existing, t.save = SAVED + file + '.png', PATH, name, True, True, False; TOOLS.import_asset_tasks([t]); a = unreal.load_asset(PATH + '/' + name)
    if kind != 'colour': a.set_editor_property('srgb', False)      # 'tone' is raw numbers for the engine's body skin
    if kind == 'normal': a.set_editor_property('compression_settings', unreal.TextureCompressionSettings.TC_NORMALMAP)
    if kind == 'mask': a.set_editor_property('compression_settings', unreal.TextureCompressionSettings.TC_MASKS)
    EAL.save_loaded_asset(a, False); return PATH + '/' + name
for file, name, kind in (('Face_Painted', 'T_Hero_Face', 'colour'), ('Face_N', 'T_Hero_Face_N', 'normal'), ('Body_BC', 'T_Hero_Body', 'tone'), ('Body_N', 'T_Hero_Body_N', 'normal'), ('Coat_N', 'T_Hero_Coat_N', 'normal'), ('Coat_M', 'T_Hero_Coat_M', 'mask')): picture(file, name, kind)
worn('M_HeroCoat', (.0085, .0083, .0085, 1), .34, 1.0, 0.0, sewn=('T_Hero_Coat_N', 'T_Hero_Coat_M'), two_sided=True); worn('M_HeroTrim', (.0085, .0083, .0085, 1), .33, 1.0, 0.0, seam='float2(p.y, p.x)', crease=.4, two_sided=True)
worn('M_HeroLoose', (.0085, .0083, .0085, 1), .34, 1.0, 0.0, seam='panel(p)', crease=.42, two_sided=True)
worn('M_HeroMask', (.012, .012, .013, 1), .28, .45, 0.0); worn('M_HeroShoe', (.011, .010, .009, 1), .30, .8, 0.0); worn('M_HeroCloth', (.014, .014, .017, 1), .62, .25, 1.0)
if not EAL.does_asset_exist(DIR + '/M_HeroMetal'): m = Mat('M_HeroMetal', used_with_skeletal_mesh=True); m.out(m.vector('Tone', (.55, .55, .56, 1)), 'BASE_COLOR'); m.out(m.node('Constant', r=1.0), 'METALLIC'); m.out(m.node('Constant', r=.25), 'ROUGHNESS'); m.done()
def inst(parent, name, colours=(), pictures=(), numbers=()):
    full = PATH + '/' + name; i = unreal.load_asset(full) if EAL.does_asset_exist(full) else TOOLS.create_asset(name, PATH, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew()); i.set_editor_property('parent', unreal.load_asset(parent if parent[0] == '/' else DIR + '/' + parent))
    for n, v in colours: MEL.set_material_instance_vector_parameter_value(i, n, unreal.LinearColor(*v))
    for n, v in pictures: MEL.set_material_instance_texture_parameter_value(i, n, unreal.load_asset(v))
    for n, v in numbers: MEL.set_material_instance_scalar_parameter_value(i, n, v)
    MEL.update_material_instance(i); EAL.save_loaded_asset(i, False); return i
loose = inst('M_HeroLoose', 'MI_Hero_CoatLoose', [('Size', (150, 76, 0, 0))])
# Skin, eyes and lashes are the scanned-human materials that ship with the engine: pores, light passing through skin, a real lens over the iris.
MH, LOOKDEV = '/MetaHumanCharacter/Materials/', '/MetaHumanCharacter/Lookdev_UHM/Eye/Materials/'; IRIS = [('Iris Primary Color Hue', .16), ('Iris Primary Color Value', .62), ('Iris Secondary Color Hue', .11), ('Iris Secondary Color Value', .45), ('Iris Global Saturation', 1.0), ('Fake AO Strength', .5), ('Corneal Limbus Density', .7)]
TONE = [(c + 'gain', 10) for c in 'rgb'] + list(zip(('rbias', 'gbias', 'bbias'), (100, 61, 42)))      # the engine's body skin is bias + gain * picture, in linear 0..255: this bias is the colour of his own neck
MATS = dict(Skin=inst(MH + 'MI_Skin_Head_UI_LOD0', 'MI_Hero_Face', pictures=[('Basecolor', PATH + '/T_Hero_Face'), ('Normal', PATH + '/T_Hero_Face_N')], numbers=[('Roughness Global Multiply', .82)] + TONE), Hands=inst(MH + 'MI_Skin_Body_MHC', 'MI_Hero_Hands', pictures=[('Basecolor', PATH + '/T_Hero_Body'), ('Normal', PATH + '/T_Hero_Body_N')], numbers=[('Roughness Global Multiply', .8), ('Show Top Underwear', 0), ('Palm Tint', .3)] + TONE),
    EyeL=inst(MH + 'MI_Eye_Left_MHC', 'MI_Hero_EyeL', numbers=IRIS), EyeR=inst(MH + 'MI_Eye_Right_MHC', 'MI_Hero_EyeR', numbers=IRIS), EyeShade=unreal.load_asset(LOOKDEV + 'MI_eye_occlusion_unified'), EyeWet=unreal.load_asset(LOOKDEV + 'MI_eye_lacrimal_fluid_unified'), Lash=unreal.load_asset(MH + 'MI_Eyelashes_HigherLODs'),
    Shirt=inst('M_HeroCloth', 'MI_Hero_Shirt', [('Colour', (.018, .018, .021, 1))]), Trousers=inst('M_HeroCloth', 'MI_Hero_Trousers', [('Colour', (.009, .009, .011, 1))]), Lace=inst('M_HeroCloth', 'MI_Hero_Lace', [('Colour', (.012, .012, .012, 1))]), Shoe=unreal.load_asset(DIR + '/M_HeroShoe'), Sole=unreal.load_asset(DIR + '/M_PersonSole'), Coat=inst('M_HeroCoat', 'MI_Hero_Coat', [('Size', (147, 147, 0, 0))]), Trim=unreal.load_asset(DIR + '/M_HeroTrim'), Mask=unreal.load_asset(DIR + '/M_HeroMask'), Metal=unreal.load_asset(DIR + '/M_HeroMetal'))
missing = [k for k, v in MATS.items() if not v]
if missing: raise RuntimeError('no material for %s' % missing)
hair = inst(MH + 'MI_Hair', 'MI_Hero_Hair', numbers=[('hairMelanin', .74), ('hairRedness', .16), ('HairRoughness', .20), ('MelaninVariationFine', .14), ('MelaninVariationRough', .16), ('RoughnessVariation', .2)])
# --- his hair, with its physics switched on -------------------------------------
own = PATH + '/GR_Hero'; made = SAVED + 'hair.abc'; tag = str(os.path.getmtime(made)); groom = unreal.load_asset(own) if EAL.does_asset_exist(own) else None
if not groom or EAL.get_metadata_tag(groom, 'made') != tag:      # grown by hero_hair.py
    t = unreal.AssetImportTask(); t.filename, t.destination_path, t.destination_name, t.automated, t.replace_existing, t.save, t.options = made, PATH, 'GR_Hero', True, True, False, unreal.GroomImportOptions(); TOOLS.import_asset_tasks([t]); groom = unreal.load_asset(own); EAL.set_metadata_tag(groom, 'made', tag)
groups = list(groom.get_editor_property('hair_groups_physics'))
for q in groups:
    e = q.get_editor_property('solver_settings'); e.set_editor_property('enable_simulation', True); e.set_editor_property('sub_steps', 5); e.set_editor_property('iteration_count', 14); e.set_editor_property('gravity_preloading', 1.0); q.set_editor_property('solver_settings', e)
    e = q.get_editor_property('strands_parameters'); e.set_editor_property('strands_density', 1.1); q.set_editor_property('strands_parameters', e)
    e.set_editor_property('strands_size', unreal.GroomStrandsSize.SIZE8); q.set_editor_property('strands_parameters', e)
    m = q.get_editor_property('material_constraints'); b = m.get_editor_property('bend_constraint'); c = b.get_editor_property('bend_scale'); c.import_text('(EditorCurveData=(Keys=((InterpMode=RCIM_Linear,Time=0.0,Value=1.0),(InterpMode=RCIM_Linear,Time=0.3,Value=0.7),(InterpMode=RCIM_Linear,Time=1.0,Value=0.2))))'); b.set_editor_property('bend_scale', c); m.set_editor_property('bend_constraint', b); q.set_editor_property('material_constraints', m); print('BEND', c.export_text()[:300])      # firm where it leaves the skin, loose at the ends
rule = list(groom.get_editor_property('hair_groups_interpolation')); q = rule[0].get_editor_property('interpolation_settings')
if abs(q.get_editor_property('hair_to_guide_density') - .02) > 1e-4: q.set_editor_property('hair_to_guide_density', .02); rule[0].set_editor_property('interpolation_settings', q); groom.set_editor_property('hair_groups_interpolation', rule)      # about 1300 hairs are simulated and the rest follow them
groom.set_editor_property('hair_groups_physics', groups); EAL.save_loaded_asset(groom, False); print('HAIR', len(groups), [str(q.get_editor_property('solver_settings').get_editor_property('niagara_solver')) for q in groups])
# --- the body, point by point, so every bone weight is the one worked out in Blender --------------------------------
info = json.load(open(SAVED + 'hero.json')); n, f = info['points'], info['faces']; h = open(SAVED + 'hero.bin', 'rb')
def read(kind, count): a = array.array(kind); a.frombytes(h.read(4 * count)); return a
p, nor, uv, bi, bw, tri, slot = read('f', n * 3), read('f', n * 3), read('f', n * 2), read('i', n * 8), read('f', n * 8), read('i', f * 3), read('i', f)
GE, GW, GN, GM = unreal.GeometryScript_MeshEdits, unreal.GeometryScript_BoneWeights, unreal.GeometryScript_NewAssetUtils, unreal.GeometryScript_Materials
V, V2 = unreal.Vector, unreal.Vector2D; b = unreal.GeometryScriptSimpleMeshBuffers(); b.vertices = [V(*p[i * 3:i * 3 + 3]) for i in range(n)]; b.normals = [V(*nor[i * 3:i * 3 + 3]) for i in range(n)]; b.uv0 = [V2(*uv[i * 2:i * 2 + 2]) for i in range(n)]; b.triangles = [unreal.IntVector(*tri[i * 3:i * 3 + 3]) for i in range(f)]
d = unreal.DynamicMesh(); GE.append_buffers_to_mesh(d, b, 0); GM.enable_material_i_ds(d)
ids = unreal.GeometryScript_List.convert_array_to_index_list(list(slot), unreal.GeometryScriptIndexType.MATERIAL_ID)
GM.set_all_triangle_material_i_ds(d, ids)
skeleton = MANNY.get_editor_property('skeleton'); like = unreal.DynamicMesh(); lod = unreal.GeometryScriptMeshReadLOD(); lod.lod_type = unreal.GeometryScriptLODType.SOURCE_MODEL; unreal.GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh(MANNY, like, unreal.GeometryScriptCopyMeshFromAssetOptions(), lod); GW.copy_bones_from_mesh(like, d); GW.mesh_create_bone_weights(d, True)
index = {k: next(x for x in reversed(GW.get_bone_index(d, k)) if type(x) is int) for k in info['bones']}; names = [index[k] for k in info['bones']]
for i in range(n):
    q = []
    for j in range(i * 8, i * 8 + 8):
        if bw[j] > .004: k = unreal.GeometryScriptBoneWeight(); k.bone_index = names[bi[j]]; k.weight = bw[j]; q.append(k)
    GW.set_vertex_bone_weights(d, i, q)
name = PATH + '/SK_Hero'; EAL.does_asset_exist(name) and EAL.delete_asset(name); c = unreal.GeometryScriptCreateNewSkeletalMeshAssetOptions(); c.enable_recompute_normals = False; c.enable_recompute_tangents = True; c.use_mesh_bone_proportions = True; c.materials = {s: MATS[s] for s in info['slots']}
made = GN.create_new_skeletal_mesh_asset_from_mesh(d, skeleton, name, c); sk = unreal.load_asset(name); sk.set_editor_property('physics_asset', MANNY.get_editor_property('physics_asset')); EAL.save_loaded_asset(sk, False)
# --- the loose half of the coat -------------------------------------------------------------------------------------
g = json.load(open(SAVED + 'coat.json')); full = PATH + '/DA_HeroCoat'
if not EAL.does_asset_exist(full): fac = unreal.DataAssetFactory(); fac.set_editor_property('data_asset_class', unreal.ChaseCoatShape); TOOLS.create_asset('DA_HeroCoat', PATH, unreal.ChaseCoatShape, fac)
a = unreal.load_asset(full); a.set_editor_property('columns', g['columns']); a.set_editor_property('rest', [V(*x) for x in g['rest']]); a.set_editor_property('sewn_rows', 2); a.set_editor_property('zipped_rows', 5); a.set_editor_property('weight', 2.0); a.set_editor_property('air', .10); a.set_editor_property('material', loose); EAL.save_loaded_asset(a, False)
bp = unreal.load_asset('/Game/Krrish/Hero/BP_Hero'); cdo = unreal.get_default_object(bp.generated_class()); cdo.get_editor_property('mesh').set_skeletal_mesh_asset(sk); cdo.set_editor_property('coat_shape', a); cdo.set_editor_property('hair_groom', groom); cdo.set_editor_property('hair_material', hair); cdo.set_editor_property('hair_offset', V(0, 0, 0)); unreal.BlueprintEditorLibrary.compile_blueprint(bp); EAL.save_loaded_asset(bp, False)
json.dumps(dict(points=n, triangles=d.get_triangle_count(), bones=len(index), root=[index['root'], index['pelvis']], box=str(sk.get_bounds().box_extent), slots=[str(x.material_slot_name) for x in sk.materials]))
