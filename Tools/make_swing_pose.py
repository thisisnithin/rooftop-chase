"""Make A_Hero_Swing: hanging from a rope. Time 0 = legs trailing behind, 0.5 = under the hook, 1 = legs kicked forward.
The game scrubs this clip by swing angle, so it is a set of poses and not a timed move. Safe to run twice."""
import unreal, json, math
EAL = unreal.EditorAssetLibrary
X, W, L = unreal.AnimPoseExtensions, unreal.AnimPoseSpaces.WORLD, unreal.AnimPoseSpaces.LOCAL
M, V = unreal.MathLibrary, unreal.Vector
BASE = '/Game/Characters/Mannequins/Anims/Unarmed/MM_Idle'
GRIP = '/Game/Characters/Mannequins/Anims/Pistol/MF_Pistol_Idle_ADS'
DST, NAME = '/Game/Krrish/Hero/Anims', 'A_Hero_Swing'
FPS, FRAMES, TAIL = 30, 30, 15
ROPE_Y = 14.0                        # rope hangs this far in front of him (mesh forward is +Y, his right is -X)
opt = unreal.AnimPoseEvaluationOptions()

# Hip and knee bend come from a real person swinging (CMU 43_02), measured by measure_swing.py.
ROWS = json.load(open(unreal.Paths.project_dir() + 'ArtSource/Animation/CMU/swing_43_02_angles.json'))
FRAMES_USED = ((-1.0, 428), (0.0, 476), (0.5, 506), (1.0, 592))     # swing position -> recorded frame: the legs whip through late

# value at (behind, under, in front). Degrees; positive leans back.
KEYS = {'torso': (4, 10, 15), 'spine': (12, 2, -12), 'neck': (16, -4, -30)}
RIGHT_LEG, LEFT_LEG = (6, -4), (-12, 24)     # added (hip, knee) bend, so the legs split like the rope acrobat in 49_21
TWIST, ROLL = 24, 7                          # his upper hand's shoulder leads
GRIP_Z, HAND_GAP = 196.0, 21.0               # both hands stay on fixed places on the rope; the body moves under them
STRETCH = 0.965                              # upper arm length used: 1 is locked straight

def recorded(t):
    for (a, fa), (b, fb) in zip(FRAMES_USED, FRAMES_USED[1:]):
        if t <= b:
            f = fa + (fb - fa) * (t - a) / (b - a) - ROWS['first_frame']; break
    i = min(int(f), len(ROWS['rows']) - 2); u = f - i
    r = {k: ROWS['rows'][i][k] * (1 - u) + ROWS['rows'][i + 1][k] * u for k in ROWS['rows'][i]}
    hip = (r['thigh_l'] + r['thigh_r']) / 2 - r['pelvis']; knee = (r['thigh_l'] - r['calf_l'] + r['thigh_r'] - r['calf_r']) / 2
    return hip * (1 - 0.22 * max(t, 0)), knee      # a gymnast pikes higher than someone on a rope
def smooth(t):
    s = [recorded(max(-1.0, min(1.0, t + d * 0.05))) for d in range(-4, 5)]     # the mapping has corners; average them away
    return sum(a for a, _ in s) / 9, sum(b for _, b in s) / 9
def at(name, t):
    a, b, c = KEYS[name]
    return b + (c - a) / 2 * t + (a + c - 2 * b) / 2 * t * t

class Pose:
    """Unreal hands back a changed copy of a pose, so keep the newest one here."""
    def __init__(self, raw): self.raw = raw
    def set(self, n, transform, space): self.raw = X.set_bone_pose(self.raw, transform, n, space)
def bone(p, n, space=W): return X.get_bone_pose(p.raw, n, space)
def loc(p, n): return bone(p, n).translation
def put(p, n, q=None, t=None):
    o = bone(p, n)
    p.set(n, unreal.Transform(location=t or o.translation, rotation=(q or o.rotation).rotator(), scale=o.scale3d), W)
def about_x(deg): return M.quat_make_from_euler(V(deg, 0, 0)) if hasattr(M, 'quat_make_from_euler') else unreal.Rotator(roll=deg, pitch=0, yaw=0).quaternion()
def turn(p, n, deg): put(p, n, M.multiply_quat_quat(about_x(SIGN * deg), bone(p, n).rotation))
def aim(p, n, child, want):
    now = loc(p, child) - loc(p, n)
    q = M.quat_find_between_vectors(now, want)
    put(p, n, M.multiply_quat_quat(q, bone(p, n).rotation))
def leg_dir(deg, side=0.0):
    a = math.radians(deg); return V(side, math.sin(a), -math.cos(a))

# Which way does +X turn? Measured, so the pose never depends on a sign convention.
SIGN = 1.0
SIGN = -1.0 if M.quat_rotate_vector(about_x(90), V(0, 0, 1)).y > 0 else 1.0

def reach(p, s, wrist, pole):
    """Two-bone arm: shoulder and elbow turned so the wrist lands on the target."""
    a, b, h = 'upperarm_' + s, 'lowerarm_' + s, 'hand_' + s
    S = loc(p, a); l1 = (loc(p, b) - S).length(); l2 = (loc(p, h) - loc(p, b)).length()
    d = wrist - S; dist = min(d.length(), (l1 + l2) * 0.985); d = d.normal()
    along = (l1 * l1 - l2 * l2 + dist * dist) / (2 * dist); out = math.sqrt(max(l1 * l1 - along * along, 0))
    side = (pole - d * pole.dot(d)).normal()
    aim(p, a, b, d * along + side * out)
    aim(p, b, h, (S + d * dist) - loc(p, b))
    return (loc(p, h) - wrist).length()

