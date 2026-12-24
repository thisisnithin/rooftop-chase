"""Rooftop equipment he runs past at arm's length. Run inside Blender without a window:
  blender -b --factory-startup -P Tools/roof_models.py            all of it
  blender -b --factory-startup -P Tools/roof_models.py -- SM_Sign  only the ones named
Writes FBX files to Saved/Chase/Models/Roof/. Metres, base at z = 0. Origins, facing and outer sizes are those of the plain ones in storm_models.py."""
import bpy, math, os, sys
from contextlib import contextmanager
import numpy as np
from mathutils import Vector, geometry
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import panel_kit
from panel_kit import Parts
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'Saved', 'Chase', 'Models', 'Roof')
SLOTS = 'Pearl Petrol Flame Honey Rubber Carbon Alloy Steel Nickel Grip Concrete Lamp Glow'.split()
pi, tau, sin, cos = math.pi, math.tau, math.sin, math.cos
X, Y, Z = np.eye(3)
def arr(*p): return np.array(p, float)
def unit(v): v = np.asarray(v, float); return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)

# --- where a part sits: a 4 x 4 frame ---------------------------------------------------------------------------------
def frame(o, x, y, z): M = np.eye(4); M[:3, 0], M[:3, 1], M[:3, 2], M[:3, 3] = x, y, z, o; return M
def face(o, out, up=Z):
    """A drawing board: local x to the right as you look at it, y up, z out towards you."""
    z = unit(out); y = np.asarray(up, float); y = unit(y - z * (y @ z)); return frame(o, np.cross(y, z), y, z)
def along(a, b, up=Z):
    """Local z runs from a to b, local y as near to up as it can be."""
    d = unit(np.asarray(b, float) - a)
    if abs(d @ up) > .95: up = X if abs(d @ X) < .9 else Y
    return face(a, d, up)
def move(x=0, y=0, z=0): M = np.eye(4); M[:3, 3] = x, y, z; return M
def turnz(t): M = np.eye(4); M[:2, :2] = [[cos(t), -sin(t)], [sin(t), cos(t)]]; return M
def around(t, r, z, up=Z): return face((r * cos(t), r * sin(t), z), (cos(t), sin(t), 0), up)       # on a round wall, facing out

# --- flat outlines ---------------------------------------------------------------------------------------------------
def fillet(p, r, n=3):
    p = np.array(p, float); q = []; r = r if hasattr(r, '__len__') else [r] * len(p)
    for i in range(len(p)):
        a, b, c = p[i - 1], p[i], p[(i + 1) % len(p)]; u, v = unit(a - b), unit(c - b); half = math.acos(np.clip(u @ v, -1, 1)) / 2
        if r[i] <= 0 or half > 1.55: q.append(b); continue
        d = min(r[i] / math.tan(half), .49 * np.linalg.norm(a - b), .49 * np.linalg.norm(c - b)); R = d * math.tan(half); m = b + unit(u + v) * R / math.sin(half); s, e = b + u * d - m, b + v * d - m
        t0 = math.atan2(s[1], s[0]); dt = (math.atan2(e[1], e[0]) - t0 + pi) % tau - pi; q += [m + R * arr(cos(t0 + dt * k / n), sin(t0 + dt * k / n)) for k in range(n + 1)]
    return np.array(q)
def rect(w, h, r=.004, n=2): return fillet([(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)], r, n)
def angle(w, h, t): return fillet([(0, 0), (w, 0), (w, t), (t, t), (t, h), (0, h)], [.001, .002, .003, .006, .003, .002], 2)
def channel(w, h, t):  # web on the left, open to the right
    return fillet([(0, -h / 2), (w, -h / 2), (w, -h / 2 + t), (t, -h / 2 + t), (t, h / 2 - t), (w, h / 2 - t), (w, h / 2), (0, h / 2)], [.006, .002, .004, .007, .007, .004, .002, .006], 2)
def ibeam(w, h, tf, tw):
    a, b, c, d = w / 2, h / 2, tw / 2, h / 2 - tf; return fillet([(-a, -b), (a, -b), (a, -d), (c, -d), (c, d), (a, d), (a, b), (-a, b), (-a, d), (-c, d), (-c, -d), (-a, -d)], [.002, .002, .003, .008, .008, .003, .002, .002, .003, .008, .008, .003], 2)
def disc(r, n=24): return np.array([(r * cos(tau * i / n), r * sin(tau * i / n)) for i in range(n)])
def bend(path, R, n=7):
    """Rounds the corners of a pipe run."""
    p = [np.array(q, float) for q in path]; out = [p[0]]
    for a, b, c in zip(p, p[1:], p[2:]):
        u, v = unit(a - b), unit(c - b); half = math.acos(np.clip(u @ v, -1, 1)) / 2
        if half > 1.55: out.append(b); continue
        d = min(R / math.tan(half), .49 * np.linalg.norm(a - b), .49 * np.linalg.norm(c - b)); r = d * math.tan(half); m = b + unit(u + v) * r / math.sin(half); s, e = unit(b + u * d - m), unit(b + v * d - m); w = math.acos(np.clip(s @ e, -1, 1))
        out += [m + r * (math.sin(w * (1 - k / n)) * s + math.sin(w * k / n) * e) / math.sin(w) for k in range(n + 1)]
    return np.array(out + [p[-1]])

# --- the kit ---------------------------------------------------------------------------------------------------------
class Kit(Parts):
    def __init__(self): super().__init__(); self.M = np.eye(4)
    @contextmanager
    def at(self, M): old = self.M; self.M = old @ M; yield self; self.M = old
    def add(self, P, T, N, slot, uv=None):
        P, T = np.asarray(P, float), np.asarray(T, int)
        if not len(T): return
        P = P @ self.M[:3, :3].T + self.M[:3, 3]
        if N is None:
            if np.linalg.det(self.M[:3, :3]) < 0: T = T[:, ::-1]
        else:
            N = np.asarray(N, float) @ self.M[:3, :3].T; c = P[T]; m = np.cross(c[:, 1] - c[:, 0], c[:, 2] - c[:, 0]); T = np.where((np.einsum('ij,ij->i', m, N[T].sum(1)) < 0)[:, None], T[:, ::-1], T)
        super().add(P, T, N, slot, uv)
    def stamp(self, other, M=np.eye(4)):
        M = self.M @ M; R, t = M[:3, :3], M[:3, 3]
        for p, n, uv in zip(other.p, other.n, other.uv): self.p.append(p @ R.T + t); self.n.append(n @ R.T); self.uv.append(uv)
        self.s += other.s
    def tris(self): return sum(len(p) for p in self.p)
    def box(self, c, s, slot, r=.004, yaw=0., pitch=0., roll=0.): self.block(c, s, slot, r, yaw, pitch, roll, n=1)
    def slab(self, c, s, slot):
        """A plain box with sharp edges, for the many thin bars nobody can see the edge of."""
        a, b, h = np.array(s) / 2; v = np.array([(x * a, y * b, z * h) for z in (-1, 1) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]) + c
        self.add(v, [(0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4), (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7)], None, slot)
    def prism(self, prof, h, slot, crease=40, caps=True, edge=0):
        """An outline pushed along local z from 0 to h. edge: a bevel round the far end."""
        p = np.array(prof, float); area = np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1]); p = p if area > 0 else p[::-1]; n = len(p); e = np.roll(p, -1, 0) - p; m = unit(np.stack([e[:, 1], -e[:, 0]], 1)); soft = cos(math.radians(crease)); P, N, T = [], [], []
        for i in range(n):
            j = (i + 1) % n; a = unit(m[i] + m[i - 1]) if m[i] @ m[i - 1] > soft else m[i]; b = unit(m[i] + m[j]) if m[i] @ m[j] > soft else m[i]; k = len(P)
            P += [(*p[i], 0), (*p[j], 0), (*p[j], h - edge), (*p[i], h - edge)]; N += [(*a, 0), (*b, 0), (*b, 0), (*a, 0)]; T += [(k, k + 1, k + 2), (k, k + 2, k + 3)]
        q = p
        if edge:
            q = p - edge * unit(m + np.roll(m, 1, 0)) / np.sqrt(np.maximum((1 + np.sum(m * np.roll(m, 1, 0), 1, keepdims=True)) / 2, .2))
            for i in range(n):
                j = (i + 1) % n; k = len(P); P += [(*p[i], h - edge), (*p[j], h - edge), (*q[j], h), (*q[i], h)]; a = unit(m[i] + m[i - 1]) if m[i] @ m[i - 1] > soft else m[i]; b = unit(m[i] + m[j]) if m[i] @ m[j] > soft else m[i]; N += [unit((*a, 1)), unit((*b, 1)), unit((*b, 1)), unit((*a, 1))]; T += [(k, k + 1, k + 2), (k, k + 2, k + 3)]
        self.add(P, T, N, slot)
        if caps:
            tr = geometry.tessellate_polygon([[Vector((*a, 0)) for a in p]])
            self.add([(*a, 0) for a in p], tr, [(0, 0, -1)] * n, slot); self.add([(*a, h) for a in q], tr, [(0, 0, 1)] * n, slot)
    def beam(self, prof, a, b, slot, up=Z, **k):
        with self.at(along(np.array(a, float), np.array(b, float), np.array(up, float))): self.prism(prof, float(np.linalg.norm(np.subtract(b, a))), slot, **k)
    def lathe(self, prof, slot, n=32, crease=35, part=(0, tau)):
        """Turns (radius, height) points round local z. Going up, the outside is outside. slot may be one for each stretch."""
        p = np.array(prof, float); d = np.diff(p, axis=0); m = unit(np.stack([d[:, 1], -d[:, 0]], 1)); soft = cos(math.radians(crease)); whole = part[1] - part[0] > tau - 1e-6
        t = np.linspace(part[0], part[1], n + 1); c, s = np.cos(t), np.sin(t); c[-1], s[-1] = (c[0], s[0]) if whole else (c[-1], s[-1])
        for i in range(len(d)):
            if np.linalg.norm(d[i]) < 1e-9: continue
            a = unit(m[i] + m[i - 1]) if i and m[i] @ m[i - 1] > soft else m[i]; b = unit(m[i] + m[i + 1]) if i + 1 < len(d) and m[i] @ m[i + 1] > soft else m[i]
            P = np.concatenate([np.stack([r * c, r * s, 0 * c + z], 1) for r, z in (p[i], p[i + 1])]); N = np.concatenate([np.stack([q[0] * c, q[0] * s, 0 * c + q[1]], 1) for q in (a, b)]); j = np.arange(n); k = n + 1
            self.add(P, np.concatenate([np.stack([j, j + 1, k + j + 1], 1), np.stack([j, k + j + 1, k + j], 1)]), N, slot if isinstance(slot, str) else slot[i])
    def rod(self, a, b, r, slot, n=16, edge=.0):
        L = float(np.linalg.norm(np.subtract(b, a))); e = edge or min(r * .15, .002)
        with self.at(along(np.array(a, float), np.array(b, float))): self.lathe([(0, 0), (r - e, 0), (r, e), (r, L - e), (r - e, L), (0, L)], slot, n)
    def tube(self, path, r, slot, k=12, R=0, caps=True, closed=False, wave=None):
        """A round bar or pipe along a path, without twist."""
        p = bend(path, R) if R else np.array(path, float); m = len(p); t = unit(np.roll(p, -1, 0) - np.roll(p, 1, 0)) if closed else unit(np.gradient(p, axis=0)); a = unit(np.cross(t[0], Z if abs(t[0][2]) < .9 else X)); A = []
        for i in range(m): a = unit(a - t[i] * (a @ t[i])); A.append(a)
        A = np.array(A); B = np.cross(t, A); u = np.arange(k) * tau / k; N = A[:, None] * np.cos(u)[None, :, None] + B[:, None] * np.sin(u)[None, :, None]; rr = np.full(m, r) if wave is None else r * wave(np.arange(m)); P = p[:, None] + N * rr[:, None, None]
        i, j = np.meshgrid(np.arange(m if closed else m - 1), np.arange(k), indexing='ij'); i, j = i.ravel(), j.ravel(); i1, j1 = (i + 1) % m, (j + 1) % k
        self.add(P.reshape(-1, 3), np.concatenate([np.stack([i * k + j, i1 * k + j, i1 * k + j1], 1), np.stack([i * k + j, i1 * k + j1, i * k + j1], 1)]), N.reshape(-1, 3), slot)
        if caps and not closed:
            for e, w in ((0, -t[0]), (m - 1, t[-1])): self.add(P[e], [(0, q, q + 1) for q in range(1, k - 1)], [w] * k, slot)
    def ring(self, R, r, slot, n=48, k=6, z=0): self.tube([(R * cos(tau * i / n), R * sin(tau * i / n), z) for i in range(n)], r, slot, k, closed=True)
    def sheet(self, P, slot, flip=False):
        """P[i][j]: a smooth surface."""
        P = np.asarray(P, float); a, b = P.shape[:2]; N = unit(np.cross(np.gradient(P, axis=0), np.gradient(P, axis=1))) * (-1 if flip else 1); i, j = np.meshgrid(np.arange(a - 1), np.arange(b - 1), indexing='ij'); q = (i * b + j).ravel()
        self.add(P.reshape(-1, 3), np.concatenate([np.stack([q, q + b, q + b + 1], 1), np.stack([q, q + b + 1, q + 1], 1)]), N.reshape(-1, 3), slot)
    def loft(self, rings, slot):
        """A closed skin through rings of points, with flat ends."""
        G = np.asarray(rings, float); a, k = G.shape[:2]; N = unit(np.cross(np.gradient(G, axis=0), np.roll(G, -1, 1) - np.roll(G, 1, 1))); mid = G.mean(1, keepdims=True); N = N if np.sum(N * (G - mid)) > 0 else -N; i, j = np.meshgrid(np.arange(a - 1), np.arange(k), indexing='ij'); i, j = i.ravel(), j.ravel(); j1 = (j + 1) % k
        self.add(G.reshape(-1, 3), np.concatenate([np.stack([i * k + j, i * k + k + j, i * k + k + j1], 1), np.stack([i * k + j, i * k + k + j1, i * k + j1], 1)]), N.reshape(-1, 3), slot)
        for e, o in ((0, 1), (-1, -2)): w = unit(mid[e, 0] - mid[o, 0]); self.add(G[e], [(0, q, q + 1) for q in range(1, k - 1)], [w] * k, slot)
    def leaf(self, P, t, slot):
        """A thin curved plate, seen from both sides."""
        P = np.asarray(P, float); n = unit(np.cross(np.gradient(P, axis=0), np.gradient(P, axis=1))) * t / 2; self.sheet(P + n, slot); self.sheet(P - n, slot, True); A, B = P + n, P - n
        for a, b, c in ((A[0], B[0], P[1]), (A[-1], B[-1], P[-2]), (A[:, 0], B[:, 0], P[:, 1]), (A[:, -1], B[:, -1], P[:, -2])): m = len(a); w = unit((a + b) / 2 - c); i = np.arange(m - 1); self.add(np.concatenate([a, b]), np.concatenate([np.stack([i, i + 1, m + i + 1], 1), np.stack([i, m + i + 1, m + i], 1)]), np.concatenate([w, w]), slot)
    def fold(self, w, h, pitch, deep, slot):
        """Fins: a folded sheet in local xy, folds running along y, going back from z = 0."""
        n = max(2, int(round(w / pitch))) * 2; x = np.linspace(-w / 2, w / 2, n + 1); z = np.where(np.arange(n + 1) % 2, -deep, 0.); P = np.stack([np.stack([x, x * 0 - h / 2, z], 1), np.stack([x, x * 0 + h / 2, z], 1)], 1); q = np.arange(n) * 2; f = P.reshape(-1, 3)
        self.add(f, np.concatenate([np.stack([q, q + 2, q + 3], 1), np.stack([q, q + 3, q + 1], 1)]), None, slot)
    def text(self, words, size, slot, x='CENTER', z=.0011):
        """Letters lying in local xy, just proud of what is behind them."""
        c = bpy.data.curves.new('t', 'FONT'); c.body = words; c.size = size; c.align_x = x; c.align_y = 'CENTER'; c.resolution_u = 8 if size > .09 else 5 if size > .04 else 2; c.space_character = 1.05; ob = bpy.data.objects.new('t', c); bpy.context.scene.collection.objects.link(ob)
        me = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh(); me.calc_loop_triangles(); P = np.array([v.co for v in me.vertices]); T = np.array([t.vertices for t in me.loop_triangles]); ob.to_mesh_clear(); bpy.data.objects.remove(ob); P[:, 2] = z; self.add(P, T, [(0, 0, 1)] * len(P), slot)
    # --- things you can buy ---
    def bolt(self, M, s=.01, slot='Nickel', stud=True):
        """A hex head on a washer, seen from local z. s: half the head."""
        self.stamp(BOLT(round(s, 4), slot, stud), M)
    def bolts(self, M, pts, s=.01, slot='Nickel', stud=True):
        for i, (x, y) in enumerate(pts): self.bolt(M @ move(x, y) @ turnz(i * 1.7), s, slot, stud)
    def screw(self, M, r=.006, slot='Nickel'): self.stamp(SCREW(round(r, 4), slot), M)
    def weld(self, path, r, slot, closed=False):
        """A bead with the small ripples of a hand weld."""
        p = np.array(path, float); q = np.concatenate([p, p[:1]]) if closed else p; d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]; n = max(4, int(d[-1] / .006)); s = np.linspace(0, d[-1], n, endpoint=not closed)
        self.tube(np.stack([np.interp(s, d, q[:, i]) for i in range(3)], 1), r, slot, 5, closed=closed, caps=False, wave=lambda i: 1 + .16 * np.sin(i * 2.1) + .06 * np.sin(i * .7))
    def flange(self, R, bore, t, slot, n=8, s=.009, both=False, seg=40):
        """Lies on local xy, thick from 0 to t, bolts on top."""
        e = .003; self.lathe([(bore, 0), (R - e, 0), (R, e), (R, t - e), (R - e, t), (bore, t), (bore, 0)], slot, seg); pcd = (R + bore) / 2 + .1 * (R - bore)
        for i in range(n):
            a = tau * (i + .5) / n; self.bolt(move(pcd * cos(a), pcd * sin(a), t), s)
            if both: self.bolt(move(pcd * cos(a), pcd * sin(a), 0) @ np.diag([1., -1, -1, 1]), s)
    def wheel(self, R, slot='Flame'):
        """A handwheel on local z."""
        self.ring(R, R * .1, slot, 40, 10); self.lathe([(0, -R * .16), (R * .2, -R * .16), (R * .22, R * .1), (R * .12, R * .14), (0, R * .14)], slot, 16); self.bolt(move(z=R * .14), R * .1)
        for i in range(5): t = tau * i / 5; self.tube([(cos(t) * R * s, sin(t) * R * s, z * R) for s, z in ((.12, -.02), (.4, -.1), (.7, -.08), (.98, 0))], R * .065, slot, 8)
    def valve(self, r, high, wheel, slot='Petrol', long=.2):
        """A gate valve. Pipe along local x, stem along local z."""
        for s in (-1, 1):
            with self.at(face((s * long / 2, 0, 0), (-s, 0, 0))): self.flange(r * 1.7, r * .8, .018, slot, 8, r * .14)
        with self.at(face((-long / 2 + .01, 0, 0), X)): L = long - .02; self.lathe([(r * 1.02, 0), (r * 1.02, L * .18), (r * 1.3, L * .34), (r * 1.38, L * .5), (r * 1.3, L * .66), (r * 1.02, L * .82), (r * 1.02, L)], slot, 32, 50)
        b = r * 1.3; self.lathe([(r * .85, r * .6), (r * .85, b), (r * 1.15, b), (r * 1.15, b + .012), (r * 1.15, b + .024), (r * .7, b + .024), (r * .42, b + .06), (r * .42, b + .08), (r * .3, b + .085), (r * .15, b + .085)], slot, 28)
        for i in range(6): a = tau * i / 6; self.bolt(move(r * .98 * cos(a), r * .98 * sin(a), b + .024), r * .1)
        self.rod((0, 0, b + .05), (0, 0, high + .016), r * .13, 'Nickel', 12)
        with self.at(move(z=high)): self.wheel(wheel)
    def panel(self, w, h, slot, t=.016, screws=True, handle=False, r=.005):
        """A sheet metal cover standing proud of local xy, with its fixings."""
        self.box((0, 0, t / 2 - .01), (w, h, t + .02), slot, r)
        if screws:
            nx, ny = max(2, int(w / .32) + 1), max(2, int(h / .4) + 1)
            for x in np.linspace(-w / 2 + .025, w / 2 - .025, nx):
                for y in (-h / 2 + .025, h / 2 - .025): self.screw(move(x, y, t))
            for y in np.linspace(-h / 2 + .025, h / 2 - .025, ny)[1:-1]:
                for x in (-w / 2 + .025, w / 2 - .025): self.screw(move(x, y, t))
        if handle:
            with self.at(move(*handle, t)): self.latch()
    def latch(self):
        """A quarter turn latch in its dish."""
        self.prism(rect(.036, .105, .016, 5), .004, 'Rubber', edge=.0015); self.lathe([(.013, .003), (.013, .012), (.011, .014), (0, .014)], 'Nickel', 20); self.box((0, -.018, .017), (.015, .062, .008), 'Nickel', .003)
    def pull(self, L=.14, slot='Nickel', r=.007): self.tube([(0, -L / 2, 0), (0, -L / 2, .042), (0, L / 2, .042), (0, L / 2, 0)], r, slot, 10, R=.018)
    def louvres(self, w, h, slot, pitch=.05, deep=.045, rim=.03, back='Rubber'):
        """A louvre grille in a frame, facing local z, its back at z = -deep."""
        W, H = w - 2 * rim, h - 2 * rim
        for x, y, a, b in ((0, h / 2 - rim / 2, w, rim), (0, -h / 2 + rim / 2, w, rim), (-w / 2 + rim / 2, 0, rim, H), (w / 2 - rim / 2, 0, rim, H)): self.box((x, y, -deep / 2 + .006), (a, b, deep + .012), slot, .003)
        self.slab((0, 0, -deep + .001), (W, H, .002), back); n = int(H / pitch); p = H / n; blade = fillet([(-deep + .006, p * .62), (-.002, -p * .22), (.004, -p * .34), (.006, -p * .3), (.0005, -p * .14), (-deep + .008, p * .70)], .0006, 1)
        for i in range(n):
            with self.at(face((-W / 2, -H / 2 + p * (i + .5), 0), X, Y)): self.prism([(-a, b) for a, b in blade], W, slot, 60, caps=False)
    def plate(self, w, h, back, ink, lines, border=None, t=.0025):
        """A sign plate with letters: (text, size, y)."""
        self.prism(rect(w, h, min(w, h) * .08, 4), t, back, edge=.0006)
        if border: self.frame2(w - .012, h - .012, .003, t, border)
        for words, size, y, *ink2 in lines: self.text(words, size, ink2[0] if ink2 else ink, z=t + .001)
        for x in (-1, 1): self.screw(move(x * (w / 2 - .012), 0 if h < .12 else h / 2 - .014, t), .004)
    def frame2(self, w, h, b, z, slot):
        for x, y, p, q in ((0, h / 2 - b / 2, w, b), (0, -h / 2 + b / 2, w, b), (-w / 2 + b / 2, 0, b, h - 2 * b), (w / 2 - b / 2, 0, b, h - 2 * b)): self.slab((x, y, z), (p, q, .0014), slot)
    def ladder(self, x, y0, y1, z0, z1, slot='Alloy', feet=True, step=.28):
        """Stands in the plane x = const, rungs along y."""
        for y in (y0, y1):
            self.beam(rect(.05, .014, .004, 2), (x, y, z0), (x, y, z1), slot, up=(0, 1, 0), edge=.003)
            if feet: self.box((x, y, z0 + .005), (.10 if x < 1.45 else .07, .07, .01), slot, .003); self.bolt(move(x, y + (.022 if y > (y0 + y1) / 2 else -.022), z0 + .01), .007)
        n = int((z1 - z0 - .15) / step)
        for i in range(n): z = z0 + .3 + i * step; self.rod((x, y0 - .009, z), (x, y1 + .009, z), .0125, slot, 12)
        for i in range(n):
            z = z0 + .3 + i * step
            for a in np.linspace(y0 + .04, y1 - .04, 9): self.lathe_at(face((x, a, z), Y), [(.0128, -.004), (.0142, -.002), (.0142, .002), (.0128, .004)], slot, 10)
    def lathe_at(self, M, prof, slot, n=24, **k):
        with self.at(M): self.lathe(prof, slot, n, **k)
    def conduit(self, path, r=.0125, slot='Alloy', R=.07, clips=()):
        self.tube(path, r, slot, 12, R=R)
        for c, out in clips: self.clip(c, out, r)
    def clip(self, c, out, r, axis=Z, slot='Nickel'):
        """A saddle over a pipe at c, screwed to the wall behind it."""
        with self.at(face(np.array(c, float), out, axis)):
            a = np.linspace(-.35, pi + .35, 13); self.beam_strip([(cos(t) * (r + .0015), sin(t) * (r + .0015)) for t in a], .02, slot); w = r * 1.0 + .02
            for s in (-1, 1): self.box((s * (r + .013), 0, -r + .002), (.028, .02, .003), slot, .001); self.screw(move(s * (r + .015), 0, -r + .0035), .005)
    def beam_strip(self, line, wide, slot):
        """A thin strap whose edge, drawn in local xz, is line; wide along local y."""
        p = np.array(line, float); c = p.mean(0); q = p + unit(c - p) * .0014; at = lambda a, y: np.stack([a[:, 0], a[:, 0] * 0 + y, a[:, 1]], 1); w = wide / 2
        t = np.gradient(p, axis=0); flip = np.sum((np.stack([-t[:, 1], t[:, 0]], 1)) * (p - c)) > 0      # which way is out
        self.sheet(np.stack([at(p, -w), at(p, w)], 1), slot, not flip); self.sheet(np.stack([at(q, -w), at(q, w)], 1), slot, flip); self.sheet(np.stack([at(p, -w), at(q, -w)], 1), slot, flip); self.sheet(np.stack([at(p, w), at(q, w)], 1), slot, not flip)

