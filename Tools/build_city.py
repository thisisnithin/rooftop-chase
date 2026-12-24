"""Step 3 of the city, run inside Unreal after build_chase.py and make_city_materials.py: put rainy night Singapore around the chase.
The grey boxes stay where they are and stay solid, so every jump is unchanged. They are only hidden, with a real building drawn in the same place.
Safe to run twice. Sizes in metres."""
import unreal, json, math, os, random
EAL, MEL = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
EAS, LES = unreal.get_editor_subsystem(unreal.EditorActorSubsystem), unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
AT, V, R, C = unreal.AssetToolsHelpers.get_asset_tools(), unreal.Vector, unreal.Rotator, unreal.LinearColor
SAVED = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()) + 'Chase/'
ROOT, MATS = '/Game/Krrish/City', '/Game/Krrish/City/Materials/'
FORCE = globals().get('REIMPORT', ())            # names of models to bring in again
KIT_ONLY = globals().get('KIT_ONLY')            # names, to put together only these buildings from pieces
rng = random.Random(8)
mat = lambda n: unreal.load_asset(MATS + n)
SLOTS = {'Wall': 'M_Wall', 'Glass': 'M_Glass', 'Roof': 'M_WetRoof', 'Metal': 'M_Metal', 'Glow': 'M_Glow', 'Paint': 'M_GearPaint', 'Dark': 'M_HeliDark', 'Lamp': 'M_Lamp', 'Water': 'M_Rain'}

def bring(files, folder, nanite=True, own=None):
    """Import FBX files that are not in the project yet, and give each slot its material."""
    want = [f for f in files if os.path.basename(f)[:-4] in FORCE or not EAL.does_asset_exist(folder + '/' + os.path.basename(f)[:-4])]; tasks = []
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
        EAL.save_loaded_asset(m, False)
    return len(want)

listing = {o['name']: o for o in json.load(open(SAVED + 'City/list.json'))}; new = 0
new += bring([SAVED + 'City/%s.fbx' % n for n, o in listing.items() if o['kind'] not in ('roads', 'water', 'pane')], ROOT + '/Buildings')
new += bring([SAVED + 'City/SM_Roads.fbx'], ROOT + '/Buildings', False, {k: 'M_Road' for k in SLOTS}); new += bring([SAVED + 'City/SM_Water.fbx'], ROOT + '/Buildings', False, {k: 'M_Water' for k in SLOTS})
new += bring([SAVED + 'City/%s.fbx' % n for n, o in listing.items() if o['kind'] == 'pane'], ROOT + '/Kit', False, {'Glass': 'M_Pane'})
KIT = {'Concrete': 'M_KitConcrete', 'Frame': 'M_KitFrame', 'Rubber': 'M_KitRubber', 'Cloth': 'M_RoomCloth', **{k: 'M_Room' + k for k in ('Paint', 'Carpet', 'Tiles', 'Light', 'Wood', 'White', 'Black', 'Screen', 'Leaf', 'Colour')}}
styles = {'grid': (2.4, 3.6, 2, .95, 1.25), 'ribbon': (3.6, 3.8, 1, .25, 1.55), 'fins': (1.8, 3.7, 3, .40, .55), 'curtain': (1.6, 3.9, 3, .10, .22), 'house': (2.2, 3.4, 2, 1.10, 1.50)}      # bay, floor, windows to a room, pier, band
new += bring([SAVED + 'Kit/SM_%s.fbx' % n for n in ['Bay_' + s for s in styles] + ['Room_%d' % k for k in range(5)] + ['Room_Off', 'Blind', 'StreetLamp']], ROOT + '/Kit', True, KIT)
props = ['SM_WaterTank', 'SM_Chiller', 'SM_StairRoom', 'SM_Pipes', 'SM_Aerial', 'SM_RoofLamp', 'SM_Sign']
new += bring([SAVED + 'Models/%s.fbx' % n for n in props], ROOT + '/Props', True, {'Glow': 'M_Lamp'})
new += bring([SAVED + 'Models/%s.fbx' % n for n in ('SM_Helicopter', 'SM_Rotor', 'SM_TailRotor')], ROOT + '/Helicopter', False, {'Paint': 'M_HeliPaint', 'Glass': 'M_HeliGlass'})
new += bring([SAVED + 'Models/%s.fbx' % n for n in ('SM_Rain', 'SM_Splashes', 'SM_Bolt')], ROOT + '/Weather', False, {'Bolt': 'M_Bolt'}); new += bring([SAVED + 'Models/SM_Chunk.fbx'], ROOT + '/Weather', True, {'Concrete': 'M_KitConcrete'})

