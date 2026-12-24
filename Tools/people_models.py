"""Run inside Blender without a window:  blender -b --factory-startup -P Tools/people_models.py -- Aoi [picture.png]
Dresses one scanned person: shirt and trousers are laid loosely round the body and dropped with a real cloth simulation, shoes are shaped round the feet, hair strips are set on the head.
Reads Saved/Chase/People/NAME/body.fbx, head.fbx and Hair/*.fbx, written by grab_people.py inside Unreal. Writes Saved/Chase/People/NAME/SM_Dressed.fbx in the body's own space, which make_people.py gives the body's bones."""
import bpy, sys, os, math, numpy as np
from mathutils import Vector
from mathutils.kdtree import KDTree
from mathutils.bvhtree import BVHTree
ARG = sys.argv[sys.argv.index('--') + 1:]; NAME = ARG[0]; ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); DIR = os.path.join(ROOT, 'Saved', 'Chase', 'People')
# sleeve: share of the arm that is covered; hem: cm the shirt hangs below the top of the hips; hair: which strips
WEAR = dict(Aoi=dict(sleeve=.52, hem=9, hair='Hair_S_Casual'), Sunita=dict(sleeve=.95, hem=12, hair='Hair_S_LowPonytail'), Lani=dict(sleeve=.45, hem=8, hair='Hair_M_BobStraight'), Bo=dict(sleeve=.95, hem=9, hair='Hair_S_SideSweptFringe'), Kelvin=dict(sleeve=.45, hem=10, hair='Hair_S_Casual'), Sookja=dict(sleeve=.95, hem=11, hair='Hair_S_Clean', grey=True), Hero=dict(sleeve=.30, hem=11, hair='Hair_S_BobLayered', leg=(8.4, 8.8, 9.8), slack=.02, hero=True))[NAME]
HERO = WEAR.get('hero', False)
if HERO: sys.path.insert(0, os.path.join(ROOT, 'Tools')); import hero_model      # mixed from several scans, with a coat, boots and a mask
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
scene = bpy.context.scene
def load(path):
    was = set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=path); new = [o for o in bpy.data.objects if o not in was]; o = max((o for o in new if o.type == 'MESH'), key=lambda o: len(o.data.vertices)); me = o.data
    v = np.empty(len(me.vertices) * 3, 'f'); me.vertices.foreach_get('co', v); f = np.array([p.vertices[:] for p in me.polygons]); uv = np.empty(len(me.loops) * 2, 'f'); me.uv_layers[0].data.foreach_get('uv', uv); slot = np.array([p.material_index for p in me.polygons]); part = [''] * len(me.vertices); names = {g.index: g.name for g in o.vertex_groups}
    if names:
        for x in me.vertices:
            if x.groups: part[x.index] = names[max(x.groups, key=lambda g: g.weight).group]
    mats = [m.name for m in me.materials]
    for q in new: bpy.data.objects.remove(q)
    return v.reshape(-1, 3), f, uv.reshape(-1, 3, 2), slot, np.array(part), mats
v, f, uv, slot, part, _ = hero_model.scan('body') if HERO else load(os.path.join(DIR, NAME, 'body.fbx'))
starts = lambda *k: np.array([p.startswith(k) for p in part]); torso, arm, leg = starts('spine', 'clavicle', 'pelvis', 'neck'), starts('upperarm', 'lowerarm'), starts('pelvis', 'thigh', 'calf', 'foot'); foot = starts('foot', 'ball', 'bigtoe', 'indextoe', 'middletoe', 'ringtoe', 'littletoe')
# fewer points: the scan doubles points along picture seams, which would tear cloth
key = np.round(v, 2); _, first, back = np.unique(key, axis=0, return_index=True, return_inverse=True); back = back.reshape(-1); V, F = v[first].astype('f8'), back[f]; torso, arm, leg, foot = (m[first] for m in (torso, arm, leg, foot)); PART = part[first]
F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]
def middle(k): m = np.array([p.startswith(k) for p in PART]); return V[m].mean(0)
shoulder, wrist = {}, {}
for s in 'lr':
    u = V[np.array([p.startswith('upperarm') and p.endswith('_' + s) for p in PART])]; h = V[np.array([p.startswith('hand') and p.endswith('_' + s) for p in PART])]; shoulder[s] = u[u[:, 2].argmax()]; wrist[s] = h[h[:, 2].argmax()]
