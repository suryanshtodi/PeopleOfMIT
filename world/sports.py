"""MIT Sports Park (track, football, hockey, cricket, courts, stand, mural) and the older sports grounds.

Park frame: x = u (towards the south end), y = v (towards the east side), centre of the track at (90, -392).
Campus position of a park point: place.park(u, v). The track plane is 1.45, the hockey side 3.95, cricket 3.35, courts 1.25.
Runners go anticlockwise; the finish is at the south end of the straight in front of the stand (u = H, v < 0).
"""
from math import acos, atan2, cos, degrees, hypot, pi, radians, sin, sqrt
import random
import shapely as sh
import shapely.affinity
from shapely.geometry import LineString, Point, Polygon, box as rect2
from build import piece
import place
from academic import bench, campus, curtain, dist, edges, gable, glassdoor, gz, mix, pot, solid, tubelight
from workshops import leaf, roller
from techshop import gz2, hedge, lamp, vface, woodwin

H, R0, LANE = 42.195, 36.5, 1.22
R8 = R0+8*LANE
LINE, YELLOW, GREENM = 'f3f2ec', 'e8c22e', '4fae5b'
Z0 = .045                                               # surfaces lie this far above the levelled ground
BASE, LIFT, MARK = (.02, .06, .22), (Z0, .12, .45), (Z0+.012, .18, .62)   # by level of detail: far away the depth buffer needs wider gaps


def lay(p, *parts):
    """Painted areas from bottom to top as (area, height, mat, tint). Near: thin layers. Far: cut out of each other at one height."""
    for i, (area, z, mat, tint) in enumerate(parts):
        if p.lod:
            above = [q[0] for q in parts[i+1:]]
            area, z = area.difference(sh.union_all(above)) if above else area, LIFT[p.lod]
        if not area.is_empty:
            p.flat(area, z, mat, tint)




def on(p):
    """Park frame inside a piece placed anywhere."""
    return p.at(90-p.origin[0], -392-p.origin[1], 0, -67.5)


def back(p, u, v, z=0.):
    """Frame whose outside (-y) looks to the track side (+v); x runs towards the north end."""
    return p.at(u, v, z, 180)


# ---- painted lines -------------------------------------------------------------------------------
def seg(p, a, b, w, z, tint=LINE, mat='paint'):
    L = dist(a, b) or 1
    nx, ny = -(b[1]-a[1])/L*w/2, (b[0]-a[0])/L*w/2
    p.face([(a[0]-nx, a[1]-ny, z), (b[0]-nx, b[1]-ny, z), (b[0]+nx, b[1]+ny, z), (a[0]+nx, a[1]+ny, z)], mat, tint)


def path(p, pts, w, z, tint=LINE, mat='paint', closed=False):
    """Flat ribbon with mitred corners along a path."""
    n, out = len(pts), []
    for i, q in enumerate(pts):
        a = pts[i-1] if i or closed else None
        b = pts[(i+1) % n] if i < n-1 or closed else None
        d = []
        for s, t in ((a, q), (q, b)):
            if s and t:
                L = dist(s, t) or 1
                d.append((-(t[1]-s[1])/L, (t[0]-s[0])/L))
        m = (sum(k[0] for k in d), sum(k[1] for k in d))
        k = 2/(m[0]**2+m[1]**2) if len(d) == 2 else 1
        out.append((m[0]*k*w/2, m[1]*k*w/2))
    for i in range(n if closed else n-1):
        j = (i+1) % n
        a, b, s, t = pts[i], pts[j], out[i], out[j]
        p.face([(a[0]-s[0], a[1]-s[1], z), (b[0]-t[0], b[1]-t[1], z), (b[0]+t[0], b[1]+t[1], z), (a[0]+s[0], a[1]+s[1], z)], mat, tint)


def ring(cx, cy, r, a0=0., a1=360., n=None, lod=0):
    n = n or max(8, int(abs(a1-a0)/360*(22+10*sqrt(r))/(1+lod)))
    return [(cx+r*cos(radians(a0+(a1-a0)*k/n)), cy+r*sin(radians(a0+(a1-a0)*k/n))) for k in range(n+1)]


def rectline(p, x0, x1, y0, y1, w, z, tint=LINE):
    path(p, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], w, z, tint, closed=True)


DIGITS = {'0': 'abcdef', '1': 'bc', '2': 'abged', '3': 'abgcd', '4': 'fgbc', '5': 'afgcd', '6': 'afgedc', '7': 'abc', '8': 'abcdefg', '9': 'abcdfg'}


def digit(p, d, x, y, deg, h, z, w=.1, tint=LINE):
    """Painted lane number, upright for somebody who looks along deg (0 = +u)."""
    s, t = h*.5, h
    S = {'a': ((0, t), (s, t)), 'b': ((s, t), (s, t/2)), 'c': ((s, t/2), (s, 0)), 'd': ((0, 0), (s, 0)), 'e': ((0, 0), (0, t/2)), 'f': ((0, t/2), (0, t)), 'g': ((0, t/2), (s, t/2))}
    c, q = cos(radians(deg)), sin(radians(deg))
    for k in DIGITS[d]:
        a, b = [(x+(m-t/2)*c+(n-s/2)*q, y+(m-t/2)*q-(n-s/2)*c) for n, m in S[k]]
        L = dist(a, b)
        e = ((b[0]-a[0])/L*w/2, (b[1]-a[1])/L*w/2)
        seg(p, (a[0]-e[0], a[1]-e[1]), (b[0]+e[0], b[1]+e[1]), w, z, tint)


# ---- running track ---------------------------------------------------------------------------------
def stad(r, n=24):
    return LineString([(-H, 0), (H, 0)]).buffer(r, quad_segs=n)


def ovalpts(r, n=48):
    """Anticlockwise closed line of a lane edge, straights not divided."""
    return [(H+r*cos(-pi/2+pi*k/n), r*sin(-pi/2+pi*k/n)) for k in range(n+1)]+[(-H+r*cos(pi/2+pi*k/n), r*sin(pi/2+pi*k/n)) for k in range(n+1)]


def run_radius(k):
    """Radius on which lane k (0 to 7) is measured."""
    return R0+k*LANE+(.3 if k == 0 else .2)


def lap(k):
    return 2*pi*run_radius(k)+4*H


def along_lane(k, s, r):
    """Point at drawing radius r, s metres after the finish measured on lane k."""
    q = run_radius(k)
    s %= lap(k)
    if s < pi*q:
        t = -pi/2+s/q
        return H+r*cos(t), r*sin(t)
    s -= pi*q
    if s < 2*H:
        return H-s, r
    s -= 2*H
    if s < pi*q:
        t = pi/2+s/q
        return -H+r*cos(t), r*sin(t)
    return -H+s-pi*q, -r


def lane_mark(p, k, s, w, z, tint=LINE, part=(0., 1.)):
    a = R0+k*LANE
    seg(p, along_lane(k, s, a+part[0]*LANE+.02), along_lane(k, s, a+part[1]*LANE-.02), w, z, tint)


TURF = stad(36.15).intersection(rect2(-57.25, -35.6, 57.25, 35.6))


@piece('park-track', (90., -392., 1.45), (190, 560, 2600))
def track(p, lod):
    n = (24, 12, 6)[lod]
    z, zl = LIFT[lod], MARK[lod]
    with on(p):
        turf = stad(36.15, n).intersection(rect2(-57.25, -35.6, 57.25, 35.6))
        lanes = stad(R8+.12, n).union(rect2(-71, -R8-.12, 69, -R0))
        p.flat(lanes.difference(stad(R0, n)), z, 'track', 'ffffff')
        p.flat(stad(R0, n).difference(turf), z, 'track', 'ffeee4')
        p.flat(turf, z+.005 if lod == 0 else z, 'turf', 'ffffff')
        if lod == 0:                                                     # soft edge so that nothing floats above the paving
            rim = sh.orient_polygons(lanes).exterior.coords
            for a, b in zip(rim, rim[1:]):
                p.quad((*a, -.02), (*b, -.02), (*b, z), (*a, z), 'paint', 'e9e6de')
            p.walk(stad(R8, 8).union(rect2(-71, -R8, 69, -R0)).simplify(.05), Z0)
        if lod == 2:
            path(p, ovalpts(R0+4*LANE, 8), 1.2, z+.05, 'c9786a', 'track', closed=True)
            return
        m = 48 if lod == 0 else 20
        for k in range(9):
            r = R0+k*LANE+.025
            path(p, ovalpts(r, m), .05 if lod == 0 else .1, zl, closed=True)
            for a, b in ((-71, -H), (H, 69)):
                seg(p, (a, -r), (b, -r), .05 if lod == 0 else .1, zl)
        football(p, zl+.004, lod)
        field_ends(p, zl, lod)
        jumps(p, zl, lod)
        if lod:
            seg(p, (H, -R8), (H, -R0), .15, zl)
            return
        # finish, starts, staggers and relay zones
        for k in range(8):
            a = R0+k*LANE
            for u, w in ((H, .05), (H-100, .05), (H-110, .05)):
                seg(p, (u, -a-LANE), (u, -a), w, zl+.002)
            for u in (H+.9, H-100-1.0, H-110-1.0):
                digit(p, str(k+1), u, -a-LANE/2, 0, .78, zl+.002, .09)
            lane_mark(p, k, lap(k)-400, .05, zl+.002)
            lane_mark(p, k, lap(k)-200, .05, zl+.002)
            lane_mark(p, k, pi*(run_radius(k)-run_radius(0)), .05, zl+.002, GREENM)
            for d in (300, 200, 100):
                for e in (-20, 10):
                    lane_mark(p, k, lap(k)-d+e, .05, zl+.002, YELLOW)
                lane_mark(p, k, lap(k)-d, .05, zl+.002, YELLOW, (.36, .64))
            q = along_lane(k, lap(k)-400-.95, a+LANE/2)
            digit(p, str(k+1), *q, degrees(atan2(q[1], q[0]-H))+90, .7, zl+.002, .08)
        for k in range(5):                                               # finish approach marks
            seg(p, (H-1-k, -R0-.02), (H-1-k, -R0-.3), .03, zl+.002)
        for s0 in (100., 0.02):                                          # curved lines for the distance races
            pts = [along_lane(0, s0+(sqrt(max(0, r*r-36.8**2))-36.8*acos(min(1, 36.8/r)))*(1 if s0 < 1 else .3), r) for r in [36.8+j*1.2 for j in range(9)]]
            path(p, pts, .05, zl+.003)
        # raised white inner kerb of the track, pale kerb round the grass
        a, b = ovalpts(R0-.01, 40), ovalpts(R0-.09, 40)
        for i in range(len(a)):
            j = (i+1) % len(a)
            p.quad((*a[i], z), (*a[j], z), (*a[j], z+.055), (*a[i], z+.055), 'metal', 'eef0f0')
            p.quad((*b[j], z), (*b[i], z), (*b[i], z+.055), (*b[j], z+.055), 'metal', 'eef0f0')
            p.quad((*a[i], z+.055), (*a[j], z+.055), (*b[j], z+.055), (*b[i], z+.055), 'metal', 'f4f5f4')
        rim = [c[:2] for c in sh.orient_polygons(TURF).exterior.coords][:-1]
        path(p, rim, .22, z+.02, 'c9c5ba', 'concrete', closed=True)
        for k, (u, r) in enumerate(((H, 41.6), (0, 44.6), (-30, 38.7))):
            pass
        p.spot('track-start', 'info', H-1.2, -R0-.61, Z0, 0, label='Floodlight Lap')
        p.spot('football-centre', 'football', 0, 0, Z0, 90, label='Football ground')
        p.spot('track-view', 'view', -2, -R8-2.2, 0, 90, label='Sports Park')


def football(p, z, lod):
    """Pitch markings of a 100 x 68 m field."""
    w = .12 if lod == 0 else .2
    X, Y = 50, 34
    rectline(p, -X, X, -Y, Y, w, z)
    seg(p, (0, -Y), (0, Y), w, z)
    path(p, ring(0, 0, 9.15, lod=lod)[:-1], w, z, closed=True)
    for s in (-1, 1):
        for d, h in ((16.5, 20.16), (5.5, 9.16)):
            path(p, [(s*X, -h), (s*(X-d), -h), (s*(X-d), h), (s*X, h)], w, z)
        a = degrees(acos(5.5/9.15))
        c = 0 if s < 0 else 180
        path(p, ring(s*(X-11), 0, 9.15, c-a, c+a, lod=lod), w, z)
        if lod == 0:
            for x in (s*(X-11), ):
                p.face([(x+.12*cos(2*pi*k/10), .12*sin(2*pi*k/10), z) for k in range(10)], 'paint', LINE)
            for t in (-1, 1):
                b = {(-1, -1): 0, (1, -1): 90, (1, 1): 180, (-1, 1): 270}[(s, t)]
                path(p, ring(s*X, t*Y, 1., b, b+90, 8), w, z)
    if lod == 0:
        p.face([(.14*cos(2*pi*k/10), .14*sin(2*pi*k/10), z) for k in range(10)], 'paint', LINE)