_made = {}
def once(f):
    def g(*a):
        if (f, a) not in _made: k = Kit(); f(k, *a); _made[f, a] = k
        return _made[f, a]
    return g
@once
def BOLT(k, s, slot, stud):
    k.lathe([(s * 1.45, 0), (s * 1.45, s * .16), (s * 1.38, s * .24), (0, s * .24)], slot, 14)
    with k.at(move(z=s * .2)): k.prism(disc(s * 1.12, 6), s * .85, slot, 20, edge=s * .13)
    if stud: k.lathe([(s * .52, s), (s * .52, s * 1.5), (s * .4, s * 1.62), (0, s * 1.62)], slot, 8)
@once
def NUT(k, s, slot):
    with k.at(move(z=-.001)): k.prism(disc(s * 1.12, 6), s * .9 + .001, slot, 20, edge=s * .14)
@once
def SCREW(k, r, slot): k.lathe([(r * 1.25, 0), (r * 1.25, r * .12), (r, r * .2), (r * .85, r * .55), (r * .45, r * .72), (0, r * .74)], slot, 10, 60)
@once
def FAN(k, R, blades, slot):
    """Pitched, swept blades on a hub. Spins about z, air goes up."""
    hub = R * .24; k.lathe([(0, -.06), (hub * .9, -.06), (hub, -.05), (hub, .045), (hub * .93, .06), (hub * .4, .075), (0, .077)], slot, 36); k.bolt(move(z=.077), .012)
    for i in range(6): a = tau * i / 6; k.bolt(move(hub * .62 * cos(a), hub * .62 * sin(a), .068), .006)
    for b in range(blades):
        rings = []
        for s in np.linspace(0, 1, 13):
            r = hub * .93 + (R - hub * .93) * s; pitch = math.radians(36 - 17 * s); wide = R * (.40 + .30 * s - .10 * s ** 4) * (1 - .22 * max(0, s - .85) / .15); sweep = .10 + .42 * s * s; loop = []
            for q in np.linspace(0, tau, 20, endpoint=False):
                u = -cos(q); th = .0045 * math.sqrt(max(0, 1 - u * u)) * (1.2 - .5 * u) * (1.7 - s); x = u * wide / 2; y = .05 * wide * (1 - u * u) + math.copysign(th, sin(q)); t = tau * b / blades + sweep + (x * cos(pitch) - y * sin(pitch)) / r; loop.append((r * cos(t), r * sin(t), x * sin(pitch) + y * cos(pitch)))
            rings.append(loop)
        k.loft(rings, slot)
@once
def GUARD(k, R, high, n, seg, slot, w):
    """Wire guard: rings and spokes, slightly domed. Rests on z = 0."""
    dome = lambda r: high * (1 - (r / R) ** 2.4)
    for r in np.linspace(R * .12, R, n): k.ring(r, w if r < R * .99 else w * 1.6, slot, max(20, int(seg * (.35 + .65 * r / R))), 5, dome(r))
    for i in range(12):
        a = tau * i / 12; k.tube([(r * cos(a), r * sin(a), dome(r) - w * 1.7) for r in np.linspace(R * .1, R, 9)], w * 1.35, slot, 5)
    k.lathe([(R * .13, high - w * 2), (R * .13, high + w), (R * .12, high + w * 1.8), (0, high + w * 1.8)], slot, 28)
    for i in range(6):
        a = tau * (i + .5) / 6; t = turnz(a); 
        with k.at(t): k.box((R + .008, 0, -.004), (.05, .026, .005), slot, .0015); k.bolt(move(R + .018, 0, -.001), .006)
@once
def STRUT(k, L, slot):
    """Slotted channel along local x, open side up, 41 mm."""
    a, t = .0205, .0025; prof = [(-a, a), (-a, -a), (a, -a), (a, a), (a - .009, a), (a - .009, a - .007), (a - .009 + t, a - .007), (a - .009 + t, a - t), (a - t, a - t), (a - t, -a + t), (-a + t, -a + t), (-a + t, a - t), (-a + .009 - t, a - t), (-a + .009 - t, a - .007), (-a + .009, a - .007), (-a + .009, a)]
    with k.at(face((-L / 2, 0, 0), X)): k.prism(prof, L, slot, 20)
def fan_deck(k, x, y, hx, hy, R, z, slot, blades, high, rings, seg, deep=.3, fan='Carbon', ring='Pearl', guard='Nickel', up=.10):
    """One bay of the top: a sheet with a round hole, the bell mouth, the fan down inside it, the guard on top."""
    n = seg * 8 // 8 // 8 * 8; t = np.arange(n) * tau / n; c, s = np.cos(t), np.sin(t); m = np.maximum(abs(c), abs(s)); r1 = R + .012
    with k.at(move(x, y, z)):
        P = np.concatenate([np.stack([r1 * c, r1 * s, 0 * c], 1), np.stack([hx * c / m, hy * s / m, 0 * c], 1)]); i = np.arange(n); j = (i + 1) % n; k.add(P, np.concatenate([np.stack([i, n + i, n + j], 1), np.stack([i, n + j, j], 1)]), [(0, 0, 1)] * 2 * n, slot)
        k.lathe([(R + .034, 0), (R + .034, .006), (R + .014, .009), (R + .010, .016), (R + .010, up - .012), (R + .022, up - .004), (R + .022, up), (R + .012, up + .004), (R + .003, up - .001), (R, up - .012), (R, -.06), (R + .03, -.13), (R + .05, -deep)], ring, n, 50)
        for i in range(12): a = tau * (i + .5) / 12; k.screw(move((R + .026) * cos(a), (R + .026) * sin(a), .0075), .005)
        k.lathe([(R + .05, -deep), (0, -deep)], 'Rubber', 24); k.stamp(FAN(R - .012, blades, fan), move(z=up - .085) @ turnz(x * 1.3 + y * 2.1))
        k.rod((0, 0, -deep + .02), (0, 0, up - .15), R * .16, 'Steel', 24, .008)
        for a in range(4): q = a * pi / 2 + .5; k.beam(rect(.03, .012, .003), (R * .12 * cos(q), R * .12 * sin(q), up - .20), ((R + .02) * cos(q), (R + .02) * sin(q), up - .20), 'Steel')
        k.stamp(GUARD(round(R + .016, 4), round(high - up - .012, 4), rings, seg, guard, .0022), move(z=up + .006))
def leg_foot(k, x, y, w, z, slot, base=.24, s=.014):
    """Base plate, anchor bolts and the weld round the leg."""
    k.box((x, y, z + .008), (base, base, .016), slot, .003); q = base / 2 - .03; k.bolts(move(x, y, z + .016), [(-q, -q), (q, -q), (q, q), (-q, q)], s); h = w / 2 + .002; k.weld([(x + a * h, y + b * h, z + .018) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], .006, slot, True)
