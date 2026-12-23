"""Retarget the CC0 Quaternius moves onto the hero skeleton. Safe to run twice."""
import unreal, json
EAL = unreal.EditorAssetLibrary
SRC = '/Game/Tests/ToolCheck/Quaternius/UAL1_Standard_RM/SkeletalMeshes/UAL1_Standard_RM'
DST = '/Game/Krrish/Hero/Anims'
RIG = '/Game/Krrish/Hero/Rig'
NAMES = {'Fixing_Kneeling': 'A_Hero_Kneel', 'Crouch_Idle_Loop': 'A_Hero_Crouch', 'Sprint_Loop': 'A_Hero_Sprint',
         'Jump_Start': 'A_Hero_JumpStart', 'Jump_Loop': 'A_Hero_Air', 'Jump_Land': 'A_Hero_Land', 'Roll': 'A_Hero_Roll'}
log = []
src_mesh = unreal.load_asset(SRC)
dst_mesh = unreal.load_asset('/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple')
tools = unreal.AssetToolsHelpers.get_asset_tools()

def make(name, cls, factory):
    path = RIG + '/' + name
    return unreal.load_asset(path) if EAL.does_asset_exist(path) else tools.create_asset(name, RIG, cls, factory)

a = make('IK_Quaternius', unreal.IKRigDefinition, unreal.IKRigDefinitionFactory())
b = make('IK_Hero', unreal.IKRigDefinition, unreal.IKRigDefinitionFactory())
r = make('RTG_QuaterniusToHero', unreal.IKRetargeter, unreal.IKRetargetFactory())
g = unreal.IKRetargetBatchOperation.auto_generate_retarget_assets(src_mesh, dst_mesh, a, b, r)
log.append([str(g.source_template_name), str(g.target_template_name)])
todo = {k: v for k, v in NAMES.items() if not EAL.does_asset_exist(DST + '/' + v)}
if todo:
    i = unreal.IKRetargetBatchOperationInputs()
    i.set_editor_property('assets_to_retarget', [EAL.find_asset_data(SRC + k) for k in todo])
    i.set_editor_property('source_mesh', src_mesh)
    i.set_editor_property('target_mesh', dst_mesh)
    i.set_editor_property('ik_retarget_asset', r)
    i.set_editor_property('target_path', DST)
    i.set_editor_property('include_referenced_assets', False)
    for x in unreal.IKRetargetBatchOperation.run_batch_retarget_with_results(i):
        p = str(x.retargeted_asset_path)
        if not p:
            log.append(['FAILED', str(x.source_asset.asset_name), x.reason]); continue
        key = str(x.source_asset.asset_name).replace('UAL1_Standard_RM', '')
        ok = EAL.rename_asset(p.split('.')[0], DST + '/' + NAMES[key])
        log.append([key, ok])
for v in NAMES.values():
    s = unreal.load_asset(DST + '/' + v)
    s.set_editor_property('enable_root_motion', False)
    s.set_editor_property('force_root_lock', True)
    log.append([v, round(s.get_play_length(), 2)])
EAL.save_directory('/Game/Krrish', False, True)
json.dumps(log)
