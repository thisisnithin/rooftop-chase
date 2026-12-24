"""Step 3 of the city, run inside Unreal after build_chase.py and make_city_materials.py: put rainy night Singapore around the chase.
The grey boxes stay where they are and stay solid, so every jump is unchanged. They are only hidden, with a real building drawn in the same place.
Safe to run twice. Sizes in metres."""
import unreal, json, math, os, random
EAL, MEL = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
EAS, LES = unreal.get_editor_subsystem(unreal.EditorActorSubsystem), unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
AT, V, R, C = unreal.AssetToolsHelpers.get_asset_tools(), unreal.Vector, unreal.Rotator, unreal.LinearColor
SAVED = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()) + 'Chase/'
CONTENT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir())
ROOT, MATS = '/Game/Krrish/City', '/Game/Krrish/City/Materials/'
FORCE = globals().get('REIMPORT', ())            # names of models to bring in again
rng = random.Random(8)
mat = lambda n: unreal.load_asset(MATS + n)
SLOTS = {'Front': 'M_Wall', 'FrontMetal': 'M_Metal', 'Wall': 'M_Wall', 'Glass': 'M_Glass', 'Roof': 'M_WetRoof', 'Metal': 'M_Metal', 'Glow': 'M_Glow', 'Paint': 'M_GearPaint', 'Dark': 'M_HeliDark', 'Lamp': 'M_Lamp', 'Water': 'M_Rain'}

