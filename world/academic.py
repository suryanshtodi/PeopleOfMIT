"""Academic side of campus: AB1 to AB5, NLH, library, KEF, chemical block, the stall row and Design.

Most code works in campus coordinates (e, n) with z measured from the building's base: see campus().
"""
from contextlib import contextmanager
from math import acos, atan2, ceil, cos, degrees, hypot, pi, radians, sin, sqrt
import random
import shapely as sh
import shapely.affinity
from shapely.geometry import LineString, Point, Polygon, box as rect2
from build import piece
import place

CREAM, OFFWHITE, BRICK = 'e9dfc8', 'e9e6de', 'ffe9de'
STEEL, DARK = 'c4c8ca', '2a3036'
INTERIORS = True            # the finished lobbies of AB3, AB4 and AB5; False closes their doors and drops them


def interior(*a, **k):
    return piece(*a, **k) if INTERIORS else (lambda fn: fn)


@contextmanager
def campus(p):
    """Local x, y become campus east, north. z stays relative to the piece's base."""
    with p.at(-p.origin[0], -p.origin[1]):
        yield p


def lod0(p):
    return p.lod == 0


def gz(p, e, n):
    """Finished ground height at campus (e, n), relative to the piece's base."""
    return place.ground(round(e, 1), round(n, 1))-p.origin[2]


# ---- paths. The outside of a wall path is on the right of the direction of travel, as in kit.along ----
def arc(cx, cy, r, a0, a1, n):
    return [(cx+r*cos(radians(a0+(a1-a0)*k/n)), cy+r*sin(radians(a0+(a1-a0)*k/n))) for k in range(n+1)]


def arc3(a, m, b, n):
    """Circular arc from a through m to b."""
    d = 2*(a[0]*(m[1]-b[1])+m[0]*(b[1]-a[1])+b[0]*(a[1]-m[1]))
    s = [q[0]**2+q[1]**2 for q in (a, m, b)]
    cx = (s[0]*(m[1]-b[1])+s[1]*(b[1]-a[1])+s[2]*(a[1]-m[1]))/d
    cy = (s[0]*(b[0]-m[0])+s[1]*(a[0]-b[0])+s[2]*(m[0]-a[0]))/d
    t = [degrees(atan2(q[1]-cy, q[0]-cx)) for q in (a, m, b)]
    span = (t[2]-t[0]) % 360
    if (t[1]-t[0]) % 360 > span:
        span -= 360
    return arc(cx, cy, hypot(a[0]-cx, a[1]-cy), t[0], t[0]+span, n)


def dist(a, b):
    return hypot(b[0]-a[0], b[1]-a[1])


def norms(pts, closed=False):
    """Unit normal on the right of travel at each vertex, averaged between neighbours."""
    n = [((b[1]-a[1])/(dist(a, b) or 1), -(b[0]-a[0])/(dist(a, b) or 1)) for a, b in zip(pts, pts[1:])]
    out = []
    for i in range(len(pts)):
        a = n[i-1] if i else (n[-1] if closed else n[0])
        b = n[i] if i < len(n) else (n[0] if closed else n[-1])
        x, y = a[0]+b[0], a[1]+b[1]
        h = hypot(x, y) or 1
        out.append((x/h, y/h, max(.35, h/2)))          # third value: cosine of the half angle, for mitres
    return out


def offs(pts, d, closed=False):
    return [(q[0]+n[0]*d/n[2], q[1]+n[1]*d/n[2]) for q, n in zip(pts, norms(pts, closed))]


def thin(p, pts):
    """Fewer points for the farther levels of detail."""
    return pts if p.lod == 0 else [c[:2] for c in LineString(pts).simplify((0, .12, .5)[p.lod]).coords]


def split(pts, step):
    """Subdivide straight runs so that no segment is much longer than step."""
    out = [pts[0]]
    for a, b in zip(pts, pts[1:]):
        n = max(1, round(dist(a, b)/step))
        out += [(a[0]+(b[0]-a[0])*k/n, a[1]+(b[1]-a[1])*k/n) for k in range(1, n+1)]
    return out


def strip(p, pts, z0, z1, mat, tint, smooth=True, closed=False, a=255):
    """Vertical surface along a path with continuous texture. z0, z1 are numbers or one height per point."""
    f = z0 if isinstance(z0, (list, tuple)) else [z0]*len(pts)
    g = z1 if isinstance(z1, (list, tuple)) else [z1]*len(pts)
    ns, s = norms(pts, closed), 0.
    for i, (q, r) in enumerate(zip(pts, pts[1:])):
        L = dist(q, r)
        n, m = ns[i], ns[i+1]
        p.face([(*q, f[i]), (*r, f[i+1]), (*r, g[i+1]), (*q, g[i])], mat, tint, a,
               normals=[(n[0], n[1], 0), (m[0], m[1], 0), (m[0], m[1], 0), (n[0], n[1], 0)] if smooth else None,
               uv=[(s, f[i]), (s+L, f[i+1]), (s+L, g[i+1]), (s, g[i])])
        s += L


def course(p, pts, z0, z1, out, back, mat, tint, soffit=None, smooth=True, closed=False, ends=True, top=None):
    """Band with thickness that follows a path: from `back` inside it to `out` outside it."""
    a, b = offs(pts, out, closed), offs(pts, -back, closed)
    strip(p, a, z0, z1, mat, tint, smooth, closed)
    for i in range(len(pts)-1):
        p.face([(*b[i], z1), (*a[i], z1), (*a[i+1], z1), (*b[i+1], z1)], mat, top or tint)
        if soffit is not False and p.lod < 2:
            p.face([(*a[i], z0), (*b[i], z0), (*b[i+1], z0), (*a[i+1], z0)], mat, soffit or tint)
    if ends and not closed and p.lod < 2:
        p.face([(*b[0], z0), (*a[0], z0), (*a[0], z1), (*b[0], z1)], mat, tint)
        p.face([(*a[-1], z0), (*b[-1], z0), (*b[-1], z1), (*a[-1], z1)], mat, tint)


BLUE = ('2f7089', '357f9a', '3d8ca8', '2b677f', '4596b0', '31768f')
GREEN = ('26382f', '2c4035', '22322c', '30463a', '293c36')
SMOKE = ('39454c', '414e55', '33404a', '46545b')


def curtain(p, pts, z0, z1, rows=2, pane=1.2, tints=BLUE, frame='26323a', bar=.06, smooth=False, closed=False, skip=None, seed=1):
    """Framed glass wall. rows: number of rows, or explicit heights between z0 and z1. skip(i, j) leaves out a pane."""
    if p.lod:
        strip(p, thin(p, pts), z0, z1, 'glass', tints[1], smooth, closed, 60)
        return
    rnd = random.Random(seed)
    zs = [z0+(z1-z0)*k/rows for k in range(rows+1)] if isinstance(rows, int) else [z0, *rows, z1]
    q = split(pts, pane)
    ns, s = norms(q, closed), 0.
    for i, (a, b) in enumerate(zip(q, q[1:])):
        L = dist(a, b)
        room = rnd.randrange(0, 250) if i % 3 == 0 or i == 0 else room
        for j, (lo, hi) in enumerate(zip(zs, zs[1:])):
            if skip and skip(i, j):
                continue
            n, m = (ns[i], ns[i+1]) if smooth else ((b[1]-a[1], a[0]-b[0]),)*2
            p.face([(*a, lo), (*b, lo), (*b, hi), (*a, hi)], 'glass', rnd.choice(tints), (room+37*j) % 250,
                   normals=[(n[0], n[1], 0), (m[0], m[1], 0), (m[0], m[1], 0), (n[0], n[1], 0)] if smooth else None,
                   uv=[(s, lo), (s+L, lo), (s+L, hi), (s, hi)])
        with p.along(a, b):
            t = bar/2
            up = next((zs[j+1] for j in range(len(zs)-1) if skip and skip(i, j)), None)
            p.box(-t, t, -bar, .0, z0, z1, 'metal', frame, skip='ntb')
            if i == len(q)-2 and not closed:
                p.box(L-t, L+t, -bar, .0, z0, z1, 'metal', frame, skip='ntb')
            for j, z in enumerate(zs):
                if up is not None and z < up-.01:
                    continue
                lo, hi = (z, z+bar) if j == 0 else (z-bar, z) if j == len(zs)-1 else (z-t, z+t)
                p.box(t, L-t, -bar*.8, .0, lo, hi, 'metal', frame, skip='new')
        s += L


def panels(p, pts, z0, z1, out, back, tint='e6eaec', joint=1.15, soffit='cfd3d4', smooth=True, closed=False, mat='paint', dark='8f979b'):
    """Composite-panel fascia with fine vertical joints."""
    q = split(pts, joint) if p.lod == 0 else thin(p, pts)
    course(p, q, z0, z1, out, back, mat, tint, soffit, smooth, closed)
    if p.lod == 0:
        for a, b in zip(offs(q, out, closed), offs(q, out, closed)[1:]):
            with p.along(a, b):
                p.box(-.012, .012, -.008, 0, z0, z1, 'paint', dark, skip='ntb')


def far(p, poly, z0, z1, tint, bay=3.4, floor=3.6, roof=('concrete', 'a9a79f')):
    """Distant stand-in for a storeyed building: painted-on windows and a flat cap."""
    for part in sh.get_parts(poly):
        part = sh.orient_polygons(part)
        for ring in (part.exterior, *part.interiors):
            cs = [c[:2] for c in ring.coords]
            for a, b in zip(cs, cs[1:]):
                n, k = max(1, round(dist(a, b)/bay)), max(1, round((z1-z0)/floor))
                p.face([(*a, z0), (*b, z0), (*b, z1), (*a, z1)], 'windows', tint, uv=[(0, 0), (n, 0), (n, k), (0, k)])
        p.flat(part, z1, *roof)


def solid(p, poly, z0, z1):
    """Collision for a footprint that may have courtyards."""
    for part in sh.get_parts(poly):
        if part.geom_type != 'Polygon' or part.area < .01:
            continue
        if len(part.interiors):
            x0, y0, x1, y1 = part.bounds
            c = part.interiors[0].centroid
            for half in (rect2(x0-1, y0-1, c.x, y1+1), rect2(c.x, y0-1, x1+1, y1+1)):
                solid(p, part.intersection(half), z0, z1)
        else:
            p.block(part, z0, z1)


def edges(poly):
    r = [c[:2] for c in sh.orient_polygons(poly).exterior.coords]
    return list(zip(r, r[1:]))


def shift(a, b, s, d=0.):
    """Point s metres along a->b and d metres to the right (outside) of it."""
    L = dist(a, b)
    ux, uy = (b[0]-a[0])/L, (b[1]-a[1])/L
    return a[0]+ux*s+uy*d, a[1]+uy*s-ux*d


def inset(p, x0, x1, z0, z1, d, mat, tint, wins=(), lip=None):
    """Panel set back d behind the current wall frame, with its own openings. Pair it with a 'void' opening."""
    p.wall((x0, d), (x1, d), z0, z1, mat, tint, [dict(o, x0=o['x0']-x0, x1=o['x1']-x0) for o in wins])
    if lip and p.lod == 0:
        for q in ((x0-.1, x1+.1, z1, z1+.12), (x0-.1, x1+.1, z0-.12, z0), (x0-.12, x0, z0, z1), (x1, x1+.12, z0, z1)):
            p.box(q[0], q[1], -.06, .02, q[2], q[3], 'plaster_old', lip, skip='n')


def mix(a, b, t):
    """Hex colour t of the way from a to b."""
    return ''.join(f'{round(int(a[i:i+2], 16)*(1-t)+int(b[i:i+2], 16)*t):02x}' for i in (0, 2, 4))


def stains(p, L, z, n, seed=1, tint='6f675c', mat='plaster_old', most=1.6):
    """Faint rain streaks below a ledge at height z, in a wall frame of length L."""
    if p.lod:
        return
    tint = mix(tint, 'e9e3d6', .5)
    rnd = random.Random(seed)
    for _ in range(n):
        x, w, h = rnd.uniform(.2, max(.3, L-.5)), rnd.uniform(.04, .16), rnd.uniform(.3, most)
        p.face([(x+w*.1, -.012, z-h), (x+w*.8, -.012, z-h*rnd.uniform(.6, 1)), (x+w, -.012, z), (x, -.012, z)], mat, tint)


def glassdoor(p, x, y, z, w, h, glass='51636b'):
    """Closed pair of frameless glass doors with a frosted band and long steel pulls, in a wall frame."""
    if p.lod:
        return
    y -= .09
    p.face([(x-w/2, y, z), (x+w/2, y, z), (x+w/2, y, z+h), (x-w/2, y, z+h)], 'glass', glass, 20)
    for u in (x-w/2, x, x+w/2):
        p.box(u-.02, u+.02, y-.02, y+.02, z, z+h, 'metal', 'c9ced0', skip='tb')
    p.box(x-w/2, x+w/2, y-.03, y+.03, z+h, z+h+.07, 'metal', 'c9ced0')
    for s in (-1, 1):
        p.quad((x+s*w/4-w/4+.05, y-.006, z+1.1), (x+s*w/4+w/4-.05, y-.006, z+1.1), (x+s*w/4+w/4-.05, y-.006, z+1.32), (x+s*w/4-w/4+.05, y-.006, z+1.32), 'paint', 'b9c6c8')
        p.tube([(x+s*.12, y-.07, z+.75), (x+s*.12, y-.07, z+1.75)], .018, 'metal', 'e2e6e8', 6)


def solar(p, x, y, z, w, d, tilt=9., cols=None):
    """One rack of panels, w along x and d up the slope towards +y, on short legs."""
    if p.lod == 2:
        return
    rise = d*sin(radians(tilt))
    y1 = y+d*cos(radians(tilt))
    p.quad((x, y, z+.35), (x+w, y, z+.35), (x+w, y1, z+.35+rise), (x, y1, z+.35+rise), 'solar', 'ffffff')
    if p.lod == 0:
        p.quad((x, y1, z+.31+rise), (x+w, y1, z+.31+rise), (x+w, y, z+.31), (x, y, z+.31), 'metal', '9a9ea0')
        for k in range(1, round(w/1.05)):
            xx = x+k*w/round(w/1.05)
            p.quad((xx-.012, y, z+.355), (xx+.012, y, z+.355), (xx+.012, y1, z+.355+rise), (xx-.012, y1, z+.355+rise), 'metal', 'c9cdd0')
        for k in range(max(2, round(w/3))+1):
            xx = x+.1+(w-.2)*k/max(2, round(w/3))
            p.box(xx-.03, xx+.03, y+.1, y+.16, z, z+.36, 'metal', 'a7abad', skip='tb')
            p.box(xx-.03, xx+.03, y1-.16, y1-.1, z, z+.34+rise, 'metal', 'a7abad', skip='tb')


def tank(p, x, y, z, r=.75, h=1.5, tint='1e2022'):
    p.lathe([(r, z+.15), (r, z+h*.8), (r*.75, z+h*.95), (.25, z+h), (0, z+h)], 'paint', tint, 14, x, y)
    if p.lod == 0:
        p.box(x-r, x+r, y-r, y+r, z, z+.15, 'concrete', 'b0aca2', skip='b')


def ac(p, x, z, y=0.):
    """Split-AC outdoor unit on the outside of the current wall frame."""
    if p.lod:
        return
    p.box(x-.42, x+.42, y-.36, y-.05, z, z+.6, 'paint', 'e4e3dc')
    n = 12
    p.face([(x-.1+.22*cos(2*pi*k/n), y-.364, z+.3+.22*sin(2*pi*k/n)) for k in range(n)], 'metal', '4d5153')
    for dx in (-.3, .3):
        p.box(x+dx-.02, x+dx+.02, y-.34, y, z-.05, z, 'metal', '777b7d')
    p.tube([(x+.38, y-.1, z+.1), (x+.38, y-.05, z-.9)], .02, 'paint', 'd9d6cc', 4)


def pot(p, x, y, z, s=1., plant=True):
    """Terracotta pot with a small areca-like plant."""
    if p.lod == 2:
        return
    p.lathe([(.13*s, z), (.2*s, z+.3*s), (.23*s, z+.3*s), (.23*s, z+.36*s), (.17*s, z+.36*s), (0, z+.33*s)], 'clay_tile', 'e8b8a0', 9, x, y)
    if plant and p.lod == 0:
        rnd = random.Random(round(x*31+y*17))
        for k in range(9):
            a, h, r = 2*pi*k/9+rnd.random(), rnd.uniform(.5, .95)*s, rnd.uniform(.25, .5)*s
            q = [(x, y, z+.33*s), (x+r*.5*cos(a), y+r*.5*sin(a), z+.33*s+h), (x+r*1.1*cos(a), y+r*1.1*sin(a), z+.33*s+h*.8)]
            w = (-sin(a)*.05*s, cos(a)*.05*s)
            for u, v, wa, wb in ((q[0], q[1], .3, 1.), (q[1], q[2], 1., .1)):
                f = [(u[0]-w[0]*wa, u[1]-w[1]*wa, u[2]), (u[0]+w[0]*wa, u[1]+w[1]*wa, u[2]), (v[0]+w[0]*wb, v[1]+w[1]*wb, v[2]), (v[0]-w[0]*wb, v[1]-w[1]*wb, v[2])]
                p.face(f, 'fabric', rnd.choice(('5f8a35', '6f9a3c', '4d7a2e'))); p.face(f[::-1], 'fabric', '557f31')


def tubelight(p, x, y, z, along_x=True):
    a, b = ((.6, .04) if along_x else (.04, .6))
    if p.lod == 0:
        p.box(x-a, x+a, y-b, y+b, z-.05, z, 'paint', 'e8e8e4', skip='t')
        p.box(x-a*.96, x+a*.96, y-b*.6, y+b*.6, z-.08, z-.05, 'glow', 'f4f7ff', skip='t')
    p.light(x, y, z-.1, 'tube', 'eef4ff', 1.)


def fan(p, x, y, z, drop=.5):
    if p.lod:
        return
    p.tube([(x, y, z), (x, y, z-drop)], .015, 'metal', 'd8d8d4', 5)
    p.cyl(x, y, z-drop-.12, z-drop, .11, 'paint', 'ded9cc', 8)
    for k in range(3):
        a = radians(120*k+20)
        c, s = cos(a), sin(a)
        q = [(x+c*r-s*w, y+s*r+c*w, z-drop-.06) for r, w in ((.1, -.05), (.62, -.075), (.62, .075), (.1, .05))]
        p.face(q, 'paint', 'e6e1d4'); p.face(q[::-1], 'paint', 'cfcabe')


def bench(p, id, x, y, z, w=1.8, deg=0., tint='3b6ea5', seats=3, back=True, mat='metal'):
    """Waiting bench. The sitter faces local -y."""
    with p.at(x, y, z, deg):
        p.box(-w/2, w/2, -.24, .2, .42, .47, mat, tint)
        if back:
            p.box(-w/2, w/2, .2, .24, .5, .9, mat, tint)
        for s in (-1, 1):
            p.box(s*(w/2-.15)-.03, s*(w/2-.15)+.03, -.2, .22, 0, .42, 'metal', '6b6f72', skip='tb')
        p.block([(-w/2, -.24), (w/2, -.24), (w/2, .24), (-w/2, .24)], 0, .47)
        for k in range(seats if id else 0):
            p.spot(f'{id}-{k+1}', 'seat', -w/2+w*(k+.5)/seats, 0, .47)


def pierced(p, L, z0, z1, mat, tint, ops, depth=.2):
    """Wall with openings in a wall frame. Level 1 keeps the wall whole and lays the glass on it, which halves the triangles."""
    if p.lod != 1:
        return p.wall((0, 0), (L, 0), z0, z1, mat, tint, ops, depth=depth)
    p.face([(0, 0, z0), (L, 0, z0), (L, 0, z1), (0, 0, z1)], mat, tint)
    for o in ops:
        p.face([(o['x0'], -.05, o['z0']), (o['x1'], -.05, o['z0']), (o['x1'], -.05, o['z1']), (o['x0'], -.05, o['z1'])], 'glass', o.get('glass', '3d4f58'))


def flight(p, x0, x1, y0, z0, n, rise, run=.3, mat='granite', tint='cbbfae', kerb='ddd6c8', h=.22):
    """Stairs climbing towards +y with sloping kerbs on both sides."""
    p.stairs(x0, x1, y0, z0, n, rise, run, mat, tint)
    if p.lod:
        return
    y1, z1 = y0+n*run, z0+n*rise
    for x in (x0-.2, x1):
        a = [(x, y0-.05, z0-.35), (x, y1, z0-.35), (x, y1, z1+h), (x, y0-.05, z0+h)]
        b = [(x+.2, v, w) for _, v, w in a]
        p.face(a[::-1], 'plaster', kerb); p.face(b, 'plaster', kerb)
        p.face([a[3], b[3], b[2], a[2]], 'plaster', kerb)
        p.face([a[0], b[0], b[3], a[3]], 'plaster', kerb)


def noticeboard(p, x, z, w=2.2, h=1.2, y=0., cloth='2f6b3f', seed=3):
    """Glass-front notice board with paper on it, on the current wall frame."""
    if p.lod:
        return
    p.box(x-w/2-.05, x+w/2+.05, y-.07, y, z-.05, z+h+.05, 'wood', 'c9a784', skip='n')
    p.quad((x-w/2, y-.075, z), (x+w/2, y-.075, z), (x+w/2, y-.075, z+h), (x-w/2, y-.075, z+h), 'fabric', cloth)
    rnd = random.Random(seed)
    for k in range(int(w*3)):
        u, v = x-w/2+.06+rnd.random()*(w-.35), z+.05+rnd.random()*(h-.42)
        p.quad((u, y-.08-.001*k, v), (u+.21, y-.08-.001*k, v), (u+.21, y-.08-.001*k, v+.3), (u, y-.08-.001*k, v+.3), 'paint', rnd.choice(('f5f3ea', 'ffffff', 'f2e7b8', 'dfeaf5')))


def gallery(p, a, b, zs, h, depth=2.4, bay=3.6, wall='e9e6de', back='ded6cf', dado='5f7f98', grille='7d6f62', pier=.42,
            parapet=.95, lintel=.55, doors=2, open_=(), floor='cfc9bc', lights=True, top=True, seed=1, ends=(True, True), core=True, mat='plaster_old'):
    """Storeys of open corridor behind the wall line a->b, corridor `depth` deep, back wall included.

    zs: floor heights; h storey height. open_: (level, bay) pairs with no parapet, for steps and entrances.
    Back wall collision is left to the caller. core=False models only the front: the caller adds floors, ceilings and back walls.
    Returns the bay count and width.
    """
    with p.along(a, b) as L:
        n = max(1, round(L/bay))
        w = L/n
        if p.lod == 2:
            p.face([(0, 0, zs[0]), (L, 0, zs[0]), (L, 0, zs[-1]+h), (0, 0, zs[-1]+h)], 'windows', wall, uv=[(0, 0), (n, 0), (n, len(zs)), (0, len(zs))])
            return n, w
        for lv, z in enumerate(zs):
            if core:
                p.box(0, L, .02, depth, z-.02, z, 'floor_tile', floor, skip='nsewb')
                p.face([(0, depth, z+h-.12), (L, depth, z+h-.12), (L, 0, z+h-.12), (0, 0, z+h-.12)], 'plaster', 'e6e2da')
            p.box(0, L, -.05, .22, z+h-lintel, z+h, mat, wall, skip='ew')
            for k in range(n+1):
                x = min(max(k*w, pier/2), L-pier/2)
                p.box(x-pier/2, x+pier/2, -.12, .3, z-(.02 if lv else 0), z+h-lintel+.01, mat, wall, skip='tbn' if p.lod else 'tb')
                p.block([(x-pier/2, -.1), (x+pier/2, -.1), (x+pier/2, .3), (x-pier/2, .3)], z, z+h-.3)
            for k in range(n):
                if (lv, k) in open_:
                    continue
                x0, x1 = k*w+pier/2, (k+1)*w-pier/2
                g = [dict(x0=.28, x1=x1-x0-.28, z0=z+.3, z1=z+.72, fill='void')] if grille and p.lod == 0 else ()
                p.wall((x0, 0), (x1, 0), z, z+parapet, mat, wall, g, depth=.1)
                if grille and p.lod == 0:
                    p.quad((x0+.28, .06, z+.3), (x1-.28, .06, z+.3), (x1-.28, .06, z+.72), (x0+.28, .06, z+.72), 'paint', '4a4440')
                    m = int((x1-x0-.56)/.13)
                    for i in range(1, m):
                        xx = x0+.28+(x1-x0-.56)*i/m
                        p.box(xx-.03, xx+.03, .0, .05, z+.3, z+.72, 'concrete', grille, skip='ntb')
                    p.box(x0+.28, x1-.28, -.005, .05, z+.48, z+.54, 'concrete', grille, skip='new')
                if p.lod == 0:
                    p.box(x0, x1, -.04, .2, z+parapet, z+parapet+.07, mat, wall, skip='ew')
                    p.face([(x1, .16, z), (x0, .16, z), (x0, .16, z+parapet), (x1, .16, z+parapet)], 'plaster', back)
                p.block([(x0, -.05), (x1, -.05), (x1, .2), (x0, .2)], z, z+parapet+.07)
            if not core:
                continue
            # back wall: doors and windows by bay, dado below
            ops = []
            for k in range(n):
                if doors and k % doors == doors-1:
                    ops.append(dict(x0=(k+.5)*w-.55, x1=(k+.5)*w+.55, z0=z, z1=z+2.15, fill='door', frame='6d4a30', glass='4a3626', nx=2, nz=1))
                else:
                    ops.append(dict(x0=(k+.5)*w-.8, x1=(k+.5)*w+.8, z0=z+1.05, z1=z+2.3, frame='d8d4c8', glass='3f4a50', nx=3, nz=2))
            if p.lod:
                ops = [dict(o, fill='window') for o in ops]
            p.wall((0, depth), (L, depth), z, z+h-.12, 'plaster', back, ops, depth=.1)
            if dado and p.lod == 0:
                x = 0.
                for o in [q for q in ops if q.get('fill') == 'door']+[dict(x0=L, x1=L)]:
                    if o['x0'] > x+.05:
                        p.box(x, o['x0'], depth-.012, depth, z, z+.98, 'paint', dado, skip='newb')
                    x = o['x1']
            p.walk([(0, 0), (L, 0), (L, depth), (0, depth)], z)
            if lights:
                for k in range(0, n, 2):
                    tubelight(p, (k+.5)*w, depth*.5, z+h-.12)
            if p.lod == 0 and lv == 0 and n > 5:
                noticeboard(p, w*.5+.0, z+1.15, 1.7, .9, depth-.02, seed=seed)
        for e, x in zip(ends, (0, L)) if core else ():
            if not e:
                z0, z1 = zs[0], zs[-1]+h
                q = [(x, 0, z0), (x, depth, z0), (x, depth, z1), (x, 0, z1)]
                p.face(q, 'plaster', back); p.face(q[::-1], 'plaster', back)
        if top:
            p.box(0, L, -.35, .2, zs[-1]+h-.02, zs[-1]+h+.28, mat, wall)
            if p.lod == 0:
                stains(p, L, zs[-1]+h-.02, int(L/1.6), seed, 'a89f90')
        for z in zs[1:]:
            p.box(0, L, -.18, .02, z-.14, z+.02, mat, wall, skip='n')
            stains(p, L, z-.14, int(L/2), seed+round(z), 'b5ab9b', most=.8)
        return n, w


def plain(p, a, b, floors, fh, z0=0., top=None, base=None, bay=3.4, w=1.7, h=1.4, sill=.95, tint=CREAM, trim=None, frame='d8d4c8', glass='3d4f58',
          shade=.45, fins=0., holes=(), skip=(), pipes=1, units=0, dado=None, seed=1, d=.2, jamb=False, coping=True, nx=None, mat='plaster', lite=False):
    """Weathered plaster wall of a storeyed block: windows with sun shades, floor courses, pipes and AC units.

    lite: simpler windows for walls seen from courts. holes: extra openings (doors); skip: (storey, bay) pairs without a window; fins: depth of vertical ribs between bays.
    """
    trim = trim or tint
    top = top or z0+floors*fh+.9
    with p.along(a, b) as L:
        z_ = (min(gz(p, *shift(a, b, L*k/4)) for k in range(5))-1.2) if base is None else base
        n = max(1, int((L-.7)//bay)) if L > 2.4 else 0
        if p.lod == 2:
            k = max(1, round((top-max(z_, z0))/fh))
            p.face([(0, 0, z_), (L, 0, z_), (L, 0, top), (0, 0, top)], 'windows' if n else mat, tint, uv=[(0, (z_-z0)/fh), (max(1, n), (z_-z0)/fh), (max(1, n), (top-z0)/fh), (0, (top-z0)/fh)])
            return
        bw = (L-.7)/max(1, n)
        ops = list(holes)
        for k in range(floors):
            for i in range(n):
                x = .35+(i+.5)*bw
                z = z0+k*fh+sill
                if (k, i) in skip or z < z_+1.5 and z+.2 < gz(p, *shift(a, b, x)) or any(q['x0']-.25 < x+w/2 and x-w/2 < q['x1']+.25 and q['z0'] < z+h and z < q['z1']+.2 for q in holes):
                    continue
                ops.append(dict(x0=x-w/2, x1=x+w/2, z0=z, z1=z+h, frame=frame, glass=glass, sill=not lite, sill_tint=trim, nx=nx or max(2, round(w/.7)), nz=2 if h > 1.2 and not lite else 1, win=True))
        pierced(p, L, z_, top, mat, tint, ops, d)
        for k in range(1, floors+1):
            z = z0+k*fh
            if z < top:
                p.box(0, L, -.07, .02, z-.18, z, mat, trim, skip='new')
        if coping:
            p.box(-.06, L+.06, -.14, .16, top-.1, top+.06, mat, trim, skip='')
        if fins:
            for i in range(n+1):
                x = min(max(.35+i*bw, .14), L-.14)
                p.box(x-.13, x+.13, -fins, .02, z0+.4, top-.1, mat, trim, skip='nb')
        if p.lod:
            return
        for o in ops:
            if o.get('win') and shade:
                p.box(o['x0']-.15, o['x1']+.15, -shade, .02, o['z1']+.04, o['z1']+.12, mat, trim, skip='n')
            if o.get('win') and jamb and not lite:
                for x in (o['x0']-.12, o['x1']):
                    p.box(x, x+.12, -.2, .02, o['z0']-.09, o['z1']+.12, mat, trim, skip='nb')
        if dado:
            p.box(0, L, -.03, 0, max(z_, z0-.6), z0+.75, 'paint', dado, skip='nb')
        rnd = random.Random(seed)
        stains(p, L, top-.1, int(L/1.4), seed, 'a79c8a', most=1.7)
        for o in ops:
            if o.get('win') and rnd.random() < (.12 if lite else .3):
                with p.at(o['x0'], 0):
                    stains(p, w, o['z0']-.09, 2, seed+round(o['x0']*9+o['z0']), 'b0a593', most=.9)
        for k in range(pipes if L > 6 else 0):
            x = .22 if k % 2 == 0 else L-.22
            p.tube([(x, -.09, max(z_, z0-.4)), (x, -.09, top-.3)], .055, 'paint', 'cfc8b8', 6)
        for k in range(units):
            i = rnd.randrange(max(1, n))
            ac(p, .35+(i+.5)*bw+rnd.uniform(-.3, .3), z0+rnd.randrange(floors)*fh+.12)


def ring(p, poly, fn):
    """Call fn(i, a, b) for each wall of a footprint, courtyards included."""
    i = 0
    for part in sh.get_parts(poly):
        part = sh.orient_polygons(part)
        for r in (part.exterior, *part.interiors):
            cs = [c[:2] for c in r.coords]
            for a, b in zip(cs, cs[1:]):
                if dist(a, b) > .05:
                    fn(i, a, b)
                i += 1


def flatroof(p, poly, z, tint='a59d90', parapet=.9, wall=CREAM, mat='concrete'):
    p.flat(poly, z, mat, tint)
    if p.lod < 2 and parapet:
        p.prism(poly.difference(poly.buffer(-.16, join_style='mitre')), z, z+parapet, 'plaster_old', wall)


def gable(p, poly_rect, z, rise, over=.6, mat='sheet_metal', tint='f2f1ec', wall=CREAM, under='cfcabf', wallmat='plaster_old', ends=True):
    """Double-pitched roof over a rectangle given as (e, n, w, d, deg): the ridge runs along the local y axis."""
    e, n, w, d, deg = poly_rect
    with p.at(e, n, z, deg):
        x, y, k = w/2+over, d/2+over, rise/(w/2)
        zl = -over*k
        for s in (-1, 1):
            q = [(s*x, -y, zl), (0, -y, rise), (0, y, rise), (s*x, y, zl)]
            p.face(q if _up(q) else q[::-1], mat, tint)
            if p.lod == 0:
                dn = [(a, b, c-.06) for a, b, c in q]
                p.face(dn if not _up(dn) else dn[::-1], mat, under)
        for s in (-1, 1) if ends else ():
            q = [(-w/2*s, s*d/2, 0), (w/2*s, s*d/2, 0), (0, s*d/2, rise)]
            p.face(q[::-1], wallmat, wall)
        if p.lod == 0:
            for s in (-1, 1):
                for t in (-1, 1):
                    p.tube([(t*x, s*y, zl), (0, s*y, rise)], .05, 'metal', '8b8f90', 4)
            p.box(-.18, .18, -y, y, rise-.02, rise+.06, mat, tint, skip='b')


def _up(q):
    """True when a face points upward."""
    a, b, c = q[:3]
    return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]) > 0


def barrel(p, a, b, w, z0a, z0b, h, rise, tint, posts=3.2, post='6f8593', mat='sheet_metal', truss=True):
    """Covered walkway with a curved roof on round posts, from a to b. z0a, z0b: floor heights at the ends."""
    n = (10, 5, 3)[p.lod]
    with p.along(a, b) as L:
        zf = lambda x: z0a+(z0b-z0a)*x/L
        prof = [(w/2+.35)*cos(pi*k/n)*-1 for k in range(n+1)]
        hh = lambda y: h+rise*(1-(y/(w/2+.35))**2)
        for y0, y1 in zip(prof, prof[1:]):
            q = [(0, y0, zf(0)+hh(y0)), (L, y0, zf(L)+hh(y0)), (L, y1, zf(L)+hh(y1)), (0, y1, zf(0)+hh(y1))]
            p.face(q, mat, tint)
            p.face([(u, v, t-.03) for u, v, t in q][::-1], mat, tint)
        if p.lod == 2:
            return
        m = max(1, round(L/posts))
        for k in range(m+1):
            x = min(max(L*k/m, .1), L-.1)
            for s in (-1, 1):
                p.cyl(x, s*w/2, zf(x)-.8, zf(x)+h, .07, 'metal', post, 10, caps=False)
                if p.lod == 0:
                    p.block(Point(x, s*w/2).buffer(.09, 2), zf(x)-.5, zf(x)+h)
            if p.lod == 0:
                p.tube([(x, y, zf(x)+hh(y)-.06) for y in prof[1:-1]], .035, 'metal', post, 5)
                p.tube([(x, -w/2, zf(x)+h-.02), (x, w/2, zf(x)+h-.02)], .035, 'metal', post, 5)
                if truss:
                    for u, v in ((-w/2, -w/4), (-w/4, 0), (0, w/4), (w/4, w/2)):
                        p.tube([(x, u, zf(x)+h), (x, (u+v)/2, zf(x)+hh((u+v)/2)-.06), (x, v, zf(x)+h)], .018, 'metal', post, 4)
        if p.lod == 0:
            for s in (-1, 1):
                p.tube([(0, s*w/2, zf(0)+h), (L, s*w/2, zf(L)+h)], .045, 'metal', post, 6)


def rough(p, poly, metres, floors, wall, tint, roof):
    """Placeholder massing, replaced building by building."""
    if p.lod == 2:
        return far(p, poly, -1.5, metres, tint, floor=metres/floors, roof=roof)
    h = metres/floors
    p.shell(poly, -1.5, metres, wall, tint, lambda i, a, b, L: p.bays(L, 0, floors, h, 3.4, 1.8, 1.5) if L > 5 else ())
    p.roof_flat(poly, metres, *roof)
    solid(p, poly, -1.5, metres)


# ==== AB5 =========================================================================================
F5 = 3.3                                            # storey height
PINK, BEIGE, SPANDREL, DKGLASS = 'ddc2b1', 'cfb7a3', 'e4dac5', '2a4a69'
W5 = [(-17.9, 704.4), (-1.9, 679.6), (4.5, 669.7), (21.6, 647.2)]          # south-west front, porch between 1 and 2
H5 = [(-3.03, 716.69), (27.74, 740.85), (69.78, 687.93), (39.0, 663.78)]   # court corners: W, N, E, S


def lv5(k):
    """Floor height of storey k. 0 is the forecourt storey; the north-east side stands three storeys lower."""
    return 10.8+F5*k


def low(p, a, b, off=0.):
    """Lowest ground along a line, relative to the base."""
    return min(gz(p, a[0]+(b[0]-a[0])*k/4, a[1]+(b[1]-a[1])*k/4) for k in range(5))-1.2


