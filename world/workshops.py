"""Old workshop belt south of AB3: saw-tooth halls, twin-gable halls and the sheds east of them.

Plans, roof shapes and roof colours come from the April 2025 satellite. No photo shows the outside walls, so those are
estimates in the style of the period: rendered or laterite bays between pilasters, steel windows, roller shutters.
Every hall is a closed volume: shutters down, dark glass.
"""
from math import cos, pi, radians, sin
import random
from shapely.geometry import Point, Polygon
from build import piece
from academic import ac, bench, campus, dist, edges, gable, gz, rect2, shift, solid, stains, tank
import place

# --- walls ------------------------------------------------------------------------------------------
STYLE = {  # wall material and tint, pilasters and beams, plinth
    'render': ('plaster_old', 'ebe2cb', 'e2d7bd', ('laterite', 'ffeed8')),
    'laterite': ('laterite', 'ffeed8', 'e6dcc6', ('plaster_old', 'a79c8c')),
    'brick': ('brick', 'd8b7a4', 'e6dcc6', ('plaster_old', '9c9184')),
    'clad': ('sheet_metal', 'd3d8d5', '9aa2a2', ('plaster_old', 'cfc6b4')),
}


def roller(p, x0, x1, z0, z1, tint='7f8f97', y=.16):
    """Closed roller shutter in an opening of the current wall frame, with its box and side guides."""
    if p.lod == 2:
        return
    if p.lod == 1:
        p.quad((x0, -.02, z0), (x1, -.02, z0), (x1, -.02, z1), (x0, -.02, z1), 'metal', tint)
        return
    n = max(6, round((z1-z0)/.15))
    h = (z1-z0)/n
    for k in range(n):
        z = z0+k*h
        p.quad((x0, y, z), (x1, y, z), (x1, y-.045, z+h*.55), (x0, y-.045, z+h*.55), 'metal', tint)
        p.quad((x0, y-.045, z+h*.55), (x1, y-.045, z+h*.55), (x1, y, z+h), (x0, y, z+h), 'metal', tint)
    p.box(x0-.12, x1+.12, -.32, 0, z1-.02, z1+.4, 'metal', tint, skip='n')
    for x in (x0, x1-.07):
        p.box(x, x+.07, -.03, y, z0, z1, 'metal', '5d666b', skip='tb')
    p.box(x0, x1, y-.07, y, z0, z0+.1, 'metal', '4e565a')
    for x in ((x0*2+x1)/3, (x0+x1*2)/3):
        p.box(x-.09, x+.09, y-.1, y-.04, z0+.16, z0+.22, 'metal', 'c4c8c8')


def leaf(p, x0, x1, z0, z1, tint):
    """Closed pair of panelled doors."""
    if p.lod:
        if p.lod == 1:
            p.quad((x0, -.02, z0), (x1, -.02, z0), (x1, -.02, z1), (x0, -.02, z1), 'wood', tint)
        return
    m, y = (x0+x1)/2, .14
    p.box(x0, x1, y, y+.03, z0, z1, 'wood', tint, skip='nsewb')
    p.quad((x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1), 'wood', tint)
    for a, b in ((x0, m), (m, x1)):
        for c, d in ((z0+.15, z0+.9), (z0+1.02, z1-.15)):
            p.box(a+.12, b-.12, y-.02, y, c, d, 'wood', tint, skip='n')
    p.box(m-.02, m+.02, y-.03, y, z0, z1, 'wood', tint, skip='n')
    p.tube([(m+.1, y-.05, z0+.95), (m+.1, y-.05, z0+1.2)], .015, 'metal', 'c9c4b4', 5)
    for u in (x0-.07, x1):
        p.box(u, u+.07, -.03, y, z0, z1+.07, 'wood', '6a4a35', skip='nb')


