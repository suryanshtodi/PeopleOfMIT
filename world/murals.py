"""Painted boundary wall of the 4th Block beside the avenue north of the plaza (owner's photos 4268, 4269, 6763).

The wall, its pillars and stone footing follow the photos. The pictures are our own: night lake, hills with a hornbill, coastline,
monsoon, cycles, kites. No names, and none of the real murals is copied. Pictures are flat polygons: every shape is cut by the shapes
in front of it, so nothing overlaps and nothing flickers.
"""
from math import cos, hypot, pi, radians, sin
import shapely as sh
from shapely.affinity import rotate, scale as grow, translate
from shapely.geometry import LineString, Point, Polygon, box as rect2
from build import piece
from hostels import ALGAE, dress, gz, h01, mix, mul

A, B = (-7.32, 84.6), (1.02, 44.55)                         # north to south, so the painted side looks west over the road
PW, PH, POST = 6., 1.75, .7


class Art:
    """Pictures in wall metres: u to the right, v up. Add shapes from back to front."""

    def __init__(self, w=PW, h=PH, fine=True):
        self.w, self.h, self.fine, self.items, self.frame = w, h, fine, [], rect2(0, 0, w, h)

    def add(self, g, tint, small=False):
        if small and not self.fine:
            return
        g = sh.make_valid(g).intersection(self.frame)
        if not self.fine:
            g = g.simplify(.03)
        self.items.append((g, tint))

    def sky(self, *stops):
        """Vertical blend through (height, colour) stops, bottom to top."""
        n = 9 if self.fine else 3
        lo, hi = stops[0][0], stops[-1][0]

        def at(v):
            for (v0, c0), (v1, c1) in zip(stops, stops[1:]):
                if v <= v1:
                    return mix(c0, c1, (v-v0)/(v1-v0))
            return mix(stops[-1][1], stops[-1][1], 0)
        for k in range(n):
            a, b = lo+(hi-lo)*k/n, lo+(hi-lo)*(k+1)/n
            self.add(rect2(0, a, self.w, b), lambda u, v: at(v))

    def draw(self, p, x0, z0):
        cover = Polygon()
        for g, tint in reversed(self.items):
            vis = g.difference(cover)
            cover = cover.union(g)
            for part in sh.get_parts(vis):
                if part.geom_type != 'Polygon' or part.area < (4e-5 if self.fine else 4e-3):
                    continue
                for t in sh.constrained_delaunay_triangles(part).geoms:
                    q = list(sh.orient_polygons(t).exterior.coords)[:3]
                    c = [tint(*r) for r in q] if callable(tint) else tint
                    p.face([(x0+u, 0, z0+v) for u, v in q], 'plaster', c)


# ---- shapes ----
def ridge(w, base, amp, key, n=26, rough=.35):
    """Hill line from smooth noise, filled down to the bottom of the picture."""
    f = lambda u, m, k: (lambda i, t: h01(key, k, i)*(1-t)**2*(1+2*t)+h01(key, k, i+1)*t*t*(3-2*t))(int(u*m), u*m-int(u*m))
    top = [(w*i/n, base+amp*(f(i/n, 3.3, 1)*(1-rough)+f(i/n, 11.7, 2)*rough)) for i in range(n+1)]
    return Polygon([(0, -.1), (w, -.1), *reversed(top)])


def leafy(u0, u1, v, r, key, n=14):
    """Bumpy tree tops: a row of round crowns."""
    return sh.union_all([Point(u0+(u1-u0)*(i+.5*h01(key, i))/n, v+.35*r*h01(key, i, 1)).buffer(r*(.7+.6*h01(key, i, 2)), 4) for i in range(n)]+[rect2(u0, -.1, u1, v)])


def cloud(u, v, s, key):
    return sh.union_all([Point(u+s*(i-2.5)*.32, v+s*.1*h01(key, i)).buffer(s*(.16+.16*h01(key, i, 1)), 5) for i in range(6)]+[rect2(u-s*.75, v-s*.18, u+s*.75, v)])


def dash(u, v, L, t):
    return Polygon([(u-L/2, v), (u, v-t/2), (u+L/2, v), (u, v+t/2)])


def stroke(pts, w):
    return LineString(pts).buffer(w/2, quad_segs=3)


