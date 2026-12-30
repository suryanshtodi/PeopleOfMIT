"""Tower blocks 14-17 and the yellow deluxe blocks 18-20. Shared helpers live in hostels.py."""
from functools import lru_cache
from math import tan as tan_
from hostels import *
from hostels import PATHS, _cross, _sub, _unit, contextmanager, lerp, rgb

CREAM_, STRIP, TAN, BAND, FRAME, SALMON = 'f0e6d6', 'f1dda9', 'e6b57c', 'e9bd22', '74463d', 'ba8674'
G0, TH, FLOORS = .75, 3.15, 12                          # ground floor, floor pitch
WINGTOP = G0+FLOORS*TH
CORETOP = WINGTOP+4.3
CURT = (.8, 'c9b98a', 'd2c69c', 'b8a878', 'c7bfa8', 'cdbf90', 'd6cdaa', 'bfae7c', '9a6a4a')
SLIDE = dict(d=.45, frame='dedfdb', nx=2, nz=1, bar=.05, curtain=CURT, glass=('49595f', '39474d', '5d6d70', '6e7c7b'))

# number: wear, base tan floors, dark bands (unwashed), seed, lift that brings the entrance level with its road.
# The owner's 2026 photos show all four clean. 14 and 15 are twins with a raised core; 16 and 17 have low piers and ribbon windows.
TOWER = {'14': (.10, 2, False, 14, 1.), '15': (.12, 2, False, 15, .7), '16': (.26, 2, False, 16, .15), '17': (.24, 3, False, 17, .4)}
LOW = ('16', '17')
ENTRY = {'16': 'S', '17': 'N'}          # wing joint with the real entrance under the hung slab (block16 photos; 17 is the mirror image, 6475)
# Pattern of one wing seen from its core outwards: (kind, width). Inner segment, then the set-back outer one.
INNER = [('S', 3.), ('R', 2.7), ('D', 7.4), ('V', 1.5)]
DEEP = 1.                               # how far the vent strips sit behind the window panels
OUTER = [('C', 3.1), ('S', 3.), ('R', 2.7), ('D', 7.4), ('R', 2.7), ('S', 3.)]
REAR_IN = [('B', 1.6), ('S', 3.), ('R', 2.7), ('D', 7.4)]
REAR_OUT = [('S', 3.), ('R', 2.7), ('D', 7.4), ('R', 2.4), ('S', 3.), ('B', 1.5)]


def band(p, x0, x1, y, z, tint, m0=None, m1=None, out=.36, h=.48):
    """Painted ledge ending at height z. m0, m1: mitre slope at each end, so that it folds round the corner; None is a square end."""
    u0, u1 = x0-out*(m0 or 0), x1+out*(m1 or 0)
    b, t = z-h, z
    top, low = mix(tint, ALGAE, .5), mul(tint, .7)
    p.face([(u0, y-out, b), (u1, y-out, b), (u1, y-out, t), (u0, y-out, t)], 'plaster_old', tint)
    p.face([(u0, y-out, t), (u1, y-out, t), (x1, y, t), (x0, y, t)], 'concrete', top)
    p.face([(x0, y, b), (x1, y, b), (u1, y-out, b), (u0, y-out, b)], 'plaster', low)
    if m0 is None:
        p.face([(x0, y, b), (x0, y-out, b), (x0, y-out, t), (x0, y, t)], 'plaster', tint)
    if m1 is None:
        p.face([(x1, y-out, b), (x1, y, b), (x1, y, t), (x1, y-out, t)], 'plaster', tint)


def mitre(p, q):
    return p.mitres.get((round(q[0], 2), round(q[1], 2)))


def strip(p, kind, x0, x1, base, bands, tan, lower, front, key, m0=None, m1=None):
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
            if kind == 'C' and front and f == 0 and p.entry == key//10:
                if lod < 2:                         # glass entrance under the hung slab
                    zd = p.sill = gz(p, x0+c, -1.6)+.15
                    o = dict(x0=.1, x1=w-.1, z0=zd, z1=zd+2.95, d=.45, kind='void')
                    base = min(base, zd-1.)
                    entry_front(p, x0+.1, x0+w-.1, zd)
                else:
                    continue
            elif kind == 'C' and front and f == 0:
                if lod < 2:
                    side_door(p, x0+c)
                    zd = p.sill
                    o = dict(x0=c-1., x1=c+1., z0=zd, z1=zd+2.4, d=.35, kind='door', glass='2b3436', frame='8d9294', nx=2, nz=1, bar=.06)
                    base = min(base, zd-1.)
                else:
                    continue
            elif kind == 'C':
                o = dict(x0=c-ww/2, x1=c+ww/2, z0=z+.95, z1=z+2.5, d=.4, frame='c4c8c6', nx=3, nz=1, bar=.05, lit=250, grille=.8, grille_tint='6f7675')
            else:
                o = dict(SLIDE, x0=c-ww/2, x1=c+ww/2, z0=z+.72, z1=z+2.52, grille=1 if f < 2 else .34,
                         grille_tint='2e3132' if f < 2 else 'e4e2da')
            holes.append(o)
        if kind in 'RV':
            if kind == 'R' and p.low and front and f == 0:
                shaft(p, x0, w)
                continue
            hw = .42 if kind == 'V' else .56
            holes.append(dict(x0=w/2-hw, x1=w/2+hw, z0=z+.32, z1=z+2.86, d=.1, kind='vent', panel='8b867a' if kind == 'V' else '6f5a48'))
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
            fx0, fx1 = cols[0]-ww/2-.13, cols[-1]+ww/2+.13
            fc = FRAME
            for f in range(0, FLOORS, 2):
                z0, z1 = G0+f*TH+.5, G0+(f+1)*TH+2.74
                if z1-1 < base or f+1 < lower:
                    continue
                p.frame(fx0, fx1, max(z0, base+.1), z1, .1, fc, .06)
                if kind == 'D' and lod == 0:
                    for g in (0, 1):
                        zz = G0+(f+g)*TH
                        for q in (.72, 1.6, 2.5):
                            p.stripe(cols[0]+ww/2+.05, cols[1]-ww/2-.05, zz+q, zz+q+.05, fc if q != 1.6 else mul(CREAM_, .8), .012)
                    p.box(fx0+.1, fx1-.1, -.05, 0, G0+(f+1)*TH-.05, G0+(f+1)*TH+.04, 'plaster', fc, skip='new')
        if lod < 2:                                 # thin dark red parapet line
            p.box(0, w, -.07, 0, WINGTOP+.66, WINGTOP+.78, 'plaster', '9c4038', skip='n' if lod == 0 else 'newtb')
        bc = mix(BAND, ALGAE, .75) if p.dark else BAND
        if lod < 2:
            for b in bands:                             # continuous yellow ledges over floors 4 and 8
                band(p, 0, w, y, b, mix(bc, ALGAE, p.wear*.5), m0, m1)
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