hip = V[np.array([p.startswith('thigh') for p in PART])][:, 2].max(); crotch = V[(abs(V[:, 0]) < 1.0) & leg][:, 2].min(); waist = hip + 4; necktop = V[np.array([p.startswith('neck') for p in PART])]; collar = np.percentile(necktop[:, 2], 22)
print('SIZES hip %.1f crotch %.1f collar %.1f wrist %.1f tall %.1f' % (hip, crotch, collar, wrist['l'][2], V[:, 2].max()))
lab = np.arange(len(V))      # the scan also holds lashes and eye linings as loose pieces; the outer skin is the biggest
for _ in range(900):
    m = lab[F].min(1); new = lab.copy(); [np.minimum.at(new, F[:, k], m) for k in range(3)]
    if (new == lab).all(): break
    lab = new
outer = (lab == np.bincount(lab[F[:, 0]]).argmax())[back]; print('OUTER skin points', outer.sum(), 'of', len(outer))
def normals(P, T): n = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]); o = np.zeros_like(P); [np.add.at(o, T[:, k], n) for k in range(3)]; return o / np.maximum(np.linalg.norm(o, axis=1, keepdims=True), 1e-9)
def relax(P, T, times, hold=None):
    e = np.unique(np.sort(np.concatenate([T[:, (0, 1)], T[:, (1, 2)], T[:, (2, 0)]]), 1), axis=0); n = np.zeros(len(P)); np.add.at(n, e.ravel(), 1)
    for _ in range(times):
        a = np.zeros_like(P); np.add.at(a, e[:, 0], P[e[:, 1]]); np.add.at(a, e[:, 1], P[e[:, 0]]); q = a / np.maximum(n, 1)[:, None]; P = q if hold is None else np.where(hold[:, None], P, q)
    return P
def cut(keep):
    """The faces whose corners are all kept, with points numbered afresh. The biggest piece only."""
    T = F[keep[F].all(1)]; used, T = np.unique(T, return_inverse=True); T = T.reshape(-1, 3); lab = np.arange(len(used))
    for _ in range(400):
        m = lab[T].min(1); new = lab.copy(); [np.minimum.at(new, T[:, k], m) for k in range(3)]
        if (new == lab).all(): break
        lab = new
    big = np.bincount(lab).argmax(); T = T[lab[T[:, 0]] == big]; u2, T = np.unique(T, return_inverse=True); return used[u2], T.reshape(-1, 3)
def edge_of(T, n):
    e, c = np.unique(np.sort(np.concatenate([T[:, (0, 1)], T[:, (1, 2)], T[:, (2, 0)]]), 1), axis=0, return_counts=True); m = np.zeros(n, bool); m[e[c == 1].ravel()] = True; return m
def obj(name, P, T, mat=None, smooth=True):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(p) for p in P], [], [tuple(int(i) for i in t) for t in T]); me.polygons.foreach_set('use_smooth', [smooth] * len(me.polygons)); o = bpy.data.objects.new(name, me); scene.collection.objects.link(o)
    if mat: me.materials.append(bpy.data.materials.get(mat) or bpy.data.materials.new(mat))
    return o
M = .01      # the simulation works in metres
body = obj('Body', V * M, F); body.modifiers.new('hit', 'COLLISION'); body.collision.thickness_outer = .004; body.collision.cloth_friction = 12
def drop(name, P, T, pin, mat, slack, stiff, frames=45, bend=.35):
    """Let it hang: cut a little too big, pulled down by its own weight, kept off the skin."""
    o = obj(name, P * M, T, mat); g = o.vertex_groups.new(name='pin'); [g.add([int(i)], float(w), 'REPLACE') for i, w in enumerate(pin) if w > 0]
    s = o.modifiers.new('cloth', 'CLOTH'); c = s.settings; c.quality = 8; c.mass = .22; c.tension_stiffness = c.compression_stiffness = stiff; c.shear_stiffness = stiff / 3; c.bending_stiffness = bend; c.tension_damping = c.compression_damping = 12; c.air_damping = 3; c.vertex_group_mass = 'pin'; c.shrink_min = -slack
    k = s.collision_settings; k.collision_quality = 4; k.distance_min = .004; k.use_self_collision = True; k.self_distance_min = .003; s.point_cache.frame_start, s.point_cache.frame_end = 1, frames
    for fr in range(1, frames + 1): scene.frame_set(fr)
    e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh(); q = np.empty(len(e.vertices) * 3, 'f'); e.vertices.foreach_get('co', q); bpy.data.objects.remove(o); q = q.reshape(-1, 3) / M; print('DROP', name, len(q), 'moved cm mean %.2f most %.2f' % (np.linalg.norm(q - P, axis=1).mean(), np.linalg.norm(q - P, axis=1).max())); return q
