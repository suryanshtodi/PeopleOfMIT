"""Meandering Meadows beside Block 14 (owner's photo 5151): props on the grass shelf that place.MEADOW cuts, and the guard hut down the road."""
from math import cos, pi, radians, sin
import shapely as sh
from shapely.geometry import Point, box as rect2
from build import piece
import place
from hostels import ALGAE, dress, gz, h01, mix, mul, slab, yard
from towers import fronds

TURN = 12.                                                 # the strip runs a little uphill to the north-east
LATERITE, LOG = 'd9cfc4', '85766a'
TOP = '8f6350'
EDGE = -5.75                                               # line of the edge blocks, y in the meadow frame


def block(p, x, y, deg, s, k):
    """One rough laterite block, tilted and worn."""
    z = gz(p, x, y)
    w, d, h = .24*s*(1+.3*h01(k, 1)), .15*s*(1+.3*h01(k, 2)), .27*s*(1+.35*h01(k, 3))
    with p.at(x, y, z, deg):
        q = [(a*(1-.12*h01(k, i, 4)), b*(1-.12*h01(k, i, 5))) for i, (a, b) in enumerate(((-w, -d), (w, -d), (w, d), (-w, d)))]
        t = [h*(.86+.28*h01(k, i, 6)) for i in range(4)]
        c = mix(mul(LATERITE, .72+.4*h01(k, 7)), ALGAE, .35*h01(k, 8))
        for i in range(4):
            j = (i+1) % 4
            p.face([(*q[i], -.12), (*q[j], -.12), (q[j][0]*.94, q[j][1]*.94, t[j]), (q[i][0]*.94, q[i][1]*.94, t[i])], 'laterite', [mul(c, .7), mul(c, .7), c, c])
        p.face([(q[i][0]*.94, q[i][1]*.94, t[i]) for i in range(3)], 'concrete', mul(TOP, .8+.4*h01(k, 7)))           # not laterite: flat laterite grows grass
        p.face([(q[i][0]*.94, q[i][1]*.94, t[i]) for i in (0, 2, 3)], 'concrete', mul(TOP, .74+.4*h01(k, 7)))


def bollard(p, x, y):
    """Knee-high garden light: grey post, frosted lens, domed cap."""
    z = gz(p, x, y)
    p.lathe([(.06, z-.1), (.055, z+.2), (.075, z+.21), (.075, z+.23)], 'metal', '6b6a5e', 10, x, y)
    p.lathe([(.068, z+.23), (.068, z+.35)], 'glow', 'efe2b8', 10, x, y)
    p.lathe([(.08, z+.35), (.076, z+.41), (.045, z+.46), (0, z+.475)], 'metal', '4e5150', 10, x, y)
    p.light(x, y, z+.34, 'bollard', 'ffe0a0', .9)
    p.block(Point(x, y).buffer(.09, 1), z, z+.45)


def log_bench(p, x, y, deg, name, k, L=2.3):
    """Thick dark plank with a live edge on two laterite blocks."""
    z = gz(p, x, y)
    with p.at(x, y, z, deg):
        for u in (-L*.34, L*.34):
            p.box(u-.17, u+.17, -.17, .17, -.15, .36, 'laterite', mul(LATERITE, .85), skip='b')
        n = 8
        f = lambda i, s: (-L/2+L*i/n, s*(.21+.045*h01(k, i, s+2)))
        for i in range(n):
            a, b, c, d = f(i, -1), f(i+1, -1), f(i+1, 1), f(i, 1)
            t = mul(LOG, .72+.16*h01(k, i))
            p.face([(*a, .455), (*b, .455), (*c, .455), (*d, .455)], 'concrete', mul(t, 1.12))
            p.face([(*a, .36), (*b, .36), (*b, .455), (*a, .455)], 'concrete', mul(t, .8)); p.face([(*c, .36), (*d, .36), (*d, .455), (*c, .455)], 'concrete', mul(t, .8))
            p.face([(*d, .36), (*c, .36), (*b, .36), (*a, .36)], 'concrete', mul(t, .6))
        for i, s in ((0, 1), (n, -1)):
            a, b = f(i, -1), f(i, 1)
            q = [(*b, .36), (*a, .36), (*a, .455), (*b, .455)]
            p.face(q if s > 0 else q[::-1], 'concrete', 'b39a80')
        for j, u in enumerate((-.55, .55)):
            p.spot(f'{name}-{j+1}', 'seat', u, -.04, .46)
        p.block(rect2(-L/2, .06, L/2, .22), 0, .46)