def field_ends(p, z, lod):
    """Runways of the field events in the north half circle."""
    w = .05 if lod == 0 else .1
    for v in (-2.05, 2.05):
        seg(p, (-78.2, v), (-57.4, v), w, z)
    for a, b in ((-25.6, -2.05), (2.05, 25.4)):
        for u in (-64.2, -62.95):
            seg(p, (u, a), (u, b), w, z)
    path(p, ring(-65.4, 0, 8.0, -14.7, 14.7), .07, z)
    path(p, ring(-H, 0, 33.4, 120, 240, lod=lod), w, z)


def jumps(p, z, lod):
    """Long and triple jump runway between two sand pits, outside the home straight."""
    c = -50.1
    p.flat(rect2(-39.2, c-.72, 21.2, c+.72), LIFT[lod], 'track', 'ffffff')
    for s in (-1, 1):
        seg(p, (-39.2, c+s*.68), (21.2, c+s*.68), .05, z)
    for a, b in ((-48.2, -39.2), (21.2, 30.2)):
        outer, inner = rect2(a-.3, c-1.75, b+.3, c+1.75), rect2(a, c-1.45, b, c+1.45)
        p.flat(outer.difference(inner), Z0+.012, 'concrete', 'cfcabd')
        p.flat(inner, Z0+.004, 'sand', 'ffffff')
    if lod == 0:
        p.walk([(-39.2, c-.72), (21.2, c-.72), (21.2, c+.72), (-39.2, c+.72)], Z0)
        for u in (-37.0, -28.2, -26.2, 19.0, 10.2, 8.2):
            p.flat(rect2(u-.1, c-.61, u+.1, c+.61), z+.004, 'paint', 'f6f5f0')
            p.flat(rect2(u-.18 if u < 0 else u+.1, c-.61, u-.1 if u < 0 else u+.18, c+.61), z+.005, 'paint', '3f7f4a')
        rnd = random.Random(4)
        for a, b in ((-48.2, -39.2), (21.2, 30.2)):                       # raked ridges in the sand
            for k in range(26):
                x = a+.2+k*(b-a-.4)/25
                y = rnd.uniform(-.05, .05)
                p.quad((x, c-1.35, Z0+.006), (x+.06, c-1.35, Z0+.03), (x+.06, c+1.35+y, Z0+.03), (x, c+1.35+y, Z0+.006), 'sand', 'e6dcc8')
                p.quad((x+.06, c-1.35, Z0+.03), (x+.12, c-1.35, Z0+.006), (x+.12, c+1.35+y, Z0+.006), (x+.06, c+1.35+y, Z0+.03), 'sand', 'fff8ec')


# ---- goals, dugouts, hurdles, benches, grass strips --------------------------------------------------
WHITEM, GALV, CONC = 'eef0ee', '9aa1a4', 'c2beb2'


def goal(p, x, y, deg, w=7.32, h=2.44, d0=.9, d1=2.0, tint=WHITEM, r=.06, board=0.):
    """Goal frame with net. The mouth looks along local -y."""
    with p.at(x, y, Z0, deg):
        a, b = -w/2, w/2
        p.tube([(a, 0, 0), (a, 0, h), (b, 0, h), (b, 0, 0)], r, 'metal', tint, 8)
        if p.lod < 2:
            for s in (a, b):
                p.tube([(s, 0, h), (s, d0, h), (s, d1, .04), (s, 0, .04)], .025, 'metal', tint, 5)
                p.face([(s, 0, 0), (s, d1, 0), (s, d0, h), (s, 0, h)], 'mesh', 'eef0ee')
            p.tube([(a, d0, h), (b, d0, h)], .02, 'metal', tint, 5)
            p.tube([(a, d1, .04), (b, d1, .04)], .025, 'metal', tint, 5)
            p.face([(a, 0, h), (b, 0, h), (b, d0, h), (a, d0, h)], 'mesh', 'eef0ee')
            p.face([(a, d1, 0), (b, d1, 0), (b, d0, h), (a, d0, h)], 'mesh', 'eef0ee')
        if board:
            for q, s, t, u in (((a, b, d1-.06, d1), 0, 0, 0), ((a-.03, a+.03, 0, d1), 0, 0, 0), ((b-.03, b+.03, 0, d1), 0, 0, 0)):
                p.box(*q, 0, board, 'wood', 'e8e4da')
        for s in (a, b):
            p.block_line((s, 0), (s, d1), .14, 0, h)
        p.block_line((a, d1), (b, d1), .14, 0, h)


def dugout(p, id, x, y, deg, w=5.2, seat='1f5fb0'):
    """White arched team shelter with a row of blue seats, open towards local -y."""
    with p.at(x, y, 0, deg):
        prof = [(1.35, .1), (1.42, .9), (1.32, 1.6), (.95, 2.1), (.35, 2.32), (-.25, 2.3)]
        for (a, s), (b, t) in zip(prof, prof[1:]):
            q = [(-w/2, a, s), (w/2, a, s), (w/2, b, t), (-w/2, b, t)]
            p.face(q, 'paint', 'dfe5e7')
            p.face(q[::-1], 'paint', 'f2f4f3')
        for s in (-1, 1):
            q = [(s*w/2, a, t) for a, t in prof]+[(s*w/2, .55, .1)]
            p.face(q, 'glass', 'cfdde0', a=5)
            p.face(q[::-1], 'glass', 'cfdde0', a=5)
        for k in range(4 if p.lod == 0 else 2):
            u = -w/2+w*k/(3 if p.lod == 0 else 1)
            p.tube([(u, a-.02, t) for a, t in prof], .03, 'metal', WHITEM, 6)
        p.box(-w/2, w/2, .4, 1.4, 0, .1, 'concrete', CONC, skip='b')
        n = 7
        if p.lod == 0:
            for k in range(n):
                u = -w/2+w*(k+.5)/n
                p.box(u-.22, u+.22, .62, 1.02, .42, .48, 'paint', seat)
                p.box(u-.22, u+.22, 1.0, 1.06, .46, .92, 'paint', seat)
                p.box(u-.03, u+.03, .8, .9, .1, .42, 'metal', '6d7478', skip='tb')
                if id and k % 2:
                    p.spot(f'{id}-{k//2+1}', 'seat', u, .8, .48)
        p.block([(-w/2, .6), (w/2, .6), (w/2, 1.45), (-w/2, 1.45)], 0, 2.3)


def hurdle(p, x, y, deg, h=1.0):
    with p.at(x, y, Z0, deg):
        for s in (-1, 1):
            p.box(s*.55-.02, s*.55+.02, -.02, .02, 0, h, 'metal', 'd6dadb', skip='b')
            p.box(s*.55-.02, s*.55+.02, 0, .62, 0, .04, 'metal', 'd6dadb', skip='b')
        p.box(-.6, .6, -.03, 0, h-.07, h, 'paint', 'f3f2ec')
        for u in (-.3, .3):
            p.box(u-.1, u+.1, -.034, -.03, h-.07, h, 'paint', 'c23a2e', skip='nsewtb'.replace('s', ''))


@piece('park-kit', (90., -392., 1.45), (130, 340))
def kit(p, lod):
    with on(p):
        for s in (-1, 1):
            goal(p, s*50.06, 0, 90 if s < 0 else -90)
            for t in (-1, 1):                                             # corner flags
                p.tube([(s*50, t*34, Z0), (s*50, t*34, 1.55)], .018, 'metal', 'e9c22f', 5)
                if lod == 0:
                    p.face([(s*50, t*34, 1.2), (s*50-s*.35, t*34, 1.36), (s*50, t*34, 1.52)], 'fabric', 'd23b2e')
                    p.face([(s*50, t*34, 1.52), (s*50-s*.35, t*34, 1.36), (s*50, t*34, 1.2)], 'fabric', 'd23b2e')
        dugout(p, 'park-dugout-a', -4.6, 48.6, 0)
        dugout(p, 'park-dugout-b', 4.6, 48.6, 0)
        dugout(p, 'park-dugout-c', 17.4, -54.2, 180)
        for u in (-81, -64, -47, -30, 33.5, 45, 57):
            bench(p, f'park-bench-{int(u)}' if lod == 0 else '', u, -55.6, 0, 1.8, 180, '7a5a3c', 2, True, 'wood')
        for a, b in ((-91, -15.4), (14.4, 22.9), (27.1, 61)):                       # grass between promenade and wall
            p.flat(rect2(a, -65.6, b, -56.5), max(.05, LIFT[lod]), 'turf', 'd6b98c')
            p.box(a, b, -56.5, -56.35, 0, .13, 'concrete', CONC, skip='b')
        p.flat(rect2(24.3, -65.2, 25.7, -56.4), .035 if lod == 0 else LIFT[lod], 'paver_red', 'f0d0c8')
        if lod == 0:
            with p.at(-74.2, -4.2, Z0):                                              # steeplechase barrier
                p.box(-.07, .07, -1.98, 1.98, .8, .93, 'paint', 'f3f2ec')
                for k in range(4):
                    p.box(-.075, .075, -1.98+k*1.06+.3, -1.98+k*1.06+.72, .795, .935, 'paint', 'c23a2e')
                for s in (-1.6, 1.6):
                    p.box(-.05, .05, s-.06, s+.06, 0, .8, 'metal', 'c9cdcf', skip='tb')
                    p.box(-.7, .7, s-.05, s+.05, 0, .07, 'metal', 'c9cdcf', skip='b')
                p.block_line((0, -1.98), (0, 1.98), .2, 0, .93)
            for k in range(6):
                hurdle(p, 60.5+k*.55, -51.8, 90)
                hurdle(p, 60.5+k*.55, -53.2, 90)
            p.block([(60, -54), (64.2, -54), (64.2, -51), (60, -51)], 0, 1.05)
            for u in range(-84, 90, 12):                                              # grated drain along the promenade
                p.flat(rect2(u, -53.3, u+11.9, -52.95), .02, 'metal', 'a9aca8')


# ---- main stand --------------------------------------------------------------------------------------
STONEG = 'a9b0b2'


@piece('park-stand', (33., -415., 1.45), (150, 420, 1700))
def stand(p, lod):
    """Seven stone tiers under a white membrane roof. x runs to the north end, y goes up the tiers."""
    W, n, r, t = 29., 7, .45, 1.0
    with on(p), back(p, 14, -57.):
        top = n*r
        if lod == 2:
            p.face([(0, 0, 0), (W, 0, 0), (W, n*t, top), (0, n*t, top)], 'granite', '8d9496')
            p.box(0, W, n*t, 9, 0, top, 'concrete', CONC, skip='sb')
        aisles = (4.6, 14.5, 24.4)
        for k in range(n if lod < 2 else 0):
            y, z = .35+k*t, (k+1)*r
            p.quad((0, y, z-r), (W, y, z-r), (W, y, z), (0, y, z), 'granite', STONEG)
            p.quad((0, y, z), (W, y, z), (W, y+(t if k < n-1 else 2.2), z), (0, y+(t if k < n-1 else 2.2), z), 'granite', mix(STONEG, 'ffffff', .12))
            if lod == 0:
                p.box(0, W, y-.03, y, z-.05, z, 'granite', '8d9496', skip='nb')
                for x in aisles:
                    p.box(x-.6, x+.6, y-.5, y, z-r, z-r/2, 'granite', 'b8bebf', skip='nb')
                    p.quad((x-.6, y+.02, z+.004), (x+.6, y+.02, z+.004), (x+.6, y+.09, z+.004), (x-.6, y+.09, z+.004), 'paint', 'e3c14a')
            p.walk([(0, y), (W, y), (W, y+(t if k < n-1 else 2.2)), (0, y+(t if k < n-1 else 2.2))], z)
            xs = [0]+[v for x in aisles for v in (x-.6, x+.6)]+[W]
            for a, b in zip(xs[::2], xs[1::2]):
                p.block([(a, y), (b, y), (b, y+t), (a, y+t)], -1, z-.02)
        if lod < 2:
            for x in aisles:
                p.walk([(x-.6, -.6), (x+.6, -.6), (x+.6, .35+(n-1)*t+.35), (x-.6, .35+(n-1)*t+.35)], [0, 0, top, top])
            p.box(0, W, -.28, .35, 0, .16, 'concrete', CONC, skip='nb')
            for x, f in ((0, 0), (W, 1)):                                  # stepped end walls
                q = [(x, 0, 0)]+[c for k in range(n) for c in ((x, .35+k*t, k*r), (x, .35+k*t, (k+1)*r))]+[(x, 9, top), (x, 9, 0)]
                for k in range(n):
                    y0, y1 = .35+k*t, .35+(k+1)*t if k < n-1 else 9
                    c = [(x, y1, 0), (x, y0, 0), (x, y0, (k+1)*r), (x, y1, (k+1)*r)]
                    p.face(c if not f else c[::-1], 'concrete', CONC)
            # back walkway: gate and four steps down to the hockey side
            p.box(0, W, 8.55, 8.75, 0, top+.0, 'concrete', CONC, skip='b')
            g0, g1 = 2.2, 4.4
            for a, b in ((0.05, g0), (g1, W-.05)):
                p.rail([(a, 8.6, top), (b, 8.6, top)], 1.05, WHITEM, 1.9, 3)
            for j in range(3):
                p.box(g0, g1, 8.75+j*.32, 8.75+(j+1)*.32, 2.3, top-(j+1)*.1625, 'concrete', CONC, skip='b')
            p.walk([(g0, 8.4), (g1, 8.4), (g1, 9.9), (g0, 9.9)], [top, top, 2.5, 2.5])
            for x in (0.05, W-.05):
                p.rail([(x, .4, r), (x, .35+(n-1)*t, top), (x, 8.55, top)], 1.0, WHITEM, 1.6, 2)
        # white steel frames and the membrane
        m = 5
        up = [(8.75, 5.0), (7.9, 6.05), (6.8, 6.6), (5.4, 6.95), (3.8, 7.1), (2.2, 7.05), (.8, 6.85), (-.5, 6.55)]
        lo = [(7.9, 4.5), (7.2, 5.55), (6.2, 6.15), (5., 6.5), (3.6, 6.68), (2.1, 6.72), (.7, 6.62), (-.45, 6.45)]
        fx = [.7+k*(W-1.4)/m for k in range(m+1)]
        for x in fx:
            p.box(x-.15, x+.15, 7.75, 8.05, top, 5.95, 'metal', WHITEM, skip='tb')
            if lod < 2:
                p.tube([(x, y, z) for y, z in up], .085, 'metal', WHITEM, 8)
                p.tube([(x, y, z) for y, z in lo], .065, 'metal', WHITEM, 8)
            if lod == 0:
                p.box(x-.25, x+.25, 7.65, 8.15, top, top+.04, 'metal', 'c9cdcf', skip='b')
                for a, b in zip(up[1:], lo[1:]):
                    p.tube([(x, *a), (x, *b)], .03, 'metal', WHITEM, 6)
                for a, b in zip(up[2:], lo[1:]):
                    p.tube([(x, *a), (x, *b)], .03, 'metal', WHITEM, 6)
                for s in (-1, 1):                                          # raking props
                    p.tube([(x, 7.9, 4.4), (x+s*1.5, 7.4, 6.35)], .05, 'metal', WHITEM, 6)
            p.block([(x-.2, 7.7), (x+.2, 7.7), (x+.2, 8.1), (x-.2, 8.1)], top, 6)
        q = {0: 6, 1: 2, 2: 1}[lod]
        prof = up if lod < 2 else [up[0], up[2], up[4], up[-1]]
        def P(i, j):
            x = fx[0]-.5+(fx[-1]-fx[0]+1.)*i/(m*q)
            f = sin(pi*((i % q)/q)) if q > 1 else 0
            y, z = prof[j]
            return (x, y+(f*.4 if j == len(prof)-1 else 0), z+.13-.28*f*(.4+.6*sin(pi*j/(len(prof)-1))))
        for i in range(m*q):
            for j in range(len(prof)-1):
                f = [P(i, j+1), P(i+1, j+1), P(i+1, j), P(i, j)]
                p.face(f, 'fabric', 'f1ede2')
                if lod < 2:
                    p.face([(a, b, c-.02) for a, b, c in f[::-1]], 'fabric', 'e2ddd0')
        if lod == 0:
            for x in (fx[0]+2.8, fx[2]+2.8, fx[4]+2.8):
                p.box(x-.9, x+.9, 3.7, 3.82, 6.35, 6.42, 'metal', 'd6dadb')
                p.box(x-.85, x+.85, 3.72, 3.8, 6.32, 6.35, 'glow', 'f4f6ff', skip='t')
                p.light(x, 3.8, 6.2, 'wall', 'eef2ff', 1.6)
            i = 0
            for k, xs in ((0, (2.2, 9.5, 19.)), (1, (7.6, 12.2, 21.4)), (2, (2.9, 17.3, 27.2)), (3, (10.8, 20.6)), (4, (6.8, 26.6)), (5, (12.4, 18.2))):
                for x in xs:
                    i += 1
                    p.spot(f'park-stand-{i}', 'seat', x, .35+k*t+.45+.0, (k+1)*r)
            p.spot('park-stand-view', 'view', 14.5, 7.6, top, label='Main stand')