def shaft(p, x0, w):
    """Foot of a vent strip on 16 and 17: black shaft door with three condensers stacked on either side."""
    z = max(gz(p, x0+w/2, .4), G0-1.2)
    with p.at(x0, DEEP):
        p.face([(w/2-.46, -.02, z), (w/2+.46, -.02, z), (w/2+.46, -.02, z+2.35), (w/2-.46, -.02, z+2.35)], 'paint', '1d1f20')
        if p.lod == 1:
            for a, b in ((.1, .95), (w-.95, w-.1)):
                p.face([(a, -.3, z+.6), (b, -.3, z+.6), (b, -.3, z+2.9), (a, -.3, z+2.9)], 'metal', 'b9b8b0')
        if p.lod == 0:
            for x in (.52, w-.52):
                for k in range(3):
                    p.ac(x, z+.62+k*.88, -.02)
            p.box(w/2-.5, w/2+.5, -.06, 0, z+2.35, z+2.43, 'metal', '2a2c2d', skip='n')


def entry_front(p, x0, x1, z):
    """Dark tinted glass front with a double door in silver frames, one dark stone step (block16-entrance photos). No room behind."""
    y, t, H = .42, 2.2, 2.95
    m, d = x0+.42*(x1-x0), .82                             # door centre and half width
    panes = [(x0, m-d, 0, t), (m+d, x1, 0, t), (x0, m, t, H), (m, x1, t, H)]
    for a, b, lo, hi in panes:
        p.face([(a, y, z+lo), (b, y, z+lo), (b, y, z+hi), (a, y, z+hi)], 'glass', '242f31', a=254)
    p.face([(m-d, y+.03, z), (m+d, y+.03, z), (m+d, y+.03, z+t), (m-d, y+.03, z+t)], 'glow', '545f55', a=110)
    if p.lod:
        return
    for x in (x0+.03, m-d, m, m+d, x1-.03):
        p.box(x-.03, x+.03, y-.06, y, z, z+(t if x == m else H), 'metal', 'b4b8b9', skip='nb')
    for q in (z+t, z+H-.05):
        p.box(x0, x1, y-.06, y, q, q+.06, 'metal', 'b4b8b9', skip='new')
    p.box(x0, m-d, y-.04, y, z+1.1, z+1.14, 'metal', '8f9495', skip='nbew')
    for s in (-1, 1):                                      # D handles
        p.tube([(m+s*.1, y-.03, z+.85), (m+s*.1, y-.11, z+.9), (m+s*.1, y-.11, z+1.25), (m+s*.1, y-.03, z+1.3)], .014, 'metal', 'd9dcdd', 5)
    p.box(x0-.1, x1+.1, -1.15, y, z-1., z, 'granite_dark', '6a6a68', skip='nb')
    p.walk([(x0-.1, -1.15), (x1+.1, -1.15), (x1+.1, y), (x0-.1, y)], z)
    p.light((x0+x1)/2, -.5, z+2.8, 'tube', 'f2f6ff', .8)
    p.solid(rect2(x0, y-.05, x1, y+.2), z-.5, z+H)
    door_spot(p, p.number, m, -.45, z)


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
            strip(p, k, x, x+w*s, base, bands, p.tan, lower, front, key*10+i, None if i else mitre(p, a), mitre(p, b) if i == len(pat)-1 else None)
            x += w*s


def end_wall(p, a, b, key, col=None, base=-2., flood=False, service=0):
    """Blank end or return wall; col = centre of a column of small deep openings, one on every floor above the tan part (photo 5151)."""
    L = hypot(b[0]-a[0], b[1]-a[1])
    bands = (G0+4*TH, G0+8*TH)
    ztan, top = G0+p.tan*TH, WINGTOP+.75
    bc = mix(BAND, ALGAE, .75) if p.dark else BAND
    holes = [dict(x0=col-.44, x1=col+.44, z0=G0+f*TH+.72, z1=G0+f*TH+2.35, d=.75 if p.lod == 0 else .1, frame='c9c6ba', nx=1, nz=2, glass=('39454a', '4a575c', '2c3639'))
             for f in range(p.tan, FLOORS)] if col and p.lod < 2 else ()
    for z0, z1, tint in ((base, ztan, TAN), (ztan, top, CREAM_)):
        p.skin(a, b, z0, z1, tint=tint, holes=[o for o in holes if z0 < o['z0'] < z1], step=.9 if p.wear > .2 else 2, tops=[q for q in bands if z0 < q < z1], key=key*7)
    with p.along(a, b):
        for q in bands:
            if p.lod < 2:
                band(p, 0, L, 0, q, mix(bc, ALGAE, p.wear*.5), mitre(p, a), mitre(p, b))
            else:
                p.box(-.3, L+.3, -.3, 0, q-.48, q, 'plaster', bc, skip='ntb')
        if p.lod < 2:
            p.box(0, L, -.07, 0, WINGTOP+.66, WINGTOP+.78, 'plaster', '9c4038', skip='n' if p.lod == 0 else 'newtb')
        if service and p.lod < 2:                   # black service door beside the entrance
            x = L-2.1 if service > 0 else 2.1
            z = gz(p, x, -.6)+.12
            p.face([(x-.62, -.02, z), (x+.62, -.02, z), (x+.62, -.02, z+2.15), (x-.62, -.02, z+2.15)], 'paint', '1b1d1e')
            p.box(x-.8, x+.8, -.5, 0, z-1., z, 'concrete', mix('a08c78', ALGAE, .2), skip='nb')
            p.sign('3', x-.2, -.04, z+1.1, .3, .26, style='painted', fg='e9e6dc')
        if flood:                                   # end walls are washed from the roof at night (photo 5076)
            p.light(L*.5, -.6, WINGTOP+.9, 'flood', 'ffd89a', 1.)