def tyre(p, x, y, tint, k):
    """Old tyre painted and used as a planter."""
    z, R, r, n, m = gz(p, x, y), .33, .13, 18, 8
    for i in range(n):
        a, b = 2*pi*i/n, 2*pi*(i+1)/n
        for j in range(m):
            q = []
            nn = []
            for t, u in ((a, j), (b, j), (b, j+1), (a, j+1)):
                v = 2*pi*u/m
                q.append((x+(R+r*cos(v))*cos(t), y+(R+r*cos(v))*sin(t), z+.1+.11*sin(v)))
                nn.append((cos(v)*cos(t), cos(v)*sin(t), sin(v)))
            p.face(q, 'paint', tint, normals=nn)
    p.face([(x+.24*cos(2*pi*i/10), y+.24*sin(2*pi*i/10), z+.14) for i in range(10)], 'forest_floor', 'e0d0c0')
    p.solid(Point(x, y).buffer(.45, 2), z-.1, z+.25)


def ginger(p, x, y, k, n=9, H=1.15, flowers=True):
    """Clump of ginger or canna: cane stems with broad pointed leaves, some red cones."""
    z0 = gz(p, x, y)
    for i in range(n):
        a, r = 2.4*i+k, .32*h01(k, i, 1)
        cx, cy = x+r*cos(a), y+r*sin(a)
        lx, ly, h = .22*cos(a), .22*sin(a), H*(.6+.5*h01(k, i, 2))
        p.tube([(cx, cy, z0-.05), (cx+lx, cy+ly, z0+h)], .012, 'fabric', '6d8a3e', 3)
        g = ('51763a', '618443', '436530')[(i+k) % 3]
        for j in range(6):
            t, b = .22+.15*j, a+pi*j+.5*h01(k, i, j)
            u, v = cos(b), sin(b)
            c = (cx+lx*t, cy+ly*t, z0+h*t)
            L, w = .42+.12*h01(k, i, j, 3), .06
            P = [(0, 0), (.45*L, -w), (L, 0), (.45*L, w)]
            f = [(c[0]+u*s-v*o, c[1]+v*s+u*o, c[2]+.9*s-1.35*s*s/L*.8) for s, o in P]
            p.face(f, 'fabric', g); p.face(f[::-1], 'fabric', mul(g, .72))
        if flowers and h01(k, i, 9) < .3:
            p.lathe([(.022, z0+h), (.04, z0+h+.05), (.025, z0+h+.13), (0, z0+h+.18)], 'fabric', 'c23a2c', 6, cx+lx, cy+ly)


def ball(p, x, y, r, k, tones, pot=True):
    """Clipped golden bush in a low concrete ring: leaves turned outwards over a dark core."""
    z = gz(p, x, y)+(.18 if pot else 0)
    if pot:
        p.lathe([(.42, z-.3), (.46, z), (.38, z), (.36, z-.06)], 'concrete', 'b3a77e', 14, x, y)
    cz = z+r*.8
    p.lathe([(.05, z-.02), (.6*r, z+.2*r), (.86*r, cz), (.6*r, cz+.6*r), (0, cz+.85*r)], 'fabric', mul(tones[0], .5), 12, x, y)
    for i in range(330):
        u = 1-2*(i+.5)/330
        a = 2.39996*i
        s = (1-u*u)**.5
        d = (s*cos(a), s*sin(a), u)
        if d[2] < -.75:
            continue
        rr = r*(.9+.16*h01(k, i))
        c = (x+d[0]*rr, y+d[1]*rr, cz+d[2]*rr*.95)
        e, f = (-sin(a), cos(a), 0), (-d[2]*cos(a), -d[2]*sin(a), s)
        t = 6.28*h01(k, i, 1)
        L, w = .085, .042
        A = tuple(e[q]*cos(t)+f[q]*sin(t)+.45*d[q] for q in range(3)); B = tuple(-e[q]*sin(t)+f[q]*cos(t) for q in range(3))
        P = [tuple(c[q]+A[q]*s1*L+B[q]*s2*w for q in range(3)) for s1, s2 in ((-1, 0), (0, -1), (1, 0), (0, 1))]
        g = tones[int(len(tones)*h01(k, i, 2))]
        p.face(P, 'fabric', g); p.face(P[::-1], 'fabric', mul(g, .8))
    p.solid(Point(x, y).buffer(r*.8, 2), z-.2, z+1.4*r)