def taper(pts, w0, w1):
    """Brush stroke that gets thinner."""
    n = len(pts)
    L, R = [], []
    for i, (x, y) in enumerate(pts):
        a, b = pts[max(0, i-1)], pts[min(n-1, i+1)]
        d = hypot(b[0]-a[0], b[1]-a[1]) or 1
        w = (w0+(w1-w0)*i/(n-1))/2
        L.append((x-(b[1]-a[1])/d*w, y+(b[0]-a[0])/d*w)); R.append((x+(b[1]-a[1])/d*w, y-(b[0]-a[0])/d*w))
    return Polygon(L+R[::-1]).buffer(0)


def gull(u, v, s, tilt=0.):
    g = Polygon([(-1, .28), (-.55, .42), (-.12, .1), (0, .14), (.12, .1), (.55, .42), (1, .28), (.52, .26), (.1, -.06), (0, -.12), (-.1, -.06), (-.52, .26)])
    return translate(rotate(grow(g, s, s, origin=(0, 0)), tilt, origin=(0, 0)), u, v)


def palm(u, v, h, lean, key):
    """(trunk, crown) of a coconut palm."""
    pts = [(u+lean*t*t, v+h*t) for t in (0, .25, .5, .75, 1)]
    c = pts[-1]
    leaves = []
    for i in range(9):
        a = radians(-28+27*i+8*h01(key, i))
        L = h*(.42+.08*h01(key, i, 1))
        q = [(c[0]+cos(a)*L*t, c[1]+sin(a)*L*t*.75-.42*L*t*t) for t in (0, .33, .66, 1)]
        leaves.append(taper(q, .075*h, .012*h).union(taper(q[:3], .1*h, .05*h)))
    return taper(pts, .055*h, .03*h), sh.union_all(leaves)


def umbrella(u, v, s, tilt=0.):
    """(canopy panels, handle) with its tip at the top."""
    top = [(cos(pi*k/12)*s, sin(pi*k/12)*s*.72) for k in range(13)]
    edge = [(-s+2*s*(k+.5)/4, -.0) for k in range(4)]
    dome = Polygon(top+[(-s, 0)]).difference(sh.union_all([Point(x, -.045*s).buffer(s*.23, 5) for x, _ in edge]))
    ribs = [Polygon([(-s+2*s*k/4, 0), (-s+2*s*(k+1)/4, 0), (0, .74*s)]) for k in range(4)]
    f = lambda g: translate(rotate(g, tilt, origin=(0, 0)), u, v)
    return [f(dome.intersection(r)) for r in (Polygon([(-s*1.1, -.2), (-s*.5, -.2), (0, .8*s), (-s*1.1, .8*s)]), Polygon([(-s*.5, -.2), (0, -.2), (0, .8*s)]),
                                              Polygon([(0, -.2), (s*.5, -.2), (0, .8*s)]), Polygon([(s*.5, -.2), (s*1.1, -.2), (s*1.1, .8*s), (0, .8*s)]))], f(stroke([(0, .78*s), (0, -1.05*s)], .035*s))


def cycle(u, v, s, flip=1):
    """(tyres, spokes, frame, dark parts) of a campus cycle, wheels on v."""
    r = .34*s
    f = lambda g: translate(grow(g, flip, 1, origin=(0, 0)), u, v)
    a, b = (-.52*s, r), (.52*s, r)
    tyres = sh.union_all([Point(c).buffer(r, 12).difference(Point(c).buffer(r*.87, 12)) for c in (a, b)])
    spokes = sh.union_all([stroke([(c[0]-r*.86*cos(t), c[1]-r*.86*sin(t)), (c[0]+r*.86*cos(t), c[1]+r*.86*sin(t))], .012*s) for c in (a, b) for t in (0, pi/4, pi/2, 3*pi/4)])
    bb, seat, head = (-.06*s, r*.95), (-.2*s, .8*s), (.36*s, .82*s)
    frame = sh.union_all([stroke(q, .05*s) for q in ([a, bb], [a, seat], [bb, seat], [seat, head], [bb, (.38*s, .74*s)], [head, b])])
    dark = sh.union_all([stroke([(-.32*s, .88*s), (-.1*s, .87*s)], .075*s), stroke([(-.2*s, .8*s), (-.21*s, .87*s)], .04*s), stroke([head, (.33*s, .95*s), (.22*s, .97*s)], .04*s), Point(bb).buffer(.075*s, 5)])
    return [f(g) for g in (tyres, spokes, frame, dark)]


