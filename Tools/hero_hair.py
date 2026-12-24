"""The hero's hair, grown strand by strand:  blender -b --factory-startup -P Tools/hero_hair.py -- [picture.png]
Long, layered, wavy hair: it stands up off the forehead and sweeps back, lies tight at the temples so the ears are bare, is big and round behind them, and its ends flick out over the collar. Needs Saved/Chase/People/Hero/head.npz from people_models.py.
Works in cm in Blender's space (he faces -Y). Writes hair.abc for make_hero.py, already turned to Unreal's axes, and hair_roots.npy for the dark roots painted on his scalp."""
import bpy, os, sys, math, numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); OUT = os.path.join(ROOT, 'Saved', 'Chase', 'People', 'Hero'); PIC = sys.argv[-1] if sys.argv[-1].endswith('.png') else None
STRANDS, LOCKS, POINTS = 64000, 330, 30
rng = np.random.default_rng(11); smooth = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1)); unit = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)
head = np.load(os.path.join(OUT, 'head.npz')); hv, hf = head['v'].astype(float), head['f']; used, hf = np.unique(hf, return_inverse=True); hv, hf = hv[used], hf.reshape(-1, 3); tree = BVHTree.FromPolygons([tuple(p) for p in hv], hf.tolist())
cap = hv[hv[:, 2] > hv[:, 2].max() - 9]; C = np.array((0, (cap[:, 1].min() + cap[:, 1].max()) / 2 + .3, hv[:, 2].max() - 9.6)); R = np.array((abs(cap[:, 0]).max(), np.ptp(cap[:, 1]) / 2, 9.6)); print('HEAD', C.round(1), R.round(1))
# --- where hair grows: how high its edge is (degrees above the middle of the head) all the way round, from the face to the nape ---
EDGE = ((0, 17), (14, 17), (28, 18), (40, 14), (50, 6), (60, 0), (68, -8), (76, -16), (82, 2), (95, 13), (112, 9), (122, -14), (140, -38), (180, -46))
edge = lambda az: np.interp(abs(az), *zip(*EDGE))
def roots(n):
    """Even points on the scalp, thinning out over the last few degrees of the hairline."""
    a, b, c = (hv[hf[:, k]] for k in range(3)); area = np.linalg.norm(np.cross(b - a, c - a), axis=1); area[a[:, 2] < C[2] - 14] = 0; got, nor = [], []
    while sum(map(len, got)) < n:
        t = rng.choice(len(hf), n, p=area / area.sum()); u, w = rng.random((2, n)); m = u + w > 1; u[m], w[m] = 1 - u[m], 1 - w[m]; p = a[t] + (b[t] - a[t]) * u[:, None] + (c[t] - a[t]) * w[:, None]; q = unit(np.cross(b[t] - a[t], c[t] - a[t])); d = p - C
        q *= np.sign((q * d).sum(1))[:, None]; az, el = np.degrees(np.arctan2(d[:, 0], -d[:, 1])), np.degrees(np.arctan2(d[:, 2], np.hypot(d[:, 0], d[:, 1]))); wobble = 1.6 * np.sin(az * .31) + 1.1 * np.sin(az * .83 + 2); ok = (rng.random(n) < smooth(-1.2, 1.8, el - edge(az) - wobble)) & ((q * unit(d)).sum(1) > .35); got.append(p[ok]); nor.append(q[ok])
    return np.concatenate(got)[:n], np.concatenate(nor)[:n]
def onto(q):
    """The nearest place on a smooth head: a dome, and below its middle a column that hair hangs down."""
    d = q - C; low = d[:, 2] < 0; k = np.where(low, np.hypot(d[:, 0] / R[0], d[:, 1] / R[1]), np.linalg.norm(d / R, axis=1)); k = np.maximum(k, 1e-6)[:, None]; r = d / k; r[low, 2] = d[low, 2]; n = r / R ** 2; n[low, 2] = 0; return C + r, unit(n)
def comb(p, start):
    """Which way the comb went at each place."""
    d = (p - C) / R; behind = smooth(.05, .75, d[:, 1]); below = smooth(.55, -.25, d[:, 2]); side = smooth(.55, .95, abs(d[:, 0]))
    down = np.clip(1.5 * behind * (.35 + .65 * below) + .22 * below * side * (1 - behind), 0, 1.6); back = 1 - .93 * behind * smooth(.75, .1, d[:, 2]); out = .60 * np.sign(start[:, 0]) * smooth(.05, .5, abs(start[:, 0] - C[0]) / R[0]) * (1 - behind)
    return unit(np.stack([out, back, -down], 1))
