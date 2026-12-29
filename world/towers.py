"""Tower blocks 14-17 and the yellow deluxe blocks 18-20. Shared helpers live in hostels.py."""
from hostels import *
from hostels import _cross, _sub, _unit, lerp, register, rgb

DONE = set()
CREAM_, STRIP, TAN, BAND, FRAME, SALMON = 'f0e6d6', 'f1dda9', 'e6b57c', 'e9bd22', 'c4604a', 'ba8674'
G0, TH, FLOORS = .75, 3.15, 12                          # ground floor, floor pitch
WINGTOP = G0+FLOORS*TH
CORETOP = WINGTOP+4.3
CURT = (.8, 'c9b98a', 'd2c69c', 'b8a878', 'c7bfa8', '9a6a4a')
SLIDE = dict(d=.3, frame='d9dad6', nx=2, nz=1, bar=.05, curtain=CURT, glass=('49595f', '39474d', '5d6d70', '6e7c7b'))

# number: wear, base tan floors, dark bands (unwashed), seed
TOWER = {'14': (.10, 2, False, 14), '15': (.42, 2, True, 15), '16': (.3, 2, False, 16), '17': (.38, 3, True, 17)}
# Pattern of one wing seen from its core outwards: (kind, width). Inner segment, then the set-back outer one.
INNER = [('S', 3.), ('R', 2.7), ('D', 7.4), ('V', 1.5)]
OUTER = [('C', 3.1), ('S', 3.), ('R', 2.7), ('D', 7.4), ('R', 2.7), ('S', 3.)]
REAR_IN = [('B', 1.6), ('S', 3.), ('R', 2.7), ('D', 7.4)]
REAR_OUT = [('S', 3.), ('R', 2.7), ('D', 7.4), ('R', 2.4), ('S', 3.), ('B', 1.5)]


def strip(p, kind, x0, x1, base, bands, tan, lower, front, key):
    """One vertical bay of a wing between x0 and x1 of the current wall frame, all twelve floors."""
    w, lod = x1-x0, p.lod
    y = .55 if kind == 'R' else 0.
    body = STRIP if kind == 'R' else CREAM_
    ztan = G0+tan*TH
    cols = {'S': [w/2], 'D': [w/2-1.95, w/2+1.95], 'C': [w/2]}.get(kind, [])
    ww = 2.2 if kind == 'C' else 1.75
    holes = []
    for f in range(lower, FLOORS):
        z = G0+f*TH
        for c in cols:
            if kind == 'C':
                o = dict(x0=c-ww/2, x1=c+ww/2, z0=z+.95, z1=z+2.5, d=.12, frame='a9b0b2', nx=3, nz=2, bar=.05, glass=('5a686d', '49565b', '6d7a7e'))
            else:
                o = dict(SLIDE, x0=c-ww/2, x1=c+ww/2, z0=z+.72, z1=z+2.52, grille=1 if f < 2 else .34,
                         grille_tint='2e3132' if f < 2 else 'e4e2da')
            holes.append(o)
        if kind in 'RV':
            holes.append(dict(x0=w/2-.42, x1=w/2+.42, z0=z+.45, z1=z+2.8, d=.1, kind='vent'))
    holes = [o for o in holes if o['z1'] > base+.4]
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
            fx0, fx1 = cols[0]-ww/2-.22, cols[-1]+ww/2+.22
            fc = FRAME if not p.wear > .35 else '8e3a34'
            for f in range(0, FLOORS, 2):
                z0, z1 = G0+f*TH+.5, G0+(f+1)*TH+2.74
                if z1-1 < base or f+1 < lower:
                    continue
                p.frame(fx0, fx1, max(z0, base+.1), z1, .13, fc, .05)
                if kind == 'D' and lod == 0:
                    for g in (0, 1):
                        zz = G0+(f+g)*TH
                        for q in (.72, 1.6, 2.5):
                            p.stripe(cols[0]+ww/2+.05, cols[1]-ww/2-.05, zz+q, zz+q+.05, fc if q != 1.6 else mul(CREAM_, .8), .012)
                    p.stripe(fx0+.13, fx1-.13, G0+(f+1)*TH-.05, G0+(f+1)*TH+.05, fc, .03)
        bc = mix(BAND, ALGAE, .75) if p.dark else BAND
        if lod < 2:
            for b in bands:                             # continuous yellow ledges over floors 4 and 8
                p.box(0, w, y-.28, y, b-.42, b, 'plaster_old', mix(bc, ALGAE, p.wear*.5), skip='n', top=('concrete', mix(bc, ALGAE, .6)))
        else:
            for b in bands:
                p.face([(0, y-.25, b-.42), (w, y-.25, b-.42), (w, y-.25, b), (0, y-.25, b)], 'plaster', bc)
        if lod == 0:
            if kind == 'V':
                p.pipe(w-.2, base, WINGTOP, y=-.09, r=.06, tint='b9b6ac')
            for f in range(max(lower, 0), FLOORS):       # condensers on ledges in the recessed strips
                if kind == 'R' and h01(p.seed, key, int(x0), f, 5) < (.55 if not front else .22):
                    p.box(.15, .95, y-.5, y, G0+f*TH+.28, G0+f*TH+.34, 'concrete', 'a39f94', skip='n')
                    p.ac(.55, G0+f*TH+.36, y-.02)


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
    """Blank end or return wall; slot = (x0, x1) gives the recessed column of small openings."""
    L = hypot(b[0]-a[0], b[1]-a[1])
    bands = (G0+4*TH, G0+8*TH)
    holes = []
    if slot:
        holes = [dict(x0=slot[0], x1=slot[1], z0=G0+f*TH+.9, z1=G0+f*TH+2.5, d=.5, frame='8f8f8a', nx=1, nz=2, glass=('2f3a3e', '3d494c')) for f in range(FLOORS)]
    ztan = G0+p.tan*TH
    for z0, z1, tint in ((base, ztan, TAN), (ztan, WINGTOP+.75, CREAM_)):
        p.skin(a, b, z0, z1, tint=tint, holes=[o for o in holes if z0 < o['z0'] < z1], step=.9 if p.wear > .2 else 2, tops=[q for q in bands if z0 < q < z1], key=key)
    bc = mix(BAND, ALGAE, .75) if p.dark else BAND
    with p.along(a, b):
        for q in bands:
            p.box(0, L, -.28, 0, q-.42, q, 'plaster_old', mix(bc, ALGAE, p.wear*.5), skip='n' if p.lod < 2 else 'ntb')
        if sign:
            p.sign(sign, L*.3, -.08, 5., 3., .8, bg='765130', fg='f2ead8')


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


