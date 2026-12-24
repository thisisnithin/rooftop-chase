"""The hero's own parts, used by people_models.py for the name Hero:  blender -b --factory-startup -P Tools/people_models.py -- Hero [picture.png]
Several scans are moved onto the exact skeleton that his animations use and mixed there, so he has a strong body and a face that belongs to nobody. Then he gets a tee, boots, a moulded mask and a long coat.
Everything is in cm in Blender's space: he faces -Y. Writes Saved/Chase/People/Hero/hero.json and hero.bin for make_hero.py: every point with its bones, and the loose half of the coat as a grid."""
import bpy, bmesh, os, json, math, numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); DIR = os.path.join(ROOT, 'Saved', 'Chase', 'People'); OUT = os.path.join(DIR, 'Hero'); os.makedirs(OUT, exist_ok=True)
FACE, BODY = dict(Mateo=.78, Trey=.12, Omari=.10), dict(Mateo=.5, Trey=.1, Omari=.4)       # how much of each scan; the two add up to 1
WAIST, HEM, TOP = 104.0, 31.0, 107.0                    # cm: where the coat is sewn, where it ends, where the loose half starts under the belt
L_ELBOW = .50                                           # where the elbow is, as a share of the arm
COLUMNS, SPACE = 97, 2.4                                # points round the loose half, cm between its rows
BONES = json.load(open(os.path.join(DIR, 'skeletons.json'))); MAN = BONES['manny']; NAMES = sorted(MAN); INDEX = {b: i for i, b in enumerate(NAMES)}
CHILD = dict(pelvis='spine_01', spine_01='spine_02', spine_02='spine_03', spine_03='spine_04', spine_04='spine_05', spine_05='neck_01', neck_01='neck_02', neck_02='head')
for s in 'lr':
    CHILD.update({k + s: v + s for k, v in (('clavicle_', 'upperarm_'), ('upperarm_', 'lowerarm_'), ('lowerarm_', 'hand_'), ('hand_', 'middle_01_'), ('thigh_', 'calf_'), ('calf_', 'foot_'), ('foot_', 'ball_'))})
    for f in ('thumb', 'index', 'middle', 'ring', 'pinky'): CHILD.update({'%s_0%d_%s' % (f, j, s): '%s_0%d_%s' % (f, j + 1, s) for j in (1, 2)}); f != 'thumb' and CHILD.update({'%s_metacarpal_%s' % (f, s): '%s_01_%s' % (f, s)})
def turn(q): x, y, z, w = q; return np.array(((1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)), (2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)), (2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y))))
def raw(path):
    was = set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=path); new = [o for o in bpy.data.objects if o not in was]; o = max((o for o in new if o.type == 'MESH'), key=lambda o: len(o.data.vertices)); me = o.data; names = {g.index: g.name for g in o.vertex_groups}
    v = np.empty(len(me.vertices) * 3, 'f'); me.vertices.foreach_get('co', v); f = np.array([p.vertices[:] for p in me.polygons]); uv = np.empty(len(me.loops) * 2, 'f'); me.uv_layers[0].data.foreach_get('uv', uv); slot = np.array([p.material_index for p in me.polygons]); w = [[(names[g.group], g.weight) for g in x.groups] for x in me.vertices]; mats = [m.name for m in me.materials]
    for q in new: bpy.data.objects.remove(q)
    return v.reshape(-1, 3), f, uv.reshape(-1, 3, 2), slot, w, mats
def pose(v, weights, who):
    """Moves a scan's points from its own bones to his. Lengths follow his bones, thickness stays the scan's."""
    B = BONES[who]; v = v * (1, -1, 1); W = np.zeros((len(v), len(NAMES)))
    def his(b):
        while b not in MAN and b in B and B[b][7] != 'None': b = B[b][7]
        return b if b in MAN else 'head'                    # the small bones of the face
    for i, g in enumerate(weights):
        for b, k in g: W[i, INDEX[his(b)]] += k
    W /= np.maximum(W.sum(1, keepdims=True), 1e-9); out = np.zeros_like(v)
    for b in NAMES:
        k = W[:, INDEX[b]]
        if not k.any() or b not in B: continue
        c = CHILD.get(b); p = b.split('_twist')[0]; c = c or CHILD.get(p + b[-2:]) if '_twist' in b else c; src = p + b[-2:] if '_twist' in b else b
        far = lambda S: math.dist(S[src][:3], S[c][:3]) if c in S and src in S else 0
        long = far(MAN) / far(B) if far(B) > .5 else 1.0
        A = turn(MAN[b][3:7]) @ np.diag((np.clip(long, .8, 1.25), 1, 1)) @ turn(B[b][3:7]).T; m = k > 0; out[m] += ((v[m] - B[b][:3]) @ A.T + MAN[b][:3]) * k[m, None]
    return out * (1, -1, 1), W
class Scan: weights = {}
def save(name, px, w, h=None):
    i = bpy.data.images.new(name, w, h or w, alpha=False); i.colorspace_settings.name = 'Non-Color'; i.pixels.foreach_set(np.asarray(px, 'f').ravel()); i.filepath_raw = os.path.join(OUT, name + '.png'); i.file_format = 'PNG'; i.save(); bpy.data.images.remove(i)
def build(v, W):
    """His build: a wide upper back and chest over a narrow waist, square shoulders, a strong neck and arms. Moves points by where they are, so the body and the head's own piece of chest stay together."""
    v = v.copy(); bump = lambda z, a, b, c, d: smooth(a, b, z) * smooth(d, c, z); share = lambda *k: W[:, [i for i, n in enumerate(NAMES) if n.startswith(k)]].sum(1); arm = share('upperarm', 'lowerarm', 'hand', 'thumb', 'index', 'middle', 'ring', 'pinky'); z = v[:, 2]; mid = MAN['spine_03'][1] * -1
    trunk = 1 - np.clip(arm * 1.4, 0, 1); wide = .13 * bump(z, 116, 130, 141, 150) - .10 * bump(z, 96, 107, 112, 122); deep = .10 * bump(z, 122, 132, 139, 149) - .07 * bump(z, 98, 107, 113, 121); v[:, 0] *= 1 + wide * trunk; v[:, 1] = mid + (v[:, 1] - mid) * (1 + deep * trunk)
    trap = bump(z, 143, 147, 152, 158) * np.exp(-((abs(v[:, 0]) - 8.5) / 4.5) ** 2) * trunk; v[:, 2] += 1.5 * trap
    neck = bump(z, 145, 150, 158, 165) * (abs(v[:, 0]) < 11) * trunk; c = -MAN['neck_01'][1]; v[:, 0] *= 1 + .07 * neck; v[:, 1] = c + (v[:, 1] - c) * (1 + .05 * neck)
    for s in 'lr':
        up, low, hand = (np.array(MAN[b + s][:3]) * (1, -1, 1) for b in ('upperarm_', 'lowerarm_', 'hand_'))
        for a, b, m, swell in ((up, low, share('upperarm_' ) * (np.sign(v[:, 0]) == np.sign(up[0])), lambda t: .19 * np.exp(-((t - .16) / .24) ** 2) + .15 * np.exp(-((t - .58) / .22) ** 2)), (low, hand, share('lowerarm_') * (np.sign(v[:, 0]) == np.sign(up[0])), lambda t: .13 * np.exp(-((t - .22) / .26) ** 2))):
            d = b - a; t = ((v - a) @ d) / (d @ d); on = a + np.clip(t, -.1, 1.1)[:, None] * d; v += (v - on) * (swell(t) * np.clip(m, 0, 1))[:, None]
    return v