def side(p, a, b, z1, style='render', doors=(), bay=4.3, seed=1, win=(1.2, 2.75), slots=True, tint=None, chajja=True, floor=0., wide=2.3, vents=()):
    """One outside wall a->b up to the eaves z1. doors: (centre, width, height, 'roll'|'leaf', tint). vents: positions of wall fans."""
    mat, base, pil, (pm, pt) = STYLE[style]
    tint = tint or base
    with p.along(a, b) as L:
        zb = min(gz(p, *shift(a, b, L*k/4, .8)) for k in range(5))-1.
        n = max(1, round(L/bay))
        w = L/n
        if p.lod == 2:
            p.face([(0, 0, zb), (L, 0, zb), (L, 0, z1), (0, 0, z1)], 'windows', tint, uv=[(0, -.5), (n, -.5), (n, .95), (0, .95)])
            return
        ops, vents = [], [x for x in vents if x < L]
        for i in range(n):
            x, hw = (i+.5)*w, min(wide, w-1.1)/2
            if any(d[0]-d[1]/2-.25 < x+hw and x-hw < d[0]+d[1]/2+.25 for d in doors) or hw < .3:
                continue
            ops.append(dict(x0=x-hw, x1=x+hw, z0=floor+win[0], z1=floor+win[1], frame='6d7a78', glass='46555a', nx=max(2, round(hw*2/.5)), nz=3))
            if slots and z1 > floor+win[1]+1.05:
                ops.append(dict(x0=x-hw, x1=x+hw, z0=floor+win[1]+.5, z1=min(z1-.45, floor+win[1]+1.), frame='6d7a78', glass='3a474c', nx=max(2, round(hw*2/.5)), nz=1))
        if p.lod:
            p.face([(0, 0, zb), (L, 0, zb), (L, 0, z1), (0, 0, z1)], mat, tint)
            for o in ops:
                p.quad((o['x0'], -.03, o['z0']), (o['x1'], -.03, o['z0']), (o['x1'], -.03, o['z1']), (o['x0'], -.03, o['z1']), 'glass', o['glass'])
        else:
            p.wall((0, 0), (L, 0), zb, z1, mat, tint, ops+[dict(x0=d[0]-d[1]/2, x1=d[0]+d[1]/2, z0=floor, z1=floor+d[2], fill='void') for d in doors], depth=.17, reveal=pil)
        cut = sorted((d[0]-d[1]/2, d[0]+d[1]/2) for d in doors)
        x = 0.
        for u, v in cut+[(L, L)]:                                            # plinth between the doors
            if u > x+.05:
                p.box(x, u, -.09, 0, zb, floor+.62, pm, pt, skip='nb')
            if v > u and floor > zb+1:
                p.box(u, v, -.09, 0, zb, floor, pm, pt, skip='nb')
            x = v
        free = lambda u, v: not any(c < v and u < d for c, d in cut)
        for i in range(n+1):
            x = min(max(i*w, .19), L-.19)
            if free(x-.2, x+.2):
                p.box(x-.19, x+.19, -.14, 0, floor+.62, z1, 'plaster_old', pil, skip='nb')
        for d in doors:
            x0, x1, h = d[0]-d[1]/2, d[0]+d[1]/2, floor+d[2]
            (roller if d[3] == 'roll' else leaf)(p, x0, x1, floor, h, d[4])
            if p.lod == 0:
                p.face([(x0-.2, -1.3, floor-.07), (x1+.2, -1.3, floor-.07), (x1+.1, 0, floor+.01), (x0-.1, 0, floor+.01)], 'concrete', 'b9b1a2')
                p.box(x0-.35, x1+.35, -.95, 0, h+.45, h+.55, 'concrete', 'c9c0ae', skip='n')
                p.light(d[0], -.5, h+.4, 'tube', 'f2f5ff', .8)
                p.box(d[0]-.3, d[0]+.3, -.42, -.34, h+.38, h+.44, 'glow', 'f4f7ff', skip='t')
        if p.lod:
            return
        if mat != 'sheet_metal':
            p.box(0, L, -.1, 0, floor+win[1]+.12, floor+win[1]+.3, 'plaster_old', pil, skip='n') if free(0, L) else None
            stains(p, L, z1-.05, int(L/1.7), seed, '9c8f7c', mat=mat, most=1.3)
        for o in ops:
            if o['nz'] == 3:
                if chajja:
                    p.box(o['x0']-.15, o['x1']+.15, -.5, 0, o['z1']+.1, o['z1']+.17, 'concrete', 'c9c0ae', skip='n')
                p.box(o['x0']-.05, o['x1']+.05, -.12, 0, o['z0']-.08, o['z0'], 'concrete', 'c4baa6', skip='n')
                for k in range(1, 4):                                        # bars
                    z = o['z0']+(o['z1']-o['z0'])*k/4
                    p.tube([(o['x0'], .03, z), (o['x1'], .03, z)], .012, 'metal', '55605f', 4)
        for x in vents:                                                      # louvred extractor fans high in the wall
            z = z1-.75
            p.box(x-.38, x+.38, -.2, 0, z-.36, z+.36, 'metal', '8b9290', skip='n')
            for k in range(5):
                u = z-.3+k*.13
                p.face([(x-.32, -.32, u-.05), (x+.32, -.32, u-.05), (x+.32, -.2, u+.08), (x-.32, -.2, u+.08)], 'metal', 'a5abaa')
        for x in (w, L-w) if L > 12 else ():                                 # rainwater pipes
            if free(x+.2, x+.45):
                p.tube([(x+.3, -.1, z1), (x+.3, -.1, zb+1.05)], .055, 'paint', 'b9b4a6', 6)


