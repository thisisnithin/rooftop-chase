"""Turn the map's roads into lanes for the traffic, and put cars on them. Used by build_city.py.
Two-way roads give a lane each way, on the left as in Singapore. Pieces of road that meet are joined into long lanes, so cars rarely run out of road."""
import math, random
LANE = 3.4
def lanes(roads, line, reach=650):
    near = lambda p: min(math.dist(p, c) for c in line[::4]) < reach
    edges, starts = [], {}
    key = lambda p: (round(p[0]), round(p[1]))
    for q in roads:
        if q['tunnel'] or not any(near(p) for p in (q['p'][0], q['p'][-1])): continue
        if q['oneway']: edges.append((q['p'], max(1, round(q['w'] / LANE)), True))
        else:
            n = max(1, round(q['w'] / LANE / 2)); edges += [(q['p'], n, False), (q['p'][::-1], n, False)]
    for i, e in enumerate(edges): starts.setdefault(key(e[0][0]), []).append(i)
    way = lambda a, b: math.atan2(b[1] - a[1], b[0] - a[0]); left = set(range(len(edges))); out = []
    turn = lambda i, j: abs((way(edges[i][0][-2], edges[i][0][-1]) - way(edges[j][0][0], edges[j][0][1]) + math.pi) % math.tau - math.pi)
    ends = {key(e[0][-1]) for e in edges}; order = sorted(left, key=lambda i: key(edges[i][0][0]) in ends)      # begin where no road leads in
    for first in order:
        if first not in left: continue
        chain = [first]; left.discard(first)
        while True:
            to = [j for j in starts.get(key(edges[chain[-1]][0][-1]), []) if j in left and turn(chain[-1], j) < 1.1]
            if not to: break
            chain.append(min(to, key=lambda j: turn(chain[-1], j))); left.discard(chain[-1])
        for k in range(4):
            run = []
            for j in chain + [None]:
                if j is not None and edges[j][1] > k:
                    p, n, one = edges[j]; run += [(q, (k - (n - 1) / 2 if one else k + .5) * LANE) for q in (p[1:] if run else p)]; continue
                if len(run) > 1:
                    pts = []
                    for i, (q, off) in enumerate(run):
                        a, b = run[max(0, i - 1)][0], run[min(len(run) - 1, i + 1)][0]; l = math.dist(a, b) or 1; dx, dy = (b[0] - a[0]) / l, (b[1] - a[1]) / l; pts.append((q[0] + dy * off, q[1] - dx * off))      # left of the way it drives
                    if sum(math.dist(a, b) for a, b in zip(pts, pts[1:])) > 45: out.append(pts)
                run = []
    return out
def cars(length, r):
    """(model, metres along, paint, signal) for one lane. Models: 0 car, 1 taxi, 2 SUV, 3 van, 4 bus."""
    out, u, busy = [], r.uniform(0, 12), r.choice((6, 9, 14, 24))
    while u < length - 16:
        m = r.choices(range(5), (45, 22, 18, 10, 5))[0]; u += 5 if m == 4 else 0
        out.append((m, u, r.choice((6, 6, 6, 7)) if m == 1 else r.choice((8, 8, 9)) if m == 4 else r.choice((0, 0, 1, 1, 2, 3, 3, 4, 5)), r.choices((0, 1, 2), (88, 6, 6))[0])); u += (14 if m == 4 else 8) + r.expovariate(1 / busy)
    return out