# ---- services and changing building -------------------------------------------------------------------
ORANGE, CREAMB = 'c47f50', 'e6e0d2'


@piece('park-services', (35., -455., 1.45), (130, 380, 1600))
def services(p, lod):
    """Long cream building with an orange front block and a silver barrel rooflight. x runs to the north end (0 = u 61)."""
    with on(p), back(p, 61., -65.2):
        X, D = 47.6, 20.8
        def face_y(poly, y, mat, tint):
            vface(p, poly, y, mat, tint)
        low, hi = 4.1, 7.2
        # lower storey: stone foot, cream above
        for a, b, c, d in ((0, 0, 28., 0), ):
            face_y(rect2(0, -.2, 28., 1.5), 0, 'granite', 'b4b6b2')
            face_y(rect2(0, 1.5, 28., low+.5), 0, 'plaster', CREAMB)
        wins = [(2.4+k*4.3, 2.4+k*4.3+2.6) for k in range(6)]
        for i, (a, b) in enumerate(wins if lod < 2 else []):
            p.box(a-.08, b+.08, -.08, 0, 2.0, 2.08, 'concrete', CONC, skip='n')
            p.face([(a, -.02, 2.08), (b, -.02, 2.08), (b, -.02, 3.3), (a, -.02, 3.3)], 'glass', '3c4a50', a=(i*47+30) % 250)
            for u in (a, (a+b)/2-.03, b-.06) if lod == 0 else ():
                p.box(u, u+.06, -.06, -.02, 2.08, 3.3, 'metal', '2c3236', skip='nb')
        # other faces of the lower volume
        p.quad((0, D, -.2), (0, 0, -.2), (0, 0, low+.5), (0, D, low+.5), 'plaster', CREAMB)
        p.quad((X, 0, -.2), (X, D, -.2), (X, D, low+.5), (X, 0, low+.5), 'plaster', CREAMB)
        p.quad((X, D, -.2), (0, D, -.2), (0, D, low+.5), (X, D, low+.5), 'plaster', CREAMB)
        # orange front block with wide windows and doors
        o0, o1 = 28., X-.2
        ops = [(o0+1.2, o0+4.8, .9, 2.7), (o0+6., o0+8., 0.12, 2.6), (o0+9.2, o0+13.2, .9, 2.7), (o0+14.6, o0+17.6, .12, 2.6)]
        face_y(rect2(o0, -.2, o1, 3.75).difference(sh.union_all([rect2(a, c, b, d) for a, b, c, d in ops]) if lod < 2 else Polygon()), -.9, 'paint', ORANGE)
        if lod == 0:
            for k in range(1, 13):                                            # joints of the cladding boards
                p.box(o0, o1, -.905, -.9, k*.3-.008, k*.3+.008, 'paint', '9a5a36', skip='nbew') if not any(c < k*.3 < d for _, _, c, d in ops) else None
        for i, (a, b, c, d) in enumerate(ops if lod < 2 else []):
            y = -.75
            p.face([(a, y, c), (b, y, c), (b, y, d), (a, y, d)], 'glass', '37464c', a=(i*61+20) % 250)
            for q in ([(a, -.9, c), (a, y, c), (a, y, d), (a, -.9, d)], [(b, y, c), (b, -.9, c), (b, -.9, d), (b, y, d)], [(a, y, d), (b, y, d), (b, -.9, d), (a, -.9, d)]):
                p.face(q, 'paint', 'a7653c')
            if lod == 0:
                m = max(2, round((b-a)/.95))
                for k in range(m+1):
                    u = a+(b-a-.06)*k/m
                    p.box(u, u+.06, y-.05, y, c, d, 'metal', 'dfe2e2', skip='nb')
        for x, f in ((o0, 1), (o1, 0)):
            q = [(x, -.9, -.2), (x, 0, -.2), (x, 0, 3.75), (x, -.9, 3.75)]
            p.face(q[::-1] if f else q, 'paint', ORANGE)
        p.box(o0-.35, o1+.2, -1.5, .0, 3.75, 4.0, 'plaster', 'f0ece0', skip='n')
        # upper cream block over the north half
        u0, u1, v0, v1 = 26.6, X, 3.4, 14.6
        p.box(u0, u1, v0, v1, low, hi, 'plaster', CREAMB, skip='tb')
        p.box(u0-.3, u1+.3, v0-.3, v1+.3, hi, hi+.25, 'plaster', 'f0ece0', top=('concrete', 'cfcabd'))
        for k in range(7 if lod < 2 else 0):
            a = u0+1.6+k*2.8
            p.face([(a, v0-.02, 5.6), (a+1.1, v0-.02, 5.6), (a+1.1, v0-.02, 6.35), (a, v0-.02, 6.35)], 'glass', '3c4a50', a=(k*37+15) % 250)
            if lod == 0:
                for c, d, e, f in ((a-.06, a+1.16, 5.54, 5.6), (a-.06, a+1.16, 6.35, 6.41), (a-.06, a, 5.6, 6.35), (a+1.1, a+1.16, 5.6, 6.35)):
                    p.box(c, d, v0-.06, v0, e, f, 'plaster', 'f4f0e6', skip='n')
        p.flat(rect2(0, 0, X, D).difference(rect2(u0, v0, u1, v1)), low+.1, 'concrete', 'd6d2c6')
        if lod < 2:
            p.box(0, X, D-.2, D, low+.1, low+.5, 'plaster', CREAMB, skip='b')
            p.box(0, .2, 0, D, low+.1, low+.5, 'plaster', CREAMB, skip='b')
            p.box(X-.2, X, 0, D, low+.1, low+.5, 'plaster', CREAMB, skip='b')
            p.box(0, 28., 0, .2, low+.1, low+.5, 'plaster', CREAMB, skip='b')
        # silver barrel rooflight over the south half
        c, r, m = 7.4, 1.9, (12, 6, 3)[lod]
        pr = [(c-r*cos(pi*k/m), low+.35+1.25*sin(pi*k/m)) for k in range(m+1)]
        for (a, s), (b, t) in zip(pr, pr[1:]):
            p.face([(.8, a, s), (.8, b, t), (26.4, b, t), (26.4, a, s)][::-1], 'sheet_metal', 'd3d8da')
        for x, f in ((.8, 0), (26.4, 1)):
            q = [(x, a, s) for a, s in pr]
            p.face(q if f else q[::-1], 'metal', 'b9bfc2')
        p.box(.7, 26.5, c-r-.1, c+r+.1, low+.1, low+.36, 'concrete', CONC, skip='b')
        if lod == 0:
            p.box(o0+5.6, o0+8.4, -2.6, -.9, -.1, .12, 'granite', CONC, skip='nb')
            p.walk([(o0+5.6, -2.6), (o0+8.4, -2.6), (o0+8.4, -.9), (o0+5.6, -.9)], .12)
            p.sign('CHANGING ROOMS', o0+7., -.98, 3.2, 3.6, .34, 'letters', fg='f7f2e6')
            for x in (o0+3., o0+11.2, o0+16.1):
                p.light(x, -1.3, 3.6, 'wall', 'fff0d6', .8)
            for x in (5., 14., 23.):
                p.light(x, -.4, 3.8, 'wall', 'fff0d6', .6)
            for x in (31., 36.):
                p.lathe([(.7, hi+.2), (.7, hi+1.3), (.5, hi+1.5), (0, hi+1.55)], 'paint', '1e2022', 14, x, 9.)
            for k in range(6):
                hedge(p, 1.+k*4.4, 4.6+k*4.4, -.75, -.15, 0, .55, seed=60+k)
        p.block([(0, 0), (28., 0), (28., -.9), (X, -.9), (X, D), (0, D)], -1, hi)


# ---- mural retaining wall ----------------------------------------------------------------------------
# joints in body heights: x along the wall, z up. Own simple figures, nobody in particular.
POSES = {
    'run': dict(head=(.13, .93), neck=(.07, .83), hip=(-.01, .52), arms=[((.05, .80), (-.13, .68), (-.03, .54)), ((.06, .80), (.19, .64), (.33, .77))],
                legs=[((0, .52), (.21, .43), (.13, .22), (.22, .20)), ((0, .52), (-.12, .30), (-.34, .20), (-.36, .10))]),
    'kick': dict(head=(-.10, .92), neck=(-.07, .82), hip=(0, .50), arms=[((-.06, .79), (-.26, .72), (-.40, .84)), ((-.06, .79), (.12, .68), (.26, .74))],
                 legs=[((0, .50), (.18, .36), (.42, .33), (.50, .38)), ((0, .50), (-.05, .26), (-.10, .02), (.0, .0))], ball=(.62, .36, .055)),
    'shoot': dict(head=(.0, .92), neck=(0, .82), hip=(-.02, .52), arms=[((.0, .80), (.10, .95), (.11, 1.12)), ((.0, .80), (.16, .84), (.10, .98))],
                  legs=[((0, .52), (.06, .30), (-.06, .08), (.02, .04)), ((0, .52), (-.08, .30), (-.18, .11), (-.10, .07))], ball=(.13, 1.21, .06)),
    'spike': dict(head=(.02, .90), neck=(0, .80), hip=(-.08, .52), arms=[((.0, .78), (.12, .96), (.24, 1.12)), ((.0, .78), (.18, .74), (.30, .86))],
                  legs=[((-.08, .52), (-.02, .32), (-.22, .20), (-.26, .12)), ((-.08, .52), (-.16, .32), (-.36, .28), (-.42, .22))], ball=(.33, 1.18, .055)),
    'bat': dict(head=(.02, .88), neck=(-.02, .78), hip=(-.08, .48), arms=[((-.02, .76), (.12, .62), (.20, .74)), ((-.02, .76), (.06, .58), (.19, .70))],
                legs=[((-.08, .48), (.06, .28), (.10, .03), (.20, .02)), ((-.08, .48), (-.20, .27), (-.30, .03), (-.22, .02))], stick=((.19, .72), (.46, 1.02), .035)),
    'hockey': dict(head=(.16, .80), neck=(.09, .72), hip=(-.10, .50), arms=[((.09, .70), (.16, .52), (.28, .44)), ((.09, .70), (.24, .58), (.30, .47))],
                   legs=[((-.10, .50), (.08, .33), (.02, .06), (.12, .04)), ((-.10, .50), (-.22, .28), (-.42, .12), (-.42, .03))], stick=((.29, .50), (.52, .04), .018), ball=(.62, .03, .03)),
    'jump': dict(head=(.10, .95), neck=(.03, .86), hip=(-.08, .60), arms=[((.02, .84), (.18, .92), (.34, .96)), ((.02, .84), (.16, .78), (.31, .74))],
                 legs=[((-.08, .60), (.14, .56), (.34, .46), (.42, .50)), ((-.08, .60), (.08, .48), (.26, .34), (.35, .37))]),
}