base = Pose(X.get_anim_pose_at_time(unreal.load_asset(BASE), 0.0, opt))
grip = Pose(X.get_anim_pose_at_time(unreal.load_asset(GRIP), 0.0, opt))
names = [str(n) for n in X.get_bone_names(base.raw)]
fingers = [n for n in names if n.split('_')[0] in ('thumb', 'index', 'middle', 'ring', 'pinky')]
worst = 0.0

def pose(t):
    global worst
    p = Pose(base.raw)
    torso = at('torso', t); hip, knee = smooth(t)
    aim(p, 'pelvis', 'spine_03', V(0, -math.sin(math.radians(torso)), math.cos(math.radians(torso))))
    for n in ('spine_02', 'spine_03', 'spine_04', 'spine_05'): turn(p, n, at('spine', t) / 4)
    for n in ('neck_01', 'neck_02'): turn(p, n, at('neck', t) / 2)
    for s, side, (h, k) in (('r', -0.12, RIGHT_LEG), ('l', 0.16, LEFT_LEG)):
        th = torso + hip + h; ca = th - max(knee + k, 4)
        aim(p, 'thigh_' + s, 'calf_' + s, leg_dir(th, side)); aim(p, 'calf_' + s, 'foot_' + s, leg_dir(ca, side * 0.3))
        aim(p, 'foot_' + s, 'ball_' + s, leg_dir(ca + 42, side))            # toes pointed
    spin = M.multiply_quat_quat(M.quat_make_from_euler(V(0, 0, TWIST)), M.quat_make_from_euler(V(0, ROLL, 0)))
    put(p, 'pelvis', M.multiply_quat_quat(spin, bone(p, 'pelvis').rotation))
    put(p, 'neck_01', M.multiply_quat_quat(M.quat_make_from_euler(V(0, 0, -TWIST * 0.7)), bone(p, 'neck_01').rotation))
    aim(p, 'clavicle_r', 'upperarm_r', V(-9, 3, 12)); aim(p, 'clavicle_l', 'upperarm_l', V(12, 4, 9))   # shoulders lifted by the hang
    fwd = V(0, 0.8, 0.6).normal(); up = V(0, -0.6, 0.8).normal()
    grips = {'r': V(0, ROPE_Y, GRIP_Z) - fwd * 8 + V(-3, 0, 0), 'l': V(0, ROPE_Y, GRIP_Z - HAND_GAP) - fwd * 8 + V(3, 0, 0)}
    # Hang the body from the upper hand: straight below it, almost at full stretch.
    S = loc(p, 'upperarm_r'); arm = (loc(p, 'lowerarm_r') - S).length() + (loc(p, 'hand_r') - loc(p, 'lowerarm_r')).length()
    gap = V(-9, -9, 0); drop = math.sqrt((arm * STRETCH) ** 2 - gap.length() ** 2)
    put(p, 'pelvis', t=loc(p, 'pelvis') + (grips['r'] + gap - V(0, 0, drop) - S))
    for s, pole in (('r', V(-0.5, 0.6, -0.3)), ('l', V(0.35, 0.5, -0.8))):
        worst = max(worst, reach(p, s, grips[s], pole))
        f0 = loc(p, 'middle_01_' + s) - loc(p, 'hand_' + s); k0 = loc(p, 'index_01_' + s) - loc(p, 'pinky_01_' + s)
        now = M.make_rot_from_xz(f0, k0).quaternion(); want = M.make_rot_from_xz(fwd, up).quaternion()
        put(p, 'hand_' + s, M.multiply_quat_quat(M.multiply_quat_quat(want, M.quat_inversed(now)), bone(p, 'hand_' + s).rotation))
    for n in fingers: p.set(n, bone(grip, n, L), L)
    return p

path = DST + '/' + NAME
if EAL.does_asset_exist(path): seq = unreal.load_asset(path)
else:
    f = unreal.AnimSequenceFactory(); f.set_editor_property('target_skeleton', unreal.load_asset('/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple').skeleton)
    seq = unreal.AssetToolsHelpers.get_asset_tools().create_asset(NAME, DST, unreal.AnimSequence, f)
tracks = {n: ([], [], []) for n in names}
for i in range(FRAMES + 1):
    p = pose(i / FRAMES * 2 - 1)
    for real in ('foot_l', 'foot_r', 'hand_l', 'hand_r'): p.set('ik_' + real, bone(p, real), W)   # the anim blueprint pulls his legs to these
    for n in names:
        b = bone(p, n, L); tracks[n][0].append(b.translation); tracks[n][1].append(b.rotation); tracks[n][2].append(b.scale3d)
for k in tracks.values():
    for c in k: c.extend([c[-1]] * TAIL)
c = seq.controller
c.open_bracket('Swing pose', False)
c.remove_all_bone_tracks(False)
c.set_frame_rate(unreal.FrameRate(FPS, 1), False)
c.set_number_of_frames(unreal.FrameNumber(FRAMES + TAIL), False)
ok = 0
for n in names:
    c.add_bone_curve(n, False); ok += bool(c.set_bone_track_keys(n, *tracks[n], False))
c.close_bracket(False)
EAL.save_asset(path, False)
json.dumps({'tracks': ok, 'of': len(names), 'seconds': round(seq.get_play_length(), 2), 'worst hand miss cm': round(worst, 2)})