# ---- pictures ----
def night_lake(t):
    t.sky((0, '0c2f52'), (.7, '17618c'), (.86, '3f97b4'), (1.2, '1d5480'), (1.75, '0b2245'))
    for r, c in ((.42, '265f8b'), (.3, '4585a5')):
        t.add(Point(4.35, 1.38).buffer(r, 10), c)
    t.add(Point(4.35, 1.38).buffer(.19, 10), 'f7f3e2')
    for k in range(26):
        t.add(Point(6*h01(1, k), 1.15+.55*h01(2, k)).buffer(.008+.012*h01(3, k), 2), 'dbe9ef', True)
    t.add(leafy(0, 6, .93, .13, 5, 22).difference(rect2(-1, -1, 7, .8)), '1b6a5c')
    t.add(leafy(0, 2.7, 1.08, .2, 6, 9).difference(rect2(-1, -1, 7, .8)), '12503f')
    t.add(leafy(4.9, 6.1, 1.0, .2, 7, 5).difference(rect2(-1, -1, 7, .8)), '12503f')
    t.add(rect2(0, .55, 6, .8), lambda u, v: mix('0f3f68', '2b7fa6', (v-.55)/.25)); t.add(rect2(0, 0, 6, .55), lambda u, v: mix('0a2747', '0f3f68', v/.55))
    for k in range(46):                                      # ripples, and the moon's path
        v = .74*h01(4, k)**.8
        t.add(dash(6*h01(5, k), v, .25+.5*h01(6, k), .016+.018*h01(7, k)), ('2f86ad', '56a9c4', '1c5f8a')[k % 3], True)
    for k in range(15):
        v = .76-.05*k
        t.add(dash(4.35+.1*(h01(8, k)-.5), v, (.18+.02*k)*(.6+.8*h01(9, k)), .03), 'f1f3ea')
    t.add(Polygon([(0, 0), (0, .5), (.7, .42), (1.5, .22), (2.1, 0)]), '0e2a22')
    t.add(Polygon([(0, .5), (.7, .42), (1.5, .22), (2.1, 0), (1.9, 0), (1.3, .19), (.6, .36), (0, .44)]), 'c4b44e')
    for k in range(13):                                      # reeds
        u = .1+.13*k
        q = [(u+.12*(h01(10, k)-.4)*s*s*2, .1+(.5+.55*h01(11, k))*s) for s in (0, .4, .75, 1)]
        t.add(taper(q, .035, .006), ('3f8f5c', '66b06b', '2b6f49')[k % 3])
        if k % 4 == 1:
            t.add(taper([(q[-1][0]-.01, q[-1][1]-.03), (q[-1][0], q[-1][1]+.16)], .05, .04), '7a4a2c')
    for u, v, r in ((2.75, .2, .2), (3.2, .34, .15), (2.35, .38, .12), (4.95, .16, .22), (5.45, .33, .16)):
        pad = grow(Point(u, v).buffer(r, 7), 1, .42).difference(Polygon([(u, v), (u+r*1.2, v+.02), (u+r*1.1, v+.12)]))
        t.add(pad, '7dbb58'); t.add(grow(pad, .72, .66), '9bd06f', True)
    for u, v in ((3.02, .42), (5.12, .27)):                  # lotus flowers
        for a, c in ((-52, 'd9648f'), (52, 'd9648f'), (-26, 'ec8db0'), (26, 'ec8db0'), (0, 'f8bdd0')):
            t.add(translate(rotate(Polygon([(-.05, .05), (0, 0), (.05, .05), (0, .2)]), a, origin=(0, 0)), u, v), c)
    # kingfisher on a branch
    t.add(taper([(6.1, 1.32), (5.6, 1.2), (5.05, 1.16), (4.72, 1.08)], .08, .03), '4a3326')
    body = Polygon([(5.02, 1.18), (4.98, 1.34), (5.05, 1.5), (5.2, 1.55), (5.32, 1.46), (5.36, 1.3), (5.42, 1.1), (5.3, 1.12), (5.18, 1.14)])
    t.add(taper([(5.33, 1.2), (5.42, 1.02), (5.47, .86)], .1, .06), '1a5fa0')
    t.add(body, 'e8873a')
    t.add(Polygon([(5.16, 1.5), (5.3, 1.48), (5.37, 1.3), (5.43, 1.08), (5.3, 1.12), (5.17, 1.26)]), '2087cc')
    t.add(Point(5.08, 1.53).buffer(.11, 7), '2087cc'); t.add(Polygon([(5.02, 1.45), (5.16, 1.46), (5.14, 1.36), (5.04, 1.35)]), 'f4efe0')
    t.add(Polygon([(5.0, 1.56), (4.68, 1.5), (4.99, 1.49)]), '23282c'); t.add(Point(5.05, 1.555).buffer(.018, 4), '101316', True)


