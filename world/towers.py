"""Tower blocks 14-17 and the yellow deluxe blocks 18-20. Shared helpers live in hostels.py."""
from hostels import *
from hostels import _cross, _sub, _unit, lerp, rgb

CREAM_, STRIP, TAN, BAND, FRAME, SALMON = 'f0e6d6', 'f1dda9', 'e6b57c', 'e9bd22', 'b85c4a', 'ba8674'
G0, TH, FLOORS = .75, 3.15, 12                          # ground floor, floor pitch
WINGTOP = G0+FLOORS*TH
CORETOP = WINGTOP+4.3
CURT = (.8, 'c9b98a', 'd2c69c', 'b8a878', 'c7bfa8', 'cdbf90', 'd6cdaa', 'bfae7c', '9a6a4a')
SLIDE = dict(d=.45, frame='dedfdb', nx=2, nz=1, bar=.05, curtain=CURT, glass=('49595f', '39474d', '5d6d70', '6e7c7b'))

# number: wear, base tan floors, dark bands (unwashed), seed, lift that brings the entrance level with its road
# number: wear, base tan floors, dark bands (unwashed), seed, lift that brings the entrance level with its road.
# The owner's 2026 photos show all four clean. 14 and 15 are twins with a raised core; 16 and 17 have low piers and ribbon windows.
TOWER = {'14': (.10, 2, False, 14, 1.), '15': (.12, 2, False, 15, .7), '16': (.12, 2, False, 16, .15), '17': (.14, 3, False, 17, .4)}
LOW = ('16', '17')
# Pattern of one wing seen from its core outwards: (kind, width). Inner segment, then the set-back outer one.
INNER = [('S', 3.), ('R', 2.7), ('D', 7.4), ('V', 1.5)]
DEEP = 1.                               # how far the vent strips sit behind the window panels
OUTER = [('C', 3.1), ('S', 3.), ('R', 2.7), ('D', 7.4), ('R', 2.7), ('S', 3.)]
REAR_IN = [('B', 1.6), ('S', 3.), ('R', 2.7), ('D', 7.4)]
REAR_OUT = [('S', 3.), ('R', 2.7), ('D', 7.4), ('R', 2.4), ('S', 3.), ('B', 1.5)]


def strip(p, kind, x0, x1, base, bands, tan, lower, front, key):
    """One vertical bay of a wing between x0 and x1 of the current wall frame, all twelve floors."""
    w, lod = x1-x0, p.lod
    y = DEEP if kind == 'R' else 0.
    body = STRIP if kind == 'R' else CREAM_
    ztan = G0+tan*TH
    cols = {'S': [w/2], 'D': [w/2-1.95, w/2+1.95], 'C': [w/2]}.get(kind, [])
    ww = 2.2 if kind == 'C' else 1.75
    holes = []
    for f in range(lower, FLOORS):
        z = G0+f*TH
        for c in cols:
            if kind == 'C' and front and f == 0:
                if lod < 2:
                    side_door(p, x0+c)
                    zd = p.sill
                    o = dict(x0=c-1., x1=c+1., z0=zd, z1=zd+2.4, d=.35, kind='door', glass='2b3436', frame='8d9294', nx=2, nz=1, bar=.06)
                    base = min(base, zd-1.)
                else:
                    continue
            elif kind == 'C':
                o = dict(x0=c-ww/2, x1=c+ww/2, z0=z+.95, z1=z+2.5, d=.12, frame='a9b0b2', nx=3, nz=2, bar=.05, glass=('5a686d', '49565b', '6d7a7e'))
            else:
                o = dict(SLIDE, x0=c-ww/2, x1=c+ww/2, z0=z+.72, z1=z+2.52, grille=1 if f < 2 else .34,
                         grille_tint='2e3132' if f < 2 else 'e4e2da')
            holes.append(o)
        if kind in 'RV':
            holes.append(dict(x0=w/2-.42, x1=w/2+.42, z0=z+.45, z1=z+2.8, d=.1, kind='vent', panel='8b867a' if kind == 'V' else '7d6b56'))
    holes = [o for o in holes if o['z1'] > base+.4 and (base < 0 or o['z0'] >= base)]
    nb = len(cols) or 1
    with p.at(x0, 0):
        for z0, z1, tint in ((base, ztan, TAN), (ztan, WINGTOP+.75, body)):
            mine = [o for o in holes if z0 < (o['z0']+o['z1'])/2 < z1]
            if lod == 2:
                p.skin((0, y), (w, y), z0, z1, tint=tint, bays=(nb, round((z1-z0)/TH)) if cols else None)
                continue
            p.skin((0, y), (w, y), z0, z1, tint=tint, holes=mine, step=1. if p.wear > .2 else 1.8, foot=0,
                   tops=[b for b in bands if z0 < b < z1], key=key*31+int(x0*10))
        if y:                                        # cheeks of the recess and its lintel
            for a, q in ((( 0, 0), (0, y)), ((w, y), (w, 0))):
                p.face([(*a, base), (*q, base), (*q, WINGTOP-.25), (*a, WINGTOP-.25)], 'plaster', mul(body, .86))
            p.face([(0, 0, WINGTOP-.25), (w, 0, WINGTOP-.25), (w, 0, WINGTOP+.75), (0, 0, WINGTOP+.75)], 'plaster_old', p.soil(CREAM_, x0, WINGTOP+.4, 0, WINGTOP+.75, key))
            p.face([(0, y, WINGTOP-.25), (w, y, WINGTOP-.25), (w, 0, WINGTOP-.25), (0, 0, WINGTOP-.25)], 'plaster', mul(CREAM_, .6))
        # terracotta frames joining two floors at a time, with grooves between paired windows
        if kind in 'SD' and lod < 2:
            fx0, fx1 = cols[0]-ww/2-.2, cols[-1]+ww/2+.2
            fc = FRAME if not p.wear > .35 else '8e3a34'
            for f in range(0, FLOORS, 2):
                z0, z1 = G0+f*TH+.5, G0+(f+1)*TH+2.74
                if z1-1 < base or f+1 < lower:
                    continue
                p.frame(fx0, fx1, max(z0, base+.1), z1, .16, fc, .1)
                if kind == 'D' and lod == 0:
                    for g in (0, 1):
                        zz = G0+(f+g)*TH
                        for q in (.72, 1.6, 2.5):
                            p.stripe(cols[0]+ww/2+.05, cols[1]-ww/2-.05, zz+q, zz+q+.05, fc if q != 1.6 else mul(CREAM_, .8), .012)
                    p.box(fx0+.16, fx1-.16, -.07, 0, G0+(f+1)*TH-.06, G0+(f+1)*TH+.06, 'plaster', fc, skip='new')
        if p.low and lod < 2:                       # maroon coping line
            p.box(0, w, -.07, 0, WINGTOP+.66, WINGTOP+.78, 'plaster', '9c4038', skip='n' if lod == 0 else 'newtb')
        bc = mix(BAND, ALGAE, .75) if p.dark else BAND
        if lod < 2:
            for b in bands:                             # continuous yellow ledges over floors 4 and 8
                p.box(-.0 if y else -.05, w if y else w+.05, y-.36, y, b-.48, b, 'plaster_old', mix(bc, ALGAE, p.wear*.5), skip='n', top=('concrete', mix(bc, ALGAE, .6)))
        else:
            for b in bands:
                p.face([(0, y-.3, b-.48), (w, y-.3, b-.48), (w, y-.3, b), (0, y-.3, b)], 'plaster', bc)
        if lod == 0:
            if kind == 'V':
                p.pipe(w-.2, base, WINGTOP, y=-.09, r=.06, tint='b9b6ac')
            for f in range(max(lower, 0), FLOORS):       # condensers on ledges in the recessed strips
                if kind == 'R' and h01(p.seed, key, int(x0), f, 5) < (.55 if not front else .18 if p.wear > .2 else .05):
                    p.box(.15, .95, y-.5, y, G0+f*TH+.28, G0+f*TH+.34, 'concrete', 'a39f94', skip='n')
                    p.ac(.55, G0+f*TH+.36, y-.02)