def lean(v):
    """The mix came out with very full lips: thinner, set further back, with more room under the nose, and a slightly leaner jaw. The mouth closes at z 161.4."""
    v = v.copy(); front = smooth(-8.5, -10.5, v[:, 1]); mouth = front * smooth(4.2, 2.6, abs(v[:, 0])); dz = v[:, 2] - 161.4
    v[:, 2] += np.interp(dz, (-4.2, -1.9, 0, 1.75, 2.55), (0, .66, 0, -.62, 0)) * mouth; v[:, 1] += .34 * np.exp(-(dz / 1.7) ** 2) * mouth
    v[:, 0] *= 1 - .045 * smooth(151, 156, v[:, 2]) * smooth(166, 161, v[:, 2]) * smooth(3, 6, abs(v[:, 0])); return v
def scan(part):
    """The mixed body or head, with the same answer as load() in people_models.py."""
    got = {n: raw(os.path.join(DIR, n, part + '.fbx')) for n in FACE}; posed = {n: pose(g[0], g[4], n) for n, g in got.items()}; first = got['Omari']; mean = sum(p[0] for p in posed.values()) / len(posed)
    up = np.clip((mean[:, 2] - (MAN['neck_01'][2] - 6)) / 14, 0, 1)[:, None]; up = up * up * (3 - 2 * up); v = sum(posed[n][0] * (FACE[n] * up + BODY[n] * (1 - up)) for n in FACE); W = sum(posed[n][1] * (FACE[n] * up + BODY[n] * (1 - up)) for n in FACE); W[W < .01] = 0; W /= W.sum(1, keepdims=True); v = build(v, W); v = lean(v) if part == 'head' else v
    Scan.weights[part] = (v, W); print('HERO', part, len(v), 'tall %.1f low %.1f' % (v[:, 2].max(), v[:, 2].min()))
    if part == 'body':
        for pic in ('Face_BC', 'Face_N', 'Body_BC', 'Body_N'):
            px = 0
            for n in FACE: i = bpy.data.images.load(os.path.join(DIR, n, pic + '.png')); i.colorspace_settings.name = 'Non-Color'; a = np.empty(i.size[0] * i.size[1] * 4, 'f'); i.pixels.foreach_get(a); px = px + a * FACE[n]; size = i.size[0]
            q = px.reshape(size, size, 4)
            if pic == 'Face_BC': neck = np.median(q[int(size * .06):int(size * .16), int(size * .35):int(size * .65), :3].reshape(-1, 3), 0)
            if pic == 'Body_BC': skin_ = q[..., :3].reshape(-1, 3)[::37]; skin_ = np.median(skin_[(skin_.min(1) > .15)], 0); q[..., :3] = np.clip(q[..., :3] * (neck / skin_), 0, 1); print('TONE neck', neck, 'body', skin_)
            save(pic, px, size)
    names = np.array(NAMES); return v.astype('f'), first[1], first[2], first[3], names[W.argmax(1)], first[5]
def finer(P, T):
    """Every triangle becomes four."""
    e, back = np.unique(np.sort(np.concatenate([T[:, (0, 1)], T[:, (1, 2)], T[:, (2, 0)]]), 1), axis=0, return_inverse=True); back = back.reshape(3, -1) + len(P); a, b, c = back; return np.concatenate([P, P[e].mean(1)]), np.concatenate([np.stack(q, 1) for q in ((T[:, 0], a, c), (T[:, 1], b, a), (T[:, 2], c, b), (a, b, c))])
smooth = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
def ribbon(rows, closed=False):
    n = len(rows[0]); P = np.concatenate(rows); T = [t for i in range(len(rows) - 1) for j in range(n if closed else n - 1) for t in ((i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n), (i * n + j, (i + 1) * n + (j + 1) % n, (i + 1) * n + j))]; return P, np.array(T)
gap = lambda z: np.interp(z, (WAIST - 6, WAIST + 6, WAIST + 26, WAIST + 40), (6.0, 6.5, 8.2, 7.0))      # half the open front, cm
def outward(P, T, centre):
    n = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]); m = P[T].mean(1) - centre; return T if (n * m).sum(1).mean() > 0 else T[:, ::-1]
def bake(o, REST, T, K):
    """Draws every panel seam and stitch of the coat into two pictures: how it stands out (a normal map), and masks for thread, wear and hollows. Each point of the picture knows where it lies on the coat as it was cut."""
    N = 4096; me = o.data; U = np.empty(len(me.loops) * 2, 'f'); me.uv_layers[0].data.foreach_get('uv', U); U = U.reshape(-1, 3, 2) * N; Q = REST[T]; pos = np.full((N, N, 3), np.nan, 'f'); lo, hi = np.floor(U.min(1) - 2).astype(int), np.ceil(U.max(1) + 2).astype(int)
    for u, q, (x0, y0), (x1, y1) in zip(U, Q, lo, hi):
        x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, N), min(y1, N); gx, gy = np.meshgrid(np.arange(x0, x1) + .5, np.arange(y0, y1) + .5); d = (u[1, 1] - u[2, 1]) * (u[0, 0] - u[2, 0]) + (u[2, 0] - u[1, 0]) * (u[0, 1] - u[2, 1])
        if abs(d) < 1e-9: continue
        a = ((u[1, 1] - u[2, 1]) * (gx - u[2, 0]) + (u[2, 0] - u[1, 0]) * (gy - u[2, 1])) / d; b = ((u[2, 1] - u[0, 1]) * (gx - u[2, 0]) + (u[0, 0] - u[2, 0]) * (gy - u[2, 1])) / d; c = 1 - a - b; e = 3 / max(1, math.sqrt(abs(d))); core = (a >= -1e-3) & (b >= -1e-3) & (c >= -1e-3); block = pos[y0:y1, x0:x1]; m = core | ((a > -e) & (b > -e) & (c > -e) & np.isnan(block[..., 0])); block[m] = (a[m, None] * q[0] + b[m, None] * q[1] + c[m, None] * q[2])
    cm = float(np.median(np.linalg.norm(Q[:, 1] - Q[:, 0], axis=1) / np.maximum(np.linalg.norm(U[:, 1] - U[:, 0], axis=1), 1e-6))); ok = ~np.isnan(pos[..., 0]); p = pos[ok].astype('f'); x, y, z = p.T; cy = K['cy']; best = np.full(len(p), 9., 'f'); run = np.zeros(len(p), 'f'); hem = np.full(len(p), 9., 'f')
    def seam(d, s, m, edge=False):
        nonlocal best, run, hem; d = np.where(m, d, 9.); k = abs(d) < abs(best); best = np.where(k, d, best); run = np.where(k, s, run)
        if edge: hem = np.minimum(hem, abs(d))
    arm = np.zeros(len(p), bool)
    for s in 'lr':
        o_ = p - K['shoulder'][s]; t = o_ @ K['D'][s]; e1 = np.cross(K['D'][s], (0, 1., 0)); e1 /= np.linalg.norm(e1); e2 = np.cross(K['D'][s], e1); q1, q2 = o_ @ e1, o_ @ e2; rad = np.hypot(q1, q2); ph = np.arctan2(q2, q1); mine = x * K['side'][s] > 14; a = mine & (t > 1); arm |= a
        seam(t - 1 - .012 * q1 * abs(q1), ph * 9, mine & (abs(t - 1) < 5)); seam((K['L'][s] * K['reach'] - t), ph * 6, a, True); seam(K['L'][s] * K['reach'] - 10.5 - t, ph * 6, a)
        for f in (1.9, -1.2): seam(rad * ((ph - f + math.pi) % (2 * math.pi) - math.pi), t, a & (t > 1.8))
        k = a & (abs(t - L_ELBOW * K['L'][s]) < 6) & (abs((ph - .35 + math.pi) % (2 * math.pi) - math.pi) < .8); seam(((t - L_ELBOW * K['L'][s] + 1.4) % 2.8) - 1.4, ph * 9, k)
    tor = ~arm; ang = np.arctan2(x, -(y - cy)); r_ = np.hypot(x, y - cy); back, front = tor & (y > cy), tor & (y < cy); seam(x, z, back); yoke = K['collar'] - 17 + .010 * x * x; seam(z - yoke, x, back); seam(z - (K['collar'] - 14 + .03 * (abs(x) - 7) ** 1.0), x, front & (abs(x) > K['gap'](z) + 5.5))
    for sg in (1, -1): seam(r_ * (ang - sg * 1.72), z, tor & (z < K['collar'] - 14)); seam((x * sg) - (K['gap'](z) + 5.5 + .02 * (z - WAIST)), z, front & (x * sg > 0)); seam(x * sg - 10.5 - .0012 * (z - WAIST) ** 2, z, back & (z < yoke) & (x * sg > 0))
    seam(abs(x) - K['gap'](z), z, front, True)
    n1 = cloth_noise(np.stack([run * .9, best * .6 + 40], 1)); d = abs(best); fold = -.085 * np.exp(-(d / .09) ** 2) + .045 * np.exp(-((d - .30) / .26) ** 2) * (best > 0) + .050 * (n1 - .5) * np.exp(-d / .9); line = np.exp(-((best - .55) / .055) ** 2) + np.exp(-((hem - .55) / .055) ** 2); dash = np.clip((np.abs((run / .42) % 1 - .5) < .36) * 1., 0, 1); line2 = np.where(hem < 3, line, np.exp(-((best - .55) / .055) ** 2)); thread = np.clip(line2, 0, 1) * dash; high = fold + .035 * thread - .03 * np.clip(line2, 0, 1) * (1 - dash)
    pl = p.copy(); w1 = cloth_noise(np.stack([(x + y) * .35, z * .22], 1)) - .5; w2 = cloth_noise(np.stack([(x - y) * .9 + 9, z * 1.1], 1)) - .5; high = high + .10 * w1 + .030 * w2; H = np.zeros((N, N), 'f'); H[ok] = high; M_ = ok.astype('f')
    gx, gy = (np.roll(H, -1, 1) - np.roll(H, 1, 1)) / (2 * cm), (np.roll(H, -1, 0) - np.roll(H, 1, 0)) / (2 * cm); inner = ok & np.roll(ok, 1, 0) & np.roll(ok, -1, 0) & np.roll(ok, 1, 1) & np.roll(ok, -1, 1); gx[~inner] = 0; gy[~inner] = 0; nrm = np.stack([-gx, gy, np.ones_like(gx)], 2); nrm /= np.linalg.norm(nrm, axis=2, keepdims=True); px = np.ones((N, N, 4), 'f'); px[..., :3] = nrm * .5 + .5; save('Coat_N', px, N)
    px[...] = (0, .5, 1, 1); wear = np.clip(.35 * np.exp(-((d - .3) / .25) ** 2) + .6 * np.exp(-(hem / .25) ** 2) + .5 * (cloth_noise(np.stack([(x + y) * .12 + 3, z * .1], 1)) - .3), 0, 1); px[ok, 0] = thread; px[ok, 1] = wear; px[ok, 2] = 1 - .75 * np.exp(-(d / .10) ** 2); save('Coat_M', px, N); print('BAKED', 'cm per point %.3f' % cm, 'filled %.2f' % ok.mean())