def armshare():
    t = np.zeros(len(V)); 
    for s in 'lr':
        a, b = shoulder[s], wrist[s]; side = np.sign(b[0]) * V[:, 0] > 0; d = b - a; t = np.where(side, ((V - a) @ d) / (d @ d), t)
    return t
along = armshare(); onarm = arm
# --- trousers -------------------------------------------------------------------------------------------------
keep = leg & (V[:, 2] < waist) & (V[:, 2] > 5.5) & ~foot; keep |= starts('calf')[first] & (V[:, 2] > 5.5); ids, T = cut(keep); P = relax(V[ids], T, 3); n = normals(P, T); P = P + n * .9; z = P[:, 2]
for s in (1, -1):      # legs: a straight tube round the middle of the leg, never tighter than the leg itself
    m = (np.sign(V[ids][:, 0]) == s) & (z < crotch - 1); hs = np.arange(4, crotch + 2, 2.); mid = np.array([np.median(np.stack([V[ids][m & (abs(z - h) < 2.5)][:, 0], V[ids][m & (abs(z - h) < 2.5)][:, 1]], 1), axis=0) if (m & (abs(z - h) < 2.5)).any() else (np.nan, np.nan) for h in hs]); ok = ~np.isnan(mid[:, 0]); mid[ok] = [np.mean(mid[ok][max(0, i - 4):i + 5], 0) for i in range(ok.sum())]; cx, cy = np.interp(z[m], hs[ok], mid[ok, 0]), np.interp(z[m], hs[ok], mid[ok, 1])
    d = np.stack([P[m][:, 0] - cx, P[m][:, 1] - cy], 1); r = np.linalg.norm(d, axis=1); want = np.interp(z[m], (5, 45, crotch), WEAR.get('leg', (8.6, 9.0, 9.9))); ease = np.clip((crotch - 1 - z[m]) / 14, 0, 1); r2 = np.maximum(r, want * ease + r * (1 - ease)); q = P[m]; q[:, :2] = np.stack([cx, cy], 1) + d / np.maximum(r, .1)[:, None] * r2[:, None]; P[m] = q
rim = edge_of(T, len(P)); P = relax(P, T, 5, rim); P[rim & (P[:, 2] < 12), 2] = 2.6; pin = np.clip((P[:, 2] - (waist - 5)) / 4, 0, 1); trousers = drop('Trousers', P, T, pin, 'Trousers', .025, 14); TT = T; pants_ids = ids
# --- shirt ----------------------------------------------------------------------------------------------------
keep = ((torso & (V[:, 2] < collar) & (V[:, 2] > hip - WEAR['hem'])) | (onarm & (along < WEAR['sleeve']) & (V[:, 2] > 60)) | (starts('thigh')[first] & (V[:, 2] > hip - WEAR['hem']))); ids, T = cut(keep); P = relax(V[ids], T, 6, edge_of(T, len(ids))); n = normals(P, T); P = P + n * np.where(onarm[ids], 1.5, 1.2)[:, None]; tz = P[:, 2]; body_part = ~onarm[ids]
if HERO: e = edge_of(T, len(P)) & (abs(P[:, 0]) < 13) & (P[:, 2] > collar - 9) & body_part; y0, y1 = P[e][:, 1].min(), P[e][:, 1].max(); P[e, 2] = collar - 3.6 + 4.2 * (P[e, 1] - y0) / (y1 - y0)      # a round neck, lower in front
ang = np.arctan2(P[:, 1], P[:, 0]); chest = V[torso & (V[:, 2] > hip + 28) & (V[:, 2] < hip + 40)]; ca, cr = np.arctan2(chest[:, 1], chest[:, 0]), np.hypot(chest[:, 0], chest[:, 1]); bins = np.linspace(-math.pi, math.pi, 37); prof = np.array([np.percentile(cr[(ca >= a) & (ca < b)], 90) if ((ca >= a) & (ca < b)).any() else 11 for a, b in zip(bins, bins[1:])]); prof = np.minimum(prof, 15.5)
m = body_part & (tz < hip + 30); r = np.hypot(P[m][:, 0], P[m][:, 1]); want = np.interp(ang[m], (bins[1:] + bins[:-1]) / 2, prof, period=2 * math.pi) * .97; ease = np.clip((hip + 30 - tz[m]) / 12, 0, 1); k = np.maximum(1, (want * ease + r * (1 - ease)) / np.maximum(r, .1)); q = P[m]; q[:, 0] *= k; q[:, 1] *= k; P[m] = q
rim = edge_of(T, len(P)); P = relax(P, T, 7, rim); P = P + normals(P, T) * .4; hemline = rim & body_part & (P[:, 2] < hip + 6); P[hemline, 2] = hip - WEAR['hem'] - .5; P = relax(P, T, 2, rim)
for s in 'lr':      # sleeves end square to the arm
    d = wrist[s] - shoulder[s]; m = rim & onarm[ids] & (np.sign(P[:, 0]) == np.sign(wrist[s][0])) & (along[ids] > WEAR['sleeve'] - .12); P[m] += np.outer(WEAR['sleeve'] - ((P[m] - shoulder[s]) @ d) / (d @ d), d)