# --- roofs ------------------------------------------------------------------------------------------
def sawtooth(p, W, D, n, z, rise, tint, wall, sheets=()):
    """North-light roof: n long slopes climbing north, each ending in an upright band of glazing."""
    d = D/n
    ex = .45
    zz = random.Random(n*7+3)
    for k in range(n):
        y0, y1 = k*d, (k+1)*d-.12
        t = tint if p.lod else '%02x%02x%02x' % tuple(max(0, min(255, int(tint[i:i+2], 16)+zz.randint(-9, 9))) for i in (0, 2, 4))
        lo = z-(.35*rise/d if k == 0 else 0)
        s = y0-(.35 if k == 0 else 0)
        p.quad((-ex, s, lo), (W+ex, s, lo), (W+ex, y1+.25, z+rise+.04), (-ex, y1+.25, z+rise+.04), 'sheet_metal', t)
        if p.lod == 2:
            p.quad((W, y1, z), (0, y1, z), (0, y1, z+rise), (W, y1, z+rise), 'plaster', '6d7570')
        else:
            m = max(2, round(W/1.5)) if p.lod == 0 else 1
            p.quad((W, y1, z+.42), (0, y1, z+.42), (0, y1, z+rise-.12), (W, y1, z+rise-.12), 'glass', '5b6a6c')
            p.box(0, W, y1-.1, y1+.02, z-.05, z+.44, 'plaster_old', wall, skip='sb')
            p.box(0, W, y1-.1, y1+.02, z+rise-.14, z+rise, 'plaster_old', wall, skip='sb')
            for j in range(m+1) if p.lod == 0 else ():
                x = W*j/m
                p.box(x-.03, x+.03, y1, y1+.04, z+.42, z+rise-.12, 'metal', '7c8684', skip='stb')
        if p.lod == 0:
            p.quad((W+ex, s, lo-.05), (-ex, s, lo-.05), (-ex, y1+.25, z+rise-.02), (W+ex, y1+.25, z+rise-.02), 'sheet_metal', 'a39d90')
            for x in (-ex, W+ex-.05):                                         # verge boards
                p.face([(x+.05, s, lo-.12), (x+.05, y1+.25, z+rise-.08), (x+.05, y1+.25, z+rise+.06), (x+.05, s, lo+.02)], 'wood', '7a6a58')
                p.face([(x, y1+.25, z+rise-.08), (x, s, lo-.12), (x, s, lo+.02), (x, y1+.25, z+rise+.06)], 'wood', '7a6a58')
            if k:
                p.box(-ex, W+ex, y0-.1, y0+.28, z+.05, z+.12, 'metal', '7f8583', skip='b')           # valley gutter
            for j in range(3):                                               # translucent sheets
                x = W*(j+.5)/3+zz.uniform(-1.5, 1.5)
                f = lambda t: (y0+(y1+.25-y0)*t, z+(rise+.04)*t+.025)
                p.quad((x-.5, *f(.3)), (x+.5, *f(.3)), (x+.5, *f(.72)), (x-.5, *f(.72)), 'sheet_metal', 'cfd2bd')
        for x, q in ((0, 1), (W, -1)):
            tri = [(x, y1, z), (x, y0, z), (x, y1, z+rise)]
            p.face(tri[::q], 'plaster_old', wall)
    for k, x0, x1, t in sheets:                                              # replaced sheets, as seen from above
        f = lambda t_: (k*d+(d+.13)*t_, z+(rise+.04)*t_+.035)
        p.quad((x0, *f(.02)), (x1, *f(.02)), (x1, *f(.97)), (x0, *f(.97)), 'sheet_metal', t)


def whirly(p, x, y, z, s=1.):
    """Spinning roof ventilator."""
    if p.lod == 2:
        return
    p.cyl(x, y, z-.5, z+.18*s, .19*s, 'metal', '9fa5a6', 10, caps=False)
    p.lathe([(.2*s, z+.18*s), (.36*s, z+.3*s), (.4*s, z+.48*s), (.3*s, z+.66*s), (0, z+.72*s)], 'metal', 'd3d7d8', 14, x, y)
    for k in range(14) if p.lod == 0 else ():
        a = 2*pi*k/14
        c, u = cos(a), sin(a)
        p.face([(x+c*.38*s, y+u*.38*s, z+.24*s), (x+c*.44*s-u*.06, y+u*.44*s+c*.06, z+.48*s), (x+c*.33*s, y+u*.33*s, z+.66*s), (x+c*.37*s, y+u*.37*s, z+.48*s)], 'metal', '8d9496')


def stack(p, x, y, z0, z1, r=.2, tint='9b9489'):
    """Extractor stack: a sheet duct with a rain cap and two stays."""
    if p.lod == 2:
        p.box(x-r, x+r, y-r, y+r, z0, z1, 'metal', tint, skip='b')
        return
    p.cyl(x, y, z0, z1, r, 'metal', tint, 12, caps=False)
    p.lathe([(r*1.9, z1+.12), (0, z1+.5)], 'metal', tint, 12, x, y)
    p.lathe([(0, z1+.13), (r*1.9, z1+.12)], 'metal', '5f5a53', 12, x, y)
    if p.lod:
        return
    for k in range(3):
        a = 2*pi*k/3
        p.tube([(x+r*cos(a), y+r*sin(a), z1-.05), (x+r*1.5*cos(a), y+r*1.5*sin(a), z1+.2)], .015, 'metal', '77716a', 4)
    for z in (z0+(z1-z0)*.35, z0+(z1-z0)*.7):
        p.cyl(x, y, z, z+.05, r+.025, 'metal', '77716a', 12, caps=False)
    for s in (-1, 1):
        p.tube([(x+s*r, y, z0+(z1-z0)*.72), (x+s*(r+1.3), y+.4, z0-.1)], .012, 'metal', '77716a', 4)


