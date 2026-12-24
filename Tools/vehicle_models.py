"""Run inside Blender without a window:  blender -b --factory-startup -P Tools/vehicle_models.py [-- SM_Car SM_Van ...]
Makes the traffic: car, taxi, SUV, van and double-decker bus. Writes FBX files and vehicles.json to Saved/Chase/Models/.
SM_X is the body with its lamps, wheels and cabin; SM_X_Glass is what you see through. Sizes in metres. They face +X and stand on 0. How it works: panel_kit.py.
Every wheel carries its axle in UV: the material turns it (M_CarTyre, M_CarRim)."""
import bpy, math, os, sys, json
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.dont_write_bytecode = True
from panel_kit import *
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); OUT = os.path.join(ROOT, 'Saved', 'Chase', 'Models'); os.makedirs(OUT, exist_ok=True)
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
SLOTS = ['Paint', 'Gloss', 'Dark', 'Seal', 'Chrome', 'Bucket', 'Head', 'Day', 'Tail', 'Red', 'Left', 'Right', 'Sign', 'Plate', 'Ink', 'Tyre', 'Rim', 'Disc', 'Cabin', 'Seat', 'Skin', 'Dash', 'Led', 'Tube', 'Pole', 'Floor', 'Glass', 'Lens']

def text(words, size, slot, place):
    """Letters as flat shapes. place(u, v) gives the point for u to the reader's right and v up."""
    c = bpy.data.curves.new('t', 'FONT'); c.body = words; c.size = size; c.align_x = 'CENTER'; c.align_y = 'CENTER'; c.space_character = 1.12; o = bpy.data.objects.new('t', c); bpy.context.scene.collection.objects.link(o); me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); me.calc_loop_triangles()
    P = np.array([place(v.co.x, v.co.y) for v in me.vertices]); T = np.array([t.vertices[:] for t in me.loop_triangles]); bpy.data.objects.remove(o); return P, T

def wheel(g, x, y, r, wide, rim, spokes=5):
    """y: outer face of the tyre. The axle goes into UV: (x, z) of its middle, so the material can turn it."""
    w = Parts(); R, s, rr = r, wide, rim; k = .012
    tyre = [(rr - .008, -.030), (rr + .006, -.012), (rr + .020, -.004), (rr + (R - rr) * .45, .002), (R - .030, -.003), (R - .010, -.012), (R - .002, -.026)]
    tread = [(R, -.032)]; n = 4; band = (s - .064) / n
    for i in range(n): y0 = -.032 - i * band; tread += [(R, y0 - band + .009)] + ([(R - .007, y0 - band + .007), (R - .007, y0 - band + .001), (R, y0 - band)] if i < n - 1 else [])
    back = [(R - .010, -s + .012), (R - .035, -s), (rr + .02, -s), (rr, -s + .02)]; prof = tyre + tread + back; w.turn((0, 0, 0), prof, ['Tyre'] * (len(prof) - 1), 72)
    w.turn((0, 0, 0), [(rr - .022, -.030), (rr - .012, -.016), (rr - .003, -.014), (rr - .003, -.030)], ['Rim'] * 3, 72); w.turn((0, 0, 0), [(rr - .022, -.030), (rr - .030, -.060), (rr - .034, -s + .03)], ['Rim'] * 2, 72)
    w.turn((0, 0, 0), [(.0, -.026), (.026, -.026), (.030, -.030), (.030, -.040), (.070, -.046), (.074, -.075)], ['Bucket', 'Bucket', 'Rim', 'Rim', 'Rim'], 40)
    for i in range(spokes):
        for d in (-1, 1):                               # a pair of thin arms that open towards the rim
            a = math.tau * i / spokes; q = []
            for t in np.linspace(0, 1, 9):
                rad = .055 + (rr - .016 - .055) * t; b = a + d * (.17 - .02 * t) * (.35 + .65 * t) * (5 / spokes) ** .5; half = (.017 - .004 * t + .006 * t ** 6) * (5 / spokes) ** .3; y0 = -.040 + .026 * math.sin(t * 2.2) - .012 * t ** 3; c, n2 = np.array((math.cos(b), 0, math.sin(b))), np.array((-math.sin(b), 0, math.cos(b)))
                q.append([c * rad + n2 * half * u + np.array((0, y0 + h, 0)) for u, h in ((-1, -.045), (-1, -.004), (-.75, 0), (.75, 0), (1, -.004), (1, -.045))])
            w.grid(np.array(q), 'Rim')
    for i in range(5): a = math.tau * (i + .5) / 5; w.pipe([(.050 * math.cos(a), -.060, .050 * math.sin(a)), (.050 * math.cos(a), -.034, .050 * math.sin(a))], .009, 'Disc', 6)
    still = Parts(); still.turn((x, y, r), [(.075, -.10), (rr - .045, -.10), (rr - .045, -.122), (.075, -.122)], ['Disc'] * 3, 48); still.turn((x, y, r), [(0, -.112), (rr - .01, -.135)], ['Dark'], 32); still.block((x - rr * .62, y - .105, r + .03), (.07, .07, .15), 'Bucket', .015)
    for p, n3, uv in zip(w.p, w.n, w.uv): g.p.append(p + (x, y, r)); g.n.append(n3); g.uv.append(np.broadcast_to((x, r), uv.shape).copy())
    g.s += w.s; g.join(still)

def seat(g, x, y, z, w=.50, bench=False):
    g.block((x, y, z), (.50, w, .16), 'Seat', .05, pitch=-.12); g.block((x - .29, y, z + .33), (.15, w, .62), 'Seat', .055, pitch=-.26)
    for o in ((-w * .3, w * .3) if bench else (0,)): g.block((x - .40, y + o, z + .72), (.10, .26, .17), 'Seat', .04, pitch=-.2); g.pipe([(x - .37, y + o, z + .60), (x - .395, y + o, z + .70)], .012, 'Chrome', 6)
def person(g, x, y, z, reach):
    """Someone at the wheel: only a shape behind dark glass."""
    def ball(c, r, slot): u = np.linspace(-math.pi / 2, math.pi / 2, 13); v = np.linspace(0, math.tau, 20, endpoint=False); g.grid([[(c[0] + r[0] * math.cos(a) * math.cos(b), c[1] + r[1] * math.cos(a) * math.sin(b), c[2] + r[2] * math.sin(a)) for b in v] for a in u][::-1], slot, True)
    ball((x - .17, y, z + .36), (.13, .205, .30), 'Cabin'); ball((x - .16, y, z + .73), (.105, .080, .125), 'Skin'); ball((x - .185, y, z + .765), (.105, .088, .108), 'Dark'); g.pipe([(x - .18, y, z + .56), (x - .17, y, z + .68)], .055, 'Skin', 12)
    for s in (-1, 1): g.pipe([(x - .16, y + s * .19, z + .52), (x - .02, y + s * .25, z + .30), (x + reach, y + s * .16, z + .42)], [.058, .047, .032], 'Cabin', 10); ball((x + reach + .02, y + s * .155, z + .43), (.05, .035, .04), 'Skin')
def steering(g, x, y, z): a = np.linspace(0, math.tau, 33); g.pipe([(x + .06 * math.sin(t), y + .185 * math.cos(t), z + .175 * math.sin(t)) for t in a], .014, 'Dark', 8); g.block((x + .02, y, z), (.05, .16, .09), 'Dark', .02, pitch=.3); g.pipe([(x, y, z), (x + .30, y, z - .12)], .03, 'Dark', 8)

def finish(name, half, glass, right=None):
    """half, glass: (left side, middle). right: (body, glass) of a right side that is not the left one mirrored; still drawn with y >= 0."""
    for k, (g, n) in enumerate(((half[0], name), (glass[0], name + '_Glass'))):
        whole = Parts(); whole.join(g); whole.join(right[k] if right else g, True); whole.join(half[1] if k == 0 else glass[1]); ob = whole.to_mesh(n, SLOTS); ob.data.name = n
        bpy.ops.object.select_all(action='DESELECT'); ob.select_set(True); bpy.context.view_layer.objects.active = ob
        bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, n + '.fbx'), use_selection=True, object_types={'MESH'}, mesh_smooth_type='FACE', use_tspace=False, add_leaf_bones=False, bake_anim=False); print('MODEL', n, len(ob.data.polygons), [round(d, 3) for d in ob.dimensions])