def core(p, a, b, n):
    """Front of the core in the frame of the centre line: x along the front, piers project towards -y."""
    lod = p.lod
    with p.along(a, b) as L:
        pw, px, d = 5.2, (-1.2, L+1.2), 2.3               # pier width, pier centres (outside the recessed panel), projection
        zc = CORETOP
        # recessed middle panel with its single column of windows
        m = L/2
        holes = [dict(x0=m-1.15, x1=m+1.15, z0=G0+f*TH+.85, z1=G0+f*TH+2.45, d=.15, frame='b8bdbd', nx=3, nz=2, bar=.05, glass=('4d5b60', '5e6c70', '39464b')) for f in range(2, FLOORS)]
        for x0, x1, y in ((0, m-1.9, 0.), (m-1.9, m+1.9, .5), (m+1.9, L, 0.)):
            mid = y > 0
            top = WINGTOP-.9 if mid else zc-1.
            p.skin((x0, y), (x1, y), 5.2, top, tint=CREAM_ if not mid else 'f1e2c6', holes=[dict(o, x0=o['x0']-x0, x1=o['x1']-x0) for o in holes] if mid else (), step=1., key=int(x0*9)+77)
        if lod < 2:
            for x, s in ((m-1.9, 0), (m+1.9, 1)):
                q = [(x, 0, 5.2), (x, .5, 5.2), (x, .5, WINGTOP-.9), (x, 0, WINGTOP-.9)]
                p.face(q if not s else q[::-1], 'plaster', mul(CREAM_, .85))
            p.face([(m-1.9, .5, WINGTOP-.9), (m+1.9, .5, WINGTOP-.9), (m+1.9, 0, WINGTOP-.9), (m-1.9, 0, WINGTOP-.9)], 'plaster', mul(CREAM_, .6))
        p.skin((m-1.9, 0), (m+1.9, 0), WINGTOP-.9, zc-1., tint=CREAM_, step=1.)
        p.sign(f'BLOCK-{n}', m, -.03, zc-3.1, 3., .5, style='letters', fg='7d3b2a')
        # two piers wrapping the glass
        gw = 3.5
        for i, c in enumerate(px):
            x0, x1 = c-pw/2, c+pw/2
            for q0, q1 in ((x0, c-gw/2), (c+gw/2, x1)):
                p.skin((q0, -d), (q1, -d), -2, zc+.6, tint=CREAM_, step=.8, key=i*5+int(q0))
            p.skin((x0, 1.), (x0, -d), -2, zc+.6, tint=CREAM_, step=.9, key=i*5+50)
            p.skin((x1, -d), (x1, 1.), -2, zc+.6, tint=CREAM_, step=.9, key=i*5+51)
            p.skin((c-gw/2, -d), (c+gw/2, -d), WINGTOP+2.2, zc+.6, tint=CREAM_, step=.9, key=i*5+52)
            with p.at(0, -d):
                glass_tower(p, c, gw, WINGTOP+2.2)
            p.face([(x0, -d, zc+.6), (x1, -d, zc+.6), (x1, 1., zc+.6), (x0, 1., zc+.6)], 'concrete', '9b978c')
            p.skin((x1, 1.), (x0, 1.), WINGTOP, zc+.6, tint=CREAM_, key=i+90)
            p.solid(rect2(x0, -d-(.8 if lod == 0 else 0), x1, 1.), -2, zc)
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
        p.wear, w0 = 0, p.wear
        p.wear = w0
    p.skin((m-doorw/2, 0), (m+doorw/2, 0), G0+2.5, 5.3, 'plaster', SALMON, key=8)
    openable = n == '16' and lod == 0
    if not openable:
        p.face([(m-doorw/2, .1, G0), (m+doorw/2, .1, G0), (m+doorw/2, .1, G0+2.5), (m-doorw/2, .1, G0+2.5)], 'glass', '3d4a4c')
    if lod == 0:
        for k in range(5):
            x = m-doorw/2+doorw*k/4
            if not (openable and k in (2,)):
                p.box(x-.035, x+.035, .02, .1, G0, G0+2.5, 'metal', 'c9cdce', skip='tb')
        p.box(m-doorw/2, m+doorw/2, .02, .1, G0+2.42, G0+2.5, 'metal', 'c9cdce')
    # landing, steps, ramp
    yb = -d-.7
    p.box(x0-.1, x1+.1, yb, .3, -2, G0, 'granite', 'e8cbbb', skip='nb', top=('granite', 'e2b9a4'))
    if lod < 2:
        with p.at(m, yb, 0):
            p.stairs(-2.6, 2.6, -1.5, 0, 5, .15, .3, tint='dcae98')
        if lod == 0:
            p.walk([(x0, yb), (x1, yb), (x1, .1), (x0, .1)], G0)
            for x in (m-2.6, m, m+2.6):
                p.rail([(x, yb-1.5, 0), (x, yb, G0)], .9, 'c4c8ca', collide=False)
            p.rail([(x0, yb+.08, G0), (m-2.6, yb+.08, G0)], .9, 'c4c8ca')
            # ramp along the front of the right pier
            p.box(m+2.7, x1, yb+.02, yb+.12, 0, G0, 'concrete', 'c9b8a6', skip='b')
            for k, x in enumerate((m-3.6, m+3.6)):
                pot(p, x, yb+.6, G0, .24)
            p.light(m-2, -1.2, 4., 'tube', 'fff2dc', 1.); p.light(m+2, -1.2, 4., 'tube', 'fff2dc', 1.)
            door_spot(p, n, m, -.85, G0)


