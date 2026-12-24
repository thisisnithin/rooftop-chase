"""Build the helicopter chase level: roofs laid one after another along a bending line, a grey city around them, the route and the helicopter.
Safe to run twice: it rebuilds the level it owns. Run build_greyroom.py first, which makes the hero and the materials. All sizes here are in metres."""
import unreal, json, math, random, os
EAL = unreal.EditorAssetLibrary
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
V, R = unreal.Vector, unreal.Rotator
LEVEL = '/Game/Krrish/Maps/L_Chase'
START_TO_ROOF = 78              # the opening stomp comes down about 120 m away, well inside the first roof
FINAL_LEAP = 90                # how far past the last roof the helicopter hovers
FINAL_RISE = 35                 # and how much higher than that roof, before its own flying height

CHANCE = 'It is slowing down! Full charge with RIGHT MOUSE, leap at it, E to grab. Or keep running'
# kind: how the gap before this roof is crossed. gap, length and width of the roof, rise from the roof before, turn in degrees, checkpoint, hint
ROOFS = [
    # kind       gap  len  wid  rise turn  save  hint
    ('start',     0,  80,  44,   0,   0, True,  'W + SHIFT  sprint      SPACE  jump the gaps'),
    ('jump',     10,  45,  32,   0,   0, False, ''),
    ('jump',     12,  45,  30,  -2,  10, False, ''),
    ('jump',     13,  42,  28,   1,  12, False, ''),
    ('jump',     14,  45,  28,  -4,  12, True,  ''),
    ('jump',     16,  45,  28,  -5,  -8, False, 'Next roof is too high: run straight at the wall and keep W held'),
    ('climb',     7,  50,  30,  10,   0, False, ''),
    ('jump',     20,  45,  30,  -9, -12, False, ''),
    ('jump',     14,  48,  28,   2, -12, True,  'Jump alongside the wall and he runs on it'),
    ('wall_l',   36,  50,  26,  -2,   0, False, ''),
    ('jump',     12,  48,  26,   0,  12, False, 'Again, on the other side'),
    ('wall_r',   38,  50,  26,  -2,   0, True,  ''),
    ('jump',     14,  55,  28,   3,  12, False, 'Jump, then E to swing from the rail under the sky garden'),
    ('hook',     70, 115,  40,   0,   0, True,  CHANCE),
    ('jump',     15,  45,  36,   1,   0, False, ''),                # straight on and wide, so a missed leap comes down on a roof
    ('climb',     7,  78,  40,  10,   0, False, 'Crane arm ahead: jump, then E'),
    ('hook',     74, 115,  40,   0,   0, True,  ''),
    ('jump',     14,  48,  28,  -4, -12, False, ''),
    ('wall_l',   34,  26,  26,  -1,   0, False, ''),
    ('wall_r',   34,  48,  28,  -1,   0, True,  ''),
    ('jump',     20,  60,  30,  -8, -12, False, 'Too far to jump: hold RIGHT MOUSE while running, let go at the edge'),
    ('launch',   62,  90,  40,  10,   0, True,  CHANCE),
    ('jump',     14,  50,  36,   2,   0, False, ''),                # the same here
    ('climb',     7,  76,  40,  10,   0, False, ''),
    ('jump',     17,  48,  30,  -5,   8, False, ''),
    ('jump',     15, 110,  38,   2,   0, True,  'LAST ROOF. Hold RIGHT MOUSE for a full charge, leap up at the helicopter, E to grab it'),
]
CHANCES = (13, 21)              # on these roofs the helicopter climbs and slows, so a full launch can catch it early
FIRST_ROOF = 30                 # height of the first roof

LES.load_level(LEVEL) if EAL.does_asset_exist(LEVEL) else LES.new_level(LEVEL)
for a in EAS.get_all_level_actors():
    if not isinstance(a, (unreal.WorldSettings, unreal.Brush)): EAS.destroy_actor(a)
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
world.get_world_settings().set_editor_property('default_game_mode', unreal.load_asset('/Game/Krrish/Hero/BP_ChaseGameMode').generated_class())
grey, grey2, dark = (unreal.load_asset('/Game/LevelPrototyping/Materials/MI_PrototypeGrid_' + n) for n in ('Gray', 'Gray_02', 'TopDark'))
red, yellow = unreal.load_asset('/Game/Krrish/Materials/M_CraneRed'), unreal.load_asset('/Game/Krrish/Materials/M_HookYellow')
cube = unreal.load_asset('/Engine/BasicShapes/Cube')
random.seed(11)