def wall5(p, a, b, top, brick=None, base=None, tint=PINK, bay=4.6, w=2.1, h=1.25, d=.25, holes=(), pair=False):
    """AB5 wall: square dark windows in every storey that clears the sloping ground, brick below `brick`."""
    with p.along(a, b) as L:
        z0 = low(p, a, b) if base is None else base
        n = max(1, int((L-.8)//bay)) if L > 3.2 else 0
        ops = []
        for k in range(-3, 6):
            z = lv5(k)
            if z+F5 > top+.2 or z < z0+.5:
                continue
            for i in range(n):
                x = L/2+(i-(n-1)/2)*(L-.8)/n if n > 1 else L/2
                if z+.6 < gz(p, *shift(a, b, x)) or any(q['x0']-.3 < x+w/2 and x-w/2 < q['x1']+.3 and q['z0']-.3 < z+.95+h and z+.95 < q['z1']+.3 for q in holes):
                    continue
                for dx in ((-.85, .85) if pair else (0,)):
                    ww = 1.15 if pair else w
                    ops.append(dict(x0=x+dx-ww/2, x1=x+dx+ww/2, z0=z+.95, z1=z+.95+h, frame='39434b', glass=DKGLASS, nx=2, nz=1))
        ops += holes
        if p.lod == 2:
            rows, cols = max(1, round((top-z0)/F5)), max(1, n)
            for lo, hi, m in ((z0, brick or z0, 'b0664a'), (brick or z0, top, tint)):
                if hi > lo:
                    p.face([(0, 0, lo), (L, 0, lo), (L, 0, hi), (0, 0, hi)], 'windows', m, uv=[(0, 0), (cols, 0), (cols, max(1, round((hi-lo)/F5))), (0, max(1, round((hi-lo)/F5)))])
            return
        if brick:
            lo = [o for o in ops if o['z1'] < brick]
            p.wall((0, -.12), (L, -.12), z0, brick, 'brick', BRICK, [dict(o, sill=True, sill_tint=SPANDREL) if o.get('fill', 'window') == 'window' else o for o in lo], depth=d+.12)
            p.box(0, L, -.18, 0, brick, brick+.1, 'plaster_old', 'b9a797', skip='ewb')
            ops = [o for o in ops if o['z0'] > brick]
            z0 = brick
        pierced(p, L, z0, top, 'plaster', tint, ops, d)
        p.box(-.3, L+.3, -.5, .2, top-.1, top+.35, 'plaster_old', 'c3ab99')
        p.box(-.1, L+.1, -.18, .15, top+.35, top+.8, 'plaster_old', 'cdb7a5')
        stains(p, L, top-.1, int(L/1.3), round(a[0]*7+b[1]), '9c8577', most=1.8)


def front5(p, a, b, cols, groups, top, glass=None):
    """Two-tone south-west front. groups: x0, x1, brick storeys; cols: window centres, taken in pairs."""
    with p.along(a, b) as L:
        z0 = low(p, a, b)
        if p.lod == 2:
            for x0, x1, k in groups:
                for lo, hi, m, r in ((z0, lv5(k), 'b0664a', k), (lv5(k), top, PINK, 6-k)):
                    p.face([(x0, -.1, lo), (x1, -.1, lo), (x1, -.1, hi), (x0, -.1, hi)], 'windows', m, uv=[(0, 0), (2, 0), (2, r), (0, r)])
            return
        win = lambda c, k: dict(x0=c-1.05, x1=c+1.05, z0=lv5(k)+.95, z1=lv5(k)+2.2, frame='39434b', glass=DKGLASS, nx=2, nz=1)
        for gi, (x0, x1, nb) in enumerate(groups):
            hb = lv5(nb)+(.55 if nb % 2 == 0 else .35)
            cs = [c for c in cols if x0 < c < x1]
            pan = []                                   # cream panels that join pairs of windows across two storeys
            for c0, c1 in zip(cs[::2], cs[1::2]):
                k = 0
                while k < nb:
                    m = min(nb-k, 2)
                    pan.append((c0-1.05, c1+1.05, lv5(k)+.95, lv5(k+m-1)+2.2, [win(c, j) for c in (c0, c1) for j in range(k, k+m)]))
                    k += 2
            lone = [win(cs[-1], j) for j in range(nb)] if len(cs) % 2 else []
            p.wall((x0, -.2), (x1, -.2), z0, hb, 'brick', BRICK,
                   [dict(x0=q[0]-x0, x1=q[1]-x0, z0=q[2], z1=q[3], fill='void') for q in pan]+[dict(o, x0=o['x0']-x0, x1=o['x1']-x0) for o in lone], depth=.2, reveal=SPANDREL)
            for q in pan:
                inset(p, *q[:4], 0, 'plaster_old', SPANDREL, q[4], lip=None)
                if p.lod == 0:
                    p.box(q[0]-.12, q[1]+.12, -.3, -.18, q[3], q[3]+.14, 'plaster_old', SPANDREL)
                    p.box(q[0]-.12, q[1]+.12, -.3, -.18, q[2]-.14, q[2], 'plaster_old', SPANDREL)
            p.box(x0, x1, -.26, 0, hb, hb+.1, 'plaster_old', '8f7565', skip='b')
            for x, s in ((x0, 1), (x1, -1)):
                q = [(x, 0, z0), (x, -.2, z0), (x, -.2, hb), (x, 0, hb)]
                p.face(q if s > 0 else q[::-1], 'brick', BRICK)
            p.wall((x0, 0), (x1, 0), hb, top, 'plaster', PINK, [dict(win(c, j), x0=c-1.05-x0, x1=c+1.05-x0) for c in cs for j in range(nb, 6)], depth=.28)
            with p.at(x0, -.2):
                stains(p, x1-x0, hb, int((x1-x0)/1.1), gi*5+3, '4f3a32', 'brick_dark', 1.2)
        x1 = groups[-1][1] if glass is None else L
        p.box(-.2, x1+(.6 if glass else .2), -.75, .3, top-.15, top+.45, 'plaster_old', 'b9a090')
        p.box(0, x1, -.4, .2, top+.45, top+.95, 'plaster_old', 'c7ae9c')
        stains(p, x1, top-.15, int(x1), 77, '8d7668', most=1.7)


def batter(p, a, b, a2, b2, z0, z1, mat, tint, recess=(), cream=SPANDREL):
    """Inward-leaning wall from line a-b at z0 to a2-b2 at z1. recess: (s0, s1, zlo, zhi, windows) in metres along the top line."""
    L = dist(a2, b2)
    def P(s, z):
        t, u = (z-z0)/(z1-z0), s/L
        return tuple((a[i]+(b[i]-a[i])*u)*(1-t)+(a2[i]+(b2[i]-a2[i])*u)*t for i in (0, 1))+(z,)
    if p.lod == 2:
        p.face([P(0, z0), P(L, z0), P(L, z1), P(0, z1)], 'windows', 'b0664a', uv=[(0, 0), (4, 0), (4, 3), (0, 3)])
        return
    zs = sorted({z0, z1, *(z for r in recess for z in r[2:4])})
    for lo, hi in zip(zs, zs[1:]):
        x = 0.
        for r in sorted(recess):
            if r[2] < (lo+hi)/2 < r[3]:
                p.face([P(x, lo), P(r[0], lo), P(r[0], hi), P(x, hi)], mat, tint)
                x = r[1]
        p.face([P(x, lo), P(L, lo), P(L, hi), P(x, hi)], mat, tint)
    q0, q1 = shift(a2, b2, 0, -.15), shift(a2, b2, L, -.15)
    for s0, s1, lo, hi, wins in recess:
        Q = lambda s, z: (*shift(q0, q1, s), z)
        for u, v in (((s0, lo), (s1, lo)), ((s1, lo), (s1, hi)), ((s1, hi), (s0, hi)), ((s0, hi), (s0, lo))):
            p.face([P(*v), Q(*v), Q(*u), P(*u)], 'plaster_old', cream)
        p.wall(shift(q0, q1, s0), shift(q0, q1, s1), lo, hi, 'plaster_old', cream,
               [dict(x0=.12, x1=s1-s0-.12, z0=z, z1=z+1.5, frame='39434b', glass=DKGLASS, nx=2, nz=1) for z in wins], depth=.12)


WINGS5 = {  # name: polygon, roof height, roof material and tint
    'sw': ([W5[0], W5[1], W5[2], W5[3], (29.5, 653.3), H5[3], H5[0]], lv5(6), ('concrete', 'b7a794')),
    'se': ([(46.6, 645.8), (53.9, 646.4), (63.5, 648.1), (69.8, 651.0), (77.4, 656.2), (82.6, 662.5), (87.9, 675.5), (83.8, 694.0), H5[2], H5[3], (29.5, 653.3)], lv5(5), ('sheet_metal', 'f4f2ec')),
    'ne': ([(83.8, 694.0), (92.2, 701.5), (74.2, 722.9), (82.3, 728.6), (73.6, 738.5), (65.8, 734.1), (51.5, 749.1), (45.7, 744.2), H5[1], H5[2]], lv5(4), ('concrete', 'a89a88')),
    'nw': ([(25.7, 755.5), (20.2, 755.2), (13.2, 753.8), (5.3, 750.6), (-1.9, 745.7), (-6.9, 740.8), (-11.2, 734.7), (-13.5, 729.5), (-14.4, 724.0), W5[0], H5[0], H5[1], (45.7, 744.2), (43.4, 746.8)], lv5(4), ('sheet_metal', 'f4f2ec')),
    'n': ([(43.4, 746.8), (44.9, 762.7), (28.3, 765.0), (25.7, 755.5)], lv5(4)+1.2, ('sheet_metal', 'f4f2ec')),
    'e': ([(87.9, 675.5), (99.8, 677.8), (100.4, 692.5), (83.8, 694.0)], lv5(5)+1.2, ('sheet_metal', 'f4f2ec')),
    'w': ([(-14.4, 724.0), (-32.7, 727.2), (-35.6, 708.4), (-17.9, 704.4)], lv5(4), ('concrete', 'b3a08c')),
}
NW_GALLERY = 2.2


@piece('ab5', 'AB5')
def ab5(p, lod):
    with campus(p):
        top = lv5(6)
        # south-west front: two-tone, with the porch in the middle and the blue glass corner
        front5(p, W5[2], W5[3], [2.9, 8.1, 14.4, 19.8], [(0, 11.2, 4), (11.2, 22.9, 3)], top, glass=True)
        front5(p, W5[0], W5[1], [4., 9.4, 15.2, 20.6, 26.2], [(0, 6.7, 2), (6.7, 17.9, 3), (17.9, dist(W5[0], W5[1]), 4)], top)
        g0, corner, g1 = shift(W5[2], W5[3], 23.1, .12), W5[3], shift(W5[3], (29.5, 653.3), 6.4, .12)
        cq = shift(W5[2], W5[3], dist(W5[2], W5[3])+.08, .12)
        z0 = low(p, W5[3], (29.5, 653.3))
        curtain(p, [g0, cq, g1], lv5(0)+.5, top-.2, 17, 1.25, ('1c3f5e', '24506f', '2c5f86', '1f4766', '356f96'), '1a2830', seed=5)
        course(p, [g0, cq, g1], z0, lv5(0)+.5, .05, .3, 'plaster_old', BEIGE)
        with p.along(W5[3], (29.5, 653.3)) as L:
            if lod < 2:
                p.wall((6.4, 0), (L, 0), z0, top, 'plaster', PINK, [dict(x0=1.2, x1=2.5, z0=lv5(k)+.95, z1=lv5(k)+2.2, frame='39434b', glass=DKGLASS) for k in range(4, 6)], depth=.25)
                p.box(-.7, L, -.75, .3, top-.15, top+.45, 'plaster_old', 'b9a090')
                p.box(-.35, L, -.4, .2, top+.45, top+.95, 'plaster_old', 'c7ae9c')
            else:
                p.face([(6.4, 0, z0), (L, 0, z0), (L, 0, top), (6.4, 0, top)], 'plaster', PINK)
        # wall above the lobby, behind the porch
        with p.along(W5[1], W5[2]) as L:
            zt = lv5(1)+2.6
            cols = [1.7, 5.9, 10.1]
            ops = [dict(x0=c-1.05, x1=c+1.05, z0=lv5(k)+.95, z1=lv5(k)+2.2, frame='39434b', glass=DKGLASS) for c in cols for k in range(3, 6)]
            door = [dict(x0=2.2, x1=6.2, z0=lv5(2), z1=lv5(2)+2.45, fill='door', frame='59636a', glass='3a4a52', nx=4, nz=1)]
            if lod == 2:
                p.face([(0, 0, zt), (L, 0, zt), (L, 0, top), (0, 0, top)], 'plaster', PINK)
            else:
                p.wall((0, 0), (L, 0), zt, top, 'plaster', PINK, ops+door, depth=.25)
                p.box(-.2, L+.2, -.75, .3, top-.15, top+.45, 'plaster_old', 'b9a090')
                p.box(0, L, -.4, .2, top+.45, top+.95, 'plaster_old', 'c7ae9c')
            p.sign('ACADEMIC BLOCK - 5', 8.9, -.04, lv5(2)+2.75, 4.6, .5, 'letters', '3c3631')
        # other fronts
        for a, b in edges(Polygon(WINGS5['w'][0])):
            if a != (-17.9, 704.4) and b != (-14.4, 724.0):
                wall5(p, a, b, lv5(4), lv5(2)-.2)
        wall5(p, (-14.4, 724.0), (-32.7, 727.2), lv5(4), lv5(2)-.2)
        q = WINGS5['nw'][0][:9]
        for a, b in zip(q, q[1:]):
            wall5(p, a, b, lv5(4), bay=3.1, w=1.9)
        q = WINGS5['ne'][0][:8]
        for a, b in zip(q, q[1:]):
            wall5(p, a, b, lv5(4), pair=True)
        q = WINGS5['se'][0][:7]
        for a, b in zip(q, q[1:]):
            wall5(p, a, b, lv5(5), bay=3.1, w=1.9)
        for k in 'ne':
            t = WINGS5[k][1]
            q = WINGS5[k][0]
            for a, b in zip(q, q[1:]) if k == 'n' else zip(q[:3], q[1:]):
                wall5(p, a, b, t, lv5(1))
            for a, b in ((q[-1], q[0]),) if k == 'n' else ((q[2], q[3]), (q[3], q[0])):
                wall5(p, a, b, t, base=lv5(4)-.2)
        # ends of the taller wings where they rise above their neighbours
        wall5(p, H5[0], W5[0], lv5(6), base=lv5(4)-.2)
        wall5(p, (29.5, 653.3), H5[3], lv5(6), base=lv5(5)-.2)
        wall5(p, (83.8, 694.0), H5[2], lv5(5), base=lv5(4)-.2)
        # south block: battered brick, set-back pink storey, roof letters
        s = [(29.5, 653.3), (26.0, 634.2), (44.6, 632.8), (46.6, 645.8)]
        zb, zt = low(p, s[1], s[2]), lv5(3)+.1
        t = [(29.9, 653.0), (27.25, 635.35), (43.5, 634.15), (45.3, 646.2)]
        col = lambda c, w=2.6: (c-w/2, c+w/2, lv5(0)+.3, lv5(2)+2.55, [lv5(k)+.95 for k in range(3)])
        one = lambda c, k: (c-1.2, c+1.2, lv5(k)+.85, lv5(k)+2.55, [lv5(k)+.95])
        batter(p, s[1], s[2], t[1], t[2], zb, zt, 'brick', BRICK, [col(4.9), col(11.4)])
        batter(p, s[0], s[1], t[0], t[1], zb, zt, 'brick', BRICK, [one(c, k) for c in (4.6, 9.2, 13.8) for k in range(3)])
        batter(p, s[2], s[3], t[2], t[3], zb, zt, 'brick', BRICK, [one(c, k) for c in (4., 8.5) for k in range(3)])
        terrace = Polygon(t)
        course(p, t, zt, zt+.9, .12, .2, 'plaster_old', 'cdb29f')
        p.flat(terrace, zt+.02, 'concrete', '9c9184')
        u = [(30.3, 653.0), (28.2, 639.4), (42.0, 638.4), (43.4, 647.6)]
        z1 = lv5(4)+1.1
        for a, b in zip(u, u[1:]):
            wall5(p, a, b, z1, base=zt, bay=4.4)
        wall5(p, u[3], u[0], z1, base=zt, bay=30)
        p.flat(Polygon(u), z1, 'concrete', 'a89a88')
        with p.along(u[1], u[2]) as L:
            p.sign('Academic Block-5', 7.2, -.62, z1+.55, 4.4, .8, 'board', 'f4f6ef', '4f8f6e')
            for k, x in enumerate((1.4, 3.6, 5.8)):
                p.sign('MIT'[k], x, 1.2, z1+2.1, 1.5, 1.9, 'letters', '6d6a68')
                for dx in (-.5, .5):
                    p.tube([(x+dx, 1.25, z1), (x+dx, 1.25, z1+3)], .04, 'metal', '5d5a58', 5)
                    p.tube([(x+dx, 1.25, z1+2.2), (x+dx, 2.4, z1)], .03, 'metal', '5d5a58', 4)
            for z in (z1+1.2, z1+2.9):
                p.tube([(.5, 1.25, z), (6.8, 1.25, z)], .04, 'metal', '5d5a58', 5)
        porch5(p)
        court5(p)
        roofs5(p)
        solids5(p)


def porch5(p):
    """Two-level porch: four brick piers, a deck two storeys up and a shallow barrel roof."""
    with p.along(W5[1], W5[2], lv5(0)) as L:
        cx, hw, D = L/2, 6.35, 12.
        mud = 'b9a493'
        for x in (cx-5.5, cx+5.5):
            for y in (-11.2, -.9):
                p.box(x-.5, x+.5, y-.5, y+.5, -2.2, 12.2, 'brick', BRICK, skip='tb')
                if p.lod == 0:
                    with p.at(x-.5, y-.5):
                        stains(p, 1., 12.1, 7, int(x*9+y), '3f3029', 'brick_dark', 5)
                        stains(p, 1., 5.8, 4, int(x*5+y), '4a372e', 'brick_dark', 3)
                p.block([(x-.5, y-.5), (x+.5, y-.5), (x+.5, y+.5), (x-.5, y+.5)], -2, 12)
        z = 2*F5
        p.box(cx-6., cx+6., -11.7, 0, z-.55, z, 'plaster_old', 'd8c4b2', skip='n')
        p.walk([(cx-6, -11.7), (cx+6, -11.7), (cx+6, 0), (cx-6, 0)], z)
        for q in ((cx-6., cx+6., -11.75, -11.55), (cx-6., cx-5.8, -11.55, 0), (cx+5.8, cx+6., -11.55, 0)):
            p.box(*q, z-.5, z+.95, 'plaster_old', mud)
            p.block([(q[0], q[2]), (q[1], q[2]), (q[1], q[3]), (q[0], q[3])], z-.5, z+1.)
        with p.at(cx-6., -11.75):
            stains(p, 12, z+.95, 26, 8, '54443a', most=1.4)
        # barrel roof on side beams
        for sx in (-1, 1):
            a, b = sorted((cx+sx*5.0, cx+sx*hw))
            p.box(a, b, -12.5, 0, 12.1, 12.95, 'plaster_old', 'd9c3b1')
        n = (16, 8, 4)[p.lod]
        at = lambda k, dz=0.: (cx-hw+2*hw*k/n, 12.95+1.75*(1-(2*k/n-1)**2)+dz)
        for k in range(n):
            (x0, z0), (x1, z1) = at(k), at(k+1)
            f = lambda x: 3.5*2*(x-cx)/hw/hw
            m0, m1 = (f(x0)/2, 0, 1), (f(x1)/2, 0, 1)
            p.face([(x0, -12.9, z0), (x1, -12.9, z1), (x1, .1, z1), (x0, .1, z0)], 'plaster_old', 'c9ab98', normals=[m0, m1, m1, m0])
            p.face([(x0, 0, z0-.4), (x1, 0, z1-.4), (x1, -12.9, z1-.4), (x0, -12.9, z0-.4)], 'plaster', 'efe4d6')
            p.face([(x0, -12.9, z0-.4), (x1, -12.9, z1-.4), (x1, -12.9, z1), (x0, -12.9, z0)], 'plaster_old', 'd3b7a5')
        if p.lod == 0:
            for y in (-10.6, -8, -5.4, -2.8):                      # ribs under the vault
                for k in range(1, n-1):
                    (x0, z0), (x1, z1) = at(k, -.4), at(k+1, -.4)
                    p.face([(x0, y-.12, z0-.3), (x1, y-.12, z1-.3), (x1, y-.12, z1), (x0, y-.12, z0)], 'plaster', 'e6d9ca')
                    p.face([(x1, y+.12, z1-.3), (x0, y+.12, z0-.3), (x0, y+.12, z0), (x1, y+.12, z1)], 'plaster', 'e6d9ca')
                    p.face([(x0, y+.12, z0-.3), (x1, y+.12, z1-.3), (x1, y-.12, z1-.3), (x0, y-.12, z0-.3)], 'plaster', 'ddd0c0')
        # raised lobby floor under the porch, with steps down to the forecourt
        p.box(cx-6.6, cx+6.6, -9.6, .6, -2, .15, 'granite', 'c9bfb2', skip='nb')
        p.walk([(cx-6.6, -9.6), (cx+6.6, -9.6), (cx+6.6, .6), (cx-6.6, .6)], .15)
        g = min(gz(p, *shift(W5[1], W5[2], x, 13.)) for x in (-1., 6., 13.))-lv5(0)
        n = max(2, ceil((.15-g)/.15)+1)
        with p.at(0, 0):
            for k in range(n):
                y0, zt = -9.6-.34*(k+1), .15-.15*(k+1)
                p.box(cx-6.6, cx+6.6, y0, y0+.34, zt-.4, zt, 'granite', 'b8ada0', skip='nb')
            p.walk([(cx-6.6, -9.6-.34*n), (cx+6.6, -9.6-.34*n), (cx+6.6, -9.6), (cx-6.6, -9.6)], [.15-.15*n]*2+[.15]*2)
        for sx in (-1, 1):                                          # side aprons down to the ground
            p.walk([(cx+sx*6.6, -9.6), (cx+sx*8.2, -9.6), (cx+sx*8.2, 0), (cx+sx*6.6, 0)][::sx], ([.15, g, g, .15])[::sx])
            p.quad(*[(cx+sx*6.6, -9.6, .15), (cx+sx*8.2, -9.6, g-.1), (cx+sx*8.2, 0, g-.1), (cx+sx*6.6, 0, .15)][::sx], 'granite', 'b8ada0')
        # glazed lobby front, two storeys, with an open double door
        curtain(p, [(1.3, .2), (L-1.3, .2)], .15, 5.95, [2.65, 4.3], .92, SMOKE, '20282c', .07, skip=(lambda i, j: j == 0 and i in (3, 4, 5, 6)) if INTERIORS else None)
        for x in (0, L-1.3):
            p.box(x, x+1.3, -.05, .4, -2, 5.95, 'brick', BRICK, skip='b')
            p.block([(x, -.05), (x+1.3, -.05), (x+1.3, .4), (x, .4)], -2, 5.9)
        p.box(0, L, -.05, .3, 5.6, 5.95, 'plaster_old', SPANDREL)
        w = (L-2.6)/round((L-2.6)/.92)
        for x0, x1 in ((1.3, 1.3+3*w), (1.3+7*w, L-1.3)):
            p.block([(x0, .05), (x1, .05), (x1, .3), (x0, .3)], 0, 5.9)
        if not INTERIORS:
            glassdoor(p, 1.3+5*w, .2, .15, 2*w, 2.5)
            p.block([(0, .1), (L, .1), (L, .4), (0, .4)], 0, 5.9)
        elif p.lod == 0:                                            # door leaves folded back
            for x, s in ((1.3+3*w, 1), (1.3+7*w, -1)):
                p.box(min(x, x+s*.05), max(x, x+s*.05), .25, 1.1, .2, 2.5, 'glass', '4a5a62')
                p.tube([(x+s*.1, .95, .9), (x+s*.1, .95, 1.6)], .018, 'metal', 'c9cdd0')
        p.block([(0, 0), (L, 0), (L, .3), (0, .3)], 2.75, 20)
        for x in (cx-3, cx+3):
            for y in (-9, -5, -2):
                p.light(x, y, 5.9, 'tube', 'fff2dc', .8)
        p.sign('ACADEMIC BLOCK - 5', cx, -.1, 5.2, 4.2, .42, 'letters', 'f2ead8')


def court5(p):
    """Walls round the sunken court: open corridors and the zigzag stair on the north-west side, plain render elsewhere."""
    W, N, E, S = H5
    zs = [lv5(k) for k in range(-1, 4)]
    base = low(p, W, N)
    L = dist(W, N)
    n = round(L/4.35)
    b0 = 3                                                         # corridor bay that the stair opens into
    gallery(p, W, N, zs, F5, NW_GALLERY, 4.35, BEIGE, 'd9bfae', None, None, pier=.6, lintel=.75, open_=[(k, b0-1) for k in range(5)], floor='b9b0a2', seed=11, ends=(False, False))
    w = L/n
    with p.along(W, N):
        ops = [dict(x0=(k+.5)*w-1, x1=(k+.5)*w+1, z0=z+.9, z1=z+2.2, frame='39434b', glass=DKGLASS) for k in range(n) if k not in (3, 4) for z in (lv5(-2), lv5(-3))
               if z > gz(p, *shift(W, N, (k+.5)*w))-.4]
        p.wall((0, 0), (L, 0), base, lv5(-1), 'plaster_old', BEIGE, ops, depth=.3)
        if p.lod < 2:
            zigzag5(p, (b0+.5)*w, gz(p, *shift(W, N, (b0+.5)*w, 2.)))
            x0, x1 = (b0-1)*w+.3, (b0+.5)*w-4.2                              # parapet beside the stair landings
            for z in zs:
                p.box(x0, x1, -.04, .16, z, z+1.02, 'plaster_old', BEIGE, skip='b')
                p.block([(x0, -.04), (x1, -.04), (x1, .16), (x0, .16)], z, z+1.02)
    # south-west wing, court side: door at the end of the entrance passage and steps to the lawn
    with p.along(W5[1], W5[2]):
        c = p.world((5.9, 0, 0)); d = p.world((5.9, 1, 0))
    o = p.world((0, 0, 0))
    c, d = (c[0]-o[0], c[1]-o[1]), (d[0]-c[0], d[1]-c[1])
    ux, uy = (W[0]-S[0])/dist(S, W), (W[1]-S[1])/dist(S, W)
    det = -d[0]*uy+ux*d[1]
    t = (-(S[0]-c[0])*uy+ux*(S[1]-c[1]))/det
    q = (c[0]+d[0]*t, c[1]+d[1]*t)
    x = dist(S, q)
    hole = dict(x0=x-1.6, x1=x+1.6, z0=lv5(0)+.15, z1=lv5(0)+2.75, **(dict(fill='void') if INTERIORS else dict(fill='door', frame='59636a', glass='33424a', nx=4, nz=1)))
    wall5(p, S, W, lv5(6), tint=BEIGE, bay=4.2, w=1.6, h=1.35, d=.35, holes=[hole])
    with p.along(S, W):
        g = min(gz(p, *shift(S, W, x, y)) for y in (4., 9.))
        z = lv5(0)+.15
        m = ceil((z-g)/.15)+1
        p.box(x-2.6, x+2.6, -2.2, 0, g-1, z, 'concrete', 'b9ae9f', skip='nb')
        p.walk([(x-2.6, -2.2), (x+2.6, -2.2), (x+2.6, .4), (x-2.6, .4)], z)
        with p.at(x, -2.2-m*.3):
            p.stairs(-1.6, 1.6, 0, z-m*.15, m, .15, .3, 'concrete', 'c2b8a8')
            for sx in (-1.6, 1.42):                                 # sloping kerbs
                q = [(sx, 0, z-m*.15), (sx, m*.3, z), (sx, m*.3, z+.25), (sx, 0, z-m*.15+.25)]
                q2 = [(v[0]+.18, *v[1:]) for v in q]
                if lod0(p):
                    p.face(q[::-1], 'concrete', 'cfc5b6'); p.face(q2, 'concrete', 'cfc5b6'); p.face([q[3], q2[3], q2[2], q[2]], 'concrete', 'cfc5b6')
        for sx in (-1, 1):
            p.rail([(x+sx*1.75, -2.2-m*.3, z-m*.15), (x+sx*1.75, -2.2, z), (x+sx*2.5, -2.2, z), (x+sx*2.5, -.1, z)], 1., '7d8488')
    # north-east wing, court side, with its two deep projections
    q = [N, shift(N, E, 9.5), shift(N, E, 9.5, 5.2), shift(N, E, 25.5, 5.2), shift(N, E, 25.5), shift(N, E, 38), shift(N, E, 38, 5.2), shift(N, E, 57, 5.2), shift(N, E, 57), E]
    for a, b in zip(q, q[1:]):
        wall5(p, a, b, lv5(4), tint=BEIGE, bay=3.9 if dist(a, b) > 6 else 2.6, w=1.7, h=1.5, d=.4)
    for i in (1, 5):
        pr = Polygon([q[i], q[i+1], q[i+2], q[i+3]])
        solid(p, pr, low(p, q[i+1], q[i+2]), lv5(4)+.8)
        p.flat(pr, lv5(4)+.05, 'concrete', 'a89a88')
    wall5(p, E, S, lv5(5), tint=BEIGE, bay=4.2, w=1.6, h=1.35, d=.35, pair=True)


def zigzag5(p, cx, g):
    """Open concrete stair climbing the corridor side of the court. Local frame: the corridor wall."""
    zs = [g-.05]+[lv5(k) for k in range(-1, 4) if lv5(k) > g+.1]
    x0, run = cx-2.6, 3.36
    lo, hi = -3.2, -1.68                                           # outer and inner flight, each 1.5 m wide

    def landing(z, front=True):
        p.box(x0-1.6, x0, lo-.12, .02, z-.2, z, 'plaster_old', 'c9b9a7')
        p.walk([(x0-1.6, lo-.12), (x0, lo-.12), (x0, .1), (x0-1.6, .1)], z)
        p.box(x0-1.6, x0-1.45, lo-.12, 0, z, z+1., 'plaster_old', BEIGE)
        p.block([(x0-1.6, lo), (x0-1.45, lo), (x0-1.45, 0), (x0-1.6, 0)], z-.2, z+1)
        if front:
            p.box(x0-1.45, x0, lo-.12, lo, z, z+1., 'plaster_old', BEIGE)
            p.block([(x0-1.5, lo-.12), (x0, lo-.12), (x0, lo), (x0-1.5, lo)], z-.2, z+1)

    if zs[1]-zs[0] < 2.6:                                          # low first floor: straight steps up to its landing
        W, N = H5[:2]
        z1 = zs[1]
        n = max(1, ceil((z1-g)/.16))
        g0 = gz(p, *shift(W, N, x0-.75, 3.32+n*.3))
        n = max(1, ceil((z1-g0)/.16))
        with p.at(x0-.75, lo-.12-n*.3, g0):
            flight(p, -.75, .75, 0, 0, n, (z1-g0)/n, .3, 'concrete', 'c4b5a5', BEIGE)
        landing(z1, False)
        p.box(x0-1.6, x0, lo-.12, 0, g0-.6, z1-.2, 'plaster_old', BEIGE, skip='tb')
        p.block([(x0-1.6, lo-.1), (x0, lo-.1), (x0, 0), (x0-1.6, 0)], g0-.6, z1-.1)
        zs = zs[1:]
    for z, z1 in zip(zs, zs[1:]):
        k = max(2, round((z1-z)/2/.15))
        r = (z1-z)/2/k
        mid = (z+z1)/2
        with p.at(x0, 0, z, 0):
            for ya, z2, d in ((lo, 0, 1), (hi, mid-z, -1)):
                a, b = (0, run) if d > 0 else (run, 0)
                for i in range(k):
                    xa, xb = a+(b-a)*i/k, a+(b-a)*(i+1)/k
                    zz = z2+r*(i+1)
                    q = [(xa, ya, zz-r), (xa, ya+1.5, zz-r), (xa, ya+1.5, zz), (xa, ya, zz)]
                    p.face(q[::-1] if d > 0 else q, 'concrete', 'c4b5a5')
                    p.box(min(xa, xb), max(xa, xb), ya, ya+1.5, zz-.03, zz, 'concrete', 'cabcab', skip='nsewb')
                q = [(a, ya, z2), (b, ya, z2+mid-z), (b, ya+1.5, z2+mid-z), (a, ya+1.5, z2)]
                p.walk([v[:2] for v in q], [v[2] for v in q])
                u = [(v[0], v[1], v[2]-.22) for v in q]
                p.face(u if d < 0 else u[::-1], 'plaster_old', 'c9b4a2')
                for y in ((lo-.12, lo) if ya == lo else (hi-.06, hi)):     # solid sloping parapets
                    w = [(a, y, z2-.22), (b, y, z2+mid-z-.22), (b, y, z2+mid-z+.95), (a, y, z2+.95)]
                    p.face(w if d > 0 else w[::-1], 'plaster_old', BEIGE); p.face(w[::-1] if d > 0 else w, 'plaster_old', BEIGE)
            p.block([(0, lo-.12), (run, lo-.12), (run, lo), (0, lo)], 0, z1-z+.6)
            p.block([(0, hi-.08), (run, hi-.08), (run, hi), (0, hi)], 0, z1-z)
            m = mid-z
            p.box(run, run+1.55, lo-.12, 0, m-.2, m, 'plaster_old', 'c9b9a7')
            p.walk([(run, lo), (run+1.5, lo), (run+1.5, 0), (run, 0)], m)
            p.box(run+1.4, run+1.55, lo-.12, 0, m, m+1., 'plaster_old', BEIGE)
            p.box(run, run+1.4, lo-.12, lo, m, m+1., 'plaster_old', BEIGE)
            p.block([(run+1.4, lo), (run+1.55, lo), (run+1.55, 0), (run+1.4, 0)], m-.2, m+1)
            p.block([(run, lo-.12), (run+1.5, lo-.12), (run+1.5, lo), (run, lo)], m-.2, m+1)
        landing(z1)
    top = zs[-1]+3.2
    for x in (x0-1.6, x0+run+1.2):
        p.box(x, x+.35, lo-.15, lo+.2, g-1, top, 'plaster_old', BEIGE)
    p.box(x0-1.9, x0+run+1.9, lo-.5, .1, top, top+.3, 'plaster_old', 'c7ae9c')


def roofs5(p):
    for k, (q, z, r) in WINGS5.items():
        poly = Polygon(q)
        p.flat(poly, z+.03, *r)
        if p.lod < 2:
            p.prism(poly.difference(poly.buffer(-.2, join_style='mitre')), z, z+.75, 'plaster_old', 'cdb7a5')
    if p.lod == 2:
        return
    # white sheet along the south-west eave, then solar rows across the wing as on the 2025 satellite
    a, b = W5[2], W5[3]
    for (a, b), xs in (((W5[2], W5[3]), (3, 8.5, 20)), ((W5[0], W5[1]), (7, 12.5))):
        with p.along(a, b, lv5(6)):
            L = dist(a, b)
            p.box(0, L, .3, 4.6, .04, .3, 'sheet_metal', 'f2f0ea', skip='nb')
            for x in xs:
                with p.at(x+3.6, 5.2, 0, 90):
                    solar(p, 0, 0, 0, 10.5, 3.4)
    with p.along(W5[1], W5[2], lv5(6)):
        p.box(1, 6.5, 6, 12, 0, 2.9, 'plaster_old', 'd5bdab')
        p.box(.8, 6.7, 5.8, 12.2, 2.9, 3.1, 'concrete', 'b3a79a')
        for x in (8.2, 10.):
            tank(p, x, 9, 0)
    with p.along(H5[1], H5[2], lv5(4)):
        for x in (11, 16.5, 40, 45.5):
            with p.at(x+3.6, -5.6+1, 0, 90):
                solar(p, 0, 0, 0, 14, 3.6)
        p.box(28, 33, 4, 9, 0, 2.7, 'plaster_old', 'cdb8a6')
        for x in (52, 54):
            tank(p, x, 10, 0)
    with p.along(H5[2], H5[3], lv5(5)):
        for y in (4, 9):
            solar(p, 4, y, 0, 27, 3.6)
        solar(p, 10, 13.6, 0, 16, 2.)
    with p.along((-35.6, 708.4), (-17.9, 704.4), lv5(4)):
        solar(p, 1.5, 3, 0, 8, 5); solar(p, 1.5, 10, 0, 8, 5)
        p.box(11, 17, 2, 8, 0, 3.4, 'plaster_old', PINK)


def solids5(p):
    if p.lod:
        return
    with p.along(W5[1], W5[2]):
        o = p.world((0, 0)); L = dist(W5[1], W5[2])
        lob = Polygon() if not INTERIORS else Polygon([p.world(v)[:2] for v in ((1.1, -.5), (L-1.1, -.5), (L-1.1, 9), (8.2, 9), (8.2, 24), (3.6, 24), (3.6, 9), (1.1, 9))])
    o = p._m[-1]
    lob = sh.affinity.translate(lob, -o[2], -o[3])
    gal = Polygon([H5[0], H5[1], shift(H5[0], H5[1], dist(H5[0], H5[1]), -NW_GALLERY), shift(H5[0], H5[1], 0, -NW_GALLERY)])
    for k, (q, z, r) in WINGS5.items():
        poly = Polygon(q)
        zb = min(gz(p, *c) for c in q)-2
        if k == 'sw':
            solid(p, poly.difference(lob), zb, z+.8)
            solid(p, poly.intersection(lob).buffer(-.02), lv5(0)+5.9, z+.8)
            solid(p, poly.intersection(lob).buffer(-.02), zb, lv5(0)-.2)
        elif k == 'nw':
            solid(p, poly.difference(gal), zb, z+.8)
            solid(p, poly.intersection(gal), zb, lv5(-1)-.1)
        else:
            solid(p, poly, zb, z+.8)
    solid(p, Polygon([(29.5, 653.3), (26.0, 634.2), (44.6, 632.8), (46.6, 645.8)]), 5, lv5(3)+1)
    solid(p, Polygon([(30.3, 653.0), (28.2, 639.4), (42.0, 638.4), (43.4, 647.6)]), lv5(3), lv5(4)+1.9)


@interior('ab5-lobby', (1.3, 674.65), ranges=(110,))
def ab5_lobby(p, lod):
    """Entrance lobby and the passage through to the court."""
    with campus(p):
        base = place.get('AB5')['base']-p.origin[2]
        with p.along(W5[1], W5[2], base+lv5(0)+.15) as L:
            x0, x1, H = 1.1, L-1.1, 5.6
            fl = 'd9d2c4'
            S, W = H5[3], H5[0]
            def end(x):                                                      # the passage runs on to the court wall, which is not parallel to the front
                a, b = shift(W5[1], W5[2], x), shift(W5[1], W5[2], x, -1)
                dx, dy, ux, uy = b[0]-a[0], b[1]-a[1], W[0]-S[0], W[1]-S[1]
                return ((S[0]-a[0])*uy-(S[1]-a[1])*ux)/(dx*uy-dy*ux)
            e0, e1 = end(3.6), end(8.2)
            p.quad((x0, .3, 0), (x1, .3, 0), (x1, 9, 0), (x0, 9, 0), 'floor_tile', fl)
            p.quad((3.6, 9, 0), (8.2, 9, 0), (8.2, e1, 0), (3.6, e0, 0), 'floor_tile', fl)
            p.walk([(x0, .2), (x1, .2), (x1, 9), (x0, 9)], 0)
            p.walk([(3.6, 9), (8.2, 9), (8.2, e1), (3.6, e0)], 0)
            p.quad((x0, 9, H), (x1, 9, H), (x1, .3, H), (x0, .3, H), 'plaster', 'f2efe6')
            p.quad((3.6, e0, 2.95), (8.2, e1, 2.95), (8.2, 9, 2.95), (3.6, 9, 2.95), 'plaster', 'f2efe6')
            wt = 'ecdccc'
            p.wall((x0, 9), (3.6, 9), 0, H, 'plaster', wt)
            p.wall((8.2, 9), (x1, 9), 0, H, 'plaster', wt)
            p.wall((3.6, 9), (8.2, 9), 2.95, H, 'plaster', wt)
            dr = lambda x: dict(x0=x-.55, x1=x+.55, z0=0, z1=2.15, fill='door', frame='6d4a30', glass='4a3626', nz=1)
            p.wall((x0, .3), (x0, 9), 0, H, 'plaster', wt)                      # these two face the wrong way on purpose
            p.wall((x0, 9), (x0, .3), 0, H, 'plaster', wt, [dr(6.4)])
            p.wall((x1, .3), (x1, 9), 0, H, 'plaster', wt, [dr(6.4)])
            p.wall((3.6, e0-.1), (3.6, 9), 0, 2.95, 'plaster', wt, [dr(3.4), dr(7.5)])
            p.wall((8.2, 9), (8.2, e1-.1), 0, 2.95, 'plaster', wt, [dr(4.4), dr(8.6)])
            for a, b in (((x0, 9), (x0, .3)), ((x1, .3), (x1, 9))):
                with p.along(a, b) as l:
                    p.box(0, l, -.015, 0, 0, .12, 'granite_dark', 'cfcac4', skip='n')
                    noticeboard(p, 2.4, 1.15, 2.6, 1.3, seed=int(b[1]))
            for x in (x0+.35, x1-.35):
                for y in (3.2, 6.):
                    p.cyl(x+(1.1 if x < 5 else -1.1), y, 0, H, .3, 'plaster', 'e8e2d6', 16, caps=False)
                    p.block(Point(x+(1.1 if x < 5 else -1.1), y).buffer(.3, 3), 0, H)
            # enquiry desk
            with p.at(x1-1.9, 7.4):
                p.box(-1.1, 1.1, -.35, .35, 0, 1.05, 'wood', 'd9b48c')
                p.box(-1.2, 1.2, -.42, .42, 1.05, 1.1, 'granite_dark', 'ffffff')
                p.block([(-1.2, -.42), (1.2, -.42), (1.2, .42), (-1.2, .42)], 0, 1.1)
                p.spot('ab5-desk', 'info', 0, -1., 0, 90, name='AB5 enquiry desk')
            bench(p, 'ab5-bench-a', x0+.45, 2.9, 0, 1.8, 90, '8a4a3a')
            bench(p, 'ab5-bench-b', x0+.45, 5.2, 0, 1.8, 90, '8a4a3a')
            for x in (3.4, 8.4):
                for y in (2.4, 6.6):
                    tubelight(p, x, y, H)
            for y in (11, 14.5, 18):
                tubelight(p, 5.9, y, 2.95)
            fan(p, 5.9, 4.5, H, 1.6)
            p.sign('ACADEMIC BLOCK - 5', 5.9, 8.96, 3.9, 3.6, .45, 'board', 'f4efe2', '7a3a2a')


# ==== AB34 ========================================================================================
F3 = 4.2                                            # AB3 storey height
YELLOW, PERGOLA, LIP = 'e4bf2f', 'ead08a', 'efeadd'
# Curved entrance bay: glass line from the banded pier, round the fold, to the south wing
BAY3 = [(-38.2, 451.3), (-43.6, 450.6)]+arc3((-43.6, 450.6), (-46.4, 445.6), (-47.2, 439.7), 10)[1:]
WALL3 = (-49.8, 437.1)                              # corner of the south wing where the bay ends
W3N = [(-27.6, 474.6), (-41.7, 477.1), (-40.9, 473.3), (-44.9, 473.5), (-43.6, 460.2), (-43.9, 460.2), (-43.0, 454.3), (-38.2, 453.6)]
W3S = [WALL3, (-49.8, 425.0), (-49.4, 418.9), (-19.1, 421.3), (-20.5, 437.4), (-15.3, 437.8), (-16.4, 451.2), (-23.3, 451.0), (-27.6, 474.6)]
LOBBY3 = BAY3+[(-46.0, 438.9), (-33.0, 438.9), (-33.0, 451.9), (-37.8, 451.9)]


def beams(p, pts, z, out=1.25, gap=.95, h=.3, tint=PERGOLA):
    """Open pergola edge: short beams from the wall out to a continuous rail."""
    if p.lod == 2:
        return
    course(p, thin(p, pts), z, z+h, out+.18, -out, 'plaster_old', tint, smooth=False)
    if p.lod:
        return
    for a, b in zip(split(pts, gap), split(pts, gap)[1:]):
        with p.along(a, b) as L:
            p.box(L/2-.09, L/2+.09, -out, .05, z+.02, z+h-.03, 'plaster_old', tint, skip='ns')


def bays3(p, a, b, bays, z0=-1.5, ground=True):
    """AB3 brick front: tall recessed bays of blue glass and white panels, ribbon glass and pergola above."""
    top = 3*F3
    with p.along(a, b) as L:
        if p.lod == 2:
            p.face([(0, 0, z0), (L, 0, z0), (L, 0, top), (0, 0, top)], 'windows' if bays else 'plaster', 'b0664a', uv=[(0, 0), (max(1, len(bays)), 0), (max(1, len(bays)), 3), (0, 3)])
            p.face([(0, 0, top), (L, 0, top), (L, 0, top+3.2), (0, 0, top+3.2)], 'glass', BLUE[1])
            p.face([(0, 0, top+3.2), (L, 0, top+3.2), (L, 0, top+4.7), (0, 0, top+4.7)], 'plaster', LIP)
            return
        zt = 2*F3+3.45
        p.wall((0, 0), (L, 0), z0, top, 'brick', BRICK, [dict(x0=c-w/2, x1=c+w/2, z0=.55, z1=zt, fill='void') for c, w in bays], depth=.3, reveal=LIP)
        for c, w in bays:
            x0, x1 = c-w/2, c+w/2
            for k in range(3):
                z = k*F3
                p.quad((x0, .3, z+2.95 if k else .55), (x1, .3, z+2.95 if k else .55), (x1, .3, z+2.95), (x0, .3, z+2.95), 'plaster', LIP) if 0 else None
                curtain(p, [(x0, .26), (x1, .26)], z+.95 if k else .55, z+3.0 if k < 2 else zt, 2, 1.15, BLUE, seed=round(c*7+k))
                if k < 2:
                    p.box(x0, x1, .2, .3, z+3.0, z+F3+.95, 'plaster_old', LIP, skip='new')
            if p.lod == 0:
                p.box(x0-.1, x1+.32, -.32, 0, zt, zt+.2, 'plaster_old', LIP, skip='n')      # head and side fin
                p.box(x1, x1+.2, -.3, 0, .4, zt, 'plaster_old', LIP, skip='n')
                with p.at(x0, .2):
                    for k in range(2):
                        stains(p, w, k*F3+F3+.95, 5, round(c*3+k), 'b4ab9b', most=1.)


def crown3(p, pts, seed=1):
    """Top storey of AB3 along a path: white course, ribbon glass, cream wall and pergola."""
    if p.lod == 2:
        return
    z = 3*F3
    course(p, pts, z-.15, z+.4, .32, .1, 'plaster_old', LIP, smooth=False)
    curtain(p, offs(pts, .04), z+.4, z+3.1, 2, 1.2, BLUE, seed=seed)
    course(p, pts, z+3.1, z+4.55, .1, .1, 'plaster_old', 'efe6d2', smooth=False)
    course(p, pts, z+4.55, z+4.75, .25, .15, 'plaster_old', 'e6d9ba', smooth=False)
    if p.lod == 0:
        for a, b in zip(offs(pts, .1), offs(pts, .1)[1:]):
            with p.along(a, b) as L:
                stains(p, L, z+4.5, int(L*1.2), round(a[0]*3+a[1]), 'ab9d86', most=1.1)
    beams(p, pts, z+3.75)


@piece('ab3', 'AB3')
def ab3(p, lod):
    with campus(p):
        top = 3*F3
        # north wing: north front (two wide bays), step, west front (two wide bays)
        bays3(p, W3N[0], W3N[1], [(3.3, 3.5), (8.6, 3.5), (12.6, 1.7)])
        bays3(p, W3N[1], W3N[2], [])
        bays3(p, W3N[2], W3N[3], [(2., 1.7)])
        bays3(p, W3N[3], W3N[4], [(3.6, 4.1), (9.7, 4.1)])
        bays3(p, W3N[4], W3N[5], [])
        # south wing
        bays3(p, W3S[0], W3S[2], [(2.6, 2.4), (7.0, 2.4), (11.4, 2.4), (15.6, 2.0)])
        bays3(p, W3S[2], W3S[3], [(3.4+4.7*k, 2.9) for k in range(6)])
        bays3(p, W3S[3], W3S[4], [(4.2, 3.2), (11.0, 3.2)])
        bays3(p, W3S[4], W3S[5], [])
        bays3(p, W3S[5], W3S[6], [(3.6, 3.), (9.6, 3.)])
        bays3(p, W3S[6], W3S[7], [(3.4, 2.6)])
        bays3(p, W3S[7], W3S[8], [(3.5+5.2*k, 3.) for k in range(4)])
        crown3(p, [W3S[7], W3N[0], W3N[1], W3N[2], W3N[3], W3N[4], W3N[5]], 3)
        crown3(p, [BAY3[-1], *W3S[:1], *W3S[1:8]], 5)
        # blind brick between the bay and the south wing
        zt = 2*F3-.4
        if lod < 2:
            p.wall(BAY3[-1], WALL3, -1.5, zt, 'brick', BRICK)
            with p.along(BAY3[-1], WALL3) as L:
                p.box(0, L, -.03, 0, .1, .4, 'granite_dark', 'ffffff', skip='n')
        # banded pier with its stair head
        a, b, c = W3N[5], W3N[6], W3N[7]
        hz = top+6.4
        for u, v in ((a, b), (b, c)):
            with p.along(u, v) as L:
                p.wall((0, 0), (L, 0), -1.5, hz, 'brick', BRICK)
                for k in range(8):
                    z = .55+1.95*k
                    p.box(-.04, L+.04, -.05, 0, z, z+.3, 'granite_dark', 'e6e2de', skip='n')
                p.box(-.15, L+.15, -.2, .1, hz, hz+.3, 'plaster_old', LIP)
        e = (-37.0, 460.6)
        for u, v in ((c, (-37., 454.)), ((-37., 454.), e), (e, a)):
            p.wall(u, v, top+3, hz, 'plaster_old', 'e6dcc8')
        p.flat(Polygon([a, b, c, (-37., 454.), e]), hz+.05, 'concrete', 'a9a196')
        with p.along(a, b) as L:
            p.sign('Academic Block-3', L*.62, -.14, 3.15, 2.7, .62, 'board', '3a3432', 'f4f2ec')
            if lod == 0:
                p.box(L*.62-1.38, L*.62+1.38, -.12, -.03, 2.82, 3.48, 'metal', '9aa0a2', skip='n')
            ac(p, L*.3, .6); ac(p, L*.3+1., .6)
        entrance3(p)
        roofs3(p)
        if lod == 0:
            lob = Polygon(LOBBY3).buffer(.02) if INTERIORS else Polygon()
            whole = Polygon(W3N[:-1]+[W3N[-1]]+BAY3+W3S[:-1]).buffer(0)
            solid(p, whole.difference(lob), -1.5, top+4.7)
            solid(p, whole.intersection(lob), F3-.1, top+4.7)
            solid(p, Polygon([a, b, c, (-37., 454.), e]), 0, hz+.3)


def entrance3(p):
    """Curved glass bay, yellow bands, two brick balconies on stub beams, steps and ramp."""
    g = BAY3 if p.lod == 0 else thin(p, BAY3)
    top = 3*F3
    y1, y2, sof = (3.3, 4.5), (7.0, 8.0), 8.05
    # double doors: pane indices counted along the path from the pier
    door = lambda i, j: j == 0 and i in DOORS3
    curtain(p, g, .45, y1[0], [2.75], 1.25, GREEN, '15191b', .07, True, skip=door if INTERIORS else None, seed=2)
    if p.lod == 0 and not INTERIORS:
        q = split(BAY3, 1.25)
        for k in DOORS3[::2]:
            with p.along(q[k], q[k+2]) as L:
                glassdoor(p, L/2, -.02, .45, L-.1, 2.3)
    curtain(p, g, y1[1], y2[0], 3 if p.lod == 0 else 1, 1.25, GREEN, '15191b', .07, True, seed=4)
    for lo, hi in (y1, y2, (11.0, 11.9)):
        panels(p, g, lo, hi, .06, .1, YELLOW, 1.25, 'c9a52a', dark='6e5a14')
    curtain(p, g, 9.4, 11.0, 1, 1.25, GREEN, '15191b', .07, True, seed=6)
    curtain(p, offs(g, -.4), top+.2, top+3.1, 2, 1.25, BLUE, smooth=True, seed=8)
    course(p, offs(g, -.4), top+3.1, top+4.55, .1, .1, 'plaster_old', 'efe6d2')
    beams(p, offs(g, -.4), top+3.75)
    course(p, g, -1.5, .45, .05, .3, 'granite_dark', 'f0ece8')
    # balconies: slab with a white lip and a brick parapet, sweeping from the pier to the bridge
    out = [(-43.0, 454.6), (-45.2, 452.9)]+offs(arc3((-43.6, 450.6), (-46.4, 445.6), (-47.2, 439.7), 14), 2.2)[1:-1]+[(-49.6, 440.3), WALL3]
    out = thin(p, out)
    inner = [W3N[6], W3N[7]]+BAY3
    deck = Polygon(out+inner[::-1]).buffer(0)
    for z, h in ((sof, 1.4), (12.05, 2.1)):
        if p.lod < 2:
            p.flat(deck, z, 'plaster', 'f2eee4', up=False)
            p.flat(deck, z+.45, 'concrete', 'b5aca0')
        course(p, out, z, z+.17, .07, .2, 'plaster_old', LIP)
        course(p, out, z+.17, z+h, 0, .2, 'brick', BRICK)
        course(p, out, z+h, z+h+.07, .03, .23, 'plaster_old', 'cfc4b2')
        if p.lod == 0:
            strip(p, [(q[0], q[1]) for q in offs(out, -.2)][::-1], z+.45, z+h, 'plaster_old', 'd9cdb9')
            for k in (2, 7):                                      # stub beams under the slab
                a, b = BAY3[k], offs(BAY3, 1.9)[k]
                with p.along(a, b) as L:
                    p.box(-.1, L, -.22, .22, z-.6, z, 'plaster', LIP, skip='t')
        for a, b in zip(out, out[1:]):
            p.block_line(a, b, .25, z, z+h)
    if p.lod == 0:
        solid(p, deck.buffer(-.05), sof, sof+.4)
    if p.lod == 2:
        return
    # three dark steps right across the bay, ramp with a rail at the south end
    e = offs(BAY3, 1.35)
    e[0] = (-43.05, 454.0)
    land = Polygon(e+[(-46.9, 439.2)]+BAY3[::-1]).buffer(0).union(Polygon([W3N[6], W3N[7], *BAY3[:2]]).buffer(.01))
    p.flat(land, .45, 'granite_dark', 'b9b1a8')
    for t in sh.constrained_delaunay_triangles(sh.simplify(land.buffer(.03, join_style='mitre'), .03)).geoms:
        p.walk(t, .45)
    for k in range(3):
        course(p, offs(e, .34*k), .45-.15*(k+1)-.05, .45-.15*k, 0 if k == 0 else 0, .4, 'granite_dark', 'cfc7be')
        course(p, offs(e, .34*(k+1)), -.6, .45-.15*(k+1), 0, .36, 'granite_dark', 'c4bcb2')
    o = offs(e, 1.2)
    for a, b, c, d in zip(o, o[1:], e[1:], e):
        p.walk([a, b, c, d], [-.1, -.1, .45, .45])
    if p.lod == 0:
        q = offs(BAY3, 1.35)[-2]
        r0, r1 = (-48.0, 438.6), (-50.6, 436.0)
        for d in (0, 1.5):
            a = (r0[0]-d*.7, r0[1]+d*.7)
        with p.along((-46.9, 440.6), (-49.6, 437.9), 0) as L:
            p.rail([(0, -1.5, .45), (L, -1.5, .1)], .95, STEEL, 1.2, 3, collide=False)
        for k, x in enumerate((1.2, 2.0, 2.8)):
            with p.along(W3S[0], W3S[1]):
                pot(p, x, -.5, 0, 1.1)
        with p.along(W3N[5], W3N[6]) as L:
            for x in (.6, 1.4, 4.9, 5.6):
                pot(p, x, -.55, 0, 1.)
            p.box(0, L, -1.3, -1.15, -.3, .18, 'brick', BRICK)
            p.flat(Polygon([(0, -1.15), (L, -1.15), (L, 0), (0, 0)]), .08, 'forest_floor', 'ffffff')


DOORS3 = (3, 4, 6, 7)


def roofs3(p):
    z = 3*F3+4.1
    whole = Polygon(W3N+BAY3+W3S[:-1]).buffer(0)
    p.flat(whole, z-.35, 'concrete', '9a948a')
    if p.lod == 2:
        return
    p.prism(whole.difference(whole.buffer(-.18, join_style='mitre')), z-.35, z+.65, 'plaster_old', 'ded3bd')
    teal = '708975'
    north = Polygon([(-27.9, 473.6), (-41., 476.), (-40.4, 461.), (-36.6, 461.), (-36.6, 453.), (-24.3, 453.)])
    south = Polygon([(-48.9, 420.2), (-20.2, 422.4), (-21.6, 438.4), (-16.4, 438.8), (-17.3, 450.2), (-36., 450.2), (-41., 444.), (-48.9, 436.)])
    west = Polygon([(-44.5, 472.9), (-43.2, 460.9), (-41.0, 460.9), (-41.2, 472.9)])
    for q, t in ((north, teal), (south, '6c8a80'), (west, '7a917f')):
        p.roof_pitched(q.buffer(-.25, join_style='mitre'), z-.05, 5.5, .05, 'sheet_metal', t)
    # solar fields: the south wing carries most of them
    for x, y, w, d, n in ((-32.5, 424.6, 10.6, 3.4, 4), (-46.5, 422.6, 9.5, 3.4, 3)):
        for k in range(n):
            with p.at(x, y+k*3.9, z+.75, 4):
                solar(p, 0, 0, 0, w, d, 4)
    with p.at(-20.8, 441, z-.3):
        p.box(-2.2, 2.2, -2, 2, 0, 3.2, 'plaster_old', 'e6dcc8')
        p.box(-2.5, 2.5, -2.3, 2.3, 3.2, 3.4, 'concrete', 'b0a898')
        tank(p, 3.5, 1, .2, .7, 1.4)


@interior('ab3-lobby', (-41.0, 445.0), ranges=(110,))
def ab3_lobby(p, lod):
    with campus(p):
        z0 = place.get('AB3')['base']-p.origin[2]+.45
        H = F3-.75
        with p.at(0, 0, z0):
            poly = Polygon(LOBBY3)
            p.flat(poly, 0, 'floor_tile', 'cfc8ba')
            p.flat(poly, H, 'plaster', 'f1eee6', up=False)
            for t in sh.constrained_delaunay_triangles(poly).geoms:
                p.walk(t, 0)
            wt = 'e8e2d2'
            S, Bk = (-46.0, 438.9), (-33.0, 438.9)
            T, U = (-33.0, 451.9), (-37.8, 451.9)
            dr = lambda x, w=.6: dict(x0=x-w, x1=x+w, z0=0, z1=2.15, fill='door', frame='6d4a30', glass='4a3626', nz=1)
            p.wall(U, T, 0, H, 'plaster', wt, [dr(2.4)])
            p.wall(T, Bk, 0, H, 'plaster', wt, [dr(2.4), dict(x0=5.2, x1=6.6, z0=0, z1=2.2, fill='door', frame='b9bdc0', glass='a9adb0', nz=1), dict(x0=7.4, x1=8.8, z0=0, z1=2.2, fill='door', frame='b9bdc0', glass='a9adb0', nz=1)])
            p.wall(Bk, S, 0, H, 'plaster', wt, [dr(3.), dr(9.5)])
            p.wall(S, BAY3[-1], 0, H, 'plaster', wt)
            p.wall(BAY3[0], U, 0, H, 'plaster', wt)
            for a, b, x in ((T, Bk, 11.), (Bk, S, 6.2), (U, T, 3.9)):
                with p.along(a, b):
                    noticeboard(p, x, 1.1, 2.3 if x > 5 else 1.4, 1.25, seed=int(x))
            with p.along(T, Bk):
                p.sign('LIFT', 7., -.05, 2.55, .8, .24, 'board', 'ffffff', '2f5d50')
            for q in ((-43.6, 446.4), (-44.6, 441.9), (-38.6, 446.6), (-38.6, 441.4)):          # round green columns
                p.cyl(*q, 0, H, .32, 'plaster', 'bcd0b4', 18, caps=False)
                p.cyl(*q, 0, .15, .35, 'granite_dark', 'ffffff', 18)
                p.block(Point(*q).buffer(.32, 3), 0, H)
            with p.at(-35.6, 446.0, 0, -90):                                                    # reception desk, facing the doors
                p.box(-1.6, 1.6, -.35, .35, 0, 1., 'wood', 'cfa77c')
                p.box(-1.7, 1.7, -.45, .45, 1., 1.06, 'granite_dark', 'ffffff')
                p.block([(-1.7, -.45), (1.7, -.45), (1.7, .45), (-1.7, .45)], 0, 1.1)
                p.spot('ab3-desk', 'info', 0, -1.05, 0, 90, name='AB3 reception')
                p.box(-.3, .3, .02, .08, 1.12, 1.5, 'paint', '1d2023')
            bench(p, 'ab3-bench-a', -41.4, 439.6, 0, 2., 180, '7d8487')
            bench(p, 'ab3-bench-b', -37.0, 439.6, 0, 2., 180, '7d8487')
            for q in ((-44.2, 444), (-41, 448.6), (-41, 443.5), (-36, 449), (-36, 443.5), (-41, 440.8), (-36, 440.8)):
                tubelight(p, *q, H)
            for x, y in ((-39.6, 451.2), (-46., 440.)):
                pot(p, x, y, 0, 1.3)


# AB4. The south box, the two blades and the drum share one big arc.
C4, R4 = (-109.8, 446.0), 56.2
D4, RD = (-62.4, 457.5), 7.3
FL4 = [1.5+4.05*k for k in range(7)]                # floor levels; the podium is 1.5 m above the forecourt
WPAN = 'e6eaec'


def on4(n):
    """Point on the big arc at north coordinate n."""
    return (C4[0]+sqrt(R4**2-(n-C4[1])**2), n)


def arc4(n0, n1, k):
    return [on4(n0+(n1-n0)*i/k) for i in range(k+1)]


N4 = [(-64.0, 462.6), (-68.4, 481.6), (-83.9, 484.6), (-82.3, 463.9)]                      # north wing, from the drum
S4 = [(-77.2, 442.8), (-75.3, 428.6), (-62.0, 428.2), (-62.0, 451.5)]                      # set-back lower storeys, south
BOX4 = [(-76.4, 428.6)]+arc4(428.2, 457.2, 12)
MID4 = [(-82.3, 463.9), (-80.8, 448.0), (-82.2, 445.6), (-81.4, 443.0), (-77.2, 442.8), (-62.0, 443.0), (-62.0, 463.0)]


def ribbons4(p, pts, levels, top, seed=1, base=None):
    """Alternating white panel and blue glass bands, one pair per storey."""
    if p.lod == 2:
        for k in levels:
            strip(p, pts, FL4[k]-.75, FL4[k]+.75, 'paint', WPAN, False)
            strip(p, pts, FL4[k]+.75, FL4[k]+3.3, 'glass', BLUE[1], False)
        strip(p, pts, FL4[levels[-1]+1]-.75, top, 'paint', WPAN, False)
        return
    for k in levels:
        z = FL4[k]
        panels(p, pts, z-.75, z+.75, .12, .1, WPAN, 1.2, smooth=False)
        curtain(p, pts, z+.75, z+3.3, 2, 1.2, BLUE, seed=seed+k)
    panels(p, pts, FL4[levels[-1]+1]-.75, top, .12, .15, WPAN, 1.2, smooth=False)


@piece('ab4', 'AB4 Innovation Centre')
def ab4(p, lod):
    with campus(p):
        top = 27.
        # --- north wing: east front, a return on the north side, the leaning brick slab, west and south
        n0, n1, n2, n3 = N4
        q = [n0, n1, shift(n1, n2, 2.3)]
        course(p, q, -1.6, FL4[0]-.75, .02, .2, 'plaster_old', 'e0d0b2', smooth=False)
        course(p, q, FL4[0]-.75, FL4[0]+.12, .1, .2, 'plaster_old', 'e6dac0', smooth=False)
        ribbons4(p, q, range(1, 6), top, 3)
        curtain(p, q, FL4[0]+.12, FL4[1]-.75, 2, 1.2, GREEN if lod else BLUE, seed=9)
        w = [shift(n1, n2, 12.6), n2, n3]
        course(p, w, -1.6, FL4[0]+.12, .05, .2, 'plaster_old', 'e0d0b2', smooth=False)
        ribbons4(p, w, range(1, 6), top, 5)
        curtain(p, w, FL4[0]+.12, FL4[1]-.75, 2, 1.2, BLUE, seed=19)
        with p.along(n1, n2) as L:                                # projection behind the slab, with small stair windows
            x0, x1, d, lean = 2.3, 12.6, 1.9, 1.7
            y = lambda z: -d-lean*(1-(z+1.5)/(top+2.3))
            hi = top+.8
            for x, s in ((x0, 1), (x1, -1)):
                f = [(x, 0, -1.6), (x, y(-1.5), -1.6), (x, y(hi), hi), (x, 0, hi)]
                p.face(f if s > 0 else f[::-1], 'plaster_old', 'e2cfae')
                xx = x-.012*s
                for k in range(6) if lod < 2 else ():
                    z = FL4[k]+1.5
                    a, b = (-.35, -1.35)
                    f = [(xx, a, z), (xx, b, z), (xx, b, z+.75), (xx, a, z+.75)]
                    p.face(f if s > 0 else f[::-1], 'glass', '1f3f52')
                    if lod == 0:
                        for u, v, zz0, zz1 in ((a, a-.05, z, z+.75), (b+.05, b, z, z+.75), (a, b, z, z+.05), (a, b, z+.7, z+.75), (-.83, -.87, z, z+.75)):
                            p.box(min(xx, xx-.04*s), max(xx, xx-.04*s), v, u, zz0, zz1, 'metal', '39434a')
            sl = lambda x, z, o=0.: (x, y(z)-o, z)
            e, t, hs = .7, .45, top+2.3                             # the slab itself stands proud on all sides
            z0 = -1.6
            fr = [sl(x0-e, z0, t), sl(x1+e, z0, t), sl(x1+e, hs, t), sl(x0-e, hs, t)]
            bk = [sl(x0-e, z0), sl(x1+e, z0), sl(x1+e, hs), sl(x0-e, hs)]
            p.face(fr, 'brick', BRICK)
            p.face(bk[::-1], 'plaster_old', 'e2cfae')
            p.face([bk[0], fr[0], fr[3], bk[3]], 'plaster_old', 'e4d2b2')
            p.face([fr[1], bk[1], bk[2], fr[2]], 'plaster_old', 'e4d2b2')
            p.face([fr[3], fr[2], bk[2], bk[3]], 'plaster_old', 'cdbb9c')
            p.box(x0, x1, y(hi), 0, hi, hi+.12, 'concrete', 'a9a196')
            zz = 5.3
            p.box(6., 9.4, y(zz)-t-.06, y(zz)-t+.05, zz, zz+.7, 'glass', '1f3f52')
            p.box(5.8, 9.6, y(zz)-t-.16, y(zz)-t+.05, zz-.18, zz, 'plaster_old', LIP)
            p.block([(x0-e, y(1.7)-t), (x1+e, y(1.7)-t), (x1+e, 0), (x0-e, 0)], -1.5, hs)
        drum4(p)
        south4(p)
        steps4(p)
        roofs4(p, top)
        if lod == 0:
            body = sh.unary_union([Polygon(N4+[(-62, 463.)]).buffer(0), Polygon(MID4).buffer(0)]).difference(Point(*D4).buffer(RD, 16))
            solid(p, body.buffer(0), -1.5, top+.6)
            solid(p, Polygon(S4+[(-77.2, 451.5)]).buffer(0).difference(Point(*D4).buffer(RD, 16)), -1.5, FL4[4]-1.3)
            solid(p, Polygon(BOX4+[(-62., 457.2), (-77.2, 457.2)]).buffer(0), FL4[4]-1.35, top+.8)
            solid(p, Point(*D4).buffer(RD, 8), FL4[1]-.4 if INTERIORS else -1.5, 32)


def drum4(p):
    """Glass drum: entrance lobby at the bottom, one storey above the roof at the top."""
    a0, n = -61.3, 38
    ring = arc(*D4, RD, a0, a0+360, n if p.lod == 0 else 24 if p.lod == 1 else 12)
    rows = [z+dz for z in FL4 for dz in (0, 1.35, 2.7)][1:]+[FL4[6]+4.0]
    zt = FL4[6]+4.8
    door = lambda i, j: DOORS4[0] <= i <= DOORS4[1] and j < 2
    if p.lod == 2:
        strip(p, ring, -1., zt, 'glass', BLUE[1], True, True)
    else:
        curtain(p, ring, FL4[0], zt, rows, 1.1, BLUE, '203038', .06, True, True, skip=door if INTERIORS else None, seed=12)
        strip(p, ring, -1.6, FL4[0], 'granite', 'c3bbae', True, True)
    big = arc(*D4, RD+.65, a0, a0+360, len(ring)-1)
    panels(p, big, zt-.55, zt+.85, .0, .75, 'dfe5e8', 1.2, closed=True)
    p.flat(Point(*D4).buffer(RD+.1, 8 if p.lod else 12), zt+.45, 'sheet_metal', 'b4c8a8')
    # door frame, brown sign box, canopy lights
    m = radians((DOORS4[0]+DOORS4[1]+1)/2*360/n+a0)
    with p.at(D4[0]+RD*cos(m), D4[1]+RD*sin(m), 0, degrees(m)+90):
        p.box(-2.15, 2.15, -.75, .1, FL4[0]+2.95, FL4[0]+4.15, 'paint', '7a4a26')
        p.sign('INNOVATION CENTRE', 0, -.77, FL4[0]+3.5, 4.0, .85, 'board', 'f6efe0', '7a4a26')
        if p.lod == 0:
            for x in (-1.75, 1.75):
                p.box(x-.05, x+.05, -.12, .0, FL4[0], FL4[0]+2.95, 'metal', 'd0d4d6')
                if INTERIORS:
                    p.box(min(x, x*.98), max(x, x*.98), .05, .95, FL4[0]+.05, FL4[0]+2.4, 'glass', '48606c')
            if not INTERIORS:
                for x in (-.85, .85):
                    glassdoor(p, x, -.12, FL4[0], 1.6, 2.5)
            p.light(0, -1., FL4[0]+2.8, 'wall', 'fff2dc', 1.)


DOORS4 = (8, 10)


def south4(p):
    """Raised two-storey box on round ochre columns, the two blades, and the set-back lower floors."""
    top, z4, zb = 27., FL4[4], FL4[4]-1.35
    front = arc4(428.2, 457.2, 24 if p.lod == 0 else 8 if p.lod == 1 else 4)
    i = next(k for k, q in enumerate(front) if q[1] > 451.3)
    glass, brick = front[:i+1], front[i:]
    corner = [(-76.4, 428.6), front[0]]
    if p.lod == 2:
        for lo, hi, m, t in ((zb, z4+.45, 'paint', WPAN), (z4+.45, FL4[5]-.75, 'glass', BLUE[1]), (FL4[5]-.75, FL4[5]+.55, 'paint', WPAN),
                             (FL4[5]+.55, FL4[6]-.35, 'glass', BLUE[1]), (FL4[6]-.35, top, 'paint', WPAN)):
            strip(p, [(-76.4, 443), *corner, *front[1:]], lo, hi, m, t, False)
        p.flat(Polygon(BOX4+[(-62., 457.2), (-76.4, 443.)]).buffer(0), zb, 'plaster', 'd9d4c8', up=False)
    else:
        back = [(-76.4, 443.4), (-76.4, 428.6), front[0]]
        for q, sm in ((back, False), (front, True)):
            panels(p, q, zb, z4+.45, .12, .15, WPAN, 1.2, smooth=sm)
            panels(p, q, FL4[6]-.35, top+.05, .12, .2, WPAN, 1.2, smooth=sm)
        for q, sm in ((back, False), (glass, True)):
            curtain(p, q, z4+.45, FL4[5]-.75, 2, 1.2, BLUE, smooth=sm, seed=31)
            panels(p, q, FL4[5]-.75, FL4[5]+.55, .1, .1, WPAN, 1.2, smooth=sm)
            curtain(p, q, FL4[5]+.55, FL4[6]-.35, 2, 1.2, BLUE, smooth=sm, seed=33)
        course(p, brick, z4+.45, FL4[6]-.35, .16, .1, 'brick', BRICK)
        course(p, brick, FL4[5]-.35, FL4[5]+.1, .19, .1, 'granite_dark', 'dcd8d4')
        # soffit with beams and the end wall beside the drum
        soff = Polygon(BOX4+[(-62., 457.2), (-62., 443.), (-76.4, 443.)]).buffer(0)
        p.flat(soff, zb, 'plaster', 'efe2c6', up=False)
        if p.lod == 0:
            for n in range(431, 456, 5):
                x1 = on4(n)[0]-.3
                p.box(-62, x1, n-.25, n+.25, zb-.55, zb, 'plaster', 'ecdcbb', skip='t')
            p.box(-58.9, -58.4, 429, 455, zb-.6, zb, 'plaster', 'ecdcbb', skip='t')
    # blades: the box's top and bottom bands sweep past the drum and taper to a point
    tip = 478.6
    for z0, z1 in ((zb, z4+.05), (FL4[6]-.95, top+.05)):
        out = arc4(457.2, tip, 18 if p.lod == 0 else 5 if p.lod == 1 else 2)
        tipin = (out[-1][0]-.75, tip-.1)
        inner = [tipin, (-66.9, 466.), (-62.4, 463.), (-60, 457.2)]
        fin = Polygon(out+inner).buffer(0)
        q = split(out, 1.2) if p.lod == 0 else out
        strip(p, offs(q, .12), z0, z1, 'paint', WPAN, True)
        strip(p, [out[-1], tipin, inner[1]], z0, z1, 'paint', 'd9dfe2', False)
        fo = Polygon(offs(q, .12)+inner).buffer(0)
        p.flat(fo, z1, 'paint', 'dfe4e6')
        p.flat(fo, z0, 'paint', 'cfd4d6', up=False)
        if p.lod == 0:
            for a, b in zip(offs(q, .12), offs(q, .12)[1:]):
                with p.along(a, b):
                    p.box(-.012, .012, -.008, 0, z0, z1, 'paint', '8f979b', skip='ntb')
                    p.box(-.012, .012, 0, min(6.5, .3+(478.6-a[1])*.42), z0-.006, z0, 'paint', '9aa2a6', skip='nsewt')
            solid(p, fo, z0, z1)
    # columns
    for k, n in enumerate((430., 434.6, 439.2, 443.8, 448.6)):
        x = on4(n)[0]-1.0
        p.cyl(x, n, -1.2, zb-1.1, .43, 'plaster_old', 'cf9a3a', 18, caps=False)
        p.lathe([(.43, zb-1.1), (.8, zb-.5)], 'plaster_old', 'cf9a3a', 4, x, n, 45, 405)
        p.box(x-.57, x+.57, n-.57, n+.57, zb-.5, zb, 'plaster_old', 'd4a146', skip='tb')
        if p.lod == 0:
            p.block(Point(x, n).buffer(.43, 3), -1, zb)
    for n in (438.2, 444.4):                                       # shorter pair carrying the bridge
        p.cyl(-58.6, n, -1.2, 7.9, .4, 'plaster_old', 'cf9a3a', 16, caps=False)
        if p.lod == 0:
            p.block(Point(-58.6, n).buffer(.4, 3), -1, 7.9)
    # set-back lower storeys: cream, square dark windows
    zc = zb
    cream = 'e8d9ba'
    q = [(-81.4, 443.0), S4[0], S4[1], S4[2], S4[3]]
    for j, (a, b) in enumerate(zip(q, q[1:])):
        L = dist(a, b)
        if p.lod == 2:
            p.face([(*a, -1.5), (*b, -1.5), (*b, zc), (*a, zc)], 'windows', cream, uv=[(0, 0), (round(L/3.6), 0), (round(L/3.6), 4), (0, 4)])
            continue
        ops = [dict(x0=c-1.15, x1=c+1.15, z0=FL4[k]+(.9 if k else 1.), z1=FL4[k]+2.45, frame='2f383d', glass='264a5c', nx=2, nz=1, sill=True)
               for c in [L*(i+.5)/max(1, round(L/4.2)) for i in range(max(1, round(L/4.2)))] for k in range(4)] if L > 5 else []
        if j == 3:                                                 # the bridge lands here
            ops = [o for o in ops if not (FL4[2]-2.5 < o['z0'] < 12.5 and 9 < o['x1'] and o['x0'] < 17)]
        p.wall(a, b, -1.6, zc, 'plaster_old', cream, ops, depth=.25)
        with p.along(a, b):
            p.box(0, L, -.06, 0, -.5, .5, 'granite', 'b8ada0', skip='n')
            stains(p, L, 13.4, int(L/2), j+40, 'b5a78e')
            if j == 3:
                for x in (3.2, 7.):
                    ac(p, x, 5.6)
    p.wall(S4[3], (-64.5, 451.5), -1.6, zc, 'plaster_old', cream)


def steps4(p):
    """Podium round the drum, curved steps, planters and the long ramp with its five-bar rail."""
    if p.lod == 2:
        return
    z, r0 = FL4[0], 8.9
    a0, a1 = 13, 72
    n = 14 if p.lod == 0 else 6
    edge = arc(*D4, r0, a0, a1, n)
    side = [edge[-1], (-60.55, 468.3), (-62.5, 467.95)]
    pod = Polygon(edge+side[1:]+[(-65.2, 467.4), (-63.6, 463.6), *arc(*D4, RD-.1, 80, a0, 10)]).buffer(0)
    strip(p, side[:2], -2.5, z, 'granite', 'c9bfb2', False)
    p.flat(pod, z, 'granite', 'b3a99c')
    if p.lod == 0:
        for t in sh.constrained_delaunay_triangles(sh.simplify(pod.buffer(.08, join_style='mitre'), .03)).geoms:
            p.walk(t, z)
    g = min(gz(p, D4[0]+12.6*cos(radians(a)), D4[1]+12.6*sin(radians(a))) for a in (16, 42, 70))
    m = ceil((z-g)/.15)+1
    for k in range(m):
        q = arc(*D4, r0+.31*(k+1), a0, a1, n)
        course(p, q, z-.15*(k+1)-.2, z-.15*(k+1), 0, .4, 'granite', 'd8cfc4')
        course(p, arc(*D4, r0+.31*k, a0, a1, n), z-.15*(k+1), z-.15*k, .025, .06, 'granite', 'b9aea2', smooth=True)
    if p.lod == 0:
        o = arc(*D4, r0+.31*m, a0, a1, n)
        for a, b, c, d in zip(o, o[1:], edge[1:], edge):
            p.walk([a, b, c, d], [z-.15*m]*2+[z]*2)
    zf = z-.15*m
    # side cheeks and rails
    for a, s in ((a0, -1), (a1, 1)):
        c, sn = cos(radians(a)), sin(radians(a))
        r1 = r0+.31*m
        u = [(D4[0]+r*c, D4[1]+r*sn) for r in (RD+.1, r0, r1+.1)]
        t = (-sn*s*.25, c*s*.25)
        for (q0, h0), (q1, h1) in (((u[0], z+.12), (u[1], z+.12)), ((u[1], z+.12), (u[2], zf+.12))):
            f = [(*q0, zf-1), (*q1, zf-1), (*q1, h1), (*q0, h0)]
            f2 = [(v[0]+t[0], v[1]+t[1], v[2]) for v in f]
            p.face(f if s < 0 else f[::-1], 'granite', 'c9bfb2'); p.face(f if s > 0 else f[::-1], 'granite', 'c9bfb2')
            p.face(f2 if s < 0 else f2[::-1], 'granite', 'c9bfb2'); p.face(f2 if s > 0 else f2[::-1], 'granite', 'c9bfb2')
            tp = [f[3], f[2], f2[2], f2[3]]
            p.face(tp if s > 0 else tp[::-1], 'granite', 'd3cabd')
        p.rail([(*u[1], z+.1), (*u[2], zf+.1)], .9, 'd4d8da', 1.2, 2)
    # ramp along the north wing
    v = (N4[1][0]-N4[0][0], N4[1][1]-N4[0][1])
    L = hypot(*v); v = (v[0]/L, v[1]/L)
    o = (v[1], -v[0])                                              # outward, away from the wing
    s0 = (-62.4+o[0]*.0, 468.0)
    P = lambda s, d: (s0[0]+v[0]*s+o[0]*d, s0[1]+v[1]*s+o[1]*d)
    ln = 15.5
    ze = gz(p, *P(ln, .9))+.02
    at = lambda s: z+(ze-z)*s/ln
    quad = [(*P(0, 0), z), (*P(0, 1.8), z), (*P(ln, 1.8), ze), (*P(ln, 0), ze)]
    p.face(quad, 'concrete', 'b9ae9f')
    p.walk([q[:2] for q in quad], [q[2] for q in quad])
    p.face([(*P(0, 1.8), z-3), (*P(ln, 1.8), ze-1.2), (*P(ln, 1.8), ze+.1), (*P(0, 1.8), z+.1)], 'plaster_old', 'e0d0b2')
    p.face([(*P(ln, 1.95), ze-1.2), (*P(0, 1.95), z-3), (*P(0, 1.95), z+.1), (*P(ln, 1.95), ze+.1)][::-1], 'plaster_old', 'e0d0b2')
    p.face([(*P(0, 1.8), z+.1), (*P(ln, 1.8), ze+.1), (*P(ln, 1.95), ze+.1), (*P(0, 1.95), z+.1)][::-1], 'plaster_old', 'd8c9ae')
    p.rail([(*P(0, 1.87), z+.1), (*P(ln, 1.87), ze+.1)], .95, 'd4d8da', 1.5, 4)
    bed = Polygon([P(0, -.05), P(ln, -.05), P(ln, -2.4), P(0, -1.2)])   # planting strip between ramp and glass
    p.flat(bed, ze+.15, 'forest_floor', 'ffffff')
    if p.lod == 0:
        solid(p, bed, -1, ze+.3)
        for k in range(7):
            pot(p, *P(1.2+2*k, -.45), at(1.2+2*k)-.05, 1.1)
    # palm bed on the south side of the steps
    bed = Polygon(arc(*D4, r0-.2, -52, a0-2, 10)+arc(*D4, RD+.05, a0-2, -52, 8))
    lowb = Polygon(arc(*D4, r0+2.6, -50, a0-3, 12)+arc(*D4, r0-.25, a0-3, -50, 10))
    for q, h, t in ((bed, 1.25, 'e0cfae'), (lowb, .28, 'b4543c')):
        g = min(gz(p, *c) for c in q.exterior.coords)
        rim = q.difference(q.buffer(-.18, join_style='mitre'))
        p.prism(rim, g-.8, h, 'plaster_old', t)
        p.flat(q.buffer(-.17), h-.12, 'forest_floor', 'ffffff')
        solid(p, q, g-.5, h)
    if p.lod == 0:
        rnd = random.Random(4)
        for k in range(26):                                        # low red-leaved border; palms come from the planting system
            a, r = radians(rnd.uniform(-48, 0)), rnd.uniform(r0+.3, r0+2.2)
            pot_bush(p, D4[0]+r*cos(a), D4[1]+r*sin(a), .15, rnd.uniform(.35, .6), rnd.choice(('a8323a', '8e2c3a', '5f7f36')))
    # round medallion in the paving
    c = (-45.2, 466.4)
    g = max(gz(p, c[0]+2.7*cos(t), c[1]+2.7*sin(t)) for t in (0, 1.5, 3, 4.5))+.02
    for r, t in ((2.7, 'd9cdb6'), (2.3, 'c9a86a'), (1.6, 'e6dfd0'), (.7, 'b5663f')):
        p.cyl(*c, g-.2, g+.012*(3-r), r, 'granite', t, 28)


def pot_bush(p, x, y, z, s, tint):
    """Small tuft of upright leaves for planters."""
    rnd = random.Random(round(x*13+y*7))
    for k in range(7):
        a = 2*pi*k/7+rnd.random()
        c, sn, h = cos(a), sin(a), s*rnd.uniform(.7, 1.1)
        b, t = (x+.04*c, y+.04*sn), (x+s*.55*c, y+s*.55*sn)
        w = (-sn*.06, c*.06)
        f = [(b[0]-w[0]*.4, b[1]-w[1]*.4, z), (b[0]+w[0]*.4, b[1]+w[1]*.4, z), (t[0]+w[0], t[1]+w[1], z+h), (t[0]-w[0], t[1]-w[1], z+h)]
        p.face(f, 'fabric', tint); p.face(f[::-1], 'fabric', tint)


def roofs4(p, top):
    green = 'a5b79b'
    nq = Polygon(N4+[(-63., 463.9)]).buffer(0)
    sq = Polygon(BOX4+[(-62., 457.2), (-70, 463.9), (-82.3, 463.9), (-80.8, 448.0), (-82.2, 445.6), (-81.4, 443.), (-76.4, 443.)]).buffer(0)
    for q in (nq, sq):
        p.flat(q, top-.55, 'concrete', '9b958b')
    with p.along((-82.3, 463.9), (-80.8, 448.0)) as L:             # west service face
        if p.lod < 2:
            p.wall((0, 0), (L, 0), -1.6, top, 'plaster_old', 'e6dfcf', [o for o in p.bays(L, 1.5, 6, 4.05, 3.6, 1.7, 1.4) if o['z0'] < FL4[5] or o['x1'] < L-6.2], depth=.22)
            p.box(L-6, L-.4, -.12, 0, FL4[5], top, 'brick', BRICK, skip='nt')
            stains(p, L, top-.1, 12, 6)
        else:
            p.face([(0, 0, -1.5), (L, 0, -1.5), (L, 0, top), (0, 0, top)], 'windows', 'd9d4c8', uv=[(0, 0), (4, 0), (4, 6), (0, 6)])
    for a, b in (((-80.8, 448.0), (-82.2, 445.6)), ((-82.2, 445.6), (-81.4, 443.0)), ((-81.4, 443.0), (-76.4, 443.0))):
        p.wall(a, b, -1.6, top, 'plaster_old', 'e6dfcf')
    if p.lod == 2:
        return
    for q, t in ((nq, green), (sq, 'a2b69c')):
        q = q.difference(Point(*D4).buffer(RD+.4))
        p.prism(q.difference(q.buffer(-.2, join_style='mitre')), top-.55, top+.1, 'paint', 'dfe3e4')
        p.roof_pitched(q.buffer(-.45, join_style='mitre'), top-.35, 5, .05, 'sheet_metal', t)
    for k in range(3):                                             # solar rows, south end
        for x in (-74.5, -65.6):
            with p.at(x, 430.+4.4*k, top+.35):
                solar(p, 0, 0, 0, 7.6, 3.4, 5)
    for k in range(3):
        with p.at(-78, 468+4*k, top+.35, -10):
            solar(p, 0, 0, 0, 6.5, 2.2, 8)
    p.box(-79.5, -74.5, 452.5, 458, top-.4, top+2.6, 'plaster_old', 'e4dfd2')
    p.box(-79.8, -74.2, 452.2, 458.3, top+2.6, top+2.8, 'concrete', 'b0a898')
    for x in (-72.4, -70.6):
        tank(p, x, 455.5, top)
    if p.lod == 0:
        for k in range(4):
            with p.at(-79.3+1.3*k, 452.4, 0):
                ac(p, 0, top+.3)


@interior('ab4-lobby', (-62.4, 457.5), ranges=(110,))
def ab4_lobby(p, lod):
    """Drum lobby of the Innovation Centre."""
    with campus(p):
        z0 = place.get('AB4 Innovation Centre')['base']-p.origin[2]+FL4[0]
        H, r = 3.6, RD-.12
        n = 38
        a0 = -61.3
        with p.at(*D4, z0):
            p.lathe([(0, 0), (r, 0)], 'floor_tile', 'd8d2c6', 38) if 0 else p.flat(Point(0, 0).buffer(r, 10), .01, 'marble', 'e6e0d4')
            p.flat(Point(0, 0).buffer(2.2, 8).difference(Point(0, 0).buffer(1.9, 8)), .016, 'granite_dark', 'ffffff')
            p.flat(Point(0, 0).buffer(r, 10), H, 'plaster', 'f3f1ea', up=False)
            p.walk([(r*1.02*cos(2*pi*k/16), r*1.02*sin(2*pi*k/16)) for k in range(16)], 0)
            # inner wall across the west side, with lift and corridor doors
            x = -3.4
            y = sqrt(r*r-x*x)
            dr = lambda c, w, t='6d4a30', g='4a3626': dict(x0=c-w, x1=c+w, z0=0, z1=2.2, fill='door', frame=t, glass=g, nz=1)
            p.wall((x, y), (x, -y), 0, H, 'plaster', 'ece6d8', [])if 0 else None
            p.wall((x, -y), (x, y), 0, H, 'plaster', 'ece6d8') if 0 else None
            with p.along((x, y), (x, -y)) as L:
                pass
            with p.at(x, 0, 0, 90):                                  # outside of this frame (-y) is local east: the lobby
                p.wall((-y, 0), (y, 0), 0, H, 'plaster', 'ece6d8', [dr(y-3.6, .7, 'b9bdc0', 'a9adb0'), dr(y-1.8, .7, 'b9bdc0', 'a9adb0'), dr(y+2.6, .9)])
                p.block([(-y, 0), (y, 0), (y, 3.6), (-y, 3.6)], 0, H)
                noticeboard(p, .6, 1.1, 1.8, 1.2, seed=5)
                p.sign('INNOVATION CENTRE', .4, -.04, 3.05, 3.6, .42, 'letters', '7a4a26')
            # collision round the glass, open at the door
            for k in range(n):
                if DOORS4[0] <= k <= DOORS4[1]:
                    continue
                a, b = radians(a0+360*k/n), radians(a0+360*(k+1)/n)
                p.block_line((RD*cos(a), RD*sin(a)), (RD*cos(b), RD*sin(b)), .16, 0, H)
            for a in (100, -20, -80):
                q = (4.9*cos(radians(a)), 4.9*sin(radians(a)))
                p.cyl(*q, 0, H, .3, 'plaster', 'efe9dc', 18, caps=False)
                p.block(Point(*q).buffer(.3, 3), 0, H)
            with p.at(-1.2, -1.9, 0, 55):                             # curved desk made of five facets
                for k in range(5):
                    with p.at(0, 0, 0, -50+25*k):
                        p.box(-.56, .56, -2.1, -1.6, 0, 1.02, 'wood', 'c79c6e')
                        p.box(-.62, .62, -2.18, -1.52, 1.02, 1.07, 'granite_dark', 'ffffff')
                p.block(Polygon(arc(0, 0, 2.15, -152, -28, 6)+arc(0, 0, 1.5, -28, -152, 6)), 0, 1.1)
                p.spot('ab4-desk', 'info', 0, -2.9, 0, 90, name='Innovation Centre desk')
            for k, a in enumerate((128, 152)):
                bench(p, f'ab4-sofa-{k+1}', 5.6*cos(radians(a-60)), 5.6*sin(radians(a-60)), 0, 1.8, a-60-90+0, '7c2f2f', 3, mat='fabric')
            for a in range(0, 360, 60):
                q = (3.9*cos(radians(a)), 3.9*sin(radians(a)))
                if q[0] > -3:
                    p.cyl(*q, H-.03, H-.005, .13, 'glow', 'fff4e0', 10) if 0 else p.box(q[0]-.3, q[0]+.3, q[1]-.3, q[1]+.3, H-.03, H, 'glow', 'fff4e0', skip='t')
                    p.light(*q, H-.1, 'tube', 'fff2dc', .8)


@piece('ab34-bridge', (-55.0, 441.2, place.get('AB3')['base']))
def ab34_bridge(p, lod):
    """Skybridge from the curved balcony of AB3 to the set-back wall of AB4."""
    with campus(p):
        x0, x1, y0, y1 = -62.0, -47.6, 438.9, 443.6
        z = 7.95
        for a, b in (((x0, y0), (x1, y0)), ((x1, y1), (x0, y1))):
            with p.along(a, b) as L:
                p.box(0, L, -.12, .15, z, z+1.35, 'plaster_old', 'f0ebdf')
                p.box(0, L, -.12, .15, z+3.5, z+4.85, 'plaster_old', 'f0ebdf')
                stains(p, L, z+4.8, 10, 3, 'a89f8f', most=1.); stains(p, L, z+1.3, 8, 4, 'b4ab9a', most=.9)
            curtain(p, [a, b], z+1.35, z+3.5, 2, 1.2, BLUE, seed=int(a[1]))
        p.quad((x0, y1, z), (x1, y1, z), (x1, y0, z), (x0, y0, z), 'plaster_old', 'e2dccf')
        p.quad((x0, y0, z+4.7), (x1, y0, z+4.7), (x1, y1, z+4.7), (x0, y1, z+4.7), 'concrete', 'a9a296')
        if lod == 0:
            p.block([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], z, z+4.9)


BIKES = ('b3262c', '1f5fa8', '3a3d40', '2f7a4a', '6fa7c9', 'c96a1e', '8a8f93', '5a2f7a')


def bicycle(p, x, y, z, deg, tint, basket=False):
    """Parked bicycle along local x, about 420 triangles, leaning a little on its stand."""
    with p.at(x, y, z, deg):
        k = .12
        f = lambda u, w, v=0.: (u, v+k*w, w)
        for cx in (-.52, .52):
            ring = [f(cx+.33*cos(2*pi*i/12), .34+.33*sin(2*pi*i/12)) for i in range(13)]
            p.tube(ring, .022, 'fabric', '1c1d1e', 4)
            for i in range(3):
                a = pi*i/3+.3
                p.tube([f(cx+.31*cos(a), .34+.31*sin(a)), f(cx-.31*cos(a), .34-.31*sin(a))], .005, 'metal', 'b9bdc0', 3)
        crank, seat, head, hub0, hub1 = f(-.08, .3), f(-.24, .86), f(.34, .84), f(-.52, .34), f(.52, .34)
        for a, b in ((crank, seat), (crank, head), (f(-.21, .76), f(.33, .78)), (hub0, crank), (hub0, f(-.2, .7)), (hub1, f(.32, .98))):
            p.tube([a, b], .017, 'paint', tint, 5)
        p.tube([f(.3, 1.0, -.27), f(.32, 1.0), f(.3, 1.0, .27)], .014, 'metal', '2a2c2e', 4)
        p.box(-.36, -.12, -.06+k*.86, .06+k*.86, .86, .91, 'fabric', '232426')
        p.tube([f(-.08, .3, -.12), f(-.08, .3, .12)], .02, 'metal', '8a8e90', 4)
        p.tube([f(-.5, .3), (-.42, -.16, .0)], .01, 'metal', '7b7f82', 3)
        if basket:
            p.box(.42, .7, -.14+k, .14+k, .72, .95, 'mesh', 'c9cdd0')


@piece('ab4-bikes', (-50.0, 450.0), ranges=(75,))
def ab4_bikes(p, lod):
    """Student bicycles under the bridge and round the palm bed; a few can be ridden."""
    with campus(p):
        rnd = random.Random(8)
        ride = 0
        rows = [(on4(n)[0]+.9, n, 180+rnd.uniform(-7, 7)) for n in [429.4+.72*k for k in range(11)]]
        rows += [(on4(n)[0]+.9, n, 180+rnd.uniform(-7, 7)) for n in [445.2+.7*k for k in range(3)]]
        rows += [(D4[0]+12.7*cos(radians(a)), D4[1]+12.7*sin(radians(a)), a+rnd.uniform(-8, 8)) for a in [-40+3.6*k for k in range(13)]]
        for i, (x, y, d) in enumerate(rows):
            if rnd.random() < .1:
                continue
            z = gz(p, x, y)
            bicycle(p, x, y, z, d, BIKES[rnd.randrange(8)], rnd.random() < .3)
            if i in (2, 9, 16, 21, 26):
                ride += 1
                c = (cos(radians(d)), sin(radians(d)))
                p.spot(f'ab4-cycle-{ride}', 'cycle', x+c[0]*.95, y+c[1]*.95, z, d+180)
            p.block([(x+.8*cos(radians(d))*s-.12*sin(radians(d))*t, y+.8*sin(radians(d))*s+.12*cos(radians(d))*t) for s, t in ((-1, -1), (1, -1), (1, 1), (-1, 1))], z, z+.9)
        # short steel bollards at the mouth of the plaza
        for k in range(6):
            x, y = -58.6+1.9*k, 475.2+.5*k
            z = gz(p, x, y)
            p.cyl(x, y, z-.2, z+.85, .06, 'metal', 'c9cdd0', 10)
            p.cyl(x, y, z+.62, z+.68, .064, 'paint', 'b3262c', 10, caps=False)
            p.block(Point(x, y).buffer(.07, 2), z, z+.85)


# ==== LIBRARY =====================================================================================
LIB = [c[:2] for c in place.get('Central Library')['poly'].exterior.coords][:-1]


def louvred(p, a, b, zs, fh, out=1.0, step=0., tint='ece5d6', seed=1):
    """Library front: deep parapet bands on every floor, window strips in shadow behind them. step: extra depth per floor."""
    with p.along(a, b) as L:
        if p.lod == 2:
            p.face([(0, 0, zs[0]-1.5), (L, 0, zs[0]-1.5), (L, 0, zs[-1]+fh+.6), (0, 0, zs[-1]+fh+.6)], 'windows', tint, uv=[(0, 0), (round(L/2), 0), (round(L/2), len(zs)), (0, len(zs))])
            return
        for k, z in enumerate(zs):
            o = out+step*k
            z_ = z-1.5 if k == 0 else z
            n = max(1, round(L/3.4))
            ops = [dict(x0=(i+.5)*L/n-1.25, x1=(i+.5)*L/n+1.25, z0=z+.95, z1=z+2.45, frame='6b5a4c', glass='32424a', nx=4, nz=2) for i in range(n)]
            p.wall((0, 0), (L, 0), z_, z+fh, 'plaster_old', 'd9cfbd', ops, depth=.12)
            if k:
                p.box(-.02, L+.02, -o, 0, z-.35, z-.2, 'plaster_old', tint, skip='n')
                p.box(-.02, L+.02, -o, -o+.14, z-.2, z+.75, 'plaster_old', tint, skip='')
                with p.at(0, -o):
                    stains(p, L, z+.7, int(L/1.1), seed+k, '7d7466', most=.95)
        z = zs[-1]+fh
        p.box(-.02, L+.02, -out-step*len(zs), .16, z-.3, z-.12, 'plaster_old', tint, skip='')
        p.box(-.02, L+.02, -out-step*len(zs), -out-step*len(zs)+.16, z-.12, z+.7, 'plaster_old', tint)
        with p.at(0, -out-step*len(zs)):
            stains(p, L, z+.65, int(L), seed+9, '6f675b', most=.8)


@piece('library', 'Central Library')
def library(p, lod):
    """Central Library: white concrete with deep floor bands, skylight ridges and an L-shaped sheet roof."""
    with campus(p):
        fh, n = 3.6, 5
        top = n*fh
        zs = [k*fh for k in range(n)]
        Q = LIB
        main = Polygon([Q[0], Q[1], Q[2], Q[3], Q[4], Q[5], Q[6], Q[7], Q[8], Q[15]])
        wing = Polygon([Q[8], Q[9], Q[10], Q[11], Q[12], Q[13], Q[14], Q[15]])
        white = 'ece5d6'
        # west: tall white wall, slit windows and the red stair screen
        a, b = Q[0], Q[1]
        slit = [dict(x0=x-.45, x1=x+.45, z0=z+.8, z1=z+2.7, frame='6b5a4c', glass='32424a', nx=1, nz=2) for x in (10., 13.4, 16.8, 20.2, 23.6) for z in zs]
        if lod < 2:
            p.wall(a, b, -1.6, top+.9, 'plaster_old', white, slit, depth=.3)
            with p.along(a, b) as L:
                p.box(2.2, 6.6, -.35, 0, 2.2, top-1, 'plaster_old', 'a5452f', skip='n')
                if lod == 0:
                    for k in range(5):
                        p.box(2.3+k*1., 2.5+k*1., -.5, -.33, 2.2, top-1, 'plaster_old', 'c25a3e', skip='n')
                    for k in range(12):
                        p.box(2.2, 6.6, -.46, -.33, 2.6+k*1.2, 2.75+k*1.2, 'plaster_old', 'c25a3e', skip='n')
                    p.box(0, L, -.1, .02, top-.1, top+.1, 'plaster_old', white, skip='n')
                    stains(p, L, top+.85, 24, 5, '877d6e', most=2.6)
                    for x in (8.2, 26.):
                        p.tube([(x, -.09, -.5), (x, -.09, top)], .06, 'paint', 'cfc8b8', 6)
                    for x, z in ((12., 4.), (18.5, 7.6), (22., 11.2), (15.2, 3.9)):
                        ac(p, x, z)
        else:
            p.face([(*a, -1.5), (*b, -1.5), (*b, top+.9), (*a, top+.9)], 'plaster_old', white)
        for u, v, s in ((Q[1], Q[2], 2), (Q[2], Q[3], 3), (Q[3], Q[4], 4), (Q[4], Q[5], 5), (Q[5], Q[6], 6)):
            plain(p, u, v, n, fh, top=top+.9, tint=white, mat='plaster_old', w=1.9, bay=3.3, seed=s, units=2 if dist(u, v) > 9 else 0, frame='6b5a4c')
        louvred(p, Q[6], Q[7], zs, fh, .8, .12, seed=11)
        louvred(p, Q[7], Q[8], zs, fh, .8, .12, seed=12)
        louvred(p, Q[8], Q[9], zs[:4], fh, .8, .12, seed=13)
        louvred(p, Q[9], Q[10], zs[:4], fh, .8, .16, seed=14)
        louvred(p, Q[10], Q[11], zs[:4], fh, .7, .1, seed=15)
        for u, v in ((Q[11], Q[12]), (Q[12], Q[13])):
            plain(p, u, v, 4, fh, top=4*fh+.8, tint=white, mat='plaster_old', w=2.2, bay=3., frame='6b5a4c', seed=21, shade=.3)
        plain(p, Q[13], Q[14], 4, fh, top=4*fh+.8, tint=white, mat='plaster_old', w=1.6, bay=3., frame='6b5a4c', seed=22)
        plain(p, Q[14], Q[15], 4, fh, top=4*fh+.8, tint=white, mat='plaster_old', bay=9, seed=23)
        # north side, over the light well: open floor bands and the entrance
        u, v = Q[15], Q[0]
        L = dist(u, v)
        door = L-6.2
        louvred(p, u, v, zs[1:], fh, .9, 0, seed=31)
        plain(p, u, v, 1, fh, top=fh, tint=white, mat='plaster_old', bay=3.3, coping=False, seed=32,
              holes=[dict(x0=door-1.7, x1=door+1.7, z0=.3, z1=2.75, fill='door', frame='8f8f88', glass='2c3a40', nx=4, nz=1)])
        with p.along(u, v):
            if lod < 2:
                p.box(door-2.6, door+2.6, -2.2, 0, -1, .3, 'granite', 'c9c0b2', skip='nb')
                p.walk([(door-2.6, -2.2), (door+2.6, -2.2), (door+2.6, 0), (door-2.6, 0)], .3)
                with p.at(door, -2.8):
                    p.stairs(-2.6, 2.6, 0, 0, 2, .15, .3, 'granite', 'c9c0b2')
                p.box(door-2.4, door+2.4, -2.4, 0, 3.0, 3.18, 'plaster_old', white, skip='n')
                p.sign('CENTRAL LIBRARY', door, -2.44, 3.6, 4.4, .6, 'letters', '5a2d22')
                p.light(door, -1.2, 2.9, 'wall', 'fff2dc', 1.)
                if lod == 0:
                    p.box(door+2.5, door+3.9, -.45, 0, .0, 1.5, 'metal', '5c6a72', skip='nb')           # book drop
                    p.quad((door+2.7, -.46, 1.0), (door+3.7, -.46, 1.0), (door+3.7, -.46, 1.2), (door+2.7, -.46, 1.2), 'paint', '1d2023')
                    bench(p, 'library-bench', door-4.6, -.5, 0, 2.2, 0, '7a5a3c', 3, mat='wood')
        # roofs: concrete with skylight ridges, olive L-shaped sheet roof on the west and north, terrace on the wing
        flatroof(p, main, top, '9d968a', .9, white)
        flatroof(p, wing, 4*fh, 'a59d8f', .8, white)
        if lod < 2:
            with p.along(Q[1], Q[2], top):
                for k in range(6):
                    x = 12.2+4.2*k
                    y1 = 19. if x < 21 else 15.
                    p.box(x-.5, x+.5, 2.4 if x < 21 else 5., y1, 0, .85, 'plaster_old', 'ded6c6', skip='b')
                    p.quad((x-.55, 2.6, .86), (x+.55, 2.6, .86), (x+.55, y1-.2, .86), (x-.55, y1-.2, .86), 'glass', '7d959b')
                if lod == 0:
                    tank(p, 30, 5.2, 0); tank(p, 32, 5.2, 0)
                    p.box(24., 29., 1., 4.6, 0, 2.8, 'plaster_old', white); p.box(23.8, 29.2, .8, 4.8, 2.8, 3., 'concrete', 'b0a898')
            olive = '7d8465'
            wq = Polygon([Q[0], shift(Q[0], Q[1], 26.6), shift(Q[0], Q[1], 26.6, -9.6), shift(Q[0], Q[1], 8.4, -9.6), shift(Q[15], Q[0], 6.5, -7.4), shift(Q[15], Q[0], 6.5)])
            p.roof_pitched(wq.buffer(-.2, join_style='mitre'), top+.8, 13, .5, 'sheet_metal', olive)
        # barrel-vault link to the NLH
        c = shift(u, v, door, 2.6)
        e = (c[0]-1.4, 499.4)
        barrel(p, c, e, 3.6, gz(p, *c), gz(p, *e), 2.9, 1.1, '6fa39c', post='8f9a9c', mat='sheet_metal')
        if lod < 2:
            f = [shift(c, e, 0, 1.6), shift(c, e, dist(c, e), 1.6), shift(c, e, dist(c, e), -1.6), shift(c, e, 0, -1.6)]
            hs = [gz(p, *c)+.06, gz(p, *e)+.06]
            p.face([(*f[0], hs[0]), (*f[1], hs[1]), (*f[2], hs[1]), (*f[3], hs[0])], 'paver_red', 'ffffff')
        solid(p, main, -1.5, top+.9)
        solid(p, wing, -1.5, 4*fh+.8)


@piece('library-south', 'Library south wing')
def library_south(p, lod):
    """Long stack wing under one dark brown double-pitched roof."""
    with campus(p):
        poly = place.get('Library south wing')['poly']
        fh, n = 3.5, 3
        top = n*fh
        ring(p, poly, lambda i, a, b: plain(p, a, b, n, fh, top=top+.05, tint='e6dcc7', mat='plaster_old', bay=3.5, w=1.9, h=1.45, frame='7a6656', seed=i, units=3 if dist(a, b) > 20 else 0, coping=False, pipes=2,
                                             holes=[dict(x0=dist(a, b)/2-.9, x1=dist(a, b)/2+.9, z0=.1, z1=2.5, fill='door', frame='6a6f72', glass='4c5459', nx=2, nz=1)] if i == 5 else ()))
        q = poly.minimum_rotated_rectangle
        c = [k[:2] for k in q.exterior.coords]
        w, d = dist(c[0], c[1]), dist(c[1], c[2])
        deg = degrees(atan2(c[1][1]-c[0][1], c[1][0]-c[0][0]))
        if w > d:
            w, d, deg = d, w, deg+90
        m = q.centroid
        gable(p, (m.x, m.y, 13.6, 46.2, deg), top+.1, 2.6, .8, tint='6a5145', wall='e6dcc7', under='5a4a40')
        solid(p, poly, -1.5, top+2)


# ==== AB1 =========================================================================================
F1, FH1, CD1 = 1.2, 3.3, 2.4                       # ground floor above the lawn, storey height, corridor depth
Z1 = [F1+FH1*k for k in range(3)]
TOP1 = F1+FH1*3
WHITE1, BROWN1, TRIM1 = 'f1eee5', 'a06f58', 'c09a70'
CREAM1, PORCH1 = 'f3ead4', -1.55                    # road side paint, forecourt level under the west front
LAWN1 = -.05                                       # finished ground of the quadrangle
O1 = [c[:2] for c in place.get('AB1')['poly'].exterior.coords][:-1]
Q1 = [c[:2] for c in place.get('AB1')['poly'].interiors[0].coords][:-1]
R1 = [Q1[0], Q1[2], Q1[3], Q1[4], Q1[5], Q1[6]]    # court corners: drum west, drum east, north-east, stage east, stage west, north-west
B1 = offs(R1, -CD1, closed=True)                   # the same corners on the back wall of the corridors
DRUM1 = arc3(Q1[0], Q1[1], Q1[2], 14)
TA, TB = O1[35], O1[0]                             # tower front, east to west
TW = dist(TA, TB)
TD = 14.5                                          # tower depth
TC, TE = shift(TA, TB, TW, -TD), shift(TA, TB, 0, -TD)
AXIS1 = [shift(B1[0], B1[1], dist(B1[0], B1[1])/2), shift(TA, TB, TW/2)]      # hall from the drum to the portico
EAST1 = [shift(R1[2], R1[3], 20.8, -CD1), (-9.0, 578.0)]                      # through passages, corridor to outside
WEST1 = [shift(R1[4], R1[5], 42., -CD1), (-79.6, 562.6)]
SOUTH1 = [(-44.5, 538.1), (-42.75, 534.3)]
PASS1 = ((AXIS1, 4.8), (EAST1, 2.6), (WEST1, 2.6), (SOUTH1, 2.2))
WELL1 = 27.6                                       # where the open stair leaves the east corridor
STEPS1 = 9                                         # corridor bay on the east side with steps to the lawn


def line_s(a, b, q):
    """Distance along a->b of the foot of q."""
    L = dist(a, b)
    return ((q[0]-a[0])*(b[0]-a[0])+(q[1]-a[1])*(b[1]-a[1]))/L


def gaps1(a, b, z=F1, h=2.75):
    """Openings that the through passages make in a wall line."""
    out = []
    for (u, v), w in PASS1:
        g = LineString([shift(u, v, -.6), shift(u, v, dist(u, v)+.6)]).intersection(LineString([a, b]))
        if not g.is_empty:
            s = line_s(a, b, (g.x, g.y))
            if w/2 < s < dist(a, b)-w/2:
                out.append(dict(x0=s-w/2, x1=s+w/2, z0=z, z1=z+h, fill='void'))
    return out


def fins1(p, a, b, seed=1, holes=()):
    """Road front of the wings: narrow dark windows hard against closely spaced brown fins, over a plain plinth."""
    with p.along(a, b) as L:
        zb = min(gz(p, *shift(a, b, L*k/6, 1.)) for k in range(7))-1.
        n = max(1, round((L-1.2)/1.72))
        w = (L-1.2)/n
        if p.lod == 2:
            p.face([(0, 0, zb), (L, 0, zb), (L, 0, TOP1+.5), (0, 0, TOP1+.5)], 'windows', 'cdbfb2', uv=[(0, -.6), (n, -.6), (n, 3.1), (0, 3.1)])
            return
        clear = lambda x0, x1, z=0: not any(h['x0']-.2 < x1 and x0 < h['x1']+.2 and z < h['z1'] for h in holes)
        ops = [dict(x0=.6+(i+1)*w-.21-.8, x1=.6+(i+1)*w-.21, z0=z+.8, z1=z+2.75, frame='4b3c33', glass='1f272c', nx=1, nz=2) for i in range(n) for z in Z1]
        ops = [o for o in ops if clear(o['x0'], o['x1'], o['z0'])]
        if seed == 1:                                                        # dark basement doors in the tall plinth beside the porch
            g = PORCH1
            ops += [dict(x0=x, x1=x+u, z0=g, z1=g+1.95, frame='3d332c', glass='15181a', nx=k, nz=1) for x, u, k in ((5.3, 1.15, 1), (8.2, 1.7, 2), (17.4, 1.15, 1), (20.3, 1.7, 2))]
        pierced(p, L, zb, TOP1+.5, 'plaster', CREAM1, ops+list(holes), .3)
        for i in range(n+1):
            x = .6+i*w
            if clear(x, x):
                p.box(x-.15, x+.15, -.44, 0, F1-.1, TOP1+.1, 'plaster', BROWN1, skip='nb')
        p.box(0, L, -.48, .1, TOP1+.1, TOP1+.34, 'plaster', BROWN1, skip='n')
        p.box(0, L, -.46, 0, F1-.28, F1-.1, 'plaster', '8f6552', skip='n')
        if p.lod == 0:
            for i in range(n):                                               # folded panels above and below each window
                x0, x1 = .6+i*w+.15, .6+(i+1)*w-.15
                if not clear(x0, x1):
                    continue
                u = [x0+(x1-x0)*t for t in (0, .2, .38, .6, .8, 1.)]
                d = (.03, .2, .06, .2, .06, .2)
                for z0, z1 in ((F1-.1, Z1[0]+.78), (Z1[0]+2.77, Z1[1]+.78), (Z1[1]+2.77, Z1[2]+.78), (Z1[2]+2.77, TOP1+.1)):
                    for j in range(5):
                        p.quad((u[j], -d[j], z0), (u[j+1], -d[j+1], z0), (u[j+1], -d[j+1], z1), (u[j], -d[j], z1), 'plaster', CREAM1)
                    if z1 < TOP1:
                        p.face([(x1, 0, z1), (x0, 0, z1)]+[(u[j], -d[j], z1) for j in range(6)], 'plaster', 'd8ceb9')
            if seed == 1:                                                    # shallow panels and pipes on the plinth
                for x in (11.2, 14.2, 23.4, 26.4):
                    if x+2.1 < L:
                        for c in ((x, x+2.1, F1-.62, F1-.56), (x, x+2.1, PORCH1+.5, PORCH1+.56), (x, x+.06, PORCH1+.56, F1-.62), (x+2.04, x+2.1, PORCH1+.56, F1-.62)):
                            p.box(c[0], c[1], -.04, 0, c[2], c[3], 'plaster', 'd9cdb7', skip='n')
                p.tube([(7.4, -.07, F1-.3), (7.4, -.07, F1-.9), (6.9, -.07, F1-.95), (6.9, -.07, PORCH1)], .035, 'paint', 'cfcabd', 5)
            stains(p, L, F1-.3, int(L/2.2), seed, 'b3a896', most=.7)
            for x in (.25, L-.25):
                p.tube([(x, -.09, zb+.6), (x, -.09, TOP1)], .06, 'paint', 'd6d1c5', 6)


def end1(p, a, b, seed=1):
    """White end wall of a wing with one tall brown louvre strip."""
    with p.along(a, b) as L:
        zb = min(gz(p, *shift(a, b, L*k/3, 1.)) for k in range(4))-1.
        if p.lod == 2:
            p.face([(0, 0, zb), (L, 0, zb), (L, 0, TOP1+.5), (0, 0, TOP1+.5)], 'plaster', WHITE1)
            p.quad((L*.62, -.06, F1), (L*.62+1.9, -.06, F1), (L*.62+1.9, -.06, TOP1-.4), (L*.62, -.06, TOP1-.4), 'paint', '5d453a')
            return
        x = L*.62
        strip_ = [dict(x0=x, x1=x+1.9, z0=F1+.2, z1=TOP1-.5, fill='void')] if L > 5 else []
        p.wall((0, 0), (L, 0), zb, TOP1+.5, 'plaster', WHITE1, strip_, depth=.35)
        if strip_:
            p.quad((x, .33, F1+.2), (x+1.9, .33, F1+.2), (x+1.9, .33, TOP1-.5), (x, .33, TOP1-.5), 'paint', '3a2d28')
            for k in range(int((TOP1-.7-F1)/.3)) if p.lod == 0 else ():
                z = F1+.25+k*.3
                p.face([(x, .06, z), (x+1.9, .06, z), (x+1.9, .24, z+.2), (x, .24, z+.2)], 'metal', '6e5346')
            for u in (x-.16, x+1.9):
                p.box(u, u+.16, -.3, .02, F1, TOP1-.3, 'plaster', WHITE1, skip='n')
        p.box(-.05, L+.05, -.12, .14, TOP1+.42, TOP1+.56, 'plaster', 'd9d2c4')
        stains(p, L, TOP1+.42, int(L/1.2), seed, 'b9b0a0', most=2.)
        if p.lod == 0 and L > 6:
            ac(p, 1.2, Z1[1]+.3); ac(p, 2.5, Z1[2]+.3)


def stairwell1(p, a, b, x0):
    """Open dog-leg stair behind the corridor a->b, serving all three floors. Returns its footprint."""
    w, n, run = 1.45, 11, .3
    y0, rise = CD1+.25, FH1/22
    y1 = y0+n*run
    x1 = x0+2*w+.2
    foot = Polygon([shift(a, b, x, -y) for x, y in ((x0, CD1), (x1, CD1), (x1, y1+1.5), (x0, y1+1.5))])
    if p.lod == 2:
        return foot
    with p.along(a, b):
        top = TOP1-.12
        for u, v in (((x0, y1+1.5), (x0, CD1)), ((x0, y1+1.5), (x1, y1+1.5)), ((x1, CD1), (x1, y1+1.5))):
            q = [(*u, F1), (*v, F1), (*v, top), (*u, top)]
            p.face(q if u[1] == v[1] else q[::-1], 'plaster', 'e6e0d3')
        p.box(x0, x1, y0-.25, y1+1.5, F1-.02, F1, 'floor_tile', 'b9b2a4', skip='nsewb')
        p.walk([(x0, CD1), (x1, CD1), (x1, y0+.02), (x0, y0+.02)], F1)
        p.face([(x0, y1+1.5, top), (x1, y1+1.5, top), (x1, CD1, top), (x0, CD1, top)], 'plaster', 'e6e2da')
        for k, z in enumerate(Z1[:2]):
            zm, z2 = z+FH1/2, z+FH1
            with p.at(0, 0, 0):
                p.stairs(x0, x0+w, y0, z, n, rise, run, 'granite', 'b7aea0')
            with p.at(x1, y1, 0, 180):
                p.stairs(0, w, 0, zm, n, rise, run, 'granite', 'b7aea0')
            for xa, za, zb in ((x0, z, zm), (x1-w, z2, zm)):                 # undersides
                p.face([(xa, y1, zb-.16), (xa+w, y1, zb-.16), (xa+w, y0, za-.16), (xa, y0, za-.16)], 'plaster', 'd9d3c7')
            p.box(x0, x1, y1, y1+1.5, zm-.16, zm, 'floor_tile', 'b9b2a4')
            p.walk([(x0, y1-.02), (x1, y1-.02), (x1, y1+1.5), (x0, y1+1.5)], zm)
            p.box(x0, x1, CD1, y0, z2-.16, z2, 'floor_tile', 'b9b2a4', skip='')
            p.walk([(x0, CD1), (x1, CD1), (x1, y0), (x0, y0)], z2)
            c = x0+w+.1
            p.block([(c-.09, y0+.05), (c+.09, y0+.05), (c+.09, y1), (c-.09, y1)], z, z2+.9)
            if k == 0:                                                       # low space under the first turn
                p.block([(x1-w, y0+n*run*.55), (x1, y0+n*run*.55), (x1, y1+1.4), (x1-w, y1+1.4)], z, zm-.2)
                p.block([(x0+.05, y1), (x0+w, y1), (x0+w, y1+1.45), (x0+.05, y1+1.45)], z, zm-.2)
            if p.lod == 0:
                for s, (za, zb) in ((-.07, (z, zm)), (.07, (z2, zm))):
                    p.tube([(c+s, y0, za+.95), (c+s, y1, zb+.95)], .03, 'metal', '7a5a44', 6)
                    for j in range(0, n+1, 2):
                        t = j/n
                        y, zz = y0+(y1-y0)*t, za+(zb-za)*t
                        p.tube([(c+s, y, zz), (c+s, y, zz+.95)], .014, 'metal', '6d6f70', 4)
                tubelight(p, (x0+x1)/2, y1+.75, z2-.02)
        z = Z1[2]                                                            # guard over the open side of the well
        p.rail([(x0, y0+.02, z), (x0+w+.1, y0+.02, z)], 1., '7a5a44')
    return foot


def court1(p):
    """Three floors of open corridors round the quadrangle, the drum at its north tip and the end above the stage."""
    names = {1: 'ne', 2: 'e', 4: 'w', 5: 'nw'}
    back = 'e3dccf'
    for i in (1, 2, 3, 4, 5, 0):
        j = (i+1) % 6
        a, b, u, v = R1[i], R1[j], B1[i], B1[j]
        L = dist(a, b)
        n = max(1, round(L/3.55))
        if i:
            gallery(p, a, b, Z1 if i != 3 else Z1[1:], FH1, CD1, 3.55, WHITE1, back, None, '8b7a6b', pier=.44, parapet=.92, lintel=.62,
                    open_=[(0, STEPS1)] if i == 2 else (), core=False, mat='plaster', seed=i*7)
            with p.along(a, b) as LL:
                zb = LAWN1-.6
                if i != 3:                                                   # plinth above the lawn, brick courses under the paint
                    p.face([(0, -.05, zb), (LL, -.05, zb), (LL, -.05, F1), (0, -.05, F1)], 'plaster', 'e6e1d5')
                    if p.lod == 0:
                        for z in (.25, .55, .85):
                            p.box(0, LL, -.075, -.05, z, z+.03, 'plaster', 'd3ccbd', skip='nb')
                    if p.lod < 2:
                        p.box(0, LL, -.2, 0, F1-.1, F1+.02, 'plaster', WHITE1, skip='n')
                if p.lod < 2:
                    p.box(-.1, LL+.1, -.5, .2, TOP1+.02, TOP1+.12, 'plaster', TRIM1)      # brown band at the eave
                    p.box(-.1, LL+.1, -.42, -.24, TOP1+.12, TOP1+.55, 'plaster', WHITE1)
                if p.lod == 0:
                    for k in range(0, n+1, 3):
                        x = min(max(k*LL/n, .5), LL-.5)
                        p.tube([(x+.3, -.18, LAWN1), (x+.3, -.18, TOP1)], .045, 'paint', 'd8d3c7', 6)
        o = line_s(u, v, a)
        Lb = dist(u, v)
        for lv, z in enumerate(Z1):
            front = DRUM1 if i == 0 else [a, b]
            poly = Polygon([*front, v, u])
            if p.lod < 2:
                p.flat(poly, z, 'floor_tile', 'cfc8ba')
                p.flat(poly, z+FH1-.12, 'plaster', 'e6e2da', up=False)
            for q in [front[k:k+2]+[shift(u, v, Lb*(k+1)/(len(front)-1)), shift(u, v, Lb*k/(len(front)-1))] for k in range(len(front)-1)]:
                p.walk(q, z)
            if p.lod == 2:
                continue
            ops = gaps1(u, v) if lv == 0 else []
            if i == 2:
                s = line_s(u, v, shift(a, b, WELL1))
                ops.append(dict(x0=s, x1=s+3.1, z0=z, z1=z+2.75, fill='void'))
            w = L/n
            doors = []
            for k in range(n if i not in (0, 3) else 0):
                c = o+(k+.5)*w
                op = dict(x0=c-.55, x1=c+.55, z0=z, z1=z+2.15, fill='door', frame='6d4a30', glass='4a3626', nx=2, nz=1) if k % 3 == 1 else \
                    dict(x0=c-.85, x1=c+.85, z0=z+1.05, z1=z+2.35, frame='7b6a5c', glass='37434a', nx=3, nz=2)
                if not any(g['x0']-.3 < op['x1'] and op['x0'] < g['x1']+.3 for g in ops if g.get('fill') == 'void'):
                    ops.append(op)
                    if op.get('fill') == 'door':
                        doors.append(op)
            with p.along(u, v) as LL:
                p.wall((0, 0), (LL, 0), z, z+FH1-.12, 'plaster', back, ops, depth=.12) if p.lod == 0 or lv == 0 else pierced(p, LL, z, z+FH1-.12, 'plaster', back, [o for o in ops if o.get('fill') != 'void'])
                if p.lod == 0:
                    if lv == 0:                                              # blue-grey dado
                        x = 0.
                        for g in sorted((g for g in ops if g['z0'] < z+.1), key=lambda g: g['x0'])+[dict(x0=LL, x1=LL)]:
                            if g['x0'] > x+.05:
                                p.box(x, g['x0'], -.012, 0, z, z+.98, 'paint', '6f889b', skip='newb')
                            x = g['x1']
                    for d in doors:
                        p.sign(f"{names[i].upper()} {lv}{int(d['x0']*3)%30+1:02d}", (d['x0']+d['x1'])/2, -.03, z+2.35, .7, .2, 'board', 'ffffff', '3a4a56')
                    for k in range(0, n, 2):
                        tubelight(p, o+(k+.5)*w, -CD1/2, z+FH1-.12)
                    if i in (1, 2, 4, 5):
                        for k in range(3, n, 6 if lv == 0 else 9):
                            c = o+k*w
                            if not any(g['x0']-1 < c < g['x1']+1 for g in ops if g.get('fill') == 'void'):
                                noticeboard(p, c, z+1.12, 1.3, .95, 0, ('2f6b3f', '8a2f2f', '2f4f7a')[k % 3], seed=k+lv)
                        if lv == 0:
                            for k in (4, 10, 15):
                                if k < n and i in (2, 4):
                                    bench(p, f'ab1-{names[i]}-bench{k}', o+(k+.5)*w, -.34, z, 1.9, 0, '6b4a33', 3, back=False, mat='wood')
        if i == 3 and p.lod < 2:                                             # perforated screens in the middle bay over the stage
            with p.along(a, b) as LL:
                for z in Z1[1:]:
                    for r in range(7 if p.lod == 0 else 0):
                        p.box(LL/2-1.1, LL/2+1.1, .3, .38, z+.95+r*.27, z+1.03+r*.27, 'concrete', '8b7a6b')
                    for r in range(9 if p.lod == 0 else 0):
                        p.box(LL/2-1.1+r*.26, LL/2-1.02+r*.26, .3, .38, z+.95, z+2.68, 'concrete', '8b7a6b')
    drum1(p)
    if p.lod == 0:
        wellp = stairwell1(p, R1[2], R1[3], WELL1)
        with p.along(R1[2], R1[3]) as L:                                     # steps from the corridor down to the lawn
            x = (STEPS1+.5)*L/round(L/3.55)
            with p.at(x, -.12-9*.3, LAWN1):
                flight(p, -1.5, 1.5, 0, 0, 9, (F1-LAWN1)/9, .3, 'granite', 'cbbfae')
            p.box(x-1.5, x+1.5, -.13, .3, F1-.3, F1, 'granite', 'cbbfae', skip='nb')
            p.walk([(x-1.5, -.2), (x+1.5, -.2), (x+1.5, .3), (x-1.5, .3)], F1)
    elif p.lod == 1:
        stairwell1(p, R1[2], R1[3], WELL1)


def drum1(p):
    """Rounded tip of the corridors where the tower hall comes out, with steps down to the lawn path."""
    pts = DRUM1 if p.lod == 0 else DRUM1[::2]
    m = len(DRUM1)//2
    if p.lod == 2:
        strip(p, pts, LAWN1-.5, TOP1+.5, 'windows', WHITE1)
        return
    for z in Z1:
        lo = [q for q in (pts[:len(pts)//2-1], pts[len(pts)//2+1:])] if z == F1 else [pts]
        for q in lo:
            course(p, q, z+.02, z+1.02, .06, .14, 'plaster', WHITE1)
            for a, b in zip(q, q[1:]):
                p.block_line(a, b, .22, z, z+1.02)
        course(p, pts, z+FH1-.6, z+FH1, .06, .2, 'plaster', WHITE1)
        course(p, pts, z-.14, z+.02, .2, .1, 'plaster', WHITE1)
        for k in (1, 4, 10, 13) if z == F1 else (1, 4, 7, 10, 13):
            x, y = offs(DRUM1, -.05)[k]
            p.cyl(x, y, z, z+FH1-.5, .2, 'plaster', WHITE1, 14, caps=False)
            p.block(Point(x, y).buffer(.2, 2), z, z+FH1-.5)
        if p.lod == 0:
            tubelight(p, *shift(R1[0], R1[1], dist(R1[0], R1[1])/2, .3), z+FH1-.12)
    course(p, pts, LAWN1-.5, F1, .05, .2, 'plaster', 'e6e1d5')
    course(p, pts, TOP1+.02, TOP1+.12, .5, .2, 'plaster', TRIM1)
    course(p, pts, TOP1+.12, TOP1+.55, .42, -.24, 'plaster', WHITE1)
    # steps along the line of the lawn path
    c, d = DRUM1[m], shift(DRUM1[m], (-40.5, 542.), 6)
    with p.along(c, d):
        with p.at(.15+9*.3, 0, LAWN1, 90):
            flight(p, -1.7, 1.7, 0, 0, 9, (F1-LAWN1)/9, .3, 'granite', 'd8cdb9')
        p.box(-1.2, .2, -1.7, 1.7, F1-.4, F1, 'granite', 'd8cdb9', skip='wb')
        p.walk([(-1.2, -1.7), (.2, -1.7), (.2, 1.7), (-1.2, 1.7)], F1)
    # solid head above the roofs, between the wings, with its curved tip
    tip = arc3(shift(B1[0], B1[1], 1.2, -1.2), shift(B1[0], B1[1], dist(B1[0], B1[1])/2, 1.3), shift(B1[0], B1[1], dist(B1[0], B1[1])-1.2, -1.2), 10)
    head = Polygon([*tip, (-46.4, 631.6), (-61.0, 627.6)])
    p.prism(head, TOP1, TOP1+3.1, 'plaster', WHITE1, top=('concrete', 'c9c2b2'))
    ring_ = head.difference(head.buffer(-.18, join_style='mitre'))
    p.prism(ring_, TOP1+3.1, TOP1+3.7, 'plaster', WHITE1)
    if p.lod == 0:
        a, b = (-61.0, 627.6), tip[0]
        with p.along(a, b) as L:
            for k in range(7):
                x = L*.2+k*1.05
                p.quad((x, -.03, TOP1+1.7), (x+.6, -.03, TOP1+1.7), (x+.6, -.03, TOP1+2.6), (x, -.03, TOP1+2.6), 'glass', '2f3a40')
        for q in (tip[2:6], tip[5:9]):
            pass


def hall1(p):
    """Plain covered passages: tower hall, east, west and south. Floors, walls, lights and notice boards."""
    for n, ((a, b), w) in enumerate(PASS1):
        with p.along(a, b) as L:
            z, h = F1, 2.75
            wall = {0: (B1[0], B1[1]), 1: (B1[2], B1[3]), 2: (B1[4], B1[5]), 3: (B1[3], B1[4])}[n]
            end = {0: (TA, TB), 1: (O1[25], O1[26]), 2: (O1[9], O1[10]), 3: (O1[15], O1[16])}[n]
            o = p.origin
            def hit(y, line):                                                # where a side wall meets a wall line
                P0, P1 = shift(a, b, 0, -y), shift(a, b, L, -y)
                (x1, y1), (x2, y2) = line
                dx, dy = P1[0]-P0[0], P1[1]-P0[1]
                t = ((x1-P0[0])*(y2-y1)-(y1-P0[1])*(x2-x1))/(dx*(y2-y1)-dy*(x2-x1))
                return t*L
            xs = {s: (hit(s*w/2, wall)+.1, hit(s*w/2, end)-.1) for s in (-1, 1)}
            if p.lod < 2:
                q = [(xs[-1][0]-.15, -w/2, z), (xs[-1][1]+.15, -w/2, z), (xs[1][1]+.15, w/2, z), (xs[1][0]-.15, w/2, z)]
                p.face(q, 'floor_tile', 'd2ccbf' if n else 'cdbfae')
                p.face([(u, v, z+h) for u, v, _ in q][::-1], 'plaster', 'ece8df')
                p.wall((xs[-1][1], -w/2), (xs[-1][0], -w/2), z, z+h, 'plaster', 'ece7dc')
                p.wall((xs[1][0], w/2), (xs[1][1], w/2), z, z+h, 'plaster', 'ece7dc')
            p.walk([(-.4, -w/2), (L+.4, -w/2), (L+.4, w/2), (-.4, w/2)], z)
            if p.lod:
                continue
            for s in (-1, 1):
                p.box(xs[s][0], xs[s][1], s*w/2-(.012 if s > 0 else 0), s*w/2+(0 if s > 0 else .012), z, z+.98, 'paint', '6f889b', skip='ewb')
            for k in range(max(1, int(L/4))):
                tubelight(p, (k+.5)*L/max(1, int(L/4)), 0, z+h, n > 0)
            if n < 3:
                with p.at(0, w/2):
                    for k in range(1, max(2, int(L/5))):
                        noticeboard(p, k*5., z+1.1, 2., 1.1, 0, ('2f6b3f', '2f4f7a', '8a2f2f')[k % 3], seed=k+n)
            if n:                                                            # steps down to the ground outside
                g = gz(p, *shift(a, b, L+3.2))
                m = max(1, ceil((F1-g)/.15))
                d = .5 if n < 3 else .3
                p.box(L-.05, L+d, -w/2-.2, w/2+.2, g-.6, F1, 'granite', 'cbbfae', skip='wb')
                p.walk([(L-.1, -w/2-.2), (L+d, -w/2-.2), (L+d, w/2+.2), (L-.1, w/2+.2)], F1)
                with p.at(L+d+m*.3, 0, g, 90):
                    flight(p, -w/2-.2, w/2+.2, 0, 0, m, (F1-g)/m, .3, 'granite', 'cbbfae')
                if n < 3:
                    p.box(L-.02, L+1.7, -w/2-.5, w/2+.5, F1+h+.15, F1+h+.32, 'plaster', WHITE1, skip='w')
                    p.light(L+.8, 0, F1+h, 'wall', 'fff0d8', 1.)
                    with p.at(L, 0, 0, 90):
                        p.sign('ACADEMIC BLOCK 1', 0, -1.73, F1+h+.24, 2.2, .2, 'letters', '5a4034')


def stage1(p):
    """Stage under a deep white slab at the south end, with central steps, two red ramps and cross paving."""
    a, b = R1[3], R1[4]
    e1, w1 = -.69, .464                                                      # how the wings splay away from the stage line
    red, rampt = 'c9856c', 'd58a78'
    with p.along(a, b) as L:
        at = lambda t, g=0.: ((e1*t+g, -t), (L+w1*t-g, -t))
        tf, ts, cx = 6.6, 7.4, 5.75
        P = Polygon([*at(0), *at(tf)[::-1]])
        if p.lod < 2:
            p.flat(P, F1+.01, 'floor_tile', 'a4654f')
            (x0, y), (x1, _) = at(tf)
            p.wall((x0, y), (x1, y), LAWN1-.4, F1, 'plaster', 'efebe1')
            p.box(x0, x1, y-.08, y+.25, F1-.1, F1+.03, 'plaster', 'd9cfbe', skip='nb')
        p.walk([at(0)[0], at(0)[1], at(tf)[1], at(tf)[0]], F1)
        p.block(P.buffer(-.02), LAWN1-.5, F1-.04)
        # slab over the stage
        S = Polygon([*at(.1, .1), *at(ts, .1)[::-1]])
        z0, z1 = Z1[1]-.75, Z1[1]+.12
        p.prism(S, z0+.45, z1, 'plaster', WHITE1, top=('concrete', 'b3aa9a'), bottom=True)
        (x0, y), (x1, _) = at(ts, .1)
        p.box(x0, x1, y, y+.35, z0, z1+.02, 'plaster', WHITE1, skip='')
        with p.at(x0, y):
            stains(p, x1-x0, z1, 16, 4, 'b9af9e', most=.55)
        for x in (.4, L-.3):
            p.box(x-.28, x+.28, -5.6, -4.9, F1, z0+.5, 'plaster', 'e6e2da', skip='tb')
            p.block([(x-.28, -5.6), (x+.28, -5.6), (x+.28, -4.9), (x-.28, -4.9)], F1, z0)
        if p.lod == 0:
            for k in range(4):
                x = x0+(x1-x0)*(k+.5)/4
                p.box(x-.18, x+.18, y+.5, y+.8, z0+.2, z0+.45, 'metal', '3b3f42')
                p.light(x, y+.7, z0+.1, 'wall', 'fff0d0', 1.3)
            for q in (z1+.35, z1+.7, z1+1.02):                                # guard rail round the slab
                p.tube([(x0+.3, y+.15, q), (x1-.3, y+.15, q)], .022, 'metal', '9aa0a2', 5)
            # red curtain on the back wall
            u, v = p.world((0, 0))[:2], None
            for k in range(30):
                x = .5+k*(L-1.)/30
                s = .06 if k % 2 else 0
                p.quad((x, CD1-.1-s, F1+.05), (x+(L-1)/30, CD1-.16+s, F1+.05), (x+(L-1)/30, CD1-.16+s, Z1[1]-.35), (x, CD1-.1-s, Z1[1]-.35), 'fabric', '8f1d22')
            p.box(.4, L-.4, CD1-.3, CD1-.05, Z1[1]-.4, Z1[1]-.2, 'fabric', 'c79a3a')
        # central steps
        with p.at(cx, -tf-9*.3, LAWN1):
            flight(p, -1.8, 1.8, 0, 0, 9, (F1-LAWN1)/9, .3, 'granite', 'ddd1ba')
        # ramps along the wings
        rl, rw = 11., 1.9
        for A, B, sgn in ((R1[3], R1[2], 1), (R1[4], R1[5], -1)):
            pass
    for A, B, d in ((R1[3], R1[2], -1), (R1[4], R1[5], 1)):                  # d: side of the court seen along the wing
        cosv = .822 if d < 0 else .908
        s0, s1 = 6.6/cosv-(0 if d < 0 else .0), 6.6/cosv+11.2
        ed = lambda s, k: shift(A, B, s, d*k)
        zz = lambda s: F1+(LAWN1-F1)*(s-s0)/(s1-s0)
        i0, i1 = s0+(.9 if d < 0 else .55), s1                                # the platform edge meets the wing at an angle
        q = [ed(s0, .1), ed(s1, .1), ed(s1, 2.), ed(i0, 2.)]
        zs = [F1, LAWN1+.02, LAWN1+.02, zz(i0)]
        f = [(*c, z) for c, z in zip(q, zs)]
        if p.lod < 2:
            up = f if d < 0 else f
            c = _up(up)
            p.face(up if c else up[::-1], 'paver_red', 'f2ded6')
            side = [ed(i0, 2.), ed(s1, 2.)]
            g = [(*side[0], LAWN1-.3), (*side[1], LAWN1-.3), (*side[1], LAWN1+.02), (*side[0], zz(i0))]
            p.face(g if d > 0 else g[::-1], 'plaster', 'efebe1')
            p.rail([(*ed(i0, 1.95), zz(i0)), (*ed(s1, 1.95), LAWN1+.02)], .95, 'c2c6c6', bars=3)
            p.rail([(*ed(s0+.2, .2), zz(s0+.2)), (*ed(s1, .2), LAWN1+.02)], .95, 'c2c6c6', bars=3, collide=False)
        p.walk(q, zs)
        for k in range(5):
            u0, u1 = i0+(s1-i0)*k/6, i0+(s1-i0)*(k+1)/6
            p.block([ed(u0, .15), ed(u1, .15), ed(u1, 1.9), ed(u0, 1.9)], LAWN1-.5, zz(u1)-.06)
    # paving: the cross in front of the stage and the yellow edge lines of the lawn path
    if p.lod < 2:
        z = LAWN1+.05
        with p.along(a, b) as L:
            at = lambda t, g=0.: ((e1*t+g, -t), (L+w1*t-g, -t))
            (x0, y0), (x1, _) = at(15.2, .3)
            (x2, y1), (x3, _) = at(19.2, .3)
            p.face([(x2, y1, z), (x3, y1, z), (x1, y0, z), (x0, y0, z)], 'paver_red', 'f2e2da')
            for q in (((x0, y0), (cx-2, y0)), ((cx+2, y0), (x1, y0)), ((x2, y1), (cx-2.4, y1)), ((cx+1.4, y1), (x3, y1))):
                p.box(q[0][0], q[1][0], q[0][1]-.07, q[0][1]+.07, z-.1, z+.04, 'paint', 'd9b43a', skip='b')
            p.face([(cx-1.7, -15.2, z), (cx+1.7, -15.2, z), (cx+1.8, -9.3, z), (cx-1.8, -9.3, z)][::1], 'paver_red', 'f2e2da')
        s, t = (-51.6, 609.), (-42.0, 551.2)
        with p.along(s, t) as L:
            for u in (-1.62, -.6, .46, 1.5):
                p.box(0, L, u, u+(.12 if abs(u) > 1 else .14), z-.08, z+.015, 'paint', 'c9a23c' if abs(u) > 1 else 'c2a258', skip='b')


def seat1(p):
    """Curved stepped seat on the east side of the lawn."""
    c = (-39.5, 587.)
    n = (12, 6, 3)[p.lod]
    for k in range(3):
        r0, r1 = 8.+k*.75, 8.75+k*.75+(.1 if k == 2 else 0)
        z = LAWN1+.42*(k+1)
        A, B = arc(*c, r0, -32, 34, n), arc(*c, r1, -32, 34, n)
        for i in range(n):
            q = [(*A[i], z), (*B[i], z), (*B[i+1], z), (*A[i+1], z)]
            p.face(q, 'plaster', 'e8d9c6')
            p.face([(*A[i+1], LAWN1-.3), (*A[i], LAWN1-.3), (*A[i], z), (*A[i+1], z)], 'plaster', 'b9604a')
            if k == 2:
                p.face([(*B[i], LAWN1-.3), (*B[i+1], LAWN1-.3), (*B[i+1], z), (*B[i], z)], 'plaster', 'dccdb9')
            p.block([A[i], B[i], B[i+1], A[i+1]], LAWN1-.3, z)
        for e, f in ((A[0], B[0]), (B[-1], A[-1])):
            p.face([(*e, LAWN1-.3), (*f, LAWN1-.3), (*f, z), (*e, z)], 'plaster', 'dccdb9')
        for i, t in enumerate((-22, -8, 8, 22) if k < 2 else ()):
            x, y = c[0]+(r0+.3)*cos(radians(t)), c[1]+(r0+.3)*sin(radians(t))
            p.spot(f'ab1-seat-{k*4+i+1}', 'seat', x, y, z, deg=t+180)


def tower1(p):
    """Front tower: five bays between brown fins, bowed white spandrels, blank attic, roof lettering on a frame."""
    zc, st = 6.4, 3.15                                                       # canopy level, storey height
    att = zc+3*st
    top = att+1.9
    zg = min(gz(p, *shift(TA, TB, TW*k/3, 1.)) for k in range(4))-1.2
    fl, bw = .62, (TW-1.24)/5
    if p.lod == 2:
        p.prism(Polygon([TA, TB, TC, TE]), -1.6, top, 'plaster', WHITE1)
        with p.along(TA, TB) as L:
            p.quad((.4, -.05, zc), (L-.4, -.05, zc), (L-.4, -.05, att), (.4, -.05, att), 'windows', 'cfc4b8', uv=[(0, 0), (5, 0), (5, 3), (0, 3)])
            p.quad((.4, -.05, F1), (L-.4, -.05, F1), (L-.4, -.05, F1+3.6), (.4, -.05, F1+3.6), 'paint', '4a3f3a')
        p.roof_pitched(Polygon([TA, TB, TC, TE]), top, 13, .3, 'sheet_metal', 'f1f0eb')
        return
    with p.along(TA, TB) as L:
        # portico wall: glass between brown stone piers, open in the middle
        c = line_s(TA, TB, shift(*AXIS1, dist(*AXIS1)))
        w = 4.8
        for x0, x1 in ((-.08, 1.6), (L-1.6, L+.08)):
            p.box(x0, x1, -.5, .3, zg, zc-.9, 'stone_wall', 'c9a48c', skip='n')
            p.block([(x0, -.5), (x1, -.5), (x1, .3), (x0, .3)], zg, zc-.9)
        glass = [dict(x0=x0+.12, x1=x1-.12, z0=F1+.05, z1=F1+2.9, frame='5b4a40', glass='35505a', nx=3, nz=2) for x0, x1 in ((1.6, c-w/2), (c+w/2, L-1.6))]
        p.wall((1.6, 0), (L-1.6, 0), F1-.2, zc, 'plaster', 'd9b594', [dict(g, x0=g['x0']-1.6, x1=g['x1']-1.6) for g in glass]+[dict(x0=c-w/2-1.6, x1=c+w/2-1.6, z0=F1, z1=F1+2.75, fill='void')], depth=.2)
        p.box(1.6, L-1.6, -.12, 0, F1+3.05, F1+3.3, 'plaster', BROWN1, skip='n')
        # storeys
        for k in range(3):
            z = zc+k*st
            for i in range(5):
                x0, x1 = fl+i*bw+.52, fl+(i+1)*bw-.52
                m = (12, 4)[p.lod]
                bow = arc3((x0, -.02), ((x0+x1)/2, -.42), (x1, -.02), m)
                course(p, bow, z, z+1.15, 0, .4, 'plaster', WHITE1)
                curtain(p, [(x0, .22), (x1, .22)], z+1.15, z+st, [z+2.55], .72, ('2b343a', '364148', '313b42', '50595c'), '4a4541', .05, seed=k*5+i)
                p.box(x0, x1, -.1, .25, z+st-.14, z+st, 'plaster', 'ddd6c8', skip='n')
                if p.lod == 0 and (i+k) % 4 == 1:
                    p.quad((x0+.3, .24, z+1.3), (x0+1.2, .24, z+1.3), (x0+1.2, .24, z+st-.3), (x0+.3, .24, z+st-.3), 'fabric', 'd9cdb4')
        for i in range(6):
            x = fl+i*bw
            if i in (0, 5):
                p.box(x-.62 if i == 0 else x-.5, x+.5 if i == 0 else x+.62, -.55, .3, zc-.6, att+.1, 'plaster', BROWN1, skip='nb')
            else:
                for s in (-1, 1):
                    p.box(x+s*.36-.17, x+s*.36+.17, -.55, .3, zc-.6, att+.1, 'plaster', BROWN1, skip='nb')
                p.box(x-.2, x+.2, -.2, .3, zc-.6, att+.1, 'plaster', 'a39a90', skip='nb')
        p.wall((0, 0), (L, 0), att, top, 'plaster', WHITE1, [dict(x0=L*.42, x1=L*.42+.9, z0=att+.5, z1=att+1.3, frame='4a4541', glass='1f2529', nx=1, nz=1)], depth=.25)
        p.box(-.1, L+.1, -.5, .02, att, att+.16, 'plaster', 'e2dbcd', skip='n')
        p.box(-.1, L+.1, -.3, .25, top-.12, top+.1, 'plaster', 'c9bfae')
        stains(p, L, top-.12, 14, 3, 'b6ac9b', most=1.1)
        if p.lod == 0:
            for z in (top+.55, top+1.35):                                     # thin steel frame with the roof lettering
                p.tube([(0, -.35, z), (L, -.35, z)], .035, 'metal', '5e6163', 5)
            for k in range(11):
                x = L*k/10
                p.tube([(x, -.35, top+.05), (x, -.35, top+1.35)], .03, 'metal', '5e6163', 5)
                p.tube([(x, -.35, top+1.3), (x, .9, top+.1)], .025, 'metal', '5e6163', 4)
        p.sign('MANIPAL INSTITUTE OF TECHNOLOGY', L/2, -.42, top+.95, 10.6, .7, 'letters', '5a5652')
    for a, b, i in ((TB, TC, 0), (TE, TA, 1), (TC, TE, 2)):
        with p.along(a, b) as L:
            z0 = zg if i < 2 else TOP1-.3
            ops = [dict(x0=x-.7, x1=x+.7, z0=zc+k*st+.95, z1=zc+k*st+2.35, frame='54473f', glass='2f3a40', nx=2, nz=1) for k in range(3) for x in (3., 7.2, 11.4) if zc+k*st > z0]
            if i < 2:                                                        # pairs of windows on every storey, the lowest beside the porch only
                ops = [dict(x0=x-.52, x1=x+.52, z0=1.85+k*FH1, z1=3.5+k*FH1, frame='4b3c33', glass='1f272c', nx=1, nz=2) for k in range(5) for x in (1.75, 3.15, 6.75, 8.15, 11.6, 13.1) if k or (i == 0 and x < 9)]
                ops = [o for o in ops if o['x1'] < 10 or o['z0'] > TOP1+.4] if i == 0 else [o for o in ops if o['x0'] > 4 or o['z0'] > TOP1+.4]
            pierced(p, L, z0, top, 'plaster', CREAM1, ops, .22)
            if i < 2:
                for x in ((0, .5), (L-.5, L)):
                    p.box(x[0], x[1], -.3, 0, zc-.6, att+.1, 'plaster', BROWN1, skip='nb')
                for x in (4.6, 5.15, 9.65, 10.2):                             # twin blades that thin out towards the top
                    zb, zt = F1+.02, 8.1
                    a0 = [(x-.11, -.45, zb), (x+.11, -.45, zb), (x+.05, -.12, zt), (x-.05, -.12, zt)]
                    p.face(a0, 'plaster', BROWN1)
                    p.face([(x+.11, -.45, zb), (x+.11, 0, zb), (x+.05, 0, zt), (x+.05, -.12, zt)], 'plaster', BROWN1)
                    p.face([(x-.11, 0, zb), (x-.11, -.45, zb), (x-.05, -.12, zt), (x-.05, 0, zt)], 'plaster', BROWN1)
                p.box(0, L if i else 10.2, -.07, 0, zg, F1, 'plaster', '7d5445', skip='nb')
            p.box(0, L, -.25, .2, top-.12, top+.1, 'plaster', 'c9bfae')
            stains(p, L, top-.12, 10, i+5, 'b6ac9b', most=1.6)
            if i < 2 and p.lod == 0:
                ac(p, 5.75, zc+.4); ac(p, 9.15, zc+st+.4)
    p.roof_pitched(Polygon([TA, TB, TC, TE]).buffer(-.6), top+.1, 13, .2, 'sheet_metal', 'f1f0eb')


def portico1(p):
    """Podium terrace, sign wall, brown columns and the great flared canopy with its slots."""
    TDEP = 10.8
    with p.along(TA, TB) as L:
        zz = lambda x, y: gz(p, *shift(TA, TB, x, y))
        zf = min(zz(L*k/4, TDEP+1) for k in range(5))
        if p.lod < 2:
            T = Polygon([(-.4, 0), (-.4, -TDEP), (L+.4, -TDEP), (L+.4, 0)])
            p.flat(T, F1, 'granite', 'cbb7a2')
            for a, b in (((-.4, 0), (-.4, -TDEP)), ((L+.4, -TDEP), (L+.4, 0))):
                p.wall(a, b, zf-.6, F1, 'stone_wall', 'a98672')
            # sign wall, leaning back a little, with splayed ends
            y0, y1 = -TDEP-.9, -TDEP-.12
            top = F1+.3
            f = [(-.6, y0, zf-.4), (L+.6, y0, zf-.4), (L-.4, y1, top), (.4, y1, top)]
            p.face(f, 'plaster', 'f3eee2')
            p.face([(.4, y1, top), (L-.4, y1, top), (L-.4, y1+.3, top), (.4, y1+.3, top)], 'plaster', 'f3eee2')
            p.wall((L-.4, y1+.3), (.4, y1+.3), F1-.1, top, 'plaster', 'efe9dc')
            for s, x, xb in ((0, .4, -.6), (1, L-.4, L+.6)):
                q = [(xb, y0, zf-.4), (x, y1, top), (x, y1+.3, top), (xb-.0, y1+.3, zf-.4)]
                p.face(q if s else q[::-1], 'plaster', 'efe9dc')
            # grass strip behind a painted kerb
            p.box(-1.6, L+1.6, y0-1.35, y0, zf-.5, zf+.14, 'grass', 'e4f0cc', skip='nsewb')
            n = 24
            for k in range(n):
                x = -1.7+(L+3.4)*k/n
                p.box(x, x+(L+3.4)/n, y0-1.5, y0-1.32, zf-.5, zf+.2, 'paint', '23262a' if k % 2 else 'eeece4', skip='nb')
            for x in (-1.7, L+1.55):
                p.box(x, x+.15, y0-1.5, y0, zf-.5, zf+.2, 'paint', 'eeece4', skip='nb')
        p.walk([(-.4, -TDEP), (L+.4, -TDEP), (L+.4, .3), (-.4, .3)], F1)
        p.block([(-.4, -TDEP), (L+.4, -TDEP), (L+.4, -.02), (-.4, -.02)], zf-.6, F1-.05)
        p.block([(-.6, -TDEP-.9), (L+.6, -TDEP-.9), (L+.6, -TDEP), (-.6, -TDEP)], zf-.6, F1+.3)
        p.sign('MANIPAL INSTITUTE OF TECHNOLOGY', L*.52, -TDEP-.44, F1-.45, 12.4, .85, 'letters', '2b2b2e')
        p.sign('MANIPAL', L*.52-4.6, -TDEP-.68, F1-1.12, 3., .42, 'letters', '2b2b2e')
        # railing along the terrace, open where the side steps arrive
        y = -TDEP+.1
        p.rail([(-.3, -5.6, F1), (-.3, y, F1), (L+.3, y, F1), (L+.3, -5.6, F1)], 1.05, 'c6cacb', 2., 3)
        p.rail([(-.3, -.4, F1), (-.3, -1.6, F1)], 1.05, 'c6cacb', 1.2, 3)
        p.rail([(L+.3, -.4, F1), (L+.3, -1.6, F1)], 1.05, 'c6cacb', 1.2, 3)
        for x, s in ((-.4, -1), (L+.4, 1)):
            g = zz(x+s*3, 3.6)
            m = max(2, ceil((F1-g)/.15))
            with p.at(x+s*m*.3, -3.6, g, -90 if s < 0 else 90):
                flight(p, -2., 2., 0, 0, m, (F1-g)/m, .3, 'granite', 'cbb7a2')
        # columns
        cols = [3.35, 7.7, 12.05, 16.4]
        for yy, r, ztop in ((-7.6, .36, 6.2), (-1.7, .3, 5.6)):
            for x in cols:
                p.box(x-r, x+r, yy-r, yy+r, F1, ztop, 'plaster', 'a0745c', skip='tb')
                p.block([(x-r, yy-r), (x+r, yy-r), (x+r, yy+r), (x-r, yy+r)], F1, ztop)
                if p.lod == 0:
                    p.box(x-r-.05, x+r+.05, yy-r-.05, yy+r+.05, F1, F1+.18, 'granite', '6b4a3c', skip='b')
        # canopy: a wedge that widens and thins towards the road, with open slots along three edges
        z1 = 7.35
        near, far_, d = (-.7, L+.7), (-3.2, L+3.2), 10.6
        und = lambda y: 5.75+(-y)/d*1.05                                      # soffit rises towards the front
        xe = lambda s, y: near[s]+(far_[s]-near[s])*(-y)/d
        slot = 2.3
        inner = [(xe(0, 0)+.0, 0), (xe(0, -d+slot)+slot*.8, -d+slot), (xe(1, -d+slot)-slot*.8, -d+slot), (xe(1, 0), 0)]
        inner[0], inner[3] = (xe(0, 0)+slot*.8, 0), (xe(1, 0)-slot*.8, 0)
        u = [(x, y, und(y)) for x, y in inner]
        p.face([u[0], u[3], u[2], u[1]][::-1] if not _up([u[0], u[3], u[2], u[1]][::-1]) else [u[0], u[3], u[2], u[1]], 'plaster', 'e3cdb4')
        t = [(x, y, z1) for x, y in inner]
        p.face(t if _up(t) else t[::-1], 'concrete', 'bdb4a5')
        out = [(xe(0, 0), 0), (xe(0, -d), -d), (xe(1, -d), -d), (xe(1, 0), 0)]
        for i, (a, b) in enumerate(zip(out, out[1:])):                        # edge beams
            ia, ib = inner[i], inner[i+1]
            wv = lambda q, k: (q[0], q[1], k)
            p.face([wv(a, und(a[1])+.25), wv(b, und(b[1])+.25), wv(b, z1+.05), wv(a, z1+.05)], 'plaster', 'f2ede2')
            la = dist(a, b)
            nx, ny = (b[1]-a[1])/la, -(b[0]-a[0])/la                          # outward
            a2, b2 = (a[0]-nx*.28, a[1]-ny*.28), (b[0]-nx*.28, b[1]-ny*.28)
            p.face([wv(b2, und(b2[1])+.25), wv(a2, und(a2[1])+.25), wv(a2, z1+.05), wv(b2, z1+.05)], 'plaster', 'e6dccb')
            p.face([wv(b, und(b[1])+.25), wv(a, und(a[1])+.25), wv(a2, und(a2[1])+.25), wv(b2, und(b2[1])+.25)], 'plaster', 'e6dccb')
            p.face([wv(a, z1+.05), wv(b, z1+.05), wv(b2, z1+.05), wv(a2, z1+.05)], 'plaster', 'd9d2c4')
            p.face([wv(ib, und(ib[1])), wv(ia, und(ia[1])), wv(ia, z1), wv(ib, z1)][::-1], 'plaster', 'e6dccb')
            n = max(2, round(la/(1.05 if i == 1 else 1.0)))
            for k in range(n+1 if p.lod == 0 else 0):                         # ribs between the slots
                f = k/n
                q0, q1 = lerp2(a2, b2, f), lerp2(ia, ib, f)
                tx, ty = (b[0]-a[0])/la*.13, (b[1]-a[1])/la*.13
                A, B, C, D = (q0[0]-tx, q0[1]-ty), (q0[0]+tx, q0[1]+ty), (q1[0]+tx, q1[1]+ty), (q1[0]-tx, q1[1]-ty)
                lo = [und(v[1])+(.25 if v in (A, B) else 0) for v in (A, B, C, D)]
                p.face([(*A, z1), (*B, z1), (*C, z1), (*D, z1)], 'plaster', 'd9d2c4')
                p.face([(*D, lo[3]), (*C, lo[2]), (*B, lo[1]), (*A, lo[0])], 'plaster', 'e3cdb4')
                p.face([(*B, lo[1]), (*C, lo[2]), (*C, z1), (*B, z1)], 'plaster', 'e6dccb')
                p.face([(*D, lo[3]), (*A, lo[0]), (*A, z1), (*D, z1)], 'plaster', 'e6dccb')
            if p.lod:
                p.face([wv(a, z1), wv(b, z1), wv(ib, z1), wv(ia, z1)], 'concrete', 'cfc6b7')
                p.face([wv(ia, und(ia[1])), wv(ib, und(ib[1])), wv(b, und(b[1])+.25), wv(a, und(a[1])+.25)], 'plaster', 'd9cbb8')
        for x in cols[::1]:
            p.light(x, -4.6, 5.9, 'wall', 'fff0d8', 1.2)
        if p.lod == 0:
            for x in (4.6, 9.9, 15.1):
                for yy in (-3., -6.):
                    p.box(x-.55, x+.55, yy-.55, yy+.55, und(yy)-.05, und(yy)+.02, 'glow', 'fff6e4', skip='t')


PW1 = [shift(TB, TC, 10.2), shift(O1[1], O1[2], 4.4)]                          # corner bay between the tower and the north-west wing


def corner1(p):
    """West corner bay, from the July 2026 night photo: ground-level porch under a brown band, four windows, a sheet hood, then fins in pairs to the roof."""
    a, b = PW1
    zf = PORCH1+.02
    zp, z1, z2 = zf+2.35, 1.6, 4.35                                          # soffit, top of the band, top of the hood
    tri = Polygon([a, b, O1[1], TC])
    with p.along(a, b) as L:
        n, m = 4, L/3
        w = L/n
        if p.lod == 2:
            p.face([(0, 0, zp), (L, 0, zp), (L, 0, TOP1+.5), (0, 0, TOP1+.5)], 'windows', 'cdbfb2', uv=[(0, 0), (4, 0), (4, 3), (0, 3)])
        else:
            ops = [dict(x0=(k+.5)*w-.56, x1=(k+.5)*w+.56, z0=2.1, z1=3.7, frame='4b3c33', glass='20282d', nx=2, nz=1) for k in range(n)]
            ops += [dict(x0=k*m+.36, x1=k*m+1.18, z0=z+.8, z1=z+2.75, frame='4b3c33', glass='1f272c', nx=1, nz=2) for k in range(3) for z in Z1[1:]]
            pierced(p, L, zp, TOP1+.5, 'plaster', CREAM1, ops, .3)
            p.box(-.1, L+.1, -.38, .05, zp-.05, z1, 'plaster', BROWN1, skip='')
            for k in range(n+1):
                x = min(max(k*w, .17), L-.17)
                p.box(x-.17, x+.17, -.26, 0, z1, 3.95, 'plaster', BROWN1, skip='ntb')
            for k in range(3):                                               # brown fins stand in pairs, one pair to each column of windows
                for x in (k*m+.21, k*m+1.33):
                    p.box(x-.14, x+.14, -.44, 0, z2-.1, TOP1+.1, 'plaster', BROWN1, skip='nb')
                p.box(k*m+1.47, (k+1)*m+.07, -.05, 0, Z1[1]+2.78, Z1[1]+2.84, 'plaster', '8f6552', skip='n')
            p.box(0, L, -.48, .1, TOP1+.1, TOP1+.34, 'plaster', BROWN1, skip='n')
            p.face([(-.05, -.8, z2-.12), (L+.05, -.8, z2-.12), (L+.05, 0, z2+.1), (-.05, 0, z2+.1)], 'sheet_metal', 'c8b59d')
            p.face([(-.05, 0, z2+.06), (L+.05, 0, z2+.06), (L+.05, -.8, z2-.16), (-.05, -.8, z2-.16)], 'sheet_metal', '9c8d7b')
            for y, q in ((-.8, 1), (-.79, -1)):
                p.face([(-.05, y, z2-.55), (L+.05, y, z2-.55), (L+.05, y, z2-.1), (-.05, y, z2-.1)][::q], 'sheet_metal', 'd9c8b0')
        for x0, x1 in ((0, .55), (L-.85, L)):
            if p.lod < 2:
                p.box(x0, x1, -.12, .42, PORCH1-1., zp, 'plaster', BROWN1, skip='tb')
            p.block([(x0, -.12), (x1, -.12), (x1, .42), (x0, .42)], PORCH1-1., zp)
    p.flat(tri, TOP1+.5, 'concrete', 'dcd8cd')
    if p.lod < 2:
        p.flat(tri.buffer(.3, join_style='mitre'), zf, 'floor_tile', 'c9b8a4')
        p.flat(tri, zp, 'plaster', 'ece8df', up=False)
    p.walk(tri, zf)
    p.block(tri, zp, TOP1)
    if p.lod:
        return
    with p.along(TB, TC):                                                    # tower side of the porch: a window over a bench, closed glass doors
        glassdoor(p, 13.2, 0, zf, 1.9, 2.15)
        p.box(10.95, 12.05, -.05, 0, zf+.95, zf+2.1, 'paint', 'ddd5c6', skip='n')
        p.face([(11., -.06, zf+1.), (12., -.06, zf+1.), (12., -.06, zf+2.05), (11., -.06, zf+2.05)], 'glass', '59656a', 30)
        bench(p, 'ab1-porch-bench', 11.45, -.36, zf, 1.3, 0, 'b98d4a', 2, mat='wood')
        p.light(12.3, -1., zp-.1, 'tube', 'eef4ff', 1.)
    with p.along(TC, O1[1]) as L:                                            # glazed enquiry booth in the inner corner
        p.box(.1, L-.05, -.5, 0, zf, zf+1., 'brick', 'a98a7c', skip='nb')
        p.box(.05, L, -.56, 0, zf+1., zf+1.05, 'granite', 'cbb7a2', skip='n')
        p.face([(.1, -.05, zf+1.08), (L-.1, -.05, zf+1.08), (L-.1, -.05, zp-.05), (.1, -.05, zp-.05)], 'glass', 'a8b4b2', 30)
        for k in range(4):
            x = .1+(L-.2)*k/3
            p.box(x-.025, x+.025, -.09, 0, zf+1.05, zp-.02, 'metal', 'd7d3c8', skip='nb')
        p.block([(.05, -.56), (L, -.56), (L, 0), (.05, 0)], zf, zf+1.05)
    with p.along(O1[1], O1[2]):
        p.box(.5, 4., -.34, 0, zf, zf+1., 'brick', 'a98a7c', skip='nb')
        p.box(.45, 4.05, -.4, 0, zf+1., zf+1.05, 'granite', 'cbb7a2', skip='n')
        p.box(1.95, 3.05, -.05, 0, zf+1.1, zf+2.15, 'paint', 'ddd5c6', skip='n')
        p.face([(2., -.06, zf+1.15), (3., -.06, zf+1.15), (3., -.06, zf+2.1), (2., -.06, zf+2.1)], 'glass', '4b565b', 30)
        p.block([(.45, -.4), (4.05, -.4), (4.05, 0), (.45, 0)], zf, zf+1.05)
        pot(p, 3.4, -.75, zf, 1.5)
        p.light(2.2, -1., zp-.1, 'tube', 'eef4ff', 1.)
        for x in (5.5, 7., 8.7):                                             # air conditioners standing on the ledge
            ac(p, x, F1-.04, -.12)
        for k, t in enumerate(('2f6fb0', 'd8dadb', '3a3d42', 'b03a34', '3f7a4c')):
            x = 5.9+k*.95
            g = gz(p, *shift(O1[1], O1[2], x, .85))
            bicycle(p, x, -.85, g, 34+k*4, t)
            p.spot(f'ab1-cycle-{k+1}', 'cycle', x, -1.95, gz(p, *shift(O1[1], O1[2], x, 1.95)))
    with p.along(TB, TC):                                                    # round planter seat for the mast tree, slatted benches, pots
        x, y = 4.9, -2.6
        g = gz(p, *shift(TB, TC, x, 2.6))
        p.cyl(x, y, g-.5, g+.38, 1.15, 'plaster', 'e4ddcf', 20, caps=False)
        p.lathe([(1.2, g+.38), (1.2, g+.46), (.85, g+.46), (.85, g+.34), (0, g+.34)], 'plaster', 'b9705a', 20, x, y)
        p.cyl(x, y, g+.3, g+.36, .84, 'grass', 'ffffff', 20)
        p.block(Point(x, y).buffer(1.15, 3), g-.4, g+.46)
        for k, t in enumerate((200, 270, 340)):
            p.spot(f'ab1-planter-{k+1}', 'seat', x+1.02*cos(radians(t)), y+1.02*sin(radians(t)), g+.46, deg=t)
        for k, bx in enumerate((2., 7.7)):
            h = gz(p, *shift(TB, TC, bx, .6))
            bench(p, f'ab1-west-bench{k+1}', bx, -.6, h, 2.1, 0, 'e8e6df', 3)
            for j in range(4):                                               # slatted back
                p.box(bx-1.05, bx+1.05, -.38, -.35, h+.56+j*.15, h+.65+j*.15, 'paint', 'eceae2', skip='')
        for px in (3.4, 9.5):
            pot(p, px, -.8, gz(p, *shift(TB, TC, px, .8)), 1.2)


def lerp2(a, b, t):
    return (a[0]+(b[0]-a[0])*t, a[1]+(b[1]-a[1])*t)


def roof4(p, a, b, c, d, z, rise, tint='f3f2ee', ends=(True, True), over=.3):
    """White double-pitched sheet roof over a four-sided wing: eaves b-c and d-a, ridge between the middles of a-b and c-d."""
    m, n = lerp2(a, b, .5), lerp2(c, d, .5)
    k = -over*rise/(dist(a, b)/2)
    ex = lambda q, r: shift(r, q, dist(r, q)+over)
    A, B, C, D = ex(a, m), ex(b, m), ex(c, n), ex(d, n)
    for q in ([(*B, z+k), (*C, z+k), (*n, z+rise), (*m, z+rise)], [(*D, z+k), (*A, z+k), (*m, z+rise), (*n, z+rise)]):
        p.face(q, 'sheet_metal', tint)
        if p.lod == 0:
            r = [(x, y, h-.07) for x, y, h in q][::-1]
            p.face(r, 'sheet_metal', 'd6d5d0')
    for (u, v, w), on in zip(((a, b, m), (c, d, n)), ends):
        if on:
            p.face([(*u, z), (*v, z), (*w, z+rise)], 'plaster', WHITE1)
    if p.lod == 0:
        with p.along(m, n, z+rise) as L:
            p.box(0, L, -.2, .2, -.05, .05, 'sheet_metal', tint, skip='b')


def roofs1(p):
    z = TOP1+.12
    O = O1
    w = lambda i, j, s, d: shift(R1[i], R1[j], s, -d)
    L01, L12, L45, L50 = dist(R1[1], R1[2]), dist(R1[2], R1[3]), dist(R1[4], R1[5]), dist(R1[5], R1[0])
    for q, e in ((( w(1, 2, 3., 12.6), w(1, 2, 3., 3.2), w(1, 2, L01+8, 3.2), w(1, 2, L01+8, 12.6)), (1, 1)),
                 ((w(5, 0, -8., 12.4), w(5, 0, -8., 3.2), w(5, 0, L50-2, 3.2), w(5, 0, L50-2, 12.4)), (1, 1)),
                 ((w(2, 3, -2., 11.7), w(2, 3, -2., 3.2), w(2, 3, L12-1, 3.2), w(2, 3, L12-1, 11.7)), (1, 1)),
                 ((w(4, 5, 1., 11.), w(4, 5, 1., 3.2), w(4, 5, L45+1, 3.2), w(4, 5, L45+1, 11.)), (1, 1))):
        roof4(p, *q, z, 1.5, ends=e)
    lift = z+.12
    for a, b, c, d in ((O[7], O[8], O[9], (-92.8, 577.7)), (O[11], O[12], O[13], O[10]), (O[23], O[24], O[25], O[22]), (O[27], O[28], O[29], O[26]), (O[3], O[5], O[6], (-80.6, 586.4)), (O[30], O[31], (-10.2, 600.9), O[29])):
        roof4(p, a, b, c, d, lift, 1.5)


def solids1(p):
    if p.lod:
        return
    P = place.get('AB1')['poly']
    tower = Polygon([TA, TB, TC, TE])
    ring_ = Polygon(B1)
    halls = [LineString([shift(a, b, -.8), shift(a, b, dist(a, b)+.8)]).buffer(w/2, cap_style='flat') for (a, b), w in PASS1]
    well = Polygon([shift(R1[2], R1[3], x, -y) for x, y in ((WELL1, CD1-.1), (WELL1+3.1, CD1-.1), (WELL1+3.1, 7.45), (WELL1, 7.45))])
    body = P.union(tower).difference(ring_)
    cut = body.difference(sh.union_all([*halls, well]))
    solid(p, cut, -3.2, TOP1+.6)
    solid(p, ring_.difference(Polygon(DRUM1+R1[2:])), LAWN1-.6, F1-.05)
    for h in halls:
        solid(p, h.intersection(body), -3.2, F1-.05)
        solid(p, h.intersection(body), F1+2.8, TOP1+.6)
    solid(p, tower, TOP1, 18.)


@piece('ab1', 'AB1')
def ab1(p, lod):
    """Academic Block 1: ring round the quadrangle, front tower with the great canopy, stage, white roofs."""
    with campus(p):
        P = place.get('AB1')['poly']
        for i, (a, b) in enumerate(zip(O1, O1[1:]+O1[:1])):
            L = dist(a, b)
            if i in (0, 34, 35):                                             # covered by the tower
                continue
            if i in (1, 33, 32):
                fins1(p, a, b, i)
            elif i in (4, 7, 11, 23, 27, 30):
                end1(p, a, b, i)
            else:
                g = gaps1(a, b)
                plain(p, a, b, 3, FH1, z0=F1, top=TOP1+.5, tint=WHITE1, trim='e2dccf', bay=3.3, w=1.7, h=1.45, frame='7b6a5c', glass='37434a', holes=g, seed=i,
                      units=0 if L < 8 else 2, pipes=2 if L > 9 else 1)
        p.flat(P, TOP1+.02, 'concrete', 'dcd8cd')
        court1(p)
        hall1(p)
        tower1(p)
        corner1(p)
        for a, b in ((TC, O1[1]), (O1[34], TE)):                             # short joints between the tower and the wings
            p.wall(a, b, -2.6, TOP1+.5, 'plaster', CREAM1)
        if lod < 2:
            portico1(p)
            seat1(p)
        else:
            with p.along(TA, TB) as L:
                p.prism(Polygon([(-.7, 0), (-3.2, -10.6), (L+3.2, -10.6), (L+.7, 0)]), 6.3, 7.35, 'plaster', 'efe9dd', bottom=True)
                p.box(-.4, L+.4, -10.9, 0, -1.6, F1+.3, 'plaster', 'efe9dc', skip='nb')
        stage1(p)
        roofs1(p)
        solids1(p)


# ==== AB2 =========================================================================================
F2, FH2 = .6, 3.2                                  # ground floor above base, storey height; floor 2 meets AB1's first floor
Z2 = [F2+FH2*k for k in range(4)]
TOP2 = F2+FH2*4
BUFF, TAN, WHITE2 = 'ecdfc3', 'b8946c', 'f3f2ee'
# x0, y0, x1, y1, roof (teeth: how many folds, vault, flat, hip), storeys. Read from the April 2025 satellite, shifted 6 m for its lean.
BARS2 = {
    'w1': (21., 567.6, 35.5, 594., 'vault', 4), 'w2': (17.4, 536.4, 32., 557.2, 'vault', 4), 'wl': (18.4, 557.2, 37., 567.6, 'flat', 3),
    't': (31.6, 594., 44.3, 606.4, 'hip', 4), 'n': (40., 607.2, 79.7, 619., 8, 4), 'ne': (83., 594.8, 108.6, 607.8, 7, 4),
    'm1': (35.5, 586., 61., 592., 7, 4), 'm2': (66.5, 583., 83.5, 593.5, 5, 4), 'm3': (90.4, 573.6, 117., 586.4, 7, 4),
    'm4': (37., 558.4, 61., 574., 7, 4), 'sw': (32., 547.2, 40.4, 558.4, 'flat', 4), 's1': (32., 536., 56.8, 547.2, 7, 4),
    'sm': (52.6, 547.2, 60.6, 558.4, 'flat', 4), 's2': (60.6, 541.4, 84.4, 556., 7, 4), 's3': (90.4, 541., 116.2, 555., 7, 4),
}
OPEN2 = {'c': (61., 556., 66.5, 592.), 'e': (84.4, 555., 90.4, 587.), 'nl': (44.3, 592., 47.9, 607.2)}      # corridors on columns
BR2 = [(-.35, 562.4), (18.4, 562.4)]               # overhead link to AB1


def bar2(k):
    x0, y0, x1, y1 = BARS2[k][:4]
    return rect2(x0, y0, x1, y1)


def seen2(poly, others):
    """Wall runs of a bar that no neighbour covers."""
    out = []
    for a, b in edges(poly):
        g = LineString([a, b]).difference(others.buffer(.06, join_style='mitre'))
        for s in sh.get_parts(g):
            if s.length > .4:
                q = [s.coords[0], s.coords[-1]]
                out.append(q if dist(a, q[0]) < dist(a, q[1]) else q[::-1])
    return out


def folds2(p, x0, y0, x1, y1, z, n, rise=1.35, edge=1.5, tint=WHITE2):
    """White folded sheet roof: n ridges running north to south between two flat gutters."""
    p.box(x0-.35, x1+.35, y0-.35, y0+edge, z-.02, z+.16, 'sheet_metal', 'e9e8e2', skip='nsewb' if p.lod == 2 else '')
    p.box(x0-.35, x1+.35, y1-edge, y1+.35, z-.02, z+.16, 'sheet_metal', 'e9e8e2', skip='nsewb' if p.lod == 2 else '')
    w = (x1-x0)/n
    a, b = y0+edge, y1-edge
    for k in range(n):
        u, m, v = x0+k*w, x0+(k+.62)*w, x0+(k+1)*w
        p.face([(u, a, z+.1), (m, a, z+rise), (m, b, z+rise), (u, b, z+.1)], 'sheet_metal', tint)
        p.face([(m, a, z+rise), (v, a, z+.1), (v, b, z+.1), (m, b, z+rise)], 'sheet_metal', 'e6e8e7')
        if p.lod < 2:
            p.face([(u, a, z+.1), (v, a, z+.1), (m, a, z+rise)], 'plaster', 'ece8dd')
            p.face([(v, b, z+.1), (u, b, z+.1), (m, b, z+rise)], 'plaster', 'ece8dd')
        if p.lod == 0:
            p.box(m-.07, m+.07, a-.05, b+.05, z+rise-.03, z+rise+.05, 'sheet_metal', tint, skip='b')


def vault2(p, x0, y0, x1, y1, z, rise=.75):
    """Shallow grey vault with rain spouts along both eaves."""
    n = (8, 4, 2)[p.lod]
    pr = [(x0+(x1-x0)*k/n, z+.25+rise*(1-(2*k/n-1)**2)) for k in range(n+1)]
    for (u, a), (v, b) in zip(pr, pr[1:]):
        p.face([(u, y0+.3, a), (v, y0+.3, b), (v, y1-.3, b), (u, y1-.3, a)], 'concrete', 'd6d3c6')
    for y, s in ((y0+.3, 1), (y1-.3, -1)):
        q = [(x0, y, z), (x1, y, z)]+[(u, y, a) for u, a in pr[::-1]]
        p.face(q if s > 0 else q[::-1], 'plaster', 'e3dbc7')
    if p.lod < 2:
        for x in (x0, x1):
            p.box(x-.3, x+.3, y0, y1, z-.02, z+.34, 'plaster', 'cdb48f')
    if p.lod == 0:
        for k in range(8):
            y = y0+(k+.5)*(y1-y0)/8
            p.box(x0-.75, x0-.3, y-.09, y+.09, z+.02, z+.14, 'concrete', 'c2a176')
            p.box(x1+.3, x1+.75, y-.09, y+.09, z+.02, z+.14, 'concrete', 'c2a176')


def way2(p, q, zs, h):
    """Corridor on columns between two bars: parapets on both long sides, open below."""
    x0, y0, x1, y1 = q
    top = zs[-1]+h
    if p.lod == 2:
        p.box(x0, x1, y0, y1, zs[0]-.3, top+.3, 'windows', BUFF, skip='')
        return
    n = max(1, round((y1-y0)/3.6))
    for z in zs:
        p.box(x0, x1, y0, y1, z-.3, z, 'plaster', 'e2dbca', skip='ns')
    p.box(x0-.3, x1+.3, y0, y1, top-.3, top, 'concrete', 'b3a48f', skip='')
    for x, s in ((x0, -1), (x1, 1)):
        for z in zs:
            p.box(x-.08, x+.08, y0, y1, z, z+.95, 'plaster', BUFF, skip='bns')
            p.box(x-.14, x+.14, y0, y1, z+.95, z+1.02, 'plaster', 'd9ccb0', skip='ns')
        for k in range(n+1):
            y = min(max(y0+(y1-y0)*k/n, y0+.2), y1-.2)
            p.box(x-.2, x+.2, y-.2, y+.2, -.6, top-.3, 'plaster', BUFF, skip='tb')
            p.block([(x-.2, y-.2), (x+.2, y-.2), (x+.2, y+.2), (x-.2, y+.2)], -.6, zs[0])
    if p.lod == 0:
        for k in range(0, n, 2):
            tubelight(p, (x0+x1)/2, y0+(y1-y0)*(k+.5)/n, zs[0]-.3)
        for z in zs:
            for k in range(1, n, 3):
                tubelight(p, (x0+x1)/2, y0+(y1-y0)*(k+.5)/n, z+h-.3)


def bed2(p, x0, y0, x1, y1, bush=()):
    """Kerbed lawn in a court."""
    if p.lod < 2:
        p.box(x0, x1, y0, y1, -.3, .12, 'concrete', 'c9bfae', skip='b')
        p.box(x0+.15, x1-.15, y0+.15, y1-.15, 0, .14, 'grass', 'e4efd0', skip='nsewb')
    p.walk([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], .13)
    for x, y in bush if p.lod < 2 else ():
        pot_bush(p, x, y, .13, 1.3, '5f8a3a')


@piece('ab2', 'AB2')
def ab2(p, lod):
    """Academic Block 2: folded white roofs over linked buff bars round small courts, red tiled stair tower, bridge to AB1."""
    with campus(p):
        polys = {k: bar2(k) for k in BARS2}
        for i, (k, (x0, y0, x1, y1, roof, n)) in enumerate(BARS2.items()):
            others = sh.union_all([q for j, q in polys.items() if j != k and BARS2[j][5] >= n])
            top = F2+FH2*n
            for j, (a, b) in enumerate(seen2(polys[k], others)):
                L = dist(a, b)
                west = k in ('w1', 'w2') and a[0] == b[0] == x0
                door = k in ('n', 'ne', 's2', 's3', 'm4') and L > 14 and a[1] == b[1]
                hole = [dict(x0=L/2-.8, x1=L/2+.8, z0=F2-.05, z1=F2+2.3, fill='door', frame='6d4a30', glass='4a3626', nx=2, nz=1)] if door else []
                if k == 'wl' and a[0] == b[0] == x0:
                    hole = [dict(x0=L/2-1.4, x1=L/2+1.4, z0=F2, z1=F2+2.6, fill='door', frame='8d8f8c', glass='3a474d', nx=4, nz=1)]
                plain(p, a, b, n, FH2, z0=F2, top=top+.05, tint=BUFF, trim=TAN if west else 'd8c6a2', bay=3.25, w=1.5 if not west else 2.1, h=1.5, frame='6b574a', glass='39454b',
                      fins=.5 if west else 0, jamb=True, shade=.4, holes=hole, seed=i*9+j, units=round(L/7), pipes=2 if L > 8 else 1, coping=True,
                      lite=not (west or a[1] < 542 or a[1] == b[1] > 618 or a[0] == b[0] > 108))
                if hole and lod < 2 and k != 'wl':                            # steps and a small hood at each bar's door
                    with p.along(a, b):
                        g = min(gz(p, *shift(a, b, L/2, d)) for d in (1., 2.4))
                        m = max(1, ceil((F2-g)/.16))
                        p.box(L/2-1.3, L/2+1.3, -1.1, 0, g-.5, F2, 'granite', 'c5bba8', skip='nb')
                        p.walk([(L/2-1.3, -1.1), (L/2+1.3, -1.1), (L/2+1.3, 0), (L/2-1.3, 0)], F2)
                        with p.at(L/2, -1.1-m*.3, g):
                            p.stairs(-1.3, 1.3, 0, 0, m, (F2-g)/m, .3, 'granite', 'c5bba8')
                        p.box(L/2-1.5, L/2+1.5, -1.3, 0, F2+2.6, F2+2.75, 'plaster', 'd8c6a2', skip='n')
                        p.light(L/2, -.7, F2+2.5, 'wall', 'fff0d8', .8)
            z = top+.05
            if isinstance(roof, int):
                p.flat(polys[k], z, 'concrete', 'c9c3b4')
                folds2(p, x0, y0, x1, y1, z, roof)
            elif roof == 'vault':
                vault2(p, x0, y0, x1, y1, z)
            elif roof == 'hip':
                p.wall((x0, y0), (x1, y0), top, top+1.9, 'plaster', BUFF); p.wall((x1, y0), (x1, y1), top, top+1.9, 'plaster', BUFF)
                p.wall((x1, y1), (x0, y1), top, top+1.9, 'plaster', BUFF); p.wall((x0, y1), (x0, y0), top, top+1.9, 'plaster', BUFF)
                if lod == 0:
                    for a, b in edges(polys[k]):
                        with p.along(a, b) as L:
                            for r in range(6):
                                p.quad((1.2+r*1.75, -.03, top+.6), (2.3+r*1.75, -.03, top+.6), (2.3+r*1.75, -.03, top+1.5), (1.2+r*1.75, -.03, top+1.5), 'glass', '39454b')
                p.roof_pitched(polys[k], top+1.9, 26, .8, 'clay_tile', 'f0c9b8')
                p.box((x0+x1)/2-.8, (x0+x1)/2+.8, (y0+y1)/2-.8, (y0+y1)/2+.8, top+4.4, top+5.4, 'plaster', 'efeadd')
            else:
                flatroof(p, polys[k], z, 'b5a893', .8, BUFF, 'concrete')
            solid(p, polys[k], -3., top+1.)
        for q in OPEN2.values():
            way2(p, q, Z2[1:], FH2)
        # roof clutter
        if lod < 2:
            z = F2+FH2*3+.05
            p.box(27., 33., 559., 565., z, z+2.9, 'plaster', BUFF)
            p.box(26.7, 33.3, 558.7, 565.3, z+2.9, z+3.05, 'concrete', 'b3a48f')
            for x in (21.4, 23.6):
                tank(p, x, 562., z, .85, 1.7)
            for x, y in ((34., 552.), (36., 552.), (55., 553.), (57., 553.)):
                tank(p, x, y, TOP2+.05)
            for x, y in ((37.5, 555.), (55., 556.), (63.5, 575.), (87., 570.)):
                p.box(x-1.2, x+1.2, y-.9, y+.9, TOP2+.05, TOP2+.95, 'metal', 'b9bdbb', skip='b')
        # overhead link to AB1's first floor
        (xa, y), (xb, _) = BR2
        z0, z1 = Z2[2]-.35, Z2[2]+2.9
        if lod < 2:
            for a, b in (((xa, y-1.7), (xb, y-1.7)), ((xb, y+1.7), (xa, y+1.7))):
                L = dist(a, b)
                m = int(L/2.3)
                p.wall(a, b, z0, z1, 'plaster', BUFF, [dict(x0=(k+.5)*L/m-.8, x1=(k+.5)*L/m+.8, z0=Z2[2]+1., z1=Z2[2]+2.2, frame='6b574a', glass='39454b', nx=2, nz=1) for k in range(m)], depth=.15)
            p.face([(xa, y+1.7, z0), (xb, y+1.7, z0), (xb, y-1.7, z0), (xa, y-1.7, z0)], 'plaster', 'd9ccb0')
            p.box(xa, xb, y-2.05, y+2.05, z1, z1+.18, 'concrete', 'c0b298', skip='')
            for x in (9.2, 15.):
                for s in (-1, 1):
                    g = gz(p, x, y+s*1.4)
                    p.box(x-.25, x+.25, y+s*1.4-.25, y+s*1.4+.25, g-.8, z0, 'plaster', 'd9ccb0', skip='tb')
                    p.block([(x-.25, y+s*1.4-.25), (x+.25, y+s*1.4-.25), (x+.25, y+s*1.4+.25), (x-.25, y+s*1.4+.25)], g-.8, z0)
            solar(p, 7., y-1.7, z1+.18, 7.5, 3.2)
        else:
            p.box(xa, xb, y-1.7, y+1.7, z0, z1, 'windows', BUFF, skip='')
        p.block([(xa, y-1.7), (xb, y-1.7), (xb, y+1.7), (xa, y+1.7)], z0, z1)
        # west entrance under the bridge
        if lod < 2:
            x = 18.4
            p.box(x-2.4, x, y-2.4, y+2.4, -1.5, F2, 'granite', 'c5bba8', skip='eb')
            p.walk([(x-2.4, y-2.4), (x, y-2.4), (x, y+2.4), (x-2.4, y+2.4)], F2)
            g = gz(p, x-3., y)
            if g < F2-.1:
                m = max(1, ceil((F2-g)/.15))
                with p.at(x-2.4-m*.3, y, g, -90):
                    p.stairs(-2.4, 2.4, 0, 0, m, (F2-g)/m, .3, 'granite', 'c5bba8')
            p.box(x-2.8, x, y-2.8, y+2.8, F2+3., F2+3.25, 'plaster', 'd8c6a2', skip='e')
            for s in (-1, 1):
                p.box(x-2.6, x-2.3, y+s*2.45-.15, y+s*2.45+.15, F2, F2+3., 'plaster', BUFF, skip='tb')
                p.block([(x-2.6, y+s*2.45-.15), (x-2.3, y+s*2.45-.15), (x-2.3, y+s*2.45+.15), (x-2.6, y+s*2.45+.15)], F2, F2+3.)
            p.light(x-1.4, y, F2+2.9, 'wall', 'fff0d8', 1.)
            with p.at(x, y, 0, -90):
                p.sign('ACADEMIC BLOCK 2', 0, -2.86, F2+3.14, 3.4, .3, 'letters', '5a4034')
        # south alley between the last two bars
        with p.at(87.4, 541.):
            p.sign('ACADEMIC BLOCK 2', 0, -.12, 3.9, 4.4, .5, 'board', 'ffffff', '3a4a56')
            if lod < 2:
                p.box(-3, 3, -.1, .1, 3.55, 4.25, 'plaster', BUFF, skip='')
        # courts, low covered walk and the red lean-tos on the east
        for q in ((39., 576., 59., 584., ((42, 580), (56, 580))), (68.5, 558.5, 81.5, 569.5, ((71, 561), (79, 567))), (92., 557., 103.5, 571., ((94, 560), (101, 568))),
                  (49.5, 594., 66., 605.4, ((52, 597), (63, 603))), (42., 549., 51., 556.8, ())):
            bed2(p, *q)
        if lod < 2:
            for a, b, w in (((66.7, 574.4), (84.2, 574.4), 3.4),):
                with p.along(a, b) as L:
                    p.face([(0, -w/2, 2.9), (L, -w/2, 2.9), (L, w/2, 3.3), (0, w/2, 3.3)], 'sheet_metal', 'e3e4df')
                    p.face([(0, w/2, 3.26), (L, w/2, 3.26), (L, -w/2, 2.86), (0, -w/2, 2.86)], 'sheet_metal', 'c2c4c0')
                    for k in range(6):
                        x = .2+k*(L-.4)/5
                        for s in (-1, 1):
                            p.cyl(x, s*(w/2-.15), -.3, 3.05+s*.18, .045, 'metal', '7d8a90', 8, caps=False)
                            p.block(Point(x, s*(w/2-.15)).buffer(.06, 2), -.3, 3.)
        for x0, y0, x1, y1, h in ((105.6, 561.4, 117.4, 570.4, 3.2), (111., 555.4, 117.6, 561.2, 2.9)):
            for a, b in edges(rect2(x0, y0, x1, y1)):
                plain(p, a, b, 1, h, top=h, tint='e6cdb2', bay=3.2, w=1.3, h=1.1, coping=False, jamb=False, shade=0, seed=int(a[0]), pipes=0, frame='6b574a')
            q = [(x0-.5, y0-.5, h+.05), (x1+.5, y0-.5, h+.05), (x1+.5, y1+.4, h+1.5), (x0-.5, y1+.4, h+1.5)]
            p.face(q, 'clay_tile', 'f2b8a4')
            if lod < 2:
                p.face([(u, v, w-.06) for u, v, w in q][::-1], 'wood', '8a6a52')
                for x, flip in ((x0, 1), (x1, 0)):
                    t = [(x, y0, h), (x, y1, h), (x, y1, h+1.4)]
                    p.face(t[::-1] if flip else t, 'plaster', 'e6cdb2')
                p.face([(x1, y1, h), (x0, y1, h), (x0, y1, h+1.4), (x1, y1, h+1.4)], 'plaster', 'e6cdb2')
            solid(p, rect2(x0, y0, x1, y1), -1.5, h+1.)


# ==== NLH =========================================================================================
def cloister(p, R, D, zs, h, bay, wall, dado='6f889b', open_=(), gaps=(), name='', mat='plaster', top=True, seed=1, grille='8b7a6b', base=-1.6, back='e3dccf'):
    """Open corridors on every floor along an open path of court walls R (court on the right), depth D behind them.

    open_: (side, bay) pairs without a parapet on the ground floor. gaps: [((a, b), width)] centre lines of passages through the
    back wall. Returns the corridor footprint.
    """
    B = offs(R, -D)
    B[0], B[-1] = shift(R[0], R[1], 0, -D), shift(R[-2], R[-1], dist(R[-2], R[-1]), -D)
    for i in range(len(R)-1):
        a, b, u, v = R[i], R[i+1], B[i], B[i+1]
        L, Lb = dist(a, b), dist(u, v)
        n = max(1, round(L/bay))
        gallery(p, a, b, zs, h, D, bay, wall, back, None, grille, pier=.42, parapet=.92, lintel=.6, open_=[(0, k) for s, k in open_ if s == i], core=False, mat=mat, seed=seed+i, top=top)
        if p.lod == 2:
            continue
        with p.along(a, b) as LL:
            p.face([(0, -.04, zs[0]+base), (LL, -.04, zs[0]+base), (LL, -.04, zs[0]), (0, -.04, zs[0])], mat, mix(wall, 'b5a893', .2))
        o, w = line_s(u, v, a), L/n
        for lv, z in enumerate(zs):
            poly = Polygon([a, b, v, u])
            p.flat(poly, z, 'floor_tile', 'cfc8ba')
            p.flat(poly, z+h-.12, 'plaster', 'e6e2da', up=False)
            p.walk([a, b, v, u], z)
            ops = []
            for (q, r), gw in gaps if lv == 0 else ():
                g = LineString([shift(q, r, -.8), shift(q, r, dist(q, r)+.8)]).intersection(LineString([u, v]))
                if not g.is_empty:
                    s = line_s(u, v, (g.x, g.y))
                    ops.append(dict(x0=s-gw/2, x1=s+gw/2, z0=z, z1=z+2.75, fill='void'))
            void = list(ops)
            for k in range(n):
                c = o+(k+.5)*w
                op = dict(x0=c-.55, x1=c+.55, z0=z, z1=z+2.15, fill='door', frame='6d4a30', glass='4a3626', nx=2, nz=1) if k % 3 == 1 else \
                    dict(x0=c-.85, x1=c+.85, z0=z+1.05, z1=z+2.35, frame='7b6a5c', glass='37434a', nx=3, nz=2)
                if op['x0'] > .1 and op['x1'] < Lb-.1 and not any(g['x0']-.3 < op['x1'] and op['x0'] < g['x1']+.3 for g in void):
                    ops.append(op)
            with p.along(u, v) as LL:
                (pierced if p.lod else p.wall)(*((p, LL) if p.lod else ((0, 0), (LL, 0))), z, z+h-.12, 'plaster', back, [q for q in ops if not p.lod or q.get('fill') != 'void'], depth=.12)
                if p.lod:
                    continue
                if lv == 0 and dado:
                    x = 0.
                    for g in sorted((g for g in ops if g['z0'] < z+.1), key=lambda g: g['x0'])+[dict(x0=LL, x1=LL)]:
                        if g['x0'] > x+.05:
                            p.box(x, g['x0'], -.012, 0, z, z+.98, 'paint', dado, skip='newb')
                        x = g['x1']
                for k in range(0, n, 2):
                    tubelight(p, o+(k+.5)*w, -D/2, z+h-.12)
                for k in range(3, n, 6):
                    c = o+k*w
                    if not any(g['x0']-1 < c < g['x1']+1 for g in void):
                        noticeboard(p, c, z+1.12, 1.3, .95, 0, ('2f6b3f', '2f4f7a', '8a2f2f')[k % 3], seed=k+lv+seed)
                if lv == 0 and n > 5:
                    bench(p, f'{name}-bench{i+1}', o+4.5*w, -.34, z, 1.9, 0, '6b4a33', 3, back=False, mat='wood')
    if p.lod < 2:
        for a, b in ((B[0], R[0]), (R[-1], B[-1])):                          # closed ends
            p.wall(a, b, zs[0]+base, zs[-1]+h, mat, wall)
            p.wall(b, a, zs[0], zs[-1]+h, 'plaster', back)
            p.block_line(a, b, .15, zs[0], zs[-1]+h)
    foot = Polygon([*R, *B[::-1]])
    solid(p, foot, zs[0]+base, zs[0]-.05)
    return foot


def through(p, a, b, w, z, h=2.75, boards=True):
    """Plain covered passage from a to b: floor, walls, ceiling, dado, lights. Collision walls are left to the caller."""
    with p.along(a, b) as L:
        if p.lod < 2:
            p.box(-.1, L+.1, -w/2, w/2, z-.02, z, 'floor_tile', 'd2ccbf', skip='nsewb')
            p.face([(-.1, w/2, z+h), (L+.1, w/2, z+h), (L+.1, -w/2, z+h), (-.1, -w/2, z+h)], 'plaster', 'ece8df')
            p.wall((L, -w/2), (0, -w/2), z, z+h, 'plaster', 'ece7dc')
            p.wall((0, w/2), (L, w/2), z, z+h, 'plaster', 'ece7dc')
        p.walk([(-.4, -w/2), (L+.4, -w/2), (L+.4, w/2), (-.4, w/2)], z)
        if p.lod == 0:
            for s in (-1, 1):
                p.box(0, L, s*w/2-(.012 if s > 0 else 0), s*w/2+(0 if s > 0 else .012), z, z+.98, 'paint', '6f889b', skip='ewb')
            for k in range(max(1, int(L/4))):
                tubelight(p, (k+.5)*L/max(1, int(L/4)), 0, z+h)
            if boards and L > 6:
                with p.at(0, w/2):
                    noticeboard(p, L/2, z+1.1, 2., 1.1, 0, '2f4f7a', seed=int(L*7))


def porch(p, x, z, w=3.2, d=2., top=2.9, tint='cbbfae', hood=OFFWHITE, sign='', g=None, posts=True):
    """Landing, steps and flat hood in front of a door at x, in a wall frame. z: floor height; g: ground height in front."""
    m = max(1, ceil((z-g)/.16)) if g is not None and z-g > .05 else 0
    if p.lod < 2:
        p.box(x-w/2, x+w/2, -d, 0, (g if g is not None else z)-.6, z, 'granite', tint, skip='nb')
        p.box(x-w/2-.2, x+w/2+.2, -d-.25, .02, z+top, z+top+.2, 'plaster', hood, skip='n')
    p.walk([(x-w/2, -d), (x+w/2, -d), (x+w/2, .3), (x-w/2, .3)], z)
    if m:
        with p.at(x, -d-m*.3, g):
            flight(p, -w/2, w/2, 0, 0, m, (z-g)/m, .3, 'granite', tint)
    if posts:
        for s in (-1, 1):
            if p.lod < 2:
                p.cyl(x+s*(w/2-.15), -d+.1, z, z+top, .11, 'plaster', hood, 12, caps=False)
            p.block(Point(x+s*(w/2-.15), -d+.1).buffer(.12, 2), z, z+top)
    p.light(x, -d/2, z+top-.05, 'wall', 'fff0d8', 1.)
    if sign:
        p.sign(sign, x, -d-.27, z+top+.45, min(w+1.4, .38*len(sign)), .42, 'letters', '5a4034')


NL = [c[:2] for c in place.get('NLH')['poly'].exterior.coords][:-1]
FN, HN = .15, 3.5
ZN = [FN+HN*k for k in range(3)]
TOPN = FN+HN*3


@piece('nlh', 'NLH')
def nlh(p, lod):
    """New Lecture Hall: long white bar with a stem to AB1, open corridors round the shared court, white sheet roofs."""
    with campus(p):
        P = place.get('NLH')['poly']
        s0, s1 = NL[5], NL[6]                                                # south front, west to east
        court = [NL[12], NL[13], NL[14], NL[15]]
        q = shift(s0, s1, 38.)
        back = shift(NL[13], NL[14], 5.2, -2.4)
        hall = [(q, back)]
        q = shift(*hall[0], 0)
        L0 = dist(s0, s1)
        door = line_s(s0, s1, (-16.4, 499.8))                                # where the covered way from the library arrives
        for i, (a, b) in enumerate(zip(NL, NL[1:]+NL[:1])):
            if i in (12, 13, 14):
                continue
            L = dist(a, b)
            holes = []
            if i == 5:
                holes = [dict(x0=38-1.4, x1=38+1.4, z0=FN, z1=FN+2.75, fill='void'), dict(x0=door-1.6, x1=door+1.6, z0=FN, z1=FN+2.55, fill='door', frame='8f8f88', glass='3a474d', nx=4, nz=1)]
            elif i in (6, 0):
                holes = [dict(x0=L/2-.8, x1=L/2+.8, z0=FN, z1=FN+2.3, fill='door', frame='6d4a30', glass='4a3626', nx=2, nz=1)]
            plain(p, a, b, 3, HN, z0=FN, top=TOPN+.5, tint=WHITE1, trim='ddd6c8', bay=3.4, w=1.9, h=1.5, frame='7b6a5c', glass='37434a', holes=holes, seed=i+40, units=round(L/9), pipes=2 if L > 9 else 1,
                  jamb=i in (5, 6), lite=i in (7, 8, 9))
            if holes and i != 5 and lod < 2:
                with p.along(a, b):
                    porch(p, L/2, FN, 2.6, 1.3, 2.7, g=gz(p, *shift(a, b, L/2, 2.2)), posts=False)
        with p.along(s0, s1):
            porch(p, 38., FN, 3.6, 2.2, 3., sign='NEW LECTURE HALL', g=gz(p, *shift(s0, s1, 38, 2.8)))
            porch(p, door, FN, 4.4, 1.6, 3.1, g=gz(p, *shift(s0, s1, door, 2.2)), posts=False)
            if lod < 2:                                                      # stair core with a perforated screen
                x = 27.5
                p.box(x-1.9, x+1.9, -.5, .1, -1., TOPN+1.6, 'plaster', WHITE1, skip='b')
                p.quad((x-1.2, -.51, FN+3), (x+1.2, -.51, FN+3), (x+1.2, -.51, TOPN), (x-1.2, -.51, TOPN), 'paint', '4f4640')
                for r in range(22 if lod == 0 else 0):
                    p.box(x-1.2, x+1.2, -.58, -.5, FN+3+r*.345, FN+3.1+r*.345, 'concrete', 'cdbfa8', skip='n')
                for r in range(9 if lod == 0 else 0):
                    p.box(x-1.2+r*.29, x-1.12+r*.29, -.57, -.5, FN+3, TOPN, 'concrete', 'cdbfa8', skip='ntb')
                p.block([(x-1.9, -.5), (x+1.9, -.5), (x+1.9, .1), (x-1.9, .1)], -1, TOPN)
        foot = cloister(p, court, 2.4, ZN, HN, 3.5, WHITE1, open_=((1, 1), (1, 3)), gaps=[(hall[0], 2.8)], name='nlh', seed=61)
        through(p, *hall[0], 2.8, FN)
        with p.along(court[1], court[2]) as L:                               # a step down to the court at the open bays
            n = max(1, round(L/3.5))
            for k in (1, 3):
                x = (k+.5)*L/n
                g = gz(p, *shift(court[1], court[2], x, 1.))
                m = max(1, ceil((FN-g)/.16))
                with p.at(x, -.05-m*.3, g):
                    p.stairs(-1.5, 1.5, 0, 0, m, (FN-g)/m, .3, 'granite', 'cbbfae')
                p.walk([(x-1.5, -.2), (x+1.5, -.2), (x+1.5, .3), (x-1.5, .3)], FN)
        p.flat(P, TOPN+.02, 'concrete', 'dcd8cd')
        z = TOPN+.5
        for a, b, c, d in (((-66.5, 501.4), (-63., 483.8), (6.3, 507.6), (5.3, 518.1)), ((-72.3, 525.8), (-70.3, 513.2), (-45.5, 518.5), (-48.8, 530.6)),
                           ((-56.4, 503.9), (-42.9, 507.4), (-45.5, 518.5), (-58.8, 516.)), ((-25.7, 535.8), (-25.9, 525.8), (.3, 531.9), (-1.3, 541.7)),
                           ((-26.5, 510.8), (-14.2, 514.5), (-17., 527.9), (-25.9, 525.8))):
            roof4(p, a, b, c, d, z, 1.7)
        if lod < 2:
            with p.along(s0, s1, TOPN+.5):
                p.box(24.8, 30.2, 1., 6.2, 0, 3.2, 'plaster', WHITE1); p.box(24.6, 30.4, .8, 6.4, 3.2, 3.4, 'concrete', 'c9c2b2')
                if lod == 0:
                    tank(p, 26.4, 3.6, 3.4); tank(p, 28.6, 3.6, 3.4)
        cut = LineString([shift(*hall[0], -.8), shift(*hall[0], dist(*hall[0])+.8)]).buffer(1.4, cap_style='flat')
        body = P.difference(foot.buffer(.01))
        solid(p, body.difference(cut), -2., TOPN+.6)
        solid(p, body.intersection(cut), -2., FN-.05)
        solid(p, body.intersection(cut), FN+2.8, TOPN)


# ==== KEF =========================================================================================
KE = [c[:2] for c in place.get('KEF')['poly'].exterior.coords][:-1]
GK, UK, RK = .75, 4.35, 8.0                        # entrance floor, upper floor, roof
PALE, YEL = 'eceff0', 'f0b323'


def ybox(p, x, z, w, h, d=.5):
    """Projecting white window box with yellow inside faces, centred at x with its sill at z."""
    x0, x1, z1, t = x-w/2, x+w/2, z+h, .09
    if p.lod == 2:
        return
    if p.lod:
        p.face([(x0, -.04, z), (x1, -.04, z), (x1, -.04, z1), (x0, -.04, z1)], 'paint', YEL)
        p.face([(x0, -.05, z), (x0+w*.6, -.05, z), (x0+w*.6, -.05, z1), (x0, -.05, z1)], 'glass', '46525a')
        return
    for a, b, c, e in ((x0-t, x1+t, z-t, z), (x0-t, x1+t, z1, z1+t), (x0-t, x0, z, z1), (x1, x1+t, z, z1)):
        p.box(a, b, -d, .01, c, e, 'plaster', 'f3f4f4', skip='n')
    e = .004
    p.face([(x0+e, 0, z), (x0+e, -d, z), (x0+e, -d, z1), (x0+e, 0, z1)][::-1], 'paint', YEL)
    p.face([(x1-e, -d, z), (x1-e, 0, z), (x1-e, 0, z1), (x1-e, -d, z1)][::-1], 'paint', YEL)
    p.face([(x0, -d, z1-e), (x1, -d, z1-e), (x1, 0, z1-e), (x0, 0, z1-e)][::-1], 'paint', YEL)
    p.face([(x0, -d, z+e), (x1, -d, z+e), (x1, 0, z+e), (x0, 0, z+e)], 'paint', 'e2a51d')
    p.face([(x0, -.03, z), (x1, -.03, z), (x1, -.03, z1), (x0, -.03, z1)], 'glass', '4a575e')
    n = 2 if w > .8 else 1
    for k in range(n+1):
        u = x0+w*k/n
        p.box(max(x0, u-.035), min(x1, u+.035), -.07, -.02, z, z1, 'metal', 'dcdedd', skip='ntb')
    for u in (z, z1-.07)+((z1-.55,) if h > 1.6 else ()):
        p.box(x0, x1, -.07, -.02, u, u+.07, 'metal', 'dcdedd', skip='new')


def slabs(p, L, z0, top, xs, holes=(), zs=(4.0, 7.6)):
    """Smooth precast wall with dark joints, in a wall frame. xs: positions of the vertical joints."""
    p.wall((0, 0), (L, 0), z0, top, 'plaster', PALE, holes, depth=.3)
    if p.lod:
        return
    j = 'a4abae'
    for z in zs:
        x = 0.
        for h in sorted((h for h in holes if h['z0'] < z < h['z1']), key=lambda h: h['x0'])+[dict(x0=L, x1=L)]:
            if h['x0'] > x:
                p.quad((x, -.012, z-.022), (h['x0'], -.012, z-.022), (h['x0'], -.012, z+.022), (x, -.012, z+.022), 'paint', j)
            x = h['x1']
    for x in xs:
        z = z0
        for h in sorted((h for h in holes if h['x0'] < x < h['x1']), key=lambda h: h['z0'])+[dict(z0=top, z1=top)]:
            if h['z0'] > z:
                p.quad((x-.02, -.012, z), (x+.02, -.012, z), (x+.02, -.012, h['z0']), (x-.02, -.012, h['z0']), 'paint', j)
            z = h['z1']


@piece('kef', 'KEF')
def kef(p, lod):
    """KEF research centre: two pale precast boxes with yellow window boxes, corner loggia, recessed entrance."""
    with campus(p):
        P = place.get('KEF')['poly']
        top = RK+.75
        tall = lambda x, z: (x, z, 1.05, 2.25)
        sq = lambda x, z: (x, z, 1.05, 1.2)
        two = lambda x, z: ((x-.5, z, .72, .85), (x+.5, z, .72, .85))
        g, u = GK+.75, UK+.75
        W = {0: [tall(8.1, u), tall(12.5, g), tall(12.5, u), sq(14.8, u+.95), *two(14.7, g+.75), sq(18.6, g+.3), sq(18.6, u+.4)],
             1: [tall(2.3, g), tall(4.8, g), tall(7.6, u), tall(7.6, g), tall(9.9, g), sq(11.7, u), sq(13.1, u), tall(11.7, g), tall(13.1, g), tall(16.2, u), tall(17.7, u), sq(16.9, g+.5)],
             2: [sq(3., u+.4), tall(5.4, g), sq(7.2, u+.4)], 3: [tall(3., u), tall(5.8, u), tall(8.6, u), tall(4.4, g), tall(7.2, g)], 4: [sq(2.6, u+.4), sq(5., u+.4), tall(4., g)],
             5: [(2.4, u, 1.6, 1.9), (2.4, g, 1.6, 1.9), *(tall(6.4+k*1.75, u) for k in range(6)), *(tall(6.4+k*1.75, g) for k in range(4)), sq(14.6, g), sq(15.9, g)],
             6: [tall(3.2, u), sq(5.6, u+.6), *two(5.6, g+.6), tall(8.8, g), tall(8.8, u), sq(12., u), sq(14.2, g+.4), tall(16.8, u), tall(16.8, g), sq(19.4, u+.5)],
             7: [sq(3., u+.5), tall(5.6, u), sq(9., u+.3), tall(12.2, u), tall(14.4, u), sq(19.6, u), sq(22., u), sq(26., u), sq(28.4, u), tall(33., u), tall(35.4, u), sq(38.4, u+.5), tall(41.6, u), tall(44.4, u), tall(46.6, u)]}
        piers = {0: (0., 10.2, 22.3), 1: (0., 5.9, 14.6, 19.0), 2: (0., 8.5), 3: (), 4: (0., 7.1), 5: (0., 4.6, 11.8, 16.4), 6: (0., 10.4, 20.8), 7: (0., 11., 21.4, 27.8, 36.8, 47.8)}
        for i, (a, b) in enumerate(zip(KE, KE[1:]+KE[:1])):
            with p.along(a, b) as L:
                z0 = min(gz(p, *shift(a, b, L*k/4, 1.)) for k in range(5))-1.
                if lod == 2:
                    n = max(2, round(L/3.))
                    p.face([(0, 0, z0), (L, 0, z0), (L, 0, top), (0, 0, top)], 'windows', PALE, uv=[(0, 0), (n, 0), (n, 2.4), (0, 2.4)])
                    continue
                hole = []
                if i == 0:
                    hole = [dict(x0=2.5, x1=9.1, z0=GK, z1=3.7, fill='void'), dict(x0=L-3.9, x1=L-1.25, z0=UK+.02, z1=7.35, fill='void')]
                elif i == 1:
                    hole = [dict(x0=1.25, x1=5.4, z0=UK+.02, z1=7.35, fill='void')]
                elif i == 7:                                                 # large glazed bays at ground level on the uphill side
                    hole = [dict(x0=x, x1=x+3.4, z0=GK-.2, z1=3.6, frame='3f474c', glass='4a5a62', nx=4, nz=3) for x in (12.8, 28.8+.4, 33., 37.8+.4, 42.6)]
                slabs(p, L, z0, top, [x for x in (3.1*k for k in range(1, int(L/3.1)+1)) if L-x > .5], hole)
                p.box(-.04, L+.04, -.06, .3, top-.02, top+.1, 'plaster', 'dfe3e4')
                for x in piers[i]:
                    x = min(x, L-1.2)
                    p.box(x, x+1.2, -.16, .5, z0, top+.8, 'plaster', PALE, skip='b')
                for q in W[i]:
                    ybox(p, *q)
                for x, z, w, h in W[i]:
                    if lod == 0 and z < UK and gz(p, *shift(a, b, x, 1.)) < -.95 and i in (1, 5):
                        ybox(p, x, -.85, 1.05, 1.1)                          # lower floor shows on the downhill side
                if lod == 0:
                    stains(p, L, top-.02, int(L/2.4), i+3, 'cdd2d3', most=1.8)
        if lod < 2:
            kefwest(p, top)
        p.flat(P, RK+.1, 'concrete', 'f1f1ee')
        if lod < 2:
            p.prism(P.difference(P.buffer(-.3, join_style='mitre')), RK+.1, top, 'plaster', PALE)
            for a, b, xs in ((KE[1], KE[2], (2.2, 10.2)), (KE[5], KE[6], (1.6, 9.))):
                with p.along(a, b, RK+.1):
                    for x in xs:
                        for y in (3., 8., 13.):
                            solar(p, x, y, 0, 6.6, 3.4)
            with p.along(KE[7], KE[0], RK+.1):
                p.box(21.5, 27., 2., 8., 0, 2.8, 'plaster', PALE); p.box(21.3, 27.2, 1.8, 8.2, 2.8, 3., 'concrete', 'dfe0dd')
                for x in (22.8, 25.):
                    tank(p, x, 10.5, 0, tint='e9e9e4')
        rec = Polygon([shift(KE[0], KE[1], x, -y) for x, y in ((2.5, -.1), (9.1, -.1), (9.1, 2.6), (2.5, 2.6))])
        solid(p, P.difference(rec), -2.5, top)
        solid(p, rec.intersection(P), 3.7, top)
        solid(p, rec.intersection(P), -2.5, GK-.05)


def kefwest(p, top):
    """KEF west face: entrance recess and steps, louvre strip, loggia, plinth vents, painted kerb."""
    a, b = KE[0], KE[1]
    with p.along(a, b) as L:
        x0, x1, d = 2.5, 9.1, 2.6
        p.quad((x0, 0, GK), (x1, 0, GK), (x1, d, GK), (x0, d, GK), 'granite_dark', 'd9d9d6')
        p.face([(x0, d, 3.7), (x1, d, 3.7), (x1, 0, 3.7), (x0, 0, 3.7)], 'plaster', 'f4f5f4')
        p.wall((x0, 0), (x0, d), GK, 3.7, 'plaster', 'f0f2f2')
        p.wall((x1, d), (x1, 0), GK, 3.7, 'plaster', 'f0f2f2')
        p.wall((x0, d), (x1, d), GK, 3.7, 'plaster', 'f0f2f2', [dict(x0=.15, x1=x1-x0-.15, z0=GK+.02, z1=3.5, frame='c4c8ca', glass='5b6b72', nx=5, nz=2)], depth=.05)
        glassdoor(p, 5.4, d, GK, 2., 2.3)
        for x in (3.8, 5.8, 7.8):
            tubelight(p, x, 1.4, 3.7)
        gr = gz(p, *shift(a, b, 5.5, 1.8))
        m = max(1, ceil((GK-gr)/.155))
        with p.at(0, -m*.32, gr):
            p.stairs(x0, x1-.7, 0, 0, m, (GK-gr)/m, .32, 'granite_dark', 'd9d9d6')
        p.walk([(x0, -.2), (x1-.7, -.2), (x1-.7, 0), (x0, 0)], GK)
        p.walk([(x0, -.05), (x1, -.05), (x1, d), (x0, d)], GK)
        p.box(x1-.7, x1, -m*.32, 0, gr-.4, GK, 'granite_dark', 'cfcfcc', skip='nb')
        p.rail([(x0-.15, -m*.32, gr), (x0-.15, -.1, GK)], .95, 'c6cacb', 1.4)
        p.sign('KEF R&D CENTRE', 5.0, -.03, 6.55, 3.6, .5, 'letters', '4a4f55')
        # tall louvre strip that stands above the parapet
        x = 16.2
        p.box(x-.25, x+1.45, -.36, .4, -1., top+.55, 'plaster', PALE, skip='b')
        p.quad((x, -.37, -.4), (x+1.2, -.37, -.4), (x+1.2, -.37, top+.25), (x, -.37, top+.25), 'paint', '3f474c')
        for k in range(int((top+.65)/.16) if p.lod == 0 else 0):
            z = -.4+k*.16
            p.face([(x, -.43, z), (x+1.2, -.43, z), (x+1.2, -.375, z+.12), (x, -.375, z+.12)], 'metal', '8d969a')
        # loggia on the south-west corner of the upper floor
        c = 4.
        fl, ce = UK+.03, 7.35
        p.quad((L-c, .1, fl), (L-.1, .1, fl), (L-.1, c+1.4, fl), (L-c, c+1.4, fl), 'floor_tile', 'd2d3d0')
        p.quad((L-c, c+1.4, ce), (L-.1, c+1.4, ce), (L-.1, .1, ce), (L-c, .1, ce), 'plaster', 'eceeee')
        p.wall((L-c, c+1.4), (L-.02, c+1.4), fl, ce, 'plaster', 'eceeee', [dict(x0=1.2, x1=2.2, z0=fl, z1=fl+2.2, fill='door', frame='5b6064', glass='39434a', nx=1, nz=1)] if p.lod == 0 else ())
        p.wall((L-c, 0), (L-c, c+1.4), fl, ce, 'plaster', 'eceeee')
        p.face([(L-3.85, .1, fl), (L-1.25, .1, fl), (L-1.25, .1, fl+1.), (L-3.85, .1, fl+1.)], 'glass', 'a9c0c4', 12)
        p.tube([(L-3.9, .1, fl+1.03), (L-1.2, .1, fl+1.03)], .03, 'metal', 'd3d7d8', 6)
        # fire riser, plinth vents, painted kerb with an earth bed
        if p.lod == 0:
            z = gz(p, *shift(a, b, L-2.2, .5))
            p.tube([(L-2.2, -.3, z), (L-2.2, -.3, z+.95), (L-1.7, -.3, z+.95)], .07, 'paint', 'c23a2c', 8)
            for s in (-.12, .12):
                p.tube([(L-2.2+s, -.3, z+.6), (L-2.2+s, -.55, z+.6)], .05, 'paint', 'c23a2c', 8)
            for x in (11.9, 14.7, 18.4, 20.4):
                z = gz(p, *shift(a, b, x, .6))
                p.box(x-.6, x+.6, -.7, 0, z-.3, z+.62, 'plaster', PALE, skip='nb')
                p.box(x-.7, x+.7, -.8, 0, z+.62, z+.7, 'plaster', 'dfe3e4', skip='n')
                for r in range(4):
                    p.box(x-.42, x+.42, -.73, -.7, z+.12+r*.11, z+.18+r*.11, 'metal', '6c7478', skip='n')
                p.block([(x-.6, -.7), (x+.6, -.7), (x+.6, 0), (x-.6, 0)], z-.3, z+.7)
            for k in range(13):
                x = 10.2+k
                z = gz(p, *shift(a, b, x+.5, 1.7))
                p.box(x, x+1, -1.75, -1.6, z-.3, z+.16, 'paint', '2f8a55' if k % 2 else 'f1f1ec', skip='b')
    with p.along(KE[1], KE[2]) as L:                                         # glass balustrade on the south side of the loggia
        fl = UK+.03
        p.face([(1.25, .1, fl), (5.4, .1, fl), (5.4, .1, fl+1.), (1.25, .1, fl+1.)], 'glass', 'a9c0c4', 12)
        p.tube([(1.2, .1, fl+1.03), (5.45, .1, fl+1.03)], .03, 'metal', 'd3d7d8', 6)


# ==== CHEMICAL ====================================================================================
CH = [c[:2] for c in place.get('Chemical Block')['poly'].exterior.coords][:-1]
CREAMC, PEACH, WALKC = 'f0ddb4', 'c57a4b', '6f8ca0'


def ironfence(p, x0, x1, y, z, h=1.05):
    """Ornamental iron fence with scroll tops, along x."""
    if p.lod:
        return
    for u in (.12, h-.28):
        p.tube([(x0, y, z+u), (x1, y, z+u)], .016, 'metal', '35332f', 4)
    n = max(1, round((x1-x0)/.17))
    for k in range(n+1):
        x = x0+(x1-x0)*k/n
        p.tube([(x, y, z), (x, y, z+(h if k % 3 else h-.28))], .009, 'metal', '35332f', 3)
        if k % 3 == 0 and k < n:
            p.tube([(x+.07*cos(t), y, z+h-.16+.07*sin(t)) for t in (0, 1.2, 2.5, 3.8, 5., 6.28)], .008, 'metal', '35332f', 3)
    p.block([(x0, y-.04), (x1, y-.04), (x1, y+.04), (x0, y+.04)], z, z+h)


def hiplean(p, x0, x1, y0, y1, z0, z1, hip, tint, over=.5):
    """Tiled roof leaning against a wall at y1, hipped at both ends."""
    a, b = x0-over, x1+over
    k = (z1-z0)/(y1-y0)
    zo, yo = z0-over*k, y0-over
    p.face([(a, yo, zo), (b, yo, zo), (x1-hip, y1, z1), (x0+hip, y1, z1)], 'clay_tile', tint)
    p.face([(b, yo, zo), (b, y1, zo), (x1-hip, y1, z1)], 'clay_tile', tint)
    p.face([(a, y1, zo), (a, yo, zo), (x0+hip, y1, z1)], 'clay_tile', tint)
    if p.lod < 2:
        p.face([(a, y1, zo-.03), (b, y1, zo-.03), (b, yo, zo-.03), (a, yo, zo-.03)], 'wood', '6b4c3a')
        p.box(a, b, yo-.03, yo+.02, zo-.12, zo+.02, 'wood', '6b4c3a', skip='n')


@piece('chemical', 'Chemical Block')
def chemical(p, lod):
    """Chemical Engineering and Humanities: cream and peach, tiled hood and covered ramp at the north end, long white roof."""
    with campus(p):
        P = place.get('Chemical Block')['poly']
        z0, fh = .3, 3.6
        top = z0+2*fh
        for i, (a, b) in enumerate(((CH[0], CH[1]), (CH[1], CH[2]), (CH[2], CH[3]))):
            L = dist(a, b)
            holes = [dict(x0=x-.9, x1=x+.9, z0=z0, z1=z0+2.35, fill='door', frame='6d4a30', glass='4a3626', nx=2, nz=1) for x in ((22., 53.) if i != 1 else (L/2,))]
            plain(p, a, b, 2, fh, z0=z0, top=top+.4, tint=CREAMC, trim=PEACH if i < 2 else 'd9a77c', bay=3.55, w=1.6, h=1.35, frame='4a443f', glass='39454b', holes=holes, seed=i+80,
                  units=6 if i != 1 else 0, jamb=True, lite=i == 2, pipes=2)
            if lod == 2:
                continue
            with p.along(a, b):
                for x in ((22., 53.) if i != 1 else (L/2,)):
                    porch(p, x, z0, 2.8, 1.4, 2.7, hood=PEACH, g=gz(p, *shift(a, b, x, 2.2)), posts=False)
                for k in range(int(L/7.1)+1) if i != 1 else ():
                    x = min(.35+k*7.1, L-.2)
                    p.box(x-.18, x+.18, -.22, 0, -1, top+.3, 'plaster', CREAMC, skip='nb')
        roof4(p, CH[3], CH[0], CH[1], CH[2], top+.4, 1.9, 'f4f1e8', over=.7)
        p.flat(P, top+.35, 'concrete', 'd9cfb8')
        solid(p, P, -2., top)
        a, b = CH[3], CH[0]
        with p.along(a, b) as L:
            g = gz(p, *shift(a, b, 5.2, 9.6))
            if lod == 2:
                p.box(-1.5, 3.9, -3.5, 0, -1, 7.9, 'plaster', CREAMC, skip='nb')
                p.box(6.4, L, -4.2, 0, -1, 7.2, 'plaster', CREAMC, skip='nb')
                hiplean(p, 6.4, L, -4.2, 0, 7.2, 9., 3.4, 'c9a398')
                p.box(3.9, 6.5, -9., 0, 2.7, 3.9, 'plaster', PEACH, skip='nb')
                return
            chemnorth(p, a, b, L, g, z0)


def chemnorth(p, a, b, L, g, z0):
    """North face, in the wall frame: x from east to west, -y towards the plaza."""
    # left block: cream, peach window frames at uneven heights
    x0, x1, d, top = -1.5, 3.9, 3.5, 8.2
    win = lambda x, z, w=1.3, h=1.1: dict(x0=x-w/2, x1=x+w/2, z0=z, z1=z+h, frame='4a443f', glass='39454b', nx=2, nz=1)
    with p.at(x0, -d):
        ops = [win(1.5, 5.2), win(3.8, 4.7), win(2.5, 1.55, 1.5, 1.25)]
        p.wall((0, 0), (x1-x0, 0), -1.2, top, 'plaster', CREAMC, ops, depth=.3)
        for o in ops if p.lod == 0 else ():
            for u, v, w, z in ((o['x0']-.16, o['x1']+.16, o['z0']-.16, o['z0']), (o['x0']-.16, o['x1']+.16, o['z1'], o['z1']+.16), (o['x0']-.16, o['x0'], o['z0'], o['z1']), (o['x1'], o['x1']+.16, o['z0'], o['z1'])):
                p.box(u, v, -.14, .02, w, z, 'plaster', PEACH, skip='n')
        p.box(-.1, x1-x0+.1, -.12, .2, top-.12, top+.1, 'plaster', PEACH)
        stains(p, x1-x0, top-.12, 6, 3, 'b59d78', most=1.8)
    p.wall((x0, 0), (x0, -d), -1.2, top, 'plaster', CREAMC); p.wall((x1, -d), (x1, 0), -1.2, top, 'plaster', CREAMC)
    p.flat(rect2(x0, -d, x1, 0), top-.3, 'concrete', 'c9bda4')
    if p.lod == 0:
        for x in (-1.2, -.95, -.7):
            p.tube([(x, -d-.08, -.4), (x, -d-.08, top-.4)], .055, 'paint', 'dfd6c0', 6)
    p.block(rect2(x0, -d, x1, 0), -1.2, top)
    # right block: upper storey over a recessed ground floor, high windows under a tiled hood
    x0, x1, d, up = 6.4, L, 4.2, 3.9
    W = x1-x0
    cs = [1.3+k*(W-2.2)/4 for k in range(5)]
    with p.at(x0, -d):
        ops = [win(c, 5.35, .85, 1.) for c in cs]+[win(c, 6.72, .85, .3) for c in cs]
        p.wall((0, 0), (W, 0), up-.1, 7.2, 'plaster', CREAMC, [dict(o, nx=2 if o['z0'] < 6 else 1) for o in ops], depth=.22)
        p.box(.6, W-.4, -.42, .02, 6.42, 6.56, 'plaster', PEACH, skip='n')
        for c in cs if p.lod == 0 else ():
            for s in (-.62, .62):
                p.box(c+s-.07, c+s+.07, -.36, .02, 6.2, 6.42, 'plaster', PEACH, skip='nt')
        p.box(-.1, W+.05, -.65, .2, up-.62, up-.02, 'plaster', PEACH, skip='')
        p.box(W*.45, W, -.1, .02, up+.35, up+.5, 'plaster', PEACH, skip='n')
        # recessed ground floor
        ops = [win(1.5, z0+.9, 1.5, 1.3), dict(x0=3.1, x1=4.3, z0=z0, z1=z0+2.3, fill='door', frame='4a443f', glass='39454b', nx=2, nz=1), win(5.6, z0+.9, 1.1, 1.3), win(7., z0+.9, 1.1, 1.3)]
        p.wall((0, 1.8), (W, 1.8), -1, up-.1, 'plaster', CREAMC, [o for o in ops if o['x1'] < W-.1], depth=.2)
        p.face([(0, 1.8, up-.62), (W, 1.8, up-.62), (W, 0, up-.62), (0, 0, up-.62)], 'plaster', 'e6d6b4')
        p.box(0, W, -.7, 1.8, -.8, z0, 'floor_tile', 'b9a98f', skip='nb')
        for x in (.2, W/2, W-.2):
            p.box(x-.17, x+.17, -.1, .24, z0, up-.6, 'plaster', CREAMC, skip='tb')
    p.wall((x0, 0), (x0, -d), -1, 7.2, 'plaster', CREAMC); p.wall((x1, -d), (x1, 0), -1, 7.2, 'plaster', CREAMC)
    hiplean(p, x0, x1, -d, 0, 7.2, 9., 3.4, 'e8c8bc')
    p.wall((x0-.4, 0), (x1, 0), 7., 9.3, 'plaster', CREAMC)
    p.box(x0+2.2, x0+5.2, -.6, 1.6, 8.4, 10.4, 'plaster', 'efe0c0', skip='b'); p.box(x0+2.05, x0+5.35, -.75, 1.75, 10.3, 10.45, 'plaster', CREAMC)
    p.block(rect2(x0, -d-.7, x1, 0), -1, 7.2)
    # granite seating steps with the iron fence along the top
    s0 = 7.15
    gr = min(gz(p, *shift(a, b, x, 9.)) for x in (s0, L))
    for k, (ya, yb) in enumerate(((-8.6, -7.6), (-7.6, -6.6), (-6.6, -4.9))):
        z = gr+.36*(k+1)
        p.box(s0, L+.4, ya, yb, gr-.6, z, 'granite_dark', 'dedad6', skip='nb' if k < 2 else 'b')
        p.box(s0, L+.4, ya-.03, ya+.3, z-.05, z+.01, 'granite_dark', 'f0ece8', skip='nb')
        p.walk([(s0, ya), (L+.4, ya), (L+.4, yb), (s0, yb)], z+.01)
        p.block([(s0, ya+.02), (L+.4, ya+.02), (L+.4, yb), (s0, yb)], gr-.6, z-.05)
        if k < 2:
            for j in range(3):
                p.spot(f'chemical-steps-{k*3+j+1}', 'seat', s0+1.4+j*2.3, ya+.35, z+.01)
    ironfence(p, s0, L+.4, -5.3, gr+1.09)
    p.box(s0-.22, s0, -8.7, -4.2, gr-.6, gr+1.12, 'plaster', 'efe6d2', skip='b')
    p.block([(s0-.22, -8.7), (s0, -8.7), (s0, -4.2), (s0-.22, -4.2)], gr-.6, gr+1.12)
    p.rail([(s0-.11, -8.6, gr+1.12), (s0-.11, -5.3, gr+1.12)], .75, WALKC, 1.1, 3, collide=False)
    # covered ramp corridor with cream piers, green mat, small hipped hood and the two department signs
    u0, u1, ye = 3.9, 6.75, -9.2
    ym = -6.6
    zc = 2.75
    p.face([(u0, ye, g+.02), (u1, ye, g+.02), (u1, ym, z0), (u0, ym, z0)], 'floor_tile', 'b3a690')
    p.quad((u0, ym, z0), (u1, ym, z0), (u1, 0, z0), (u0, 0, z0), 'floor_tile', 'b3a690')
    p.walk([(u0, ye-.3), (u1, ye-.3), (u1, ym), (u0, ym)], [g, g, z0, z0])
    p.walk([(u0, ym), (u1, ym), (u1, 0), (u0, 0)], z0)
    m0, m1 = u0+.55, u1-.55
    p.face([(m0, ye+.2, g+.045), (m1, ye+.2, g+.045), (m1, ym, z0+.02), (m0, ym, z0+.02)], 'fabric', '2f8f5a')
    p.quad((m0, ym, z0+.02), (m1, ym, z0+.02), (m1, -.3, z0+.02), (m0, -.3, z0+.02), 'fabric', '2f8f5a')
    p.box(u0-.1, u1+.1, ye-.75, ye-.15, g-.05, g+.012, 'metal', '4d4a45', skip='b')
    for x, s in ((u0, 1), (u1-.28, -1)):
        for k in range(6):
            y = ye+.02+k*1.72
            p.box(x, x+.28, y, y+.34, -.6, zc+.3, 'plaster', CREAMC, skip='tb')
        p.box(x+.06, x+.22, ye+.3, 0, -.6, z0+.5, 'plaster', CREAMC, skip='b')
        p.box(x+.02, x+.26, ye+.3, 0, z0+.72, z0+.82, 'plaster', CREAMC, skip='')
        for k in range(26 if p.lod == 0 else 0):
            y = ye+.45+k*.34
            p.box(x+.09, x+.19, y, y+.14, z0+.5, z0+.72, 'plaster', CREAMC, skip='tb')
        p.block([(x, ye), (x+.28, ye), (x+.28, 0), (x, 0)], -.6, zc)
    p.face([(u0, 0, zc), (u1, 0, zc), (u1, ye, zc), (u0, ye, zc)], 'plaster', 'ece2c8')
    p.box(u0-.12, u1+.12, ye-.3, 0, zc, zc+.38, 'plaster', CREAMC, skip='b')
    p.box(u0-.3, u1+.3, ye-.5, -d, zc+.38, zc+.56, 'plaster', PEACH)
    e0, e1, y1 = u0-.3, u1+.3, -d
    ze, zr, c = zc+.56, zc+1.5, (u0+u1)/2
    p.face([(e0, ye-.5, ze), (e1, ye-.5, ze), (c, ye+1.3, zr)], 'clay_tile', 'c4b0a0')
    p.face([(e1, ye-.5, ze), (e1, y1, ze), (c, y1, zr), (c, ye+1.3, zr)], 'clay_tile', 'c4b0a0')
    p.face([(e0, y1, ze), (e0, ye-.5, ze), (c, ye+1.3, zr), (c, y1, zr)], 'clay_tile', 'c4b0a0')
    p.sign('Department of Chemical Engineering', c+.35, ye-.62, zc+1.48, 2.7, .88, 'board', '1d1f21', 'aeb2b3')
    p.sign('Department of Humanities and Management', c+.35, ye-.62, zc+.58, 2.7, .88, 'board', '1d1f21', 'b7babb')
    for z in (zc+1.03, zc+.14, zc+1.92):
        p.box(c-1., c+1.7, ye-.6, ye-.55, z-.03, z+.03, 'metal', '7c8083')
    glassdoor(p, c, 0, z0, 2., 2.25)
    for y in (-7.4, -4.4, -1.6):
        tubelight(p, c, y, zc, False)
    # dimpled retaining wall with a blue rail and earth behind it, in front of the left block
    gl = min(gz(p, *shift(a, b, x, 7.7)) for x in (-1.5, 3.9))
    p.box(-1.6, u0, -7.8, -7.55, gl-.6, gl+.95, 'plaster', 'f1eee4', skip='b')
    for r in range(4 if p.lod == 0 else 0):
        for k in range(15):
            x = -1.5+k*.36+(.18 if r % 2 else 0)
            p.box(x, min(x+.28, u0), -7.84, -7.8, gl+.08+r*.22, gl+.24+r*.22, 'plaster', 'dedacf', skip='nb')
    p.flat(rect2(-1.6, -7.55, u0, -d), gl+.7, 'laterite', 'efe0d2')
    p.block(rect2(-1.6, -7.8, u0, -d), gl-.6, gl+.95)
    p.rail([(-1.5, -7.68, gl+.95), (u0, -7.68, gl+.95)], .55, WALKC, 1.3, 2, collide=False)
    # bollards with a red ring
    for k in range(7):
        x = 1.2+k*2.15
        z = gz(p, *shift(a, b, x, 14.2))
        p.cyl(x, -14.2, z-.2, z+.95, .065, 'metal', 'c9cdce', 12)
        if p.lod == 0:
            p.cyl(x, -14.2, z+.72, z+.77, .068, 'paint', 'c0302b', 12, caps=False)
            p.cyl(x, -14.2, z+.55, z+.565, .068, 'metal', '8e8568', 12, caps=False)
        p.block(Point(x, -14.2).buffer(.075, 2), z-.2, z+.95)
    # curved covered walkway towards the plaza
    A, B = shift(a, b, -3.6, 9.2), shift(a, b, -3.6, 16.4)
    za, zb = gz(p, *A)+.12, gz(p, *B)+.12
    la, lb = (-3.6, -9.2), (-3.6, -16.4)                       # the same line in this wall frame
    barrel(p, la, lb, 3., za, zb, 2.75, .8, '57504a', post=WALKC)
    with p.along(la, lb) as l:
        for k in range(4):
            u, v = l*k/4, l*(k+1)/4
            f = lambda x: gz(p, *shift(A, B, x))+.12
            p.face([(u, -1.35, f(u)), (v, -1.35, f(v)), (v, 1.35, f(v)), (u, 1.35, f(u))], 'paver_grey', 'e9e4da')
            for s in (-1.35, 1.35):
                q = [(u, s, f(u)-.4), (v, s, f(v)-.4), (v, s, f(v)), (u, s, f(u))]
                p.face(q if s < 0 else q[::-1], 'granite_dark', 'cfcac4')
            p.walk([(u, -1.35), (v, -1.35), (v, 1.35), (u, 1.35)], [f(u), f(v), f(v), f(u)])
        p.rail([(0, 1.3, za), (l, 1.3, zb)], .95, WALKC, 1.5, 2)
        for k in range(int(l/.16) if p.lod == 0 else 0):
            x = k*.16
            z = za+(zb-za)*x/l
            p.tube([(x, 1.3, z+.1), (x, 1.3, z+.93)], .009, 'metal', WALKC, 3)


# ==== DESIGN ======================================================================================
# No photo of any date exists. Footprint and height are from the registry; everything else is a plausible estimate.
F9, FH9, TOP9 = .1, 3.7, 15.4
CREAM9, SLAB9, TERRA9 = 'efe6d3', 'c9c3b6', 'b5694c'


def studio9(p, a, b, seed=1, doors=(), bay=4.8, screens=True, skip=()):
    """Road front of the studios: exposed frame, brick at street level, wide windows, terracotta fin screens in some bays."""
    with p.along(a, b) as L:
        zb = min(gz(p, *shift(a, b, L*k/4, 1.)) for k in range(5))-1.
        n = max(1, round(L/bay))
        w = L/n
        if p.lod == 2:
            p.face([(0, 0, zb), (L, 0, zb), (L, 0, TOP9), (0, 0, TOP9)], 'windows', 'd6c4ac', uv=[(0, -.1), (n*1.5, -.1), (n*1.5, 4.1), (0, 4.1)])
            return
        rnd = random.Random(seed)
        ops, fin = [], []
        for i in range(n):
            x0, x1 = i*w+.55, (i+1)*w-.55
            for k in range(4):
                z = F9+k*FH9
                if (k, i) in skip:
                    continue
                if k == 0 and i in doors:
                    ops.append(dict(x0=(x0+x1)/2-1., x1=(x0+x1)/2+1., z0=F9, z1=F9+2.4, fill='door', frame='5a4a3f', glass='41535a', nx=2, nz=1))
                    continue
                ops.append(dict(x0=x0, x1=x1, z0=z+(.8 if k else .7), z1=z+2.9, frame='4a4c4c', glass=('3b4a50', '33424a', '46565a')[rnd.randrange(3)], nx=4, nz=2))
                if screens and k and rnd.random() < .42:
                    fin.append((x0, x1, z))
        low = [o for o in ops if o['z1'] < F9+FH9]
        high = [o for o in ops if o['z1'] > F9+FH9]
        pierced(p, L, zb, F9+FH9-.3, 'brick', 'd9b7a2', low, .28)
        z = F9+FH9-.3
        with p.at(0, 0, 0):
            if p.lod:
                p.face([(0, 0, z), (L, 0, z), (L, 0, TOP9), (0, 0, TOP9)], 'plaster', CREAM9)
                for o in high:
                    p.quad((o['x0'], -.05, o['z0']), (o['x1'], -.05, o['z0']), (o['x1'], -.05, o['z1']), (o['x0'], -.05, o['z1']), 'glass', o['glass'])
            else:
                p.wall((0, 0), (L, 0), z, TOP9, 'plaster', CREAM9, high, depth=.28)
        for i in range(n+1):                                                 # frame
            x = min(max(i*w, .2), L-.2)
            p.box(x-.2, x+.2, -.3, 0, zb, TOP9-.05, 'concrete', SLAB9, skip='nb')
        for k in range(1, 5):
            z = F9+k*FH9
            p.box(0, L, -.38, 0, z-.3, z+.02, 'concrete', SLAB9, skip='n')
        p.box(-.05, L+.05, -.2, .2, TOP9-.1, TOP9+.06, 'concrete', SLAB9)
        if p.lod:
            for x0, x1, z in fin:
                p.quad((x0, -.24, z+.1), (x1, -.24, z+.1), (x1, -.24, z+FH9-.35), (x0, -.24, z+FH9-.35), 'clay_tile', TERRA9)
            return
        for x0, x1, z in fin:
            m = 11
            for j in range(m):
                x = x0+(x1-x0)*(j+.5)/m
                p.box(x-.045, x+.045, -.34, -.16, z+.02, z+FH9-.3, 'plaster', 'c0795a', skip='tb')
            for h in (.6, 2.6):
                p.box(x0-.1, x1+.1, -.2, -.17, z+h, z+h+.05, 'metal', '5a5c5b', skip='')
        for o in high:                                                       # coloured spandrel panel under some windows
            if rnd.random() < .3:
                p.box(o['x0'], o['x1'], -.04, 0, o['z0']-.7, o['z0']-.06, 'plaster', rnd.choice(('c98b5e', '8d9a86', 'b86f52')), skip='n')
        stains(p, L, TOP9-.12, int(L/2.5), seed, 'b3a896', most=1.3)
        for i in range(1, n, 4):
            p.tube([(i*w+.32, -.1, TOP9-.2), (i*w+.32, -.1, zb+1.1)], .055, 'paint', 'cfc8b8', 6)
        for i in range(2, n, 5):
            ac(p, i*w+w*.5, F9+FH9*(1+i % 3)+.08)


def core9(p, a, b, x0, x1, out=.7, up=2.4):
    """Brick stair tower standing proud of the wall, with one tall glazed slot."""
    with p.along(a, b):
        z0, z1 = -1.6, TOP9+up
        m = (x0+x1)/2
        if p.lod == 2:
            p.box(x0, x1, -out, 3., z0, z1, 'brick', 'd0a48e', skip='b')
            return
        with p.along((x0, -out), (x1, -out)) as L:
            pierced(p, L, z0, z1, 'brick', 'd9b099', [dict(x0=L/2-.7, x1=L/2+.7, z0=F9+2.9, z1=TOP9+.8, frame='4a4c4c', glass='3b4a50', nx=2, nz=9), dict(x0=L/2-.95, x1=L/2+.95, z0=F9, z1=F9+2.35, fill='door', frame='5a4a3f', glass='41535a', nx=2, nz=1)], .3)
            if p.lod == 0:
                p.box(L/2-1.5, L/2+1.5, -1., 0, F9+2.5, F9+2.64, 'concrete', SLAB9, skip='n')
                p.light(L/2, -.5, F9+2.4, 'tube', 'eef4ff', .8)
        p.box(x0, x1, -out, 3., z0, z1, 'brick', 'd9b099', skip='sbt')
        p.flat(Polygon([(x0, -out), (x1, -out), (x1, 3.), (x0, 3.)]), z1-.4, 'concrete', 'a9a79f')
        p.box(x0-.08, x1+.08, -out-.08, 3.08, z1-.12, z1+.02, 'concrete', SLAB9)
        p.block([(x0, -out), (x1, -out), (x1, 0), (x0, 0)], z0, z1)


def sculpture9(p, x, y, kind):
    """Student pieces in the court: a folded steel ribbon and a stack of turned blocks."""
    p.box(x-.8, x+.8, y-.8, y+.8, -.2, .35, 'concrete', 'c4beb1', skip='b')
    p.block([(x-.8, y-.8), (x+.8, y-.8), (x+.8, y+.8), (x-.8, y+.8)], -.2, 2.4)
    if p.lod:
        p.box(x-.4, x+.4, y-.4, y+.4, .35, 2.4, 'metal', 'b5563c')
        return
    if kind:
        for k in range(7):
            with p.at(x, y, .35+k*.36, k*17):
                p.box(-.42+k*.03, .42-k*.03, -.42+k*.03, .42-k*.03, 0, .34, 'laterite' if k % 2 else 'concrete', 'ffffff' if k % 2 else 'd5cfc2')
    else:
        q = [(x+.55*cos(t*.55)*(1-t*.03), y+.55*sin(t*.55)*(1-t*.03), .35+t*.17) for t in range(16)]
        for u, v in zip(q, q[1:]):
            f = [(*u[:2], u[2]), (*v[:2], v[2]), (*v[:2], v[2]+.5), (*u[:2], u[2]+.5)]
            p.face(f, 'metal', 'c4543a'); p.face(f[::-1], 'metal', '9c3f2c')


@piece('design', 'Department of Design')
def design(p, lod):
    """Department of Design: four storeys of studios bent round a court, brick stair towers, terracotta screens. Estimated throughout."""
    P = place.get('Department of Design')['poly']
    N0, W0, W1, C0, C1, C2, C3, C4, C5, G0, G1, S0, S1 = ((173.5, -687.6), (129.4, -706.8), (124.9, -740.2), (142.3, -742.), (144.4, -716.8), (170.5, -704.9), (199.8, -775.2),
                                                        (159.9, -792.), (156.9, -783.9), (163.2, -744.9), (148.6, -743.1), (142.2, -783.6), (156.8, -814.))
    E0 = (216.8, -786.5)
    with campus(p):
        studio9(p, E0, N0, 5, doors=(6, 15), skip={(k, i) for k in range(4) for i in (11,)})
        studio9(p, N0, W0, 8, doors=(6,), skip={(k, i) for k in range(2) for i in (1, 2)})
        studio9(p, W0, W1, 11, doors=(3,))
        studio9(p, S1, E0, 14, doors=(4, 9))
        studio9(p, S0, S1, 17, doors=(3,))
        studio9(p, G1, S0, 21, doors=(2,))
        for i, (a, b) in enumerate(((W1, C0), (C0, C1), (C1, C2), (C2, C3), (C3, C4), (C4, C5), (C5, G0), (G0, G1))):       # court side
            L = dist(a, b)
            d = [dict(x0=L/2-1., x1=L/2+1., z0=F9, z1=F9+2.4, fill='door', frame='5a4a3f', glass='41535a', nx=2, nz=1)] if L > 22 else []
            plain(p, a, b, 4, FH9, z0=F9, top=TOP9, tint=CREAM9, trim=SLAB9, bay=4.2, w=2.4, h=1.8, sill=.9, frame='4a4c4c', glass='3b4a50', holes=d, seed=30+i, units=2 if L > 22 else 0, pipes=2, lite=True)
        core9(p, E0, N0, 52.6, 57.)
        core9(p, S1, E0, 1.2, 5.4)
        core9(p, W0, W1, 27.6, 31.6)
        with p.along(N0, W0):                                                # entrance: two-storey concrete portal round a glazed screen
            x0, x1, h = 4.95, 14.2, F9+2*FH9-.4
            if lod < 2:
                for u, v in ((x0, x0+.45), (x1-.45, x1)):
                    p.box(u, v, -1.15, 0, -1.5, h+.45, 'concrete', 'd6d0c3', skip='nb')
                    p.block([(u, -1.15), (v, -1.15), (v, 0), (u, 0)], -1.5, h)
                p.box(x0, x1, -1.15, 0, h, h+.45, 'concrete', 'd6d0c3', skip='n')
                curtain(p, [(x0+.45, -.05), (x1-.45, -.05)], F9, h, [F9+2.5, F9+3.6], 1.35, ('35444b', '3b4a50', '43535a', '4b5b60'), '4a4c4c', .06, seed=4)
                glassdoor(p, (x0+x1)/2, -.12, F9+.02, 2.4, 2.4)
            if lod == 0:
                p.box(x0+.45, x1-.45, -1.1, 0, -.2, F9, 'granite', 'cbbfae', skip='nb')
                p.box((x0+x1)/2-2., (x0+x1)/2+2., -1.05, 0, F9+2.7, F9+2.84, 'metal', '5a5c5b', skip='n')
                p.sign('DEPARTMENT OF DESIGN', (x0+x1)/2, -1.2, h+.225, 7.4, .4, 'letters', '3b3f42')
                p.light((x0+x1)/2, -.8, F9+2.6, 'tube', 'fff1dc', 1.2)
        p.flat(P, TOP9-.7, 'concrete', 'aba79c')
        if lod == 0:
            inner = P.difference(P.buffer(-.2, join_style='mitre'))
            for q in sh.get_parts(P.buffer(-.2, join_style='mitre')):
                r = [c[:2] for c in sh.orient_polygons(q).exterior.coords]
                for u, v in zip(r, r[1:]):
                    p.face([(*v, TOP9-.7), (*u, TOP9-.7), (*u, TOP9), (*v, TOP9)], 'plaster', 'ddd6c6')
            p.flat(inner, TOP9, 'concrete', SLAB9)
            with p.along(E0, N0) as L:
                for k in range(9):
                    solar(p, 8+k*5., 4.2, TOP9-.7, 4.2, 3.4)
                    solar(p, 8+k*5., 9., TOP9-.7, 4.2, 3.4)
                for x in (62., 64.4, 90., 92.4):
                    tank(p, x, 6.4, TOP9-.7)
                p.box(78, 84, 5, 10, TOP9-.7, TOP9+1.9, 'plaster', CREAM9, skip='b')
                p.box(77.7, 84.3, 4.7, 10.3, TOP9+1.9, TOP9+2.05, 'concrete', SLAB9, skip='')
        if lod < 2:                                                          # the court: benches, two student pieces
            sculpture9(p, 181., -752., 0); sculpture9(p, 171., -738., 1)
        if lod == 0:
            for k, (x, y, d) in enumerate(((176.5, -745.5, 158), (186., -765., 158), (166.6, -727., 247), (178., -770., 338))):
                bench(p, f'design-bench{k+1}', x, y, gz(p, x, y), 1.9, d, '9a7a55', 3, mat='wood')
            for x, y in ((183.5, -746.), (190., -768.), (163., -716.), (172., -722.)):
                pot(p, x, y, gz(p, x, y), 1.7)
        solid(p, P, -1.8, TOP9)


# ==== STALLS ======================================================================================
# Shop row against the south wall of NLH, at the mapped Om Xerox position, and the Campus Cafe terrace beside the library walk.
# No photo of either was found: the layout is an estimate. Signs use plain descriptive names, no brands.

def kiosk(p, x0, x1, back, front, z, h, wall, sign, fg, bg, counter='8c5a3a', awning='3f7f86', sub=''):
    """Open-fronted stall in a wall frame: counter along the front, sign board, sheet awning. Nobody can walk in; the stock is shallow."""
    p.block([(x0, front), (x1, front), (x1, back), (x0, back)], z-1.2, z+h+.5)
    if p.lod:
        p.box(x0, x1, front, back, z-1., z+h+.45, 'plaster', wall, skip='b')
        p.quad((x0+.15, front-.02, z+1.), (x1-.15, front-.02, z+1.), (x1-.15, front-.02, z+h-.2), (x0+.15, front-.02, z+h-.2), 'paint', '2b2a28')
        p.quad((x0, front-.09, z+h-.2), (x1, front-.09, z+h-.2), (x1, front-.09, z+h+.45), (x0, front-.09, z+h+.45), 'paint', bg)
        return
    t = .13
    for u in (x0, x1-t):
        p.box(u, u+t, front, back, z-1., z+h, 'plaster', wall, skip='bt')
    p.quad((x0+t, back-.06, z), (x1-t, back-.06, z), (x1-t, back-.06, z+h), (x0+t, back-.06, z+h), 'plaster', 'e6e0d2')
    p.quad((x1, back, z-1), (x0, back, z-1), (x0, back, z+h), (x1, back, z+h), 'plaster', wall)
    p.quad((x0+t, front, z), (x1-t, front, z), (x1-t, back, z), (x0+t, back, z), 'floor_tile', 'b9b1a4')
    p.quad((x0, back, z+h-.02), (x1, back, z+h-.02), (x1, front, z+h-.02), (x0, front, z+h-.02), 'plaster', 'dcd6ca')
    p.box(x0+t, x1-t, front+.02, front+.5, z-1., z+.96, 'wood', counter, skip='bt')
    p.box(x0+t, x1-t, front-.06, front+.56, z+.96, z+1.01, 'granite_dark', 'b8b4ae')
    p.box(x0, x1, front-.02, front+.04, z-1., z+.12, 'concrete', 'a9a296', skip='bn')
    p.box(x0-.06, x1+.06, front-.1, front+.08, z+h-.22, z+h+.45, 'paint', bg)
    p.box(x0-.09, x1+.09, front-.12, front-.1, z+h+.42, z+h+.47, 'metal', 'c9ccce')
    p.sign(sign, (x0+x1)/2, front-.115, z+h+.12, (x1-x0)*.94, .5, 'board', fg, bg, sub=sub)
    p.face([(x0-.1, front+.08, z+h+.42), (x1+.1, front+.08, z+h+.42), (x1+.1, back, z+h+.3), (x0-.1, back, z+h+.3)], 'sheet_metal', 'b9bdbb')
    for d, q in ((0, 1), (-.03, -1)):                                        # awning
        f = [(x0-.1, front-1.35, z+h-.62+d), (x1+.1, front-1.35, z+h-.62+d), (x1+.1, front-.1, z+h-.2+d), (x0-.1, front-.1, z+h-.2+d)]
        p.face(f[::q], 'sheet_metal', awning)
    p.box(x0-.1, x1+.1, front-1.37, front-1.33, z+h-.78, z+h-.6, 'sheet_metal', awning, skip='')
    for u in (x0+.1, (x0+x1)/2, x1-.1):
        p.tube([(u, front-.05, z+h-.75), (u, front-1.3, z+h-.66)], .018, 'metal', '7d8283', 5)
    tubelight(p, (x0+x1)/2, (front+back)/2, z+h-.04)


def reams(p, x0, x1, y, z, rows, seed, cols=('f2f0ea', 'dfe6ee', '7a9cc0', 'c9b27a', 'b45e4a', '6f9a72')):
    """Shelves of paper reams, files and boxes against a back wall."""
    rnd = random.Random(seed)
    for r in range(rows):
        h = z+.25+r*.42
        p.box(x0, x1, y-.34, y, h-.03, h, 'wood', '9c7a55', skip='n')
        x = x0+.04
        while x < x1-.12:
            w = rnd.uniform(.1, .32)
            if x+w > x1:
                break
            p.box(x, x+w-.012, y-.3, y-.02, h, h+rnd.uniform(.16, .34), 'paint', rnd.choice(cols), skip='nb')
            x += w


def copier(p, x, y, z, tint='dfe0db'):
    p.box(x-.31, x+.31, y-.33, y+.33, z, z+.86, 'paint', tint, skip='b')
    p.box(x-.33, x+.33, y-.35, y+.35, z+.9, z+1.03, 'paint', '3c4146')
    p.box(x-.3, x+.12, y-.3, y+.3, z+1.03, z+1.1, 'paint', tint)
    for k in range(3):
        p.box(x-.29, x+.29, y-.345, y-.33, z+.1+k*.22, z+.28+k*.22, 'paint', 'c5c7c3', skip='n')
    p.box(x+.15, x+.31, y-.42, y-.34, z+1.0, z+1.06, 'paint', '2a4a6a')
    p.box(x-.55, x-.31, y-.2, y+.2, z+.62, z+.64, 'paint', 'c5c7c3')
    p.box(x-.52, x-.34, y-.14, y+.14, z+.64, z+.67, 'paint', 'fbfaf5', skip='b')


def stool9(p, id, x, y, z, tint='b8322c', deg=-90.):
    """Moulded plastic stool with a seat spot."""
    if p.lod == 0:
        p.lathe([(.19, z), (.15, z+.42), (.165, z+.44), (.16, z+.46), (0, z+.455)], 'paint', tint, 12, x, y)
    p.spot(id, 'seat', x, y, z+.46, deg=deg)


def chair9(p, id, x, y, z, deg, tint='3b4a4f'):
    """Light metal cafe chair. The sitter faces local -y."""
    with p.at(x, y, z, deg):
        if p.lod == 0:
            p.box(-.21, .21, -.21, .21, .43, .46, 'wood', 'c08d5a')
            p.box(-.21, .21, .19, .215, .62, .84, 'wood', 'c08d5a')
            for u in (-.19, .19):
                p.tube([(u, -.19, 0), (u, -.19, .43)], .014, 'metal', tint, 5)
                p.tube([(u, .19, 0), (u, .21, .84)], .014, 'metal', tint, 5)
        p.spot(id, 'seat', 0, 0, .46)


def table9(p, x, y, z, r=.42, h=.74, tint='d9d2c4', shade=None):
    """Round table on one leg, with a parasol through it when shade is a tint."""
    p.block(Point(x, y).buffer(r*.8, 2), z, z+h)
    if p.lod == 2:
        return
    p.cyl(x, y, z+h-.035, z+h, r, 'granite', tint, 18)
    p.cyl(x, y, z, z+h-.03, .035, 'metal', '4a5052', 8, caps=False)
    p.cyl(x, y, z, z+.03, .24, 'metal', '4a5052', 14)
    if shade:
        p.cyl(x, y, z+h, z+2.75, .022, 'metal', 'd6d8d6', 6, caps=False)
        for k in range(8):
            a, b = 2*pi*k/8, 2*pi*(k+1)/8
            A, B = (x+1.3*cos(a), y+1.3*sin(a), z+2.18), (x+1.3*cos(b), y+1.3*sin(b), z+2.18)
            t = shade if k % 2 else 'f1ece0'
            p.face([A, B, (x, y, z+2.72)], 'fabric', t)
            p.face([(x, y, z+2.69), (B[0], B[1], B[2]-.03), (A[0], A[1], A[2]-.03)], 'fabric', mix(t, '6b6258', .35))
            p.face([(*A[:2], A[2]-.16), (*B[:2], B[2]-.16), B, A], 'fabric', t)


S0 = lambda: (NL[5], NL[6])                                                 # south wall of NLH, west to east


@piece('stall-row', shift(NL[5], NL[6], 11., 3.), ranges=(90, 260, 700))
def stall_row(p, lod):
    """Two photocopy shops and a noodle stall under one line of awnings, with stools in front."""
    with campus(p):
        a, b = S0()
        back, front = -.45, -3.05
        with p.along(a, b):
            z = max(gz(p, *shift(a, b, s, 3.1)) for s in (2.4, 11, 19))+.14
            H = 2.75
            kiosk(p, 2.4, 7.9, back, front, z, H, 'e8dfc9', 'OM PHOTOCOPY', 'ffffff', '1f4f86', sub='print  scan  binding  stationery')
            kiosk(p, 8.2, 13.2, back, front, z, H, 'dfe4dc', 'CLASSIC PHOTOCOPY', '1d2a20', 'e9c343', counter='6f7d74', awning='4d7a4f', sub='project reports and spiral binding')
            kiosk(p, 13.5, 18.6, back, front, z, H, 'ecdcc0', 'HOT NOODLES', 'fff3d2', 'a8322a', counter='b9bcbc', awning='b0563a', sub='chai  omelette  bread toast')
            g = lambda x, y: gz(p, *shift(a, b, x, -y))
            for id, x, t in (('omxerox-counter', 5.1, 'Om Xerox: print and photocopy'), ('classicxerox-counter', 10.7, 'Classic Xerox: print and binding'), ('maggi-counter', 16., 'Maggi stall')):
                p.spot(id, 'shop', x, front-.62, g(x, front-.62), 90, label=t)
            if lod == 0:
                for x in (3.4, 5.9):
                    copier(p, x, -1.5, z)
                copier(p, 9.3, -1.5, z, 'd3d6d8'); copier(p, 12., -1.5, z, 'd3d6d8')
                reams(p, 2.7, 7.6, back-.07, z+1., 3, 5); reams(p, 8.5, 12.9, back-.07, z+1., 3, 8)
                for x0, x1, s in ((2.7, 4.2, 3), (8.5, 9.8, 4)):             # stationery hanging over the counter
                    rnd = random.Random(s)
                    p.tube([(x0, front+.3, z+2.3), (x1, front+.3, z+2.3)], .01, 'metal', '8b8f90', 4)
                    for k in range(int((x1-x0)/.16)):
                        u = x0+.08+k*.16
                        p.quad((u-.05, front+.3, z+1.85), (u+.05, front+.3, z+1.85), (u+.05, front+.3, z+2.28), (u-.05, front+.3, z+2.28), 'paint', rnd.choice(('d9533f', '3f7fb8', 'e2b93c', '5aa06a', 'c9c4b8')))
                for x in (6.6, 11.):                                         # screen, keyboard, a pile of printouts
                    p.box(x-.25, x+.25, front+.32, front+.35, z+1.12, z+1.44, 'paint', '1c1f22')
                    p.box(x-.06, x+.06, front+.3, front+.4, z+1.01, z+1.13, 'paint', '2c3034', skip='b')
                    p.box(x+.45, x+.67, front+.1, front+.4, z+1.01, z+1.14, 'paint', 'f8f6ef', skip='b')
                # noodle stall: hob, pan, kettle, egg trays, packets, water can
                c = z+1.01
                p.box(14.1, 15.1, front+.05, front+.5, c, c+.1, 'metal', 'b4b8b8', skip='b')
                p.cyl(14.38, front+.27, c+.1, c+.14, .19, 'metal', '35383a', 16)
                p.lathe([(.1, c+.12), (.17, c+.15), (.19, c+.27), (.175, c+.27), (.1, c+.17), (0, c+.17)], 'metal', 'c9cdcd', 16, 14.85, front+.27)
                p.lathe([(.11, c), (.13, c+.12), (.07, c+.24), (.03, c+.27), (0, c+.27)], 'metal', 'd6d9d9', 14, 15.45, front+.3)
                for k in range(4):
                    p.box(17.55, 17.85, front+.1, front+.4, c+k*.05, c+.03+k*.05, 'fabric', 'b9a58a', skip='b')
                    for j in range(9) if k == 3 else ():
                        p.lathe([(.022, c+.18), (.026, c+.2), (.0, c+.235)], 'paint', 'efe0cb', 6, 17.6+(j % 3)*.1, front+.15+(j//3)*.1)
                rnd = random.Random(12)
                for r in range(3):                                           # shelves of packets and jars
                    h = z+1.05+r*.42
                    p.box(13.8, 18.3, back-.34, back-.06, h-.03, h, 'metal', 'a9adad', skip='n')
                    for k in range(24):
                        u = 13.85+k*.185
                        p.box(u, u+.16, back-.32, back-.1, h, h+rnd.uniform(.14, .3), 'paint', rnd.choice(('e7b92c', 'e7b92c', 'd8462f', 'e9dfc8', '4f8a5a')), skip='nb')
                p.lathe([(.14, z), (.14, z+.36), (.05, z+.44), (.05, z+.5), (0, z+.5)], 'glass', '6fa3c4', 14, 18.1, front+1.2)
                p.sign('MENU', 13.85, front-.13, z+1.62, .62, .85, 'board', 'f4ead0', '2c3a33', sub='Masala noodles 40\nEgg noodles 55\nCheese noodles 60\nChai 15')
                p.box(18.9, 19.3, -.95, -.55, g(19.1, -.8), g(19.1, -.8)+.62, 'paint', '2f6f4a')      # bin
            p.block([(18.9, -.95), (19.3, -.95), (19.3, -.55), (18.9, -.55)], -1, .8)
            for k, (x, y) in enumerate(((14.6, -5.5), (17.7, -5.7))):
                h = g(x, y)
                table9(p, x, y, h, .4, .74, 'c9cdcd')
                for j, t in enumerate((20, 140, 260)):
                    q = (x+.78*cos(radians(t)), y+.78*sin(radians(t)))
                    stool9(p, f'maggi-seat-{k*3+j+1}', *q, g(*q), ('b8322c', '2f6fb0', 'e0b43a')[(j+k) % 3], t+180)
            for k, x in enumerate((21.2, 23.6)):
                bench(p, f'stall-bench{k+1}', x, -.62, g(x, -.62), 1.9, 0, 'b9b2a4', 3, mat='concrete')
            if lod == 0:
                for k, t in enumerate(('2f6fb0', '3a3d42')):
                    bicycle(p, 1.3-k*.55, -2.2, g(1.3-k*.55, -2.2), 88, t)


@piece('campus-cafe', shift(NL[5], NL[6], 58.5, 3.), ranges=(90, 260, 700))
def campus_cafe(p, lod):
    """Cafe counter against NLH beside the library walk, with a raised terrace, parasols and planters."""
    with campus(p):
        a, b = S0()
        z, x0, x1, y1 = .25, 53.2, 65.2, -5.9
        g = lambda x, y: gz(p, *shift(a, b, x, -y))
        with p.along(a, b):
            lo = min(g(x, y1) for x in (x0, 59, x1))-.6
            p.box(x0, x1, y1, 0, lo, z, 'stone_wall', 'c9b49f', skip='nbt')
            p.flat(Polygon([(x0, y1), (x1, y1), (x1, 0), (x0, 0)]), z, 'granite', 'd9cfbe')
            p.walk([(x0, y1), (x1, y1), (x1, 0), (x0, 0)], z)
            p.block([(x0+.1, y1+.1), (x1, y1+.1), (x1, 0), (x0+.1, 0)], lo, z-.02)
            kiosk(p, 55.8, 62.6, -.4, -2.7, z, 2.75, 'e4d3b8', 'CAMPUS CAFE', 'f6ead2', '3b2a20', counter='6a4a34', awning='7a4a2c', sub='coffee  snacks  juices')
            p.spot('cafe-counter', 'shop', 58.6, -3.35, z, 90, label='Campus Cafe')
            # steps in the middle of the front
            s0, s1 = 57.9, 60.3
            n = max(1, ceil((z-g(59.1, y1-.9))/.16))
            with p.at(0, y1-n*.3, z-n*(z-g(59.1, y1-.9))/n):
                p.stairs(s0, s1, 0, 0, n, (z-g(59.1, y1-.9))/n, .3, 'granite', 'cbbfae')
            runs = [((x0, y1), (s0-.1, y1)), ((s1+.1, y1), (x1, y1)), ((x1, y1), (x1, -.1)), ((x0, y1), (x0, -2.6))]
            for i, (u, v) in enumerate(runs):                                # planter boxes and rail round the open edges
                L = dist(u, v)
                f = (u, v) if i < 3 else (v, u)
                with p.along(*f):
                    p.box(0, L, 0, .42, z, z+.5, 'plaster', 'b86a4c', skip='b')
                    p.block([(0, 0), (L, 0), (L, .42), (0, .42)], lo, z+.95)
                    if lod == 0:
                        p.box(.05, L-.05, .05, .37, z+.5, z+.51, 'forest_floor', 'c9b8a0', skip='nsewb')
                        rnd = random.Random(i)
                        for k in range(int(L/.32)):
                            pot_bush(p, .2+k*.32, .21+rnd.uniform(-.06, .06), z+.42, rnd.uniform(.5, .72), rnd.choice(('5f8a3a', '4f7d34', '7a9a45')))
                    elif lod == 1:
                        p.box(.05, L-.05, .05, .37, z+.5, z+.85, 'grass', '9dbb6a', skip='b')
            for k, (x, y, t) in enumerate(((54.9, -4.1, 'b5543a'), (57., -4.6, '3f6f5a'), (61.4, -4.5, 'b5543a'), (63.7, -3.3, '3f6f5a'))):
                table9(p, x, y, z, .4, .74, 'e6dfd0', t)
                for j, d in enumerate((35, 155, 275) if k != 1 else (90, 200, 330)):
                    q = (x+.8*cos(radians(d)), y+.8*sin(radians(d)))
                    chair9(p, f'cafe-seat-{k*3+j+1}', *q, z, d-90)
            if lod == 0:                                                     # counter goods
                c, f = z+1.01, -2.7
                p.box(56.1, 57.6, f+.05, f+.5, c, c+.06, 'wood', '6a4a34', skip='b')
                for q in ([(56.1, f+.05, c+.06), (57.6, f+.05, c+.06), (57.6, f+.2, c+.5), (56.1, f+.2, c+.5)], [(56.1, f+.2, c+.5), (57.6, f+.2, c+.5), (57.6, f+.5, c+.5), (56.1, f+.5, c+.5)]):
                    p.face(q, 'glass', 'a9bcc0', 60)
                rnd = random.Random(4)
                for k in range(10):
                    p.lathe([(.05, c+.07), (.06, c+.1), (.0, c+.14)], 'paint', rnd.choice(('c98a45', 'a7622f', 'e2c08a')), 8, 56.2+k*.145, f+.25)
                p.box(61.2, 61.75, f+.08, f+.5, c, c+.45, 'metal', 'b9bdbd', skip='b')                # coffee machine
                p.box(61.26, 61.69, f+.06, f+.08, c+.28, c+.4, 'paint', '23282b')
                for k in range(3):
                    p.cyl(60.3+k*.12, f+.25, c, c+.09+k*.05, .042, 'paint', 'f2ede2', 10)
                p.box(61.7, 62.4, -1.1, -.5, z, z+1.95, 'paint', 'c9ced0', skip='b')                   # drinks fridge
                p.face([(61.76, -1.11, z+.15), (62.34, -1.11, z+.15), (62.34, -1.11, z+1.8), (61.76, -1.11, z+1.8)], 'glass', '5f7f8c', 60)
                reams(p, 56.1, 61.5, -.47, z+1., 3, 17, ('e9dfc8', 'b5794a', '7a4a2c', 'd6b36a', '4f7a5a', 'f2ede2'))
                p.sign('TODAY', 63.35, -.42, z+1.75, 1., 1.2, 'board', 'f4ead0', '26332d', sub='Filter coffee 20\nCold coffee 50\nVeg puff 25\nSandwich 45')
                p.light(59.1, -4., z+2.4, 'tube', 'ffe2b8', 1.)