def hills(t):
    t.sky((.3, 'fbd27a'), (.7, 'f6a24c'), (1.15, 'dc5a3a'), (1.75, '53204a'))
    for r, c in ((.62, 'f8b255'), (.5, 'fbc867')):
        t.add(Point(4.1, .92).buffer(r, 12), c)
    t.add(Point(4.1, .92).buffer(.37, 12), 'fff0b8')
    for k, (u, v, s) in enumerate(((1.1, 1.42, .5), (5.5, 1.5, .42), (2.9, 1.62, .36))):
        t.add(cloud(u, v, s, k+3), ('8f3650', 'a8434c', '7a2d4f')[k])
    for k, (b, a, c) in enumerate(((.62, .5, 'c2638a'), (.45, .5, '8f4f96'), (.3, .42, '5d4596'), (.12, .4, '35377f'), (-.05, .32, '1c2557'))):
        g = ridge(6, b, a, 40+k)
        t.add(g, c)
        if k in (1, 2, 3):                                   # light on the ridge line
            t.add(g.difference(translate(g, .05, -.035)), mix(c, 'ffd9a0', .35), True)
    for k in range(11):                                      # a line of birds going home
        t.add(gull(4.4+.24*k-.02*k*k, 1.52-.05*abs(k-4)-.02*k, .055+.02*h01(k, 2), -8+5*k), '2c1a3a', True)
    for k in range(7):
        t.add(leafy(.1+.9*k, .55+.9*k, .1, .1, 60+k, 3), '141b42', True)
    # great hornbill in flight
    o = (1.75, .98)
    f = lambda pts: translate(grow(Polygon(pts), 1., 1., origin=(0, 0)), *o)
    ink, bone, sun = '17161f', 'f6ecd0', 'f3b52c'
    t.add(f([(-.62, .02), (-1.15, -.1), (-1.2, .02), (-1.12, .1), (-.6, .14)]), bone); t.add(f([(-.86, -.035), (-.99, -.066), (-1., .105), (-.86, .115)]), ink)
    t.add(f([(-.1, .08), (-.55, .58), (-.92, .72), (-.8, .56), (-.98, .54), (-.74, .4), (-.86, .33), (-.55, .2), (-.5, .05)]), ink)
    t.add(f([(-.3, .3), (-.62, .53), (-.72, .47), (-.4, .22)]), bone)
    t.add(f([(-.66, .02), (-.2, -.1), (.3, -.06), (.5, .06), (.44, .2), (.1, .2), (-.3, .16)]), ink)
    t.add(f([(.28, -.05), (.52, .06), (.66, .1), (.62, .24), (.46, .2), (.3, .14)]), 'f2d98c')
    t.add(f([(.08, .1), (.5, .5), (.42, .74), (.3, .62), (.24, .78), (.08, .56), (-.02, .64), (-.14, .4), (-.24, .12)]), '23222e')
    t.add(f([(.0, .36), (.3, .5), (.26, .6), (-.05, .46)]), bone)
    t.add(translate(Point(.68, .19).buffer(.105, 7), *o), ink)
    t.add(f([(.74, .24), (.98, .22), (1.18, .06), (1.0, .1), (.74, .12)]), sun); t.add(f([(.74, .115), (1.02, .085), (.95, .03), (.74, .07)]), 'e0932a')
    t.add(f([(.64, .28), (.76, .35), (.95, .3), (.98, .225), (.72, .245)]), 'f7cf53')
    t.add(translate(Point(.7, .2).buffer(.02, 4), *o), 'f3e9e0')


