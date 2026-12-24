"""Run inside Unreal after people_models.py (Blender): gives every dressed person the bones of the scan, makes skin, hair and cloth, and makes the walk with an umbrella held up. Safe to run twice.
WHO (a list of names) limits it to some people."""
import unreal, json, math, os
ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()); src = open(ROOT + 'Tools/make_city_materials.py', encoding='utf-8').read(); exec(src[:src.index('# --- wet roof')])      # the material writer
PEOPLE = '/Game/Krrish/People/'; SAVED = ROOT + 'Saved/Chase/People/'; HAIR = '/MetaHumanCharacter/Optional/Grooms/GroomAssets/Hair/'; F1, F3 = unreal.CustomMaterialOutputType.CMOT_FLOAT1, unreal.CustomMaterialOutputType.CMOT_FLOAT3
WALK = '/MetaHumanCharacter/Optional/Animation/UEFNAnimPreset/Locomotion/AS_MH_Neutral_Walk_Loop_F'; NAMES = globals().get('WHO') or ['Aoi', 'Bo', 'Sunita', 'Sookja', 'Kelvin', 'Lani']; report = {}
TOOLS = unreal.AssetToolsHelpers.get_asset_tools(); BODY_USE = dict(used_with_skeletal_mesh=True)
def own(m): return m.node('ScalarParameter', parameter_name='Own', default_value=.3, use_custom_primitive_data=True, primitive_data_index=0)
def picture(m, name, default, kind): e = m.node('TextureSampleParameter2D', parameter_name=name, texture=unreal.load_asset(default), sampler_type=getattr(unreal.MaterialSamplerType, 'SAMPLERTYPE_' + kind)); m.link(m.uv(0), e, 'UVs'); return e
# --- materials ------------------------------------------------------------------------------------------------
def bring(file, path, name, kind=None):
    t = unreal.AssetImportTask(); t.filename, t.destination_path, t.destination_name, t.automated, t.replace_existing, t.save = file, path, name, True, True, False; TOOLS.import_asset_tasks([t]); a = unreal.load_asset(path + '/' + name)
    if kind: a.set_editor_property('compression_settings', kind); a.set_editor_property('srgb', False)
    EAL.save_loaded_asset(a, False); return a
