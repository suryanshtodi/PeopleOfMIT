"""Food courts, messes, canteens and kiosks. Outsides only: every building is closed, counters are used from outside.

Footprints come from place.py, except where a newer survey disagrees (Ananya, Ashraya and Apoorva, see their notes).
"""
from math import atan2, ceil, cos, degrees, hypot, pi, radians, sin
from random import Random
import shapely as sh
from shapely.geometry import LineString, Point, Polygon, box as rect2
import place
from build import piece
from kit import lerp
from plaza import BRICK, CREAM, GOODS, IRON, STEEL, W, bin_, blend, mix, noise, post_lamp, poster, pot, real, shelf, shrub, shutter, stool, streak, tube

STAIN, PINK, PEACH = '565148', 'eeab9c', 'e2b197'
GRANITE, STEELD = 'b9b3a8', '8d9396'


# ---- helpers ----
def unit3(a, b, c):
    u, v = [b[i]-a[i] for i in range(3)], [c[i]-a[i] for i in range(3)]
    return u[1]*v[2]-u[2]*v[1], u[2]*v[0]-u[0]*v[2], u[0]*v[1]-u[1]*v[0]


def toward(p, pts, want, mat, tint, **kw):
    """Face wound so that its front looks along `want`."""
    n = unit3(*pts[:3])
    p.face(pts if sum(a*b for a, b in zip(n, want)) >= 0 else pts[::-1], mat, tint, **kw)