water = {k: sorted(n[:-4] for n in os.listdir(SAVED + 'Water/' + k) if n.endswith('.fbx')) for k in ('step', 'blast')}
for k, names in water.items(): new += bring([SAVED + 'Water/%s/%s.fbx' % (k, n) for n in names], ROOT + '/Weather/' + k.title(), False, {'SimWater': 'M_SimWater'})
new += bring([SAVED + 'Models/SM_%s.fbx' % n for n in ('Car', 'Taxi', 'Suv', 'Van', 'Bus')], ROOT + '/Traffic', True, {**{k: 'M_Car' + k for k in ('Paint', 'Glass', 'Dark', 'Trim', 'Head', 'Tail', 'Sign', 'Cabin')}, 'Left': 'M_CarSignalLeft', 'Right': 'M_CarSignalRight'})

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
def lamp(x, y, z, colour, cd, reach, folder='Lights'):
    a = EAS.spawn_actor_from_class(unreal.PointLight, V(x * 100, y * 100, z * 100)); l = a.point_light_component; l.set_mobility(unreal.ComponentMobility.MOVABLE)
    l.set_editor_property('intensity_units', unreal.LightUnits.CANDELAS); l.set_editor_property('intensity', cd); l.set_editor_property('light_color', colour.to_rgbe() if hasattr(colour, 'to_rgbe') else colour); l.set_editor_property('attenuation_radius', reach * 100)
    l.set_editor_property('source_radius', 12); l.set_editor_property('volumetric_scattering_intensity', 1.0); a.set_folder_path(OWN + '/' + folder); return a
mesh = lambda n, f='Buildings': unreal.load_asset('%s/%s/%s' % (ROOT, f, n))

for n, o in listing.items():
    if o['kind'] in ('near', 'far', 'roads', 'water') and n not in {q['of'] for q in listing.values() if q['kind'] == 'shell' and (not KIT_ONLY or q['of'] in KIT_ONLY)}: put(mesh(n), *o['at'], folder=o['kind'].title())

# --- buildings put together from pieces ------------------------------------------------------------------------
heap, kits = {}, {o['of']: o for o in listing.values() if o['kind'] == 'shell' and (not KIT_ONLY or o['of'] in KIT_ONLY)}
def add(piece, place, look):
    a = heap.setdefault(piece, ([], [])); a[0].append(place); a[1].extend(look)