def glass_tower(p, x, w, z1, z0=.2):
    """Bowed blue-green stair glazing between steel rings, in a cream pier frame."""
    seg = 5 if p.lod == 0 else 3 if p.lod == 1 else 2
    bow = .95
    pts = [(x-w/2+w*k/seg, -bow*(1-((2*k/seg-1)**2))) for k in range(seg+1)]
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
    for (ax, ay), (bx, by) in zip(pts, pts[1:]) if z0 < 1 else ():          # plinth under the glass
        p.face([(ax, ay+.1, -2.5), (bx, by+.1, -2.5), (bx, by+.1, z0), (ax, ay+.1, z0)], 'plaster', TAN)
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
    if z0 > 1:                                            # pale side frames of the hung bays (photo 6475)
        for sx in (-1, 1):
            q = x+sx*(w/2+.06)
            p.box(q-.09, q+.09, -.2, .1, z0-.2, z1, 'metal', 'd3d7d8', skip='ntb')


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
    x0, x1, y, top = 1.4, L-1.4, 1.1, WINGTOP-.25
    w = x1-x0
    holes = [dict(x0=.06, x1=w-.06, z0=G0+f*TH+1.05, z1=G0+f*TH+2.5, d=.45, frame='d5d8d6', nx=8, nz=2, bar=.05, lit=250, grille=.5, grille_tint='8b9291') for f in range(2, FLOORS)]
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
        def pier(q0, q1, key, zt=zc+.6):                   # tan lower storeys on 16 and 17
            for lo, hi, t in ((-2, G0+3*TH, TAN), (G0+3*TH, zt, CREAM_)) if p.low else ((-2, zt, CREAM_),):
                p.skin(q0, q1, lo, hi, tint=t, step=.8, key=key, tops=(G0+4*TH-.48,) if p.low and lo > 0 else ())
            if p.low and lod < 2 and zt > WINGTOP+1:
                with p.along(q0, q1) as L_:
                    band(p, 0, L_, 0, G0+4*TH, mix(BAND, ALGAE, p.wear*.5), 0, 0, .2)
        for i, c in enumerate(px):
            x0, x1 = c-pw/2, c+pw/2
            yb = lambda x: -d-bow*(1-((x-c)/(pw/2))**2)
            yg = yb(c-gw/2)
            for q0, q1 in ((x0, c-gw/2), (c+gw/2, x1)):
                pier((q0, yb(q0)), (q1, yb(q1)), i*5+int(q0))
            pier((x0, 1.), (x0, -d), i*5+50)
            pier((x1, -d), (x1, 1.), i*5+51)
            ns = 6 if lod == 0 else 3 if lod == 1 else 1
            xs = [c-gw/2+gw*k/ns for k in range(ns+1)]
            for q0, q1 in zip(xs, xs[1:]):
                p.skin((q0, yb(q0)), (q1, yb(q1)), gt, zc+.6, tint=CREAM_, step=2., key=i*5+52)
            zg = G0+TH-.25
            if p.low:
                for q0, q1 in zip(xs, xs[1:]):
                    p.skin((q0, yb(q0)), (q1, yb(q1)), -2, zg+.1, tint=TAN, step=1., key=i*5+53)
            with p.at(0, yg):
                glass_tower(p, c, gw, gt, zg if p.low else .2)
            cap = [(x0, -d), *((x, yb(x)) for x in xs), (x1, -d), (x1, 1.), (x0, 1.)]
            p.face([(*q, zc+.6) for q in cap], 'concrete', '9b978c')
            p.skin((x1, 1.), (x0, 1.), WINGTOP-.1, zc+.6, tint=CREAM_, key=i+90)
            p.solid(rect2(x0, -d-.5, x1, 1.), -2, zc)
            p.solid(rect2(c-gw/2, -d-1.35, c+gw/2, -d), -2, zc)
        # short links from the piers back to the wings
        ang = atan2(b[1]-a[1], b[0]-a[0])
        loc = [((q[0]-a[0])*cos(ang)+(q[1]-a[1])*sin(ang), -(q[0]-a[0])*sin(ang)+(q[1]-a[1])*cos(ang)) for q in ends]
        for q0, q1 in ((loc[0], (px[0]-pw/2, .9)), ((px[1]+pw/2, .9), loc[1])):
            if q1[0] > q0[0]+.05:
                pier(q0, q1, int(q0[0])+300, WINGTOP+.75)
        entrance(p, L, m, d, n)


def curved_canopy(p, L, m, d, n):
    """Bowed metal canopy of 14 and 15 that runs across both glass towers."""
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


def entrance(p, L, m, d, n):
    """Curved metal canopy joining the glass towers salmon walls, steps and glazed doors."""
    lod = p.lod
    if p.low:                                              # blank foot between the piers: a low plinth, barred windows, a service door
        hs = [dict(SLIDE, x0=x, x1=x+1.6, z0=G0+.72, z1=G0+2.4, d=.25, grille=1, grille_tint='2e3132') for x in (1.9, L-3.5)]
        p.skin((1.4, 0), (L-1.4, 0), -2, 5.3, tint=TAN, holes=hs+[dict(x0=m-.6, x1=m+.6, z0=.4, z1=2.6, d=.12, kind='door', glass='3a3d3e', frame='55595a', nx=1, nz=1)], step=1., key=8)
        if lod < 2:
            p.box(1.45, L-1.45, -d-.3, .1, -2, .38, 'concrete', mix('b3a894', ALGAE, .2), skip='nb', top=('concrete', '9b9384'))
        if lod == 0:
            p.walk([(1.45, -d-.3), (L-1.45, -d-.3), (L-1.45, 0), (1.45, 0)], .38)
            p.light(m, -.3, 3.2, 'wall', 'ffe2b0', .6)
        return
    curved_canopy(p, L, m, d, n)
    # ground floor behind the canopy
    x0, x1 = -1.2+2.6, L+1.2-2.6
    doorw = 3.2
    for a, b in ((0, m-doorw/2), (m+doorw/2, L)):
        p.skin((a, 0), (b, 0), -2, 5.3, 'plaster', p.porch, key=int(a)+3)
    p.skin((m-doorw/2, 0), (m+doorw/2, 0), G0+2.5, 5.3, 'plaster', p.porch, key=8)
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
    p.porch = SALMON if n == '14' else 'b25a4e'
    CREAM_, STRIP, TAN, BAND = ('f0e6d6', 'f1dda9', 'd2a475', 'd9a93c') if n == '14' else ('efe4ca', 'e3cda4', 'd0a071', 'd9a840') if n == '15' else ('efe4ca', 'e3cda4', 'd3ab7e', 'c39c4e')
    p.low, p.number = n in LOW, n
    p.entry = {'N': 1, 'S': 4}.get(ENTRY.get(n), 0)         # key of the wing whose corridor bay is the entrance
    p.tan, p.dark = tan, dark
    poly = sh.orient_polygons(place.get(f'{n}th Block')['poly'])
    v = [c[:2] for c in poly.exterior.coords][:-1]
    N = len(v)
    p.mitres = {}
    for i, q in enumerate(v):
        a, b = v[i-1], v[(i+1) % N]
        t = (atan2(b[1]-q[1], b[0]-q[0])-atan2(q[1]-a[1], q[0]-a[0])+pi) % (2*pi)-pi
        p.mitres[round(q[0], 2), round(q[1], 2)] = tan_(t/2)
    with p.at(-p.origin[0], -p.origin[1], lift):
        first = v[-1]
        # front, left to right as the outline runs anticlockwise
        wing(p, first, v[0], OUTER, True, True, 1)
        end_wall(p, v[0], v[1], 21, service=-(p.entry == 1))
        wing(p, v[1], v[2], INNER, True, True, 2)
        core(p, v[5], v[6], n, (v[2], v[9]))
        if p.low and lod < 2:                              # name board on the parapet of the wing left of the core
            with p.along(v[1], v[2]) as L:
                p.box(L-6.6, L-3.8, -.14, .02, WINGTOP-.24, WINGTOP+.54, 'metal', '6d5b43', skip='n')
                p.sign(f'BLOCK-{n}', L-5.2, -.15, WINGTOP+.15, 2.6, .7, bg='8a7458', fg='f2ead8')
        wing(p, v[9], v[10], INNER, False, True, 3)
        end_wall(p, v[10], v[11], 22, service=p.entry == 4)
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
                pv, nx = v[(i-1) % N], v[(i+2) % N]
                turn = lambda p0, p1, p2: (p1[0]-p0[0])*(p2[1]-p1[1])-(p1[1]-p0[1])*(p2[0]-p1[0])
                cap = lambda q0, q1: 5.5 < hypot(q1[0]-q0[0], q1[1]-q0[1]) < 12
                col = None
                if 2.4 < L < 3.9:                      # return beside an end cap: openings next to the inner corner
                    col = L-.54 if turn(a, b, nx) < 0 and cap(pv, a) else .54 if turn(pv, a, b) < 0 and cap(b, nx) else None
                end_wall(p, a, b, 60+i, col, flood=L > 6)
        tower_roof(p, poly, v)
        if not p.low:
            rear_head(p, v[15], v[16])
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


