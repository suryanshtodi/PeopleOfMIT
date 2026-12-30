"""TechShop (finished 2026) and the student project workshops across the road from it.

TechShop frame: x runs along the front from the south corner (0) to the north corner (31), y goes into the
building (0 front, 37 rear), z = 0 is the finished ground. Fronts face local -y.
"""
from math import cos, exp, floor, hypot, pi, radians, sin, sqrt
import random
import shapely as sh
import shapely.affinity
from shapely.geometry import LineString, Point, Polygon, box as rect2
from build import piece
import place
from academic import ac, campus, curtain, dist, edges, glassdoor, gz, lerp2, mix, pot, shift, solid, tubelight
from workshops import leaf, roller

W, D, REAR = 31., 37., 20.5                      # front, depth, where the windowless rear block begins
BRICKT, FINT = 'e2fff6', '93948c'                # facing brick and the grey-brown brick inside the portal
PINK, PINKD, PINKL = 'a9716c', '94605c', 'b98580'
CREAMC, BLACK, SMOKED = 'e3d8c8', '23272a', ('2c3436', '333c3e', '272f32', '39433f', '303a40')
MAROON = '9c6f72'
BAY, ARCHX = 3.3, (3.25, 6.55, 9.85, 21.15, 24.45, 27.75)
DOORX = (11.5, 19.5)                             # the square portal
FL2, CAN1, FL3, CAN2 = 9.0, 12.3, 12.62, 16.35   # balcony floors and the wall line of the two canopies


def frame(p):
    """TechShop frame inside a piece placed anywhere."""
    e, n = campus_xy(0, 0)
    return p.at(e-p.origin[0], n-p.origin[1], 0, 118)


def campus_xy(x, y):
    """TechShop frame to campus east, north."""
    c, s, u, v = cos(radians(28)), sin(radians(28)), D/2-y, x-W/2
    return 37+u*c-v*s, -268+u*s+v*c


# ---- upright shapes ------------------------------------------------------------------------------
def vface(p, poly, y, mat, tint, **kw):
    """Upright surface at depth y facing -y, from a shapely polygon in x and z."""
    for part in sh.get_parts(poly):
        if part.geom_type != 'Polygon' or part.area < 1e-5:
            continue
        for t in sh.constrained_delaunay_triangles(part).geoms:
            p.face([(q[0], y, q[1]) for q in list(sh.orient_polygons(t).exterior.coords)[:3]], mat, tint, **kw)


def archpath(cx, zc, r, z0, n):
    return [(cx-r, z0)]+[(cx-r*cos(pi*k/n), zc+r*sin(pi*k/n)) for k in range(n+1)]+[(cx+r, z0)]


def archpoly(cx, zc, r, z0, n):
    return Polygon(archpath(cx, zc, r, z0, n))


def ringface(p, cx, zc, ro, ri, y, z0, n, tint):
    """One brick ring of an arch, seen from the front: legs and round head, courses square to the path."""
    a, b, s = archpath(cx, zc, ro, z0, n), archpath(cx, zc, ri, z0, n), 0.
    for k in range(len(a)-1):
        L = (dist(a[k], a[k+1])+dist(b[k], b[k+1]))/2
        p.face([(a[k][0], y, a[k][1]), (b[k][0], y, b[k][1]), (b[k+1][0], y, b[k+1][1]), (a[k+1][0], y, a[k+1][1])], 'brick', tint,
               uv=[(ro, s), (ri, s), (ri, s+L), (ro, s+L)])
        s += L


def ringedge(p, cx, zc, r, y0, y1, z0, n, tint, out=False):
    """Depth of one step, from y0 back to y1. out: the outer rim of a ring that stands proud."""
    a, s = archpath(cx, zc, r, z0, n), 0.
    for k in range(len(a)-1):
        L = dist(a[k], a[k+1])
        f = [(a[k][0], y0, a[k][1]), (a[k][0], y1, a[k][1]), (a[k+1][0], y1, a[k+1][1]), (a[k+1][0], y0, a[k+1][1])]
        u = [(y0, s), (y1, s), (y1, s+L), (y0, s+L)]
        p.face(f[::-1] if out else f, 'brick', tint, uv=u[::-1] if out else u)
        s += L