def limb(a, b, r0, r1):
    return Point(a).buffer(r0, 5).union(Point(b).buffer(r1, 5)).convex_hull


def figure(p, pose, x, z, s, tint, y=-.012, flip=1):
    """Flat painted silhouette on the current wall frame."""
    d = POSES[pose]
    parts = [Point(d['head']).buffer(.062, 7), limb(d['neck'], d['hip'], .062, .055), limb(d['neck'], d['head'], .03, .03)]
    for a, b, c in d['arms']:
        parts += [limb(a, b, .036, .028), limb(b, c, .028, .02)]
    for a, b, c, e in d['legs']:
        parts += [limb(a, b, .058, .04), limb(b, c, .04, .024), limb(c, e, .024, .02)]
    if 'stick' in d:
        parts.append(LineString(d['stick'][:2]).buffer(d['stick'][2], cap_style='flat'))
    if 'ball' in d:
        parts.append(Point(d['ball'][:2]).buffer(d['ball'][2], 6))
    g = sh.union_all(parts).simplify(.004)
    vface(p, sh.affinity.translate(sh.affinity.scale(g, s*flip, s, origin=(0, 0)), x, z), y, 'paint', tint)


INKM = '191b20'
PANELS = [  # width, ground, shard colours, figure colour, pose, words
    (7.6, 'e2742f', ('f1b435', 'c93a30'), INKM, 'run', 'TRAIN HARD'), (6.6, '1c8f87', ('27b3a6', '14514f'), 'f4efe2', 'kick', ''),
    (6.8, 'c6362f', ('e2742f', '7c1f22'), INKM, 'bat', ''), (7.4, 'f0b02c', ('f7d264', 'e2742f'), INKM, 'shoot', 'DREAM BIG'),
    (6.4, INKM, ('2f343c', 'c6362f'), 'f0b02c', 'hockey', ''), (7.2, '2470a8', ('3f95cf', '173f66'), 'f4efe2', 'jump', ''),
    (6.6, 'e2742f', ('1c8f87', 'f1b435'), INKM, 'spike', ''), (8.0, 'c6362f', ('f0b02c', '7c1f22'), 'f4efe2', 'run', 'STRONGER EVERY DAY'),
    (6.6, '1c8f87', ('f0b02c', '14514f'), INKM, 'bat', ''), (6.6, 'f0b02c', ('c6362f', 'f7d264'), INKM, 'kick', ''), (6.2, INKM, ('2470a8', '2f343c'), 'e2742f', 'shoot', '')]


@piece('park-mural', (15., -357., 1.45), (170, 480, 1700))
def mural(p, lod):
    """Retaining wall between the promenade and the hockey side, painted by hand. x runs to the north end from the stand."""
    top, L = 2.95, 76.
    with on(p), back(p, -15., -65.42):                      # the banked earth behind needs the face half a metre forward
        p.quad((0, 0, -.3), (L, 0, -.3), (L, 0, top), (0, 0, top), 'plaster', 'd8d3c6')
        p.quad((L, 1., 2.3), (0, 1., 2.3), (0, 1., top), (L, 1., top), 'plaster', 'cfcabd')
        p.box(-.02, L+.02, -.06, 1.05, top, top+.1, 'concrete', CONC, skip='b' if lod else '')
        p.quad((L, 0, -.3), (L, 1., -.3), (L, 1., top), (L, 0, top), 'plaster', 'd8d3c6')
        p.block([(0, 0), (L, 0), (L, 1.), (0, 1.)], -1, top+.1)
        x, z0, z1 = 0., .22, 2.86
        for i, (w, ground, shards, ink, pose, words) in enumerate(PANELS):
            a, b = x, x+w
            if lod == 2:
                p.face([(a, -.05, z0), (b, -.05, z0), (b, -.05, z1), (a, -.05, z1)], 'paint', mix(ground, ink, .25))
                x = b
                continue
            f = 1 if i % 2 else -1
            slant = lambda t: .9*f*(t-z0)/(z1-z0)
            box = Polygon([(a, z0), (b, z0), (b, z1), (a, z1)])
            vface(p, box, -.004, 'paint', ground)
            m = (a+b)/2
            vface(p, Polygon([(m-2.4*f, z0), (m-1.1*f, z0), (m+1.6*f, z1), (m+.2*f, z1)]).buffer(0).intersection(box), -.007, 'paint', shards[0])
            vface(p, Polygon([(m+.6*f, z0), (m+2.6*f, z0), (m+2.9*f, z1), (m+2.1*f, z1)]).buffer(0).intersection(box), -.007, 'paint', shards[1])
            vface(p, Polygon([(a, z0), (a+1.2, z0), (a, z0+1.5)] if f > 0 else [(b-1.2, z0), (b, z0), (b, z0+1.5)]), -.008, 'paint', shards[1])
            if lod == 0:
                rnd = random.Random(i+5)
                for _ in range(9):                                                 # brush splashes
                    u, v, r = rnd.uniform(a+.3, b-.3), rnd.uniform(z0+.2, z1-.2), rnd.uniform(.03, .11)
                    p.face([(u+r*cos(2*pi*k/7), -.0095, v+r*sin(2*pi*k/7)) for k in range(7)], 'paint', rnd.choice((shards[0], shards[1], ink)))
                if words:
                    p.sign(words, m-1.0*f if len(words) < 12 else m, -.02, z1-.42, min(w-1.2, len(words)*.36), .46, 'painted', fg=ink)
            figure(p, pose, m+(1.1*f if words else .2*f), z0+.03, 1.95 if pose != 'jump' else 2.0, ink, flip=f)
            x = b
        if lod == 0:
            for k in range(8):
                p.light(4.5+k*9.6, -1.5, 2.6, 'wall', 'ffe9c8', .55)
                p.tube([(4.5+k*9.6, 0, top+.05), (4.5+k*9.6, -.9, top+.45)], .025, 'metal', '2a2e31', 5)
                p.box(4.35+k*9.6, 4.65+k*9.6, -1.02, -.85, top+.36, top+.44, 'metal', '2a2e31')


# ---- hockey field ------------------------------------------------------------------------------------
HOCKEYB, RUNOFF = '1b3f9e', '2b8f52'


def netting(p, a, b, z, h, gap=6., post=GALV, kind='mesh', rails=(.02, .5, .98)):
    """Tall ball-stop netting on steel posts."""
    L = dist(a, b)
    n = max(1, round(L/gap))
    for k in range(n+1):
        x, y = a[0]+(b[0]-a[0])*k/n, a[1]+(b[1]-a[1])*k/n
        if p.lod < 2:
            p.cyl(x, y, z-.2, z+h, .06, 'metal', post, 8, caps=False)
    if p.lod < 2:
        m = max(1, round(L/12))
        for k in range(m):
            q, r = [(a[0]+(b[0]-a[0])*t/m, a[1]+(b[1]-a[1])*t/m) for t in (k, k+1)]
            p.face([(*q, z), (*r, z), (*r, z+h), (*q, z+h)], 'mesh', '8f979a')
        if p.lod == 0:
            for t in rails:
                p.tube([(*a, z+h*t), (*b, z+h*t)], .025, 'metal', post, 5)
    p.block_line(a, b, .14, z-.5, z+min(h, 4))


@piece('park-hockey', (-18., -392., 3.95), (170, 480, 2200))
def hockey(p, lod):
    cu, cv, X, Y = -41.3, -99.8, 45.7, 27.5
    z, zl = LIFT[lod], MARK[lod]
    with on(p), p.at(cu, cv):
        lay(p, (rect2(-50.5, -31.5, 50.5, 31.5), z-.006, 'court', RUNOFF), (rect2(-49.6, -30.6, 49.6, 30.6), z, 'court', HOCKEYB))
        if lod == 2:
            return
        w = .075 if lod == 0 else .16
        rectline(p, -X, X, -Y, Y, w, zl)
        for u in (0, -X+22.9, X-22.9):
            seg(p, (u, -Y), (u, Y), w, zl)
        for s in (-1, 1):
            c = 0 if s < 0 else 180
            f = 1 if s < 0 else -1
            d = [(s*X+f*14.63*sin(radians(t)), -1.83*1-14.63*cos(radians(t))) for t in range(0, 91, 9 if lod else 5)]
            e = [(u, -v) for u, v in d[::-1]]
            path(p, d+e, w, zl)
            if lod == 0:
                for k in range(26):                                                # broken line five metres outside
                    t = k*180/25
                    r = 19.63
                    q = lambda t: (s*X+f*r*sin(radians(t)), (-1.83 if t < 90 else 1.83)-r*cos(radians(t)))
                    seg(p, q(t), q(min(180, t+1.6)), w, zl)
                p.face([(s*X+f*6.4+.08*cos(2*pi*k/9), .08*sin(2*pi*k/9), zl) for k in range(9)], 'paint', LINE)
                for v in (-Y, Y):
                    seg(p, (s*X, v), (s*X+f*.3, v), w, zl)
            goal(p, s*X, 0, 90 if s < 0 else -90, 3.66, 2.14, .9, 1.22, 'e6e7e4', .035, .46)
        if lod == 0:
            rim = [(-50.6, -31.6), (50.6, -31.6), (50.6, 31.6), (-50.6, 31.6)]
            path(p, rim, .2, .07, CONC, 'concrete', closed=True)
            p.walk([(-50.5, -31.5), (50.5, -31.5), (50.5, 31.5), (-50.5, 31.5)], Z0)
            for u in (-38, -13, 13, 38):                                            # sprinkler hatches of the water-based turf
                for v in (-31.9, 31.9):
                    p.box(u-.25, u+.25, v-.25, v+.25, -.05, .1, 'concrete', 'a3a096', skip='b')
        # nets on the two sides above the promenade and the building, low chain link elsewhere
        with p.at(-cu, -cv):
            netting(p, (-91, -66.75), (9.4, -66.75), 0, 8.)
            netting(p, (12.2, -67.6), (12.2, -86.), 0, 8.)
            netting(p, (12.2, -88.6), (12.2, -130.8), 0, 8.)
            for a, b in (((-92.6, -66.8), (-92.6, -97.)), ((-92.6, -100.), (-92.6, -132.2)), ((-92.6, -132.2), (12.2, -132.2))):
                p.fence(a, b, lambda u, v: gz2p(p, u, v), 2.4, '23282a', '4b5355', 3.)
            for s in (-1, 1):
                dugout(p, f'hockey-dugout-{"a" if s < 0 else "b"}', cu+s*9, -68.0, 0, 4.6, '1f5fb0') if lod < 2 else None
            p.spot('hockey-view', 'view', 6., -69.5, 0, 200, label='Hockey field')


def gz2p(p, u, v):
    """Ground at a park point, relative to the piece's base."""
    return gz(p, *place.park(u, v))