def ridge_vent(p, x, y0, y1, z, w=1.3, h=.5, tint='8d9089'):
    """Raised ridge along local y with open louvred sides."""
    if p.lod < 2:
        for s in (-1, 1):
            u = x+s*w/2
            q = [(u, y0, z-.35), (u, y1, z-.35), (u, y1, z+h), (u, y0, z+h)]
            p.face(q[::s], 'metal', '4f5654')
            for k in range(int(h/.16)) if p.lod == 0 else ():
                v = z-.05+k*.16
                q = [(u+s*.14, y0, v), (u+s*.14, y1, v), (u+s*.01, y1, v+.13), (u+s*.01, y0, v+.13)]
                p.face(q[::s], 'metal', 'a3a8a4')
        for y in (y0, y1):
            q = [(x-w/2, y, z-.35), (x+w/2, y, z-.35), (x+w/2, y, z+h), (x-w/2, y, z+h)]
            p.face(q if y == y0 else q[::-1], 'sheet_metal', tint)
    gable(p, (x, (y0+y1)/2, w, y1-y0, 0), z+h, .28, .3, 'sheet_metal', tint, wall='b9b2a2')


def span(p, x0, x1, D, z, rise, tint, wall, mat='sheet_metal', wallmat='plaster_old', vent=True, whirl=2, over=.6, lights=True):
    """One double-pitched span with its ridge along local y."""
    gable(p, ((x0+x1)/2, D/2, x1-x0, D, 0), z, rise, over, mat, tint, wall, 'a39d90', wallmat)
    x = (x0+x1)/2
    if vent:
        ridge_vent(p, x, D*.12, D*.88, z+rise, tint=tint)
    for k in range(whirl):
        y = D*(k+.5)/whirl
        u = x+(x1-x0)*.27
        whirly(p, u, y, z+rise*(1-.54)+.1)
    if p.lod == 0 and mat == 'sheet_metal' and lights:
        for k in range(max(2, int(D/7))):
            y = D*(k+.5)/max(2, int(D/7))
            for s in (-1, 1):
                f = lambda t: (x+s*(x1-x0)/2*(1-t), z+rise*t+.03)
                a, b = f(.25), f(.75)
                q = [(a[0], y-.5, a[1]), (a[0], y+.5, a[1]), (b[0], y+.5, b[1]), (b[0], y-.5, b[1])]
                p.face(q if s < 0 else q[::-1], 'sheet_metal', 'dcdecb')
    if p.lod == 0 and wallmat != 'sheet_metal':                              # round louvre in each gable
        for y, s in ((-.03, 1), (D+.03, -1)):
            r = min(.5, rise*.22)
            q = [(x+r*cos(2*pi*k/14), y, z+rise*.42+r*sin(2*pi*k/14)) for k in range(14)]
            p.face(q[::s], 'metal', '5b5f5a')


def leanto(p, x0, x1, y0, y1, zh, zl, tint, wall=0, posts=3., floor=0., high='w'):
    """Sheet roof on steel posts leaning against a wall. The low side is opposite `high`."""
    a, b = (zh, zl) if high == 'w' else (zl, zh)
    p.quad((x0, y0, a), (x1, y0, b), (x1, y1, b), (x0, y1, a), 'sheet_metal', tint)
    p.quad((x0, y1, a-.05), (x1, y1, b-.05), (x1, y0, b-.05), (x0, y0, a-.05), 'sheet_metal', '8f9a98')
    if p.lod == 2:
        return
    x = x1-.25 if high == 'w' else x0+.25
    z = zl+.02
    n = max(1, round((y1-y0-.6)/posts))
    for k in range(n+1):
        y = y0+.3+(y1-y0-.6)*k/n
        p.box(x-.05, x+.05, y-.05, y+.05, floor-1, z-.05, 'metal', '6c7a80', skip='tb')
        p.block([(x-.07, y-.07), (x+.07, y-.07), (x+.07, y+.07), (x-.07, y+.07)], floor-.5, z)
        if p.lod == 0:
            p.tube([(x0, y, a-.1), (x1, y, b-.1)], .035, 'metal', '6c7a80', 5)
    if p.lod == 0:
        p.box(x-.04, x+.04, y0, y1, z-.16, z-.06, 'metal', '6c7a80', skip='')


# --- yard things ------------------------------------------------------------------------------------
def drum(p, x, y, z, tint):
    if p.lod == 2:
        return
    p.lathe([(.29, z), (.29, z+.86), (.26, z+.88), (.26, z+.86), (0, z+.86)], 'paint', tint, 14, x, y)
    for k in (.28, .58) if p.lod == 0 else ():
        p.cyl(x, y, z+k, z+k+.03, .305, 'paint', tint, 14)
    p.block(Point(x, y).buffer(.29, 2), z, z+.88)


def rack(p, x, y, z, w=3.6, deg=0.):
    """Steel stock rack with bars and angles."""
    with p.at(x, y, z, deg):
        p.block([(-w/2, -.45), (w/2, -.45), (w/2, .45), (-w/2, .45)], 0, 1.9)
        if p.lod:
            p.box(-w/2, w/2, -.4, .4, .3, 1.5, 'metal', '6b6660')
            return
        rnd = random.Random(round(x*13+y))
        for u in (-w/2+.3, w/2-.3):
            for v in (-.4, .4):
                p.box(u-.04, u+.04, v-.04, v+.04, 0, 1.9, 'metal', '3f5f78', skip='b')
            for h in (.35, .85, 1.35):
                p.box(u-.03, u+.03, -.4, .4, h-.07, h, 'metal', '3f5f78')
        for h in (.35, .85, 1.35):
            for k in range(7):
                r = rnd.uniform(.018, .045)
                a = rnd.uniform(0, .5)
                p.tube([(-w/2-a, -.33+k*.11, h+r), (w/2+rnd.uniform(0, .4), -.33+k*.11, h+r)], r, 'metal', rnd.choice(('8a7a6c', '7b8286', '9c6b4e', '6d6a66')), 6)