def probe(F, p, d, far_=1.2):
    """Where the skin is, going from p along d, and which way it faces there."""
    a, b = 0.0, far_; p, d = np.array(p, float), np.array(d, float) / np.linalg.norm(d)
    for _ in range(30): h = (a + b) / 2; a, b = (h, b) if F((p + d * h)[None])[0] < 0 else (a, h)
    q = p + d * a; return q, slope(F, q[None])[0]
def finder(F, end, s, deep=.62, reach=2.2):
    """find(u, z): the point of the skin u metres round the corner from the middle of that end, at height z."""
    def find(u, z):
        lo, hi = -.2, 1.45
        for _ in range(26):
            h = (lo + hi) / 2; q, n = probe(F, (end - s * deep, 0, z), (s * math.cos(h), math.sin(h), 0), reach)
            if q[1] + s * (end - q[0]) < u: lo = h
            else: hi = h
        return q, n
    return find
def bucket(g, sk, Q, mask, deep, slot_):
    """The housing behind a clear lens."""
    tri = sk.T[mask]; N = sk.N; g.add(Q - N * deep, tri, N, slot_); e2 = {(int(t[i]), int(t[(i + 1) % 3])) for t in tri for i in range(3)}
    for a, b in [(a, b) for a, b in e2 if (b, a) not in e2]: g.add([Q[a], Q[b], Q[b] - N[b] * deep, Q[a] - N[a] * deep], [(1, 0, 3), (1, 3, 2)], None, slot_)
def strip(g, find, points, inn, tall, slot_, deep=.018):
    """A bar that follows the skin, inn metres behind it."""
    G = []
    for u, z in points: q, n = find(u, z); n = n * (1, 1, .15); n /= np.linalg.norm(n); up = np.array((0, 0, 1.0)); o = q - n * inn; G.append([o - up * tall / 2 - n * deep, o - up * tall / 2, o - up * tall * .3 + n * .003, o + up * tall * .3 + n * .003, o + up * tall / 2, o + up * tall / 2 - n * deep])
    g.grid(np.array(G)[::-1], slot_)
def along(p, n=26): p = np.array(p, float); s = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]; t = np.linspace(0, s[-1], n); return list(zip(np.interp(t, s, p[:, 0]), np.interp(t, s, p[:, 1])))
def lamp(g, find, u, z, r):
    """A chrome cup with a clear ball lens in it."""
    q, n = find(u, z); o = q - (n * (1, 1, 0)) * .016; o[2] = z; a = np.linspace(0, math.tau, 28, endpoint=False); cup = lambda x, rad: [(o[0] + x, o[1] + rad * math.cos(t), o[2] + rad * math.sin(t)) for t in a]
    g.grid([cup(-.002, r * 1.30), cup(.002, r * 1.22), cup(-.012, r * 1.02)][::-1], 'Chrome', True); g.grid([cup(-.012 + r * .42 * math.cos(k), r * math.sin(k)) for k in np.linspace(math.pi / 2, .02, 8)][::-1], 'Head', True)