# ---- basketball and volleyball courts, seating steps ---------------------------------------------------
def hoop(p, x, y, deg, style='new', z=0.):
    """Basketball stand behind the baseline (local y = 0), playing side towards local -y."""
    with p.at(x, y, z, deg):
        post = 'e9ebea' if style == 'new' else 'e0b81f'
        if style == 'new':
            p.box(-.55, .55, 1.0, 2.2, 0, .32, 'metal', '2f3437', skip='b')
            p.box(-.1, .1, 1.35, 1.6, .32, 2.9, 'metal', post, skip='tb')
            for a, b in (((0, 1.5, 2.85), (0, -1.1, 3.35)), ((0, 1.5, 2.2), (0, -1.1, 3.0)), ((0, 2.1, .4), (0, 1.5, 2.6))):
                p.tube([a, b], .055, 'metal', post, 8)
            p.block([(-.55, 1.0), (.55, 1.0), (.55, 2.2), (-.55, 2.2)], 0, 3.2)
        else:                                                                # yellow arched double truss
            out = [(1.45, 0), (1.42, 1.2), (1.2, 2.4), (.55, 3.2), (-.35, 3.55), (-1.12, 3.55)]
            inn = [(1.0, 0), (.98, 1.2), (.8, 2.1), (.3, 2.75), (-.4, 3.05), (-1.12, 3.1)]
            for s in (-.16, .16):
                for q in (out, inn):
                    p.tube([(s, a, b) for a, b in q], .035, 'metal', post, 6)
                if p.lod == 0:
                    for (a, b), (c, d) in list(zip(out, inn))[1:]+list(zip(out[1:], inn)):
                        p.tube([(s, a, b), (s, c, d)], .018, 'metal', post, 4)
            p.box(-.35, .35, .85, 1.65, 0, .06, 'metal', '8f7a22', skip='b')
            p.block([(-.25, .95), (.25, .95), (.25, 1.5), (-.25, 1.5)], 0, 3.2)
        p.box(-.9, .9, -1.2, -1.15, 2.9, 3.95, 'paint', 'f4f4f0')
        if p.lod == 0:
            for a, b, c, d in ((-.9, .9, 2.9, 2.95), (-.9, .9, 3.9, 3.95), (-.9, -.85, 2.95, 3.9), (.85, .9, 2.95, 3.9), (-.3, .3, 3.05, 3.09), (-.3, .3, 3.46, 3.5), (-.3, -.26, 3.09, 3.46), (.26, .3, 3.09, 3.46)):
                p.box(a, b, -1.206, -1.2, c, d, 'paint', '20262b', skip='nsewtb'.replace('s', ''))
            rim = [(.225*cos(2*pi*k/14), -1.575+.225*sin(2*pi*k/14), 3.05) for k in range(15)]
            p.tube(rim, .012, 'metal', 'e2571f', 5)
            p.box(-.06, .06, -1.35, -1.2, 3.0, 3.06, 'metal', 'e2571f')
            for k in range(8):
                a, b = 2*pi*k/8, 2*pi*(k+1)/8
                p.face([(.13*cos(a), -1.575+.13*sin(a), 2.62), (.13*cos(b), -1.575+.13*sin(b), 2.62), (.225*cos(b), -1.575+.225*sin(b), 3.04), (.225*cos(a), -1.575+.225*sin(a), 3.04)], 'mesh', 'f6f6f2')


def basketball(p, x, y, deg, floor, keys, around, size=(32.7, 19.2), style='new', worn=0):
    """Court 28 x 15 m with its long side along local x."""
    with p.at(x, y, 0, deg):
        a, b = size[0]/2, size[1]/2
        z, zl = LIFT[p.lod], MARK[p.lod]
        key = [rect2(-14, -2.45, -8.2, 2.45), rect2(8.2, -2.45, 14, 2.45), Point(0, 0).buffer(1.8, 8 if p.lod == 0 else 3)]
        lay(p, (rect2(-a, -b, a, b), z-.008, 'court', around), (rect2(-14, -7.5, 14, 7.5), z, 'court', floor),
            *((q, z+.005, 'court', keys) for q in key))
        if p.lod == 2:
            return
        w = .05 if p.lod == 0 else .1
        rectline(p, -14, 14, -7.5, 7.5, w, zl)
        seg(p, (0, -7.5), (0, 7.5), w, zl)
        path(p, ring(0, 0, 1.8, lod=p.lod)[:-1], w, zl, closed=True)
        if p.lod == 0:
            rnd = random.Random(int(x*7+y))
            for _ in range(worn):                                             # sandy worn patches
                u, v, r = rnd.uniform(-12, 12), rnd.uniform(-6.5, 6.5), rnd.uniform(.4, 1.3)
                k = rnd.randrange(7, 11)
                p.face([(u+r*rnd.uniform(.6, 1.6)*cos(2*pi*j/k), v+r*rnd.uniform(.35, .7)*sin(2*pi*j/k), z+.004) for j in range(k)], 'court', mix(floor, 'b9a07c', .55))
            p.walk([(-a, -b), (a, -b), (a, b), (-a, b)], Z0)
        for s in (-1, 1):
            c = 180 if s > 0 else 0
            path(p, [(s*14, -2.45), (s*8.2, -2.45), (s*8.2, 2.45), (s*14, 2.45)], w, zl)
            path(p, ring(s*8.2, 0, 1.8, c-90, c+90, lod=p.lod), w, zl)
            t = degrees(atan2(6.6, 1.42))
            path(p, [(s*14, -6.6), *ring(s*12.425, 0, 6.75, c-t, c+t, lod=p.lod), (s*14, 6.6)] if s < 0 else [(s*14, 6.6), *ring(s*12.425, 0, 6.75, c-t, c+t, lod=p.lod), (s*14, -6.6)], w, zl)
            path(p, ring(s*12.425, 0, 1.25, c-90, c+90, lod=p.lod), w, zl)
            hoop(p, s*14, 0, 90 if s < 0 else -90, style)


def volleyball(p, x, y, deg, play, band, around):
    with p.at(x, y, 0, deg):
        z, zl = LIFT[p.lod], MARK[p.lod]
        lay(p, (rect2(-12.6, -7.9, 12.6, 7.9), z-.008, 'court', around), (rect2(-9, -4.5, 9, 4.5), z, 'court', play),
            (rect2(-3, -4.5, 3, 4.5), z+.005, 'court', band))
        if p.lod == 2:
            return
        w = .05 if p.lod == 0 else .1
        rectline(p, -9, 9, -4.5, 4.5, w, zl)
        for u in (-3, 0, 3):
            seg(p, (u, -4.5), (u, 4.5), w, zl)
        for s in (-1, 1):
            p.cyl(0, s*5.4, 0, 2.5, .05, 'metal', '2f6fae', 10)
            p.box(-.09, .09, s*5.4-.09, s*5.4+.09, 0, 1.6, 'fabric', '27507c', skip='b')
            p.block(Point(0, s*5.4).buffer(.12, 2), 0, 2.5)
        p.face([(0, -5.35, 1.43), (0, 5.35, 1.43), (0, 5.35, 2.43), (0, -5.35, 2.43)], 'mesh', '2c3033')
        for c, d in ((2.36, 2.43), (1.43, 1.48)):
            p.box(-.012, .012, -5.35, 5.35, c, d, 'fabric', 'f4f4f0')
        p.block_line((0, -5.3), (0, 5.3), .1, 1.3, 2.43)
        if p.lod == 0:
            p.walk([(-12.6, -7.9), (12.6, -7.9), (12.6, 7.9), (-12.6, 7.9)], Z0)


def tiers(p, id, w, n, r, t, mat, tint, aisles, seats, behind=True, nose='8d9496'):
    """Plain seating steps climbing towards +y, with half steps in the aisles."""
    top = n*r
    for k in range(n if p.lod < 2 else 0):
        y, z = k*t, (k+1)*r
        d = t if k < n-1 else t+.5
        p.quad((0, y, z-r-(.3 if k == 0 else 0)), (w, y, z-r-(.3 if k == 0 else 0)), (w, y, z), (0, y, z), mat, tint)
        p.quad((0, y, z), (w, y, z), (w, y+d, z), (0, y+d, z), mat, mix(tint, 'ffffff', .1))
        for x, f in ((0, 0), (w, 1)):
            q = [(x, n*t+.5, z-r-.3*(k == 0)), (x, y, z-r-.3*(k == 0)), (x, y, z), (x, n*t+.5, z)]
            p.face(q if not f else q[::-1], mat, tint)
        p.walk([(0, y), (w, y), (w, y+d), (0, y+d)], z)
        xs = [0]+[v for x in aisles for v in (x-.6, x+.6)]+[w]
        for a, b in zip(xs[::2], xs[1::2]):
            if b-a > .05:
                p.block([(a, y), (b, y), (b, y+t), (a, y+t)], -1, z-.02)
        if p.lod == 0:
            for x in aisles:
                p.box(x-.6, x+.6, y-t*.45, y, z-r-(.2 if k == 0 else 0), z-r/2, mat, mix(tint, 'ffffff', .15), skip='nb')
    if p.lod == 2:
        p.face([(0, 0, 0), (w, 0, 0), (w, n*t, top), (0, n*t, top)], mat, tint)
        p.quad((w, n*t+.5, 0), (0, n*t+.5, 0), (0, n*t+.5, top), (w, n*t+.5, top), mat, tint)
        return
    for x in aisles:
        p.walk([(x-.6, -t*.5), (x+.6, -t*.5), (x+.6, (n-1)*t+.1), (x-.6, (n-1)*t+.1)], [0, 0, top, top])
    if behind:
        p.quad((w, n*t+.5, -.3), (0, n*t+.5, -.3), (0, n*t+.5, top), (w, n*t+.5, top), mat, tint)
        p.rail([(0.05, n*t+.4, top), (w-.05, n*t+.4, top)], 1.0, GALV, 2., 3)
    for i, (k, x) in enumerate(seats if p.lod == 0 else ()):
        p.spot(f'{id}-{i+1}', 'seat', x, k*t+.4, (k+1)*r)


def ledpost(p, x, y, h, deg, power=2., z=0., tint='2b3033'):
    """Court light: slim post with two lamp heads turned to local -y."""
    with p.at(x, y, z, deg):
        p.cyl(0, 0, -.2, h, .075, 'metal', tint, 8, r1=.05)
        p.box(-.22, .22, -.22, .22, -.1, .18, 'concrete', CONC, skip='b')
        p.box(-.9, .9, -.06, .06, h-.1, h, 'metal', tint)
        for s in (-.62, .62):
            p.face([(s-.24, -.2, h-.3), (s+.24, -.2, h-.3), (s+.24, .12, h-.02), (s-.24, .12, h-.02)][::-1], 'glow', 'f4f7ff')
            p.box(s-.26, s+.26, -.1, .14, h-.02, h+.06, 'metal', tint)
        p.light(0, -.8, h-.4, 'street', 'f2f5ff', power)
        p.block([(-.12, -.12), (.12, -.12), (.12, .12), (-.12, .12)], 0, h)


@piece('park-courts', (116.6, -509.2, 1.25), (150, 420, 2000))
def courts(p, lod):
    with on(p):
        p.flat(rect2(103, -80.5, 136.2, -24.2), BASE[lod], 'concrete', 'a9b0b2')
        p.flat(rect2(101.2, -4.2, 136.2, 19.9), BASE[lod], 'laterite', 'd6e6da')
        basketball(p, 119.4, 29.6, 0, '1583c4', 'bb463b', 'b8443a')
        basketball(p, 119.8, -13.9, 0, '1583c4', 'bb463b', 'b8443a')
        volleyball(p, 123.2, -46.6, 0, 'e8626a', 'b2474a', '35b2e4')
        volleyball(p, 123., -71.3, 0, '2b4c9e', '2b4c9e', '43ab5c')
        with p.at(108.7, -31.9):
            tiers(p, 'court-steps', 26., 5, .42, 1.1, 'concrete', 'b9bab4', (2., 13., 24.), ((0, 5.), (0, 9.4), (1, 7.), (1, 16.5), (2, 10.), (2, 18.2), (3, 6.2), (3, 20.8)))
        if lod == 2:
            return
        for v in (40.0, 18.9, -3.8, -58.9, -79.9):
            for u in (109.4, 130.):
                d = {40.0: 0, 18.9: 180, -3.8: 0, -58.9: 0, -79.9: 180}[v]
                ledpost(p, u, v, 9., d, 2.2)
        if lod == 0:
            p.spot('court-view', 'view', 104.4, -36., 0, 0, label='Volleyball courts')
            for k, v in enumerate((25., -18.)):
                bench(p, f'court-bench-{k+1}', 102.2, v, 0, 1.8, 90, '6d7478', 2)
        # black chain link round the courts, three gates
        c = '23282a'
        for a, b in (((101., 40.7), (136.4, 40.7)), ((136.4, 40.7), (136.4, 13.4)), ((136.4, 9.4), (136.4, -80.8)), ((136.4, -80.8), (101., -80.8)),
                     ((101., -80.8), (101., -38.)), ((101., -34.), (101., 7.)), ((101., 11.), (101., 40.7))):
            p.fence(a, b, 0., 3.0, c, '4b5355', 3.)
        for (u, a, b) in ((136.4, 9.4, 13.4), (101., -38., -34.), (101., 7., 11.)):
            for v in (a, b):
                p.box(u-.09, u+.09, v-.09, v+.09, -.1, 3.2, 'metal', c)
                p.block([(u-.12, v-.12), (u+.12, v-.12), (u+.12, v+.12), (u-.12, v+.12)], 0, 3.2)
            p.box(u-.05, u+.05, a, b, 3.1, 3.2, 'metal', c)