def assemble(name, x, y, z, yaw):
    k = kits[name]['kit']; bay, floor, span, pier, band = styles[k['style']]; r = random.Random(name); tall = k['floor'] / floor; co, si = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    for n in ('SM_Shell_', 'SM_Pane_'):
        a = put(mesh(name.replace('SM_', n), 'Buildings' if 'Shell' in n else 'Kit'), x, y, z, yaw, 'Pieces')
        if 'Pane' in n: a.static_mesh_component.set_cast_shadow(False); a.static_mesh_component.set_editor_property('visible_in_ray_tracing', False)
    busy, warm = r.uniform(.22, .5), r.choice((.1, .25, .45, .75))
    for ax, ay, bx, by, n in k['sides']:
        l = math.dist((ax, ay), (bx, by)); ux, uy = (bx - ax) / l, (by - ay) / l; w = l / n; turn = R(roll=0, pitch=0, yaw=yaw + math.degrees(math.atan2(uy, ux)))
        def at(u, up): px, py = ax + ux * u, ay + uy * u; return V((x + px * co - py * si) * 100, (y + px * si + py * co) * 100, (z + k['base'] + up) * 100)
        first = min(n // 3, math.ceil(5.5 / w)) if l > 12 else 0; rooms = max(1, round((n - first) / span)); wide = (l - first * w) / rooms        # the front round the corner already fills the first windows
        for f in range(k['floors']):
            up = f * k['floor']; whole = r.random()
            for i in range(n): add('Bay_' + k['style'], unreal.Transform(at(i * w, up), turn, V(w / bay, k['thin'], tall)), (k['seed'], 0, 0, r.random()))
            i = 0
            while i < rooms:
                lit = r.random() < (busy if whole < .8 else .9 if whole < .87 else .04); kind = r.choice((0, 0, 0, 1, 1, 2, 3, 4)); run = min(rooms - i, r.randrange(2, 7) if kind < 2 else 1); lamp_, hue = r.uniform(.55, 1.1), min(1, max(0, warm + r.uniform(-.15, .15)))
                for j in range(i, i + run):
                    own = r.random(); u0 = first * w + j * wide; add('Room_%d' % kind if lit else 'Room_Off', unreal.Transform(at(u0, up), turn, V(wide / 4.8, 1, k['floor'] / 3.6)), (k['seed'], lamp_ if lit else 0, hue, own))
                    if lit and r.random() < .4:
                        drop = r.uniform(.15, .95) * (k['floor'] - band * tall); m = max(1, round(wide / w))
                        for q in range(m): add('Blind', unreal.Transform(at(u0 + q * w + pier / 2 * w / bay, up + k['floor'] - .04), turn, V(w * (1 - pier / bay), 1, drop)), (k['seed'], 0, 0, own))
                i += run
for n, o in listing.items():
    if o['kind'] == 'near' and n in kits: assemble(n, *o['at'], 0)
cube = unreal.load_asset('/Engine/BasicShapes/Cube'); xs, ys = [p[0] for p in city['line']], [p[1] for p in city['line']]
mx, my = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
ground = put(cube, mx, my, -1, folder='Far', scale=(6000, 6000, 2), solid=True); ground.static_mesh_component.set_material(0, mat('M_Street')); ground.set_actor_label('Street')

# --- the buildings he runs on: same boxes, real skins, gear along the edges only ---------------------------
def stand(n, x, y, yaw): assemble(n, x, y, 0, yaw) if n in kits else put(mesh(n), x, y, 0, yaw, 'Route')
tag = unreal.Name('Roof'); WARM, WHITE, RED = unreal.Color(r=255, g=204, b=148), unreal.Color(r=205, g=228, b=255), unreal.Color(r=255, g=40, b=24)
gear = {n: mesh(n, 'Props') for n in props}; sizes = {'SM_WaterTank': 1.6, 'SM_Chiller': 1.5, 'SM_StairRoom': 1.8, 'SM_Pipes': .9}
for i, q in enumerate(plan):
    box = boxes['Roof_%d_%s' % (i, q['kind'])]; loc, s, yaw = box.get_actor_location(), box.get_actor_scale3d(), box.get_actor_rotation().yaw
    box.static_mesh_component.set_editor_property('visible', False); box.set_editor_property('tags', [tag]); stand('SM_Route_%02d' % i, loc.x / 100, loc.y / 100, yaw)
    if 'Wall_%d' % i in boxes:
        w = boxes['Wall_%d' % i]; w.static_mesh_component.set_editor_property('visible', False); wl = w.get_actor_location(); stand('SM_Wall_%02d' % i, wl.x / 100, wl.y / 100, yaw)
    co, si, top, half, wide = math.cos(math.radians(yaw)), math.sin(math.radians(yaw)), q['top'], s.x / 2, s.y / 2
    at = lambda u, v: (loc.x / 100 + u * co - v * si, loc.y / 100 + u * si + v * co)
    u = -half + 14
    while u < half - 14:                                      # keep both ends clear, for landing and for jumping
        side = rng.choice((-1, 1)); n = rng.choice(('SM_WaterTank', 'SM_Chiller', 'SM_Chiller', 'SM_StairRoom', 'SM_Pipes', 'SM_Pipes', None))
        if n: put(gear[n], *at(u, side * (wide - sizes[n] - .3)), top, yaw + (0 if side < 0 else 180), 'Gear', solid=n != 'SM_Pipes')
        u += rng.uniform(9, 15)
    if i % 2: put(gear['SM_Aerial'], *at(rng.uniform(-half * .4, half * .4), rng.choice((-1, 1)) * (wide - .5)), top, yaw, 'Gear')
    for k, (u, v) in enumerate(((-half + 5, wide - .6), (half - 5, -wide + .6), (half - 5, wide - .6), (-half + 5, -wide + .6), (0, rng.choice((-1, 1)) * (wide - .6)))):
        x, y = at(u, v); a = put(gear['SM_RoofLamp'], x, y, top, yaw, 'Gear'); lamp(x, y, top + 1.5, WARM if i % 3 else WHITE, 260, 38)
    if i in (2, 5, 9, 12, 16, 19, 23):                       # a big lit sign facing him, off to the side
        x, y = at(half * .3, wide - .9); a = put(gear['SM_Sign'], x, y, top, yaw + 40 * (1 if i % 2 else -1) + 90, 'Gear', (1, 1, 1))
        name = 'MI_Sign%d' % (i % 4); path = MATS + name; tint = (C(1, .10, .06), C(.10, .55, 1), C(1, .45, .08), C(.15, 1, .65))[i % 4]
        mi = unreal.load_asset(path) if EAL.does_asset_exist(path) else AT.create_asset(name, MATS[:-1], unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        MEL.set_material_instance_parent(mi, mat('M_Lamp')); MEL.set_material_instance_vector_parameter_value(mi, 'Tint', tint); MEL.set_material_instance_scalar_parameter_value(mi, 'Power', 4); EAL.save_loaded_asset(mi, False)
        slot = [str(k.material_slot_name) for k in gear['SM_Sign'].get_editor_property('static_materials')].index('Glow'); a.static_mesh_component.set_material(slot, mi)
        lamp(x, y, top + 3.6, unreal.Color(r=int(255 * min(1, tint.r)), g=int(255 * tint.g), b=int(255 * tint.b)), 260, 34)

# --- finished streets: kerb, wet paving, rain trees and shrubs, a covered linkway on one side, people under umbrellas ---------
STREETS = []                                      # from, to, width of the road: every straight stretch of map road close to the chase
for q in city['roads']:
    if q['bridge']: continue
    for a, b in zip(q['p'], q['p'][1:]):
        if math.dist(a, b) > 28 and min(math.dist(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), (c[0] + (d[0] - c[0]) * k / 8, c[1] + (d[1] - c[1]) * k / 8)) for c, d in zip(city['line'], city['line'][1:]) for k in range(9)) < 48: STREETS.append((a, b, q['w']))
PAVE, walks, linklamps, planted, roofed, lit = 11.0, [], 0, [], [], []; r = random.Random(21)
def crossing(x, y, a, b):
    """Is this on another road?"""
    for q in city['roads']:
        for c, d in zip(q['p'], q['p'][1:]):
            if {(round(c[0], 1), round(c[1], 1)), (round(d[0], 1), round(d[1], 1))} == {(round(a[0], 1), round(a[1], 1)), (round(b[0], 1), round(b[1], 1))}: continue
            l2 = math.dist(c, d) ** 2 or 1; t = min(1, max(0, ((x - c[0]) * (d[0] - c[0]) + (y - c[1]) * (d[1] - c[1])) / l2))
            if math.dist((x, y), (c[0] + (d[0] - c[0]) * t, c[1] + (d[1] - c[1]) * t)) < q['w'] / 2: return True
    return False
def beside(p, a, b):
    t = max(0, min(1, ((p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1])) / (math.dist(a, b) ** 2 or 1))); return math.dist(p, (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
def within(q, p):
    hit = False
    for i in range(len(p)):
        (x1, y1), (x2, y2) = p[i - 1], p[i]
        if (y1 > q[1]) != (y2 > q[1]) and q[0] < (x2 - x1) * (q[1] - y1) / (y2 - y1) + x1: hit = not hit
    return hit
outlines = [(p, sum(q[0] for q in p) / len(p), sum(q[1] for q in p) / len(p)) for p in city['solid'] + [b['p'] for b in city['buildings'] if b['d'] < 130 and not b.get('off')]]; outlines = [(p, x, y, max(math.dist(q, (x, y)) for q in p)) for p, x, y in outlines]
decked = [p for p in [q for q in city['solid'] if any(within(o, q) for d in city['decks'].values() for o in d['world'])] + [b['p'] for b in city['buildings'] if 'deck' in b]]
def room(x, y):
    """Metres to the nearest building; 0 inside one."""
    best = 99
    for p, cx, cy, far in outlines:
        if math.dist((x, y), (cx, cy)) > far + 12: continue
        if within((x, y), p): return 0
        best = min(best, min(beside((x, y), p[i - 1], p[i]) for i in range(len(p))))
    return best
# under the void decks: a light fitting in the ceiling every 8 m, every other one a real light
decklamps = 0; posts = [tuple(q) for d in list(city['decks'].values()) + [b['deck'] for b in city['buildings'] if 'deck' in b] for q in d['world']]
for d in list(city['decks'].values()) + [b['deck'] for b in city['buildings'] if 'deck' in b]:
    for k, (x, y) in enumerate(d['lights']):
        a = put(cube, x, y, d['high'] - .04, k * 0 + math.degrees(d['yaw']), 'Decks', (1.5, .22, .08)); a.static_mesh_component.set_material(0, mat('M_LinkLight')); a.static_mesh_component.set_cast_shadow(False)
        if k % 2 == 0: lamp(x, y, d['high'] - .5, unreal.Color(r=255, g=236, b=208), 48, 17, 'Decks'); decklamps += 1
for street, (a, b, w) in enumerate(STREETS):
    KERB = .15 + street % 7 * .003                  # where two pavements lie over each other they must not flicker
    l = math.dist(a, b); dx, dy = (b[0] - a[0]) / l, (b[1] - a[1]) / l; yaw = math.degrees(math.atan2(dy, dx))
    for side in (1, -1):
        at = lambda u, off: (a[0] + dx * u - dy * side * (w / 2 + off), a[1] + dy * u + dx * side * (w / 2 + off)); free = [u for u in range(3, int(l) - 2, 3) if not any(crossing(*at(u + v, o), a, b) for v in (-1.5, 1.5) for o in (0, 5, PAVE))]
        if not free: continue
        lo, hi = free[0] - 1.5, free[-1] + 1.5; x, y = at((lo + hi) / 2, PAVE / 2); floor_ = put(cube, x, y, KERB / 2, yaw, 'Street', (hi - lo, PAVE, KERB)); floor_.static_mesh_component.set_material(0, mat('M_Paving'))
        def plant(name, u, off, turn=0, size=1): x, y = at(u, off); add(name, unreal.Transform(V(x * 100, y * 100, KERB * 100), R(roll=0, pitch=0, yaw=yaw + turn), V(size, size, size)), (0, 0, 0, r.random()))
        u = lo + 5; k = 0
        while u < hi - 3:
            turn, size = r.uniform(0, 360), r.uniform(.78, .95)
            if room(*at(u, 2.4)) > 5 and all(math.dist(at(u, 2.4), o) > 8 for o in planted): planted.append(at(u, 2.4)); plant('RainTree_%d' % (k % 3), u, 2.4, turn, size)      # the crown needs air
            u += 13; k += 1
        u = lo + 2
        while u < hi - 1.5:
            if room(*at(u, 2.7)) < 1 or any(math.dist(at(u, 2.7), o) < 1.4 for o in posts): u += 2.9; continue      # nothing grows under a building
            plant('Hedge', u, 2.7, r.choice((0, 180))); r.random() < .6 and plant('Tropic', u, 1.7, r.choice((0, 180)), r.uniform(.8, 1.05)); u += 2.9
        u = lo + 11.5                              # a street lamp between every other pair of trees, its arm over the kerb
        while u < hi - 3:
            x, y = at(u, 1.0)
            if room(x, y) > 1.5 and all(math.dist((x, y), o) > 16 for o in lit): lit.append((x, y)); put(mesh('SM_StreetLamp', 'Kit'), x, y, KERB, yaw + (180 if side > 0 else 0), 'Lamps'); x, y = at(u, -.9); lamp(x, y, 8.6, unreal.Color(r=255, g=188, b=118), 420, 30, 'Lamps')
            u += 26
        linked = side == 1 and street % 2 == 0
        if linked:
            u = lo + 3
            while u <= hi - 3:
                if room(*at(u, 6.2)) < 2.4 or any(math.dist(at(u, 6.2), o) < 5.5 for o in roofed): u += 6; continue      # the building is the roof there
                roofed.append(at(u, 6.2)); plant('Linkway', u, 6.2); x, y = at(u, 6.2); u += 6; linklamps += 1
                if linklamps % 2: lamp(x, y, 2.75, unreal.Color(r=255, g=224, b=184), 60, 11, 'Street')
        for off, way in ((8.9, 1), (9.9, -1)) if linked else ((5.4, 1), (6.6, -1), (8.2, 1)):
            good = lambda u, o: room(*at(u, o)) == 0 or room(*at(u, o)) > .6
            good_ = lambda u, o: good(u, o) and all(math.dist(at(u, o), q) > .95 for q in posts) and (room(*at(u, o)) > 0 or any(within(at(u, o), p) for p in decked))
            tries = [off + k * .3 * s for k in range(8) for s in (1, -1) if 4.4 < off + k * .3 * s < PAVE - .4]; steps = [lo + .5 + k for k in range(int(hi - lo))]
            line_ = max(tries, key=lambda o: (sum(good_(u, o) for u in steps), -abs(o - off))); run = []      # the longest stretch of this line with nothing in the way
            for u in steps + [None]:
                if u is not None and good_(u, line_): run.append(u); continue
                if len(run) > 12: walks.append(([at(run[0], line_), at(run[-1], line_)][::way], run[-1] - run[0], KERB))
                run = []

block = EAS.spawn_actor_from_class(unreal.ChaseBuilding, V(0, 0, 0)); block.set_actor_label('Pieces'); block.set_folder_path(OWN + '/Pieces')
for n, (places, look) in heap.items(): block.add_pieces(mesh('SM_' + n, 'Kit'), places, look, n != 'Blind', n != 'Blind')

# --- street lamps along every road near the route: real lights, 28 m apart ----------------------------------------
lamps, taken = 0, set(); line = city['line']
for q in city['roads']:
    p, run = q['p'], 0
    for i in range(1, len(p)):
        a, b = p[i - 1], p[i]; l = math.dist(a, b); u = 28 - run
        while u < l:
            t = u / l; dx, dy = (b[0] - a[0]) / l, (b[1] - a[1]) / l; side = 1 if q['oneway'] or int(u) % 2 else -1; x, y = a[0] + (b[0] - a[0]) * t - dy * side * (q['w'] / 2 + .8), a[1] + (b[1] - a[1]) * t + dx * side * (q['w'] / 2 + .8); u += 28
            spot = (round(x / 14), round(y / 14))
            if spot in taken or min(math.dist((x, y), c) for c in line) > 110: continue
            if room(x, y) < 1 or any(math.dist((x, y), o) < 14 for o in lit): continue
            taken.add(spot); put(mesh('SM_StreetLamp', 'Kit'), x, y, .2, math.degrees(math.atan2(dy, dx)) + (180 if side > 0 else 0), 'Lamps'); lamp(x + dy * side * 2, y - dx * side * 2, 8.6, unreal.Color(r=255, g=188, b=118), 420, 30, 'Lamps'); lamps += 1
        run = (run + l) % 28

import sys
# --- traffic: real cars in the real lanes ---------------------------------------------------------------------
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(SAVED))) + '/Tools') if os.path.dirname(os.path.dirname(os.path.dirname(SAVED))) + '/Tools' not in sys.path else None
import importlib, traffic_plan; importlib.reload(traffic_plan)
traffic = EAS.spawn_actor_from_class(unreal.ChaseTraffic, V(0, 0, 0)); traffic.set_actor_label('Traffic'); traffic.set_folder_path(OWN); r = random.Random(9); cars = 0
for n, head, tail in (('Car', (236, 60, 68), (-240, 60, 77)), ('Taxi', (236, 60, 68), (-240, 60, 77)), ('Suv', (240, 62, 82), (-243, 62, 90)), ('Van', (272, 66, 78), (-275, 66, 95)), ('Bus', (725, 92, 74), (-612, 92, 100))): traffic.add_model(mesh('SM_' + n, 'Traffic'), V(*head), V(*tail))
for p in traffic_plan.lanes(city['roads'], city['line']):
    k = traffic.add_lane([V(x * 100, y * 100, 38) for x, y in p], r.uniform(450, 800), r.uniform(0, math.tau))
    for m, u, paint, signal in traffic_plan.cars(sum(math.dist(a, b) for a, b in zip(p, p[1:])), r): traffic.add_car(m, k, u * 100, paint, signal); cars += 1