# --- cars: one recipe, different curves -----------------------------------------------------------------------------
def car(name, c):
    F_, B_, H = c['front'], c['back'], c['half']; ax, ar, rw = c['axles'], c['arch'], c['wheel']; top, wide, belt = curve(c['deck'], c.get('soft', .07)), curve(c['wide'], .09), curve(c['belt'], .10); roof, glassw = curve(c['roof'], .10), curve(c['house'], .10); crease, line = c['crease'], curve(c['line'], .15)
    nose, tail_ = curve(c['nose'], .025), curve(c['rump'], .025); screen, back = c['screen'], c['rear']      # (x at the bottom, z, x at the top, z)
    def lean(q, s, bow):
        x0, z0, x1, z1 = q; l = math.hypot(x1 - x0, z1 - z0); nx, nz = (z1 - z0) / l * s, -(x1 - x0) / l * s
        return lambda P: ((P[:, 0] - x0) * nx + (P[:, 2] - z0) * nz) + bow * np.abs(P[:, 1]) ** 2.3 - .012 * np.sin(np.clip((P[:, 2] - z0) / (z1 - z0), 0, 1) * math.pi)
    fs, bs = lean(screen, 1, c.get('bow', .16)), lean(back, -1, c.get('bowb', .16))
    def side(x, z):
        up, dn = np.clip(z - .60, 0, None), np.clip(.60 - z, 0, None); y = wide(x) - .16 * up ** 1.9 - .24 * dn ** 1.9; mid = step(ax[1] + .30, ax[1] + .62, x) * step(ax[0] - .30, ax[0] - .62, x); ends = step(B_ + .05, B_ + .55, x) * step(F_ - .05, F_ - .75, x)
        y = y - crease * step(line(x) - .007, line(x) + .016, z) * ends + crease * .9 * bump(z, line(x) - .012, .045) * ends - c['scoop'] * bump(z, .435, .075) * mid + c['scoop'] * .5 * bump(z, .315, .05) * mid
        for a in ax: d = np.hypot(x - a, z - rw); y = y + c['flare'] * np.exp(-(np.clip(d - ar - .012, 0, None) / .055) ** 1.6) * step(rw - .30, rw - .05, z)
        return y
    def F(P):
        x, y, z = P[:, 0], np.abs(P[:, 1]), P[:, 2]; w = wide(x)
        deck = z - top(x) + c['crown'] * (y / .8) ** 2.4 - c.get('bulge', .010) * np.exp(-((y - .47) / .10) ** 2) * step(.9, 1.3, x) * step(F_ - .10, F_ - .45, x); low = .175 + .05 * step(F_ - .75, F_, x) + .07 * step(B_ + .6, B_, x) - z
        fr = (x - F_ - nose(z) + c['round'][0] * (y / H) ** c['round'][1]) * .93; re = (B_ - x + tail_(z) + c['roundb'][0] * (y / H) ** c['roundb'][1]) * .95
        body = smax(smax(y - side(x, z), deck, c.get('shoulder', .10)), low, .05); body = smax(smax(body, fr, .10), re, .085)
        q = np.clip((z - belt(x)) / (c['top'] - .05 - belt(x)), -.4, 1.4); yg = glassw(x) - c['tumble'] * np.clip(q, 0, None) ** 1.25 - .02 * np.clip(-q, 0, None); house = smax(y - yg, z - roof(x) + c['rcrown'] * (y / .6) ** 2.2, .13); house = smax(smax(house, fs(P), .075), bs(P), .075); house = smax(house, belt(x) - .11 - z, .02)
        return smin(body, house, .030)
    sk = Skin(F, (B_ - .10, 0, .10), (F_ + .10, H + .10, c['top'] + .06), (B_ + .55, F_ - .55, .62), CELL)
    # Views that shapes are drawn in. wrapF, wrapB run round the corner of the car: from the middle out, then along the side.
    far = lambda n: np.full(n, 9.0); sideways = lambda P, N: (N[:, 1] > .30) & (P[:, 1] > .3)
    def seen(sh, ok, u, v): return lambda P, N: np.where(ok(P, N), sh(u(P), v(P)), 9.0)
    X, Y, Z = (lambda P: P[:, 0]), (lambda P: P[:, 1]), (lambda P: P[:, 2]); front, rear = (lambda P: P[:, 1] + (F_ - P[:, 0])), (lambda P: P[:, 1] + (P[:, 0] - B_)); ahead, behind = (lambda P, N: (P[:, 0] > F_ - 1.1) & (N[:, 2] < .94)), (lambda P, N: (P[:, 0] < B_ + .95) & (N[:, 2] < .85))
    arches = [seen(disc(a, rw, ar), lambda P, N: (P[:, 1] > .35) & (N[:, 2] > -.75) & (P[:, 2] < rw + ar + .1), X, Z) for a in ax]; panes = [seen(shape(p, r), lambda P, N: sideways(P, N) & (P[:, 2] > .7), X, Z) for p, r in c['panes']]; dlo = seen(shape(*c['dlo']), lambda P, N: sideways(P, N) & (P[:, 2] > .7), X, Z)
    def screen_of(q, ok, inset, r):
        def g(P, N): z = P[:, 2]; t = (z - belt(P[:, 0])) / (c['top'] - .05 - belt(P[:, 0])); w = glassw(P[:, 0]) - c['tumble'] * np.clip(t, 0, None) ** 1.25 - inset; return np.where(ok(P, N), smax(smax(P[:, 1] - w, q[1] + q[4] + q[6] * (P[:, 1] / .7) ** 2 - z, r), z - q[3] + q[5] + .05 * (P[:, 1] / .6) ** 2, r), 9.0)
        return g
    wind = screen_of((*screen, *c.get('wind', (.030, .075, .0))), lambda P, N: (N[:, 0] > .22) & (P[:, 0] > (screen[0] + screen[2]) / 2 - .9) & (P[:, 2] > screen[1] - .05) & (P[:, 0] < screen[0] + .12), .060, .05); hind = screen_of((*back, *c.get('hind', (.050, .070, .0))), lambda P, N: (N[:, 0] < -.20) & (P[:, 0] < back[2] + .35) & (P[:, 2] > back[1] - .02) & (P[:, 0] > back[0] - .12), .085, .06)
    head = seen(shape(*c['head']), ahead, front, Z); lampb = seen(shape(*c['tail']), behind, rear, Z); grille = [seen(shape(*q), ahead, front, Z) for q in c['grille']]; dark = [seen(shape(*q), ok, u, Z) for q, ok, u in ([(q, ahead, front) for q in c.get('darkF', [])] + [(q, behind, rear) for q in c.get('darkB', [])])]
    seams = [seen(shape(p, r), lambda P, N: sideways(P, N), X, Z) for p, r in c['doors']] + [seen(shape(p, r), lambda P, N: N[:, 2] > .30, X, Y) for p, r in c.get('hood', [])] + [seen(shape(*q), behind, rear, Z) for q in c.get('lid', [])] + [seen(shape(*q), ahead, front, Z) for q in c.get('bumperF', [])] + [seen(shape(*q), behind, rear, Z) for q in c.get('bumperB', [])]
    for a in arches: sk.cut(a)
    EDGE, SEAL = .011, .020
    for g in (dlo, wind, hind): sk.cut(g)
    sk.cut(lambda P, N: dlo(P, N) + .013); SILL = c.get('sill', .215); sk.cut(lambda P, N: np.where(P[:, 1] > .02, P[:, 2] - SILL, 9))
    for g in panes + [wind, hind]: sk.cut(g); sk.cut(lambda P, N, g=g: g(P, N) + .007)
    for g in (wind, hind): sk.cut(lambda P, N, g=g: g(P, N) + .055)
    for g in (head, lampb): sk.cut(g); sk.cut(lambda P, N, g=g: g(P, N) + .0035)
    for g in grille + dark: sk.cut(g)
    for g in grille: sk.cut(lambda P, N, g=g: g(P, N) + .012)
    hole = lambda P, N: np.min([dlo(P, N), wind(P, N), hind(P, N), head(P, N), lampb(P, N)] + [g(P, N) for g in grille + arches], 0)
    for g in seams: sk.groove(g)
    P, N = sk.P, sk.N; m, mn = sk.mid(); val = {k: g(m, mn) for k, g in dict(dlo=dlo, wind=wind, hind=hind, head=head, tail=lampb).items()}; arch = np.min([a(m, mn) for a in arches], 0); pane = np.min([g(m, mn) for g in panes], 0); gr = np.min([g(m, mn) for g in grille], 0); dk = np.min([g(m, mn) for g in dark], 0) if dark else far(len(m)); hv, hm = hole(P, N), hole(m, mn)
    # Move the skin in: gaps, seals, glass.
    off = np.zeros(len(P)); gap = np.zeros(len(m), bool)
    for g in seams:
        v, w = np.abs(g(P, N)), np.abs(g(m, mn)); off = np.maximum(off, np.where(hv > .002, np.where(v < 6e-4, .011, np.where(v < .0036, .0009, 0)), 0)); gap |= (w < .0028) & (hm > .001)
    for g in panes + [wind, hind]: v = g(P, N); off = np.maximum(off, .0045 * step(.0005, -.007, v))
    for g in grille: v = g(P, N); off = np.maximum(off, .012 * step(0, -.012, v))
    for g in (head, lampb): v = g(P, N); off = np.maximum(off, .003 * step(0, -.0035, v))
    Q = P - N * off[:, None]; slot = np.full(len(m), 'Paint', object); slot[m[:, 2] < SILL] = 'Dark'
    slot[dk < 0] = c.get('darkslot', 'Gloss'); slot[gr < 0] = 'Gloss'; slot[val['dlo'] < 0] = 'Gloss'; slot[(val['dlo'] < 0) & (val['dlo'] > -.013)] = c.get('trim', 'Chrome'); slot[pane < 0] = 'Seal'; slot[pane < -.007] = 'Glass'
    for k in ('wind', 'hind'): slot[val[k] < 0] = 'Seal'; slot[val[k] < -.007] = 'Gloss'; slot[val[k] < -.055] = 'Glass'
    slot[(val['head'] < 0) | (val['tail'] < 0)] = 'Seal'; slot[(val['head'] < -.0035) | (val['tail'] < -.0035)] = 'Lens'; slot[gap] = 'Seal'; open_ = gr < -.012; slot[open_] = 'Gone'; slot[arch < 0] = 'Gone'
    if c.get('blind'): slot[(slot == 'Glass') & (m[:, 0] < c['blind']) & (mn[:, 1] > .5)] = 'Paint'
    g, gl, mid, midg = Parts(), Parts(), Parts(), Parts(); solid = ~np.isin(slot, ('Glass', 'Lens', 'Gone')); flat = solid & (slot == 'Seal') & gap; g.add(Q, sk.T[solid & ~flat], N, list(slot[solid & ~flat])); g.add(Q, sk.T[flat], None, 'Seal'); see = np.isin(slot, ('Glass', 'Lens')); gl.add(Q, sk.T[see], N, list(slot[see]))
    # Thickness at every opening, so no panel looks like paper.
    e = {}
    for t in sk.T[slot != 'Gone']:
        for i in range(3): e[(int(t[i]), int(t[(i + 1) % 3]))] = 1
    rim_ = [(a, b) for a, b in e if (b, a) not in e and not (P[a, 1] < 1e-5 and P[b, 1] < 1e-5)]
    for a, b in rim_:
        w = np.min([q(P[[a, b]], N[[a, b]]) for q in arches], 0); deep = .030; into = np.array((0, -1.0, 0)) if abs(w[0]) < .004 and abs(w[1]) < .004 else None; ia, ib = (into, into) if into is not None else (-N[a], -N[b]); g.add([Q[a], Q[b], Q[b] + ib * deep, Q[a] + ia * deep], [(1, 0, 3), (1, 3, 2)], None, 'Dark')
    for t in sk.T[(slot == 'Paint') & (m[:, 2] > belt(m[:, 0]) - .05) & (hm < .16)]: g.add(Q[t[::-1]] - N[t[::-1]] * .022, [(0, 1, 2)], -N[t[::-1]], 'Cabin')     # the inside of the pillars and roof edge
    ray = lambda p, d, far_=1.2: probe(F, p, d, far_)
    # wheel houses and wheels
    for a in ax:
        t = np.linspace(-.22, math.pi + .22, 40); yo = float(side(np.array([a]), np.array([rw + ar]))[0]); g.grid([[(a + (ar + .012) * math.cos(u), y, rw + (ar + .012) * math.sin(u)) for u in t] for y in (yo - .012, yo - .36)], 'Dark'); g.block((a, yo - .37, rw + .12), (ar * 2, .02, ar * 2 - .24), 'Dark', .005); wheel(g, a, c.get('track', yo - .022), rw, c['tyre'], c['rim'], c.get('spokes', 5))
        for z in (rw - .06,): q, _ = ray((a - ar - .045, .3, z), (0, 1, 0)); g.block((a - ar - .008, q[1] - .11, .20), (.012, .20, .17), 'Dark', .005)
    # headlamp: a black housing, a chrome cup with a clear ball lens in it, a white line that burns by day, an amber end
    on_front, on_back = finder(F, F_, 1), finder(F, B_, -1)
    bucket(g, sk, Q, (slot == 'Lens') & (m[:, 0] > 0), .045, 'Bucket'); bucket(g, sk, Q, (slot == 'Lens') & (m[:, 0] < 0), .040, 'Red')
    for u, z, r in c['lens']: lamp(g, on_front, u, z, r)
    for p, tall in c['day']: strip(g, on_front, along(p), .012, tall, 'Day')
    for p, tall in c['blinkF']: strip(g, on_front, along(p, 12), .014, tall, 'Left')
    for p, tall in c['stop']: strip(g, on_back, along(p, 34), .010, tall, 'Tail')
    for p, tall in c['blinkB']: strip(g, on_back, along(p, 14), .012, tall, 'Left')
    for p, tall in c.get('reverse', []): strip(g, on_back, along(p, 10), .012, tall, 'Chrome')
    # behind the grille: black depth and bars; badge; plates
    for (pts, r), bars in zip(c['grille'], c['bars']):
        pp = np.array(pts); u1, z0, z1 = pp[:, 0].max(), pp[:, 1].min(), pp[:, 1].max(); xg = F_ - .16; g.block((xg - .05, u1 * .38, (z0 + z1) / 2), (.02, u1 * .78, z1 - z0 + .05), 'Dark', .003)
        for i in range(bars): z = z0 + (z1 - z0) * (i + .5) / bars; strip(g, on_front, [(u, z) for u in np.linspace(0, u1, 14)], .035, min(.011, (z1 - z0) / bars * .4), c.get('bar', 'Gloss'), .03)
    q, n = on_front(0, c['badge']); mid.block(q + n * .003, (.012, .115, .075), 'Chrome', .006, pitch=-math.asin(n[2]))
    for find, z, s, u in ((on_front, c['plate'][0], 1, 0), (on_back, c['plate'][1], -1, 0)):
        q, n = find(0, z); o = np.array((q[0] + s * .014, 0, z)); mid.block(o, (.012, .52, .115), 'Plate', .004); W, T = text(c['number'], .080, 'Ink', lambda a, b: (o[0] + s * .0066, s * a, z + b)); mid.add(W, T if s > 0 else T, np.tile((s, 0, 0), (len(W), 1)), 'Ink')
    q, n = on_back(0, c['badgeb']); mid.block(q + n * .003, (.012, .11, .07), 'Chrome', .006, pitch=math.asin(n[2]))
    # mirrors, handles, wipers, aerial, exhaust
    mx, mz = c['mirror']; q, n = ray((mx, .1, mz), (0, 1, 0)); y = q[1]; g.block((mx - .01, y + .035, mz - .015), (.075, .10, .030), 'Gloss', .013, roll=.25)
    ms = c.get('msize', 1.0); u, v = np.linspace(-math.pi / 2, math.pi / 2, 15), np.linspace(0, math.tau, 28, endpoint=False); pw = lambda t, k: np.sign(t) * np.abs(t) ** k; cen = np.array((mx, y + .150 * ms, mz + .052 * ms)); shell = np.array([[(cen[0] + .072 * ms * pw(math.sin(a), .8) * (1 if a > 0 else .32), cen[1] + .112 * ms * pw(math.cos(a), .6) * pw(math.cos(b), .62) - .02 * math.sin(a), cen[2] + .068 * ms * pw(math.cos(a), .6) * pw(math.sin(b), .62) * (1 - .12 * math.cos(b))) for b in v] for a in u]); g.grid(shell, 'Paint', True); g.block(cen - (.026 * ms, 0, 0), (.004, .185 * ms, .108 * ms), 'Chrome', .0018); g.block(cen + (.058 * ms, .045 * ms, -.004), (.02, .10 * ms, .010), 'Left', .004)
    for hx, hz in c['handles']: q, n = ray((hx, .1, hz), (0, 1, 0)); g.block(q + n * .022, (.185, .016, .026), 'Paint', .0078, roll=-math.asin(n[2])); [g.block(q + n * .008 + (s * .078, 0, 0), (.026, .030, .022), 'Paint', .006) for s in (-1, 1)]; g.block(q + n * .0005, (.13, .003, .038), 'Seal', .001)
    if c.get('wipers', True):
        for y0, y1 in ((.62, .02), (-.02, -.60)):
            pts = []
            for t in np.linspace(0, 1, 12): y = y0 + (y1 - y0) * t; z = screen[1] + .040 + .055 * (1 - t) * (1 if y0 > 0 else 1) + .02 * math.sin(t * 3); a, b = screen[0] - 1.6, screen[0] + .5; lo, hi = a, b; [(lo := h) if F(np.array([[h, y, z]]))[0] < 0 else (hi := h) for _ in range(28) for h in [(lo + hi) / 2]]; pts.append((lo + .010, y, z + .010))
            mid.pipe(pts, .0055, 'Dark', 6); mid.pipe([(pts[2][0] + .05, y0 - .04, screen[1] - .005), tuple(np.array(pts[6]) + (.014, 0, .012))], .008, 'Dark', 6)
    if c.get('fin', True): xr = c['fin_x']; zr = float(roof(xr)); mid.grid([[(xr + .10 - .17 * t + .02 * h, w * (.022 - .016 * h) * math.sin(math.pi * min(1, t * 1.05 + .02)), zr - .012 + .062 * h * math.sin(math.pi * t * .5) ** 1.5) for t in np.linspace(0, 1, 9)] for w, h in ((1, 0), (.9, .5), (.5, 1), (-.5, 1), (-.9, .5), (-1, 0))][::-1], 'Paint')
    if c.get('pipe'): px, py, pz = c['pipe']; g.pipe([(px, py, pz), (px - .12, py, pz)], .030, 'Chrome', 16); g.pipe([(px, py, pz), (px - .121, py, pz)], .025, 'Dark', 16)
    # cabin: floor, dash, seats, the driver on the right as in Singapore
    x0, x1 = c['cabin']; zf = c['sit']; mid.block(((x0 + x1) / 2, 0, zf - .20), (x1 - x0 + .3, 1.36, .06), 'Cabin', .02); mid.block((x1 + .02, 0, float(belt(x1)) - .17), (.36, 1.18, .18), 'Cabin', .06, pitch=.06); mid.block((x1 - .165, .0, float(belt(x1)) - .10), (.012, .24, .13), 'Dash', .004, pitch=-.12); mid.block((x1 - .16, -.37, float(belt(x1)) - .085), (.012, .25, .07), 'Dash', .004, pitch=-.2)
    for y in (-1, 1): mid.block(((x0 + x1) / 2 - .12, y * (float(glassw(0.0)) - .085), float(belt(0.0)) - .20), (x1 - x0 - .26, .06, .34), 'Cabin', .02)
    for y in (-.37, .37): seat(mid, x1 - .62, y, zf)
    for x in c['rows']: seat(mid, x, 0, zf, 1.22, True)
    mid.block((x0 - .12, 0, float(belt(x0)) - .06), (.40, 1.25, .04), 'Cabin', .015); steering(mid, x1 - .20, -.37, zf + .40); person(mid, x1 - .62, -.37, zf + .03, .34)
    # the engine room and boot, so nothing shines through
    mid.block((F_ - .90, 0, .43), (.8, .80, .42), 'Dark', .05); mid.block((B_ + .45, 0, .52), (.45, .85, .5), 'Dark', .05); mid.block((0, 0, .20), (F_ - B_ - .9, 1.1, .05), 'Dark', .02)
    if c.get('extra'): c['extra'](g, mid, gl, midg, ray, on_front, on_back)
    if not midg.p: midg.block((0, 0, .5), (.002, .002, .002), 'Lens', .0005, n=1)
    finish(name, (g, mid), (gl, midg)); return on_front, on_back

