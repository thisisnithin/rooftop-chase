"""Run inside Blender without a window:  blender -b --factory-startup -P Tools/grapple_models.py
Makes the two places where he throws his rope: a sky garden that juts out from two towers, and a window-cleaning crane on a planted terrace.
Metres. The point the rope catches is (0, 0, 0), he runs along +X, and +Y is his right-hand side. Everything hangs above z = 0, so his swing stays free. Writes SM_SkyGarden.fbx and SM_FacadeCrane.fbx to Saved/Chase/Models/."""
import bpy, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from plain_mesh import Mesh
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
WHITE, STEEL, DARK, YELLOW, LAMP, STONE, SOIL, GLASS = range(8); SLOTS = ['White', 'Steel', 'Dark', 'Yellow', 'Lamp', 'Stone', 'Soil', 'Rail']
def save(g, name): g.v = [(x, -y, z) for x, y, z in g.v]; g.save(name)          # Unreal's Y points the other way
def beam(g, a, b, w, h, mat):
    """An I-beam between two points at the same height: two flanges and a web."""
    n = math.dist(a, b); c, s = (b[0] - a[0]) / n, (b[1] - a[1]) / n
    for half, low, high in ((w / 2, 0, h * .12), (w * .06, h * .12, h * .88), (w / 2, h * .88, h)):
        v = [(p[0] - s * half * k, p[1] + c * half * k, p[2] + z) for z in (low, high) for p, k in ((a, -1), (b, -1), (b, 1), (a, 1))]
        g.add(v, [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], mat, False)
def catch(g, top):
    """The lifting beam the rope catches: a yellow box beam with a shackle at each end, on wires that go up to 'top'."""
    g.box((0, 0, .20), (2.6, .30, .34), YELLOW); [g.box((x, 0, .20), (.26, .32, .36), DARK) for x in (-.85, -.42, .42, .85)]
    for x in (-1.15, 1.15):
        g.box((x, 0, .47), (.10, .22, .24), STEEL); g.tube([(x, -.09, .55), (x, 0, .72), (x, .09, .55)], .025, STEEL, 8)
        for y in (-.07, .07): g.tube([(x, y, .6), (x * .55, y, top)], .013, STEEL, 6)
    g.tube([(-.16, 0, .04), (-.13, 0, -.10), (0, 0, -.17), (.13, 0, -.10), (.16, 0, .04)], .035, STEEL, 10); g.tube([(0, 0, .37), (0, 0, .44)], .10, DARK, 14)
def smooth(t): t = max(0, min(1, t)); return t * t * (3 - 2 * t)

# --- the sky garden: a long boat-shaped deck, wide where it grows out of the towers -----------------------------------------
g = Mesh(SLOTS); TIP, ROOT = -11.0, 66.0; LOW, TOP = 7.2, 11.2; N = 78
def middle(y): return -5.0 * smooth((y - 14) / 44)
def half(y): t = (y - TIP) / (ROOT - TIP); return (6.6 + 7.2 * smooth((y - 10) / 48)) * math.sqrt(max(0, 1 - max(0, 1 - t / .20) ** 2.2))
rows = [TIP + (ROOT - TIP) * (i / N) ** 1.25 for i in range(N + 1)]; rows[0] = TIP + .02
rings = []
for y in rows:
    w, m = max(half(y), .12), middle(y); keel = LOW + (TOP - LOW - .9) * (1 - smooth((y - TIP) / 16)) * .75; r = []
    for j in range(25): a = math.pi * j / 24; r.append((m - w * math.cos(a), y, TOP - .55 - (TOP - .55 - keel) * math.sin(a) ** .62))
    rings.append(r + [(m + w, y, TOP), (m + w - .35, y, TOP), (m + w - .35, y, TOP - .4), (m - w + .35, y, TOP - .4), (m - w + .35, y, TOP), (m - w, y, TOP)])
g.loft(rings, lambda p: STONE if p.z > TOP - .45 and abs(p.x - middle(p.y)) < half(p.y) - .4 else WHITE)
for i in range(3, N, 3):                                                   # white fins under the hull, as on the real one
    y, w, m = rows[i], half(rows[i]) * .985, middle(rows[i]); under = [q for q in rings[i][:25]][2:23]
    g.loft([[(x, y + d, z - out) for d, out in ((-.05, .0), (-.05, .28), (.05, .28), (.05, .0))] for x, _, z in under], WHITE)
for side in (-1, 1):                                                       # a thin line of light along each edge, and the rail of the balustrade
    edge = [(middle(y) + side * (half(y) + .03), y, TOP - .50) for y in rows[4:]]; g.tube(edge, .045, LAMP, 6)
    top = [(middle(y) + side * (half(y) - .18), y, TOP + 1.12) for y in rows[4:]]; g.tube(top, .035, STEEL, 8); g.tube([(x, y, TOP + .55) for x, y, _ in top], .018, STEEL, 6)
    for x, y, z in top[::2]: g.tube([(x, y, TOP - .02), (x, y, z)], .025, STEEL, 6)
for y0, y1, x0, x1 in ((-3, 8, -3.6, -1.0), (12, 27, .8, 4.4), (14, 30, -5.2, -2.2), (34, 48, -12, -7.5), (33, 47, .5, 5)):        # planters
    g.box(((x0 + x1) / 2, (y0 + y1) / 2, TOP + .05), (x1 - x0, y1 - y0, .95), STONE); g.box(((x0 + x1) / 2, (y0 + y1) / 2, TOP + .50), (x1 - x0 - .3, y1 - y0 - .3, .12), SOIL)
