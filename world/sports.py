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
    z, zl = Z0 if lod < 2 else .12, Z0+.012 if lod == 0 else Z0+.03
    with on(p):
        turf = stad(36.15, n).intersection(rect2(-57.25, -35.6, 57.25, 35.6))
        lanes = stad(R8+.12, n).union(rect2(-71, -R8-.12, 69, -R0))
        p.flat(lanes.difference(stad(R0, n)), z, 'track', 'ffffff')
        p.flat(stad(R0, n).difference(turf), z, 'track', 'ffeee4')
        p.flat(turf, z+.005, 'turf', 'ffffff')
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
    p.flat(rect2(-39.2, c-.72, 21.2, c+.72), Z0, 'track', 'ffffff')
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