for n in NAMES: bring(SAVED + n + '/Face_Painted.png', PEOPLE + n, 'T_%s_Face' % n)
first = PEOPLE + NAMES[0] + '/T_%s_Face' % NAMES[0]
m = Mat('M_PersonSkin', shading_model=unreal.MaterialShadingModel.MSM_SUBSURFACE_PROFILE, **BODY_USE); a = picture(m, 'Face', first, 'COLOR'); m.out(a, 'BASE_COLOR', 'RGB')
r = m.code(F1, 'float damp = frac(sin(dot(floor(Uv * 260), float2(12.98, 78.23))) * 43758.5); return lerp(0.46, 0.30, smoothstep(0.80, 1.0, damp));', Uv=m.uv(0)); m.out(r, 'ROUGHNESS'); m.out(m.node('Constant', r=.42), 'SPECULAR'); m.out(m.node('Constant', r=.8), 'OPACITY'); m.done()
m = Mat('M_PersonHands', shading_model=unreal.MaterialShadingModel.MSM_SUBSURFACE_PROFILE, **BODY_USE); m.out(m.vector('Tone', (.5, .3, .2, 1)), 'BASE_COLOR'); m.out(m.node('Constant', r=.45), 'ROUGHNESS'); m.out(m.node('Constant', r=.8), 'OPACITY'); m.done()
m = Mat('M_PersonEye', **BODY_USE); c = m.code(F3, 'float r = length(Uv - 0.5); float3 white = float3(0.62, 0.58, 0.55) * smoothstep(0.52, 0.22, r); float ray = 0.75 + 0.5 * frac(sin(floor(atan2(Uv.y - 0.5, Uv.x - 0.5) * 40)) * 437.5); float3 iris = Iris.rgb * ray; float3 c = lerp(iris, white, smoothstep(0.145, 0.165, r)); return c * smoothstep(0.045, 0.06, r);', Uv=m.uv(0), Iris=m.vector('Iris', (.075, .036, .016, 1))); m.out(c, 'BASE_COLOR'); m.out(m.node('Constant', r=.05), 'ROUGHNESS'); m.done()
m = Mat('M_PersonHair', two_sided=True, blend_mode=unreal.BlendMode.BLEND_MASKED, opacity_mask_clip_value=.33, **BODY_USE); a = picture(m, 'Strands', HAIR + 'Hair_S_Casual/Hair_S_Casual_CardsAtlas_Attribute', 'MASKS')
c = m.code(F3, 'return lerp(float3(0.0045, 0.0035, 0.003), float3(0.022, 0.015, 0.011), saturate(T.g * 0.6 + T.b * 0.5)) * lerp(0.5, 1, saturate(T.r * 2)) + (Grey > 0.5 ? 0.16 * saturate(T.g + 0.25) : 0);', T=(a, 'RGB'), Grey=m.number('Grey', 0)); m.out(c, 'BASE_COLOR'); m.out(m.node('Constant', r=.33), 'ROUGHNESS')
d = m.node('MaterialFunctionCall', material_function=unreal.load_asset('/Engine/Functions/Engine_MaterialFunctions02/Utility/DitherTemporalAA')); k = m.code(F1, 'return saturate(R * 2.6);', R=(a, 'R')); m.link(k, d, 'Alpha Threshold'); m.out(d, 'OPACITY_MASK'); m.done()
CLOTH = """
	int k = (int)(frac(Own * %s) * 8); float high = 1 - Uv.y;
	float3 c = %s;
	float weave = 0.93 + 0.14 * frac(sin(dot(floor(Uv * 900), float2(12.98, 78.23))) * 43758.5); float wet = %s;
	Rough = lerp(0.90, 0.50, wet); return c * weave * lerp(1.0, 0.52, wet);
"""
shirts = 'k < 2 ? float3(0.62, 0.62, 0.60) : k == 2 ? float3(0.36, 0.46, 0.60) : k == 3 ? float3(0.045, 0.06, 0.11) : k == 4 ? float3(0.30, 0.31, 0.32) : k == 5 ? float3(0.025, 0.026, 0.03) : k == 6 ? float3(0.30, 0.13, 0.11) : float3(0.38, 0.42, 0.33)'
legs = 'k < 3 ? float3(0.016, 0.018, 0.026) : k < 5 ? float3(0.045, 0.046, 0.05) : k == 5 ? float3(0.03, 0.045, 0.085) : k == 6 ? float3(0.17, 0.14, 0.10) : float3(0.012, 0.012, 0.013)'
blot = '(0.5 + 0.5 * sin(Uv.x * 31 + 2 * sin(Uv.y * 23)) * sin(Uv.y * 37 + Uv.x * 11))'
# The wind in the clothes: the same gusts as the trees (SWAY in make_city_materials.py). HIGH is how far a point of cloth stands off, cm, always straight away from the body.
# P is the point on the garment as it was sewn, before the bones move it. Eye fades it out before ChaseCrowd.cpp switches it off.
WIND = """
struct FC
{
	// Waves that run down the cloth to its hem, 0 to 1. Whole numbers of them go round, so there is no seam.
	float ripple(float ring, float down, float t, float own) { return saturate(0.5 + 0.30 * sin(3 * ring + down * 0.19 - t * 15.7 + own * 40) + 0.22 * sin(5 * ring - down * 0.31 + t * 24.3 + own * 97) + 0.10 * sin(2 * ring + down * 0.47 - t * 33.1 + own * 61)); }
	// size: cm it fills out on the lee side, cm it flutters, cm it is pressed in on the windward side.
	float push(float lee, float into, float slack, float rip, float ring, float down, float own, float blow, float3 size)
	{
		float fold = 0.5 + 0.5 * sin(7 * ring + down * 0.16 + own * 23);
		return blow * (slack * slack * lee * size.x * (0.8 + 0.2 * rip) + smoothstep(0.45, 1.0, slack) * (0.2 + 0.8 * lee) * (1 - into) * size.y * rip - slack * into * size.z * (0.4 + 0.6 * fold));
	}
} C;
	float3 at = W; float fade = saturate((2400 - distance(at, Eye.xyz)) / 900); if (fade <= 0) return 0;
	float gust = 0.55 + 0.45 * sin(Now * 0.5 + (at.x + at.y) / 4000) + 1.5 * Fall.w, blow = saturate(gust / 2.5); float3 way = float3(normalize(Fall.xy + 0.001), 0);
	float high = 1 - Uv.y, wet = WETNESS, side = P.x < 0 ? -1 : 1; float3 q = float3(abs(P.x), P.y, P.z), axis, rest; bool left = P.x * Fit.w > 0;
	SHAPE
	float3 o = OUTWARD; float lee = smoothstep(-0.25, 0.75, dot(o, way)), into = saturate(-dot(o, way)), h;
	HIGH
	h *= fade * lerp(1.0, 0.45, wet);			// soaked cloth is heavy and clings
	return RESULT;
"""
# Fit: hem, where it stops being held, middle of the chest front to back (all cm), and the side of the left arm.
SHIRT = ("""float3 rel = q - Shoulder.xyz; float along = dot(rel, Arm.xyz), a = along / Shoulder.w; float3 off = rel - Arm.xyz * along; float arm = smoothstep(0.20, 0.32, a) * (1 - smoothstep(11, 15, length(off)));
	float bend = smoothstep(0.42, 0.58, a); axis = normalize(lerp(float3(0, 0, 1), left ? lerp(UpperL, LowerL, bend) : lerp(UpperR, LowerR, bend), arm) + 1e-4);
	float2 mid = float2(P.x, P.y - Fit.z); rest = lerp(float3(mid / (length(mid) + 1e-3), 0), float3(off.x * side, off.yz) / (length(off) + 1e-3), arm);""",
"""float ring = atan2(mid.y, mid.x + 1e-4), down = Fit.y - P.z, slack = saturate(down / (Fit.y - Fit.x)) * (1 - 0.5 * abs(mid.x) / (length(mid) + 1e-3));		// less under the arms, which hang there
	float body = C.push(lee, into, slack, C.ripple(ring, down, Now, Own), ring, down, Own, blow, float3(3.2, 1.5, 0.35));
	float turn = atan2(off.y, dot(off, cross(Arm.xyz, float3(0, 1, 0))) + 1e-4), loose = smoothstep(Arm.w - 0.40, Arm.w, a);
	float sleeve = C.push(lee, into, loose, C.ripple(turn, along, Now, Own + side * 0.13), turn, along, Own, blow, Arm.w > 0.7 ? float3(0.8, 0.5, 0.2) : float3(1.3, 0.9, 0.3));		// a long sleeve is buttoned at the wrist
	h = lerp(body, sleeve, arm);""")