def rear_head(p, a, b):
    """Tank room flush with the rear wall of 14 and 15, open in two wide bays (owner's photo from FC2)."""
    z = WINGTOP
    with p.along(a, b) as L:
        m, w, h = L*.5, 4.7, 4.3
        P = [(m-w, 0), (m+w, 0), (m+w, 5.), (m-w, 5.)]
        for k, (q0, q1) in enumerate(zip(P, P[1:]+P[:1])):
            hs = [dict(x0=x, x1=x+3.9, z0=z+1.05, z1=z+2.35, d=.5, frame='6d6a62', nx=1, nz=1, glass='23282a') for x in (.5, 5.)] if not k else ()
            p.skin(q0, q1, z-.1, z+h, tint=CREAM_, holes=hs, step=1.4, key=610+k)
        r_ = rect2(m-w, 0, m+w, 5.)
        p.flat(r_, z+h-.3, 'concrete', '858177'); p.parapet(r_, z+h-.3, .3, .2, CREAM_)
        p.solid(r_, z, z+h)
        for x0, x1 in ((m-w-6., m-w), (m+w, m+w+3.)):     # lower rooms either side
            p.box(x0, x1, .8, 4.6, z, z+2.7, 'plaster_old', mul(CREAM_, .93), skip='b', top=('concrete', '7f7b70'))
            p.solid(rect2(x0, .8, x1, 4.6), z, z+2.7)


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
YEL, YPALE = 'dcb155', 'f3da98'
YWIN = dict(d=.16, frame='f0efe9', nx=1, nz=1, bar=.07, tilt=.55, curtain=(.45, '3d5a7a', '6f7f95', 'd8d2c0', '8f6f4a'),
            glass=('5f8088', '7296a0', '46626a', '87a5ad'))
# wear, seed, entrance floor above the pad, porch depth, floors under a stained ledge (Block 20 photo: above two floors)
# wear, seed, entrance floor, porch depth, ledge floors, condensers on the front and on the back, second plain porch on the back.
# Block 18: named entrance on the west side (2018 photo); photo 5290 is its east side with the flat porch and full condenser rows.
YELLOW = {'18': (.15, 18, .1, 3.3, (1, 3), .45, 1., True), '19': (.18, 19, .72, 2.9, (1, 3), .5, .3, False), '20': (.22, 20, .52, 3.3, (2,), .35, .2, False)}


def yellow_wall(p, a, b, key, door=None, acs=1.):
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
                p.stripe(c-w, c+w, z0, zs, YPALE if f else mix(YEL, YPALE, .4), .012, 'plaster')
                p.face([(c-w+.15, -.014, zs), (c+w-.15, -.014, zs), (c+w-.15, -.014, z1), (c-w+.15, -.014, z1)], 'glass', '566a72', a=int(254*h01(p.seed, key, i, f)))
                continue
            win = [dict(YWIN, x0=w+s*.72-.6, x1=w+s*.72+.6, z0=zs, z1=z1-.02, d=.1, grille=1 if f == 0 else 0, tilt=0) for s in (-1, 1)] if not small else \
                  [dict(YWIN, x0=.13, x1=2*w-.13, z0=zs, z1=z1-.02, d=.1, nx=1, tilt=.12, curtain=None)]
            p.skin((c-w, D), (c+w, D), z0, z1, tint=YPALE if f else mix(YEL, YPALE, .4), holes=win, step=3, key=key*50+i*5+f)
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
                m = 1+int((1.5+2.5*acs)*h01(p.seed, key, i, 6)+1.4*acs)
                for k in range(min(m, 4) if h01(p.seed, key, i, 5) < .97*acs else 0):      # on concrete blocks in the strip by the wall
                    x = c-1.5+k*1.02
                    zz = z_(x)
                    for u in (-.27, .27):
                        p.box(x+u-.14, x+u+.14, -.62, -.22, zz-.2, zz+.3, 'concrete', mix('a8a49a', ALGAE, .5*h01(i, k, 3)), skip='b')
                    p.ac(x, zz+.31, -.22)
                for u, q in ((c+2.15, 9), (c-2.3, 19)):         # and bracketed to the pilasters, one above the other
                    if h01(p.seed, key, i, q) < acs*(1. if q == 9 else .8) and .6 < u < L-.6:
                        for k in range(1+(h01(p.seed, key, i, q+1) < .25+.65*acs)):
                            p.ac(u, G+1.05+k*1.3, -.03)
                            for e in (-.3, .3):         # white angle brackets
                                p.box(u+e-.025, u+e+.025, -.44, 0, G+.95+k*1.3, G+1.+k*1.3, 'metal', 'd6d6d0', skip='n')
                            p.box(u+.5, u+.56, -.05, 0, G+1.2+k*1.3, G+3.1, 'plaster', mul(YEL, .94), skip='nb')
        p.box(0, L, -.05, 0, -3, .1, 'concrete', mix(YEL, MUD, .6), skip='nb')


