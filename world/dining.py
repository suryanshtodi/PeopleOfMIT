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


def counter(p, x0, x1, z, id, label, title, menu, seed=1, tint='d9b21c', top=2.35, y=0., wall=CREAM, look='steel', board='MENU'):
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
        p.sign(board, x0+(x1-x0)*.72, D-.02, hi-.42, (x1-x0)*.46, .62, fg='f6f1dd', bg='24302a', sub=menu)
    if title:                                                           # no title where a low canopy would cut the board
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


# The map outline of FC2 includes the deck (the road runs right along it), so the hall stands about 8 m behind it.
# The owner's photo from Block 17 shows a leaf-shaped roof: curved road side, straight ends, sharp corners.
EAST = _curve([(339.5, -162.5), (345.4, -169.8), (349.9, -178.4), (353.1, -188.), (355.2, -198.), (356.2, -207.), (356.5, -214.5), (356.2, -221.)])
EDGE = _curve([(343., -153.6), (347., -157.9), (352.7, -164.3), (357.3, -171.6), (361., -182.), (363.5, -194.), (364.2, -205.4), (363.8, -216.)])
LEN = EAST.length
BACK = [(315.05, -179.6), (323.2, -191.6), (325.7, -203.2), (326.1, -218.9)]           # west wall, north to south
LIP = [(312.4, -180.6), (320.7, -192.4), (323.1, -203.5), (323.5, -220.)]              # balcony and roof edge on that side
F2, DECK, PIT = -19.9, -20.8, -22.46              # hall floor, road-side deck, amphitheatre floor
WT = F2+6.95                                      # wall top on the road side
RE, RW, FD = F2+8.6, F2+5.15, 1.1                 # roof edge heights, east and west, and fascia depth
OCHRE, SOFFIT, FIN, PALE = 'e6b06c', 'cf8d4e', 'c98a55', 'eadccb'
IN0, IN1 = 26., 37.                               # entrance recess
FINS = [2+4*k for k in range(7)]+[37+3.9*k for k in range(8)]
BEND, OUT2 = 44., 69.                             # past BEND the deck runs straight on and sinks to the road at OUT2


def on(s):
    s = min(max(s, 0), LEN)
    a, b = EAST.interpolate(max(0, s-.4)), EAST.interpolate(min(LEN, s+.4))
    q = EAST.interpolate(s)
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
        hall_front(p, lod)
        hall_entrance(p, lod)
        hall_roof(p, lod)
        hall_ends(p, lod)
        hall_back(p, lod)


def hall_front(p, lod):
    """Road side: glazed bays between tapered fins."""
    glass = '39454b'
    pairs = [(a, b) for a, b in zip([0]+FINS, FINS+[LEN]) if a != IN0 and b-a > .3]
    if lod == 2:
        pairs = [(0, 13), (13, IN0), (IN1, 49), (49, LEN)]
    for i, (a, b) in enumerate(pairs):
        with chord(p, a, b) as L:
            lo, g0, g1 = -27., F2+.85, F2+5.7
            p.face([(0, 0, lo), (L, 0, lo), (L, 0, g0), (0, 0, g0)], 'plaster', PALE)
            p.face([(0, 0, g1), (L, 0, g1), (L, 0, WT), (0, 0, WT)], 'plaster', PALE)
            if lod == 2:
                p.face([(0, 0, g0), (L, 0, g0), (L, 0, g1), (0, 0, g1)], 'windows', glass, uv=[(0, 0), (round(L/2), 0), (round(L/2), 4), (0, 4)])
                continue
            m = 2 if b-a > 3 else 1
            rows = [g0, g0+1.4, g0+2.55, g0+3.65, g1]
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
                weather(p, 0, L, g0-.14, 1., 2, PALE, 70+i, 'plaster', w=.35)
    prof = [(-.1, -26), (.78, -26), (.78, F2+3.2), (1.95, WT+.3), (-.1, WT)]
    for i, s in enumerate(FINS):
        if lod == 2 and i % 2:
            continue
        q, d, _ = on(s)
        with p.at(*q, 0, degrees(atan2(-d[1], -d[0]))):
            for x, sg in ((-.21, -1), (.21, 1)):
                tint = FIN if sg > 0 else mix(FIN, '000000', .06)
                toward(p, [(x, -r, z) for r, z in (prof[0], prof[1], prof[2], (-.1, F2+3.2))], (sg, 0, 0), 'paint', tint)
                toward(p, [(x, -r, z) for r, z in ((-.1, F2+3.2), prof[2], prof[3], prof[4])], (sg, 0, 0), 'paint', tint)
            for (r0, z0), (r1, z1) in ((prof[1], prof[2]), (prof[2], prof[3])):
                p.face([(-.21, -r0, z0), (.21, -r0, z0), (.21, -r1, z1), (-.21, -r1, z1)], 'paint', mix(FIN, 'ffffff', .1))
            if lod == 0:                                               # cladding joints
                for k in range(1, 7):
                    z = F2-.4+1.1*k
                    r = .78+max(0, (z-F2-3.2)/(WT+.3-F2-3.2))*1.17
                    p.box(-.217, .217, -r-.007, 0, z-.012, z+.012, 'paint', '6d4124', skip='ntb')
        p.block([off(s-.22, 0), off(s-.22, .8), off(s+.22, .8), off(s+.22, 0)], DECK-.2, WT)


def hall_entrance(p, lod):
    dep = 3.4
    with chord(p, IN0, IN1) as L:
        top, cx = WT, L*.42
        p.face([(0, dep, F2+3.7), (L, dep, F2+3.7), (L, dep, top), (0, dep, top)], 'plaster', PALE)
        toward(p, [(0, 0, top), (L, 0, top), (L, dep, top), (0, dep, top)], (0, 0, -1), 'paint', SOFFIT)
        for x, s in ((0, 1), (L, -1)):
            toward(p, [(x, 0, -26), (x, dep, -26), (x, dep, top), (x, 0, top)], (s, 0, 0), 'plaster', 'efe3d3')
        p.flat(rect2(0, 0, L, dep), F2, 'granite_dark', '6f6660')
        p.walk([(0, 0), (L, 0), (L, dep), (0, dep)], F2)
        if lod == 2:
            p.face([(0, dep, F2), (L, dep, F2), (L, dep, F2+3.7), (0, dep, F2+3.7)], 'glass', '8fb0b2')
        else:
            with p.at(0, dep):
                curtain(p, 0, cx-.35, F2, F2+3.7, 4, 3, '8fb0b2', joint='d9dedd', seed=31, bar=.07)
                curtain(p, cx+.35, L, F2, F2+3.7, 5, 3, '8fb0b2', joint='d9dedd', seed=32, bar=.07)
                for lo, hi in ((F2+4.2, F2+4.8), (F2+5.7, F2+6.4)):
                    curtain(p, .5, cx-.5, lo, hi, 5, 1, '7f9a9b', y=-.02, joint='3a4144', seed=int(-lo*10) % 50)
                    curtain(p, cx+.5, L-.5, lo, hi, 6, 1, '7f9a9b', y=-.02, joint='3a4144', seed=int(-hi*10) % 50)
                for a, b in ((L*.6, L*.6+1.9), (cx-2.4, cx-.6)):
                    double_door(p, a, b, F2, 'e3e6e4', '9cbcbd')
                for k, x in enumerate((1.2, 2.4, L-1.4)):
                    poster(p, x, -.09, F2+1.1, .8, 1.1, 80+k)
        for x, y in ((cx, dep-.3), (cx, .4)):
            p.box(x-.3, x+.3, y-.3, y+.3, F2, top if y > 1 else F2+4., 'plaster', 'f1ebe0', skip='tb')
            p.block(rect2(x-.3, y-.3, x+.3, y+.3), F2, F2+4)
        # broad flat porch slab with slanting struts; its top is dark with rain
        x0, x1, y0 = -1.4, L+.7, -5.
        p.box(x0, x1, y0, 1.1, F2+3.95, F2+4.25, 'plaster', 'e9d9c4', top=('concrete', '98938a'))
        p.box(x0-.05, x1+.05, y0-.06, y0, F2+3.88, F2+4.31, 'metal', 'efe7da')
        for k in range(6):
            x = .2+k*(L-.4)/5
            p.tube([(x, dep, F2+5.5), (x, -3.4, F2+4.28)], .07, 'metal', 'c08c62', 8)
        for k in range(4):
            x = L*(k+.5)/4
            p.light(x, .6, F2+3.7, 'tube', 'eaf3ff', 1.)
            tube(p, x, .4, F2+3.95)
        p.block(rect2(0, dep-.1, L, dep+.4), F2-.5, WT)
        p.spot('fc2-door', 'info', L*.6+.95, dep-1.1, F2, 90, name='Food Court 2')


def double_door(p, a, b, z, frame, glass, h=2.4):
    """Closed glazed double door on a wall frame."""
    p.box(a-.06, b+.06, -.08, 0, z, z+h+.1, 'metal', frame, skip='nb')
    p.face([(a, -.085, z+.05), (b, -.085, z+.05), (b, -.085, z+h), (a, -.085, z+h)], 'glass', glass, a=30)
    if p.lod == 0:
        m = (a+b)/2
        for x, w in ((a+.05, .06), (b-.05, .06), (m, .09)):
            p.box(x-w/2, x+w/2, -.1, -.08, z+.05, z+h, 'metal', frame, skip='nb')
        for u in (z+.1, z+h-.05):
            p.box(a, b, -.1, -.08, u-.05, u+.05, 'metal', frame, skip='new')
        for s in (-.12, .12):
            p.box(m+s-.02, m+s+.02, -.15, -.09, z+.9, z+1.35, 'metal', STEEL, skip='n')


def _roof_rows(n):
    """Matching stations along the west and east roof edges."""
    west, cut = LineString(LIP), [0]
    for a, b in zip(LIP, LIP[1:]):
        cut.append(cut[-1]+hypot(b[0]-a[0], b[1]-a[1])/west.length)
    f = sorted({round(k/n, 4) for k in range(n+1)} | {round(c, 4) for c in cut})
    out = []
    for t in f:
        q = west.interpolate(t, normalized=True)
        e = off(t*LEN, 3.5)
        out.append(((q.x, q.y), e if t < 1 else (359.8, -222.)))
    return out


def hall_roof(p, lod):
    rows = _roof_rows((44, 14, 6)[lod])
    zb = RE-FD
    at = lambda r, t, up=0.: (*lerp(r[0], r[1], t), RW+(RE-RW)*t-.3+up)
    for a, b in zip(rows, rows[1:]):
        for t0, t1 in ((0, .5), (.5, 1)):
            toward(p, [at(a, t0), at(a, t1), at(b, t1), at(b, t0)], (0, 0, 1), 'concrete', '55534f')
        for q0, q1, hi, lo, east in ((a[1], b[1], RE, zb, True), (b[0], a[0], RW, RW-1.55, False)):
            m = ((q0[0]+q1[0])/2, (q0[1]+q1[1])/2)
            out = (m[0]-340, m[1]+193, 0)
            f = rows.index(a)/len(rows)
            box_ = lod < 2 and (.05 < f < .17 if east else .06 < f < .22)
            toward(p, [(*q0, lo), (*q1, lo), (*q1, hi), (*q0, hi)], out, 'paint', '8a8074' if box_ else mix(OCHRE, 'f0c98f', .5*noise(m[1], m[0], 3.)))
            toward(p, [(*q0, hi), (*q1, hi), (*lerp(q1, (340, -193), .01), hi), (*lerp(q0, (340, -193), .01), hi)], (0, 0, 1), 'concrete', 'b9a68a')
            if lod == 0:
                s = hypot(*out[:2])
                e = (out[0]/s*.03, out[1]/s*.03)
                x, y = q0[0]+e[0], q0[1]+e[1]
                p.tube([(x, y, lo), (x, y, hi)], .05 if box_ else .012, 'metal', 'a89f92' if box_ else '9a7443', 4)
                if box_:
                    for z in (lo+.05, (lo+hi)/2, hi-.02):
                        p.tube([(x, y, z), (q1[0]+e[0], q1[1]+e[1], z)], .035, 'metal', 'a89f92', 4)
    # soffits: rising outward over the road side, flat over the balcony
    n = (60, 20, 6)[lod]
    for k in range(n):
        s0, s1 = LEN*k/n, LEN*(k+1)/n
        toward(p, [(*off(s0, 0), WT), (*off(s1, 0), WT), (*off(s1, 3.5), zb), (*off(s0, 3.5), zb)], (0, 0, -1), 'paint', SOFFIT)
    for a, b, c, d in zip(BACK, BACK[1:], LIP, LIP[1:]):
        toward(p, [(*a, RW-1.75), (*b, RW-1.75), (*d, RW-1.55), (*c, RW-1.55)], (0, 0, -1), 'paint', SOFFIT)
    # fascia of the two straight ends, sloping with the roof
    for q0, q1, out in ((rows[0][1], rows[0][0], (-1, 1, 0)), (rows[-1][0], rows[-1][1], (0, -1, 0))):
        u, v = (RE, RW) if q0 == rows[0][1] else (RW, RE)
        toward(p, [(*q0, u-FD), (*q1, v-FD), (*q1, v), (*q0, u)], out, 'paint', OCHRE)
        c0, c1 = lerp(q0, (340, -193), .03), lerp(q1, (340, -193), .03)
        toward(p, [(*q0, u-FD), (*q1, v-FD), (*c1, v-FD), (*c0, u-FD)], (0, 0, -1), 'paint', SOFFIT)
    if lod == 2:
        q = [at(rows[k], t, .15) for k, t in ((1, .1), (1, .85), (-2, .8), (-2, .1))]
        toward(p, q, (0, 0, 1), 'solar', 'c9ccd6')
        return
    # four blocks of solar panels with service gaps
    span = lambda f: next(r for k, r in enumerate(rows) if k/(len(rows)-1) >= f)
    for f0, f1 in ((.06, .47), (.52, .95)):
        for t0, t1 in ((.10, .45), (.49, .87)):
            m = 9 if lod == 0 else 1
            A, B = span(f0), span(f1)
            c = [at(A, t0, .28), at(A, t1, .28), at(B, t1, .28), at(B, t0, .28)]
            for k in range(m):
                g = .04 if m > 1 else 0
                u, v = (k+g)/m, (k+1-g)/m
                toward(p, [lerp(c[0], c[3], u), lerp(c[1], c[2], u), lerp(c[1], c[2], v), lerp(c[0], c[3], v)], (0, 0, 1), 'solar', 'd4d7e2')
            if lod == 0:
                for q0, q1 in zip(c, c[1:]+c[:1]):
                    p.tube([q0, q1], .03, 'metal', 'b9bcbe', 4)
    # name board standing on the road-side edge, near the south end
    with chord(p, 46., 53.4, 3.3) as L:
        p.box(0, L, -.05, .05, RE-.05, RE+1.05, 'paint', 'f2efe8')
        for x in (.6, L/2, L-.6):
            p.tube([(x, .05, RE+.9), (x, .9, RE-.25)], .03, 'metal', '7d8183', 4)
        p.sign('FOOD COURT-2', L/2, -.07, RE+.5, L-.4, .85, fg='1f2022', bg='f2efe8')
    # tank shed with a blue curved sheet on the south-west corner, duct and white condensers
    with p.at(328.2, -215.6, RW+.05, 92):
        for k in range(3):
            tank(p, -1.7+k*1.7, 0, -.2, .62, 1.5, '2f62a8')
        for k in range(6):
            a, b = k/6, (k+1)/6
            h = lambda t: 1.75+.7*sin(pi*(.12+.5*t))
            q = [(-2.9, -1.7+3.6*a, h(a)), (2.9, -1.7+3.6*a, h(a)), (2.9, -1.7+3.6*b, h(b)), (-2.9, -1.7+3.6*b, h(b))]
            toward(p, q, (0, 0, 1), 'sheet_metal', '4f95c4'); toward(p, [(x, y, z-.02) for x, y, z in q], (0, 0, -1), 'sheet_metal', '8fb3c8')
        for x in (-2.7, 2.7):
            for y in (-1.5, 1.7):
                p.tube([(x, y, -.4), (x, y, 1.95 if y < 0 else 2.35)], .04, 'metal', '6d7173', 5)
    for k in range(5):
        with p.at(317.6+k*1.5, -181.4+k*1.9, RW+.1, 55):
            p.box(-.45, .45, -.2, .2, 0, .75, 'metal', 'dfe1dc')


