"""Sri Venugopala Temple, its court and the Temple Garden. Outside only: the hall and the sanctum stay behind closed doors.

Measured from the April 2025 aerial turned to the temple's own axis, and from the dated photos in
"2026 research/sports-temple-gates". Where a photo shows a deity, plain ornament (a lotus) stands instead.
Frames: F has its origin under the shell, -y towards the road and the garden, x to the visitor's right.
T has its origin at the elephants, y along the water channel, x to the right walking away from the temple.
"""
from functools import lru_cache
from math import cos, hypot, pi, radians, sin, sqrt
import numpy as np
import shapely as sh
from shapely.geometry import Point, Polygon, box as rect2
from build import piece
import place
from hostels import ALGAE, bench, dress, gz, h01, litter, mix, mul, pave
from towers import paint_on, potted_palm

DOME, AXIS = (-234.57, -273.26), 154.04                     # shell centre, direction of F's x axis
GARDEN, TURN = (-214., -231.), -25.96                       # start of the channel, turn of T
PAD = 4.65
GOLD, FIN, SHAFT, MAROON = 'f1ac48', '7c2a35', 'f0ae4a', '6a2730'
BRASS, STONE, GREEN = 'c9a045', 'd9d2c2', '3a5f50'
CX, CY, BF, BS, ZT = 7.1, 7.9, 1.5, 2.8, 10.9               # feet of the shell, bulge of the front and side lips, crown
FLOOR = .64


# ---- smooth surfaces ---------------------------------------------------------------------------
def surface(p, G, mat, tint, out, uv=None):
    """Smooth skin over a grid of points [i][j]. `out` is a point inside it, or a direction, that tells the two sides apart."""
    G = np.asarray(G, float)
    n = np.cross(np.gradient(G, axis=0), np.gradient(G, axis=1))
    n /= np.maximum(np.linalg.norm(n, axis=2), 1e-9)[..., None]
    way = G-np.asarray(out[1]) if out[0] == 'from' else np.asarray(out[1], float)
    flip = np.sum(n*way) < 0
    if flip:
        n = -n
    for i in range(len(G)-1):
        for j in range(len(G[0])-1):
            q = [(i, j), (i+1, j), (i+1, j+1), (i, j+1)]
            if flip:
                q.reverse()
            t = [tint(*k) for k in q] if callable(tint) else tint
            p.face([tuple(G[k]) for k in q], mat, t, normals=[tuple(n[k]) for k in q], uv=uv and [uv(*k) for k in q])