def cylinders(p, x, y, z, n=4):
    """Gas bottles chained in an open cage."""
    p.block([(x-.1, y-.3), (x+n*.3+.1, y-.3), (x+n*.3+.1, y+.3), (x-.1, y+.3)], z, z+1.7)
    if p.lod:
        return
    for k in range(n):
        u = x+.15+k*.3
        t = ('2b2f33', '7c2f2a', '2b2f33', '4b6f8f')[k % 4]
        p.lathe([(.11, z), (.11, z+1.15), (.09, z+1.28), (.03, z+1.34), (.03, z+1.42), (0, z+1.42)], 'paint', t, 12, u, y)
    for h in (.5, 1.05):
        p.tube([(x-.05, y-.2, z+h), (x+n*.3+.05, y-.2, z+h)], .018, 'metal', 'c0a53a', 5)
    for u in (x-.05, x+n*.3+.05):
        p.tube([(u, y-.2, z), (u, y-.2, z+1.25), (u, y+.25, z+1.25)], .022, 'metal', 'c0a53a', 5)


def buckets(p, x, z=0.):
    """Red fire buckets on a rail, in a wall frame."""
    if p.lod:
        return
    p.box(x-.8, x+.8, -.28, -.02, z+1.35, z+1.4, 'metal', 'b3352c')
    for k in range(4):
        u = x-.6+k*.4
        p.lathe([(.08, z+1.0), (.13, z+1.26)], 'paint', 'c23a2f', 10, u, -.16)
        p.tube([(u-.12, -.16, z+1.26), (u, -.16, z+1.36), (u+.12, -.16, z+1.26)], .008, 'metal', '8b8f90', 4)


# --- the halls --------------------------------------------------------------------------------------
CREAM, GREENISH, BLUE = 'ebe2cb', '5f7a68', '55748c'


def corners(poly):
    """South-west, south-east, north-east, north-west corner of a four-sided footprint."""
    q = list(poly.exterior.coords)[:-1]
    c = poly.centroid
    s = sorted((v for v in q if v[1] < c.y), key=lambda v: v[0])
    n = sorted((v for v in q if v[1] >= c.y), key=lambda v: -v[0])
    return [s[0], s[-1], n[0], n[-1]]


def hall(p, Q, z1, style, S=(), E=(), N=(), W=(), seed=1, **kw):
    for i, (a, b, d) in enumerate(((Q[0], Q[1], S), (Q[1], Q[2], E), (Q[2], Q[3], N), (Q[3], Q[0], W))):
        side(p, a, b, z1, style, d, seed=seed+i, vents=(6.4, dist(a, b)-6.4) if i % 2 else (), **kw)


@piece('workshop-1', 'Workshop 1')
def workshop1(p, lod):
    """Two parallel gables, a stepped front at the north and a teal lean-to yard on the east."""
    Q = [(-4.7, 304.6), (16.5, 306.5), (14.3, 331.8), (-7., 331.)]
    Z = 4.3
    with campus(p):
        for a, b, d, s in ((Q[0], Q[1], ((5.4, 3.4, 3.1, 'roll', '7d8a8f'), (16., 3.4, 3.1, 'roll', '7d8a8f')), 11),
                           (Q[1], Q[2], ((8., 1.7, 2.4, 'leaf', GREENISH), (19., 3., 2.9, 'roll', '7d8a8f')), 12),
                           (Q[2], Q[3], (), 13), (Q[3], Q[0], ((13., 1.7, 2.4, 'leaf', GREENISH),), 14)):
            side(p, a, b, Z, 'laterite', d, seed=s, vents=(6.4,) if s in (12, 14) else ())
        with p.along(Q[0], Q[1]) as W:
            D = 25.9
            m = W*.5
            for x0, x1 in ((0, m), (m, W)):
                span(p, x0, x1, D, Z, 2.3, '8d9089', CREAM)
            if lod < 2:
                p.box(m-.25, m+.25, -.5, D+.5, Z-.12, Z+.1, 'metal', '7f8583', skip='b')
            stack(p, m+2.6, 7., Z+1., 8.4)
            stack(p, 3.1, 18., Z+1., 8., .16)
            if lod == 0:
                p.sign('WORKSHOP 1', m, -.2, 3.75, 3.2, .5, 'board', '2d3942', 'e9dfc6')
                buckets(p, 8.3)
                bench(p, 'ws1-bench', 10.7, -.55, 0, 1.8, 0, '7a5b3f', 3, mat='wood')
                drum(p, 1.6, -.6, 0, '2f5b85'); drum(p, 2.3, -.75, 0, '7a3b2c'); drum(p, 19.9, -.6, 0, '2f5b85')
        # stepped front: two flat-roofed rooms on the north
        for poly, h, door in ((Polygon([(-4.8, 340.5), (-4., 331.2), (-.6, 331.4), (-1.5, 340.8)]), 3.5, None), (Polygon([(1.5, 336.1), (1.9, 331.5), (7.5, 331.1), (7., 336.6)]), 3.9, 1)):
            for a, b in edges(poly):
                if (a[1]+b[1])/2 < 331.6:
                    continue
                L = dist(a, b)
                front = a[0] > b[0] and abs(a[1]-b[1]) < 1.5
                d = ((L/2, 1.6, 2.4, 'leaf', '7a5238'),) if front else ()
                side(p, a, b, h, 'render', d, bay=3.6, slots=False, wide=1.3, seed=21)
            p.roof_flat(poly, h, tint='b5afa2', parapet=.45, wall=('plaster_old', CREAM))
            if door and lod == 0:
                with p.along((7., 336.6), (1.5, 336.1)) as L:
                    p.box(L/2-1.3, L/2+1.3, -1.3, 0, 2.95, 3.07, 'concrete', 'c9c0ae', skip='n')
            solid(p, poly, -1.5, h)
        if lod < 2:
            tank(p, -2.9, 336., 3.5, .7, 1.4)
        with p.along(Q[1], Q[2]):                                            # lean-to over a steel yard
            with p.at(0, 0, 0, -90):
                leanto(p, 0, 5., .3, 24.8, 3.7, 2.8, '4f8f93', high='w')
                rack(p, 1.2, 14.6, 0, 3.6, 90)
                cylinders(p, .3, 11.4, 0)
                drum(p, 1., 21.4, 0, '2f5b85'); drum(p, 1.7, 21.9, 0, '3f6f4a')
        solid(p, Polygon(Q), -1.5, Z)
        solid(p, Polygon(Q).buffer(-3.5), Z, Z+1.2)