def curtain(p, x0, x1, z0, z1, cols, rows, tint, y=0., joint='20272c', strips=(), pale='b7cedb', seed=1, bar=.05):
    """Flush curtain wall on a wall frame: seeded panes and thin proud joints."""
    rnd = Random(seed)
    w, h = (x1-x0)/cols, (z1-z0)/rows
    if p.lod == 2:
        p.face([(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], 'glass', tint)
        return
    for c in range(cols):
        for r in range(rows if p.lod == 0 else 1):
            a, b = x0+c*w, z0+r*h
            t = b+(h if p.lod == 0 else z1-z0)
            p.face([(a, y, b), (a+w, y, b), (a+w, y, t), (a, y, t)], 'glass', mix(pale if c in strips else tint, 'ffffff' if rnd.random() < .5 else '000000', rnd.random()*.08), a=rnd.randrange(255))
    if p.lod == 0:
        for c in range(cols+1):
            x = min(max(x0+c*w, x0+bar/2), x1-bar/2)
            p.box(x-bar/2, x+bar/2, y-.035, y, z0, z1, 'metal', joint, skip='nbt')
        for r in range(rows+1):
            z = min(max(z0+r*h, z0+bar/2), z1-bar/2)
            p.box(x0, x1, y-.03, y, z-bar/2, z+bar/2, 'metal', joint, skip='new')


def weather(p, x0, x1, z, h, n, base, seed, mat='plaster_old', dark=STAIN, y=-.006, w=.5):
    """A few rain stains below a ledge at height z."""
    if p.lod == 0:
        rnd = Random(seed)
        for _ in range(n):
            streak(p, x0+w+rnd.random()*(x1-x0-2*w), w*(.4+rnd.random()), z, h*(.35+.65*rnd.random()), base, mix(base, dark, .25+.4*rnd.random()), mat, y)


def chair(p, x, y, z, deg, tint, id='', back=True):
    """Moulded plastic chair facing local -y."""
    with p.at(x, y, z, deg):
        if p.lod == 0:
            p.box(-.21, .21, -.2, .2, .42, .45, 'paint', tint)
            if back:
                for a, b, c, d in ((.16, .22, .45, .66), (.22, .27, .66, .86)):
                    p.face([(-.2, a, c), (.2, a, c), (.2, b, d), (-.2, b, d)], 'paint', tint)
                    p.face([(.2, a+.03, c), (-.2, a+.03, c), (-.2, b+.03, d), (.2, b+.03, d)], 'paint', tint)
            for a in (-1, 1):
                for b in (-1, 1):
                    p.box(a*.19-.015, a*.19+.015, b*.18-.015, b*.18+.015, 0, .42, 'metal', STEELD, skip='tb')
        elif p.lod == 1:
            p.box(-.21, .21, -.2, .2, .4, .45, 'paint', tint, skip='b'); p.box(-.2, .2, .18, .22, .45, .86, 'paint', tint, skip='b')
        if id:
            p.spot(id, 'seat', 0, -.02, .45)


def table(p, x, y, z, deg=0., chairs='d9b21c', id='', top='cfc4b2', long=1.2, n=4, deep=.75):
    """Canteen table with chairs on both long sides."""
    with p.at(x, y, z, deg):
        p.box(-long/2, long/2, -deep/2, deep/2, .71, .75, 'marble', top)
        if p.lod == 0:
            for s in (-1, 1) if long > 1.3 else (0,):
                p.box(s*long*.36-.04, s*long*.36+.04, -.04, .04, .03, .71, 'metal', STEELD, skip='tb')
                p.box(s*long*.36-.04, s*long*.36+.04, -deep*.42, deep*.42, 0, .04, 'metal', STEELD, skip='b')
        p.block(rect2(-long/2, -deep/2, long/2, deep/2), 0, .75)
        k = n//2
        for i in range(k):
            a = -long/2+long*(i+.5)/k
            chair(p, a, deep/2+.2, 0, 0, chairs, id and f'{id}{2*i+1}')
            chair(p, a, -deep/2-.2, 0, 180, chairs, id and f'{id}{2*i+2}')


def slab_bench(p, x0, x1, y, z, id='', tint='4a4745', gap=.75, deep=.42):
    """Polished stone bench on two or more piers, sat on facing -y."""
    p.box(x0, x1, y-deep/2, y+deep/2, z+.4, z+.46, 'granite_dark', tint)
    k = max(2, round((x1-x0)/1.8)+1)
    for i in range(k):
        a = x0+.15+(x1-x0-.3)*i/(k-1)
        p.box(a-.08, a+.08, y-deep*.38, y+deep*.38, z-.1, z+.4, 'plaster_old', 'd9d3c3', skip='tb')
    p.block(rect2(x0, y-deep/2+.04, x1, y+deep/2-.04), z, z+.44)
    n = int((x1-x0)/gap)
    for i in range(n) if id else ():
        p.spot(f'{id}-{i+1:02d}', 'seat', x0+(x1-x0)*(i+.5)/n, y, z+.46)


def sinks(p, x0, x1, z, y=0., tiles='8fb7c4'):
    """Hand-wash trough on a wall frame: tiled splashback, steel basin, row of taps."""
    p.box(x0-.1, x1+.1, y-.02, y, z+.2, z+1.75, 'floor_tile', tiles, skip='nb')
    p.box(x0, x1, y-.5, y-.02, z+.72, z+.9, 'metal', 'c7cbcc', skip='nt')
    p.face([(x0, y-.5, z+.9), (x1, y-.5, z+.9), (x1, y-.02, z+.9), (x0, y-.02, z+.9)], 'metal', '9ba1a3')
    for a in (x0+.1, x1-.1):
        p.box(a-.05, a+.05, y-.46, y-.05, z, z+.72, 'floor_tile', 'e4e1d8', skip='tb')
    if p.lod == 0:
        for i in range(max(2, round((x1-x0)/.6))):
            a = x0+.3+(x1-x0-.6)*i/(max(2, round((x1-x0)/.6))-1)
            p.tube([(a, y-.02, z+1.15), (a, y-.2, z+1.18), (a, y-.24, z+1.08)], .018, 'metal', STEEL, 5)
        p.box(x0+.2, x0+.36, y-.1, y-.02, z+1.35, z+1.55, 'paint', 'e9e6dd', skip='n')
    p.block(rect2(x0, y-.5, x1, y), z, z+.9)


def purifier(p, x, y, z):
    """Steel drinking-water dispenser with three taps."""
    p.box(x-.4, x+.4, y-.5, y, z+.12, z+1.45, 'metal', 'c9cdce', skip='n')
    if p.lod == 0:
        p.box(x-.36, x+.36, y-.62, y-.5, z+.72, z+.78, 'metal', '9fa5a7', skip='n')
        for a in (-.22, 0, .22):
            p.box(x+a-.02, x+a+.02, y-.58, y-.5, z+.96, z+1.02, 'paint', '2f64a0' if a < .1 else 'b23a30', skip='n')
        p.box(x-.3, x+.3, y-.505, y-.5, z+1.18, z+1.36, 'paint', '3d7fb5', skip='n')
        for a in (-.34, .34):
            p.box(x+a-.03, x+a+.03, y-.46, y-.04, z, z+.12, 'metal', '55595b', skip='tb')
    p.block(rect2(x-.4, y-.5, x+.4, y), z, z+1.45)


def gas_cage(p, x0, x1, z, y=0., n=4):
    """Mesh cage of cooking-gas cylinders against a wall."""
    d = .75
    for i in range(n) if p.lod < 2 else ():
        a = x0+.25+(x1-x0-.5)*i/max(1, n-1)
        p.lathe([(.16, z+.02), (.17, z+.1), (.17, z+1.0), (.1, z+1.14), (.05, z+1.2)], 'paint', ('b5362b', '3560a0')[i % 3 == 2], 10, a, y-.4)
    if p.lod == 0:
        for a in (x0, (x0+x1)/2, x1):
            p.tube([(a, y-d, z), (a, y-d, z+1.7)], .02, 'metal', '5d6263', 4)
        for h in (.05, .9, 1.7):
            p.tube([(x0, y, z+h), (x0, y-d, z+h), (x1, y-d, z+h), (x1, y, z+h)], .015, 'metal', '5d6263', 4)
        p.face([(x0, y-d, z), (x1, y-d, z), (x1, y-d, z+1.7), (x0, y-d, z+1.7)], 'mesh', '8f9994')
        p.sign('GAS - NO SMOKING', (x0+x1)/2, y-d-.03, z+1.3, .8, .22, fg='ffffff', bg='b5362b')
    p.box(x0-.05, x1+.05, y-d-.1, y, z+1.72, z+1.76, 'sheet_metal', 'a7aaa6', skip='n')
    p.block(rect2(x0, y-d, x1, y), z, z+1.7)


def duct(p, x, z0, z1, y=0., r=.24):
    """Galvanised kitchen exhaust up an outside wall, with a cowl."""
    if p.lod == 2:
        return
    p.tube([(x, y+.2, z0), (x, y-r-.12, z0), (x, y-r-.12, z1)], r, 'metal', 'a9adac', 10)
    p.lathe([(r, z1-.05), (r*1.5, z1+.12), (r*1.5, z1+.2), (0, z1+.42)], 'metal', '9a9e9c', 10, x, y-r-.12)
    if p.lod == 0:
        for k in range(1, 3):
            z = z0+(z1-z0)*k/3
            p.box(x-r-.03, x+r+.03, y-2*r-.15, y, z-.03, z+.03, 'metal', '6d7171', skip='n')


def ac(p, x, z, y=0.):
    p.box(x-.4, x+.4, y-.38, y-.08, z, z+.58, 'metal', 'dedcd3', skip='n')
    if p.lod == 0:
        with p.at(x-.08, y-.385, z+.29):
            p.face([(.22*cos(2*pi*k/12), 0, .22*sin(2*pi*k/12)) for k in range(12)], 'metal', '4c5052')
        for a in (-.3, .3):
            p.box(x+a-.02, x+a+.02, y-.4, y, z-.05, z, 'metal', '6b6f70', skip='n')


def tin_roof(p, x0, x1, y0, y1, z0, z1, tint='8fa39a', posts=0, pt='5b5f60', floor=0., rib=.16, id=None):
    """Corrugated lean-to from the low edge (y0, z0) up to (y1, z1), on `posts` steel posts along the low edge."""
    n = max(1, round((x1-x0)/rib)) if p.lod == 0 else 1
    for s in (1, -1):
        for k in range(n):
            a, b = x0+(x1-x0)*k/n, x0+(x1-x0)*(k+1)/n
            c = .025 if (k % 2 and n > 1) else 0
            e = .025-c if n > 1 else 0
            q = [(a, y0, z0+c), (b, y0, z0+e), (b, y1, z1+e), (a, y1, z1+c)]
            p.face(q if s > 0 else [(v[0], v[1], v[2]-.012) for v in q[::-1]], 'sheet_metal', tint if s > 0 else mix(tint, '3a3d3c', .35))
    if p.lod < 2:
        p.box(x0, x1, y0+.04, y0+.1, z0-.14, z0-.03, 'metal', pt, skip='t')
        for k in range(posts):
            a = x0+.1+(x1-x0-.2)*k/max(1, posts-1)
            p.cyl(a, y0+.1, floor-.3, z0-.05, .045, 'metal', pt, 8, caps=False)
            if p.lod == 0:
                p.box(a-.02, a+.02, y0+.1, y1, z0-.1+.0, z0-.04, 'metal', pt, skip='tn')
            p.block(rect2(a-.07, y0+.03, a+.07, y0+.17), floor-.3, z0)


def counter(p, x0, x1, z, id, label, title, menu, seed=1, tint='d9b21c', top=2.35, y=0., wall=CREAM, look='steel'):
    """Serving hatch in a wall frame. The wall itself must leave the opening x0..x1, z+.95..z+top free, .9 deep."""
    rnd = Random(seed)
    lo, hi, D = z+.95, z+top, y+.9
    if p.lod == 2:
        p.face([(x0, y-.02, lo), (x1, y-.02, lo), (x1, y-.02, hi), (x0, y-.02, hi)], 'glass', '3a3f42')
        return
    p.box(x0, x1, y, D, lo, hi, 'plaster', 'e9e3d2', skip='nesb')
    for x, s in ((x0, 1), (x1, -1)):
        toward(p, [(x, y, lo), (x, D, lo), (x, D, hi), (x, y, hi)], (s, 0, 0), 'plaster', 'd9d3c2')
    p.face([(x0, D, lo), (x1, D, lo), (x1, D, hi), (x0, D, hi)], 'floor_tile', 'e6e4dc')
    toward(p, [(x0, y, hi), (x1, y, hi), (x1, D, hi), (x0, D, hi)], (0, 0, -1), 'plaster', 'd9d3c2')
    p.box(x0-.12, x1+.12, y-.32, D, lo-.06, lo, 'metal' if look == 'steel' else 'granite_dark', 'cfd3d4' if look == 'steel' else '4a4745')
    if p.lod == 0:
        shelf(p, x0+.1, x0+(x1-x0)*.42, D, lo+.35, 2, rnd, .22, .36)
        w = (x1-x0)*.5
        for k in range(max(2, int(w/.42))):                        # steam pans and pots
            a = x1-.3-k*.42
            p.cyl(a, y+.5, lo, lo+.16+.1*(k % 2), .16, 'metal', 'c3c7c9', 10)
            p.cyl(a, y+.5, lo+.16+.1*(k % 2), lo+.18+.1*(k % 2), .17, 'metal', ('a9672c', '7d8f3a', 'c78a2f', 'd9cfae')[(k+seed) % 4], 10)
        p.box(x0+.1, x0+.5, y-.2, y+.12, lo, lo+.28, 'paint', '35393c', skip='b')        # billing machine
        tube(p, (x0+x1)/2, y+.45, hi-.04, min(1.2, (x1-x0)*.6))
        p.sign('MENU', x0+(x1-x0)*.72, D-.02, hi-.42, (x1-x0)*.46, .62, fg='f6f1dd', bg='24302a', sub=menu)
    p.box(x0-.15, x1+.15, y-.06, y, hi, hi+.5, 'paint', tint, skip='n')
    p.sign(title, (x0+x1)/2, y-.075, hi+.25, x1-x0, .42, 'letters', 'ffffff', tint)
    p.box(x0-.2, x1+.2, y-.6, y, hi+.5, hi+.55, 'sheet_metal', mix(tint, '444444', .3), skip='n')
    p.block(rect2(x0, y-.3, x1, D), z, hi)
    p.spot(id, 'shop', (x0+x1)/2, y-.85, z, 90, label=label)


def scooter(p, x, y, z, deg, tint, seed=0):
    """Parked scooter, nose along local -y."""
    with p.at(x, y, z, deg):
        if p.lod == 2:
            return
        if p.lod == 1:
            p.box(-.18, .18, -.75, .75, .2, .8, 'paint', tint, skip='b'); return
        for b in (-.62, .58):
            with p.at(0, b, .23, 0):
                ring = [(.23*cos(2*pi*k/10), .23*sin(2*pi*k/10)) for k in range(10)]
                for s in (-1, 1):
                    q = [(s*.05, u, v) for u, v in ring]
                    toward(p, q, (s, 0, 0), 'paint', '1e2022')
                for (u, v), (u1, v1) in zip(ring, ring[1:]+ring[:1]):
                    toward(p, [(-.05, u, v), (.05, u, v), (.05, u1, v1), (-.05, u1, v1)], (0, u, v), 'paint', '1e2022')
        side = [(-.5, .32), (-.38, .3), (.72, .42), (.8, .62), (.74, .78), (.05, .74), (.0, .42), (-.3, .36)]
        for s in (-1, 1):
            q = [(s*.17, u, v) for u, v in side]
            for t in ((0, 1, 6, 7), (1, 2, 5, 6), (2, 3, 4, 5)):
                toward(p, [q[i] for i in t], (s, 0, 0), 'paint', tint)
        for (u, v), (u1, v1) in zip(side, side[1:]+side[:1]):
            toward(p, [(-.17, u, v), (.17, u, v), (.17, u1, v1), (-.17, u1, v1)], (0, (v1-v), -(u1-u)), 'paint', tint if v > .4 else '2a2c2e')
        p.box(-.15, .15, .02, .76, .78, .86, 'fabric', '1d1e20', skip='b')
        p.box(-.17, .17, -.52, -.44, .3, .92, 'paint', tint)
        p.box(-.08, .08, -.6, -.5, .72, .88, 'paint', 'dfe3e4')
        p.tube([(-.33, -.4, 1.02), (0, -.46, .98), (.33, -.4, 1.02)], .018, 'metal', '2a2c2e', 5)
        p.box(-.02, .02, -.62, -.55, .23, .5, 'metal', '55595b')
        for s in (-1, 1):
            p.tube([(s*.25, -.42, 1.02), (s*.3, -.42, 1.18)], .008, 'metal', '2a2c2e', 4)
            p.box(s*.3-.05, s*.3+.05, -.43, -.41, 1.15, 1.23, 'paint', '2a2c2e')
        p.block(rect2(-.25, -.8, .25, .8), 0, .9)


def tank(p, x, y, z, r=.75, h=1.5, tint='1f2224'):
    p.lathe([(r, z), (r, z+h*.72), (r*.55, z+h*.92), (r*.3, z+h*.92), (r*.3, z+h), (0, z+h)], 'paint', tint, 14, x, y)
    if p.lod == 0:
        for k in range(1, 4):
            p.lathe([(r, z+h*.18*k-.03), (r+.03, z+h*.18*k), (r, z+h*.18*k+.03)], 'paint', mix(tint, 'ffffff', .1), 14, x, y)


def bulkhead(p, x, z, y=0., power=.7):
    """Small round wall lamp."""
    if p.lod == 0:
        with p.at(x, y, z):
            p.box(-.09, .09, -.07, 0, -.09, .09, 'metal', '6b6f70', skip='n')
            p.face([(-.07, -.075, -.07), (.07, -.075, -.07), (.07, -.075, .07), (-.07, -.075, .07)], 'glow', 'fff0cf', a=40)
    p.light(x, y-.3, z, 'wall', 'ffe6bd', power)


# ---- Food Court 1 ----
# Local frame: x along the south face, y up the west face, both from the south-west corner. z is the campus height.
FC1 = (56.7, -7.6, 0, degrees(atan2(12.9, 57.9)))
DEPTH = 54.4
RX, RZ, RA, RB = 4.7, 4.88, 4.7, 4.75             # ring ellipse
T, YARD, POOL, PAD = 1.1, -.5, -.02, -2.65        # terrace, forecourt, shallow basin, natural pad level
EAVE, TOP = 9.22, 9.63
BANDS, _y = [], 0.
for _g in (2.6, 2.6, 2.6, 7.4, 2.6, 2.6, 2.6, 2.6, 0):
    BANDS.append((round(_y, 2), round(_y+3.2, 2)))
    _y += 3.2+_g
LOW, HEAD = -64., 44.


def ell(f, off=0.):
    f = radians(f)
    return RX-(RA-off)*cos(f), RZ+(RB-off)*sin(f)


def ring_tint(y, f):
    """Peach render with black mould: speckled patches on the bulge, long runs, and a dirty crown."""
    up = max(0., min(1., (f+25)/75))
    spot = max(0., noise(y*1.9, f/11, 1.)*.6+noise(y*5.5+40, f/5, 1.)*.55-.62)*2.4
    run = max(0., noise(y*3.7+90, f/70, 1.)-.58)*1.9
    crown = .62*max(0., (f-38)/52)*(.35+.9*noise(y*1.1, f/22+5, 1.))
    base = mix(PEACH, 'f3d0b6', .7*noise(y*.8, f/28+9, 1.))
    return mix(base, STAIN, min(.78, spot*(.35+.65*up)+run*(.3+.5*up)+crown))


def ring_strip(p, y0, y1, f0, f1, cols, rows):
    """Outside skin of the shell between two ring angles, stained per vertex."""
    N = lambda f: (-cos(radians(f)), 0, sin(radians(f)))
    for r in range(rows):
        a, b = f0+(f1-f0)*r/rows, f0+(f1-f0)*(r+1)/rows
        (xa, za), (xb, zb) = ell(a), ell(b)
        for c in range(cols):
            u, v = y0+(y1-y0)*c/cols, y0+(y1-y0)*(c+1)/cols
            q = [(xa, v, za), (xa, u, za), (xb, u, zb), (xb, v, zb)]
            blend(p, q, 'paint', [ring_tint(v, a), ring_tint(u, a), ring_tint(u, b), ring_tint(v, b)], [N(a), N(a), N(b), N(b)],
                  [(-v, radians(a)*4.5), (-u, radians(a)*4.5), (-u, radians(b)*4.5), (-v, radians(b)*4.5)])


@piece('fc1-rings', FC1[:3], ranges=(130, 380, 1500))
def fc1_rings(p, lod):
    real(p)
    ox, oy, _ = p.origin
    with p.at(FC1[0]-ox, FC1[1]-oy, 0, FC1[3]):
        rings(p, lod)


def rings(p, lod):
    th, white = .34, 'f1efe9'
    rows, cols = ((27, 8), (8, 1), (4, 1))[lod]
    lip = [ell(LOW+(HEAD-LOW)*k/rows) for k in range(rows+1)]
    inn = [ell(LOW+(HEAD-LOW)*k/rows, th) for k in range(rows+1)]
    for i, (y0, y1) in enumerate(BANDS):
        ring_strip(p, y0, y1, LOW, HEAD, cols, rows)
        for k in range(rows):
            (a, b), (c, d), (e, f), (g, h) = lip[k], lip[k+1], inn[k], inn[k+1]
            shade = mix('dedbd3', '98958d', .45*noise(i*3.1+k*.4, k, 1.7))
            p.face([(a, y0, b), (e, y0, f), (g, y0, h), (c, y0, d)], 'paint', shade)
            p.face([(e, y1, f), (a, y1, b), (c, y1, d), (g, y1, h)], 'paint', shade)
            toward(p, [(e, y0, f), (e, y1, f), (g, y1, h), (g, y0, h)], (RX-(e+g)/2, 0, RZ-(f+h)/2), 'paint', mix(white, '9a978e', .45*noise(i*2+k*.5, k*.7, 1.3)))
        if lod < 2:
            (a, b), (e, f) = lip[0], inn[0]
            toward(p, [(a, y0, b), (a, y1, b), (e, y1, f), (e, y0, f)], (-.3, 0, -1), 'plaster_old', 'b9a594')
            for y in (y0+.07, y1-.07):                                   # raised joint that carries on over the roof
                n = 18 if lod == 0 else 7
                pts = [ell(LOW+(90-LOW)*k/n, -.05) for k in range(n+1)]+[(7.2, TOP+.05)]
                p.tube([(x, y, z) for x, z in pts], .07, 'paint', 'cf9a7d', 5)
                if lod == 0:
                    p.box(lip[0][0]-.05, lip[0][0]+.09, y-.06, y+.06, lip[0][1]-.32, lip[0][1]+.02, 'metal', '7d4a35', skip='t')
    # continuous crown over the slots
    n = 60 if lod == 0 else 9 if lod == 1 else 1
    r = 7 if lod == 0 else 3 if lod == 1 else 2
    ring_strip(p, 0, DEPTH, HEAD, 90, n*(2 if lod == 0 else 1), r)
    crown = [ell(HEAD+(90-HEAD)*k/r) for k in range(r+1)]
    under = [ell(HEAD+(90-HEAD)*k/r, th) for k in range(r+1)]
    for k in range(r):
        (a, b), (c, d), (e, f), (g, h) = crown[k], crown[k+1], under[k], under[k+1]
        toward(p, [(e, 0, f), (e, DEPTH, f), (g, DEPTH, h), (g, 0, h)], (1, 0, -1), 'plaster', white)
        toward(p, [(a, 0, b), (e, 0, f), (g, 0, h), (c, 0, d)], (0, -1, 0), 'plaster_old', 'd9a083')
        toward(p, [(a, DEPTH, b), (e, DEPTH, f), (g, DEPTH, h), (c, DEPTH, d)], (0, 1, 0), 'plaster_old', 'd9a083')
    for (_, a), (b, _) in zip(BANDS, BANDS[1:]):
        (u, v), (s, t) = crown[0], under[0]
        toward(p, [(u, a, v), (u, b, v), (s, b, t), (s, a, t)], (-.2, 0, -1), 'plaster', 'cfcbc2')
    toward(p, [(under[-1][0], 0, under[-1][1]), (under[-1][0], DEPTH, under[-1][1]), (6, DEPTH, EAVE), (6, 0, EAVE)], (0, 0, -1), 'plaster', white)
    if lod == 0:
        for y0, y1 in BANDS:
            for y in (y0, y1):
                p.tube([(x, y, z) for x, z in under]+[(6, y, EAVE)], .06, 'plaster', white, 5)
            p.box(5.1, 5.35, (y0+y1)/2-.12, (y0+y1)/2+.12, EAVE-.05, EAVE+.02, 'metal', 'e4e4e0', skip='t')
            p.face([(5.13, (y0+y1)/2-.09, EAVE-.055), (5.13, (y0+y1)/2+.09, EAVE-.055), (5.32, (y0+y1)/2+.09, EAVE-.055), (5.32, (y0+y1)/2-.09, EAVE-.055)], 'glow', 'f4f7ff', a=60)
            p.light(4.6, (y0+y1)/2, EAVE-.6, 'flood', 'eef2ff', .6)
    # lilac wall, terrace and basin
    gap = (48.7, 51.1)                                     # the slot that carries the steps
    wall = [(0, gap[0]), (gap[1], DEPTH)]
    for a, b in wall:
        p.face([(2.7, b, POOL-.1), (2.7, a, POOL-.1), (2.7, a, T), (2.7, b, T)], 'floor_tile', 'b3b3cb')
        if lod == 0:
            p.box(2.62, 2.95, a, b, T-.06, T+.03, 'granite', 'aca79c', skip='e')
            for k in range(int((b-a)/2.9)):                       # damp under the bands
                y = a+1.2+k*2.9
                blend(p, [(2.69, y+.8, POOL), (2.69, y-.8, POOL), (2.69, y-.6, T-.1), (2.69, y+.5, T-.1)], 'floor_tile', ['8f90a4', '7c7d8c', 'b3b3cb', 'b3b3cb'])
        p.rail([(3.02, a+.1, T), (3.02, b-.1, T)], 1.0, STEEL, 1.5, 3)
    p.flat(rect2(2.7, 0, 5.6, DEPTH), T, 'floor_tile', 'b9b2a4')
    p.walk([(2.7, 0), (5.6, 0), (5.6, DEPTH), (2.7, DEPTH)], T)
    for a, b in wall:
        x0, x1 = -4.6, 2.7
        lo, hi = (a, b-.3) if a == 0 else (a+.3, b)
        p.flat(rect2(x0, lo, x1, hi), POOL, 'floor_tile', '8e9298')
        p.walk([(x0, lo), (x1, lo), (x1, hi), (x0, hi)], POOL)
        edge = sh.difference(rect2(x0-.34, a, x1, b), rect2(x0, lo+(.34 if a == 0 else 0), x1+1, hi-(0 if a == 0 else .34)))
        p.prism(edge, PAD-.4, POOL+.12, 'plaster_old', 'd8cfbd', top=('granite', 'c2bcb0'))
        if a == 0:
            p.face([(x0-.34, -.01, PAD-.4), (2.72, -.01, PAD-.4), (2.72, -.01, POOL+.12), (x0-.34, -.01, POOL+.12)], 'plaster_old', PINK)
        for q in ([(x0-.34, a), (x0, a), (x0, b), (x0-.34, b)],):
            p.block(Polygon(q), YARD-2, POOL+.1)
        m = int((b-a)/2.7)
        for k in range(m):
            with p.at(x0-.17, a+(b-a)*(k+.5)/m, 0, 270):
                p.spot(f'fc1-edge-{"a" if a == 0 else "b"}{k+1:02d}', 'seat', 0, 0, POOL+.12)
    p.block(rect2(-4.94, 0, 2.7, gap[0]), YARD-3, POOL-.02); p.block(rect2(-4.94, gap[1], 2.7, DEPTH), YARD-3, POOL-.02)
    p.block(rect2(.95, 0, 2.95, gap[0]), POOL, 2.1); p.block(rect2(.95, gap[1], 2.95, DEPTH), POOL, 2.1)
    # steps through the last slot but one
    with p.at(-.3, gap[0], 0, -90):
        p.stairs(-(gap[1]-gap[0]), 0, 0, YARD, 10, .16, .3, 'granite', 'a59c90')
    p.flat(rect2(-4.94, gap[0]-.3, -.3, gap[1]+.3), YARD+.005, 'paver_grey', 'c9c0b2')
    for y in (gap[0]+.08, gap[1]-.08):
        p.box(-.3, 2.7, y-.12, y+.12, YARD-.3, YARD+.02, 'concrete', 'b9b2a4', skip='b')
        p.rail([(-.3, y, YARD), (2.7, y, T), (3.02, y, T)], .95, STEEL, 1.4, 2)
    yard(p, lod)


def yard(p, lod):
    """Paved forecourt between the lawn strip and the basin, level with the lawn's edge."""
    c = Point(-53.7, 19.75)
    ground = rect2(-16, -1., -4.94, 54.7).difference(c.buffer(44.6, quad_segs=48 if lod == 0 else 12))
    ground = max(sh.get_parts(ground), key=lambda g: g.area).union(rect2(-4.95, 48.4, -.3, 51.4))
    if lod < 2:
        p.prism(ground, PAD-.6, YARD, 'stone_wall', 'd9cfc4', top=False)
    n = 14 if lod == 0 else 5 if lod == 1 else 1
    for k in range(n):                                           # strips keep the walk pieces simple and carry worn colour
        a, b = -1+55.7*k/n, -1+55.7*(k+1)/n
        s = ground.intersection(rect2(-20, a, 0, b))
        p.flat(s, YARD, 'paver_grey', mix('a8947f', '85776a', .8*noise(k, 4, 1.3)))
        for g in sh.get_parts(s):
            if g.geom_type == 'Polygon':
                p.walk(sh.orient_polygons(g.simplify(.02)), YARD)
    p.block(ground.simplify(.05), PAD-1, YARD-.03)
    if lod == 0:
        west = [q for q in ground.exterior.coords if abs(Point(q).distance(c)-44.6) < .05]
        for a, b in zip(west, west[1:]):
            if hypot(a[0]-b[0], a[1]-b[1]) < 3:
                p.prism(LineString([a, b]).buffer(.09, cap_style='flat'), YARD-.3, YARD+.05, 'concrete', 'c4beb0')
    p.rail([(-16, 54.6, YARD), (-5, 54.6, YARD)], 1., STEEL, 1.6, 2)
    p.block_line((-5, 54.6), (-5, 54.4), .1, YARD, YARD+1)
    nw = [q for q in ground.exterior.coords if abs(q[0]+16) < .01]
    if len(nw) > 1:
        p.rail([(-15.95, min(q[1] for q in nw)+.6, YARD), (-15.95, 54.6, YARD)], 1., STEEL, 1.6, 2)
    p.rail([(-7.4, -.95, YARD), (-4.9, -.95, YARD), (-4.9, 0, YARD)], 1., STEEL, 1.3, 2)
    with p.at(-7.5, -1, 0, 180):
        p.stairs(0, 4.2, 0, YARD-.48, 3, .16, .32, 'granite', 'a59c90', collide=False)
        p.walk([(0, -.1), (4.2, -.1), (4.2, .96), (0, .96)][::1], [YARD-.48, YARD-.48, YARD, YARD])
    for x, y in ((-7.2, 8), (-7.2, 22), (-7.4, 36), (-8.4, 47)):
        with p.at(x, y):
            post_lamp(p, 0, 0, YARD, 4.6)
    for k, (x, y) in enumerate(((-6, 3), (-6, 15), (-6, 29.5), (-6, 42), (-5.4, 47.6), (-5.4, 52))):
        pot(p, x, y, YARD, 30+k, .3)
    # name board on two posts
    with p.at(-8.6, 25, YARD, -90):
        if lod < 2:
            for x in (-1.05, 1.05):
                p.box(x-.05, x+.05, -.05, .05, -.6, 2.35, 'metal', '6a4630')
            p.box(-1.25, 1.25, -.09, -.03, 1.25, 2.4, 'paint', '6e3f28')
            p.box(-1.25, 1.25, .03, .06, 1.25, 2.4, 'paint', '6e3f28')
        p.sign('MIT FOOD COURT - 1', 0, -.1, 1.82, 2.4, 1., fg='f6f1e6', bg='6e3f28')
        p.block(rect2(-1.2, -.12, 1.2, .1), 0, 2.4)
    for k, (x, y, d) in enumerate(((-13.6, 43.4, 60), (-14.4, 44.4, 55), (-13.2, 48.8, 100))):
        scooter(p, x, y, YARD, d, ('2f3a55', '8a2f2c', 'd9d6cc')[k])
    if lod == 0:
        with p.at(-5.5, 33, YARD, -90):
            bin_(p, 0, 0, 0); bin_(p, .75, 0, 0)


def recess_front(p, kind, x0, x1, y, z, h, seed):
    """Closed or glazed shop front inside the south recess."""
    w = x1-x0
    if kind == 'shutter':
        shutter(p, x0+.12, x1-.12, y, z, z+h-.45, 'a4a199')
    else:
        p.face([(x0+.1, y, z+.1), (x1-.1, y, z+.1), (x1-.1, y, z+h-.45), (x0+.1, y, z+h-.45)], 'glass', '53666d', a=60+seed)
        if p.lod == 0:
            for k in range(4):
                a = x0+.1+(w-.2)*k/3
                p.box(a-.03, a+.03, y-.05, y, z, z+h-.45, 'metal', 'c9cccd', skip='nb')
            p.box(x0+.1, x1-.1, y-.05, y, z+2.05, z+2.1, 'metal', 'c9cccd', skip='n')
            p.box(x0+w*.5-.02, x0+w*.5+.02, y-.1, y-.05, z+.95, z+1.35, 'metal', STEEL, skip='n')
            for k in range(3):
                poster(p, x0+w*(.2+.3*k), y-.01, z+.9, .5, .7, seed+k)
    p.box(x0, x1, y-.08, y+.02, z+h-.45, z+h, 'plaster', 'efe2c4', skip='n')


@piece('fc1', FC1[:3], ranges=(130, 380, 1500))
def fc1(p, lod):
    real(p)
    ox, oy, _ = p.origin
    with p.at(FC1[0]-ox, FC1[1]-oy, 0, FC1[3]):
        fc1_shell(p, lod)


def fc1_shell(p, lod):
    XE, YN, SPLIT, GY, WY = 58., 53.4, 37., 3.4, 2.
    BLUE, DARK = '86a3bf', '22303d'
    base, floor = PAD-3, PAD+.05
    walls = 'plaster_old'
    # --- south: salmon wall, shop recess, ledge with a rail, glass box above
    rec, X0 = (5., 22.) if lod < 2 else (5., 5.), 2.3
    lint = .5
    for a, b, lo, hi in ((X0, rec[0], base, T+.35), (*rec, lint, T+.35), (rec[1], SPLIT, base, T+.35), (SPLIT, XE, base-2, 4.5)):
        if b > a:
            p.face([(a, WY, lo), (b, WY, lo), (b, WY, hi), (a, WY, hi)], walls, PINK)
    p.face([(X0, 3.2, base), (X0, WY, base), (X0, WY, T+.35), (X0, 3.2, T+.35)], walls, PINK)
    p.box(X0-.1, 3.7, WY-.12, WY+.75, base, T+1.05, walls, PINK, skip='b', top=('plaster', 'd9917f'))         # corner pier
    p.box(3.7, SPLIT, WY, WY+.14, T, T+.35, walls, PINK, skip='sb', top=('plaster', 'e8b3a4'))
    p.flat(rect2(X0, WY, SPLIT, GY), T, 'floor_tile', 'b9b2a4')
    p.walk([(X0, WY), (SPLIT, WY), (SPLIT, GY), (X0, GY)], T)
    p.rail([(3.7, WY+.07, T+.35), (SPLIT, WY+.07, T+.35)], .75, STEEL, 1.5, 2)
    p.block(rect2(X0-.1, WY-.12, SPLIT, WY+.14), T-.1, T+1.1); p.block(rect2(X0-.1, WY, 3.7, WY+.75), T-.1, T+1.1)
    if lod < 2:
        d = 4.6
        p.face([(rec[0], d, base), (rec[1], d, base), (rec[1], d, lint+.05), (rec[0], d, lint+.05)], 'plaster', 'efe2c4')
        p.face([(rec[0], WY, base), (rec[0], d, base), (rec[0], d, lint), (rec[0], WY, lint)], walls, 'e8b6a6')
        p.face([(rec[1], d, base), (rec[1], WY, base), (rec[1], WY, lint), (rec[1], d, lint)], walls, 'e8b6a6')
        toward(p, [(rec[0], WY, lint), (rec[1], WY, lint), (rec[1], d, lint), (rec[0], d, lint)], (0, 0, -1), 'plaster', 'e6dcc4')
        p.box(*rec, WY-.06, WY+.1, lint-.18, lint, 'plaster', 'f3e9cd', skip='t')
        p.flat(rect2(rec[0], WY, rec[1], d), floor, 'floor_tile', 'b7a894')
        h = lint-floor
        kinds = (('shutter', 5.2, 8.0), ('shop', 8.2, 12.6), ('shutter', 12.8, 16.2), ('atm', 16.4, 18.8), ('shutter', 19., 21.8))
        for k, (kind, a, b) in enumerate(kinds):
            recess_front(p, kind, a, b, d-.03, floor, h, 11+k)
            if lod == 0:
                p.box(b+.02, b+.18, d-.16, d, floor, lint, 'plaster', 'f0e6cf', skip='nt')
        for x in (9.6, 16.3):
            p.box(x-.18, x+.18, WY+.1, WY+.46, floor-.1, lint, 'plaster', 'f3ecd9', skip='tb')
            p.block(rect2(x-.18, WY+.1, x+.18, WY+.46), floor, lint)
        for x in (7, 12, 18.5):
            tube(p, x, 3.2, lint-.02)
            p.light(x, 3, lint-.2, 'tube', 'f1f5ff', .9)
    p.walk([(rec[0], WY), (rec[1], WY), (rec[1], 4.6), (rec[0], 4.6)], floor)
    for k, word in enumerate(('CAMPUS', 'SHOPPING')):
        p.sign(word, 7.3, WY-.03, 1.19-.42*k, 1.6+.5*k, .36, 'letters', 'fbf9f4', 'b8b2ab')
    if lod < 2:
        p.box(6.1, 8.5, WY-.02, WY, .52, 1.43, 'plaster', 'b8b0a8', skip='n')
        p.box(9., 11.6, WY-.16, WY, .42, 1.62, 'paint', '17181a', skip='n'); p.box(11.6, 13.7, WY-.16, WY, .42, 1.62, 'paint', 'e9e5da', skip='n')
        p.box(17., 19.4, WY-.16, WY, .5, 1.4, 'paint', '234a9a', skip='n')
    p.sign('SPORTSWEAR', 10.3, WY-.17, 1.02, 2.4, .9, fg='f2f2f0', bg='17181a')
    p.sign('FACTORY PRICES', 12.65, WY-.17, 1.02, 1.8, .5, fg='3a3a3a', bg='e9e5da')
    p.sign('ATM', 18.2, WY-.17, .95, 2., .75, fg='ffffff', bg='234a9a', sub='24 HOURS')
    p.spot('fc1-sportswear', 'shop', 10.4, 3.6, floor, 90, label='Sportswear')
    p.spot('fc1-atm', 'info', 17.6, 3.7, floor, 90, name='ATM')
    with p.at(0, GY):
        n = 21
        strips = [k for k in range(n) if k % 5 == 0]
        curtain(p, 5.5, SPLIT, T, EAVE, n, 5, BLUE, strips=strips, seed=3)
        if lod == 0:                                              # one sash propped open
            x = 5.5+(SPLIT-5.5)*7/n
            w = (SPLIT-5.5)/n
            toward(p, [(x, -.5, T+.3), (x+w, -.5, T+.3), (x+w, -.02, T+1.5), (x, -.02, T+1.5)], (0, -1, .4), 'glass', 'a9c0d4', a=90)
        with p.at(0, WY+.4-GY):
            m = 13
            p.box(SPLIT, XE, -.55, .2, 4.35, 4.6, 'plaster', 'efece4', skip='nb')
            curtain(p, SPLIT, XE, 4.6, EAVE, m, 3, BLUE, strips=[k for k in range(m) if k % 5 == 0], seed=5)
    p.face([(SPLIT, 2.4, 4.4), (SPLIT, GY, 4.4), (SPLIT, GY, EAVE), (SPLIT, 2.4, EAVE)][::-1], 'glass', BLUE)
    p.face([(SPLIT, WY, T), (SPLIT, GY, T), (SPLIT, GY, 4.5), (SPLIT, WY, 4.5)][::-1], walls, PINK)
    # east bay: canopy on posts, rusty balcony, cable stays, service door
    if lod < 2:
        p.box(48, 57.4, -.6, WY, -.25, -.05, 'plaster_old', 'e6dbc2')
        for x in (48.4, 52.7, 57.):
            p.cyl(x, -.4, PAD-2, -.25, .09, 'plaster_old', 'e6dbc2', 10, caps=False)
            p.block(rect2(x-.1, -.5, x+.1, -.3), PAD-2, 0)
        p.box(41., 46.6, .9, WY, .1, .28, 'plaster_old', 'b08f74')
        p.rail([(41.05, WY, .28), (41.05, .95, .28), (46.55, .95, .28), (46.55, WY, .28)], 1., '8a5136', 1.1, 3)
        p.box(43, 44, WY-.05, WY, .28, 2.35, 'wood', '5a3b2a', skip='n')
        for x in (41.4, 46.2):
            p.tube([(x, WY, 3.6), (x, 1., 1.25)], .02, 'metal', '55514a', 4)
        shutter(p, 49.4, 52.2, WY-.02, floor-.1, -.4, '8c9aa0')
        shutter(p, 53.4, 56.6, WY-.02, floor-.1, -.4, '8c9aa0')
        p.sign('STORES', 51, WY-.04, -.6, 1.6, .3, 'painted', '3a3a3a', PINK)
        for x in (24.5, 28, 31.5, 35):
            p.box(x-.6, x+.6, WY-.03, WY, -1.3, -.3, 'glass', '4a5a60', skip='n')
            p.box(x-.68, x+.68, WY-.3, WY, -.26, -.18, 'plaster', 'efe0d0', skip='n')
        for x in (23, 33, 40, 47.6):
            p.tube([(x, WY-.08, T+.2), (x, WY-.08, PAD)], .05, 'paint', 'c98a7a', 6)
        p.light(52.5, .6, -.5, 'tube', 'f1f5ff', .8); tube(p, 52.5, .6, -.26)
        for x in (3., 26, 38.5):
            bulkhead(p, x, -.2, WY)
    weather(p, 3.7, 5.4, T+.35, 2.6, 2, PINK, 41, y=WY-.006); weather(p, 22, SPLIT, T+.35, 2.6, 10, PINK, 42, y=WY-.006)
    weather(p, SPLIT, XE, 4.35, 3.4, 16, PINK, 43, y=WY-.006)
    # --- west: dark curtain wall behind the rings, cream wall and doors towards the open north end
    with p.along((5.5, 36.5), (5.5, GY)) as L:
        curtain(p, 0, L, T, EAVE, 22 if lod == 0 else 11, 6, DARK, joint='11171b', pale='3a4c5c', strips=(6, 13), seed=8)
        p.sign('FOOD COURT - 1', 19.4, -.05, T+2.4, 2.3, .45, 'letters', 'e9edf0', DARK)
    NY = 44.
    with p.along((5.5, NY), (5.5, 36.5)) as L:
        p.wall((0, 0), (L, 0), T, EAVE, 'plaster', 'efe6d2', [dict(x0=1.2, x1=3.4, z0=T, z1=T+2.5, fill='door', frame='6b3a2c', glass='4a5a60', nx=2, nz=2),
                                                              dict(x0=4.6, x1=6.4, z0=T+1, z1=T+2.4, frame='6b3a2c', glass='4a5a60')])
        p.box(.9, 3.7, -.9, 0, T+2.62, T+2.74, 'plaster', 'efe6d2', skip='n')
        p.sign('MIT FOOD COURT - 1', 2.3, -.04, T+3.2, 3., .5, 'letters', '6b3a2c', 'efe6d2')
        p.spot('fc1-door', 'info', 2.3, -1., T, 90, name='Food Court 1', label='Meal times')
        bulkhead(p, 4., T+2.7)
    # open north-west corner: covered terrace with the snack counter
    with p.along((18, NY), (5.5, NY)) as L:
        p.wall((0, 0), (L, 0), T, EAVE, 'plaster', 'efe6d2', [dict(x0=3., x1=6.4, z0=T+.95, z1=T+2.35, fill='void'), dict(x0=8.6, x1=11., z0=T+1, z1=T+2.4, frame='6b3a2c', glass='4a5a60')], depth=.02)
        counter(p, 3., 6.4, T, 'fc1-counter', 'Food Court 1 snacks', 'SNACKS & JUICE', 'Dosa 40  Poori 35  Pav bhaji 50\nEgg puff 20  Bhel puri 30  Chai 15', 5, 'b5462f')
        purifier(p, 1.6, 0, T)
        bulkhead(p, 7.5, T+3.2)
    p.face([(18, NY, T), (18, YN, T), (18, YN, EAVE), (18, NY, EAVE)][::-1], 'plaster', 'efe6d2')
    terrace = rect2(5.4, NY, 18, DEPTH)
    p.flat(terrace, T, 'floor_tile', 'c4b9a5')
    p.walk([(5.4, NY), (18, NY), (18, DEPTH), (5.4, DEPTH)], T)
    p.face([(18, DEPTH, base), (2.7, DEPTH, base), (2.7, DEPTH, T), (18, DEPTH, T)], 'plaster_old', 'cfc3ad')
    p.face([(18, YN, base), (18, DEPTH, base), (18, DEPTH, T), (18, YN, T)], 'plaster_old', 'cfc3ad')
    p.rail([(3.02, DEPTH-.08, T), (17.9, DEPTH-.08, T), (17.9, YN, T)], 1., STEEL, 1.5, 3)
    for x in (9.5, 15.5):
        p.cyl(x, 52.6, T, EAVE, .3, 'plaster', 'efe6d2', 14, caps=False)
        p.block(rect2(x-.27, 52.3, x+.27, 52.9), T, EAVE)
    k = 0
    for x in (8., 11.4, 14.8):
        for y in (47.4, 50.4):
            k += 1
            table(p, x, y, T, 90 if k % 2 else 0, 'd9b21c', f'fc1-t{k}-')
            p.light(x, y, EAVE-.2, 'tube', 'fff1d6', .7) if k % 2 else None
    # --- east and north: plain service sides
    def side(i, a, b, L):
        out = []
        n = int(L//4.2)
        for k in range(n):
            c = L*(k+.5)/n
            out.append(dict(x0=c-.9, x1=c+.9, z0=-.9 if i else -1.4, z1=.5 if i else 0., frame='6b3a2c', glass='5b6c72'))
            out.append(dict(x0=c-.9, x1=c+.9, z0=2., z1=3.4, frame='6b3a2c', glass='5b6c72'))
        return out
    for i, (a, b) in enumerate((((XE, WY), (XE, YN)), ((XE, YN), (18, YN)))):
        L = hypot(b[0]-a[0], b[1]-a[1])
        p.wall(a, b, base-1, 4.5, walls, mix(PINK, '8b7a70', .12) if i == 0 else 'e6d3bd', side(i, a, b, L))
        with p.along(a, b):
            p.box(0, L, -.3, .1, 4.4, 4.6, 'plaster', 'efece4', skip='n')
            curtain(p, 0, L, 4.6, EAVE, round(L/1.6) if lod == 0 else 8, 3, BLUE, seed=20+i)
            weather(p, 0, L, 4.4, 3., 14, PINK if i == 0 else 'e6d3bd', 60+i)
            if i:
                for x, n in ((3, 4), (12, 5)):
                    gas_cage(p, x, x+2.6, PAD, 0, n)
                for x in (8, 9.2, 18.5):
                    duct(p, x, -.6, EAVE-.5)
                for x in (22, 24, 26):
                    ac(p, x, 1.2)
                if lod < 2:
                    p.box(28.4, 31, -.04, 0, PAD, PAD+2.4, 'metal', '6f7a7d', skip='nb')
                    p.box(27.8, 31.6, -1.1, 0, PAD+2.6, PAD+2.72, 'plaster', 'e6d3bd', skip='n')
                p.sign('KITCHEN - STAFF ONLY', 29.7, -.06, PAD+2.1, 2., .3, fg='ffffff', bg='8a2f2c')
                sinks(p, 33.5, 36.5, PAD)
            else:
                for x in (6, 8, 30, 32):
                    ac(p, x, 1.2)
                for x in (14.5, 15.7):
                    duct(p, x, -1.5, EAVE-.5)
            for x in range(5, int(L), 12):
                bulkhead(p, x+.4, 1.2)
    # --- roof: thin slab with tapered brackets, low metal roof and tanks above
    slab = Polygon([(RX, -.25), (60.6, -.25), (60.6, DEPTH+.1), (RX, DEPTH+.1)])
    p.prism(slab, EAVE+.12, TOP, 'plaster_old', 'd99a88', top=('concrete', '8f8d85'))
    p.flat(slab, EAVE+.12, 'plaster', 'e9e7e0', up=False)
    if lod == 0:
        rnd = Random(9)
        for k in range(34):
            x = 6+rnd.random()*54
            with p.at(0, -.25):
                streak(p, x, .5+rnd.random()*.6, TOP, .26, 'd99a88', '5c4c45', 'plaster_old', -.004)
        for x in [5.6+k*4.15 for k in range(14)]:
            y1 = GY if x < SPLIT else 2.4
            p.face([(x-.1, -.1, EAVE+.1), (x-.1, y1, EAVE-.35), (x-.1, y1, EAVE+.12)][::-1], 'plaster', 'dedbd2')
            p.face([(x+.1, -.1, EAVE+.1), (x+.1, y1, EAVE-.35), (x+.1, y1, EAVE+.12)], 'plaster', 'dedbd2')
            toward(p, [(x-.1, -.1, EAVE+.1), (x+.1, -.1, EAVE+.1), (x+.1, y1, EAVE-.35), (x-.1, y1, EAVE-.35)], (0, -.2, -1), 'plaster', 'd2cfc6')
        for k in range(6):
            p.box(12+k*7.5, 12.5+k*7.5, .8, 1.1, EAVE+.05, EAVE+.13, 'metal', 'd9d9d4', skip='t')
            p.light(12.2+k*7.5, .9, EAVE-.1, 'wall', 'fff0d8', .6)
    deck = rect2(9, 5, 57, 51)
    p.roof_pitched(deck, TOP+.25, 4.5, 0, 'sheet_metal', '9ba09c')
    p.prism(deck.difference(deck.buffer(-.2)), TOP, TOP+.3, 'plaster_old', 'c9c2b4', top=False)
    for x, y in ((13, 52.6), (15, 52.6), (52, 52.6), (54, 52.6), (58.8, 30)):
        if lod < 2:
            tank(p, x, y, TOP)
    # --- apron, planter wall and small booth on the road side
    walk = [(22, -3.3), (57.8, -3.3), (57.8, WY), (22, WY)]
    p.flat(Polygon(walk), floor, 'paver_red', 'a58072')
    p.walk(walk, floor)
    p.box(24, 58.2, -3.75, -3.3, PAD-4, floor+.35, 'laterite', 'e6cdbd', skip='b')
    p.box(57.8, 58.2, -3.3, WY, PAD-4, floor+.35, 'laterite', 'e6cdbd', skip='b')
    p.block(rect2(24, -3.75, 58.2, -3.3), PAD-4, floor+.9); p.block(rect2(57.8, -3.3, 58.2, WY), PAD-4, floor+.9)
    if lod < 2:
        for k in range(26):
            shrub(p, 25+k*1.3, -3.5, floor+.2, .42, 200+k, ('6f8f3a', 'a5b33f', '4f7a33')[k % 3], 26)
        with p.at(54.8, -1.9, floor):
            p.cyl(0, 0, -.1, 2.1, .62, 'plaster', 'e9e6dc', 14, caps=False)
            p.lathe([(.85, 2.05), (.8, 2.2), (.6, 2.5), (.3, 2.68), (0, 2.75)], 'paint', '5f7a55', 14)
            p.box(-.35, .35, -.66, -.5, 1., 1.75, 'glass', '56686e', skip='n')
            p.block(rect2(-.6, -.6, .6, .6), 0, 2.7)
        with p.at(20.6, -1.2, PAD+.35):                                # operator's standing board
            for x in (-.8, .8):
                p.box(x-.03, x+.03, -.03, .03, -.4, 2., 'metal', '8f9496')
            p.box(-.95, .95, -.06, -.03, .75, 2.05, 'paint', 'f1f1ec')
            p.box(-.95, .95, .03, .05, .75, 2.05, 'paint', 'f1f1ec')
    p.sign('CAMPUS DINING', 20.6, -1.27, PAD+1.75, 1.7, 1., fg='3f8f3a', bg='f1f1ec', sub='MIT FOOD COURT - 1')
    p.block(rect2(19.6, -1.3, 21.6, -1.1), PAD, PAD+2.4)
    if lod == 0:
        for k, (x, y, q) in enumerate(((1.2, .7, .75), (.2, -.2, .6), (2.7, .9, .55), (-1.2, -.1, .7), (4, 1.2, .5))):
            shrub(p, x, y, PAD+.05, q, 300+k, ('3f6330', '5d7a3c', '8fa03f')[k % 3], 60)
    for k in range(7):
        scooter(p, 6.3+k*1.15+(k > 3)*3.2, .75, PAD+.03, 180+(k*37 % 13)-6, ('22252a', 'a33a30', 'e2e0d8', '2f4a78', '5a5d60', 'c9a63a', '22252a')[k])
    # --- collision
    p.block([(2.7, 2.9), (rec[0], 2.9), (rec[0], 4.55), (rec[1], 4.55), (rec[1], WY), (XE, WY), (XE, YN), (18, YN), (18, DEPTH), (2.7, DEPTH)], base-1, T-.05)
    p.block(rect2(X0-.1, WY-.1, 5, 4.5), base, T-.05); p.block(rect2(rec[0], WY, rec[1], 4.6), lint, T-.05)
    p.block([(5.5, GY), (SPLIT, GY), (SPLIT, WY), (XE, WY), (XE, YN), (18, YN), (18, NY), (5.5, NY)], T-.1, TOP)


# ---- Food Court 2 ----
# The long east side is one smooth curve W(s), measured from the north corner. n points outward, d along the curve (south).
def _curve(pts, step=.25):
    out = []
    q = [pts[0]]+pts+[pts[-1]]
    for a, b, c, d in zip(q, q[1:], q[2:], q[3:]):
        n = max(2, int(hypot(c[0]-b[0], c[1]-b[1])/step))
        for k in range(n):
            t = k/n
            out.append(tuple(.5*(2*b[i]+(c[i]-a[i])*t+(2*a[i]-5*b[i]+4*c[i]-d[i])*t*t+(3*b[i]-a[i]-3*c[i]+d[i])*t**3) for i in (0, 1)))
    line = LineString(out+[pts[-1]])
    return line


# The map outline of FC2 includes the deck (the road runs right along it), so the hall stands about 9 m behind it.
EAST = _curve([(340.2, -164.2), (345.2, -170.), (349., -177.5), (351.9, -186.5), (353.9, -195.5), (354.4, -204.), (353.2, -210.8), (349.6, -216.), (344., -218.7), (338., -219.4)])
EDGE = _curve([(343., -153.6), (347., -157.9), (352.7, -164.3), (357.3, -171.6), (361., -182.), (363.5, -194.), (364.2, -205.4), (363.8, -216.)])
LEN = EAST.length
F2, DECK, GROUND = -19.9, -20.8, -23.9            # hall floor, deck, road side ground
WT = F2+7.3                                       # wall top
OCHRE, SOFFIT, FIN, PALE = 'eeab62', 'd68f4c', 'd08450', 'eadccb'
IN0, IN1 = 26., 37.                               # entrance recess
FINS = [2+4*k for k in range(7)]+[37+2.05*k for k in range(15)]
BEND, OUT2 = 42., 68.                             # past BEND the deck runs straight on and sinks to the road at OUT2


def on(s):
    s = min(max(s, 0), LEN)
    a, b = EAST.interpolate(max(0, s-.4)), EAST.interpolate(min(LEN, s+.4))
    q = EAST.interpolate(min(max(s, 0), LEN))
    L = hypot(b.x-a.x, b.y-a.y)
    d = (b.x-a.x)/L, (b.y-a.y)/L
    return (q.x, q.y), d, (-d[1], d[0])


def off(s, r):
    q, d, n = on(s)
    over = min(0, s)+max(0, s-LEN)                 # straight on past both ends
    return q[0]+n[0]*r+d[0]*over, q[1]+n[1]*r+d[1]*over


def chord(p, s0, s1, r=0., z=0.):
    """Wall frame between two stations: x runs north, outside is -y."""
    return p.along(off(s1, r), off(s0, r), z)


def deck_z(s):
    return DECK if s < 41 else DECK-(s-41)/(OUT2-41)*3.3


def rim(s):
    q = on(min(s, BEND))[0]
    return EDGE.distance(Point(q))-.9


def doff(s, r):
    """Deck station: follows the hall, then runs straight on past the bend."""
    if s <= BEND:
        return off(s, r)
    q, d, n = on(BEND)
    return q[0]+n[0]*r+d[0]*(s-BEND), q[1]+n[1]*r+d[1]*(s-BEND)


@piece('fc2', (341.4, -193., -22.5), ranges=(130, 400, 1600))
def fc2(p, lod):
    real(p)
    ox, oy, oz = p.origin
    with p.at(-ox, -oy, -oz):
        fc2_hall(p, lod)


def fc2_hall(p, lod):
    glass = '39454b'
    west = [(323.5, -218.8), (323.1, -203.5), (320.7, -192.4), (312.9, -181.1)]
    n = (76, 30, 18)[lod]
    S = [LEN*k/n for k in range(n+1)]
    # --- bays between the fins
    pairs = [(a, b) for a, b in zip([0]+FINS, FINS+[LEN]) if not (a == IN0 and b == IN1) and b-a > .3]
    if lod == 2:
        pairs = [(0, 9), (9, 18), (18, IN0), (IN1, 44), (44, 51), (51, 58), (58, LEN)]
    for i, (a, b) in enumerate(pairs):
        with chord(p, a, b) as L:
            lo, g0, g1 = -27., F2+.85, F2+5.95
            p.face([(0, 0, lo), (L, 0, lo), (L, 0, g0), (0, 0, g0)], 'plaster_old', PALE)
            p.face([(0, 0, g1), (L, 0, g1), (L, 0, WT), (0, 0, WT)], 'plaster', PALE)
            if lod == 2:
                p.face([(0, 0, g0), (L, 0, g0), (L, 0, g1), (0, 0, g1)], 'windows', glass, uv=[(0, 0), (round(L/2), 0), (round(L/2), 4), (0, 4)])
                continue
            m = 2 if b-a > 3 else 1
            rows = [g0, g0+1.45, g0+2.65, g0+3.8, g1]
            rnd = Random(500+i)
            for j in range(4 if lod == 0 else 2):
                z0, z1 = (rows[j], rows[j+1]) if lod == 0 else ((rows[0], rows[1]), (rows[1], rows[4]))[j]
                for k in range(m):
                    p.face([(L*k/m, .1, z0), (L*(k+1)/m, .1, z0), (L*(k+1)/m, .1, z1), (L*k/m, .1, z1)], 'glass', 'a9c3c2' if j == 0 else mix(glass, '55646a', rnd.random()*.5), a=20+rnd.randrange(60) if j == 0 else 200+rnd.randrange(50))
            if lod == 0:
                for z in rows:
                    p.box(0, L, .03, .1, z-.035, z+.035, 'metal', '252a2c', skip='new')
                for k in range(m+1):
                    x = min(max(L*k/m, .05), L-.05)
                    p.box(x-.035, x+.035, .03, .1, g0, g1, 'metal', '252a2c', skip='tbn')
                p.box(0, L, -.1, .1, g0-.14, g0, 'plaster', 'f0e6d8', skip='nbew'); p.box(0, L, -.12, .1, g1, g1+.2, 'plaster', 'f0e6d8', skip='new')
                weather(p, 0, L, g0-.14, 1., 2, PALE, 70+i, w=.35); weather(p, 0, L, WT, 1., 2, PALE, 170+i, 'plaster', w=.3)
    # --- fins, wider at the top
    for s in FINS:
        if lod == 2 and FINS.index(s) % 2:
            continue
        q, d, nn = on(s)
        with p.at(*q, 0, degrees(atan2(-d[1], -d[0]))):
            prof = [(-.1, -26), (.78, -26), (.78, F2+3.3), (1.95, WT+.36), (-.1, WT+.0)]
            for x, sg in ((-.21, -1), (.21, 1)):
                tint = FIN if sg > 0 else mix(FIN, '000000', .1)
                toward(p, [(x, -r, z) for r, z in (prof[0], prof[1], prof[2], (-.1, F2+3.3))], (sg, 0, 0), 'paint', tint)
                toward(p, [(x, -r, z) for r, z in ((-.1, F2+3.3), prof[2], prof[3], prof[4])], (sg, 0, 0), 'paint', tint)
            for (r0, z0), (r1, z1) in ((prof[1], prof[2]), (prof[2], prof[3])):
                p.face([(-.21, -r0, z0), (.21, -r0, z0), (.21, -r1, z1), (-.21, -r1, z1)], 'paint', mix(FIN, 'ffffff', .08))
            if lod == 0:                                               # cladding joints
                for k in range(1, 7):
                    z = F2-.4+1.15*k
                    r = .78+max(0, (z-F2-3.3)/(WT+.36-F2-3.3))*1.17
                    p.box(-.217, .217, -r-.007, 0, z-.012, z+.012, 'paint', '5f3218', skip='ntb')
        if lod == 0:
            p.block([off(s-.22, 0), off(s-.22, .8), off(s+.22, .8), off(s+.22, 0)], DECK-.2, WT)
    # --- roof: soffit rising outward, deep fascia
    R0, R1, zb, zt = 0., 3.5, WT+.62, WT+1.7
    for a, b in zip(S, S[1:]):
        A, B, C, D = off(a, R0), off(b, R0), off(a, R1), off(b, R1)
        toward(p, [(*A, WT), (*B, WT), (*D, zb), (*C, zb)], (0, 0, -1), 'paint', SOFFIT)
        box_ = lod < 2 and 2 < (a+b)/2 < 10
        n0, n1 = (*on(a)[2], 0), (*on(b)[2], 0)
        q = [(*D, zb), (*C, zb), (*C, zt), (*D, zt)]
        p.face(q, 'paint', '7d7468' if box_ else OCHRE, normals=[n1, n0, n0, n1])
        if box_ and lod == 0:                                          # louvred plant box let into the fascia
            for k in range(2):
                u = k/2
                x, y = lerp(C, D, u)
                p.box(x-.05, x+.05, y-.05, y+.05, zb, zt+.05, 'metal', 'a89f92', skip='b')
            p.tube([(*C, zt+.03), (*D, zt+.03)], .04, 'metal', 'a89f92', 4); p.tube([(*C, (zb+zt)/2), (*D, (zb+zt)/2)], .03, 'metal', 'a89f92', 4)
    hall = Polygon([off(s, 0) for s in S]+west)
    roof = Polygon([off(s, R1-.02) for s in S]+[(322.4, -220.4), (322., -203.6), (319.6, -192.8), (311.4, -180.9), (339.8, -161.6)])
    p.flat(roof, zt-.35, 'concrete', '96938a')
    p.flat(roof.difference(hall.buffer(-.4)), WT+.6, 'paint', SOFFIT, up=False)
    ring = list(roof.exterior.coords)
    for a, b in zip(ring[n:], ring[n+1:]):                              # plain edge along the back
        toward(p, [(*a, zb), (*b, zb), (*b, zt), (*a, zt)], ((b[1]-a[1]), -(b[0]-a[0]), 0) if roof.exterior.is_ccw else (-(b[1]-a[1]), b[0]-a[0], 0), 'paint', OCHRE)
    if lod < 2:
        p.prism(roof.difference(roof.buffer(-.22, join_style='mitre')), zt-.35, zt, 'paint', OCHRE, top=('concrete', 'cbb9a0'))
        rnd = Random(4)
        for x, y in ((330, -186), (333, -188.5), (330, -200), (334, -211)):
            tank(p, x, y, zt-.35, .9, 1.7, '1f2224' if x != 330 else 'e4e2da')
        for k in range(8):
            with p.at(340+k*1.6, -178-k*2.2, zt-.35, 30):
                p.box(-.6, .6, -.45, .45, .15, 1.1, 'metal', 'c9cac5')
        with p.at(327, -196, zt-.35, 10):
            p.box(-2, 2, -2.6, 2.6, 0, 2.5, 'plaster_old', PALE); p.box(-2.3, 2.3, -2.9, 2.9, 2.5, 2.65, 'concrete', 'a9a79f')
    # --- sides and back: rendered walls, service level below the hall
    back = [off(LEN, 0)]+west+[off(0, 0)]
    for i, (a, b) in enumerate(zip(back, back[1:])):
        L = hypot(b[0]-a[0], b[1]-a[1])
        m = max(1, int(L//3.6))
        ops = []
        for k in range(m):
            c = L*(k+.5)/m
            ops += [dict(x0=c-1.1, x1=c+1.1, z0=F2+1, z1=F2+2.7, frame='4a4f52', glass='5b6c72'), dict(x0=c-1.1, x1=c+1.1, z0=F2+4.2, z1=F2+5.2, frame='4a4f52', glass='5b6c72')]
            if i in (1, 2, 3) and k % 2:
                ops.append(dict(x0=c-.75, x1=c+.75, z0=-22.5, z1=-20.3, fill='louvre', frame='7d8587'))
        ops = [o for o in ops if o['x1'] < L]
        # back edges run clockwise round the hall, so flip them for the wall frame
        if not Polygon(back).exterior.is_ccw:
            a, b = b, a
        p.wall(a, b, -26, zb+.02, 'plaster_old', PALE, ops)
        with p.along(a, b):
            p.box(0, L, -.12, .02, F2-.2, F2+.05, 'plaster', 'f0e6d8', skip='n')
            weather(p, 0, L, zb, 3., int(L/2.5), PALE, 90+i); weather(p, 0, L, F2-.2, 2., int(L/3), PALE, 95+i)
            if i == 2:
                gas_cage(p, 1, 4.6, -22.5, 0, 6)
            if i == 1:
                for x in (4, 6, 11):
                    duct(p, x, -20.5, WT-.6)
                sinks(p, 7.4, 10.2, -22.5)
            if i == 3:
                for x in (3, 5, 9):
                    ac(p, x, F2+3.2)
            for k in range(1, int(L//9)+1):
                bulkhead(p, min(L-1, k*9-4), -20)
    # --- entrance recess
    dep = 3.4
    with chord(p, IN0, IN1) as L:
        top = WT
        p.face([(0, dep, F2+3.9), (L, dep, F2+3.9), (L, dep, top), (0, dep, top)], 'plaster', PALE)
        toward(p, [(0, 0, top), (L, 0, top), (L, dep, top), (0, dep, top)], (0, 0, -1), 'paint', SOFFIT)
        for x, s in ((0, 1), (L, -1)):
            toward(p, [(x, 0, -26), (x, dep, -26), (x, dep, top), (x, 0, top)], (s, 0, 0), 'plaster', 'efe3d3')
        p.flat(rect2(0, 0, L, dep), F2, 'granite_dark', '6f6660')
        p.walk([(0, 0), (L, 0), (L, dep), (0, dep)], F2)
        cx = L*.42
        if lod < 2:
            with p.at(0, dep):
                curtain(p, 0, cx-.35, F2, F2+3.9, 4, 3, '8fb0b2', joint='d9dedd', seed=31, bar=.07)
                curtain(p, cx+.35, L, F2, F2+3.9, 5, 3, '8fb0b2', joint='d9dedd', seed=32, bar=.07)
                for lo, hi in ((F2+4.4, F2+5.), (F2+6., F2+6.7)):
                    curtain(p, .5, cx-.5, lo, hi, 5, 1, '7f9a9b', y=-.02, joint='3a4144', seed=int(lo*10) % 50)
                    curtain(p, cx+.5, L-.5, lo, hi, 6, 1, '7f9a9b', y=-.02, joint='3a4144', seed=int(hi*10) % 50)
                for a, b in ((L*.6, L*.6+1.9), (cx-2.4, cx-.6)):          # closed double doors
                    p.box(a-.06, b+.06, -.08, 0, F2, F2+2.5, 'metal', 'e3e6e4', skip='nb'); p.face([(a, -.085, F2+.05), (b, -.085, F2+.05), (b, -.085, F2+2.4), (a, -.085, F2+2.4)], 'glass', '9cbcbd', a=30)
                    p.box((a+b)/2-.03, (a+b)/2+.03, -.1, -.08, F2+.05, F2+2.4, 'metal', 'e3e6e4', skip='nb')
                    for s in (-.12, .12):
                        p.box((a+b)/2+s-.02, (a+b)/2+s+.02, -.15, -.09, F2+.9, F2+1.35, 'metal', STEEL, skip='n')
                for k, x in enumerate((1.2, 2.4, L-1.4)):
                    poster(p, x, -.09, F2+1.1, .8, 1.1, 80+k)
        for x, y in ((cx, dep-.3), (cx, .4)):
            p.box(x-.3, x+.3, y-.3, y+.3, F2, top if y > 1 else F2+4.1, 'plaster', 'f1ebe0', skip='tb')
            p.block(rect2(x-.3, y-.3, x+.3, y+.3), F2, F2+4)
        # flat canopy on slanting struts
        p.box(-.6, L+.6, -2.7, 1.1, F2+4.05, F2+4.32, 'plaster', 'e9d9c4')
        p.box(-.65, L+.65, -2.76, -2.7, F2+3.98, F2+4.38, 'metal', 'efe7da')
        for k in range(6):
            x = .2+k*(L-.4)/5
            p.tube([(x, dep, F2+5.7), (x, -2.2, F2+4.36)], .07, 'metal', 'c08c62', 8)
        for k in range(4):
            x = L*(k+.5)/4
            p.light(x, .6, F2+3.8, 'tube', 'eaf3ff', 1.)
            tube(p, x, .4, F2+4.05)
        p.block(rect2(0, dep-.1, L, dep+.4), F2-.5, WT)
        p.spot('fc2-door', 'info', L*.6+.95, dep-1.1, F2, 90, name='Food Court 2')
    with chord(p, 31.6, 36.4, 3.52) as L:
        p.box(0, L, -.08, 0, zb+.02, zt+.12, 'paint', 'f0e7dc', skip='n')
        p.sign('FOOD COURT-2', L/2, -.1, (zb+zt)/2+.07, L-.3, .85, fg='2b2a2c', bg='f0e7dc')
    # collision: hall without the recess
    a0, a1 = on(IN0), on(IN1)
    notch = [off(IN0, 0), off(IN0, -dep), off(IN1, -dep), off(IN1, 0)]
    pts = [off(s, 0) for s in S if s <= IN0]+notch+[off(s, 0) for s in S if s >= IN1]+west
    p.block(Polygon(pts).buffer(0), -28, zt)


@piece('fc2-deck', (366., -192., -22.5), ranges=(120, 360, 1500))
def fc2_deck(p, lod):
    real(p)
    ox, oy, oz = p.origin
    with p.at(-ox, -oy, -oz):
        deck2(p, lod)


def deck2(p, lod):
    step = (1.6, 4, 9)[lod]
    S = [OUT2*k/round(OUT2/step) for k in range(round(OUT2/step)+1)]
    inset = lambda s: -.62*max(0., s-BEND)                               # stays under the terrace as the hall curves away
    wall, coat = 'b8ada0', 'eadfce'
    ST = 29.                                                             # station of the split stair
    PAV = 'a98a74'
    # --- paving, retaining wall and rail
    rail = [[]]
    for a, b in zip(S, S[1:]):
        za, zb_ = deck_z(a), deck_z(b)
        A, B, C, D = doff(a, inset(a)), doff(b, inset(b)), doff(a, rim(a)), doff(b, rim(b))
        toward(p, [(*A, za), (*B, zb_), (*D, zb_), (*C, za)], (0, 0, 1), 'paver_grey', mix(PAV, '7d6f62', .7*noise(a, 3, 5.)))
        p.walk([A, B, D, C], [za, zb_, zb_, za])
        p.block([A, B, D, C], -29, min(za, zb_)-.08)
        if a >= BEND:
            toward(p, [(*A, -28), (*B, -28), (*B, zb_), (*A, za)], tuple(-c for c in on(BEND)[2])+(0,), 'concrete', wall)
        with p.along(D, C) as L:
            rows = 1 if lod else 3
            lip = lambda s: .16*min(1, max(0, (OUT2-s)/6))
            lo, hi = -28., (zb_+lip(b), za+lip(a))
            t0 = [mix(wall, '6d665d', .8*max(0, noise(s*1.3, 7, 1.)-.35)) for s in (b, a)]
            blend(p, [(0, 0, lo), (L, 0, lo), (L, 0, hi[1]), (0, 0, hi[0])], 'concrete', [mix(wall, '8a7a66', .5)]*2+[t0[1], t0[0]])
            if lod == 0:
                rnd = Random(int(a*10))
                for _ in range(2):
                    streak(p, .2+rnd.random()*(L-.4), .25+.3*rnd.random(), min(hi)-.02, 1.2+1.8*rnd.random(), wall, '5b554d', 'concrete', -.006)
            p.face([(0, 0, hi[0]), (L, 0, hi[1]), (L, .28, hi[1]), (0, .28, hi[0])], 'concrete', 'c9bfb2')
            p.face([(L, .28, za), (0, .28, zb_), (0, .28, hi[0]), (L, .28, hi[1])], 'concrete', wall)
    r0 = [s for s in S if s < ST-1.6]+[ST-1.6]
    r1 = [ST+1.6]+[s for s in S if s > ST+1.6]
    if lod < 2:
        for part in (r0, r1):
            p.rail([(*doff(s, rim(s)-.14), deck_z(s)+.16) for s in part if deck_z(s) > -23.5], 1.0, STEEL, 1.6, 4 if lod == 0 else 0)
    # --- cream-walled raised strip along the hall: ramp north of the entrance, terrace south of it
    def strip(s0, s1, r0, r1, z0, z1, outer=True, inner=False):
        m = max(1, round(abs(s1-s0)/(1.6 if lod == 0 else 5)))
        ss = [s0+(s1-s0)*k/m for k in range(m+1)]
        for a, b in zip(ss, ss[1:]):
            u, v = z0+(z1-z0)*(a-s0)/(s1-s0), z0+(z1-z0)*(b-s0)/(s1-s0)
            A, B, C, D = off(a, r0), off(b, r0), off(a, r1), off(b, r1)
            toward(p, [(*A, u), (*B, v), (*D, v), (*C, u)], (0, 0, 1), 'granite_dark', '75655b')
            p.walk([A, B, D, C], [u, v, v, u])
            g = min(deck_z(a), deck_z(b))-.4
            toward(p, [(*C, g), (*D, g), (*D, v+.22), (*C, u+.22)], (*on(a)[2], 0), 'plaster_old', coat)
            toward(p, [(*off(a, r1), u+.22), (*off(b, r1), v+.22), (*off(b, r1-.16), v+.22), (*off(a, r1-.16), u+.22)], (0, 0, 1), 'plaster', coat)
            toward(p, [(*off(a, r1-.16), u), (*off(b, r1-.16), v), (*off(b, r1-.16), v+.22), (*off(a, r1-.16), u+.22)], tuple(-c for c in on(a)[2])+(0,), 'plaster', coat)
            p.block([off(a, max(0, r0)), off(b, max(0, r0)), off(b, r1), off(a, r1)], g-1, min(u, v)-.06)
            if lod == 0:
                with p.along(D, C) as L:
                    weather(p, 0, L, min(u, v)+.2, .7, 1, coat, int(a*9), w=.2)
        if lod < 2:
            p.rail([(*off(s, r1-.08), z0+(z1-z0)*(s-s0)/(s1-s0)+.22) for s in ss], .85, STEEL, 1.6, 3 if lod == 0 else 0)
        for s, z in ((s0, z0), (s1, z1)):
            toward(p, [(*off(s, r0), deck_z(s)-.4), (*off(s, r1), deck_z(s)-.4), (*off(s, r1), z), (*off(s, r0), z)], (*(c*(1 if s == max(s0, s1) else -1) for c in on(s)[1]), 0), 'plaster_old', coat)
    strip(IN0-.6, 4., 0, 1.75, F2, F2)
    strip(IN0-.6, 14., 1.75, 3.35, F2, DECK+.02)
    strip(IN1+.9, 58., 0, 3.1, F2, F2)
    p.rail([(*off(4, .9), F2), (*off(4, 1.7), F2)], 1., STEEL, 1.5, 3)
    p.rail([(*off(58, 0), F2), (*off(58, 3.), F2)], 1., STEEL, 1.5, 3)
    # planter block at the end of the ramp strip
    with chord(p, 1., 3.4, 2.6) as L:
        p.box(0, L, -1.2, 0, DECK-.3, DECK+.95, 'plaster_old', coat, top=('laterite', 'b98a70'))
        p.block(rect2(0, -1.2, L, 0), DECK, DECK+1)
        for k in range(3):
            shrub(p, .5+k*.7, -.6, DECK+.9, .42, 700+k)
    # --- entrance apron and splayed steps
    n = 6
    with chord(p, IN0-.6, IN1+.9) as L:
        p.flat(rect2(0, -2.2, L, .6), F2, 'granite_dark', '75655b'); p.walk([(0, -2.2), (L, -2.2), (L, .6), (0, .6)], F2)
        p.block(rect2(0, -2.2, L, .2), DECK-2, F2-.05)
        rise = (F2-DECK)/n
        for k in range(n):                                               # each tread is a little wider than the one above
            y0, y1, z, e = -2.2-.36*k, -2.2-.36*(k+1), F2-rise*(k+1), .22*k
            if lod < 2:
                toward(p, [(-e*.3, y0, z), (L+e*.3, y0, z), (L+e*.3, y0, z+rise), (-e*.3, y0, z+rise)], (0, -1, 0), 'granite', '5b4a44')
                if k < n-1:
                    e2 = .22*(k+1)*.3
                    toward(p, [(-e2, y1, z), (L+e2, y1, z), (L+e2, y0, z), (-e2, y0, z)], (0, 0, 1), 'granite', 'a8988c')
        p.walk([(0, -2.2-.36*n), (L, -2.2-.36*n), (L, -2.2), (0, -2.2)], [DECK, DECK, F2, F2])
        p.rail([(L*.55, -2.2, F2), (L*.55, -2.2-.36*n, DECK)], .9, STEEL, 1.2, 1)
        for k in range(8):
            pot(p, *((.5, -1.7), (1.3, -1.8), (L-.6, -1.8), (L-1.5, -1.9), (.3, -.9), (L-.4, -.9), (L*.55-.5, -1.6), (L*.55+.5, -1.7))[k], F2, 740+k, .24, ('5d7a3c', '7f8f4a')[k % 2])
        with p.at(L*.3, -1.0, F2):                                       # food photo board on a stand
            p.box(-1.2, 1.2, -.05, .05, .25, 1.25, 'paint', '2c4f7c')
            for k in range(4):
                poster(p, -.88+k*.58, -.06, .35, .5, .78, 760+k)
            p.block(rect2(-1.2, -.1, 1.2, .1), 0, 1.3)
    # --- snack stall on the terrace: the counter players can use
    with chord(p, 42.2, 45.4, 0.05) as L:
        p.box(.1, L-.1, -.9, 0, F2, F2+1., 'paint', 'e0b21c', top=('metal', 'cfd3d4'), skip='n')
        p.box(.0, L, -1.15, -.0, F2+2.45, F2+2.52, 'sheet_metal', 'c9551f')
        for x in (.12, L-.12):
            p.tube([(x, -1.05, F2), (x, -1.05, F2+2.45)], .03, 'metal', STEELD, 5)
        if lod == 0:
            for k in range(4):
                p.cyl(.6+k*.55, -.5, F2+1., F2+1.2, .19, 'metal', 'c3c7c9', 10); p.cyl(.6+k*.55, -.5, F2+1.2, F2+1.22, .2, 'metal', ('a9672c', '7d8f3a', 'c78a2f', 'd9cfae')[k], 10)
            p.box(L-.75, L-.3, -.6, -.3, F2+1., F2+1.3, 'paint', '35393c')
        p.sign('VEG COUNTER', L/2, -1.17, F2+2.25, 2.4, .36, fg='ffffff', bg='2f7a3c', sub='')
        p.sign('MENU', L/2, -.02, F2+1.72, 2.2, .8, fg='f6f1dd', bg='24302a', sub='Masala dosa 45  Chole bhature 60\nVeg fried rice 100  Egg roll 55  Lassi 55')
        p.block(rect2(0, -1., L, 0), F2, F2+2.5)
        p.light(L/2, -.8, F2+2.3, 'tube', 'fff3dc', .8)
        p.spot('fc2-counter', 'shop', L/2, -1.6, F2, 90, label='Food Court 2 snacks')
    k = 0
    for s in (47.6, 50.2, 52.8, 55.4):
        k += 1
        q, d, nn = on(s)
        x, y = off(s, 1.9)
        table(p, x, y, F2, degrees(atan2(d[1], d[0]))+90, ('c8cc2e', 'dd6b1f')[k % 2], f'fc2-t{k}-', 'a4a6a6', .8, 2, .7)
    # --- split stair on posts, with parked scooters below
    q, d, nn = on(ST)
    e = off(ST, rim(ST))
    n1, n2, rise, run = 9, 10, .1635, .3
    with p.at(*e, 0, degrees(atan2(-d[1], -d[0]))):                       # x north, -y away from the wall
        W2 = 2.2
        p.box(-1.6, 1.6, -W2, .3, DECK-.22, DECK+.005, 'concrete', 'b9b0a4', top=('granite_dark', '6d6058'))
        p.walk([(-1.6, -W2), (1.6, -W2), (1.6, .6), (-1.6, .6)], DECK+.005)
        low = -24.2
        for sg in (1, -1):
            with p.at(1.6*sg, 0, 0, -90 if sg > 0 else 90):
                # climbs towards +y, i.e. back to the landing; local x spans the stair width
                a, b = (0, W2) if sg > 0 else (-W2, 0)
                Lz, y = DECK, 0.
                mid = 1.5
                for cnt, extra in ((n1, mid), (n2, 0)):
                    y -= cnt*run
                    Lz -= cnt*rise
                    p.stairs(a, b, y, Lz, cnt, rise, run, 'granite_dark', '6d5f57')
                    if lod < 2:
                        for x in (a, b-.12):                             # sloping side beams
                            q4 = [(x, y, Lz-.28), (x+.12, y, Lz-.28), (x+.12, y+cnt*run, Lz+cnt*rise-.28), (x, y+cnt*run, Lz+cnt*rise-.28)]
                            q5 = [(u, v, w+.3) for u, v, w in q4]
                            toward(p, [q4[0], q4[3], q5[3], q5[0]], (-1, 0, 0), 'concrete', 'b9b0a4'); toward(p, [q4[1], q4[2], q5[2], q5[1]], (1, 0, 0), 'concrete', 'b9b0a4')
                            toward(p, q4, (0, 0, -1), 'concrete', '9d958a')
                        for x in (a+.05, b-.05):
                            if (x > 1 and sg > 0) or (x < -1 and sg < 0):
                                p.rail([(x, y, Lz), (x, y+cnt*run, Lz+cnt*rise)], 1., STEEL, 1.4, 4 if lod == 0 else 0)
                            else:
                                p.rail([(x, y, Lz), (x, y+cnt*run, Lz+cnt*rise)], .9, STEEL, 1.6, 0, collide=False)
                    if extra:
                        p.box(a, b, y-extra, y, Lz-.22, Lz, 'concrete', 'b9b0a4', top=('granite_dark', '6d5f57'))
                        p.walk([(a, y-extra), (b, y-extra), (b, y), (a, y)], Lz)
                        far = b-.05 if sg > 0 else a+.05
                        p.rail([(far, y-extra, Lz), (far, y, Lz)], 1., STEEL, 1.5, 4 if lod == 0 else 0)
                        px = b-.35 if sg > 0 else a+.35
                        p.box(px-.18, px+.18, y-extra/2-.18, y-extra/2+.18, -27, Lz-.2, 'concrete', 'c4bbae', skip='tb')
                        p.block(rect2(px-.18, y-extra/2-.18, px+.18, y-extra/2+.18), -27, Lz-.2)
                        y -= extra
                p.box(a-.1, b+.1, y-1.4, y+.05, -26.5, Lz+.01, 'concrete', 'a9a196', skip='b')
                p.walk([(a-.1, y-1.4), (b+.1, y-1.4), (b+.1, y), (a-.1, y)], Lz+.01)
        for x in (-1.3, 1.3):
            p.box(x-.2, x+.2, -W2+.1, -W2+.5, -27, DECK-.2, 'concrete', 'c4bbae', skip='tb')
            p.block(rect2(x-.2, -W2+.1, x+.2, -W2+.5), -27, DECK-.2)
        p.rail([(-1.6, -W2+.06, DECK), (1.6, -W2+.06, DECK)], 1., STEEL, 1.6, 4 if lod == 0 else 0)
        pot(p, -1.25, -.3, DECK, 771, .28, '7f9a3c'); pot(p, 1.25, -.3, DECK, 772, .28, '7f9a3c')
    for k in range(11):
        s = 17.5+k*1.8
        if abs(s-ST) > 2.2:
            x, y = doff(s, rim(s)+1.0)
            z = place.ground(x, y)
            q, d, nn = on(s)
            scooter(p, x, y, z+.02, degrees(atan2(d[1], d[0]))+90+(k*41 % 17)-8, ('23262b', '8f2f2c', '2f4a78', '3a3d40', 'c4c2ba')[k % 5])
    for k, s in enumerate((5.5, 7.2, 11.4, 13.2, 21., 22.6)):
        x, y = doff(s, rim(s)-1.5)
        scooter(p, x, y, DECK, degrees(atan2(on(s)[1][1], on(s)[1][0]))+(70, 100, 85)[k % 3], ('4a4d52', '23262b', '7a2f2c')[k % 3])
    for k, s in enumerate((3., 9.4, 17, 24.6, 33.5, 39, 45, 52)):
        x, y = doff(s, rim(s)-.62)
        pot(p, x, y, deck_z(s)-.03, 780+k, .27, ('7f9a3c', '5d7a3c')[k % 2])
    for s in (2, 15, 26, 36, 47, 58):
        x, y = doff(s, rim(s)-.5)
        post_lamp(p, x, y, deck_z(s), 4.2)
    # --- broad steps at the north end, towards Block 16 and the shuttle stop
    q, d, nn = on(0)
    with p.at(*q, 0, degrees(atan2(d[1], d[0]))-90):                      # +y looks along the deck (south), x points west... outward is -x
        n = 17
        rise = .16
        a, b = -rim(0), -1.2
        p.stairs(a, b, -n*.32, DECK-n*rise, n, rise, .32, 'granite', 'a59a8e')
        for x in (a+.12, b-.1):
            p.rail([(x, -n*.32, DECK-n*rise), (x, 0, DECK)], .95, STEEL, 1.5, 3 if lod == 0 else 0)
        p.box(a-.2, a, -n*.32, 0, -26.5, DECK-n*rise+.3, 'concrete', wall, skip='b')
        p.box(b, .3, -.25, 0, -26.5, DECK+.16, 'concrete', wall, skip='b')
        p.rail([(b, -.12, DECK+.16), (0, -.12, DECK+.16)], 1., STEEL, 1., 3)
        p.box(a-.2, b+.2, -n*.32-1.8, -n*.32, -26.5, DECK-n*rise+.01, 'concrete', 'a9a196', skip='b')
        p.walk([(a-.2, -n*.32-1.8), (b+.2, -n*.32-1.8), (b+.2, -n*.32), (a-.2, -n*.32)], DECK-n*rise+.01)
