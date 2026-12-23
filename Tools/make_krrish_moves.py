"""Make the moves that define him: A_Hero_Run (tall run, open hands), A_Hero_AirRun (he keeps running in the air), A_Hero_Stand (poster stance), A_Hero_Rest (hands behind his back), A_Hero_Land1 to 3 (low wide landing, light to deep).
Shapes and timing were read frame by frame from the film chase. All clips loop except the landings. Safe to run twice."""
import unreal, json, math
EAL = unreal.EditorAssetLibrary
X, W, L = unreal.AnimPoseExtensions, unreal.AnimPoseSpaces.WORLD, unreal.AnimPoseSpaces.LOCAL
M, V = unreal.MathLibrary, unreal.Vector
DST = '/Game/Krrish/Hero/Anims'
IDLE = '/Game/Characters/Mannequins/Anims/Unarmed/MM_Idle'
FPS = 30
AIR_SECONDS = 1.6                                              # two strides, about 0.8 s each as in the film
AIR_KNEES = 0.6                                                # share of the outward knee spread to keep; 1 is as tracked
opt = unreal.AnimPoseEvaluationOptions()

# --- The air run: one stride of his leap in the horse race, tracked by Tools/read_leap_track.py. ------------------------
TRACK = json.load(open(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()) + 'ArtSource/Animation/FilmStudy/leap_track.json'))
# --- The ground run. Side-view angles are read off the side-on street shot, one column per film frame, for one side of
# his body; the other side is half a stride later. Degrees from hanging straight down, forward is positive.
# How far limbs swing sideways and how much he twists come from tracking (Tools/read_run_track.py). --------------------
RUN = json.load(open(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()) + 'ArtSource/Animation/FilmStudy/run_track.json'))
RUN_FRAMES = 14.6                                              # film frames in one stride, at 24 a second
FILM = {
    'thigh':    (60, 45, 35, 21, 6, -13, -32, -37, -33, -28, -12, 17, 39, 53, 62),
    'calf':     ( 5, 15, 14, 4, -10, -18, -24, -42, -82, -118, -137, -118, -65, -27, -3),
    'foot':     (28, 28, 20, 2, -2, -20, -45, -72, -100, -135, -145, -125, -80, -30, 10),   # 0 is flat on the ground
    'upperarm': (-70, -70, -60, -35, -12, 14, 38, 47, 44, 29, 8, -19, -42, -60, -68),
    'lowerarm': ( 0, 0, 8, 18, 45, 92, 134, 152, 145, 100, 50, 16, -4, -10, -4)}
RUN_LEAN, RUN_BOUNCE = 20, 3.5                                 # degrees forward (street 15, horse race 24), cm up and down
HIP_TURN, HIP_TILT = 0.35, 0.4                                 # share of the tracked hip movement to keep; more looks like a waddle from behind
CHEST_TURN, CHEST_TILT = 0.8, 0.25                             # the same for the shoulders
LEG_SWAY = 0.4                                                 # share of the sideways leg swing to keep
LOOK = -3                                                      # degrees; his eyes stay just under level
# --- Standing still: two poses, both square to the front. Same feet in both, so only his arms move between them. -------
STAND_SECONDS = 4.0                                            # one slow breath
HANDS_SECONDS = 2.8                                             # hands to behind his back, with a still moment at the end
STAND_FOOT, STAND_TOE = 28, 14                                 # cm from the middle to each ankle, degrees each toe turns out
# --- Landing with no direction held, read off his film landing. Touches down LAND_TOUCH seconds in; ChaseHero.cpp uses the same number. ---
LAND_TOUCH = 0.12                                              # seconds
LAND_SOFT, LAND_SWAY = 0.26, 1.5                               # seconds: how slowly he sinks into it, and the length of the small give and return after
LAND_LAG = 0.09                                                # seconds each part follows the one before: hips, chest, shoulders, upper arms, forearms, hands
LAND_SHRUG = 14                                                # degrees his shoulders are raised as he touches down
LAND_DEPTHS = (0.45, 0.72, 1.0)                                # light hop, normal, big fall
LAND_DROP, LAND_WIDE, LAND_LEAN = 40, 26, 18                   # at full depth: cm the hips sink, extra cm each foot goes out, degrees forward
worst = []