def tie(k, a, b, slot='Nickel', r=.008):
    """A bracing rod with a turnbuckle in the middle and an eye at each end."""
    a, b = arr(*a), arr(*b); d = unit(b - a); L = np.linalg.norm(b - a); k.rod(a, b, r, slot, 10); m = (a + b) / 2
    k.lathe_at(along(m - d * .09, m + d * .09), [(r, 0), (r * 1.9, .004), (r * 1.9, .035), (r * 1.5, .04), (r * 1.5, .14), (r * 1.9, .145), (r * 1.9, .176), (r, .18)], slot, 14)
    for e, s in ((a, 1), (b, -1)): k.lathe_at(along(e, e + d * s * .1), [(r, 0), (r * 1.6, 0), (r * 1.6, .07), (r, .08)], slot, 12)
def gauge(k, r=.05):
    """A dial, facing local z."""
    k.lathe([(0, -.03), (r * .9, -.03), (r, -.026), (r, .004), (r * .94, .008), (r * .88, .004), (r * .88, .0005)], 'Nickel', 32); k.lathe([(r * .88, .0005), (0, .0005)], 'Pearl', 32)
    for i in range(11): a = math.radians(225 - 27 * i); k.box((cos(a) * r * .72, sin(a) * r * .72, .0012), (r * .16, r * .03, .0008), 'Rubber', .0002, yaw=a)
    a = math.radians(110); k.box((cos(a) * r * .28, sin(a) * r * .28, .003), (r * .8, r * .045, .001), 'Flame', .0003, yaw=a); k.lathe([(r * .08, .001), (r * .08, .005), (0, .005)], 'Rubber', 12)

# --- water tanks -----------------------------------------------------------------------------------------------------
def tank_ladder(k, wall, top, reach):
    k.ladder(1.482, -.2, .2, 0, top)
    for z in reach:
        for y in (-.2, .2): k.box(((wall + 1.482) / 2, y * 1.0, z), (1.482 - wall + .02, .036, .008), 'Alloy', .002); k.bolt(face((1.455, y, z + .004), Z), .006)
    k.rod((1.474, 0, .25), (1.474, 0, top - .05), .004, 'Nickel', 8)
    for z in (.42, 1.82, 3.22): k.box((1.480, 0, z), (.03, .05, .03), 'Honey', .005)
def water_tank(k):
    F = 'Steel'
    for x in (-.9, .9):
        for y in (-.9, .9):
            k.box((x, y, .06), (.36, .36, .12), 'Concrete', .014); leg_foot(k, x, y, .13, .12, F, .26); k.beam(rect(.13, .13, .012, 3), (x, y, .13), (x, y, 1.295), F, up=Y); k.box((x, y, 1.292), (.2, .2, .014), F, .003)
        k.beam(ibeam(.10, .14, .010, .007), (x, -1.18, 1.369), (x, 1.18, 1.369), F)
    for y in (-.9, -.45, 0, .45, .9): k.beam(ibeam(.07, .10, .007, .005), (-.896, y, 1.386), (.896, y, 1.386), F); [k.bolts(face((s * .9 - s * .0045, y, 1.386), (-s, 0, 0)), [(-.055, .0), (.055, .0)], .007) for s in (-1, 1)]
    for s in (-1, 1):                                                                # crossed ties on all four sides
        for a, b in (((-.82, s * .915, .24), (.82, s * .915, 1.2)), ((.82, s * .885, .24), (-.82, s * .885, 1.2)), ((s * .915, -.82, .24), (s * .915, .82, 1.2)), ((s * .885, .82, .24), (s * .885, -.82, 1.2))): tie(k, a, b)
    for x in (-1, 1):
        for y in (-1, 1):
            for z, w in ((.24, 1), (1.2, -1)): k.box((x * .80, y * .9, z), (.09, .010, .12), F, .003); k.box((x * .9, y * .80, z), (.010, .09, .12), F, .003); k.bolt(face((x * .795, y * .925, z + .0), (0, y, 0)), .009); k.bolt(face((x * .925, y * .795, z), (x, 0, 0)), .009)
    k.lathe([(0, 1.440), (1.352, 1.440), (1.358, 1.444), (1.358, 1.456), (1.352, 1.460), (0, 1.460)], F, 96)
    wall = 1.30; prof = [(1.345, 1.460), (1.350, 1.464), (1.350, 1.472), (1.345, 1.476), (wall + .010, 1.476), (wall, 1.486)]; z = 1.486
    for i in range(9):                                                                # pressed ribs, two to a course, a weld between courses
        c = 1.63 + i * .285
        if i in (3, 6): w = c - .1425; prof += [(wall, w - .008), (wall + .003, w - .005), (wall + .0045, w), (wall + .003, w + .005), (wall, w + .008)]
        prof += [(wall, c - .046), (wall + .003, c - .034)] + [(wall + .004 + .026 * cos(t) ** 1.4, c + .030 * sin(t)) for t in np.linspace(-1.35, 1.35, 9)] + [(wall + .003, c + .034), (wall, c + .046)]
    prof += [(wall, 4.080), (wall + .006, 4.086), (1.384, 4.086), (1.390, 4.090), (1.390, 4.134), (1.384, 4.140), (1.350, 4.140), (1.340, 4.146), (.9, 4.215), (.3, 4.275), (0, 4.290)]; k.lathe(prof, 'Alloy', 144, 50)
    for i in range(36): a = tau * (i + .5) / 36; k.bolt(move(1.370 * cos(a), 1.370 * sin(a), 4.139), .008); k.bolt(move(1.332 * cos(a), 1.332 * sin(a), 1.4755), .007)
    for i in range(12):                                                                # standing seams on the roof
        a = tau * (i + .5) / 12; k.tube([(r * cos(a), r * sin(a), h) for r, h in ((1.33, 4.149), (.9, 4.216), (.3, 4.276), (.14, 4.284))], .010, 'Alloy', 8)
    for t0, (a, b) in ((2.2, (1.49, 2.34)), (4.05, (2.35, 3.19)), (2.75, (3.20, 4.07))):  # upright welds, not in line
        k.weld([(1.3005 * cos(t0), 1.3005 * sin(t0), z) for z in np.linspace(a, b, 30) if all(abs(z - 1.63 - i * .285) > .04 for i in range(9))][:9], .004, 'Alloy')
    with k.at(move(-.55, -.42, 4.20)):                                                 # manway
        k.lathe([(.27, 0), (.27, .07), (.305, .072), (.305, .082), (.27, .084)], 'Alloy', 48); k.lathe([(.27, .085), (.30, .085), (.30, .092), (.27, .092)], 'Rubber', 48); k.lathe([(.27, .092), (.311, .092), (.314, .096), (.314, .104), (.309, .108), (.24, .112), (.21, .128), (0, .140)], 'Alloy', 48)
        for i in range(6): a = tau * i / 6; k.box((.318 * cos(a), .318 * sin(a), .098), (.05, .024, .05), 'Steel', .004, yaw=a); k.bolt(move(.322 * cos(a), .322 * sin(a), .123), .009)
        k.tube([(-.08, .05, .13), (-.08, .05, .172), (.08, .05, .172), (.08, .05, .13)], .008, 'Nickel', 10, R=.02)
    k.lathe([(.18, 4.278), (.18, 4.292), (.172, 4.298), (0, 4.300)], 'Alloy', 40); [k.bolt(move(.155 * cos(a), .155 * sin(a), 4.298), .007) for a in np.arange(8) * tau / 8]
    with k.at(move(0, 0, 4.28)): k.lathe([(.045, 0), (.045, .06), (.10, .055), (.105, .062), (.10, .085), (.06, .108), (0, .115)], 'Alloy', 32); k.lathe([(.048, .02), (.075, .02), (.075, .058)], 'Nickel', 24)
    tank_ladder(k, wall, 4.38, (1.52, 2.55, 3.55, 4.06)); [k.box((1.20, y, 1.37), (.56, .05, .010), F, .003) for y in (-.2, .2)]
    a = math.radians(246); q = arr(cos(a), sin(a), 0); p = lambda r, z: q * r + Z * z                       # overflow, down the side
    k.tube([p(1.28, 3.88), p(1.372, 3.88), p(1.372, .12), p(1.372, .12) + unit(arr(-1, -.05, 0)) * .16], .036, 'Alloy', 20, R=.055)
    for z in (1.75, 2.55, 3.4): k.clip(p(1.372, z), q, .036)
    k.lathe_at(face(p(1.30, 3.88), q), [(.036, 0), (.062, 0), (.062, .012), (.036, .014)], 'Alloy', 28)
    a = math.radians(156); q = arr(cos(a), sin(a), 0); k.tube([p(1.28, 3.98), p(1.370, 3.98), p(1.370, .03)], .024, 'Petrol', 16, R=.05)   # rising main
    for z in (1.75, 2.55, 3.4): k.clip(p(1.370, z), q, .024)
    k.lathe_at(move(*(q * 1.37)), [(.07, 0), (.07, .012), (.026, .03)], 'Rubber', 28)
    k.tube([(.35, -.25, 1.45), (.35, -.25, .42), (.35, -1.10, .42)], .057, 'Petrol', 24, R=.12)                # supply, with its valve
    with k.at(move(.35, -.25, 1.425) @ np.diag([1., -1, -1, 1])): k.flange(.105, .05, .016, 'Petrol', 8, .009)
    with k.at(frame((.35, -.62, .42), (0, 1, 0), (-1, 0, 0), Z)): k.valve(.062, .235, .085, 'Petrol', .19)
    with k.at(face((.35, -1.10, .42), -Y)): k.flange(.108, .05, .018, 'Petrol', 8, .009); k.lathe([(.05, .017), (0, .017)], 'Petrol', 24)
    k.box((.35, -.95, .03), (.2, .16, .06), 'Rubber', .008); k.beam(rect(.04, .04), (.35, -.95, .06), (.35, -.95, .365), F, up=Y); k.clip((.35, -.95, .42), Z, .057, Y)
    a = math.radians(292)                                                              # level board
    with k.at(around(a, 1.338, 2.80)):
        k.box((0, 0, 0), (.13, 2.16, .010), 'Pearl', .003)
        for i in range(41): b = i % 5 == 0; k.slab((.038 - (.012 if b else .004), -1.0 + i * .05, .0055), (.044 if b else .024, .005 if b else .003, .0016), 'Rubber')
        for i in range(9):
            with k.at(move(-.012, -1.0 + i * .25, .005)): k.text('%.2f' % (i * .25), .026, 'Rubber')
        k.tube([(-.048, -1.04, .02), (-.048, 1.04, .02)], .004, 'Nickel', 8); k.box((-.02, .38, .017), (.07, .03, .012), 'Flame', .004)
        for y in (-.9, 0, .9): k.box((0, y, -.02), (.05, .03, .04), 'Steel', .003)
        for y in (-1.05, 1.05): k.box((-.048, y, .014), (.03, .024, .03), 'Steel', .004)
    with k.at(around(math.radians(270), 1.338, 2.63)):
        k.plate(.46, .30, 'Pearl', 'Petrol', [], 'Petrol'); [k.box((x, 0, -.02), (.03, .2, .036), 'Steel', .003) for x in (-.15, .15)]
        for t, s, y, i in (('DOMESTIC WATER', .042, .085, 'Petrol'), ('TANK 2', .085, .01, 'Petrol'), ('CAPACITY 13 500 L', .026, -.065, 'Rubber'), ('CLEANED AND TESTED YEARLY', .018, -.105, 'Rubber')):
            with k.at(move(0, y)): k.text(t, s, i, z=.0035)
@once
def TANK_PANEL(k, w, h, slot):
    """A steel plate pressed into a cross with a boss in the middle. The triangles are mirrored about both middles so all four creases look alike."""
    n = 36; u = np.linspace(-.5, .5, n + 1); U, V = np.meshgrid(u, u, indexing='ij'); st = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
    def H(U, V):
        e = np.minimum((.5 - abs(U)) * w, (.5 - abs(V)) * h); d = np.minimum(abs(U - V), abs(U + V)) * min(w, h) / 1.414; r = np.hypot(U * w, V * h)
        return .022 * st(.040, .095, e) + (lambda a, b: (a + b + np.sqrt((a - b) ** 2 + .008 ** 2) - .008) / 2)(.021 * (1 - st(.0, .050, d)) * st(.095, .17, e), .031 * (1 - st(.035, .125, r)))
    q = .003; N = unit(np.stack([-(H(U + q, V) - H(U - q, V)) / (2 * q * w), -(H(U, V + q) - H(U, V - q)) / (2 * q * h), np.ones_like(U)], 2)); T = []
    for a in range(n):
        for b in range(n):
            o, p, x, y = a * (n + 1) + b, (a + 1) * (n + 1) + b, (a + 1) * (n + 1) + b + 1, a * (n + 1) + b + 1; T += [(o, p, x), (o, x, y)] if (a < n / 2) == (b < n / 2) else [(o, p, y), (p, x, y)]
    k.add(np.stack([U * w, V * h, H(U, V)], 2).reshape(-1, 3), T, N.reshape(-1, 3), slot)
