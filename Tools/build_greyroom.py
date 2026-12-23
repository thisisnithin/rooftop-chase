"""Build the grey rooftops room and the hero's assets. Safe to run twice: it rebuilds the level it owns."""
import unreal, json, random
EAL = unreal.EditorAssetLibrary
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
V, R = unreal.Vector, unreal.Rotator
HERO, MAPS, LEVEL = '/Game/Krrish/Hero', '/Game/Krrish/Maps', '/Game/Krrish/Maps/L_GreyRoom'
log = []

# --- Assets -------------------------------------------------------------------
if not EAL.does_asset_exist(HERO + '/DA_HeroMove'):
    f = unreal.DataAssetFactory(); f.set_editor_property('data_asset_class', unreal.ChaseMoveTuning)
    TOOLS.create_asset('DA_HeroMove', HERO, unreal.ChaseMoveTuning, f)
tuning = unreal.load_asset(HERO + '/DA_HeroMove')

def blueprint(name, parent):
    if not EAL.does_asset_exist(HERO + '/' + name):
        f = unreal.BlueprintFactory(); f.set_editor_property('parent_class', parent)
        TOOLS.create_asset(name, HERO, unreal.Blueprint, f)
    return unreal.load_asset(HERO + '/' + name)

hero_bp = blueprint('BP_Hero', unreal.ChaseHero)
hero = unreal.get_default_object(hero_bp.generated_class())
hero.set_editor_property('tuning', tuning)
for prop, anim in (('kneel_pose', 'Kneel'), ('crouch_pose', 'Crouch'), ('sprint_pose', 'Run'), ('air_pose', 'AirRun'), ('stand_pose', 'Stand'), ('hands_back_pose', 'HandsBack'), ('rest_pose', 'Rest'), ('swing_pose', 'Swing')):
    hero.set_editor_property(prop, unreal.load_asset(HERO + '/Anims/A_Hero_' + anim))
hero.set_editor_property('land_poses', [unreal.load_asset(HERO + '/Anims/A_Hero_Land%d' % i) for i in (1, 2, 3)])   # Tools/make_krrish_moves.py
hero.set_editor_property('dust_material', unreal.load_asset('/Game/Krrish/Materials/M_LandingDust'))                  # Tools/make_dust.py
mesh = hero.get_editor_property('mesh')
mesh.set_skeletal_mesh_asset(unreal.load_asset('/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple'))
mesh.set_editor_property('anim_class', unreal.load_object(None, '/Game/Characters/Mannequins/Anims/Unarmed/ABP_Unarmed.ABP_Unarmed_C'))
grey = unreal.load_asset('/Game/LevelPrototyping/Materials/MI_PrototypeGrid_Gray')
grey2 = unreal.load_asset('/Game/LevelPrototyping/Materials/MI_PrototypeGrid_Gray_02')
dark = unreal.load_asset('/Game/LevelPrototyping/Materials/MI_PrototypeGrid_TopDark')
def flat_colour(name, colour, glow):
    path = '/Game/Krrish/Materials/' + name
    if not EAL.does_asset_exist(path):
        m = TOOLS.create_asset(name, '/Game/Krrish/Materials', unreal.Material, unreal.MaterialFactoryNew())
        MEL = unreal.MaterialEditingLibrary
        c = MEL.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -400, 0); c.set_editor_property('constant', colour)
        MEL.connect_material_property(c, '', unreal.MaterialProperty.MP_BASE_COLOR)
        if glow:
            g = MEL.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -400, 200)
            g.set_editor_property('constant', unreal.LinearColor(colour.r * glow, colour.g * glow, colour.b * glow, 1))
            MEL.connect_material_property(g, '', unreal.MaterialProperty.MP_EMISSIVE_COLOR)
        MEL.recompile_material(m)
    return unreal.load_asset(path)
red = flat_colour('M_CraneRed', unreal.LinearColor(0.45, 0.03, 0.02, 1), 0)
hook_mat = flat_colour('M_HookYellow', unreal.LinearColor(1.0, 0.55, 0.02, 1), 3)
unreal.BlueprintEditorLibrary.compile_blueprint(hero_bp)
mode_bp = blueprint('BP_ChaseGameMode', unreal.ChaseGameMode)
unreal.get_default_object(mode_bp.generated_class()).set_editor_property('default_pawn_class', hero_bp.generated_class())
unreal.BlueprintEditorLibrary.compile_blueprint(mode_bp)

# --- Level --------------------------------------------------------------------
if EAL.does_asset_exist(LEVEL):
    LES.load_level(LEVEL)
    for a in EAS.get_all_level_actors():
        if not isinstance(a, (unreal.WorldSettings, unreal.Brush)): EAS.destroy_actor(a)