over = np.linalg.norm(trousers, axis=1) * 0; pin = np.clip((P[:, 2] - (collar - 5)) / 3, 0, 1) * (abs(P[:, 0]) < 12); hold = obj('Under', trousers * M, TT); hold.modifiers.new('hit', 'COLLISION'); hold.collision.thickness_outer = .003; shirt = drop('Shirt', P, T, pin, 'Shirt', WEAR.get('slack', .05), 9); ST, shirt_ids = T, ids; bpy.data.objects.remove(hold)
def finish(name, P, T, mat, thick):
    o = obj(name, P, T, mat); s = o.modifiers.new('thick', 'SOLIDIFY'); s.thickness = thick; s.offset = -1; s.use_rim = True; me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); o.modifiers.clear(); o.data = me; return o
out = [finish('T', trousers, TT, 'Trousers', .25), finish('S', shirt, ST, 'Shirt', .22)]
# --- collar: up the neck, folded over and down ----------------------------------------------------------------
e = edge_of(ST, len(shirt)); top = [i for i in np.where(e)[0] if shirt[i][2] > collar - 9 and abs(shirt[i][0]) < 13]; c0 = shirt[top].mean(0); a = np.arctan2(shirt[top][:, 0] - c0[0], -(shirt[top][:, 1] - c0[1])); order = np.argsort(a); a = a[order]; ring = shirt[top][order]; N = 72; ta = np.linspace(-math.pi, math.pi, N, endpoint=False) + .001
rad, hgt = np.interp(ta, a, np.hypot(ring[:, 0] - c0[0], ring[:, 1] - c0[1]), period=2 * math.pi), np.interp(ta, a, ring[:, 2], period=2 * math.pi); gap = np.clip((abs(ta) - .16) / .25, 0, 1)
for _ in range(4): rad, hgt = [(np.roll(x, 1) + 2 * x + np.roll(x, -1)) / 4 for x in (rad, hgt)]
rows = []
for dr, dz in ((.3, -1.2), (0, .4), (-.45, 1.5), (-.6, 1.6)) if HERO else ((.3, -1.2), (0, .4), (-.55, 2.2), (-.5, 3.2), (-.05, 3.45), (.35, 3.0), (.8, 1.3), (1.25, -.4)): fold = dr > .3 and dz > -1; dz2 = dz * (gap if dz > 0 else 1); rows.append(np.stack([c0[0] + np.sin(ta) * (rad + dr), c0[1] - np.cos(ta) * (rad + dr), hgt + dz2 - (1.3 * (1 - np.clip(abs(ta) / .8, 0, 1)) if dz < 0 and dr > 1 else 0)], 1))
CP = np.concatenate(rows); CT = [q for i in range(len(rows) - 1) for j in range(N) for q in ((i * N + j, i * N + (j + 1) % N, (i + 1) * N + (j + 1) % N), (i * N + j, (i + 1) * N + (j + 1) % N, (i + 1) * N + j))]; CT = CT if HERO else [t for t in CT if min(abs(((ta[i % N] + math.pi) % (2 * math.pi)) - math.pi) for i in t) > .07 or t[0] < N]; out.append(finish('C', CP, CT, 'Shirt', .15))
# --- shoes: slices round the foot, with a sole ----------------------------------------------------------------
for s in (1, -1):
    g = V[foot & (np.sign(V[:, 0]) == s) & (V[:, 2] < 11)]; toe = g[g[:, 1] < g[:, 1].min() + 6][:, 0].mean(); heel = g[g[:, 1] > g[:, 1].max() - 5][:, 0].mean(); y0, y1 = g[:, 1].min() - 1.6, g[:, 1].max() + .7; ys = np.concatenate([y0 + (y1 - y0) * (1 - np.cos(np.linspace(0, math.pi, 30))) / 2]); hw, cx, up = [], [], []
    for y in ys:
        b = g[abs(g[:, 1] - np.clip(y, y0 + 2.6, y1 - 1.7)) < 1.2]; b2 = b[b[:, 2] < 5]; cx.append((b2[:, 0].min() + b2[:, 0].max()) / 2); hw.append((b2[:, 0].max() - b2[:, 0].min()) / 2 + .55); up.append(min(9.5, b[:, 2].max() + .7))
    sm = lambda x, k: [x := (np.pad(np.array(x), 1, 'edge')[:-2] + 2 * np.array(x) + np.pad(np.array(x), 1, 'edge')[2:]) / 4 for _ in range(k)][-1]; cx, hw, up = sm(cx, 6), sm(hw, 5), sm(up, 3); u = (ys - y0) / (y1 - y0); end = np.clip(1 - (1 - np.clip(u / .16, 0, 1)) ** 2.3, 0, 1) ** .5 * np.clip(1 - (1 - np.clip((1 - u) / .13, 0, 1)) ** 2.3, 0, 1) ** .5; hw = np.maximum(hw * end, .15); up = np.maximum(up * (np.clip(u / .10, 0, 1) ** .45 * .65 + .35), 1.2); up[-1] = up[-2]
    for mat, lo, hi, grow in (('Shoe', None, None, 0), ('Sole', *((-.1, 2.3) if HERO else (-1.9, .25)), .28)):
        P, T, K = [], [], 28
        for i, y in enumerate(ys):
            for j in range(K):
                q = math.tau * j / K; cq, sq = math.cos(q), math.sin(q); pw = lambda c, e: math.copysign(abs(c) ** e, c); ht = up[i] if lo is None else hi; bt = 0 if lo is None else lo + (.55 if .36 < u[i] < .62 else 0) + max(0, .22 - u[i]) * 3.2
                P.append((cx[i] + pw(cq, .72 if lo is None else .5) * (hw[i] + grow), y + grow * (2 * u[i] - 1), (bt + ht) / 2 + pw(sq, .8 if lo is None else .25) * (ht - bt) / 2))
        n = len(ys); T = [t for i in range(n - 1) for j in range(K) for t in ((i * K + j, (i + 1) * K + (j + 1) % K, i * K + (j + 1) % K), (i * K + j, (i + 1) * K + j, (i + 1) * K + (j + 1) % K))]; T += [(0, j, j + 1) for j in range(1, K - 1)] + [((n - 1) * K, (n - 1) * K + j + 1, (n - 1) * K + j) for j in range(1, K - 1)]; out.append(obj('Shoe', P, T, mat))