def tower(p, lod, n):
    wear, tan, dark, seed = TOWER[n]
    dress(p, seed, wear, 5., .2)
    p.tan, p.dark = tan, dark
    poly = sh.orient_polygons(place.get(f'{n}th Block')['poly'])
    v = [c[:2] for c in poly.exterior.coords][:-1]
    N = len(v)
    with p.at(-p.origin[0], -p.origin[1]):
        first = v[-1]
        # front, left to right as the outline runs anticlockwise
        wing(p, first, v[0], OUTER, True, True, 1)
        end_wall(p, v[0], v[1], 21, sign=None)
        wing(p, v[1], v[2], INNER, True, True, 2)
        core(p, v[5], v[6], n)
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
                wing(p, a, b, [('S', 3.), ('R', 2.7), ('D', 7.4), ('V', 1.4), ('C', 3.1), ('S', 3.), ('R', 2.7), ('D', 7.4)], False, False, 40+i)
            elif L > 12:
                wing(p, a, b, REAR_OUT, h01(seed, i) < .5, False, 40+i)
            else:
                end_wall(p, a, b, 60+i, slot=(L*.3, L*.3+.9) if L > 5.5 else None, sign=f'BLOCK-{n}' if L > 6 and i > 13 else None)
        tower_roof(p, poly, v)
        p.solid(poly, -2, WINGTOP+.75)


def tower_roof(p, poly, v):
    """Wing roofs with rows of solar heaters and tanks, and the raised core house with masts."""
    z = WINGTOP
    a, b = v[5], v[6]
    ang = degrees(atan2(b[1]-a[1], b[0]-a[0]))
    m = ((a[0]+b[0])/2, (a[1]+b[1])/2)
    p.floor_grid(poly, z, 'concrete', '85827a', 4, .2)
    p.parapet(poly, z, .75, tint=CREAM_)
    with p.at(*m, 0, ang):
        half = hypot(b[0]-a[0], b[1]-a[1])/2+3.6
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
                            p.heater(x, row, 0, 180. if True else 0)
        if p.lod == 0:
            p.along(s0, s1)


for _n in TOWER:
    piece('b'+_n, _n+'th Block', ranges=(130, 380, 1800))(lambda p, lod, n=_n: tower(p, lod, n))
    DONE.add('b'+_n)

ROUGH = [('b18', 'Block 18', '18', 3.15, 5, 'de9f40', (0, 1, .5)), ('b19', 'Block 19', '19', 3.15, 5, 'de9f40', (0, 1, .5)),
         ('b20', 'Block 20', '20', 3.15, 5, 'de9f40', (0, 1, .5))]
register(ROUGH, DONE)