class Pose:
    """Unreal hands back a changed copy of a pose, so keep the newest one here."""
    def __init__(self, raw): self.raw = raw
    def set(self, n, transform, space): self.raw = X.set_bone_pose(self.raw, transform, n, space)
def bone(p, n, space=W): return X.get_bone_pose(p.raw, n, space)
def loc(p, n): return bone(p, n).translation
def put(p, n, q=None, t=None):
    o = bone(p, n); p.set(n, unreal.Transform(location=t or o.translation, rotation=(q or o.rotation).rotator(), scale=o.scale3d), W)
def spin(p, n, axis, deg): put(p, n, M.multiply_quat_quat(M.quat_make_from_euler(V(*(deg * a for a in axis))), bone(p, n).rotation))
SIGN = -1.0 if M.quat_rotate_vector(M.quat_make_from_euler(V(90, 0, 0)), V(0, 0, 1)).y > 0 else 1.0   # so positive leans back
def lean(p, n, deg): spin(p, n, (1, 0, 0), SIGN * deg)
def aim(p, n, child, want):
    put(p, n, M.multiply_quat_quat(M.quat_find_between_vectors(loc(p, child) - loc(p, n), want), bone(p, n).rotation))
def ray(deg, side=0.0, out=0.0):
    a, o = math.radians(deg), math.radians(out); return V(side * math.sin(o), math.sin(a) * math.cos(o), -math.cos(a) * math.cos(o))
def pitch_of(p, a, b):
    d = loc(p, b) - loc(p, a); return math.degrees(math.atan2(d.y, -d.z))
def tilt_of(p, a, b):
    d = loc(p, b) - loc(p, a); return math.degrees(math.atan2(-d.y, d.z))

def straight_hand(p, s, direction):
    """Open hand: flat palm in line with the forearm, fingers straight and a little apart."""
    aim(p, 'hand_' + s, 'middle_01_' + s, direction)
    side = (loc(p, 'index_01_' + s) - loc(p, 'pinky_01_' + s)).normal(); d = direction.normal()
    for f, spread in (('index', 0.13), ('middle', 0.03), ('ring', -0.05), ('pinky', -0.16)):
        aim(p, f + '_01_' + s, f + '_02_' + s, d + side * spread)
        for j in ('_02_', '_03_'):
            b = bone(p, f + j + s, L); p.set(f + j + s, unreal.Transform(location=b.translation, rotation=unreal.Rotator(), scale=b.scale3d), L)

def air(t):
    k = (t % 1.0) * len(TRACK); i = int(k); u = k - i; a, b = TRACK[i % len(TRACK)], TRACK[(i + 1) % len(TRACK)]
    p = Pose(idle.raw); way = {}
    for n in a['rot']:                                              # same bone directions on both skeletons, his own bone lengths
        put(p, n, M.quat_slerp(unreal.Quat(*a['rot'][n]), unreal.Quat(*b['rot'][n]), u))
    lean(p, 'pelvis', -tilt_of(p, 'pelvis', 'neck_01'))              # upright here; the game tips him from back to forward
    for limb in a['dir']:
        n, child = limb.split('>'); way[n] = V(*a['dir'][limb]) * (1 - u) + V(*b['dir'][limb]) * u
        if n[:-2] in ('thigh', 'calf'): way[n] = V(way[n].x * AIR_KNEES, way[n].y, way[n].z)       # knees closer together, same stride from the side
        now = (loc(p, child) - loc(p, n)).normal(); worst.append(math.degrees(math.acos(max(-1, min(1, now.dot(way[n].normal()))))))
        aim(p, n, child, way[n])
    for s in 'lr': straight_hand(p, s, way['lowerarm_' + s])
    eyes_ahead(p); return p

def eyes_ahead(p):
    put(p, 'head', bone(straight, 'head').rotation); lean(p, 'head', LOOK)

def thumb_up(p, s, d):
    """Turn the open hand like a blade, thumb side up, sharing the twist with the forearm."""
    d = d.normal(); now = loc(p, 'index_01_' + s) - loc(p, 'pinky_01_' + s); now = (now - d * now.dot(d)).normal()
    want = V(0, 0.5, 1); want = (want - d * want.dot(d)).normal(); a = math.degrees(math.atan2(now.cross(want).dot(d), now.dot(want)))
    for n, part in (('lowerarm_', 0.5), ('hand_', 0.5)):
        put(p, n + s, M.multiply_quat_quat(M.quat_make_from_rotation_vector(d * math.radians(a * part)) if hasattr(M, 'quat_make_from_rotation_vector') else around(d, a * part), bone(p, n + s).rotation))
