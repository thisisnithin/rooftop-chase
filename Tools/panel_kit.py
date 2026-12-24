"""Builds hard, smooth things the way a car body is built. Used inside Blender by vehicle_models.py.

1. The body is one smooth field: negative inside, positive outside. Its slope gives exact normals, so reflections run clean over every panel.
2. Shapes drawn in a flat view (door, window, lamp) are cut into the skin exactly, whatever the triangles are.
3. A cut then becomes a real gap, a recess with glass in it, or a hole with something behind it.
Metres. +X is forward, +Y is left, Z is up. Only the half with y >= 0 is made; save() mirrors it."""
import math
import numpy as np

# --- curves and fields ----------------------------------------------------------------------------------------------
def curve(points, soft=.05):
    """A smooth line through (x, value) points, rounded over about soft metres. No overshoot, no kinks."""
    p = np.array(sorted(points), float); lo, hi = p[0, 0] - 1, p[-1, 0] + 1; xs = np.linspace(lo, hi, int((hi - lo) / .005) + 1)
    v = np.interp(xs, p[:, 0], p[:, 1])
    if soft > 0:
        r = int(3 * soft / .005) + 1; k = np.exp(-.5 * (np.arange(-r, r + 1) * .005 / soft) ** 2); k /= k.sum(); v = np.convolve(np.pad(v, r, mode='edge'), k, 'valid')
    return lambda x: np.interp(x, xs, v)
def smax(a, b, k): h = np.clip(k - np.abs(a - b), 0, None) / k; return np.maximum(a, b) + h * h * k * .25
def smin(a, b, k): return -smax(-a, -b, k)
def step(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def bump(x, at, wide): return np.exp(-((x - at) / wide) ** 2)
def slope(F, P, e=.0012):
    g = np.stack([F(P + d) - F(P - d) for d in np.eye(3) * e], 1); return g / np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-9)

# --- flat shapes: distance to the edge, negative inside -------------------------------------------------------------
def shape(points, r=.0):
    """A closed outline with corners rounded by r."""
    p = np.array(points, float)
    def raw(u, v, q):
        n = len(q); d = np.full(len(u), 1e9); inside = np.zeros(len(u), bool)
        for i in range(n):
            a, b = q[i], q[(i + 1) % n]; e = b - a; w = np.stack([u - a[0], v - a[1]], 1); t = np.clip((w @ e) / max(e @ e, 1e-12), 0, 1); d = np.minimum(d, np.hypot(w[:, 0] - t * e[0], w[:, 1] - t * e[1]))
            c = (a[1] > v) != (b[1] > v); inside ^= c & (u < (b[0] - a[0]) * (v - a[1]) / np.where(b[1] == a[1], 1e-12, b[1] - a[1]) + a[0])
        return np.where(inside, -d, d)
    if r <= 0: return lambda u, v: raw(u, v, p)
    # Shrink by r, then measure and give r back: every outer corner becomes a round one.
    area = np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1]); s = 1 if area > 0 else -1; q = []
    for i in range(len(p)):
        a, b, c = p[i - 1], p[i], p[(i + 1) % len(p)]; e, f = (b - a) / np.linalg.norm(b - a), (c - b) / np.linalg.norm(c - b); n, m = np.array([-e[1], e[0]]) * s, np.array([-f[1], f[0]]) * s
        h = n + m; q.append(b + h * r / max(.35, 1 + n @ m))
    q = np.array(q); return lambda u, v: raw(u, v, q) - r
def disc(x, z, r): return lambda u, v: np.hypot(u - x, v - z) - r