def water_tank_b(k):
    F, S = 'Steel', 'Pearl'; w, h, half, z0 = .868, .93, 1.302, 1.27
    for x in (-.95, 0, .95): k.box((x, 0, .50), (.24, 2.66, 1.00), 'Concrete', .016); k.box((x, 0, 1.006), (.20, 2.62, .012), 'Rubber', .003)
    for y in (-1.2, -.4, .4, 1.2):
        k.beam(ibeam(.12, .24, .012, .008), (-1.385, y, 1.132), (1.385, y, 1.132), F)
        for x in (-.95, 0, .95): [k.bolt(move(x + s * .06, y + q * .042, 1.024), .009) for s in (-1, 1) for q in (-1, 1)]; [k.box((x, y + q * .032, 1.132), (.010, .052, .214), F, .002) for q in (-1, 1)]
    k.box((0, 0, 1.259), (2.68, 2.68, .013), F, .003)
    k.slab((0, 0, z0 + 1.4), (2.58, 2.58, 2.76), 'Rubber'); lip, t = .052, .0065
    for a in range(4):
        with k.at(turnz(a * pi / 2) @ face((half, 0, z0 + 1.5 * h), X)):
            for i in range(3):
                for j in range(3): k.stamp(TANK_PANEL(w - .004, h - .004, S), move((i - 1) * w, (j - 1) * h))
            for i in range(-1, 3):                                                   # flanges turned out and bolted through, a gasket between
                x = (i - .5) * w; ends = i in (-1, 2)
                if not ends:
                    for s in (-1, 1): k.box((x + s * (.002 + t / 2), 0, lip / 2), (t, 3 * h, lip), S, .0015)
                    k.slab((x, 0, lip / 2 - .003), (.0035, 3 * h - .01, lip - .008), 'Rubber')
                    for j in range(3):
                        for b in np.linspace(-.39, .39, 6): [k.stamp(NUT(.008, 'Nickel'), face((x + s * (.002 + t), (j - 1) * h + b * h, lip * .56), (s, 0, 0), Y)) for s in (-1, 1)]
            for j in range(4):
                y = (j - 1.5) * h
                for s in ((1,) if j == 0 else (-1,) if j == 3 else (-1, 1)): [k.box(((i - 1) * w, y + s * (.002 + t / 2), lip / 2), (w - .022, t, lip), S, .0015) for i in range(3)]
                if 0 < j < 3: k.slab((0, y, lip / 2 - .003), (3 * w - .02, .0035, lip - .008), 'Rubber')
                for i in range(3):
                    for b in np.linspace(-.39, .39, 6): [k.stamp(NUT(.008, 'Nickel'), face(((i - 1) * w + b * w, y + s * (.002 + t), lip * .56), (0, s, 0), Z)) for s in ((1,) if j == 0 else (-1,) if j == 3 else (-1, 1))]
        with k.at(turnz(a * pi / 2)): k.beam(angle(.075, .075, .007), (half + .058, half + .058, z0), (half + .058, half + .058, z0 + 3 * h + .01), F, up=(0, -1, 0)); [k.bolt(face((half + .058, half - .0, z0 + z), X), .009) for z in np.arange(.12, 2.8, .31)]
    top = z0 + 3 * h
    for i in range(3):                                                                # roof panels, domed so water runs off
        for j in range(3):
            u = np.linspace(-.5, .5, 15); U, V = np.meshgrid(u, u, indexing='ij'); H = .012 + .045 * (1 - (2 * U) ** 4) * (1 - (2 * V) ** 4)
            with k.at(move((i - 1) * .885, (j - 1) * .885, top)): k.sheet(np.stack([U * .879, V * .879, H], 2), S); k.box((0, 0, .004), (.881, .881, .016), S, .002)
    for s in (-.4425, .4425):
        k.box((s, 0, top + .022), (.05, 2.70, .012), S, .003); k.box((0, s, top + .025), (2.70, .05, .012), S, .003)
        for b in np.arange(-1.25, 1.3, .18): k.bolt(move(s, b, top + .028), .007); k.bolt(move(b, s, top + .031), .007)
    with k.at(move(.885, -.885, top + .03)):                                            # square hatch by the ladder, padlocked
        k.box((0, 0, .04), (.62, .62, .08), S, .006); k.box((0, 0, .092), (.67, .67, .016), S, .006); k.box((0, 0, .105), (.40, .40, .014), S, .006)
        for y in (-.2, .2): k.rod((-.345, y - .05, .09), (-.345, y + .05, .09), .010, 'Nickel', 14); k.box((-.30, y, .102), (.09, .06, .005), 'Nickel', .002)
        k.box((.342, 0, .07), (.008, .05, .07), 'Nickel', .002); k.box((.356, 0, .045), (.016, .036, .034), 'Honey', .004); k.tube([(.356, -.011, .06), (.356, -.011, .082), (.356, .011, .082), (.356, .011, .06)], .003, 'Nickel', 8, R=.01)
        with k.at(face((0, -.1, .112), Z)): k.tube([(-.07, 0, 0), (-.07, 0, .035), (.07, 0, .035), (.07, 0, 0)], .007, 'Nickel', 10, R=.018)
    for x, y in ((-.885, .885), (-.885, -.885)):                                       # vents with insect mesh
        with k.at(move(x, y, top + .055)): k.lathe([(.085, 0), (.085, .012), (.055, .016), (.055, .09), (.12, .078), (.128, .084), (.125, .10), (.08, .135), (0, .148)], S, 36); [k.ring(.062 + .0, .0015, 'Nickel', 28, 5, .03 + i * .009) for i in range(6)]
    tank_ladder(k, half + .05, top + .31, (z0 + h, z0 + 2 * h, z0 + 3 * h - .02))
    y = -half - .064                                                                  # outlet, drain and overflow on the front
    with k.at(face((-.534, -half - .020, z0 + .23), -Y)): k.flange(.095, .03, .016, F, 8, .008)
    k.tube([(-.534, -1.28, z0 + .23), (-.534, y - .0, z0 + .23), (-.534, y, .05)], .038, 'Petrol', 20, R=.045); k.lathe_at(move(-.534, y, 0), [(.045, 0), (.045, .010), (.038, .03)], 'Rubber', 28)
    for z in (.95, .30): k.lathe_at(move(-.534, y, z), [(.038, 0), (.048, .002), (.048, .05), (.038, .052)], 'Petrol', 24)
    k.lathe_at(move(-.534, y, .55), [(.038, 0), (.052, .004), (.052, .024), (.046, .03), (.046, .10), (.052, .106), (.052, .126), (.038, .13)], 'Nickel', 8, crease=10); k.box((-.534, y - .0, .69), (.018, .018, .02), 'Nickel', .003); k.box((-.46, y - .005, .615), (.17, .022, .008), 'Flame', .003)
    k.tube([(.45, -1.28, top - .16), (.45, y, top - .16), (.45, y, .10), (.45, y, .10)][:3], .030, 'Alloy', 18, R=.045)
    for z in (z0 + .52, z0 + 1.45, z0 + 2.3): k.box((.45, -half - .015, z), (.05, .07, .02), F, .003); k.clip((.45, y, z), -Y, .030)
    with k.at(face((0.0, -half - .066, z0 + 1.62 * h), -Y)):
        k.plate(.52, .36, 'Pearl', 'Petrol', [], 'Petrol'); [k.box((x, 0, -.012), (.03, .28, .024), F, .002) for x in (-.18, .18)]
        for t, s, y, i in (('FIRE AND POTABLE WATER', .031, .115, 'Petrol'), ('TANK 5', .10, .025, 'Petrol'), ('PRESSED STEEL  2.6 x 2.6 x 2.8 m', .022, -.07, 'Rubber'), ('KEEP HATCH LOCKED', .026, -.12, 'Flame')):
            with k.at(move(0, y)): k.text(t, s, i, z=.0035)

# --- chillers --------------------------------------------------------------------------------------------------------
def machine_base(k):
    F = 'Steel'
    for x in (-1.5, -.5, .5, 1.5):
        for y in (-1.04, 1.04):
            k.box((x, y, .008), (.20, .20, .016), 'Rubber', .003); k.lathe_at(move(x, y, .016), [(.075, 0), (.075, .012), (.052, .016), (.052, .05), (.045, .054), (0, .054)], 'Steel', 24); k.bolts(move(x, y, .016), [(-.082, -.082), (.082, .082), (.082, -.082), (-.082, .082)], .007)
    for s in (-1, 1): k.beam(channel(.07, .14, .008), (s * 1.75, s * 1.15, .14), (-s * 1.75, s * 1.15, .14), F); k.beam(channel(.06, .136, .008), (s * 1.75, -s * 1.142, .14), (s * 1.75, s * 1.142, .14), F)
    for s in (-1, 1):
        for x in (-1.1, 1.1): k.lathe_at(face((x, s * 1.15, .14), (0, s, 0)), [(.030, .0006), (.024, .002), (.022, .0006), (0, .0006)], 'Rubber', 24)     # lifting eyes
    k.box((0, 0, .20), (3.44, 2.24, .012), F, .003)
def insulated(k, a, b, r, slot='Rubber'):
    """A short pipe in black foam."""
    k.rod(a, b, r, slot, 28, .008)
def wire_guard(k, w, h, dx=.05, dy=.15, slot='Nickel', r=.0017):
    """Welded mesh over a coil, in local xy."""
    for x in np.linspace(-w / 2, w / 2, int(w / dx) + 1): k.tube([(x, -h / 2, 0), (x, h / 2, 0)], r, slot, 5, caps=False)
    for y in np.linspace(-h / 2, h / 2, int(h / dy) + 1): k.tube([(-w / 2, y, -r * 1.6), (w / 2, y, -r * 1.6)], r * 1.4, slot, 5, caps=False)
def coil(k, w, h):
    """A finned coil in its casing, facing local z. The mesh stands in front."""
    k.fold(w - .05, h - .06, .0062, .0055, 'Alloy'); c = .028
    for x, y, a, b in ((0, h / 2 - c / 2, w, c), (0, -h / 2 + c / 2, w, c), (-w / 2 + c / 2, 0, c, h - 2 * c), (w / 2 - c / 2, 0, c, h - 2 * c)): k.box((x, y, 0), (a, b, .035), 'Alloy', .002)
    for y in np.arange(-h / 2 + .06, h / 2 - .04, .0508): k.slab((0, y, -.0030), (w - .06, .0060, .002), 'Rubber')                # tube rows, seen between the fins
    with k.at(move(0, 0, .045)): wire_guard(k, w - .012, h - .012)
    for x in np.linspace(-w / 2 + .012, w / 2 - .012, 3):
        for y in (-h / 2 + .014, h / 2 - .014): k.lathe_at(move(x, y, .017), [(.008, 0), (.008, .026), (.012, .027), (.012, .031), (0, .032)], 'Nickel', 10)
def chiller(k):
    S = 'Pearl'; machine_base(k); lo, hi = .206, 2.030; side = 1.075
    k.slab((-.04, 0, 1.0), (3.24, 2.0, 1.55), 'Rubber')
    for x in (-1.67, -.93, .355, 1.64):
        for s in (-1, 1): k.box((x, s * (side + .005), (lo + hi) / 2), (.06, .06, hi - lo), S, .006)
    for x in (-1.68, 1.65): k.box((x, 0, hi - .03), (.04, 2.10, .06), S, .005)
    for s in (-1, 1):
        k.box((-.015, s * (side + .005), hi - .025), (3.27, .055, .05), S, .005); k.box((-.015, s * (side + .005), lo + .035), (3.27, .05, .07), S, .005)
        for x, w in ((-.2875, 1.215), (.9975, 1.215)):
            with k.at(face((x, s * (side - .015), 1.165), (0, s, 0))): coil(k, w, 1.66)
        with k.at(face((-1.30, s * (side + .008), 1.145), (0, s, 0))):                    # service end
            k.box((0, 0, -.018), (.68, 1.72, .02), 'Carbon', .002)
            with k.at(move(0, .44)): k.panel(.672, .83, S, handle=(.27, 0))
            with k.at(move(0, -.43)): k.panel(.672, .85, S, handle=(.27, .1)); [k.stamp(PRESSED(.42, S), move(-.03, -.32 + i * .045, .016)) for i in range(8)]
            with k.at(move(-.04, .62, .016)): k.plate(.30, .12, 'Petrol', 'Pearl', []); 
            with k.at(move(-.04, .635, .016)): k.text('CH - 02', .062, 'Pearl', z=.0036)
            with k.at(move(-.04, .586, .016)): k.text('AIR COOLED CHILLER  85 kW', .013, 'Pearl', z=.0036)
    with k.at(face((-1.692, 0, 1.12), -X)):                                              # electrics on the end
        k.box((0, 0, -.02), (2.04, 1.66, .02), 'Carbon', .002)
        for x, w in ((-.690, .69), (.0, .68), (.690, .69)):
            with k.at(move(x, 0)): k.panel(w, 1.64, S, screws=x != 0, handle=(.28, 0) if x == 0 else (.27, .1))
        for y in (-.62, 0, .62): k.rod((-.325, y - .045, .018), (-.325, y + .045, .018), .009, 'Nickel', 14)
        with k.at(move(0, .45, .016)):                                                  # screen, lamps, switch
            k.box((0, 0, .004), (.36, .25, .012), 'Carbon', .004); k.box((-.05, .03, .0105), (.19, .12, .004), 'Rubber', .0015); k.slab((-.05, .03, .0128), (.17, .10, .0008), 'Petrol')
            with k.at(move(-.05, .05, .0128)): k.text('LEAVING 6.7 C', .017, 'Lamp', z=.0012)
            with k.at(move(-.05, .015, .0128)): k.text('RUN  72 %', .017, 'Lamp', z=.0012)
            for i, c in enumerate(('Lamp', 'Honey', 'Flame')): k.lathe_at(move(.105, .07 - i * .045, .010), [(.013, 0), (.013, .004), (.010, .005)], 'Nickel', 18); k.lathe_at(move(.105, .07 - i * .045, .010), [(.010, .004), (.009, .009), (.005, .012), (0, .013)], c, 16, crease=60)
            for i in range(5): k.box((-.125 + i * .037, -.07, .011), (.026, .018, .006), 'Alloy', .002)
        with k.at(move(0, .13, .016)): k.box((0, 0, .003), (.12, .12, .010), 'Honey', .003); k.lathe([(.040, .007), (.040, .018), (.036, .022), (0, .022)], 'Flame', 28); k.box((0, 0, .032), (.022, .085, .024), 'Flame', .005)
        with k.at(move(0, -.10, .016)): k.plate(.24, .13, 'Honey', 'Rubber', [], 'Rubber'); k.prism([(-.095, -.035), (-.035, -.035), (-.065, .02)], .0032, 'Rubber'); k.prism([(-.066, .012), (-.060, .012), (-.064, -.002), (-.058, -.002), (-.068, -.026), (-.065, -.008), (-.072, -.008)], .0042, 'Honey')
        with k.at(move(.035, -.077, .016)): k.text('DANGER', .030, 'Rubber', z=.0036)
        with k.at(move(.035, -.115, .016)): k.text('400 V', .030, 'Rubber', z=.0036)
        with k.at(move(.675, .52, .016)): k.plate(.20, .14, 'Alloy', 'Rubber', []); [k.slab((-.03 + .0, .045 - i * .015, .0033), (.10 - .02 * (i % 3), .004, .001), 'Rubber') for i in range(7)]
    for y in (-.86, -.80, -.74): k.conduit([(-1.722, y, .205), (-1.722, y, .60), (-1.69, y, .60)], .012, 'Alloy', .03)
    with k.at(face((1.662, 0, 1.45), X)): k.louvres(2.06, 1.04, S, .062, .05, .04)      # discharge end: louvres above, pipework below
    k.slab((1.60, 0, .57), (.03, 2.06, .70), 'Carbon'); k.box((1.65, 0, .905), (.05, 2.10, .05), S, .004)
    for y, c in ((-.42, 'Petrol'), (.30, 'Petrol')):
        insulated(k, (1.55, y, .58), (1.690, y, .58), .115)
        with k.at(face((1.712, y, .58), X)): k.lathe([(.08, -.03), (.08, 0)], 'Steel', 28); k.flange(.135, .06, .018, 'Steel', 8, .010); k.lathe([(.06, .010), (0, .010)], 'Steel', 24)
        with k.at(face((1.616, y, .80), X)): k.plate(.22, .07, c, 'Pearl', []); k.text('SUPPLY 7 C' if y < 0 else 'RETURN 12 C', .026, 'Pearl', z=.0036)
    k.tube([(1.60, .78, .45), (1.70, .78, .45), (1.70, .78, .215)], .016, 'Nickel', 14, R=.035); [k.lathe_at(face((1.616, .70 + i * .12, .72), X), [(.006, 0), (.006, .045), (.010, .046), (.010, .07), (0, .072)], 'Nickel', 12) for i in range(2)]
    with k.at(face((1.70, -.80, .62), X)): gauge(k)
    k.rod((1.61, -.80, .62), (1.68, -.80, .62), .01, 'Nickel', 12)
    k.box((-.01, 0, hi + .010), (3.44, 2.24, .030), S, .006); t = hi + .0265                                                   # top tray, then the fans
    for x in (-.86, .86): fan_deck(k, x, 0, .845, 1.095, .685, t, S, 5, 2.318 - t, 17, 80, deep=.02 + .24, up=.13)
    k.box((0, 0, t + .010), (.022, 2.19, .022), S, .004)
    for x in (-1.6, 1.6):
        for y in (-.98, .98):                                                         # lifting lugs
            with k.at(face((x, y, t), (0, 1, 0))): k.prism(fillet([(-.04, 0), (.04, 0), (.025, .065), (-.025, .065)], .012, 3), .010, 'Steel', edge=.002); k.rod((0, .04, -.0006), (0, .04, .0106), .012, 'Rubber', 16, .0002); k.ring(.013, .003, 'Nickel', 20, 6, .010)
@once
def PRESSED(k, w, slot):
    """A louvre punched out of sheet metal."""
    n = 9; q = np.linspace(0, 1, n); P = [[(x, y, z * min(1, (1 - abs(2 * x / w)) * 9)) for y, z in ((.017, 0), (.011, .004), (.002, .009), (-.008, .012), (-.0085, .002))] for x in np.linspace(-w / 2, w / 2, 41)]; k.sheet(np.array(P), slot, True)