def yellow(p, lod, n):
    wear, seed, F1, deep, over, ac0, ac1, back = YELLOW[n]
    di = 0
    dress(p, seed, wear, 3., .15, 'plaster')
    poly = sh.orient_polygons(place.get('Block '+n)['poly'])
    E = edges(poly)
    p.lg, p.over = F1-TH, over             # the lower ground floor is under the level pad, so it is not seen
    YTOP = p.top = F1+4*TH
    with p.at(-p.origin[0], -p.origin[1]):
        for i, (a, b) in enumerate(E):
            L = hypot(b[0]-a[0], b[1]-a[1])
            yellow_wall(p, a, b, i*17+3, L/2 if i == di or (back and i == 2) else None, (ac0, .3*ac0, ac1, .3*ac0)[i])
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
        if back:
            with p.along(*E[2]) as L:
                yellow_porch(p, n, L/2, F1, deep, False)


def yellow_porch(p, n, m, F1, d, named=True):
    """Porch almost level with the road: round columns, deep fascia with a tan board, polished floor and a green mat."""
    lod = p.lod
    x0, x1 = m-3.25, m+3.25
    z1 = F1+2.9
    fascia = mix(YEL, 'd4922f', .35)
    p.box(x0-.3, x1+.3, -d-.4, 0, z1, z1+1.05, 'plaster', fascia, skip='n', top=('concrete', '9a8f7a'))
    if named:
        p.sign(f'BLOCK-{n}', m, -d-.5, z1+.66, 3.6, 1., bg='cfb099', fg='ffffff')
    p.box(x0-.2, x1+.2, -d-.2, 0, -2, F1, 'plaster', YEL, skip='nb', top=('granite', 'e6c6b2'))
    if lod == 2:
        return
    if named:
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
    if named:
        door_spot(p, n, m, -.75, F1)


for _n in YELLOW:
    piece('b'+_n, 'Block '+_n)(lambda p, lod, n=_n: yellow(p, lod, n))


# --------------------------------------------------------------------------------------------- yards of the towers and yellow blocks
@lru_cache(maxsize=1)
def _paved():
    import roads
    v = roads.paving()
    near = v['asphalt'].buffer(2.1, quad_segs=3)            # carriageway and its footpath, not paved forecourts
    every = sh.union_all([v['asphalt'], *(g.intersection(near) for k, g in v.items() if k != 'asphalt' and hasattr(g, 'geom_type'))])
    sh.prepare(every)
    return every, sh.union_all([b['poly'] for b in place.B.values() if b['floors']])


def gap(p, x):
    """In a door frame: y of the paving edge and y of the building face at offset x along the front (both negative or zero)."""
    every, walls = _paved()
    at = lambda y: sh.Point(p.world((x, y, 0))[:2])
    ys = [-.25*k for k in range(-60, 121)]
    wall = next((y for y in reversed(ys) if walls.contains(at(y))), 0.)
    road = next((y for y in ys if y < wall-.5 and every.contains(at(y))), -30.)
    return road, wall


@contextmanager
def joint_frame(p, n):
    """Frame of the entrance joint of 16 or 17: origin in the inner corner, x along the outer wing, road at -y. 17 is mirrored.
    Yields the coordinates of the outer corner of the inner wing."""
    v = [c[:2] for c in sh.orient_polygons(place.get(n+'th Block')['poly']).exterior.coords][:-1]
    if ENTRY[n] == 'S':
        with p.along(v[11], v[12]):
            yield (0., -hypot(v[10][0]-v[11][0], v[10][1]-v[11][1]))
    else:
        with p.along(v[-1], v[0]) as L, p.at(L, 0.), p.mirror():
            yield (0., -hypot(v[1][0]-v[0][0], v[1][1]-v[0][1]))


def paint_on(p, q, mat, tint, lift):
    pave(p, q, mat, tint, lift=lift)
    PATHS.pop()