# --- the skin -------------------------------------------------------------------------------------------------------
class Skin:
    def __init__(self, F, lo, hi, spine, cell=.022):
        """F: the field. lo, hi: a box around it. spine: (x from, x to, z), a line inside it from which every part of the surface can be seen."""
        self.F = F; pts, tri, seen = [], [], {}
        def vert(p):
            k = tuple(np.round(p, 5)); i = seen.get(k)
            if i is None: i = seen[k] = len(pts); pts.append(p)
            return i
        lo, hi = np.array(lo, float), np.array(hi, float)
        for ax, end in ((0, 0), (0, 1), (1, 1), (2, 0), (2, 1)):
            u, v = [i for i in range(3) if i != ax]; nu, nv = [max(2, int(round((hi[i] - lo[i]) / cell))) for i in (u, v)]; g = np.empty((nu + 1, nv + 1), int)
            for i in range(nu + 1):
                for j in range(nv + 1): p = np.empty(3); p[ax] = (lo, hi)[end][ax]; p[u] = lo[u] + (hi[u] - lo[u]) * i / nu; p[v] = lo[v] + (hi[v] - lo[v]) * j / nv; g[i, j] = vert(p)
            flip = (end == 1) ^ (ax == 1)
            for i in range(nu):
                for j in range(nv):
                    a, b, c, d = g[i, j], g[i + 1, j], g[i + 1, j + 1], g[i, j + 1]; q = ((a, b, c), (a, c, d)) if (i + j) % 2 else ((a, b, d), (b, c, d)); tri += q if flip else [t[::-1] for t in q]
        B = np.array(pts); S = np.stack([np.clip(B[:, 0], spine[0], spine[1]), np.zeros(len(B)), np.full(len(B), spine[2])], 1); a, b = np.zeros(len(B)), np.full(len(B), 1.15)
        for _ in range(34): m = (a + b) / 2; out = F(S + (B - S) * m[:, None]) > 0; b = np.where(out, m, b); a = np.where(out, a, m)
        self.P = S + (B - S) * a[:, None]; self.T = np.array(tri); self.update()
        n = np.cross(self.P[self.T[:, 1]] - self.P[self.T[:, 0]], self.P[self.T[:, 2]] - self.P[self.T[:, 0]]); wrong = np.einsum('ij,ij->i', n, self.N[self.T].sum(1)) < 0; self.T[wrong] = self.T[wrong][:, ::-1]
    def update(self): self.N = slope(self.F, self.P); self.off = np.zeros(len(self.P))
    def cut(self, g):
        """Split triangles along g(P, N) = 0, so the line runs along edges."""
        v = g(self.P, self.N); v = np.where(np.abs(v) < 2.5e-4, 0, v); T = self.T; s = np.sign(v)
        e = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1); e = e[s[e[:, 0]] * s[e[:, 1]] < 0]
        if not len(e): return
        e = np.unique(e, axis=0); t = v[e[:, 0]] / (v[e[:, 0]] - v[e[:, 1]]); new = self.P[e[:, 0]] * (1 - t)[:, None] + self.P[e[:, 1]] * t[:, None]
        f = self.F(new); n = slope(self.F, new); mid = np.abs(new[:, 1]) < 1e-6; near = np.abs(f) < .01; new = new - n * (f * near)[:, None]; new[mid, 1] = 0
        base = len(self.P); at = {(a, b): base + i for i, (a, b) in enumerate(map(tuple, e))}; self.P = np.vstack([self.P, new]); self.N = np.vstack([self.N, slope(self.F, new)]); self.off = np.zeros(len(self.P)); out = []
        hit = np.any(s[T] > 0, 1) & np.any(s[T] < 0, 1); keep = T[~hit]
        for tri in T[hit]:
            ring = []
            for i in range(3):
                a, b = int(tri[i]), int(tri[(i + 1) % 3]); ring.append((a, s[a])); m = at.get((min(a, b), max(a, b)))
                if m is not None: ring.append((m, 0))
            for side in (1, -1):
                q = [i for i, k in ring if k == side or k == 0]
                if len(q) == 4 and np.linalg.norm(self.P[q[0]] - self.P[q[2]]) > np.linalg.norm(self.P[q[1]] - self.P[q[3]]): q = q[1:] + q[:1]
                out += [(q[0], q[i], q[i + 1]) for i in range(1, len(q) - 1)]
        self.T = np.vstack([keep, np.array(out, int)])
    def groove(self, g, wide=.0028, lip=.0035):
        """Cuts for a gap between two panels along g = 0: the middle, both edges, and where the edge starts to roll in."""
        self.cut(g); self.cut(lambda P, N: np.abs(g(P, N)) - wide); self.cut(lambda P, N: np.abs(g(P, N)) - wide - lip)
    def mid(self): return self.P[self.T].mean(1), self.N[self.T].mean(1)

