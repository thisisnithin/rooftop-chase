"""Read one stride of the tracked leap and save it as a loop: bone rotations and limb directions, facing +Y, as JSON.
The tracked animation comes from Unreal's markerless capture. For this personal project only; remake it before publishing anything."""
import unreal, json, math
X, W = unreal.AnimPoseExtensions, unreal.AnimPoseSpaces.WORLD
M, V, opt = unreal.MathLibrary, unreal.Vector, unreal.AnimPoseEvaluationOptions()
SRC = '/Game/CaptureManager/Imports/LeapStudy_1/AS_PERF_CD_LeapStudy_1'
OUT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()) + 'ArtSource/Animation/FilmStudy/leap_track.json'
BONES = ['pelvis', 'spine_01', 'spine_02', 'spine_03', 'spine_04', 'spine_05', 'neck_01', 'neck_02', 'head'] + [b + s for s in ('_l', '_r') for b in ('clavicle', 'upperarm', 'lowerarm', 'hand', 'thigh', 'calf', 'foot', 'ball')]
LIMBS = [(a + s, b + s) for s in ('_l', '_r') for a, b in (('upperarm', 'lowerarm'), ('lowerarm', 'hand'), ('thigh', 'calf'), ('calf', 'foot'), ('foot', 'ball'))]
RATE, SAMPLES, SEAM = 60, 48, 0.13

seq = unreal.load_asset(SRC); LEN = seq.get_play_length(); N = int(LEN * RATE)
raw, yaw = [], []
for i in range(N + 1):
    p = X.get_anim_pose_at_time(seq, min(i / RATE, LEN), opt); g = lambda n: X.get_bone_pose(p, n, W)
    hip = g('thigh_l').translation - g('thigh_r').translation; a = math.degrees(math.atan2(hip.y, hip.x))     # 0 when he faces +Y
    if yaw:
        while a - yaw[-1] > 180: a -= 360
        while a - yaw[-1] < -180: a += 360
    yaw.append(a); raw.append(({b: g(b).rotation for b in BONES}, {'%s>%s' % l: (g(l[1]).translation - g(l[0]).translation).normal() for l in LIMBS}))
# Which way he travels: a straight line through the hip direction, so the real hip twist is kept.
mx, my = N / 2, sum(yaw) / len(yaw); slope = sum((i - mx) * (y - my) for i, y in enumerate(yaw)) / sum((i - mx) ** 2 for i in range(N + 1))
def fixed(i):
    q = M.quat_make_from_euler(V(0, 0, -(my + slope * (i - mx)))); r, d = raw[i]
    return {b: M.multiply_quat_quat(q, v) for b, v in r.items()}, {k: M.quat_rotate_vector(q, v) for k, v in d.items()}
frames = [fixed(i) for i in range(N + 1)]
def gap(a, b): return sum((frames[a][1][k] - frames[b][1][k]).length() for k in frames[a][1])
reach = lambda i: frames[i][1]['thigh_r>calf_r'].y - frames[i][1]['thigh_l>calf_l'].y + 0.6 * (frames[i][1]['calf_r>foot_r'].y - frames[i][1]['calf_l>foot_l'].y)
best = min((gap(s, s + n) , s, n) for n in range(int(3.3 * RATE), int(4.0 * RATE)) for s in range(int(SEAM * n) + 1, N - n))
_, S, C = best
def at(x):
    i = max(0, min(N - 1, int(x))); u = max(0.0, min(1.0, x - i)); a, b = frames[i], frames[i + 1]
    return {k: M.quat_slerp(a[0][k], b[0][k], u) for k in a[0]}, {k: (a[1][k] * (1 - u) + b[1][k] * u).normal() for k in a[1]}
def loop(t):
    a = at(S + t * C)
    if t <= 1 - SEAM: return a
    u = (t - 1 + SEAM) / SEAM; u = u * u * (3 - 2 * u); b = at(S + (t - 1) * C)
    return {k: M.quat_slerp(a[0][k], b[0][k], u) for k in a[0]}, {k: (a[1][k] * (1 - u) + b[1][k] * u).normal() for k in a[1]}
fine = [loop(i / 240) for i in range(240)]
score = [f[1]['thigh_r>calf_r'].y - f[1]['thigh_l>calf_l'].y + 0.6 * (f[1]['calf_r>foot_r'].y - f[1]['calf_l>foot_l'].y) for f in fine]
first = score.index(max(score))                                    # the clip opens with the right leg reaching
out = []
for i in range(SAMPLES):
    r, d = fine[(first + i * 240 // SAMPLES) % 240]
    out.append({'rot': {b: [round(v, 5) for v in (q.x, q.y, q.z, q.w)] for b, q in r.items()}, 'dir': {k: [round(c, 4) for c in v.to_tuple()] for k, v in d.items()}})
json.dump(out, open(OUT, 'w'))
json.dumps({'loop starts s': round(S / RATE, 2), 'loop s in the film': round(C / RATE, 2), 'seam mismatch per limb deg': round(math.degrees(best[0] / len(LIMBS)), 1), 'hip yaw drift deg/s': round(slope * RATE, 1), 'hip twist deg': [round(min(y - my - slope * (i - mx) for i, y in enumerate(yaw))), round(max(y - my - slope * (i - mx) for i, y in enumerate(yaw)))]})