def coast(t):
    t.sky((.7, 'ffd3b5'), (.95, 'f6a2a8'), (1.3, 'b887c9'), (1.75, '5b63b4'))
    t.add(Point(2.6, .86).buffer(.3, 12), 'fff1c9')
    for k, (u, v, s) in enumerate(((.9, 1.5, .55), (4., 1.45, .6), (5.4, 1.2, .35))):
        t.add(cloud(u, v, s, k+13), ('f7c3c9', 'e6b0d2', 'f9d5cd')[k])
    t.add(ridge(6, .72, .2, 71).intersection(rect2(3.7, 0, 5.2, 2)), '6a5a9c')
    t.add(rect2(0, 0, 6, .8), lambda u, v: mix('1f5f9e', '64a8cf', v/.8))
    for k in range(9):
        t.add(dash(2.6+.12*(h01(k, 91)-.5), .78-.035*k, .5-.03*k, .026), 'fff1c9')
    # rows of rolling waves
    for j, (v, c, crest) in enumerate(((.55, '3d86bd', 'bfe0ea'), (.38, '2f66a8', 'dfeef2'), (.2, '2a4690', 'f3f3ec'))):
        r, d = .16+.03*j, .33+.05*j
        n = int(6/d)+2
        w = [Point(-.2+d*i+.1*j, v-r*.35).buffer(r, 6) for i in range(n)]
        t.add(sh.union_all(w+[rect2(0, -.1, 6, v-r*.35)]), c)
        for i in range(n):
            u = -.2+d*i+.1*j
            t.add(Point(u, v-r*.35).buffer(r*.97, 6).difference(Point(u-.035, v-r*.35-.05).buffer(r*.97, 6)), crest, i % 1 == 0)
    # headland with a lighthouse
    t.add(Polygon([(4.2, 0), (4.35, .34), (4.7, .55), (5.3, .66), (6, .72), (6, 0)]), '4a3b52'); t.add(Polygon([(4.7, .55), (5.3, .66), (6, .72), (6, .6), (5.3, .53), (4.8, .44)]), '6f9a57')
    x = 5.35
    W = lambda v: .15-.05*(v-.62)/.78
    for k in range(6):
        a, b = .62+.13*k, .62+.13*(k+1)
        t.add(Polygon([(x-W(a), a), (x+W(a), a), (x+W(b), b), (x-W(b), b)]), ('f7f2e6', 'd0433d')[k % 2])
    t.add(rect2(x-.13, 1.4, x+.13, 1.43), '33323f'); t.add(rect2(x-.07, 1.43, x+.07, 1.54), 'ffe58a'); t.add(Polygon([(x-.1, 1.54), (x+.1, 1.54), (x, 1.63)]), 'b23a38')
    t.add(Polygon([(x-.07, 1.45), (x-.07, 1.52), (3.6, 1.66), (3.6, 1.42)]), 'fbd9b0', True)
    # two painted fishing boats
    for u, v, s, c in ((1.95, .5, 1., 'd8483f'), (3.25, .36, 1.25, '2f8f86')):
        t.add(translate(grow(Polygon([(-.42, .16), (-.3, 0), (.3, 0), (.46, .2), (.3, .13), (-.3, .11)]), s, s, origin=(0, 0)), u, v), c)
        t.add(translate(grow(Polygon([(-.38, .11), (-.3, .06), (.35, .07), (.4, .13), (.3, .1), (-.3, .08)]), s, s, origin=(0, 0)), u, v), 'f7e7b8')
        t.add(translate(grow(rect2(-.12, .12, .1, .3), s, s, origin=(0, 0)), u, v), 'f3f0e2'); t.add(translate(grow(rect2(-.16, .3, .14, .34), s, s, origin=(0, 0)), u, v), 'e8a93a')
        t.add(translate(grow(stroke([(.16, .12), (.17, .55)], .022), s, s, origin=(0, 0)), u, v), '4b3830'); t.add(translate(grow(Polygon([(.17, .54), (.36, .48), (.17, .43)]), s, s, origin=(0, 0)), u, v), 'f0b429')
    t.add(Polygon([(0, 0), (0, .36), (.5, .3), (1.1, .14), (1.4, 0)]), 'ecc98d')
    for u, h, lean, k in ((.3, 1.05, .3, 1), (.72, .82, .28, 2), (.1, .75, -.2, 3)):
        a, b = palm(u, .2, h, lean, k)
        t.add(a, '6b4634'); t.add(b, ('1f6d57', '2b8463', '17584a')[k % 3])
    for k in range(6):
        t.add(gull(1.6+.45*k, 1.28+.16*sin(k*1.7), .07, 12*sin(k)), 'fbf7ee', True)