def arrays(o): me = o.data; me.calc_loop_triangles(); P = np.empty(len(me.vertices) * 3, 'f'); me.vertices.foreach_get('co', P); return P.reshape(-1, 3).astype('f8'), np.array([t.vertices[:] for t in me.loop_triangles])
def even(o, size, soft):
    """The same shape made of small even squares, joined into one skin and smoothed."""
    m = o.modifiers.new('even', 'REMESH'); m.mode = 'VOXEL'; m.voxel_size = size; m = o.modifiers.new('soft', 'SMOOTH'); m.factor = .5; m.iterations = soft; me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); o.modifiers.clear(); o.data = me; return o
def cloth_noise(p):
    i = np.floor(p); f = p - i; f = f * f * (3 - 2 * f); h = lambda a, b: np.modf(np.sin(a * 127.1 + b * 311.7) * 43758.5453)[0] % 1.0; a, b = i[..., 0], i[..., 1]; return (h(a, b) * (1 - f[..., 0]) + h(a + 1, b) * f[..., 0]) * (1 - f[..., 1]) + (h(a, b + 1) * (1 - f[..., 0]) + h(a + 1, b + 1) * f[..., 0]) * f[..., 1]
def dress(G):
    """Adds what only he wears. G is everything people_models.py knows so far. The target: a long open leather coat with a stand-up collar, cut loose, over dark trousers and laced boots."""
    V, F, along, onarm, torso, collar, out, finish, drop, obj, normals, relax, edge_of = (G[k] for k in 'V F along onarm torso collar out finish drop obj normals relax edge_of'.split()); wrist, shoulder = G['wrist'], G['shoulder']; deps = bpy.context.evaluated_depsgraph_get
    def strip(name, rows, mat, thick, closed=False):
        """A sewn band. Its picture coordinates are cm along it and cm to its nearest edge, which the material turns into stitches."""
        P, T = ribbon(rows, closed); n = len(rows[0]); R = np.array(rows); a = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(R[len(R) // 2], axis=0), axis=1))]); c = np.concatenate([np.zeros((1, n)), np.cumsum(np.linalg.norm(np.diff(R, axis=0), axis=2), axis=0)]); c = np.minimum(c, c[-1:] - c); U = np.stack([np.tile(a, len(R)), c.ravel()], 1) / 100
        T = outward(P, T, P.mean(0)) if closed else T; o = obj(name, P, T, mat); l = o.data.uv_layers.new(name='UV0'); l.data.foreach_set('uv', U[T.ravel()].astype('f').ravel()); m = o.modifiers.new('t', 'SOLIDIFY'); m.thickness = thick; m.offset = -1; me = bpy.data.meshes.new_from_object(o.evaluated_get(deps())); o.modifiers.clear(); o.data = me; out.append(o); return o
    # --- boots: foot and shaft are one skin, then laced ---
    legs = V[G['leg']]; me = out[0].data; P = np.empty(len(me.vertices) * 3, 'f'); me.vertices.foreach_get('co', P); P = P.reshape(-1, 3)
    for s in (1, -1):      # trousers hang over the boots and break on them
        m = (np.sign(P[:, 0]) == s) & (P[:, 2] < 34); g = legs[np.sign(legs[:, 0]) == s]; q = P[m]
        for i, p in enumerate(q):
            b = g[abs(g[:, 2] - max(p[2], 11)) < 1.4]; c = (b[:, :2].min(0) + b[:, :2].max(0)) / 2; d = p[:2] - c; l = np.linalg.norm(d); far = np.max((b[:, :2] - c) @ (d / l)); a_ = math.atan2(d[0], -d[1]); t = smooth(34, 24, p[2]); fold = (.40 * (p[2] > 7)) * math.sin(p[2] * .8 + 1.1 * math.sin(a_ * 2 + s)) * smooth(30, 14, p[2]); q[i, :2] = c + d / l * (max(l, (max(far, 4.3) + 2.0) * t + l * (1 - t)) + fold)
        P[m] = q
    me.vertices.foreach_set('co', P.ravel()); shoes = [o for o in out if o.name.startswith('Shoe') and o.data.materials[0].name == 'Shoe']
    for foot in shoes:
        s = np.sign(np.mean([v.co.x for v in foot.data.vertices])); g = legs[np.sign(legs[:, 0]) == s]; ta = np.linspace(0, 2 * math.pi, 40, endpoint=False); rows = []; hs = np.linspace(3.5, 29, 28)
        for h in hs:
            b = g[abs(g[:, 2] - max(h, 10.0)) < 1.6]; c = (b[:, :2].min(0) + b[:, :2].max(0)) / 2; d = b[:, :2] - c; a = np.arctan2(d[:, 1], d[:, 0]); rr = np.hypot(d[:, 0], d[:, 1]); o_ = np.argsort(a); rr = np.interp(ta, a[o_], rr[o_], period=2 * math.pi); rr = (np.roll(rr, 2) + np.roll(rr, -2) + rr * 2) / 4 + .75 + .25 * smooth(18, 28, h); rr = np.maximum(rr, 4.3); rows.append(np.stack([c[0] + np.cos(ta) * rr, c[1] + np.sin(ta) * rr, np.full(40, h)], 1))
        P, T = ribbon(rows, True); n = len(P); P = np.concatenate([P, [rows[0].mean(0)], [rows[-1].mean(0)]]); T = np.concatenate([outward(P, T, P.mean(0)), [(n, (j + 1) % 40, j) for j in range(40)], [(n + 1, n - 40 + j, n - 40 + (j + 1) % 40) for j in range(40)]]); fp, ft_ = arrays(foot); fp[:, 0] = (fp[:, 0] - fp[:, 0].mean()) * .94 + fp[:, 0].mean()
        boot = even(obj('Boot', np.concatenate([P, fp]), np.concatenate([T, ft_ + len(P)]), 'Shoe'), .42, 9); BP, BT = arrays(boot); toe, heel = BP[:, 1].min(), BP[:, 1].max(); n = normals(BP, BT); front = smooth(.1, -.5, n[:, 1]); bend = BP[:, 2] * .8 + BP[:, 1] * .55
        fold = .16 * np.sin(bend * 2.3 + .4 * np.sin(BP[:, 0] * 1.3)) * smooth(17, 13, BP[:, 2]) * smooth(6.5, 9.5, BP[:, 2]) + .10 * np.sin(BP[:, 1] * 3.1 + .5 * np.sin(BP[:, 0] * 1.7)) * smooth(toe + 6, toe + 8, BP[:, 1]) * smooth(toe + 13, toe + 10, BP[:, 1]) * smooth(4, 6, BP[:, 2])      # creases where an ankle and a foot bend
        cap = -.13 * np.exp(-((BP[:, 1] - toe - 7.2 - .06 * (BP[:, 0] - BP[:, 0].mean()) ** 2) / .16) ** 2) - .10 * np.exp(-((BP[:, 1] - heel + 5.5 + .1 * BP[:, 2]) / .16) ** 2) * (BP[:, 2] < 14); BP = BP + n * (fold + cap)[:, None]; keep = BP[BT][:, :, 2].max(1) < 27.6; u, T = np.unique(BT[keep], return_inverse=True); bpy.data.objects.remove(boot); BP = BP[u]; T = T.reshape(-1, 3); out.append(finish('Boot', BP, T, 'Shoe', .28)); out.remove(foot); bpy.data.objects.remove(foot)
        tree = BVHTree.FromPolygons([tuple(p) for p in BP], T.tolist()); mid = lambda h: np.array([*[rows[int(np.argmin(abs(hs - h)))][:, k].mean() for k in (0, 1)], h])
        def at(h, a, off): c = mid(h); d = Vector((math.sin(a), -math.cos(a), .35 if h < 13 else 0)).normalized(); q = tree.ray_cast(Vector(c) + d * 25, -d)[0]; q = q or Vector(c) + d * 6; return np.array(q) + np.array(d) * off
        def cord(name, path, rad, mat, k=8):
            path = np.array(path); t = np.gradient(path, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True); a = np.cross(t, (0, 0, 1.)); a /= np.maximum(np.linalg.norm(a, axis=1, keepdims=True), 1e-6); b = np.cross(t, a); R = [path + rad * (math.cos(q) * a + math.sin(q) * b) for q in np.linspace(0, 2 * math.pi, k, endpoint=False)]; P, T = ribbon(list(np.transpose(np.array(R), (1, 0, 2))), True); out.append(obj(name, P, outward(P, T, np.repeat(path, 1, 0).mean(0)) if False else T, mat))
        hh = np.linspace(9.5, 25.6, 9)
        for i, h in enumerate(hh):
            for k in (1, -1):
                e = at(h, .36 * k, .05); ring = [e + (at(h, .36 * k, 1) - e) * 0 + .24 * np.array((math.cos(q) * math.cos(.36), math.cos(q) * math.sin(.36) * k, math.sin(q))) for q in np.linspace(0, 2 * math.pi, 13)]; cord('Eyelet', ring, .07, 'Metal', 6)
                if i + 1 < len(hh): cord('Lace', [at(h + (hh[i + 1] - h) * t, .36 * k * (1 - 2 * t), .16 + .12 * math.sin(math.pi * t) + (.10 if k > 0 else 0) * math.sin(math.pi * t)) for t in np.linspace(0, 1, 9)], .15, 'Lace')
        for k in (1, -1): cord('Bow', [at(25.6, .10 * k, .3) + np.array((k * 2.6 * math.sin(t * math.pi) * 1.0, -.9 * math.sin(t * math.pi), 1.0 * math.sin(2 * math.pi * t) - 1.6 * t)) for t in np.linspace(0, 1, 16)], .13, 'Lace')
        rows2 = [np.array([at(27.2, a, off) * (1, 1, 0) + (0, 0, z) for a in np.linspace(0, 2 * math.pi, 41)[:-1]]) for off, z in ((-.25, 26.4), (.12, 26.5), (.2, 27.3), (.0, 27.9), (-.3, 27.7))]; strip('Welt', rows2, 'Trim', .05, True)
    # --- upper half of the coat: a loose shell round the body, made of small even squares, cut clean and left to hang ---
    skin = np.unique(F); base = relax(V, F, 8); n = normals(base, F); arm_t = np.clip(along, 0, 1); band = V[(torso | G['leg']) & ~onarm & (abs(V[:, 2] - WAIST) < 3)]; cy = (band[:, 1].max() + band[:, 1].min()) / 2; blow = np.where(onarm, 1.95 - .75 * arm_t, 1.25 - .45 * smooth(124, 112, base[:, 2])); P = base + n * blow[:, None]
    top_ = max(shoulder[s][2] for s in 'lr'); line = np.interp(abs(P[:, 0]), (8, 13, 21, 24.5, 28), (collar + .6, top_ + 3.7, top_ + 1.7, top_ - .4, top_ - 9)); lift = np.clip(line - P[:, 2], 0, 4.5) * smooth(.15, .75, n[:, 2]) * smooth(9, 13, abs(P[:, 0])) * (P[:, 2] > top_ - 9); P[:, 2] += lift; P[:, 0] += np.sign(P[:, 0]) * .5 * smooth(16, 21, abs(P[:, 0])) * smooth(top_ - 13, top_ - 3, P[:, 2]); print('PAD top %.1f lift %.1f width %.1f' % (top_, lift.max(), np.ptp(P[(P[:, 2] > top_ - 8), 0])))
    side = {s: 1 if shoulder[s][0] > 0 else -1 for s in 'lr'}; L = {s: float(np.linalg.norm(wrist[s] - shoulder[s])) for s in 'lr'}; D = {s: (wrist[s] - shoulder[s]) / L[s] for s in 'lr'}; reach = .97; o = obj('Shell', P, F); b = bmesh.new(); b.from_mesh(o.data); bmesh.ops.remove_doubles(b, verts=b.verts, dist=.01); bmesh.ops.holes_fill(b, edges=[e for e in b.edges if e.is_boundary], sides=0); bmesh.ops.triangulate(b, faces=b.faces); print('SHELL open edges left', sum(e.is_boundary for e in b.edges)); b.to_mesh(o.data); b.free(); o = even(o, 1.0, 14); print('SHELL', len(o.data.vertices)); b = bmesh.new(); b.from_mesh(o.data)
    def slice_(test, co, no): g = [f for f in b.faces if test(f.calc_center_median())]; g = list({e for f in g for e in f.edges} | {v for f in g for v in f.verts}) + g; bmesh.ops.bisect_plane(b, geom=g, dist=1e-4, plane_co=co, plane_no=no, clear_outer=False)
    for s in 'lr': c = shoulder[s] + D[s] * L[s] * reach; t = lambda q, s=s: q.x * side[s] > 22 and (np.array(q) - shoulder[s]) @ D[s] > L[s] * .75; slice_(t, c, D[s]); bmesh.ops.delete(b, geom=[f for f in b.faces if t(f.calc_center_median()) and (np.array(f.calc_center_median()) - c) @ D[s] > 0], context='FACES')
    chest = lambda q: abs(q.x) < 26 or q.z > WAIST + 12; slice_(lambda q: abs(q.z - WAIST) < 4, (0, 0, WAIST - 1.5), (0, 0, 1)); bmesh.ops.delete(b, geom=[f for f in b.faces if f.calc_center_median().z < WAIST - 1.5], context='FACES')
    nn = Vector((0, -.36, 1)).normalized(); nc = Vector((0, cy, collar + 1.2)); slice_(lambda q: abs(q.x) < 15 and q.z > collar - 10, nc, nn); bmesh.ops.delete(b, geom=[f for f in b.faces if (f.calc_center_median() - nc).dot(nn) > 0 and abs(f.calc_center_median().x) < 15], context='FACES')
    ZIP = collar - 27; g0 = 3.0; gap2 = lambda z: np.interp(z, (ZIP, ZIP + 6, collar - 6, collar + 6), (.35, 1.9, 7.2, 8.4))
    bmesh.ops.subdivide_edges(b, edges=[e for e in b.edges for m_ in ((e.verts[0].co + e.verts[1].co) / 2,) if m_.y < cy and abs(abs(m_.x) - gap2(m_.z)) < 1.6], cuts=1, use_grid_fill=True); bmesh.ops.triangulate(b, faces=b.faces)
    for v in b.verts:      # the cut runs through points, so its edge is clean
        g_ = float(gap2(v.co.z))
        if v.co.y < cy and abs(abs(v.co.x) - g_) < .34: v.co.x = math.copysign(g_, v.co.x if v.co.x else 1)
    bmesh.ops.delete(b, geom=[f for f in b.faces if (lambda q: q.y < cy and abs(q.x) < gap2(q.z) - .02)(f.calc_center_median())], context='FACES'); bmesh.ops.delete(b, geom=[v for v in b.verts if not v.link_faces], context='VERTS')
    left = set(b.verts); parts = []
    while left:
        st = [left.pop()]; q = list(st)
        while st:
            for e in st.pop().link_edges:
                for v in e.verts:
                    if v in left: left.remove(v); st.append(v); q.append(v)
        parts.append(q)
    big = set(max(parts, key=len)); bmesh.ops.delete(b, geom=[v for v in b.verts if v not in big], context='VERTS'); bmesh.ops.triangulate(b, faces=b.faces); b.to_mesh(o.data); b.free(); P, T = arrays(o); bpy.data.objects.remove(o); rim = edge_of(T, len(P)); T = outward(P, T, np.array((0, cy, 125.))) if False else T
    AR = np.linspace(-math.pi, math.pi, 73)[:-1]; ba, br = np.arctan2(band[:, 0], -(band[:, 1] - cy)), np.hypot(band[:, 0], band[:, 1] - cy); RING = np.array([br[abs((ba - a + math.pi) % (2 * math.pi) - math.pi) < .13].max() for a in AR]) + 1.4
    for _ in range(4): RING = (np.roll(RING, 1) + 2 * RING + np.roll(RING, -1)) / 4
    fit = lambda a: np.interp(a, AR, RING, period=2 * math.pi)
    def waisted(P, top):      # not the sleeves
        a, l = np.arctan2(P[:, 0], -(P[:, 1] - cy)), np.hypot(P[:, 0], P[:, 1] - cy); t = (smooth(top, WAIST + 1, P[:, 2]) * smooth(23, 20.5, l))[:, None]
        q = np.stack([np.sin(a) * fit(a), cy - np.cos(a) * fit(a)], 1); P[:, :2] = P[:, :2] * (1 - t) + q * t; return P
    P = waisted(P, WAIST + 26); far_ = {s: (P - shoulder[s]) @ D[s] for s in 'lr'}; sleeve = np.zeros(len(P), bool)
    for s in 'lr': sleeve |= (P[:, 0] * side[s] > 17) & (far_[s] > 3)
    cuff = rim & sleeve; neckrim = rim & ~sleeve & (P[:, 2] > collar - 9) & (abs(P[:, 0]) < 14); edge = rim & ~sleeve & (P[:, 1] < cy) & ~neckrim; pin = np.maximum.reduce([smooth(WAIST + 11, WAIST + 3, P[:, 2]) * (abs(P[:, 0]) < 27), neckrim * 1.0, cuff * 1.0, edge * 1.0, smooth(shoulder['l'][2] - 1, shoulder['l'][2] + 3, P[:, 2]) * (abs(P[:, 0]) < 16) * .8]); print('COAT', len(P), 'cuff', cuff.sum(), 'neck', neckrim.sum(), 'edge', edge.sum())
    coat = drop('Coat', P, T, pin, 'Coat', .035, 18, 50, 1.2); coat = relax(coat, T, 1, rim); REST = P; o = obj('Coat', coat, T, 'Coat'); me = o.data; a = me.attributes.new('rest', 'FLOAT_VECTOR', 'POINT'); a.data.foreach_set('vector', REST.astype('f').ravel())
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o; bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=.004); bpy.ops.object.mode_set(mode='OBJECT'); me.uv_layers[0].name = 'UV0'; bake(o, REST, T, dict(cy=cy, side=side, L=L, D=D, shoulder=shoulder, reach=reach, collar=collar, gap=gap2, fit=fit))
    m = o.modifiers.new('t', 'SOLIDIFY'); m.thickness = .28; m.offset = -1; m2 = bpy.data.meshes.new_from_object(o.evaluated_get(deps())); o.modifiers.clear(); o.data = m2; out.append(o); tree = BVHTree.FromPolygons([tuple(p) for p in coat], T.tolist())
    def on(p, off): h = tree.find_nearest(Vector(p)); c = Vector((0, cy, h[0].z - 4)); n = h[1] if h[1].dot(h[0] - c) > 0 else -h[1]; return np.array(h[0] + n * off)
    # --- stand-up collar ---
    ta = np.linspace(-math.pi + .60, math.pi - .60, 72); ring = np.array(sorted([(math.atan2(p[0], p[1] - cy), math.hypot(p[0], p[1] - cy), p[2]) for p in coat[neckrim]])); rr, zz = (np.interp(ta, ring[:, 0], ring[:, k], period=2 * math.pi) for k in (1, 2))
    for _ in range(8): rr, zz = [np.concatenate([x[:1], (x[:-2] + 2 * x[1:-1] + x[2:]) / 4, x[-1:]]) for x in (rr, zz)]
    rows = []
    for up, off in ((-1.4, .35), (-.5, .30), (.4, .10), (1.6, -.15), (3.4, .10), (5.4, .75), (7.4, 1.75), (8.2, 2.2)): h = up if up < .5 else .5 + (up - .5) * (.80 + .20 * np.cos(ta)); rows.append(np.stack([np.sin(ta) * (rr + off), cy + np.cos(ta) * (rr + off), zz + h + (.22 * np.sin(ta * 5 + 1) if up > 3 else 0)], 1))
    rows[0] = np.array([on(p, .10) for p in rows[0] - (0, 0, 1.0)]); rows[1] = np.array([on(p, .22) for p in rows[1]])
    for i in (0, 1):
        for _ in range(3): rows[i][1:-1] = (rows[i][:-2] + 2 * rows[i][1:-1] + rows[i][2:]) / 4
    strip('Collar', rows, 'Trim', .34)
    # --- straps on the shoulders and round the cuffs, press studs down the front ---
    def stud(p, d, rad=.55): d = np.array(d, float); d /= np.linalg.norm(d); a = np.cross(d, (0, 0, 1.)) if abs(d[2]) < .9 else np.array((1., 0, 0)); a /= np.linalg.norm(a); c = np.cross(d, a); R = [p + d * h + rad * k * (np.cos(q)[:, None] * a + np.sin(q)[:, None] * c) for q in (np.linspace(0, 2 * math.pi, 18)[:-1],) for k, h in ((1, 0), (1, .10), (.8, .20), (.45, .26), (.02, .28))]; P, T = ribbon(R, True); out.append(obj('Stud', P, outward(P, T, p - d * .3), 'Metal'))
    zz_ = np.linspace(WAIST + 1, collar - 4, 150)      # the zip: two tapes, their teeth and the puller
    for k in (1, -1):
        mid_ = np.array([on((k * (float(gap2(z)) + .25), cy - 14, z), .06) for z in zz_])
        for _ in range(30): mid_[1:-1] = (mid_[:-2] + 2 * mid_[1:-1] + mid_[2:]) / 4
        strip('Tape', [mid_ + (k * o_, h, 0) for o_, h in ((.45, 0), (0, -.10), (-.45, 0))][::k], 'Trim', .06)
        for i, z in enumerate(np.arange(WAIST + 1, collar - 4, .42)): c = np.array([np.interp(z, zz_, mid_[:, q]) for q in range(3)]) + (-k * .38, -.12, .21 * (k > 0)); a_ = np.array([(x_, y_, z_) for x_ in (-.17, .17) for y_ in (-.10, .10) for z_ in (-.09, .09)]) + c; out.append(obj('Tooth', a_, np.array([(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)]), 'Metal'))
    c = on((0.4, cy - 14, ZIP), .1) * (0, 1, 1) + (0, -.35, 0); strip('Puller', [c + np.array([(x_ * w_, -.12 * i, -z_) for i, (z_, w_) in enumerate(((0, .55), (.8, .5), (1.2, .28), (3.0, .30), (3.3, .2)))]) for x_ in (-1, -.3, .3, 1)], 'Metal', .14)
    # --- the loose half, as a grid ---
    a0 = math.atan2(g0, 14.0); an = np.linspace(a0, 2 * math.pi - a0, COLUMNS); ring = fit(an); low = V[(G['leg'] | torso) & (V[:, 2] > 70) & (V[:, 2] < WAIST) & ~onarm]; la, lr = np.arctan2(low[:, 0], -(low[:, 1] - cy)) % (2 * math.pi), np.hypot(low[:, 0], low[:, 1] - cy); hips = np.array([max([r for r in lr[abs((la - a + math.pi) % (2 * math.pi) - math.pi) < .12]] or [15.]) for a in an]) + 1.8
    for _ in range(6): hips = np.maximum(hips, (np.pad(hips, 1, 'edge')[:-2] + 2 * hips + np.pad(hips, 1, 'edge')[2:]) / 4)
    zs = np.linspace(TOP, HEM, int(round((TOP - HEM) / SPACE)) + 1); grid = []
    for z in zs: rad = np.maximum(ring - .2, ring + (np.maximum(hips, ring) - ring) * smooth(WAIST - 2, WAIST - 11, z)) + max(0, WAIST - 6 - z) * (.10 + .07 * np.cos(an - math.pi)); rad = rad + smooth(WAIST - 5, HEM + 12, z) * (1.6 * np.sin(an * 9 + .8 * np.sin(an * 2)) + .8 * np.sin(an * 14 + 1.3)) * np.clip(np.sin((an - an[0]) / (an[-1] - an[0]) * math.pi) * 4, 0, 1); a1 = .02 + 1.02 * smooth(WAIST - 7, WAIST - 58, z); az = a1 + (an - a0) / (2 * math.pi - 2 * a0) * (2 * math.pi - 2 * a1); rad = np.interp(az, an, rad); grid.append(np.stack([np.sin(az) * rad, cy - np.cos(az) * rad, np.full(COLUMNS, z)], 1))
    json.dump(dict(columns=COLUMNS, rest=np.round(np.concatenate(grid) * (1, -1, 1), 3).tolist(), hair=(np.array(G['best'][1]) * (1, -1, 1)).tolist()), open(os.path.join(OUT, 'coat.json'), 'w')); G['LOOSE'] = np.concatenate(grid)
    ab = np.linspace(.03, 2 * math.pi - .03, 121); rb = fit(ab); strip('Belt', [np.stack([np.sin(ab) * (rb + e), cy - np.cos(ab) * (rb + e), WAIST + dz + (.8 if dz < 0 else 0) * np.cos(ab)], 1) for e, dz in ((.1, -2.8), (.80, -2.5), (.86, -1.2), (.84, 0), (.86, 1.2), (.80, 2.5), (.05, 2.8))], 'Trim', .25)
    # a trench coat's belt: a square steel buckle, a pointed end tucked through it, and loops that hold it to the coat
    def round_(a, e, z): r = float(fit(a)) + e; return np.array((math.sin(a) * r, cy - math.cos(a) * r, WAIST + z + (.8 if z < 0 else 0) * math.cos(a)))
    frame = [(math.cos(q), math.sin(q)) for q in np.linspace(0, 2 * math.pi, 41)]; frame = [(math.copysign(abs(c) ** .35, c), math.copysign(abs(s_) ** .35, s_)) for c, s_ in frame]
    cord('Buckle', [round_(.115 * 2 * c, 1.55, 3.5 * s_) for c, s_ in frame], .36, 'Metal', 8); cord('Buckle', [round_(a, 1.62 + .35 * math.sin((a + .22) / .45 * math.pi), .1) for a in np.linspace(-.22, .23, 9)], .22, 'Metal', 8)
    ta_ = np.linspace(-.20, 1.05, 46); tip = np.clip((1.05 - ta_) / .16, 0, 1); strip('BeltEnd', [np.array([round_(a, 1.28 + .10 * math.sin(a * 6) + .5 * max(0, a - .6), h * (.12 + .88 * t) - 1.1 * max(0, a - .45) ** 1.5) for a, t in zip(ta_, tip)]) for h in (-2.25, -2.0, 0, 2.0, 2.25)], 'Trim', .28)
    for a in (-.62, .56, -1.72, 1.72, -2.55, 2.55): strip('BeltLoop', [np.array([round_(a + w_, e if abs(a - .56) > .01 else e + .75, z_) for e, z_ in ((.1, -3.6), (1.15, -3.3), (1.32, -1.5), (1.32, 1.5), (1.15, 3.3), (.1, 3.6))]) for w_ in (-.045, -.04, .04, .045)], 'Trim', .2)
    top_ = []; full = V[(torso | G['leg']) & ~onarm]      # the trousers' own waist, seen where the coat swings open
    for z in np.linspace(WAIST - 15, WAIST + 1, 9):
        b_ = full[abs(full[:, 2] - z) < 2]; ba_, br_ = np.arctan2(b_[:, 0], -(b_[:, 1] - cy)), np.hypot(b_[:, 0], b_[:, 1] - cy); r_ = np.array([max([r for r in br_[abs((ba_ - a + math.pi) % (2 * math.pi) - math.pi) < .16]] or [14.]) for a in AR]) + .75
        for _ in range(3): r_ = (np.roll(r_, 1) + 2 * r_ + np.roll(r_, -1)) / 4
        r_ = np.minimum(r_, fit(AR) - 1.2 + .35 * max(0, WAIST - 5 - z))      # never wider than the coat over it
        top_.append(np.stack([np.sin(AR) * r_, cy - np.cos(AR) * r_, np.full(len(AR), z)], 1))
    TP, TT_ = ribbon(top_, True); out.append(finish('Waist', TP, outward(TP, TT_, TP.mean(0)), 'Trousers', .2))
    # --- what is hidden goes away, so nothing can poke through ---
    def shell(name): q = [arrays(o) for o in out if o.name.startswith(name)]; k = np.cumsum([0] + [len(p) for p, _ in q]); return BVHTree.FromPolygons([tuple(p) for a, _ in q for p in a], [tuple(int(i + c) for i in t) for (_, T), c in zip(q, k) for t in T])
    P, T = ribbon(grid); cover = [shell('Coat'), shell('Collar'), shell('Belt'), BVHTree.FromPolygons([tuple(p) for p in P], T.tolist())]
    def trim(o, hidden):
        me = o.data; b = bmesh.new(); b.from_mesh(me); hide = {v: hidden(v.co, v.normal) for v in b.verts}; bmesh.ops.delete(b, geom=[f for f in b.faces if all(hide[v] for v in f.verts)], context='FACES'); bmesh.ops.delete(b, geom=[v for v in b.verts if not v.link_faces], context='VERTS'); b.to_mesh(me); b.free()
    def under(p, n):
        if p.y < cy + (4 if p.z > collar - 16 else -3) and abs(p.x) < gap2(p.z) + 3: return False
        return WAIST < p.z < collar - 1 or any(t.ray_cast(p - d * 3, d, 11)[0] is not None for d in (Vector((p.x, p.y - cy, 0)).normalized(), n) for t in cover)
    print('PARTS', sorted({(o.name.split('.')[0], o.data.materials[0].name) for o in out})); gone = [o for o in out if o.data.materials[0].name == 'Shirt']; [out.remove(o) for o in gone]; [bpy.data.objects.remove(o) for o in gone]; trim(out[0], lambda p, n: p.z < 5.5 or (p.z < 14 and p.y < -MAN['foot_l'][1] - 7.5)); [trim(o, lambda p, n: p.z < 40 or (abs(p.x) < 30 and WAIST - 6 < p.z < collar - 4 and under(p, n)) or (abs(p.x) >= 17 and max((np.array(p) - shoulder[s]) @ D[s] / L[s] for s in 'lr' if p.x * side[s] > 0) < reach - .10)) for o in out if o.name.startswith('Skin')]
    # --- eyes, lashes and the wet edge of the lids, as they come from the scan ---
    hu = G['hu']; hv_, hf_, hs_, hm_ = G['HEAD']; gone = [o for o in out if o.name.startswith(('Eyes', 'Hair')) or o.name.split('.')[0] == 'C']; [out.remove(o) for o in gone]; [bpy.data.objects.remove(o) for o in gone]
    for name, key in (('EyeL', 'eyeLeft_'), ('EyeR', 'eyeRight_'), ('EyeShade', 'eyeshell_'), ('Lash', 'eyelashes_shader'), ('EyeWet', 'eyeEdge_')):
        k = np.isin(hs_, [i for i, m in enumerate(hm_) if m.startswith(key)][:1]); print(name, k.sum()); out.append(G['skinned'](name, hv_, hf_[k], hu[k], (name,), np.zeros(k.sum(), int)))
    # --- mask: a shell over brow, eyes and cheekbones, moulded on his own face ---
    hv, hf, hs, hm = G['HEAD']; skin = hf[hs == 0]; ft = BVHTree.FromPolygons([tuple(p) for p in hv], [tuple(int(i) for i in t) for t in skin]); eyes = [hv[np.unique(hf[np.isin(hs, [i for i, n in enumerate(hm) if k in n])])].mean(0) for k in ('eyeLeft', 'eyeRight')]; ez = (eyes[0][2] + eyes[1][2]) / 2; ex = abs(eyes[0][0] - eyes[1][0]) / 2; ax = eyes[0][1] + 7.5
    # Its outline laid flat: cm round the face from the nose, cm above the eyes. A broken mask, so no two edges match.
    RIM = [(0, -3.5), (.9, -3.0), (1.9, -2.3), (3.3, -2.5), (4.5, -3.1), (4.7, -4.5), (5.5, -3.8), (5.9, -5.7), (6.6, -4.9), (7.3, -8.7), (8.1, -5.4), (8.7, -2.6), (9.0, .2), (10.9, 3.7), (8.4, 2.6), (6.6, 3.0), (5.1, 2.9), (4.4, 3.9), (4.0, 3.0), (2.5, 3.3), (3.0, 4.5), (4.9, 6.9), (1.7, 5.4), (1.5, 6.1), (.1, 4.4), (-.8, 5.0), (-1.3, 3.5), (-2.8, 3.2), (-5.0, 3.1), (-7.0, 2.7), (-8.6, 2.6), (-10.9, 4.0), (-9.2, .8), (-9.2, -1.4), (-8.9, -4.2), (-9.9, -7.0), (-8.6, -6.9), (-7.3, -10.0), (-6.8, -7.4), (-5.1, -7.0), (-6.2, -5.4), (-5.7, -3.6), (-4.1, -2.7), (-2.0, -2.3), (-.9, -3.0)]
    def bowed(pts, step=.13):      # edges sag a little between their points, like something torn
        q = []
        for i, (a, b_) in enumerate(zip(pts, pts[1:] + pts[:1])): a, b_ = np.array(a, float), np.array(b_, float); d = b_ - a; l = np.linalg.norm(d); n_ = np.array((-d[1], d[0])) / l; k = max(1, int(l / step)); q += [a + d * t + n_ * (.10 * l ** .7) * math.sin(math.pi * t) for t in np.arange(k) / k]
        return np.array(q)
    rim_ = bowed(RIM); holes = []
    for sg in (1, -1): t = np.linspace(0, 2 * math.pi, 90, endpoint=False); c, z_ = np.cos(t), np.sin(t); holes.append(np.stack([sg * (ex * 1.03 + .18 + 1.95 * c), .06 + np.where(z_ > 0, 1.16, .94) * np.sign(z_) * abs(z_) ** 1.15 + .20 * c], 1))
    def inside(q, poly): a, b_ = poly, np.roll(poly, -1, 0); x, y = q[:, None, 0], q[:, None, 1]; return ((((a[:, 1] > y) != (b_[:, 1] > y)) & (x < (b_[:, 0] - a[:, 0]) * (y - a[:, 1]) / (b_[:, 1] - a[:, 1] + 1e-12) + a[:, 0])).sum(1) % 2) == 1
    def near(q, poly): return np.min(np.linalg.norm(q[:, None] - poly[None], axis=2), 1)
    gx, gy = np.meshgrid(np.arange(-11, 11, .16), np.arange(-10.5, 7.2, .16)); gx[1::2] += .08; q = np.stack([gx.ravel(), gy.ravel()], 1); q = q[inside(q, rim_)]; q = q[~inside(q, holes[0]) & ~inside(q, holes[1])]; loops = [rim_] + holes; q = q[np.min([near(q, l) for l in loops], 0) > .09]
    from mathutils.geometry import delaunay_2d_cdt; pts = np.concatenate(loops + [q]); E_, c = [], 0
    for l in loops: E_ += [(c + i, c + (i + 1) % len(l)) for i in range(len(l))]; c += len(l)
    r_ = delaunay_2d_cdt([Vector(p) for p in pts], E_, [], 0, 1e-5); UV_ = np.array([tuple(p) for p in r_[0]]); T = np.array(r_[2]); m_ = UV_[T].mean(1); T = T[inside(m_, rim_) & ~inside(m_, holes[0]) & ~inside(m_, holes[1])]; used, T = np.unique(T, return_inverse=True); T = T.reshape(-1, 3); UV_ = UV_[used]
    an_, z_ = UV_[:, 0] / 8.0, ez + UV_[:, 1]; dist = np.array([(lambda h: math.hypot(h[0], h[1] - ax) if h else 8.0)(ft.ray_cast(Vector((math.sin(a) * 25, ax - math.cos(a) * 25, z)), Vector((-math.sin(a), math.cos(a), 0)))[0]) for a, z in zip(an_, z_)]); from_ = dist.copy(); e_ = np.unique(np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1), axis=0); cnt = np.bincount(e_.ravel(), minlength=len(dist))
    def avg(d): s_ = np.bincount(e_[:, 0], d[e_[:, 1]], len(d)) + np.bincount(e_[:, 1], d[e_[:, 0]], len(d)); return s_ / cnt
    for _ in range(70): dist = np.maximum(from_, avg(dist))      # stretched tight over the hollows
    for _ in range(4): dist = .5 * dist + .5 * avg(dist)
    dist = np.maximum(dist, from_ + .02) + .26; au, vz = abs(UV_[:, 0]), UV_[:, 1]; brow = np.exp(-((vz - 1.75 - .30 * (au - ex) / 3) / .40) ** 2) * smooth(.5, 1.7, au) * smooth(7.6, 5.4, au); cheek = np.exp(-((vz + 1.9 + .12 * (au - 5)) / .45) ** 2) * smooth(2.2, 3.6, au) * smooth(8.4, 6.6, au); lip = np.exp(-(np.min([near(UV_, h) for h in holes], 0) / .28) ** 2); horn = smooth(9.0, 10.9, au) * smooth(1.5, 3.6, vz)
    dist = dist + .17 * brow + .12 * cheek + .12 * lip + .9 * horn; P = np.stack([np.sin(an_) * dist, ax - np.cos(an_) * dist, z_], 1); out.append(finish('Mask', P, outward(P, T, np.array((0, ax, ez))), 'Mask', .24)); print('MASK', len(P), 'eyes', np.round(eyes, 1).tolist())
