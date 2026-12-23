"""Read his ground run from two tracked shots and save one clean stride, facing +Y, as JSON.
The street shot is side-on at real speed. The horse shot is from the front in slow motion. Each is averaged with its own mirror image half a
stride later, then the two are blended. For this personal project only; remake it before publishing anything."""
import unreal, json, math
X, W = unreal.AnimPoseExtensions, unreal.AnimPoseSpaces.WORLD
M, V, opt = unreal.MathLibrary, unreal.Vector, unreal.AnimPoseEvaluationOptions()
SRC = '/Game/CaptureManager/Imports/{0}_1/AS_PERF_CD_{0}_1'
OUT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()) + 'ArtSource/Animation/FilmStudy/run_track.json'
#        name         last usable s, stride between s,  share of legs, share of arms and body
SHOTS = [('StreetRun', 0.80, (0.54, 0.66), 0.5, 0.3), ('HorseRun', 2.25, (1.90, 2.14), 0.5, 0.7)]
LIMBS = [(a + s, b + s) for s in ('_l', '_r') for a, b in (('upperarm', 'lowerarm'), ('lowerarm', 'hand'), ('thigh', 'calf'), ('calf', 'foot'), ('foot', 'ball'))]
LINES = [('thigh_r', 'thigh_l'), ('upperarm_r', 'upperarm_l')]      # hips and shoulders, right to left
SAMPLES, SEAM, KEEP = 48, 0.05, 6                                   # KEEP: how many wobbles a stride to keep; the rest is tracking noise
key = lambda a, b: a + '>' + b
KEYS = [key(*k) for k in LIMBS + LINES]
def swap(n): return n[:-1] + ('r' if n[-1] == 'l' else 'l')
def is_leg(k): return k.split('>')[0][:-2] in ('thigh', 'calf', 'foot') and k != 'thigh_r>thigh_l'

def stride(name, last, span):
    seq = unreal.load_asset(SRC.format(name)); rate = SAMPLES / span[0]; N = int(min(last, seq.get_play_length()) * rate); raw, yaw = [], []
    for i in range(N + 1):
        p = X.get_anim_pose_at_time(seq, i / rate, opt); g = lambda n: X.get_bone_pose(p, n, W).translation
        h = g('thigh_l') - g('thigh_r'); a = math.degrees(math.atan2(h.y, h.x))
        if yaw: a += 360 * round((yaw[-1] - a) / 360)
        yaw.append(a); raw.append({key(a_, b_): (g(b_) - g(a_)).normal() for a_, b_ in LIMBS + LINES})
    turn = M.quat_make_from_euler(V(0, 0, -(max(yaw) + min(yaw)) / 2)); f = [{k: M.quat_rotate_vector(turn, v) for k, v in r.items()} for r in raw]
    gap = lambda a, b: sum((f[a][k] - f[b][k]).length() for k in KEYS)
    err, S, C = min((gap(s, s + n), s, n) for n in range(int(span[0] * rate), int(span[1] * rate) + 1) for s in range(int(SEAM * n) + 1, N - n))
    def at(x):
        i = max(0, min(N - 1, int(x))); u = max(0.0, min(1.0, x - i)); return {k: f[i][k] * (1 - u) + f[i + 1][k] * u for k in KEYS}
    out = []
    for i in range(SAMPLES):
        t = i / SAMPLES; a = at(S + t * C)
        if t > 1 - SEAM:
            u = (t - 1 + SEAM) / SEAM; b = at(S + (t - 1) * C); a = {k: a[k] * (1 - u) + b[k] * u for k in KEYS}
        out.append(a)
    return out, round(C / rate, 3), round(math.degrees(err / len(KEYS)), 1)

def mirror(f):                                                      # left becomes right
    o = {}
    for k in KEYS:
        a, b = k.split('>')
        if (a, b) in LINES: v = f[k]; o[k] = V(v.x, -v.y, -v.z)
        else: v = f[key(swap(a), swap(b))]; o[k] = V(-v.x, v.y, v.z)
    return o
def reach(f): return f['thigh_r>calf_r'].y - f['thigh_l>calf_l'].y + 0.6 * (f['calf_r>foot_r'].y - f['calf_l>foot_l'].y)
def rolled(s, by): return [s[(i + by) % SAMPLES] for i in range(SAMPLES)]
def line_up(s, to):
    a = [reach(f) for f in to]; return max(range(SAMPLES), key=lambda by: sum(x * reach(s[(i + by) % SAMPLES]) for i, x in enumerate(a)))

info, both = {}, []
for name, last, span, legs, rest in SHOTS:
    s, secs, err = stride(name, last, span); top = max(range(SAMPLES), key=lambda i: reach(s[i])); s = rolled(s, top)
    m = [mirror(f) for f in s]; by = line_up(m, s); m = rolled(m, by); even = [{k: (a[k] + b[k]).normal() for k in KEYS} for a, b in zip(s, m)]
    if both: by2 = line_up(even, both[0][0]); even = rolled(even, by2)
    both.append((even, legs, rest))
    ang = lambda f, k: math.degrees(math.atan2(f[k].y, -f[k].z))
    info[name] = {'stride s': secs, 'loop mismatch deg': err, 'mirror half-stride (0.5 is perfect)': round(by / SAMPLES, 2), 'left-right difference deg': round(sum(math.degrees(math.acos(max(-1, min(1, a[k].dot(b[k]))))) for a, b in zip(s, m) for k in KEYS) / SAMPLES / len(KEYS), 1)}
mix = [{k: sum((e[i][k] * (l if is_leg(k) else r) for e, l, r in both), V(0, 0, 0)) for k in KEYS} for i in range(SAMPLES)]
def smooth(v):                                                      # keep the first few harmonics
    n = len(v); o = [sum(v) / n] * n
    for h in range(1, KEEP + 1):
        c = 2 / n * sum(x * math.cos(2 * math.pi * h * i / n) for i, x in enumerate(v)); s = 2 / n * sum(x * math.sin(2 * math.pi * h * i / n) for i, x in enumerate(v))
        o = [y + c * math.cos(2 * math.pi * h * i / n) + s * math.sin(2 * math.pi * h * i / n) for i, y in enumerate(o)]
    return o
xyz = {k: [smooth([getattr(f[k], c) for f in mix]) for c in 'xyz'] for k in KEYS}
out = [{k: [round(c, 4) for c in V(*(xyz[k][j][i] for j in range(3))).normal().to_tuple()] for k in KEYS} for i in range(SAMPLES)]
json.dump({'seconds': info['StreetRun']['stride s'], 'frames': out}, open(OUT, 'w'))
P = lambda k: [math.degrees(math.atan2(f[k][1], -f[k][2])) for f in out]
info['blend'] = {k: [round(min(P(k))), round(max(P(k)))] for k in ('thigh_r>calf_r', 'thigh_l>calf_l', 'upperarm_r>lowerarm_r', 'upperarm_l>lowerarm_l')}
info['knee bend'] = [round(f(math.degrees(math.acos(max(-1, min(1, sum(a * b for a, b in zip(q['thigh_r>calf_r'], q['calf_r>foot_r'])))))) for q in out)) for f in (min, max)]
info['twist hips, shoulders'] = [round(max(abs(math.degrees(math.atan2(f[key(*l)][1], f[key(*l)][0]))) for f in out)) for l in LINES]
json.dumps(info)