def chiller_b(k):
    S = 'Petrol'; W = 'Pearl'; machine_base(k); lo, mid, hi, side = .206, .98, 2.03, 1.08
    for x in (-1.69, -.575, .575, 1.69):
        for s in (-1, 1): k.beam(rect(.07, .07, .006, 3), (x, s * 1.07, lo), (x, s * 1.07, mid), S, up=Y); k.box((x, s * 1.07, lo + .006), (.13, .11, .012), S, .003); k.bolts(move(x, s * 1.07, lo + .012), [(-.05, 0), (.05, 0)], .008)
    for s in (-1, 1): k.box((0, s * 1.07, mid + .035), (3.45, .07, .07), S, .006)
    for x in (-1.69, -.575, .575, 1.69): k.box((x, 0, mid + .03), (.07, 2.07, .06), S, .006)
    # three V shaped coils, their long edges across the machine
    a0, a1, z0, z1 = .075, .520, mid + .075, hi - .02
    for cx in (-1.15, 0, 1.15):
        for s in (-1, 1):
            p, q = arr(cx + s * a0, 0, z0), arr(cx + s * a1, 0, z1); L = np.linalg.norm(q - p); out = unit(np.cross(q - p, Y) * (1 if s > 0 else -1)); up = unit(q - p)
            for o, d in ((out, .026), (-out, .026)):
                with k.at(face((p + q) / 2 + o * d, o, up) @ turnz(pi / 2)): k.fold(L - .04, 2.06, .0095, .0050, 'Alloy')            # flat tubes, one above the other
            for y in (-1.045, 1.045): k.rod(p + Y * y + up * .01, q + Y * y - up * .01, .021, 'Alloy', 18, .006); k.tube([p + Y * y + up * .12, p + Y * y * .955 + up * .12 + out * .05, p + Y * y * .955 + out * .05 - Z * .20], .011, 'Nickel', 10, R=.03)
            for y in (-.52, 0, .52): k.box(tuple((p + q) / 2 + Y * y), (.066, .016, L), 'Alloy', .002, pitch=s * math.atan2(a1 - a0, z1 - z0))
        for s in (-1, 1):                                                             # the panel that closes each V
            with k.at(face((cx, s * 1.072, 0), (0, s, 0))): k.prism(fillet([(-a0 + .025, z0 + .005), (a0 - .025, z0 + .005), (a1 - .03, z1 - .01), (-a1 + .03, z1 - .01)], .012, 3), .016, W, edge=.003); [k.screw(move(x, z, .016)) for x, z in ((0, z0 + .05), (-.40, z1 - .06), (.40, z1 - .06), (0, z1 - .06), (-.21, z0 + .45), (.21, z0 + .45))]
            if s < 0 or cx == 0:
                with k.at(face((cx, s * 1.088, z1 - .22), (0, s, 0))): k.text('%d' % (round(cx) + 2), .16, 'Petrol', z=.0014)
        k.box((cx, 0, z0 - .015), (.30, 2.10, .03), S, .004); [k.box((cx + s * (a1 - .004), 0, hi - .018), (.105, 2.13, .040), W, .004) for s in (-1, 1)]      # trough below, rail above
    # what is under them: barrel, two compressors, pipework
    with k.at(face((-1.02, .50, .60), X)):
        k.lathe([(0, -.03), (.16, -.02), (.255, .03), (.262, .06), (.262, 2.34), (.255, 2.37), (.16, 2.42), (0, 2.43)], 'Rubber', 56, 50)
        for z in (.12, .75, 1.38, 2.01, 2.30): k.lathe([(.2625, z - .012), (.2645, z - .011), (.2645, z + .011), (.2625, z + .012)], 'Alloy', 56)
    for x in (-.6, .95): k.box((x, .50, .29), (.10, .46, .16), 'Steel', .005); k.box((x, .50, .375), (.12, .36, .02), 'Rubber', .004)
    for y in (.30, .70):
        z = .60; insulated(k, (1.30, y, z), (1.67, y, z), .085)
        with k.at(face((1.705, y, z), X)): k.lathe([(.06, -.05), (.06, 0)], 'Steel', 24); k.flange(.11, .05, .018, 'Steel', 8, .009); k.lathe([(.05, .010), (0, .010)], 'Steel', 24)
    for x in (-.62, .42):
        with k.at(face((x, -.42, .56), X)):
            k.lathe([(0, 0), (.10, 0), (.13, .012), (.155, .014), (.155, .036), (.135, .038), (.135, .30), (.17, .302), (.17, .345), (.150, .347), (.150, .60), (.165, .602), (.165, .635), (.12, .66), (.06, .675), (0, .678)], 'Petrol', 44)
            for i in range(10): a = tau * i / 10; k.bolt(move(.158 * cos(a), .158 * sin(a), .345), .008); 
            for i in range(14): a = tau * i / 14; k.box((.150 * cos(a), .150 * sin(a), .47), (.03, .008, .24), 'Petrol', .003, yaw=a)
        k.box((x + .47, -.42, .765), (.19, .20, .13), 'Carbon', .008); k.box((x + .47, -.42, .835), (.21, .22, .014), 'Carbon', .005); k.box((x + .15, -.42, .32), (.12, .26, .23), 'Steel', .005); k.box((x + .50, -.42, .32), (.12, .26, .23), 'Steel', .005)
        k.tube([(x + .16, -.42, .66), (x + .16, -.42, .88), (x + .16, .10, .88), (x + .16, .34, .74)], .045, 'Rubber', 20, R=.09); k.tube([(x + .60, -.42, .46), (x + .60, -.75, .46), (x + .60, -.75, .92)], .028, 'Nickel', 18, R=.07); k.rod((x + .60, -.75, .56), (x + .60, -.75, .70), .05, 'Honey', 24, .012)
    k.rod((1.40, -.60, .215), (1.40, -.60, .86), .10, 'Petrol', 32, .02); k.tube([(1.40, -.60, .84), (1.40, -.60, .92), (1.10, -.60, .92), (1.10, -.42, .72)], .025, 'Nickel', 16, R=.05)
    k.box((-1.42, 0, .59), (.52, 2.02, .76), S, .006)                                      # electrics
    for i, y in enumerate((-.68, 0, .68)):
        with k.at(face((-1.684, y, .59), -X)):
            k.panel(.655, .735, W, screws=False, handle=(.27 , -.02)); [k.rod((-.325, q - .035, .012), (-.325, q + .035, .012), .009, 'Nickel', 14) for q in (-.25, .25)]
            if i == 1:
                with k.at(move(-.03, .16, .016)): k.plate(.34, .20, 'Petrol', 'Pearl', [])
                with k.at(move(-.03, .19, .016)): k.text('CH - 05', .075, 'Pearl', z=.0036)
                with k.at(move(-.03, .115, .016)): k.text('STARTS WITHOUT WARNING', .019, 'Honey', z=.0036)
                with k.at(move(-.03, -.12, .016)): k.box((0, 0, .003), (.12, .12, .010), 'Honey', .003); k.lathe([(.040, .007), (.040, .012), (0, .012)], 'Flame', 28); k.box((0, 0, .016), (.022, .085, .014), 'Flame', .004)
            else:
                [k.stamp(PRESSED(.40, W), move(-.04, -.28 + j * .045, .016)) for j in range(5)]
                with k.at(move(-.04, .22, .016)): k.plate(.20, .11, 'Honey', 'Rubber', [], 'Rubber'); 
                with k.at(move(-.04, .235, .016)): k.text('DANGER', .034, 'Rubber', z=.0036)
                with k.at(move(-.04, .195, .016)): k.text('400 V', .030, 'Rubber', z=.0036)
    with k.at(face((-1.15, -1.078, .60), -Y)): gauge(k, .055); 
    k.box((-1.15, -1.032, .60), (.03, .05, .03), 'Nickel', .004)
    k.box((0, 0, hi + .010), (3.44, 2.24, .036), W, .006); t = hi + .0295
    for x in (-1.147, 0, 1.147):
        for y in (-.553, .553): fan_deck(k, x, y, .5665, .546, .435, t, W, 5, 2.318 - t, 12, 56, deep=.135, up=.12, ring='Pearl')
    for x in (-.5735, .5735): k.box((x, 0, t + .006), (.016, 2.18, .014), W, .003)
    k.box((0, 0, t + .006), (3.40, .016, .0135), W, .003)

# --- the room at the top of the stairs ------------------------------------------------------------------------------
def waves(x, y, z): return .0011 * (np.sin(x * 5.1 + 1.3 * np.sin(z * 3.7) + y * 4.3) + np.sin(z * 6.3 + 1.7 * np.sin(x * 2.9 + y * 3.1)) + .6 * np.sin(x * 13.7 + z * 11.1 + y * 9))
def render(k, M, w, h, holes=(), slot='Pearl', cell=.045):
    """A plastered wall in local xy, x from -w/2 to w/2, y from 0 to h. Very slightly uneven, dead flat at its edges. holes: x0, x1, y0, y1."""
    xs = sorted({-w / 2, w / 2, *[v for q in holes for v in q[:2]]}); ys = sorted({0, h, *[v for q in holes for v in q[2:]]})
    with k.at(M):
        for x0, x1 in zip(xs, xs[1:]):
            for y0, y1 in zip(ys, ys[1:]):
                if any(q[0] <= x0 and x1 <= q[1] and q[2] <= y0 and y1 <= q[3] for q in holes): continue
                nx, ny = max(1, round((x1 - x0) / cell)), max(1, round((y1 - y0) / cell)); U, V = np.meshgrid(np.linspace(x0, x1, nx + 1), np.linspace(y0, y1, ny + 1), indexing='ij')
                def H(U, V):
                    e = np.minimum(np.minimum(U + w / 2, w / 2 - U), np.minimum(V, h - V))
                    for q in holes: e = np.minimum(e, np.hypot(np.maximum(np.maximum(q[0] - U, U - q[1]), 0), np.maximum(np.maximum(q[2] - V, V - q[3]), 0)))
                    P = np.stack([U, V, U * 0], 2) @ M[:3, :3].T + M[:3, 3]; return waves(P[..., 0], P[..., 1], P[..., 2]) * np.clip(e / .12, 0, 1) ** 2 * 1.0
                d = .004; N = unit(np.stack([-(H(U + d, V) - H(U - d, V)) / (2 * d), -(H(U, V + d) - H(U, V - d)) / (2 * d), np.ones_like(U)], 2)); i, j = np.meshgrid(np.arange(nx), np.arange(ny), indexing='ij'); a = (i * (ny + 1) + j).ravel(); b = ny + 1
                k.add(np.stack([U, V, H(U, V)], 2).reshape(-1, 3), np.concatenate([np.stack([a, a + b, a + b + 1], 1), np.stack([a, a + b + 1, a + 1], 1)]), N.reshape(-1, 3), slot)
def stair_room(k):
    W = 'Pearl'; hx, hy, z0, z1 = 1.588, 1.288, .15, 2.69; door = (-.5, .5, 0., 1.98); vent = (.80, 1.40, 1.30, 1.95)      # openings are measured from the top of the upstand
    H = z1 - z0; front = face((0, -hy - .012, z0), -Y)
    render(k, front, 2 * hx, H, (door, vent)); render(k, face((0, hy + .012, z0), Y), 2 * hx, H); render(k, face((hx + .012, 0, z0), X), 2 * hy, H, ((-.45, .45, 1.55, 2.15),)); render(k, face((-hx - .012, 0, z0), -X), 2 * hy, H)
    for sx in (-1, 1):
        for sy in (-1, 1):                                                              # rounded corners
            t0 = math.atan2(sy, sx) - pi / 4
            with k.at(move(sx * hx, sy * hy, z0)): k.lathe([(.012, 0), (.012, H)], W, 6, part=(t0, t0 + pi / 2))
    # waterproof upstand all round, folded over with a metal strip
    for x0, x1 in ((-1.6, -.5), (.5, 1.6)): k.box(((x0 + x1) / 2, -1.315, .075), (x1 - x0, .05, .15), 'Concrete', .012); k.box(((x0 + x1) / 2, -1.328, .155), (x1 - x0, .035, .022), 'Alloy', .002)
    k.box((0, 1.315, .075), (3.25, .05, .15), 'Concrete', .012); k.box((0, 1.328, .155), (3.25, .035, .022), 'Alloy', .002)
    for s in (-1, 1): k.box((s * 1.612, 0, .075), (.05, 2.62, .15), 'Concrete', .012); k.box((s * 1.624, 0, .155), (.035, 2.64, .022), 'Alloy', .002); [k.screw(face((s * 1.6415, y, .155), (s, 0, 0)), .005) for y in np.arange(-1.2, 1.25, .3)]
    for x in (*np.arange(-1.5, -.5, .3), *np.arange(.6, 1.55, .3)): k.screw(face((x, -1.3455, .155), -Y), .005)
    # roof slab with a lip that makes the water drop off, and a groove behind it
    k.box((0, 0, 2.785), (3.6, 3.0, .150), 'Concrete', .012)
    for x, y, a, b in ((0, -1.44, 3.5, .035), (0, 1.44, 3.5, .035), (-1.74, 0, .035, 2.845), (1.74, 0, .035, 2.845)): k.box((x, y, 2.703), (a, b, .024), 'Concrete', .005)
    k.slab((0, 0, 2.7), (3.19, 2.59, .03), W)
    for x, y, a, b in ((0, -1.49, 3.612, .045), (0, 1.49, 3.612, .045), (-1.79, 0, .045, 2.935), (1.79, 0, .045, 2.935)): k.box((x, y, 2.856), (a, b, .014), 'Alloy', .003)
    for x, y, a, b in ((0, -1.5055, 3.614, .006), (0, 1.5055, 3.614, .006), (-1.8055, 0, .006, 3.005), (1.8055, 0, .006, 3.005)): k.box((x, y, 2.838), (a, b, .050), 'Alloy', .0015)
    # door: set back in its opening
    with k.at(front):
        d = -.16; x0, x1, y0, y1 = door
        for s in (-1, 1): k.add([(s * .5, 0, 0), (s * .5, 0, d), (s * .5, y1, d), (s * .5, y1, 0)], [(0, 1, 2), (0, 2, 3)], [(-s, 0, 0)] * 4, W)
        k.add([(-.5, y1, 0), (.5, y1, 0), (.5, y1, d), (-.5, y1, d)], [(0, 1, 2), (0, 2, 3)], [(0, -1, 0)] * 4, W)
        for s in (-1, 1): k.tube([(s * .5, 0, -.004), (s * .5, y1, -.004)], .006, W, 8); k.beam(fillet([(0, 0), (.055, 0), (.055, .05), (.035, .05), (.035, .10), (0, .10)], .003, 2) * [s, 1], (s * .5, -.02, d), (s * .5, y1, d), 'Steel', up=Z)
        k.box((0, y1 - .0275, d + .05), (.90, .055, .10), 'Steel', .003); k.box((0, -.055, -.095), (1.0, .06, .21), 'Concrete', .008); k.box((0, -.020, d + .05), (.90, .014, .09), 'Alloy', .004)
        leaf = d + .070                                                                # front of the leaf
        k.box((0, (y1 - .06) / 2 - .008, leaf - .0225), (.882, y1 - .066, .045), 'Petrol', .004)
        for x, y, a, b in ((0, 1.36, .62, .82), (0, .50, .62, .62)):                       # pressed fields, so light runs along them
            w, h = a, b
            for xx, yy, p, r in ((x, y + h / 2, w + .012, .012), (x, y - h / 2, w + .012, .012), (x - w / 2, y, .012, h - .012), (x + w / 2, y, .012, h - .012)): k.box((xx, yy, leaf), (p, r, .007), 'Petrol', .003)
        with k.at(move(0, .11, leaf)): k.prism(rect(.84, .17, .006, 2), .0018, 'Nickel', edge=.0006); [k.screw(move(x, y, .0018), .0045) for x in (-.40, -.13, .13, .40) for y in (-.07, .07)]
        for y in (.28, .98, 1.68): k.rod((-.443, y - .055, leaf + .008), (-.443, y + .055, leaf + .008), .0085, 'Nickel', 16); k.rod((-.443, y - .0015, leaf + .008), (-.443, y + .0015, leaf + .008), .0092, 'Rubber', 16)
        with k.at(move(.375, .95, leaf)):                                                # handle on its plate
            k.prism(rect(.05, .23, .010, 4), .008, 'Nickel', edge=.002); k.lathe_at(move(0, .045), [(.013, .008), (.013, .03), (.010, .034), (.010, .055)], 'Nickel', 22); k.tube([(0, .045, .034), (0, .045, .058), (-.125, .045, .058), (-.125, .045, .030)], .0085, 'Nickel', 14, R=.014); k.lathe_at(move(0, -.055), [(.012, .008), (.012, .0125), (.010, .014), (0, .014)], 'Nickel', 22); k.slab((0, -.057, .0145), (.002, .010, .001), 'Rubber'); [k.screw(move(0, y, .008), .004) for y in (-.10, .10)]
        with k.at(move(-.20, y1 - .135, leaf)):                                            # closer and its folding arm
            k.box((0, 0, .028), (.27, .062, .056), 'Alloy', .008); k.lathe_at(face((.07, .031, .028), Y, Z), [(.014, 0), (.014, .012), (0, .012)], 'Steel', 16); a, b, c = arr(.07, .046, .028), arr(.29, .050, .150), arr(.12, .052, .035); k.beam(rect(.020, .007, .002), a, b, 'Alloy', up=Y); k.beam(rect(.018, .007, .002), b + Y * .008, arr(.02, .066, .046), 'Alloy', up=Y); k.lathe_at(face(b - Y * .008, Y, Z), [(.012, 0), (.012, .022), (0, .022)], 'Steel', 16)
        with k.at(move(0, 1.44, leaf)): k.plate(.44, .26, 'Pearl', 'Flame', [], 'Flame')
        for t, s, y, c in (('NO ENTRY', .066, 1.505, 'Flame'), ('AUTHORISED PERSONS ONLY', .024, 1.435, 'Rubber'), ('STAIR 2   ROOF LEVEL', .030, 1.375, 'Petrol')):
            with k.at(move(0, y, leaf)): k.text(t, s, c, z=.0038)
        k.slab((0, 1.0, d - .02), (1.0, 2.1, .02), 'Carbon')
        # vent by the door
        cx, cy = (vent[0] + vent[1]) / 2, (vent[2] + vent[3]) / 2
        with k.at(move(cx, cy, .008)): k.louvres(.60, .65, 'Alloy', .055, .06, .035)
        k.box((cx, vent[3] + .012, .022), (.66, .012, .05), 'Alloy', .003); k.box((cx, vent[2] - .012, .018), (.64, .014, .045), 'Concrete', .004)
        # caged lamp over the door, its switch box and conduit
        with k.at(move(0, 2.27, 0)):
            k.box((0, 0, .018), (.36, .135, .036), 'Carbon', .010); k.box((0, 0, .040), (.33, .108, .012), 'Alloy', .004)
            k.loft([[(x, .042 * cos(t), .044 + max(0, .062 * sin(t))) for t in np.linspace(0, pi, 12)] + [(x, 0, .040)] for x in (-.150, -.145, .145, .150)], 'Lamp')
            for x in np.linspace(-.13, .13, 6): k.tube([(x, .058 * cos(t), .042 + .080 * sin(t)) for t in np.linspace(0, pi, 13)], .0032, 'Nickel', 7)
            for t in (.55, pi / 2, pi - .55): k.tube([(-.165, .058 * cos(t), .042), (-.165, .058 * cos(t), .042 + .080 * sin(t)), (.165, .058 * cos(t), .042 + .080 * sin(t)), (.165, .058 * cos(t), .042)], .0032, 'Nickel', 7, R=.02)
            for s in (-1, 1): k.screw(move(s * .172, .05, .036), .005); k.screw(move(s * .172, -.05, .036), .005)
        c = .0135; k.conduit([(.18, 2.27, c), (.66, 2.27, c), (.66, 1.12, c)], .0115, 'Alloy', .06)

        for p, ax in (((.42, 2.27, c), X), ((.66, 1.95, c), Y), ((.66, 1.45, c), Y)): k.clip(p, Z, .0125, ax)
        k.box((.66, 1.06, .027), (.09, .13, .054), 'Alloy', .008); k.box((.66, 1.06, .058), (.034, .055, .010), 'Carbon', .004); k.lathe_at(move(.66, 1.128, c + .004) @ face((0, 0, 0), Y, Z), [(.017, -.004), (.017, .014), (.0125, .018)], 'Alloy', 14)
    # side: a bigger louvre
    with k.at(face((hx + .012, 0, z0 + 1.85), X)):
        with k.at(move(z=.008)): k.louvres(.90, .60, 'Alloy', .055, .06, .035)
        k.box((0, .312, .022), (.96, .012, .05), 'Alloy', .003)
    # rain pipe down the front corner, with its hopper and shoe
    px, py = -1.40, -1.372
    k.tube([(px, py, 2.62), (px, py, .16), (px, py - .10, .075)], .040, 'Petrol', 24, R=.05, caps=False); k.lathe_at(move(px, py, 2.50), [(.041, 0), (.052, .006), (.075, .09), (.080, .10), (.080, .16), (.074, .163), (.070, .155), (.066, .10), (0, .08)], 'Petrol', 28)
    k.tube([(px, py - .10, .075), (px, py - .101, .0745)], .037, 'Rubber', 20)
    for z in (.62, 1.50, 2.30): k.lathe_at(move(px, py, z), [(.040, -.022), (.046, -.020), (.046, .020), (.040, .022)], 'Petrol', 24); k.box((px, -1.315, z), (.05, .05, .028), 'Petrol', .003); [k.box((px + s * .055, py, z), (.028, .010, .034), 'Petrol', .003) for s in (-1, 1)]; [k.bolt(face((px + s * .058, py - .005, z), -Y), .006) for s in (-1, 1)]
    # earth tape and a junction box on the side; number plate
    k.box((-1.604, -.85, 1.42), (.004, .025, 2.52), 'Honey', .001); [k.box((-1.608, -.85, z), (.012, .05, .02), 'Alloy', .002) for z in (.4, 1.2, 2.0)]
    with k.at(face((-1.601, .35, 1.62), -X)): k.plate(.46, .30, 'Petrol', 'Pearl', []); k.text('ST 2', .16, 'Pearl', z=.0036)
    # where water runs, the paint has flaked: small ragged chips by the shoe, on the edge of the upstand and under the vent
    g = np.random.default_rng(5)
    for x, y, wide, high, n in ((-1.33, .055, .16, .05, 26), (-1.44, .05, .05, .04, 6), (.62, .03, .25, .02, 9), (1.10, 1.245, .22, .020, 10)):
        for _ in range(n):
            q = abs(g.normal(0, .5)); z = .003 + .013 * g.random() ** 3 * (1 if q < .7 else .5); a = np.linspace(0, tau, 22, endpoint=False); e = 1 + .22 * np.sin(2 * a + g.uniform(0, 6)) + .16 * np.sin(5 * a + g.uniform(0, 6)) + .10 * g.uniform(-1, 1, 22)
            with k.at(front @ move(x + wide * g.uniform(-1, 1) * .8, max(.012, y + high * g.normal(0, .8)), .0004 + .0003 * g.random())): k.prism(np.stack([z * 1.5 * e * np.cos(a), z * e * np.sin(a)], 1), .0011, 'Concrete', 60, edge=.0005)