TROUSERS = ("""float2 mid = q.xy - lerp(Ankle.xy, Knee.xy, clamp((P.z - Ankle.z) / (Knee.z - Ankle.z), 0, 1.2)); axis = normalize((left ? CalfL : CalfR) + float3(0, 0, 1e-4)); rest = float3(mid.x * side, mid.y, 0) / (length(mid) + 1e-3);""",
"""float ring = atan2(mid.y, mid.x + 1e-4), down = Fit.y - P.z, slack = saturate(down / (Fit.y - Fit.x)) * (1 - 0.7 * saturate(-mid.x / (length(mid) + 1e-3)));		// less between the legs, where they pass each other
	h = C.push(lee, into, slack, C.ripple(ring, down, Now, Own + side * 0.17), ring, down, Own, blow, float3(2.4, 1.4, 0.5));""")
def limb(m, name, i): return m.node('VectorParameter', parameter_name=name, use_custom_primitive_data=True, primitive_data_index=i)      # which way it points now, written by ChaseCrowd.cpp
def blown(m, wet, shape, high, fits, limbs):
    """Moves the cloth, and bends its shading to the same shape so that lamps catch the folds."""
    def text(outward, result): return WIND.replace('WETNESS', wet).replace('SHAPE', shape).replace('OUTWARD', outward).replace('HIGH', high).replace('RESULT', result)
    where = m.node('WorldPosition', world_position_shader_offset=unreal.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS); sewn = m.node('PreSkinnedPosition'); nor = m.node('VertexNormalWS')
    same = dict(Uv=m.uv(0), W=where, Now=m.shared('Now'), Fall=m.shared('RainFall'), Eye=m.shared('Eye'), Own=own(m), **{n: (m.vector(n, v), 'RGBA') for n, v in fits}, **{n: limb(m, n, i) for n, i in limbs})
    # Cloth has two faces. Both go the same way: away from the limb, never along it, or the hem would open.
    w = m.code(F3, text('Nor * (dot(PreN, rest) < 0 ? -1 : 1); o = normalize(o - axis * dot(o, axis) + 1e-4)', 'o * h'), P=sewn, Nor=nor, PreN=m.node('PreSkinnedNormal'), **same); m.out(w, 'WORLD_POSITION_OFFSET')
    kept = m.node('VertexInterpolator'); m.link(sewn, kept, ''); tall = m.code(F1, text('normalize(Nor)', 'h'), P=kept, Nor=nor, **same); d = []
    for a in (where, tall):
        for k in ('DDX', 'DDY'): e = m.node(k); m.link(a, e, ''); d.append(e)
    n = m.code(F3, 'float3 r1 = cross(Py, Nor), r2 = cross(Nor, Px); float d = dot(Px, r1); float3 g = sign(d) * (Hx * r1 + Hy * r2); return abs(d) > 1e-9 ? normalize(abs(d) * Nor - g) : Nor;', Nor=nor, Px=d[0], Py=d[1], Hx=d[2], Hy=d[3]); m.out(n, 'NORMAL')