def box(name, x, y, z, sx, sy, sz, yaw, mat, folder):
    """A box centred on x, y with its base at z."""
    a = EAS.spawn_actor_from_class(unreal.StaticMeshActor, V(x * 100, y * 100, (z + sz / 2) * 100), R(roll=0, pitch=0, yaw=yaw))
    c = a.static_mesh_component; c.set_static_mesh(cube); c.set_material(0, mat)
    a.set_actor_scale3d(V(sx, sy, sz)); a.set_actor_label(name); a.set_folder_path(folder)
    return a

class Pen:
    """Walks along the route. Forward is the way he runs."""
    x, y, yaw, dist = 0.0, 0.0, 0.0, 0.0
    def at(self, ahead, side=0):
        c, s = math.cos(math.radians(self.yaw)), math.sin(math.radians(self.yaw))
        return self.x + c * ahead - s * side, self.y + s * ahead + c * side
    def go(self, ahead): self.x, self.y = self.at(ahead); self.dist += ahead
pen = Pen(); top = FIRST_ROOF
points, saves, hints, plan, chances, boxes = [V(0, 0, FIRST_ROOF * 100)], [], [], [], [], 0
pen.go(START_TO_ROOF)
for i, (kind, gap, length, width, rise, turn, save, hint) in enumerate(ROOFS):
    edge = pen.at(0); before = top; top += rise
    if turn:                                            # turn in the middle of the gap
        pen.go(gap / 2); pen.yaw += turn; pen.go(gap / 2)
    else:
        pen.go(gap)
    if kind in ('wall_l', 'wall_r'):                    # a taller block beside the gap to run along
        side = -1 if kind == 'wall_l' else 1            # his left is the negative side
        cx, cy = pen.at(-gap / 2, side * (5 + 8))
        box('Wall_%d' % i, cx, cy, 0, gap + 10, 16, before + 26, pen.yaw, grey2, 'Route'); boxes += 1
    if kind == 'hook':
        hx, hy = pen.at(-gap / 2); hz = max(before, top) + 40
        mx, my = pen.at(-gap / 2, 24)
        box('CraneMast_%d' % i, mx, my, 0, 3, 3, hz + 6, pen.yaw, red, 'Cranes')
        ax, ay = pen.at(-gap / 2, 10); box('CraneArm_%d' % i, ax, ay, hz + 6, 3, 34, 2.6, pen.yaw, red, 'Cranes'); boxes += 2
        hook = EAS.spawn_actor_from_class(unreal.ChaseHookPoint, V(hx * 100, hy * 100, hz * 100)); hook.set_actor_label('Hook_%d' % i); hook.set_folder_path('Cranes')
        for c in hook.get_components_by_class(unreal.StaticMeshComponent): c.set_material(0, yellow if c.get_name() == 'Block' else dark)
    near = pen.at(0); mid = pen.at(length / 2)
    box('Roof_%d_%s' % (i, kind), mid[0], mid[1], 0, length, width, top, pen.yaw, grey if i % 2 else grey2, 'Route'); boxes += 1
    if save: saves.append(unreal.Transform(V(pen.at(8)[0] * 100, pen.at(8)[1] * 100, top * 100 + 95), R(roll=0, pitch=0, yaw=pen.yaw), V(1, 1, 1)))
    a, b = pen.at(3), pen.at(length - 3); points += [V(a[0] * 100, a[1] * 100, top * 100), V(b[0] * 100, b[1] * 100, top * 100)]
    plan.append({'kind': kind, 'from': edge, 'near': near, 'far': pen.at(length), 'yaw': pen.yaw, 'top': top, 'len': length, 'gap': gap})
    if i in CHANCES: chances.append((pen.dist - 15, pen.dist + length + 25))
    if hint: hints.append((pen.dist - 5, pen.dist + length + (gap if i else 0) * 0.5, hint))
    pen.go(length)