@piece('workshop-2', 'Workshop 2')
def workshop2(p, lod):
    """Olive saw-tooth hall with seven north-light slopes."""
    Q = corners(place.get('Workshop 2')['poly'])
    Z = 4.2
    with campus(p):
        hall(p, Q, Z, 'render', seed=31,
             S=((7.9, 3.6, 3.2, 'roll', '6f7f86'), (23.6, 3.6, 3.2, 'roll', '6f7f86')), E=((21., 1.8, 2.4, 'leaf', GREENISH), (33., 3.2, 3.1, 'roll', '6f7f86')),
             N=((9.5, 3.6, 3.2, 'roll', '6f7f86'), (22.1, 1.8, 2.4, 'leaf', GREENISH)), W=((15., 1.8, 2.4, 'leaf', GREENISH),))
        with p.along(Q[0], Q[1]) as W:
            D = dist(Q[1], Q[2])
            sawtooth(p, W, D, 7, Z, 1.75, '818065', CREAM)
            for x, y in ((6., 14.), (24.5, 26.)):
                stack(p, x, y, Z+.5, 8.2)
            for k in range(3):
                whirly(p, 5+k*10.5, D/7*(2*k+1)+3.6, Z+1.2)
        if lod == 0:
            with p.along(Q[2], Q[3]):
                p.sign('WORKSHOP 2', 15.7, -.2, 3.72, 3.4, .5, 'board', '2d3942', 'e9dfc6')
                buckets(p, 13.6)
                bench(p, 'ws2-bench', 15.8, -.55, 0, 1.8, 0, '7a5b3f', 3, mat='wood')
                p.sign('WEAR SAFETY SHOES AND APRON', 12.1, -.04, 1.75, .9, .55, 'board', '20262a', 'e6b93a')
            with p.along(Q[0], Q[1]):
                drum(p, 12.4, -.6, 0, '7a3b2c'); drum(p, 13.1, -.6, 0, '2f5b85')
                rack(p, 16.6, -.75, 0, 3.2)
        solid(p, Polygon(Q), -1.5, Z+1)


@piece('workshop-3', 'Workshop 3')
def workshop3(p, lod):
    """Two parallel grey-green gables running north to south."""
    Q = corners(place.get('Workshop 3')['poly'])
    Z = 4.4
    with campus(p):
        hall(p, Q, Z, 'laterite', seed=41,
             S=((5.3, 3.6, 3.2, 'roll', '77868a'), (16., 3.6, 3.2, 'roll', '77868a')), N=((5.3, 3.6, 3.2, 'roll', '77868a'), (16., 1.8, 2.4, 'leaf', BLUE)),
             E=((10.7, 1.8, 2.4, 'leaf', BLUE), (27.8, 3., 3., 'roll', '77868a')), W=((17.1, 1.8, 2.4, 'leaf', BLUE),))
        with p.along(Q[0], Q[1]) as W:
            D = dist(Q[1], Q[2])
            for x0, x1 in ((0, W/2), (W/2, W)):
                span(p, x0, x1, D, Z, 2.5, '7d8577', CREAM, whirl=3)
            if lod < 2:
                p.box(W/2-.25, W/2+.25, -.5, D+.5, Z-.12, Z+.1, 'metal', '7f8583', skip='b')
            stack(p, W/2+2.8, 12., Z+1.1, 8.6)
            stack(p, W/2+2.8, 15.2, Z+1.1, 8.6)
            if lod == 0:
                p.sign('WORKSHOP 3', W/2, -.2, 3.78, 3.2, .5, 'board', '2d3942', 'e9dfc6')
                buckets(p, 8.3)
                bench(p, 'ws3-bench', W/2, -.55, 0, 1.8, 0, '7a5b3f', 3, mat='wood')
        if lod == 0:
            with p.along(Q[1], Q[2]):
                rack(p, 19.5, -.75, 0, 3.4)
                cylinders(p, 23., -.45, 0, 5)
        solid(p, Polygon(Q), -1.5, Z+1)


