"""Student Plaza. Plan measured from OpenStreetMap and the October 2025 aerial, details from the owner's photos.

Everything is polar round the origin. AX points at Gate 2 (bearing 348.5). Each shop building uses its own
angle u in degrees, 0 at the seating end to 82 at the stair tower, so both share one description mirrored about AX.
"""
from array import array
from math import ceil, cos, degrees, floor, hypot, pi, radians, sin, tan
from random import Random
import shapely as sh
from shapely.geometry import Polygon
from build import piece
from kit import GROUP, lerp, rgb

AX = 101.5
SHOP, SEAT, GAP = 82., 42., 27.
FLOOR, GAL, F1, ROOF, PARA, TOWER = .6, 1.35, 5.5, 9.65, 10.7, 12.4
STEP0, FRONT, BACK, WALL, OUT = 17.75, 19.55, 20.15, 22.5, 28.4
PIL = [3.0, 17.9, 28.4, 38.9, 49.4, 59.9, 70.4, 80.9]     # pilaster centres: the bay beside the seats is wider

W, CREAM, BRICK = 'f1eee5', 'f3e2b0', '7e4f3a'
MOULD, STONE, NOSE, MAROON = '5f5e58', '8c7b6c', '4e2f2c', '5a2f2e'
PARAPET = 'f2e8c9'
RED, TAN, SAND, ALGAE = '823836', 'bf8a5c', 'dfbb80', '8e8468'
INK = '34332f'
PERG, SHEET, IRON, STEEL = '7d4a35', 'd2cfc6', '26282a', 'c3c7c9'


# Average colour of the texture layers that carry their own colour. Tints in this file are the colour we want to see.
BASE = {k: rgb(v) for k, v in dict(brick='984f3a', brick_dark='6b3c2e', clay_tile='9b4e33', granite='b0a7a0', granite_dark='493c37', plaza_stone='d8b274', paver_red='7b5248', stone_wall='8f5e47', wood='95623c').items()}


# ---- helpers ----
def true(mat, c):
    c, b = rgb(c), BASE.get(mat)
    return c if b is None else tuple(min(255, round(255*v/w)) for v, w in zip(c, b))


def real(p):
    """Make every tint on this piece mean the final colour, also for layers with their own colour."""
    raw = p.face
    p.face = lambda pts, mat, tint=W, **kw: raw(pts, mat, true(mat, tint), **kw)
    return p


def P(r, th, *z):
    return (r*cos(radians(th)), r*sin(radians(th)), *z)


def noise(x, y, s=1.):
    """Smooth value noise in 0..1, the same on every build."""
    x, y = x/s+500, y/s+500
    i, j = floor(x), floor(y)
    fx, fy = x-i, y-j
    fx, fy = fx*fx*(3-2*fx), fy*fy*(3-2*fy)
    h = lambda a, b: ((a*374761393+b*668265263) ^ (a*b*1274126177+a)) % 1000003 / 1000003
    return ((h(i, j)*(1-fx)+h(i+1, j)*fx)*(1-fy)+(h(i, j+1)*(1-fx)+h(i+1, j+1)*fx)*fy)


def mix(a, b, t):
    return tuple(int(max(0, min(255, v))) for v in lerp(rgb(a), rgb(b), max(0., min(1., t))))


def blend(p, pts, mat, tints, normals=None, uv=None):
    """Face with one tint per corner, for stains that fade."""
    g = GROUP.get(mat, 'solid')
    n = len(p.c.get(g, ()))
    p.face(pts, mat, tints[0], normals=normals, uv=uv)
    c = p.c.get(g, ())
    if len(c) > n:
        for k, t in enumerate(tints):
            c[n+5*k+1:n+5*k+4] = array('B', true(mat, t))


def streak(p, x, w, z, h, base, dark, mat='plaster_old', y=-.004):
    """Rain stain hanging from height z on a wall frame, fading out at the sides and the foot."""
    q = h*(.6+.3*abs(sin(x*37)))
    blend(p, [(x-w*.3, y, z-q), (x, y, z-h), (x, y, z), (x-w*.5, y, z)], mat, [base, base, dark, base])
    blend(p, [(x, y, z-h), (x+w*.3, y, z-q), (x+w*.5, y, z), (x, y, z)], mat, [base, base, base, dark])


def arcs(p, a0, a1, da):
    da *= (1, 2, 5)[p.lod]
    n = max(1, ceil(abs(a1-a0)/da-1e-6))
    return [(a0+(a1-a0)*k/n, a0+(a1-a0)*(k+1)/n) for k in range(n)]


def sector(p, r0, r1, a0, a1, z, mat, tint, da=3., up=True, z1=None):
    """Flat or conical ring sector, a0 < a1. tint may be a function of (x, y)."""
    z1 = z if z1 is None else z1
    for a, b in arcs(p, a0, a1, da):
        q = [P(r0, a, z), P(r1, a, z1), P(r1, b, z1), P(r0, b, z)]
        if callable(tint):
            blend(p, q, mat, [tint(*v[:2]) for v in q])
        else:
            p.face(q if up else q[::-1], mat, tint)


def sweep(p, prof, a0, a1, mat, tint, da=2.4, caps=True, smooth=True):
    """Moulding: a path of (radius, height, optional tint) swept round the centre. Faces look to the right of the path."""
    for (r0, z0, *t0), (r1, z1, *t1) in zip(prof, prof[1:]):
        L = hypot(r1-r0, z1-z0)
        if L < 1e-6:
            continue
        nr, nz = (z1-z0)/L, (r0-r1)/L
        for a, b in arcs(p, a0, a1, da):
            q = [P(r0, a, z0), P(r0, b, z0), P(r1, b, z1), P(r1, a, z1)]
            N = [(nr*cos(radians(t)), nr*sin(radians(t)), nz) for t in (a, b, b, a)] if smooth else None
            R = (r0+r1)/2
            uv = None if abs(nz) > .8 else [(R*radians(a), z0), (R*radians(b), z0), (R*radians(b), z1), (R*radians(a), z1)]
            ta, tb = t0[0] if t0 else tint, t1[0] if t1 else tint
            blend(p, q, mat, [ta, ta, tb, tb], N, uv)
    if caps and p.lod < 2:
        poly = Polygon([(r, z) for r, z, *_ in prof])
        if poly.is_valid and poly.area > 1e-4:
            for t in sh.constrained_delaunay_triangles(poly).geoms:
                v = list(sh.orient_polygons(t).exterior.coords)[:3]
                p.face([P(r, a0, z) for r, z in v], mat, tint)
                p.face([P(r, a1, z) for r, z in reversed(v)], mat, tint)


def inner(p, r, a0, a1, z0, z1, mat, tint, da=2.4):
    """Curved wall facing the centre."""
    sweep(p, [(r, z1), (r, z0)], a0, a1, mat, tint, da, caps=False)


def outer(p, r, a0, a1, z0, z1, mat, tint, da=2.4):
    sweep(p, [(r, z0), (r, z1)], a0, a1, mat, tint, da, caps=False)


def facing(p, r, th, z=0.):
    """Frame at (r, th) whose local -y looks at the plaza centre and +y points outward."""
    return p.at(*P(r, th), z, th-90)


def away(p, r, th, z=0.):
    return p.at(*P(r, th), z, th+90)