# What the shapes need to know of each person. The numbers here are somebody of middle size; fitted() measures everyone.
FITS = dict(Shirt=(('Fit', (82, 127, 0, 1)), ('Shoulder', (17, 0, 137, 50)), ('Arm', (.70, 0, -.714, .5))), Trousers=(('Fit', (2.6, 74, 0, 1)), ('Knee', (11, 0, 46, 0)), ('Ankle', (13, 0, 8, 0))))
def fitted(d, b, slots):
    """Where this person's hems, cuffs, shoulders and knees are, from the clothes (d) and the bones (b) as they were scanned."""
    bone = {str(x.name): x.world_transform.translation for x in unreal.GeometryScript_BoneWeights.get_all_bones_info(b)[1]}; spots = unreal.GeometryScript_List.convert_vector_list_to_array(unreal.GeometryScript_MeshQueries.get_all_vertex_positions(d, False)[1]); pick = unreal.GeometryScript_MeshSelection
    def of(kind): return [(p.x, p.y, p.z) for i, k in enumerate(slots) if k.split('_')[0] == kind for p in (spots[j] for j in pick.convert_mesh_selection_to_index_array(d, pick.select_mesh_elements_by_material_id(d, i, unreal.GeometryScriptMeshSelectionType.VERTICES)[1])[1])]
    s, h, knee, foot = (bone[k] for k in ('upperarm_l', 'hand_l', 'calf_l', 'foot_l')); left = 1 if s.x > 0 else -1; way = h - s; way = unreal.Vector(way.x * left, way.y, way.z); long = way.length(); way = way.normal(); shirt, legs = of('Shirt'), of('Trousers'); cuff = 0; ys = [y for x, y, z in shirt if abs(x) < 14]
    for x, y, z in shirt:
        v = unreal.Vector(x * left - s.x * left, y - s.y, z - s.z); a = v.dot(way)
        if (v - way * a).length() < 15: cuff = max(cuff, a / long)
    hem = min(z for x, y, z in shirt if abs(x) < 24)
    return dict(Shirt=[('Fit', (hem, s.z - 8, (min(ys) + max(ys)) / 2, left)), ('Shoulder', (abs(s.x), s.y, s.z, long)), ('Arm', (way.x, way.y, way.z, cuff))], Trousers=[('Fit', (min(z for x, y, z in legs), knee.z + 28, 0, left)), ('Knee', (abs(knee.x), knee.y, knee.z, 0)), ('Ankle', (abs(foot.x), foot.y, foot.z, 0))])