def loft(p, rings, mat, tint, seg=12, caps=True):
    """Skin over elliptical rings (centre, half-axis a, half-axis b), for animals and trunks."""
    seg = max(5, seg//(1+p.lod))
    an = [2*pi*k/seg for k in range(seg+1)]
    C = np.array([r[0] for r in rings], float)
    G = np.array([[np.add(c, np.multiply(a, cos(t)))+np.multiply(b, sin(t)) for t in an] for c, a, b in rings])
    n = np.cross(np.gradient(G, axis=0), np.gradient(G, axis=1))
    n[:, 0] = n[:, -1] = n[:, 0]+n[:, -1]
    n /= np.maximum(np.linalg.norm(n, axis=2), 1e-9)[..., None]
    flip = np.sum(n*(G-C[:, None])) < 0
    if flip:
        n = -n
    for i in range(len(rings)-1):
        for j in range(seg):
            q = [(i, j), (i+1, j), (i+1, j+1), (i, j+1)]
            if flip:
                q.reverse()
            t = [tint(tuple(G[k]), tuple(n[k])) for k in q] if callable(tint) else tint
            p.face([tuple(G[k]) for k in q], mat, t, normals=[tuple(n[k]) for k in q])
    if caps:
        for i, s in ((0, not flip), (-1, flip)):
            ring = [tuple(q) for q in G[i][:-1]]
            p.face(ring if s else ring[::-1], mat, tint(ring[0], (0, 0, 1)) if callable(tint) else tint)


def disc(p, x, y, z, r, mat, tint, seg=20, a0=0.):
    """Flat round plate in a wall frame, facing -y."""
    p.face([(x+r*cos(a0+2*pi*k/seg), y, z+r*sin(a0+2*pi*k/seg)) for k in range(seg)], mat, tint)


def lotus(p, x, y, z, r, tones=('e8c06a', 'd8915c', 'f2dca0')):
    """Lotus rosette in a wall frame: two rings of petals round a boss."""
    for ring, (n, r0, r1, w, t) in enumerate(((8, .30, .96, .30, tones[1]), (8, .18, .68, .24, tones[0]))):
        for k in range(n):
            a = 2*pi*(k+.5*ring)/n
            c, s = cos(a), sin(a)
            P = [(r0, 0), (.62*r1, -w), (r1, 0), (.62*r1, w)]
            p.face([(x+r*(u*c-v*s), y-.012*(ring+1), z+r*(u*s+v*c)) for u, v in P], 'paint', t)
    disc(p, x, y-.036, z, .2*r, 'paint', tones[2], 12)


# ---- the shell ---------------------------------------------------------------------------------
_g = np.polynomial.polynomial.Polynomial([0, 0, *np.linalg.lstsq(
    np.array([[r**k for k in (2, 3, 4, 5)] for r in (.505, .65, .77, .885, 1, 1, 1)]), np.array([.2, .395, .6, .8, 1, 1, 1]), rcond=None)[0]])


def lip(side, u):
    """Edge of the shell: side 0 front, 1 right, 2 back, 3 left; u from -1 to 1 between two feet."""
    w = 1-u*u
    z = -.1+(3.86 if side % 2 == 0 else 4.05)*(1-abs(u)**2.3)
    x, y = (CX*u, -CY-BF*w) if side % 2 == 0 else (CX+BS*w, CY*u)
    return {0: (x, y, z), 1: (x, y, z), 2: (-x, -y, z), 3: (-x, -y, z)}[side]


def shell_point(side, u, rho):
    x, y, z = lip(side, u)
    return (x*rho, y*rho, ZT-(ZT-z)*float(_g(rho)))


def under(x, y):
    """Height of the shell above a point."""
    ax, ay = max(abs(x), 1e-6), max(abs(y), 1e-6)
    c, b, h, v, side = (CX, BF, CY, (ax, ay), 0) if ax/CX < ay/CY else (CY, BS, CX, (ay, ax), 1)
    A, B, C = b*v[0]**2/c**2, v[1], -(h+b)
    s = (-B+sqrt(B*B-4*A*C))/(2*A) if A > 1e-9 else -C/B
    return shell_point(side, min(1, s*v[0]/c), 1/s)[2]


def flat_(q, rho):
    """Texture position on the shell: distance from the crown along the surface, in the direction seen from above."""
    k = 1+.28*rho*rho
    return (q[0]*k, q[1]*k)


def shell(p):
    n, m = ((26, 20), (10, 8), (4, 4))[p.lod]
    us = [-1+2*j/n for j in range(n+1)]
    rs = [(i/m)**.9 for i in range(m+1)]
    ground = lambda z: mix(mul(GOLD, .93+.07*min(1, z/9)), ALGAE, .2*max(0, 1-z/1.6))
    for side in range(4):
        G = [[shell_point(side, u, max(r, .004)) for u in us] for r in rs]
        surface(p, G, 'paint', lambda i, j: ground(G[i][j][2]), ('from', (0, 0, -9)), uv=lambda i, j: flat_(G[i][j], rs[i]))
        if p.lod == 2:
            continue
        # rim, then the underside back to the walls
        inner = lambda u, r: tuple(np.add(shell_point(side, u, r), (0, 0, -.27)))
        edge = [[shell_point(side, u, 1.) for u in us], [inner(u, .985) for u in us]]
        way = {0: (0, -1, 0), 1: (1, 0, 0), 2: (0, 1, 0), 3: (-1, 0, 0)}[side]
        surface(p, edge, 'paint', '8a4a30', ('to', way))
        if p.lod == 0:
            I = [[inner(u, r) for u in us] for r in (.985, .9, .8, .68)]
            surface(p, I, 'paint', mul(GOLD, .8), ('to', (0, 0, -1)))
    # gold pot finial, and the little flag over the entrance arch
    p.lathe([(.5, ZT-.06), (.34, ZT+.1), (.16, ZT+.2), (.3, ZT+.38), (.32, ZT+.5), (.12, ZT+.68), (.17, ZT+.78), (0, ZT+1.06)], 'metal', BRASS, 14)
    if p.lod == 0:
        z = under(0, -8.7)
        p.tube([(0, -8.7, z-.1), (0, -8.75, z+1.7)], .02, 'metal', 'd9d4c4', 5)
        q = [(0, -8.75, z+1.68), (0, -8.75, z+1.05), (.62, -8.9, z+1.2)]
        p.face(q, 'fabric', 'e5752c'); p.face(q[::-1], 'fabric', 'c9601f')


def screen(p, hw, y, high, doors):
    """Wall set back under an arch: maroon posts, louvres with warm light behind them, a low yellow seat wall. Doors stay shut."""
    lod = p.lod
    n = 16 if lod == 0 else 6
    xs = [-hw+2*hw*k/n for k in range(n+1)]
    top = lambda x: max(FLOOR+.05, high(x, 0)-.25)
    for a, b in zip(xs, xs[1:]):
        p.face([(a, y, FLOOR), (b, y, FLOOR), (b, y, top(b)), (a, y, top(a))], 'paint', '33201f')
    if lod == 2:
        return
    wide = 3.1 if doors else 0.
    for s in (-1, 1):                                   # seat wall
        a, b = sorted((s*wide, s*(hw-.25)))
        p.box(a, b, y-.42, y, FLOOR-.02, FLOOR+.82, 'plaster', mul(GOLD, .97), skip='nb', top=('granite', 'b9a48e'))
    if doors:
        p.box(-.3, .3, y-.6, y, FLOOR-.02, under(0, y-.6)-.24, 'paint', FIN, skip='nb')
    if lod:
        for x0, x1 in ((-2.9, -.4), (.4, 2.9)) if doors else ():
            p.box(x0, x1, y-.12, y, FLOOR, FLOOR+2.4, 'wood', 'a87a66', skip='nb')
        return
    posts = [x for x in np.arange(-6, 7)*1.3 if abs(x) < hw-.3 and not (doors and abs(x) < 3.)]
    posts += [-3.05, 3.05] if doors else []
    posts = sorted(posts)
    for x in posts:
        p.box(x-.07, x+.07, y-.2, y, FLOOR+.8, max(FLOOR+.9, high(x, .2)-.4), 'paint', MAROON, skip='nbt')
    ends = [-hw, *posts, hw]
    for a, b in zip(ends, ends[1:]):
        middle = doors and a >= -3.06 and b <= 3.06
        lo, hi = FLOOR+(2.42 if middle else .95), min(4.7, high(a, .2)-.4, high(b, .2)-.4)
        if hi-lo < .3:
            continue
        p.face([(a+.05, y-.015, lo), (b-.05, y-.015, lo), (b-.05, y-.015, hi), (a+.05, y-.015, hi)], 'glow', '8a5c33', a=24)
        for k in range(int((hi-lo)/.17)):
            z = lo+.17*k
            p.face([(a+.05, y-.17, z), (b-.05, y-.17, z), (b-.05, y-.05, z+.115), (a+.05, y-.05, z+.115)], 'paint', '4b2b28')
    for z in (FLOOR+2.28,) if doors else ():
        p.box(-3.1, 3.1, y-.24, y, z, z+.13, 'paint', MAROON, skip='n')
    if doors:                                           # four closed leaves with brass bosses and ring handles
        for s in (-1, 1):
            for k in range(2):
                a = s*(.42+1.3*k); a, b = sorted((a, a+s*1.26))
                p.box(a, b, y-.14, y-.02, FLOOR+.02, FLOOR+2.26, 'wood', 'b98a74', skip='nb')
                for j in range(4):
                    z = FLOOR+.14+j*.53
                    p.box(a+.12, b-.12, y-.17, y-.14, z, z+.42, 'wood', 'a87660', skip='nb')
                    disc(p, (a+b)/2, y-.178, z+.22, .07, 'metal', BRASS, 8)
                p.tube([(b-.1 if (s > 0) == (k == 0) else a+.1, y-.2, FLOOR+1.05), (b-.1 if (s > 0) == (k == 0) else a+.1, y-.2, FLOOR+1.35)], .018, 'metal', BRASS, 5)
        p.box(-2.6, 2.6, y-.66, y-.54, FLOOR+2.3, FLOOR+2.68, 'paint', '5c1f27', skip='n')
        p.sign('SRI VENUGOPALA TEMPLE', 0, y-.67, FLOOR+2.49, 4.9, .3, style='painted', fg='f0c65a')
        for x in (-3.15, 3.15):                         # bells to ring on the way in
            bell(p, x, y-1.25, FLOOR+2.3, under(x, y-1.15)-.3)
    for x in posts[1:-1:2]:
        p.light(x, y-.5, min(3.6, top(x)-.3), 'wall', 'ffcf8a', .8)


def ashlar(p, x0, x1, y0, y1, z0, z1, tint='d8d2c4', key=1):
    """Box of pale stone blocks, each course shifted by half a block."""
    P = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    n = max(1, round((z1-z0)/.3))
    for e, (a, b) in enumerate(zip(P, P[1:]+P[:1])):
        with p.along(a, b) as L:
            if p.lod:
                p.face([(0, 0, z0), (L, 0, z0), (L, 0, z1), (0, 0, z1)], 'concrete', tint)
                continue
            p.face([(0, .012, z0), (L, .012, z0), (L, .012, z1), (0, .012, z1)], 'concrete', mul(tint, .6))
            for i in range(n):
                lo, hi = z0+(z1-z0)*i/n+.008, z0+(z1-z0)*(i+1)/n-.008
                xs = [0, *np.arange(.3 if i % 2 else .55, L-.2, .55), L]
                for j, (u, v) in enumerate(zip(xs, xs[1:])):
                    p.face([(u+.008, 0, lo), (v-.008, 0, lo), (v-.008, 0, hi), (u+.008, 0, hi)], 'concrete', mul(tint, .86+.2*h01(key, e, i, j)))
    p.face([(*q, z1) for q in P], 'concrete', mul(tint, .92))


def bell(p, x, y, z, hang, r=.11):
    p.tube([(x, y, z+.2), (x, y, hang)], .008, 'metal', '6d6250', 4)
    p.lathe([(r, z), (r*.82, z+.06), (r*.62, z+.17), (.02, z+.22)], 'metal', BRASS, 10, x, y)
    p.lathe([(.02, z-.03), (.03, z+.03)], 'metal', '6d5a30', 6, x, y)


def tower(p):
    """Tapering yellow shaft with a tan recess, two maroon fins behind it, a plain cone and a gold finial in a thin ring."""
    y0, lod = 9.75, p.lod
    a, b, z1, zm = 2.65, 2.17, 22.2, 14.8
    w = lambda z: a+(b-a)*z/z1
    d0, d1 = 3.6, 3.
    dep = lambda z: d0+(d1-d0)*z/z1
    tint = lambda z: mul(SHAFT, .92+.08*min(1, z/12))
    r = .82                                             # half width of the recess
    zs = (0, 7.4, z1) if lod else (0, 3.5, 7.4, 11, 15, 19, z1)
    for lo, hi in zip(zs, zs[1:]):
        W0, W1, D0, D1 = w(lo), w(hi), dep(lo), dep(hi)
        q = lambda x0, x1, x2, x3, yy=0: [(x0, y0+yy, lo), (x1, y0+yy, lo), (x2, y0+yy, hi), (x3, y0+yy, hi)]
        t = [tint(lo), tint(lo), tint(hi), tint(hi)]
        if lod == 2:
            p.face(q(-W0, W0, W1, -W1), 'plaster', t)
        else:
            p.face(q(-W0, -r, -r, -W1), 'plaster', t); p.face(q(r, W0, W1, r), 'plaster', t)
            p.face(q(-r, r, r, -r, .4), 'plaster', 'b98463')
            for s in (-1, 1):
                f = [(s*r, y0, lo), (s*r, y0+.4, lo), (s*r, y0+.4, hi), (s*r, y0, hi)]
                p.face(f if s < 0 else f[::-1], 'plaster', FIN)
        for s in (-1, 1):
            f = [(s*W0, y0, lo), (s*W0, y0+D0, lo), (s*W1, y0+D1, hi), (s*W1, y0, hi)]
            p.face(f if s > 0 else f[::-1], 'plaster', t)
        p.face([(W0, y0+D0, lo), (-W0, y0+D0, lo), (-W1, y0+D1, hi), (W1, y0+D1, hi)], 'plaster', t)
    p.face([(-b, y0, z1), (b, y0, z1), (b, y0+d1, z1), (-b, y0+d1, z1)], 'concrete', 'c9964a')
    for s in (-1, 1):                                    # fins
        x0, x1 = sorted((s*2., s*3.57))
        p.box(x0, x1, y0+1.2, y0+1.65, -1, 21.1, 'plaster', FIN, skip='b')
        if lod == 0:                                    # painted edge of the recess
            p.box(s*r-.05, s*r+.05, y0-.03, y0, 11.2, z1-.5, 'plaster', '8a4038', skip='n')
    y = y0+1.35
    p.lathe([(1.28, z1), (.34, 25.4), (0, 25.45)], 'plaster', SHAFT, 24, 0, y)
    p.lathe([(.3, 25.35), (.2, 25.6), (.42, 25.86), (.4, 26.), (.12, 26.12), (.24, 26.3), (.1, 26.5), (0, 26.95)], 'metal', BRASS, 12, 0, y)
    if lod == 2:
        return
    # roundel at the foot of the recess: a lotus in place of the painted figure
    p.box(-1.08, 1.08, y0-.18, y0+.05, zm-1.25, zm-.5, 'plaster', SHAFT, skip='n')
    ring = [(1.12*cos(2*pi*k/24), 1.12*sin(2*pi*k/24)) for k in range(24)]
    for (u0, v0), (u1, v1) in zip(ring, ring[1:]+ring[:1]):
        p.face([(u0, y0-.18, zm+v0), (u0, y0+.1, zm+v0), (u1, y0+.1, zm+v1), (u1, y0-.18, zm+v1)], 'plaster', mul(SHAFT, .9))
    disc(p, 0, y0-.18, zm, 1.12, 'plaster', 'e3b85c', 24)
    disc(p, 0, y0-.19, zm, .9, 'paint', '2d4a45', 24)
    if lod:
        return
    lotus(p, 0, y0-.2, zm, .82)
    for k in range(7):                                   # little crest over the roundel
        t = pi*(.14+.12*k)
        disc(p, 1.18*cos(t), y0-.14, zm+1.18*sin(t), .11, 'plaster', 'e3b85c', 8)
    p.box(-.9, .9, y0+3.3, y0+3.66, 0, 2.2, 'wood', '8f6a5a', skip='b')             # service door at the back
    pts = [(1.05*cos(2*pi*k/28), y, 26.1+1.05*sin(2*pi*k/28)) for k in range(29)]
    p.tube(pts, .018, 'metal', '8f8a7c', 4)


@lru_cache(maxsize=1)
def outline():
    """Plan of the shell's edge."""
    return Polygon([lip(s, u)[:2] for s, us in ((0, 1), (1, 1), (2, 1), (3, 1)) for u in np.linspace(-1, .9, 20)]).buffer(0)


@piece('temple', (*DOME, PAD), ranges=(170, 420, 2200), group='temple')
def temple(p, lod):
    dress(p, 71, .12, 3., .1, 'plaster')
    with p.at(0, 0, 0, AXIS):
        shell(p)
        tower(p)
        for k, (hw, y) in enumerate(((6.62, -6.9), (6.7, -7.6), (6.62, -6.9), (6.7, -7.6))):
            with p.at(0, 0, 0, 90*k):
                screen(p, hw, y, (lambda x, o, y=y: under(x, y-o)) if k % 2 == 0 else (lambda x, o, y=y: under(y-o, x)), k == 0)
        base = outline().buffer(.3, join_style='mitre')
        p.prism(base, -1.2, FLOOR, 'plaster', GREEN, top=('granite', 'd8c6b4'))
        if lod < 2:
            for k, (hw, y) in enumerate(((8., -11.7), (6.9, -11.25), (5.9, -10.8), (5., -10.35))):
                z = FLOOR*(k+1)/4
                p.box(-hw, hw, y, -8.6, -.3, z-.015*(k == 3), 'plaster', GREEN, skip='nb', top=('granite', 'd8c6b4') if k == 3 else ('plaster', '5b7d6c'))
        if lod:
            return
        p.walk(base, FLOOR)
        p.walk([(-5., -10.4), (5., -10.4), (5., -9.), (-5., -9.)], FLOOR)
        p.walk([(-6.4, -11.9), (6.4, -11.9), (5., -10.4), (-5., -10.4)], [0, 0, FLOOR, FLOOR])
        p.walk([(-8., -11.7), (8., -11.7), (6.4, -9.2), (-6.4, -9.2)], .2)
        p.solid(rect2(-7.7, -6.9, 7.7, 6.9), -1, 9.5)
        for sx in (-1, 1):
            for sy in (-1, 1):
                p.solid(Point(sx*6.9, sy*7.7).buffer(.55, 3), -1, 3.2)
                p.solid(Point(sx*7.6, sy*7.).buffer(.5, 3), -1, 3.2)
        p.solid(rect2(-3.6, 9.7, 3.6, 13.4), -1, 22)
        for s in (-1, 1):                                # ramps with rails up to the sides of the porch
            A = [(8.95, -12.3), (10.4, -12.5), (11.7, -5.2), (10.2, -5.2)]
            z = (.02, .02, FLOOR, FLOOR)
            P = [(s*x, y) for x, y in A]
            f = [(*q, h) for q, h in zip(P, z)]
            p.face(f if s > 0 else f[::-1], 'concrete', 'b3a893')
            for i, j in ((0, 1), (1, 2), (2, 3), (3, 0)):
                g = [(*P[i], -.4), (*P[j], -.4), (*P[j], z[j]), (*P[i], z[i])]
                p.face(g if s > 0 else g[::-1], 'plaster', mix('c9b896', ALGAE, .15))
            land = [(s*9., -5.25), (s*11.7, -5.25), (s*11.7, -3.4), (s*9.2, -3.4)]
            p.prism(sh.orient_polygons(Polygon(land)), -.4, FLOOR, 'plaster', 'c9b896', top=('granite', 'd8c6b4'))
            p.walk(P, z); p.walk(land, FLOOR)
            for i, j in ((0, 3), (1, 2)):
                p.rail([(*P[i], z[i]), (*P[j], z[j])] + ([(s*11.7, -3.4, FLOOR), (s*10.1, -3.4, FLOOR)] if i else []), .9, '6b4a3c', bars=2)
        for k, (x, y, z) in enumerate(((-6.3, -10.95, .32), (-7.3, -11.4, .16), (6.4, -11., .32), (7.4, -11.4, .16), (-4.6, -9.9, FLOOR), (4.6, -9.9, FLOOR))):
            potted_palm(p, x, y, z, k+2, .8)
        for x in (-5.2, 5.2):
            p.light(x, -8.2, 2.6, 'wall', 'ffd08a', .7)
        for x, y, z in ((-10.5, -15.2, .9), (10.5, -15.2, .9), (-15., -1., .9), (15., -1., .9), (-2.3, 5.4, 10.4), (2.3, 5.4, 10.4)):
            p.light(x, y, z, 'wash', 'ffd487', 1. if z < 6 else .5)      # the shell and the tower are washed with warm light at night
            p.box(x-.2, x+.2, y-.12, y+.12, z-.3, z-.02, 'metal', '55595b')
            if z < 6:
                p.box(x-.04, x+.04, y-.04, y+.04, -.2, z-.3, 'metal', '7d8183', skip='tb')


# ---- the court ---------------------------------------------------------------------------------
@lru_cache(maxsize=1)
def compound():
    """Compound outline in campus metres: the ground between the four roads, cut straight along the front."""
    import roads
    v = roads.paving()
    paved = sh.union_all([g for k, g in v.items() if hasattr(g, 'geom_type') and not k.startswith('paint')]).buffer(.55)
    f = lambda q: (DOME[0]+q[0]*cos(radians(AXIS))-q[1]*sin(radians(AXIS)), DOME[1]+q[0]*sin(radians(AXIS))+q[1]*cos(radians(AXIS)))
    box_ = Polygon([f(q) for q in ((-27., -28.), (26., -28.), (28.5, 21.4), (-27., 21.4))])
    parts = sh.get_parts(box_.difference(paved))
    return sh.orient_polygons(max(parts, key=lambda g: g.area).buffer(-1.2).buffer(1.2, join_style='mitre').simplify(.7))


def low_wall(p, a, b, key):
    """Cream wall at knee height with a railing of gold-tipped spears."""
    L = hypot(b[0]-a[0], b[1]-a[1])
    n = max(1, round(L/3))
    with p.along(a, b):
        for k in range(n):
            x0, x1 = L*k/n, L*(k+1)/n
            z0, z1 = gz(p, x0, 0), gz(p, x1, 0)
            t = max(z0, z1)+.64
            p.box(x0, x1, -.11, .11, min(z0, z1)-.4, t, 'plaster_old', mix('ead2a0', ALGAE, .12+.1*h01(key, k)), skip='b', top=('concrete', 'b5a88c'))
            p.block(rect2(x0, -.12, x1, .12), min(z0, z1)-.4, t+.95)
            if p.lod:
                continue
            for q in (.1, .72):
                p.tube([(x0, 0, t+q), (x1, 0, t+q)], .014, 'metal', '23211f', 4)
            for i in range(m := round((x1-x0)/.2)):
                u = x0+(x1-x0)*(i+.5)/m
                for s in (1, -1):
                    p.face([(u-.011, -.003*s, t), (u+.011, -.003*s, t), (u+.011, -.003*s, t+.84), (u-.011, -.003*s, t+.84)][::s], 'metal', '23211f')
                    p.face([(u-.02, -.003*s, t+.84), (u+.02, -.003*s, t+.84), (u, -.003*s, t+.95)][::s], 'metal', BRASS)


def globe_post(p, x, y, lamp=True):
    """Square gate post in cream blocks, with a white globe."""
    z = gz(p, x, y)
    for k in range(7):                                  # block courses with shallow joints
        q = .4 if k % 7 else .42
        p.box(x-q, x+q, y-q, y+q, z+(k*.27 if k else -.5), z+k*.27+.255, 'plaster', mix('f0cf96', 'e2b878', h01(k, int(x*9))), skip='b' if k else 'b')
        p.box(x-.385, x+.385, y-.385, y+.385, z+k*.27+.25, z+k*.27+.275, 'plaster', 'b99a68', skip='tb')
    p.box(x-.3, x+.3, y-.3, y+.3, z+1.88, z+1.98, 'plaster', 'a8604a', skip='b')
    p.block(rect2(x-.42, y-.42, x+.42, y+.42), z-.5, z+2.3)
    if lamp:
        p.lathe([(.08, z+1.98), (.08, z+2.03), (.17, z+2.1), (.22, z+2.24), (.17, z+2.39), (0, z+2.46)], 'glow', 'f7f2e6', 14, x, y)
        p.light(x, y, z+2.3, 'bollard', 'fff1d8', 1.2)


def gate_leaf(p, x0, x1, y, z):
    """Black gate leaf with the flower pot pattern of the photos."""
    for u in (x0, x1):
        p.box(u-.025, u+.025, y-.02, y+.02, z, z+1., 'metal', '1f2022', skip='b')
    for q in (.08, .48, .97):
        p.box(x0, x1, y-.014, y+.014, z+q-.015, z+q+.015, 'metal', '1f2022')
    n = max(1, round((x1-x0)/.8))
    for k in range(n):
        c = x0+(x1-x0)*(k+.5)/n
        for s in (1, -1):
            q = lambda pts: p.face([(c+a, y-.006*s, z+b) for a, b in pts][::s], 'paint', 'e4e0d4')
            q([(-.13, .62), (.13, .62), (.1, .54), (-.1, .54)])
            for a in (-.12, 0, .12):
                q([(a*.4-.012, .62), (a*.4+.012, .62), (a+.05, .84), (a-.05, .84)])
            q([(-.12, .16), (.12, .16), (.12, .2), (-.12, .2)]); q([(-.12, .36), (.12, .36), (.12, .4), (-.12, .4)])
    p.block(rect2(min(x0, x1), y-.05, max(x0, x1), y+.05), z-.1, z+1.)


def oil_lamp(p, x, y):
    """Black tiered oil lamp on two square slabs, about 2.5 m tall."""
    z = gz(p, x, y)+.05
    for r, a, b in ((.95, -.3, .13), (.62, .13, .26)):
        p.box(x-r, x+r, y-r, y+r, z+a, z+b, 'granite_dark', 'cfcac2', skip='b')
    pts = [(.4, .26), (.42, .42), (.3, .52), (.33, .62), (.18, .72), (.1, .86)]
    for k in range(5):                                  # dishes get smaller towards the top
        u, r = .95+k*.3, .34-.045*k
        pts += [(.06, u-.03), (.06, u), (r*.55, u+.03), (r, u+.09), (r*.97, u+.11), (.09, u+.08), (.1, u+.16), (.05, u+.2)]
    pts += [(.05, 2.4), (.12, 2.5), (.06, 2.62), (0, 2.8)]
    p.lathe([(r, z+u) for r, u in pts], 'metal', '4a4238', 14, x, y)
    for k in range(5):
        r = .30-.045*k
        for j in range(6-(k > 2)):
            a = 2*pi*j/(6-(k > 2))+k
            c, s = x+r*cos(a), y+r*sin(a)
            p.lathe([(.012, z+1.05+k*.3), (.02, z+1.08+k*.3), (0, z+1.14+k*.3)], 'glow', 'ffb347', 5, c, s)
    p.light(x, y, z+1.8, 'bollard', 'ffb766', 1.1)
    p.block(rect2(x-.95, y-.95, x+.95, y+.95), z-.4, z+.8)
    p.block(Point(x, y).buffer(.35, 3), z, z+2.7)


def post_rail(p, pts):
    """Brown pipe rails on square posts beside the stone paths."""
    q = [(*a, gz(p, *a)) for a in pts]
    p.rail(q, .92, '4b3a30', post=1.9, bars=1, r=.026)


def clay_roof(p, x0, x1, y0, y1, z, rise, over=.5, tint='e2b8a6'):
    """Hip roof in clay tiles over a small rectangle."""
    a, b, c, d = x0-over, x1+over, y0-over, y1+over
    r = min(b-a, d-c)/2
    long_x = b-a >= d-c
    R = [(a+r, (c+d)/2), (b-r, (c+d)/2)] if long_x else [((a+b)/2, c+r), ((a+b)/2, d-r)]
    R = [(*q, z+rise) for q in R]
    A, B, C, D = (a, c, z), (b, c, z), (b, d, z), (a, d, z)
    fs = [(A, B, R[1], R[0]), (B, C, R[1]), (C, D, R[0], R[1]), (D, A, R[0])] if long_x else [(A, B, R[0]), (B, C, R[1], R[0]), (C, D, R[1]), (D, A, R[0], R[1])]
    for f in fs:
        p.face(f, 'clay_tile', tint)
    p.face([D, C, B, A], 'plaster', 'd9cdb4')
    if p.lod == 0:
        for q0, q1 in zip((A, B, C, D), (B, C, D, A)):
            with p.along(q0, q1) as L:
                p.box(0, L, -.03, .03, z-.14, z+.05, 'wood', '8a6a58', skip='')


def hut(p, x0, x1, y0, y1, h, rise, tint, door, wins, key):
    """Small tiled building. door and wins are x positions on the front (-y) wall."""
    base = max(gz(p, x, y) for x in (x0, x1) for y in (y0, y1))
    P = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    z = base+.25
    with p.at(0, 0, z):
        p.box(x0-.35, x1+.35, y0-.35, y1+.35, -1, 0, 'concrete', 'b0a48e', skip='b')
        for k, (a, b) in enumerate(zip(P, P[1:]+P[:1])):
            L = hypot(b[0]-a[0], b[1]-a[1])
            hs = []
            if k == 0:
                hs = [dict(x0=w-x0-.55, x1=w-x0+.55, z0=.95, z1=2.1, d=.14, frame='6a4030', grille=1) for w in wins]
            elif k % 2 == 0:
                hs = [dict(x0=u-.5, x1=u+.5, z0=1., z1=2.05, d=.14, frame='6a4030', grille=1) for u in np.arange(2., L-1., 3.2)]
            p.skin(a, b, 0, h, tint=tint, holes=hs if p.lod < 2 else (), step=1.4, key=key+k)
        p.solid(rect2(x0, y0, x1, y1), -1, h+rise*.6)
        clay_roof(p, x0, x1, y0, y1, h-.02, rise)
        if p.lod < 2:
            for x in door:
                p.box(x-.55, x+.55, y0-.05, y0+.02, 0, 2.15, 'wood', '9a7060', skip='nb')
                p.box(x-.65, x+.65, y0-.07, y0-.05, 0, 2.25, 'paint', '6b2c2a', skip='nb') if p.lod else None
                p.light(x, y0-.3, 2.5, 'tube', 'fff2dc', .8)


def shrine(p):
    """Side shrine: pale stone cube, ribbed dome painted in bands, and a gabled canopy on steel posts in front of the closed door."""
    lod = p.lod
    z = gz(p, 0, 0)
    with p.at(0, 0, z):
        r = 1.6
        p.box(-2.5, 2.5, -r-1., r+.6, -.6, .3, 'granite', 'e6b9a8', skip='b', top=('floor_tile', 'd6cfc0'))
        p.box(-2.2, 2.2, -r-.6, r+.4, .3, .62, 'concrete', 'c9a79a', skip='b', top=('floor_tile', 'cbc4b4'))
        ashlar(p, -r, r, -r, r, .6, 3.45)
        p.box(-r-.22, r+.22, -r-.22, r+.22, 3.45, 3.62, 'concrete', 'd2cbbb')
        p.box(-r-.05, r+.05, -r-.05, r+.05, 3.62, 3.9, 'plaster', 'cf8f4e', skip='b')
        p.solid(rect2(-r, -r, r, r), 0, 6.3)
        p.walk(rect2(-2.5, -r-1., 2.5, -r+.02), .3)
        n = 24 if lod == 0 else 12 if lod == 1 else 8
        prof = [(1.5, 3.9), (1.62, 4.25), (1.58, 4.7), (1.4, 5.15), (1.08, 5.6), (.66, 5.95), (.3, 6.1)]
        bands = ('c9a23c', '3f7d55', 'b8473a', 'd9b23f', '3a6f86', 'b8473a')
        for (r0, a), (r1, b), t in zip(prof, prof[1:], bands):
            for k in range(n):
                q = []
                for rr, zz, kk in ((r0, a, k), (r0, a, k+1), (r1, b, k+1), (r1, b, k)):
                    rb = rr*(1.05 if kk % 2 else .95)            # ribs
                    an = 2*pi*kk/n
                    q.append((rb*cos(an), rb*sin(an), zz))
                p.face(q, 'paint', t if k % 4 < 2 else mix(t, 'efe2c0', .45))
        p.lathe([(.36, 6.05), (.44, 6.2), (.14, 6.32), (.26, 6.48), (.1, 6.66), (0, 6.95)], 'metal', BRASS, 12)
        if lod == 2:
            return
        p.box(-.7, .7, -r-.1, -r, .62, 2.75, 'wood', '8d5f4c', skip='n')
        p.box(-.55, -.02, -r-.14, -r-.1, .66, 2.6, 'wood', 'a9765f', skip='n'); p.box(.02, .55, -r-.14, -r-.1, .66, 2.6, 'wood', 'a9765f', skip='n')
        p.box(-.85, .85, -r-.2, -r, 2.75, 3., 'concrete', 'cfc7b6', skip='n')
        if lod == 0:
            lotus(p, 0, -r-.21, 3.2, .2)
            for x in (-.28, .28):
                for k in range(4):
                    disc(p, x, -r-.145, .92+.45*k, .05, 'metal', BRASS, 8)
        # canopy: ridge along the way in, scalloped border in blue and green
        y0, y1, w, ez, rz = -r-4.9, -r+.3, 2.75, 3.1, 4.35
        for s in (-1, 1):
            f = [(0, y0, rz), (0, y1, rz), (s*w, y1, ez), (s*w, y0, ez)]
            f = f if s < 0 else f[::-1]
            p.face(f, 'sheet_metal', 'a9cfc6')
            p.face([(x, y, h-.03) for x, y, h in f][::-1], 'sheet_metal', 'eef0ec')
            for y in (y0, y1):
                out = -1 if y == y0 else 1
                L = hypot(w, rz-ez)
                m = 9 if lod == 0 else 1
                for k in range(m):
                    a, b = k/m, (k+1)/m
                    q = [(s*w*a, y+.03*out, rz-(rz-ez)*a), (s*w*b, y+.03*out, rz-(rz-ez)*b)]
                    mid = (s*w*(a+b)/2, y+.03*out, rz-(rz-ez)*(a+b)/2-.42)
                    f = [q[0], (q[0][0], q[0][1], q[0][2]-.24), mid, (q[1][0], q[1][1], q[1][2]-.24), q[1]]
                    p.face(f if (s*out) < 0 else f[::-1], 'paint', ('2c5f78', '34705c')[k % 2])
                    p.face(f[::-1] if (s*out) < 0 else f, 'paint', 'e8e4d8')
                    if lod == 0:
                        c = ((q[0][0]+q[1][0])/2, y+.036*out, (q[0][2]+q[1][2])/2-.17)
                        for u, v in ((.07, .11),):
                            g = [(c[0]-u, c[1], c[2]), (c[0], c[1], c[2]-v), (c[0]+u, c[1], c[2]), (c[0], c[1], c[2]+v)]
                            p.face(g if out < 0 else g[::-1], 'paint', 'dfe6da')
            for y in (y0+.25, y0+2.3, y1-.5):
                p.tube([(s*2.35, y, -.1), (s*2.35, y, 3.25)], .045, 'metal', 'cfd3d4', 7)
                p.block(Point(s*2.35, y).buffer(.08, 1), 0, 3)
        for y in (y0+.25, y0+2.3):
            p.tube([(-2.35, y, 3.22), (2.35, y, 3.22)], .035, 'metal', 'cfd3d4', 6)
            p.tube([(0, y, 3.22), (0, y, 4.3)], .03, 'metal', 'cfd3d4', 5)
        if lod == 0:
            for x in (-2.05, -1.75, 1.75, 2.05):
                bell(p, x, y0+2.3, 2.45, 3.2, .1)
            p.light(0, y0+2., 3.9, 'tube', 'fff2dc', 1.)
            p.light(0, -r-.4, 2.9, 'wall', 'ffd9a0', .7)


def pavilion(p):
    """Open shed with a pale sheet roof beside a small plain shrine (GUESS: only its two roofs show in the aerial)."""
    z = gz(p, 0, 0)
    with p.at(0, 0, z):
        for x0, x1, y0, y1, e in ((-5., -.4, -2.8, 2.6, 3.), (-.6, 5., -1.9, 2.9, 2.75)):
            rz = e+.8
            my = (y0+y1)/2
            for a, b, c, d in (((x0, y0, e), (x1, y0, e), (x1, my, rz), (x0, my, rz)), ((x1, y1, e), (x0, y1, e), (x0, my, rz), (x1, my, rz))):
                p.face([a, b, c, d], 'sheet_metal', 'bcd3cd')
                p.face([(q[0], q[1], q[2]-.03) for q in (d, c, b, a)], 'sheet_metal', 'e6e9e4')
            if p.lod < 2:
                for x in (x0+.25, x1-.25):
                    for y in (y0+.25, y1-.25):
                        p.tube([(x, y, -.1), (x, y, e+.08)], .045, 'metal', 'a9aeb0', 6)
                        p.block(Point(x, y).buffer(.08, 1), 0, 2.8)
        p.box(-4.9, 4.9, -2.7, 2.8, -.5, .12, 'concrete', 'b8ad98', skip='b', top=('floor_tile', 'c9bda6'))
        p.walk(rect2(-4.9, -2.7, 4.9, 2.8), .12)
        ashlar(p, 1.4, 3.8, -.4, 2., .1, 2.5, key=7)
        p.box(1.2, 4., -.6, 2.2, 2.4, 2.56, 'concrete', 'd2cbbb')
        p.solid(rect2(1.4, -.4, 3.8, 2.), 0, 3)
        if p.lod:
            return
        p.box(2.1, 3.1, -.47, -.4, .14, 2., 'wood', '9a6b57', skip='n')
        lotus(p, 2.6, -.61, 2.2, .16)
        bell(p, 1.7, -1., 2.05, 3.1)
        for k, y in enumerate((-1.2, 1.4)):              # two plain benches under the roof
            p.box(-4.3, -1.2, y-.2, y+.2, .5, .57, 'granite', 'c9b8a6')
            for x in (-4., -1.5):
                p.box(x-.1, x+.1, y-.16, y+.16, .1, .5, 'concrete', 'a9a090', skip='tb')
            for j, x in enumerate((-3.5, -2.)):
                p.spot(f'temple-pavilion-{2*k+j+1}', 'seat', x, y, .57, deg=-90)
        p.light(-2.8, 0, 3., 'tube', 'fff2dc', .8)


def shoe_rack(p, x, y, deg, key):
    """Steel rack with pairs of sandals and shoes."""
    with p.at(x, y, gz(p, x, y)+.05, deg):
        for u in (-1.2, 0, 1.2):
            for v in (-.17, .17):
                p.box(u-.018, u+.018, v-.018, v+.018, 0, 1.12, 'metal', '7d8488', skip='b')
        for k in range(4):
            z = .12+.32*k
            p.box(-1.22, 1.22, -.19, .19, z, z+.02, 'metal', '9aa1a4')
            for j in range(8):
                if h01(key, k, j) < .5:
                    c = ('5a4030', '2b2b2d', '8a5a38', '3c4a66', '94908a', '6e2e2e')[int(6*h01(key, k, j, 1))]
                    for o in (-.055, .055):
                        a = -1.05+j*.3+o
                        p.box(a-.042, a+.042, -.13, .13, z+.02, z+.055, 'fabric', c, skip='b')
                        p.box(a-.042, a+.042, -.05, .09, z+.055, z+.09, 'fabric', mul(c, 1.25), skip='b')
        p.block(rect2(-1.25, -.2, 1.25, .2), 0, 1.1)


def lily_pond(p, x, y):
    """Small round pond with lily leaves and a stone post that carries a gold lotus bud (in place of the statue)."""
    z = gz(p, x, y)
    n = 26
    P = lambda r, h: [(x+r*(1+.05*sin(5*k))*cos(2*pi*k/n), y+r*(1+.05*sin(5*k))*sin(2*pi*k/n), z+h) for k in range(n)]
    a, b, c, w = P(2.05, .0), P(2., .12), P(1.82, .12), P(1.82, .03)
    for r0, r1, t, m in ((a, b, '8d8574', 'concrete'), (b, c, '3f8fc6', 'plaster'), (c, w, '2f79b0', 'plaster')):
        for k in range(n):
            j = (k+1) % n
            p.face([r0[k], r0[j], r1[j], r1[k]], m, t)
    p.face(w, 'glass', '3f5f4a', a=0)
    for k in range(38):
        r, a_, s = 1.6*sqrt(h01(k, 3)), 6.3*h01(k, 4), .1+.07*h01(k, 5)
        if r < .35:
            continue
        cx, cy = x+r*cos(a_), y+r*sin(a_)
        p.face([(cx+s*cos(a_+2*pi*(j+.4)/9), cy+s*sin(a_+2*pi*(j+.4)/9), z+.045+.004*(k % 3)) for j in range(8)], 'fabric', ('6f9a4a', '86a95a', '55803f')[k % 3])
    p.lathe([(.25, z-.1), (.23, z+1.05), (.3, z+1.08), (.3, z+1.16), (.18, z+1.2)], 'concrete', 'b9b2a0', 14, x, y)
    p.lathe([(.18, z+1.2), (.28, z+1.3), (.14, z+1.4), (.26, z+1.6), (.24, z+1.78), (.1, z+2.), (0, z+2.12)], 'metal', BRASS, 12, x, y)
    for k in range(8):
        a_ = 2*pi*k/8
        c_, s_ = cos(a_), sin(a_)
        q = [(x+.16*c_-.1*s_, y+.16*s_+.1*c_, z+1.42), (x+.16*c_+.1*s_, y+.16*s_-.1*c_, z+1.42), (x+.36*c_, y+.36*s_, z+1.62)]
        p.face(q, 'metal', BRASS); p.face(q[::-1], 'metal', BRASS)
    p.block(Point(x, y).buffer(1.95, 3), z-.3, z+.5)


def slabs(p, pts, key, w, d):
    """Large worn stone slabs with dark joints, laid in staggered rows across the path."""
    pave(p, pts, 'concrete', 'bdb6a5' if p.lod else '7d786a', lift=.05 if p.lod else .03)
    if p.lod:
        return
    g = Polygon(pts)
    x0, y0, x1, y1 = g.bounds
    g = g.buffer(-.01)
    for i in range(int((y1-y0)/d)+1):
        x = x0-w*h01(key, i, 5)
        while x < x1:
            u = x+w*(.75+.5*h01(key, i, int(x*9)))
            for part in sh.get_parts(rect2(x+.012, y0+i*d+.012, u-.012, y0+(i+1)*d-.012).intersection(g)):
                if part.geom_type == 'Polygon' and part.area > .05:
                    c = mix(('cfc7b4', 'c4bcaa', 'd6cfbe', 'bdb7a8')[int(4*h01(key, i, int(x*7)))], ALGAE, .12*h01(key, i, int(x*5)))
                    paint_on(p, [q[:2] for q in list(sh.orient_polygons(part).exterior.coords)[:-1]], 'concrete', c, .045)
            x = u


def write_road(p, text, x, y, h, tint='d9d6cc'):
    """Painted capitals flat on the asphalt, read by somebody walking towards +y."""
    w, t = .62*h, .13*h
    strokes = dict(N=[((0, 0), (0, 1)), ((0, 1), (1, 0)), ((1, 0), (1, 1))], O=[((0, 0), (0, 1)), ((0, 1), (1, 1)), ((1, 1), (1, 0)), ((1, 0), (0, 0))],
                   P=[((0, 0), (0, 1)), ((0, 1), (1, 1)), ((1, 1), (1, .5)), ((1, .5), (0, .5))], A=[((0, 0), (.5, 1)), ((.5, 1), (1, 0)), ((.25, .4), (.75, .4))],
                   R=[((0, 0), (0, 1)), ((0, 1), (1, 1)), ((1, 1), (1, .5)), ((1, .5), (0, .5)), ((.4, .5), (1, 0))],
                   K=[((0, 0), (0, 1)), ((0, .4), (1, 1)), ((.35, .6), (1, 0))], I=[((.5, 0), (.5, 1))],
                   G=[((1, 1), (0, 1)), ((0, 1), (0, 0)), ((0, 0), (1, 0)), ((1, 0), (1, .45)), ((1, .45), (.55, .45))])
    for c in text:
        for a, b in strokes.get(c, ()):
            g = sh.LineString([(x+a[0]*w, y+a[1]*h), (x+b[0]*w, y+b[1]*h)]).buffer(t/2, cap_style='square')
            paint_on(p, [q[:2] for q in list(g.exterior.coords)[:-1]], 'paint', tint, .012)
        x += w*1.75


FRONT = -28.
HALF = 2.8                                                 # gate posts either side of the axis


@piece('temple-court', DOME, ranges=(150, 380, 1200), group='temple')
def court(p, lod):
    dress(p, 72, .35, 1.6, .2, 'plaster')
    with p.at(*(-v for v in p.origin)), p.at(*DOME, 0, AXIS):
        inv = lambda q: ((q[0]-DOME[0])*cos(radians(AXIS))+(q[1]-DOME[1])*sin(radians(AXIS)), -(q[0]-DOME[0])*sin(radians(AXIS))+(q[1]-DOME[1])*cos(radians(AXIS)))
        ring = [inv(c[:2]) for c in compound().exterior.coords][:-1]
        if lod < 2:
            for k, (a, b) in enumerate(zip(ring, ring[1:]+ring[:1])):
                if abs(a[1]-FRONT) < .8 and abs(b[1]-FRONT) < .8 and min(a[0], b[0]) < -5 < 5 < max(a[0], b[0]):
                    s = 1 if b[0] > a[0] else -1                    # the front, open between the posts
                    low_wall(p, a, (-s*5.1, FRONT), k*9); low_wall(p, (s*5.1, FRONT), b, k*9+4)
                else:
                    low_wall(p, a, b, k*9)
        # buildings
        hut(p, 16.9, 22.4, -15.6, -10.1, 2.7, 1.5, 'e9e6dd', (19.6,), (17.9, 21.3), 30)
        with p.at(-24.4, 12.6, 0, 90):                              # tiled office and kitchen along the east lane, front to the court
            hut(p, -7.4, 7.4, -2.9, 2.6, 2.9, 1.7, 'e2ad50', (-4.4, 3.2), (-6.2, -2.2, .4, 5.8), 40)
        with p.at(22.4, -21, 0, -90):
            shrine(p)
        with p.at(-19., -13., 0, 0):
            pavilion(p)
        # ticket booth for offerings beside the gate
        with p.at(9.4, FRONT+2.9, gz(p, 9.4, FRONT+2.9)):
            p.box(-1.3, 1.3, -1., 1., -.4, 1., 'plaster', 'f1ece0', skip='b', top=('granite', 'c9b8a6'))
            if lod < 2:
                for x in (-1.25, 1.17):
                    for y in (-.95, .87):
                        p.box(x, x+.08, y, y+.08, 1., 2.3, 'metal', 'e8e4da', skip='tb')
                p.box(-1.25, 1.25, .8, .95, 1., 2.3, 'plaster', 'e8dfca', skip='tb')
            Q = [(-1.7, -1.5), (1.7, -1.5), (1.7, 1.4), (-1.7, 1.4)]
            for a, b in zip(Q, Q[1:]+Q[:1]):
                p.face([(*a, 2.3), (*b, 2.3), (0, 0, 3.1)], 'sheet_metal', 'a5596b')
            p.face([(*q, 2.3) for q in Q[::-1]], 'sheet_metal', 'e6ddd0')
            p.box(-1.7, 1.7, -1.54, -1.5, 2.02, 2.32, 'paint', 'e0b23c', skip='')
            p.sign('SEVA COUNTER', 0, -1.58, 2.17, 2.4, .2, style='painted', fg='7a1f2a')
            p.solid(rect2(-1.3, -1., 1.3, 1.), -.3, 2.6)
            p.light(0, -.6, 2.2, 'tube', 'fff2dc', .9)
        # paving: forecourt slabs, and the narrower paths to the shrines and the office
        if lod == 2:
            return
        court_ = [(-6.4, FRONT-2.4), (6.4, FRONT-2.4), (7.6, -22.4), (6.3, -20.4), (6.3, -11.2), (-6.3, -11.2), (-6.3, -20.4), (-7.6, -22.4)]
        slabs(p, court_, 0, 1.25, .8)
        slabs(p, [(6.2, -22.1), (15.4, -22.), (15.4, -23.5), (19.7, -23.5), (19.7, -18.5), (15.4, -18.5), (15.4, -20.), (6.2, -20.1)], 1, .95, .68)
        slabs(p, [(6.2, -17.), (18.7, -17.6), (20.6, -17.6), (20.6, -15.7), (6.2, -15.8)], 2, .95, .62)
        slabs(p, [(-14.2, -14.6), (-6.2, -15.2), (-6.2, -13.4), (-14.2, -12.8)], 3, .95, .62)
        slabs(p, [(-14.4, -10.6), (-12.9, -12.9), (-11.8, -12.4), (-13.2, -10.), (-19., 2.5), (-20.6, 5.), (-20.8, 17.), (-22., 17.), (-22., 4.6), (-20.2, 1.8)], 4, .8, .7)
        if lod:
            return
        for s in (-1, 1):
            for a, b in ((-19.7, -17.5), (-15.4, -12.2)) if s > 0 else ((-19.9, -15.6), (-13., -12.)):
                post_rail(p, [(s*6.6, a), (s*6.6, b)])
        post_rail(p, [(7.8, -22.5), (15.6, -22.5)]); post_rail(p, [(7.8, -19.6), (15.6, -19.5)])
        oil_lamp(p, .4, -18.3)
        lily_pond(p, 12.1, -13.2)
        for x in (-HALF, HALF):
            globe_post(p, x, FRONT)
        z = gz(p, 0, FRONT)
        for s in (-1, 1):                                           # leaves folded back against the wall, brick piers behind them
            gate_leaf(p, s*3.3, s*4.75, FRONT, z+.05)
            x = s*4.95
            p.box(x-.17, x+.17, FRONT-.17, FRONT+.17, z-.4, z+1.55, 'brick', 'ffffff', skip='b', top=('concrete', 'c9b28e'))
            p.block(rect2(x-.17, FRONT-.17, x+.17, FRONT+.17), z-.4, z+1.6)
        # notices, racks, plants, lamps
        for x, y, d, text, sub, w, bg, fg in ((-8.6, -26.2, 14, 'SRI VENUGOPALA TEMPLE', 'PLEASE LEAVE SHOES OUTSIDE', 2.3, '6b1f2a', 'f3d58a'),
                                              (8.2, -18.7, -20, 'SILENCE PLEASE', 'NO PHOTOGRAPHY INSIDE', 1.5, '1f2224', 'e9e4d6')):
            g = gz(p, x, y)
            with p.at(x, y, g, d):
                p.box(-w/2, w/2, 0, .05, .75, 1.75, 'metal', bg)
                for u in (-w/2+.1, w/2-.16):
                    p.box(u, u+.06, .05, .1, -.3, 1.8, 'metal', '3a3c3e', skip='b')
                p.sign(text, 0, -.012, 1.33, w-.12, .5, sub=sub, bg=bg, fg=fg)
                p.block(rect2(-w/2, 0, w/2, .1), 0, 1.8)
        with p.at(-6.6, FRONT-.13, z):
            p.box(-.5, .5, -.03, 0, .28, .6, 'metal', 'e0b63c', skip='n')
            p.sign('OUTSIDE EATABLES', 0, -.035, .44, .92, .26, sub='ARE NOT ALLOWED', bg='e0b63c', fg='33261a')
        shoe_rack(p, -7.5, -24.6, 90, 5); shoe_rack(p, 7.2, -25.2, -90, 9)
        for k, (x, y) in enumerate(((-4., -26.9), (4., -26.9), (-6.6, -21.5), (6.8, -23.3), (-5.6, -12.9), (5.7, -12.9))):
            potted_palm(p, x, y, gz(p, x, y)+.05, k+11, .9)
        for x, y in ((-9.6, -20.5), (10.2, -18.), (-13., 2.), (14.5, 3.5), (13., -25.6)):      # pole lamps with one tube
            g = gz(p, x, y)
            p.lathe([(.06, g-.1), (.045, g+4.6)], 'metal', 'b9bcbb', 8, x, y)
            s = -1 if x > 0 else 1
            p.tube([(x, y, g+4.55), (x+s*.5, y-.1, g+4.75)], .025, 'metal', 'b9bcbb', 5)
            p.box(*sorted((x+s*.3, x+s*1.25)), y-.17, y-.06, g+4.72, g+4.79, 'metal', 'e3e3de')
            p.box(*sorted((x+s*.33, x+s*1.22)), y-.15, y-.08, g+4.69, g+4.72, 'glow', 'f2f6ff', skip='t')
            p.light(x+s*.8, y-.12, g+4.65, 'street', 'eef3ff', .8)
            p.block(Point(x, y).buffer(.09, 1), g, g+4)
        bench(p, -11.5, -17.6, 90, 'temple-bench-1', 'a08c72'); bench(p, 11.6, -24.6, 180, 'temple-bench-2', 'a08c72')
        litter(p, -7.7, -22.6)
        write_road(p, 'NO', -4.4, FRONT-4.6, .62); write_road(p, 'PARKING', -1.6, FRONT-4.6, .62)
        g = gz(p, -4.6, FRONT-1.)
        p.spot('temple-gate', 'info', 0, FRONT-1., z+.05, deg=90, label='Sri Venugopala Temple')
        p.spot('temple-view', 'view', 1.6, -20.6, z+.05, deg=94, label='Temple front')


# ---- the garden --------------------------------------------------------------------------------
LEN, BASIN, HALFW = 84., 12., 1.6
SPAN = 84.53
lawn = lambda s: 4.5-1.2*s/SPAN                              # level of the lawn beside the channel, agreed with terrain.py
POOL_S, POOL_R, POOL_Z = 91.5, 5.5, 3.3


def elephant(p, seed):
    """Life-size painted elephant, standing at the origin and facing +x, trunk lifted and curling out. 2.75 m tall."""
    grey, pink, ivory = 'a3a6ab', 'c08f98', 'eee6d2'
    low = lambda q, n: mix(mul(grey, .86+.14*min(1, .5+.6*n[2])), ALGAE, .16*(q[2] < .5)+.05*h01(seed, round(q[0]*4), round(q[1]*4)))
    R = lambda x, z, hw, hh, tilt=0.: ((x, 0, z), (0, hw, 0), (tilt*hh, 0, hh))
    fine = p.lod == 0
    body = [R(-1.62, 1.74, .06, .1), R(-1.56, 1.72, .36, .46), R(-1.35, 1.68, .58, .68), R(-.95, 1.65, .7, .77), R(-.45, 1.61, .75, .8), R(.05, 1.62, .73, .8),
            R(.45, 1.7, .65, .76), R(.75, 1.82, .5, .64), R(1., 1.95, .36, .5)]
    loft(p, body if fine else body[::2], 'paint', low, 18)
    head = [R(.55, 2.18, .1, .16), R(.66, 2.2, .36, .42), R(.88, 2.24, .45, .53), R(1.12, 2.22, .42, .51, -.1), R(1.32, 2.12, .33, .42, -.2), R(1.46, 2., .22, .28, -.3), R(1.52, 1.95, .12, .16, -.3)]
    loft(p, head if fine else head[::2], 'paint', low, 16)
    spine = [(1.38, 2.05, .23), (1.58, 1.88, .19), (1.76, 1.79, .16), (1.95, 1.79, .13), (2.14, 1.86, .105), (2.32, 1.95, .09), (2.48, 1.98, .08), (2.56, 1.965, .07)]
    rings = []
    for i, (x, z, r) in enumerate(spine):
        a, b = spine[max(0, i-1)], spine[min(len(spine)-1, i+1)]
        dx, dz = b[0]-a[0], b[1]-a[1]
        L = hypot(dx, dz)
        rings.append(((x, 0, z), (0, r, 0), (-dz/L*r, 0, dx/L*r)))
    loft(p, rings, 'paint', low, 12)
    for s in (-1, 1):
        for x0, y0, top, pts in ((.72, .37, 1.62, ((0, .24), (.04, .2), (.08, .17), (.06, .17), (.05, .2), (.05, .215))),
                                 (-1.05, .4, 1.7, ((0, .34), (.02, .29), (-.05, .2), (-.1, .175), (-.04, .195), (-.03, .215)))):
            zs = (1., .72, .45, .22, .08, 0.)
            leg = [((x0+o, s*(y0-lean), top*z), (r, 0, 0), (0, r*.92, 0)) for z, (o, r), lean in zip(zs, pts, (.2, .07, .01, 0, 0, 0))]
            loft(p, leg, 'paint', low, 12)
            if fine:
                for k in range(4):
                    a = radians(-45+30*k)
                    disc_ = [(x0+pts[-1][0]+.219*cos(a)+.035*cos(t)*-sin(a), s*y0+(.2*sin(a)+.035*cos(t)*cos(a)), .055+.045*sin(t)) for t in np.linspace(0, 2*pi, 7)[:-1]]
                    p.face(disc_, 'paint', 'e2dccb')
        # ears fall back from the head, pink inside
        E = [(.98, .42, 2.5), (.72, .6, 2.56), (.44, .74, 2.42), (.36, .78, 2.14), (.46, .72, 1.86), (.66, .58, 1.72), (.86, .47, 1.84), (.97, .4, 2.1)]
        c = (.72, .6, 2.14)
        for a, b in zip(E, E[1:]+E[:1]):
            f = [(a[0], s*a[1], a[2]), (b[0], s*b[1], b[2]), (c[0], s*c[1], c[2])]
            f = f if s > 0 else f[::-1]
            p.face(f, 'paint', [mul(grey, .92), mul(grey, .92), mix(grey, pink, .75)])
            p.face([(q[0]-.02, q[1]-s*.03, q[2]) for q in f[::-1]], 'paint', mul(grey, .75))
        tusk = [((1.4+.1*k, s*(.2+.012*k), 1.86-.03*k+.017*k*k), (0, r, 0), (0, 0, r)) for k, r in enumerate((.055, .05, .043, .034, .022, .008))]
        loft(p, tusk, 'marble', ivory, 8)
        if fine:                                               # eye
            loft(p, [((1.27, s*(.335+o), 2.25), (r, 0, 0), (0, 0, r)) for o, r in ((0, .05), (.03, .036), (.045, .004))], 'paint', '1d1a18', 8, False)
    # open mouth under the trunk, tail
    loft(p, [((1.3, 0, 1.78), (0, .15, 0), (.02, 0, .09)), ((1.48, 0, 1.7), (0, .11, 0), (.02, 0, .05)), ((1.6, 0, 1.68), (0, .04, 0), (.01, 0, .02))], 'paint', pink, 8)
    if fine:
        p.tube([(-1.6, 0, 1.95), (-1.74, 0, 1.6), (-1.72, 0, 1.15), (-1.68, 0, .95)], .032, 'paint', grey, 6)
        p.tube([(-1.68, 0, .97), (-1.7, 0, .72)], .05, 'paint', '4b4a4a', 5)


def plinth(p, z):
    """Orange plinth with recessed panels, carved rosettes and a red-brown cornice. Frame: x towards the axis edge at 0, going outwards."""
    W, D, H = 4.4, 2.5, 1.56
    o, dk, cap = 'eda257', 'd98a42', '7f3a2c'
    p.box(-.18, W+.18, -D/2-.18, D/2+.18, z-.6, z+.16, 'plaster', dk, skip='b')
    p.box(-.08, W+.08, -D/2-.08, D/2+.08, z+.16, z+.3, 'plaster', o, skip='b')
    p.box(0, W, -D/2, D/2, z+.3, z+H-.24, 'plaster', o, skip='tb')
    p.box(-.08, W+.08, -D/2-.08, D/2+.08, z+H-.24, z+H-.1, 'plaster', cap, skip='')
    p.box(-.18, W+.18, -D/2-.18, D/2+.18, z+H-.1, z+H, 'plaster', 'b9a48a', skip='')
    p.solid(rect2(-.18, -D/2-.18, W+.18, D/2+.18), z-.5, z+H)
    p.solid(rect2(.4, -.9, W-.4, .9), z+H, z+H+2.6)
    if p.lod:
        return
    P = [(0, -D/2), (W, -D/2), (W, D/2), (0, D/2)]
    for a, b in zip(P, P[1:]+P[:1]):
        with p.along(a, b) as L:
            n = 3 if L > 3 else 2
            for k in range(n):
                x0, x1 = L*k/n+.12, L*(k+1)/n-.12
                for q in ((x0, x1, z+.36, z+.41), (x0, x1, z+1.2, z+1.25), (x0, x0+.05, z+.41, z+1.2), (x1-.05, x1, z+.41, z+1.2)):
                    p.box(q[0], q[1], -.035, 0, q[2], q[3], 'plaster', dk, skip='n')
                lotus(p, (x0+x1)/2, -.012, z+.8, .27, ('e39a50', 'd98d45', 'f0b468'))
            for k in range(int(L/.16)):                        # dentils
                p.box(.04+k*.16, .12+k*.16, -.12, -.08, z+H-.24, z+H-.1, 'plaster', 'a3543c', skip='nt')


def garden_lamp(p, x, y):
    """Black post with an upturned white bowl under a flat hat."""
    z = gz(p, x, y)
    p.lathe([(.11, z-.1), (.1, z+.25), (.045, z+.32), (.04, z+3.4), (.09, z+3.46)], 'metal', '1d1f21', 8, x, y)
    p.lathe([(.08, z+3.46), (.2, z+3.62), (.27, z+3.84)], 'glow', 'f8f4ea', 12, x, y)
    p.lathe([(.3, z+3.83), (.3, z+3.87), (.05, z+3.98), (0, z+4.)], 'metal', '33363a', 12, x, y)
    p.light(x, y, z+3.7, 'street', 'fff4e2', .75)
    p.block(Point(x, y).buffer(.12, 1), z, z+3.5)


def scallops(p, x, s0, s1, side):
    """White precast edging, about 40 cm high, with a wavy top."""
    if p.lod:
        return
    n = round((s1-s0)/.6)
    for k in range(n):
        a, b = s0+(s1-s0)*k/n, s0+(s1-s0)*(k+1)/n
        z = gz(p, x, (a+b)/2)
        c, r = (a+b)/2, (b-a)/2
        top = [(c+r*cos(t), z+.2+.17*sin(t)) for t in (0, pi/4, pi/2, 3*pi/4, pi)]
        P = [(b, z-.15), *top, (a, z-.15)]                      # (y, z), anticlockwise seen from +x
        t = mix('ece9df', ALGAE, .1+.22*h01(k, side))
        p.face([(x+.05, u, v) for u, v in P][::-1], 'plaster', t); p.face([(x-.05, u, v) for u, v in P], 'plaster', t)
        for (u0, v0), (u1, v1) in zip(top, top[1:]):
            p.face([(x-.05, u0, v0), (x+.05, u0, v0), (x+.05, u1, v1), (x-.05, u1, v1)][::-1], 'plaster', t)


def channel(p):
    """Seven shallow basins that step down from the elephants to the round pool, painted light blue."""
    blue, deep = '3aa3dc', '2f8fc6'
    w = HALFW-.06
    for k in range(7):
        s0, s1 = BASIN*k, BASIN*(k+1)
        end = lawn(s1)
        bed, wat = end-.42, end-.14
        a, b = s0+.12, s1-.12
        p.face([(-w, a, bed), (w, a, bed), (w, b, bed), (-w, b, bed)], 'plaster', '86c4e0')
        if p.lod == 0:
            p.face([(-w, a, wat), (w, a, wat), (w, b, wat), (-w, b, wat)], 'glass', '4fa9c4', a=0)
        else:
            p.face([(-w, a, wat), (w, a, wat), (w, b, wat), (-w, b, wat)], 'plaster', '4b9fc4')
        for s in (-1, 1):                                       # sides and coping follow the lawn
            za, zb = lawn(s0)+.07, lawn(s1)+.07
            f = [(s*w, s0, bed-.05), (s*w, s1, bed-.05), (s*w, s1, zb), (s*w, s0, za)]
            p.face(f if s < 0 else f[::-1], 'plaster', blue)
            g = [(s*w, s0, za), (s*w, s1, zb), (s*(w+.26), s1, zb), (s*(w+.26), s0, za)]
            p.face(g if s < 0 else g[::-1], 'concrete', 'cfc8b8')
            h = [(s*(w+.26), s0, za-.3), (s*(w+.26), s1, zb-.3), (s*(w+.26), s1, zb), (s*(w+.26), s0, za)]
            p.face(h[::-1] if s < 0 else h, 'concrete', 'bdb5a3')
        up = (lawn(s0)-.14 if k else lawn(0)+.02)+.02            # weir at the head of the basin
        p.box(-w, w, s0-.12, s0+.12, bed-.1, up, 'plaster', deep, skip='bew', top=('plaster', blue))
        if p.lod == 0:
            for j in range(2):
                y = s0+3.+j*5.6
                for x in (-.7, 0, .7):
                    p.lathe([(.035, bed), (.035, wat+.05), (.02, wat+.12), (0, wat+.12)], 'metal', '6d6a62', 6, x, y)
                p.box(-.8, .8, y-.02, y+.02, bed+.02, bed+.06, 'metal', '7d7a70')
    p.box(-w-.26, w+.26, LEN-.12, LEN+.14, lawn(LEN)-.6, lawn(LEN)+.07, 'concrete', 'cfc8b8', skip='b')
    p.box(-w-.26, w+.26, -.14, .12, lawn(0)-.5, lawn(0)+.07, 'concrete', 'cfc8b8', skip='b')
    if p.lod == 0:
        p.block(rect2(-HALFW-.1, -.1, HALFW+.1, LEN+.1), 2.3, lawn(0)+.12)


def pool(p):
    """Round fountain pool with a stepped grey rim, blue inside, lamp blocks and a ring of dark leaves."""
    y0, z, n = POOL_S, POOL_Z, 40 if p.lod == 0 else 20
    def ring(r, h, bump=0.):
        out = []
        for k in range(n):
            t = 2*pi*k/n
            e = r+(bump if (k*8//n*1.) % 1 == 0 and (k % (n//8)) in (0, 1) else 0.)
            out.append((e*cos(t), y0+e*sin(t), z+h))
        return out
    rr = [(ring(POOL_R+.42, -.3, .3), ring(POOL_R+.42, .56, .3), '9a978d', 'concrete'), (ring(POOL_R+.42, .56, .3), ring(POOL_R, .56, .3), 'b4b0a4', 'concrete'),
          (ring(POOL_R, .56, .3), ring(POOL_R, -.1, .3), '2f93cc', 'plaster')]
    for a, b, t, m in rr:
        for k in range(n):
            j = (k+1) % n
            p.face([a[k], a[j], b[j], b[k]], m, t)
    inner = ring(POOL_R, .3, .3)
    if p.lod == 0:
        p.face(inner, 'glass', '4a9a9c', a=0)
    else:
        p.face(inner, 'plaster', '4b9aa8')
    if p.lod:
        return
    for k in range(8):                                          # stepped blocks with a spotlight, small jets inside
        t = 2*pi*(k+.55)/8
        with p.at((POOL_R+.2)*cos(t), y0+(POOL_R+.2)*sin(t), z+.56, k*45+25-90):
            for q, h in ((.46, .13), (.34, .26), (.22, .38)):
                p.box(-q, q, -.26, .26, h-.13, h, 'concrete', 'a5a297', skip='b')
            p.lathe([(.05, .38), (.05, .5), (.1, .56), (.12, .7)], 'metal', '2c2e2f', 8)
        x, y = 3.4*cos(t), y0+3.4*sin(t)
        p.lathe([(.05, z+.1), (.05, z+.42), (.09, z+.44), (.03, z+.56), (0, z+.56)], 'metal', '3a3b3a', 7, x, y)
    p.lathe([(.26, z+.05), (.2, z+.5), (.1, z+.62), (.05, z+.95), (0, z+.95)], 'metal', '3f4040', 10, 0, y0)
    for k in range(150):                                        # strap leaves round the rim
        t = 2*pi*(k+h01(k, 8))/150
        r = 6.45+.5*h01(k, 9)
        x, y = r*cos(t), y0+r*sin(t)
        g = ('47603f', '55704a', '5b4a55', '6a8055')[int(4*h01(k, 10))]
        for j in range(5):
            a = 1.26*j+k
            L, u, v = .34+.16*h01(k, j), cos(a), sin(a)
            q = [(x-.028*v, y+.028*u, z), (x+.028*v, y-.028*u, z), (x+.6*L*u+.03*v, y+.6*L*v-.03*u, z+.9*L), (x+L*u, y+L*v, z+.8*L)]
            p.face(q, 'fabric', g); p.face(q[::-1], 'fabric', mul(g, .75))
    m = 48
    for k in range(m):                                          # brick-on-edge kerb
        a, b = 2*pi*k/m, 2*pi*(k+1)/m
        for r0, r1, h0, h1 in ((7.08, 7.08, .1, -.1), (6.96, 7.08, .1, .1)):
            q = [(r0*cos(a), y0+r0*sin(a), z+h0), (r1*cos(a), y0+r1*sin(a), z+h1), (r1*cos(b), y0+r1*sin(b), z+h1), (r0*cos(b), y0+r0*sin(b), z+h0)]
            p.face(q, 'brick', 'e8c4b4')
    p.block(Point(0, y0).buffer(POOL_R+.75, 5), z-.5, z+.62)
    for x, y, d in ((3.4, y0-8.3, 0),):
        p.spot('temple-pool-view', 'view', x, y, gz(p, x, y)+.04, deg=-90, label='Temple Garden, looking back to the temple')


@piece('temple-garden', (-196., -194.), ranges=(170, 420, 1400), group='temple')
def garden(p, lod):
    dress(p, 73, .3, 1.2, .2, 'plaster')
    with p.at(*(-v for v in p.origin)), p.at(*GARDEN, 0, TURN):
        z = 4.5
        for s in (-1, 1):
            with p.at(s*1.75, -2.55, 0, 0 if s > 0 else 180):
                plinth(p, z)
                if lod < 2:
                    with p.at(2.1, 0, z+1.56, 180):
                        elephant(p, 5+s)
                else:
                    p.box(.6, 3.9, -.6, .6, z+2.4, z+4., 'plaster', '96989c')
        if lod == 2:
            p.box(-1.8, 1.8, 0, LEN, 2.6, 3.5, 'plaster', '4b9fc4', skip='b')
            return
        channel(p)
        pool(p)
        if lod:
            return
        moss = 'dfe3c4'
        # brick apron between road and elephants, then cobbled paths either side of the water
        pave(p, [(-9.5, -9.4), (9.5, -9.4), (8.2, -4.2), (1.7, -4.2), (1.7, -.2), (-1.7, -.2), (-1.7, -4.2), (-8.2, -4.2)], 'paver_red', 'e6cbbd', lift=.03)
        for s in (-1, 1):
            q = [(s*1.86, -1.), (s*4.75, -.9), (s*4.75, LEN), (s*1.86, LEN)]
            pave(p, q if s > 0 else q[::-1], 'cobble', moss, lift=.02)
            scallops(p, s*4.9, .4, 81.6, s)
            for k in range(8):
                garden_lamp(p, s*5.5, 5.+k*10.6)
            for k, y in enumerate((14.5, 36., 57.5, 77.)):
                bench(p, s*4.15, y, -90*s, f'temple-garden-{"a" if s < 0 else "b"}{k+1}', '9aa08c')
            for k in range(9):
                y = 2.2+k*9.4
                potted_palm(p, s*5.4, y, gz(p, s*5.4, y)+.02, k+20*(s > 0), .85)
        pave(p, [(-8.4, LEN+.2), (8.4, LEN+.2), (8.6, POOL_S), (6., POOL_S+6.3), (0, POOL_S+8.6), (-6., POOL_S+6.3), (-8.6, POOL_S)], 'cobble', 'e6d5c2', lift=.03)
        # white railing across the head of the channel
        for h in (.32, .62, .92):
            p.tube([(-1.62, .55, z+h-.05), (-1.62, -.12, z+h), (1.62, -.12, z+h), (1.62, .55, z+h-.05)], .02, 'metal', 'e9ebe8', 5)
        for x in (-1.62, -.8, 0, .8, 1.62):
            p.tube([(x, -.12, z-.1), (x, -.12, z+.94)], .024, 'metal', 'e9ebe8', 5)
        p.block(rect2(-1.7, -.2, 1.7, .1), z-.2, z+1.)
        for s in (-1, 1):                                        # lamps on the elephants
            p.light(s*3.6, -4.6, z+1.8, 'flood', 'fff0d0', .8)
        with p.at(-4.6, -3.81, z+.95):                           # plaque on the left plinth, spelling not certain in the photo
            p.box(-.55, .55, -.03, 0, -.3, .3, 'marble', 'd9d2c4', skip='n')
            p.sign('BRINDAVAN', 0, -.035, .06, .9, .26, style='painted', fg='4a3b30')
        p.spot('temple-garden-view', 'view', 0, -5.2, gz(p, 0, -5.2)+.03, deg=90, label='Temple Garden')


import meadows, murals                                     # noqa: E402,F401  their pieces build with this module, @temple