def bring(files, folder, nanite=True, own=None, solid=False):
    """Import FBX files that are not in the project yet or were made again since, and give each slot its material. solid: he can touch every triangle of it."""
    here = lambda f: folder + '/' + os.path.basename(f)[:-4]; disk = lambda f: CONTENT + here(f)[6:] + '.uasset'
    want = [f for f in files if os.path.basename(f)[:-4] in FORCE or not EAL.does_asset_exist(here(f)) or os.path.exists(disk(f)) and os.path.getmtime(disk(f)) < os.path.getmtime(f)]; tasks = []
    for f in want:
        o = unreal.FbxImportUI(); o.import_mesh, o.import_materials, o.import_textures, o.import_as_skeletal, o.import_animations = True, False, False, False, False
        o.mesh_type_to_import = unreal.FBXImportType.FBXIT_STATIC_MESH; s = o.static_mesh_import_data
        s.set_editor_property('auto_generate_collision', False); s.set_editor_property('combine_meshes', True); s.set_editor_property('generate_lightmap_u_vs', False); s.set_editor_property('remove_degenerates', False)
        s.set_editor_property('build_nanite', nanite); s.set_editor_property('normal_import_method', unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
        t = unreal.AssetImportTask(); t.filename, t.destination_path, t.automated, t.save, t.replace_existing, t.options = f, folder, True, False, True, o; tasks.append(t)
    if tasks: AT.import_asset_tasks(tasks)
    for f in want:
        m = unreal.load_asset(folder + '/' + os.path.basename(f)[:-4])
        for i, s in enumerate(m.get_editor_property('static_materials')):
            m.set_material(i, mat((own or {}).get(str(s.material_slot_name)) or SLOTS[str(s.material_slot_name)]))
        if solid: q = m.get_editor_property('body_setup'); q.set_editor_property('collision_trace_flag', unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE); q.set_editor_property('double_sided_geometry', True)
        EAL.save_loaded_asset(m, False)
    return len(want)

listing = {o['name']: o for o in json.load(open(SAVED + 'City/list.json'))}; new = 0
ground = json.load(open(SAVED + 'Ground/ground.json')); street = json.load(open(SAVED + 'streets.json'))
new += bring([SAVED + 'City/%s.fbx' % n for n, o in listing.items() if o['kind'] in ('house', 'route', 'wall')], ROOT + '/Buildings')
new += bring([SAVED + 'City/%s.fbx' % n for n, o in listing.items() if o['kind'] in ('solid', 'stilts')], ROOT + '/Solid', False, {k: 'M_Nothing' for k in SLOTS}, True)
new += bring([SAVED + 'Ground/%s.fbx' % o['name'] for o in ground], ROOT + '/Ground', False, {'Asphalt': 'M_Asphalt', 'Paving': 'M_Footway', 'Plaza': 'M_Plaza', 'Grass': 'M_Grass', 'Kerb': 'M_Kerb', 'Quay': 'M_Quay', 'White': 'M_PaintWhite', 'Yellow': 'M_PaintYellow', 'Water': 'M_Water', 'Steel': 'M_LinkMetal'}, True)
KIT = {'Concrete': 'M_KitConcrete', 'Frame': 'M_KitFrame', 'Rubber': 'M_KitRubber', 'Cloth': 'M_RoomCloth', **{k: 'M_Room' + k for k in ('Paint', 'Carpet', 'Tiles', 'Light', 'Wood', 'White', 'Black', 'Screen', 'Leaf', 'Colour')}}
STYLES = ('grid', 'ribbon', 'fins', 'curtain', 'house')
new += bring([SAVED + 'Kit/SM_%s.fbx' % n for n in ['Bay_' + s for s in STYLES] + ['Room_%d' % k for k in range(8)] + ['Blind', 'StreetLamp']], ROOT + '/Kit', True, KIT); new += bring([SAVED + 'Kit/SM_%s.fbx' % n for n in ('Signal', 'SignalArm')], ROOT + '/Kit', True, {**KIT, 'Black': 'M_KitRubber', 'Red': 'M_SignalRed', 'Amber': 'M_SignalAmber', 'Green': 'M_SignalGreen'}); new += bring([SAVED + 'Kit/SM_PaneSheet.fbx'], ROOT + '/Kit', False, {'Glass': 'M_Pane'})
props = ['SM_WaterTank', 'SM_WaterTank_B', 'SM_Chiller', 'SM_Chiller_B', 'SM_StairRoom', 'SM_Pipes', 'SM_Aerial', 'SM_RoofLamp', 'SM_Sign', 'SM_CableTray', 'SM_Vents']      # roof_models.py
new += bring([SAVED + 'Models/Roof/%s.fbx' % n for n in props], ROOT + '/Props', True, {**{k: 'M_Copter' + k for k in 'Pearl Petrol Flame Honey Rubber Carbon Alloy Steel Nickel Grip'.split()}, 'Concrete': 'M_KitConcrete', 'Lamp': 'M_LinkLight', 'Glow': 'M_Lamp'})
new += bring([SAVED + 'Models/%s.fbx' % n for n in ('SM_SkyGarden', 'SM_FacadeCrane')], ROOT + '/Props', True, {'White': 'M_CopterPearl', 'Steel': 'M_CopterSteel', 'Dark': 'M_CopterRubber', 'Yellow': 'M_CopterHoney', 'Lamp': 'M_LinkLight', 'Stone': 'M_KitConcrete', 'Soil': 'M_Grass'}, True)      # grapple_models.py
SMES = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
for n in ('SM_WaterTank', 'SM_WaterTank_B', 'SM_Chiller', 'SM_Chiller_B', 'SM_StairRoom'):      # one plain box each to bump into: he would snag on their open frames
    m = unreal.load_asset(ROOT + '/Props/' + n)
    if SMES.get_simple_collision_count(m) == 0: SMES.add_simple_collisions(m, unreal.ScriptCollisionShapeType.BOX); EAL.save_loaded_asset(m, False)
COPTER = {**{k: 'M_Copter' + k for k in 'Petrol Pearl Flame Honey Rubber Carbon Blade Alloy Steel Nickel Grip Seat Webbing Hot BlueHeat Red Ice Jade'.split()}, 'Glass': 'M_CarLens'}
new += bring([SAVED + 'Helicopter/split/SM_Airframe.fbx'], ROOT + '/Helicopter', True, COPTER); new += bring([SAVED + 'Helicopter/%s.fbx' % n for n in ('SM_Rotor', 'SM_TailRotor')], ROOT + '/Helicopter', True, {**COPTER, 'Jade': 'M_CopterHoney', 'Red': 'M_CopterFlame'}); new += bring([SAVED + 'Helicopter/split/SM_Glazing.fbx'], ROOT + '/Helicopter', False, COPTER)
new += bring([SAVED + 'Models/%s.fbx' % n for n in ('SM_Rain', 'SM_Splashes', 'SM_Bolt')], ROOT + '/Weather', False, {'Bolt': 'M_Bolt'}); new += bring([SAVED + 'Models/SM_Chunk.fbx'], ROOT + '/Weather', True, {'Concrete': 'M_KitConcrete'})

water = {k: sorted(n[:-4] for n in os.listdir(SAVED + 'Water/' + k) if n.endswith('.fbx')) for k in ('step', 'blast')}
for k, names in water.items(): new += bring([SAVED + 'Water/%s/%s.fbx' % (k, n) for n in names], ROOT + '/Weather/' + k.title(), False, {'SimWater': 'M_SimWater'})
AUTO = {**{k: 'M_Car' + k for k in 'Paint Gloss Dark Seal Chrome Bucket Head Day Tail Red Sign Plate Ink Tyre Rim Disc Cabin Seat Skin Dash Led Tube Pole Floor Glass Lens'.split()}, 'Left': 'M_CarSignalLeft', 'Right': 'M_CarSignalRight'}; CARS = ('Car', 'Taxi', 'Suv', 'Van', 'Bus')
new += bring([SAVED + 'Models/SM_%s.fbx' % n for n in CARS], ROOT + '/Traffic', True, AUTO); new += bring([SAVED + 'Models/SM_%s_Glass.fbx' % n for n in CARS], ROOT + '/Traffic', False, AUTO)

new += bring([SAVED + 'Models/SM_Linkway.fbx'], ROOT + '/Kit', True, {'Metal': 'M_LinkMetal', 'Light': 'M_LinkLight', 'Concrete': 'M_Paving'})
new += bring([SAVED + 'Models/SM_Umbrella.fbx'], ROOT + '/Kit', False, {'Umbrella': 'M_Umbrella', 'Metal': 'M_LinkMetal', 'Handle': 'M_PersonShoe'})

# --- start from the chase as build_chase.py left it ----------------------------------------------------
LES.load_level('/Game/Krrish/Maps/L_Chase')
plan = json.load(open(SAVED + 'plan.json')); city = json.load(open(SAVED + 'city.json')); OWN = 'NightCity'
for a in EAS.get_all_level_actors():
    n, folder = a.get_actor_label(), str(a.get_folder_path())
    if folder.startswith(OWN) or folder in ('City', 'Ground') or isinstance(a, (unreal.SkyAtmosphere, unreal.DirectionalLight, unreal.SkyLight, unreal.ExponentialHeightFog, unreal.PostProcessVolume)): EAS.destroy_actor(a)
boxes = {a.get_actor_label(): a for a in EAS.get_all_level_actors() if str(a.get_folder_path()) == 'Route'}
count = 0
def put(mesh, x, y, z, yaw=0, folder='Buildings', scale=(1, 1, 1), solid=False, mats=None):
    global count
    a = EAS.spawn_actor_from_class(unreal.StaticMeshActor, V(x * 100, y * 100, z * 100), R(roll=0, pitch=0, yaw=yaw)); c = a.static_mesh_component; c.set_static_mesh(mesh)
    c.set_collision_enabled(unreal.CollisionEnabled.QUERY_AND_PHYSICS if solid else unreal.CollisionEnabled.NO_COLLISION)
    a.set_actor_scale3d(V(*scale)); a.set_actor_label(mesh.get_name()); a.set_folder_path(OWN + '/' + folder); count += 1; return a
def lamp(x, y, z, colour, cd, reach, folder='Lights', haze=1.0):
    a = EAS.spawn_actor_from_class(unreal.PointLight, V(x * 100, y * 100, z * 100)); l = a.point_light_component; l.set_mobility(unreal.ComponentMobility.MOVABLE)
    l.set_editor_property('intensity_units', unreal.LightUnits.CANDELAS); l.set_editor_property('intensity', cd); l.set_editor_property('light_color', colour.to_rgbe() if hasattr(colour, 'to_rgbe') else colour); l.set_editor_property('attenuation_radius', reach * 100)
    l.set_editor_property('source_radius', 12); l.set_editor_property('volumetric_scattering_intensity', haze); a.set_folder_path(OWN + '/' + folder); return a
mesh = lambda n, f='Buildings': unreal.load_asset('%s/%s/%s' % (ROOT, f, n))

# --- the ground, every building, and the plain shapes that make them solid -------------------------------------
for o in ground: a = put(mesh(o['name'], 'Ground'), *o['at'], folder='Ground', solid=o['kind'] in ('Ground', 'Rail')); o['kind'] == 'Paint' and a.static_mesh_component.set_cast_shadow(False)
town = EAS.spawn_actor_from_class(unreal.ChaseCity, V(0, 0, 0)); town.set_actor_label('City'); town.set_folder_path(OWN)
for k, v in dict(bays=[mesh('SM_Bay_' + n, 'Kit') for n in STYLES], rooms=[mesh('SM_Room_%d' % n, 'Kit') for n in range(8)], blind=mesh('SM_Blind', 'Kit'), pane=mesh('SM_PaneSheet', 'Kit'), nothing=mat('M_Nothing')).items(): town.set_editor_property(k, v)
def building(name, x, y, yaw, folder):
    a, k = put(mesh(name), x, y, 0, yaw, folder), listing[name]['kit']
    town.add_house(a.static_mesh_component, a.get_actor_transform(), k['style'], k['seed'], bool(k['home']), k['base'], k['floor'], k['floors'], k['thin'], [float(v) for q in k['sides'] for v in q])
def hard(name, x, y, yaw=0): a = put(mesh(name, 'Solid'), x, y, 0, yaw, 'Solid', solid=True); a.set_actor_hidden_in_game(True); a.static_mesh_component.set_visibility(False); a.static_mesh_component.set_editor_property('visible_in_ray_tracing', False)
for n, o in listing.items():
    if o['kind'] == 'house': building(n, *o['at'][:2], 0, 'Houses')
    if o['kind'] == 'solid': hard(n, *o['at'][:2])
heap = {}
def add(piece, place, look): a = heap.setdefault(piece, ([], [])); a[0].append(place); a[1].extend(look)
cube = unreal.load_asset('/Engine/BasicShapes/Cube'); xs, ys = [p[0] for p in city['line']], [p[1] for p in city['line']]
mx, my = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
far = put(cube, mx, my, -7, folder='Ground', scale=(9000, 9000, 2), solid=True); far.static_mesh_component.set_material(0, mat('M_Street')); far.set_actor_label('Beyond')      # past the edge of the map, lost in the rain

# --- the buildings he runs on: same boxes, real skins, gear along the edges only ---------------------------
def stand(n, x, y, yaw):
    building(n, x, y, yaw, 'Route')
    if n.replace('SM_', 'SM_Hard_') in listing: hard(n.replace('SM_', 'SM_Hard_'), x, y, yaw)
def lift(box, high):
    """Where a street runs under it, his box starts at the ceiling. Its top and sides stay where they were."""
    l, s = box.get_actor_location(), box.get_actor_scale3d(); top = l.z + s.z * 50
    if high: box.set_actor_scale3d(V(s.x, s.y, top / 100 - high)); box.set_actor_location(V(l.x, l.y, (top + high * 100) / 2), False, False)
tag = unreal.Name('Roof'); WARM, WHITE, RED = unreal.Color(r=255, g=204, b=148), unreal.Color(r=205, g=228, b=255), unreal.Color(r=255, g=40, b=24)
gear = {n: mesh(n, 'Props') for n in props}; sizes = {'SM_WaterTank': 1.6, 'SM_Chiller': 1.5, 'SM_StairRoom': 1.8, 'SM_Pipes': .9}
for i, q in enumerate(plan):
    box = boxes['Roof_%d_%s' % (i, q['kind'])]; loc, s, yaw = box.get_actor_location(), box.get_actor_scale3d(), box.get_actor_rotation().yaw
    box.static_mesh_component.set_editor_property('visible', False); box.set_editor_property('tags', [tag]); stand('SM_Route_%02d' % i, loc.x / 100, loc.y / 100, yaw); lift(box, listing['SM_Route_%02d' % i]['deck'])
    if 'Wall_%d' % i in boxes:
        w = boxes['Wall_%d' % i]; w.static_mesh_component.set_editor_property('visible', False); wl = w.get_actor_location(); stand('SM_Wall_%02d' % i, wl.x / 100, wl.y / 100, yaw); lift(w, listing['SM_Wall_%02d' % i]['deck'])
    co, si, top, half, wide = math.cos(math.radians(yaw)), math.sin(math.radians(yaw)), q['top'], s.x / 2, s.y / 2
    at = lambda u, v: (loc.x / 100 + u * co - v * si, loc.y / 100 + u * si + v * co)
    u = -half + 14; dress = random.Random(100 + i)      # its own dice, so the big pieces stay where they were
    taken = []
    while u < half - 14:                                      # keep both ends clear, for landing and for jumping
        side = rng.choice((-1, 1)); n = rng.choice(('SM_WaterTank', 'SM_Chiller', 'SM_Chiller', 'SM_StairRoom', 'SM_Pipes', 'SM_Pipes', None))
        taken += [(u, side)] if n else []
        if n: put(gear[n + '_B' if n + '_B' in gear and dress.random() < .5 else n], *at(u, side * (wide - sizes[n] - .3)), top, yaw + (0 if side < 0 else 180), 'Gear', solid=n != 'SM_Pipes')
        # the small things that lie between, close to the edge and out of his way
        v = side * -1 * (wide - 1.5)
        if dress.random() < .6: put(gear['SM_Vents'], *at(u + dress.uniform(-3, 3), v), top, yaw + dress.choice((0, 90, 180, 270)), 'Gear')
        for k in range(3 if dress.random() < .55 else 0): put(gear['SM_CableTray'], *at(u - 4 + 4 * k, side * (wide - .55)), top, yaw, 'Gear')
        u += rng.uniform(9, 15)
    if i % 2: put(gear['SM_Aerial'], *at(rng.uniform(-half * .4, half * .4), rng.choice((-1, 1)) * (wide - .5)), top, yaw, 'Gear')
    for k, (u, v) in enumerate(((-half + 5, wide - .6), (half - 5, -wide + .6), (half - 5, wide - .6), (-half + 5, -wide + .6), (0, rng.choice((-1, 1)) * (wide - .6)))):
        if k == 4: u = max((0, 3, -3, 6, -6, 9, -9), key=lambda q: min([abs(q - t) for t, z in taken if z * v > 0] + [6.5]))      # not right up against a machine, or its lamp burns it white
        x, y = at(u, v); a = put(gear['SM_RoofLamp'], x, y, top, yaw, 'Gear'); lamp(x, y, top + 1.5, WARM if i % 3 else WHITE, 170, 38, haze=.18)      # he lands right beside these: more haze than this and the picture turns white
    if i in (2, 5, 9, 12, 16, 19, 23):                       # a big lit sign facing him, off to the side
        x, y = at(half * .3, wide - .9); a = put(gear['SM_Sign'], x, y, top, yaw + 40 * (1 if i % 2 else -1) + 90, 'Gear', (1, 1, 1))
        tint = (C(1, .22, .16), C(.16, .48, 1), C(1, .50, .14), C(.14, .80, .52))[i % 4]
        slot = [str(k.material_slot_name) for k in gear['SM_Sign'].get_editor_property('static_materials')].index('Glow'); a.static_mesh_component.set_material(slot, mat('M_Sign%d' % (i % 4)))
        lamp(x, y, top + 3.6, unreal.Color(r=int(255 * min(1, tint.r)), g=int(255 * tint.g), b=int(255 * tint.b)), 200, 34, haze=.4)

# --- what lines the streets, all over the map (ground_plan.py) ---------------------------------------------------
r = random.Random(21); PATH = .15; FAR = 45000        # cm from the camera at which a street lamp stops lighting anything; its glow stays
def sleepy(l, far=FAR): l.set_editor_property('max_draw_distance', far); l.set_editor_property('max_distance_fade_range', far * .25); return l
for kind, name in (('tree', 'RainTree_%d'), ('hedge', 'Hedge'), ('tropic', 'Tropic'), ('linkway', 'Linkway')):
    for x, y, yaw, size, k, away in street['put'][kind]: add(name % k if '%' in name else name, unreal.Transform(V(x * 100, y * 100, PATH * 100), R(roll=0, pitch=0, yaw=yaw), V(size, size, size)), (0, 0, 0, r.random()))
for k, (x, y, yaw, size, _, away) in enumerate(street['put']['linkway']):
    if k % 2: sleepy(lamp(x, y, 2.75, unreal.Color(r=255, g=224, b=184), 20, 11, 'Lamps').point_light_component, 16000)
for x, y, yaw, wide, _, away, lx, ly in street['put']['lamp']:
    add('StreetLamp', unreal.Transform(V(x * 100, y * 100, PATH * 100), R(roll=0, pitch=0, yaw=yaw), V(1, 1, 1)), (0, 1, 1, r.random())); sleepy(lamp(lx, ly, 8.6, unreal.Color(r=255, g=188, b=118), 420, 30, 'Lamps').point_light_component)
for x, y, z, yaw, k, arm in street['poles']: add('SignalArm' if arm else 'Signal', unreal.Transform(V(x * 100, y * 100, z * 100), R(roll=0, pitch=0, yaw=yaw), V(1, 1, 1)), (*street['signals'][k][:3], r.random()))
# --- where he throws his rope: a sky garden off two towers, and a window-cleaning crane on a terrace (grapple_models.py) ---
for a in EAS.get_all_level_actors():
    if a.get_actor_label().startswith(('CraneMast_', 'CraneArm_')): EAS.destroy_actor(a)      # the plain boxes of the grey version
hooks = sorted((a for a in EAS.get_all_level_actors() if isinstance(a, unreal.ChaseHookPoint)), key=lambda a: int(a.get_actor_label().split('_')[1])); assert len(hooks) == 2, len(hooks)
for hook, name in zip(hooks, ('SM_SkyGarden', 'SM_FacadeCrane')):
    l, yaw = hook.get_actor_location(), plan[int(hook.get_actor_label().split('_')[1])]['yaw']; co, si = math.cos(math.radians(yaw)), math.sin(math.radians(yaw)); hx, hy, hz = l.x / 100, l.y / 100, l.z / 100
    put(mesh(name, 'Props'), hx, hy, hz, yaw, 'Rope points', solid=True); hook.make_lamp(.13, 172, mat('M_Lamp')); at = lambda u, v: (hx + u * co - v * si, hy + u * si + v * co)
    def grow(piece, u, v, up, size): x, y = at(u, v); add(piece, unreal.Transform(V(x * 100, y * 100, (hz + up) * 100), R(roll=0, pitch=0, yaw=r.uniform(0, 360)), V(size, size, size)), (0, 0, 0, r.random()))
    def shine(u, v, up, cd, reach): x, y = at(u, v); lamp(x, y, hz + up, unreal.Color(r=255, g=214, b=160), cd, reach, 'Rope points', haze=.25)
    if name == 'SM_SkyGarden':
        for u, v, size in ((-2.3, 0, .30), (-2.3, 5.5, .34), (2.6, 16, .42), (2.6, 23, .38), (-3.7, 18, .40), (-3.7, 26, .44), (-9.7, 38, .5), (-9.7, 45, .46), (2.7, 37, .48), (2.7, 43, .42)): grow('RainTree_%d' % r.randrange(3), u, v, 11.7, size)
        for u0, u1, v0, v1 in ((-3.4, -1.2, -2.6, 7.6), (1.1, 4.1, 12.5, 26.5), (-4.9, -2.5, 14.5, 29.5), (-11.6, -7.9, 34.5, 47.5), (.9, 4.6, 33.5, 46.5)):
            for k in range(int((u1 - u0) * (v1 - v0) / 1.6)): grow('Tropic', r.uniform(u0, u1), r.uniform(v0, v1), 11.7, r.uniform(.6, 1.0))
        for v in (3, 14, 26, 40): shine(0, v, 12.6, 90, 16)
        for v in (-2, 8, 20): shine(0, v, 5.0, 70, 14)
    else:
        for u0, u1 in ((-14.3, -6.9), (6.9, 14.3)):
            for k in range(12): grow('Tropic', r.uniform(u0, u1), r.uniform(26.7, 28.1), 5.1, r.uniform(.6, 1.0))
        for u in (-9, 9): shine(u, 30, 6.6, 110, 18)
        shine(0, 3, 7.0, 80, 16)
route = [a for a in EAS.get_all_level_actors() if isinstance(a, unreal.ChaseRoute)][0]; tips = []
for h in route.get_editor_property('hints'):
    t = str(h.get_editor_property('text')).replace('swing from the yellow hook', 'swing from the rail under the sky garden').replace('Hook ahead: jump, then E', 'Crane arm ahead: jump, then E'); h.set_editor_property('text', t); tips.append(h)
route.set_editor_property('hints', tips)
decklamps = 0                                      # under the void decks: a light fitting in the ceiling every 8 m, every other one a real light
for d in list(city['decks'].values()) + [b['deck'] for b in city['buildings'] if 'deck' in b and not b.get('off')]:
    for k, (x, y) in enumerate(d['lights']):
        a = put(cube, x, y, d['high'] - .04, math.degrees(d['yaw']), 'Decks', (1.5, .22, .08)); a.static_mesh_component.set_material(0, mat('M_LinkLight')); a.static_mesh_component.set_cast_shadow(False)
        if k % 2 == 0: sleepy(lamp(x, y, d['high'] - .5, unreal.Color(r=255, g=236, b=208), 48, 17, 'Decks').point_light_component, 20000); decklamps += 1
block = EAS.spawn_actor_from_class(unreal.ChaseBuilding, V(0, 0, 0)); block.set_actor_label('StreetPieces'); block.set_folder_path(OWN)
for n, (places, look) in heap.items(): block.add_pieces(mesh('SM_' + n, 'Kit'), places, look, True, n not in ('Hedge', 'Tropic'))

# --- traffic: real lanes, junctions and lights; the cars drive themselves (ChaseTraffic.cpp) -------------------
traffic = EAS.spawn_actor_from_class(unreal.ChaseTraffic, V(0, 0, 0)); traffic.set_actor_label('Traffic'); traffic.set_folder_path(OWN); r = random.Random(9); cars = 0
MODELS = json.load(open(SAVED + 'Models/vehicles.json'))      # lamp places and sizes, written by vehicle_models.py
for q in MODELS: traffic.add_model(mesh(q['name'], 'Traffic'), mesh(q['name'] + '_Glass', 'Traffic'), V(*q['head']), V(*q['tail']), V(*q['size']), q['axle'], q['bonnet'])
for cycle, start, green, seen in street['signals']: traffic.add_light(cycle, start, green)
for l in street['lanes']: traffic.add_lane([V(x * 100, y * 100, z * 100) for x, y, z in l['p']], l['v'] * 100, l['next'], [float(o) for o in l['odds']], -1 if l['light'] is None else l['light'])
near_line = lambda p: min(math.dist(p[:2], q) for q in city['line'])
for k, l in enumerate(street['lanes']):
    if l['kind'] != 'road': continue
    long = sum(math.dist(a, b) for a, b in zip(l['p'], l['p'][1:])); close = near_line(l['p'][len(l['p']) // 2]); u = long - r.uniform(4, 16)
    while u > 7:
        m = r.choices(range(len(MODELS)), [q['share'] for q in MODELS])[0]; half = MODELS[m]['size'][0] / 100
        if u - half < 1: break
        traffic.add_car(m, k, (u - half) * 100, r.choice(MODELS[m]['paints'])); cars += 1; u -= 2 * half + (r.uniform(9, 42) if close < 350 else r.uniform(28, 95))

# --- people under umbrellas: scanned, dressed and walking (make_people.py) -------------------------------------
known = json.load(open(SAVED + 'People/walks.json')); crowd = EAS.spawn_actor_from_class(unreal.ChaseCrowd, V(0, 0, 0)); crowd.set_actor_label('Crowd'); crowd.set_folder_path(OWN); crowd.set_editor_property('umbrella_mesh', mesh('SM_Umbrella', 'Kit')); crowd.set_editor_property('grip', V(*known['grip'])); people = 0
who = list(known['stride']); [crowd.add_model(unreal.load_asset('/Game/Krrish/People/%s/SK_%s' % (n, n)), unreal.load_asset('/Game/Krrish/People/A_UmbrellaWalk'), known['stride'][n]) for n in who]
for p, l, away in street['walks']:
    a, b = [V(x * 100, y * 100, PATH * 100 + 1.9) for x, y in p]; u = r.uniform(1, 9)      # 1.9 cm is the sole of the shoe
    while u < 2 * l - 3 and people < 420: crowd.add_walker(r.randrange(len(who)), a, b, u * 100, r.uniform(.66, .84), r.randrange(40)); u += r.uniform(22, 60) * (1 if away < 60 else 2); people += 1

# --- sky, fog, flash and exposure -----------------------------------------------------------------------------
dome = put(unreal.load_asset('/Engine/EngineSky/SM_SkySphere'), mx, my, 0, folder='Sky', scale=(400, 400, 400)); dome.static_mesh_component.set_material(0, mat('M_StormSky')); dome.static_mesh_component.set_cast_shadow(False); dome.set_actor_label('StormSky')
sky = EAS.spawn_actor_from_class(unreal.SkyLight, V(mx * 100, my * 100, 9000)); sky.set_folder_path(OWN + '/Sky'); sky.light_component.set_mobility(unreal.ComponentMobility.MOVABLE); sky.light_component.set_editor_property('real_time_capture', True); sky.light_component.set_editor_property('intensity', 2.4)
sky.light_component.set_editor_property('lower_hemisphere_is_black', False)
moon = EAS.spawn_actor_from_class(unreal.DirectionalLight, V(0, 0, 9000), R(roll=0, pitch=-38, yaw=150)); moon.set_actor_label('CloudGlow'); moon.set_folder_path(OWN + '/Sky')
moon.light_component.set_mobility(unreal.ComponentMobility.MOVABLE); moon.light_component.set_editor_property('intensity', 0.40); moon.light_component.set_editor_property('light_color', unreal.Color(r=150, g=185, b=230)); moon.light_component.set_editor_property('light_source_angle', 6.0)
bolt = EAS.spawn_actor_from_class(unreal.DirectionalLight, V(0, 0, 9100), R(roll=0, pitch=-45, yaw=0)); bolt.set_actor_label('Lightning'); bolt.set_folder_path(OWN + '/Sky')
bolt.light_component.set_mobility(unreal.ComponentMobility.MOVABLE); bolt.light_component.set_editor_property('intensity', 0.0); bolt.light_component.set_editor_property('light_color', unreal.Color(r=190, g=214, b=255)); bolt.light_component.set_editor_property('forward_shading_priority', -1)
fog = EAS.spawn_actor_from_class(unreal.ExponentialHeightFog, V(mx * 100, my * 100, 0)); fog.set_folder_path(OWN + '/Sky'); f = fog.component
for k, v in dict(fog_density=0.028, fog_height_falloff=0.045, start_distance=1500.0, fog_max_opacity=0.96, enable_volumetric_fog=True, volumetric_fog_scattering_distribution=0.55, volumetric_fog_extinction_scale=1.2, volumetric_fog_distance=16000.0).items(): f.set_editor_property(k, v)
f.set_editor_property('fog_inscattering_luminance', C(0.030, 0.034, 0.042, 1)); f.set_editor_property('volumetric_fog_albedo', unreal.Color(r=200, g=214, b=235))
post = EAS.spawn_actor_from_class(unreal.PostProcessVolume, V(0, 0, 0)); post.set_editor_property('unbound', True); post.set_folder_path(OWN + '/Sky'); s = post.get_editor_property('settings')
def setting(k, v): s.set_editor_property('override_' + k, True); s.set_editor_property(k, v)
setting('auto_exposure_method', unreal.AutoExposureMethod.AEM_MANUAL); setting('auto_exposure_apply_physical_camera_exposure', False); setting('auto_exposure_bias', 1.4)
setting('bloom_intensity', 0.80); setting('vignette_intensity', 0.25); setting('motion_blur_amount', 0.22); setting('motion_blur_max', 1.6); setting('lumen_final_gather_quality', 1.0); setting('lumen_reflection_quality', 1.0); setting('lumen_max_trace_distance', 40000.0)
setting('color_contrast', unreal.Vector4(1.06, 1.06, 1.06, 1)); setting('color_saturation', unreal.Vector4(1.04, 1.04, 1.04, 1)); s.set_editor_property('weighted_blendables', unreal.WeightedBlendables([unreal.WeightedBlendable(1.0, mat('M_LowCloud'))])); post.set_editor_property('settings', s)

# --- the storm and the helicopter ---------------------------------------------------------------------------------
storm = EAS.spawn_actor_from_class(unreal.ChaseWeather, V(0, 0, 0)); storm.set_actor_label('Storm'); storm.set_folder_path(OWN + '/Sky')
for k, v in dict(shared=mat('MPC_Weather'), rain_mesh=mesh('SM_Rain', 'Weather'), splash_mesh=mesh('SM_Splashes', 'Weather'), rain_material=mat('M_Rain'), far_rain_material=mat('MI_RainFar'), splash_material=mat('M_Splash'), bolt_mesh=mesh('SM_Bolt', 'Weather'), bolt_material=mat('M_Bolt'), chunk_mesh=mesh('SM_Chunk', 'Weather'), step_water=[mesh(n, 'Weather/Step') for n in water['step']], stomp_water=[mesh(n, 'Weather/Blast') for n in water['blast']], spray_material=mat('M_Spray'), lightning=bolt).items(): storm.set_editor_property(k, v)
for a in EAS.get_all_level_actors():
    if isinstance(a, unreal.ChaseHelicopter):
        for k, n in (('hull_mesh', 'SM_Airframe'), ('glazing_mesh', 'SM_Glazing'), ('rotor_mesh', 'SM_Rotor'), ('tail_rotor_mesh', 'SM_TailRotor')): a.set_editor_property(k, mesh(n, 'Helicopter'))
        l = a.get_actor_location(); a.set_actor_location(V(l.x, l.y, l.z + 1), False, False)
    if isinstance(a, unreal.PlayerStart): a.set_actor_location(V(0, 0, PATH * 100 + 95), False, False)      # half of him is 92 cm: his soles start 3 cm above the pavement
saved = LES.save_current_level(); b = mesh('SM_Route_00').get_bounds(); h = mesh('SM_Airframe', 'Helicopter').get_bounds()
json.dumps({'pieces': {n: len(p[0]) for n, p in heap.items()}, 'street lamps': len(street['put']['lamp']), 'cars': cars, 'people': people, 'saved': saved, 'imported': new, 'placed': count, 'actors': len(EAS.get_all_level_actors()), 'first roof m': [round(b.box_extent.x / 50, 1), round(b.box_extent.y / 50, 1), round((b.origin.z + b.box_extent.z) / 100, 2)], 'helicopter m': [round(h.box_extent.x / 50, 1), round(h.box_extent.y / 50, 1), round((h.origin.z - h.box_extent.z) / 100, 2)], 'uv sets': unreal.EditorStaticMeshLibrary.get_num_uv_channels(mesh('SM_Rain', 'Weather'), 0)})