# --- people under umbrellas: scanned, dressed and walking (make_people.py) -------------------------------------
known = json.load(open(SAVED + 'People/walks.json')); crowd = EAS.spawn_actor_from_class(unreal.ChaseCrowd, V(0, 0, 0)); crowd.set_actor_label('Crowd'); crowd.set_folder_path(OWN); crowd.set_editor_property('umbrella_mesh', mesh('SM_Umbrella', 'Kit')); crowd.set_editor_property('grip', V(*known['grip'])); people = 0
who = list(known['stride']); [crowd.add_model(unreal.load_asset('/Game/Krrish/People/%s/SK_%s' % (n, n)), unreal.load_asset('/Game/Krrish/People/A_UmbrellaWalk'), known['stride'][n]) for n in who]
for p, l, KERB in walks:
    a, b = [V(x * 100, y * 100, KERB * 100 + 1.9) for x, y in p]; u = r.uniform(1, 9)      # 1.9 cm is the sole of the shoe
    while u < 2 * l - 3: crowd.add_walker(r.randrange(len(who)), a, b, u * 100, r.uniform(.66, .84), r.randrange(40)); u += r.uniform(22, 60); people += 1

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
setting('auto_exposure_method', unreal.AutoExposureMethod.AEM_MANUAL); setting('auto_exposure_apply_physical_camera_exposure', False); setting('auto_exposure_bias', 1.0)
setting('bloom_intensity', 0.80); setting('vignette_intensity', 0.25); setting('motion_blur_amount', 0.35); setting('lumen_final_gather_quality', 1.0); setting('lumen_reflection_quality', 1.0); setting('lumen_max_trace_distance', 40000.0)
setting('color_contrast', unreal.Vector4(1.06, 1.06, 1.06, 1)); setting('color_saturation', unreal.Vector4(1.04, 1.04, 1.04, 1)); s.set_editor_property('weighted_blendables', unreal.WeightedBlendables([unreal.WeightedBlendable(1.0, mat('M_LowCloud'))])); post.set_editor_property('settings', s)