def arch(p, cx, crown, top, seed=0, r=1.06, rings=5, step=.09, deep=.115, z0=0., bars=1.36):
    """Tall glazed arch in stepped brick rings, inside a shallow sunk panel that ends at `top`."""
    n = (18, 8, 5)[p.lod]
    zc, R, hw = crown-r, r+rings*step, BAY/2-.125
    panel = rect2(cx-hw, z0, cx+hw, top)
    if p.lod == 2:
        vface(p, archpoly(cx, zc, r+.2, z0, n), -.02, 'glass', '2b3335', a=60)
        return
    vface(p, panel.difference(archpoly(cx, zc, R, z0, n)), .07, 'brick', BRICKT)
    y = 0.
    if p.lod == 0:
        for a, b, c, d in ((cx-hw, z0, cx-hw, top), (cx-hw, top, cx+hw, top), (cx+hw, top, cx+hw, z0)):     # edge of the sunk panel
            p.quad((a, 0, b), (a, .07, b), (c, .07, d), (c, 0, d), 'brick', BRICKT)
        ringedge(p, cx, zc, R, 0, .07, z0, n, BRICKT, out=True)
        for k in range(rings):
            ringface(p, cx, zc, R-k*step, R-(k+1)*step, y, z0, n, mix(BRICKT, 'cfe6dd', .5*(k % 2)))
            ringedge(p, cx, zc, R-(k+1)*step, y, y+deep if k < rings-1 else y+.17, z0, n, 'cfe8df')
            y += deep
        y += .17-deep
    else:
        a, b = archpath(cx, zc, R, z0, n), archpath(cx, zc, r, z0, n)
        for k in range(len(a)-1):
            p.face([(a[k][0], 0, a[k][1]), (b[k][0], .5, b[k][1]), (b[k+1][0], .5, b[k+1][1]), (a[k+1][0], 0, a[k+1][1])], 'brick', 'c4dcd4')
        y = .5
    # glass, one storey to a pane row so that lit windows look like floors
    rnd = random.Random(seed*7+3)
    whole, z, k = archpoly(cx, zc, r+.02, z0, n), z0, 0
    while z < crown:
        hi = z+bars*(1 if p.lod == 0 else 3)
        hi = crown+.1 if hi > zc-.2 else hi
        for a, b in ((cx-r-.1, cx), (cx, cx+r+.1)) if p.lod == 0 else ((cx-r-.1, cx+r+.1),):
            vface(p, whole.intersection(rect2(a, z, b, hi)), y, 'glass', rnd.choice(SMOKED), a=(40+seed*31+(k//3)*83) % 250)
        z, k = hi, k+1
    if p.lod == 0:
        p.box(cx-.03, cx+.03, y-.07, y, z0, crown, 'metal', BLACK, skip='nbt')
        z = z0
        while z < zc+r*.6:
            w = r if z < zc else sqrt(max(0, r*r-(z-zc)**2))
            p.box(cx-w, cx+w, y-.06, y, z, z+.06, 'metal', BLACK, skip='nwe')
            z += bars


def hedge(p, x0, x1, y0, y1, z0, h, seed=1):
    """Clipped box hedge: dark core with ragged leaf tufts."""
    if p.lod == 2:
        return
    p.box(x0+.05, x1-.05, y0+.06, y1-.05, z0, z0+h*.72, 'fabric', '3a5224', skip='b')
    if p.lod:
        return
    rnd = random.Random(seed)
    for k in range(int((x1-x0)*(y1-y0)*95)):
        x, y = rnd.uniform(x0, x1), rnd.uniform(y0, y1)
        front = rnd.random() < .5
        z = z0+(rnd.uniform(.1, .8)*h if front else h*.68)
        if front:
            y = y0+.05
        a, s = rnd.uniform(0, 2*pi), rnd.uniform(.09, .16)
        c, q = cos(a)*s, sin(a)*s
        tint = rnd.choice(('4d6f2c', '5d8236', '3e5d26', '6c9140'))
        up = (0 if not front else rnd.uniform(-.05, .02), .5*s if not front else -.1)
        f = [(x-c*.5, y-q*.5, z), (x+c*.5, y+q*.5, z), (x+c*.5+q*.4, y+q*.5-abs(c)*.4+up[1]*.3, z+s*1.3), (x-c*.5+q*.4, y-q*.5-abs(c)*.4, z+s*1.2)]
        p.face(f, 'fabric', tint)
        p.face(f[::-1], 'fabric', tint)


def bars(p, x0, x1, y, z, h=1.05, gap=.125, double=True):
    """Black railing of upright flats between two columns of a wall frame."""
    if p.lod == 2:
        return
    if p.lod:
        p.quad((x0, y, z+.55), (x1, y, z+.55), (x1, y, z+h), (x0, y, z+h), 'metal', '3a4043')
        return
    for a, b in ((z+.08, z+.12), (z+h-.05, z+h), *(((z+h-.2, z+h-.17),) if double else ())):
        p.box(x0, x1, y-.025, y+.025, a, b, 'metal', '4b5357', skip='ew')
    n = max(2, round((x1-x0)/gap))
    for k in range(1, n):
        x = x0+(x1-x0)*k/n
        p.box(x-.011, x+.011, y-.012, y+.012, z+.12, z+h-.05, 'metal', '363c3f', skip='tb')


def canopy(p, inner, outer, zi, zo, t=.17, tint=PINK, soffit='a3726c', lip=PINKL, ends=False):
    """Sloping concrete eave between two matching paths, walls on the inside. Paths run anticlockwise."""
    s = 0.
    for k in range(len(inner)-1):
        a, b, c, d = inner[k], inner[k+1], outer[k+1], outer[k]
        p.face([(*d, zo), (*c, zo), (*b, zi), (*a, zi)], 'plaster', tint)
        p.face([(*d, zo-t), (*c, zo-t), (*c, zo), (*d, zo)], 'plaster', lip)
        if p.lod < 2:
            p.face([(*c, zo-t), (*d, zo-t), (*a, zi-t), (*b, zi-t)], 'plaster', soffit)
    if ends:
        for (a, d), flip in (((inner[0], outer[0]), 0), ((inner[-1], outer[-1]), 1)):
            q = [(*a, zi-t), (*d, zo-t), (*d, zo), (*a, zi)]
            p.face(q[::-1] if flip else q, 'plaster', tint)


# ---- the woven brick screens -----------------------------------------------------------------------
_R = random.Random(41)
_G = [[_R.random() for _ in range(64)] for _ in range(64)]


def noise(x, y):
    i, j = floor(x), floor(y)
    u, v = x-i, y-j
    u, v = u*u*(3-2*u), v*v*(3-2*v)
    g = lambda a, b: _G[b % 64][a % 64]
    return (g(i, j)*(1-u)+g(i+1, j)*u)*(1-v)+(g(i, j+1)*(1-u)+g(i+1, j+1)*u)*v


INK, INK2, WINE, RUST, AMBER = '262d49', '1f2338', '52292a', '8a4a33', 'ad6742'


def flame(s, z):
    """Glaze colour at s metres from the front corner and height z: tongues that end sharply on one side and fade on the other."""
    lean = s*.115-z*.05+1.25*noise(s*.10+3, z*.13)+.5*noise(s*.33, z*.30+9)
    t = lean-floor(lean)
    here = noise(s*.16+40, z*.21+31)                                        # where the blue glaze shows at all
    k = max(0., (here-.36)*.95)*(1.15-.03*z)
    if t < k:
        return INK if (int(s*2.7)*3+int(z*5)) % 5 else INK2
    f = (t-k)/(1-k)
    if f < .22:
        return mix(INK2 if k > .02 else WINE, WINE, f/.22)
    return mix(WINE, RUST, (f-.22)/.3) if f < .52 else mix(RUST, AMBER, min(1, (f-.52)/.3)) if f < .86 else mix(AMBER, WINE, (f-.86)/.28)


def screen(p, lod, px, pz, bw, bh, z0=.38, z1=11.86, mirror=False):
    """Woven wall of projecting brick ends in the current wall frame, 37 m long. The street corner is at x = D."""
    p.box(0, D, -.42, 0, -.4, z0-.04, 'plaster', '8e4a41', skip='nb')
    p.quad((0, 0, z0-.1), (D, 0, z0-.1), (D, 0, z1+.5), (0, 0, z1+.5), 'plaster', '261a18' if lod == 0 else '3a2520')
    if lod == 2:
        nx, nz = 12, 5
    elif lod == 1:
        nx, nz = 60, 26
    if lod:
        for i in range(nx):
            for j in range(nz):
                x, z, a, b = D*(i+.5)/nx, z0+(z1-z0)*(j+.5)/nz, D/nx/2, (z1-z0)/nz/2
                c = mix(flame(x if mirror else D-x, z), '241a19', .34)
                g = .72 if lod == 1 else 1.                                 # dark joints between the rows
                p.quad((x-a, -.3, z-b*g), (x+a, -.3, z-b*g), (x+a, -.3, z+b*g), (x-a, -.3, z+b*g), 'plaster', c)
        for x, f in ((0, 0), (D, 1)):
            q = [(x, 0, z0), (x, -.3, z0), (x, -.3, z1), (x, 0, z1)]
            p.face(q if not f else q[::-1], 'plaster', '6a3a2c')
        return
    rnd = random.Random(7)
    rows, cols = int((z1-z0)/pz), int(D/px)
    for j in range(rows):
        z = z0+j*pz+.02
        hi, lo = z+bh > 1.35, z < 2.2
        for i in range(cols+(j % 2)):
            x = (i+(0. if j % 2 else .5))*px+(D-cols*px)/2
            s = x if mirror else D-x
            wave = noise(s*.21+7, z*.27+2)
            y = -.2-.26*wave-(.05 if (i+j) % 2 else 0)
            y = min(y, -.3) if x < px or x > D-px else y
            r = rnd.random()
            c = mix(flame(s, z), 'd08a5a' if r > .8 else '1d1514', .10+.16*rnd.random())
            a, b, back = x-bw/2, x+bw/2, y+.13 if px*1.2 < x < D-px*1.2 else -.02
            p.face([(a, y, z), (b, y, z), (b, y, z+bh), (a, y, z+bh)], 'plaster', c)
            d = mix(c, '120c0b', .3)
            p.face([(b, y, z), (b, back, z), (b, back, z+bh), (b, y, z+bh)], 'plaster', d)
            p.face([(a, back, z), (a, y, z), (a, y, z+bh), (a, back, z+bh)], 'plaster', d)
            if lo:
                p.face([(a, y, z+bh), (b, y, z+bh), (b, back, z+bh), (a, back, z+bh)], 'plaster', c)
            if hi:
                p.face([(a, back, z), (b, back, z), (b, y, z), (a, y, z)], 'plaster', mix(c, '120c0b', .45))


@piece('techshop-screen-s', (47., -283., 1.9), (75, 300, 1500))
def screen_s(p, lod):
    with frame(p), p.along((0, D), (0, 0)):
        screen(p, lod, .36, .2, .25, .125)


@piece('techshop-screen-n', (27.5, -252.5, 1.9), (55, 260, 1500))
def screen_n(p, lod):
    with frame(p), p.along((W, 0), (W, D)):
        screen(p, lod, .5, .28, .35, .175, mirror=True)


# ---- the building --------------------------------------------------------------------------------
def flutes(L, n, depth, seg, lead=0., rib=.2):
    """Offsets (x, inward depth, bay number) of a wall with n hollow flutes along a length L."""
    q, b = [(0., 0., 0)] if lead else [], (L-lead)/n
    for k in range(n):
        x0 = lead+k*b
        q.append((x0+rib/2, 0., k))
        q += [(x0+rib/2+(b-rib)*j/seg, depth*sin(pi*j/seg)**.8, k) for j in range(1, seg)]
        q.append((x0+b-rib/2, 0., k))
    return [(0., 0., 0)]*(not lead)+q+[(L, 0., n)]


def rear_ring(depth, seg, off=0., ripple=0.):
    """Anticlockwise line of the rear block from (W, REAR) round to (0, REAR), moved out by off, with the flutes."""
    out = []
    for a, b, n, lead in (((W, REAR), (W, D), 4, .9), ((W, D), (0, D), 9, 0.), ((0, D), (0, REAR), 4, 0.)):
        L = dist(a, b)
        f = flutes(L, n, depth, seg, lead)
        if a == (0, D):
            f = [(L-x, d, k) for x, d, k in flutes(L, n, depth, seg, .9)][::-1]
        for x, d, k in f:
            d = -d*ripple if ripple else d
            x = x*(L+2*off)/L-off if a == (W, D) else x*(L+off)/L-(off if a[1] == D else 0)
            out.append(shift(a, b, x, off-d))
    return out


@piece('techshop', (37., -268., 1.9), (170, 460, 1800))
def techshop(p, lod):
    with frame(p):
        front(p)
        storeys(p)
        rear(p)
        block(p)
        roofs(p)
        if lod == 0:
            court(p)
            p.spot('techshop-view', 'view', 15.5, -16.5, 0, 90, label='TechShop')
            p.block(Polygon([(-.45, 0), (DOORX[0], 0), (DOORX[0], 7.9), (DOORX[1], 7.9), (DOORX[1], 0), (W+.45, 0), (W+.45, D), (-.45, D)]), -1, 19)


def front(p):
    x0, x1 = DOORX
    holes = [rect2(x-BAY/2+.125, -1, x+BAY/2-.125, 7.78) for x in ARCHX] if p.lod < 2 else []
    vface(p, rect2(0, -.4, W, FL2).difference(sh.union_all([rect2(x0, -1, x1, 7.7), *holes])), 0, 'brick', BRICKT)
    for k, x in enumerate(ARCHX):
        arch(p, x, 7.1, 7.78, seed=k)
    portal(p)
    if p.lod == 2:
        return
    p.box(0, W, -.05, 0, FL2-.1, FL2, 'brick', 'd6efe6', skip='nb')
    for a, b, s in ((1.6, x0-.05, 1), (x1+.05, W-1.6, 2)):                       # grey kerb with hedge boxes between the legs
        p.box(a, b, -.28, 0, -.3, .2, 'granite', 'b9bdbf', skip='nb')
    for k, x in enumerate(ARCHX):
        p.box(x-1.04, x+1.04, 0, .5, -.3, .2, 'granite', 'a9adaf', skip='nbew')
        hedge(p, x-1.0, x+1.0, -.05, .5, .2, .55, seed=k)
    p.sign('TECHSHOP', 15.75, -.09, 8.36, 5.4, 1.0, 'letters', fg='15110f')


def portal(p):
    x0, x1 = DOORX
    d, top, n, fl = 8., 7.7, 15, 2.25
    if p.lod == 2:
        p.face([(x0, .6, 0), (x1, .6, 0), (x1, .6, top), (x0, .6, top)], 'glass', '1d2224', a=90)
        return
    # folded brick side walls, soffit, the grey steel edge
    for a, s in ((x0, 1), (x1, -1)):
        q = []
        for k in range(7 if p.lod == 0 else 1):
            m = 7 if p.lod == 0 else 1
            y0, y1 = d*k/m, d*(k+1)/m
            q += [(a, y0), (a+s*.0, y0+(y1-y0)*.5), (a+s*.22, y0+(y1-y0)*.62), (a+s*.22, y1)] if p.lod == 0 else [(a, y0), (a, y1)]
        for u, v in zip(q, q[1:]):
            f = [(*u, 0), (*v, 0), (*v, top), (*u, top)]
            p.face(f if s > 0 else f[::-1], 'brick', FINT if (u[0] == v[0]) else '6d6e68')
    p.quad((x0, d, top), (x1, d, top), (x1, 0, top), (x0, 0, top), 'plaster', '6b5550')
    if p.lod == 0:
        for a, b, c, e in ((x0-.02, x0+.1, 0, top), (x1-.1, x1+.02, 0, top), (x0-.02, x1+.02, top-.1, top+.04)):
            p.box(a, b, -.07, .3, c, e, 'metal', '8b9194', skip='n')
        for x in (13., 15.5, 18.):
            for y in (2., 5.4):
                p.box(x-.35, x+.35, y-.06, y+.06, top-.05, top, 'paint', 'd9d5cc', skip='t')
                p.face([(x-.32, y+.045, top-.052), (x+.32, y+.045, top-.052), (x+.32, y-.045, top-.052), (x-.32, y-.045, top-.052)], 'glow', 'ffe2b0')
        p.light(15.5, 2.2, top-.25, 'tube', 'ffdca8', 1.3)
        p.light(15.5, 6.2, top-.25, 'tube', 'ffdca8', 1.3)
    # stair in maroon stone, spilling two metres in front of the wall
    run = .37
    with p.at(0, -2.0):
        p.stairs(x0-.0, x1+.0, 0, 0, n, fl/n, run, 'granite', MAROON)
    y1 = -2.0+n*run
    if p.lod == 0:
        for k in range(6):                                                    # lower steps return along the wall on both sides
            y, z = -2.0+k*run, k*fl/n
            e = .35
            for a, b in ((x0-e, x0), (x1, x1+e)):
                p.box(a, b, y, 0, z, z+fl/n, 'granite', MAROON, skip='nb'+('e' if b == x0 else 'w'))
        p.block([(x0-.35, -2), (x0, -2), (x0, 0), (x0-.35, 0)], 0, .3)
        p.block([(x1, -2), (x1+.35, -2), (x1+.35, 0), (x1, 0)], 0, .3)
    p.quad((x0, y1, fl), (x1, y1, fl), (x1, d, fl), (x0, d, fl), 'granite', 'b39a94')
    p.walk([(x0, y1), (x1, y1), (x1, d), (x0, d)], fl)
    # glass front with closed doors
    with p.at(0, d):
        curtain(p, [(x0, 0), (x1, 0)], fl, top, [fl+2.45, fl+3.9], 1.14, SMOKED, frame=BLACK, seed=5)
        glassdoor(p, 15.5, -.0, fl, 2.1, 2.35, '4a585a')
    if p.lod == 0:
        for x in (13.9, 14.2, 17., 17.3):                                      # two pairs of steel handrails up the middle
            pts = [(x, -2.0+.3, 0+.12), (x, y1-.2, fl)]
            for h in (.62, .92):
                p.tube([(x, pts[0][1]-.45, pts[0][2]+h-.08), (*pts[0][:2], pts[0][2]+h), (*pts[1][:2], fl+h), (x, y1+.3, fl+h)], .024, 'metal', 'd3d7d9', 6)
        for x in (14.05, 17.15):
            for k in range(5):
                y, z = -1.7+(y1+1.5)*k/4, .12+(fl-.12)*k/4
                p.box(x-.17, x+.17, y-.015, y+.015, z+.6, z+.63, 'metal', 'c9cdcf', skip='tb')
                p.tube([(x, y, z-.12), (x, y, z+.92)], .026, 'metal', 'c9cdcf', 6)
            p.block([(x-.2, -2.1), (x+.2, -2.1), (x+.2, y1+.3), (x-.2, y1+.3)], 0, fl+1)
        for y, z in ((-.9, .45), (.6, 1.05), (2.2, 1.8), (5.2, fl), (6.8, fl)):
            pot(p, x1-.42, y+.1, z-.01, 1.15)
        for k, (x, r) in enumerate(((12.3, 3), (13.1, 6), (15.6, 4), (16.2, 9), (18.4, 5), (12.7, 11))):
            p.spot(f'techshop-steps-{k+1}', 'seat', x, -2.0+r*run+.16, (r+1)*fl/n)


def column(p, x0, x1, y0, y1, z0, z1, side='s'):
    """Square balcony column: brick foot, cream above."""
    z = z0+1.18
    p.box(x0-.03, x1+.03, y0-.03, y1+.03, z0, z, 'brick', BRICKT, skip='b')
    p.box(x0, x1, y0, y1, z, z1, 'plaster', CREAMC, skip='tb')


def storeys(p):
    """The two balcony storeys behind black railings, under the canopies."""
    n = 9
    for z0, z1, y0 in ((FL2, CAN1-.1, 0.), (FL3, CAN2-.45, .12)):
        if p.lod == 2:
            p.face([(0, .3, z0), (W, .3, z0), (W, .3, z1), (0, .3, z1)], 'windows', '6b6460', a=120, uv=[(0, 0), (9, 0), (9, 1), (0, 1)])
            continue
        p.flat(rect2(0, y0, W, 2.6), z0+.02, 'floor_tile', 'a89d92')
        p.quad((0, 2.6, z1), (W, 2.6, z1), (W, y0, z1), (0, y0, z1), 'plaster', 'b7aba0')
        curtain(p, [(0, 2.3), (W, 2.3)], z0, z1, [z0+.95, z0+2.35], 1.148, SMOKED, frame=BLACK, seed=int(z0))
        if z0 == FL2:
            for x, f in ((0, 1), (W, 0)):                                       # the brick screens close the ends of the lower balcony
                q = [(x, .0, z0), (x, 2.4, z0), (x, 2.4, z1+.1), (x, .0, z1+.1)]
                p.face(q if f else q[::-1], 'plaster', '4a332d')
        for k in range(n+1):
            x = k*W/n
            a, b = max(0, x-.23), min(W, x+.23)
            if p.lod:
                p.box(a, b, y0, y0+.45, z0, z0+1.15, 'brick', BRICKT, skip='tbn')
                p.box(a, b, y0, y0+.45, z0+1.15, z1, 'plaster', CREAMC, skip='tbn')
            else:
                column(p, a, b, y0, y0+.45, z0, z1)
            if k < n:
                bars(p, b if k else .46, (k+1)*W/n-.23 if k < n-1 else W-.46, y0+.2, z0)
    # brick kerb under the upper balcony, then its two sides
    if p.lod == 2:
        for a, b in (((0, REAR), (0, 0)), ((W, 0), (W, REAR))):
            with p.along(a, b) as L:
                p.quad((0, -.0, CAN1-.2), (L, 0, CAN1-.2), (L, 0, CAN2-.3), (0, 0, CAN2-.3), 'plaster', PINKD)
        return
    vface(p, rect2(0, CAN1-.1, W, FL3+.05), .10, 'brick', BRICKT)
    for a, b, flip in (((0, REAR), (0, 0), 0), ((W, 0), (W, REAR), 1)):
        with p.along(a, b) as L:
            u = (lambda q: q) if flip else (lambda q: L-q)
            rng = lambda q, r: (min(u(q), u(r)), max(u(q), u(r)))
            lo, hi, d = CAN1-.1, CAN2-.45, 2.0
            p.quad((0, 0, lo), (L, 0, lo), (L, 0, FL3+.05), (0, 0, FL3+.05), 'plaster', PINK)
            for k in range(3):                                                  # three open bays behind pink columns
                q, r = rng(.45+k*2.95, .45+(k+1)*2.95)
                c, e = rng(.45+(k+1)*2.95-.42, .45+(k+1)*2.95)
                p.box(c, e, 0, .42, FL3, hi, 'plaster', PINK, skip='tb')
                bars(p, *rng(.45+k*2.95, .45+(k+1)*2.95-.42), .2, FL3)
                if k:
                    c, e = rng(.45+k*2.95-.3, .45+k*2.95-.05)
                    p.box(c, e, .42, d, FL3, hi, 'plaster', 'd9cfc2', skip='tb')
            q, r = rng(.45, 9.3)
            p.quad((q, d, FL3), (r, d, FL3), (r, d, hi), (q, d, hi), 'plaster', 'cfc5b8')
            p.flat(rect2(q, 0, r, d), FL3+.02, 'floor_tile', 'a89d92')
            p.quad((q, d, hi), (r, d, hi), (r, 0, hi), (q, 0, hi), 'plaster', 'b7aba0')
            for c in (u(9.3),):
                f = [(c, 0, FL3), (c, d, FL3), (c, d, hi), (c, 0, hi)]
                p.face(f, 'plaster', 'd9cfc2')
                p.face(f[::-1], 'plaster', 'd9cfc2')
            c, e = rng(.6, 3.2)
            curtain(p, [(c, d-.05), (e, d-.05)], FL3, hi, [FL3+2.3], 1.1, SMOKED, frame=BLACK, seed=3)
            c, e = rng(9.3, 12.6)
            p.quad((c, 0, FL3), (e, 0, FL3), (e, 0, hi), (c, 0, hi), 'plaster', PINK)
            c, e = rng(12.6, REAR-.1)
            g = rng(12.9, REAR-1.0)
            vface(p, rect2(c, FL3, e, hi).difference(rect2(g[0], FL3+.15, g[1], hi)), 0, 'plaster', PINKD)
            curtain(p, [(g[0], .12), (g[1], .12)], FL3+.15, hi, [FL3+2.45], .62, SMOKED, frame='5e2f2b', seed=9)
            if p.lod == 0:
                p.tube([(u(6.05), -.06, FL3-.25), (u(6.05), -.06, hi)], .055, 'metal', '8b4a45', 8)


def rear(p):
    """Three arches, a tall glazed centre with the ground entrance, three arches."""
    with p.at(W, D, 0, 180):
        x0, x1, top = DOORX[0], DOORX[1], 11.05
        holes = [rect2(x-BAY/2+.125, -1, x+BAY/2-.125, 11.0) for x in ARCHX] if p.lod < 2 else []
        vface(p, rect2(0, -.4, W, CAN1-.1).difference(sh.union_all([rect2(x0, -1, x1, top), *holes])), 0, 'brick', BRICKT)
        for k, x in enumerate(ARCHX):
            arch(p, x, 10.35, 11.0, seed=10+k, bars=1.48)
        if p.lod == 2:
            p.face([(x0, .3, 0), (x1, .3, 0), (x1, .3, top), (x0, .3, top)], 'glass', '2b3335', a=60)
            return
        for a, s in ((x0, 1), (x1, -1)):
            f = [(a, 0, 0), (a, 1.3, 0), (a, 1.3, top), (a, 0, top)]
            p.face(f if s > 0 else f[::-1], 'brick', FINT)
        p.quad((x0, 1.3, top), (x1, 1.3, top), (x1, 0, top), (x0, 0, top), 'plaster', '6b5550')
        with p.at(0, 1.3):
            curtain(p, [(x0, 0), (x1, 0)], .15, top, [2.7, 4.2, 5.7, 7.4, 9.2], 1.14, SMOKED, frame=BLACK, seed=8)
            glassdoor(p, 15.5, 0, .15, 2.2, 2.4, '55656a')
        p.box(x0, x1, -.5, 1.3, -.2, .15, 'granite', MAROON, skip='nb')
        p.walk([(x0, -.8), (x1, -.8), (x1, -.5), (x0, -.5)], [0, 0, .15, .15])
        p.walk([(x0, -.5), (x1, -.5), (x1, 1.3), (x0, 1.3)], .15)
        for a, b in ((1.6, x0-.05), (x1+.05, W-1.6)):
            p.box(a, b, -.28, 0, -.3, .2, 'granite', 'b9bdbf', skip='nb')
        for k, x in enumerate(ARCHX):
            p.box(x-1.04, x+1.04, 0, .5, -.3, .2, 'granite', 'a9adaf', skip='nbew')
            hedge(p, x-1.0, x+1.0, -.05, .5, .2, .5, seed=20+k)
        p.light(15.5, -.4, 10.6, 'wall', 'ffdca8', .9)
        for x in (4.9, 26.1):
            p.light(x, -.5, 10.9, 'wall', 'ffdca8', .6)


def block(p):
    """Lower canopy right round, and the windowless fluted block over the rear half."""
    seg = (10, 4, 1)[p.lod]
    if p.lod == 2:
        inner, outer = [(0, 0), (W, 0), (W, D), (0, D), (0, 0)], [(-2, -2), (W+2, -2), (W+2, D+2), (-2, D+2), (-2, -2)]
        canopy(p, inner, outer, CAN1, CAN1-.8)
        p.prism(rect2(0, REAR, W, D), CAN1-.5, 19.3, 'plaster', PINK, top=('concrete', 'd8d3c8'))
        return
    base, crown = rear_ring(.34, seg), rear_ring(.62, seg)
    lip = rear_ring(.34, seg, 2., .28)
    lip = [(W+2, REAR)]+lip[1:-1]+[(-2, REAR)]
    k = len(base)
    canopy(p, [(0, 0), (W, 0), *base, (0, 0)], [(-2, -2), (W+2, -2), *lip, (-2, -2)], CAN1, CAN1-.8)
    z0, z1, z2 = CAN1-.25, 18.55, 19.35
    for a, b, c, d in zip(base, base[1:], crown[1:], crown):
        if dist(a, b) < 1e-4:
            continue
        p.face([(*a, z0), (*b, z0), (*c, z1), (*d, z1)], 'plaster', PINK)
    # straight band on top: the hollows end in shadow under it
    ring = [(W, REAR), (W, D), (0, D), (0, REAR)]
    out = [(W+.07, REAR), (W+.07, D+.07), (-.07, D+.07), (-.07, REAR)]
    for a, b in zip(out, out[1:]):
        p.face([(*a, z1), (*b, z1), (*b, z2), (*a, z2)], 'plaster', PINK)
    hollow = Polygon([*out]).difference(Polygon([(x, y) for x, y in crown]).buffer(0))
    p.flat(hollow, z1, 'plaster', '6f4441', up=False)
    # wall towards the front terrace with ribs
    with p.at(0, REAR):
        p.quad((0, .25, CAN2-.3), (W, .25, CAN2-.3), (W, .25, z1), (0, .25, z1), 'plaster', PINKD)
        p.box(0, W, 0, .25, z1, z2, 'plaster', PINK, skip='')
        for j in range(9):
            x = min(W-.3, j*W/8)
            p.box(x, x+.3, 0, .25, CAN2-.3, z1, 'plaster', PINK, skip='ntb')


def slab(p, x0, x1, y0, y1, z0, z1, over=.35):
    """Low pink roof housing with a projecting lid."""
    p.box(x0, x1, y0, y1, z0, z1, 'plaster', PINKD, skip='tb')
    p.box(x0-over, x1+over, y0-over, y1+over, z1, z1+.16, 'plaster', PINK, top=('plaster', 'c9b4ab'))


def chiller(p, x, y, z):
    """Tall white rooftop air-conditioning unit with a fan on top."""
    p.box(x-.48, x+.48, y-.4, y+.4, z+.12, z+1.75, 'paint', 'e9e9e4', skip='b')
    if p.lod:
        return
    for y1, s in ((y-.405, 1), (y+.405, -1)):
        f = [(x-.4*s, y1, z+.3), (x+.4*s, y1, z+.3), (x+.4*s, y1, z+1.35), (x-.4*s, y1, z+1.35)]
        p.face(f, 'metal', '6f7678')
    p.cyl(x, y, z+1.75, z+1.95, .33, 'metal', 'c9cccc', 12)
    p.face([(x+.27*cos(2*pi*k/10), y+.27*sin(2*pi*k/10), z+1.956) for k in range(10)], 'metal', '3c4143')


def roofs(p):
    z = CAN2
    R1 = [(0, REAR), (0, 0), (W, 0), (W, REAR)]
    inner = [(.55, REAR), (.55, .55), (W-.55, .55), (W-.55, REAR)]
    outer = [(-2.1, REAR+.0), (-2.1, -2.1), (W+2.1, -2.1), (W+2.1, REAR)]
    canopy(p, inner, outer, z+.12, z-.78, t=.2, ends=True)
    terrace = rect2(.55, .55, W-.55, REAR)
    p.flat(terrace, z+.02, 'concrete', 'e6e0d4')
    if p.lod < 2:
        for a, b in zip(inner, inner[1:]):                                       # small curb where the slope meets the terrace
            with p.along(a, b) as L:
                p.box(-.1, L+.1, -.02, .16, z, z+.3, 'plaster', PINKD, skip='b')
    # rear roof
    if p.lod < 2:
        zt = 19.05
        p.flat(rect2(.2, REAR+.2, W-.2, D-.2), zt, 'concrete', 'e2ddd2')
        for a, b, c, d in ((0, .25, REAR, D), (W-.25, W, REAR, D), (.25, W-.25, D-.25, D)):
            p.box(a-.05, b+.05, c, d+.05, zt, 19.35, 'plaster', PINK, skip='b')
    # stair tower with an overhanging cap, slot louvre and cat ladder
    x0, x1, y0, y1 = 23.6, 30.7, REAR+.05, REAR+5.4
    p.box(x0, x1, y0, y1, 16., 23.2, 'plaster', PINK, skip='tb')
    p.box(x0-.4, x1+.4, y0-.4, y1+.4, 23.2, 23.55, 'plaster', PINK, top=('concrete', 'e2ddd2'))
    if p.lod == 2:
        return
    p.box(x0+1.1, x1-.7, y0-.06, y0, 19.7, 20.35, 'paint', '1d1f20', skip='n')
    # skylight: shallow glass vault on white posts with black louvred sides
    a, b, c, d, h = 12., 19.4, 9., 18.6, 1.0
    p.box(a+.2, b-.2, c+.2, d-.2, z, z+h, 'paint', '1f2426', skip='tb')
    m = 8 if p.lod == 0 else 3
    prof = [(a-.15+(b-a+.3)*k/m, z+h+.05+.75*sin(pi*k/m)) for k in range(m+1)]
    for (u, s), (v, t) in zip(prof, prof[1:]):
        p.face([(u, c-.1, s), (v, c-.1, t), (v, d+.1, t), (u, d+.1, s)], 'glass', '7f9a9c', a=200)
    for y, f in ((c-.1, 0), (d+.1, 1)):
        q = [(x, y, w) for x, w in prof]+[(b+.15, y, z+h), (a-.15, y, z+h)]
        p.face(q[::-1] if not f else q, 'metal', '9aa0a2')
    if p.lod == 0:
        for x in (a, b-.2, a+(b-a)/2-.1):
            for y in (c, d-.2):
                p.box(x, x+.2, y, y+.2, z, z+h+.05, 'paint', 'f0eee8', skip='tb')
        for k in range(8):
            for y, s in ((c+.19, -1), (d-.19, 1)):
                p.box(a+.25, b-.25, min(y, y+.05*s), max(y, y+.05*s), z+.12+k*.11, z+.16+k*.11, 'metal', '4a5053', skip='ew')
        for k in range(1, 10):
            y = c+(d-c)*k/10
            p.tube([(x, y, w+.02) for x, w in prof], .02, 'metal', 'dfe3e4', 4)
        # low pink housings, vents and pipes on the terrace
        slab(p, 1.6, 4.4, 9.4, 11.2, z, z+.95)
        slab(p, 1.4, 5.6, 16.6, 18.8, z, z+1.1)
        slab(p, 6.3, 9.3, 17.4, 19.2, z, z+.85)
        for x in (8.6, 14.2, 20.8):
            p.tube([(x, REAR-.08, z), (x, REAR-.08, z+2.0), (x, REAR+.2, z+2.1)], .04, 'metal', '9aa0a4', 6)
        p.tube([(16., REAR-.2, z+1.9), (18.6, REAR-.2, z+1.9), (18.6, REAR-.2, z+.9)], .05, 'metal', 'a83a34', 6)
        for x, y in ((29.9, REAR+.02), (29.9, REAR+.02)):
            p.tube([(x, y-.06, 19.6), (x, y-.06, 22.6)], .035, 'metal', 'e6e6e2', 6)
        lad = [(x0-.08, y0+.7), (x0-.08, y0+1.15)]
        for x, y in lad:
            p.tube([(x, y, 19.05), (x, y, 24.6)], .02, 'metal', '25282a', 4)
        for k in range(18):
            p.tube([(*lad[0], 19.3+k*.29), (*lad[1], 19.3+k*.29)], .012, 'metal', '25282a', 4)
    for j, (n, y) in enumerate(((7, REAR+4.2), (7, REAR+6.2))):
        for k in range(n):
            chiller(p, 9.+k*1.5, y, 19.05)
    if p.lod == 0:
        chiller(p, 20.4, REAR+8.6, 19.05)
        p.box(8.2, 18.8, REAR+3.7, REAR+6.7, 19.05, 19.12, 'concrete', 'b9b4a8', skip='b')


def gz2(p, x, y):
    e, n = campus_xy(x, y)
    return gz(p, e, n)


def lamp(p, x, y, z=0., h=3.5):
    """Black garden lamp: slim post, open cone cage and a flat ring cap."""
    k = '22262a'
    p.cyl(x, y, z-.1, z+.75, .065, 'metal', k, 10)
    p.cyl(x, y, z+.75, z+h-.62, .038, 'metal', k, 8)
    p.cyl(x, y, z, z+.06, .13, 'metal', k, 10)
    for j in range(4):
        a = pi/4+pi/2*j
        p.tube([(x+.04*cos(a), y+.04*sin(a), z+h-.64), (x+.25*cos(a), y+.25*sin(a), z+h-.05)], .012, 'metal', k, 4)
    p.lathe([(.05, z+h-.6), (.17, z+h-.16)], 'glow', 'ffdfa8', 10, x, y)
    p.lathe([(.18, z+h-.05), (.27, z+h-.05), (.27, z+h), (0, z+h+.02)], 'metal', k, 12, x, y)
    p.light(x, y, z+h-.3, 'street', 'ffd9a0', .9)
    p.block([(x-.09, y-.09), (x+.09, y-.09), (x+.09, y+.09), (x-.09, y+.09)], z, z+h)


def court(p):
    """Lamps and the two pink bands in the paving. The paving itself belongs to the terrain."""
    for x, y in ((.4, -1.5), (10.6, -2.6), (20.6, -2.6), (30.6, -1.9)):
        lamp(p, x, y)
    for x, y in ((1.5, D+5.5), (9.5, D+6.6), (22.5, D+6.6), (30., D+4.6)):
        lamp(p, x, y)
    for a, b in ((12.6, 14.4), (17.2, 19.)):
        p.flat(rect2(a, -7.3, b, -2.0), lambda x, y: gz2(p, x, y)+.02, 'paver_red', 'f4c9c2')


# ---- student project workshops ---------------------------------------------------------------------
STONE, WHITEW, BANDC, TILE = '9a9690', 'f1efe8', 'cdc7b4', '93a19c'
TIMBER, TERRA = 'f6d2a8', '9c5040'
# annex: (sign number, veranda side, which short ends carry shutters: n s, open bay)
SHOPS = {'554': (1, 'w', 'n', ''), '498': (2, 'e', 'n', 'n'), '606': (3, 'w', 's', ''), '595': (4, 'e', 's', ''), '495': (5, 'w', 's', 's'), '490': (6, 'e', 's', ''),
         '635': (7, 'w', 'n', ''), '508': (8, 'e', 'n', ''), '505': (11, 'w', 's', ''), '492': (12, 'e', 's', 's'),
         '621': (13, 'w', 'n', ''), '500': (14, 'e', 'n', ''), '510': (15, 'w', 's', 'n'), '646': (16, 'e', 'n', ''), '644': (17, 'w', 's', ''), '515': (18, 'e', 's', '')}


def annex(k):
    """Centre, width, length and heading of the long axis (degrees, pointing north) of a workshop plot."""
    poly = place.get('Annex 408597'+k)['poly'] if isinstance(k, str) else sh.union_all([place.get('Annex 408597'+q)['poly'] for q in k])
    q = list(poly.minimum_rotated_rectangle.exterior.coords)
    from math import atan2, degrees
    s = sorted(((dist(a, b), degrees(atan2(b[1]-a[1], b[0]-a[0])) % 180) for a, b in zip(q[:2], q[1:3])), reverse=True)
    if isinstance(k, tuple):
        s.sort(key=lambda t: abs(t[1]-100))
    c = poly.minimum_rotated_rectangle.centroid
    return (c.x, c.y), s[1][0], s[0][0], s[0][1]


def banded(p, L, holes, top=4.6, z0=-.7, y=0.):
    """White wall over a red stone foot, with a khaki band under the eaves, cut by the given holes (x0, x1, z0, z1)."""
    cut = sh.union_all([rect2(a, c, b, d) for a, b, c, d in holes]) if holes else Polygon()
    for lo, hi, mat, tint, out in ((z0, 1.1, 'laterite', STONE, .05), (1.1, 3.62, 'plaster', WHITEW, 0), (3.62, top, 'plaster', BANDC, .03)):
        if hi <= lo:
            continue
        vface(p, rect2(-out, lo, L+out, min(hi, top)).difference(cut), y-out, mat, tint)
    if p.lod == 0:
        p.quad((-.05, y-.05, 1.1), (L+.05, y-.05, 1.1), (L+.05, y+.01, 1.1), (-.05, y+.01, 1.1), 'laterite', STONE)
        if top > 3.7:
            p.quad((-.03, y+.01, 3.62), (L+.03, y+.01, 3.62), (L+.03, y-.03, 3.62), (-.03, y-.03, 3.62), 'plaster', BANDC)
        for a, b, c, d in holes:
            for u, v in (((a, c), (a, d)), ((a, d), (b, d)), ((b, d), (b, c)), ((b, c), (a, c))):
                p.quad((u[0], y-.05, u[1]), (u[0], y+.18, u[1]), (v[0], y+.18, v[1]), (v[0], y-.05, v[1]), 'plaster', 'dcd8cc')


def woodwin(p, x0, x1, z0, z1, seed=0, y=.14, panes=3):
    """Timber window with upright bars, lit at night."""
    p.face([(x0, y if p.lod == 0 else -.06, z0), (x1, y if p.lod == 0 else -.06, z0), (x1, y if p.lod == 0 else -.06, z1), (x0, y if p.lod == 0 else -.06, z1)], 'glass', '5d6a68', a=(seed*53+20) % 250)
    if p.lod:
        return
    for k in range(panes+1):
        x = x0+(x1-x0-.07)*k/panes
        p.box(x, x+.07, y-.07, y, z0, z1, 'wood', TIMBER, skip='ntb')
    for z in (z0, z1-.07, z0+(z1-z0)*.68):
        p.box(x0, x1, y-.06, y, z, z+.07, 'wood', TIMBER, skip='new')
    n = int((x1-x0)/.14)
    for k in range(1, n):
        x = x0+(x1-x0)*k/n
        p.box(x-.007, x+.007, y-.1, y-.086, z0, z1, 'metal', '3b3532', skip='ntb')


def openbay(p, x0, x1, z0, z1, deep=3.2, seed=1):
    """Raised shutter with a shallow closed bay: benches, shelves, stools and a bare vehicle frame."""
    if p.lod:
        p.quad((x0, -.02, z0), (x1, -.02, z0), (x1, -.02, z1), (x0, -.02, z1), 'paint', '35322f')
        return
    A, B_ = x0-.5, x1+.5
    p.box(x0-.12, x1+.12, -.32, 0, z1-.02, z1+.4, 'metal', '7f8f97', skip='n')
    p.quad((A, .18, z0), (B_, .18, z0), (B_, deep, z0), (A, deep, z0), 'concrete', 'a39d92')
    p.quad((A, deep, z0), (B_, deep, z0), (B_, deep, z1+.3), (A, deep, z1+.3), 'plaster', 'd9d6ca')
    p.quad((A, .18, z0), (A, deep, z0), (A, deep, z1+.3), (A, .18, z1+.3), 'plaster', 'cfccc0')
    p.quad((B_, deep, z0), (B_, .18, z0), (B_, .18, z1+.3), (B_, deep, z1+.3), 'plaster', 'cfccc0')
    p.quad((A, deep, z1+.3), (B_, deep, z1+.3), (B_, .18, z1+.3), (A, .18, z1+.3), 'plaster', 'b9b6ab')
    for a, b in ((A, x0), (x1, B_)):
        p.quad((b, .18, z0), (a, .18, z0), (a, .18, z1+.3), (b, .18, z1+.3), 'plaster', 'cfccc0')
    p.quad((x1, .18, z1), (x0, .18, z1), (x0, .18, z1+.3), (x1, .18, z1+.3), 'plaster', 'cfccc0')
    rnd = random.Random(seed)
    m = (x0+x1)/2
    p.box(A+.1, B_-.1, deep-.62, deep-.05, z0+.82, z0+.88, 'wood', 'b08a5c')                 # bench along the back
    for x in (A+.15, m-.03, B_-.21):
        p.box(x, x+.06, deep-.58, deep-.1, z0, z0+.82, 'metal', '4d565c', skip='tb')
    p.box(A+.2, B_-.2, deep-.06, deep-.03, z0+1.25, z0+2.1, 'wood', '8d6a45', skip='n')      # tool board
    for k in range(16):
        x, z = rnd.uniform(A+.3, B_-.35), rnd.uniform(z0+1.32, z0+1.75)
        p.box(x, x+rnd.uniform(.03, .07), deep-.08, deep-.06, z, z+rnd.uniform(.12, .3), 'metal', rnd.choice(('c23b2c', '3c4348', 'c9a227', '2f5f8f', 'b8bcbe')), skip='n')
    for k in range(5):
        x = A+.3+k*(B_-A-.7)/4
        p.box(x, x+rnd.uniform(.2, .34), deep-.5, deep-.2, z0+.88, z0+.88+rnd.uniform(.12, .3), 'paint', rnd.choice(('2f5f8f', 'b93a2e', '6d7478', 'd0a52c')), skip='b')
    # student-built car: tube frame on four slick tyres
    with p.at(m, 1.35, z0, 90):
        r = 'c0392b' if seed % 2 else '2c5d8a'
        for s in (-1, 1):
            p.tube([(-1.0, s*.32, .28), (.75, s*.24, .28), (1.0, s*.14, .36)], .022, 'metal', r, 6)
            p.tube([(-1.0, s*.3, .28), (-.72, s*.2, 1.02), (-.1, s*.27, .55), (.75, s*.2, .5), (1.0, s*.14, .36)], .022, 'metal', r, 6)
            for x in (-.85, .72):
                with p.at(x, s*.62, .24, 0):
                    n = 14
                    ring = [(.24*cos(2*pi*j/n), .24*sin(2*pi*j/n)) for j in range(n)]
                    p.face([(a, -.09*1, b) for a, b in ring], 'fabric', '1b1c1d')
                    p.face([(a, .09, b) for a, b in ring][::-1], 'fabric', '1b1c1d')
                    for (a, b), (c, d) in zip(ring, ring[1:]+ring[:1]):
                        p.quad((a, .09, b), (a, -.09, b), (c, -.09, d), (c, .09, d), 'fabric', '232425')
                    p.face([(a*.55, -.095, b*.55) for a, b in ring], 'metal', 'b5babd')
                p.tube([(x, s*.3, .3), (x, s*.55, .24)], .018, 'metal', '8d9396', 5)
        p.tube([(-.72, -.2, 1.02), (-.72, .2, 1.02)], .022, 'metal', r, 6)
        p.box(-.72, -.3, -.2, .2, .3, .36, 'fabric', '26282a')
        p.box(-.78, -.7, -.2, .2, .34, .85, 'fabric', '26282a')
        p.box(-1.05, -.82, -.24, .24, .3, .62, 'metal', '8d9396')
        p.block([(-1.15, -.75), (1.1, -.75), (1.1, .75), (-1.15, .75)], 0, 1.05)
    p.box(m-.6, m+.6, 1.6, 1.68, z1+.22, z1+.27, 'glow', 'f2f6ff', skip='t')
    p.light(m, 1.4, z1+.1, 'tube', 'eef4ff', 1.)
    p.block([(A, deep-.65), (B_, deep-.65), (B_, deep+.2), (A, deep+.2)], z0-.2, z1)


def shop(p, num, w, L, ends, opened, seed=0):
    """One project workshop: hall under a hipped tile roof with a lantern strip, veranda with terracotta columns.

    Frame: veranda along x = 0, hall from x = v to w, y along the building. ends / opened: subset of '0L' (y = 0, y = L).
    """
    v, F, top = min(2.3, .32*w), .3, 4.6
    hall = rect2(v, 0, w, L)
    # short ends with roller shutters and ramps
    for e in '0L':
        a, b = ((v, 0), (w, 0)) if e == '0' else ((w, L), (v, L))
        with p.along(a, b) as K:
            holes, m = [], K*.5
            if e in ends:
                sw = min(2.7, K-1.6)
                holes = [(m-sw/2, m+sw/2, F, F+2.85)]
            elif K > 5:
                holes = [(m-1.9, m-.4, F+.9, F+2.3), (m+.6, m+1.6, F, F+2.2)]
            banded(p, K, holes if p.lod < 2 else [])
            if p.lod == 2:
                if e in ends:
                    p.quad((m-1.3, -.06, F), (m+1.3, -.06, F), (m+1.3, -.06, 3.1), (m-1.3, -.06, 3.1), 'metal', '7f8f97')
                continue
            if e in ends:
                x0, x1 = holes[0][:2]
                if e in opened:
                    openbay(p, x0, x1, F, F+2.85, seed=num)
                else:
                    roller(p, x0, x1, F, F+2.85, ('8b979c', '7f8a90', '99a19f')[num % 3])
                r, g = 1.7, -.06
                p.box(x0-.25, x1+.25, -.35, .02, -.7, F, 'concrete', 'a9a498', skip='nb')
                p.quad((x0-.25, -.35-r, g), (x1+.25, -.35-r, g), (x1+.25, -.35, F), (x0-.25, -.35, F), 'concrete', 'aaa598')
                for x, f in ((x0-.25, 0), (x1+.25, 1)):
                    q = [(x, -.35-r, g), (x, -.35, F), (x, -.35, -.7), (x, -.35-r, -.7)]
                    p.face(q if not f else q[::-1], 'concrete', '9c978b')
                p.walk([(x0-.25, -.35-r), (x1+.25, -.35-r), (x1+.25, -.35), (x0-.25, -.35)], [g, g, F, F])
                p.walk([(x0-.25, -.35), (x1+.25, -.35), (x1+.25, .2), (x0-.25, .2)], F)
                if e in opened:
                    p.walk([(x0-.5, .1), (x1+.5, .1), (x1+.5, 3.2), (x0-.5, 3.2)], F)
                p.box(x1+.35, x1+1.05, -.06, 0, F+1.95, F+2.35, 'paint', '5c3524', skip='n') if K-x1 > 1.2 else None
                p.sign(f'WORKSHOP {num}', m, -.36, F+3.05, 2.3, .3, 'letters', fg='f4efe2')
                p.light(m, -.5, F+3.3, 'wall', 'fff0d8', .7)
            elif holes:
                woodwin(p, *holes[0], seed=num)
                leaf(p, *holes[1], TIMBER)
    # long wall behind the veranda, x = v, facing -x
    with p.along((v, L), (v, 0)) as K:
        n = max(3, round(K/3.4))
        holes = []
        for k in range(n):
            x = K*(k+.5)/n
            holes.append((x-.5, x+.5, F, F+2.15) if k % 3 == 1 else (x-.8, x+.8, F+.85, F+2.2))
        if p.lod < 2:
            banded(p, K, holes, top=3.62)
            for k, h in enumerate(holes):
                if k % 3 == 1:
                    leaf(p, *h, TIMBER)
                else:
                    woodwin(p, *h, seed=num*3+k)
            # lantern strip above the veranda roof
            p.quad((0, -.02, 3.62), (K, -.02, 3.62), (K, -.02, top), (0, -.02, top), 'wood', '6e4434')
            m = max(4, round(K/1.75))
            for k in range(m):
                x = K*(k+.5)/m
                p.face([(x-.42, -.05, 3.92), (x+.42, -.05, 3.92), (x+.42, -.05, 4.34), (x-.42, -.05, 4.34)], 'glass', 'c9d2cf', a=(40+num*17) % 200)
                if p.lod == 0:
                    for a, b, c, d in ((x-.48, x+.48, 3.86, 3.92), (x-.48, x+.48, 4.34, 4.4), (x-.48, x-.42, 3.92, 4.34), (x+.42, x+.48, 3.92, 4.34)):
                        p.box(a, b, -.08, -.02, c, d, 'wood', '4a2c21', skip='n')
        else:
            banded(p, K, [])
    # back wall
    with p.along((w, 0), (w, L)) as K:
        n = max(2, round(K/4.6))
        holes = [(K*(k+.5)/n-.7, K*(k+.5)/n+.7, 1.7, 2.6) for k in range(n)]
        banded(p, K, holes if p.lod < 2 else [])
        for k, h in enumerate(holes if p.lod < 2 else []):
            woodwin(p, *h, seed=num*5+k, panes=2)
        if p.lod == 0:
            ac(p, K*.28, 2.9)
            p.tube([(K-.4, -.08, -.1), (K-.4, -.08, 4.4)], .045, 'paint', 'e6e2d8', 6)
    # roofs
    p.roof_pitched(hall, top, 23, .95 if p.lod < 2 else .8, 'clay_tile', TILE)
    ww, k = w-v, sin(radians(23))/cos(radians(23))
    if p.lod == 0:
        r, h = ww/2, top+k*ww/2+.03
        for a, b in (((v-.95, -.95, top-k*.95), (v+r, r, h)), ((w+.95, -.95, top-k*.95), (v+r, r, h)), ((v-.95, L+.95, top-k*.95), (v+r, L-r, h)), ((w+.95, L+.95, top-k*.95), (v+r, L-r, h)), ((v+r, r, h), (v+r, L-r, h))):
            p.tube([a, b], .085, 'clay_tile', '8b9490', 6)
    lo, hi, x0 = 2.62, 3.6, -.6
    for z, d in ((0, 1), (-.09, -1)):
        q = [(x0, L-.35, lo+z), (x0, .35, lo+z), (v, .35, hi+z), (v, L-.35, hi+z)]
        if d > 0 or p.lod < 2:
            p.face(q if d > 0 else q[::-1], 'clay_tile' if d > 0 else 'plaster', TILE if d > 0 else 'f0ede4')
    if p.lod < 2:
        p.box(x0-.03, x0+.02, .33, L-.33, lo-.16, lo+.03, 'wood', '6d4a38')
        for y in (.35, L-.4):
            p.face([(x0, y, lo-.1), (v, y, hi-.1), (v, y, hi+.02), (x0, y, lo+.02)], 'wood', '6d4a38')
            p.face([(x0, y+.05, lo+.02), (v, y+.05, hi+.02), (v, y+.05, hi-.1), (x0, y+.05, lo-.1)], 'wood', '6d4a38')
    # veranda floor with a low step, columns on square feet
    p.box(0, v, 0, L, -.7, F, 'granite', 'd9d4c8', skip='eb', top=('floor_tile', 'c9a797'))
    if p.lod < 2:
        p.box(-.38, 0, .6, L-.6, -.7, .12, 'granite', 'cfcabd', skip='eb')
        n = max(3, round(L/3.0))
        for k in range(n+1):
            y = .45+(L-.9)*k/n
            p.box(.06, .46, y-.2, y+.2, F, F+.5, 'granite', TERRA, skip='b')
            p.cyl(.26, y, F+.5, 2.7, .125, 'plaster', TERRA, 12, caps=False)
            if p.lod == 0:
                p.lathe([(.18, F+.5), (.18, F+.56), (.13, F+.62)], 'plaster', TERRA, 12, .26, y)
                p.box(.08, .44, y-.18, y+.18, 2.62, 2.76, 'plaster', TERRA)
                p.block([(.06, y-.2), (.46, y-.2), (.46, y+.2), (.06, y+.2)], F, 2.7)
        p.box(.12, .4, .35, L-.35, 2.72, 2.86, 'wood', '6d4a38')
    p.walk([(0, 0), (v, 0), (v, L), (0, L)], F)
    p.walk([(-.38, .6), (0, .6), (0, L-.6), (-.38, L-.6)], .12)
    if p.lod == 0:
        for k in range(2):
            y = L*(.28+.44*k)
            p.lathe([(.0, 2.5), (.09, 2.52), (.09, 2.66), (0, 2.72)], 'glow', 'ffd9a0', 8, v*.55, y)
            p.light(v*.55, y, 2.5, 'wall', 'ffd39a', .8)
        n = max(3, round(L/3.4))
        with p.at(0, 0):
            y = L*(1-(.5 if n < 4 else (3+.5)/n))
            p.box(v-.62, v-.22, y-.7, y+.7, F+.4, F+.46, 'wood', 'a9794c')
            for s in (-1, 1):
                p.box(v-.6, v-.24, y+s*.55-.04, y+s*.55+.04, F, F+.4, 'wood', '7a5432', skip='tb')
            p.block([(v-.62, y-.7), (v-.2, y-.7), (v-.2, y+.7), (v-.62, y+.7)], F, F+.46)
            for s in (-1, 1):
                p.spot(f'workshop-{num}-seat-{1 if s < 0 else 2}', 'seat', v-.42, y+s*.35, F+.46, 180)
        for y in (.9, L-.9):
            pot(p, .75, y+.0, F, 1.0)
    solid_top = top
    if opened:
        e = opened[0]
        m, h = (v+w)/2, min(2.7, ww-1.6)/2+.5
        cut = rect2(m-h, -.1, m+h, 3.2) if e == '0' else rect2(m-h, L-3.2, m+h, L+.1)
        p.block(hall.difference(cut), -1, solid_top)
    else:
        p.block(hall, -1, solid_top)


def _shops():
    for k, (num, side, ends, opened) in SHOPS.items():
        (e, n), w, L, deg = annex(k)

        def fn(p, lod, num=num, side=side, ends=ends, opened=opened, w=w, L=L, deg=deg):
            # y points north for a west veranda, south for an east veranda
            north, south = ('L', '0') if side == 'w' else ('0', 'L')
            t = lambda q: ''.join(north if c == 'n' else south for c in q)
            with p.at(0, 0, 0, deg-90 if side == 'w' else deg+90), p.at(-w/2, -L/2):
                shop(p, num, w, L, t(ends)+t(opened if opened not in ends else ''), t(opened))
        piece(f'project-{num}', (round(e, 2), round(n, 2), place.get('Annex 408597'+k)['base']), (85, 300, 1100))(fn)


_shops()


@piece('project-hall', (123., -218., .27), (110, 360, 1200))
def project_hall(p, lod):
    """The two middle units now stand under one broad tiled roof with a square skylight."""
    (e, n), w, L, deg = annex(('642', '513'))
    with p.at(e-p.origin[0], n-p.origin[1], 0, deg-90), p.at(-w/2, -L/2):
        F, top, hall = .3, 5.2, rect2(0, 0, w, L)
        for i, (a, b) in enumerate((((0, 0), (w, 0)), ((w, 0), (w, L)), ((w, L), (0, L)), ((0, L), (0, 0)))):
            with p.along(a, b) as K:
                m = 5 if i % 2 == 0 else 4
                holes = []
                for k in range(m):
                    x = K*(k+.5)/m
                    holes.append((x-1.45, x+1.45, F, F+3.0) if k in (1, 3) else (x-.9, x+.9, F+.9, F+2.3))
                banded(p, K, holes if lod < 2 else [], top=top)
                if lod == 2:
                    continue
                for k, h in enumerate(holes):
                    if k in (1, 3):
                        roller(p, *h, '8b979c')
                        x0, x1 = h[:2]
                        p.box(x0-.2, x1+.2, -.3, .02, -.7, F, 'concrete', 'a9a498', skip='nb')
                        p.quad((x0-.2, -1.9, -.1), (x1+.2, -1.9, -.1), (x1+.2, -.3, F), (x0-.2, -.3, F), 'concrete', 'aaa598')
                        for x, f in ((x0-.2, 0), (x1+.2, 1)):
                            q = [(x, -1.9, -.1), (x, -.3, F), (x, -.3, -.7), (x, -1.9, -.7)]
                            p.face(q if not f else q[::-1], 'concrete', '9c978b')
                        p.walk([(x0-.2, -1.9), (x1+.2, -1.9), (x1+.2, -.3), (x0-.2, -.3)], [-.1, -.1, F, F])
                        p.walk([(x0-.2, -.3), (x1+.2, -.3), (x1+.2, .1), (x0-.2, .1)], F)
                        if lod == 0:
                            p.light((x0+x1)/2, -.45, F+3.6, 'wall', 'fff0d8', .7)
                    else:
                        woodwin(p, *h, seed=i*7+k)
                nm = {0: 'WORKSHOP 9', 2: 'WORKSHOP 10'}.get(i)
                if nm:
                    p.sign(nm, K/2, -.06, F+3.35, 3.2, .42, 'letters', fg='5c3524')
        p.roof_pitched(hall, top, 17, 1.1 if lod < 2 else .9, 'clay_tile', TILE)
        k, r = sin(radians(17))/cos(radians(17)), min(w, L)/2
        if lod < 2:
            h = top+k*r
            c, d = w/2, L/2
            p.box(c-2.9, c+2.9, d-2.9, d+2.9, h-1.0, h+.25, 'plaster', 'e6e2d8', skip='tb')
            apex = (c, d, h+1.0)
            q = [(c-3.1, d-3.1), (c+3.1, d-3.1), (c+3.1, d+3.1), (c-3.1, d+3.1)]
            for a, b in zip(q, q[1:]+q[:1]):
                p.face([(*a, h+.22), (*b, h+.22), apex], 'glass', '9cc3cf', a=120)
        else:
            c, d, h = w/2, L/2, top+k*r+.1
            p.face([(c-3, d-3, h), (c+3, d-3, h), (c+3, d+3, h), (c-3, d+3, h)], 'glass', '9cc3cf', a=120)
        p.block(hall, -1, top)


@piece('project-lamps', (120., -220., 0.), (90, 240))
def project_lamps(p, lod):
    """Black lantern posts with warm light along the workshop lanes, and the things that gather beside the doors."""
    if lod:
        return
    for e, n in ((60.4, -218.), (62.6, -240.2), (88.6, -213.5), (92.2, -236.), (103.4, -205.5), (108., -231.), (137.4, -204.), (143.6, -229.), (152.8, -199.5), (156.8, -221.), (183.6, -196.), (188.2, -219.)):
        with p.at(e-120., n+220., gz(p, e, n)):
            k = '22262a'
            p.cyl(0, 0, -.2, .5, .08, 'metal', k, 8)
            p.cyl(0, 0, .5, 2.75, .04, 'metal', k, 8)
            p.lathe([(.07, 2.75), (.15, 3.1)], 'glow', 'ffd08a', 6)
            p.lathe([(.19, 3.1), (.06, 3.3), (0, 3.36)], 'metal', k, 6)
            p.light(0, 0, 2.95, 'street', 'ffcf8a', .7)
            p.block([(-.08, -.08), (.08, -.08), (.08, .08), (-.08, .08)], 0, 3.)