# --- skin that still shows, with its own picture coordinates ---------------------------------------------------
sv = v; tri = f; p0 = part; cov = np.zeros(len(v), bool); zz = v[:, 2]; bare = np.array([p.startswith(('neck', 'head', 'hand', 'index', 'middle_', 'ring_', 'pinky', 'thumb', 'FACIAL', 'facial')) for p in p0]) | (np.array([p.startswith(('lowerarm', 'upperarm', 'wrist')) for p in p0]) & (along[back] > WEAR['sleeve'] - .12)) | (np.array([p.startswith(('spine', 'clavicle')) for p in p0]) & (zz > collar - (32 if HERO else 7)) & (abs(v[:, 0]) < (14 if HERO else 11))); face = uv[:, :, 0].max(1) <= 1.0; T = tri[bare[tri].all(1) | face & (zz[tri].min(1) > collar - 7)]; fsel = bare[tri].all(1) & ~face & outer[tri].all(1)
def skinned(name, P, T, U, mats, which):
    used, T2 = np.unique(T, return_inverse=True); T2 = T2.reshape(-1, 3); o = obj(name, P[used], T2); [o.data.materials.append(bpy.data.materials.get(m) or bpy.data.materials.new(m)) for m in mats]; o.data.polygons.foreach_set('material_index', which); l = o.data.uv_layers.new(name='UV0'); l.data.foreach_set('uv', U.reshape(-1).astype('f')); return o