for name, mul, col, wet in (('M_PersonShirt', '1.0', shirts, '0.7 * smoothstep(1.22, 1.46, high + 0.10 * (%s - 0.5))' % blot), ('M_PersonTrousers', '7.31', legs, 'saturate(smoothstep(0.62, 0.12, high + 0.18 * (%s - 0.5)))' % blot)):
    m = Mat(name, tangent_space_normal=False, **BODY_USE); c = m.code(F3, CLOTH % (mul, col, wet), [('Rough', F1)], Own=own(m), Uv=m.uv(0)); m.out(c, 'BASE_COLOR', 'return'); m.out(c, 'ROUGHNESS', 'Rough'); m.out(m.node('Constant', r=.3), 'SPECULAR')
    if name == 'M_PersonShirt': blown(m, wet, *SHIRT, FITS['Shirt'], (('UpperL', 4), ('LowerL', 8), ('UpperR', 12), ('LowerR', 16)))
    else: blown(m, wet, *TROUSERS, FITS['Trousers'], (('CalfL', 20), ('CalfR', 24)))
    m.done()
for name, col, rough in (('M_PersonShoe', (.012, .010, .009, 1), .22), ('M_PersonSole', (.02, .02, .02, 1), .6)): m = Mat(name, **BODY_USE); m.out(m.vector('Tone', col), 'BASE_COLOR'); m.out(m.node('Constant', r=rough), 'ROUGHNESS'); m.done()
def copy_of(parent, path, name, colours=(), pictures=(), numbers=()):
    full = path + '/' + name; i = unreal.load_asset(full) if EAL.does_asset_exist(full) else TOOLS.create_asset(name, path, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew()); i.set_editor_property('parent', unreal.load_asset(DIR + '/' + parent)); [MEL.set_material_instance_vector_parameter_value(i, n, unreal.LinearColor(*v)) for n, v in colours]; [MEL.set_material_instance_texture_parameter_value(i, n, unreal.load_asset(v)) for n, v in pictures]; [MEL.set_material_instance_scalar_parameter_value(i, n, v) for n, v in numbers]; EAL.save_loaded_asset(i, False); return i