# --- the storm and the helicopter ---------------------------------------------------------------------------------
storm = EAS.spawn_actor_from_class(unreal.ChaseWeather, V(0, 0, 0)); storm.set_actor_label('Storm'); storm.set_folder_path(OWN + '/Sky')
for k, v in dict(shared=mat('MPC_Weather'), rain_mesh=mesh('SM_Rain', 'Weather'), splash_mesh=mesh('SM_Splashes', 'Weather'), rain_material=mat('M_Rain'), far_rain_material=mat('MI_RainFar'), splash_material=mat('M_Splash'), bolt_mesh=mesh('SM_Bolt', 'Weather'), bolt_material=mat('M_Bolt'), chunk_mesh=mesh('SM_Chunk', 'Weather'), step_water=[mesh(n, 'Weather/Step') for n in water['step']], stomp_water=[mesh(n, 'Weather/Blast') for n in water['blast']], spray_material=mat('M_Spray'), lightning=bolt).items(): storm.set_editor_property(k, v)
for a in EAS.get_all_level_actors():
    if isinstance(a, unreal.ChaseHelicopter):
        for k, n in (('hull_mesh', 'SM_Helicopter'), ('rotor_mesh', 'SM_Rotor'), ('tail_rotor_mesh', 'SM_TailRotor')): a.set_editor_property(k, mesh(n, 'Helicopter'))
        l = a.get_actor_location(); a.set_actor_location(V(l.x, l.y, l.z + 1), False, False)
saved = LES.save_current_level(); b = mesh('SM_Route_00').get_bounds(); h = mesh('SM_Helicopter', 'Helicopter').get_bounds()
json.dumps({'pieces': {n: len(p[0]) for n, p in heap.items()}, 'street lamps': lamps, 'cars': cars, 'people': people, 'linkway lamps': linklamps, 'saved': saved, 'imported': new, 'placed': count, 'actors': len(EAS.get_all_level_actors()), 'first roof m': [round(b.box_extent.x / 50, 1), round(b.box_extent.y / 50, 1), round((b.origin.z + b.box_extent.z) / 100, 2)], 'helicopter m': [round(h.box_extent.x / 50, 1), round(h.box_extent.y / 50, 1), round((h.origin.z - h.box_extent.z) / 100, 2)], 'uv sets': unreal.EditorStaticMeshLibrary.get_num_uv_channels(mesh('SM_Rain', 'Weather'), 0)})