CELL = .024
saloon = dict(front=2.31, back=-2.31, half=.89, top=1.435, axles=(1.36, -1.34), arch=.350, wheel=.318, tyre=.205, rim=.222, crown=.055, crease=.013, scoop=.022, flare=.014, tumble=.215, rcrown=.035,
    deck=[(2.40, .60), (2.31, .68), (2.18, .755), (1.9, .825), (1.5, .892), (1.15, .940), (.95, .965), (0, .99), (-1.2, 1.03), (-1.7, 1.063), (-2.05, 1.078), (-2.24, 1.082), (-2.31, 1.06)],
    wide=[(2.4, .84), (2.0, .872), (1.5, .888), (.9, .885), (0, .885), (-.9, .888), (-1.5, .890), (-2.0, .872), (-2.4, .845)], belt=[(1.2, .955), (.5, .975), (-.5, 1.000), (-1.5, 1.035), (-2, 1.05)],
    roof=[(1.2, 1.36), (.45, 1.405), (.05, 1.43), (-.35, 1.437), (-.85, 1.418), (-1.3, 1.375), (-1.8, 1.30)], house=[(1.4, .70), (.8, .785), (.2, .800), (-.6, .800), (-1.2, .765), (-1.7, .70)],
    line=[(2.1, .72), (1.36, .800), (0, .828), (-1.34, .868), (-2.3, .900)], nose=[(.10, -.10), (.24, -.035), (.36, 0), (.52, .0), (.62, -.01), (.70, -.035), (.80, -.12), (1.0, -.40)], rump=[(.10, .16), (.25, .06), (.38, .008), (.62, .0), (.72, .022), (.90, .045), (1.02, .020), (1.075, .004), (1.2, .02)],
    round=(.40, 3.0), roundb=(.24, 3.4), screen=(1.13, .955, .28, 1.420), rear=(-1.80, 1.065, -1.02, 1.410),
    dlo=([(.92, .985), (.30, 1.335), (-.02, 1.372), (-.42, 1.380), (-.88, 1.350), (-1.52, 1.110), (-1.50, 1.055), (-.6, 1.012)], .03), panes=[([(.80, 1.005), (.29, 1.300), (.0, 1.343), (-.165, 1.350), (-.165, 1.018)], .025), ([(-.265, 1.024), (-.265, 1.352), (-.50, 1.350), (-.84, 1.322), (-1.02, 1.255), (-1.02, 1.055)], .025), ([(-1.055, 1.066), (-1.055, 1.236), (-1.40, 1.108), (-1.40, 1.085)], .015)],
    head=([(.475, .650), (.500, .700), (.72, .735), (.98, .752), (1.16, .758), (.98, .705), (.80, .650), (.60, .625)], .018), tail=([(.40, .905), (.42, .985), (.72, .992), (1.02, .975), (1.16, .945), (1.04, .880), (.80, .848), (.55, .860)], .02),
    lens=[(.625, .681, .026), (.735, .702, .026)], day=[([(.50, .660), (.62, .642), (.80, .670), (.98, .722), (1.09, .746)], .010)], blinkF=[([(.86, .712), (.97, .737), (1.03, .744)], .012)], stop=[([(.44, .965), (.72, .972), (1.00, .955), (1.11, .938)], .013), ([(.46, .892), (.62, .882), (.80, .872), (.98, .884), (1.09, .915)], .011)], blinkB=[([(.62, .926), (.84, .924)], .020)], reverse=[([(.47, .930), (.57, .928)], .022)],
    grille=[([(-.6, .315), (-.6, .520), (.46, .520), (.56, .470), (.66, .315)], .03), ([(-.6, .640), (-.6, .676), (.44, .672), (.455, .650), (.40, .632)], .008)], bars=[5, 1], darkF=[([(-.6, .0), (-.6, .255), (.72, .255), (.95, .235), (1.3, .20), (1.3, 0)], .0)], darkB=[([(-.6, .20), (-.6, .355), (.60, .355), (.74, .30), (.78, .20)], .02)], darkslot='Dark', badge=.735, plate=(.555, .735), badgeb=1.01, number='SLM 4826 K',
    doors=[([(.945, .245), (.985, .60), (.975, .90), (.91, 1.0), (.60, 1.06), (-.215, 1.10), (-.215, .245)], .012), ([(-.215, .245), (-.215, 1.10), (-1.08, 1.10), (-1.065, 1.0), (-1.00, .72), (-.86, .40), (-.80, .245)], .012)],
    hood=[([(1.02, -.6), (1.02, .60), (1.10, .70), (1.55, .735), (2.02, .700), (2.13, .56), (2.215, .30), (2.225, -.6)], .04)], lid=[([(-.5, .60), (-.5, 1.30), (.70, 1.30), (.70, 1.0), (.62, .80), (.56, .60)], .012)], bumperF=[([(-.6, .0), (-.6, .655), (.50, .655), (.90, .680), (1.04, .715), (1.74, .680), (1.90, .0)], .0)], bumperB=[([(-.5, .0), (-.5, .60), (.56, .60), (.66, .74), (.80, .850), (1.04, .865), (1.70, .760), (1.80, .0)], .0)],
    mirror=(.80, .985), handles=[(-.06, .872), (-.90, .895)], fin_x=-1.02, pipe=(-2.17, .52, .245), cabin=(-1.05, 1.0), sit=.52, rows=[-.68])