else:
    LES.new_level(LEVEL)
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
world.get_world_settings().set_editor_property('default_game_mode', mode_bp.generated_class())
cube = unreal.load_asset('/Game/LevelPrototyping/Meshes/SM_Cube')
b = cube.get_bounding_box(); size = b.max - b.min

def box(name, x, y, z, sx, sy, sz, mat, folder):
    """A box centred on x, y with its base at z. Sizes in cm."""
    a = EAS.spawn_actor_from_class(unreal.StaticMeshActor, V(0, 0, 0))
    c = a.static_mesh_component; c.set_static_mesh(cube); c.set_material(0, mat)
    s = V(sx / size.x, sy / size.y, sz / size.z)
    a.set_actor_scale3d(s)
    a.set_actor_location(V(x - (b.min.x + b.max.x) / 2 * s.x, y - (b.min.y + b.max.y) / 2 * s.y, z - b.min.z * s.z), False, False)
    a.set_actor_label(name); a.set_folder_path(folder)
    return a

random.seed(7)
PITCH, FOOT = 7000, 4400          # 26 m streets between 44 m wide buildings
box('Street', 5 * PITCH, 0, -200, 14 * PITCH, 11 * PITCH, 200, dark, 'Ground')
count = 0
for ix in range(0, 11):
    for iy in range(-4, 5):
        if ix == 0 and abs(iy) <= 1: continue          # start plaza
        h = 2200 + ix * 380 + random.randint(0, 5) * 700
        if iy == 0: h = 3000 + ix * 450                # the main line climbs steadily
        w = FOOT - random.choice((0, 0, 500, 900)); d = FOOT - random.choice((0, 0, 500, 900))
        x, y = ix * PITCH, iy * PITCH
        box('B_%d_%d' % (ix, iy), x, y, 0, w, d, h, grey if (ix + iy) % 2 else grey2, 'Buildings'); count += 1
        tower = random.random() < 0.45, random.choice((-700, 700)), random.choice((-700, 700)), random.choice((1400, 2400, 3600))
        if tower[0] and iy != 0:                        # upper tower to climb and wall-run; the main line stays clear for swings
            box('T_%d_%d' % (ix, iy), x + tower[1], y + tower[2], h, 1700, 1700, tower[3], grey2, 'Towers'); count += 1
# Cranes over the streets. Their hooks are the only things the rope can catch.
for i, ix in enumerate((2, 4, 6, 8)):
    x = ix * PITCH + PITCH / 2; h = 8500 + ix * 350
    box('CraneMast_%d' % ix, x, -PITCH / 2, 0, 300, 300, h, red, 'Cranes')
    box('CraneArm_%d' % ix, x, 0, h, 300, PITCH + 1200, 260, red, 'Cranes'); count += 2
    hook = EAS.spawn_actor_from_class(unreal.ChaseHookPoint, V(x, 0, h - 600)); hook.set_actor_label('Hook_%d' % ix); hook.set_folder_path('Cranes')
    for c in hook.get_components_by_class(unreal.StaticMeshComponent): c.set_material(0, hook_mat if c.get_name() == 'Block' else dark)
box('Goal', 10 * PITCH, 0, 3000 + 10 * 450, 1200, 1200, 5000, red, 'Goal')

start = EAS.spawn_actor_from_class(unreal.PlayerStart, V(0, 0, 100), R(0, 0, 0))
sun = EAS.spawn_actor_from_class(unreal.DirectionalLight, V(0, 0, 9000), R(0, -48, 35))
sun.light_component.set_editor_property('intensity', 6.0); sun.light_component.set_mobility(unreal.ComponentMobility.MOVABLE)
sun.light_component.set_editor_property('atmosphere_sun_light', True)
EAS.spawn_actor_from_class(unreal.SkyAtmosphere, V(0, 0, 0))
sky = EAS.spawn_actor_from_class(unreal.SkyLight, V(0, 0, 5000))
sky.light_component.set_mobility(unreal.ComponentMobility.MOVABLE); sky.light_component.set_editor_property('real_time_capture', True)
fog = EAS.spawn_actor_from_class(unreal.ExponentialHeightFog, V(0, 0, 0)); fog.component.set_editor_property('fog_density', 0.012)
pp = EAS.spawn_actor_from_class(unreal.PostProcessVolume, V(0, 0, 0)); pp.set_editor_property('unbound', True)
LES.save_current_level(); EAL.save_directory('/Game/Krrish', False, True)
log.append({'boxes': count, 'actors': len(EAS.get_all_level_actors()), 'sprint': tuning.get_editor_property('sprint_speed')})
json.dumps(log)