def hall_ends(p, lod):
    """The two straight end walls, whose tops follow the roof."""
    for i, (a, b, za, zb) in enumerate(((off(0, 0), BACK[0], RE-FD, RW-FD), (BACK[3], off(LEN, 0), RW-FD, RE-FD))):
        L = hypot(b[0]-a[0], b[1]-a[1])
        m = int(L//3.7)
        ops = []
        for k in range(m):
            c = L*(k+.5)/m
            ops.append(dict(x0=c-1.1, x1=c+1.1, z0=F2+1, z1=F2+2.7, frame='4a4f52', glass='5b6c72'))
            if k % 2 and i:
                ops.append(dict(x0=c-.75, x1=c+.75, z0=-22.4, z1=-20.4, fill='louvre', frame='7d8587'))
        hi = F2+3.3
        p.wall(a, b, -26, hi, 'plaster', PALE, ops)
        with p.along(a, b):
            p.face([(0, 0, hi), (L, 0, hi), (L, 0, zb+.05), (0, 0, za+.05)], 'plaster', PALE)
            p.box(0, L, -.12, .02, F2-.2, F2+.05, 'plaster', 'f0e6d8', skip='n')
            weather(p, 0, L, F2-.2, 2., int(L/4), PALE, 95+i, 'plaster')
            weather(p, 0, L, hi+.6, 2., int(L/4), PALE, 92+i, 'plaster')
            if i == 0:
                g = lambda x: max(ground_at(p, x, -.8), ground_at(p, x, -.2))+.02
                for x in (5, 7, 24):
                    duct(p, x, -19.4, F2+4.6)
                gas_cage(p, 20.4, 23., g(21.7), 0, 5)
                sinks(p, 10, 13, g(11.5))
            else:
                for x in (18, 21, 24):
                    ac(p, x, F2+3.6)
            for k in range(1, int(L//9)+1):
                bulkhead(p, min(L-1, k*9-4), -18.4 if i == 0 else -20)


def hall_back(p, lod):
    """Amphitheatre side: balcony with a yellow edge, dark glass bays, red sheet lean-to below."""
    CEIL, DARK, YEL = RW-1.7, '273036', 'e8b429'
    segs = list(zip(BACK, BACK[1:], LIP, LIP[1:]))
    glazed = {0: (9.6, None), 1: (0, None), 2: (0, 5.)}                 # metres of each wall that are glass
    for i, (a, b, c, d) in enumerate(segs):
        with p.along(a, b) as L:
            g0, g1 = glazed[i][0], glazed[i][1] or L
            p.face([(0, 0, -26), (L, 0, -26), (L, 0, F2), (0, 0, F2)], 'plaster', 'a59680')
            for u, v in ((0, g0), (g1, L)):
                if v-u < .1:
                    continue
                ops = [dict(x0=u+(v-u)*f-.7, x1=u+(v-u)*f+.7, z0=F2+1.95, z1=F2+2.55, frame='3a3e40', glass='4a5558', nx=2, nz=1) for f in ((.3, .72) if lod == 0 else ())]
                with p.at(0, 0):
                    p.wall((u, 0), (v, 0), F2, CEIL, 'plaster', 'e6d0ae', [dict(o, x0=o['x0']-u, x1=o['x1']-u) for o in ops])
                if v-u > 2:
                    weather(p, u, v, CEIL, .8, int((v-u)/2), 'e6d0ae', 130+i, 'plaster', w=.35)
            n = 1 if i != 1 else 2
            if lod < 2:
                for k in range(n):
                    u, v = g0+(g1-g0)*k/n, g0+(g1-g0)*(k+1)/n
                    curtain(p, u+.15, v-.15, F2+.02, CEIL-.05, 4 if i == 1 else 3, 2, DARK, joint='14181a', seed=50+i*3+k)
                    if i != 1:
                        m = (u+v)/2
                        double_door(p, m-.95, m+.95, F2+.02, 'ece0c4', '40494d')
                    for x in (u, v):
                        p.box(x-.17, x+.17, -.22, .02, F2, CEIL, 'plaster', 'dcc6a2', skip='tbn')
            else:
                p.face([(g0, 0, F2), (g1, 0, F2), (g1, 0, CEIL), (g0, 0, CEIL)], 'glass', DARK)
        with p.along(c, d) as L:                                        # slab edge, rail and downlights
            nn, mm = (max(1, round(L/.7)), 3) if lod == 0 else (1, 1)
            soot = lambda w, h: mix(YEL, '2e2c22', min(.88, max(0, noise(w*1.3+i*30, 3+h*.6, 1.)*.7+noise(w*3.7+i*30, 9+h, 1.)*.5-.62)*2.7))
            for k in range(nn):
                u, v = L*k/nn, L*(k+1)/nn
                for j in range(mm):
                    s, t = j/mm, (j+1)/mm
                    z = lambda f: F2-.75+.75*f
                    blend(p, [(u, 0, z(s)), (v, 0, z(s)), (v, 0, z(t)), (u, 0, z(t))], 'plaster', [soot(u, s), soot(v, s), soot(v, t), soot(u, t)] if lod == 0 else [YEL]*4)
        toward(p, [(*a, F2), (*b, F2), (*d, F2), (*c, F2)], (0, 0, 1), 'floor_tile', 'b3a48c')
        toward(p, [(*a, F2-.75), (*b, F2-.75), (*d, F2-.75), (*c, F2-.75)], (0, 0, -1), 'plaster', '8f8577')
        p.walk([a, b, d, c], F2)
        if lod < 2:
            for f in (.25, .75):
                x, y = lerp(lerp(a, b, f), lerp(c, d, f), .5)
                p.face([(x-.12, y+.12, RW-1.67), (x+.12, y+.12, RW-1.67), (x+.12, y-.12, RW-1.67), (x-.12, y-.12, RW-1.67)], 'glow', 'fff3dc', a=40)
                p.light(x, y, RW-1.9, 'wall', 'fff0d6', .7)
    if lod < 2:
        with p.along(BACK[1], BACK[2]) as L:
            p.spot('fc2-back', 'info', L/2, -1., F2, 90, name='Food Court 2, amphitheatre side')
        pts = [lerp(LIP[k], BACK[k], .05) for k in range(4)]
        gate = LineString(pts)
        bars = 5 if lod == 0 else 0
        run = [gate.interpolate(s) for s in (3.4, 9, 14.3, 20, 25.7, 32, 38.4)]
        p.rail([(q.x, q.y, F2) for q in run], 1.05, STEEL, 1.5, bars)
        p.rail([(*pts[0], F2), (*lerp(pts[0], pts[1], .1), F2)], 1.05, STEEL, 1.5, bars)
        p.rail([(*lerp(BACK[0], LIP[0], .02), F2), (*pts[0], F2)], 1.05, STEEL, 1.5, bars)
        p.rail([(*pts[3], F2), (*lerp(BACK[3], LIP[3], .02), F2)], 1.05, STEEL, 1.5, bars)
        p.rail([(gate.interpolate(40.6).x, gate.interpolate(40.6).y, F2), (*pts[3], F2)], 1.05, STEEL, 1.5, bars)
        # red corrugated store under the north part, with its low lean-to
        with p.along(lerp(LIP[0], LIP[1], .42), lerp(LIP[1], LIP[2], .08)) as L:
            n = round(L/.25) if lod == 0 else 1
            for k in range(n):
                u, v = L*k/n, L*(k+1)/n
                t = mix('a83a2c', '7d2a22', .5*(k % 2))
                p.face([(u, .1, PIT), (v, .1, PIT), (v, .1, F2-.75), (u, .1, F2-.75)], 'sheet_metal', t)
                toward(p, [(u, .1, PIT+1.05), (v, .1, PIT+1.05), (v, -2.5, PIT+.45), (u, -2.5, PIT+.45)], (0, 0, 1), 'sheet_metal', mix(t, 'c8614a', .4))
            p.box(-.1, L+.1, -2.62, -2.45, PIT-.6, PIT+.42, 'plaster_old', 'b5ab9b', skip='b')
            for x in (-.1, L):
                p.box(x, x+.1, -2.6, .1, PIT-.6, PIT+.42, 'plaster_old', 'b5ab9b', skip='b')
            p.block(rect2(-.1, -2.6, L+.1, .2), PIT-1, F2-.8)
    # stairs from both ends of the balcony, down to the paving
    for t, w in ((2.4, 1.8), (39.5, 1.8)):
        q = LineString(LIP).interpolate(t)
        i = 0 if t < 10 else 2
        a, b = LIP[i], LIP[i+1]
        with p.at(q.x, q.y, 0, degrees(atan2(b[1]-a[1], b[0]-a[0]))):
            n = 16
            rise = (F2-PIT)/n
            p.stairs(-w/2, w/2, -n*.3, PIT, n, rise, .3, 'granite', '7f4a3c', collide=True)
            for x in (-w/2+.05, w/2-.05):
                p.rail([(x, -n*.3, PIT), (x, 0, F2)], .95, STEEL, 1.4, 4 if lod == 0 else 0)
            p.block(rect2(-w/2, -1.9, w/2, 0), PIT-1, PIT+1.4)
    # collision: hall with the entrance cut out
    dep = 3.4
    S = [LEN*k/40 for k in range(41)]
    notch = [off(IN0, 0), off(IN0, -dep), off(IN1, -dep), off(IN1, 0)]
    pts = [off(s, 0) for s in S if s < IN0]+notch+[off(s, 0) for s in S if s > IN1]+BACK[::-1]
    p.block(Polygon(pts).buffer(0), -28, RW-.3)
    for a, b, c, d in segs:
        p.block([a, b, d, c], F2-.75, F2-.06)


# ---- amphitheatre behind Food Court 2 ----
OX, OY, RIM = 330., -203., 27.3                                       # retaining wall arc, agreed with the terrain pit
CX, R0, ROWS, DEEP = 337., 25.6, 6, 1.55                              # flatter arcs of the seats, centred further east


@piece('fc2-amph', (312., -203., PIT), ranges=(110, 340, 1300))
def fc2_amph(p, lod):
    real(p)
    ox, oy, oz = p.origin
    with p.at(-ox, -oy, -oz):
        amph(p, lod)


def amph(p, lod):
    pol = lambda r, a, *z: (OX+r*cos(radians(a)), OY+r*sin(radians(a)), *z)
    seat, moss, out = 'e2d4ae', '6f6a58', RIM+.4
    top_z = PIT+.35*ROWS
    south = lambda x: -220.5-(x-308.8)*.108                              # face of the south wall, along the pit edge
    bowl = Polygon([pol(RIM, a) for a in range(140, 221, 2)]+[(309.4, south(309.4)), (324.5, south(324.5)), (326, -203), (323, -191.5), (315.4, -179.8), (311, -182)])
    cut = Polygon([pol(9, 148), pol(40, 148), (290, -240), (326, -240), (326, -222.4), (322, -215)])   # the seats stop at the north aisle
    ring = lambda k: Point(CX, OY).buffer(R0+k*DEEP, quad_segs=48 if lod == 0 else 16)
    area = [bowl.intersection(cut).difference(ring(k)) for k in range(ROWS)]
    # --- paving
    n = 8 if lod == 0 else 3 if lod == 1 else 1
    for k in range(n):
        s = bowl.difference(area[0]).intersection(rect2(290, -223+44*k/n, 340, -223+44*(k+1)/n))
        p.flat(s, PIT, 'paver_red', mix('a4564a', '8b7058', noise(k*1.7, 5, 1.)))
        for g in sh.get_parts(s):
            if g.geom_type == 'Polygon' and g.area > .05:
                p.walk(sh.orient_polygons(g), PIT)

    def worn(x, y):
        v = noise(x*1.1, y*1.1, 1.)*.55+noise(x*3.1, y*3.1, 1.)*.45
        return mix(mix(seat, 'c4b48a', v), moss, max(0, noise(x*.6+40, y*.6, 1.)-.66)*1.7)
    # --- curved terraces, each a slab with a worn top and a mossy riser
    fine = [rect2(290, -223+1.5*j, 340, -221.5+1.5*j) for j in range(27)] if lod == 0 else [rect2(290, -230, 340, -180)]
    for k in range(ROWS):
        z = PIT+.35*(k+1)
        tread = area[k].difference(area[k+1]) if k < ROWS-1 else area[k]
        for j, cell in enumerate(fine):
            for g in sh.get_parts(tread.intersection(cell)):
                if g.geom_type != 'Polygon' or g.area < 1e-3:
                    continue
                for t in sh.constrained_delaunay_triangles(g).geoms:
                    q = [c[:2] for c in list(sh.orient_polygons(t).exterior.coords)[:3]]
                    blend(p, [(*c, z) for c in q], 'concrete', [worn(*c) for c in q] if lod == 0 else [seat]*3)
        for cell in (rect2(290, -223+7*j, 340, -216+7*j) for j in range(6)):
            for g in sh.get_parts(tread.intersection(cell)):
                if g.geom_type == 'Polygon' and g.area > .05:
                    g = sh.orient_polygons(g.simplify(.02))
                    p.walk(g, z); p.block(g, PIT-1, z-.03)
        line = [c[:2] for c in area[k].exterior.coords]
        for a, b in zip(line, line[1:]):
            m = ((a[0]+b[0])/2, (a[1]+b[1])/2)
            if hypot(m[0]-OX, m[1]-OY) > RIM-.1 or m[1] < south(m[0])+.05:
                continue
            c = [mix(seat, moss, .25+.6*max(0, noise(u*1.5, v*1.5, 1.)-.4)) for u, v in (b, a)]
            blend(p, [(*b, z-.35), (*a, z-.35), (*a, z), (*b, z)], 'concrete', [mix(c[0], moss, .35), mix(c[1], moss, .35), c[1], c[0]])
        for j in range(9) if k else ():
            a = 152+7*j
            x, y = CX+(R0+k*DEEP+.22)*cos(radians(a)), OY+(R0+k*DEEP+.22)*sin(radians(a))
            if abs(a-180) > 3 and area[k].buffer(-.2).contains(Point(x, y)):
                with p.at(x, y, 0, a-90):
                    p.spot(f'fc2-amph-{k}{j+1:02d}', 'seat', 0, 0, z)
        if lod == 0:                                                    # half steps along the middle aisle
            p.box(CX-R0-k*DEEP, CX-R0-k*DEEP+.42, OY-.8, OY+.8, z-.35, z-.175, 'concrete', mix(seat, moss, .2), skip='wb')
    if lod < 2:
        p.rail([(CX-R0-k*DEEP-.1, OY+.9, PIT+.35*(k+1)) for k in range(ROWS)], .95, STEEL, 1.6, 1)
    # --- stained retaining walls that follow the slope outside
    m = 26 if lod == 0 else 10 if lod == 1 else 4
    deg = [140+80*k/m for k in range(m+1)]
    rim_z = lambda a: max(-19.4, place.ground(*pol(out+2.2, a))+.75)
    for a, b in zip(deg, deg[1:]):
        inside = 148 < a and lod < 2
        wall_seg(p, pol(RIM, a), pol(RIM, b), top_z-.2 if inside else PIT, rim_z(a), rim_z(b), (-cos(radians(a)), -sin(radians(a)), 0), .45)
    wall_seg(p, pol(RIM, 140), (311.1, -182.), PIT, rim_z(140), PIT+.7, (1, -.6, 0), .45)
    g = lambda x: max(PIT+.6, place.ground(x, south(x)-2.2)+.75)
    xs = [pol(RIM, 220)[0], 312.5, 316.5, 320.5, 324.4]
    for a, b in zip(xs, xs[1:]):
        wall_seg(p, (a, south(a)), (b, south(b)), PIT, rim_z(220) if a == xs[0] else g(a), g(b), (.108, 1, 0), .45)
    stage(p, lod)
    for a in (150, 170, 190, 210):
        x, y = pol(RIM+.2, a)
        g = place.ground(*pol(out+2.2, a))
        with p.at(x, y):
            p.cyl(0, 0, g, g+4.6, .05, 'metal', '55595c', 6, caps=False)
            with p.at(0, 0, 0, a+90):
                p.box(-.25, .25, -.5, -.05, g+4.4, g+4.6, 'metal', 'c9cdce')
                p.face([(-.22, -.48, g+4.395), (-.22, -.08, g+4.395), (.22, -.08, g+4.395), (.22, -.48, g+4.395)], 'glow', 'eef3ff', a=0)
            p.light(0, 0, g+4.3, 'flood', 'e8efff', .8)


def wall_seg(p, a, b, z0, za, zb, face, thick):
    """Straight piece of whitewashed retaining wall, black with mould towards the top."""
    white, black = 'e4dfd0', '3a3a33'
    n = max(1, round(hypot(b[0]-a[0], b[1]-a[1])/1.)) if p.lod == 0 else 1
    m = 3 if p.lod == 0 else 1
    L = hypot(*face[:2])
    o = (-face[0]/L*thick, -face[1]/L*thick)
    for k in range(n):
        u, v = k/n, (k+1)/n
        A, B, h0, h1 = lerp(a, b, u), lerp(a, b, v), za+(zb-za)*u, za+(zb-za)*v
        for j in range(m):
            s, t = j/m, (j+1)/m
            q = [(*A, z0+(h0-z0)*s), (*B, z0+(h1-z0)*s), (*B, z0+(h1-z0)*t), (*A, z0+(h0-z0)*t)]
            w = lambda P, h: mix(white, black, min(.85, max(0, noise(P[0]*.9+P[1], h*1.5+P[1]*.7, 1.)*1.1+h**3*.6-.72)+.15*(h < .05)))
            c = [w(A, s), w(B, s), w(B, t), w(A, t)]
            nx = unit3(*q[:3])
            if nx[0]*face[0]+nx[1]*face[1] < 0:
                q, c = q[::-1], c[::-1]
            blend(p, q, 'concrete', c)
        C, D = (A[0]+o[0], A[1]+o[1]), (B[0]+o[0], B[1]+o[1])
        toward(p, [(*A, h0), (*B, h1), (*D, h1), (*C, h0)], (0, 0, 1), 'concrete', '8f8b7e')
        toward(p, [(*C, z0), (*D, z0), (*D, h1), (*C, h0)], tuple(-x for x in face), 'concrete', 'a09c8f')
    c, d = (a[0]+o[0], a[1]+o[1]), (b[0]+o[0], b[1]+o[1])
    p.block([a, b, d, c], z0-1, max(za, zb)+.3)


def stage(p, lod):
    """Raised stage with a faded blue floor, just clear of the balcony."""
    with p.along((321.35, -194.6), (323.35, -211.8)) as L:
        y0, y1, h = -7.2, -.75, PIT+1.2
        side, red, blue = 'ddd5c0', 'a2594c', '86a9c6'
        n, m = (30, 3) if lod == 0 else (1, 1)
        grime = lambda w, f: mix(side, '34352c', min(.85, max(0, noise(w*1.5, 11+f*1.6, 1.)*.7+noise(w*4.1, 5+f*2, 1.)*.6-.68)*2.4+.12*(f < .1)+.1*(f > .9)))
        for k in range(n):                                               # pale sides with black moss patches
            u, v = L*k/n, L*(k+1)/n
            for j in range(m):
                a, b = j/m, (j+1)/m
                z = lambda f: PIT-.1+(h-PIT+.1)*f
                blend(p, [(u, y0, z(a)), (v, y0, z(a)), (v, y0, z(b)), (u, y0, z(b))], 'concrete', [grime(u, a), grime(v, a), grime(v, b), grime(u, b)])
        p.box(0, L, y0, y1, PIT-.4, h, 'concrete', mix(side, '34352c', .2), skip='stb')
        p.flat(rect2(0, y0, L, y1).difference(rect2(.75, y0+.75, L-.75, y1-.75)), h, 'concrete', red)
        c, r = (12, 5) if lod == 0 else (1, 1)
        w, d = (L-1.5)/c, (y1-y0-1.5)/r
        tint = lambda x, y: mix(blue, 'c3cbc4', min(.8, max(0, noise(x*1.6, y*1.6, 1.)*.8+noise(x*4, y*4, 1.)*.4-.4)*1.2))
        for i in range(c):
            for j in range(r):
                q = [(.75+w*(i+a), y0+.75+d*(j+b), h) for a, b in ((0, 0), (1, 0), (1, 1), (0, 1))]
                blend(p, q, 'concrete', [tint(x, y) for x, y, _ in q])
        p.walk([(0, y0), (L, y0), (L, y1), (0, y1)], h)
        p.block(rect2(0, y0, L, y1), PIT-1, h-.05)
        bars = 4 if lod == 0 else 0
        p.rail([(.1, y0+1.9, h), (.1, y1-.1, h), (L-.1, y1-.1, h), (L-.1, y0+2.6, h)], 1., STEEL, 1.5, bars)
        with p.at(0, y0+.1, 0, -90):                                      # four steps up at the north end
            p.stairs(-1.7, 0, -1.28, PIT, 4, .3, .32, 'concrete', 'a39c8b')
            p.rail([(-1.75, -1.28, PIT), (-1.75, 0, h)], .95, STEEL, 1.3, 2 if lod == 0 else 0)
        p.spot('fc2-stage', 'view', L/2, y0+2.2, h, -90, label='Amphitheatre stage')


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
    for s in (46.75, 50.65, 54.55):                                 # between the fins, so that people can pass
        k += 1
        q, d, nn = on(s)
        x, y = off(s, 1.25)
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
    # --- cross wall at the north end: the laterite bank runs straight into it (owner's pictures of the Block 16 road)
    q, d, nn = on(0)
    with p.at(*q, 0, degrees(atan2(d[1], d[0]))-90):                      # +y looks along the deck (south), outward is -x
        a = -rim(0)
        p.box(a, .3, -.28, 0, -28, DECK+.16, 'concrete', wall, skip='b'); p.block(rect2(a, -.28, .3, 0), -28, DECK+.16)
        p.rail([(a+.14, -.14, DECK+.16), (0, -.14, DECK+.16)], 1., STEEL, 1.4, 4 if lod == 0 else 0)


# ---- messes: shared parts ----
def site(p, a, b, base):
    """Local frame of a building: x along the front a->b, -y outside, z=0 at floor level `base`."""
    from contextlib import ExitStack
    s = ExitStack()
    s.enter_context(p.at(-p.origin[0], -p.origin[1], base-p.origin[2]))
    s.enter_context(p.along(a, b))
    s.ground = lambda x, y: ground_at(p, x, y)-base
    return s


def ground_at(p, x, y):
    e, n, _ = p.world((x, y, 0))
    return place.ground(e, n)


def gable(p, x0, x1, y0, y1, z, rise, over=.55, ends=.3, tint='7d4c38', wall='e9e4d8', mat='clay_tile', patches=0, seed=1, thick=.09, fascia='b3ab9d', wall_mat='plaster_old'):
    """Roof with its ridge along x over walls y0..y1 whose tops are at z, with gable walls and worn tiles."""
    m = (y0+y1)/2
    k = rise/(m-y0)
    n = 6 if p.lod == 0 and mat == 'clay_tile' else 1
    rnd = Random(seed)
    for s, ya in ((1, y0-over), (-1, y1+over)):
        za = z-over*k
        f = lambda t: (ya+(m-ya)*t, za+(z+rise-za)*t)
        for i in range(n):
            (u, h0), (v, h1) = f(i/n), f((i+1)/n)
            t = mix(tint, ('6a4232', '9b5a40', '6e4e40')[rnd.randrange(3)], rnd.random()*.35)
            toward(p, [(x0-ends, u, h0), (x1+ends, u, h0), (x1+ends, v, h1), (x0-ends, v, h1)], (0, 0, 1), mat, t)
        if p.lod < 2:
            (u, h0), (v, h1) = f(0), f(1)
            toward(p, [(x0-ends, u, h0-thick), (x1+ends, u, h0-thick), (x1+ends, v, h1-thick), (x0-ends, v, h1-thick)], (0, 0, -1), 'wood', '6b5140')
            toward(p, [(x0-ends, u, h0-thick-.05), (x1+ends, u, h0-thick-.05), (x1+ends, u, h0+.01), (x0-ends, u, h0+.01)], (0, -s, 0), 'paint', fascia)
            for x, sx in ((x0-ends, -1), (x1+ends, 1)):
                toward(p, [(x, u, h0-thick-.05), (x, v, h1-thick-.05), (x, v, h1+.01), (x, u, h0+.01)], (sx, 0, 0), 'paint', fascia)
        for _ in range(patches if p.lod == 0 else 0):
            t = .08+.8*rnd.random()
            (u, h0), (v, h1) = f(t), f(t+.28/hypot(m-ya, rise))
            a = x0+rnd.random()*(x1-x0-.5)
            w = .24*(1+rnd.randrange(3))
            toward(p, [(a, u, h0+.02), (a+w, u, h0+.02), (a+w, v, h1+.02), (a, v, h1+.02)], (0, 0, 1), mat, rnd.choice(('9b6e50', '9b5a3c', '5a3a2e', '8a6048')))
    if p.lod < 2 and mat == 'clay_tile':
        p.tube([(x0-ends, m, z+rise), (x1+ends, m, z+rise)], .1, mat, mix(tint, '5a4034', .3), 6 if p.lod == 0 else 4)
    if wall:
        for x, sx in ((x0, -1), (x1, 1)):
            toward(p, [(x, y0, z), (x, y1, z), (x, m, z+rise)], (sx, 0, 0), wall_mat, wall)


def lean(p, x0, x1, y0, y1, z0, z1, tint, posts, pt='7d8688', floor=0., bow=.14, fans=0, lamps=0):
    """Corrugated canopy along a wall: slightly bowed sheet from the low edge (y0, z0) up to (y1, z1), on thin posts."""
    n, m = (max(1, round((x1-x0)/.2)), 3) if p.lod == 0 else (1, 1)
    f = lambda t: (y0+(y1-y0)*t, z0+(z1-z0)*t+bow*sin(pi*t))
    for k in range(n):
        a, b = x0+(x1-x0)*k/n, x0+(x1-x0)*(k+1)/n
        c, e = (.03, 0) if k % 2 else (0, .03)
        for j in range(m):
            (u, h), (v, g) = f(j/m), f((j+1)/m)
            q = [(a, u, h+c), (b, u, h+e), (b, v, g+e), (a, v, g+c)]
            toward(p, q, (0, 0, 1), 'sheet_metal', mix(tint, '3f5a4c', .25*noise(a*.7, u*.9+7)))
            if p.lod < 2:
                toward(p, [(x, y, z-.012) for x, y, z in q], (0, 0, -1), 'sheet_metal', mix(tint, '3a3d3c', .45))
    if p.lod == 2:
        return
    p.box(x0, x1, y0+.06, y0+.12, z0-.12, z0-.02, 'metal', pt, skip='t')
    for k in range(posts):
        a = x0+.12+(x1-x0-.24)*k/max(1, posts-1)
        p.cyl(a, y0+.1, floor-.3, z0-.04, .04, 'metal', pt, 8 if p.lod == 0 else 4, caps=False)
        p.block(rect2(a-.07, y0+.03, a+.07, y0+.17), floor-.3, z0)
        if p.lod == 0:
            p.tube([(a, y0+.09, z0-.07), (a, (y0+y1)/2, (z0+z1)/2+bow-.05), (a, y1, z1-.05)], .025, 'metal', pt, 4)
    for k in range(fans if p.lod == 0 else 0):
        fan(p, x0+(x1-x0)*(k+.5)/fans, (y0+y1)/2, (z0+z1)/2+bow-.05)
    for k in range(lamps):
        tube(p, x0+(x1-x0)*(k+.5)/lamps, y0+.35, z0+.02, 1.2)


def fan(p, x, y, z, drop=.3, tint='e6e3da'):
    if p.lod == 0:
        p.box(x-.012, x+.012, y-.012, y+.012, z-drop, z, 'metal', '8b8f90', skip='tb')
        p.lathe([(0, z-drop-.12), (.1, z-drop-.1), (.11, z-drop-.02), (.04, z-drop)], 'paint', tint, 10, x, y)
        for k in range(3):
            with p.at(x, y, z-drop-.06, 25+120*k):
                for s in (1, -1):
                    toward(p, [(.1, -.05, 0), (.6, -.075, .012), (.6, .075, -.012), (.1, .05, 0)], (0, 0, s), 'paint', tint)


def slab(p, x0, x1, y0, y1, z, mat='concrete', tint='b3ab9c', low=-.6):
    """Raised floor with a step edge all round."""
    p.box(x0, x1, y0, y1, low, z, mat, mix(tint, '6b655a', .25), skip='b', top=(mat, tint))
    p.walk([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], z)
    p.block(rect2(x0, y0, x1, y1), low, z-.04)


def bars(p, x0, x1, z0, z1, y=0., tint='3b3f41', n=0):
    """Window grille on a wall frame."""
    if p.lod == 0:
        for k in range(n or round((x1-x0)/.14)+1):
            x = x0+(x1-x0)*k/((n or round((x1-x0)/.14)+1)-1)
            p.box(x-.008, x+.008, y-.03, y-.014, z0, z1, 'metal', tint, skip='tb')
        for z in (z0+.02, (z0+z1)/2, z1-.02):
            p.box(x0, x1, y-.034, y-.012, z-.01, z+.01, 'metal', tint, skip='ew')


def windows(L, n, w, z0, z1, frame='5a4034', glass='4c5659', m0=0., m1=0., **kw):
    """n equal windows spread over a wall of length L, clear of m0 and m1 at the ends."""
    s = (L-m0-m1)/n
    return [dict(x0=m0+s*(k+.5)-w/2, x1=m0+s*(k+.5)+w/2, z0=z0, z1=z1, frame=frame, glass=glass, **kw) for k in range(n)]


def bush(p, x0, x1, y, z, seed, r=.4, tint='4f7038'):
    for k in range(max(1, round((x1-x0)/(r*1.5)))):
        shrub(p, x0+r+k*r*1.5, y, z, r*(.85+.3*(k*7 % 3)/2), seed+k, tint)


def fridge(p, x, y, z, tint='b3202a', text='ICE CREAM', w=.62):
    """Upright drinks or ice-cream cabinet with a lit glass door."""
    p.box(x-w/2, x+w/2, y-.6, y, z, z+1.85, 'paint', tint, skip='bn')
    if p.lod == 0:
        p.face([(x-w/2+.05, y-.605, z+.25), (x+w/2-.05, y-.605, z+.25), (x+w/2-.05, y-.605, z+1.5), (x-w/2+.05, y-.605, z+1.5)], 'glass', '9fb3ba')
        rnd = Random(int(x*100))
        for r in range(4):
            for k in range(4):
                a = x-w/2+.09+k*(w-.16)/4
                p.box(a, a+.08, y-.612, y-.606, z+.3+r*.3, z+.46+r*.3+.06*rnd.random(), 'paint', rnd.choice(GOODS), skip='n')
        p.sign(text, x, y-.612, z+1.67, w-.04, .22, 'letters', 'ffffff', tint)
    p.block(rect2(x-w/2, y-.6, x+w/2, y), z, z+1.85)


# ---- Adithya Mess ----
ADITHYA_BOARD = 'ADITHYA'                                               # as on the board in the owner's photo 6338


@piece('adithya', (58.1, -80.9, -.56), ranges=(110, 320, 1300))
def adithya(p, lod):
    """Seen from the hostel road gate, looking east between Block 5 (left) and Block 6 (right)."""
    real(p)
    with site(p, (46.1, -76.3), (49.1, -89.6), -.56) as s:
        W1, D, E, CX1 = 13.63, 21.4, 4.1, 6.8
        white, black = 'ebe8df', '2b2c2d'
        # --- hall under two old tile roofs
        ops = [dict(x0=CX1-1.05, x1=CX1+1.05, z0=.02, z1=2.2, fill='void'), dict(x0=10.4, x1=12.9, z0=.95, z1=2.3, fill='void')]
        ops += [dict(x0=a, x1=b, z0=1., z1=2.1, frame='4a3a32', glass='3d474a', nx=3, nz=2) for a, b in ((.5, 2.), (2.6, 4.1))]
        p.wall((0, 0), (W1, 0), -.6, 2.8, 'plaster_old', 'b9b0a2', ops)
        p.face([(0, 0, 2.8), (W1, 0, 2.8), (W1, 0, E), (0, 0, E)], 'plaster_old', white)
        for a, b, n in (((W1, 0), (W1, D), 7), ((0, D), (0, 0), 7)):
            p.wall(a, b, -.6, E, 'plaster_old', white, windows(D, n, 1.5, 1.7, 2.9, fill='louvre', m0=.8, m1=.8) if lod == 0 else [])
        p.wall((W1, D), (0, D), -.6, E, 'plaster_old', white, [dict(x0=1.2, x1=2.3, z0=.0, z1=2.15, fill='door', frame='5a4034', glass='6b4a38'), *(dict(x0=x, x1=x+1.6, z0=1.3, z1=2.5, fill='louvre', frame='6d5a4c') for x in (4., 7., 10.2))])
        gable(p, 0, W1, 0, D*.52, E, 2.25, .5, .15, '66402f', white, patches=34, seed=5)
        gable(p, 0, W1, D*.52, D, E, 2.1, .4, .15, '5f3c2d', white, patches=20, seed=6)
        p.face([(0, D*.52, E), (W1, D*.52, E), (W1, D*.52+.01, E), (0, D*.52+.01, E)], 'concrete', '6a6258')
        p.box(-.02, W1+.02, -.05, 0, E-.12, E, 'plaster_old', 'f2efe6', skip='n')
        p.block(Polygon([(0, 0), (10.4, 0), (10.4, .9), (12.9, .9), (12.9, 0), (W1, 0), (W1, D), (0, D)]), -1, E)
        p.block(rect2(0, D*.1, W1, D*.9), E, E+1.4)
        weather(p, 0, W1, E-.1, .9, 9, white, 11)
        with p.at(0, 0):
            double_door(p, CX1-1.05, CX1+1.05, .02, '5f3a33', '3b2f2c', 2.18)
        p.box(2.9, 4.5, -.1, -.02, 3.52, 4.06, 'wood', '8a6a50', skip='n')
        p.sign(ADITHYA_BOARD, 3.7, -.115, 3.88, 1.45, .28, 'letters', 'f3ead4', '8a6a50')
        p.sign('MESS', 3.7, -.115, 3.64, .8, .21, 'letters', 'f3ead4', '8a6a50')
        # --- black gable canopy over the entrance, on maroon posts
        c0, c1, e0, ap, out = CX1-3.1, CX1+3.1, 2.4, 3.2, -4.4
        for sg, xe in ((-1, c0), (1, c1)):
            q = [(xe, out, e0), (xe, 0, e0), (CX1, 0, ap), (CX1, out, ap)]
            toward(p, q, (0, 0, 1), 'fabric', black); toward(p, [(x, y, z-.03) for x, y, z in q], (0, 0, -1), 'fabric', '3a3b3c')
            if lod < 2:
                toward(p, [(xe, out, e0-.05), (CX1, out, ap-.05), (CX1, out, ap+.03), (xe, out, e0+.03)], (0, -1, 0), 'paint', 'c9cac6')
                toward(p, [(xe, out+.02, e0-.02), (CX1, out+.02, e0-.02), (CX1, out+.02, ap-.03)], (0, -1, 0), 'fabric', black)
        p.box(c0+.3, c1-.3, out+.03, out+.09, e0-.12, e0, 'paint', '202122', skip='')
        for x in (CX1-2.2, CX1+2.2):
            for y in (out+.25, -2.1):
                p.box(x-.17, x+.17, y-.17, y+.17, -.4, e0+.1, 'plaster', '74382f', skip='tb')
                p.block(rect2(x-.17, y-.17, x+.17, y+.17), -.4, e0+.1)
        p.sign('The Indian Kitchen', CX1, out-.03, e0+.24, 2.7, .34, 'neon', 'ffc82e', '1c1c1c')
        tube(p, CX1, out+.5, e0+.35, 1.2); tube(p, CX1, -2., ap-.5, 1.2)
        fan(p, CX1, -3.4, ap-.15, .35)
        slab(p, 3.05, CX1+2.6, -4.6, 0, .02, 'concrete', '8f8a80')
        for x, y in ((CX1-1.2, -.7), (CX1+1.2, -.7)):
            pot(p, x, y, .02, int(x*9), .22)
        p.box(CX1-1.1, CX1+1.1, -1.4, -.25, .02, .04, 'fabric', '2a2c2c', skip='b')
        # --- low black lean-tos beside it
        for a, b, pts in ((-.1, c0+.35, 2), (c1-.35, W1+.6, 2)):
            tin_roof(p, a, b, -2.7, 0, 2.3, 2.95, '34383a', pts, '5a5f61', 0)
        # --- serving counter on the right, hand-wash and water on the left
        slab(p, CX1+2.6, W1+.6, -2.9, 0, .02, 'concrete', '9c968a')
        counter(p, 10.4, 12.9, 0, 'adithya-counter', 'Adithya Mess', 'INDIAN KITCHEN', 'Dosa 50  Poori 45\nRice plate 80  Lassi 40', 21, 'a3541f', 2.3, 0., white)
        # --- raised strip on the left with a snack kiosk, tables and the green canopy along Block 5
        slab(p, -1.5, 3.05, -11.2, 0, .2, 'concrete', 'b8b0a0')
        if lod == 0:
            for k in range(9):                                           # broken edge blocks
                p.box(3.05, 3.2, -9.6+k*1.05, -8.75+k*1.05, -.3, .1+.05*(k % 3), 'concrete', ('a9a294', '9b9486', 'b7b0a2')[k % 3], skip='b')
        with p.at(2.95, -11.3, 0, 90):
            lean(p, 0, 11., 0, 4.45, 2.42, 3.05, '73a08a', 7, floor=.2, fans=3, lamps=3)
        sinks(p, .2, 2.4, .2, 0.)
        purifier(p, 2.9, -.02, .2)
        kiosk_box(p, 1.35, -2.2, .2)
        for k, y in enumerate((-9.9, -7.9)):
            table(p, .2, y, .2, 0, 'd9772b', f'adithya-l{k+1}-', 'cfc4b2', 1.9, 4, .7)
        # --- canopy along Block 6 on the right, benches beneath
        slab(p, 10.65, 14.5, -9.6, -2.9, .16, 'concrete', 'a9a294')
        with p.at(10.75, .2, 0, -90):
            lean(p, 0.3, 9.4, 0, 3.75, 2.42, 3.05, '73a08a', 6, floor=.1, fans=2, lamps=2)
        for k in range(3):
            table(p, 12.7, -8.2+k*2.05, .16, 0, '8a4a2c', f'adithya-r{k+1}-', '3f3d3b', 1.9, 4, .7)
        bush(p, 9.4, 10.6, -4.6, -.05, 300, .42)
        bush(p, 9.6, 10.4, -6.2, -.05, 310, .36)
        # --- kitchen yard at the back
        with p.at(W1, D, 0, 180):
            duct(p, 6., 2.7, 6.4); duct(p, 9.3, 2.7, 6.4)
            gas_cage(p, 11., 13.2, -.05, 0, 5)
            ac(p, 3.2, 2.6)
            bulkhead(p, 2.9, 2.4); bulkhead(p, 10.2, 2.9)
            if lod == 0:
                for k in range(4):
                    p.box(4.2+k*.62, 4.75+k*.62, -.55, -.12, -.05, .24+.3*(k % 2), 'paint', ('2f62a8', 'b5362b', '2f62a8', 'd9b21c')[k], skip='b')
            tank(p, 7.6, -1.3, -.05, .6, 1.3)
            p.block(rect2(7., -1.9, 8.2, -.7), -.5, 1.25)
        bulkhead(p, 9.9, 2.6)


def kiosk_box(p, x, y, z, w=2.1, d=1.5, tint='e6dcc6', base='2f7a4c'):
    """Small prefabricated snack stand with glazed upper panels, a fridge beside it."""
    a, b = x-w/2, x+w/2
    p.box(a, b, y-d, y, z, z+.22, 'paint', base, skip='bt')
    p.box(a, b, y-d, y, z+.22, z+1.15, 'paint', tint, skip='b')
    p.box(a, b, y-d, y, z+1.95, z+2.2, 'paint', 'cfd0cb')
    for u in (a, x-.02, b-.05):
        for v in (y-d, y-.05):
            p.box(u, u+.05, v, v+.05, z+1.15, z+1.95, 'metal', 'd9dbd8', skip='tb')
    if p.lod == 0:
        rnd = Random(int(w*70))
        for k in range(9):
            u = a+.12+k*(w-.3)/9
            p.box(u, u+.14, y-d+.25, y-d+.4, z+1.15, z+1.3+.3*rnd.random(), 'paint', rnd.choice(GOODS), skip='b')
        for u in (a+.5, b-.5):
            poster(p, u, y-d-.006, z+.45, .42, .58, int(u*77))
        p.sign('SNACKS', x, y-d-.01, z+2.08, w-.2, .2, 'letters', '8c2a22', 'cfd0cb')
    p.block(rect2(a, y-d, b, y), z, z+2.2)
    fridge(p, a-.42, y-.45, z)


def festoon(p, a, b, sag=.5, n=12, tint='ffdf9e', lit=2):
    """String of warm bulbs between two points."""
    pts = [(*lerp(a[:2], b[:2], k/n), a[2]+(b[2]-a[2])*k/n-4*sag*(k/n)*(1-k/n)) for k in range(n+1)]
    if p.lod == 0:
        p.tube(pts, .008, 'metal', '232526', 3)
        for x, y, z in pts[1:-1]:
            p.lathe([(0, z-.13), (.035, z-.09), (.03, z-.03), (0, z-.01)], 'glow', tint, 6, x, y)
    for k in range(lit):
        x, y, z = pts[(k+1)*n//(lit+1)]
        p.light(x, y, z-.1, 'string', tint, .5)


def umbrella(p, x, y, z, tint='b5362b', r=1.25):
    """Garden umbrella over a table, eight ribs with a scalloped edge."""
    p.cyl(x, y, z, z+2.45, .022, 'metal', 'd5d8d8', 6, caps=False)
    n = 8 if p.lod == 0 else 4
    for k in range(n):
        a, b = 2*pi*k/n, 2*pi*(k+1)/n
        P0, P1 = (x+r*cos(a), y+r*sin(a), z+2.12), (x+r*cos(b), y+r*sin(b), z+2.12)
        t = tint if k % 2 else mix(tint, 'ffffff', .75)
        toward(p, [P0, P1, (x, y, z+2.55)], (0, 0, 1), 'fabric', t); toward(p, [P0, P1, (x, y, z+2.53)], (0, 0, -1), 'fabric', mix(t, '555555', .3))
        if p.lod == 0:
            m = (x+r*1.01*cos((a+b)/2), y+r*1.01*sin((a+b)/2))
            for s in (1, -1):
                toward(p, [P0, (*m, z+1.94), P1], (s*cos((a+b)/2), s*sin((a+b)/2), 0), 'fabric', t)


def flat_roof(p, x0, x1, y0, y1, z, para=.6, wall='ece8dc', tint='8f8c84', cap='', tanks=()):
    """Flat concrete roof with a parapet of its own, coping, and black water tanks."""
    p.flat(rect2(x0, y0, x1, y1), z, 'concrete', tint)
    if para:
        ring = rect2(x0, y0, x1, y1).difference(rect2(x0+.18, y0+.18, x1-.18, y1-.18))
        if p.lod < 2:
            p.prism(ring, z, z+para, 'plaster_old', wall, top=('concrete', cap or '7a776e'))
        else:
            p.prism(rect2(x0, y0, x1, y1), z, z+para, 'plaster_old', wall, top=('concrete', tint))
    for x, y in tanks:
        if p.lod < 2:
            p.box(x-.7, x+.7, y-.7, y+.7, z, z+.35, 'plaster_old', 'cfc9ba', skip='b'); tank(p, x, y, z+.35, .62, 1.35)


# ---- Apoorva Mess ----
APO = [(106.4, -174.6), (127.3, -170.4)]


@piece('apoorva', (117., -168., -1.27), ranges=(110, 320, 1300))
def apoorva(p, lod):
    """On the map edit of September 2026: the annex beside Hostel ridge road. Red-framed glass front as in the January 2026 video."""
    real(p)
    with site(p, *APO, -.72) as s:
        L1, D, H, white, red = 21.32, 10.45, 3.45, 'ece7da', '9c2329'
        lo, hi = 5.3, 12.5
        ops = [dict(x0=lo, x1=hi, z0=0, z1=3.05, fill='void'), dict(x0=14.3, x1=18.1, z0=.95, z1=2.3, fill='void'),
               dict(x0=1.2, x1=3.9, z0=.95, z1=2.45, frame=red, glass='4d5a5d', nx=4, nz=1), dict(x0=18.95, x1=20.4, z0=0, z1=2.1, fill='door', frame='6d2a28', glass='7c4a35')]
        p.wall((0, 0), (L1, 0), -1.4, H, 'plaster_old', white, ops)
        p.wall((L1, 0), (L1, D), -1.4, H, 'plaster_old', white, windows(D, 3, 1.5, 1.3, 2.5, frame='6d2a28', m0=3.4) if lod == 0 else [])
        p.wall((L1, D), (0, D), -1.4, H, 'plaster_old', white, [*windows(L1, 5, 1.6, 1.4, 2.5, fill='louvre', m0=2.6), dict(x0=.9, x1=1.9, z0=0, z1=2.1, fill='door', frame='6d2a28', glass='7c4a35')])
        p.wall((0, D), (0, 0), -1.4, H, 'plaster_old', white, windows(D, 3, 1.4, 1.1, 2.4, frame='6d2a28') if lod == 0 else [])
        flat_roof(p, 0, L1, 0, D, H, .75, white, tanks=((3., 7.6), (4.9, 7.6)))
        p.block(Polygon([(0, 0), (14.3, 0), (14.3, .9), (18.1, .9), (18.1, 0), (L1, 0), (L1, D), (0, D)]), -1, H+.75)
        for z, h, o, t in ((H+.68, .1, .06, '7d2a28'), (.0, .55, .012, '8c3b30')):    # maroon coping and dado
            for a, b in (((0, 0), (L1, 0)), ((L1, 0), (L1, D)), ((L1, D), (0, D)), ((0, D), (0, 0))):
                with p.along(a, b) as L:
                    if z > 1 or lod < 2:
                        cuts = [(0, lo), (hi, 14.3), (14.3, 18.95), (20.4, L)] if z < 1 and a == (0, 0) else [(0, L)]
                        for u, v in cuts:
                            p.box(u-(o if z > 1 else 0), v+(o if z > 1 else 0), -o, 0, z-.05*(z < 1), z+h, 'plaster_old', t, skip='nb')
        # --- red framed shop front
        y, seats = .12, 2.55
        if lod < 2:
            p.face([(lo, y+.05, 0), (hi, y+.05, 0), (hi, y+.05, 3.05), (lo, y+.05, 3.05)], 'glass', '6f8084')
            posts = [lo+.05, lo+1.35, 8., 10.05, hi-1.3, hi-.05]
            for x in posts:
                p.box(x-.05, x+.05, y-.05, y+.05, 0, 3.05, 'paint', red, skip='nb')
            for z in (.06, .78, 2.45, 3.0):
                p.box(lo, 8, y-.045, y+.05, z-.05, z+.05, 'paint', red, skip='new'); p.box(10.05, hi, y-.045, y+.05, z-.05, z+.05, 'paint', red, skip='new')
            p.box(8, 10.05, y-.045, y+.05, 2.4, 2.5, 'paint', red, skip='new'); p.box(8, 10.05, y-.045, y+.05, 2.95, 3.05, 'paint', red, skip='new')
            for a, b in ((lo+.1, 7.95), (10.1, hi-.1)):
                p.box(a, b, y-.02, y+.03, .1, .74, 'paint', 'c0442e', skip='new')
            p.box(lo, hi, y-.03, y+.05, 2.5, 2.95, 'metal', '4b5052', skip='new')           # grey ventilator with a zigzag
            if lod == 0:
                n = 22
                p.tube([(lo+.1+(hi-lo-.2)*k/n, y-.05, 2.58+.28*(k % 2)) for k in range(n+1)], .016, 'metal', '7d8486', 4)
                p.box(8.2, 9.85, y-.06, y-.03, 2.3, 2.38, 'fabric', 'b81f5b')              # rail of small brass bells
                for k in range(9):
                    p.lathe([(0, 2.3), (.03, 2.27), (.045, 2.2), (.05, 2.18)], 'metal', 'c99a3a', 6, 8.3+k*.18, y-.08)
            with p.at(0, y-.1, 0):
                double_door(p, 8.06, 10.0, .02, red, '6f8084', 2.36)
            for a, b, t in ((lo+.2, 7.9, 'The Indian'), (10.15, hi-.15, 'Kitchen')):
                p.sign(t, (a+b)/2, y-.07, 1.75, b-a-.2, .36, 'letters', 'ffd21f', '6f8084')
        p.box(lo-.3, hi+.3, -.14, -.02, 3.5, 4.12, 'paint', '7c1f24', skip='n')
        p.sign('The Indian Kitchen', (lo+hi)/2, -.155, 3.93, 4.4, .25, 'letters', 'ffd21f', '7c1f24')
        p.sign('APOORVA MESS', (lo+hi)/2, -.155, 3.62, 3.2, .16, 'letters', 'ffffff', '7c1f24')
        # --- ledge, counter, raised veranda, ramp with a steel rail
        p.box(-.3, L1+.3, -1., 0, 3.1, 3.2, 'concrete', 'c9c4b6', skip='n')
        weather(p, 0, lo, 3.1, .7, 4, white, 31); weather(p, hi, 14.2, 3.1, .6, 2, white, 34); weather(p, 0, L1, H+.62, .5, 12, white, 32)
        counter(p, 14.3, 18.1, 0.12, 'apoorva-counter', 'Apoorva Mess', 'ORDER HERE', 'Masala dosa 60  Maggi 45  Egg roll 80\nChicken fried rice 130  Lassi 50\nOpen till 1.30 am', 33, '9c2329', 2.18, 0., white)
        slab(p, 0, L1, -2.75, 0, .12, 'floor_tile', '8c4b36', -1.6)
        for k in range(2):                                              # steps down to the road, which falls to the east
            a, b = (8., 17.4) if k == 0 else (11.5, 17.2)
            slab(p, a, b, -3.1-.34*k, -2.75, -.06-.17*k, 'concrete', 'b5ab9a', -1.6)
        p.rail([(17.6, -2.7, .12), (L1-.05, -2.7, .12)], .95, STEEL, 1.3, 2)
        p.box(8., 10.05, -1.2, -.1, .12, .14, 'fabric', '232525', skip='b')
        for x, sg in ((4.6, 1), (13.4, -1)):
            pot(p, x, -.45, .12, int(x*7), .24)
        for k, x in enumerate((1.5, 4., 12.2)):
            table(p, x, -1.75, .12, 0, 'a3262b', f'apoorva-f{k+1}-', '2f2f30', 1.25, 4, .7)
        for x in (3., 9., 16.):
            tube(p, x, -.5, 3.08, 1.2)
        for x in (.4, 13.2, 18.6):
            bulkhead(p, x, 2.75)
        bin_(p, 19.4, -2.3, .12)
        # --- terrace on the east side: tables, umbrellas, chaat stand, screen for match nights, bulbs
        X0, X1, G = L1+.95, L1+7.3, -.55
        slab(p, L1, X1, -.6, D, G, 'paver_grey', 'a89a8a', -1.6)
        for k in range(3):                                              # three steps from the veranda down to the terrace
            slab(p, L1, L1+.32*(3-k), -2.75, -.62, G+.165*(k+1), 'concrete', 'b5ab9a', -1.6)
        slab(p, L1+.96, L1+2.2, -2.75, -.6, G, 'concrete', 'a89a8a', -1.6)
        for k, (x, y, t) in enumerate(((X0+1.6, 2.4, 'b5362b'), (X0+4.7, 2.4, 'd9a21c'), (X0+1.6, 5.6, '2f6b8a'), (X0+4.7, 5.6, 'b5362b'))):
            umbrella(p, x, y, G, t)
            table(p, x, y, G, 0, ('a3262b', 'e3ddcf')[k % 2], f'apoorva-t{k+1}-', 'cfc4b2', 1.25, 4, .7)
        p.box(X0+1.4, X0+5., D-.42, D-.36, .7, 2.7, 'fabric', 'e9ebec')
        for x in (X0+1.35, X0+5.05):
            p.tube([(x, D-.36, G), (x, D-.36, 2.8)], .03, 'metal', '3a3d3f', 6); p.block(rect2(x-.05, D-.42, x+.05, D-.3), G, 2.8)
        if lod < 2:
            poles = [(X0+.3, -.35), (X1-.25, -.35), (X1-.25, D-.3), (X0+.3, D-.3)]
            for x, y in poles[1:3]:
                p.cyl(x, y, G-.5, 3.2, .035, 'metal', '3a3d3f', 6); p.block(rect2(x-.05, y-.05, x+.05, y+.05), G, 3.2)
            T = [(L1, .3, 3.2), (X1-.25, -.35, 3.15), (X1-.25, D-.3, 3.15), (L1, D-.4, 3.2)]
            for a, b in ((0, 1), (1, 2), (2, 3), (0, 2), (1, 3)):
                festoon(p, T[a], T[b], .45, 12, lit=1)
        chaat(p, X0+3.4, -.1, G)
        with p.at(L1, 0, 0, 90):
            sinks(p, 7.2, 9.6, G); purifier(p, 6.4, 0, G)
        p.rail([(X1-.05, -.5, G), (X1-.05, D-.05, G), (L1+.3, D-.05, G)], 1., '4a4d50', 1.6, 2)
        # --- kitchen side
        with p.at(L1, D, 0, 180):
            duct(p, 8., 2.6, 5.4); duct(p, 12.4, 2.6, 5.6, 0, .3)
            gas_cage(p, 15.4, 18.2, -.6, 0, 6)
            for x in (5.4, 20.):
                ac(p, x, 2.7)
            bulkhead(p, 1.4, 2.45); bulkhead(p, 14.6, 2.6)
        # --- finger board beside the road, opposite the project bays
        with p.at(-8.2, -3.1, 0, -4):
            z = s.ground(-8.2, -3.1)
            for x in (-1.05, 1.05):
                p.cyl(x, 0, z-.4, z+2.45, .035, 'metal', 'b4552a', 6); p.block(rect2(x-.05, -.05, x+.05, .05), z-.4, z+2.4)
            p.box(-1.12, 1.12, -.05, -.03, z+1.1, z+2.4, 'paint', 'd9722a')
            for f in (-.051, -.029):
                toward(p, [(-1.12, f, z+1.1), (1.12, f, z+1.1), (1.12, f, z+2.4), (-1.12, f, z+2.4)], (0, f+.04, 0), 'paint', 'd9722a')
            p.sign('The Indian Kitchen, Manipal', 0, -.06, z+2.22, 1.9, .16, 'letters', '3a1a10', 'd9722a')
            p.sign('APOORVA MESS', 0, -.06, z+1.82, 2.02, .4, 'letters', 'fff3df', 'd9722a')
            p.tube([(-.8, -.065, z+1.38), (.72, -.065, z+1.38)], .022, 'paint', 'fff3df', 4)
            p.tube([(.5, -.065, z+1.5), (.75, -.065, z+1.38), (.5, -.065, z+1.26)], .022, 'paint', 'fff3df', 4)
            p.light(0, -.5, z+2.5, 'wall', 'ffd9a0', .5)
        for a, b in ((-15., -9.6), (-6.8, -1.2)):
            p.fence((a, -2.9), (b, -2.9), s.ground, 1.7)


def chaat(p, x, y, z, w=2.2):
    """Chaat stand: low white body, glass case on top, striped cloth roof."""
    a, b, d = x-w/2, x+w/2, .8
    p.box(a, b, y-d/2, y+d/2, z, z+.92, 'paint', 'e9e6dc', skip='b', top=('metal', 'c9cdce'))
    p.box(a+.02, b-.02, y-d/2-.012, y-d/2, z+.1, z+.5, 'paint', 'c0442e', skip='nb')
    if p.lod == 0:
        for u in (a+.03, x, b-.03):
            p.box(u-.012, u+.012, y-d/2+.03, y-d/2+.05, z+.92, z+1.42, 'metal', 'd5d8d8', skip='tb')
        p.box(a, b, y-d/2+.02, y-.05, z+1.42, z+1.44, 'metal', 'd5d8d8')
        p.box(a+.04, b-.04, y-.1, y-.06, z+.92, z+1.42, 'glass', '9fb3ba', skip='sb')
        rnd = Random(5)
        for k in range(6):                                              # puri heap, bowls and jars
            u = a+.25+k*(w-.5)/5
            p.lathe([(.1, z+.93), (.16, z+1.05), (.05, z+1.13), (0, z+1.14)], 'paint', ('d9a24a', 'c98a3a', '7d8f3a', 'e9dfc4', 'a9472c', 'd9a24a')[k], 8, u, y-.25)
        p.sign('CHAAT  PANI PURI', x, y-d/2-.02, z+.3, w-.2, .28, 'letters', 'ffffff', 'c0442e')
    for u in (a+.03, b-.03):
        for v in (y-d/2+.04, y+d/2+.25):
            p.cyl(u, v, z, z+2.2, .02, 'metal', 'b9bcbd', 5, caps=False)
    n = 8 if p.lod == 0 else 1
    for k in range(n):
        u, v = a-.15+(w+.3)*k/n, a-.15+(w+.3)*(k+1)/n
        t = ('c0442e', 'f0e6cf')[k % 2]
        q = [(u, y-d/2-.55, z+2.1), (v, y-d/2-.55, z+2.1), (v, y+d/2+.3, z+2.5), (u, y+d/2+.3, z+2.5)]
        toward(p, q, (0, 0, 1), 'fabric', t); toward(p, [(i, j, h-.01) for i, j, h in q], (0, 0, -1), 'fabric', mix(t, '555555', .25))
        toward(p, [(u, y-d/2-.55, z+1.92), (v, y-d/2-.55, z+1.92), (v, y-d/2-.55, z+2.1), (u, y-d/2-.55, z+2.1)], (0, -1, 0), 'fabric', t)
    p.light(x, y-.3, z+2., 'string', 'ffe6bd', .7)
    p.block(rect2(a, y-d/2, b, y+d/2), z, z+1.4)
    p.spot('apoorva-chaat', 'shop', x, y-d/2-.65, z, 90, label='Chaat counter')


def veranda(p, x0, x1, d, z0, z1, n, post='round', tint='ecdfae', dado='7a4a34', floor=.15, tiles='6f4634', ground=-.05, tile='8c4b36', skip=()):
    """Tiled lean-to over a raised floor along a wall: wall height z1 falling to z0 at depth d, on n columns."""
    k = (z1-z0)/d
    ye, ze = -d-.55, z0-.55*k
    m = 3 if p.lod == 0 else 1
    f = lambda t: (ye*(1-t), ze+(z1-ze)*t)
    for i in range(m):
        (u, h), (v, g) = f(i/m), f((i+1)/m)
        toward(p, [(x0-.3, u, h), (x1+.3, u, h), (x1+.3, v, g), (x0-.3, v, g)], (0, 0, 1), 'clay_tile', mix(tiles, '8f5a42', .25*(i % 2)))
    if p.lod < 2:
        toward(p, [(x0-.3, ye, ze-.08), (x1+.3, ye, ze-.08), (x1+.3, 0, z1-.08), (x0-.3, 0, z1-.08)], (0, 0, -1), 'wood', '6b5140')
        p.box(x0-.3, x1+.3, ye-.03, ye, ze-.16, ze+.02, 'wood', '6d4a38')
        for x, sx in ((x0-.3, -1), (x1+.3, 1)):
            toward(p, [(x, ye, ze-.12), (x, 0, z1-.12), (x, 0, z1+.01), (x, ye, ze+.01)], (sx, 0, 0), 'wood', '6d4a38')
        p.box(x0, x1, -d-.09, -d+.09, z0-.28, z0-.1, 'plaster_old', tint)
        for i in range(n):
            x = x0+.16+(x1-x0-.32)*i/(n-1)
            if i in skip:
                continue
            if post == 'round':
                p.cyl(x, -d, floor, floor+.95, .15, 'plaster_old', dado, 12 if p.lod == 0 else 6, caps=False)
                p.cyl(x, -d, floor+.95, z0-.28, .145, 'plaster_old', tint, 12 if p.lod == 0 else 6, caps=False)
            else:
                p.box(x-.16, x+.16, -d-.16, -d+.16, floor, floor+.95, 'plaster_old', dado, skip='tb')
                p.box(x-.15, x+.15, -d-.15, -d+.15, floor+.95, z0-.28, 'plaster_old', tint, skip='tb')
            p.block(rect2(x-.15, -d-.15, x+.15, -d+.15), floor, z0-.2)
            if p.lod == 0:
                p.box(x-.05, x+.05, -d, 0, z0-.12+.0, z0-.04, 'wood', '5d4333', skip='ns')
    else:
        p.box(x0, x1, -d-.1, -d+.1, floor, z0-.1, 'plaster_old', mix(tint, '555555', .35), skip='tb')
    slab(p, x0-.1, x1+.1, -d-.35, 0, floor, 'floor_tile', tile, ground-.4)


def mess_board(p, x, y, z, name, w=2.3, h=.62, tint='7b2a24'):
    """Maroon name board with a white edge, as on Ashraya Mess in the 2018 photo."""
    p.box(x-w/2-.04, x+w/2+.04, y-.05, y, z-h/2-.04, z+h/2+.04, 'paint', 'efe9dc', skip='n')
    p.box(x-w/2, x+w/2, y-.07, y-.05, z-h/2, z+h/2, 'paint', tint, skip='n')
    p.sign(name, x, y-.085, z+h*.16, w-.3, h*.42, 'letters', 'ffffff', tint)
    p.sign('MESS', x, y-.085, z-h*.28, w*.45, h*.3, 'letters', 'ffffff', tint)


# ---- Ashraya Mess ----
@piece('ashraya', (47.4, 103.9, 0.), ranges=(110, 320, 1300))
def ashraya(p, lod):
    """Between Blocks 3 and 4, seen from their gate as in the 2018 photo: cream wall, red tiles, maroon board, open veranda."""
    real(p)
    with site(p, (31.9, 116.1), (40.8, 85.3), 0.) as s:
        L1, D, F, E, cream, dado = 32.06, 23., 12.2, 4.3, 'efe3c4', '7b2f28'
        hatch = (15.2, 18.6)
        ops = [dict(x0=hatch[0], x1=hatch[1], z0=1.1, z1=2.45, fill='void'), dict(x0=11.4, x1=13.2, z0=.15, z1=2.35, fill='void'),
               *(dict(x0=x, x1=x+1.7, z0=1.05, z1=2.4, frame='6b3a2c', glass='454f50', nx=4, nz=2) for x in (1.2, 4.6, 7.6, 20.4, 23.4, 27., 29.6)),
               dict(x0=14., x1=15.6, z0=3.42, z1=3.95, frame='6b3a2c', glass='8d9a92', nx=3, nz=1)]
        p.wall((0, 0), (L1, 0), -.8, E, 'plaster_old', cream, ops)
        side = lambda L: [*windows(L, 5, 1.6, 1.2, 2.5, frame='6b3a2c', nx=3, nz=2)] if lod == 0 else []
        p.wall((L1, 0), (L1, D), -2., E, 'plaster_old', cream, side(D))
        p.wall((0, D), (0, 0), -2., E, 'plaster_old', cream, side(D))
        p.wall((L1, D), (0, D), -.8, E-.7, 'plaster_old', cream, [dict(x0=3.4, x1=4.5, z0=0, z1=2.15, fill='door', frame='5a4034', glass='6b4a38'), *(dict(x0=x, x1=x+1.8, z0=1.4, z1=2.6, fill='louvre', frame='7d6a58') for x in (7., 11., 15., 19., 24.))])
        gable(p, 0, L1, 0, F, E, 2.7, .6, .3, '7a4632', cream, patches=22, seed=71)
        flat_roof(p, 0, L1, F, D, E-.7, .7, cream, tanks=((5., 19.6), (6.8, 19.6), (8.6, 19.6)))
        p.block(Polygon([(0, 0), (hatch[0], 0), (hatch[0], .9), (hatch[1], .9), (hatch[1], 0), (L1, 0), (L1, D), (0, D)]), -2, E)
        p.block(rect2(0, F*.2, L1, F*.8), E, E+1.6)
        for a, b in (((0, 0), (L1, 0)), ((L1, 0), (L1, D)), ((0, D), (0, 0))):
            if lod < 2:
                with p.along(a, b) as L:
                    for u, v in ((0, 11.4), (13.2, L)) if a == (0, 0) else ((0, L),):
                        p.box(u, v, -.015, 0, -.3, .85, 'plaster_old', dado, skip='nb')
        weather(p, 0, L1, E-.12, 1., 14, cream, 51)
        veranda(p, 3.9, 23.4, 2.7, 2.62, 3.2, 8, 'square', cream, dado, .15, '7a4632')
        p.sign('ASHRAYA', 12.3, -3.29, 2.42, 1.9, .2, 'letters', '1e1a18', '6d4a38')
        mess_board(p, 14.8, -.03, 3.6, 'ASHRAYA', 1.9, .5)
        double_door(p, 11.4, 13.2, .16, '6b3a2c', '3b3f3e', 2.17)
        counter(p, *hatch, .15, 'ashraya-counter', 'Ashraya Mess', 'TAKE AWAY', 'Chapati 12  Egg curry 60\nVeg thali 80  Chicken curry 90', 52, '7b2f28', 2.3, 0., cream)
        if lod == 0:                                                    # griddle with fresh chapatis on the sill
            p.box(hatch[0]+1.6, hatch[0]+2.5, .05, .6, 1.1, 1.18, 'metal', '2c2d2f', skip='b')
            for k in range(3):
                p.cyl(hatch[0]+1.78+k*.27, .32, 1.18, 1.19, .12, 'paint', ('e8cf9c', 'dfc08a', 'ead5a8')[k], 10)
        sinks(p, 20.2, 23., .15, 0., 'e8e2d2'); purifier(p, 19.4, 0, .15)
        for k, x in enumerate((5.6, 8.6)):
            table(p, x, -1.35, .15, 0, 'e3dcca', f'ashraya-v{k+1}-', '4a4745', 1.9, 4, .7)
        for x in (5.6, 12.3, 17., 21.5):
            tube(p, x, -1.3, 2.75, 1.2)
            fan(p, x+1.6, -1.4, 2.85, .2)
        for a, b, z in ((3.95, 11.1, 0), (13.5, 23.3, 0)):              # step along the edge
            p.box(a, b, -3.4, -3.04, -.4, .02, 'concrete', 'a49c8c', skip='nb')
        # --- small white gable shelter in the yard, neem trees' planters, benches
        shelter(p, 12.4, -10.6, 3.2, 3.4, 'e9ebea')
        for k in range(2):
            slab_bench(p, 13.2+k*4.2, 16.6+k*4.2, -6.3, -.05, f'ashraya-b{k+1}')
        for x, y in ((11.2, -5.4), (19.8, -9.2)):
            planter(p, x, y, -.05, int(x*3))
        for x in (6., 13.4, 22.6):
            bulkhead(p, x, 3.62)
        with p.at(L1, D, 0, 180):
            duct(p, 9., 2.7, 5.9, 0, .3); duct(p, 13.2, 2.7, 5.9); duct(p, 17.2, 2.7, 5.9)
            gas_cage(p, 25.4, 28.8, s.ground(L1-27, D+.6)+.02, 0, 7)
            for x in (21.6, 30.4):
                ac(p, x, 2.7)
            bulkhead(p, 4., 2.5); bulkhead(p, 22., 2.8)


def shelter(p, x, y, w, d, tint):
    """Free-standing sheet-metal gable shelter on four posts, open on all sides."""
    for u in (x-w/2, x+w/2):
        for v in (y-d/2, y+d/2):
            p.cyl(u, v, -.5, 2.3, .045, 'metal', '8d9396', 6, caps=False); p.block(rect2(u-.06, v-.06, u+.06, v+.06), -.5, 2.3)
    for s in (-1, 1):
        q = [(x+s*(w/2+.35), y-d/2-.3, 2.2), (x+s*(w/2+.35), y+d/2+.3, 2.2), (x, y+d/2+.3, 3.), (x, y-d/2-.3, 3.)]
        toward(p, q, (0, 0, 1), 'sheet_metal', tint); toward(p, [(a, b, c-.02) for a, b, c in q], (0, 0, -1), 'sheet_metal', mix(tint, '4a4d4e', .35))
    for v, n in ((y-d/2-.3, -1), (y+d/2+.3, 1)):
        for f in (1, -1):
            toward(p, [(x-w/2-.35, v, 2.2), (x+w/2+.35, v, 2.2), (x, v, 3.)], (0, n*f, 0), 'sheet_metal', mix(tint, 'c9cccb', .4))


def planter(p, x, y, z, seed, r=.75):
    """Low round planter wall to sit on, with a bush."""
    p.lathe([(r, z-.3), (r, z+.42), (r-.14, z+.42), (r-.14, z+.3), (0, z+.3)], 'plaster_old', 'd9cdb0', 16 if p.lod == 0 else 8, x, y)
    shrub(p, x, y, z+.3, r*.7, seed, '4a6a35')
    p.block(Point(x, y).buffer(r, quad_segs=3), z-.3, z+.42)


# ---- Ananya Mess ----
@piece('ananya', (12.8, 222.5, 6.6), ranges=(110, 320, 1300))
def ananya(p, lod):
    """Between Blocks 1 and 2, only the middle of its long front shows from their gate. No photo exists: estimated from Ashraya and Adithya."""
    real(p)
    with site(p, (1.2, 241.0), (9.7, 200.9), 6.6) as s:
        L1, D, E, white, dado = 41., 15., 4.0, 'eee8d8', '6f7f5a'
        hatch = (24.4, 27.8)
        ops = [dict(x0=hatch[0], x1=hatch[1], z0=1.1, z1=2.45, fill='void'), dict(x0=20.6, x1=22.4, z0=.15, z1=2.35, fill='void'),
               *(dict(x0=x, x1=x+1.5, z0=1., z1=2.4, frame='4d5d44', glass='4a5654', nx=3, nz=2) for x in (1.5, 5.5, 9., 13.2, 16., 18.4, 29., 32.6, 36.6))]
        p.wall((0, 0), (L1, 0), -1.2, E, 'plaster_old', white, ops)
        side = lambda L, n: [*windows(L, n, 1.5, 1., 2.4, frame='4d5d44', nx=3, nz=2)] if lod == 0 else []
        p.wall((L1, 0), (L1, D), -1.2, E, 'plaster_old', white, side(D, 4))
        p.wall((0, D), (0, 0), -1.2, E, 'plaster_old', white, side(D, 4))
        p.wall((L1, D), (0, D), -1.8, E, 'plaster_old', white, [dict(x0=5., x1=6.1, z0=0, z1=2.15, fill='door', frame='5a4034', glass='6b4a38'), *(dict(x0=x, x1=x+1.8, z0=1.2, z1=2.5, fill='louvre', frame='7d8570') for x in (9., 13., 17., 22., 27., 32., 36.5))])
        with p.at(0, 0):                                                # three hipped halls in a row
            for a, b, r in ((0, 13.4, 2.5), (13.4, 29.4, 3.1), (29.4, L1, 2.5)):
                gable(p, a, b, 0, D, E+(.45 if r > 3 else 0), r, .6, .25 if r > 3 else -.02, '6b3f2f', white, patches=12, seed=int(a)+80)
        p.box(13.4, 29.4, -.012, 0, E-.02, E+.46, 'plaster_old', white, skip='nb'); p.box(13.4, 29.4, D, D+.012, E-.02, E+.46, 'plaster_old', white, skip='sb')
        for x, sx in ((13.4, -1), (29.4, 1)):
            toward(p, [(x, 0, E-.02), (x, D, E-.02), (x, D, E+.46), (x, 0, E+.46)], (sx, 0, 0), 'plaster_old', white)
        p.block(Polygon([(0, 0), (hatch[0], 0), (hatch[0], .9), (hatch[1], .9), (hatch[1], 0), (L1, 0), (L1, D), (0, D)]), -2, E)
        p.block(rect2(0, D*.2, L1, D*.8), E, E+1.7)
        if lod < 2:
            for a, b in (((0, 0), (L1, 0)), ((L1, 0), (L1, D)), ((0, D), (0, 0))):
                with p.along(a, b) as L:
                    for u, v in ((0, 20.6), (22.4, L)) if a == (0, 0) else ((0, L),):
                        p.box(u, v, -.015, 0, -.3, .85, 'plaster_old', dado, skip='nb')
        veranda(p, 12.5, 30.5, 2.5, 2.6, 3.25, 7, 'round', 'efe3b4', '7a4a34', .15, '6b3f2f', tile='a45a42')
        weather(p, 12, 31, E+.3, .7, 9, white, 81)
        mess_board(p, 21.5, -.03, 3.92, 'ANANYA', 2.1, .56, '4d6a3c')
        double_door(p, 20.6, 22.4, .16, '4d5d44', '3b3f3e', 2.17)
        counter(p, *hatch, .15, 'ananya-counter', 'Ananya Mess', 'PURE VEG', 'Idli 30  Curd rice 45\nVeg thali 75  Filter coffee 20', 82, '4d6a3c', 2.3, 0., white, 'stone')
        sinks(p, 28.4, 30.3, .15, 0., 'cfdcc4'); purifier(p, 23.6, 0, .15)
        # stone benches along the veranda wall, tulsi pedestal and a hedge in the yard
        slab_bench(p, 12.9, 17.7, -.35, .15, 'ananya-w1', 'a9a090')
        slab_bench(p, 17.9, 20.3, -.35, .15, 'ananya-w2', 'a9a090')
        for k, x in enumerate((14.2, 17.)):
            table(p, x, -1.5, .15, 0, '3f7d5a', f'ananya-v{k+1}-', 'e2ddd0', 1.25, 4, .7)
        for x in (14., 18., 22., 26., 29.4):
            tube(p, x, -1.2, 2.72, 1.2)
        with p.at(17.4, -6.4):
            p.box(-.55, .55, -.55, .55, -.4, .12, 'granite', 'b9b3a8', skip='b'); p.box(-.3, .3, -.3, .3, .12, .85, 'plaster', 'd9772b', skip='b'); p.box(-.38, .38, -.38, .38, .85, .97, 'plaster', 'e9d9b0')
            shrub(p, 0, 0, .95, .3, 83, '4f7038'); p.block(rect2(-.55, -.55, .55, .55), -.4, 1.)
        for a, b in ((12.8, 18.6), (24.6, 30.)):
            hedge(p, a, b, -4.7, -.05, 84+int(a))
        for k in range(2):
            slab_bench(p, 24.8+k*2.6, 27.+k*2.6, -7.2, -.05, f'ananya-b{k+1}', 'a9a090')
        for x in (20., 23.):
            pot(p, x, -2.2, .15, int(x), .25)
        for x in (12.9, 21.5, 30.1):
            bulkhead(p, x, 3.5)
        with p.at(L1, D, 0, 180):
            g = lambda x: s.ground(L1-x, D+.6)+.02
            duct(p, 11.4, 2.8, 6.4, 0, .28); duct(p, 15.4, 2.8, 6.4, 0, .28)
            gas_cage(p, 19.4, 21.6, g(20.5), 0, 4)
            tank(p, 25., -1.2, g(25), .75, 1.7); p.block(rect2(24.3, -1.9, 25.7, -.5), -2, g(25)+1.7)
            bulkhead(p, 7., 2.5); bulkhead(p, 24., 2.9)


def hedge(p, x0, x1, y, z, seed, h=.7, w=.55):
    """Clipped hedge: a solid core with loose leaves."""
    p.box(x0, x1, y-w/2, y+w/2, z-.1, z+h, 'fabric', '41602e', skip='b')
    if p.lod == 0:
        for k in range(int((x1-x0)/.5)):
            shrub(p, x0+.25+k*.5, y, z+h*.35, .36, seed*50+k, '46682f', 16)
    p.block(rect2(x0, y-w/2, x1, y+w/2), z-.1, z+h)


# ---- Annapoorna Mess ----
@piece('annapoorna', (209.6, -425.5, -3.69), ranges=(110, 340, 1400))
def annapoorna(p, lod):
    """Two storeys beside Block 9, front to the west. No photo exists: banded like Block 9, with a deep serving canopy."""
    real(p)
    with site(p, (199.0, -407.6), (207.3, -446.1), -3.69) as s:
        L1, D, F, H, cream, band = 39.38, 13.05, 3.75, 7.5, 'ece0bd', '8a4632'
        h1, h2 = (12.4, 16.), (17.4, 21.)
        door = (23.4, 26.)
        low = [dict(x0=a, x1=b, z0=1.1, z1=2.5, fill='void') for a, b in (h1, h2)]+[dict(x0=door[0], x1=door[1], z0=.15, z1=2.6, fill='void')]
        low += [dict(x0=x, x1=x+2., z0=1., z1=2.6, frame='6b4636', glass='49565a', nx=3, nz=2) for x in (1.6, 5.2, 8.8, 28., 31.8, 35.6)]
        up = [dict(x0=x, x1=x+2.7, z0=F+1., z1=F+2.7, frame='6b4636', glass='4c5a5e', nx=4, nz=2) for x in (1.1, 4.9, 8.7, 12.5, 16.3, 20.1, 23.9, 27.7, 31.5, 35.3)]
        p.wall((0, 0), (L1, 0), -.7, H, 'plaster_old', cream, low+up)
        back = [dict(x0=x, x1=x+1.8, z0=1.3, z1=2.6, fill='louvre', frame='6d5a4c') for x in (3., 7., 11., 15., 27., 34.)]+[dict(x0=x, x1=x+2.4, z0=F+1., z1=F+2.6, frame='6b4636', glass='4c5a5e', nx=3, nz=2) for x in (2.6, 7.6, 12.6, 17.6, 26.6, 31.6)]
        p.wall((L1, D), (0, D), -.7, H, 'plaster_old', cream, [*back, dict(x0=22., x1=23.3, z0=0, z1=2.2, fill='door', frame='5a4034', glass='6b4a38')])
        for a, b in (((L1, 0), (L1, D)), ((0, D), (0, 0))):
            p.wall(a, b, -.7, H, 'plaster_old', cream, [dict(o, z0=o['z0']+z, z1=o['z1']+z) for z in (0, F) for o in windows(D, 3, 1.8, 1., 2.5, frame='6b4636', nx=3, nz=2)] if lod == 0 else [])
        flat_roof(p, 0, L1, 0, D, H, .9, cream, tanks=((4., 9.8), (6., 9.8), (8., 9.8), (31., 9.8)))
        p.block(Polygon([(0, 0), (h1[0], 0), (h1[0], .9), (h1[1], .9), (h1[1], 0), (h2[0], 0), (h2[0], .9), (h2[1], .9), (h2[1], 0), (L1, 0), (L1, D), (0, D)]), -1, H+.9)
        # floor bands, ledges over the windows, fins between the upper bays
        for a, b in (((0, 0), (L1, 0)), ((L1, 0), (L1, D)), ((L1, D), (0, D)), ((0, D), (0, 0))):
            with p.along(a, b) as L:
                for z0, z1, o, t in ((F-.1, F+.35, .05, band), (H-.05, H+.3, .05, band), (H+.82, H+.95, .08, 'cfc6b0')):
                    p.box(-o, L+o, -o, 0, z0, z1, 'plaster_old', t, skip='n')
                if lod < 2:
                    p.box(0, L, -.6, 0, F+2.75, F+2.83, 'concrete', 'c9bfa6', skip='n')
                    if a != (0, 0):
                        p.box(0, L, -.6, 0, 2.7, 2.78, 'concrete', 'c9bfa6', skip='n')
                    weather(p, 0, L, F+.98, .55, int(L/3), cream, 90+int(L)); weather(p, 0, L, H+.8, .5, int(L/3), cream, 95+int(L)); weather(p, 0, L, F-.12, .8, int(L/4), cream, 99+int(L))
        if lod < 2:
            for k in range(11):
                x = .55+3.8*k if k < 10 else L1-.5
                p.box(x-.11, x+.11, -.45, 0, F+.35, F+2.75, 'plaster_old', 'e2d3a8', skip='n')
        # --- deep canopy on brown columns along the serving front
        C0, C1, dep = 8.4, 30.4, 3.6
        p.box(C0, C1, -dep, 0, 3.05, 3.3, 'concrete', 'ddd2b4', skip='n')
        p.box(C0-.04, C1+.04, -dep-.04, -dep+.02, 2.95, 3.42, 'plaster_old', band)
        for x in (C0+.4, C0+5.7, C0+11, C0+16.3, C1-.4):
            p.box(x-.2, x+.2, -dep+.2, -dep+.6, -.3, 3.05, 'plaster_old', '9a5a3c', skip='tb'); p.block(rect2(x-.2, -dep+.2, x+.2, -dep+.6), -.3, 3.05)
        slab(p, C0-.2, C1+.2, -dep-.3, 0, .15, 'floor_tile', 'b06a4a')
        mess = 'ANNAPOORNA MESS'
        p.box(14.2, 24.6, -dep-.1, -dep-.04, 3.44, 4.14, 'paint', '6d2f22', skip=''); p.sign(mess, 19.4, -dep-.115, 3.79, 9.6, .5, 'letters', 'ffe9b8', '6d2f22')
        toward(p, [(14.2, -dep-.039, 3.44), (24.6, -dep-.039, 3.44), (24.6, -dep-.039, 4.14), (14.2, -dep-.039, 4.14)], (0, 1, 0), 'paint', '55281f')
        counter(p, *h1, .15, 'annapoorna-counter', 'Annapoorna Mess', 'SOUTH INDIAN', 'Set dosa 45  Goli baje 40\nBisi bele bath 60  Coffee 20', 101, '8a4632', 2.35, 0., cream)
        counter(p, *h2, .15, 'annapoorna-counter-2', 'Annapoorna Mess, north Indian side', 'NORTH INDIAN', 'Roti sabzi 60  Rajma rice 75\nParatha 40  Paneer 110', 102, '8a4632', 2.35, 0., cream)
        double_door(p, *door, .16, '6b4636', '49565a', 2.42)
        for x in (10.8, 16.7, 22.2, 28.):
            tube(p, x, -1.6, 3.02, 1.2)
        sinks(p, 26.6, 30., .15, 0., 'd8d3c0'); purifier(p, 22.4, 0, .15)
        # --- outside stair to the upper hall at the south end
        n = 22
        run, rise = .29, F/n
        with p.at(L1, 0, 0):
            W2 = 1.7
            p.stairs(.05, W2, .9, 0., n, rise, run, 'concrete', 'a89f8c', collide=True)
            yt = .9+n*run
            p.box(.0, W2+.05, yt, yt+2.2, F-.2, F, 'concrete', 'b5ab95'); p.walk([(0, yt), (W2+.05, yt), (W2+.05, yt+2.2), (0, yt+2.2)], F); p.block(rect2(0, yt, W2+.05, yt+2.2), F-.2, F-.04)
            for u, v in ((.2, yt+2.), (W2-.1, yt+.2), (W2-.1, yt+2.)):
                p.box(u-.12, u+.12, v-.12, v+.12, -.5, F-.2, 'plaster_old', cream, skip='tb'); p.block(rect2(u-.12, v-.12, u+.12, v+.12), -.5, F-.2)
            p.block(Polygon([(.05, .9+n*run*.55), (W2, .9+n*run*.55), (W2, yt), (.05, yt)]), -.5, F*.5)
            p.rail([(W2-.03, .9, 0), (W2-.03, yt, F), (W2-.03, yt+2.15, F), (.05, yt+2.15, F)], 1., '6b4636', 1.5, 3 if lod == 0 else 0)
            with p.at(0, 0, 0, 90):
                double_door(p, yt+.35, yt+1.65, F+.01, '6b4636', '49565a', 2.1)
        # --- yard: long stone tables under two sheet canopies, benches, cycle rail
        for j, (x0, x1) in enumerate(((1., 7.4), (31.6, 38.4))):
            with p.at(0, 0):
                lean(p, x0, x1, -5.4, -.65, 2.35, 2.62, 'b9b5a4', 4, '7a4a34', 0, .16, 2, 2)
                slab(p, x0-.2, x1+.2, -5.5, -.1, .02, 'concrete', 'a79d8b')
                for k in range(3):
                    table(p, x0+1.3+k*2., -2.7, .02, 90, 'c8b28a', f'annapoorna-{"ab"[j]}{k+1}-', '4a4745', 2.3, 6, .72)
        p.box(26.6, 30.2, -5.9, -5.86, .7, .74, 'metal', '7d8385')
        for k in range(7):
            x = 26.8+k*.55
            p.tube([(x, -6.3, 0), (x, -6.3, .7), (x, -5.5, .7), (x, -5.5, 0)], .022, 'metal', '7d8385', 5)
        p.block(rect2(26.6, -6.32, 30.2, -5.48), 0, .72)
        for x in (9.4, 24.2):
            planter(p, x, -5.4, -.05, int(x*4))
        for x in (3., 20., 36.):
            bulkhead(p, x, F+.6)
        bin_(p, 30.9, -3.2, .0); bin_(p, 8., -4.4, -.03)
        with p.at(L1, D, 0, 180):
            for x in (8., 12., 16.):
                duct(p, x, 2.8, H+1.5, 0, .27)
            gas_cage(p, 28.6, 33.2, -.05, 0, 9)
            for x in (4.4, 25.2):
                ac(p, x, 2.9); ac(p, x, F+2.9)
            bulkhead(p, 22.6, 2.55); bulkhead(p, 34.6, 2.8)
            tin_roof(p, 5.6, 21., -2.6, -.0, 2.45, 2.75, '9aa39c', 5, '6b6f70', -.05)


# ---- Sindhi Mess ----
@piece('sindhi', (140.1, -19.7, -8.77), ranges=(90, 260, 900))
def sindhi(p, lod):
    """A small old house by the forest path: mustard walls and red plastic chairs as in the 2022 video, outside estimated."""
    real(p)
    with site(p, (136.2, -13.9), (138.3, -26.4), -8.77) as s:
        L1, D, E, must, wood = 12.68, 5.77, 3., 'dcb466', '5d4030'
        hatch = (7.7, 9.9)
        ops = [dict(x0=hatch[0], x1=hatch[1], z0=1.2, z1=2.35, fill='void'), dict(x0=5., x1=6.1, z0=.25, z1=2.3, fill='void'),
               *(dict(x0=x, x1=x+1.1, z0=1.1, z1=2.2, frame=wood, glass='3f4644', nx=2, nz=2) for x in (1.1, 3.1, 10.8))]
        p.wall((0, 0), (L1, 0), -.7, E, 'plaster_old', must, ops)
        p.wall((L1, 0), (L1, D), -.7, E, 'plaster_old', must, [dict(x0=2.3, x1=3.4, z0=1.1, z1=2.2, frame=wood, glass='3f4644', nx=2, nz=2)])
        p.wall((L1, D), (0, D), -.7, E, 'plaster_old', must, [dict(x0=2.2, x1=3.1, z0=.2, z1=2.2, fill='door', frame=wood, glass='6b4a38'), *(dict(x0=x, x1=x+1., z0=1.2, z1=2.1, fill='louvre', frame=wood) for x in (5., 8.8))])
        p.wall((0, D), (0, 0), -.7, E, 'plaster_old', must, [dict(x0=2.3, x1=3.4, z0=1.1, z1=2.2, frame=wood, glass='3f4644', nx=2, nz=2)])
        gable(p, 0, L1, 0, D, E, 1.95, .7, .55, '6a4433', must, patches=26, seed=111, fascia='5d4030')
        p.block(Polygon([(0, 0), (hatch[0], 0), (hatch[0], .9), (hatch[1], .9), (hatch[1], 0), (L1, 0), (L1, D), (0, D)]), -1, E)
        p.block(rect2(0, D*.25, L1, D*.75), E, E+1.1)
        if lod < 2:
            for a, b in (((0, 0), (L1, 0)), ((L1, 0), (L1, D)), ((L1, D), (0, D)), ((0, D), (0, 0))):
                with p.along(a, b) as L:
                    for u, v in ((0, 5.), (6.1, L)) if a == (0, 0) else ((0, 2.2), (3.1, L)) if a == (L1, D) else ((0, L),):
                        p.box(u, v, -.02, 0, -.3, .75, 'plaster_old', '7a2e24', skip='nb')
            for x in (1.1, 3.1, 10.8):
                bars(p, x, x+1.1, 1.1, 2.2)
        veranda(p, .2, L1-.2, 2.1, 2.15, 2.62, 6, 'square', 'e9d6a2', '7a2e24', .2, '6a4433', tile='7d3b2c')
        # open plank door with a string of brass bells, framed menu, price board
        double_door(p, 5., 6.1, .21, wood, '6b4a38', 2.08)
        if lod == 0:
            p.tube([(5., -.04, 2.42), (5.3, -.07, 2.34), (5.8, -.07, 2.34), (6.1, -.04, 2.42)], .012, 'metal', 'c99a3a', 4)
            for k in range(5):
                p.lathe([(0, 2.34), (.025, 2.31), (.035, 2.25)], 'metal', 'c99a3a', 6, 5.12+k*.215, -.07)
            p.box(6.45, 7.05, -.05, -.01, 1.25, 2.05, 'paint', '3f7a4a', skip='n'); poster(p, 6.75, -.055, 1.31, .5, .68, 112)
        counter(p, *hatch, .2, 'sindhi-counter', 'Sindhi Mess', 'SINDHI MESS', 'Dal pakwan 60  Kadhi rice 80\nChapati 10  Lassi 25', 113, '7a2e24', 2.15, 0., must, 'stone')
        p.box(4.2, 7.1, -2.78, -2.74, 2.02, 2.42, 'wood', '8a5a34'); p.sign('SINDHI MESS', 5.65, -2.8, 2.28, 2.6, .19, 'painted', 'f6e7bd', '8a5a34'); p.sign('Closed on Sundays', 5.65, -2.8, 2.1, 1.5, .08, 'painted', 'f6e7bd', '8a5a34')
        for k, x in enumerate((1.5, 3.8)):
            table(p, x, -1.25, .2, 0, 'b3222a', f'sindhi-v{k+1}-', 'f1efe9', 1.2, 4, .65)
        for k, (x, y, d) in enumerate(((2.2, -4.7, 12), (5.6, -5., -6), (8.8, -4.6, 5))):
            table(p, x, y, -.05, d, 'b3222a', f'sindhi-y{k+1}-', 'f1efe9', 1.2, 4, .65)
        tube(p, 3.6, -1.1, 2.28, 1.2); tube(p, 8.8, -1.1, 2.28, .6)
        sinks(p, 10.9, 12.2, .2, 0., 'e4dcc6')
        with p.at(L1, 0, 0, 90):                                        # drum of water and firewood at the south gable
            p.cyl(1.2, -.5, -.1, .85, .29, 'paint', '2f62a8', 14); p.block(rect2(.9, -.8, 1.5, -.2), -.1, .85)
            if lod == 0:
                rnd = Random(114)
                for r in range(4):
                    for k in range(9-r):
                        x = 3.7+k*.17+r*.085
                        p.tube([(x, -.75-.1*rnd.random(), .05+r*.15), (x, -.1, .05+r*.15)], .078, 'wood', ('8a6a4c', '6f5440', '9a7a58')[rnd.randrange(3)], 6)
            p.block(rect2(3.6, -.85, 5.3, -.05), -.1, .65)
        with p.at(L1, D, 0, 180):
            duct(p, 6.9, 2.2, 5.3, 0, .2); gas_cage(p, 9.9, 11.9, -.05, 0, 3)
            bulkhead(p, 1.6, 2.3)
        for x, y, k in ((-.9, -1.6, 1), (13.6, -1.4, 2), (-.8, 2.6, 3)):
            bush(p, x-.5, x+.5, y, -.05, 120+10*k, .5)
        bulkhead(p, 7.1, 2.5)


# ---- small canteens and kiosks ----
def edge_sign(p, x, y, z, w, text, tint, h=.44, fg='ffffff'):
    """Name board standing on the low edge of a sheet canopy."""
    p.box(x-w/2, x+w/2, y-.05, y, z, z+h, 'paint', tint)
    p.sign(text, x, y-.065, z+h/2, w-.2, h*.7, 'letters', fg, tint)


def notched(L, D, holes):
    pts = [(0, 0)]
    for a, b in holes:
        pts += [(a, 0), (a, .9), (b, .9), (b, 0)]
    return Polygon(pts+[(L, 0), (L, D), (0, D)])


def hut(p, L, D, H, wall, front=(), holes=(), back=(), side=(), mat='plaster_old', low=-1.):
    """Four walls and their collision. holes: serving hatches (x0, x1, floor level) in the front wall."""
    ops = [dict(x0=a, x1=b, z0=z+.95, z1=z+2.35, fill='void') for a, b, z in holes]
    p.wall((0, 0), (L, 0), low, H, mat, wall, [*front, *ops])
    p.wall((L, 0), (L, D), low, H, mat, wall, side if p.lod == 0 else ())
    p.wall((L, D), (0, D), low, H, mat, wall, back)
    p.wall((0, D), (0, 0), low, H, mat, wall, side if p.lod == 0 else ())
    p.block(notched(L, D, [h[:2] for h in holes]), low, H)


def louvres(L, n, z0=1.5, z1=2.4, w=1.2, frame='6d6a60'):
    return windows(L, n, w, z0, z1, fill='louvre', frame=frame)


def rear_door(x, w=1., tint='5a4034'):
    return dict(x0=x, x1=x+w, z0=.0, z1=2.1, fill='door', frame=tint, glass='6b4a38')


def tin_top(p, x0, x1, y0, y1, z0, z1, tint, rib=.22):
    """Mono-pitch sheet roof, low edge at y0, with closed gable strips left to the walls below."""
    n = max(1, round((x1-x0)/rib)) if p.lod == 0 else 1
    for k in range(n):
        a, b = x0+(x1-x0)*k/n, x0+(x1-x0)*(k+1)/n
        c, e = (.03, 0) if k % 2 else (0, .03)
        toward(p, [(a, y0, z0+c), (b, y0, z0+e), (b, y1, z1+e), (a, y1, z1+c)], (0, 0, 1), 'sheet_metal', tint)
    if p.lod < 2:
        toward(p, [(x0, y0, z0-.02), (x1, y0, z0-.02), (x1, y1, z1-.02), (x0, y1, z1-.02)], (0, 0, -1), 'sheet_metal', mix(tint, '3a3d3c', .45))


def crate(p, x, y, z, w, d, h, tint='b08a5c', tape='d8c39a'):
    p.box(x-w/2, x+w/2, y-d/2, y+d/2, z, z+h, 'paint', tint, skip='b')
    if p.lod == 0:
        p.box(x-.03, x+.03, y-d/2-.003, y+d/2+.003, z, z+h+.003, 'paint', tape, skip='bew')


def crates(p, x0, x1, y, z, seed, rows=2, d=.42):
    """Pile of brown parcels."""
    rnd = Random(seed)
    for r in range(rows):
        x = x0+.04*r
        while x < x1-.25 and p.lod < 2:
            w = .28+.3*rnd.random()
            w = min(w, x1-x)
            crate(p, x+w/2, y+rnd.random()*.05, z+r*.36, w-.02, d, .22+.13*rnd.random() if r == rows-1 else .355, mix('b08a5c', '8a6a48', rnd.random()*.7))
            x += w
    p.block(rect2(x0, y-d/2, x1, y+d/2), z, z+.36*rows)


@piece('campus-store', (-25., 84., .55), ranges=(100, 280, 900))
def campus_store(p, lod):
    """Small supermarket with photocopying on Academic avenue. Outline from the student map, look estimated."""
    real(p)
    with site(p, (-17.7, 74.9), (-21.8, 94.8), .55) as s:
        L, D, H, wall, teal = 20.32, 10.6, 3.6, 'ece9e0', '1f6f73'
        hut(p, L, D, H, wall, [dict(x0=1.2, x1=11.8, z0=.0, z1=2.9, fill='void')], [(14., 17.4, .1)], [rear_door(3.), *louvres(L-8, 3)], windows(D, 2, 1.6, 1.2, 2.4, frame='50585a'))
        flat_roof(p, 0, L, 0, D, H, .7, wall, tanks=((3., 8.),))
        curtain(p, 1.2, 11.8, .02, 2.9, 7, 2, '4c6064', .12, 'dfe3e3', (3,), 'a8c4cb', 201)
        with p.at(0, .08):
            double_door(p, 5.75, 7.25, .03, 'dfe3e3', '8fb0b8', 2.2)
        if lod == 0:
            for k, x in enumerate((1.6, 3.1, 8.2, 9.7)):
                poster(p, x+.6, .07, 1.35, .9, 1.15, 210+k)
        p.box(.9, 12.1, -.16, -.0, 2.95, 3.75, 'paint', teal, skip='n'); p.sign('CAMPUS STORE', 6.5, -.175, 3.35, 8.4, .56, 'letters', 'ffffff', teal)
        p.box(-.1, L+.1, -1.5, 0, 2.86, 2.95, 'concrete', 'd8d3c6', skip='n')
        slab(p, -.1, L+.1, -2.2, 0, .1, 'floor_tile', 'b9b2a6')
        p.box(0, 9., -2.55, -2.2, -.7, -.1, 'concrete', 'a8a295', skip='bn'); p.walk([(0, -2.55), (9., -2.55), (9., -2.2), (0, -2.2)], -.1)
        counter(p, 14., 17.4, .1, 'campus-store-counter', 'Campus Store', 'PHOTOCOPY  PRINT', 'A4 copy 1  Colour 10\nSoap  Bucket  Umbrella 250', 212, teal, 2.3, 0., wall, board='PRICES')
        fridge(p, 12.6, -.05, .1, '1f4f9a', 'COLD DRINKS', .7); fridge(p, 18.3, -.05, .1, 'b3202a', 'ICE CREAM', .7)
        for r in range(3 if lod == 0 else 1):                            # water cans
            for k in range(3-r):
                p.cyl(19.2+k*.32+r*.16, -.35, .1+r*.4, .47+r*.4, .15, 'paint', '6fa8c9', 10)
        p.block(rect2(19., -.55, 20.1, -.1), .1, 1.)
        crates(p, .2, 1.1, -.35, .1, 213)
        slab_bench(p, 8.4, 11.4, -1.7, .1, 'campus-store')
        for x in (3.5, 9.5, 15.7):
            tube(p, x, -.9, 2.84, 1.2)
        weather(p, 0, L, H+.6, .5, 10, wall, 214)
        with p.at(L, D, 0, 180):
            ac(p, 6., 2.5); ac(p, 12., 2.5); bulkhead(p, 16., 2.5)


@piece('courier', (-42., 57., .7), ranges=(100, 280, 900))
def courier(p, lod):
    """Parcel pickup near Gate 2: long sheet-roofed shed, steel racks behind mesh, hatches. Look estimated."""
    real(p)
    with site(p, (-37.4, 42.3), (-41.5, 71.7), .7) as s:
        L, D, wall, blue = 29.68, 5.9, 'e6e2d4', '2c5a8a'
        hatch = [(3.2, 5.8, .05), (12.4, 15., .05), (22.6, 25.2, .05)]
        hut(p, L, D, 2.75, wall, [dict(x0=8.6, x1=9.9, z0=.0, z1=2.2, fill='door', frame='50585a', glass='7d8a8e'), dict(x0=18., x1=19.3, z0=.0, z1=2.2, fill='door', frame='50585a', glass='7d8a8e')], hatch, louvres(L, 7, 1.7, 2.4))
        for x in (0, L):
            toward(p, [(x, 0, 2.75), (x, D, 2.75), (x, D, 3.75), (x, 0, 3.2)], (-1 if x == 0 else 1, 0, 0), 'sheet_metal', 'b9bdb8')
        p.box(0, L, D-.05, D, 2.75, 3.7, 'sheet_metal', 'b9bdb8', skip='tb')
        toward(p, [(0, 0, 2.75), (L, 0, 2.75), (L, 0, 3.2), (0, 0, 3.2)], (0, -1, 0), 'sheet_metal', 'b9bdb8')
        tin_top(p, -.4, L+.4, -2.6, D+.4, 2.75, 3.85, '3f78a8')
        if lod < 2:
            for k in range(7):
                x = .2+(L-.4)*k/6
                p.cyl(x, -2.4, -.5, 2.76, .05, 'metal', '7d8486', 8 if lod == 0 else 4, caps=False); p.block(rect2(x-.07, -2.47, x+.07, -2.33), -.5, 2.76)
        slab(p, 0, L, -2.75, 0, .05, 'concrete', 'b1aa9c')
        names = (('A - M', 'Bring your ID'), ('N - Z', 'Show the code'), ('RETURNS', 'Packing 20'))
        for k, (a, b, z) in enumerate(hatch):
            counter(p, a, b, z, f'courier-counter{"" if k == 0 else "-"+str(k+1)}', 'Courier counter', names[k][0], names[k][1], 220+k, blue, 2.3, 0., wall, board='PARCELS')
            if lod == 0:
                crates(p, a+.2, a+1.3, .62, z+.95, 230+k, 2, .3)
        p.box(8., 21., -2.72, -2.66, 2.8, 3.4, 'paint', blue); p.sign('COURIER COUNTER', 14.5, -2.735, 3.1, 7.6, .42, 'letters', 'ffffff', blue)
        # racks full of parcels behind mesh, between the hatches
        for a, b in ((6.2, 8.3), (10.2, 12.1), (15.4, 17.7), (19.6, 22.3), (25.6, 29.2)):
            for x in (a, b):
                p.box(x-.02, x+.02, -.6, -.56, .05, 2.05, 'metal', '4a5054', skip='tb')
            for z in (.35, 1.0, 1.65):
                p.box(a, b, -.6, 0, z-.03, z, 'metal', '6b7276')
                if lod == 0:
                    rnd = Random(int(a*10+z*7))
                    x = a+.05
                    while x < b-.2:
                        w = min(.2+.32*rnd.random(), b-.03-x)
                        crate(p, x+w/2, -.32, z, w-.03, .38, .18+.34*rnd.random(), mix('b08a5c', ('8a6a48', 'e6e2da', '4f6a8a')[rnd.randrange(3)], rnd.random()*.6))
                        x += w
            p.face([(a, -.61, .05), (b, -.61, .05), (b, -.61, 2.05), (a, -.61, 2.05)], 'mesh', '8f9994')
            p.block(rect2(a-.02, -.62, b+.02, 0), 0, 2.05)
        for k, x in enumerate((7.2, 16.4, 20.6)):
            slab_bench(p, x-1., x+1., -2.05, .05, f'courier-b{k+1}')
        for x in (4.5, 11., 18., 24.):
            tube(p, x, -1.3, 2.9, 1.2)
        for k, (x, d) in enumerate(((2., 100), (10.4, 80), (26., 95))):   # delivery scooters with a box
            y = -4.4
            z = s.ground(x, y)+.02
            scooter(p, x, y, z, d, ('b5362b', '2f3a55', '3a3d40')[k])
            with p.at(x, y, z, d):
                p.box(-.26, .26, .3, .82, .88, 1.38, 'paint', ('d9722a', 'b5362b', '2f7a4c')[k], skip='b')


@piece('cafe-south', (-43., -107., 3.2), ranges=(100, 280, 900))
def cafe_south(p, lod):
    """Roadside cafe west of Block 22 (Kamath Cafe on the student map): yellow walls, pergola terrace. Look estimated."""
    real(p)
    with site(p, (-39.2, -112.4), (-41.2, -101.9), 3.2) as s:
        L, D, H, wall, trim = 10.69, 8., 3.3, 'e9b84a', '2f5a3c'
        hut(p, L, D, H, wall, [dict(x0=.8, x1=3., z0=.0, z1=2.3, fill='void'), dict(x0=7.9, x1=10., z0=.85, z1=2.3, frame=trim, glass='4a5654', nx=3)], [(3.8, 7.2, .08)], [rear_door(1.6), *louvres(L, 2)], windows(D, 2, 1.5, 1., 2.3, frame=trim, nx=3))
        flat_roof(p, 0, L, 0, D, H, .55, wall, cap='2f5a3c', tanks=((2.2, 6.2),))
        double_door(p, .8, 3., .1, trim, '6b7f78', 2.2)
        p.box(-.06, L+.06, -.1, 0, H-.1, H+.5, 'paint', trim, skip='n'); p.sign('CAFE  JUICE  MEALS', L/2, -.115, H+.2, 6.6, .42, 'letters', 'ffe9a8', trim)
        counter(p, 3.8, 7.2, .08, 'cafe-south-counter', 'Cafe by Block 22', 'ORDER', 'Neer dosa 45  Buns 25\nLime soda 30  Biryani 120', 241, '9c3a24', 2.25, 0., wall)
        T = -4.4
        slab(p, -.2, L+.2, T, 0, .08, 'floor_tile', 'a4563c')
        if lod < 2:                                                    # timber pergola with bamboo screen roof
            for k in range(4):
                x = .1+(L-.2)*k/3
                p.box(x-.07, x+.07, T+.15, T+.29, -.2, 2.55, 'wood', '6b4a30', skip='tb'); p.block(rect2(x-.07, T+.15, x+.07, T+.29), -.2, 2.55)
                p.box(x-.05, x+.05, T-.2, 0, 2.55, 2.7, 'wood', '6b4a30')
            for k in range(26 if lod == 0 else 5):
                y = T-.1+k*(4.3/(26 if lod == 0 else 5))
                p.box(-.4, L+.4, y, y+(.11 if lod == 0 else .6), 2.7, 2.74, 'wood', ('b08d58', '9c7a4a')[k % 2])
        else:
            p.box(-.4, L+.4, T, 0, 2.66, 2.74, 'wood', 'a58352')
        for k, (x, y) in enumerate(((1.6, -3.1), (5.3, -3.1), (9., -3.1), (9.2, -1.2))):
            table(p, x, y, .08, 0, ('2f5a3c', 'c9552a')[k % 2], f'cafe-south-t{k+1}-', '8a6a48', 1.25, 4, .7)
        for k in range(3):
            festoon(p, (.1+3.5*k, T+.2, 2.5), (.1+3.5*(k+1), T+.2, 2.5), .25, 9, lit=1)
        for x, y in ((-.05, T+.5), (L+.05, T+.5), (3.4, -.35), (7.6, -.35)):
            pot(p, x+(.45 if x < 0 else -.45 if x > L else 0), y, .08, int(x*8+90), .24)
        hedge(p, -.1, 3.6, T-.45, s.ground(1.5, T-.45), 243, .6, .45); hedge(p, 7., L, T-.45, s.ground(9., T-.45), 244, .6, .45)
        tube(p, 5.5, -.7, 2.52, 1.2)
        with p.at(L, D, 0, 180):
            duct(p, 6.4, 2.5, 5., 0, .2); gas_cage(p, 8., 10., -.05, 0, 3); bulkhead(p, 3.2, 2.4)


@piece('noodle-point', (34., -104.5, .5), ranges=(90, 240, 800))
def noodle_point(p, lod):
    """Noodle stall between Block 6 and Hostel road. The dark sheet roof shows in the August 2026 gate photo."""
    real(p)
    with site(p, (31.2, -101.4), (32.7, -108.6), .78) as s:
        L, D, wall, red = 7.35, 4.1, 'e8d9a8', 'c23a22'
        hut(p, L, D, 2.35, wall, [rear_door(5.9, 1., '7a3a2a')], [(1., 5.2, .02)], [], [], 'plaster_old', -1.6)
        for x in (0, L):
            toward(p, [(x, 0, 2.35), (x, D, 2.35), (x, D, 2.95), (x, 0, 2.6)], (-1 if x == 0 else 1, 0, 0), 'sheet_metal', '55595a')
        toward(p, [(0, D, 2.35), (L, D, 2.35), (L, D, 2.95), (0, D, 2.95)], (0, 1, 0), 'sheet_metal', '55595a')
        toward(p, [(0, 0, 2.35), (L, 0, 2.35), (L, 0, 2.6), (0, 0, 2.6)], (0, -1, 0), 'sheet_metal', '55595a')
        tin_top(p, -.5, L+.5, -1., D+.3, 2.38, 3.02, '3d4244')
        for x in (.1, L/2+1.6, L-.1) if lod == 0 else ():               # the kerb is 0.8 m from the wall: brackets, no posts
            p.tube([(x, 0, 1.75), (x, -.85, 2.34)], .025, 'metal', '4a5054', 5)
        slab(p, -.4, L+2.6, -.6, 0, .02, 'concrete', 'aaa394'); slab(p, L, L+2.6, 0, 2.6, .02, 'concrete', 'aaa394')
        counter(p, 1., 5.2, .02, 'noodle-point-counter', 'Noodle Point', '', 'Plain 40  Cheese 55\nChicken 75  Egg bun 45', 251, red, 2.3, 0., wall)
        if lod == 0:                                                    # packets hung in strips, stove with a pan
            for k in range(8):
                for r in range(3):
                    x = 1.2+k*.17
                    p.box(x, x+.13, .06, .08, 2.1-r*.2, 2.27-r*.2, 'paint', ('e8b21c', 'd9722a', 'c23a22')[(k+r) % 3], skip='n')
            p.box(3.6, 4.4, .1, .6, .97, 1.08, 'metal', '3a3d3f', skip='b'); p.lathe([(.12, 1.08), (.2, 1.2), (.21, 1.2), (0, 1.16)], 'metal', '55595b', 12, 4., .35)
        edge_sign(p, L/2, -1.02, 2.4, 3.4, 'NOODLE POINT', red)
        for k, (x, y) in enumerate(((8., .5), (8.9, .4), (8.2, 1.5), (9.2, 1.4), (8.7, 2.2))):
            stool(p, x, y, .02, ('c23a22', 'e8b21c')[k % 2]); p.spot(f'noodle-point-s{k+1}', 'seat', x, y, .46)
        tube(p, 3., -.6, 2.4, 1.2); bin_(p, 7.8, 2.3, .02)


@piece('fast-food', (390., -66., -28.05), ranges=(110, 300, 1000))
def fast_food(p, lod):
    """Fast food cafe by Block 19 (Hit and Run on the student map), moved clear of the road. Food as in the September 2026 clip."""
    real(p)
    with site(p, (379.6, -59.6), (394.6, -77.4), -28.05) as s:
        L, D, H, wall, blue, orange = 23.28, 9.6, 3.7, '3d4246', '1f6fb0', 'e8762a'
        hut(p, L, D, H, wall, [dict(x0=1.2, x1=9.6, z0=.0, z1=2.7, fill='void')], [(11., 14.6, .1), (16.4, 20.4, .1)], [rear_door(4., 1.1), *louvres(L-8, 4)], windows(D, 2, 1.8, 1., 2.5, frame='2a2d30', nx=3), 'plaster', -5.2)
        flat_roof(p, 0, L, 0, D, H, .8, wall, tanks=((3., 7.6), (5., 7.6)))
        curtain(p, 1.2, 9.6, .02, 2.7, 5, 1, '5b6f76', .1, '1f2224', (), 'b7cedb', 261)
        with p.at(0, .06):
            double_door(p, 4.6, 6.2, .03, '1f2224', '7f979f', 2.2)
        p.box(0, L, -.14, 0, 2.95, H+.85, 'paint', '24282b', skip='n')
        for a, b, t in ((0, L, orange), (0, L, blue)):
            z = 2.95 if t == orange else H+.75
            p.box(a, b, -.18, -.14, z, z+.1, 'paint', t, skip='n')
        p.sign('FAST FOOD CAFE', 6.8, -.16, 3.75, 9., .75, 'letters', 'ffffff', '24282b'); p.sign('SHAWARMA  BURGERS  NOODLES', 16.8, -.16, 3.75, 9.6, .42, 'letters', orange, '24282b')
        slab(p, 0, L, -2.7, 0, .1, 'paver_grey', '9a958c', -1.6)
        for k in range(3):                                              # steps where the road is lower
            for a, b in ((.4, 3.6), (L-3.6, L-.4)):
                slab(p, a, b, -2.7-.32*(k+1), -2.7, .1-.18*(k+1), 'concrete', 'a39c8f', -1.6)
        counter(p, 11., 14.6, .1, 'fast-food-counter', 'Fast food cafe', 'SHAWARMA', 'Shawarma roll 90  Plate 130\nSpicy roll 100', 262, orange, 2.3, 0., wall)
        counter(p, 16.4, 20.4, .1, 'fast-food-counter-2', 'Fast food cafe, burgers', 'BURGERS + NOODLES', 'Chicken burger 110  Fries 80\nEgg noodles 90  Momos 70', 263, blue, 2.3, 0., wall)
        if lod == 0:                                                    # upright grill
            p.box(11.2, 11.95, .5, .85, 1.05, 1.95, 'metal', '55595b'); p.face([(11.28, .49, 1.15), (11.87, .49, 1.15), (11.87, .49, 1.85), (11.28, .49, 1.85)], 'glow', 'ff6a2a', a=60)
            p.lathe([(.0, 1.1), (.09, 1.14), (.17, 1.35), (.2, 1.6), (.13, 1.8), (0, 1.84)], 'paint', 'b8752c', 12, 11.58, .28)
        for k, x in enumerate((2.6, 8.4)):
            umbrella(p, x, -1.2, .1, (blue, orange)[k]); table(p, x, -1.2, .1, 0, '2a2d30', f'fast-food-t{k+1}-', 'd9d4c8', 1.25, 4, .7)
        slab_bench(p, 15., 16.2, -.4, .1, 'fast-food-b')
        for x in (3., 9., 14.8, 21.):
            p.light(x, -.6, 2.9, 'wall', 'ffe6c4', .8)
        with p.at(L, D, 0, 180):
            duct(p, 9., 2.6, 5.6, 0, .28); duct(p, 13., 2.6, 5.6, 0, .28); ac(p, 18., 2.7); ac(p, 6., 2.7)


@piece('xerox-tea', (165., -158., -4.05), ranges=(90, 240, 800))
def xerox_tea(p, lod):
    """Copy shop and tea stall side by side on Hostel ridge road, next to Block 8."""
    real(p)
    with site(p, (162., -162.2), (169.4, -161.), -4.05) as s:
        L, D, H, wall, M = 7.5, 7.1, 2.9, 'e9e4d4', 4.35
        hut(p, L, D, H, wall, [dict(x0=.25, x1=1.25, z0=0., z1=2.1, fill='door', frame='50585a', glass='6f7f84')], [(1.6, 4., .06), (4.75, 7.15, .06)], [rear_door(2.)])
        flat_roof(p, 0, L, 0, D, H, .5, wall)
        slab(p, -.1, L+.1, -1.7, 0, .06, 'concrete', 'b0a99b')
        counter(p, 1.6, 4., .06, 'xerox-counter', 'Copy shop', 'PHOTOCOPY', 'A4 1  Colour 10\nBinding 40  Lab record 60', 271, '2f5f9a', 2.2, 0., wall, board='RATES')
        counter(p, 4.75, 7.15, .06, 'tea-counter', 'Tea stall', 'TEA  COFFEE', 'Tea 12  Coffee 15\nBun 20  Samosa 15', 272, 'c9a21c', 2.2, 0., wall)
        p.box(M-.04, M+.04, -.12, 0, -.2, H+.5, 'plaster_old', 'c9c2b0', skip='n')
        p.box(4.45, L+.15, -1.6, -.0, 2.78, 2.82, 'sheet_metal', 'd9b43a'); p.box(-.15, 4.3, -1.3, 0, 2.84, 2.88, 'sheet_metal', '5f86b0')
        for k, x in enumerate((5.1, 6., 6.9)):
            stool(p, x, -1.3, .06, 'c9552a'); p.spot(f'tea-s{k+1}', 'seat', x, -1.3, .5)
        if lod == 0:                                                    # tea urn and glasses
            p.cyl(5., .35, 1.02, 1.42, .14, 'metal', 'c9a05a', 12); p.lathe([(.14, 1.42), (.05, 1.5), (0, 1.55)], 'metal', 'c9a05a', 12, 5., .35)
            for k in range(6):
                p.cyl(5.4+k*.1, .18, 1.02, 1.12, .03, 'glass', 'c98a4a', 6)
        tube(p, 2.8, -.6, 2.8, .9); tube(p, 6., -.6, 2.74, .9); poster(p, .75, -.012, 2.2, .7, .5, 273)
        slab_bench(p, -.2, 2.2, -2.6, s.ground(1., -2.6), 'xerox-b'); bin_(p, 7.9, -1.4, s.ground(7.9, -1.4))


@piece('poornima', (147., -297.5, -1.95), ranges=(90, 260, 800))
def poornima(p, lod):
    """Canteen and cash machine on the south side of the building by the tennis courts."""
    real(p)
    with site(p, (140., -301.4), (153.8, -298.7), -1.95) as s:
        L, D, wall, green = 14.06, 4.55, 'dfe6d2', '2f6b45'
        with p.at(0, 0, .3):                                            # ATM room, a little higher up the slope
            hut(p, 4.6, D, 2.9, 'e6e8ea', [dict(x0=1.2, x1=3.4, z0=0, z1=2.3, fill='void')], (), (), (), 'plaster', -1.2)
            flat_roof(p, 0, 4.6, 0, D, 2.9, .35, 'e6e8ea')
            curtain(p, 1.2, 3.4, .02, 2.3, 2, 1, '6f8790', .1, 'c9cdce', (), 'b7cedb', 281)
            p.box(-.05, 4.65, -.12, 0, 2.4, 3.1, 'paint', '1d4f8c', skip='n'); p.sign('ATM', 2.3, -.135, 2.76, 1.8, .5, 'letters', 'ffffff', '1d4f8c', sub='')
            slab(p, .4, 4.2, -1.2, 0, .04, 'granite', 'a8a199', -1.2)
            p.box(2.35, 2.42, .02, .1, .9, 1.3, 'metal', STEEL); ac(p, 4., 2.0); p.light(2.3, -.5, 2.3, 'tube', 'eaf2ff', .8)
            p.spot('poornima-atm', 'info', 2.3, -.7, .04, 90, name='ATM')
        with p.at(5.4, 0, 0):
            W1 = L-5.4
            hut(p, W1, D, 2.8, wall, [dict(x0=.3, x1=1.3, z0=0., z1=2.1, fill='door', frame=green, glass='4a7a5a')], [(1.9, 5.1, .06)], (), (), 'plaster_old', -1.6)
            for x in (0, W1):
                toward(p, [(x, 0, 2.8), (x, D, 2.8), (x, D, 3.5), (x, 0, 2.95)], (-1 if x == 0 else 1, 0, 0), 'plaster_old', wall)
            toward(p, [(0, 0, 2.8), (W1, 0, 2.8), (W1, 0, 2.95), (0, 0, 2.95)], (0, -1, 0), 'plaster_old', wall)
            tin_top(p, -.25, W1+.3, -2.5, D, 2.5, 3.55, '6f8f7a')
            for x in (0, W1/2, W1):
                p.cyl(x, -2.35, -1., 2.52, .045, 'metal', green, 6, caps=False); p.block(rect2(x-.06, -2.41, x+.06, -2.29), -1., 2.5)
            slab(p, -.2, W1+.1, -2.6, 0, .06, 'floor_tile', '9a8f7a', -1.6)
            counter(p, 1.9, 5.1, .06, 'poornima-counter', 'Poornima Canteen', '', 'Lemon juice 25  Egg puff 25\nMeals 70  Banana 8', 282, green, 2.2, 0., wall)
            fridge(p, 5.9, -.03, .06, '1f4f9a', 'COLD DRINKS')
            edge_sign(p, W1/2, -2.52, 2.52, 4.6, 'POORNIMA CANTEEN', green)
            for k, x in enumerate((2., 5.4)):
                table(p, x, -1.6, .06, 0, 'c9552a', f'poornima-t{k+1}-', 'd9d4c8', 1.2, 4, .6)
            p.rail([(4., -2.5, .06), (W1, -2.5, .06), (W1, -.1, .06)], .95, STEEL, 1.5, 2)
            tube(p, 3.6, -1., 2.62, 1.2)
        for k in range(2):
            slab(p, 5.3-.0*k, 6.6, -2.6-.32*(k+1), -2.6, .06-.17*(k+1), 'concrete', 'a39c8f', -1.6)


@piece('library-canteen', (-11., 421., 6.45), ranges=(90, 260, 800))
def library_canteen(p, lod):
    """Lean-to canteen between the library south wing and AB3."""
    real(p)
    with site(p, (-13.9, 428.3), (-14., 414.7), 6.45) as s:
        L, D, wall, maroon = 13.6, 5.7, 'ece2c8', '7a2a2c'
        hut(p, L, D, 2.7, wall, [dict(x0=1., x1=2.2, z0=.0, z1=2.1, fill='door', frame=maroon, glass='7c4a35'), dict(x0=11.4, x1=12.9, z0=1., z1=2.2, frame=maroon, glass='4a5654', nx=3)], [(3.4, 6.2, .18), (7.6, 10.4, .18)], (), louvres(D, 1), 'plaster_old', -1.6)
        for x in (0, L):
            toward(p, [(x, 0, 2.7), (x, D, 2.7), (x, D, 3.6), (x, 0, 2.95)], (-1 if x == 0 else 1, 0, 0), 'plaster_old', wall)
        toward(p, [(0, 0, 2.7), (L, 0, 2.7), (L, 0, 2.95), (0, 0, 2.95)], (0, -1, 0), 'plaster_old', wall)
        tin_top(p, -.25, L+.25, -2.6, D, 2.55, 3.65, 'a4483a')
        for k in range(5):
            x = .1+(L-.2)*k/4
            p.cyl(x, -2.45, -1.2, 2.56, .045, 'metal', '5a5f61', 6, caps=False); p.block(rect2(x-.06, -2.51, x+.06, -2.39), -1.2, 2.5)
        slab(p, -.1, L+.1, -2.7, 0, .18, 'floor_tile', 'b08a68', -1.6)
        counter(p, 3.4, 6.2, .18, 'library-canteen-counter', 'Library Canteen', '', 'Coffee 15  Samosa 15\nVeg roll 40  Maggi 40', 291, maroon, 2.2, 0., wall)
        counter(p, 7.6, 10.4, .18, 'library-canteen-counter-2', 'Library Canteen, juices', '', 'Watermelon 40  Lime 25\nCold coffee 45', 292, '2f6b45', 2.2, 0., wall)
        for k, x in enumerate((1.5, 4.4, 8.6, 11.8)):
            table(p, x, -1.75, .18, 0, ('e3ddcf', 'c9552a')[k % 2], f'library-canteen-t{k+1}-', 'aeb3b4', 1.2, 4, .62)
        p.rail([(9.4, -2.62, .18), (L, -2.62, .18), (L, -.1, .18)], .95, STEEL, 1.5, 2)
        edge_sign(p, 4.8, -2.62, 2.57, 3.2, 'CANTEEN', maroon); edge_sign(p, 9., -2.62, 2.57, 2.2, 'JUICE', '2f6b45')
        for x in (3., 10.):
            tube(p, x, -1.1, 2.75, 1.2); fan(p, x+1.8, -1.2, 2.85, .2)
        bin_(p, -.6, -1.2, s.ground(-.6, -1.2))


@piece('cafeteria', (-8., 523., 7.8), ranges=(100, 280, 900))
def cafeteria(p, lod):
    """MIT Cafeteria in the east-facing pocket of NLH: juice counter at the door, dosas and sandwiches. Look estimated."""
    real(p)
    with site(p, (-.22, 518.4), (-2.45, 529.1), 7.8) as s:
        L, D, H, wall, trim = 10.93, 12.8, 3.8, 'efe9dc', 'c4622a'
        hut(p, L, D, H, wall, [dict(x0=.7, x1=5.7, z0=0, z1=2.9, fill='void')], [(6.6, 10., .12)], [rear_door(2.), *louvres(L, 2)], windows(D, 3, 1.8, 1., 2.5, frame='50585a', nx=3), 'plaster')
        flat_roof(p, 0, L, 0, D, H, .8, wall, tanks=((2.4, 10.4), (4.2, 10.4)))
        curtain(p, .7, 5.7, .02, 2.9, 4, 1, '55696f', .12, '3a3d3f', (), 'b7cedb', 301)
        with p.at(0, .08):
            double_door(p, 2.3, 4.1, .03, '3a3d3f', '7f979f', 2.25)
        p.box(-.1, L+.1, -.9, 0, 3.02, 3.14, 'concrete', 'd8d3c6', skip='n')
        for k in range(14 if lod == 0 else 0):                           # timber slats behind the name
            x = .15+k*.76
            p.box(x, x+.62, -.06, 0, 3.2, 4.5, 'wood', ('a87448', '9a6a40', 'b07c50')[k % 3], skip='n')
        p.box(1.2, L-1.2, -.14, -.06, 3.5, 4.24, 'paint', trim, skip='n'); p.sign('MIT CAFETERIA', L/2, -.155, 3.87, 7., .5, 'letters', 'ffffff', trim)
        slab(p, -.2, L+.2, -3.6, 0, .12, 'paver_grey', 'b0a79a', -.9)
        p.box(.2, L-.2, -3.95, -3.6, -.9, -.12, 'concrete', 'a39c8f', skip='bn'); p.walk([(.2, -3.95), (L-.2, -3.95), (L-.2, -3.6), (.2, -3.6)], -.12)
        counter(p, 6.6, 10., .12, 'cafeteria-counter', 'MIT Cafeteria', 'JUICE COUNTER', 'Masala dosa 50  Sandwich 45\nOrange juice 40  Coffee 20', 302, trim, 2.3, 0., wall)
        if lod == 0:                                                    # fruit in baskets on the sill
            rnd = Random(303)
            for k in range(3):
                x = 7.9+k*.42
                p.lathe([(.12, 1.07), (.18, 1.18), (.16, 1.18), (0, 1.12)], 'wood', 'a87c48', 10, x, .05)
                for j in range(6):
                    a = j*1.05
                    p.lathe([(0, 1.15), (.05, 1.2), (0, 1.25)], 'paint', ('e8862a', 'd9b21c', 'b5362b')[k], 6, x+.09*cos(a), .05+.09*sin(a))
        for k, (x, y) in enumerate(((1.6, -2.3), (5.2, -2.5), (9.2, -2.6))):
            umbrella(p, x, y, .12, (trim, 'd9b21c', trim)[k]); table(p, x, y, .12, 0, ('e3ddcf', 'c4622a')[k % 2], f'cafeteria-t{k+1}-', 'd9d4c8', 1.2, 4, .65)
        for x in (.2, 6.15, 10.6):
            pot(p, x, -.45, .12, int(x*9+30), .25)
        tube(p, 8.3, -.5, 2.98, 1.2); p.light(3.2, -.6, 2.95, 'wall', 'ffe6c4', .8)
        with p.at(L, D, 0, 180):
            duct(p, 7.6, 2.7, 5.7); ac(p, 4.4, 2.7)


@piece('merch', (-29.5, 513.5, 7.8), ranges=(80, 220, 700))
def merch(p, lod):
    """Clothing cabin against the inner wall of the NLH court."""
    real(p)
    with site(p, (-31.5, 516.3), (-30.2, 509.8), 7.8) as s:
        L, D, navy = 6.63, 3.2, '24344f'
        hut(p, L, D, 2.8, 'dfe2e4', [dict(x0=.3, x1=3.3, z0=.35, z1=2.4, fill='void')], [(3.9, 6.2, .06)], (), (), 'paint', -.6)
        p.box(-.15, L+.15, -.9, D, 2.8, 2.98, 'paint', navy, top=('sheet_metal', '6b7076'))
        curtain(p, .3, 3.3, .35, 2.4, 2, 1, '7f949c', .1, 'dfe3e3', (), 'b7cedb', 311)
        if lod == 0:                                                    # shirts on hangers behind the glass
            for k, t in enumerate(('24344f', 'c4622a', 'e9e6dc', '7a2a2c', '3f6a4f')):
                x = .65+k*.57
                p.face([(x-.13, .092, 1.05), (x+.13, .092, 1.05), (x+.14, .092, 1.6), (x+.24, .092, 1.5), (x+.27, .092, 1.62), (x+.1, .092, 1.78), (x-.1, .092, 1.78), (x-.27, .092, 1.62), (x-.24, .092, 1.5), (x-.14, .092, 1.6)], 'fabric', t)
        slab(p, -.1, L+.1, -1.2, 0, .06, 'wood', '9a7a58')
        counter(p, 3.9, 6.2, .06, 'merch-counter', 'Campus Merch Store', 'CAMPUS MERCH', 'Hoodie 899  T-shirt 399\nCap 249  Sticker 20', 312, navy, 2.2, 0., 'dfe2e4', board='PRICES')
        p.light(2., -.5, 2.7, 'wall', 'ffe6c4', .7)


@piece('forest-cafe', (210.8, -23.2, -18.04), ranges=(90, 260, 800))
def forest_cafe(p, lod):
    """Tiled roadside cafe below the forest path (Kotyans Cafe on the student map, Utility in our data). Look estimated."""
    real(p)
    with site(p, (206., -18.6), (209.2, -29.5), -18.04) as s:
        L, D, E, wall, wood = 11.36, 6.55, 3., 'd6e2d8', '5d4030'
        hut(p, L, D, E, wall, [dict(x0=1., x1=2.1, z0=.15, z1=2.25, fill='door', frame='2f5f7a', glass='4a7a90'), dict(x0=8.3, x1=10.2, z0=1., z1=2.2, frame='2f5f7a', glass='454f50', nx=3, nz=2)], [(3., 6.6, .15)], [rear_door(2.), *louvres(L, 2)], windows(D, 2, 1.2, 1., 2.1, frame='2f5f7a', nx=2, nz=2))
        gable(p, 0, L, 0, D, E, 2.1, .6, .5, '74493a', wall, patches=16, seed=321, fascia='5d4030')
        p.block(rect2(0, D*.25, L, D*.75), E, E+1.2)
        slab(p, -.2, L+.2, -3.1, 0, .15, 'concrete', 'a0584a')
        lean(p, -.2, L+.2, -3., -.05, 2.35, 2.75, '3f78a8', 5, '6b7276', 0., .1, 2, 2)
        counter(p, 3., 6.6, .15, 'forest-cafe-counter', 'Cafe by the forest path', '', 'Tea 12  Omelette 40\nParotta 15  Fish fry 110', 322, '2f5f7a', 2.15, 0., wall)
        edge_sign(p, 4.8, -3.02, 2.38, 2.4, 'CAFE', '2f5f7a')
        for k, x in enumerate((1.7, 5.4, 9.4)):
            table(p, x, -2., .15, 0, ('2f62a8', 'e3ddcf')[k % 2], f'forest-cafe-t{k+1}-', 'cfc4b2', 1.25, 4, .65)
        for k, (x, y) in enumerate(((2.4, -5.), (7.8, -5.2))):
            table(p, x, y, s.ground(x, y)+.02, 8*k-4, 'e3ddcf', f'forest-cafe-y{k+1}-', 'cfc4b2', 1.25, 4, .65)
        with p.at(L, D, 0, 180):
            duct(p, 6.4, 2.2, 5.2, 0, .2); gas_cage(p, 8.4, 10.4, -.05, 0, 3); bulkhead(p, 3.2, 2.4)
        bush(p, -1.6, -.4, -1., -.05, 323, .5); bush(p, L+.5, L+1.7, 1.5, -.05, 330, .5)


@piece('poly-canteen', (203., 474.6, -17.9), ranges=(80, 240, 800))
def poly_canteen(p, lod):
    """Polytechnic canteen, outside the fence: a plain building seen from a distance."""
    real(p)
    with site(p, (200.1, 480.4), (200.1, 468.6), -17.9) as s:
        L, D, wall = 11.8, 5.9, 'e6dcc0'
        hut(p, L, D, 2.9, wall, [rear_door(1.), dict(x0=3., x1=6., z0=1., z1=2.3, frame='6b3a2c', glass='454f50', nx=4), dict(x0=7.4, x1=10.4, z0=1., z1=2.3, frame='6b3a2c', glass='454f50', nx=4)], (), louvres(L, 3))
        gable(p, 0, L, 0, D, 2.9, 1.7, .6, .4, '7a4a3a', wall, patches=8, seed=331)
        tin_roof(p, 0, L, -2.4, 0, 2.3, 2.7, '8fa39a', 4, '6b7276', -.1); p.sign('CANTEEN', 6., -.05, 2.62, 2.2, .36, fg='ffffff', bg='6b3a2c')


@piece('west-stalls', (-154., 210., 1.4), ranges=(80, 240, 900))
def west_stalls(p, lod):
    """Six food huts on the public road west of the fence (outlines from the student map). Only seen from inside, so kept plain."""
    real(p)
    rows = (((-155.8, 181.5), (-136., 186.9), 8.6), ((-159., 189.2), (-139.7, 194.7), 5.6), ((-157.1, 208.9), (-151.9, 194.4), 9.), ((-162., 226.5), (-158.2, 212.6), 9.), ((-167.2, 247.5), (-162.5, 229.7), 9.), ((-177.9, 235.3), (-179.4, 244.7), 12.))
    for k, (a, b, D) in enumerate(rows):
        e, n = (a[0]+b[0])/2, (a[1]+b[1])/2
        with site(p, b, a, place.ground(e, n)+.1):
            L = hypot(b[0]-a[0], b[1]-a[1])
            D = min(D, 7.)
            wall, tint = ('e2d3ae', 'cfdcd2', 'e8c98a', 'dfe2e4', 'd9b9a0', 'e6e2d4')[k], ('3f78a8', 'a4483a', '6f8f7a', '8d9396', '3f78a8', 'a4483a')[k]
            n = round(L/3.4)
            hut(p, L, D, 2.7, wall, [dict(x0=L*j/n+.4, x1=L*(j+1)/n-.4, z0=.0 if j % 3 else 1., z1=2.3, fill='void') for j in range(n)] if lod < 2 else ())
            for j in range(n if lod < 2 else 0):
                shutter(p, L*j/n+.4, L*(j+1)/n-.4, .1, 0 if j % 3 else 1., 2.3, ('8d9396', '5f86b0', 'b0a48c')[(j+k) % 3])
            for x in (0, L):
                toward(p, [(x, 0, 2.7), (x, D, 2.7), (x, D, 3.6), (x, 0, 2.9)], (-1 if x == 0 else 1, 0, 0), 'sheet_metal', 'b9bdb8')
            toward(p, [(0, D, 2.7), (L, D, 2.7), (L, D, 3.6), (0, D, 3.6)], (0, 1, 0), 'sheet_metal', 'b9bdb8')
            tin_top(p, -.3, L+.3, -1.8, D+.2, 2.55, 3.65, tint, .5)
            edge_sign(p, L/2, -1.82, 2.58, 3., ('MEALS', 'JUICE', 'ROLLS', 'CHATS', 'BIRYANI', 'TEA')[k], ('a3541f', '2f6b45', 'b5362b', '2c5a8a', '7a2a2c', '55595b')[k])
            p.light(L/2, -1., 2.5, 'tube', 'fff0d6', .7)