# ---- floodlight masts --------------------------------------------------------------------------------
def mast(p, e, n, h, target, cage=False, power=1.5, heads=(3, 5)):
    """Steel monopole on a red-brown plinth with rows of lamp units, turned to the target."""
    z = gz(p, e, n)
    d = degrees(atan2(target[1]-n, target[0]-e))+90
    with p.at(e, n, z, d):
        p.box(-.6, .6, -.6, .6, -.4, .5, 'plaster', '8f5043', skip='b')
        p.cyl(0, 0, .5, h, .3, 'metal', '8d9497', 12 if p.lod == 0 else 6, r1=.13)
        rows, cols = heads
        w = cols*.72
        for r in range(rows):
            zz = h-.2-r*.75
            p.box(-w/2, w/2, -.09, .0, zz-.08, zz, 'metal', '7f868a', skip='')
            if p.lod == 2:
                p.face([(-w/2, -.3, zz-.5), (w/2, -.3, zz-.5), (w/2, -.12, zz-.02), (-w/2, -.12, zz-.02)], 'glow', 'f6f9ff')
                continue
            for c in range(cols):
                x = -w/2+.72*(c+.5)
                q = [(x-.29, -.42, zz-.46), (x+.29, -.42, zz-.46), (x+.29, -.14, zz+.02), (x-.29, -.14, zz+.02)]
                p.face([(a, b-.004, k-.004) for a, b, k in q], 'glow', 'f6f9ff')
                p.face([(a, b+.1, k+.05) for a, b, k in q][::-1], 'metal', '3a4044')
                if p.lod == 0:
                    for i in range(4):
                        a, b = q[i], q[(i+1) % 4]
                        p.face([(b[0], b[1], b[2]), (a[0], a[1], a[2]), (a[0], a[1]+.1, a[2]+.05), (b[0], b[1]+.1, b[2]+.05)][::-1], 'metal', '3a4044')
        if p.lod == 0:
            p.box(-.2, .2, .28, .52, .6, 1.5, 'metal', 'b7bcbe')                          # switch cabinet
            for k in range(14):
                p.tube([(-.16, .32, 2.6+k*.32), (.16, .32, 2.6+k*.32)], .012, 'metal', '6d7478', 4)
            if cage:                                                                    # lowered service ring with two baskets
                p.lathe([(.55, 3.0), (.62, 3.0), (.62, 3.1), (.55, 3.1)], 'metal', '6d7478', 14)
                for s in (-1, 1):
                    p.box(s*1.25-.45, s*1.25+.45, -.45, .45, 2.72, 2.8, 'metal', '9aa1a4')
                    for a in (-.45, .45):
                        for b in (-.45, .45):
                            p.tube([(s*1.25+a, b, 2.8), (s*1.25+a, b, 4.1)], .022, 'metal', '6d7478', 5)
                    for t in (3.4, 4.1):
                        p.tube([(s*1.25+a, b, t) for a, b in ((-.45, -.45), (.45, -.45), (.45, .45), (-.45, .45), (-.45, -.45))], .02, 'metal', '6d7478', 5)
                    p.tube([(0, 0, 3.05), (s*.8, 0, 2.9)], .035, 'metal', '6d7478', 6)
        p.light(0, -.6, h-1.1, 'flood', 'f0f5ff', power)
        p.block([(-.6, -.6), (.6, -.6), (.6, .6), (-.6, .6)], -.5, h)


def fill(p, e, n, h, i):
    """The beams of the masts meet over the middle of a ground. The renderer's lamps reach 83 m at most and shine from one point,
    so this adds that light where the beams land. A nearly black tint with a high power keeps its halo invisible."""
    p.light(e, n, gz(p, e, n)+h, 'flood', '010101', i/.0334)


@piece('park-masts', (90., -392., 1.45), (330, 900, 3000))
def masts(p, lod):
    T, HC, CC = (90, -392), place.park(-41.3, -99.8), (-26, -528)
    with campus(p):
        for i, (e, n) in enumerate(((91, -306), (153, -453), (27, -331), (89, -479))):
            mast(p, e, n, 28., T, cage=i == 1, power=2.5)
        for u, v in ((-40, -27), (40, -27), (-40, 27), (40, 27)):
            fill(p, *place.park(u, v), 32., 450)
        fill(p, *HC, 27., 420)
        fill(p, *CC, 32., 420)
        for u, v in ((-72, -133.6), (-10, -133.6)):
            mast(p, *place.park(u, v), 22., HC, power=1.2, heads=(2, 5))
        for a in (30, 118, 242, 330):
            mast(p, CC[0]+70.5*cos(radians(a)), CC[1]+70.5*sin(radians(a)), 26., CC, power=1.3)


# ---- fences, gates, gatehouse, brick name wall, lamps -------------------------------------------------
@piece('park-fence', (90., -392., 1.45), (150, 420))
def park_fence(p, lod):
    c, m = '23282a', '4b5355'
    with on(p):
        g = lambda u, v: gz2p(p, u, v)
        for a, b in (((-93.2, 13.), (-93.2, 52.4)), ((-93.2, 6.2), (-93.2, -65.)), ((-93.2, 52.4), (89.6, 52.4)), ((89.6, 52.4), (89.6, 57.2)), ((94.6, 57.2), (103.6, 57.2)), ((94.4, 47.4), (94.4, -51.))):
            p.fence(a, b, g, 2.4, c, m, 3.)
        for u, v in ((-93.2, 13.), (-93.2, 6.2), (89.6, 57.2), (94.6, 57.2)):                    # gate piers
            z = g(u, v)
            p.box(u-.32, u+.32, v-.32, v+.32, z-.4, z+2.7, 'brick', 'e6ddd0', skip='b')
            p.box(u-.4, u+.4, v-.4, v+.4, z+2.7, z+2.85, 'concrete', CONC, skip='')
            p.block([(u-.32, v-.32), (u+.32, v-.32), (u+.32, v+.32), (u-.32, v+.32)], z, z+2.8)
            if lod == 0:
                p.cyl(u, v, z+2.85, z+3.1, .12, 'glow', 'ffe0a8', 8)
                p.light(u, v, z+3.2, 'wall', 'ffdca0', .8)
        # leaves of the two gates, pushed open
        for u, v, d in ((-92.9, 6.4, 0), (-92.9, 12.8, 0), (89.8, 56.9, -90), (94.4, 56.9, -90)):
            with p.at(u, v, g(u, v), d):
                w = 2.3
                for z in (.12, 1.1, 2.1):
                    p.box(0, w, -.03, .03, z, z+.06, 'metal', c)
                for k in range(16 if lod == 0 else 5):
                    x = w*k/(15 if lod == 0 else 4)
                    p.box(x-.014, x+.014, -.014, .014, .12, 2.2, 'metal', c, skip='b')
                p.block_line((0, 0), (w, 0), .12, 0, 2.2)
        # brick name wall beside the north gate, read from the TechShop side
        z = min(g(-94.6, 15), g(-94.6, 25))
        with p.at(-94.4, 25.2, z, -90):
            p.box(0, 10.6, 0, .5, -.6, 2.3, 'brick', 'fff0e2', skip='b')
            p.box(-.08, 10.68, -.08, .58, 2.3, 2.42, 'concrete', CONC)
            p.box(-.4, 11., -.7, 0, -.6, .25, 'granite', CONC, skip='b')
            p.block([(-.1, -.1), (10.7, -.1), (10.7, .55), (-.1, .55)], -1, 2.4)
            if lod == 0:
                p.box(.8, 9.8, -.03, -.01, 1.86, 1.9, 'glow', 'ffcf86')
                p.sign('MIT SPORTS PARK', 5.3, -.05, 1.35, 8.6, .82, 'letters', fg='1c1512')
                hedge(p, .1, 10.5, -.65, -.12, .25, .4, seed=91)
                for x in (2.6, 8.):
                    p.light(x, -1., 1.9, 'wall', 'ffcf86', .9)
        if lod == 0:
            for u in range(-78, 90, 28):
                lamp(p, u+.4, -56.0, .0)
            for v in (-40., -12., 16., 42.):
                lamp(p, 97.8, v, g(97.8, v))
            for u in (-60, -20, 24, 64):
                lamp(p, u, 50.6)
            p.spot('park-gate-info', 'info', -91., 14.6, g(-91., 14.6), 180, label='Sports Park')


@piece('park-gatehouse', (175., -462., 1.2), (120, 340, 1100))
def gatehouse(p, lod):
    """Guard hut with a red tiled roof beside the south-east gate."""
    with p.at(0, 0, 0, -67.5), p.at(-2.6, -2.2):
        X, Y, h = 5.2, 4.4, 2.9
        win = dict(frame='4a3a2e', glass='5d7076', nx=3, nz=1)
        ops = [[dict(x0=.6, x1=2.4, z0=1., z1=2.1, **win), dict(x0=3.4, x1=4.4, z0=.1, z1=2.2, fill='door', frame='7a5232', glass='6a4a30', nx=1, nz=1)], [dict(x0=1., x1=3.2, z0=1., z1=2.1, **win)], [dict(x0=1.4, x1=3.6, z0=1., z1=2.1, **win)], [dict(x0=1., x1=3.2, z0=1., z1=2.1, **win)]]
        c = [(0, 0), (X, 0), (X, Y), (0, Y)]
        for i in range(4):
            p.wall(c[i], c[(i+1) % 4], -.3, h, 'plaster', 'eee6d2', ops[i])
        p.box(-.06, X+.06, -.06, Y+.06, -.3, .45, 'laterite', '9a9690', skip='tb') if lod < 2 else None
        p.roof_pitched(rect2(0, 0, X, Y), h, 26, .7, 'clay_tile', 'b4beb8')
        p.block(rect2(0, 0, X, Y), -.5, h)
        if lod == 0:
            p.light(X/2, -.5, 2.6, 'wall', 'ffe0b0', .9)
            p.sign('SECURITY', 1.5, -.05, 2.42, 1.5, .26, 'board', bg='7a2f24')