def monsoon(t):
    t.sky((.25, 'a9c7bd'), (.8, '6d9aa6'), (1.3, '3d6a86'), (1.75, '20374f'))
    t.add(leafy(0, 6, .72, .16, 81, 17), '4f8476'); t.add(leafy(0, 6, .52, .15, 82, 15), '2f6659')
    for k in range(9):
        t.add(cloud(.35+.68*k, 1.55+.1*h01(k, 83), .75, 84+k), ('2b4763', '34546f', '243c56')[k % 3])
    # a stretch of lit windows under the trees
    t.add(rect2(3.2, .42, 5.9, .86), 'c9b592'); t.add(Polygon([(3.05, .86), (6.05, .86), (5.75, 1.02), (3.35, 1.02)]), '8e4a39')
    for k in range(6):
        t.add(rect2(3.35+.42*k, .54, 3.6+.42*k, .76), 'ffd98a')
    t.add(rect2(0, 0, 6, .42), lambda u, v: mix('27414f', '5e8791', v/.42))
    for k in range(34):                                      # wet road: long glints
        t.add(dash(6*h01(k, 95), .4*h01(k, 96), .3+.4*h01(k, 97), .016), ('86aeb2', '46707d', 'ffdf9c')[k % 3], True)
    for k, (u, v, s, c, d) in enumerate(((.62, .82, .33, 'd8413d', 'a92d30'), (1.42, .96, .37, 'f1b32f', 'cf8d1f'), (2.3, .84, .34, '2f7fc0', '1f5b95'), (3.05, 1.0, .36, 'e86f9b', 'bd4a78'),
                                         (3.95, .84, .33, '4aa564', '2f7d49'), (4.75, .98, .37, 'f4efe2', 'c9c2b2'), (5.5, .84, .33, '7a57b0', '573c86'))):
        cloak = Polygon([(u-.15, v-.62), (u-.13, v-.28), (u-.06, v-.16), (u+.06, v-.16), (u+.13, v-.28), (u+.15, v-.62)])
        for s2 in (-.07, .05):
            t.add(rect2(u+s2-.025, v-.78, u+s2+.035, v-.6), '2a2f3a')
        t.add(cloak, mix(d, '23303c', .45)); t.add(Point(u, v-.1).buffer(.075, 5), '3a2a26')
        ps, h = umbrella(u, v-.02, s, (-7, 5, -4, 6, -5, 4, 7)[k])
        t.add(h, '2c2a2c', True)
        for q, g in enumerate(ps):
            t.add(g, (c, d, c, d)[q])
        t.add(grow(Polygon([(u-s, 0), (u+s, 0), (u+.5*s, .12), (u-.5*s, .12)]), .9, 1), mix(c, '3f6470', .55), True)
    for k in range(70):                                      # slanting rain
        u, v, L = 6.4*h01(k, 87)-.1, 1.7*h01(k, 88), .14+.2*h01(k, 89)
        t.add(taper([(u, v), (u-.22*L, v-L)], .012, .004), 'dcebee', True)


def cycles(t):
    t.sky((.3, 'f7e9b4'), (.9, 'cfe6c4'), (1.75, '7fc0c4'))
    # the plaza's colonnade behind
    for a, b, c in ((.5, .62, 'efe6d2'), (1.17, 1.3, 'fbf6e8'), (1.3, 1.35, 'b9aa90')):
        t.add(rect2(.6, a, 5.4, b), c)
    for k in range(9):
        u = .75+.56*k
        t.add(rect2(u-.07, .6, u+.07, 1.17), 'f7f0e0'); t.add(rect2(u-.02, .6, u+.02, 1.17), 'dcd2bc', True); t.add(rect2(u-.11, 1.1, u+.11, 1.17), 'e9dfc8')
    t.add(ridge(6, .42, .1, 101, rough=.2), '8bbd6a'); t.add(rect2(0, 0, 6, .36), lambda u, v: mix('b9826a', 'd29f80', v/.36))
    for k in range(16):
        t.add(dash(6*h01(k, 103), .33*h01(k, 104), .5, .014), '9c6a55', True)
    # rain trees left and right, with pink flowers
    for u, lean, k in ((.25, .35, 1), (5.8, -.45, 2)):
        t.add(taper([(u, .2), (u+.1*lean, .7), (u+lean*.5, 1.15), (u+lean, 1.5)], .22, .08), '5e4332')
        t.add(taper([(u+.1*lean, .75), (u-lean*.4, 1.2), (u-lean*.7, 1.5)], .1, .05), '5e4332')
        for j, (c, r) in enumerate((('2c7a4c', .34), ('3f9459', .27), ('62b06a', .18))):
            t.add(sh.union_all([Point(u+lean*.9*(h01(k, j, i)*2.6-.9), 1.42+.3*h01(k, j, i, 1)+.05*j).buffer(r*(.6+.6*h01(k, j, i, 2)), 5) for i in range(8)]), c)
        for i in range(22):
            t.add(Point(u+lean*.9*(h01(k, i, 7)*2.6-.9), 1.3+.42*h01(k, i, 8)).buffer(.022, 3), 'f38fb0', True)
    # festoon bulbs
    for s0, s1 in ((.7, 2.4), (2.4, 4.), (4., 5.4)):
        q = [(s0+(s1-s0)*i/12, 1.62-.16*sin(pi*i/12)) for i in range(13)]
        t.add(stroke(q, .012), '33302e', True)
        for u, v in q[1:-1:2]:
            t.add(Point(u, v-.04).buffer(.032, 4), 'fff2b0')
    for u, s, c, f in ((1.2, .95, 'd23f3a', 1), (2.42, 1., 'f0b22c', 1), (3.66, .95, '2f74b8', -1), (4.88, .92, '3b9a62', 1)):
        g = cycle(u, .1, s, f)
        t.add(grow(rect2(u-.8*s, .06, u+.8*s, .11), 1, 1), 'a87560', True)
        for part, col, small in zip((g[1], g[0], g[2], g[3]), ('9a9a98', '26262a', c, '2a2628'), (True, False, False, False)):
            t.add(part, col, small)
    b = Polygon([(2.72, .78), (3.02, .78), (2.98, .6), (2.76, .6)])     # a basket of flowers on the yellow one
    t.add(sh.union_all([Point(2.76+.06*i, .82+.03*(i % 2)).buffer(.045, 4) for i in range(5)]), 'e4577e'); t.add(b, 'b98a55')