@piece('workshop-4', 'Workshop 4')
def workshop4(p, lod):
    """Grey-brown saw-tooth hall with six slopes, linked by covered ways to workshops 2 and 3."""
    Q = corners(place.get('Workshop 4')['poly'])
    Z = 4.2
    with campus(p):
        hall(p, Q, Z, 'render', seed=51,
             S=((6.3, 3.6, 3.2, 'roll', '7a7f80'), (19.3, 1.8, 2.4, 'leaf', '7a5238'), (26., 3.4, 3.1, 'roll', '7a7f80')), E=((18.9, 1.8, 2.4, 'leaf', '7a5238'),),
             N=((8., 3.6, 3.2, 'roll', '7a7f80'), (21.8, 1.8, 2.4, 'leaf', '7a5238')), W=((12.6, 3.2, 3.1, 'roll', '7a7f80'),))
        with p.along(Q[0], Q[1]) as W:
            D = dist(Q[1], Q[2])
            sawtooth(p, W, D, 6, Z, 1.8, '7f7a6d', CREAM, sheets=((1, 1.5, 12.2, 'e3e1d8'), (0, 11.5, 29., 'aaa79b')))
            for x, y in ((9., 21.), (22., 21.)):
                stack(p, x, y, Z+.6, 8.3)
            for k in range(3):
                whirly(p, 5+k*10., D/6*(2*k)+3.8, Z+1.2)
            if lod == 0:
                p.sign('WORKSHOP 4', 13.2, -.2, 3.72, 3.4, .5, 'board', '2d3942', 'e9dfc6')
                buckets(p, 13.2)
        # covered ways across the lane to workshop 2 and across the gap to workshop 3
        for a, b, w in (((-24.1, 349.7), (-23.8, 345.4), 2.8), ((-13.8, 369.), (-8.7, 369.2), 2.6)):
            L = dist(a, b)
            with p.along(a, b):
                p.quad((0, -w/2-.3, 2.95), (L, -w/2-.3, 2.95), (L, 0, 3.6), (0, 0, 3.6), 'sheet_metal', '8a8f86')
                p.quad((0, 0, 3.6), (L, 0, 3.6), (L, w/2+.3, 2.95), (0, w/2+.3, 2.95), 'sheet_metal', '8a8f86')
                p.quad((0, 0, 3.56), (L, 0, 3.56), (L, -w/2-.3, 2.91), (0, -w/2-.3, 2.91), 'sheet_metal', 'a39d90')
                p.quad((0, w/2+.3, 2.91), (L, w/2+.3, 2.91), (L, 0, 3.56), (0, 0, 3.56), 'sheet_metal', 'a39d90')
                for x in (.35, L-.35):
                    for y in (-w/2, w/2):
                        p.tube([(x, y, -1), (x, y, 3.05)], .05, 'metal', '6c7a80', 8)
                        p.block(Point(x, y).buffer(.07, 2), -.5, 3)
                    p.tube([(x, -w/2, 2.98), (x, 0, 3.52), (x, w/2, 2.98)], .035, 'metal', '6c7a80', 5)
                    p.tube([(x, -w/2, 2.98), (x, w/2, 2.98)], .03, 'metal', '6c7a80', 5)
        solid(p, Polygon(Q), -1.5, Z+1)


def tiled(name, at, Q, base, tint, style, Z=3.9, rise=2.9, doors=None, extra=None):
    """Long low shed under a dark, weathered Mangalore tile roof."""
    @piece(name, at)
    def fn(p, lod):
        with campus(p):
            d = dict(S=((dist(Q[0], Q[1])/2, 3.2, 3., 'roll', '7a7f80'),), N=((dist(Q[0], Q[1])/2, 1.8, 2.4, 'leaf', '7a5238'),), E=((dist(Q[1], Q[2])*.36, 1.8, 2.4, 'leaf', '7a5238'),),
                     W=((dist(Q[1], Q[2])*.7, 1.8, 2.4, 'leaf', '7a5238'),))
            d.update(doors or {})
            hall(p, Q, Z, style, seed=len(name)*7, slots=False, **d)
            with p.along(Q[0], Q[1]) as W:
                D = dist(Q[1], Q[2])
                span(p, 0, W, D, Z, rise, tint, CREAM, 'clay_tile', vent=False, whirl=0, over=.95)
                if lod == 0:
                    for x in (-.93, W+.9):                                    # eaves gutter
                        p.box(x-.05, x+.08, -.9, D+.9, Z-.95*rise/(W/2)-.12, Z-.95*rise/(W/2)-.02, 'metal', '6f7472', skip='')
                if extra:
                    extra(p, W, D, Z)
            solid(p, Polygon(Q), -4, Z+.6)
    return fn


def _porch444(p, W, D, Z):
    leanto(p, -4.6, 0, 4., D-3., 3.5, 2.6, '8d8f8b', high='e')
    if p.lod == 0:
        rack(p, -.9, 9., 0, 3.6, 90)
        bench(p, 'shed-444-bench', -.65, 14.4, 0, 1.8, -90, '7a5b3f', 3, mat='wood')
    stack(p, W*.72, D*.6, Z+1., 8.4)