U = uv[fsel].copy(); U[:, :, 0] -= 1; out.append(skinned('Skin', v, tri[fsel], U, ('Hands',), np.zeros(len(U), int)))
hv, hf, hu, hs, _, hm = hero_model.scan('head') if HERO else load(os.path.join(DIR, NAME, 'head.fbx')); skin = (hs == 0) & (hv[hf][:, :, 2].min(1) > collar - (30 if HERO else 7)); HERO and np.savez(os.path.join(DIR, NAME, 'head.npz'), v=hv, f=hf[hs == 0]); out.append(skinned('Face', hv, hf[skin], hu[skin], ('Face',), np.zeros(skin.sum(), int))); eye = np.array(['eyeLeft' in hm[i] or 'eyeRight' in hm[i] for i in hs]); out.append(skinned('Eyes', hv, hf[eye], hu[eye], ('Eye',), np.zeros(eye.sum(), int)))
# --- hair: made for the standard head, so stretched to this one -----------------------------------------------
a, b, c, _, _, _ = load(os.path.join(DIR, 'Hair', WEAR['hair'] + '.fbx')); print('HAIR', a.min(0), a.max(0), 'head', v[face_v := np.unique(f[uv[:, :, 0].max(1) <= 1.0])].min(0), v[face_v].max(0)); skull = v[face_v]; skull = skull[skull[:, 2] > skull[:, 2].max() - 13]; hcap = a[a[:, 2] > a[:, 2].max() - 13]; ctr = (skull.min(0) + skull.max(0)) / 2; print('SKULL', skull.min(0), skull.max(0), 'HAIRCAP', hcap.min(0), hcap.max(0)); np.save(os.path.join(DIR, NAME, 'fit.npy'), skull)
tree = BVHTree.FromPolygons([tuple(p) for p in v], [tuple(int(i) for i in t) for t in f]); away = []
def off(q): return np.array([(Vector(p) - h[0]).dot(h[1]) for p in q for h in (tree.find_nearest(Vector(p)),)])
sample = hcap[::max(1, len(hcap) // 260)]; start = np.array((0, ctr[1] - np.median(hcap[:, 1]) * .3 - (hcap[:, 1].min() + skull[:, 1].min()) * 0, skull[:, 2].max() - hcap[:, 2].max() + .8)); start[1] = skull[:, 1].min() - hcap[:, 1].min() + 1.5; best = (1e9, start)
for step in (2.0, 1.0, .5, .25):      # slide it until its roots sit on the scalp without sinking in
    here = best[1]
    for dy in (-2, -1, 0, 1, 2):
        for dz in (-2, -1, 0, 1, 2):
            m = here + np.array((0, dy, dz)) * step; d = off(sample + m); cost = np.mean(np.where(d < .15, (.15 - d) * 4, np.minimum(d - .15, 2.0))); best = min(best, (cost, m), key=lambda x: x[0])
a = a + best[1]; away = off(a[::9]); print('HAIR moved', best[1], 'cost %.2f' % best[0])
sink = np.array([(h[0], h[1]) if (h := tree.find_nearest(Vector(p))) and (Vector(p) - h[0]).dot(h[1]) < .1 else (None, None) for p in a], dtype=object); a = np.array([p if s[0] is None else np.array(s[0] + s[1] * .1) for p, s in zip(a, sink)])      # nothing under the skin
print('HAIR off skin cm: 5%% %.2f half %.2f most %.2f' % tuple(np.percentile(away, (5, 50, 99)))); out.append(skinned('Hair', a, b, c, ('Hair',), np.zeros(len(b), int)))
# --- brows, and dark roots under the hair, painted into the face picture ---------------------------------------
img = bpy.data.images.load(os.path.join(DIR, NAME, 'Face_BC.png')); W_ = img.size[0]; px = np.empty(W_ * W_ * 4, 'f'); img.pixels.foreach_get(px); px = px.reshape(W_, W_, 4); rng = np.random.default_rng(3); ink = np.zeros((W_, W_), 'f')
def stroke(x, y, dx, dy, w, k, n=18):
    for t in np.linspace(0, 1, n):
        cxp, cyp, ww = x + dx * t, y + dy * t, w * (1 - .6 * t); i0, j0 = int(cxp), int(cyp); ii, jj = np.meshgrid(np.arange(i0 - 3, i0 + 4), np.arange(j0 - 3, j0 + 4)); g = k * np.exp(-((ii - cxp) ** 2 + (jj - cyp) ** 2) / (2 * ww * ww)); ii, jj = ii % W_, jj % W_; ink[jj, ii] = np.maximum(ink[jj, ii], g)
for side in (-1, 1):
    for _ in range(900):
        t = rng.random(); x = .5 + side * (.066 + .125 * t); y = 1 - (.290 - .012 * math.sin(min(1, t * 1.35) * 2.2) + .010 * t); th = .0105 * (1 - .72 * t) ; y += rng.normal(0, th * .55); a_ = rng.normal(.45 - .7 * t, .2); l_ = W_ * rng.uniform(.012, .024); stroke(x * W_, y * W_, side * l_ * math.cos(a_), l_ * math.sin(a_), .62, rng.uniform(.35, .8))
grown = os.path.join(DIR, NAME, 'hair_roots.npy'); a = np.load(grown) if HERO and os.path.exists(grown) else a      # his own hair, from hero_hair.py
hk = KDTree(len(a)); [hk.insert(Vector(p), i) for i, p in enumerate(a)]; hk.balance(); root = np.zeros((W_, W_), 'f'); ft = f[uv[:, :, 0].max(1) <= 1.0]; fu = uv[uv[:, :, 0].max(1) <= 1.0]; near = {}
for i in np.unique(ft): near[i] = max(0, 1 - max(0, hk.find(Vector(v[i]))[2] - .5) / .7) if v[i][2] > ctr[2] - 9 and not (HERO and abs(v[i][0]) > 7.0 and v[i][2] < 171.5) else 0
w3 = rng.dirichlet((1, 1, 1), 400)
for t_, u_ in zip(ft, fu):
    n3 = np.array([near[i] for i in t_])
    if n3.max() <= 0: continue
    q = w3 @ u_; k3 = w3 @ n3; ii, jj = np.clip((q[:, 0] * W_).astype(int), 0, W_ - 1), np.clip((q[:, 1] * W_).astype(int), 0, W_ - 1); np.maximum.at(root, (jj, ii), k3)
for _ in range(60 if HERO else 6): root = np.maximum(root * .5, 0) + .5 * (np.roll(root, 1, 0) + np.roll(root, -1, 0) + np.roll(root, 1, 1) + np.roll(root, -1, 1)) / 4
gx, gy = np.meshgrid((np.arange(W_) + .5) / W_, 1 - (np.arange(W_) + .5) / W_); root *= np.clip((((gx - .5) / .245) ** 2 + ((gy - .50) / .30) ** 2 - .88) / .3, 0, 1)      # never on the face itself
ink = np.maximum(ink, np.clip(root * 1.25, 0, 1) * .88)[..., None]; px[..., :3] = px[..., :3] * (1 - ink) + np.array((.10, .075, .06)) * ink; img2 = bpy.data.images.new('FacePainted', W_, W_, alpha=False); img2.pixels.foreach_set(px.ravel()); img2.filepath_raw = os.path.join(DIR, NAME, 'Face_Painted.png'); img2.file_format = 'PNG'; img2.save()
import json; lin = lambda x: ((x + .055) / 1.055) ** 2.4; tone = [float(lin(t)) for t in np.median(px[int(W_ * .06):int(W_ * .16), int(W_ * .35):int(W_ * .65), :3].reshape(-1, 3), 0)]; json.dump(dict(tone=tone, hair=WEAR['hair'], grey=1 if WEAR.get('grey') else 0), open(os.path.join(DIR, NAME, 'look.json'), 'w'))
if HERO: HEAD = (hv, hf, hs, hm); hero_model.dress(globals())
bpy.data.objects.remove(body)
for o in out:
    if not o.data.uv_layers:
        l = o.data.uv_layers.new(name='UV0')
        for q in o.data.loops: p = o.data.vertices[q.vertex_index].co; l.data[q.index].uv = ((p.x + p.y) / 100, p.z / 100)
    o.data.uv_layers[0].name = 'UV0'; o.data.polygons.foreach_set('use_smooth', [True] * len(o.data.polygons))
HERO and hero_model.write(out)
if HERO and len(ARG) > 1: P = LOOSE.reshape(-1, hero_model.COLUMNS, 3); out.append(finish('Loose', *hero_model.ribbon(list(P)), 'Coat', .3)); l = out[-1].data.uv_layers.new(name='UV0')
if os.environ.get('PIECES'):      # a picture with every piece in its own colour
    for i, o in enumerate(out): m = bpy.data.materials.new('P%d' % i); m.use_nodes = True; b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'); b.inputs['Base Color'].default_value = (*__import__('colorsys').hsv_to_rgb(i * .382 % 1, .9, .7), 1); o.data.materials.clear(); o.data.materials.append(m); print('PIECE', i, o.name, round(i * .382 % 1, 2))
bpy.ops.object.select_all(action='DESELECT'); [o.select_set(True) for o in out]; bpy.context.view_layer.objects.active = out[0]; bpy.ops.object.join(); o = bpy.context.active_object; o.name = o.data.name = 'SM_Dressed'; o.data.transform(__import__('mathutils').Matrix.Scale(M, 4)); print('MODEL', NAME, len(o.data.polygons), [m.name for m in o.data.materials])
bpy.ops.export_scene.fbx(filepath=os.path.join(DIR, NAME, 'SM_Dressed.fbx'), use_selection=True, object_types={'MESH'}, mesh_smooth_type='FACE', add_leaf_bones=False, bake_anim=False)
if len(ARG) > 1:
    col = dict(Shirt=(.02, .02, .024) if HERO else (.55, .62, .72), Trousers=(.03, .035, .05), Shoe=(.02, .015, .012), Sole=(.01, .01, .01), Hands=(.62, .40, .28), Eye=(.8, .8, .8), Hair=(.02, .015, .012), Coat=(.012, .012, .014), Trim=(.012, .012, .014), Lace=(.015, .015, .015), EyeL=(.7, .7, .7), EyeR=(.7, .7, .7), Mask=(.02, .02, .022), Metal=(.5, .5, .5), Lash=(.02, .02, .02))
    for m in bpy.data.materials:
        m.use_nodes = True; b = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        if not b: continue
        b.inputs['Roughness'].default_value = .55
        if m.name == 'Face': t = m.node_tree.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(os.path.join(DIR, NAME, 'Face_Painted.png')); m.node_tree.links.new(t.outputs[0], b.inputs['Base Color'])
        elif m.name == 'Eye':
            t = m.node_tree.nodes.new('ShaderNodeTexGradient'); t.gradient_type = 'SPHERICAL'; mp = m.node_tree.nodes.new('ShaderNodeMapping'); tc = m.node_tree.nodes.new('ShaderNodeTexCoord'); mp.inputs[1].default_value = (-.5, -.5, 0); rp = m.node_tree.nodes.new('ShaderNodeValToRGB'); rp.color_ramp.elements[0].position = .83; rp.color_ramp.elements[0].color = (.75, .72, .7, 1); rp.color_ramp.elements[1].position = .85; rp.color_ramp.elements[1].color = (.05, .025, .012, 1); m.node_tree.links.new(tc.outputs['UV'], mp.inputs[0]); m.node_tree.links.new(mp.outputs[0], t.inputs[0]); m.node_tree.links.new(t.outputs[0], rp.inputs[0]); m.node_tree.links.new(rp.outputs[0], b.inputs['Base Color'])
        elif m.name in col: b.inputs['Base Color'].default_value = (*col[m.name], 1)
    def area(at, size, w, c): l = bpy.data.lights.new('l', 'AREA'); l.energy, l.size, l.color = w, size, c; q = bpy.data.objects.new('l', l); q.location = at; q.rotation_euler = (Vector((0, 0, 1.1)) - Vector(at)).to_track_quat('-Z', 'Y').to_euler(); scene.collection.objects.link(q)
    area((-2, -2.5, 3), 1.2, 130, (1, .93, .85)); area((2.5, -.5, 2.2), 1, 60, (.8, .88, 1)); area((0, 3, 2.6), 1, 90, (1, 1, 1)); w = bpy.data.worlds.new('w'); scene.world = w; w.use_nodes = True; next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND').inputs[0].default_value = (.10, .11, .13, 1)
    cam = bpy.data.objects.new('c', bpy.data.cameras.new('c')); scene.collection.objects.link(cam); scene.camera = cam; scene.render.engine = 'CYCLES'; scene.cycles.samples = 24; scene.cycles.use_denoising = True; scene.view_settings.view_transform = 'AgX'
    try: pr = bpy.context.preferences.addons['cycles'].preferences; pr.compute_device_type = 'OPTIX'; pr.get_devices(); [setattr(d, 'use', True) for d in pr.devices]; scene.cycles.device = 'GPU'
    except Exception as x: print('gpu', x)
    H = V[:, 2].max() * M
    for i, (at, to, lens, sz) in enumerate((((-1.4, -5.0, 1.3), (0, 0, H / 2), 60, (620, 1100)), ((2.0, 4.6, 1.5), (0, 0, H / 2), 60, (620, 1100)), ((-.35, -1.0, H - .08), (0, 0, H - .14), 62, (820, 1100)), ((.5, 1.3, H + .15), (0, 0, H - .32), 62, (820, 1100)))):
        cam.location = at; cam.rotation_euler = (Vector(to) - Vector(at)).to_track_quat('-Z', 'Y').to_euler(); cam.data.lens = lens; cam.data.sensor_fit = 'VERTICAL'; scene.render.resolution_x, scene.render.resolution_y = sz; scene.render.filepath = ARG[1].replace('.png', '_%d.png' % i); bpy.ops.render.render(write_still=True)