def disc(p, x, y, z, deg, r, t, mat, tint, eye=None, seg=14):
    """Coin on edge. Its axis is horizontal at angle deg, face towards deg."""
    seg = max(6, seg//(1+p.lod))
    with p.at(x, y, z, deg-90):
        rim = [(r*cos(2*pi*k/seg), r*sin(2*pi*k/seg)) for k in range(seg)]
        for k in range(seg):
            (x0, z0), (x1, z1) = rim[k], rim[(k+1) % seg]
            p.face([(x1, 0, z1), (x1, t, z1), (x0, t, z0), (x0, 0, z0)], mat, tint,
                   normals=[(x1/r, 0, z1/r), (x1/r, 0, z1/r), (x0/r, 0, z0/r), (x0/r, 0, z0/r)])
            if p.lod == 0 and eye:       # spiral channel as a sunk ring and a raised eye
                for (f0, d0), (f1, d1), c in (((1, 0), (.78, 0), tint), ((.78, 0), (.66, -.035), eye), ((.66, -.035), (.5, 0), tint),
                                              ((.5, 0), (.4, -.03), eye), ((.4, -.03), (0, .02), tint)):
                    q = [(x0*f0, t+d0, z0*f0), (x0*f1, t+d1, z0*f1), (x1*f1, t+d1, z1*f1), (x1*f0, t+d0, z1*f0)]
                    p.face(q if f1 else [q[0], q[1], q[3]], mat, c)
        if not (p.lod == 0 and eye):
            p.face([(a, t, b) for a, b in rim][::-1], mat, tint)


def tiles(p, r0, r1, a0, a1, z, mat, tint, gap=.012):
    """One wedge-shaped slab with a dark joint left round it."""
    g0, g1 = degrees(gap/2/max(r0, .2)), degrees(gap/2/r1)
    q = [P(r0+gap/2, a0+g0, z), P(r1-gap/2, a0+g1, z)]
    n = max(1, round((a1-a0)/8))
    q += [P(r1-gap/2, a0+g1+(a1-a0-2*g1)*k/n, z) for k in range(1, n+1)] + [P(r0+gap/2, a1-g0, z)]
    p.face(q, mat, tint)


def shrub(p, x, y, z, r, seed, tint='5d7a3c', n=60):
    rnd = Random(seed)
    if p.lod == 2:
        return
    for _ in range(n if p.lod == 0 else n//5):
        a, e, d = rnd.random()*2*pi, rnd.random()*1.5-.35, r*(.45+.55*rnd.random())
        c = (x+d*cos(a)*cos(e), y+d*sin(a)*cos(e), z+r+d*sin(e))
        s, b = r*(.34 if p.lod == 0 else .7), rnd.random()*2*pi
        u = (s*cos(b), s*sin(b), s*(rnd.random()-.4))
        w = (-s*.5*sin(b), s*.5*cos(b), s*.5*(rnd.random()-.2))
        q = [tuple(c[i]+j*u[i]+k*w[i] for i in range(3)) for j, k in ((-1, 0), (0, -1), (1, 0), (0, 1))]
        N = [tuple((v[i]-(x, y, z+r*.6)[i])/r for i in range(3)) for v in q]
        t = mix(tint, '2f4a22' if rnd.random() < .5 else 'a9b85a', rnd.random()*.6)
        p.face(q, 'fabric', t, normals=N); p.face(q[::-1], 'fabric', t, normals=N[::-1])


def pot(p, x, y, z, seed, r=.27, tint='5d7a3c'):
    if p.lod == 2:
        return
    p.lathe([(r*.62, z), (r*.95, z+.42), (r*1.08, z+.42), (r*1.08, z+.5), (r*.9, z+.5), (0, z+.46)], 'concrete', 'a4583a', 10, x, y)
    shrub(p, x, y, z+.42, r*1.35, seed, tint)
    p.block([(x-r, y-r), (x+r, y-r), (x+r, y+r), (x-r, y+r)], z, z+.9)


def bin_(p, x, y, z):
    p.cyl(x, y, z, z+.72, .26, 'paint', '2f6b3c', 12, r1=.29)
    p.lathe([(.31, z+.7), (.31, z+.8), (.2, z+.95), (0, z+.97)], 'paint', 'd8b21f', 12, x, y)
    p.block([(x-.26, y-.26), (x+.26, y-.26), (x+.26, y+.26), (x-.26, y+.26)], z, z+.95)


def wheelie(p, x, y, z, tint):
    """Two-wheeled bin, front towards local -y."""
    p.prism(Polygon([(x-.24, y-.3), (x+.24, y-.3), (x+.24, y+.24), (x-.24, y+.24)]), z+.06, z+.92, 'paint', tint)
    p.box(x-.29, x+.29, y-.36, y+.3, z+.92, z+1., 'paint', mix(tint, '000000', .25))
    p.box(x-.25, x+.25, y+.24, y+.31, z+.8, z+.86, 'paint', '2a2c2e'); p.box(x-.27, x+.27, y+.16, y+.3, z, z+.18, 'paint', '1d1f20')
    p.block([(x-.29, y-.36), (x+.29, y-.36), (x+.29, y+.3), (x-.29, y+.3)], z, z+1.)


def post_lamp(p, x, y, z, h=3.9):
    if p.lod == 2:
        p.box(x-.05, x+.05, y-.05, y+.05, z, z+h, 'metal', '4a4d50', skip='tb')
        return
    p.cyl(x, y, z-.2, z+.35, .07, 'metal', '4a4d50', 8)
    p.cyl(x, y, z+.35, z+h-.35, .04, 'metal', '4a4d50', 6, caps=False)
    p.lathe([(.05, z+h-.4), (.3, z+h-.08), (.33, z+h-.04), (.33, z+h), (0, z+h+.03)], 'metal', '5a5d60', 12, x, y)
    p.lathe([(.29, z+h-.09), (.0, z+h-.15)], 'glow', 'ffe2b0', 10, x, y)
    p.light(x, y, z+h-.25, 'street', 'ffd9a0', .8)
    p.block([(x-.08, y-.08), (x+.08, y-.08), (x+.08, y+.08), (x-.08, y+.08)], z, z+h)


def updown(p, x, y, z):
    """Up-and-down wall lamp against a wall at local y."""
    if p.lod == 0:
        p.box(x-.05, x+.05, y-.13, y, z-.13, z+.13, 'metal', '5a5148', skip='n')
        for s in (-1, 1):
            q = [(x-.045, y-.125, z+s*.135), (x+.045, y-.125, z+s*.135), (x+.045, y-.01, z+s*.135), (x-.045, y-.01, z+s*.135)]
            p.face(q if s > 0 else q[::-1], 'glow', 'ffb765', a=0)


def tube(p, x, y, z, L=1.2, deg=0., lit=1.):
    with p.at(x, y, z, deg):
        if p.lod == 0:
            p.box(-L/2, L/2, -.05, .05, -.05, 0, 'metal', 'e9eaea', skip='tb')
            p.face([(-L/2, .04, -.052), (L/2, .04, -.052), (L/2, -.04, -.052), (-L/2, -.04, -.052)], 'glow', 'f4f8ff', a=60)
        p.light(0, 0, -.1, 'tube', 'eaf2ff', lit)


# ---- floor ----
RINGS = [(5.66, 5.86, RED), (7.32, 7.46, RED), (7.96, 8.14, RED), (9.82, 10.02, RED), (12.24, 12.38, RED), (12.88, 13.07, RED),
         (13.34, 13.46, RED), (16.42, 16.6, RED), (18.5, 18.72, RED), (18.92, 19.06, RED), (21.16, 21.28, RED), (23.2, 23.45, RED), (23.72, 23.83, RED),
         (4.74, 5.06, TAN), (9.05, 9.36, TAN), (10.66, 10.92, TAN), (11.35, 11.75, 'd9b184'), (13.86, 14.2, TAN), (15.05, 15.55, 'dcb58a'), (15.8, 16.1, TAN),
         (17.15, 17.45, 'd6a97a'), (19.55, 19.9, TAN), (20.3, 20.58, TAN), (22.6, 22.92, TAN), (24.3, 24.62, 'd6a97a')]
DRAIN_IN, DRAIN = (6.38, 6.98), (14.48, 14.95)


def floor_tint(base, wear):
    a, b = rgb(base), rgb(ALGAE)
    dark = rgb('6d5a45')
    def f(x, y):
        r = hypot(x, y)
        m = .6*noise(x, y, 2.3)+.4*noise(x+40, y, .8)
        g = max(0., m-.5)*wear*(1.5+.05*r)
        s = 1+.13*(noise(x, y+90, 1.1)-.5)
        t = lerp(a, b, min(.75, g))
        edge = max(0., noise(x+7, y-31, 5.)-.6)*.9
        return tuple(int(max(0, min(255, v*s))) for v in lerp(t, dark, edge))
    return f


@piece('plaza-floor', (0., 0., 0.))
def plaza_floor(p, lod):
    real(p)
    N, S = AX, AX+180
    edge = {'n': 26.4, 's': 26.4, 'seat': 24.72}
    spans = [('n', N-GAP, N+GAP), ('seat', N+GAP, N+GAP+SEAT), ('shop', N+GAP+SEAT, S-29), ('s', S-29, S+29),
             ('shop', S+29, S+29+SHOP), ('seat', S+29+SHOP, N-GAP+360)]
    cuts = {4.3, STEP0, 24.72, 26.4, *DRAIN_IN, *DRAIN}
    rings = RINGS if lod == 0 else [r for r in RINGS if r[2] == RED] if lod == 1 else []
    for a, b, _ in rings:
        cuts |= {a, b}
    cuts = sorted(cuts)
    fine = []
    for a, b in zip(cuts, cuts[1:]):
        n = ceil((b-a)/(.85 if lod == 0 else 3.))
        fine += [(a+(b-a)*k/n, a+(b-a)*(k+1)/n) for k in range(n)]
    for a, b in fine:
        mid = (a+b)/2
        if DRAIN[0] < mid < DRAIN[1] or DRAIN_IN[0] < mid < DRAIN_IN[1]:
            if lod:
                sector(p, a, b, 0, 360, FLOOR, 'concrete', '55595a' if mid > 10 else 'b3ab98', 5)
            continue
        col, wear = SAND, 1.7
        for r0, r1, c in rings:
            if r0 < mid < r1:
                col, wear = c, 1.1
        t = floor_tint(col, wear)
        da = 5. if mid < 8 else 3.4 if mid < 15 else 2.6
        if mid < STEP0:
            sector(p, a, b, 0, 360, FLOOR, 'plaza_stone', t, da)
        else:
            for k, a0, a1 in spans:
                if k in edge and mid < edge[k]:
                    sector(p, a, b, a0, a1, FLOOR, 'plaza_stone', t, da)
    p.walk(Polygon([P(17.9, 7.5*k) for k in range(48)]), FLOOR)
    for k, a0, a1 in spans:
        if k in edge:
            for a, b in arcs(p, a0, a1, 7.):
                p.walk([P(17.6, a), P(edge[k], a), P(edge[k], b), P(17.6, b)], FLOOR)

    # granite centre disc
    if lod == 2:
        sector(p, 0, 4.3, 0, 360, FLOOR+.004, 'granite', '9a8c94', 9)
    else:
        sector(p, 0, 4.3, 0, 360, FLOOR, 'granite_dark', '4c4a4c', 9)
        z, rnd = FLOOR+.006, Random(4)
        sector(p, 0, .34, 0, 360, z, 'marble', 'd9cfb4', 30)
        sector(p, .36, .5, 0, 360, z, 'granite', '9d968c', 20)
        for r0, r1, n, base, special, off, w in ((.52, 1.0, 12, '666d69', None, 0, 0), (1.0, 1.65, 8, '666e6a', '9a5047', 0, 24),
                                                 (1.65, 2.95, 8, '646c69', '434847', 22.5, 19), (2.95, 4.3, 8, '7a7079', '9a4c43', 0, 13.5)):
            if not special:
                for k in range(n):
                    tiles(p, r0, r1, 360/n*k, 360/n*(k+1), z, 'granite', mix(base, 'ffffff', rnd.random()*.14))
                continue
            for k in range(n):
                c = AX+off+360/n*k
                skip = r0 == 1.0 and k % 2
                tiles(p, r0, r1, c-w/2, c+w/2, z, 'granite', mix(base if skip else special, 'ffffff', rnd.random()*.1))
                g = 360/n-w
                m = max(1, round(radians(g)*r1/1.0))
                rows = 2 if r1-r0 > 1 else 1
                for j in range(m):
                    for i in range(rows):
                        ra, rb = r0+(r1-r0)*i/rows, r0+(r1-r0)*(i+1)/rows
                        tiles(p, ra, rb, c+w/2+g*j/m, c+w/2+g*(j+1)/m, z, 'granite', mix(base, 'c9b9c4', rnd.random()*.3))
                if lod == 0 and not skip:
                    with facing(p, (r0+r1)/2, c, z+.006):
                        s = .17 if r1 > 1.7 else .1
                        p.face([(-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0)], 'granite', 'c4c7c4')
                        p.face([(-s*.5, -s*.5, .004), (s*.5, -s*.5, .004), (s*.5, s*.5, .004), (-s*.5, s*.5, .004)], 'granite', '6b6f70')
                        p.face([(-s*.24, -s*.24, .007), (s*.24, -s*.24, .007), (s*.24, s*.24, .007), (-s*.24, s*.24, .007)], 'granite', 'c4c7c4')

    # perforated drain slabs, dark outside and pale beside the disc
    if lod == 0:
        rnd = Random(9)
        for (r0, r1), n, col, rows in ((DRAIN, 100, '565a5b', (.27, .73)), (DRAIN_IN, 48, 'bdb5a3', (.24, .5, .76))):
            sector(p, r0, r1, 0, 360, FLOOR-.012, 'concrete', '35332f', 5)
            for k in range(n):
                a, b = 360/n*k, 360/n*(k+1)
                tiles(p, r0, r1, a, b, FLOOR, 'concrete', mix(col, '7d7f78' if rnd.random() < .4 else '3f4243', rnd.random()*.35), .016)
                for i, f in enumerate(rows):
                    for j in range(4):
                        c = a+(b-a)*(j+.5+(.18 if i % 2 else -.18))/4
                        with facing(p, r0+(r1-r0)*f, c, FLOOR+.005):
                            s = .024
                            p.face([(-s, 0, 0), (0, -s, 0), (s, 0, 0), (0, s, 0)], 'paint', '17181a')
        for k in range(12):                                         # expansion joints
            a = AX+15+30*k
            for r0, r1 in ((4.34, 6.36), (7.0, 14.46), (14.97, 17.72)):
                with p.at(0, 0, FLOOR+.004, a):
                    p.face([(r0, -.008, 0), (r1, -.008, 0), (r1, .008, 0), (r0, .008, 0)], 'paint', '6e5c45')

    # colonnade strips: three maroon steps down to wavy red pavers, a kerb and a grassed drain
    for c, h in ((N, GAP), (S, 29.)):
        a0, a1 = c-h, c+h
        for k, (r, z) in enumerate(((26.4, FLOOR), (26.78, FLOOR-.16), (27.16, FLOOR-.32))):
            sweep(p, [(r, z-.16, NOSE), (r, z, '6b4240')], a0, a1, 'granite', NOSE, caps=False)
            if k:
                sector(p, r-.38, r, a0, a1, z, 'granite', '7a5450')
        e = 3.6 if c == N else .9                                   # the strip runs on under the end columns
        pav = lambda x, y: mix('8a3a3c', '55302d', noise(x, y, 1.6)*.5)
        sector(p, 27.16, 28.3, a0, a1, FLOOR-.48, 'paver_red', pav)
        for f0, f1 in ((28.3, 29.8),):
            sector(p, f0, f1, a0-e, a1+e, FLOOR-.48, 'paver_red', pav)
        sweep(p, [(29.8, .125), (30.02, .125), (30.04, .1), (30.04, -.3)][::-1], a0-e, a1+e, 'concrete', '9b978b')
        if lod == 0:
            sector(p, 30.04, 30.75, a0-e, a1+e, .012, 'grass', 'ffffff')
            for k in range(-2, 3):                                  # grated crossings
                a = c+11.6*k
                sector(p, 30.04, 30.75, a-3.2, a+3.2, .03, 'concrete', '77756d')
                for j in range(16):
                    b = a-3+j*.4
                    sector(p, 30.12, 30.67, b, b+.2, .036, 'paint', '1f2021')
        for a, b in arcs(p, a0, a1, 7.):
            p.walk([P(26.3, a), P(27.3, a), P(27.3, b), P(26.3, b)], [FLOOR, FLOOR-.48, FLOOR-.48, FLOOR])
        for a, b in arcs(p, a0-e, a1+e, 7.):
            p.walk([P(27.2, a), P(30.0, a), P(30.0, b), P(27.2, b)], FLOOR-.48)

    # planted strip, painted kerb and cone lamps outside the buildings
    for k, a0, a1 in spans:
        if k not in ('shop', 'seat'):
            continue
        a0, a1 = (a0+.9*(k == 'shop'), a1-.9*(k == 'shop')) if k == 'shop' else (a0, a1)
        lo, hi = (a0, a1) if k == 'shop' else (a0+(3.6 if a0 == N+GAP else 0), a1-(3.6 if a0 != N+GAP else 0))
        sector(p, 27.2, 30.0, lo, hi, .14, 'laterite', lambda x, y: mix('ffffff', '9aa07a', noise(x, y, 1.4)), 4.)
        for a, b in arcs(p, lo, hi, 7.):
            p.walk([P(27.9, a), P(30.18, a), P(30.18, b), P(27.9, b)], .14)
        n = round(radians(hi-lo)*30/.95)
        for j in range(n if lod < 2 else 0):
            a, b = lo+(hi-lo)*j/n, lo+(hi-lo)*(j+1)/n
            t = mix('2f7d46' if j % 2 else 'e9e7de', '5d5a50', .1+.35*noise(j*3.1, a, 1.))
            q0, q1, r0, r1 = P(30.0, a), P(30.0, b), P(30.18, a), P(30.18, b)
            p.face([(*r0, -.2), (*r1, -.2), (*r1, .19), (*r0, .19)], 'paint', t)
            p.face([(*q0, .19), (*r0, .19), (*r1, .19), (*q1, .19)], 'paint', t)
            if lod == 0:
                p.face([(*q1, .1), (*q0, .1), (*q0, .19), (*q1, .19)], 'paint', t)
        if lod < 2:
            rnd = Random(int(a0))
            for j in range(24 if k == 'shop' else 11):              # straggly shrubs against the wall
                x, y = P(29.0+rnd.random()*.5, lo+1.5+(hi-lo-3)*(j+rnd.random()*.7)/(24 if k == 'shop' else 11))
                h = .3+.32*rnd.random()
                shrub(p, x, y, .1, h, j*3+int(a0), '56773a', 26)
                if rnd.random() < .6:
                    shrub(p, x+rnd.uniform(-.2, .2), y+rnd.uniform(-.2, .2), .1+h*1.5, h*.6, j*3+1+int(a0), '6a8a42', 18)
            m = 6 if k == 'shop' else 3
            for j in range(m):
                x, y = P(29.5, lo+(hi-lo)*(j+.5)/m)
                post_lamp(p, x, y, .14)


# ---- colonnades ----
def column(p):
    """Fluted Ionic column in a frame on the pavers, scrolls towards local -y and +y."""
    lod = p.lod
    if lod == 2:
        p.cyl(0, 0, 0, 6.8, .44, 'plaster', W, 6)
        return
    base = [(.62, -.1), (.63, .06), (.62, .18), (.56, .25), (.5, .29), (.5, .37), (.545, .41), (.56, .48), (.54, .56), (.47, .6), (.45, .68)]
    p.lathe(base if lod == 0 else [(.62, -.1), (.62, .2), (.5, .3), (.54, .5), (.44, .66)], 'plaster', W, 26, 0, 0)
    p.lathe([(.66, -.1), (.66, .02), (.6, .03)], 'granite_dark', '4a4744', 20)
    zs = [(.68, .435), (3.2, .43), (5.78, .37)]
    n = 20
    for (z0, r0), (z1, r1) in zip(zs, zs[1:]):
        if lod:
            p.lathe([(r0, z0), (r1, z1)], 'plaster', W, 16)
            continue
        for k in range(n):
            a = 2*pi*k/n
            s = [(a, 1.), (a+.075, 1.), (a+.135, .915), (a+.255, .915), (a+2*pi/n, 1.)]
            for (b, f), (c, g) in zip(s, s[1:]):
                dark = 'd3d1c9' if f < 1 or g < 1 else W
                q = [(r0*f*cos(b), r0*f*sin(b), z0), (r0*g*cos(c), r0*g*sin(c), z0), (r1*g*cos(c), r1*g*sin(c), z1), (r1*f*cos(b), r1*f*sin(b), z1)]
                blend(p, q, 'plaster', [mix(dark, '8f8d80', .18*(z0 < 1)), mix(dark, '8f8d80', .18*(z0 < 1)), dark, dark])
    p.lathe([(.37, 5.78), (.43, 5.82), (.43, 5.88), (.375, 5.92), (.375, 6.16), (.52, 6.36), (.52, 6.44), (.44, 6.48)], 'plaster', W, 22)
    p.box(-.52, .52, -.52, .52, 6.48, 6.6, 'plaster', W, skip='')
    p.box(-.46, .46, -.46, .46, 6.6, 6.8, 'plaster', 'e2e0d8', skip='tb')
    for q in range(4):                                              # four corner scrolls, two coins each
        for s in (-1, 1):
            with p.at(0, 0, 0, 90*q):
                disc(p, s*.55, -.36, 6.26, -90+s*20, .28, .13, 'plaster', W, 'bdbab0')
        if lod == 0:
            with p.at(0, 0, 0, 90*q):                               # sagging cushion between the scrolls
                p.box(-.4, .4, -.46, -.3, 6.32, 6.48, 'plaster', W, skip='nt')


def colonnade(p, c, half):
    lod = p.lod
    for k in range(6):
        with facing(p, 28.72, c+11.6*(k-2.5), .12):
            column(p)
            p.block(Polygon([(.55*cos(pi*j/4), .55*sin(pi*j/4)) for j in range(8)]), -.1, 6.9)
    a0, a1 = c-29-1.35, c+29+1.35
    z = 6.92
    top = '6e6c64'
    if lod == 2:
        prof = [(28.2, z), (29.24, z), (29.4, z+1.2), (28.04, z+1.2), (28.2, z)]
    else:
        out = [(29.12, z), (29.12, z+.3), (29.2, z+.33), (29.2, z+.62), (29.29, z+.66), (29.29, z+.92), (29.42, z+.98), (29.42, z+1.1), (29.42, z+1.1, INK), (29.44, z+1.19, INK)]
        prof = [(28.32, z), *out, *[(57.44-r, h, *t) for r, h, *t in out[::-1]], (28.32, z)]
    sweep(p, prof, a0, a1, 'plaster_old', W, 2.4)
    sector(p, 28.06, 29.38, a0+.1, a1-.1, z+1.19, 'plaster_old', lambda x, y: mix(INK, top, noise(x, y, .9)), 2.4)
    if lod == 0:                                                    # thin stains below the black coping, both sides
        rnd = Random(int(c))
        for _ in range(90):
            a, w, h = a0+rnd.random()*(a1-a0), .05+rnd.random()*.14, .1+rnd.random()*.4
            for r, look in ((29.425, away), (28.015, facing)):
                if rnd.random() < .7:
                    with look(p, r, a, z+1.18):
                        streak(p, 0, w, -.08, min(h, .2), W, '9c998e')
                    with look(p, r+(-.13 if r > 28.7 else .13), a+.7, z+.92):
                        streak(p, 0, w*.8, 0, min(h, .25), W, 'a9a69a')
        for k in range(5):
            with facing(p, 28.4, c+11.6*(k-2), z):
                p.box(-.07, .07, -.1, .1, -.24, -.04, 'metal', '3d3f41')
                p.box(-.015, .015, -.015, .015, -.04, 0, 'metal', '3d3f41')
                p.face([(-.055, .09, -.245), (.055, .09, -.245), (.055, -.09, -.245), (-.055, -.09, -.245)], 'glow', 'ffd9a0', a=0)
                p.light(0, 0, -.35, 'wall', 'ffd3a0', .8)


def barriers(p):
    """Road dressing of the 2026 photo: tube barrier with a turn board, yellow folding barricade at the west end."""
    if p.lod == 2:
        return
    with away(p, 29.45, AX+2.5, .12):
        for a, b in (((-.75, 0, .08), (-.75, 0, 1.15)), ((.75, 0, .08), (.75, 0, 1.15)), ((-.75, 0, 1.15), (.75, 0, 1.15)), ((-.75, 0, .3), (.75, 0, .3)),
                     ((-.75, -.28, .03), (-.75, .28, .03)), ((.75, -.28, .03), (.75, .28, .03))):
            p.tube([a, b], .025, 'metal', IRON, 5)
        p.box(-.62, .62, -.03, .03, .36, 1.08, 'paint', 'f2f1ec')
        p.sign('NO', 0, -.035, .93, .5, .16, 'painted', 'b3242a', 'f2f1ec'); p.sign('RIGHT TURN', 0, -.035, .68, 1.1, .15, 'painted', 'b3242a', 'f2f1ec')
        p.box(-.6, .6, -.034, -.03, .4, .52, 'paint', 'b3242a', skip='n')
        p.block([(-.8, -.1), (.8, -.1), (.8, .1), (-.8, .1)], 0, 1.15)
    with away(p, 29.5, AX+30.1, .12):
        for x in (-.8, .8):
            p.tube([(x, -.16, 0), (x, 0, 1.05)], .022, 'metal', 'd9a81c', 5); p.tube([(x, .16, 0), (x, 0, 1.05)], .022, 'metal', 'd9a81c', 5)
        for z, y in ((1.05, 0), (.62, -.065), (.14, -.14)):
            p.tube([(-.8, y, z), (.8, y, z)], .022, 'metal', 'd9a81c', 5)
        for k in range(8 if p.lod == 0 else 0):
            x = -.8+.2*k
            for u, v in ((x, x+.2), (x+.2, x)):
                p.tube([(u, -.14, .14), (v, -.065, .62)], .012, 'metal', 'd9a81c', 4)
        p.block([(-.85, -.18), (.85, -.18), (.85, .18), (-.85, .18)], 0, 1.05)


@piece('plaza-colonnade-north', (*P(28.7, AX), 0.))
def colonnade_north(p, lod):
    real(p)
    with p.at(-p.origin[0], -p.origin[1]):
        colonnade(p, AX, GAP)
        for s in (-1, 1):
            x, y = P(25.9, AX+s*24.6)
            pot(p, x, y, FLOOR, 31+s, .3)
        barriers(p)


@piece('plaza-colonnade-south', (*P(28.7, AX+180), 0.))
def colonnade_south(p, lod):
    real(p)
    with p.at(-p.origin[0], -p.origin[1]):
        colonnade(p, AX+180, 29.)
        for s in (-1, 1):
            for j in range(2):
                x, y = P(25.9-.0*j, AX+180+s*(26.6-2.4*j))
                pot(p, x, y, FLOOR, 41+s+7*j, .3)


# ---- seating walls ----
TIER = [24.72, 25.4, 26.08, 26.76, 27.42]
RISE = .35


def seating(p, a0, a1, name):
    """Four granite tiers, a brick wall with four arches and a clear pergola. a0 < a1."""
    lod = p.lod
    gate = 1 if abs(a0-(AX+GAP)) < 1 else 0          # which end meets the Gate 2 colonnade
    wr, wo, top = TIER[4], 27.92, 4.9
    zt = FLOOR+4*RISE
    for k in range(4):
        z = FLOOR+k*RISE
        t = lambda x, y: mix('756b63', '4d4a44', noise(x, y, 1.2)*.8)
        sweep(p, [(TIER[k]-.03, z+RISE, '8d837a'), (TIER[k]-.03, z+RISE-.05, '6b625b'), (TIER[k], z+RISE-.06, '57504b'), (TIER[k], z, '3d3835')], a0, a1, 'granite', '57504b', 2.4, caps=False)
        sector(p, TIER[k]-.03, TIER[k+1], a0, a1, z+RISE, 'granite', t if lod == 0 else '6a625b', 2.4)
        for a, b in arcs(p, a0, a1, 7.):
            p.walk([P(TIER[k], a), P(TIER[k+1], a), P(TIER[k+1], b), P(TIER[k], b)], z+RISE)
        if k < 3 and lod == 0:
            n = 16
            for j in range(n):
                a = a0+3.+(a1-a0-6.)*(j+.5)/n
                with facing(p, TIER[k]+.24, a, z+RISE):
                    p.spot(f'{name}-{k+1}{j+1:02d}', 'seat', 0, 0, 0)

    # wall: four arches between brick piers
    n, m = 4, 1.9
    span = (a1-a0-2*m)/n
    for j in range(n):
        th = a1-m-span*(j+.5)
        h = radians(span/2)
        if lod == 2:
            continue
        for face_r, look, brick in ((wr, facing, True), (wo, away, False)):
            half = face_r*tan(h) if brick else face_r*sin(h)
            y0 = 0
            with look(p, face_r if brick else face_r*cos(h), th):
                arch_front(p, half, 1.45, zt if brick else -.3, zt if brick else .35, 1.45+zt-.62, 1.35, top, 'brick', BRICK,
                           trim=(.28, .07, W))
        with facing(p, wr, th):                                     # reveal, sill rail
            d = wo-wr-.02
            pts = arch_pts(1.45, 1.45+zt-.62, 1.35, 12 if lod == 0 else 5)
            rim = [(1.45, zt)]+pts+[(-1.45, zt)]
            for (x0, z0), (x1, z1) in zip(rim, rim[1:]):
                p.face([(x1, 0, z1), (x1, d, z1), (x0, d, z0), (x0, 0, z0)], 'plaster_old', CREAM)
            p.face([(-1.45, -.0, zt), (1.45, 0, zt), (1.45, d, zt), (-1.45, d, zt)], 'granite', '7a6259')
            for x0, z0, x1, z1 in ((1.45, .35, 1.45, zt), (-1.45, zt, -1.45, .35), (-1.45, .35, 1.45, .35)):      # tall blind foot on the road side
                p.face([(x1, d-.2, z1), (x1, d, z1), (x0, d, z0), (x0, d-.2, z0)], 'plaster_old', CREAM)
            p.face([(1.45, d-.2, .35), (-1.45, d-.2, .35), (-1.45, d-.2, zt), (1.45, d-.2, zt)], 'plaster_old', CREAM)
            for q in (.3, .62, .94):
                p.tube([(-1.45, d*.7, zt+q), (1.45, d*.7, zt+q)], .025, 'metal', '3a3432', 5)
        for s in (-1, 1):
            with facing(p, wr, th+s*span/2):
                if s < 0 or j == 0:
                    updown(p, 0, 0, 3.75)
                    p.light(0, -.25, 3.75, 'wall', 'ffb066', 1.)
    for a, b in ((a0, a0+m), (a1-m, a1)):
        if lod < 2:
            inner(p, wr, a, b, zt, top, 'brick', BRICK)
            outer(p, wo, a, b, -.3, top, 'brick', BRICK)
    if lod == 2:
        inner(p, wr, a0, a1, zt, top, 'brick', BRICK)
        outer(p, wo, a0, a1, -.3, top, 'brick', BRICK)
    sweep(p, [(wo, top-.12), (wo+.1, top-.06), (wo+.1, top+.06), (wo+.18, top+.1), (wo+.18, top+.18, '8d8a80'), (wo+.16, top+.24, INK), (wr-.16, top+.24, INK), (wr-.16, top, W), (wr, top-.02)], a0, a1, 'plaster_old', W)
    if lod == 0:                                                    # small wall lamps on the road side
        for j in range(1, n):
            with away(p, wo, a1-m-span*j):
                updown(p, 0, 0, 3.75)
    for a, b in arcs(p, a0, a1, 7.):
        p.block([P(wr+.02, a), P(wo, a), P(wo, b), P(wr+.02, b)], -.5, zt+1.05)
        p.block([P(wr+.02, a), P(wo, a), P(wo, b), P(wr+.02, b)], 4.3, top+.2)
    for j in range(n+1):
        th = a1-m-span*j
        w = degrees(.5*(span*radians(1)*27.6-2.9)/27.6)
        lo, hi = th-w-(m if j == n else 0), th+w+(m if j == 0 else 0)
        p.block([P(wr+.02, max(a0, lo)), P(wo, max(a0, lo)), P(wo, min(a1, hi)), P(wr+.02, min(a1, hi))], zt, top)

    # ends: brick pier and stepped granite cheek at the gate, plain cheek against the shop building
    ga, cw = (a0, True) if gate else (a1, False)
    for k in range(4):
        r0, r1, z = TIER[k], TIER[k+1], FLOOR+(k+1)*RISE
        q = [P(r0, ga, -.2), P(r1, ga, -.2), P(r1, ga, z), P(r0, ga, z)]
        p.face(q if cw else q[::-1], 'granite', '7d695e')
    q = [P(wr, ga, -.2), P(wo, ga, -.2), P(wo, ga, top), P(wr, ga, top)]
    p.face(q if cw else q[::-1], 'brick', BRICK)
    s = -1 if gate else 1
    b0, b1 = sorted((ga, ga+s*-1.7))
    if lod < 2:                                                     # brick end pier standing on the top tiers
        r0 = 26.5
        inner(p, r0, b0, b1, FLOOR+2*RISE, top-.05, 'brick', BRICK)
        for a, flip in ((b0, 0), (b1, 1)):
            q = [P(r0, a, .5), P(wr, a, .5), P(wr, a, top-.05), P(r0, a, top-.05)]
            p.face(q[::-1] if flip else q, 'brick', BRICK)
        sweep(p, [(wr, top-.05), (wr, top+.16), (r0-.1, top+.16), (r0-.1, top-.05), (wr, top-.05)], b0-.15, b1+.15, 'plaster_old', W)
        p.block([P(r0, b0), P(wo, b0), P(wo, b1), P(r0, b1)], 0, top)
        # stepped cheek wall projecting in front of the tiers
        c0, c1 = sorted((ga, ga+s*-.75))
        for r0, r1, z in ((24.1, 24.9, 1.05), (24.9, 25.7, 1.75), (25.7, 26.5, 2.4)):
            sweep(p, [(r1, -.1), (r1, z), (r0, z), (r0, -.1)], c0, c1, 'granite', '8d7568', caps=True)
            p.block([P(r0, c0), P(r1, c0), P(r1, c1), P(r0, c1)], 0, z)

    # pergola: five round posts, curved front beam, radial rafters and a thin corrugated sheet roof
    zf, zb, rf, lip = 4.05, 4.62, 22.75, 21.9
    slope = (zb-zf)/(wr-rf)
    zz = lambda r: zf+.17+(r-rf)*slope
    for j in range(5):
        with facing(p, rf, a0+3.+(a1-a0-6.)*j/4, FLOOR):
            p.cyl(0, 0, 0, zf-FLOOR-.12, .085, 'metal', PERG, (12, 6, 4)[lod], caps=False)
            if lod == 0:
                p.cyl(0, 0, 0, .03, .17, 'metal', PERG, 12)
                p.box(-.11, .11, -.11, .11, zf-FLOOR-.22, zf-FLOOR-.12, 'metal', PERG)
            p.block([(-.1, -.1), (.1, -.1), (.1, .1), (-.1, .1)], 0, 3.4)
    sweep(p, [(rf-.07, zf-.16), (rf+.07, zf-.16), (rf+.07, zf+.03), (rf-.07, zf+.03), (rf-.07, zf-.16)], a0+1, a1-1, 'metal', PERG, caps=lod == 0)
    nb = 20 if lod == 0 else 10
    for j in range(nb+1 if lod < 2 else 0):
        with p.at(0, 0, 0, a0+1+(a1-a0-2)*j/nb):                    # local x is radial here
            r0, r1, w, d = lip+.15, wr, .04, .16
            A = [(r0, -w, zz(r0)-.09), (r1, -w, zz(r1)-d), (r1, -w, zz(r1)), (r0, -w, zz(r0))]
            p.face(A, 'metal', PERG); p.face([(x, w, z) for x, y, z in A[::-1]], 'metal', PERG)
            p.face([(r0, w, zz(r0)-.09), (r1, w, zz(r1)-d), (r1, -w, zz(r1)-d), (r0, -w, zz(r0)-.09)], 'metal', PERG)
            p.face([(r0, -w, zz(r0)-.09), (r0, -w, zz(r0)), (r0, w, zz(r0)), (r0, w, zz(r0)-.09)], 'metal', PERG)
    for r in (22.3, 24.0, 25.7) if lod == 0 else ():
        sweep(p, [(r-.03, zz(r)), (r+.03, zz(r)), (r+.03, zz(r)+.04), (r-.03, zz(r)+.04), (r-.03, zz(r))], a0+1, a1-1, 'metal', PERG, 4.2)
    n = round((a1-a0-1)/(.36 if lod == 0 else 3.5))                 # the sheet waves up and down along the curve
    for j in range(n):
        a, b = a0+.5+(a1-a0-1)*j/n, a0+.5+(a1-a0-1)*(j+1)/n
        h, k = (.05+.035*(j % 2), .05+.035*((j+1) % 2)) if lod == 0 else (.06, .06)
        q = [P(lip, a, zz(lip)+h), P(wr, a, zz(wr)+h), P(wr, b, zz(wr)+k), P(lip, b, zz(lip)+k)]
        p.face(q, 'sheet_metal', SHEET); p.face(q[::-1], 'sheet_metal', SHEET)
    if lod == 0:
        for a, tint in ((a0+1.6, '2b5fa3' if gate else '2f6b3c'), (a1-1.6, '2f6b3c' if gate else '2b5fa3'), (a0+22, '2f6b3c')):
            with facing(p, 24.2, a, FLOOR):
                wheelie(p, 0, 0, 0, tint)


@piece('plaza-seats-east', (*P(25., AX-GAP-SEAT/2), 0.))
def seats_east(p, lod):
    real(p)
    with p.at(-p.origin[0], -p.origin[1]):
        seating(p, AX-GAP-SEAT, AX-GAP, 'plaza-seats-east')


@piece('plaza-seats-west', (*P(25., AX+GAP+SEAT/2), 0.))
def seats_west(p, lod):
    real(p)
    with p.at(-p.origin[0], -p.origin[1]):
        seating(p, AX+GAP, AX+GAP+SEAT, 'plaza-seats-west')


# ---- shop buildings ----
def arch_pts(half, spring, rise, n):
    return [(half*cos(pi*k/n), spring+rise*sin(pi*k/n)) for k in range(n+1)]


def arch_front(p, half, o, z0, sill, spring, rise, z1, mat, tint, trim=None):
    """Wall face in the local xz plane looking to -y, |x| < half, with a round or oval arch of half width o."""
    n = 16 if p.lod == 0 else 6
    pts = arch_pts(o, spring, rise, n)
    if sill > z0:
        p.face([(-half, 0, z0), (half, 0, z0), (half, 0, sill), (-half, 0, sill)], mat, tint)
    for x0, x1 in ((-half, -o), (o, half)):
        p.face([(x0, 0, sill), (x1, 0, sill), (x1, 0, z1), (x0, 0, z1)], mat, tint)
    for (x0, a), (x1, b) in zip(pts, pts[1:]):
        p.face([(x1, 0, b), (x0, 0, a), (x0, 0, z1), (x1, 0, z1)], mat, tint)
    if trim:
        w, d, c = trim
        big = arch_pts(o+w, spring, rise+w, n)
        for (i0, i1), (o0, o1) in zip(zip(pts, pts[1:]), zip(big, big[1:])):
            p.face([(o0[0], -d, o0[1]), (o1[0], -d, o1[1]), (i1[0], -d, i1[1]), (i0[0], -d, i0[1])], 'plaster', c)
            if p.lod == 0:
                p.face([(o0[0], 0, o0[1]), (o1[0], 0, o1[1]), (o1[0], -d, o1[1]), (o0[0], -d, o0[1])], 'plaster', c)
                p.face([(i0[0], -d, i0[1]), (i1[0], -d, i1[1]), (i1[0], 0, i1[1]), (i0[0], 0, i0[1])], 'plaster', c)


def pilaster(p, z0, z1, ped):
    """White moulded pilaster standing in front of a pier, frame on the pier face."""
    if p.lod:
        p.box(-.2, .2, -.2, 0, z0, z1, 'plaster', W, skip='ntb')
        p.box(-.27, .27, -.27, 0, z0, ped, 'plaster', W, skip='nb')
        return
    p.box(-.3, .3, -.3, 0, z0, z0+.16, 'plaster', W, skip='nb')
    p.box(-.25, .25, -.25, 0, z0+.16, ped-.1, 'plaster', W, skip='ntb')
    p.box(-.31, .31, -.31, 0, ped-.1, ped, 'plaster', W, skip='n')
    zt = z1-.34
    p.box(-.21, .21, -.17, 0, ped, zt, 'plaster', W, skip='ntb')
    for x in (-.15, -.05, .05, .15):
        p.box(x-.032, x+.032, -.2, -.17, ped+.06, zt-.06, 'plaster', W, skip='n')
    p.box(-.27, .27, -.24, 0, zt, zt+.07, 'plaster', W, skip='n')
    p.box(-.22, .22, -.2, 0, zt+.07, zt+.24, 'plaster', W, skip='ntb')
    for s in (-1, 1):
        disc(p, s*.23, -.13, zt+.16, -90, .085, .12, 'plaster', W, seg=10)
    p.box(-.32, .32, -.3, 0, zt+.24, z1, 'plaster', W, skip='nt')


def oval(p, x, y, z, seed):
    """Blank faded oval sign on a wrought-iron scroll bracket, edge-on to the arcade."""
    if p.lod == 2:
        return
    c = mix('dfe3d6', 'd6d2b4', Random(seed).random()*.6)
    with p.at(x, y, z):
        n = 20 if p.lod == 0 else 8
        pts = [(-.95+.66*cos(2*pi*k/n), .36*sin(2*pi*k/n)-.2) for k in range(n)]       # hangs out towards the plaza
        for s in (-1, 1):
            q = [(s*.025, a, b) for a, b in pts]
            p.face(q if s > 0 else q[::-1], 'paint', c)
            if p.lod == 0:
                for t in (.35, -.3):                                # rust runs below the hooks
                    r = [(s*.028, -.95+t-.02, .12), (s*.028, -.95+t+.02, .12), (s*.028, -.95+t+.01, -.42), (s*.028, -.95+t-.01, -.42)]
                    r = [(a, b, max(d, -.2-.36*(1-t*t/.4356)**.5+.02)) for a, b, d in r]
                    blend(p, r if s < 0 else r[::-1], 'paint', [mix(c, '9a6a2a', .7)]*2+[c]*2 if s < 0 else [c]*2+[mix(c, '9a6a2a', .7)]*2)
        if p.lod == 0:
            for (a, b), (d, e) in zip(pts, pts[1:]+pts[:1]):
                p.face([(-.025, a, b), (.025, a, b), (.025, d, e), (-.025, d, e)], 'paint', '9aa67c')
            p.tube([(0, 0, .42), (0, -1.55, .30)], .016, 'metal', IRON, 5)
            p.tube([(0, 0, .75), (0, 0, .1)], .016, 'metal', IRON, 4)
            for t in (-.6, -1.3):
                p.tube([(0, t, .37 if t > -1 else .32), (0, t, .1)], .01, 'metal', IRON, 4)
            for cy, cz, r in ((-.35, .56, .13), (-1.0, .5, .1), (-1.55, .42, .12)):
                sp = [(0, cy+r*(1-.055*k)*cos(k*.62), cz+r*(1-.055*k)*sin(k*.62)) for k in range(14)]
                p.tube(sp, .011, 'metal', IRON, 4)


GOODS = ['c8442f', 'e0a526', '2f7f58', '2f64a0', 'e8e2d2', 'd8629a', '7a4a9a', 'e07a2c', '4fa3b8', 'b8c63c']


def shelf(p, x0, x1, y, z0, rows, rnd, depth=.3, pitch=.42, back='d9d6cc', tall=False):
    """Stocked shelf unit against a wall at local y, facing -y."""
    p.box(x0, x1, y-depth, y, z0, z0+rows*pitch+.06, 'paint', back, skip='nbews')
    p.face([(x0, y, z0), (x1, y, z0), (x1, y, z0+rows*pitch), (x0, y, z0+rows*pitch)], 'paint', back)
    for r in range(rows):
        z = z0+r*pitch
        p.box(x0, x1, y-depth, y, z, z+.03, 'paint', 'a8a79f', skip='nbew')
        x = x0+.03
        while x < x1-.12:
            w = .12+rnd.random()*(.3 if not tall else .14)
            w = min(w, x1-.02-x)
            h = pitch*(.45+.45*rnd.random())
            if rnd.random() < .93:
                p.box(x, x+w*.92, y-depth+.03+rnd.random()*.05, y, z+.03, z+.03+h, 'paint', mix(rnd.choice(GOODS), 'ffffff', rnd.random()*.35), skip='nb')
            x += w


def stool(p, x, y, z, tint='e0b81e'):
    p.box(x-.17, x+.17, y-.17, y+.17, z+.4, z+.44, 'paint', tint, skip='b')
    for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        p.tube([(x+a*.19, y+b*.19, z), (x+a*.13, y+b*.13, z+.4)], .018, 'paint', tint, 4)


def poster(p, x, y, z, w, h, seed):
    """Flat printed sheet with a few abstract blocks, no readable text."""
    rnd = Random(seed)
    c = [rnd.choice(GOODS) for _ in range(3)]
    p.face([(x-w/2, y, z), (x+w/2, y, z), (x+w/2, y, z+h), (x-w/2, y, z+h)], 'paint', mix(c[0], 'ffffff', .35))
    for k in range(3):
        a, b = x-w*.38+rnd.random()*w*.2, z+h*(.12+.28*k)
        p.face([(a, y-.003, b), (a+w*(.3+.3*rnd.random()), y-.003, b), (a+w*(.3+.3*rnd.random()), y-.003, b+h*.14), (a, y-.003, b+h*.14)], 'paint', c[k] if k else 'f4f1e6')


def shutter(p, x0, x1, y, z0, z1, tint='b9a58e'):
    k, z = 0, z0
    while z < z1-.01 and p.lod == 0:
        h = min(.1, z1-z)
        p.face([(x0, y, z), (x1, y, z), (x1, y+.03, z+h*.5), (x0, y+.03, z+h*.5)], 'metal', tint)
        p.face([(x0, y+.03, z+h*.5), (x1, y+.03, z+h*.5), (x1, y, z+h), (x0, y, z+h)], 'metal', mix(tint, '5a4632', .25))
        z += h
    if p.lod:
        p.face([(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], 'sheet_metal', tint)
    p.box(x0, x1, y-.03, y+.04, z0, z0+.07, 'metal', '6f6a62', skip='nb')


def shop_front(p, kind, half, z, H, seed, sign='', colours=('ffffff', '20394a'), name='', canteen=None):
    """One unit in the shop wall. Frame: x along the wall, y = 0 the wall face, +y into the shop, z at the floor."""
    lod, rnd = p.lod, Random(seed)
    if lod == 2:
        return
    o, head = min(half-.42, 1.45 if half < 2.4 else 1.95), 2.62
    with p.at(0, 0, z):
        for x0, x1 in ((-half, -o), (o, half)):
            p.face([(x0, 0, 0), (x1, 0, 0), (x1, 0, H), (x0, 0, H)], 'plaster', CREAM)
        p.face([(-o, 0, head), (o, 0, head), (o, 0, H), (-o, 0, H)], 'plaster', CREAM)
        if lod == 0:                                                # half columns and a blind arch, as inside the real gallery
            for s in (-1, 1):
                x = s*(o+.17)
                p.box(x-.15, x+.15, -.13, 0, 0, .25, 'plaster', W, skip='nb')
                p.lathe([(.12, .25), (.11, 2.35)], 'plaster', W, 12, x, 0, 180, 360)
                p.box(x-.17, x+.17, -.17, 0, 2.35, 2.5, 'plaster', W, skip='n')
            rise = min(.86, H-head-.12)
            for d, w in ((-.1, .2),):
                a, b = arch_pts(o+.02, head-.12, rise-w, 12), arch_pts(o+.3, head-.12, rise, 12)
                for i in range(12):
                    p.face([(b[i][0], d, b[i][1]), (b[i+1][0], d, b[i+1][1]), (a[i+1][0], d, a[i+1][1]), (a[i][0], d, a[i][1])], 'plaster', W)
                    p.face([(b[i][0], 0, b[i][1]), (b[i+1][0], 0, b[i+1][1]), (b[i+1][0], d, b[i+1][1]), (b[i][0], d, b[i][1])], 'plaster', W)
                    p.face([(a[i][0], d, a[i][1]), (a[i+1][0], d, a[i+1][1]), (a[i+1][0], 0, a[i+1][1]), (a[i][0], 0, a[i][1])], 'plaster', W)
        if sign:
            p.sign(sign, 0, -.19 if lod == 0 else -.05, head-.02, 2*o-.1, .5, 'board', *colours)
            if lod == 0:
                p.box(-o+.04, o-.04, -.17, 0, head-.28, head+.24, 'paint', colours[1], skip='n')
        if kind == 'shutter':
            shutter(p, -o, o, .1, 0, head)
            if lod == 0:
                for s in (-1, 1):
                    q = [(s*o, 0, 0), (s*o, .1, 0), (s*o, .1, head), (s*o, 0, head)]
                    p.face(q[::-1] if s < 0 else q, 'plaster', CREAM)
                if rnd.random() < .6:
                    poster(p, rnd.uniform(-.6, .6), .06, 1.2, .5, .7, seed)
            return
        if kind == 'door':
            p.box(-o, o, .12, .16, 0, head, 'glass', '7e8f94', skip='newtb')
            if lod == 0:
                for x in (-o+.03, -.03, .03, o-.03):
                    p.box(x-.035, x+.035, .05, .12, 0, head, 'metal', 'd6d3ca', skip='ntb')
                for q in (.04, 1.0, 2.1, head-.05):
                    p.box(-o, o, .06, .12, q-.035, q+.035, 'metal', 'd6d3ca', skip='new')
                poster(p, -.7, .11, 1.25, .45, .6, seed); poster(p, .75, .11, 1.3, .4, .55, seed+1)
            return
        # open unit: a lit niche with stock behind a counter
        D = 2.5
        back = {'juice': 'f0e6cf', 'chai': 'e9d9b4', 'print': 'dfe3e4', 'salon': 'e6dfe6'}.get(kind, 'e4e0d2')
        p.face([(-o, D, 0), (o, D, 0), (o, D, head+.2), (-o, D, head+.2)], 'paint', back)
        p.face([(-o, 0, 0), (-o, D, 0), (-o, D, head+.2), (-o, 0, head+.2)], 'paint', back)
        p.face([(o, D, 0), (o, 0, 0), (o, 0, head+.2), (o, D, head+.2)], 'paint', back)
        p.face([(-o, 0, .01), (o, 0, .01), (o, D, .01), (-o, D, .01)], 'floor_tile', 'b9b1a0')
        p.face([(-o, D, head+.2), (o, D, head+.2), (o, 0, head+.2), (-o, 0, head+.2)], 'plaster', W)
        if lod:
            p.face([(-o, D*.8, .9), (o, D*.8, .9), (o, D*.8, 2.1), (-o, D*.8, 2.1)], 'paint', mix(rnd.choice(GOODS), 'b0a896', .5))
            return
        shutter(p, -o, o, .1, head-.16, head)
        tube(p, 0, 1.2, head+.18, 1.2, 0, .35)
        if kind in ('store', 'mart', 'fruit', 'merch', 'stationery', 'bakery'):
            shelf(p, -o+.05, o-.05, D-.02, .1, 6, rnd)
            for s in (-1, 1):
                with p.at(s*o, 1.45, 0, 90*s):                      # side shelves face into the shop
                    shelf(p, -1.0, 1.0, -.02 if s < 0 else -.02, .1, 6, rnd, .26)
        cw = o-.85 if kind != 'chai' else o-.75
        ctop = {'chai': 'c2c6c8', 'juice': 'c2c6c8'}.get(kind, 'a08a6a')
        if kind == 'fruit':
            for k in range(3):                                      # sloping crates of fruit
                x = -o+.55+k*(2*o-1.1)/2
                for r in range(2):
                    p.box(x-.4, x+.4, -.05+r*.45, .38+r*.45, 0, .45+r*.25, 'wood', 'a77f52', skip='nb')
                    c = ('d9402e', 'e8902a', '6f9a35', 'e6c33a', '9c3f6a', 'c9c05a')[k*2+r]
                    for i in range(5):
                        for j in range(3):
                            p.box(x-.36+i*.15, x-.24+i*.15, -.01+r*.45+j*.125, .1+r*.45+j*.125, .45+r*.25, .53+r*.25, 'paint', mix(c, 'ffffff', rnd.random()*.25), skip='bn')
        else:
            p.box(-o+.02, cw, .32, .95, 0, .98, 'paint', {'chai': '8a3a2a', 'juice': 'd8772a', 'print': '3a5670'}.get(kind, 'b9a888'), skip='nb', top=('metal' if kind in ('chai', 'juice') else 'wood', ctop))
            p.box(-o, cw+.05, .27, 1.0, .98, 1.03, 'metal' if kind in ('chai', 'juice') else 'wood', ctop, skip='')
        if kind == 'chai':
            for k, (x, r, h, c) in enumerate(((-1.2, .19, .34, 'b9bec1'), (-.7, .16, .26, 'b9bec1'), (-.25, .13, .2, 'a8743a'))):
                x = max(x, -o+.3)+k*.0
                p.cyl(x, .66, 1.03, 1.03+h, r, 'metal', c, 14)
                p.lathe([(r*.9, 1.03+h), (.03, 1.1+h), (.03, 1.14+h), (0, 1.15+h)], 'metal', c, 14, x, .66)
            for k in range(8):
                p.cyl(.15+k*.09, .5+.1*(k % 2), 1.03, 1.12, .032, 'glass', 'c98f55', 8)
            p.box(-o+.1, o-.1, 1.85, D, 0, .85, 'metal', 'b3b8ba', skip='nb')
            p.box(-.9, -.2, 1.95, 2.35, .85, .93, 'metal', '2c2d2f', skip='b')
            p.lathe([(.12, .93), (.24, 1.1), (.25, 1.11), (.2, 1.08), (0, .99)], 'metal', '3a3a3c', 14, -.55, 2.15)
            p.box(-o+.1, o-.1, 1.7, D, 1.75, 2.15, 'metal', 'aeb3b5', skip='nt')
            for k in range(3):
                p.box(-o+.25+k*.75, -o+.85+k*.75, D-.05, D-.02, 1.05, 1.6, 'paint', GOODS[k*2], skip='n')
            for k in range(10):
                p.box(.35+(k % 5)*.2, .52+(k % 5)*.2, 2.1, 2.3, .85+(k//5)*.14, .97+(k//5)*.14, 'paint', 'e0b12a' if k % 3 else 'c8442f', skip='bn')
            p.box(-o+.05, -o+.75, .3, .34, 1.35, 2.15, 'paint', '1f3a2c')
            p.sign('MENU', -o+.4, .29, 1.95, .6, .28, 'painted', 'f4f1e6', '1f3a2c')
        elif kind == 'juice':
            for k in range(4):
                x = -o+.35+k*.4
                p.cyl(x, .6, 1.03, 1.2, .08, 'metal', '55585a', 10)
                p.cyl(x, .6, 1.2, 1.42, .075, 'glass', ('e38b2c', 'd9477a', '9fb83a', 'e8d9b0')[k], 10, r1=.09)
            shelf(p, -o+.05, o-.05, D-.02, 1.0, 3, rnd, .26, .38, 'f0e6cf', True)
            p.box(-o+.1, o-.1, 1.95, D, 0, .9, 'metal', 'c4c9cb', skip='nb')
            p.box(cw-.8, cw-.15, .4, .85, 1.03, 1.3, 'glass', 'c9d4d6', skip='b')
            for k in range(8):
                p.box(cw-.76+(k % 4)*.15, cw-.65+(k % 4)*.15, .46+(k//4)*.16, .58+(k//4)*.16, 1.04, 1.15, 'paint', ('e8902a', 'd9402e', '9fb83a', 'e6c33a')[k % 4], skip='b')
        elif kind == 'print':
            for k in range(2):
                x = -o+.7+k*1.25
                p.box(x-.45, x+.45, 1.75, D-.05, 0, 1.0, 'paint', 'c9cdd0', skip='nb')
                p.box(x-.4, x+.4, 1.8, D-.1, 1.0, 1.18, 'paint', '3c4246', skip='b')
                p.box(x-.42, x-.1, 1.7, 1.78, .6, .66, 'paint', 'f4f4f0')
            shelf(p, -o+.05, o-.05, D-.02, 1.35, 3, rnd, .22, .36, 'dfe3e4')
            for k in range(4):
                p.box(-o+.2+k*.42, -o+.5+k*.42, .45, .8, 1.03, 1.06+.05*(k % 3), 'paint', 'f6f5ef' if k % 2 else 'd9e4ea', skip='b')
        elif kind == 'salon':
            for k in range(2):
                x = -o+.8+k*1.5
                p.box(x-.4, x+.4, D-.06, D-.02, .95, 1.95, 'glass', 'c3d2d8', skip='n')
                p.box(x-.45, x+.45, D-.4, D, .78, .84, 'wood', '6d4a38')
                p.box(x-.27, x+.27, 1.2, 1.7, .4, .55, 'fabric', '2b2b30'); p.box(x-.27, x+.27, 1.15, 1.25, .5, 1.15, 'fabric', '2b2b30')
                p.cyl(x, 1.45, 0, .4, .06, 'metal', STEEL, 8)
        elif kind in ('merch', 'stationery'):
            for k in range(6):                                      # shirts on a rail
                x = -o+.4+k*(2*o-.8)/5
                p.box(x-.2, x+.2, .55, .6, 1.65, 2.25, 'fabric', GOODS[(k*3+seed) % 10])
            p.tube([(-o, .57, 2.3), (o, .57, 2.3)], .015, 'metal', STEEL, 5)
        elif kind == 'bakery':
            p.box(-o+.1, cw-.1, .4, .9, 1.03, 1.5, 'glass', 'd3dcdd', skip='b')
            for k in range(12):
                p.box(-o+.18+(k % 6)*.27, -o+.38+(k % 6)*.27, .48+(k//6)*.2, .64+(k//6)*.2, 1.04, 1.13, 'paint', ('b9783a', 'd8a35a', '6d3f24')[k % 3], skip='b')
        elif kind in ('store', 'mart'):
            for k in range(7):                                      # strips of sachets hanging at the front
                x = -o+.2+k*(2*o-.4)/6
                for j in range(5):
                    p.box(x-.06, x+.06, .2, .22, 2.2-j*.16, 2.33-j*.16, 'paint', GOODS[(k+seed) % 10] if j % 2 else mix(GOODS[(k+seed) % 10], 'ffffff', .3), skip='nb')
        if canteen:
            p.spot(canteen[0], 'shop', -.1, -.75, 0, 90, label=canteen[1])


def shops(p, side):
    """side +1 is the east building, -1 the west one."""
    lod = p.lod
    U = (lambda u: AX-GAP-SEAT-u) if side > 0 else (lambda u: AX+GAP+SEAT+u)
    A = lambda a, b: sorted((U(a), U(b)))
    pre = 'plaza-east' if side > 0 else 'plaza-west'
    full = A(0, SHOP)
    notch = 9.2                                                     # the outer wall steps in beside the seats
    rnd = Random(side+5)

    if lod == 2:
        a0, a1 = full
        inner(p, FRONT, a0, a1, GAL, 5., 'brick', 'c9bfb4', 2.4)
        inner(p, FRONT-.4, a0, a1, 5., 6.5, 'plaster', W, 2.4)
        inner(p, FRONT+.6, a0, a1, 6.5, 8.2, 'plaster', '6d675c', 2.4)
        inner(p, FRONT, a0, a1, 8.2, 9.3, 'brick', 'ffffff', 2.4)
        inner(p, FRONT-.3, a0, a1, 9.3, PARA, 'plaster_old', W, 2.4)
        sector(p, STEP0, FRONT, a0, a1, FLOOR, 'granite', STONE, 2.4, z1=GAL)
        outer(p, OUT, a0, a1, 0, PARA, 'plaster_old', CREAM, 2.4)
        sector(p, FRONT-.3, OUT, a0, a1, PARA, 'concrete', '8d9296', 2.4)
        for u, flip in ((0, side < 0), (SHOP, side > 0)):
            q = [P(FRONT-.3, U(u), 0), P(OUT, U(u), 0), P(OUT, U(u), PARA), P(FRONT-.3, U(u), PARA)]
            p.face(q if flip else q[::-1], 'plaster_old', CREAM)
        for k, b in enumerate(PIL):
            with facing(p, FRONT, U(b)):
                p.box(-.2, .2, -.3, 0, GAL, 9.3, 'plaster', W, skip='ntb')
        for i in range(7):                                          # dark arch mouths
            w = radians(PIL[i+1]-PIL[i])*FRONT/2-.5
            with facing(p, FRONT-.1, U((PIL[i]+PIL[i+1])/2)):
                p.face([(-w, 0, GAL), (w, 0, GAL), (w, 0, 3.6), (w*.6, 0, 4.5), (-w*.6, 0, 4.5), (-w, 0, 3.6)], 'plaster', '57504a')
        a0, a1 = A(PIL[6], SHOP)
        sweep(p, [(BACK, PARA), (BACK, TOWER), (OUT, TOWER), (OUT, PARA)][::-1], a0, a1, 'plaster_old', CREAM, 2.4)
        for t, flip in ((a0, 0), (a1, 1)):
            q = [P(BACK, t, PARA), P(OUT, t, PARA), P(OUT, t, TOWER), P(BACK, t, TOWER)]
            p.face(q[::-1] if flip else q, 'plaster_old', CREAM)
        return

    # curved steps, five risers
    a0, a1 = full
    for k in range(5):
        r, z = STEP0+.36*k, FLOOR+.15*k
        sweep(p, [(r-.02, z+.15, '7a5c52'), (r-.02, z+.11, '5c3a34'), (r, z+.1, '65453d'), (r, z, '4a302b')], a0, a1, 'granite', NOSE, 2.1, caps=False)
        if k < 4:
            sector(p, r-.02, r+.36, a0, a1, z+.15, 'granite', lambda x, y: mix('94836f', '75655a', noise(x, y, .9)), 2.1)
    for a, b in arcs(p, a0, a1, 5.25):
        p.walk([P(STEP0-.15, a), P(STEP0+1.5, a), P(STEP0+1.5, b), P(STEP0-.15, b)], [FLOOR, GAL, GAL, FLOOR])
    for t, flip in ((a0, 0), (a1, 1)):                              # end cheek under the steps
        q = [(STEP0, -.1), (OUT, -.1), (OUT, GAL), (19.19, GAL)]
        q = [P(r, t, z) for r, z in q]
        p.face(q[::-1] if flip else q, 'granite', '6a4a42')
        for k in range(4):
            q = [P(STEP0+.36*k, t, -.1), P(STEP0+.36*(k+1), t, -.1), P(STEP0+.36*(k+1), t, FLOOR+.15*(k+1)), P(STEP0+.36*k, t, FLOOR+.15*(k+1))]
            p.face(q[::-1] if flip else q, 'granite', '6a4a42')

    # gallery floors, ceilings and the upper slab
    tile = lambda x, y: mix('4c3a34', '6a5a50', noise(x, y, 1.1)*.6)
    sector(p, 19.17, WALL+.02, a0, a1, GAL, 'granite', tile, 2.1)
    sector(p, FRONT, WALL+.02, a0, a1, F1, 'floor_tile', '8f8478', 2.1)
    sector(p, FRONT, WALL+.02, a0, a1, F1-.32, 'plaster', 'e6e4dc', 4.2, up=False)
    sector(p, FRONT, WALL+.02, a0, a1, ROOF-.3, 'plaster', 'e6e4dc', 4.2, up=False)
    for a, b in arcs(p, a0, a1, 5.25):
        p.walk([P(19.1, a), P(WALL+.05, a), P(WALL+.05, b), P(19.1, b)], GAL)
        p.walk([P(FRONT, a), P(WALL+.05, a), P(WALL+.05, b), P(FRONT, b)], F1)

    ground = {1: ['chai', 'juice', 'store', 'shutter', 'fruit', 'print'], -1: ['mart', 'shutter', 'stationery', 'bakery', 'shutter', 'merch']}[side]
    names = {'chai': ('CHAI & NOODLES', ('ffe9b0', '7a2418'), ('plaza-canteen', 'Chai & Noodles')), 'juice': ('JUICE', ('ffffff', 'c85a1e'), ('plaza-juice', 'Juice stall')),
             'store': ('GENERAL STORE', ('ffffff', '1f4f8a'), ('plaza-store', 'General store')), 'fruit': ('FRUITS & VEGETABLES', ('ffffff', '2f6b34'), ('plaza-fruit', 'Fruits')),
             'print': ('XEROX & PRINT', ('fff27a', '20394a'), ('plaza-print', 'Print shop')), 'mart': ('CAMPUS MART', ('ffffff', 'a3282a'), ('plaza-mart', 'Campus mart')),
             'stationery': ('STATIONERY', ('ffffff', '3a4a8a'), ('plaza-stationery', 'Stationery')), 'bakery': ('BAKERY', ('fff0d0', '6d3f24'), ('plaza-bakery', 'Bakery')),
             'merch': ('MERCHANDISE', ('ffffff', '2b2b30'), ('plaza-merch', 'Merchandise')), 'salon': ('SALON', ('ffffff', '1c4f9a'), ('plaza-salon', 'Salon')),
             'clinic': ('CLINIC', ('c0282a', 'f4f1ea'), None), 'laundry': ('LAUNDRY', ('ffffff', '2a7a8a'), ('plaza-laundry', 'Laundry')), 'tailor': ('TAILOR', ('ffffff', '5a3a6a'), None)}
    upper = {1: ['salon', 'shutter', 'shutter', 'tailor', 'shutter', 'laundry'], -1: ['shutter', 'clinic', 'shutter', 'shutter', 'store2', 'shutter']}[side]

    # arcade, seven bays
    imp = 3.35
    for i in range(7):
        u0, u1 = PIL[i], PIL[i+1]
        th, h = U((u0+u1)/2), radians((u1-u0)/2)
        half = FRONT*sin(h)
        o, rise = half-.47, 1.31
        with facing(p, FRONT*cos(h), th):
            arch_front(p, half, o, GAL, GAL, imp, rise, 5.05, 'brick', BRICK, trim=(.27, .09, W))
            d = BACK-FRONT
            pts = arch_pts(o, imp, rise, 16 if lod == 0 else 6)
            for (x0, z0), (x1, z1) in zip(pts, pts[1:]):
                p.face([(x1, 0, z1), (x1, d, z1), (x0, d, z0), (x0, 0, z0)], 'plaster', CREAM)
            for s in (-1, 1):                                       # pier flanks and impost caps
                x = s*o
                q = [(x, 0, GAL), (x, d, GAL), (x, d, imp), (x, 0, imp)]
                p.face(q if s < 0 else q[::-1], 'brick', BRICK)
                q0, q1 = sorted((x-s*.07, s*half))
                p.box(q0, q1, -.11, d+.05, imp-.24, imp, 'plaster', W, skip='')
            with p.at(0, d, 0, 180):                                # the side seen from inside the gallery
                hb = half*BACK/FRONT
                arch_front(p, hb, o, GAL, imp, imp, rise, 5.2, 'plaster', CREAM)
                for s in (-1, 1):
                    q0, q1 = sorted((s*o, s*hb))
                    p.face([(q0, 0, GAL), (q1, 0, GAL), (q1, 0, imp), (q0, 0, imp)], 'brick', BRICK)
            # upper opening: piers, white lintel band, brick panel, parapet with thin rail
            ho, sill, head = half-.4, F1+1.02, F1+2.72
            for s in (-1, 1):
                q0, q1 = sorted((s*ho, s*half))
                p.box(q0, q1, 0, d*.8, F1, head, 'brick', BRICK, skip='tb'+('w' if s < 0 else 'e'))
            p.box(-half, half, -.1, d*.8, head, head+.17, 'plaster', W, skip='ew')
            p.box(-half, half, 0, d*.8, head+.17, 9.36, 'brick', BRICK, skip='ewtbn')
            p.face([(half, d*.8, head+.17), (-half, d*.8, head+.17), (-half, d*.8, 9.4), (half, d*.8, 9.4)], 'plaster', CREAM)
            p.box(-ho, ho, .05, .2, F1, sill, 'plaster_old', PARAPET, skip='bew')
            p.box(-ho-.02, ho+.02, .02, .23, sill, sill+.05, 'granite', '5b4540', skip='b')
            p.tube([(-ho, .12, sill+.24), (ho, .12, sill+.24)], .02, 'metal', '3a3432', 5)
            if lod == 0:
                for k in range(3):
                    x = -ho+2*ho*k/2
                    p.tube([(x, .12, sill), (x, .12, sill+.24)], .015, 'metal', '3a3432', 4)
                for _ in range(5):                                  # mould on the parapet
                    streak(p, rnd.uniform(-ho+.2, ho-.2), rnd.uniform(.15, .5), sill, rnd.uniform(.2, .8), PARAPET, 'aaa48c', y=.046)
            p.block([(-half, .0), (half, 0), (half, .4), (-half, .4)], F1, sill+.12)
            for s in (-1, 1):
                q0, q1 = sorted((s*o, s*half))
                p.block([(q0, -.2), (q1, -.2), (q1, d), (q0, d)], FLOOR, 5.2)
                p.block([(q0, 0), (q1, 0), (q1, d), (q0, d)], F1, 9.4)
            # hanging sign and pier lamps
            tube(p, 0, 1.75, F1-.32, 1.2, 0, .3)
            tube(p, 0, 1.75, ROOF-.3, 1.2, 0, .3)
            if lod == 0 and i in (1, 3, 5):                         # ceiling fan in the gallery
                p.cyl(0, 2.35, F1-.75, F1-.32, .015, 'metal', 'e6e4dc', 5, caps=False)
                p.cyl(0, 2.35, F1-.84, F1-.72, .11, 'metal', 'dedbd0', 10)
                for q in range(3):
                    with p.at(0, 2.35, F1-.78, 120*q+20):
                        p.box(.1, .62, -.06, .06, 0, .008, 'metal', 'dedbd0')
        with facing(p, WALL, th):
            hw = WALL*sin(h)
            if i < 6:
                kinds = ((GAL, F1-.32-GAL, ground[i]), (F1, ROOF-.3-F1, upper[i]))
                for z, H, k in kinds:
                    info = names.get(k)
                    kind = {'clinic': 'door', 'tailor': 'store', 'laundry': 'stationery', 'store2': 'door'}.get(k, k)
                    shop_front(p, kind, hw+.03, z, H, 17*i+int(z*10)+side, info[0] if info else '', info[1] if info else ('ffffff', '20394a'), canteen=info and info[2])
    for j, u in enumerate(PIL):
        with facing(p, FRONT, U(u)):
            pilaster(p, GAL if j else GAL, 5.05, 2.35)
            pilaster(p, F1+.08, 9.36, F1+1.05)
            if lod == 0:
                for s in (-1, 1):
                    updown(p, s*.42, 0, 4.18)
                if j % 2 == 0:                                      # loudspeaker on the ledge
                    with p.at(0, -.42, F1-.75, 0):
                        p.box(-.17, .17, -.17, .14, 0, .52, 'paint', '1d1e20')
                        p.face([(-.13, -.175, .04), (.13, -.175, .04), (.13, -.175, .3), (-.13, -.175, .3)], 'paint', '34363a')
            p.light(0, -.35, 4.2, 'wall', 'ffb066', 1.)
        if j < 7:
            oval_u = (PIL[j]+PIL[j+1])/2
            with facing(p, FRONT-.12, U(oval_u)):
                oval(p, 0, 0, 4.62, j*7+side)
    for u0, u1 in ((0, PIL[0]), (PIL[7], SHOP)):                    # solid ends of the facade
        a, b = A(u0, u1)
        for z0, z1 in ((GAL, 5.05), (F1, 9.36)):
            inner(p, FRONT, a, b, z0, z1, 'brick', BRICK)
        q0 = P(FRONT, U(u1 if u0 == 0 else u0))
        p.block([P(FRONT-.2, a), P(BACK, a), P(BACK, b), P(FRONT-.2, b)], 0, 9.4)
        if u0 == 0:                                                 # back of the wide corner pier
            w0, w1 = A(0, PIL[0]-.6)
            outer(p, BACK, *A(0, PIL[0]+1.35), GAL, 5.2, 'brick', BRICK)
            outer(p, BACK, *A(0, PIL[0]+1.35), F1, 9.4, 'brick', BRICK)

    # cornices
    sweep(p, [(FRONT+.1, F1+.1, 'b3b1a6'), (19.02, F1+.06, '8f8d82'), (19.02, F1-.08, W), (19.12, F1-.14, W), (19.12, F1-.26, W), (19.26, F1-.33, W), (19.26, F1-.42, W), (FRONT, F1-.5, W)],
          a0, a1, 'plaster_old', W, 2.1)
    sweep(p, [(FRONT+.5, ROOF+.33, '9a988c'), (18.9, ROOF+.28, '77756b'), (18.9, ROOF+.12, W), (19.03, ROOF+.04, W), (19.03, ROOF-.1, W), (19.2, ROOF-.17, W), (19.2, ROOF-.27, W), (FRONT+.05, ROOF-.36, W)],
          a0, a1, 'plaster_old', W, 2.1)
    t0 = A(0, PIL[6])
    sweep(p, [(19.95, ROOF, CREAM), (19.95, PARA-.06, 'a9a489'), (19.9, PARA-.06, W), (19.9, PARA+.04, '8b897e'), (19.62, PARA+.04, '8b897e'), (19.62, PARA-.06, W), (19.67, PARA-.06, 'c9c2a2'), (19.67, ROOF+.3, CREAM)],
          *t0, 'plaster_old', CREAM, 2.1, caps=False)

    # end walls, with openings into the galleries
    for u, tower in ((0, False), (SHOP, True)):
        cw = (side > 0) == tower                                    # does the outside look clockwise?
        ro = OUT-1.15 if not tower else OUT
        a, b = P(FRONT, U(u)), P(ro, U(u))
        L = ro-FRONT
        def op(r0, r1, z0, z1, **kw):
            x0, x1 = (r0-FRONT, r1-FRONT) if cw else (ro-r1, ro-r0)
            return dict(x0=x0, x1=x1, z0=z0, z1=z1, fill='void', **kw)
        hole = [op(20.35, 22.35, GAL+(.45 if tower else .95), GAL+2.75), op(20.35, 22.35, F1+1., F1+2.75)]
        p.wall(a if cw else b, b if cw else a, 0, ROOF, 'plaster_old', CREAM, hole, depth=.22, back=False)
        with p.along(a if cw else b, b if cw else a):
            for z0, z1, d in ((F1-.45, F1-.2, .16), (F1-.2, F1+.08, .34), (ROOF-.3, ROOF, .2), (ROOF, ROOF+.3, .42)):
                p.box(-.1 if cw else 0, L if cw else L+.1, -d, 0, z0, z1, 'plaster_old', W, skip='n')
            c0, c1 = (0, .8) if cw else (L-.8, L)                   # the brick corner pier returns round the end
            for z0, z1 in ((GAL, 3.35-.24), (3.35, F1-.45), (F1+.08, F1+2.72), (F1+2.89, ROOF-.3)):
                p.box(c0, c1, -.03, 0, z0, z1, 'brick', BRICK, skip='ntb')
            for z0, z1 in ((3.35-.24, 3.35), (F1+2.72, F1+2.89)):
                p.box(c0-.08*cw, c1+.08*(not cw), -.13, 0, z0, z1, 'plaster', W, skip='n')
            for h_ in hole:
                p.box(h_['x0']-.1, h_['x1']+.1, -.06, .25, h_['z0']-.08, h_['z0'], 'granite', '6a5a50', skip='')
                p.tube([(h_['x0'], .1, h_['z0']+.28), (h_['x1'], .1, h_['z0']+.28)], .02, 'metal', '3a3432', 5)
            if lod == 0:
                for _ in range(16):
                    x, w, z, q = rnd.uniform(.9, L-.9), rnd.uniform(.2, .6), rnd.choice((ROOF-.3, F1-.45)), rnd.uniform(.4, 1.6)
                    if not any(h_['x0']-.3 < x < h_['x1']+.3 for h_ in hole):
                        streak(p, x, w, z, q, CREAM, 'b3a888')
        # inner face of the gallery end
        g = .22
        q0, q1 = (U(u)+(g/21 if not cw else -g/21)*0, 0)
        dirn = 1 if (side > 0) == tower else -1                     # towards the building interior, anticlockwise positive
        ia = U(u)+dirn*degrees(g/21)
        for z0, z1, h_ in ((GAL, F1-.32, hole[0]), (F1, ROOF-.3, hole[1])):
            aa, bb = P(BACK-.3, ia), P(WALL+.1 if not tower else ro-.2, ia)
            LL = hypot(bb[0]-aa[0], bb[1]-aa[1])
            x0, x1 = (20.35-BACK+.3, 22.35-BACK+.3)
            o = dict(x0=x0 if not cw else LL-x1, x1=x1 if not cw else LL-x0, z0=h_['z0'], z1=h_['z1'], fill='void')
            if not tower:
                p.wall(aa if not cw else bb, bb if not cw else aa, z0, z1, 'plaster', CREAM, [o], depth=.01)
        for z0, z1, sill in ((GAL-1, F1-.3, hole[0]['z0']), (F1-.3, ROOF, hole[1]['z0']+.3)):
            p.block_line(P(FRONT, U(u)), P(20.35, U(u)), .4, z0, z1)
            p.block_line(P(20.35, U(u)), P(22.35, U(u)), .4, z0, sill)
            p.block_line(P(22.35, U(u)), P(ro, U(u)), .4, z0, z1)
        if not tower and lod == 0:                                  # steel water cans on the sill
            for k in range(6):
                x, y = P(20.6+.3*k, U(u)+dirn*.35)
                z = GAL+.95
                p.lathe([(.12, z), (.12, z+.3), (.07, z+.36), (.07, z+.4), (.0, z+.42)], 'metal', 'c6cacc', 10, x, y)

    # outer wall: smooth pale yellow, white bands, pilaster strips, small high louvred windows
    a, b = A(notch, SHOP)
    n0, n1 = A(0, notch)
    for (x0, x1), r in (((a, b), OUT), ((n0, n1), OUT-1.15)):
        outer(p, r, x0, x1, -.3, .85, 'plaster', 'e9e6dc', 2.1)
        outer(p, r, x0, x1, .85, F1-.3, 'plaster_old', CREAM, 2.1)
        outer(p, r, x0, x1, F1+.1, ROOF, 'plaster_old', CREAM, 2.1)
        for z, d in ((F1-.3, .3), (ROOF-.15, .42)):
            sweep(p, [(r, z), (r+d*.55, z+.02), (r+d*.55, z+.16), (r+d, z+.2), (r+d, z+.38, 'c9c7bc'), (r, z+.44, '8f8d82')], x0, x1, 'plaster_old', W, 2.1)
    sweep(p, [(OUT, ROOF), (OUT, PARA), (OUT+.06, PARA), (OUT+.06, PARA+.09, '8f8d82'), (OUT-.3, PARA+.09, '8f8d82'), (OUT-.25, ROOF)], *A(notch, PIL[6]), 'plaster_old', CREAM, 2.1)
    sweep(p, [(OUT-1.15, ROOF), (OUT-1.15, PARA), (OUT-1.09, PARA+.09, '8f8d82'), (OUT-1.45, PARA+.09, '8f8d82'), (OUT-1.4, ROOF)], n0, n1, 'plaster_old', CREAM, 2.1)
    q = [P(OUT-1.15, U(notch), -.3), P(OUT, U(notch), -.3), P(OUT, U(notch), PARA), P(OUT-1.15, U(notch), PARA)]
    p.face(q if side < 0 else q[::-1], 'plaster_old', CREAM)
    for k in range(5):
        for z0 in (F1-1.45, ROOF-1.2):
            with away(p, OUT, U(notch+4.5+k*12.6)):
                p.box(-.85, .85, -.05, 0, z0, z0+.5, 'metal', '7a5f4a', skip='n')
                p.face([(-.79, -.055, z0+.05), (.79, -.055, z0+.05), (.79, -.055, z0+.45), (-.79, -.055, z0+.45)], 'glass', '46525a')
                if lod == 0:
                    for q in range(4):
                        x = -.79+q*.395
                        for j in range(5):
                            p.face([(x+.03, -.075, z0+.06+j*.08), (x+.37, -.075, z0+.06+j*.08), (x+.37, -.055, z0+.115+j*.08), (x+.03, -.055, z0+.115+j*.08)], 'metal', 'a99f8d')
    for k, u in enumerate((notch+.7, 32.6, 57.8)):
        with away(p, OUT, U(u)):
            for z0, z1 in ((.85, F1-.3), (F1+.14, ROOF-.15)):
                p.box(-.17, .17, -.12, 0, z0, z1, 'plaster', W, skip='ntb')
                p.box(-.23, .23, -.17, 0, z1-.2, z1, 'plaster', W, skip='nt'); p.box(-.23, .23, -.17, 0, z0, z0+.3, 'plaster', W, skip='nb')
            if lod == 0 and k:
                p.tube([(.42, -.09, .2), (.42, -.09, ROOF-.1)], .055, 'plaster', 'e6d9b0', 8)
    if lod == 0:
        for _ in range(46):
            with away(p, OUT+.006, U(rnd.uniform(notch+1, 70)), rnd.choice((ROOF-.16, F1-.31, F1-.31))):
                streak(p, 0, rnd.uniform(.3, 1.), 0, rnd.uniform(.3, 1.7), CREAM, 'b8ab88')
        for _ in range(40):                                         # splash line above the bed
            u, w = rnd.uniform(notch+1, SHOP-1), rnd.uniform(.4, 1.)
            with away(p, OUT+.006, U(u), .14):
                blend(p, [(-w, 0, 0), (w, 0, 0), (w*.7, 0, .5), (-w*.7, 0, .4)], 'plaster', ['a08a68', 'a08a68', 'e9e6dc', 'e9e6dc'])
    # the stair tower stands a little proud of the outer wall
    ta, tb = A(PIL[6]+.3, SHOP)
    outer(p, OUT+.2, ta, tb, -.3, .85, 'plaster', 'e9e6dc', 2.1)
    outer(p, OUT+.2, ta, tb, .85, TOWER, 'plaster_old', CREAM, 2.1)
    for z, d in ((F1-.3, .3), (ROOF-.15, .42)):
        sweep(p, [(OUT, z), (OUT+.2+d*.55, z+.02), (OUT+.2+d*.55, z+.16), (OUT+.2+d, z+.2), (OUT+.2+d, z+.38, 'c9c7bc'), (OUT, z+.44, '8f8d82')], ta, tb, 'plaster_old', W, 2.1)
    for t, flip in ((ta, 0), (tb, 1)):
        q = [P(OUT-.02, t, -.3), P(OUT+.2, t, -.3), P(OUT+.2, t, TOWER), P(OUT-.02, t, TOWER)]
        p.face(q[::-1] if flip else q, 'plaster_old', CREAM)

    # solid mass behind the shop wall
    for i in range(6):
        u0, u1 = PIL[i] if i else 0, PIL[i+1]
        for k in range(2):
            v0, v1 = u0+(u1-u0)*k/2, u0+(u1-u0)*(k+1)/2
            r = OUT if v0 > notch-.5 else OUT-1.15
            p.block([P(WALL, U(v0)), P(r, U(v0)), P(r, U(v1)), P(WALL, U(v1))], 0, ROOF-.1)
    wa = A(0, PIL[0])
    inner(p, WALL, *wa, GAL, F1-.32, 'plaster', CREAM); inner(p, WALL, *wa, F1, ROOF-.3, 'plaster', CREAM)

    # roof
    blot = lambda x, y: mix('8d9296', '4c4f50', max(0, noise(x, y, 2.6)*1.5-.55))
    for r0, r1, a, b in ((FRONT+.3, 21.5, *A(0, PIL[6])), (21.5, 23.5, *A(0, PIL[6])), (23.5, 25.5, *A(0, PIL[6])), (25.5, OUT-1.2, *A(0, PIL[6])), (OUT-1.2, OUT-.1, *A(notch, PIL[6]))):
        sector(p, r0, r1, a, b, ROOF, 'concrete', blot, 2.4)
    for a, b in arcs(p, *A(0, PIL[6]), 5.25):
        p.walk([P(FRONT, a), P(OUT, a), P(OUT, b), P(FRONT, b)], ROOF)
        p.block([P(19.6, a), P(19.95, a), P(19.95, b), P(19.6, b)], ROOF-.1, PARA)
        p.block([P(OUT-.3, a), P(OUT, a), P(OUT, b), P(OUT-.3, b)], ROOF-.1, PARA)
    with p.along(*[P(r, U(0)) for r in ((OUT-1.15, FRONT+.1) if side > 0 else (FRONT+.1, OUT-1.15))]) as L:
        p.box(0, L, 0, .25, ROOF, PARA+.05, 'plaster_old', CREAM, skip='b')
    p.block_line(P(FRONT, U(0)), P(OUT, U(0)), .5, ROOF-.1, PARA)
    if lod == 0:
        for u, r in ((14, 25.4), (31, 25.8), (47, 25.2)):           # water tanks and AC units
            x, y = P(r, U(u))
            p.cyl(x, y, ROOF+.35, ROOF+1.5, .62, 'paint', '24272a', 16)
            p.lathe([(.62, ROOF+1.5), (.3, ROOF+1.72), (.2, ROOF+1.72), (.2, ROOF+1.8), (0, ROOF+1.82)], 'paint', '24272a', 16, x, y)
            p.box(x-.6, x+.6, y-.6, y+.6, ROOF, ROOF+.35, 'concrete', '9a978c', skip='b')
            p.block([(x-.6, y-.6), (x+.6, y-.6), (x+.6, y+.6), (x-.6, y+.6)], ROOF, ROOF+1.8)
        for u in (22, 38, 55, 60):
            with away(p, 26.6, U(u), ROOF):
                p.box(-.42, .42, -.16, .16, .1, .72, 'metal', 'd8d8d2')
                p.face([(-.3, -.165, .16), (.18, -.165, .16), (.18, -.165, .66), (-.3, -.165, .66)], 'paint', '3f4346')
        p.tube([P(27.3, U(12), ROOF+.12), P(27.3, U(35), ROOF+.12), P(27.3, U(62), ROOF+.12)], .03, 'metal', '9a9c9c', 5)
    for u in (10, 34, 58):                                          # floodlights on the parapet, aimed at the floor
        with facing(p, 19.75, U(u), PARA+.05):
            if lod == 0:
                p.tube([(0, 0, 0), (0, 0, .22)], .025, 'metal', '3d3f41', 5)
                p.box(-.2, .2, -.16, .02, .2, .5, 'metal', '3d3f41')
                p.face([(-.17, -.163, .23), (.17, -.163, .23), (.17, -.163, .47), (-.17, -.163, .47)], 'glow', 'f2f6ff', a=0)
            p.light(0, -.3, .3, 'flood', 'e3ecff', .12)             # lamps cast no shadow: a strong one here would light its own galleries
            p.light(0, -8.5, -2., 'tube', 'f1ecdf', 10.)             # so the floor gets its light from here, a kind without a halo

    stair_tower(p, side, U, A)

    if lod == 0:                                                    # things people leave in the gallery
        for u, r in ((6.5, 20.6), (8.2, 20.9), (14.5, 20.6), (23, 21.5)):
            x, y = P(r, U(u))
            stool(p, x, y, GAL)
        for u, s in ((35.5, 3), (57, 5)):
            with facing(p, 20.5, U(u), GAL):
                p.box(-.3, .3, -.02, .02, .06, 1.0, 'paint', '2a2c2e')
                poster(p, 0, -.025, .16, .52, .78, s*side+11)
        for k, u in enumerate((5.5, 12, 23.2, 33.6, 44, 54.6, 65)):  # people sit on the shop steps all evening
            for j in (0, 1):
                with facing(p, STEP0+.36*(2+j)+.2, U(u+1.8*j), FLOOR+.15*(3+j)):
                    p.spot(f'{pre}-step-{k+1}{"ab"[j]}', 'seat', 0, 0, 0)
        if side < 0:                                                # notice board on the shutter bay
            with facing(p, WALL, U(23.15), GAL):
                p.box(-1.25, 1.25, -.09, -.02, .95, 2.35, 'wood', '6d4a38')
                p.face([(-1.17, -.095, 1.03), (1.17, -.095, 1.03), (1.17, -.095, 2.27), (-1.17, -.095, 2.27)], 'fabric', '2f6a4c')
                for k in range(13):
                    poster(p, -1.0+(k % 6)*.4, -.1-.001*k, 1.1+.55*(k//6)+.05*rnd.random(), .26+.1*rnd.random(), .4+.08*rnd.random(), k+60) if k < 12 else None
                p.sign('NOTICE BOARD', 0, -.1, 2.5, 1.5, .2, 'painted', 'ffffff', '2f6a4c')
                p.spot('plaza-board', 'board', 0, -.8, 0, 90, label='Notice board')


def flight(p, xi, xo, y0, step, z0, n, rise, tint='8c7b6c'):
    """Solid-looking stair flight. x runs from xi to xo(y); y0 + step*k are the nosings; soffit included."""
    y1 = y0+step*n
    s = 1 if step > 0 else -1
    def quad(a, b, c, d, mat, t):
        q = [a, b, c, d]
        p.face(q if (xo(y0) > xi) == (s > 0) else q[::-1], mat, t)
    if p.lod == 0:
        for k in range(n):
            y, z, e = y0+step*k, z0+rise*k, y0+step*(k+1)
            quad((xi, y, z), (xo(y), y, z), (xo(y), y, z+rise), (xi, y, z+rise), 'granite', NOSE)
            quad((xi, y, z+rise), (xo(y), y, z+rise), (xo(e), e, z+rise), (xi, e, z+rise), 'granite', tint)
            quad((xi, e, z+rise), (xi, e, z-.12), (xi, y, z-.12-rise if k else z-.12), (xi, y, z+rise), 'plaster', CREAM)
    else:
        quad((xi, y0, z0), (xo(y0), y0, z0), (xo(y1), y1, z0+n*rise), (xi, y1, z0+n*rise), 'granite', tint)
    quad((xo(y0), y0, z0-.28), (xi, y0, z0-.28), (xi, y1, z0+n*rise-.28), (xo(y1), y1, z0+n*rise-.28), 'plaster', W)
    p.walk([(xi, y0-step*.5), (xo(y0), y0-step*.5), (xo(y1), y1), (xi, y1)], [z0, z0, z0+n*rise, z0+n*rise])


def stair_tower(p, side, U, A):
    """Dog-leg stair behind the end arch, up to the first floor and the roof, inside the raised tower."""
    lod = p.lod
    u0, u1 = PIL[6], SHOP
    mid = (u0+u1)/2
    hw = radians((u1-u0)/2)-.012
    m = side                                                        # local x grows with u on the east side
    y0, run, n = 22.75, .3, 13
    y1 = y0+n*run
    rise = (F1-GAL)/(2*n)
    a0, a1 = A(u0, u1)
    with p.at(0, 0, 0, U(mid)-90):                                  # local y is the radius
        edge = lambda y: m*y*tan(hw)
        inn = lambda y: -m*y*tan(hw)
        for z in (GAL, F1):
            flight(p, -m*.09, inn, y0, run, z, n, rise)
            flight(p, m*.09, edge, y1, -run, z+n*rise, n, rise)
            zl = z+n*rise
            q = [(-y1*tan(hw), y1), (y1*tan(hw), y1), ((OUT-.2)*tan(hw), OUT-.25), (-(OUT-.2)*tan(hw), OUT-.25)]
            p.face([(x, y, zl) for x, y in q], 'granite', '8c7b6c')
            p.face([(x, y, zl-.28) for x, y in q[::-1]], 'plaster', W)
            p.face([(q[0][0], y1, zl-.28), (q[1][0], y1, zl-.28), (q[1][0], y1, zl), (q[0][0], y1, zl)], 'plaster', CREAM)
            p.walk(q, zl)
            for x, ya, yb, za, zb in ((-.06*m, y0, y1, z, zl), (.06*m, y1, y0, zl, z+2*n*rise)):
                p.rail([(x, ya, za), (x, yb, zb)], .95, '3a3432', 1.2, 2, .02, collide=False)
        p.block_line((0, y0+.1), (0, y1), .12, GAL, ROOF+.95)
        for k in range(5):                                          # nobody walks into the wedge under the first flight
            ya, yb = y0+n*run*k/5, y0+n*run*(k+1)/5
            for z in (GAL, F1):
                p.block([(-m*.05, ya), (inn(ya), ya), (inn(yb), yb), (-m*.05, yb)], z-.2, z+rise*n*k/5-.02)
        # guard at the top landing, over the first flight's well
        ry = y0-.05
        p.rail([(-m*.05, ry, ROOF), (inn(ry), ry, ROOF)], 1., '3a3432', 1.1, 3)
        p.face([(-(y0)*tan(hw), y0, F1-.32), (y0*tan(hw), y0, F1-.32), (y0*tan(hw), y0, F1), (-y0*tan(hw), y0, F1)][::-1], 'plaster', CREAM)
        p.face([(-(y0)*tan(hw), y0, ROOF-.3), (y0*tan(hw), y0, ROOF-.3), (y0*tan(hw), y0, ROOF), (-y0*tan(hw), y0, ROOF)][::-1], 'plaster', CREAM)
        tube(p, 0, 25.2, TOWER-.25, 1.2, 0, .8)
        tube(p, 0, OUT-.4, F1-.4, 1.2, 0, .8)
    sector(p, WALL, y0, a0, a1, GAL, 'granite', '5b4a42', 6)
    sector(p, WALL, y0, a0, a1, F1, 'floor_tile', '8f8478', 6)
    sector(p, WALL, y0, a0, a1, F1-.32, 'plaster', W, 6, up=False)
    sector(p, BACK, y0, a0, a1, ROOF, 'concrete', 'a29f94', 4)
    sector(p, WALL, y0, a0, a1, ROOF-.3, 'plaster', W, 6, up=False)
    for a, b in arcs(p, a0, a1, 6.):
        for z in (GAL, F1):
            p.walk([P(WALL-.1, a), P(y0+.1, a), P(y0+.1, b), P(WALL-.1, b)], z)
        p.walk([P(FRONT, a), P(y0+.1, a), P(y0+.1, b), P(FRONT, b)], ROOF)

    # tower shell. Its inner faces show through the openings, so every wall has two sides
    def radial(u, r0, r1, z0, z1, clockwise, ops=()):
        L = r1-r0
        a, b = P(r0, U(u)), P(r1, U(u))
        o = [dict(k, x0=k['r0']-r0 if clockwise else r1-k['r1'], x1=k['r1']-r0 if clockwise else r1-k['r0'], fill='void') for k in ops]
        p.wall(a if clockwise else b, b if clockwise else a, z0, z1, 'plaster_old', CREAM, o, depth=.12)
    e = degrees(.12/24)
    door = [dict(r0=20.75, r1=22.25, z0=ROOF, z1=ROOF+2.25)]
    toward = side > 0                                               # clockwise is increasing u on the east side
    radial(u0, BACK, OUT, ROOF, TOWER, not toward, door)
    radial(u0+e, BACK, OUT, ROOF, TOWER, toward, door)
    radial(u0+e, WALL, OUT, GAL, ROOF, toward)
    radial(u1, FRONT+.3, OUT, ROOF, TOWER, toward)
    hole = [dict(r0=20.35, r1=22.35, z0=GAL+.45, z1=GAL+2.75), dict(r0=20.35, r1=22.35, z0=F1+1., z1=F1+2.75)]
    radial(u1-e*2, BACK-.3, OUT-.2, GAL, TOWER, not toward, hole)
    inner(p, OUT-.22, a0, a1, GAL, TOWER, 'plaster', CREAM)
    inner(p, BACK, a0, a1, ROOF+.3, TOWER, 'plaster_old', CREAM)
    outer(p, BACK+.15, a0, a1, ROOF, TOWER, 'plaster', CREAM)
    sector(p, BACK, OUT, a0, a1, TOWER-.2, 'plaster', W, 6, up=False)
    for z, d in ((TOWER-.12, .3), (TOWER+.08, .5)):
        r0, r1 = BACK-d, OUT+d
        g = degrees(d/24)
        sweep(p, [(r1, z), (r1, z+.2, 'b5b3a8'), (r0, z+.2, 'b5b3a8'), (r0, z), (r1, z)], a0-g, a1+g, 'plaster_old', W, 2.1)
    sector(p, BACK-.45, OUT+.45, a0-1, a1+1, TOWER+.29, 'concrete', lambda x, y: mix('8d9296', '55585a', noise(x, y, 2.)), 4)
    # windows to the road and one over the plaza
    for r, look, z, t in ((OUT+.2, away, GAL+2.2, 1), (OUT+.2, away, F1+2.2, 1), (OUT+.2, away, ROOF+1.3, 1), (BACK, facing, ROOF+1.2, 0)):
        with look(p, r, U(mid)):
            w = 1.1 if t else .7
            p.box(-w, w, -.06, 0, z-.06, z+.86, 'metal', 'e4e1d6', skip='n')
            p.face([(-w+.06, -.065, z), (w-.06, -.065, z), (w-.06, -.065, z+.8), (-w+.06, -.065, z+.8)], 'glass', '46525a')
            if lod == 0:
                for k in range(1, 4 if t else 2):
                    x = -w+2*w*k/(4 if t else 2)
                    p.box(x-.03, x+.03, -.09, -.06, z, z+.8, 'metal', 'e4e1d6', skip='ntb')
                p.box(-w-.1, w+.1, -.3, 0, z+.92, z+1.0, 'concrete', 'd9d4c0', skip='n')
    if lod == 0:
        with p.at(*P(27.6, U(mid)), TOWER+.29):
            p.tube([(0, 0, 0), (0, 0, 2.6)], .02, 'metal', '8d9092', 5)

    # collision
    for z0, z1 in ((GAL-1, ROOF-.1),):
        p.block_line(P(WALL, U(u0)), P(OUT, U(u0)), .3, z0, z1)
    p.block_line(P(BACK-.1, U(u0)), P(20.75, U(u0)), .3, ROOF-.1, TOWER)
    p.block_line(P(22.25, U(u0)), P(OUT, U(u0)), .3, ROOF-.1, TOWER)
    p.block_line(P(BACK-.4, U(u1)), P(OUT, U(u1)), .4, ROOF-.1, TOWER)
    for a, b in arcs(p, a0, a1, 6.):
        p.block([P(OUT-.25, a), P(OUT, a), P(OUT, b), P(OUT-.25, b)], 0, TOWER)
        p.block([P(BACK-.4, a), P(BACK+.15, a), P(BACK+.15, b), P(BACK-.4, b)], ROOF-.1, TOWER)


@piece('plaza-shops-east', (*P(24., AX-GAP-SEAT-SHOP/2), 0.))
def shops_east(p, lod):
    real(p)
    with p.at(-p.origin[0], -p.origin[1]):
        shops(p, 1)


@piece('plaza-shops-west', (*P(24., AX+GAP+SEAT+SHOP/2), 0.))
def shops_west(p, lod):
    real(p)
    with p.at(-p.origin[0], -p.origin[1]):
        shops(p, -1)