@yard('meadow', (207.5, -159.5), 91, ranges=(140,), wear=.4)
def meadow(p):
    with p.at(*place.MEADOW_AT, 0, TURN):
        for i in range(44):                                 # edge blocks, loose near the road's bend and closer further on
            x = -12.3+i*.58+.16*h01(i, 1)
            if h01(i, 9) > .1:
                block(p, x, EDGE+.2*h01(i, 2), 26*(h01(i, 3)-.5)+(10 if i < 4 else 0), .82+.3*h01(i, 8), i)
        for i in range(9):
            block(p, -12.5+.1*h01(i, 21), EDGE+.75+i*.72, 90+16*(h01(i, 23)-.5), 1., i+70)
        for x, y in ((-10.9, EDGE+.5), (-7.4, EDGE+.55), (-3.9, EDGE+.55), (-.4, EDGE+.5), (3.1, EDGE+.45), (6.6, EDGE+.4)):
            bollard(p, x, y)
        # hanging name board: post with a brace, arm over the lawn, plank on two chains, readable from both sides
        x, y = -5.4, EDGE+1.1
        z = gz(p, x, y)
        with p.at(x, y, z, -90):
            g = '7d7364'
            p.box(-.045, .045, -.045, .045, -.3, 2.25, 'concrete', g, skip='b')
            p.box(-1.55, .12, -.035, .035, 2.12, 2.2, 'concrete', g)
            slab(p, [(-.5, 2.12), (-.05, 1.62), (-.05, 1.7), (-.42, 2.12)], -.025, .025, 'concrete', mul(g, .9))
            w, c = .52, -.98
            P = [(c-w+.08, 1.28), (c+w-.08, 1.28), (c+w, 1.36), (c+w, 1.86), (c+w-.08, 1.94), (c-w+.08, 1.94), (c-w, 1.86), (c-w, 1.36)]
            slab(p, P, -.03, .03, 'concrete', '9a8f7d')
            for u in (c-.36, c+.36):
                p.tube([(u, 0, 1.92), (u, 0, 2.14)], .009, 'metal', '4a4640', 4)
            p.sign('Meandering', c, -.055, 1.72, .84, .2, style='letters', fg='6b2f22'); p.sign('Meadows', c, -.055, 1.49, .66, .2, style='letters', fg='6b2f22')
            with p.at(c, 0, 0, 180):
                p.sign('Meandering', 0, -.055, 1.72, .84, .2, style='letters', fg='6b2f22'); p.sign('Meadows', 0, -.055, 1.49, .66, .2, style='letters', fg='6b2f22')
            p.block(rect2(-.08, -.08, .08, .08), -.2, 2.2)
        log_bench(p, -7.4, -1.5, 90+8, 'meadow-bench-1', 1); log_bench(p, -8.9, .5, 12, 'meadow-bench-2', 2, 2.)
        log_bench(p, 2.2, -.8, 6, 'meadow-bench-3', 3)
        for k, (x, y, c) in enumerate(((-10.6, -1.7, 'b0453f'), (-9.7, -2.5, '3f7fa8'), (.6, 1.6, 'd8b23c'))):
            tyre(p, x, y, c, k)
            ginger(p, x, y, k+3, 5, .7)
        gold, lime = ('c9b93a', 'a8b437', 'd9c65a', '8fa233'), ('86a83c', '6f9434', '9dbb4c')
        ball(p, -3.4, -2.2, .62, 1, gold); ball(p, -1.7, -2.5, .5, 2, gold); ball(p, 5.2, -1.9, .58, 3, lime); ball(p, 8.6, -2.2, .5, 4, gold)
        for k, (x, y) in enumerate(((-11.2, 1.6), (-10.2, 2.7), (-8.6, 3.1), (-6.6, 2.5), (-5., 3.1), (-3.2, 2.6), (-1.2, 3.), (1.4, 3.1), (3.6, 2.4), (5.8, 3.), (8., 2.4), (10.2, 2.9), (11.2, -.6))):
            ginger(p, x, y, k+20, 9 if k % 2 else 7, 1.05+.4*h01(k, 5))
        for k, (x, y) in enumerate(((-4.2, .8), (7.2, .4))):
            z = gz(p, x, y)
            fronds(p, x, y, z+.1, 1.1, k+4, 7, .5)
        p.spot('meadow-view', 'view', -12., -1.2, gz(p, -12., -1.2), deg=-12, label='Meandering Meadows')