def move(points, dx=0.0, dz=0.0): return [(x + dx, z + dz) for x, z in points]
def taxi_sign(g, mid, gl, midg, ray, on_front, on_back):
    zr = 1.437; mid.block((-.12, 0, zr + .02), (.16, .66, .03), 'Dark', .012); mid.block((-.12, 0, zr + .095), (.13, .60, .13), 'Sign', .03)
    for s_ in (-1, 1): W, T = text('TAXI', .105, 'Ink', lambda a, b: (-.12 + s_ * .0665, s_ * a, zr + .095 + b)); mid.add(W, T, np.tile((s_, 0, 0), (len(W), 1)), 'Dark')
taxi = {**saloon, 'extra': taxi_sign, 'number': 'SHD 2719 R', 'fin': False, 'spokes': 7, 'trim': 'Gloss'}
suv = {**saloon, **dict(front=2.17, back=-2.17, half=.90, top=1.62, axles=(1.30, -1.31), arch=.385, wheel=.345, tyre=.225, rim=.238, crown=.05, flare=.020, crease=.016, scoop=.026, tumble=.20, sill=.285, spokes=6, number='SMZ 7305 D',
    deck=[(2.3, .74), (2.17, .82), (2.02, .905), (1.75, .965), (1.4, 1.010), (1.10, 1.040), (.9, 1.055), (0, 1.07), (-1.2, 1.11), (-1.9, 1.15), (-2.3, 1.15)], wide=[(2.3, .84), (1.9, .880), (1.4, .900), (0, .895), (-1.3, .900), (-1.9, .885), (-2.3, .855)], belt=[(1.1, 1.035), (.5, 1.055), (-.5, 1.085), (-1.5, 1.140), (-2.2, 1.175)],
    roof=[(1.0, 1.55), (.45, 1.595), (.05, 1.615), (-.6, 1.620), (-1.2, 1.600), (-1.8, 1.560), (-2.2, 1.53)], house=[(1.4, .72), (.8, .795), (.2, .808), (-.6, .808), (-1.4, .785), (-2.2, .735)], line=[(2.1, .82), (1.3, .885), (0, .905), (-1.3, .955), (-2.2, .985)],
    nose=[(.10, -.12), (.26, -.04), (.40, 0), (.60, .0), (.74, -.008), (.84, -.035), (.95, -.12), (1.1, -.4)], rump=[(.10, .18), (.28, .07), (.42, .005), (.68, .0), (.80, .030), (1.00, .045), (1.12, .030), (1.3, .03)], screen=(1.09, 1.045, .36, 1.605), rear=(-2.10, 1.150, -1.78, 1.600), bowb=.12, hind=(.040, .085, .0),
    dlo=([(.93, 1.070), (.38, 1.500), (.05, 1.545), (-.7, 1.553), (-1.35, 1.520), (-1.93, 1.365), (-1.90, 1.260), (-1.55, 1.190), (-.6, 1.108)], .03), panes=[([(.80, 1.095), (.36, 1.465), (.06, 1.515), (-.165, 1.522), (-.165, 1.108)], .025), ([(-.265, 1.114), (-.265, 1.524), (-.70, 1.522), (-1.08, 1.505), (-1.12, 1.180), (-1.0, 1.170)], .025), ([(-1.20, 1.196), (-1.17, 1.500), (-1.35, 1.488), (-1.82, 1.360), (-1.80, 1.285), (-1.52, 1.220)], .025)],
    head=([(.500, .800), (.52, .845), (.74, .868), (1.00, .880), (1.15, .880), (.98, .832), (.78, .795), (.62, .775)], .016), tail=([(-.6, .985), (-.6, 1.045), (.50, 1.050), (.60, 1.085), (.90, 1.075), (1.12, 1.045), (1.06, .985), (.80, .935), (.58, .945), (.48, .985)], .015),
    lens=[(.64, .825, .024), (.745, .840, .024)], day=[([(.52, .812), (.63, .792), (.79, .812), (.98, .850), (1.08, .869)], .010)], blinkF=[([(.86, .850), (.97, .865), (1.03, .870)], .012)], stop=[([(0, 1.015), (.50, 1.017), (.62, 1.055), (.90, 1.050), (1.07, 1.030)], .012), ([(.58, .972), (.80, .958), (1.00, .985)], .012)], blinkB=[([(.64, 1.012), (.90, 1.008)], .020)], reverse=[([(.55, 1.000), (.60, 1.002)], .02)],
    grille=[([(-.6, .56), (-.6, .815), (.40, .815), (.475, .77), (.40, .56)], .03), ([(-.6, .345), (-.6, .455), (.58, .455), (.66, .345)], .02)], bars=[6, 2], darkF=[([(-.6, 0), (-.6, .315), (.9, .315), (1.5, .30), (1.5, 0)], .0)], darkB=[([(-.6, .0), (-.6, .43), (.66, .43), (.80, .36), (1.4, .34), (1.4, 0)], .0)], badge=.70, plate=(.505, .74), badgeb=.905,
    doors=[([(.945, .33), (.985, .70), (.975, .97), (.90, 1.11), (.6, 1.16), (-.215, 1.18), (-.215, .33)], .012), ([(-.215, .33), (-.215, 1.18), (-1.14, 1.27), (-1.13, 1.10), (-1.05, .82), (-.88, .47), (-.82, .33)], .012)],
    hood=[([(1.02, -.6), (1.02, .62), (1.10, .72), (1.50, .755), (1.86, .72), (1.99, .58), (2.06, .30), (2.07, -.6)], .04)], lid=[([(-.5, .60), (-.5, 1.9), (.90, 1.9), (.72, 1.10), (.66, .80), (.60, .60)], .012)], bumperF=[([(-.6, .0), (-.6, .77), (.48, .785), (.80, .80), (1.0, .855), (1.62, .80), (1.80, .0)], .0)], bumperB=[([(-.5, .0), (-.5, .60), (.60, .60), (.68, .80), (.82, .94), (1.06, .985), (1.70, .84), (1.80, .0)], .0)],
    mirror=(.80, 1.075), msize=1.10, handles=[(-.06, .965), (-.93, 1.000)], fin_x=-1.45, pipe=None, cabin=(-1.75, .94), sit=.66, rows=[-.72])}