def kites(t):
    t.sky((0, '2a9bb0'), (.8, '7ecbc6'), (1.75, 'f6ecc8'))
    bands = ('c8372f', 'f6efdf', '1f2f63', 'ef8b2f', '2f6fb4', 'f6efdf', 'c8372f')
    for k, c in enumerate(bands):                             # ribbons of wind
        top = lambda u, k=k: 1.02-.14*k+.2*sin(u*1.15+.45*k)+.09*sin(u*2.6+k)
        n = 40 if t.fine else 14
        t.add(Polygon([(0, -.1), (6, -.1), *[(6*i/n, top(6*i/n)) for i in range(n, -1, -1)]]), c)
    for u, v, s, a, c, d in ((.95, 1.35, .3, 18, 'c8372f', 'f3b233'), (2.35, 1.5, .22, -14, '23366f', 'ef8b2f'), (3.6, 1.3, .32, 10, 'f3b233', '2f6fb4'), (4.9, 1.48, .24, -20, '2f8f70', 'f6efdf'), (5.55, 1.05, .28, 14, 'e4577e', '23366f')):
        f = lambda g: translate(rotate(g, a, origin=(0, 0)), u, v)
        tail = [(u-.02*k*s*a/8+.05*sin(k*1.3), v-s-.07*k) for k in range(8)]
        t.add(stroke(tail, .014), '3a2c2c', True)
        for k in (2, 4, 6):
            q = tail[k]
            t.add(Polygon([(q[0]-.05, q[1]+.03), (q[0]+.05, q[1]-.03), (q[0]+.05, q[1]+.03), (q[0]-.05, q[1]-.03)]).buffer(0), d, True)
        for k, tri in enumerate((((0, s), (-.72*s, .1*s), (0, .1*s)), ((0, s), (.72*s, .1*s), (0, .1*s)), ((-.72*s, .1*s), (0, -s), (0, .1*s)), ((.72*s, .1*s), (0, -s), (0, .1*s)))):
            t.add(f(Polygon(tri)), (c, d, d, c)[k])
    for k in range(7):
        t.add(gull(.4+.85*k, 1.62-.1*(k % 3), .05, 9*(k % 3-1)), '2b3550', True)


PICTURES = (night_lake, hills, coast, monsoon, cycles, kites)
DARK = ('113c37', '17181c', '1c2a4f', '17181c', '4a1f2c', '113c37', '17181c')


def hand(u, v, s, a, m):
    """White print of a hand."""
    g = [Polygon([(-.4, .42), (-.42, 0), (-.3, -.42), (.12, -.5), (.36, -.3), (.44, .1), (.36, .46)]).buffer(.04, 3)]
    for x, y, d, L in ((-.4, .52, 20, .55), (-.15, .6, 7, .74), (.11, .6, -5, .72), (.35, .5, -18, .58), (.48, -.06, -62, .58)):   # fingers, a gap to the palm like a print
        g.append(translate(rotate(Polygon([(-.085, .06), (.085, .06), (.075, L), (0, L+.08), (-.075, L)]).buffer(.012, 2), d, origin=(0, 0)), x, y))
    return translate(rotate(grow(sh.union_all(g), s*m, s, origin=(0, 0)), a, origin=(0, 0)), u, v)