def side_door(p, x):
    """Second entrance under the corridor windows at a wing joint: slab canopy and a step. Block 16 has the big hung canopy instead."""
    p.sill = max(gz(p, x, -.8), gz(p, x, -2.2))+.14
    z = p.sill
    p.box(x-1.7, x+1.7, -1.7, 0, z+2.75, z+2.95, 'plaster_old', mix(CREAM_, ALGAE, .25), skip='n', top=('concrete', '7f7b70'))
    p.box(x-1.5, x+1.5, -1.3, 0, z-1., z, 'granite', 'dcae98', skip='nb')
    if p.lod == 0:
        p.walk([(x-1.5, -1.3), (x+1.5, -1.3), (x+1.5, .3), (x-1.5, .3)], z)
        p.light(x, -1., z+2.6, 'tube', 'f4f4ff', .6)


def wing(p, a, b, pattern, rev, front, key, base=-2., lower=0):
    """Lay a bay pattern along the wall a->b. rev: the core is at the b end."""
    L = hypot(b[0]-a[0], b[1]-a[1])
    pat = pattern[::-1] if rev else pattern
    fixed = sum(w for k, w in pat)
    s = L/fixed
    x = 0.
    bands = (G0+4*TH, G0+8*TH)
    with p.along(a, b):
        for i, (k, w) in enumerate(pat):
            strip(p, k, x, x+w*s, base, bands, p.tan, lower, front, key*10+i)
            x += w*s


def end_wall(p, a, b, key, slot=None, base=-2., sign=None):
    """Blank end or return wall; slot = (x0, x1) cuts the full-height notch with one dark opening on each floor."""
    L = hypot(b[0]-a[0], b[1]-a[1])
    bands = (G0+4*TH, G0+8*TH)
    ztan, top = G0+p.tan*TH, WINGTOP+.75
    bc = mix(BAND, ALGAE, .75) if p.dark else BAND
    parts = [(0., L, 0.)]
    if slot and p.lod < 2:
        parts = [(0., slot[0], 0.), (*slot, 1.3), (slot[1], L, 0.)]
    with p.along(a, b):
        for k, (x0, x1, y) in enumerate(parts):
            w = x1-x0
            holes = [dict(x0=w/2-.5, x1=w/2+.5, z0=G0+f*TH+.7, z1=G0+f*TH+2.5, d=.3, frame='77776f', nx=1, nz=2, glass=('23292c', '2f383c', '1c2123')) for f in range(FLOORS)] if y else ()
            for z0, z1, tint in ((base, ztan, TAN), (ztan, top, CREAM_)):
                p.skin((x0, y), (x1, y), z0, z1, tint=mul(tint, .93) if y else tint, holes=[o for o in holes if z0 < o['z0'] < z1],
                       step=.9 if p.wear > .2 else 2, tops=[q for q in bands if z0 < q < z1], key=key*7+k)
            if y:
                for x, d in ((x0, 1), (x1, 0)):          # cheeks, darkest where the rain never dries them
                    for z0, z1, tint in ((base, ztan, TAN), (ztan, top, CREAM_)):
                        q = [(x, 0, z0), (x, y, z0), (x, y, z1), (x, 0, z1)]
                        c = [mix(mul(tint, m), ALGAE, p.wear*.6) for m in (.9, .72, .72, .9)]
                        p.face(q if d else q[::-1], 'plaster_old', c if d else c[::-1])
            for q in bands:
                p.box(x0 if y else x0-.05, x1 if y else x1+.05, y-.36, y, q-.48, q, 'plaster_old', mix(bc, ALGAE, p.wear*.5), skip='n' if p.lod < 2 else 'ntb', top=('concrete', mix(bc, ALGAE, .6)))
        if sign:
            p.sign(sign, L*.3 if not slot else (slot[1]+L)/2, -.08, 5., 3., .8, bg='765130', fg='f2ead8')


