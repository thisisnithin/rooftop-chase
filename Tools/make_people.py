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
for name, mul, col, wet in (('M_PersonShirt', '1.0', shirts, '0.7 * smoothstep(1.22, 1.46, high + 0.10 * (%s - 0.5))' % blot), ('M_PersonTrousers', '7.31', legs, 'saturate(smoothstep(0.62, 0.12, high + 0.18 * (%s - 0.5)))' % blot)):
    m = Mat(name, **BODY_USE); c = m.code(F3, CLOTH % (mul, col, wet), [('Rough', F1)], Own=own(m), Uv=m.uv(0)); m.out(c, 'BASE_COLOR', 'return'); m.out(c, 'ROUGHNESS', 'Rough'); m.out(m.node('Constant', r=.3), 'SPECULAR'); m.done()
for name, col, rough in (('M_PersonShoe', (.012, .010, .009, 1), .22), ('M_PersonSole', (.02, .02, .02, 1), .6)): m = Mat(name, **BODY_USE); m.out(m.vector('Tone', col), 'BASE_COLOR'); m.out(m.node('Constant', r=rough), 'ROUGHNESS'); m.done()
def copy_of(parent, path, name, colours=(), pictures=(), numbers=()):
    full = path + '/' + name; i = unreal.load_asset(full) if EAL.does_asset_exist(full) else TOOLS.create_asset(name, path, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew()); i.set_editor_property('parent', unreal.load_asset(DIR + '/' + parent)); [MEL.set_material_instance_vector_parameter_value(i, n, unreal.LinearColor(*v)) for n, v in colours]; [MEL.set_material_instance_texture_parameter_value(i, n, unreal.load_asset(v)) for n, v in pictures]; [MEL.set_material_instance_scalar_parameter_value(i, n, v) for n, v in numbers]; EAL.save_loaded_asset(i, False); return i
# --- bodies ---------------------------------------------------------------------------------------------------
GA, GW, GN = unreal.GeometryScript_AssetUtils, unreal.GeometryScript_BoneWeights, unreal.GeometryScript_NewAssetUtils
for n in NAMES:
    look = json.load(open(SAVED + n + '/look.json')); path = PEOPLE + n; t = unreal.AssetImportTask(); o = unreal.FbxImportUI(); o.import_mesh, o.import_materials, o.import_textures, o.import_as_skeletal = True, False, False, False; o.mesh_type_to_import = unreal.FBXImportType.FBXIT_STATIC_MESH; o.static_mesh_import_data.set_editor_property('auto_generate_collision', False); o.static_mesh_import_data.set_editor_property('generate_lightmap_u_vs', False); o.static_mesh_import_data.set_editor_property('combine_meshes', True)
    t.filename, t.destination_path, t.automated, t.save, t.replace_existing, t.options = SAVED + n + '/SM_Dressed.fbx', path, True, False, True, o; TOOLS.import_asset_tasks([t]); still = unreal.load_asset(path + '/SM_Dressed'); slots = [str(k.material_slot_name) for k in still.static_materials]
    d, b = unreal.DynamicMesh(), unreal.DynamicMesh(); lod = unreal.GeometryScriptMeshReadLOD(); lod.lod_type = unreal.GeometryScriptLODType.SOURCE_MODEL; GA.copy_mesh_from_static_mesh(still, d, unreal.GeometryScriptCopyMeshFromAssetOptions(), lod); full = unreal.load_asset(path + '/MHC_%s_FullBody' % n); GA.copy_mesh_from_skeletal_mesh(full, b, unreal.GeometryScriptCopyMeshFromAssetOptions(), lod)
    GW.transfer_bone_weights_from_mesh(b, d); mats = []
    for k in slots:
        k = k.split('_')[0]; mats.append(copy_of('M_PersonSkin', path, 'MI_%s_Face' % n, pictures=[('Face', path + '/T_%s_Face' % n)]) if k == 'Face' else copy_of('M_PersonHands', path, 'MI_%s_Hands' % n, colours=[('Tone', look['tone'] + [1])]) if k == 'Hands' else copy_of('M_PersonHair', path, 'MI_%s_Hair' % n, pictures=[('Strands', HAIR + '%s/%s_CardsAtlas_Attribute' % (look['hair'], look['hair']))], numbers=[('Grey', look['grey'])]) if k == 'Hair' else unreal.load_asset(DIR + '/M_Person' + k))
    name = path + '/SK_' + n; EAL.does_asset_exist(name) and EAL.delete_asset(name); c = unreal.GeometryScriptCreateNewSkeletalMeshAssetOptions(); c.enable_recompute_normals = False; c.enable_recompute_tangents = True; c.use_mesh_bone_proportions = True; c.materials = {s: x for s, x in zip(slots, mats)}
    got = GN.create_new_skeletal_mesh_asset_from_mesh(d, full.get_editor_property('skeleton'), name, c); sk = unreal.load_asset(name); done_ = unreal.EditorSkeletalMeshLibrary.regenerate_lod(sk, 4, False, False) if sk else None
    if sk: EAL.save_loaded_asset(sk, False); EAL.delete_asset(path + '/SM_Dressed')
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