for x in (-1.1, 1.1):                                                      # rails of the cleaning trolley under the deck
    beam(g, (x, -4.5, 5.9), (x, 30, 5.9), .26, .42, STEEL)
    for y in range(-4, 31, 4): g.tube([(x, y, 6.3), (x * 1.25, y, LOW + 1.6)], .055, STEEL, 8)
for y in range(-4, 31, 4): g.box((0, y, 6.22), (2.2, .12, .12), STEEL)
g.box((0, 0, 5.62), (2.9, 1.5, .34), DARK); [g.tube([(x - .12, y, 5.98), (x + .12, y, 5.98)], .11, STEEL, 14) for x in (-1.1, 1.1) for y in (-.5, .5)]; g.box((0, .45, 5.25), (1.1, .5, .45), YELLOW); g.tube([(-.4, 0, 5.3), (.4, 0, 5.3)], .20, STEEL, 18)
catch(g, 5.4); save(g, 'SM_SkyGarden')

# --- the window-cleaning crane on its terrace -----------------------------------------------------------------------------------
g = Mesh(SLOTS); FACE = 37.5; IN = 26.0; Z = 4.2                           # the tower's front, the terrace's front edge, the terrace's floor
g.box((0, (FACE + IN) / 2, Z - .35), (30, FACE - IN, .7), WHITE); g.box((0, IN + .12, Z + .3), (30, .24, .6), WHITE); g.box((0, IN - .01, Z - .1), (29.6, .05, .07), LAMP)
for x in (-13, -6.5, 0, 6.5, 13):                                          # brackets that carry it, back to the tower
    v = [(x + d, y, z) for d in (-.16, .16) for y, z in ((IN + .6, Z - .7), (FACE, Z - .7), (FACE, Z - 5.2), (IN + .6, Z - 1.1))]; g.add(v, [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], WHITE, False)
for x0, x1 in ((-14.6, -6.6), (6.6, 14.6)): g.box(((x0 + x1) / 2, IN + 1.4, Z + .45), (x1 - x0, 2.0, .9), STONE); g.box(((x0 + x1) / 2, IN + 1.4, Z + .88), (x1 - x0 - .3, 1.7, .12), SOIL)
g.tube([(-14.8, IN + .2, Z + 1.6), (14.8, IN + .2, Z + 1.6)], .035, STEEL, 8); [g.tube([(x, IN + .2, Z), (x, IN + .2, Z + 1.6)], .025, STEEL, 6) for x in range(-14, 15, 2)]
for y in (30.0, 33.4): beam(g, (-14, y, Z), (14, y, Z), .28, .34, STEEL)
g.box((0, 31.7, Z + .78), (4.6, 4.3, .5), DARK); [g.tube([(x, y - .14, Z + .5), (x, y + .14, Z + .5)], .20, STEEL, 18) for x in (-1.8, 1.8) for y in (30.0, 33.4)]
g.box((0, 31.9, Z + 1.95), (3.4, 3.0, 1.85), WHITE); g.box((0, 30.39, Z + 1.95), (2.6, .04, 1.2), DARK); [g.box((0, 30.36, Z + 1.5 + .18 * k), (2.4, .05, .05), STEEL) for k in range(6)]; g.box((1.72, 32.2, Z + 1.9), (.05, 1.1, 1.5), DARK); g.box((-1.72, 31.6, Z + 2.2), (.05, .8, .6), YELLOW)
g.tube([(0, 31.7, Z + 2.85), (0, 31.7, Z + 3.35)], .85, DARK, 28); g.box((0, 31.9, Z + 3.75), (1.7, 3.6, .85), WHITE); [g.box((0, 34.0 + .62 * k, Z + 3.75), (2.3, .56, 1.35), DARK if k % 2 else STEEL) for k in range(4)]
for y0, y1, w, h in ((31.5, 19.5, 1.0, 1.05), (20.2, 9.2, .82, .86), (9.8, -.6, .64, .68)):      # three boxes that slide out of one another
    g.box((0, (y0 + y1) / 2, Z + 3.85), (w, abs(y1 - y0), h), WHITE); g.box((0, y1 + .12, Z + 3.85), (w + .12, .24, h + .12), YELLOW)
    for k in (-1, 1): g.box((k * (w / 2 + .012), (y0 + y1) / 2, Z + 3.85), (.03, abs(y1 - y0) - .5, h * .16), DARK)
g.tube([(0, 31.7, Z + 4.2), (0, 31.7, Z + 6.6)], .16, WHITE, 14); [g.tube([(k * .1, 31.7, Z + 6.5), (k * .3, y, Z + 4.25)], .03, STEEL, 8) for k in (-1, 1) for y in (20.0, 10.0, 35.4)]
g.box((0, 0, Z + 3.6), (2.0, .5, .34), DARK); [g.tube([(x - .06, 0, Z + 3.4), (x + .06, 0, Z + 3.4)], .23, STEEL, 20) for x in (-.65, .65)]; g.box((0, -.72, Z + 3.85), (.3, .1, .18), LAMP)
catch(g, Z + 3.35)
for x in (-9.2,):                                                          # the parked cradle the cleaners stand in
    g.box((x, 31.6, Z + .95), (4.2, .8, .06), STEEL); [g.box((x, 31.6 + d, Z + 1.25), (4.2, .04, .5), YELLOW) for d in (-.4, .4)]; [g.tube([(x - 2.1, 31.6 + d, Z + h), (x + 2.1, 31.6 + d, Z + h)], .03, STEEL, 8) for d in (-.4, .4) for h in (1.65, 2.0)]; [g.tube([(x + a, 31.6 + d, Z + .9), (x + a, 31.6 + d, Z + 2.0)], .03, STEEL, 8) for a in (-2.1, -.7, .7, 2.1) for d in (-.4, .4)]
save(g, 'SM_FacadeCrane')