HUT = (260.2, -157.8)


@piece('ridge-hut', (*HUT, -13.8), ranges=(110, 300, 900), group='hostels')
def ridge_hut(p, lod):
    """White guard cabin with a flat roof slab, wide windows and a counter shelf, facing the road."""
    dress(p, 92, .35, 1.2, .2, 'plaster')
    c = 'eceade'
    with p.at(0, 0, 0, 4):
        r = .95
        p.box(-r-.25, r+.25, -r-.35, r+.25, -.8, .12, 'concrete', 'aaa391', skip='b')
        p.box(-r, r, -r, r, .12, 1.02, 'plaster', c, skip='tb')
        for x in (-r, r-.12):
            for y in (-r, r-.12):
                p.box(x, x+.12, y, y+.12, 1.02, 2.2, 'plaster', c, skip='tb')
        p.box(-r, r, -r, r, 2.1, 2.3, 'plaster', c, skip='tb')
        p.box(-r-.35, r+.35, -r-.45, r+.35, 2.3, 2.42, 'concrete', 'd9d5c8')
        P = [(-r, -r), (r, -r), (r, r), (-r, r)]
        for k, (a, b) in enumerate(zip(P, P[1:]+P[:1])):
            with p.along(a, b) as L:
                p.face([(.12, .05, 1.02), (L-.12, .05, 1.02), (L-.12, .05, 2.1), (.12, .05, 2.1)], 'glass', '4a5a60', a=200)
                if lod == 0:
                    for u in (.12, L/2-.03, L-.18):
                        p.box(u, u+.06, .0, .05, 1.02, 2.1, 'metal', 'dfe2e0', skip='tbn')
                    if k == 3:
                        p.box(L/2-.4, L/2+.4, -.03, .02, .12, 2.1, 'wood', 'c9b5a2', skip='nb')
        if lod:
            return
        p.box(-.7, .7, -r-.22, -r, 1., 1.05, 'wood', 'cbb8a6', skip='n')
        p.sign('GUARD', 0, -r-.04, 2.2, .7, .13, style='painted', fg='27476f')
        p.light(0, -r-.25, 2.24, 'tube', 'fff2dc', .9)
        p.block(rect2(-r, -r, r, r), -.5, 2.5)
        # red and white barrier pole folded up beside it, and a stool
        x = 1.5
        p.tube([(x, -1.1, -.3), (x, -1.1, .95)], .06, 'metal', '4a5a50', 8)
        for k in range(7):
            p.tube([(x+.02*k, -1.1, 1.+.42*k), (x+.02*(k+1), -1.1, 1.42+.42*k)], .032, 'metal', ('c23b33', 'efece2')[k % 2], 6)
        p.block(Point(x, -1.1).buffer(.1, 1), -.2, 3)