# --- pipes along an edge ---------------------------------------------------------------------------------------------
def jacket(k, x0, x1, y, z, r, lap, bare, clear=()):
    """Foam in a bright metal jacket: lapped every metre, banded, sealed with a cone where it stops."""
    with k.at(face((x0, y, z), X)):
        L = x1 - x0; n = max(1, round(L / 1.0)); d = L / n; c = .05
        k.lathe([(bare, 0), (r - .018, 0), (r - .014, .001), (r, c)], 'Alloy', 48); k.lathe([(r, L - c), (r - .014, L - .001), (r - .018, L), (bare, L)], 'Alloy', 48)
        for i in range(n):
            a, b = i * d + (c if i == 0 else 0), (i + 1) * d - (c if i == n - 1 else 0); k.lathe([(r, a), (r, b - .055 if i < n - 1 else b)] + ([(r + .0015, b - .050), (r + .0045, b - .042), (r + .0045, b - .036), (r + .002, b - .028), (r + .002, b), (r, b + .0004)] if i < n - 1 else []), 'Alloy', 64, 60)
            for s in np.linspace(a + .06, b - .09, 3):
                if any(abs(x0 + s - q) < .26 for q in clear): continue
                k.lathe([(r, s - .0095), (r + .0022, s - .009), (r + .0022, s + .009), (r, s + .0095)], 'Nickel', 64); t = lap + .5; k.stamp(BUCKLE(), around(t, r + .002, s) )
        t = lap; k.tube([((r + .0004) * cos(t), (r + .0004) * sin(t), z) for z in (c, L - c)], .0028, 'Alloy', 6)
        for s in (q for q in np.arange(.12, L - .08, .15) if all(abs(x0 + q - c) > .25 for c in clear)): k.screw(around(t - .012 / r, r - .0003, s), .0042)
@once
def BUCKLE(k): k.box((0, 0, .003), (.030, .024, .006), 'Nickel', .0015); k.box((.022, 0, .002), (.016, .017, .004), 'Nickel', .001)
def end_flange(k, y, z, R, bore, slot):
    """Blank ends. Two copies 10 m apart meet face to face, with half a gasket each."""
    for s in (-1, 1):
        with k.at(face((s * 4.998, y, z), (-s, 0, 0))): k.flange(R, bore, .020, slot, 8, R * .062); k.lathe([(bore, .0), (0, .0)], slot, 32)
        with k.at(face((s * 4.998, y, z), (s, 0, 0))): k.lathe([(R - .010, 0), (R - .010, .002), (0, .002)], 'Rubber', 40)
