"""Run inside Blender without a window:  blender -b --factory-startup -P Tools/splash_sim.py -- NAME RESOLUTION FRAMES CACHE_FOLDER
Simulates a real foot coming down in a thin layer of rainwater (liquid solver, real sizes and real gravity) and writes the water surface of every frame to Saved/Chase/Water/NAME/.
Sizes in metres, 60 frames a second. The foot faces +X and lands at 0."""
import bpy, math, os, sys, time
from mathutils import Vector
NAME, RES, FRAMES, CACHE = sys.argv[-4], int(sys.argv[-3]), int(sys.argv[-2]), sys.argv[-1]
# down: how fast the foot comes down, slide: its forward speed as it lands, lift: when the toes push off (frames), kick: how hard they push back
KIND = {'step': dict(down=13, slide=9, stay=7, kick=5, box=(2.4, 1.7, 1.0), at=.05, depth=.022),
        # the stomp, at a third of its size in the game, from the moment after the shock. No water is added: everything that lay within SWEPT metres of him, DEPTH deep, is now in a ring at that edge
        # and on its way out, except the small share that he pulls up. ring: inner edge, then speed out and up for its inner and outer half
        'blast': dict(box=(10, 10, 2.4), at=-.25, depth=.0133, swept=1.2, ring=1.0, speeds=((10.5, 6.2), (8.5, 2.6)), column=(.06, .05, 12), fine=1, skin=.65)}[NAME]; DEPTH = KIND['depth']
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'Saved', 'Chase', 'Water', NAME); os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True); s = bpy.context.scene; s.render.fps = 60; s.frame_start, s.frame_end = 1, FRAMES; s.gravity = (0, 0, -9.81)
def box(name, lo, hi):
    m = bpy.data.meshes.new(name); m.from_pydata([(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])], [], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
    o = bpy.data.objects.new(name, m); s.collection.objects.link(o); return o
def fluid(o, kind): m = o.modifiers.new('Fluid', 'FLUID'); m.fluid_type = kind; return m
L, W, H = KIND['box']; cell = L / RES
dom = box('Domain', (KIND['at'] - L / 2 + .25, -W / 2, -cell), (KIND['at'] + L / 2 + .25, W / 2, H))      # the solver keeps one cell at the bottom for itself
d = fluid(dom, 'DOMAIN').domain_settings
d.domain_type = 'LIQUID'; d.resolution_max = RES;                          # the solver keeps the lowest cell for itself, so its floor is at 0
d.use_collision_border_top = d.use_collision_border_left = d.use_collision_border_right = d.use_collision_border_front = d.use_collision_border_back = False; d.use_adaptive_timesteps = True; d.cfl_condition = 3; d.timesteps_max, d.timesteps_min = 14, 3; d.flip_ratio = .99; d.particle_number = 3; d.particle_radius = 1.0; d.use_diffusion = True; d.surface_tension = .072; d.viscosity_base, d.viscosity_exponent = 1, 6
d.use_mesh = True; d.mesh_scale = KIND.get('fine', 2); d.mesh_particle_radius = float(os.environ.get('SKIN', KIND.get('skin', 1.6))); d.mesh_concave_upper, d.mesh_concave_lower = 3.0, .5; d.mesh_smoothen_pos, d.mesh_smoothen_neg = 1, 1; d.use_speed_vectors = True
d.cache_type = 'ALL'; d.cache_frame_start, d.cache_frame_end = 1, FRAMES; d.cache_directory = CACHE
pool = box('Pool', (KIND['at'] - L / 2 + .25 + cell, -W / 2 + cell, -cell * 2), (KIND['at'] + L / 2 + .25 - cell, W / 2 - cell, DEPTH))
if NAME != 'blast': f = fluid(pool, 'FLOW').flow_settings; f.flow_type = 'LIQUID'; f.flow_behavior = 'GEOMETRY'
if NAME == 'blast':
    import random; rnd = random.Random(4); SIDES = 72
    def moving(name, r0, r1, a0, a1, h, speed):      # a block of water between two radii and two angles that starts off with this speed
        n = 3; v = [(r * math.cos(a0 + (a1 - a0) * k / n), r * math.sin(a0 + (a1 - a0) * k / n), z) for z in (0, h) for r in (r0, r1) for k in range(n + 1)]; q = n + 1
        fc = [f for k in range(n) for f in ((k, k + 1, q + k + 1, q + k), (2 * q + k, 3 * q + k, 3 * q + k + 1, 2 * q + k + 1), (k, 2 * q + k, 2 * q + k + 1, k + 1), (q + k, q + k + 1, 3 * q + k + 1, 3 * q + k))] + [(0, q, 3 * q, 2 * q), (n, 2 * q + n, 3 * q + n, q + n)]
        m = bpy.data.meshes.new(name); m.from_pydata(v, [], fc); o = bpy.data.objects.new(name, m); s.collection.objects.link(o); o.hide_render = True; f = fluid(o, 'FLOW').flow_settings; f.flow_type = 'LIQUID'; f.flow_behavior = 'GEOMETRY'; f.use_initial_velocity = True; f.velocity_factor = 0; f.velocity_coord = speed
    R0, R1 = KIND['ring'], KIND['swept']; r, share, lift = KIND['column']; volume = math.pi * R1 ** 2 * DEPTH; mid = (R0 + R1) / 2; tall = volume * (1 - share) / (math.pi * (R1 ** 2 - R0 ** 2)); print('WATER litres', round(volume * 1000, 1), 'ring height', round(tall, 3), flush=True)
    for k, (r0, r1, (out, lift_)) in enumerate(((R0, mid, KIND['speeds'][0]), (mid, R1, KIND['speeds'][1]))):
        for i in range(SIDES):
            a = math.tau * i / SIDES; w = rnd.uniform(.78, 1.18); up = rnd.uniform(.35, 1.6); moving('Push', r0, r1, a, a + math.tau / SIDES, tall, (math.cos(a) * out * w, math.sin(a) * out * w, lift_ * up))
    h = volume * share / (math.pi * r ** 2)
    for i in range(6): a = math.tau * i / 6; moving('Pull', .01, r, a, a + math.tau / 6, h, (math.cos(a) * .5, math.sin(a) * .5, lift * rnd.uniform(.7, 1.15)))
    bpy.data.objects.new('Foot', bpy.data.meshes.new('Foot')); s.collection.objects.link(bpy.data.objects['Foot'])