def grow(p0, n0, phase, layer, length, lean):
    """One path for each root. layer: 0 lies on the scalp, 1 is the outside of the hair."""
    n = len(p0); q, _ = onto(p0); gapv = p0 - q; path = [p0]; step = length / (POINTS - 1); d0 = (p0 - C) / R; az = np.degrees(np.arctan2(p0[:, 0], -(p0[:, 1] - C[1])))
    front = smooth(66, 26, abs(az)) * smooth(.1, .45, d0[:, 2]); body = (2.7 + 2.7 * front) * (.14 + .86 * layer ** 1.1); rise = 3.2 - 1.3 * front; s = np.zeros(n); drop_ = np.zeros(n)
    for i in range(1, POINTS):
        t = comb(q, p0); _, nn = onto(q); t = unit(t - nn * (t * nn).sum(1, keepdims=True)); w_ = (lean * np.sin(s * .30 + phase * 1.7) * smooth(1, 6, s))[:, None]; t = unit(t + np.cross(nn, t) * w_); q, nn = onto(q + t * step[:, None]); s += step; d = (q - C) / R
        lift = body * (1 - np.exp(-(s / rise) ** 1.3)) * (1 - .30 * front * smooth(8, 19, s)); lift *= 1 + .30 * smooth(.1, .9, d[:, 1]) * layer; ear = smooth(.42, .06, d[:, 1]) * smooth(.62, .22, d[:, 2]) * smooth(.45, .8, abs(d[:, 0])); lift = lift * (1 - .82 * ear) + .7 * layer * smooth(-.05, .4, d[:, 1]) * smooth(.35, .8, abs(d[:, 0])) * smooth(4, 12, s)
        side = unit(np.cross(nn, t)); wave = smooth(5, 19, s) * (.35 + .65 * layer) * (1 - .6 * ear); turn = s * 2 * math.pi / 9.5 + phase; below = np.maximum(0, C[2] - 4 - q[:, 2]); tuck = -.34 * np.minimum(below, 9) + np.minimum(.12 * np.maximum(0, below - 6) ** 2, 4.5) * (.4 + .6 * layer)      # in towards the neck, then the ends flick out over the collar
        path.append(q + nn * (lift + tuck + 1.0 * wave * np.cos(turn))[:, None] + side * (1.35 * wave * np.sin(turn))[:, None] + gapv * np.exp(-s / 2.5)[:, None])
    return np.stack(path, 1)
P0, N0 = roots(STRANDS); az = np.degrees(np.arctan2(P0[:, 0], -(P0[:, 1] - C[1]))); high = (P0[:, 2] - C[2]) / R[2]
def longs(p): a = abs(np.degrees(np.arctan2(p[:, 0], -(p[:, 1] - C[1])))); h = (p[:, 2] - C[2]) / R[2]; return (np.interp(h, (-.8, -.3, .2, .6, 1), (8.5, 12, 16.5, 20.5, 22.5)) + 3 * smooth(70, 20, a) * smooth(.3, .7, h)) * (1 - .72 * smooth(54, 62, a) * smooth(92, 84, a) * smooth(.32, .1, h))      # short in front of the ear
# --- locks: wet hair clings together, so hairs lean towards the middle of their lock, more and more to the tip ---
pick = [int(rng.integers(STRANDS))]; far = np.full(STRANDS, 1e9)
for _ in range(LOCKS - 1): far = np.minimum(far, ((P0 - P0[pick[-1]]) ** 2).sum(1)); pick.append(int(far.argmax()))
G0 = P0[pick]; near = np.array([((G0 - p) ** 2).sum(1).argmin() for p in P0 + rng.normal(0, .18, P0.shape)])
slow = lambda p, k: np.sin(p[:, 0] * .42 * k + 1.3) + np.sin(p[:, 1] * .37 * k + p[:, 2] * .29 * k)      # neighbours wave together
lp = 1.15 * slow(G0, 1) + rng.normal(0, .45, LOCKS); ll = np.clip(rng.beta(2.2, 1.3, LOCKS), .05, 1); lon = longs(G0) * rng.normal(1, .07, LOCKS)
lean = rng.normal(0, .55, LOCKS); layer = np.clip(ll[near] + rng.normal(0, .13, STRANDS), .0, 1.05); H = grow(P0, N0, lp[near] + rng.normal(0, .22, STRANDS), layer, longs(P0) * lon[near] / longs(G0)[near] * rng.normal(1, .05, STRANDS) * np.where(rng.random(STRANDS) < .35, rng.uniform(.5, 1.12, STRANDS), 1), lean[near] + rng.normal(0, .05, STRANDS))
L = grow(G0, N0[pick], lp, ll, lon, lean); t = np.linspace(0, 1, POINTS); tight = (.90 * smooth(.06, .62, t))[None, :, None] * np.where(rng.random(STRANDS) < .05, .35, rng.uniform(.86, 1.06, STRANDS))[:, None, None]; H = H + (L[near] + (rng.normal(0, .15, (STRANDS, 3)) * (1 + .7 * layer[:, None]))[:, None] - H) * tight
stray = rng.random(STRANDS) < .06; H[stray] += (rng.normal(0, .9, (stray.sum(), 3))[:, None] * (t ** 1.6)[None, :, None])
# --- nothing inside the head: push out along the way it left the skin ---
for i in range(1, POINTS):
    deep = np.flatnonzero((((H[:, i] - C) / (R + .9)) ** 2).sum(1) < 1.15)
    for k in deep:
        h = tree.find_nearest(Vector(H[k, i])); g = (Vector(H[k, i]) - h[0]).dot(h[1]); nn = h[1] if h[1].dot(h[0] - Vector(C)) > 0 else -h[1]; g = (Vector(H[k, i]) - h[0]).dot(nn); need = min(.10 + .05 * i, .45)
        if g < need: H[k, i] = np.array(h[0] + nn * need)