# ---- cricket ground ----------------------------------------------------------------------------------
@piece('park-cricket', (-26., -528., 3.35), (170, 480, 1600))
def cricket(p, lod):
    """Square with five clay pitches, boundary ring and sight screens. x runs along the pitches (park u)."""
    with p.at(0, 0, 0, -67.5):
        n = (72, 36, 20)[lod]
        z = LIFT[lod] if lod else .035
        ringp = Point(0, 0).buffer(65., quad_segs=n//4).difference(Point(0, 0).buffer(64.45, quad_segs=n//4))
        p.flat(ringp, z, 'concrete', 'd8d4c6')
        lay(p, (rect2(-13.6, -10.6, 13.6, 10.6), z, 'turf', 'b7a06c'),
            *((rect2(-11.4, y-1.52, 11.4, y+1.52), z+.012, 'sand', t) for y, t in zip((-6.9, -3.45, 0, 3.45, 6.9), ('c4a07c', 'cbb08a', 'e6d2ae', 'cbb08a', 'bb9a76'))))
        for s in (-1, 1):
            if lod < 2 or s:
                with p.at(s*66.1, 0, 0, -90 if s < 0 else 90):                     # white sight screen on small wheels
                    p.box(-4, 4, 0, .12, .5, 5., 'paint', 'f6f6f2', skip='')
                    if lod < 2:
                        for x in (-3.4, 0, 3.4):
                            p.tube([(x, .1, 4.4), (x, 1.5, .25)], .045, 'metal', GALV, 6)
                            p.tube([(x, .06, .3), (x, 1.5, .25)], .045, 'metal', GALV, 6)
                        if lod == 0:
                            for k in range(1, 9):
                                p.box(-4, 4, -.012, 0, .5+k*.5-.02, .5+k*.5+.02, 'paint', 'd5d6d2', skip='n')
                            for x in (-3.4, 3.4):
                                for y in (.1, 1.45):
                                    with p.at(x, y, .2):
                                        w = [(.2*cos(2*pi*j/12), .2*sin(2*pi*j/12)) for j in range(12)]
                                        p.face([(-.05, a, b) for a, b in w][::-1], 'fabric', '232527'); p.face([(.05, a, b) for a, b in w], 'fabric', '232527')
                        p.block([(-4.1, -.1), (4.1, -.1), (4.1, 1.6), (-4.1, 1.6)], 0, 5)
        if lod == 2:
            return
        c = [(62.6*cos(2*pi*k/n), 62.6*sin(2*pi*k/n)) for k in range(n)]           # foam boundary wedge
        for i in range(n):
            a, b = c[i], c[(i+1) % n]
            f = lambda q, r: (q[0]*r/62.6, q[1]*r/62.6)
            t = 'f4f3ee' if i % 6 else '2470a8'
            p.face([(*f(a, 62.75), .03), (*f(b, 62.75), .03), (*b, .2), (*a, .2)], 'fabric', t)
            p.face([(*f(b, 62.45), .03), (*f(a, 62.45), .03), (*a, .2), (*b, .2)], 'fabric', t)
        if lod:
            return
        for s in (-1, 1):
            for v in (-1.32, 1.32):
                seg(p, (s*(10.06+.6), v), (s*(10.06-2.4), v), .05, z+.02)
            seg(p, (s*10.06, -1.32), (s*10.06, 1.32), .05, z+.02)
            seg(p, (s*8.84, -1.83), (s*8.84, 1.83), .05, z+.02)
            for v in (-.11, 0, .11):
                p.cyl(s*10.06, v, 0, .74, .019, 'wood', 'ffe2b0', 6)
            p.box(s*10.06-.02, s*10.06+.02, -.12, .12, .73, .75, 'wood', 'ffe2b0')
            for k in range(13):                                                    # inner circle dots
                a = radians(-90+180*k/12)
                x, y = s*(10.06+27.4*cos(a)), 27.4*sin(a)
                p.face([(x+.14*cos(2*pi*j/8), y+.14*sin(2*pi*j/8), .045) for j in range(8)], 'paint', LINE)
        p.walk([(-13.6, -10.6), (13.6, -10.6), (13.6, 10.6), (-13.6, 10.6)], z+.01)
        p.spot('cricket-square', 'cricket', -11.6, 0, z+.01, 0, label='Cricket square')
        p.spot('cricket-view', 'view', -40, 40, 0, -45, label='Cricket ground')


@piece('park-pavilion', (-103., -562.5, 3.9), (140, 400, 1500))
def pavilion(p, lod):
    """Single-storey white horseshoe round a small court, open to the cricket ground. y goes into the building."""
    with p.at(0, 0, 0, 112.5), p.at(0, -17.5):
        front = [(-16.5+33*k/8, 1.8-3.2*sin(pi*k/8)) for k in range(9)]
        O = Polygon(front+[(18.2, 8), (18.6, 15), (17.4, 24), (14.5, 33.5), (-14.5, 33.5), (-17.4, 24), (-18.6, 15), (-18.2, 8)])
        court, h = rect2(-6, 8.5, 6, 20.5), 4.1
        walls = O.buffer(-2.7, join_style='mitre').difference(court.buffer(1.9, join_style='mitre'))
        floor_ = O.buffer(-.35).difference(court)
        fl = .32
        p.prism(floor_, -.5, fl, 'granite', 'd2cec2', top=('floor_tile', 'd6cfc2'))
        p.prism(O.buffer(.0).difference(court.buffer(-.7, join_style='mitre')), h, h+.35, 'plaster', 'efece2', top=('concrete', 'dcd8cc'), bottom=lod < 2)
        if lod < 2:
            edge = O.difference(O.buffer(-.18))
            p.prism(edge, h+.35, h+.75, 'plaster', 'f3f0e8')
        i = 0
        for part in sh.get_parts(walls):
            part = sh.orient_polygons(part)
            for r in (part.exterior, *part.interiors):
                cs = [c[:2] for c in r.simplify(.05).coords]
                for a, b in zip(cs, cs[1:]):
                    with p.along(a, b) as L:
                        n = int((L-.6)/2.9)
                        ops, i = [], i+1
                        for k in range(n):
                            x = L*(k+.5)/n
                            ops.append((x-.6, x+.6, fl, fl+2.3) if (k+i) % 3 == 0 else (x-.95, x+.95, fl+.85, fl+2.4))
                        vface(p, rect2(0, fl, L, h).difference(sh.union_all([rect2(q[0], q[2], q[1], q[3]) for q in ops]) if ops and lod < 2 else Polygon()), 0, 'plaster', 'ece4d2')
                        for k, q in enumerate(ops if lod < 2 else []):
                            if q[2] == fl:
                                leaf(p, *q, 'c99a6a')
                            else:
                                woodwin(p, *q, seed=i*3+k)
        if lod < 2:
            rim = sh.orient_polygons(O.buffer(-.75, join_style='mitre')).exterior
            m = round(rim.length/3.9)
            for k in range(m):
                q = rim.interpolate(rim.length*k/m)
                p.cyl(q.x, q.y, fl, h, .17, 'plaster', 'f1eee4', 10, caps=False)
                p.block(q.buffer(.2, 2), 0, h)
            r2 = sh.orient_polygons(court.buffer(.4, join_style='mitre')).exterior
            for k in range(12):
                q = r2.interpolate(r2.length*k/12)
                p.cyl(q.x, q.y, fl, h, .14, 'plaster', 'f1eee4', 8, caps=False)
                p.block(q.buffer(.17, 2), 0, h)
            step = sh.orient_polygons(O.buffer(.05)).difference(O.buffer(-.36))
            p.prism(step, -.5, .16, 'granite', 'c4c0b4')
        p.walk(sh.orient_polygons(O.buffer(-.35)).simplify(.1), fl)
        p.walk(O.simplify(.05), .16)
        solid(p, walls.simplify(.05), -.5, h)
        if lod == 0:
            p.flat(court.buffer(.1), fl+.012, 'turf', 'cfae84')
            for k, x in enumerate((-9.5, -3.2, 3.2, 9.5)):
                bench(p, f'pavilion-bench-{k+1}', x, 1.75+(.8 if abs(x) > 5 else .0), fl, 2., 0, 'b9a07a', 2, True, 'wood')
            for x in (-12, 0, 12):
                p.light(x, .4, 3.8, 'wall', 'fff0d6', 1.)
            p.sign('CRICKET PAVILION', 0, -1.52, h+.42, 6.4, .5, 'letters', fg='2b3a30')


@piece('park-nets', (-113., -505., 8.2), (110, 320))
def nets(p, lod):
    """Three netted practice lanes on green artificial grass."""
    with p.at(0, 0, 0, -28):
        p.flat(rect2(-6.6, -15.4, 6.6, 15.4), max(.04, LIFT[lod]) if lod else .04, 'turf', 'e8f0e0')
        xs = (-5.7, -1.9, 1.9, 5.7)
        for x in xs:
            for y in (-15, -5, 5, 15):
                p.cyl(x, y, -.2, 3.7, .045, 'metal', GALV, 8, caps=False)
                p.block(Point(x, y).buffer(.08, 1), 0, 3.7)
            p.face([(x, -15, .02), (x, 15, .02), (x, 15, 3.6), (x, -15, 3.6)], 'mesh', '8f979a')
            p.tube([(x, -15, 3.65), (x, 15, 3.65)], .03, 'metal', GALV, 5)
            p.block_line((x, -15), (x, 15), .08, 0, 3.6)
        for y in (-15, -5, 5, 15):
            p.tube([(xs[0], y, 3.65), (xs[-1], y, 3.65)], .03, 'metal', GALV, 5)
        p.face([(xs[0], -15, 3.64), (xs[-1], -15, 3.64), (xs[-1], 15, 3.64), (xs[0], 15, 3.64)], 'mesh', '9aa2a4')
        p.face([(xs[0], 15, 0), (xs[-1], 15, 0), (xs[-1], 15, 3.6), (xs[0], 15, 3.6)], 'mesh', '8f979a')
        p.block_line((xs[0], 15), (xs[-1], 15), .08, 0, 3.6)
        if lod == 0:
            for x in (-3.8, 0, 3.8):
                p.flat(rect2(x-1.2, -14, x+1.2, 14), .055, 'turf', 'fffff0')
                for v in (-.11, 0, .11):
                    p.cyl(x+v, 12.6, 0, .74, .019, 'wood', 'ffe2b0', 6)
                seg(p, (x-1.2, 11.4), (x+1.2, 11.4), .05, .07)
                seg(p, (x-1.2, -7.5), (x+1.2, -7.5), .05, .07)


# ---- older basketball courts --------------------------------------------------------------------------
def lattice(p, x, y, h, w=.42, tint='c3c8c9', heads=2, deg=0., power=1.6):
    """Square lattice light tower on a concrete block."""
    with p.at(x, y, 0, deg):
        p.box(-.42, .42, -.42, .42, -.3, .85, 'concrete', '8f8d86', skip='b')
        f = lambda z: w*(1-.35*z/h)/2
        n = {0: 12, 1: 4, 2: 1}[p.lod]
        if p.lod == 2:
            p.box(-.12, .12, -.12, .12, .85, h, 'metal', tint, skip='tb')
        for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)) if p.lod < 2 else ():
            p.tube([(a*f(0), b*f(0), .85), (a*f(h), b*f(h), h)], .032, 'metal', tint, 4)
        for k in range(n if p.lod < 2 else 0):
            z0, z1 = .85+(h-.85)*k/n, .85+(h-.85)*(k+1)/n
            r, s = f(z0), f(z1)
            for i, ((a, b), (c, d)) in enumerate((((-1, -1), (1, -1)), ((1, -1), (1, 1)), ((1, 1), (-1, 1)), ((-1, 1), (-1, -1)))):
                e = (k+i) % 2
                p.tube([((a if e else c)*r, (b if e else d)*r, z0), ((c if e else a)*s, (d if e else b)*s, z1)], .016, 'metal', tint, 4)
                if p.lod == 0:
                    p.tube([(a*s, b*s, z1), (c*s, d*s, z1)], .014, 'metal', tint, 4)
        for t in range(heads):
            z = h-.1-t*1.1
            p.box(-.8, .8, -.05, .05, z-.06, z, 'metal', tint)
            for u in (-.6, .6):
                p.box(u-.25, u+.25, -.34, -.04, z-.02, z+.08, 'metal', '55606a')
                p.face([(u-.23, -.33, z-.03), (u-.23, -.06, z-.03), (u+.23, -.06, z-.03), (u+.23, -.33, z-.03)], 'glow', 'f4f7ff')
        p.light(0, -1.2, h-.5, 'street', 'f2f5ff', power)
        p.block([(-.45, -.45), (.45, -.45), (.45, .45), (-.45, .45)], -.3, h)


@piece('older-courts', (-83., 161., 3.15), (150, 420, 1700))
def older_courts(p, lod):
    """Two older courts side by side with yellow hoops, lattice towers and wide dark steps on the east side."""
    with p.at(0, 0, 0, 4):
        p.box(-24.5, 24.5, -19, 19, -.5, BASE[lod]+.002, 'concrete', 'b8a98d', skip='b')
        for i, x in enumerate((-12.6, 12.6)):
            basketball(p, x, 0, 90, '5f86cc', 'c4525e', '79d67a', (37.4, 18.8), 'old', 12)
        with p.at(26.4+.8, -17.5, 0, -90), p.at(-35., 0):                       # steps climb towards the east
            tiers(p, 'older-steps', 35., 3, .42, 2.0, 'granite_dark', 'cbb8a8', (3., 17.5, 32.),
                  ((0, 7.), (0, 9.2), (0, 14.4), (0, 22.8), (1, 6.), (1, 12.4), (1, 20.4), (1, 27.), (2, 9.6), (2, 24.6)), False, '6d5f55')
            if lod < 2:
                p.quad((35, 6.5, -.3), (0, 6.5, -.3), (0, 6.5, 1.26), (35, 6.5, 1.26), 'stone_wall', 'd8c8ba')
        if lod < 2:
            p.flat(rect2(24.5, -19, 27.2, 19), .03, 'paver_grey', 'c8b8a4')
        if lod == 0:
            p.flat(rect2(25.6, -19, 26.0, 19), .036, 'paint', '3b3d3c')
            for k in range(190):
                y = -18.95+k*.2
                p.flat(rect2(25.6, y, 26.0, y+.08), .045, 'metal', 'b3b6b2')
            for x, y in ((24.9, 4.), (24.7, -9.5)):                               # plastic chairs left at the side line
                with p.at(x, y, .03, 90):
                    t = '4a3f3b'
                    p.box(-.21, .21, -.2, .2, .4, .43, 'paint', t)
                    p.box(-.2, .2, .18, .22, .43, .86, 'paint', t)
                    for a in (-.19, .16):
                        for b in (-.18, .16):
                            p.box(a, a+.03, b, b+.03, 0, .4, 'paint', t, skip='tb')
                    p.block([(-.22, -.2), (.22, -.2), (.22, .24), (-.22, .24)], 0, .42)
                    p.spot(f'older-chair-{int(y)}', 'seat', 0, 0, .43)
            p.spot('older-courts-view', 'view', 26.3, 0, .03, 180, label='Basketball courts')
        for x, y, t, d in ((26.3, -6., '5b554f', -90), (26.3, 12., '5b554f', -90), (0, -14., 'c3c8c9', -90), (0, 14., 'c3c8c9', 90), (-25.4, -12., 'c3c8c9', 90), (-25.4, 12., 'c3c8c9', 90)):
            lattice(p, x, y, 12., tint=t, deg=d)


# ---- tennis courts and the indoor hall -----------------------------------------------------------------
@piece('tennis-courts', (172.4, -283., -2.1), (140, 400, 1500))
def tennis(p, lod):
    with p.at(0, 0, 0, -12):
        z, zl = LIFT[lod], MARK[lod]
        c, s_ = cos(radians(12)), sin(radians(12))                                      # the hall's corner cuts into the ground
        hall = Polygon([(c*(e-172.4)-s_*(n+283), s_*(e-172.4)+c*(n+283)) for e, n, *_ in place.get('Annex 408597532')['poly'].exterior.coords])
        lay(p, (rect2(-21.8, -20.8, 21.8, 20.8).difference(hall.buffer(.2)), z-.008, 'court', 'c5837a'),
            *((rect2(x-6.3, -12.6, x+6.3, 12.6), z, 'court', '4aa873') for x in (-5.4, 10.6)))
        w = .05 if lod == 0 else .1
        for i, x in enumerate((-5.4, 10.6)):
            if lod == 2:
                continue
            rectline(p, x-5.485, x+5.485, -11.885, 11.885, w, zl)
            for s in (-4.115, 4.115):
                seg(p, (x+s, -11.885), (x+s, 11.885), w, zl)
            for s in (-6.4, 6.4):
                seg(p, (x-4.115, s), (x+4.115, s), w, zl)
            seg(p, (x, -6.4), (x, 6.4), w, zl)
            for s in (-1, 1):
                p.cyl(x+s*6.4, 0, 0, 1.1, .045, 'metal', '2f6b45', 8)
            p.face([(x-6.4, 0, .06), (x+6.4, 0, .06), (x+6.4, 0, 1.0), (x-6.4, 0, 1.0)], 'mesh', '2c3033')
            p.box(x-6.4, x+6.4, -.015, .015, .95, 1.02, 'fabric', 'f4f4f0')
            p.block_line((x-6.4, 0), (x+6.4, 0), .1, 0, 1.0)
            if lod == 0:                                                               # umpire chair and bench
                with p.at(x+7.5, 0, .04, -90):
                    for a in (-.35, .35):
                        p.tube([(a, -.3, 0), (a*.8, .1, 1.5), (a*.8, .5, 0)], .025, 'metal', 'e9ebea', 5)
                    p.box(-.3, .3, -.1, .4, 1.5, 1.55, 'wood', 'e8c79a')
                    p.box(-.3, .3, .36, .4, 1.55, 2.05, 'wood', 'e8c79a')
                    p.block([(-.4, -.35), (.4, -.35), (.4, .5), (-.4, .5)], 0, 2)
        if lod == 0:
            p.walk([(-21.8, -20.8), (21.8, -20.8), (21.8, 20.8), (-21.8, 20.8)], Z0)
            for k, y in enumerate((-8., 8.)):
                bench(p, f'tennis-bench-{k+1}', 20.6, y, Z0, 1.8, -90, 'e9ebea', 2)
            p.spot('tennis-view', 'view', 0, 18.5, Z0, -90, label='Tennis courts')
        if lod < 2:
            for a, b in (((-22, -21), (22, -21)), ((22, -21), (22, 21)), ((22, 21), (-6, 21)), ((-9, 21), (-22, 21)), ((-22, 21), (-22, 4.2)), ((-22, -17), (-22, -21))):
                p.fence(a, b, 0., 3.6, '1f6b45', '5f7f6c', 3.)
            for x in (-20.5, 0, 20.5):
                for y, d in ((-20.3, 180), (20.3, 0)):
                    ledpost(p, x, y, 8.5, d, 1.8)