KEEP_UV = ('Tyre', 'Rim')                         # their UV says where the axle is; everything else gets metres, seen from the side it faces most

# --- parts that are not skin ----------------------------------------------------------------------------------------
class Parts:
    """Collects triangles with a slot and a normal for every corner."""
    def __init__(self): self.p, self.n, self.s, self.uv = [], [], [], []
    def add(self, P, T, N, slot, uv=None):
        """N: one normal for each vertex, or None for flat faces."""
        P, T = np.asarray(P, float), np.asarray(T, int)
        if not len(T): return
        c = P[T]
        if N is None: n = np.cross(c[:, 1] - c[:, 0], c[:, 2] - c[:, 0]); n = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12); n = np.repeat(n[:, None], 3, 1)
        else: n = np.asarray(N, float)[T]
        self.p.append(c); self.n.append(n); self.s += [slot] * len(T) if isinstance(slot, str) else list(slot); self.uv.append(np.zeros((len(T), 3, 2)) if uv is None else np.asarray(uv, float)[T])
    def grid(self, G, slot, wrap=False, sharp=None, uv=None):
        """G[i][j]: points of a sheet. Smooth normals, except across rows where sharp says so."""
        G = np.asarray(G, float); a, b = G.shape[:2]; d = np.cross(np.gradient(G, axis=0), (np.roll(G, -1, 1) - np.roll(G, 1, 1)) if wrap else np.gradient(G, axis=1)); N = d / np.maximum(np.linalg.norm(d, axis=2, keepdims=True), 1e-12); T = []
        for i in range(a - 1):
            for j in range(b if wrap else b - 1): k = (j + 1) % b; q = (i * b + j, (i + 1) * b + j, (i + 1) * b + k, i * b + k); T += [(q[0], q[1], q[2]), (q[0], q[2], q[3])]
        self.add(G.reshape(-1, 3), T, None if sharp else N.reshape(-1, 3), slot, uv)
    def turn(self, axis_at, profile, slots, n=64, side=1):
        """Turns a profile of (radius, y) points round a line along Y: tyres, rims, discs. slots: one for each stretch. Each stretch is smooth in itself."""
        a = np.linspace(0, math.tau, n, endpoint=False); x, y0, z = axis_at
        for (r0, y1), (r1, y2), slot in zip(profile, profile[1:], slots):
            G = [[(x + r * math.cos(t), y0 + side * y, z + r * math.sin(t)) for t in a] for r, y in ((r0, y1), (r1, y2))]; dr, dy = r1 - r0, (y2 - y1); l = math.hypot(dr, dy) or 1
            P = np.array(G).reshape(-1, 3); N = np.array([(math.cos(t) * dy / l, -side * dr / l, math.sin(t) * dy / l) for _ in range(2) for t in a]); T = []
            for j in range(n): k = (j + 1) % n; T += [(j, n + j, n + k), (j, n + k, k)]
            c = P[np.array(T)]; m = np.cross(c[:, 1] - c[:, 0], c[:, 2] - c[:, 0]); flip = np.einsum('ij,ij->i', m, N[np.array(T)[:, 0]]) < 0; T = np.where(flip[:, None], np.array(T)[:, ::-1], T); self.add(P, T, N, slot)
    def block(self, c, size, slot, r=.01, yaw=0.0, pitch=0.0, roll=0.0, n=3):
        """A box with rounded edges."""
        h = np.array(size, float) / 2; r = min(r, *(h * .98)); k = 2 * n + 2; line = np.array([-1.0] * (n + 1) + [1.0] * (n + 1)); ang = np.concatenate([np.linspace(-1, 0, n + 1), np.linspace(0, 1, n + 1)])
        cy, sy, cp, sp, cr, sr = math.cos(yaw), math.sin(yaw), math.cos(pitch), math.sin(pitch), math.cos(roll), math.sin(roll); R = np.array([[cy, -sy, 0], [sy, cy, 0], [0, 0, 1]]) @ np.array([[cp, 0, sp], [0, 1, 0], [-sp, 0, cp]]) @ np.array([[1, 0, 0], [0, cr, -sr], [0, sr, cr]])
        for ax in range(3):
            u, v = [i for i in range(3) if i != ax]
            for s in (-1, 1):
                P, N, T = [], [], []
                for i in range(k):
                    for j in range(k): d = np.zeros(3); d[ax] = s; d[u] = math.tan(ang[i] * math.pi / 4); d[v] = math.tan(ang[j] * math.pi / 4); d /= np.linalg.norm(d); q = np.zeros(3); q[ax] = s * (h[ax] - r); q[u] = line[i] * (h[u] - r); q[v] = line[j] * (h[v] - r); P.append(q + d * r); N.append(d)
                for i in range(k - 1):
                    for j in range(k - 1): a, b, e, f = i * k + j, (i + 1) * k + j, (i + 1) * k + j + 1, i * k + j + 1; T += [(a, b, e), (a, e, f)]
                P = np.array(P); T = np.array(T); m = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]); T = np.where((m[:, ax] * s < 0)[:, None], T[:, ::-1], T); self.add(P @ R.T + np.array(c), T, np.array(N) @ R.T, slot)
    def pipe(self, path, r, slot, k=12):
        path = np.array(path, float); rings = []
        for i, p in enumerate(path):
            t = path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]; t /= np.linalg.norm(t); a = np.cross(t, (0, 0, 1) if abs(t[2]) < .9 else (1, 0, 0)); a /= np.linalg.norm(a); b = np.cross(t, a); q = r[i] if hasattr(r, '__len__') else r
            rings.append([p + (a * math.cos(u) + b * math.sin(u)) * q for u in (math.tau * j / k for j in range(k))])
        self.grid(np.array(rings)[::-1], slot, True)
        for ring, way in ((rings[0], path[0] - path[1]), (rings[-1], path[-1] - path[-2])):
            T = [(0, i, i + 1) for i in range(1, k - 1)]; q = np.array(ring); m = np.cross(q[1] - q[0], q[2] - q[0]); self.add(q, T if m @ way > 0 else [t[::-1] for t in T], None, slot)
    def join(self, other, mirror=False):
        for p, n, uv in zip(other.p, other.n, other.uv):
            if mirror: p, n, uv = p[:, ::-1] * (1, -1, 1), n[:, ::-1] * (1, -1, 1), uv[:, ::-1]
            self.p.append(p); self.n.append(n); self.uv.append(uv)
        self.s += [{'Left': 'Right', 'Right': 'Left'}.get(s, s) if mirror else s for s in other.s]
    def to_mesh(self, name, slots):
        import bpy
        p, n, uv = np.concatenate(self.p), np.concatenate(self.n), np.concatenate(self.uv); a = p[:, 1] - p[:, 0]; b = p[:, 2] - p[:, 0]; ok = np.linalg.norm(np.cross(a, b), axis=1) > 1e-10; p, n, uv = p[ok], n[ok], uv[ok]; s = np.array(self.s)[ok]
        ax = np.abs(n.mean(1)).argmax(1); still = ~np.isin(s, KEEP_UV); uv = np.where(still[:, None, None], np.stack([np.where(ax[:, None] == 0, p[:, :, 1], p[:, :, 0]), np.where(ax[:, None] == 2, p[:, :, 1], p[:, :, 2])], 2), uv)
        flat = np.round(p.reshape(-1, 3), 6); V, I = np.unique(flat, axis=0, return_inverse=True); I = I.reshape(-1); T = I.reshape(-1, 3); good = (T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 0] != T[:, 2]); T, n, s, uv = T[good], n[good], s[good], uv[good]
        me = bpy.data.meshes.new(name); me.from_pydata(V.tolist(), [], T.tolist()); used = [q for q in slots if np.any(s == q)]; lost = set(s) - set(slots); assert not lost, lost
        for q in used: me.materials.append(bpy.data.materials.get(q) or bpy.data.materials.new(q))
        num = {q: i for i, q in enumerate(used)}; me.polygons.foreach_set('material_index', [num[q] for q in s]); me.polygons.foreach_set('use_smooth', [True] * len(T)); me.uv_layers.new(name='UV0').data.foreach_set('uv', uv.reshape(-1)); me.update()
        me.normals_split_custom_set((n / np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-9)).reshape(-1, 3).tolist()); ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob); return ob