van = {**saloon, **dict(front=2.42, back=-2.42, half=.88, top=1.99, axles=(1.40, -1.30), arch=.375, wheel=.338, tyre=.195, rim=.205, crown=.06, flare=.012, crease=.006, scoop=.014, tumble=.115, rcrown=.05, sill=.27, spokes=8, number='GBK 5193 X', trim='Gloss', soft=.09,
    deck=[(2.6, .82), (2.42, .90), (2.28, 1.00), (2.05, 1.09), (1.8, 1.17), (1.5, 1.20), (0, 1.20), (-2.6, 1.20)], wide=[(2.6, .82), (2.1, .860), (1.6, .880), (0, .882), (-1.9, .880), (-2.6, .855)], belt=[(2.2, 1.06), (1.7, 1.10), (1.0, 1.115), (0, 1.12), (-2.5, 1.12)],
    roof=[(1.9, 1.86), (1.3, 1.945), (.7, 1.980), (0, 1.990), (-1.6, 1.985), (-2.5, 1.96)], house=[(2.3, .76), (1.6, .838), (.8, .852), (-1.0, .852), (-2.5, .832)], line=[(2.4, .84), (1.4, .88), (0, .90), (-2.5, .90)], round=(.34, 3.2), roundb=(.13, 5),
    nose=[(.10, -.08), (.26, -.03), (.42, 0), (.62, 0), (.80, -.02), (.92, -.08), (1.05, -.2), (1.2, -.5)], rump=[(.10, .10), (.30, .02), (.42, 0), (.60, .0), (.70, .025), (1.2, .035), (1.6, .05)], screen=(2.16, 1.075, 1.46, 1.935), bow=.13, rear=(-2.385, 1.12, -2.30, 1.960), bowb=.07, wind=(.030, .100, .0), hind=(.060, .260, .0),
    dlo=([(1.86, 1.125), (1.80, 1.22), (1.42, 1.690), (1.20, 1.735), (.62, 1.735), (.62, 1.135)], .03), panes=[([(1.74, 1.150), (1.70, 1.23), (1.39, 1.650), (1.19, 1.700), (.665, 1.700), (.665, 1.165)], .03)],
    head=([(.50, .70), (.53, .86), (.70, .945), (.98, .985), (1.04, .955), (.93, .80), (.78, .70)], .025), tail=([(.72, .72), (.72, 1.20), (.90, 1.20), (.96, 1.14), (.96, .78), (.90, .72)], .02), lens=[(.665, .800, .050)], day=[([(.55, .735), (.77, .735), (.92, .835), (.98, .930)], .012)], blinkF=[([(.80, .885), (.90, .920), (.97, .950)], .030)], stop=[([(.75, 1.140), (.93, 1.140)], .070), ([(.75, 1.050), (.93, 1.050)], .050)], blinkB=[([(.75, .940), (.93, .940)], .080)], reverse=[([(.75, .815), (.93, .815)], .070)],
    grille=[([(-.6, .72), (-.6, .82), (.45, .82), (.46, .72)], .015), ([(-.6, .34), (-.6, .50), (.52, .50), (.60, .34)], .02)], bars=[2, 3], darkF=[], darkB=[([(-.6, .0), (-.6, .42), (.9, .42), (1.2, .34), (1.75, .30), (1.75, 0)], .0)], badge=.90, plate=(.590, .62), badgeb=.98,
    doors=[([(1.80, .60), (1.83, 1.0), (1.80, 1.22), (.58, 1.22), (.58, .32), (.95, .32), (1.02, .46)], .012), ([(.55, .32), (.55, 1.82), (-.62, 1.82), (-.62, .32)], .03)], hood=[([(1.95, -.6), (1.98, .62), (2.12, .66), (2.27, .50), (2.31, -.6)], .04)], lid=[([(-.5, .50), (-.5, 1.90), (.70, 1.90), (.70, .50)], .03)], bumperF=[([(-.6, .0), (-.6, .66), (.50, .66), (.78, .68), (1.25, .66), (1.45, .0)], .0)], bumperB=[([(-.5, .0), (-.5, .50), (.70, .50), (1.7, .50), (1.8, 0)], .0)],
    mirror=(1.72, 1.16), msize=1.25, handles=[(.72, .985), (.42, .985)], fin=False, pipe=None, cabin=(.30, 1.86), sit=.86, rows=[])}