@piece('indoor-hall', 'Annex 408597532', (130, 380, 1500))
def indoor_hall(p, lod):
    """Badminton and recreation hall: cream walls with louvre strips under a two-slope red sheet roof."""
    poly = place.get('Annex 408597532')['poly']
    c = [q[:2] for q in sh.orient_polygons(poly).exterior.coords][:-1]
    h, rise = 7., 3.
    with campus(p):
        for i in range(4):
            a, b = c[i], c[(i+1) % 4]
            with p.along(a, b) as L:
                n = 6
                holes = [(L*(k+.5)/n-1.5, L*(k+.5)/n+1.5, 4.9, 6.2) for k in range(n)]
                north = abs((b[1]-a[1])) < abs(b[0]-a[0]) and b[0] < a[0]
                doors = [(L/2-1.5, L/2+1.5, .1, 2.8)] if north else [(L*.2-.6, L*.2+.6, .1, 2.3)]
                vface(p, rect2(0, -.6, L, 1.2).difference(sh.union_all([rect2(q[0], q[2], q[1], q[3]) for q in doors])), -.04, 'laterite', '9a9690')
                vface(p, rect2(0, 1.2, L, h).difference(sh.union_all([rect2(q[0], q[2], q[1], q[3]) for q in holes+doors])), 0, 'plaster', 'efe6d2')
                for a0, b0, z0, z1 in holes if lod < 2 else []:
                    p.quad((a0, .1, z0), (b0, .1, z0), (b0, .1, z1), (a0, .1, z1), 'paint', '2c3236')
                    for k in range(8 if lod == 0 else 0):
                        z = z0+k*(z1-z0)/8
                        p.quad((a0, -.04, z), (b0, -.04, z), (b0, .08, z+.14), (a0, .08, z+.14), 'metal', 'b9c0c0')
                for q in doors:
                    if lod == 0:
                        leaf(p, *q, 'c99a6a')
                    else:
                        p.quad((q[0], .05, q[2]), (q[1], .05, q[2]), (q[1], .05, q[3]), (q[0], .05, q[3]), 'wood', 'c99a6a')
                if lod == 0:
                    for k in range(n+1):
                        x = min(max(L*k/n, .2), L-.2)
                        p.box(x-.2, x+.2, -.14, 0, -.5, h, 'plaster', 'e2d7c0', skip='nb')
                    if north:
                        p.box(L/2-2.3, L/2+2.3, -1.6, 0, 3.05, 3.2, 'concrete', 'e9e4d8')
                        p.box(L/2-2., L/2+2., -1.3, 0, -.4, .1, 'granite', CONC, skip='nb')
                        p.walk([(L/2-2., -1.6), (L/2+2., -1.6), (L/2+2., 0), (L/2-2., 0)], [-.1, -.1, .1, .1])
                        p.sign('INDOOR SPORTS HALL', L/2, -.06, 3.75, 6.2, .55, 'letters', fg='7a2f24')
                        p.light(L/2, -.9, 2.95, 'wall', 'fff0d6', 1.)
        m = poly.centroid
        w, d = dist(c[0], c[1]), dist(c[1], c[2])
        a, b = (c[0], c[1]) if abs(c[1][1]-c[0][1]) < abs(c[1][0]-c[0][0]) else (c[1], c[2])
        g = degrees(atan2(b[1]-a[1], b[0]-a[0]))
        W, D = dist(a, b), poly.area/dist(a, b)
        gable(p, (m.x, m.y, W, D, g), h, rise, .8, 'sheet_metal', 'c4685c', 'efe6d2', wallmat='plaster')
        p.block(poly, -.6, h)


# ---- swimming pool ------------------------------------------------------------------------------------
@piece('pool', (-112., -28., 2.), (130, 380, 1500))
def pool(p, lod):
    """25 m pool with six lanes, a small teaching pool, changing hut and boundary wall."""
    with p.at(0, 0, 0, 1):
        X, Y = 23.2, 18.2
        z = LIFT[lod]
        big, small = rect2(-15, -3.2, 10, 11.8), rect2(13.6, 2., 20.4, 11.)
        p.flat(rect2(-X, -Y, X, Y).difference(big).difference(small), z, 'floor_tile', 'd9c8b4')
        for q, t in ((big, '2f9fc6'), (small, '56bcd4')):
            a, b, c, d = q.bounds
            p.flat(q, z-.03, 'glass', t, a=5)
            if lod == 0:
                p.flat(q.buffer(.32, join_style='mitre').difference(q), z+.06, 'marble', 'eef0ee')
                rim = [c0[:2] for c0 in sh.orient_polygons(q.buffer(.32, join_style='mitre')).exterior.coords]
                for u, v in zip(rim, rim[1:]):
                    p.quad((*u, z), (*v, z), (*v, z+.06), (*u, z+.06), 'marble', 'dfe2e0')
                rim = [c0[:2] for c0 in sh.orient_polygons(q).exterior.coords]
                for u, v in zip(rim, rim[1:]):
                    p.quad((*v, z-.03), (*u, z-.03), (*u, z+.06), (*v, z+.06), 'floor_tile', '7fc4d6')
            p.block(q, -1, .95)
        if lod < 2:
            for k in range(1, 6):                                                      # lane ropes
                y = -3.2+15*k/6
                m = 25 if lod == 0 else 5
                for j in range(m):
                    x = -15+25*j/m
                    p.box(x, x+25/m, y-.05, y+.05, z-.04, z+.04, 'paint', ('d23b2e' if j < 3 or j > m-4 else 'f3f3ef' if j % 2 else '2470a8'), skip='bew')
        if lod == 0:
            for k in range(6):
                y = -3.2+15*(k+.5)/6
                p.box(10.45, 11.1, y-.28, y+.28, z, .62, 'marble', 'eef0ee', skip='b')
                p.box(10.4, 11.15, y-.3, y+.3, .62, .68, 'paint', '2470a8')
                p.block([(10.45, y-.3), (11.15, y-.3), (11.15, y+.3), (10.45, y+.3)], 0, .7)
                p.sign(str(k+1), 11.17, y, .36, .3, .3, 'letters', fg='20262b', deg=90)
            for x, y in ((-10, -3.2), (5, -3.2), (-10, 11.8), (5, 11.8)):                 # pool ladders
                s = -1 if y < 0 else 1
                for u in (-.25, .25):
                    p.tube([(x+u, y-s*.25, -.0), (x+u, y-s*.2, .75), (x+u, y+s*.35, .8), (x+u, y+s*.5, .05)], .022, 'metal', 'd3d7d9', 6)
            with p.at(-2.5, 13.8, z):                                                   # lifeguard chair
                for a in (-.4, .4):
                    p.tube([(a, .5, 0), (a*.8, .1, 1.7), (a, -.5, 0)], .03, 'metal', 'f0f0ec', 6)
                p.box(-.34, .34, -.15, .4, 1.7, 1.76, 'paint', 'd23b2e'); p.box(-.34, .34, .36, .4, 1.76, 2.3, 'paint', 'd23b2e')
                p.block([(-.45, -.55), (.45, -.55), (.45, .55), (-.45, .55)], 0, 2)
            for k, x in enumerate((-19.5, -8., 2., 14.)):
                bench(p, f'pool-bench-{k+1}', x, 15.8, z, 1.8, 0, 'e9ebea', 2)
            for x, y in ((-20, 8.), (17., -1.4)):                                       # sun umbrellas
                p.cyl(x, y, z, 2.5, .03, 'metal', 'e9ebea', 6)
                for k in range(8):
                    a, b = 2*pi*k/8, 2*pi*(k+1)/8
                    f = [(x, y, 2.6), (x+1.5*cos(a), y+1.5*sin(a), 2.15), (x+1.5*cos(b), y+1.5*sin(b), 2.15)]
                    t = '2470a8' if k % 2 else 'f3f3ef'
                    p.face(f, 'fabric', t); p.face(f[::-1], 'fabric', t)
                p.block(Point(x, y).buffer(.08, 1), 0, 2.2)
            p.walk(rect2(-X, -Y, X, Y), z)
            p.spot('pool-view', 'view', -2., -5.5, z, 90, label='Swimming pool')
        # changing hut with a red tiled roof along the south side
        with p.at(-17., -17.4, 0):
            L, B, h = 24., 5., 3.1
            cs = [(0, 0), (L, 0), (L, B), (0, B)]
            for i in range(4):
                a, b = cs[i], cs[(i+1) % 4]
                with p.along(a, b) as q:
                    holes = [(q*.12, q*.12+1., .1, 2.2), (q*.36, q*.36+1., .1, 2.2), (q*.62, q*.62+1., .1, 2.2), (q*.86, q*.86+1., .1, 2.2)] if i == 2 else []
                    vents = [(q*(k+.5)/6-.5, q*(k+.5)/6+.5, 2.3, 2.7) for k in range(6)] if q > 8 else []
                    vface(p, rect2(0, -.3, q, h).difference(sh.union_all([rect2(o[0], o[2], o[1], o[3]) for o in holes+vents]) if (holes or vents) and lod < 2 else Polygon()), 0, 'plaster', 'dfeaf0')
                    p.quad((0, -.02, -.3), (q, -.02, -.3), (q, -.02, .0), (0, -.02, .0), 'plaster', '2470a8') if not holes else None
                    for o in holes if lod < 2 else []:
                        leaf(p, *o, 'c99a6a')
                    for o in vents if lod < 2 else []:
                        p.quad((o[0], .08, o[2]), (o[1], .08, o[2]), (o[1], .08, o[3]), (o[0], .08, o[3]), 'paint', '2c3236')
                    if holes and lod == 0:
                        p.sign('CHANGING ROOMS', q*.5, -.05, 2.62, 3., .3, 'board', bg='2470a8')
                        for x in (4., 12., 20.):
                            p.light(x, -.4, 2.8, 'wall', 'fff0d6', .8)
            p.roof_pitched(rect2(0, 0, L, B), h, 20, .8, 'clay_tile', 'b4beb8')
            p.block(rect2(0, 0, L, B), -.5, h)
        # boundary: low wall with railings, gate on the east side
        wall = [((-X, -Y), (X, -Y)), ((X, -Y), (X, -9.5)), ((X, -6.5), (X, Y)), ((X, Y), (-X, Y)), ((-X, Y), (-X, -Y))]
        for a, b in wall:
            with p.along(a, b) as q:
                p.box(0, q, -.1, .1, -.7, .9, 'plaster', 'e9e2d2', skip='b')
                p.box(0, q, -.14, .14, .9, .98, 'concrete', CONC)
                if lod < 2:
                    p.quad((0, 0, .98), (q, 0, .98), (q, 0, 2.2), (0, 0, 2.2), 'mesh', '7f8f98') if lod else None
                if lod == 0:
                    for t in (1.1, 2.15):
                        p.box(0, q, -.02, .02, t, t+.04, 'metal', '2f5f86', skip='ew')
                    for k in range(int(q/.16)):
                        p.box(.08+k*.16-.009, .08+k*.16+.009, -.009, .009, .98, 2.28, 'metal', '2f5f86', skip='tb')
                p.block([(0, -.12), (q, -.12), (q, .12), (0, .12)], -.7, 2.2)
        for y in (-9.5, -6.5):
            p.box(X-.25, X+.25, y-.25, y+.25, -.6, 2.6, 'plaster', 'e9e2d2', skip='b')
            p.block([(X-.25, y-.25), (X+.25, y-.25), (X+.25, y+.25), (X-.25, y+.25)], -.6, 2.6)
        if lod == 0:
            with p.at(X, -6.5, 0, -90):
                p.box(.1, 2.9, -.08, -.02, 2.62, 3.2, 'paint', '2470a8')
                p.box(.1, .2, -.08, -.02, 2.3, 2.7, 'metal', '2f5f86'); p.box(2.8, 2.9, -.08, -.02, 2.3, 2.7, 'metal', '2f5f86')
            with p.at(X, 0, 0, 90):
                p.sign('SWIMMING POOL', -8., -.1, 2.9, 2.6, .36, 'letters', fg='f4f7f7')
            for x, y in ((-21.5, 16.6), (0, 16.8), (21.4, 16.6), (21.4, -4.)):
                lamp(p, x, y, z)