def around(d, deg):
    h = math.radians(deg) / 2; return unreal.Quat(d.x * math.sin(h), d.y * math.sin(h), d.z * math.sin(h), math.cos(h))

def film(part, t):
    """Smooth curve through the film frames, looping."""
    v = FILM[part]; n = len(v); at = lambda i: ((i // n) * RUN_FRAMES + i % n, v[i % n]); f = (t % 1.0) * RUN_FRAMES; i = min(int(f), n - 1)
    (x0, y0), (x1, y1), (x2, y2), (x3, y3) = (at(i + d) for d in (-1, 0, 1, 2)); w = x2 - x1; u = (f - x1) / w
    m1, m2 = (y2 - y0) / (x2 - x0) * w, (y3 - y1) / (x3 - x1) * w
    return (2 * u**3 - 3 * u**2 + 1) * y1 + (u**3 - 2 * u**2 + u) * m1 + (3 * u**2 - 2 * u**3) * y2 + (u**3 - u**2) * m2
def tracked(t):
    F = RUN['frames']; k = (t % 1.0) * len(F); i = int(k); u = k - i; a, b = F[i % len(F)], F[(i + 1) % len(F)]
    return {n: V(*a[n]) * (1 - u) + V(*b[n]) * u for n in a}
NEXT = {'thigh': 'calf', 'calf': 'foot', 'foot': 'ball', 'upperarm': 'lowerarm', 'lowerarm': 'hand'}

MIDDLE = {k: sum(V(*f[k]).normal().x for f in RUN['frames']) / len(RUN['frames']) for k in RUN['frames'][0]}
def steady(k, x): return MIDDLE[k] + (x - MIDDLE[k]) * (1 if 'arm' in k else LEG_SWAY)
def calm(v, turn, tilt):
    v = v.normal(); a, b = math.atan2(v.y, v.x) * turn, math.asin(v.z) * tilt; return V(math.cos(a) * math.cos(b), math.sin(a) * math.cos(b), math.sin(b))

def run_pose(t):
    way = tracked(t + TRACK_SHIFT); FLAT = pitch_of(straight, 'foot_l', 'ball_l')
    for s, half in (('r', 0.0), ('l', 0.5)):
        for part, child in NEXT.items():
            k = '%s_%s>%s_%s' % (part, s, child, s); a = math.radians(film(part, t + half) + (FLAT if part == 'foot' else 0)); side = max(-0.5, min(0.5, steady(k, way[k].normal().x))); c = math.sqrt(1 - side * side)
            way[k] = V(side, c * math.sin(a), -c * math.cos(a))
    p = Pose(straight.raw)
    def face(n, left, right, want, share):                          # turn a bone so the line between two others points as tracked
        q = M.quat_find_between_vectors(loc(p, left) - loc(p, right), want); put(p, n, M.multiply_quat_quat(M.quat_slerp(unreal.Quat(), q, share), bone(p, n).rotation))
    face('pelvis', 'thigh_l', 'thigh_r', calm(way['thigh_r>thigh_l'], HIP_TURN, HIP_TILT), 1)
    chest = calm(way['upperarm_r>upperarm_l'], CHEST_TURN, CHEST_TILT); now = tilt_of(p, 'pelvis', 'neck_01'); lean(p, 'pelvis', (-RUN_LEAN - now) * 0.4)
    for again in range(3):                                          # shoulders as wanted, then the spine back over the hips so he never sways
        for n, share in (('spine_03', 0.33), ('spine_04', 0.5), ('spine_05', 1)): face(n, 'upperarm_l', 'upperarm_r', chest, share)
        a = math.radians(RUN_LEAN); up = V(0, math.sin(a), math.cos(a))
        for n, share in (('spine_01', 0.4), ('spine_02', 0.6), ('spine_03', 1)):
            q = M.quat_find_between_vectors(loc(p, 'neck_01') - loc(p, 'pelvis'), up); put(p, n, M.multiply_quat_quat(M.quat_slerp(unreal.Quat(), q, share), bone(p, n).rotation))
    for limb in way:
        n, child = limb.split('>')
        if n[:-2] not in ('thigh', 'upperarm') or child[:-2] in ('calf', 'lowerarm'): aim(p, n, child, way[limb])
    for s in 'lr': straight_hand(p, s, way['lowerarm_%s>hand_%s' % (s, s)]); thumb_up(p, s, way['lowerarm_%s>hand_%s' % (s, s)])
    eyes_ahead(p); return p

def lowest(p): return min(min(loc(p, 'ball_' + s).z - BALL, loc(p, 'foot_' + s).z - HEEL) for s in 'lr')
def run_heights(n=48):
    """How high his hips ride: two smooth bounces a stride, lowest while a foot is under him, never pushing a foot into the ground."""
    need = [-lowest(run_pose(i / n)) for i in range(n)]
    c = sum(v * math.cos(4 * math.pi * i / n) for i, v in enumerate(need)); s = sum(v * math.sin(4 * math.pi * i / n) for i, v in enumerate(need)); at = math.atan2(s, c)
    wave = [RUN_BOUNCE * math.cos(4 * math.pi * i / n - at) for i in range(n)]
    # The legs are longest under him when "need" peaks, so the hips dip there and rise between steps.
    low = sorted(v + w for v, w in zip(need, wave)); base = low[int(n * 0.8)]
    z = [max(base - w, v) for v, w in zip(need, wave)]
    return [sum(z[(i + d) % n] * k for d, k in ((-2, 1), (-1, 2), (0, 3), (1, 2), (2, 1))) / 9 for i in range(n)], need
def run(t):
    p = run_pose(t); k = (t % 1.0) * len(HIPS); i = int(k); u = k - i
    put(p, 'pelvis', t=loc(p, 'pelvis') + V(0, 0, HIPS[i % len(HIPS)] * (1 - u) + HIPS[(i + 1) % len(HIPS)] * u)); return p
def bend_limb(p, top, mid, end, goal, hint):
    """Put the end of an arm or leg on a point, with the knee or elbow towards the hint."""
    s = loc(p, top); a, b = (loc(p, mid) - s).length(), (loc(p, end) - loc(p, mid)).length()
    line = goal - s; d = min(line.length(), (a + b) * 0.999); way = line.normal(); side = (hint - way * hint.dot(way)).normal()
    along = (a * a - b * b + d * d) / (2 * d); joint = s + way * along + side * math.sqrt(max(0, a * a - along * along))
    aim(p, top, mid, joint - s); aim(p, mid, end, goal - loc(p, mid))

def curl(p, s, deg):
    for f in ('index', 'middle', 'ring', 'pinky'):
        for j in ('_01_', '_02_', '_03_'):
            b = bone(idle, f + j + s, L); base = M.quat_slerp(unreal.Quat(), b.rotation, deg / 30) if j != '_01_' else b.rotation
            p.set(f + j + s, unreal.Transform(location=b.translation, rotation=base.rotator(), scale=b.scale3d), L)

def plant(breath):
    """Body, head and both feet of a standing pose, built on the skeleton's own straight pose so left and right match."""
    p = Pose(straight.raw); feet = {s: bone(straight, 'foot_' + s) for s in 'lr'}
    goal = {s: V(k * STAND_FOOT, 0, feet[s].translation.z) for s, k in (('l', 1), ('r', -1))}; drop = []
    for s in 'lr':                                                  # lower the hips until both legs are almost straight
        hip, knee, foot = (loc(p, n + s) for n in ('thigh_', 'calf_', 'foot_')); leg = (knee - hip).length() + (foot - knee).length()
        drop.append(hip.z - goal[s].z - math.sqrt((leg * 0.998) ** 2 - (goal[s].x - hip.x) ** 2 - (goal[s].y - hip.y) ** 2))
    put(p, 'pelvis', t=loc(p, 'pelvis') + V(0, 0, -max(drop) - 0.15 + 0.15 * breath))
    now = tilt_of(p, 'pelvis', 'neck_01')
    for n in ('spine_02', 'spine_03', 'spine_04', 'spine_05'): lean(p, n, (3 - now) / 4 + 0.45 * breath)
    put(p, 'head', bone(straight, 'head').rotation); lean(p, 'head', 3 - 0.6 * breath)
    for s, k in (('l', 1), ('r', -1)):
        toe = math.radians(k * STAND_TOE); bend_limb(p, 'thigh_' + s, 'calf_' + s, 'foot_' + s, goal[s], V(math.sin(toe), math.cos(toe), 0))
        put(p, 'foot_' + s, feet[s].rotation, goal[s]); d = loc(p, 'ball_' + s) - loc(p, 'foot_' + s)
        spin(p, 'foot_' + s, (0, 0, 1), math.degrees(math.atan2(d.x, d.y)) - k * STAND_TOE)
    return p
def stand(t):
    breath = math.sin(2 * math.pi * t); p = plant(breath)
    for s, side in (('r', -1), ('l', 1)):
        aim(p, 'upperarm_' + s, 'lowerarm_' + s, ray(-8, side, 30 + breath)); fore = ray(12, side, 9 + breath)
        aim(p, 'lowerarm_' + s, 'hand_' + s, fore); straight_hand(p, s, fore); curl(p, s, 14)
    return p

def rest(t):
    breath = math.sin(2 * math.pi * t); p = plant(breath); hips = loc(p, 'pelvis')
    for s, side, across, back, up in (('r', -1, -3, -19, 6), ('l', 1, 3, -15, 2)):
        bend_limb(p, 'upperarm_' + s, 'lowerarm_' + s, 'hand_' + s, hips + V(across, back, up + 0.3 * breath), V(side, -0.55, 0))
        straight_hand(p, s, V(-side, -0.1, -0.45)); curl(p, s, 26)
    return p

def ease(a, b, t):
    u = max(0.0, min(1.0, (t - a) / (b - a))); return u * u * (3 - 2 * u)
def hands_back(t):
    """From the stance to hands behind the back, slowly: out past the hips and round, never through them. The right hand leads."""
    a, b = stand(0), rest(0); p = plant(math.sin(2 * math.pi * t / HANDS_SECONDS)); hips = loc(p, 'pelvis')
    for s, side, late in (('r', -1, 0.0), ('l', 1, 0.35)):
        u = ease(late, late + 2.0, t); start, end = (loc(q, 'hand_' + s) - loc(q, 'pelvis') for q in (a, b))
        way = V(side * max(abs(start.x), 40), end.y - 6, (start.z + end.z) / 2 + 4)          # beside and behind the hip
        elbow = lambda q: (loc(q, 'lowerarm_' + s) - (loc(q, 'upperarm_' + s) + loc(q, 'hand_' + s)) * 0.5).normal()
        reach = lambda q: (loc(q, 'middle_01_' + s) - loc(q, 'hand_' + s)).normal()
        bend_limb(p, 'upperarm_' + s, 'lowerarm_' + s, 'hand_' + s, hips + start * ((1 - u) ** 2) + way * (2 * u * (1 - u)) + end * (u * u), elbow(a) * (1 - u) + elbow(b) * u)
        straight_hand(p, s, reach(a) * (1 - u) + reach(b) * u); curl(p, s, 14 + 12 * u)
    return p
def land_times(d):
    up = LAND_TOUCH + 0.3 + 0.36 * d; return up, up + 0.6 + 0.3 * d      # starts to rise, stands
def settle(t, d):
    """Like a car's suspension: still sinking after the wheels touch, a touch too far, then back. 0 at touch-down, about 1 when settled."""
    t = max(0.0, t - LAND_TOUCH); soft = LAND_SOFT * (0.75 + 0.25 * d); return 1 - math.exp(-t / soft) * math.cos(2 * math.pi * t / LAND_SWAY)
def flat_palm(p, s, fore, hand):
    """Open hand, palm to the floor, thumb side forward."""
    def roll(n, axis, part):
        axis = axis.normal(); now = loc(p, 'index_01_' + s) - loc(p, 'pinky_01_' + s); now = (now - axis * now.dot(axis)).normal()
        want = V(0, 1, 0.1); want = (want - axis * want.dot(axis)).normal(); a = math.degrees(math.atan2(now.cross(want).dot(axis), now.dot(want)))
        put(p, n + s, M.multiply_quat_quat(around(axis, a * part), bone(p, n + s).rotation))
    straight_hand(p, s, fore); roll('lowerarm_', fore, 0.7); straight_hand(p, s, hand); roll('hand_', hand, 1)

def landing(d):
    up, end = land_times(d)
    def make(t):
        rise, chest_rise, arm_rise = (ease(up + k * LAND_LAG, end, t) for k in (0, 1, 2)); hips = d * (0.35 + 0.13 * ease(0, LAND_TOUCH, t) + 0.52 * settle(t, d)); deep = hips * (1 - rise)
        chest = d * (0.25 + 0.75 * settle(t - LAND_LAG, d)) * (1 - chest_rise); shoulders, upper_in, fore_in, hand_in = (settle(t - k * LAND_LAG, d) for k in (1.5, 2, 2.6, 3.2))
        p = Pose(straight.raw); feet = {s: bone(straight, 'foot_' + s) for s in 'lr'}; u = (t - up) / (end - up); goal = {}; toe = {}; drop = []
        for s, k, a, b in (('l', 1, 0.1, 0.62), ('r', -1, 0.42, 0.96)):   # coming up, the left foot steps in, then the right
            home = ease(a, b, u); wide = d * (1 - home); lift = 5 * d * math.sin(math.pi * max(0, min(1, (u - a) / (b - a))))
            lift += (12 * (1 - ease(LAND_TOUCH, LAND_TOUCH + 0.07, t))) if s == 'l' else 3 * (1 - ease(0, LAND_TOUCH, t))   # his right foot touches first
            goal[s] = V(k * (STAND_FOOT + LAND_WIDE * wide), 0, feet[s].translation.z + lift); toe[s] = k * (STAND_TOE + 22 * wide)
        shift = -4 * deep
        for s in 'lr':
            hip, knee, foot = (loc(p, n + s) for n in ('thigh_', 'calf_', 'foot_')); leg = (knee - hip).length() + (foot - knee).length()
            drop.append(hip.z - goal[s].z - math.sqrt((leg * 0.998) ** 2 - (goal[s].x - hip.x - shift) ** 2 - (goal[s].y - hip.y) ** 2))
        put(p, 'pelvis', t=loc(p, 'pelvis') + V(shift, 0, -max(max(drop), LAND_DROP * deep)))
        now = tilt_of(p, 'pelvis', 'neck_01'); want = 3 - (LAND_LEAN + 3) * chest; lean(p, 'pelvis', (want - now) * 0.4)
        for again in range(2):
            now = tilt_of(p, 'pelvis', 'neck_01')
            for n in ('spine_02', 'spine_03', 'spine_04', 'spine_05'): lean(p, n, (want - now) / 2.6)
        put(p, 'head', bone(straight, 'head').rotation); lean(p, 'head', 3 + (LOOK - 3) * (1 - rise))
        for s in 'lr':
            a = math.radians(toe[s] + (12 if s == 'l' else -12) * deep); bend_limb(p, 'thigh_' + s, 'calf_' + s, 'foot_' + s, goal[s], V(math.sin(a), math.cos(a), 0))
            put(p, 'foot_' + s, feet[s].rotation, goal[s]); b = loc(p, 'ball_' + s) - loc(p, 'foot_' + s); spin(p, 'foot_' + s, (0, 0, 1), math.degrees(math.atan2(b.x, b.y)) - toe[s])
        for s, side in (('r', 1), ('l', -1)):                       # shoulders up from the fall, then they drop and settle
            put(p, 'clavicle_' + s, M.multiply_quat_quat(around(V(0, 1, 0), side * LAND_SHRUG * (0.5 + 0.5 * d) * (1 - shoulders) * (1 - rise)), bone(p, 'clavicle_' + s).rotation))
        q = Pose(p.raw)                                             # p gets the standing arms, q the spread ones, then they are mixed
        for s, side in (('r', -1), ('l', 1)):
            aim(p, 'upperarm_' + s, 'lowerarm_' + s, ray(-8, side, 30)); fore = ray(12, side, 9); aim(p, 'lowerarm_' + s, 'hand_' + s, fore); straight_hand(p, s, fore); curl(p, s, 14)
        above = [V(0, 0, k * (1 - v)) for k, v in ((0.5, upper_in), (0.65, fore_in), (0.45, hand_in))]   # still up from the fall, floating down after him
        for s, upper, fore, hand in (('r', V(-0.60, 0.25, -0.75), V(-0.90, 0.32, -0.28), V(-0.92, 0.38, 0.02)), ('l', V(0.62, 0.22, -0.75), V(0.55, 0.38, -0.74), V(0.80, 0.58, -0.12))):
            fore += above[1]; hand += above[2]; aim(q, 'upperarm_' + s, 'lowerarm_' + s, upper + above[0]); aim(q, 'lowerarm_' + s, 'hand_' + s, fore); flat_palm(q, s, fore, hand)
        w = (0.7 + 0.3 * d) * (0.75 + 0.25 * ease(0, LAND_TOUCH, t)) * (1 - arm_rise)
        for n in names:
            if n[-2:] in ('_l', '_r') and n.split('_')[0] in ('upperarm', 'lowerarm', 'hand', 'index', 'middle', 'ring', 'pinky', 'thumb'):
                a, b = bone(p, n, L), bone(q, n, L); p.set(n, unreal.Transform(location=a.translation, rotation=M.quat_slerp(a.rotation, b.rotation, w).rotator(), scale=a.scale3d), L)
        return p
    return make

straight = Pose(X.get_reference_pose(unreal.load_asset('/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple').skeleton))
idle = Pose(X.get_anim_pose_at_time(unreal.load_asset(IDLE), 0.0, opt))
names = [str(n) for n in X.get_bone_names(idle.raw)]
BALL, HEEL = loc(straight, 'ball_l').z, loc(straight, 'foot_l').z
def match(d): return sum(tracked(i / 48 + d)['thigh_r>calf_r'].y * math.sin(math.radians(film('thigh', i / 48))) for i in range(48))
TRACK_SHIFT = max((d / 48 for d in range(48)), key=match)
HIPS, NEED = run_heights()

def write(name, make, seconds, loop=True):
    path = DST + '/' + name
    if EAL.does_asset_exist(path): seq = unreal.load_asset(path)
    else:
        f = unreal.AnimSequenceFactory(); f.set_editor_property('target_skeleton', unreal.load_asset('/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple').skeleton)
        seq = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, DST, unreal.AnimSequence, f)
    frames = round(seconds * FPS); tracks = {n: ([], [], []) for n in names}
    for i in range(frames + 1):
        p = make((i % frames) / frames if loop else i / FPS)       # a loop is given 0 to 1, a landing its real seconds
        for real in ('foot_l', 'foot_r', 'hand_l', 'hand_r'): p.set('ik_' + real, bone(p, real), W)   # the anim blueprint pulls his legs to these
        for n in names:
            b = bone(p, n, L); tracks[n][0].append(b.translation); tracks[n][1].append(b.rotation); tracks[n][2].append(b.scale3d)
    c = seq.controller; c.open_bracket(name, False); c.remove_all_bone_tracks(False)
    c.set_frame_rate(unreal.FrameRate(FPS, 1), False); c.set_number_of_frames(unreal.FrameNumber(frames), False)
    ok = sum(bool(c.add_bone_curve(n, False)) and bool(c.set_bone_track_keys(n, *tracks[n], False)) for n in names)
    c.close_bracket(False); EAL.save_asset(path, False)
    return [name, ok, round(seq.get_play_length(), 2)]

ALL = [('A_Hero_Run', run, RUN['seconds']), ('A_Hero_AirRun', air, AIR_SECONDS), ('A_Hero_Stand', stand, STAND_SECONDS), ('A_Hero_Rest', rest, STAND_SECONDS), ('A_Hero_HandsBack', hands_back, HANDS_SECONDS, False)]
ALL += [('A_Hero_Land%d' % (i + 1), landing(d), math.ceil((land_times(d)[1] + 0.25) * FPS) / FPS, False) for i, d in enumerate(LAND_DEPTHS)]   # ends standing
made = [write(*a) for a in ALL if a[0] in globals().get('ONLY', [n[0] for n in ALL])]
gap = [h - n for h, n in zip(HIPS, NEED)]                          # how far the lowest foot is off the ground
json.dumps({'made': made, 'tracking shifted by': round(TRACK_SHIFT, 2), 'run: lowest foot over ground cm': [round(min(gap), 1), round(max(gap), 1)], 'share of stride touching (under 3 cm)': round(sum(g < 3 for g in gap) / len(gap), 2), 'limb fix after copying, worst deg': round(max(worst, default=0), 1)})