SLOTS = ('Skin', 'Hands', 'EyeL', 'EyeR', 'EyeShade', 'EyeWet', 'Lash', 'Shirt', 'Trousers', 'Shoe', 'Sole', 'Lace', 'Coat', 'Trim', 'Mask', 'Metal')
def write(objects):
    """All points with their bones, in Unreal's space."""
    bv, bw = Scan.weights['body']; hv, hw = Scan.weights['head']; A, W = np.concatenate([bv, hv]), np.concatenate([bw, hw]); fingers = np.array([any(k in n for k in ('thumb', 'index', 'middle', 'ring', 'pinky', 'hand')) for n in NAMES]); cloth = np.where(W[:, fingers].sum(1) < .2)[0]
    def tree(i): k = KDTree(len(i)); [k.insert(Vector(A[j]), int(j)) for j in i]; k.balance(); return k
    trees = {True: tree(cloth), False: tree(range(len(A)))}; pack = dict(p=[], n=[], u=[], w=[]); tris, slots, start = [], [], 0; head, pelvis, spine = INDEX['head'], INDEX['pelvis'], INDEX['spine_01']
    for o in objects:
        me = o.data; mat = [m.name.split('.')[0] for m in me.materials]; me.calc_loop_triangles(); P = np.empty(len(me.vertices) * 3, 'f'); me.vertices.foreach_get('co', P); P = P.reshape(-1, 3); N = np.empty(len(P) * 3, 'f'); me.vertices.foreach_get('normal', N); N = N.reshape(-1, 3); U = np.empty(len(me.loops) * 2, 'f'); me.uv_layers[0].data.foreach_get('uv', U); U = U.reshape(-1, 2); lv = np.array([l.vertex_index for l in me.loops])
        key = np.concatenate([lv[:, None].astype('f8'), np.round(U, 5)], 1); _, first, back = np.unique(key, axis=0, return_index=True, return_inverse=True); back = back.reshape(-1); at = lv[first]; T = np.array([t.loops[:] for t in me.loop_triangles]); bare = mat[0] in ('Face', 'Hands'); ww = np.zeros((len(P), len(NAMES)))
        if o.name.startswith(('Mask', 'Eye', 'Lash')) and not o.name.startswith('Eyelet'): ww[:, head] = 1
        elif mat[0] == 'Sole':
            s = 'l' if P[:, 0].mean() * MAN['foot_l'][0] > 0 else 'r'; t = smooth(-MAN['ball_l'][1] + 2.5, -MAN['ball_l'][1] - 2.5, P[:, 1]); ww[:, INDEX['foot_' + s]] = 1 - t; ww[:, INDEX['ball_' + s]] = t
        else:
            k = 1 if bare else 6
            for i, p in enumerate(P):
                for _, j, d in trees[not bare].find_n(Vector(p), k): ww[i] += W[j] / (d + .4)
            ww /= ww.sum(1, keepdims=True)
            if mat[0] in ('Coat', 'Trim', 'Metal') and P[:, 2].min() > 90: t = smooth(WAIST + 12, WAIST + 3, P[:, 2])[:, None] * (abs(P[:, 0]) < 26)[:, None]; sew = np.zeros(len(NAMES)); sew[pelvis] = sew[spine] = .5; ww = ww * (1 - t) + sew * t
            if P[:, 2].max() < 34:      # boots: the shaft goes with the calf, the ankle bends, the toes roll
                s = 'l' if P[:, 0].mean() * MAN['foot_l'][0] > 0 else 'r'; up, roll = smooth(8.5, 15.5, P[:, 2]), smooth(-MAN['ball_l'][1] + 2.5, -MAN['ball_l'][1] - 2.5, P[:, 1]) * smooth(9, 6, P[:, 2]); ww[:] = 0; ww[:, INDEX['calf_' + s]] = up; ww[:, INDEX['foot_' + s]] = (1 - up) * (1 - roll); ww[:, INDEX['ball_' + s]] = (1 - up) * roll
            if o.name.startswith(('Stud', 'Epaulette')): ww[:] = ww.mean(0) if o.name.startswith('Stud') else ww
        pack['p'].append(P[at] * (1, -1, 1)); pack['n'].append(N[at] * (1, -1, 1)); pack['u'].append(U[first] * (1, -1) + (0, 1)); pack['w'].append(ww[at]); mi = np.array([t.material_index for t in me.loop_triangles]); tris.append(back[T] + start); slots += [SLOTS.index('Skin' if mat[i] == 'Face' else mat[i]) for i in mi]; start += len(at)
    p, n, u, w = (np.concatenate(pack[k]).astype('<f4') for k in 'pnuw'); t = np.concatenate(tris).astype('<i4'); best = np.argsort(-w, 1)[:, :8]; bw = np.take_along_axis(w, best, 1); bw /= bw.sum(1, keepdims=True)
    with open(os.path.join(OUT, 'hero.bin'), 'wb') as h: [h.write(a.tobytes()) for a in (p, n, u, best.astype('<i4'), bw.astype('<f4'), t, np.array(slots, '<i4'))]
    json.dump(dict(points=len(p), faces=len(t), bones=NAMES, slots=SLOTS), open(os.path.join(OUT, 'hero.json'), 'w')); print('WROTE', len(p), 'points', len(t), 'faces', 'low %.2f' % p[:, 2].min(), 'high %.2f' % p[:, 2].max())