def flow(k, x, y, z, r, words):
    """A colour band and a flow arrow with its name, bent round the pipe."""
    with k.at(face((x, y, z), X)): k.lathe([(r, -.24), (r + .0012, -.2395), (r + .0012, .2395), (r, .24)], 'Petrol', 64)
    j = Kit(); j.text(words, .062, 'Pearl', z=0); j.prism([(.225, -.010), (.262, -.010), (.262, -.026), (.298, 0), (.262, .026), (.262, .010), (.225, .010)], .0005, 'Pearl'); 
    for p, n in zip(j.p, j.n):
        for q in (p,):
            q[..., 0] *= .80; a = q[..., 1] / r + math.radians(52 if r > .12 else 68); h = q[..., 2] + r + .0024; nn = np.stack([0 * a, -np.cos(a), np.sin(a)], -1); P = np.stack([x - .030 + q[..., 0], y - h * np.cos(a), z + h * np.sin(a)], -1); k.add(P.reshape(-1, 3), np.arange(P.size // 3).reshape(-1, 3), nn.reshape(-1, 3), 'Pearl')
def pipes(k):
    # big chilled water pipe, smaller one, and the red fire main
    A, B, C = (0, .42, .16, .085), (.42, .38, .11, .055), (.72, .36, .08, .0)
    y, z, r, bare = A; k.rod((-4.99, y, z), (4.99, y, z), bare, 'Petrol', 32); end_flange(k, y, z, .150, bare, 'Petrol')
    for a, b in ((-4.88, -1.37), (-.83, 4.88)): jacket(k, a, b, y, z, r, 2.45, bare, (-3.564, 1.55))
    for s in (-1, 1):                                                                 # a bolted joint
        with k.at(face((-1.10 + s * .002, y, z), (s, 0, 0))): k.flange(.150, bare, .020, 'Petrol', 8, .010)
    k.lathe_at(face((-1.102, y, z), X), [(.13, 0), (.13, .004)], 'Rubber', 40)
    k.rod((-.95, y, z), (-.95, y, z + .125), .009, 'Nickel', 12)
    with k.at(face((-.95, y - .012, z + .128), (0, -1, .35))): gauge(k, .045)
    k.rod((-1.25, y, z), (-1.25, y, z + .11), .012, 'Nickel', 14); k.lathe_at(move(-1.25, y, z + .10), [(.016, 0), (.016, .03), (.009, .034), (.009, .05), (0, .052)], 'Honey', 14); k.box((-1.225, y, z + .137), (.075, .014, .005), 'Flame', .002)
    y, z, r, bare = B; k.rod((-4.99, y, z), (4.99, y, z), bare, 'Petrol', 28); end_flange(k, y, z, .102, bare, 'Petrol')
    for a, b in ((-4.88, .90), (1.40, 4.88)): jacket(k, a, b, y, z, r, 2.2, bare, (-3.435, 3.14))
    with k.at(move(1.15, y, z)):                                                        # butterfly valve with a lever
        for s in (-1, 1):
            with k.at(face((s * .030, 0, 0), (s, 0, 0))): k.flange(.102, bare, .018, 'Petrol', 8, .009)
        k.lathe_at(face((-.028, 0, 0), X), [(bare, 0), (.088, 0), (.094, .008), (.094, .048), (.088, .056), (bare, .056)], 'Steel', 36); k.lathe([(.026, .07), (.026, .13), (.042, .132), (.042, .142), (0, .142)], 'Steel', 20); k.lathe([(.011, .14), (.011, .168), (0, .168)], 'Nickel', 14)
        with k.at(move(0, 0, .142)): k.prism(fillet([(-.05, -.045), (.05, -.045), (.05, .045), (-.05, .045)], .02, 3), .004, 'Nickel'); [k.box((.041 * cos(a), .041 * sin(a), .0045), (.012, .003, .003), 'Rubber', .0005, yaw=a) for a in np.linspace(0, pi / 2, 7)]
        k.tube([(-.015, 0, .160), (.05, 0, .160), (.10, 0, .182), (.27, 0, .182)], .0085, 'Flame', 12, R=.05); k.rod((.17, 0, .182), (.275, 0, .182), .0125, 'Rubber', 14, .004)
    y, z, r, _ = C; k.rod((-4.99, y, z), (4.99, y, z), r, 'Flame', 36); end_flange(k, y, z, .118, r * .9, 'Flame')
    for x in (-3.3, 1.65, 3.3):                                                          # grooved couplings
        with k.at(face((x, y, z), X)): k.lathe([(r, -.034), (r + .010, -.032), (r + .020, -.026), (r + .024, -.012), (r + .024, .012), (r + .020, .026), (r + .010, .032), (r, .034)], 'Flame', 40, 50)
        for s in (-1, 1): k.box((x, y + s * (r + .030), z), (.050, .050, .030), 'Flame', .008); k.bolt(move(x, y + s * (r + .036), z + .015), .009); k.bolt(move(x, y + s * (r + .036), z - .015) @ np.diag([1., -1, -1, 1]), .009)
    with k.at(move(-1.1, y, z)): k.valve(.078, .205, .080, 'Flame', .24)
    with k.at(face((-.86, y - r * .77 - .002, z + r * .77 + .006), (0, -1, 1))): k.plate(.15, .055, 'Pearl', 'Flame', []); k.text('OPEN', .032, 'Flame', z=.0036)
    k.rod((-5, .915, .2675), (5, .915, .2675), .0125, 'Alloy', 14); k.rod((-5, .882, .2675), (5, .882, .2675), .0125, 'Alloy', 14)
    for x in (-3.564, 1.55): flow(k, x, 0, .42, .16, 'CHW SUPPLY')
    for x in (-3.435, 3.14): flow(k, x, .42, .38, .11, 'CHW RETURN')
    for i in range(5):                                                                 # supports
        x = -4.4 + i * 2.2
        for yy in (-.13, .80):
            with k.at(face((x - .14, yy, 0), X)): k.prism([(-a, b) for a, b in fillet([(-.12, 0), (.12, 0), (.12, .05), (.07, .115), (-.07, .115), (-.12, .05)], .008, 2)], .28, 'Rubber', 25)
            k.box((x, yy, .119), (.12, .10, .008), 'Alloy', .002); k.rod((x, yy, .12), (x, yy, .235), .008, 'Nickel', 12); [k.bolt(move(x, yy, h), .013, stud=False) for h in (.123, .176)]
            for q in (-.09, .09): k.box((x + q, yy, .1165), (.022, .11, .004), 'Honey', .001)
        k.stamp(STRUT(1.17, 'Alloy'), move(x, .35, .2145) @ turnz(pi / 2))
        for (y, z, r, _), half in ((A, .15), (B, .13), (C, .05)):
            bot = z - r; k.box((x, y, (bot + .235) / 2 - .004), (.06, r * .9, max(.012, bot - .235 + .02)), 'Alloy', .003)
            if half > .1: k.lathe_at(face((x - half, y, z), X), [(r + .003, 0), (r + .006, 0), (r + .006, 2 * half), (r + .003, 2 * half)], 'Alloy', 28, part=saddle(face((0, 0, 0), X)))
            rr = r + (.0075 if half > .1 else .002); k.tube([(x, y - rr, .20), *[(x, y - rr * cos(t), z + rr * sin(t)) for t in np.linspace(0, pi, 19)], (x, y + rr, .20)], .0048, 'Nickel', 8)
            for s in (-1, 1): k.bolt(move(x, y + s * rr, .2352), .0095)
def saddle(M):
    """The part of a turn, seen along the pipe, that is underneath."""
    d = -Z @ M[:3, :3]; a = math.atan2(d[1], d[0]); return a - 1.15, a + 1.15

# --- mast, edge lamp, sign ------------------------------------------------------------------------------------------
def yagi(k, z, boom, half, n, yaw, tilt=False):
    """A television aerial: a boom with crossbars and a folded dipole."""
    with k.at(move(0, 0, z) @ turnz(yaw)):
        k.beam(rect(.025, .025, .003), (-boom, .062, 0), (boom, .062, 0), 'Alloy'); k.box((0, .040, 0), (.08, .030, .09), 'Steel', .005)
        for q in (-.028, .028): k.tube([(-.054, .07, q), (-.054, -.02, q), *[(.054 * -cos(t), -.02 - .034 * sin(t), q) for t in np.linspace(0, pi, 9)[1:-1]], (.054, -.02, q), (.054, .07, q)], .004, 'Nickel', 8); [k.bolt(face((s * .054, .076, q), Y), .006) for s in (-1, 1)]
        for i, x in enumerate(np.linspace(-boom + .04, boom - .03, n)):
            L = half * (1.0 - .30 * i / (n - 1))
            if i == 1: k.tube([(x, .062 + L * a, h) for a, h in ((.06, .05), (.97, .05), (.97, .014), (-.97, .014), (-.97, .05), (-.06, .05))], .006, 'Alloy', 8, R=.017); k.box((x, .062, .045), (.06, .10, .045), 'Carbon', .008); continue
            u = Z if tilt else Y; c = arr(x, .062, .016); k.rod(c - u * L, c + u * L, .005, 'Alloy', 8); k.box(tuple(c), (.022, .034, .016), 'Carbon', .003); [k.lathe_at(face(c + u * L * s, u * s), [(.0065, -.012), (.0065, .001), (0, .002)], 'Rubber', 8) for s in (-1, 1)]
        for s in (-1, 1): k.box((s * boom, .062, 0), (.006, .027, .027), 'Rubber', .002)
        k.tube([(-boom + .04 + (2 * boom - .07) / (n - 1), .062, .02), (-.25, .062, -.03), (-.08, .055, -.05), (-.045, -.045, -.22), (-.045, -.045, -.5)], .0045, 'Rubber', 8, R=.06)
def aerial(k):
    F = 'Alloy'; k.box((0, 0, .05), (.62, .62, .10), 'Concrete', .012); k.box((0, 0, .108), (.42, .42, .016), 'Steel', .003); k.bolts(move(0, 0, .116), [(a, b) for a in (-.17, .17) for b in (-.17, .17)], .016)
    k.lathe([(.0755, .116), (.0755, .5)], 'Steel', 28)
    for i in range(4):
        with k.at(turnz(i * pi / 2) @ face((0, .005, .116), -Y)): k.prism([(.072, 0), (.185, 0), (.185, .02), (.085, .26), (.072, .26)], .010, 'Steel', edge=.0015)
    k.weld([(.078 * cos(t), .078 * sin(t), .118) for t in np.linspace(0, tau, 40, endpoint=False)], .006, 'Steel', True)
    k.lathe([(.070, .116), (.070, 4.60), (.074, 4.602), (.074, 4.70), (.070, 4.702), (.057, 4.712), (.057, 8.90), (.063, 8.902), (.063, 9.0), (.058, 9.004), (.030, 9.02), (.030, 12.95), (.026, 12.96), (0, 12.96)], F, 32)
    for z in (4.63, 4.67, 8.93, 8.97): k.bolt(face(((.073 if z < 5 else .062), 0, z), X), .008); k.bolt(face((-(.073 if z < 5 else .062), 0, z), -X), .008)
    for i in range(27):                                                                # climbing pegs
        z = .75 + i * .30; s = 1 if i % 2 else -1; r = .07 if z < 4.65 else .057
        if 3.2 < z < 4.0 or any(abs(z - q) < .12 for q in (4.65, 5.5, 5.8, 6.6, 6.9, 7.7, 8.0)): continue
        k.tube([(0, s * r * .9, z), (0, s * (r + .135), z), (0, s * (r + .135), z + .03)], .0085, F, 10, R=.012); k.lathe_at(face((0, s * r, z), (0, s, 0)), [(.018, -.004), (.018, .006), (.0085, .008)], F, 14)
    yagi(k, 5.5, 1.2, .42, 11, 0); yagi(k, 5.8, 1.2, .30, 13, pi / 2, True); yagi(k, 6.6, .9, .34, 9, 0); yagi(k, 6.9, .9, .26, 10, pi / 2, True); yagi(k, 7.7, .7, .26, 8, 0); yagi(k, 8.0, .7, .20, 9, pi / 2)
    with k.at(face((.02, -.14, 3.6), (.35, -1, .08))):                                     # a small dish
        a = np.linspace(0, 1, 9); k.lathe([(.27, .075), (.262, .078), *[(.262 * (1 - t), .072 * (1 - t) ** 2) for t in a[0:]]][:-1] + [(0, 0)], 'Pearl', 48, 60); k.lathe([(0, -.012), *[(.27 * t, .075 * t * t - .012 * (1 - t)) for t in a[1:]]], 'Pearl', 48, 60)
        k.tube([(0, -.25, .06), (0, -.12, .20), (0, 0, .235)], .008, F, 10, R=.05); k.rod((0, 0, .17), (0, 0, .26), .028, 'Carbon', 20, .005); k.box((0, 0, -.05), (.09, .09, .085), 'Steel', .008); k.rod((0, 0, -.13), (0, 0, -.03), .02, 'Steel', 16)
    for z in (3.56, 3.64): k.lathe_at(move(0, 0, z), [(.070, -.012), (.077, -.011), (.077, .011), (.070, .012)], 'Steel', 28)
    for i in range(3):                                                                 # feeders, strapped to the mast
        a = math.radians(215 + i * 11); e = [(5.0, 5.9, 7.1)[i], .3]; p = lambda r, z: (r * cos(a), r * sin(a), z); k.tube([p(.063, e[0]), p(.063, 4.80), p(.080, 4.60), p(.077, .95)], .0055, 'Rubber', 8, R=.08)
    for z in (*np.arange(1.2, 4.5, .55), *np.arange(4.9, 7.2, .55)): r = .0705 if z < 4.65 else .0575; k.lathe_at(move(0, 0, z), [(r, -.004), (r + .0125, -.004), (r + .0125, .004), (r, .004)], 'Rubber', 20, part=(math.radians(185), math.radians(268))); k.ring(r + .001, .0015, 'Nickel', 24, 5, z)
    q = math.radians(226)
    with k.at(around(q, .075, .80)): k.box((0, 0, .055), (.20, .28, .11), 'Pearl', .010); k.box((0, 0, .114), (.21, .29, .010), 'Pearl', .004); [k.screw(move(x, y, .119)) for x in (-.09, .09) for y in (-.13, .13)]; k.stamp(textplate('RF 3'), move(0, .03, .119)); [k.lathe_at(face((x, -.14, .055), -Y, Z), [(.014, 0), (.014, .02), (.009, .026)], 'Rubber', 12) for x in (-.05, 0, .05)]
    with k.at(around(q, .075, .80)): [k.tube([(x, -.16, .055), (x, -.40, .055), (x, -.60, .10)], .006, 'Rubber', 8, R=.06) for x in (-.05, 0, .05)]
    k.tube([(.031, 0, 12.9), (.036, 0, 9.05), (.066, 0, 8.8), (.064, 0, 4.8), (.079, 0, 4.55), (.079, 0, .55), (.16, .0, .13)], .005, 'Honey', 8, R=.05)      # earth wire
    k.lathe([(.035, 12.92), (.055, 12.93), (.055, 12.965), (.075, 12.97), (.078, 12.975), (.078, 12.992), (.066, 12.996)], 'Steel', 28); k.lathe([(.066, 12.994), (.066, 13.08), (.055, 13.115), (.03, 13.135), (0, 13.14)], 'Lamp', 28, 60); [k.tube([(.071 * cos(a), .071 * sin(a), 12.99), (.071 * cos(a), .071 * sin(a), 13.10), (0, 0, 13.155)], .003, 'Nickel', 6, R=.05) for a in np.arange(4) * pi / 2]; k.rod((0, 0, 13.145), (0, 0, 13.21), .005, 'Nickel', 8)
@once
def textplate(k, words): k.plate(.075 + .026 * len(words), .06, 'Petrol', 'Pearl', []); k.text(words, .035, 'Pearl', z=.0036)
def roof_lamp(k):
    F = 'Carbon'; k.box((0, 0, .006), (.22, .22, .012), F, .003); k.bolts(move(0, 0, .012), [(a, b) for a in (-.085, .085) for b in (-.085, .085)], .009); k.beam(rect(.12, .12, .014, 4), (0, 0, .012), (0, 0, .90), F, up=Y)
    k.weld([(a * .062, b * .062, .014) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], .004, F, True)
    with k.at(face((0, -.06, .26), -Y)): k.prism(rect(.07, .16, .008, 3), .002, F, edge=.001); [k.screw(move(0, y, .002), .004) for y in (-.066, .066)]                       # wiring door
    with k.at(face((0, -.06, .72), -Y)): k.plate(.09, .035, 'Pearl', 'Rubber', []); k.text('L 14', .018, 'Rubber', z=.0036)
    with k.at(move(z=.885)): k.prism(rect(.165, .165, .02, 4), .018, F, edge=.004)
    for a in (-1, 1):
        for b in (-1, 1): k.beam(rect(.020, .020, .005, 3), (a * .135, b * .135, .90), (a * .135, b * .135, 1.085), F, up=Y)
    with k.at(move(z=.900)): k.prism(rect(.31, .31, .03, 5), .016, F, edge=.004)
    k.lathe([(.075, .914), (.082, .918), (.082, 1.078), (.075, 1.084)], 'Lamp', 36, 60)
    for z in (.958, 1.022):                                                        # square louvre rings throw the light down
        o, i = .156, .112; ring = [(o, z - .009), (o, z - .005), (i, z + .012), (i, z + .008), (o - .004, z - .010)]
        for s in range(4):
            with k.at(turnz(s * pi / 2)):
                for (r0, h0), (r1, h1) in zip(ring, ring[1:] + ring[:1]): P = arr((r0, -r0, h0), (r0, r0, h0), (r1, r1, h1), (r1, -r1, h1)); d = arr(h1 - h0, 0, r0 - r1); k.add(P, [(0, 1, 2), (0, 2, 3)], [unit(d)] * 4, F)
    with k.at(move(z=1.078)): k.prism(rect(.340, .340, .03, 5), .030, F, edge=.006)
    with k.at(move(z=1.106)): k.prism(rect(.27, .27, .03, 5), .022, F, edge=.010)
    for a in (-1, 1):
        for b in (-1, 1): k.screw(move(a * .148, b * .148, 1.108), .005)
def sign(k):
    S, F = 'Carbon', 'Steel'; k.add([(-4.35, -.165, 2.45), (4.35, -.165, 2.45), (4.35, -.165, 4.75), (-4.35, -.165, 4.75)], [(0, 1, 2), (0, 2, 3)], [(0, -1, 0)] * 4, 'Glow')
    lip = fillet([(-.150, 0), (.004, 0), (.004, .012), (-.010, .024), (-.040, .024), (-.044, .018), (-.110, .018), (-.114, .024), (-.150, .024)], .002, 2)                 # front frame, mitred: outside at -.150
    def side(a, b, inward):
        a, b, n = arr(*a), arr(*b), arr(*inward); d = unit(b - a); L = np.linalg.norm(b - a); p = lip; n0 = len(p); P, N, T = [], [], []; w = lambda q, e: (a + d * (q[0] + .150) if e == 0 else b - d * (q[0] + .150)) + n * (q[0] + .150) + arr(0, -1, 0) * q[1] + arr(0, -.158, 0)
        for i in range(n0):
            j = (i + 1) % n0; e = p[j] - p[i]; m = n * e[1] + arr(0, 1, 0) * e[0]; m = unit(m); c = np.mean(p, 0); m = m if (m @ (n * ((p[i] + p[j]) / 2 - c)[0] - Y * ((p[i] + p[j]) / 2 - c)[1])) > -1e9 else -m; q = len(P); P += [w(p[i], 0), w(p[i], 1), w(p[j], 1), w(p[j], 0)]; N += [m] * 4; T += [(q, q + 1, q + 2), (q, q + 2, q + 3)]
        k.add(P, T, N, S)
    side((-4.5, 0, 2.3), (4.5, 0, 2.3), (0, 0, 1)); side((-4.5, 0, 4.9), (4.5, 0, 4.9), (0, 0, -1)); side((-4.5, 0, 2.3), (-4.5, 0, 4.9), (1, 0, 0)); side((4.5, 0, 2.3), (4.5, 0, 4.9), (-1, 0, 0))
    for sx in (-1, 1):
        for sz in (-1, 1): k.box((sx * 4.428, -.1775, 3.6 + sz * 1.228), (.10, .005, .10), F, .002); [k.screw(face((sx * 4.428 + a, -.1800, 3.6 + sz * 1.228 + b), -Y), .006) for a in (-.032, .032) for b in (-.032, .032)]      # corner plates over the mitres
    for x in np.arange(-4.0, 4.1, .8): [k.screw(face((x, -.1755, z), -Y), .0055) for z in (2.375, 4.825)]
    k.box((0, -.082, 3.6), (8.985, .150, 2.585), S, .004)
    for x in np.arange(-3.75, 3.8, 1.5):                                                 # back: sheets with a gap between, ribs, screws
        with k.at(face((x, -.006, 3.6), Y)): k.panel(1.488, 2.56, 'Alloy', t=.010); [k.box((q, 0, .012), (.05, 2.40, .012), 'Alloy', .005) for q in (-.38, .38)]
    for i, x in enumerate((-2.25, .75, 2.25)):                                            # drivers and their cable
        k.box((x, .028, 3.95), (.34, .05, .16), 'Carbon', .006); [k.box((x - .12 + q * .03, .056, 3.95), (.006, .012, .14), 'Carbon', .002) for q in range(9)]; k.tube([(x, .025, 3.87), (x, .025, 3.05), (3.2, .025, 3.05)], .007, 'Rubber', 8, R=.05)
    k.box((3.32, .045, 3.05), (.24, .085, .32), 'Pearl', .008); k.stamp(textplate('SIGN 1'), face((3.32, .0885, 3.10), Y)); k.conduit([(3.32, .045, 2.90), (3.32, .045, 2.45), (3.40, .20, 2.30), (3.40, .20, .02)], .0125, 'Alloy', .05)
    for x in (-3.5, 0, 3.5):
        k.box((x, .295, .009), (.34, .20, .018), F, .003); k.bolts(move(x, .295, .018), [(a, b) for a in (-.135, .135) for b in (-.07, .07)], .014); k.beam(rect(.14, .14, .012, 3), (x, .30, .018), (x, .30, 4.78), F, up=Y); k.box((x, .30, 4.782), (.15, .146, .008), F, .002); k.weld([(x + a * .072, .30 + b * .072, .021) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], .006, F, True)
        for s in (-1, 1):
            with k.at(face((x + s * .069, .305, .018), (0, 1, 0))): k.prism([(0, 0), (-s * -.0 - s * .085, 0), (-s * .085, .02), (-s * .012, .20), (0, .20)], .010, F, edge=.001)
        for z in (2.62, 4.55): [k.box((x + s * .10, .19, z), (.012, .11, .10), F, .003) for s in (-1, 1)]; k.box((x, .236, z), (.24, .012, .12), F, .003); [k.bolt(face((x + s * .10, .243, z + q), Y), .009) for s in (-1, 1) for q in (-.035, .035)]
    for z in (2.62, 4.55): k.beam(channel(.045, .10, .007), (-4.38, .068, z), (4.38, .068, z), F, up=Z)
    for a, b in ((-3.5, 0), (0, 3.5)):                                                   # crossed bracing below the board
        for q, (p, r) in enumerate(((.32, 1.98), (1.98, .32))): k.beam(angle(.06, .06, .006), (a + .07, .285 + q * .024, p), (b - .07, .285 + q * .024, r), F, up=Y)
        k.box(((a + b) / 2, .315, 1.15), (.20, .010, .20), F, .003); [k.bolt(face(((a + b) / 2 + u, .32, 1.15 + v), Y), .010) for u, v in ((-.06, .03), (.06, -.03), (-.06, -.03), (.06, .03))]
        for x, s in ((a, 1), (b, -1)): [k.box((x + s * .12, .30, z), (.12, .010, .20), F, .003) for z in (.32, 1.98)]; [k.bolt(face((x + s * .14, .305, z + q), Y), .010) for z in (.32, 1.98) for q in (-.05, .05)]
        k.beam(rect(.08, .08, .008, 2), (a + .07, .30, 2.10), (b - .07, .30, 2.10), F)
    # gantry behind the board: open grating, toe board, rail
    g, y0, y1 = 2.255, .085, .385
    for x in np.arange(-4.44, 4.03, .0333): 
        if min(abs(x - p) for p in (-3.5, 0, 3.5)) > .08: k.slab((x, (y0 + y1) / 2, g - .015), (.004, y1 - y0, .030), 'Alloy')
        else: k.slab((x, y0 + .066, g - .015), (.004, .132, .030), 'Alloy')
    for y in (.11, .16, .21, .26, .31, .36): 
        for a, b in ((-4.44, -3.58), (-3.42, -.08), (.08, 3.42), (3.58, 4.02)): k.rod((a, y, g - .004), (b, y, g - .004), .0032, 'Alloy', 6)
    for y in (y0, y1): k.box((-.21, y, g - .012), (8.48, .006, .052), 'Alloy', .0015)
    k.box((-.21, .388, g + .055), (8.48, .005, .10), 'Honey', .0015)
    for x in (-3.5, 0, 3.5): [k.beam(channel(.03, .06, .005), (x + s * .085, .07, g - .066), (x + s * .085, .39, g - .066), F, up=Z) for s in (-1, 1)]
    for x in (-4.42, -2.6, -1.0, 1.0, 2.6, 4.0): k.tube([(x, .378, g - .05), (x, .378, g + 1.03)], .017, 'Alloy', 14); k.box((x, .378, g - .03), (.07, .016, .08), 'Alloy', .003); [k.bolt(face((x + s * .025, .386, g - .03), Y), .007) for s in (-1, 1)]
    for h in (.55, 1.05): k.tube([(-4.42, .10, g + h), (-4.42, .378, g + h), (4.0, .378, g + h), (4.0, .378, g + h)][:3], .019, 'Alloy', 16, R=.05)
    for x in (4.07, 4.45): k.beam(rect(.014, .05, .004, 2), (x, .365, 0), (x, .365, g + 1.05), 'Alloy', up=Y); k.box((x, .365, .005), (.06, .07, .010), 'Alloy', .003)
    for i in range(8): k.rod((4.065, .365, .28 + i * .28), (4.455, .365, .28 + i * .28), .0125, 'Alloy', 12)
    for z in (1.0, 2.24): k.box((3.82, .345, z), (.52, .03, .008), 'Alloy', .002)

# --- small things to dress an empty roof ---------------------------------------------------------------------------------
@once
def TRAY_CELL(k, L, W):
    """One slot of a perforated floor: a real hole in 2 mm steel."""
    a, b, c, d, t = L / 2, W / 2, L * .30, W * .14, .001; o = [(-a, -b), (a, -b), (a, b), (-a, b)]; i = [(-c, -d), (c, -d), (c, d), (-c, d)]
    for z in (-t, t): k.add([(*p, z) for p in o + i], [q for n in range(4) for q in ((n, (n + 1) % 4, 4 + (n + 1) % 4), (n, 4 + (n + 1) % 4, 4 + n))], [(0, 0, 1 if z > 0 else -1)] * 8, 'Alloy')
    for n in range(4): p, q = i[n], i[(n + 1) % 4]; m = -unit(arr(*p) + arr(*q)); k.add([(*p, -t), (*q, -t), (*q, t), (*p, t)], [(0, 1, 2), (0, 2, 3)], [(*m, 0)] * 4, 'Alloy')
def cable_tray(k):
    W, z = .40, .150; side = [(0, 0), (.0, .095), (-.004, .100), (-.016, .100), (-.018, .096), (-.016, .093), (-.006, .094), (-.004, .09), (-.0025, .0)]
    nx, ny = 72, 10
    for i in range(nx):
        for j in range(ny): k.stamp(TRAY_CELL(4 / nx, W / ny), move(-2 + (i + .5) * 4 / nx, -W / 2 + (j + .5) * W / ny, z))
    for s in (-1, 1):
        prof = [(s * -a, b) for a, b in side]
        with k.at(frame((-2, s * (W / 2 + .001), z - .001), -Y, Z, X)): k.prism([(-(s * -a) * -1 * -1, b) for a, b in side], 4, 'Alloy', 50)
        for x in (-1.93, 1.93): k.box((x, s * (W / 2 + .004), z + .048), (.14, .005, .062), 'Alloy', .0015); [k.bolt(face((x + q, s * (W / 2 + .0062), z + .048 + h), (0, s, 0)), .006) for q in (-.045, .045) for h in (-.016, .016)]          # splice plates
    r = np.random.default_rng(12); y = -.175; xs = np.linspace(-2, 2, 41)
    for i, (rad, c) in enumerate(((.017, 'Rubber'), (.017, 'Rubber'), (.012, 'Rubber'), (.012, 'Petrol'), (.012, 'Rubber'), (.021, 'Rubber'), (.021, 'Rubber'), (.009, 'Flame'), (.009, 'Rubber'), (.014, 'Rubber'))):
        y += rad; f, g, a = r.uniform(1.2, 2.6), r.uniform(0, 6), r.uniform(.003, .007); q = np.clip((2 - abs(xs)) / .3, 0, 1); lift = .002 * np.sin(xs * f * 2.1 + g) ** 2
        k.tube(np.stack([xs, y + a * np.sin(xs * f + g) * q, z + rad + .001 + lift * q], 1), rad, c, 14); y += rad + .0045
        for s in (-1, 1): k.lathe_at(face((s * 2.0, y - rad - .0045, z + rad + .001), (s, 0, 0)), [(rad * .55, .0002), (rad * .55, .0006), (0, .0006)], 'Honey' if i % 3 else 'Nickel', 12)
    for x in (-.35, -1.05, -1.6): k.tube([(x, -.182, z + .004), (x, -.17, z + .036), (x, .05, z + .046), (x, .150, z + .031), (x, .160, z + .004)], .0025, 'Pearl', 6, R=.01)
    # lid over one half, clipped on
    k.box((.93, 0, z + .1055), (1.94, W + .022, .007), 'Alloy', .002); [k.box((.93, s * (W / 2 + .0095), z + .096), (1.94, .003, .022), 'Alloy', .001) for s in (-1, 1)]; [k.box((.93, y, z + .1105), (1.90, .030, .006), 'Alloy', .0028) for y in (-.09, .09)]
    for x in (.15, .93, 1.72):
        for s in (-1, 1): k.box((x, s * (W / 2 + .013), z + .070), (.028, .006, .082), 'Nickel', .002); k.box((x, s * (W / 2 - .004), z + .1125), (.028, .040, .005), 'Nickel', .002)
    k.stamp(textplate('LV 400 V'), face((.55, 0, z + .109), Z, Y))
    for x in (-1, 1):
        for s in (-1, 1):
            with k.at(face((x - .11, s * .19, 0), X)): k.prism(fillet([(-.075, 0), (.075, 0), (.075, .035), (.045, .078), (-.045, .078), (-.075, .035)], .006, 2), .22, 'Rubber', 25)
            k.box((x, s * .19, .0805), (.09, .07, .006), 'Alloy', .0015); k.rod((x, s * .19, .08), (x, s * .19, .115), .006, 'Nickel', 10); k.bolt(move(x, s * .19, .083), .010); k.bolt(move(x, s * (W / 2 - .02), z + .001), .007)
        k.stamp(STRUT(.52, 'Alloy'), move(x, 0, .128) @ turnz(pi / 2))
    k.tube([(-2, .236, z + .03), (2, .236, z + .03)], .004, 'Honey', 8); [k.box((x, .228, z + .03), (.02, .022, .012), 'Nickel', .002) for x in (-1.5, -.5, .5, 1.5)]                             # earth wire
def kerb(k, x, y, w, h):
    """Upstand with a metal skirt that sheds water."""
    k.box((x, y, h / 2), (w, w, h), 'Concrete', .014); k.box((x, y, h + .003), (w + .03, w + .03, .010), 'Alloy', .003)
    for s in (-1, 1): k.box((x + s * (w / 2 + .013), y, h - .022), (.003, w + .029, .045), 'Alloy', .001); k.box((x, y + s * (w / 2 + .013), h - .022), (w + .023, .003, .045), 'Alloy', .001); [k.screw(face((x + s * (w / 2 + .0145), y + q, h - .02), (s, 0, 0)), .0045) for q in (-w * .33, 0, w * .33)]; [k.screw(face((x + q, y + s * (w / 2 + .0145), h - .02), (0, s, 0)), .0045) for q in (-w * .33, 0, w * .33)]
def mushroom(k, x, y, base, r, high, slot='Alloy'):
    """An extract fan under a spun cowl."""
    c = r * 1.75; top = high
    with k.at(move(x, y, base)):
        k.lathe([(r + .05, 0), (r + .05, .006), (r + .004, .012), (r, .025), (r, top * .46 - .006), (r + .006, top * .46), (r + .006, top * .46 + .012), (r, top * .46 + .018), (r, top * .62), (r + .02, top * .64), (r - .004, top * .64), (r - .004, top * .3)], slot, 56, 40)
        for i in range(8): a = tau * i / 8; k.bolt(move((r + .032) * cos(a), (r + .032) * sin(a), .006), .008)
        k.lathe([(0, top * .60), (r * .55, top * .60), (r * .55, top * .82), (0, top * .82)], 'Carbon', 28)
        k.lathe([(c - .012, top * .575), (c - .003, top * .570), (c, top * .580), (c, top * .625), (c * .985, top * .66), (c * .90, top * .77), (c * .74, top * .875), (c * .52, top * .95), (c * .28, top * .985), (c * .2, top * .99), (c * .19, top * 1.0), (0, top * 1.0)], slot, 64, 50); k.lathe([(0, top * .955), (c * .5, top * .92), (c * .86, top * .77), (c * .965, top * .65), (c - .012, top * .575)], 'Carbon', 48, 60)
        for q in np.linspace(r + .03, c - .02, 5): k.ring(q, .0018, 'Nickel', 48, 5, top * .60)
        for i in range(8): a = tau * (i + .5) / 8; k.rod((r * .99 * cos(a), r * .99 * sin(a), top * .597), ((c - .006) * cos(a), (c - .006) * sin(a), top * .597), .003, 'Nickel', 6)
        for i in range(4): a = tau * (i + .25) / 4; k.box(((r + .03) * cos(a), (r + .03) * sin(a), top * .72), (.05, .025, top * .24), slot, .003, yaw=a)
        k.bolt(move(0, 0, top * .9995), .008, stud=False); [k.screw(around(tau * (i + .5) / 6, c - .001, top * .605)) for i in range(6)]
def gooseneck(k, x, y, base, r, high, yaw, slot='Pearl'):
    """A pipe turned over so that rain cannot get in, mesh in its mouth."""
    with k.at(move(x, y, base) @ turnz(yaw)):
        R = r * 1.55; h = high - R - r; t = np.linspace(0, pi, 7)                                  # the bend is made of straight cuts, welded
        P = [(0, 0, 0), (0, 0, h)] + [(R - R * cos(a), 0, h + R * sin(a)) for a in np.linspace(0, pi, 25)[1:]] + [(2 * R, 0, h - r * .5)]; k.tube(P, r, slot, 40, caps=False)
        for a in t[1:-1]: e = arr(cos(a), 0, -sin(a)) * -1; c = arr(R - R * cos(a), 0, h + R * sin(a)); d = arr(sin(a), 0, cos(a)); M = along(c, c + d); k.weld([(M @ arr((r + .001) * cos(q), (r + .001) * sin(q), 0, 1))[:3] for q in np.linspace(0, tau, 48, endpoint=False)], .0032, slot, True)
        m = h - r * .5; k.lathe_at(move(2 * R, 0, m), [(r - .012, .010), (r - .012, -.012), (r + .010, -.012), (r + .013, -.008), (r + .013, .008), (r + .008, .012), (r, .012)], slot, 40); k.lathe_at(move(2 * R, 0, m + r * .4), [(0, 0), (r - .001, 0)], 'Rubber', 24)
        for q in np.linspace(-r, r, 11)[1:-1]: w = math.sqrt(r * r - q * q); k.tube([(2 * R + q, -w, m + .001), (2 * R + q, w, m + .001)], .0013, 'Nickel', 5, caps=False); k.tube([(2 * R - w, q, m - .0015), (2 * R + w, q, m - .0015)], .0013, 'Nickel', 5, caps=False)
        k.lathe([(r + .06, 0), (r + .06, .008), (r + .008, .010), (r + .002, .022)], slot, 40); [k.bolt(move((r + .038) * cos(a), (r + .038) * sin(a), .009), .008) for a in np.arange(6) * tau / 6 + .3]
        k.lathe_at(move(z=h * .55), [(r, -.018), (r + .004, -.017), (r + .004, .017), (r, .018)], 'Nickel', 40); k.box((0, -r - .012, h * .55), (.03, .02, .03), 'Nickel', .003); k.bolt(face((.015, -r - .012, h * .55), X), .006)
def turbine(k, x, y, base, r, high):
    """A wind driven vent: curved vanes round a ball."""
    with k.at(move(x, y, base)):
        n0 = high - 1.55 * r; k.lathe([(r * .72 + .05, 0), (r * .72 + .05, .006), (r * .72, .012), (r * .72, n0 - .03), (r * .78, n0 - .02), (r * .78, n0), (r * .70, n0 + .004)], 'Alloy', 44); [k.bolt(move((r * .72 + .032) * cos(a), (r * .72 + .032) * sin(a), .006), .007) for a in np.arange(6) * tau / 6]
        k.lathe([(0, n0 + .02), (r * .66, n0 + .02), (r * .82, n0 + .3 * r), (r * .84, n0 + .7 * r), (r * .66, n0 + 1.15 * r), (0, n0 + 1.35 * r)], 'Rubber', 28, 70)
        n = 26; S = np.linspace(0, 1, 13)
        for i in range(n):
            G = []
            for s in S:
                phi = math.radians(-52 + 112 * s); rr = r * (.985 * cos(phi) ** .8); h = n0 + r * .74 + r * .80 * sin(phi); a0 = tau * i / n + .30 * s; G.append([((rr - q * r * .15) * cos(a0 + q * .36), (rr - q * r * .15) * sin(a0 + q * .36), h) for q in (0, .12, .4, .7, 1)])
            G = np.array(G); k.leaf(G, .0014, 'Alloy')
        k.lathe([(r * .80, n0 + .010), (r * .84, n0 + .012), (r * .84, n0 + .055), (r * .80, n0 + .06)], 'Alloy', 44); t = n0 + r * 1.42; k.lathe([(r * .60, t - .012), (r * .62, t - .008), (r * .60, t + .006), (r * .40, t + .022), (r * .1, t + .034), (0, t + .035)], 'Alloy', 40, 50); k.bolt(move(z=t + .034), .009)
def vents(k):
    kerb(k, -.38, -.36, .66, .16); mushroom(k, -.38, -.36, .167, .205, .70)
    kerb(k, .42, .40, .56, .16); turbine(k, .42, .40, .167, .22, .86)
    kerb(k, -.42, .44, .44, .12); gooseneck(k, -.50, .44, .127, .085, .80, -.35)
    kerb(k, .36, -.44, .40, .12); gooseneck(k, .30, -.50, .127, .058, .56, .55, 'Petrol')
    for x, y, h in ((.02, .10, .44), (.02, .02, .36)): k.lathe_at(move(x, y, 0), [(.075, 0), (.075, .006), (.032, .02), (.027, .07), (.025, .075), (.025, h), (.021, h + .001), (.021, h - .05), (0, h - .05)], 'Rubber', 28); k.lathe_at(move(x, y, h - .02), [(.026, 0), (.050, .002), (.050, .014), (.046, .05), (.03, .07), (0, .075)], 'Pearl', 28)
    k.conduit([(-.38 + .22, -.36, .29), (-.06, -.36, .29), (-.06, -.36, .03), (-.06, -.76, .03)], .0115, 'Alloy', .05); k.box((-.135, -.36, .30), (.05, .09, .10), 'Carbon', .008); k.stamp(textplate('EF 4'), face((-.38, -.715, .075), -Y))

MODELS = {'SM_WaterTank': water_tank, 'SM_WaterTank_B': water_tank_b, 'SM_Chiller': chiller, 'SM_Chiller_B': chiller_b, 'SM_StairRoom': stair_room, 'SM_Pipes': pipes, 'SM_Aerial': aerial, 'SM_RoofLamp': roof_lamp, 'SM_Sign': sign, 'SM_CableTray': cable_tray, 'SM_Vents': vents}
def build(name):
    k = Kit(); MODELS[name](k); ob = k.to_mesh(name, SLOTS); P = np.concatenate(k.p).reshape(-1, 3); lo, hi = P.min(0), P.max(0)
    print('MODEL', name, len(ob.data.polygons), 'from', lo.round(3).tolist(), 'to', hi.round(3).tolist(), 'slots', ' '.join(m.name for m in ob.data.materials), flush=True); return ob
if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    for name in (sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else MODELS):
        ob = build(name); bpy.ops.object.select_all(action='DESELECT'); ob.select_set(True); bpy.context.view_layer.objects.active = ob
        bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + '.fbx'), use_selection=True, object_types={'MESH'}, mesh_smooth_type='FACE', add_leaf_bones=False, bake_anim=False); bpy.data.objects.remove(ob)