@piece('b4-mural', (-3.2, 64.6), ranges=(75, 210, 600), group='hostels')
def mural(p, lod):
    dress(p, 44, .5, 1.4, .3)
    with p.at(*(-v for v in p.origin)), p.along(A, B) as L:
        n = len(PICTURES)
        post = (L-n*PW)/(n+1)
        lv = [max(gz(p, post/2+k*(PW+post), y) for y in (-.3, .3)) for k in range(n+1)]     # ground at the pillars
        back = lambda x: gz(p, x, 1.1)
        for k in range(n+1):
            x0 = k*(PW+post)
            z = max(lv[max(0, k-1)], lv[k])
            top = z+.42+PH+.06
            c = DARK[k]
            p.box(x0, x0+post, -.17, .17, z+.22, top, 'plaster', c, skip='b', top=('concrete', mix(c, ALGAE, .5)))
            p.box(x0-.02, x0+post+.02, -.2, .2, min(z, back(x0))-.5, z+.24, 'granite', '9d9a93', skip='b')
            p.solid(rect2(x0, -.18, x0+post, .18), z-1.5, top)
            if lod == 0:
                t = Art(post, PH, True)
                for j in range(5):
                    t.add(hand(post*(.32 if (j+k) % 2 else .68), .2+.33*j, .115, 24*(h01(k, j)-.5), 1 if (j+k) % 2 else -1), 'eef0ea')
                with p.at(0, -.174):
                    t.draw(p, x0, z+.42)
        for k, pic in enumerate(PICTURES):
            x0, x1 = post+k*(PW+post), (k+1)*(PW+post)
            z = max(lv[k], lv[k+1])
            top = z+.42+PH
            # rough granite footing, dark ledge, then the picture
            p.box(x0, x1, -.16, .16, min(back(x0), back(x1), z)-.5, z+.24, 'concrete', '6f6c66', skip='b')
            if lod == 0:
                x = x0
                j = 0
                while x < x1-.05:
                    w = min(.3+.16*h01(k, j), x1-x)
                    g = mul('c3bfb6', .74+.36*h01(k, j, 1))
                    p.box(x+.012, x+w-.012, -.18-.03*h01(k, j, 2), -.15, z-.12, z+.22, 'granite', g, skip='nb')
                    x += w; j += 1
            p.box(x0, x1, -.19, .16, z+.24, z+.42, 'plaster', '1c1c20', skip='b')
            t = Art(fine=lod == 0)
            if lod < 2:
                pic(t)
            else:
                t.sky(*{0: ((0, '12466e'), (1.75, '123a5e')), 1: ((0, '39407f'), (1.75, 'b0523f')), 2: ((0, '2f66a8'), (1.75, 'a884c0')), 3: ((0, '45707a'), (1.75, '2f506a')),
                        4: ((0, 'b98a70'), (1.75, '7fb898')), 5: ((0, '7a5a68'), (1.75, 'a8c8b8'))}[k])
            t.draw(p, x0, z+.42) if lod else None
            if lod == 0:
                with p.at(0, -.1):
                    t.draw(p, x0, z+.42)
            for y0, y1, m, c in ((-.1 if lod == 0 else 0., .1, 'concrete', '6a675f'),):
                p.face([(x0, y0, top), (x1, y0, top), (x1, y1, top), (x0, y1, top)], m, c)
            p.skin((x1, .1), (x0, .1), z-1., top, tint='d8d3c4', step=2, key=k)
            p.solid(rect2(x0, -.17, x1, .17), z-1.5, top)
        # plain return wall to the gate of Block 3
    with p.at(*(-v for v in p.origin)):
        a, b = (-7.05, 84.75), (-1.75, 85.45)
        with p.along(a, b) as L:
            z = max(gz(p, 0, 0), gz(p, L, 0))
            for q0, q1 in (((.1, -.1), (L, -.1)), ((L, .1), (.1, .1))):
                p.skin(q0, q1, z-1.2, z+1.9, tint='ddd8cb', step=1.6, key=9)
            p.face([(.1, -.1, z+1.9), (L, -.1, z+1.9), (L, .1, z+1.9), (.1, .1, z+1.9)], 'concrete', '8a867a')
            p.solid(rect2(.1, -.12, L, .12), z-1.2, z+1.9)
        if lod == 0:
            u = ((B[0]-A[0])/40.9, (B[1]-A[1])/40.9)
            p.spot('mural-view', 'view', A[0]+u[0]*17-1.9, A[1]+u[1]*17-.4, gz(p, A[0]+u[0]*17-1.9, A[1]+u[1]*17-.4), deg=11.8, label='4th Block murals')