def _porch434(p, W, D, Z):
    stack(p, W*.3, D*.35, Z+1., 8.6)
    stack(p, W*.3, D*.35+2.2, Z+1., 8.6)
    if p.lod == 0:
        with p.at(0, 0, 0, 0):
            drum(p, -.7, 9., 0, '2f5b85'); drum(p, -.7, 9.7, 0, '7a3b2c')
            cylinders(p, 2., -.45, 0)


tiled('shed-444', 'Annex 408570444', corners(place.get('Annex 408570444')['poly']), .82, '6b5a50', 'render', extra=_porch444)
tiled('shed-434', 'Annex 408570434', corners(place.get('Annex 408570434')['poly']), .14, '755a50', 'laterite', extra=_porch434)
_r = place.rect(56, 375, 9, 26, 0)
tiled('shed-864', (56, 375, -.2), corners(_r), -.2, '67574e', 'brick', Z=3.6, rise=2.3)
_r = place.rect(54, 424, 12, 28, 8)
tiled('shed-860', (54, 424, -.9), corners(_r), -.9, '6e665c', 'render', extra=lambda p, W, D, Z: stack(p, W*.7, D*.4, Z+1., 8.4))


def clad(name, at, spans, Z, D, doors):
    """Pale corrugated sheds standing side by side: spans are (x0, x1, y0, y1, eaves, rise, tint)."""
    e, n, w, d, z = at

    @piece(name, (e, n, z))
    def fn(p, lod):
        o = (e-w/2, n-d/2)
        with campus(p):
            for i, (x0, x1, y0, y1, h, rise, tint) in enumerate(spans):
                Q = [(o[0]+x0, o[1]+y0), (o[0]+x1, o[1]+y0), (o[0]+x1, o[1]+y1), (o[0]+x0, o[1]+y1)]
                m = (x1-x0)/2
                big = ((m, min(4.4, x1-x0-1.4), min(4.2, h-.9), 'roll', ('8a9aa3', '6f8796', '8a9aa3')[i % 3]),)
                run = dist(Q[1], Q[2])
                walls = [(Q[0], Q[1], big if 's' in doors[i] else ()), (Q[1], Q[2], ((run*.6, 1.6, 2.3, 'leaf', '6d7a80'),) if 'e' in doors[i] else ()),
                         (Q[2], Q[3], big if 'n' in doors[i] else ()), (Q[3], Q[0], ((run*.3, 1.6, 2.3, 'leaf', '6d7a80'),) if 'w' in doors[i] else ())]
                for j, (a, b, q) in enumerate(walls):
                    side(p, a, b, h, 'clad', q, bay=5.4, seed=i*9+j, win=(1.7, 2.8), chajja=False, slots=h > 4.6, tint='d7dbd8', wide=2.8, vents=(4., run-4.) if j % 2 and h > 4.6 else ())
                with p.at(*Q[0]):
                    span(p, 0, x1-x0, y1-y0, h, rise, tint, 'd7dbd8', wallmat='sheet_metal', vent=x1-x0 > 9, whirl=3 if x1-x0 > 9 else 0, over=.4)
                solid(p, Polygon(Q), -4, h+.4)
            if lod < 2:
                with p.at(o[0]+w+1.7, o[1]+d*.55):                            # white office cabin on the east side
                    p.box(-1.2, 1.2, -3.2, 3.2, -.6, 2.6, 'paint', 'eef0ec', skip='b')
                    if lod == 0:
                        p.box(-1.28, 1.28, -3.3, 3.3, 2.6, 2.72, 'sheet_metal', 'd9dcd8')
                        with p.along((1.2, -3.2), (1.2, 3.2)):
                            leaf(p, 1., 1.9, -.02, 2.05, '9aa4a8')
                            p.quad((3., -.02, .95), (4.6, -.02, .95), (4.6, -.02, 1.95), (3., -.02, 1.95), 'glass', '43525a')
                            ac(p, 5.6, 1.5)
                    p.block([(-1.2, -3.2), (1.2, -3.2), (1.2, 3.2), (-1.2, 3.2)], -.6, 2.7)
                if lod == 0:
                    for k, t in enumerate(('2f5b85', '7a3b2c', '3f6f4a')):
                        drum(p, o[0]+spans[0][1]+1+k*.66, o[1]+spans[0][2]-.7, 0, t)
    return fn


clad('shed-931', (83, 423, 28, 29, -6.4), ((0, 3.4, 5., 28., 3.4, .7, 'c3c7c2'), (3.6, 10.6, 0, 29., 4.6, 1.4, 'aeb4b2'), (11., 27.6, 0, 28.4, 5.6, 2.7, 'd2d4ce')), 5, 29, ('w', 'sn', 'sne'))
clad('shed-537', (86, 383, 28, 34, -6.6), ((0, 6.4, 1., 32., 4.4, 1.2, '7d8583'), (6.8, 17.2, 0, 33., 5.4, 2., 'c3c5bd'), (17.4, 27.8, 2., 34., 5.4, 2., 'd6d7d0')), 5, 34, ('wn', 'sn', 'sne'))