else:      # a foot, 27 cm long, from slices: x, half width, height
    cut = [(-.075, .020, .055), (-.06, .034, .085), (-.02, .037, .100), (.04, .036, .085), (.10, .044, .058), (.145, .048, .042), (.18, .042, .032), (.195, .024, .024)]; v, fc, n = [], [], 14
    for x, w, h in cut: v += [(x, math.copysign(abs(math.cos(a)) ** .7, math.cos(a)) * w, h / 2 + math.copysign(abs(math.sin(a)) ** .55, math.sin(a)) * h / 2) for a in (math.tau * i / n for i in range(n))]
    for i in range(len(cut) - 1): fc += [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for j in range(n)]
    fc += [tuple(reversed(range(n))), tuple(range((len(cut) - 1) * n, len(cut) * n))]; m = bpy.data.meshes.new('Foot'); m.from_pydata(v, [], fc); foot = bpy.data.objects.new('Foot', m); s.collection.objects.link(foot)
    e = fluid(foot, 'EFFECTOR').effector_settings; e.effector_type = 'COLLISION'; e.surface_distance = .5; e.use_plane_init = False; e.subframes = 10
    hit = 4; up = hit + KIND['stay']
    for fr in range(-2, FRAMES + 2):
        t = (fr - hit) / 60
        if t < 0: x, z, pitch = KIND['slide'] * t * .8, -KIND['down'] * t, -8
        elif fr <= up: x, z, pitch = .035 * (1 - math.exp(-t * 60)), 0, 28 * max(0, (fr - hit) / KIND['stay'] - .45) / .55
        else: t = (fr - up) / 60; x, z, pitch = .035 - KIND['kick'] * t * math.exp(-t * 9) * .6 + 4 * t * t, 3.4 * t + 8 * t * t, 28 + 260 * t
        a = math.radians(min(pitch, 75)); pivot = Vector((.14, 0, 0)); turn = Vector((pivot.x - pivot.x * math.cos(a), 0, pivot.x * math.sin(a) * (1 if pitch > 0 else 1)))
        foot.rotation_mode = 'XYZ'; foot.rotation_euler = (0, a, 0); foot.location = (x + turn.x, 0, max(0, z) + max(0, turn.z) + cell * .6); foot.keyframe_insert('location', frame=fr); foot.keyframe_insert('rotation_euler', frame=fr)
t0 = time.time(); bpy.context.view_layer.objects.active = dom; dom.select_set(True); s.frame_set(1)
print('BAKE', bpy.ops.fluid.bake_all(), round(time.time() - t0), 's', 'cell mm', round(cell * 1000, 1), flush=True)
sizes = []
for fr in range(1, FRAMES + 1):
    s.frame_set(fr); me = dom.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh(); sizes.append((len(me.polygons), round(max((q.co.z for q in me.vertices), default=0), 2)))
print('FACES top', sizes[::4], flush=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(CACHE, 'splash.blend'))