for _ in range(2): H[:, 1:-1] = (H[:, :-2] + 2 * H[:, 1:-1] + H[:, 2:]) / 4
np.save(os.path.join(OUT, 'hair_roots.npy'), H[:, 0]); print('HAIR strands', len(H), 'box', H.reshape(-1, 3).min(0).round(1), H.reshape(-1, 3).max(0).round(1), 'wide %.1f' % np.ptp(np.percentile(H[:, :, 0], (1, 99))))
def strands(name, P):
    c = bpy.data.hair_curves.new(name); c.add_curves([POINTS] * len(P)); c.position_data.foreach_set('vector', P.reshape(-1).astype('f')); r = c.attributes.get('radius') or c.attributes.new('radius', 'FLOAT', 'POINT'); r.data.foreach_set('value', np.tile(np.interp(t, (0, .1, .7, 1), (.0048, .0056, .0052, .0020)), len(P)).astype('f')); c.update_tag(); o = bpy.data.objects.new(name, c); bpy.context.scene.collection.objects.link(o); return o
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
turned = np.stack([H[..., 0], -H[..., 2], -H[..., 1]], -1)      # the file swaps two axes on the way out: this lands on Unreal's (x, -y, z)
o = strands('Hair', turned); bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o; bpy.ops.wm.alembic_export(filepath=os.path.join(OUT, 'hair.abc'), selected=True, start=1, end=1, export_hair=True, as_background_job=False); print('WROTE hair.abc', os.path.getsize(os.path.join(OUT, 'hair.abc')) // 1024, 'KB'); bpy.data.objects.remove(o)
if PIC:
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = 160; sc.cycles.use_denoising = True
    try: pr = bpy.context.preferences.addons['cycles'].preferences; pr.compute_device_type = 'OPTIX'; pr.get_devices(); [setattr(d, 'use', True) for d in pr.devices]; sc.cycles.device = 'GPU'
    except Exception as e: print('no gpu', e)
    me = bpy.data.meshes.new('head'); me.from_pydata(hv.tolist(), [], hf.tolist()); me.shade_smooth(); face = bpy.data.objects.new('head', me); sc.collection.objects.link(face); m = bpy.data.materials.new('skin'); m.use_nodes = True; b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'); b.inputs['Base Color'].default_value = (.42, .24, .16, 1); me.materials.append(m)
    o = strands('Hair', H); m = bpy.data.materials.new('hair'); m.use_nodes = True; nt = m.node_tree; out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'); h = nt.nodes.new('ShaderNodeBsdfHairPrincipled'); h.parametrization = 'MELANIN'; h.inputs['Melanin'].default_value = .80; h.inputs['Melanin Redness'].default_value = .60; h.inputs['Roughness'].default_value = .22; nt.links.new(h.outputs[0], out.inputs[0]); o.data.materials.append(m)
    w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND').inputs[0].default_value = (.30, .32, .36, 1)
    for at, power, size in (((-90, -120, 240), 9e5, 60), ((110, 60, 230), 1.4e6, 40)): l = bpy.data.lights.new('l', 'AREA'); l.energy = power; l.size = size; q = bpy.data.objects.new('l', l); q.location = at; q.rotation_euler = (Vector((0, 0, 168)) - Vector(at)).to_track_quat('-Z', 'Y').to_euler(); sc.collection.objects.link(q)
    cam = bpy.data.objects.new('c', bpy.data.cameras.new('c')); cam.data.lens = 70; sc.collection.objects.link(cam); sc.camera = cam; sc.render.resolution_x = sc.render.resolution_y = 760
    for i, at in enumerate(((95, 0, 163), (48, -82, 156), (78, 62, 170), (0, 95, 172))): cam.location = at; cam.rotation_euler = (Vector((0, 0, 168)) - Vector(at)).to_track_quat('-Z', 'Y').to_euler(); sc.render.filepath = PIC.replace('.png', '_%d.png' % i); bpy.ops.render.render(write_still=True)