def glass_tower(p, x, w, z1):
    """Bowed blue-green stair glazing between steel rings, in a cream pier frame."""
    seg = 5 if p.lod == 0 else 3 if p.lod == 1 else 2
    bow = .95
    pts = [(x-w/2+w*k/seg, -bow*(1-((2*k/seg-1)**2))) for k in range(seg+1)]
    z0 = .2
    rows = FLOORS*2 if p.lod == 0 else 6 if p.lod == 1 else 1
    H_ = (z1-z0)/rows
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        for r in range(rows):
            lo, hi = z0+r*H_, z0+(r+1)*H_
            h = h01(p.seed, int(ax*7), r, 3)
            t = mix('3c6468', '6f9aa3', h*.8) if r > 1 or p.lod else mix('24383a', '3a5558', h)
            p.face([(ax, ay, lo), (bx, by, lo), (bx, by, hi), (ax, ay, hi)], 'glass', t, a=min(254, int(255*h01(int(x), r//2, 9))))
            if p.lod == 0:
                n = _unit((by-ay, -(bx-ax), 0))
                u = _unit((bx-ax, by-ay, 0))
                for q, tk in ((lo, .05),):
                    p.face([(ax+n[0]*.03, ay+n[1]*.03, q-tk/2), (bx+n[0]*.03, by+n[1]*.03, q-tk/2), (bx+n[0]*.03, by+n[1]*.03, q+tk/2), (ax+n[0]*.03, ay+n[1]*.03, q+tk/2)], 'metal', '3a4648')
                e = .03
                p.face([(ax+n[0]*.03, ay+n[1]*.03, lo), (ax+n[0]*.03+u[0]*e, ay+n[1]*.03+u[1]*e, lo), (ax+n[0]*.03+u[0]*e, ay+n[1]*.03+u[1]*e, hi), (ax+n[0]*.03, ay+n[1]*.03, hi)], 'metal', '3a4648')
    if p.lod == 2:
        return
    out = [(x-w/2-.12, .02)]+[(q[0]+(q[0]-x)*.05, q[1]-.14) for q in pts]+[(x+w/2+.12, .02)]
    for k in range(FLOORS//2+1):                          # pressed-metal ring every second floor
        z = z0+(z1-z0)*k/(FLOORS//2)
        h = .22
        for (ax, ay), (bx, by) in zip(out, out[1:]):
            p.face([(ax, ay, z-h), (bx, by, z-h), (bx, by, z+h), (ax, ay, z+h)], 'metal', 'c3c8ca')
        if p.lod == 0:
            ring = [(q[0], q[1], z+h) for q in out]
            p.face(ring, 'metal', 'a9aeb0'); p.face([(q[0], q[1], z-h) for q in out][::-1], 'metal', '6f7476')


def splayed_core(p, L, m, dr, wo, wi, zh, zc, n):
    """Middle of 14 and 15: blank panel with a splayed recess that holds one column of windows."""
    lod = p.lod
    win = [dict(x0=wi-1.15, x1=wi+1.15, z0=G0+f*TH+.85, z1=G0+f*TH+2.45, d=.3, frame='b8bdbd', nx=3, nz=2, bar=.05, glass=('4d5b60', '5e6c70', '39464b')) for f in range(2, FLOORS)]
    for x0, x1 in ((0, m-wo), (m+wo, L)):
        p.skin((x0, 0), (x1, 0), 5.2, zc-1., tint=CREAM_, step=1., key=int(x0*9)+77)
    if lod == 2:
        p.skin((m-wo, .3), (m+wo, .3), 5.2, zh, tint='e4d4b6')
    else:
        p.skin((m-wi, dr), (m+wi, dr), 5.2, zh, tint='f1e2c6', holes=win, step=1., key=79)
        for s, x, x_ in ((1, m-wo, m-wi), (0, m+wo, m+wi)):
            q = [(x, 0, 5.2), (x_, dr, 5.2), (x_, dr, zh), (x, 0, zh+.7)]
            c = [mul(CREAM_, k) for k in (.97, .84, .8, .95)]
            p.face(q if s else q[::-1], 'plaster_old', c if s else c[::-1])
        p.face([(m-wi, dr, zh), (m+wi, dr, zh), (m+wo, 0, zh+.7), (m-wo, 0, zh+.7)], 'plaster', mul(CREAM_, .66))
        p.box(m-wi, m+wi, dr-.12, dr, G0+6*TH+.1, G0+6*TH+.24, 'plaster', mul(CREAM_, .93), skip='n')
    p.skin((m-wo, 0), (m+wo, 0), zh+(.7 if lod < 2 else 0), zc-1., tint=CREAM_, step=1.)
    p.sign(f'BLOCK-{n}', m, -.03, zc-2.6, 3., .5, style='letters', fg='7d3b2a')


def ribbon_core(p, L):
    """Middle of 16 and 17: full-width corridor windows on every floor and a sheet roof over the top (owner's photo, 2026)."""
    x0, x1, y, top = 1.4, L-1.4, .5, WINGTOP-.25
    w = x1-x0
    holes = [dict(x0=.25, x1=w-.25, z0=G0+f*TH+.95, z1=G0+f*TH+2.5, d=.25, frame='c9ccca', nx=8, nz=2, bar=.05, grille=.34, grille_tint='e4e2da',
                  glass=('46545a', '39464b', '53626a')) for f in range(2, FLOORS)]
    if p.lod == 2:
        return p.skin((x0, y), (x1, y), 5.2, top, tint=CREAM_, bays=(3, 10))
    p.skin((x0, y), (x1, y), 5.2, top, tint=CREAM_, holes=[o for o in holes if o['z1'] < top], step=1.2, key=79)
    p.box(x0, x1, y, y+.2, top, top+.06, 'concrete', '8f8b80', skip='b')
    p.face([(x0, y+7., WINGTOP), (x1, y+7., WINGTOP), (x1, y, WINGTOP), (x0, y, WINGTOP)][::-1], 'concrete', '85827a')
    zr = WINGTOP+1.55                                      # corrugated roof on thin posts
    P = [(x0-.2, y-.9, zr), (x1+.2, y-.9, zr), (x1+.2, y+5.5, zr+.55), (x0-.2, y+5.5, zr+.55)]
    p.face(P, 'sheet_metal', '6b6f72'); p.face([(a, b, c-.03) for a, b, c in P][::-1], 'sheet_metal', '4d5052')
    if p.lod == 0:
        for x in (x0+.2, (x0+x1)/2, x1-.2):
            p.tube([(x, y-.6, top), (x, y-.6, zr)], .04, 'metal', '55595b', 5)
            p.tube([(x, y+5.2, WINGTOP), (x, y+5.2, zr+.5)], .04, 'metal', '55595b', 5)


def core(p, a, b, n, ends):
    """Front of the core in the frame of the centre line: x along the front, piers project towards -y."""
    lod = p.lod
    with p.along(a, b) as L:
        pw, px, d = 5.2, (-1.2, L+1.2), 2.3               # pier width, pier centres (outside the recessed panel), projection
        zc = WINGTOP+1.2 if p.low else CORETOP
        gt = WINGTOP-.3 if p.low else WINGTOP+2.2
        # middle panel: a splayed recess 1.2 m deep holds its single column of windows
        m, dr, wo, wi, zh = L/2, 1.2, 2., 1.55, WINGTOP-.9
        if p.low:
            ribbon_core(p, L)
        else:
            splayed_core(p, L, m, dr, wo, wi, zh, zc, n)
        # two piers bowed in plan, wrapping the glass and closing over it
        gw, bow = 3.5, .75
        for i, c in enumerate(px):
            x0, x1 = c-pw/2, c+pw/2
            yb = lambda x: -d-bow*(1-((x-c)/(pw/2))**2)
            yg = yb(c-gw/2)
            for q0, q1 in ((x0, c-gw/2), (c+gw/2, x1)):
                p.skin((q0, yb(q0)), (q1, yb(q1)), -2, zc+.6, tint=CREAM_, step=.8, key=i*5+int(q0))
            p.skin((x0, 1.), (x0, -d), -2, zc+.6, tint=CREAM_, step=.9, key=i*5+50)
            p.skin((x1, -d), (x1, 1.), -2, zc+.6, tint=CREAM_, step=.9, key=i*5+51)
            ns = 6 if lod == 0 else 3 if lod == 1 else 1
            xs = [c-gw/2+gw*k/ns for k in range(ns+1)]
            for q0, q1 in zip(xs, xs[1:]):
                p.skin((q0, yb(q0)), (q1, yb(q1)), gt, zc+.6, tint=CREAM_, step=2., key=i*5+52)
            with p.at(0, yg):
                glass_tower(p, c, gw, gt)
            cap = [(x0, -d), *((x, yb(x)) for x in xs), (x1, -d), (x1, 1.), (x0, 1.)]
            p.face([(*q, zc+.6) for q in cap], 'concrete', '9b978c')
            p.skin((x1, 1.), (x0, 1.), WINGTOP-.1, zc+.6, tint=CREAM_, key=i+90)
            p.solid(rect2(x0, -d-.5, x1, 1.), -2, zc)
            p.solid(rect2(c-gw/2, -d-1.35, c+gw/2, -d), -2, zc)
        # short links from the piers back to the wings
        ang = atan2(b[1]-a[1], b[0]-a[0])
        loc = [((q[0]-a[0])*cos(ang)+(q[1]-a[1])*sin(ang), -(q[0]-a[0])*sin(ang)+(q[1]-a[1])*cos(ang)) for q in ends]
        if p.low:                                          # name board on the parapet of the wing left of the core
            p.sign(f'BLOCK-{n}', loc[0][0]-7.2, loc[0][1]-.45, WINGTOP+.15, 2.6, .7, bg='8a7458', fg='f2ead8')
        for q0, q1 in ((loc[0], (px[0]-pw/2, .9)), ((px[1]+pw/2, .9), loc[1])):
            if q1[0] > q0[0]+.05:
                p.skin(q0, q1, -2, WINGTOP+.75, tint=CREAM_, step=.8, key=int(q0[0])+300)
        entrance(p, L, m, d, n)


def entrance(p, L, m, d, n):
    """Curved metal canopy joining the glass towers, salmon walls, steps, ramp and glazed doors."""
    lod = p.lod
    X0, X1 = -3.9, L+3.9
    seg = 14 if lod == 0 else 6 if lod == 1 else 3
    def arc(off):
        return [(X0+(X1-X0)*k/seg, -d-.6-off-2.5*sin(pi*k/seg)) for k in range(seg+1)]
    o = arc(0.)
    z0, z1 = 4.05, 5.25
    for (ax, ay), (bx, by) in zip(o, o[1:]):
        p.face([(ax, ay, z0), (bx, by, z0), (bx, by, z1), (ax, ay, z1)], 'metal', 'aeb4b7')
        p.face([(ax, ay, z1), (bx, by, z1), (bx, .3, z1), (ax, .3, z1)], 'concrete', '7f7b70')
        if lod < 2:
            p.face([(ax, .3, z0), (bx, .3, z0), (bx, by, z0), (ax, ay, z0)], 'metal', '8c9194')
            if lod == 0:
                for z in (z0+.4, z0+.8):
                    p.face([(ax, ay-.006, z), (bx, by-.006, z), (bx, by-.006, z+.02), (ax, ay-.006, z+.02)], 'metal', '6d7376')
    for x, s in ((X0, 1), (X1, 0)):
        q = [(x, .3, z0), (x, -d-.6, z0), (x, -d-.6, z1), (x, .3, z1)]
        p.face(q if s else q[::-1], 'metal', 'aeb4b7')
    p.sign(f'BLOCK-{n}', m, o[seg//2][1]-.1 if lod else -d-3.2, z1+.42, 3.4, .8, bg='765130', fg='f2ead8')
    if lod == 0:
        p.box(m-1.75, m+1.75, -d-3.14, -d-3.06, z1, z1+.86, 'paint', '6b4a2c')
    # ground floor behind the canopy
    x0, x1 = -1.2+2.6, L+1.2-2.6
    doorw = 3.2
    for a, b in ((0, m-doorw/2), (m+doorw/2, L)):
        p.skin((a, 0), (b, 0), -2, 5.3, 'plaster', SALMON, key=int(a)+3)
    p.skin((m-doorw/2, 0), (m+doorw/2, 0), G0+2.5, 5.3, 'plaster', SALMON, key=8)
    p.face([(m-doorw/2, .1, G0), (m+doorw/2, .1, G0), (m+doorw/2, .1, G0+2.5), (m-doorw/2, .1, G0+2.5)], 'glass', '3d4a4c')
    if lod == 0:
        for k in range(5):
            x = m-doorw/2+doorw*k/4
            p.box(x-.035, x+.035, .02, .1, G0, G0+2.5, 'metal', 'c9cdce', skip='tb')
        p.box(m-doorw/2, m+doorw/2, .02, .1, G0+2.42, G0+2.5, 'metal', 'c9cdce')
    # landing, steps, ramp
    yb = -d-.7
    p.box(x0-.1, x1+.1, yb, .3, -2, G0, 'granite', 'e8cbbb', skip='nb', top=('granite', 'e2b9a4'))
    if lod < 2:
        approach(p, m-2.6, m+2.6, yb, G0, tint='dcae98')
        if lod == 0:
            p.walk([(x0, yb), (x1, yb), (x1, .1), (x0, .1)], G0)
            p.rail([(x0, yb+.08, G0), (m-2.6, yb+.08, G0)], .9, 'c4c8ca')
            p.rail([(m+2.6, yb+.08, G0), (x1, yb+.08, G0)], .9, 'c4c8ca')
            for k, x in enumerate((m-3.6, m+3.6)):
                pot(p, x, yb+.6, G0, .24)
            p.light(m-2, -1.2, 4., 'tube', 'fff2dc', 1.); p.light(m+2, -1.2, 4., 'tube', 'fff2dc', 1.)
            door_spot(p, n, m, -.85, G0)


def tower(p, lod, n):
    wear, tan, dark, seed, lift = TOWER[n]
    dress(p, seed, wear, 5., .2, 'plaster')
    global CREAM_, STRIP, TAN, BAND             # 14 is a shade cooler than the other three
    CREAM_, STRIP, TAN, BAND = ('f0e6d6', 'f1dda9', 'e6b57c', 'e9bd22') if n == '14' else ('efe4ca', 'e3cda4', 'cda17c', 'd9a840')
    p.low = n in LOW
    p.tan, p.dark = tan, dark
    poly = sh.orient_polygons(place.get(f'{n}th Block')['poly'])
    v = [c[:2] for c in poly.exterior.coords][:-1]
    N = len(v)
    with p.at(-p.origin[0], -p.origin[1], lift):
        first = v[-1]
        # front, left to right as the outline runs anticlockwise
        wing(p, first, v[0], OUTER, True, True, 1)
        end_wall(p, v[0], v[1], 21, sign=None)
        wing(p, v[1], v[2], INNER, True, True, 2)
        core(p, v[5], v[6], n, (v[2], v[9]))
        wing(p, v[9], v[10], INNER, False, True, 3)
        end_wall(p, v[10], v[11], 22)
        wing(p, v[11], v[12], OUTER, False, True, 4)
        back = list(range(12, N))
        for i in back[:-1]:
            a, b = v[i], v[i+1]
            L = hypot(b[0]-a[0], b[1]-a[1])
            if L < .5:
                continue
            if L > 27:
                wing(p, a, b, [('S', 3.), ('R', 2.7), ('D', 7.4), ('V', 1.6), ('D', 7.4), ('V', 1.6), ('D', 7.4)], False, False, 40+i)
            elif L > 12:
                wing(p, a, b, REAR_OUT, h01(seed, i) < .5, False, 40+i)
            else:
                end_wall(p, a, b, 60+i, slot=(L*.32, L*.32+1.5) if L > 5.5 else None, sign=f'BLOCK-{n}' if L > 6 and i > 13 else None)
        tower_roof(p, poly, v)
        p.solid(poly, -2, WINGTOP+.75)


def low_houses(p, half):
    """Two stair heads with sheet awnings, tanks and masts behind the core of 16 and 17."""
    z = WINGTOP
    for k, (x, y, w, d, h) in enumerate(((-half-3.5, 3.2, 6.2, 4.6, 3.3), (half+2.6, 3., 4.6, 4.2, 2.9))):
        r_ = rect2(x-w/2, y, x+w/2, y+d)
        for q0, q1 in edges(r_):
            p.skin(q0, q1, z-.1, z+h, tint=CREAM_, step=1.4, key=500+k)
        p.flat(r_.buffer(.25, join_style='mitre'), z+h, 'concrete', '8b867b')
        p.flat(r_.buffer(.25, join_style='mitre'), z+h-.12, 'plaster', mul(CREAM_, .7), up=False)
        p.solid(r_, z, z+h)
        if p.lod < 2:
            s = 1 if k == 0 else -1
            u, v = (x+w/2, x+w/2+4.2) if s > 0 else (x-w/2-3.2, x-w/2)
            zu, zv = (z+2.7, z+2.2) if s > 0 else (z+2.1, z+2.6)
            P = [(u, y-.4, zu), (v, y-.4, zv), (v, y+d, zv), (u, y+d, zu)]
            p.face(P, 'sheet_metal', '6b6f72'); p.face([(a, b, c-.03) for a, b, c in P][::-1], 'sheet_metal', '4d5052')
            p.tank(x+.9, y+2.2, z+h, .85, 1.7, 'cfccc0', .5)
            if p.lod == 0:
                for m_ in (-.8, 1.9):
                    p.tube([(x+m_, y+.4, z+h), (x+m_, y+.4, z+h+3.6+m_)], .03, 'metal', '9a9ea0', 4)
                p.tube([(u-1.1*s, y+1., z+1.2), (u+1.4*s, y+1., z+1.2)], .42, 'metal', 'c3c7c9', 9)      # steel drum heater


def tower_roof(p, poly, v):
    """Wing roofs with rows of solar heaters and tanks, and the raised core house with masts."""
    z = WINGTOP
    a, b = v[5], v[6]
    ang = degrees(atan2(b[1]-a[1], b[0]-a[0]))
    m = ((a[0]+b[0])/2, (a[1]+b[1])/2)
    p.floor_grid(poly, z, 'concrete', '85827a', 4, .2)
    p.parapet(poly, z, .75, tint=CREAM_)
    half = hypot(b[0]-a[0], b[1]-a[1])/2+3.6
    if p.low:
        with p.at(*m, 0, ang):
            low_houses(p, half)
    else:
      with p.at(*m, 0, ang):
        house = rect2(-half, .02, half, 8.)
        for q0, q1 in edges(house)[:]:
            if abs(q0[1]-.02) < .1 and abs(q1[1]-.02) < .1:
                continue
            p.skin(q0, q1, z-.1, CORETOP-1., tint=CREAM_, step=1., key=int(q0[0])+200)
        p.skin((-half, .02), (half, .02), z-.1, CORETOP-1, tint=CREAM_, key=207)
        p.floor_grid(house, CORETOP-1, 'concrete', '7d7a72', 3)
        p.parapet(house, CORETOP-1, .5, tint=CREAM_)
        p.solid(house, z, CORETOP-1)
        if p.lod < 2:
            zc = CORETOP-1
            p.box(-3, 2.4, 3, 6.4, zc, zc+2.4, 'plaster_old', mul(CREAM_, .8), skip='b', top=('concrete', '6f6c64'))
            for k in range(4):
                p.tank(-6+k*1.9 if k < 2 else 4+k*1.2, 2+1.2*(k % 2), zc, .85, 1.7, ('d8d6cc', 'b9b7ae', '2b2d2f', 'c9c5b8')[k], .5)
            if p.lod == 0:
                for x, h in ((-5, 5.5), (3.4, 7), (5.6, 4)):
                    p.tube([(x, 5, zc), (x, 5, zc+h)], .035, 'metal', '9a9ea0', 4)
                    for q in range(3):
                        p.tube([(x-.5, 5, zc+h-.3-q*.45), (x+.5, 5, zc+h-.3-q*.45)], .012, 'metal', '9a9ea0', 3)
    if p.lod == 2:
        return
    keep = poly.buffer(-1.3).difference(place.rect(m[0], m[1], 2*half+1.5, 22, ang))
    sh.prepare(keep)
    x0, y0, x1, y1 = poly.bounds
    cx, cy = poly.centroid.x, poly.centroid.y
    # heater rows follow each wing: march along the wing axes
    for (s0, s1) in ((v[-1], v[0]), (v[1], v[2]), (v[9], v[10]), (v[11], v[12])):
        L = hypot(s1[0]-s0[0], s1[1]-s0[1])
        w = degrees(atan2(s1[1]-s0[1], s1[0]-s0[0]))
        with p.at(*s0, z, w):
            c, s = p._m[-1][:2]
            for row in (1.9, 5.2):
                for k in range(int((L-1.6)/2.35)):
                    x = 1.6+k*2.35
                    e = (s0[0]+c*x-s*row, s0[1]+s*x+c*row)
                    if keep.contains(sh.Point(e)) and h01(p.seed, k, int(row), int(s0[0])) < .9:
                        if h01(p.seed, k, int(row), int(s0[1]), 7) < .12:
                            p.tank(x, row, 0, .7, 1.4, ('26282a', 'c8c4b6', 'a9adb0')[k % 3], .5)
                        else:
                            p.heater(x, row, 0, 180.)


for _n in TOWER:
    piece('b'+_n, _n+'th Block', ranges=(130, 380, 1800))(lambda p, lod, n=_n: tower(p, lod, n))


# --------------------------------------------------------------------------------------------- G: yellow deluxe blocks
YEL, YPALE = 'dba238', 'ebca82'
YWIN = dict(d=.16, frame='f0efe9', nx=1, nz=1, bar=.07, tilt=.55, curtain=(.45, '3d5a7a', '6f7f95', 'd8d2c0', '8f6f4a'),
            glass=('5f8088', '7296a0', '46626a', '87a5ad'))
# wear, seed, entrance floor above the pad, porch depth, floors under a stained ledge (Block 20 photo: above two floors)
YELLOW = {'18': (.15, 18, .15, 3.3, (1, 3)), '19': (.18, 19, .72, 2.9, (1, 3)), '20': (.22, 20, .52, 3.3, (2,))}


def yellow_wall(p, a, b, key, door=None, acs=True):
    """Pilasters 5.5 m apart with window bays set back between them (owner's photo, 2026): paired sliding windows over a
    paler panel, slim toilet bays, painted ledges and downpipes, rows of condensers on concrete blocks."""
    L, G, top = hypot(b[0]-a[0], b[1]-a[1]), p.lg+TH, p.top
    n = max(1, round((L-1.2)/5.5))
    g = L/n
    if p.lod == 2:
        return p.skin(a, b, -3, top+.7, tint=YEL, bays=(n, 4))
    led = [p.lg+(f+1)*TH-.12 for f in p.over]
    near_door = lambda x, r: door is not None and abs(x-door) < r
    bays = [((i+.5)*g, 1.45, 0) for i in range(n)]+[(i*g, .45, 1) for i in range(1, n) if h01(p.seed, key, i) < .62]
    D, holes, cells = .32, [], []
    for i, (c, w, small) in enumerate(bays):
        for f in range(4):
            if f == 0 and near_door(c, 3.4+w):
                continue
            z0, z1 = G+f*TH+.18, G+f*TH+(2.3 if not small else 2.25)
            holes.append(dict(x0=c-w, x1=c+w, z0=z0, z1=z1, d=D, kind='void'))
            cells.append((c, w, small, f, z0, z1, i))
    if p.lod:                                          # flat pale panels and glass at a distance
        p.skin(a, b, -3, top+.7, tint=YEL, key=key)
    else:
        p.skin(a, b, -3, top+.7, tint=YEL, holes=holes, tops=led, step=1.6, key=key)
    with p.along(a, b):
        for c, w, small, f, z0, z1, i in cells:
            zs = z0+(.82 if not small else 1.0)
            if p.lod:
                p.stripe(c-w, c+w, z0, zs, YPALE, .012, 'plaster')
                p.face([(c-w+.15, -.014, zs), (c+w-.15, -.014, zs), (c+w-.15, -.014, z1), (c-w+.15, -.014, z1)], 'glass', '566a72', a=int(254*h01(p.seed, key, i, f)))
                continue
            win = [dict(YWIN, x0=w+s*.72-.6, x1=w+s*.72+.6, z0=zs, z1=z1-.02, d=.1, grille=1 if f == 0 else 0, tilt=.12) for s in (-1, 1)] if not small else \
                  [dict(YWIN, x0=.13, x1=2*w-.13, z0=zs, z1=z1-.02, d=.1, nx=1, tilt=.3, curtain=None)]
            p.skin((c-w, D), (c+w, D), z0, z1, tint=YPALE, holes=win, step=3, key=key*50+i*5+f)
            p.box(c-w, c+w, D-.07, D, zs-.06, zs, 'plaster', mix(YPALE, ALGAE, .18), skip='new')
        for z in led:
            t = mix(YEL, ALGAE, .12+.25*p.wear)
            p.box(0, L, -.2, 0, z, z+.2, 'plaster', t, skip='n', top=('concrete', mix(YEL, ALGAE, .5)))
        if p.lod:
            return
        for i in range(1, n):
            x = i*g+.68
            if i % 3 == 1 and not near_door(x, 3.8):        # painted downpipe with its plinth block
                p.pipe(x, .3, top+.2, y=-.09, r=.07, tint=mul(YEL, .97))
                p.box(x-.2, x+.2, -.34, 0, -.3, .24, 'plaster', mix(YEL, ALGAE, .25), skip='nb')
            if h01(p.seed, key, i, 8) < .6:                  # refrigerant lines climbing to the upper floors
                u, z = i*g-.62, G+(1+int(3*h01(p.seed, key, i, 4)))*TH+.4
                p.box(u-.045, u+.045, -.05, 0, 1.3, z, 'plaster', mul(YEL, .94), skip='nb')
        if acs:
            z_ = lambda x: gz(p, x, -.5)
            for i, (c, w, small, *_) in enumerate(bays):
                if near_door(c, 5.6) or small:
                    continue
                m = 1+int(4*h01(p.seed, key, i, 6))
                for k in range(m if h01(p.seed, key, i, 5) < .75 else 0):      # on concrete blocks in the strip by the wall
                    x = c-1.5+k*1.02
                    zz = z_(x)
                    for u in (-.27, .27):
                        p.box(x+u-.14, x+u+.14, -.62, -.22, zz-.2, zz+.3, 'concrete', mix('a8a49a', ALGAE, .5*h01(i, k, 3)), skip='b')
                    p.ac(x, zz+.31, -.22)
                if h01(p.seed, key, i, 9) < .55:               # and bracketed to the pilaster, one above the other
                    for k in range(1+(h01(p.seed, key, i, 7) < .5)):
                        if c+2.3 < L:
                            p.ac(c+2.15, G+1.2+k*1.35, -.03)
        p.box(0, L, -.05, 0, -3, .1, 'concrete', mix(YEL, MUD, .6), skip='nb')


def yellow(p, lod, n):
    wear, seed, F1, deep, over = YELLOW[n]
    di = 0
    dress(p, seed, wear, 3., .15, 'plaster')
    poly = sh.orient_polygons(place.get('Block '+n)['poly'])
    E = edges(poly)
    p.lg, p.over = F1-TH, over             # the lower ground floor is under the level pad, so it is not seen
    YTOP = p.top = F1+4*TH
    with p.at(-p.origin[0], -p.origin[1]):
        for i, (a, b) in enumerate(E):
            L = hypot(b[0]-a[0], b[1]-a[1])
            yellow_wall(p, a, b, i*17+3, L/2 if i == di else None)
        p.floor_grid(poly, YTOP, 'concrete', '8a8780', 4, .2)
        p.parapet(poly, YTOP, .7, .2, YEL)
        p.solid(poly, -3, YTOP+.7)
        a, b = E[di]
        with p.along(a, b) as L:
            m = L/2
            # stair head room, tanks, condensers and pipe runs on the roof
            w = hypot(E[(di+1) % 4][1][0]-E[(di+1) % 4][0][0], E[(di+1) % 4][1][1]-E[(di+1) % 4][0][1])
            hr = rect2(m+6, .02, m+13, 6.5)
            for q in edges(hr):
                p.skin(*q, YTOP-.05, YTOP+3, tint=YEL, key=int(q[0][0])+9)
            p.floor_grid(hr, YTOP+3, 'concrete', '7d7a72')
            p.solid(hr, YTOP, YTOP+3)
            if lod < 2:
                for k in range(4):
                    p.tank(m+7.2+k*1.6, 3+(k % 2), YTOP+3, .7, 1.5)
                for k in range(6):
                    x = L*(.08+.14*k)+3*h01(seed, k)
                    p.tank(x, w*.35, YTOP, .75, 1.5, ('26282a', 'c8c4b6')[k % 2], .4)
                    p.box(x+3, x+5.2, w*.55, w*.55+1.4, YTOP, YTOP+1., 'metal', 'b5b6b2', skip='b')
            if lod == 0:
                for y in (w*.3, w*.7):
                    p.tube([(2, y, YTOP+.25), (L-2, y, YTOP+.25)], .07, 'metal', 'c9c6bc', 5)
                for k in range(int(L/7)):
                    if h01(seed, k, 55) < .6:
                        with p.at(3+k*7, w-1.2, YTOP):
                            p.ac(0, .05, 0)
            yellow_porch(p, n, m, F1, deep)


def yellow_porch(p, n, m, F1, d):
    """Porch almost level with the road: round columns, deep fascia with a tan board, polished floor and a green mat."""
    lod = p.lod
    x0, x1 = m-3.25, m+3.25
    z1 = F1+2.9
    fascia = 'd4922f'
    p.box(x0-.3, x1+.3, -d-.4, 0, z1, z1+1.05, 'plaster', fascia, skip='n', top=('concrete', '9a8f7a'))
    p.sign(f'BLOCK-{n}', m, -d-.5, z1+.66, 3.6, 1., bg='cfb099', fg='ffffff')
    p.box(x0-.2, x1+.2, -d-.2, 0, -2, F1, 'plaster', YEL, skip='nb', top=('granite', 'e6c6b2'))
    if lod == 2:
        return
    p.box(m-1.85, m+1.85, -d-.48, -d-.4, z1+.12, z1+1.2, 'paint', 'c0a088', skip='n')
    for x in (x0+.35, x1-.35):
        p.cyl(x, -d+.15, F1, z1, .3, 'plaster', YEL, 16, caps=False)
        p.solid(sh.Point(x, -d+.15).buffer(.3, 3), F1-.2, z1)
    # glazed doors, closed
    p.face([(m-2.4, -.03, F1), (m+2.4, -.03, F1), (m+2.4, -.03, F1+2.5), (m-2.4, -.03, F1+2.5)], 'glass', '46565a', a=200)
    if lod:
        approach(p, m-2.2, m+2.2, -d-.2, F1, tint='dcb6a2')
        return
    for k in range(7):
        x = m-2.4+.8*k
        p.box(x-.035, x+.035, -.1, -.03, F1, F1+2.5, 'metal', 'f0efe9', skip='nb')
    for z in (F1+.02, F1+2.1, F1+2.43):
        p.box(m-2.4, m+2.4, -.1, -.03, z, z+.07, 'metal', 'f0efe9', skip='n')
    p.face([(m-.7, -.6, F1+.012), (m+.7, -.6, F1+.012), (m+.7, -.12, F1+.012), (m-.7, -.12, F1+.012)], 'fabric', '2f6b45')
    approach(p, m-2.2, m+2.2, -d-.2, F1, tint='dcb6a2')
    p.walk([(x0-.2, -d-.2), (x1+.2, -d-.2), (x1+.2, 0), (x0-.2, 0)], F1)
    for x, s in ((x0-.15, 1), (x1+.15, -1)):
        p.rail([(x, -d-.1, F1), (x, -.1, F1)], 1., 'b9bcbd')
        pot(p, x+.55*s, -d+.9, F1, .26, 'a8322c')
    p.light(m, -2, z1-.1, 'tube', 'fff2dc', 1.)
    notice(p, m+2.85, -.02, F1+1.5, .7, .9)
    door_spot(p, n, m, -.75, F1)


for _n in YELLOW:
    piece('b'+_n, 'Block '+_n)(lambda p, lod, n=_n: yellow(p, lod, n))