# --- the double-decker: 12 m long, three axles, doors on the left, lit inside ----------------------------------------
def bus(name):
    F_, B_, H, TOP, rw, ar, ax = 6.0, -6.0, 1.26, 4.38, .478, .56, (3.42, -2.35, -3.68)
    nose, tail_ = curve([(.3, -.05), (.6, 0), (1.1, 0), (2.5, -.09), (3.0, -.12), (4.0, -.24), (4.5, -.34)], .10), curve([(.3, .05), (.6, 0), (3.6, .0), (4.4, .07)], .10)
    def F(P):
        x, y, z = P[:, 0], np.abs(P[:, 1]), P[:, 2]; s = y - H + .012 * np.clip(z - 2.3, 0, None) + .02 * step(.6, .3, z) - .010 * step(2.60, 2.56, z) * step(2.38, 2.42, z)
        fr, re = x - F_ - nose(z) + .20 * (y / H) ** 3.2, B_ - x + tail_(z) + .05 * (y / H) ** 4
        return smax(smax(smax(smax(s, z - TOP + .05 * (y / H) ** 2, .34), .30 - z, .06), fr, .34), re, .22)
    far = 9.0; X, Z = (lambda P: P[:, 0]), (lambda P: P[:, 2]); side = lambda P, N: N[:, 1] > .5; front, rear = (lambda P: P[:, 1] + (F_ - P[:, 0])), (lambda P: P[:, 1] + (P[:, 0] - B_)); ahead, behind = (lambda P, N: P[:, 0] > F_ - 1.2), (lambda P, N: P[:, 0] < B_ + 1.0)
    def seen(sh, ok, u): return lambda P, N: np.where(ok(P, N), sh(u(P), Z(P)), far)
    box = lambda a, b, c, d, r=.06: shape([(a, c), (b, c), (b, d), (a, d)], r); arches = [seen(disc(a, rw, ar), lambda P, N: P[:, 1] > .5, X) for a in ax]
    LOW, UP = [(-5.0, -4.42), (-4.36, -3.0), (-2.94, -1.62), (-1.56, -.48), (1.02, 2.44), (2.50, 4.02)], [(-5.62, -4.42), (-4.36, -3.0), (-2.94, -1.58), (-1.52, -.16), (-.10, 1.26), (1.32, 2.68), (2.74, 4.10), (4.16, 5.36)]; DOORS = [(-.42, .96), (4.22, 5.46)]
    head, lampb = seen(shape([(.70, .66), (.72, .92), (1.02, 1.02), (1.30, 1.00), (1.30, .80), (1.16, .66)], .05), ahead, front), seen(box(1.00, 1.18, .72, 1.46, .04), behind, rear); wind, high = seen(box(-.6, 1.46, 1.16, 2.52, .10), ahead, front), seen(box(-.6, 1.36, 2.98, 3.98, .12), ahead, front); sign = seen(box(-.6, 1.20, 2.56, 2.93, .03), ahead, front); hind, plateb = seen(box(-.6, .98, 2.92, 3.62, .08), behind, rear), seen(box(.28, .92, 2.38, 2.74, .03), behind, rear); vent = seen(box(-.6, .86, .55, 1.32, .04), behind, rear); lip = seen(box(-.6, .62, .50, .70, .03), ahead, front)
    halves = []
    for doors in (True, False):
        sk = Skin(F, (B_ - .12, 0, .22), (F_ + .12, H + .12, TOP + .10), (B_ + 1.4, F_ - 1.4, 2.2), .062); low = LOW if doors else LOW[:4] + [(-.42, .98)] + LOW[4:] + [(4.10, 5.24)]
        bands = [seen(box(-5.08, 5.55 if doors else 5.32, 1.12, 2.13, .07), side, X), seen(box(-5.70, 5.44, 2.78, 3.70, .07), side, X)]; panes = [seen(box(a, b, 1.16, 2.09, .045), side, X) for a, b in low] + [seen(box(a, b, 2.82, 3.66, .045), side, X) for a, b in UP]; leaves = []; wells = []
        if doors:
            for a, b in DOORS: wells.append(seen(box(a - .03, b + .03, .36, 2.30, .05), side, X)); h = (a + b) / 2; leaves += [seen(box(a + .05, h - .045, .46, 2.20, .05), side, X), seen(box(h + .045, b - .05, .46, 2.20, .05), side, X)]
        seams = [lambda P, N, x=x: np.where(side(P, N) & (P[:, 2] < 1.14), P[:, 0] - x, far) for x in (-4.95, -1.60, 1.10, 2.62) + (() if doors else (4.15,))] + [lambda P, N, z=z: np.where(N[:, 2] < .7, P[:, 2] - z, far) for z in (2.40, 2.60)] + [seen(box(-.6, .92, .50, 2.20, .03), behind, rear)]
        for g in arches + [head, lampb, wind, high, sign, hind, plateb, vent, lip] + bands + wells: sk.cut(g)
        for g in panes + leaves + [wind, high, hind]: sk.cut(g); sk.cut(lambda P, N, g=g: g(P, N) + .008)
        for g in (wind, high, hind): sk.cut(lambda P, N, g=g: g(P, N) + .07)
        for g in (head, lampb): sk.cut(lambda P, N, g=g: g(P, N) + .005)
        sk.cut(lambda P, N: P[:, 2] - .40)
        for g in wells + [vent, sign]: sk.cut(lambda P, N, g=g: g(P, N) + .006)
        for g in seams: sk.groove(g, .0035, .004)
        P, N = sk.P, sk.N; m, mn = sk.mid(); at = lambda g: g(m, mn); low_ = lambda gs, p=m, q=mn: np.min([g(p, q) for g in gs] or [np.full(len(p), far)], 0); solidv = low_(bands + wells + [head, lampb, wind, high, sign, hind, vent, lip] + arches, P, N); solidm = low_(bands + wells + [head, lampb, wind, high, sign, hind, vent, lip] + arches)
        off, gap = np.zeros(len(P)), np.zeros(len(m), bool)
        for g in seams: v, w = np.abs(g(P, N)), np.abs(at(g)); off = np.maximum(off, np.where(solidv > .002, np.where(v < 6e-4, .012, np.where(v < .0042, .001, 0)), 0)); gap |= (w < .0035) & (solidm > .001)
        for g in panes + [wind, high, hind]: off = np.maximum(off, .006 * step(.0005, -.008, g(P, N)))
        for g in wells: off = np.maximum(off, .030 * step(0, -.006, g(P, N)))
        for g in leaves: off = np.maximum(off, .036 * step(.0005, -.008, g(P, N)))
        for g in (vent, sign): off = np.maximum(off, .014 * step(0, -.006, g(P, N)))
        Q = P - N * off[:, None]; slot = np.full(len(m), 'Paint', object); slot[m[:, 2] < .40] = 'Dark'; slot[low_(bands) < 0] = 'Gloss'; slot[at(vent) < 0] = 'Dark'; slot[at(lip) < 0] = 'Dark'
        for g in (wind, high, hind): v = at(g); slot[v < 0] = 'Seal'; slot[v < -.008] = 'Gloss'; slot[v < -.07] = 'Glass'
        slot[(at(sign) < 0) | (at(plateb) < 0)] = 'Gloss'; w = low_(wells); slot[w < 0] = 'Gloss'; v = low_(panes); slot[(v < 0) & (w > 0)] = 'Seal'; slot[(v < -.008) & (w > 0)] = 'Glass'; v = low_(leaves); slot[v < 0] = 'Seal'; slot[v < -.008] = 'Glass'
        v = np.minimum(at(head), at(lampb)); slot[v < 0] = 'Seal'; slot[v < -.005] = 'Lens'; slot[gap] = 'Seal'; slot[low_(arches) < 0] = 'Gone'; slot[(mn[:, 2] < -.8) & (np.abs(m[:, 1]) < 1.0)] = 'Dark'
        g, gl = Parts(), Parts(); see = np.isin(slot, ('Glass', 'Lens')); solid = ~see & (slot != 'Gone'); fl = solid & gap; g.add(Q, sk.T[solid & ~fl], N, list(slot[solid & ~fl])); g.add(Q, sk.T[fl], None, 'Seal'); gl.add(Q, sk.T[see], N, list(slot[see]))
        inside = solid & (m[:, 2] > .45) & (np.abs(m[:, 0]) < 5.92); g.add(Q - N * .05, sk.T[inside][:, ::-1], -N, 'Cabin')
        for a in ax:
            t = np.linspace(-.14, math.pi + .14, 40); g.grid([[(a + (ar + .015) * math.cos(u), y, rw + (ar + .015) * math.sin(u)) for u in t] for y in (H - .005, H - .66)], 'Dark'); g.block((a, H - .66, rw + .16), (ar * 2, .02, ar * 1.7), 'Dark', .005); wheel(g, a, H - .035, rw, .295, .290, 8)
        find, back = finder(F, F_, 1, 1.4, 3.2), finder(F, B_, -1, 1.4, 3.2); bucket(g, sk, Q, (slot == 'Lens') & (m[:, 0] > 0), .06, 'Bucket'); bucket(g, sk, Q, (slot == 'Lens') & (m[:, 0] < 0), .045, 'Red')
        lamp(g, find, .82, .815, .062); lamp(g, find, .985, .840, .050); strip(g, find, along([(.74, .70), (1.14, .70), (1.25, .82)]), .014, .016, 'Day'); strip(g, find, along([(1.10, .955), (1.27, .955)], 10), .014, .034, 'Left')
        for z, t, k in ((1.36, .13, 'Tail'), (1.20, .13, 'Tail'), (1.03, .13, 'Left'), (.84, .13, 'Chrome')): strip(g, back, along([(1.025, z), (1.155, z)], 8), .014, t, k)
        for z in np.arange(.62, 1.30, .075): g.block((B_ + .012, .40, z), (.02, .84, .028), 'Gloss', .006)
        g.block((B_ - .004, .72, 3.92), (.014, .22, .035), 'Tail', .005); halves.append((g, gl, sk))
    g, gl = halves[0][:2]; mid, midg = Parts(), Parts(); midg.block((0, 0, 2), (.002, .002, .002), 'Lens', .0005, n=1); find, back = finder(F, F_, 1, 1.4, 3.2), finder(F, B_, -1, 1.4, 3.2)
    # inside: two floors, ceilings with light tubes, seats, poles, a stair, the driver
    mid.block((-.2, 0, .40), (11.0, 2.36, .06), 'Floor', .01); mid.block((-.1, 0, 2.47), (11.0, 2.36, .10), 'Cabin', .02); mid.block((-.1, 0, 2.535), (11.0, 2.34, .012), 'Floor', .003); mid.block((-.1, 0, 4.20), (10.9, 2.10, .03), 'Cabin', .01)
    for x in np.arange(-5.0, 4.9, 1.24):
        for y in (-.62, .62): mid.block((x, y, 2.405), (1.05, .09, .02), 'Tube', .008); mid.block((x, y, 4.17), (1.05, .09, .02), 'Tube', .008)
    for x in np.arange(-4.9, 4.7, .82): [seat(mid, x, y, 2.88, .88, True) for y in (-.74, .74)]
    for x in np.arange(-4.7, -1.0, .84): [seat(mid, x, y, .92, .88, True) for y in (-.72, .72)]
    for x in (1.5, 2.3, 3.1): seat(mid, x, -.74, .80, .86, True)
    for x in (1.5, 2.3): seat(mid, x, .74, .80, .86, True)
    for x, y in ((-.55, .55), (1.05, .55), (-.55, -.42), (.3, -.42), (1.05, -.42), (2.9, .5), (4.05, .55), (4.05, -.35), (-1.9, -.28), (-3.2, .28)): mid.pipe([(x, y, .42), (x, y, 2.42)], .017, 'Pole', 10)
    for y in (-.42, .42): mid.pipe([(-4.6, y, 2.22), (4.0, y, 2.22)], .014, 'Pole', 8)
    for y in (-1.02, 1.02): mid.pipe([(-5.3, y, 3.30), (5.0, y, 3.30)], .012, 'Pole', 8)
    mid.block((4.12, -.78, 1.35), (.05, .92, 1.9), 'Cabin', .01); mid.block((5.40, 0, 1.02), (.42, 2.05, .24), 'Dark', .06); mid.block((5.22, -.66, 1.17), (.03, .42, .13), 'Dash', .008, pitch=-.4); steering(mid, 5.05, -.66, 1.28); seat(mid, 4.52, -.66, .92, .52); person(mid, 4.52, -.66, .95, .44); mid.block((5.25, 0, 2.70), (.05, 2.1, .42), 'Cabin', .01)
    # what it says: number and where it goes, in lamps
    for words, u, size, z, where in (('143', -.76, .27, 2.745, 1), ('Jurong East', .20, .20, 2.745, 1)): qx = find(0, z)[0][0] - .008; W, T = text(words, size, 'Led', lambda a, b: (qx - .20 * (abs(u + a) / H) ** 3.2, u + a, z + b)); mid.add(W, T, np.tile((1, 0, 0), (len(W), 1)), 'Led')
    qx = back(.6, 2.56)[0][0] - .004; W, T = text('143', .24, 'Led', lambda a, b: (qx, .60 - a, 2.56 + b)); mid.add(W, T, np.tile((-1, 0, 0), (len(W), 1)), 'Led'); W, T = text('143', .22, 'Led', lambda a, b: (3.25 - a, H - .012 + .004, 2.0 + b)); g.add(W, T, np.tile((0, 1, 0), (len(W), 1)), 'Led')
    for fn, z, s_ in ((find, .60, 1), (back, .46, -1)): q, n = fn(0, z); o = np.array((q[0] + s_ * .014, 0, z)); mid.block(o, (.012, .54, .12), 'Plate', .004); W, T = text('SG 5731 M', .084, 'Ink', lambda a, b: (o[0] + s_ * .0066, s_ * a, z + b)); mid.add(W, T, np.tile((s_, 0, 0), (len(W), 1)), 'Ink')
    for s_ in (-1, 1): mid.pipe([(5.62, s_ * 1.02, 2.62), (5.98, s_ * 1.20, 2.66), (6.12, s_ * 1.38, 2.52), (6.10, s_ * 1.42, 2.30)], .020, 'Dark', 10); mid.block((6.09, s_ * 1.42, 2.06), (.09, .23, .44), 'Dark', .035); mid.block((6.043, s_ * 1.42, 2.06), (.006, .195, .39), 'Chrome', .002)
    for y0, y1 in ((1.0, .1), (-.05, -.95)): pts = [(find(abs(y), z)[0][0] + .012, y, z) for y, z in zip(np.linspace(y0, y1, 9), 1.24 + .10 * np.sin(np.linspace(0, 2.6, 9)))]; mid.pipe(pts, .008, 'Dark', 6); mid.pipe([(pts[4][0] + .02, y0 - .30, 1.08), (pts[5][0] + .016, pts[5][1], pts[5][2] + .01)], .011, 'Dark', 6)
    mid.block((4.6, 0, .34), (1.0, 1.6, .06), 'Dark', .02); mid.block((-.3, 0, .33), (5.6, 1.7, .10), 'Dark', .02); finish(name, (g, mid), (gl, midg), halves[1][:2])