# --- bodies ---------------------------------------------------------------------------------------------------
GA, GW, GN = unreal.GeometryScript_AssetUtils, unreal.GeometryScript_BoneWeights, unreal.GeometryScript_NewAssetUtils
for n in NAMES:
    look = json.load(open(SAVED + n + '/look.json')); path = PEOPLE + n; t = unreal.AssetImportTask(); o = unreal.FbxImportUI(); o.import_mesh, o.import_materials, o.import_textures, o.import_as_skeletal = True, False, False, False; o.mesh_type_to_import = unreal.FBXImportType.FBXIT_STATIC_MESH; o.static_mesh_import_data.set_editor_property('auto_generate_collision', False); o.static_mesh_import_data.set_editor_property('generate_lightmap_u_vs', False); o.static_mesh_import_data.set_editor_property('combine_meshes', True)
    t.filename, t.destination_path, t.automated, t.save, t.replace_existing, t.options = SAVED + n + '/SM_Dressed.fbx', path, True, False, True, o; TOOLS.import_asset_tasks([t]); still = unreal.load_asset(path + '/SM_Dressed'); slots = [str(k.material_slot_name) for k in still.static_materials]
    d, b = unreal.DynamicMesh(), unreal.DynamicMesh(); lod = unreal.GeometryScriptMeshReadLOD(); lod.lod_type = unreal.GeometryScriptLODType.SOURCE_MODEL; GA.copy_mesh_from_static_mesh(still, d, unreal.GeometryScriptCopyMeshFromAssetOptions(), lod); full = unreal.load_asset(path + '/MHC_%s_FullBody' % n); GA.copy_mesh_from_skeletal_mesh(full, b, unreal.GeometryScriptCopyMeshFromAssetOptions(), lod)
    GW.transfer_bone_weights_from_mesh(b, d); mats = []; fit = fitted(d, b, slots)
    for k in slots:
        k = k.split('_')[0]; mats.append(copy_of('M_PersonSkin', path, 'MI_%s_Face' % n, pictures=[('Face', path + '/T_%s_Face' % n)]) if k == 'Face' else copy_of('M_PersonHands', path, 'MI_%s_Hands' % n, colours=[('Tone', look['tone'] + [1])]) if k == 'Hands' else copy_of('M_PersonHair', path, 'MI_%s_Hair' % n, pictures=[('Strands', HAIR + '%s/%s_CardsAtlas_Attribute' % (look['hair'], look['hair']))], numbers=[('Grey', look['grey'])]) if k == 'Hair' else copy_of('M_Person' + k, path, 'MI_%s_%s' % (n, k), colours=fit[k]) if k in fit else unreal.load_asset(DIR + '/M_Person' + k))
    name = path + '/SK_' + n; EAL.does_asset_exist(name) and EAL.delete_asset(name); c = unreal.GeometryScriptCreateNewSkeletalMeshAssetOptions(); c.enable_recompute_normals = False; c.enable_recompute_tangents = True; c.use_mesh_bone_proportions = True; c.materials = {s: x for s, x in zip(slots, mats)}
    got = GN.create_new_skeletal_mesh_asset_from_mesh(d, full.get_editor_property('skeleton'), name, c); sk = unreal.load_asset(name); done_ = unreal.EditorSkeletalMeshLibrary.regenerate_lod(sk, 4, False, False) if sk else None
    if sk: EAL.save_loaded_asset(sk, False); EAL.delete_asset(path + '/SM_Dressed')
    report[n + ' clothes'] = {k: [[a, [round(x, 2) for x in v]] for a, v in f] for k, f in fit.items()}
    report[n] = [slots, d.get_triangle_count(), bool(sk), done_, [unreal.EditorSkeletalMeshLibrary.get_num_verts(sk, i) for i in range(unreal.EditorSkeletalMeshLibrary.get_lod_count(sk))] if sk else None]
# --- the walk, with the right arm holding an umbrella up ------------------------------------------------------
X, S, Q, V = unreal.AnimPoseExtensions, unreal.AnimPoseSpaces, unreal.MathLibrary, unreal.Vector; path = PEOPLE + 'A_UmbrellaWalk'; EAL.does_asset_exist(path) and EAL.delete_asset(path); walk = EAL.duplicate_asset(WALK, path); opt = unreal.AnimPoseEvaluationOptions(); opt.set_editor_property('optional_skeletal_mesh', unreal.load_asset(PEOPLE + 'Aoi/MHC_Aoi_FullBody')); base = unreal.load_asset(WALK)
FINGERS = ('index', 'middle', 'ring', 'pinky'); MOVED = ['upperarm_r', 'lowerarm_r', 'hand_r'] + ['%s_0%d_r' % (f, j) for f in FINGERS + ('thumb',) for j in (1, 2, 3)]; frames = unreal.AnimationLibrary.get_num_frames(base); long = base.get_play_length(); tracks = {k: ([], [], []) for k in MOVED}; grips = []
class Pose:
    def __init__(self, raw): self.raw = raw
    def at(self, b): return X.get_bone_pose(self.raw, b, S.WORLD)
    def where(self, b): return self.at(b).translation
    def turn(self, b, q): o = self.at(b); self.raw = X.set_bone_pose(self.raw, unreal.Transform(location=o.translation, rotation=Q.multiply_quat_quat(q, o.rotation).rotator(), scale=o.scale3d), b, S.WORLD)
    def aim(self, b, child, want): self.turn(b, Q.quat_find_between_vectors(self.where(child) - self.where(b), want))