end = pen.at(FINAL_LEAP); points.append(V(end[0] * 100, end[1] * 100, (top + FINAL_RISE) * 100))

# --- The city around it: blocks near the route, never on it -------------------
line = [(p.x / 100, p.y / 100) for p in points]
def off_route(x, y):
    best = 1e9
    for (ax, ay), (bx, by) in zip(line, line[1:]):
        dx, dy = bx - ax, by - ay; t = max(0, min(1, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy)))
        best = min(best, math.hypot(x - ax - dx * t, y - ay - dy * t))
    return best
xs, ys = [p[0] for p in line], [p[1] for p in line]; pitch = 62
gx = math.floor((min(xs) - 200) / pitch) * pitch
while gx < max(xs) + 260:
    gy = math.floor((min(ys) - 200) / pitch) * pitch
    while gy < max(ys) + 200:
        d = off_route(gx, gy)
        if 58 < d < 230:
            s1, s2 = random.uniform(32, 46), random.uniform(32, 46)
            tall = random.uniform(22, 62) if d < 110 else random.uniform(45, 130)
            box('City', gx, gy, 0, s1, s2, tall, 0, random.choice((grey, grey2)), 'City'); boxes += 1
        gy += pitch
    gx += pitch
cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
box('Street', cx, cy, -2, max(xs) - min(xs) + 1600, max(ys) - min(ys) + 1600, 2, 0, dark, 'Ground')

# --- The chase ----------------------------------------------------------------
heli = EAS.spawn_actor_from_class(unreal.ChaseHelicopter, V(12000, 0, 6000)); heli.set_actor_label('Helicopter')
heli.set_editor_property('body_material', red); heli.set_editor_property('dark_material', dark)
heli.set_actor_location(V(12000, 0, 6001), False, False)   # any move makes it put its materials on
route = EAS.spawn_actor_from_class(unreal.ChaseRoute, V(0, 0, 0)); route.set_actor_label('ChaseRoute')
route.set_editor_property('points', points); route.set_editor_property('checkpoints', saves); route.set_editor_property('helicopter', heli)
tips = []
for a, b, text in hints:
    h = unreal.ChaseHint(); h.set_editor_property('from_', a * 100) if hasattr(h, 'from_') else h.set_editor_property('from', a * 100)
    h.set_editor_property('to', b * 100); h.set_editor_property('text', text); tips.append(h)
route.set_editor_property('hints', tips)
slow = []
for a, b in chances:
    c = unreal.ChaseChance(); c.set_editor_property('from', a * 100); c.set_editor_property('to', b * 100); slow.append(c)
route.set_editor_property('chances', slow)

EAS.spawn_actor_from_class(unreal.PlayerStart, V(0, 0, 100), R(0, 0, 0))
sun = EAS.spawn_actor_from_class(unreal.DirectionalLight, V(0, 0, 9000), R(0, -48, 35))
sun.light_component.set_editor_property('intensity', 6.0); sun.light_component.set_mobility(unreal.ComponentMobility.MOVABLE)
sun.light_component.set_editor_property('atmosphere_sun_light', True)
EAS.spawn_actor_from_class(unreal.SkyAtmosphere, V(0, 0, 0))
sky = EAS.spawn_actor_from_class(unreal.SkyLight, V(0, 0, 5000))
sky.light_component.set_mobility(unreal.ComponentMobility.MOVABLE); sky.light_component.set_editor_property('real_time_capture', True)
fog = EAS.spawn_actor_from_class(unreal.ExponentialHeightFog, V(0, 0, 0)); fog.component.set_editor_property('fog_density', 0.012)
EAS.spawn_actor_from_class(unreal.PostProcessVolume, V(0, 0, 0)).set_editor_property('unbound', True)
saved = LES.save_current_level()
os.makedirs(unreal.Paths.project_saved_dir() + 'Chase', exist_ok=True)
json.dump(plan, open(unreal.Paths.project_saved_dir() + 'Chase/plan.json', 'w'))        # read by the test bot
json.dumps({'saved': saved, 'boxes': boxes, 'roofs': len(plan), 'saves': len(saves), 'route m': round(pen.dist + FINAL_LEAP), 'last roof height': top})