FLEET = {'SM_Car': lambda: car('SM_Car', saloon), 'SM_Taxi': lambda: car('SM_Taxi', taxi), 'SM_Suv': lambda: car('SM_Suv', suv), 'SM_Van': lambda: car('SM_Van', van), 'SM_Bus': lambda: bus('SM_Bus')}
only = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else list(FLEET)
for n in only: n in FLEET and FLEET[n]()

# What build_city.py tells the traffic: cm, UE axes. share: how common. paints: numbers in M_CarPaint. LED headlamps sit where the ball lenses are.
if '--' not in sys.argv or 'list' in only: json.dump([dict(name='SM_Car', head=(222, 66, 69), tail=(-232, 72, 93), size=(231, 90, 145), axle=135, bonnet=94, share=.50, paints=[0, 0, 1, 1, 2, 2, 3, 3, 4, 5]), dict(name='SM_Taxi', head=(222, 66, 69), tail=(-232, 72, 93), size=(231, 90, 147), axle=135, bonnet=94, share=.19, paints=[6, 6, 7]),
    dict(name='SM_Suv', head=(209, 66, 83), tail=(-218, 72, 101), size=(217, 91, 163), axle=130, bonnet=104, share=.19, paints=[0, 1, 2, 3, 3, 4]), dict(name='SM_Van', head=(236, 62, 80), tail=(-244, 78, 105), size=(243, 89, 199), axle=135, bonnet=0, share=.08, paints=[0, 0, 1]),
    dict(name='SM_Bus', head=(602, 86, 82), tail=(-602, 103, 128), size=(601, 126, 438), axle=330, bonnet=0, share=.04, paints=[8, 8, 9])], open(os.path.join(OUT, 'vehicles.json'), 'w'))