def hung_porch(p, n):
    """Entrance of 16 and 17: a kite-shaped metal slab on two round columns that run on above it as stubs with tie rods, the name board
    under it, parcel locker, black rail with cycles, motorbikes, striped red paving, bench and four clay pots (owner's photos)."""
    tag, grey, dark = 'b'+n, 'b3b7b8', '4a4d4f'
    every, _ = _paved()
    with joint_frame(p, n) as (_, yc):
        road = lambda x: next((-1.-.25*k for k in range(80) if every.contains(sh.Point(p.world((x, -1.-.25*k, 0))[:2]))), -9.)
        yb = max(road(1.4)+.3, -9.)
        A, B, C, D, E = (.02, yc+.02), (1.4, yb), (10.8, max(road(10.8)+1., yb+2.2)), (6.3, -.03), (.02, -.03)
        K, plan = (A, B, C, D, E), Polygon((A, B, C, D, E))
        z = max(gz(p, x, y) for x in (0., 4., 8.) for y in (-1., -5.))+3.25
        t = .35
        p.face([(*q, z+t-.03) for q in K], 'concrete', '8f918f')
        p.face([(*q, z) for q in K][::-1], 'metal', '9a9b99')
        for q0, q1 in ((A, B), (B, C), (C, D)):          # folded edge with panel joints
            with p.along(q0, q1) as L:
                p.face([(0, 0, z-.02), (L, 0, z-.02), (L, 0, z+t), (0, 0, z+t)], 'metal', 'b3babd')
                p.face([(0, 0, z+t), (L, 0, z+t), (L, .06, z+t), (0, .06, z+t)], 'metal', 'dfe2e3')
                for k in range(1, round(L/1.5)):
                    x = L*k/round(L/1.5)
                    p.face([(x-.008, -.004, z), (x+.008, -.004, z), (x+.008, -.004, z+t), (x-.008, -.004, z+t)], 'metal', '6d7275')
        c1, c2 = (2.1, yb+1.55), (7.9, (yb+C[1])/2+.6)
        seams = [((-1., c1[1]+k*1.9), (12., c1[1]+k*1.9-1.4+1.1*k)) for k in range(4)]+[((x, 1.), (x-2.2, -10.)) for x in (2.6, 4.7, 6.8, 9.)]
        for a, b in seams:                              # slanting joints of the underside panels
            g = LineString([a, b]).intersection(plan)
            if g.geom_type == 'LineString' and g.length > .4:
                (ax, ay), (bx, by) = g.coords[0], g.coords[-1]
                ln = hypot(bx-ax, by-ay)
                ox, oy = -(by-ay)/ln*.012, (bx-ax)/ln*.012
                p.face([(ax+ox, ay+oy, z-.004), (bx+ox, by+oy, z-.004), (bx-ox, by-oy, z-.004), (ax-ox, ay-oy, z-.004)], 'metal', dark)
        for (x, y), wx in ((c1, 3.4), (c2, 9.4)):
            g = gz(p, x, y)
            p.cyl(x, y, g-.2, z, .175, 'metal', grey, 14, caps=False)
            p.cyl(x, y, z-.72, z-.70, .18, 'metal', dark, 14, caps=False)
            p.cyl(x, y, z+t-.03, z+t+1.75, .16, 'metal', grey, 14)
            p.cyl(x, y, z+t-.03, z+t+.05, .24, 'metal', dark, 12)
            for w_ in (wx-1.2, wx+1.2):
                p.tube([(x, y, z+t+1.6), (w_, -.03, z+t+1.1)], .014, 'metal', 'cdd1d2', 4)
            p.solid(sh.Point(x, y).buffer(.2, 3), g-.2, z)
        w0, w1 = .12, 3.1                                # name board above the glass front
        p.box(w0, w1, -.72, -.62, z-.66, z, 'paint', 'e6dfd0', skip='t')
        p.sign(n+'th BLOCK', (w0+w1)/2, -.74, z-.33, 2.5, .4, style='letters', fg='7a4030')
        p.box(w0+.6, w1-.5, -.5, -.42, z-.1, z, 'metal', 'e9ecec', skip='t')
        g = gz(p, 3.2, -1.1)
        with p.at(3.45, -1., g):                          # parcel locker with our own colour panels
            p.box(-.4, .4, -.25, .25, 0, 1.95, 'paint', '23262b', skip='b', top=('wood', 'b59a74'))
            for k in range(7):
                c0, c = (('2f5d73', 'd98f3b'), ('7b3f61', '6fa3b5'), ('2f7f74', 'e0c25a'), ('365a8c', 'd9d4c8'))[k % 4]
                p.face([(-.37, -.256, .12+k*.255), (.37, -.256, .12+k*.255), (.37, -.256, .35+k*.255), (-.37, -.256, .35+k*.255)], 'paint', '2b2f3d')
                p.face([(-.34, -.26, .15+k*.255), (-.1, -.26, .15+k*.255), (-.04, -.26, .32+k*.255), (-.34, -.26, .32+k*.255)], 'paint', c0)
                p.face([(-.28, -.264, .18+k*.255), (-.17, -.264, .18+k*.255), (-.17, -.264, .29+k*.255), (-.28, -.264, .29+k*.255)], 'paint', c)
            p.solid(rect2(-.4, -.25, .4, .25), 0, 1.95)
        far = 21. if n == '16' else 15.
        q = [(-.4, road(-.4)+.1), *((x, road(x)+.1) for x in (3., 7., 11., 14., far)), (far, -1.2), (6., -.6), (0., -.05), (-.4, yc-.1)]
        if n != '16':                                   # the roads module paves the forecourt of 16
            pave(p, q, 'paver_red', 'c08478')
        for k in range(7):                              # yellow and black guide stripes to the door
            a, b = 1.1+k*.34, 2.5+k*.34
            paint_on(p, [(a, -2.6), (b, yb+.9), (b+.3, yb+.9), (a+.3, -2.6)], 'paint', 'b98d35' if k % 2 == 0 else '2f2c29', .043)
        paint_on(p, [(.7, -2.5), (2.9, -2.5), (2.9, -1.2), (.7, -1.2)], 'fabric', '2a2b2c', .05)
        rail = [(4.4, -1.5), (6.2, -2.3), (8.4, -3.3)]
        p.rail([(x, y, gz(p, x, y)) for x, y in rail], .92, '1f2122', bars=2)
        cycles(p, (4.6, -.75), (8.6, -2.55), 6, tag, 2, rail=False)
        scooters(p, (8.9, max(C[1]+.4, -4.4)), (12.6, max(road(12.6)+1.5, -4.4)), 4)
        cycles(p, (12.9, -2.6), (far-.4, -2.6), round((far-13.3)*1.6), tag+'-b', 2, rail=False)
        for k, (x, y) in enumerate(((.1, .75), (1., .6), (1.7, 1.), (2.7, .7))):
            y += road(x)
            if k == 0:                                  # light shrub among the palms
                p.lathe([(.16, gz(p, x, y)), (.26, gz(p, x, y)+.38), (.29, gz(p, x, y)+.45), (.2, gz(p, x, y)+.45)], 'plaster', 'b5714c', 9, x, y)
                fronds(p, x, y, gz(p, x, y)+.42, .7, 7, 7, .15, ('a9b77a', 'c2c99a', '93a865'))
                p.solid(sh.Point(x, y).buffer(.28, 2), gz(p, x, y)-.2, gz(p, x, y)+.6)
            else:
                potted_palm(p, x, y, gz(p, x, y), k, 1.1)
        bench(p, -3., yc-1.35, 0., tag+'-bench', '7a4a34')
        for x, y in ((3.2, -2.6), (7.4, -3.)):
            p.light(x, y, z-.08, 'tube', 'f4f6ff', .9)
        if n == '17':                                     # festival strings along the slab edge (6475)
            k = 0
            for q0, q1 in ((A, B), (B, C)):
                L = hypot(q1[0]-q0[0], q1[1]-q0[1])
                m = round(L*5.5)
                u = ((q1[0]-q0[0])/L, (q1[1]-q0[1])/L)
                for i in range(m):
                    f = L*(i+.5)/m
                    x, y = q0[0]+u[0]*f+u[1]*.03, q0[1]+u[1]*f-u[0]*.03
                    d = .2+.4*h01(k//2, 5); k += 1
                    p.face([(x-u[0]*.02, y-u[1]*.02, z-d), (x+u[0]*.02, y+u[1]*.02, z-d), (x+u[0]*.02, y+u[1]*.02, z), (x-u[0]*.02, y-u[1]*.02, z)], 'glow', 'f2c45a', a=200)
            p.light((B[0]+C[0])/2, (B[1]+C[1])/2, z-.2, 'string', 'ffc860', 1.)


def fronds(p, x, y, z, H, k, n=8, lean0=.35, tones=('86a94e', '9cbb5c', '749844')):
    """Arching palm fronds with separate leaflets from one crown."""
    for i in range(n):
        a = 2.4*i+k
        lean = lean0+.65*h01(k, i, 62)
        L, c, s_ = H*(.9+.35*h01(k, i, 63)), cos(a), sin(a)
        q = []                                          # spine rises and bends over
        for j in range(6):
            t = j/5
            u = L*lean*t*(.45+.55*t)*1.15
            q.append((x+c*u, y+s_*u, z+L*(1.25*t-.62*lean*t*t)))
        g = tones[(i+k) % 3]
        for j in range(1, 6):
            o, e = q[j-1], q[j]
            h = tuple((o[r_]+e[r_])/2 for r_ in range(3))
            for f0, f1, jj in ((o, h, j-.5), (h, e, j)):
                w = .34*L*sin(pi*min(1, .2+.78*jj/6))
                for sd in (1, -1):
                    tip = (f1[0]-s_*w*sd+c*w*.7, f1[1]+c*w*sd+s_*w*.7, f1[2]-.05-.12*jj/5)
                    f = [f0, f1, tip] if sd > 0 else [f1, f0, tip]
                    p.face(f, 'fabric', mul(g, .8+.05*jj)); p.face(f[::-1], 'fabric', mul(g, .62))


def potted_palm(p, x, y, z, k, size=.95):
    """Areca palm in a terracotta pot."""
    p.lathe([(.15, z), (.24, z+.4), (.27, z+.4), (.27, z+.47), (.2, z+.47)], 'plaster', ('b5653f', 'a95c3a', 'bd7048')[k % 3], 9, x, y)
    fronds(p, x, y, z+.42, size*(.85+.3*h01(k, 61)), k, 7)
    p.solid(sh.Point(x, y).buffer(.25, 2), z-.2, z+.6)


def side_yard(p, n):
    """What photo 6475 shows between the core and the north porch: pale square pavers, a young palm in a square kerb, condensers
    in the shaft, cycles under the windows, and potted arecas on the pavement opposite."""
    v = [c[:2] for c in sh.orient_polygons(place.get(n+'th Block')['poly']).exterior.coords][:-1]
    every, walls = _paved()
    with p.along(v[1], v[2]) as L:
        at = lambda x, y: sh.Point(p.world((x, y, 0))[:2])
        ys = [-1.-.25*j for j in range(140)]
        near = lambda x: next((y for y in ys if every.contains(at(x, y))), -6.)
        far = lambda x: next((y for y in ys if y < near(x)-2 and not every.contains(at(x, y))), None)
        xs = [L*k/6 for k in range(3, 8)]
        pave(p, [(x, near(x)-.15) for x in xs]+[(xs[-1], -.05), (xs[0], -.05)], 'paver_grey', 'eee6d6')
        x, y = .83*L, max(near(.83*L)+1.3, -4.6)
        z = gz(p, x, y)
        for a in range(4):
            with p.at(x, y, z, 90*a):
                p.box(-.62, .62, -.62, -.5, -.2, .14, 'concrete', 'b9b2a2', skip='b')
        p.face([(x-.5, y-.5, z+.06), (x+.5, y-.5, z+.06), (x+.5, y+.5, z+.06), (x-.5, y+.5, z+.06)], 'concrete', '5b4636')
        p.tube([(x, y, z), (x+.05, y+.02, z+.8), (x-.02, y, z+1.55)], .04, 'plaster', '6d5a45', 6)
        fronds(p, x-.02, y, z+1.5, 1.05, 3, 6, .75, ('a8b53f', '94a83a', 'b7c04a'))
        p.solid(rect2(x-.62, y-.62, x+.62, y+.62), z-.2, z+.14)
        row = [p.world((q*L, -1.5, 0))[:2] for q in (.3, .56)]
        for k in range(3, 19):
            x = -5.+k*1.05
            y = far(x)
            if y:
                potted_palm(p, x, y+.55, gz(p, x, y+.55), k)
    cycles(p, *row, 7, f'b{n}-d', 1, rail=False)


def tower_yard(n, seed):
    e, n_, d = DOORS[n]
    tag = 'b'+n

    @yard(tag+'-yard', (round(e+6*cos(radians(d)), 2), round(n_+6*sin(radians(d)), 2)), seed, ranges=(170,), coat='plaster', wear=.15)
    def fn(p):
        spots = {}
        with out_frame(p, n):
            y0, _ = gap(p, 0.)
            pave(p, [(-3.4, y0-.2), (3.4, y0-.2), (3.1, -1.2), (-3.1, -1.2)], 'paver_red', 'dcc2b6')
            side = n == '17'
            xb = 15.4 if side else -11.
            yb, wb = gap(p, xb)
            booth(p, xb, max(yb+1.1, (yb+wb)/2) if wb-yb < 6 else yb+1.6, 0., 'SECURITY')
            for i, x in enumerate((-17., -21.5, 16. if not side else 25.5, 21.)):   # benches on the lawn, backs to the wall
                yr, yw = gap(p, x)
                if yw-yr > 4.2 and not (side and x < 0):
                    bench(p, x, yw-2.1, 0., f'{tag}-bench-{i+1}', '5d7a62' if i % 2 else '7b5a45')
            yr, yw = gap(p, 12.8)
            litter(p, 12.8, yr+.8)
            # scooters on a paved bay by the kerb, cycles in a rack behind the other side
            a, b = 5.4, 11.6
            ya, yb_ = gap(p, a)[0], gap(p, b)[0]
            pave(p, [(a-.3, ya+.05), (b+.3, yb_+.05), (b+.3, yb_+2.1), (a-.3, ya+2.1)], 'paver_grey', 'd2cabd')
            spots['s'] = [p.world((a, ya+1.05, 0))[:2], p.world((b, yb_+1.05, 0))[:2]]
            if n != '16' and not side:
                yr, yw = gap(p, -15.5)
                spots['c'] = [p.world((x, gap(p, x)[0]+1.3, 0))[:2] for x in (-19., -13.4)]
            if n == '14':
                x = 15.
                yr = gap(p, x)[0]
                z = gz(p, x, yr+.5)
                p.tube([(x, yr+.5, z-.2), (x, yr+.5, z+2.5)], .035, 'metal', '6b5a4c', 6)
                p.box(x-.75, x+.75, yr+.42, yr+.46, z+1.75, z+2.65, 'metal', '7a4526', skip='')
                p.sign('NO ENTRY', x, yr+.41, z+2.32, 1.2, .3, sub='FOR VEHICLES', bg='7a4526', fg='f3eee2')
        scooters(p, *spots['s'], 7)
        if 'c' in spots:
            cycles(p, *spots['c'], 9, tag, 3)
        if n in ENTRY:
            hung_porch(p, n)
        if n == '17':
            side_yard(p, n)


for _n, _s in (('14', 114), ('15', 115), ('16', 116), ('17', 117)):
    tower_yard(_n, _s)


def yellow_yard(n, seed):
    e, n_, d = DOORS[n]
    tag = 'b'+n

    @yard(tag+'-yard', (round(e+3*cos(radians(d)), 2), round(n_+3*sin(radians(d)), 2)), seed, ranges=(170,), coat='plaster', wear=.3)
    def fn(p):
        """Rusty green chain-link along the road, a way in at each porch, cycles against the wall; Block 18's east side from photo 5290."""
        E = edges(sh.orient_polygons(place.get('Block '+n)['poly']))
        for side in (0, 2) if YELLOW[n][7] else (0,):
            yellow_side(p, n, tag if side == 0 else tag+'-e', E[side], side == 2)


def yellow_side(p, n, tag, edge, photo):
    with p.along(*edge) as L, p.at(L/2, 0.):
        half = L/2
        y0, _ = gap(p, 0.)
        pave(p, [(-3.4, y0-.1), (3.4, y0-.1), (3.4, -2.6), (-3.4, -2.6)], 'concrete', 'a39d90')
        lines = []
        for s in (-1, 1):
            q, x = [], 4.4
            while x < half-1.:
                yr, yw = gap(p, s*x)
                if yw-yr > 1.5:
                    q.append(p.world((s*x, max(yr+.45, -7.), 0))[:2])
                x += 5.4
            lines.append(q if s > 0 else q[::-1])
        litter(p, 4.2, -2.2)
        pot(p, -4.1, -2.1, gz(p, -4.1, -2.1), .3, 'a8322c')
        if photo:                                    # lawn, dirt strip, manhole slabs and lady palms
            for s in (-1, 1):
                xs = [s*(4.2+k*4.) for k in range(12) if 4.2+k*4. < half]
                for u0, u1 in zip(xs, xs[1:]):
                    u0, u1 = sorted((u0, u1))
                    w0, w1 = (max(gap(p, u)[0]+.7, -3.6) for u in (u0, u1))
                    paint_on(p, [(u0, w0), (u1, w1), (u1, -1.05), (u0, -1.05)], 'grass', 'fbeec2', .03)
                    paint_on(p, [(u0, -1.05), (u1, -1.05), (u1, -.02), (u0, -.02)], 'forest_floor', 'a49a86', .03)
            for x in (-22., -9.5, 12.):
                paint_on(p, [(x, -2.7), (x+1.3, -2.7), (x+1.3, -1.7), (x, -1.7)], 'concrete', '8d8777', .055)
            for k, x in enumerate((-31., -23.5, -17., -11.5, -6.6, 7.6, 15.5, 27.)):
                lady_palm(p, x, max(gap(p, x)[0]+.05, -7.4), k)
        c = [p.world((x, -.75 if not photo else -1.7, 0))[:2] for x in ((9.4, 14.6) if not photo else (-19.5, -14.5))]
    for q in lines:
        low_fence(p, q)
    cycles(p, *c, 6, tag, 2, rail=not photo)


def lady_palm(p, x, y, k):
    """Dense clump of lady palms: thin canes hidden by dark fans of narrow drooping leaflets, from the knee to head height."""
    z = gz(p, x, y)
    tones = ('55803c', '659247', '49722f', '78a354')
    for i in range(12):
        a, d = 2.4*i+k, .06+.36*h01(k, i, 1)
        h = .75+1.05*h01(k, i, 2)
        cx, cy, ux, uy = x+d*cos(a), y+d*sin(a), cos(a), sin(a)
        p.tube([(cx, cy, z-.05), (cx+ux*.14*h, cy+uy*.14*h, z+h)], .011, 'fabric', '4d5230', 3)
        for f in range(4):
            b, u = a+(f*2.4-1.)*.9, h*(1.02-.24*f)
            c0 = (cx+ux*.14*u+.2*cos(b), cy+uy*.14*u+.2*sin(b), z+u+.06)
            g = tones[(i+2*f+k) % 4]
            for j in range(8):
                t = b+(j-3.5)*.6
                L = .44-.03*abs(j-3.5)+.07*h01(k, i, f, j)
                e = (c0[0]+L*cos(t), c0[1]+L*sin(t), c0[2]-.12-.16*h01(k, i, f, j+9))
                m = (c0[0]+.5*L*cos(t), c0[1]+.5*L*sin(t), c0[2]+.05)
                n = (-sin(t)*.032, cos(t)*.032)
                l, q = (m[0]+n[0], m[1]+n[1], m[2]), (m[0]-n[0], m[1]-n[1], m[2])
                for tri in ((c0, q, l), (l, q, e)):
                    p.face(list(tri), 'fabric', g); p.face(list(tri)[::-1], 'fabric', mul(g, .72))
    p.solid(sh.Point(x, y).buffer(.45, 2), z-.2, z+1.3)


def low_fence(p, pts, h=1.25):
    """Waist-high chain-link between green posts under a rusted angle-iron rail."""
    for a, b in zip(pts, pts[1:]):
        with p.along(a, b) as L:
            n = max(1, round(L/1.8))
            for k in range(n):
                x0, x1 = L*k/n, L*(k+1)/n
                z0, z1 = gz(p, x0, 0), gz(p, x1, 0)
                for s in (1, -1):
                    p.face([(x0, -.002*s, z0+.05), (x1, -.002*s, z1+.05), (x1, -.002*s, z1+h), (x0, -.002*s, z0+h)][::s], 'mesh', '6f7a6d')
                p.box(x0-.03, x0+.03, -.03, .03, z0-.1, z0+h+.03, 'metal', '3f7d68', skip='b')
                slab(p, [(x0, z0+h-.03), (x1, z1+h-.03), (x1, z1+h+.03), (x0, z0+h+.03)], -.03, .03, 'metal', mix('a8753c', '3f7d68', .5*h01(p.seed, k, int(a[0]))), ends=True)
            p.box(L-.03, L+.03, -.03, .03, gz(p, L, 0)-.1, gz(p, L, 0)+h+.03, 'metal', '3f7d68', skip='b')
            p.block(rect2(0, -.08, L, .08), min(gz(p, 0, 0), gz(p, L, 0))-.3, max(gz(p, 0, 0), gz(p, L, 0))+h)


for _n, _s in (('18', 218), ('19', 219), ('20', 220)):
    yellow_yard(_n, _s)