def about(axis, deg): return Q.quat_make_from_euler(V(0, 0, 0)) if abs(deg) < 1e-4 else Q.conv_rotator_to_quaternion(Q.rotator_from_axis_and_angle(axis, deg)) if hasattr(Q, 'conv_rotator_to_quaternion') else Q.rotator_from_axis_and_angle(axis, deg).quaternion()
unit = lambda v: v.normal()
for i in range(frames + 1):
    p = Pose(X.get_anim_pose_at_time(base, long * i / frames, opt)); a, e, h = (p.where(b) for b in ('upperarm_r', 'lowerarm_r', 'hand_r')); l1, l2 = (e - a).length(), (h - e).length()
    want = a + V(5, 21, -9); d = want - a; r = d.length(); x = (l1 * l1 - l2 * l2 + r * r) / (2 * r); y = math.sqrt(max(0, l1 * l1 - x * x)); f = unit(d); pole = V(-.45, -.25, -1); pole = unit(pole - f * pole.dot(f)); elbow = a + f * x + pole * y
    p.aim('upperarm_r', 'lowerarm_r', elbow - a); p.aim('lowerarm_r', 'hand_r', want - p.where('lowerarm_r')); point = unit(V(.38, .80, .30)); p.aim('hand_r', 'middle_01_r', point); up = p.where('index_01_r') - p.where('pinky_01_r'); up = unit(up - point * up.dot(point)); goal = V(0, 0, 1); goal = unit(goal - point * goal.dot(point)); p.turn('hand_r', Q.quat_find_between_vectors(up, goal))
    axis = unit(p.where('index_01_r') - p.where('pinky_01_r')); palm = unit(V(.92, -.38, 0) - axis * V(.92, -.38, 0).dot(axis)); sign = 1 if Q.quat_rotate_vector(about(axis, 20), point).dot(palm) > 0 else -1
    for f_, bend in (('index', (58, 72, 48)), ('middle', (62, 76, 50)), ('ring', (66, 78, 50)), ('pinky', (70, 76, 48))):
        for j, g in enumerate(bend): p.turn('%s_0%d_r' % (f_, j + 1), about(axis, sign * g))
    p.aim('thumb_01_r', 'thumb_02_r', unit(point * .55 + palm * .80 + axis * .25)); p.aim('thumb_02_r', 'thumb_03_r', unit(point * .98 + palm * .12)); p.turn('thumb_03_r', about(axis, -sign * 35))
    for k in MOVED: b = X.get_bone_pose(p.raw, k, S.LOCAL); tracks[k][0].append(b.translation); tracks[k][1].append(b.rotation); tracks[k][2].append(b.scale3d)
    hand = p.at('hand_r'); grips.append(hand.inverse_transform_location(p.where('middle_01_r') + palm * 3.0 - point * .6)) if hasattr(hand, 'inverse_transform_location') else grips.append(Q.inverse_transform_location(hand, p.where('middle_01_r') + palm * 3.0 - point * .6))
c = walk.controller; c.open_bracket('Umbrella arm', False); ok = [c.set_bone_track_keys(k, *tracks[k], False) for k in MOVED]; c.close_bracket(False); EAL.save_asset(path, False)
def pace(who):
    """Cm a second the walk covers for this person: how fast the foot that carries them goes back."""
    o = unreal.AnimPoseEvaluationOptions(); o.set_editor_property('optional_skeletal_mesh', unreal.load_asset(PEOPLE + who + '/MHC_%s_FullBody' % who)); q = []; n_ = 60; last = None
    for i in range(n_ + 1):
        raw = X.get_anim_pose_at_time(base, long * i / n_, o); now = {s: X.get_bone_pose(raw, 'ball_' + s, S.WORLD).translation for s in 'lr'}
        if last: s = min('lr', key=lambda s: now[s].z + last[s].z); q.append((last[s].y - now[s].y) / (long / n_))
        last = now
    return sorted(q)[len(q) // 2]
walks = {n: round(pace(n) * long, 1) for n in NAMES}; g = grips[0]; file = SAVED + 'walks.json'; old = json.load(open(file)) if os.path.exists(file) else {'stride': {}}; old['stride'].update(walks); old['grip'] = [g.x, g.y, g.z]; json.dump(old, open(file, 'w')); report['walk'] = [frames, all(ok), walks, old['grip']]
json.dumps(report)
