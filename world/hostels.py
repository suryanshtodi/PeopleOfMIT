"""Hostel blocks 1-13, 21, 22 and 23, plus the hostel kit that towers.py shares.

Facts come from the 2026 hostel brief. Guesses are marked GUESS where they are made.
"""
from array import array
from contextlib import contextmanager
from math import atan2, ceil, cos, degrees, exp, hypot, pi, radians, sin, sqrt
import shapely as sh
from shapely.geometry import LineString, Polygon, box as rect2
from build import piece
from kit import GROUP, LAYER, Piece, _cross, _sub, _unit, lerp, rgb
import place

OFF, RED, MAROON, TILE = 'ddd8cb', '7d382e', '7a1f1f', 'dcc8bc'          # clay_tile, brick, wood... carry their own colour
ALGAE, MUD, TIMBER = (62, 64, 56), (150, 104, 74), '6b4a3a'


def h01(*k):
    """Repeatable 0-1 number from integers."""
    n = 2166136261
    for v in k:
        n = ((n ^ (int(v) & 0xffffffff))*16777619) & 0xffffffff
    n ^= n >> 15
    n = n*2246822519 & 0xffffffff
    n ^= n >> 13
    n = n*3266489917 & 0xffffffff
    return (n ^ (n >> 16))/4294967296


def mul(c, k):
    return tuple(max(0, min(255, int(v*k))) for v in rgb(c))


def mix(a, b, t):
    return tuple(int(v) for v in lerp(rgb(a), rgb(b), max(0., min(1., t))))


def hole_free(g):
    """Split polygons with courtyards into simple parts."""
    for part in sh.get_parts(g):
        if part.geom_type != 'Polygon' or part.area < .02:
            continue
        if not part.interiors:
            yield part
            continue
        x0, y0, x1, y1 = part.bounds
        c = Polygon(part.interiors[0]).centroid.x
        for half in (rect2(x0-1, y0-1, c, y1+1), rect2(c, y0-1, x1+1, y1+1)):
            yield from hole_free(part.intersection(half))


class H(Piece):
    """Kit piece with weathering, per-corner tints, varied windows and mirrored frames."""
    mir, seed, wear, run, mud = None, 1, .5, 2.6, .35

    @contextmanager
    def mirror(self):
        """Inside this frame local x points the other way, so a plan can be built left-handed."""
        old = self._m, self.mir
        c, s, x, y, z = self._m[-1]
        self.mir, self._m = (c, s, x, y), [(1., 0., 0., 0., z)]
        try:
            yield self
        finally:
            self._m, self.mir = old

    def world(self, q):
        w = Piece.world(self, q)
        if self.mir is None:
            return w
        c, s, x, y = self.mir
        return (x-c*w[0]-s*w[1], y-s*w[0]+c*w[1], w[2])

    def heading(self, deg=0.):
        h = Piece.heading(self, deg)
        return h if self.mir is None else degrees(atan2(self.mir[1], self.mir[0]))+180-h

    def face(self, pts, mat, tint='f3f0e8', a=255, normals=None, uv=None):
        q = [self.world(p) for p in pts]
        ts = [rgb(t) for t in tint] if isinstance(tint, list) else [rgb(tint)]*len(q)
        if normals is not None:
            c, s = self._m[-1][:2]
            normals = [(c*x-s*y, s*x+c*y, z) for x, y, z in normals]
        if self.mir is not None:
            q.reverse(); ts = ts[::-1]
            uv = uv and uv[::-1]
            if normals is not None:
                c, s = self.mir[:2]
                normals = [(-c*x-s*y, -s*x+c*y, z) for x, y, z in normals][::-1]
        for k in range(1, len(q)-1):
            w = _cross(_sub(q[k], q[0]), _sub(q[k+1], q[0]))
            if w[0]*w[0]+w[1]*w[1]+w[2]*w[2] > 1e-14:
                n = _unit(w)
                break
        else:
            return
        g = GROUP.get(mat, 'solid')
        if g not in self.v:
            self.v[g], self.c[g], self.i[g] = array('f'), array('B'), array('I')
        v, c, ix = self.v[g], self.c[g], self.i[g]
        ox, oy, oz = self.origin
        if uv is None:
            if abs(n[2]) > .8:
                uv = [(x-ox, y-oy) for x, y, z in q]
            else:
                h = hypot(n[0], n[1])
                tx, ty, k = -n[1]/h, n[0]/h, 1/h
                uv = [((x-ox)*tx+(y-oy)*ty, (z-oz)*k) for x, y, z in q]
        if max(abs(t) for w in uv for t in w) > 120:
            ku, kv = 64*round(uv[0][0]/64), 64*round(uv[0][1]/64)
            uv = [(a_-ku, b_-kv) for a_, b_ in uv]
        base, layer = len(v)//8, LAYER[mat]
        for k, (x, y, z) in enumerate(q):
            m = normals[k] if normals is not None else n
            v.extend((x-ox, y-oy, z-oz, m[0], m[1], m[2], uv[k][0], uv[k][1]))
            c.extend((layer, *ts[k], a))
        for k in range(1, len(q)-1):
            ix.extend((base, base+k, base+k+1))

    def block(self, poly, z0, z1):
        n = len(self.blocks)
        Piece.block(self, poly, z0, z1)
        if self.mir is not None:
            for b in self.blocks[n:]:
                b['p'].reverse()

    def solid(self, poly, z0, z1):
        """Collision for any shape, courtyards allowed."""
        if self.lod == 0:
            for part in hole_free(poly):
                self.block(part, z0, z1)

    # ---- walls ----
    def soil(self, tint, x, z, z0, z1, key, tops=()):
        """Weathered colour of a wall point: algae streaks hanging from ledges, mud splash at the foot."""
        i = int(x*5+3000)
        a = 0.
        for j, t in enumerate((z1, *tops)):
            if z <= t+.01:
                s = h01(self.seed, key, i, j)
                a = max(a, (.12+1.25*s*s)*exp(-(t-z)/(self.run*(.25+1.5*h01(self.seed, key, i, j+7)))))
        c = mix(tint, ALGAE, min(.82, a*self.wear*1.25))
        m = max(0., 1-(z-z0)/.9)*self.mud*(.5+h01(self.seed, key, i, 99)) if z0 < 2 else 0.
        return mix(c, MUD, m) if m > 0 else c

    def skin(self, a, b, z0, z1, mat='plaster_old', tint=OFF, holes=(), depth=.2, reveal=None, step=2.2, tops=(),
             foot=0., bays=None, key=None, y=0.):
        """Outside wall with real openings and streaks. `bays`=(across, up) draws lod 2 windows. foot: ground height."""
        key = int(a[0]*31+a[1]*17+b[0]*7) if key is None else key
        with self.along(a, b) as L, self.at(0, y):
            if self.lod == 2:
                if bays and bays[0] >= 1:
                    self.face([(0, 0, z0), (L, 0, z0), (L, 0, z1), (0, 0, z1)], 'windows', tint,
                              uv=[(0, 0), (bays[0], 0), (bays[0], bays[1]), (0, bays[1])])
                else:
                    self.face([(0, 0, z0), (L, 0, z0), (L, 0, z1), (0, 0, z1)], mat, tint)
                return
            holes = sorted(holes, key=lambda o: o['x0'])
            zs = {z0, z1, *(z for o in holes for z in (o['z0'], o['z1']) if z0 < z < z1)}
            fine = self.lod == 0 and self.wear > 0
            if fine:
                for t in (z1, *tops):
                    for d in (.35, 1.3, 3.2):
                        if z0+.3 < t-d and all(abs(t-d-q) > .3 for q in zs):
                            zs.add(t-d)
                for q in (foot+.45,):
                    if z0 < q < z1 and all(abs(q-w) > .2 for w in zs):
                        zs.add(q)
            zs = sorted(zs)
            for lo, hi in zip(zs, zs[1:]):
                x, mid = 0., (lo+hi)/2
                spans = []
                for o in holes:
                    if o['z0'] < mid < o['z1']:
                        if o['x0'] > x+1e-4:
                            spans.append((x, o['x0']))
                        x = max(x, o['x1'])
                if L > x+1e-4:
                    spans.append((x, L))
                for xa, xb in spans:
                    n = max(1, ceil((xb-xa)/step)) if fine else 1
                    cut = [xa+(xb-xa)*(k+(.75*(h01(self.seed, key, k, 61)-.5) if 0 < k < n else 0))/n for k in range(n+1)]
                    for p, q in zip(cut, cut[1:]):
                        c = [self.soil(tint, u, w, foot, z1, key, tops) for u, w in ((p, lo), (q, lo), (q, hi), (p, hi))]
                        self.face([(p, 0, lo), (q, 0, lo), (q, 0, hi), (p, 0, hi)], mat, c)
            for j, o in enumerate(holes):
                self.opening(o, mat, reveal or tint, o.get('d', depth), key*1009+j)

    def opening(self, o, mat, reveal, d, key):
        """Fill one hole: kind window | louvre | vent | void | door | blank. Style keys: frame, glass, nx, nz, bar, sill,
        hood (chajja depth), grille (bars, 0-1 of the height), leaf (chance of an open timber leaf), ac."""
        x0, x1, z0, z1 = o['x0'], o['x1'], o['z0'], o['z1']
        kind, w, h = o.get('kind', 'window'), x1-x0, z1-z0
        r, near = h01(self.seed, key), self.lod == 0
        if near and kind != 'blank':
            c0, c1 = rgb(reveal), mul(reveal, .72)
            for p, q in (((x0, z0), (x1, z0)), ((x1, z0), (x1, z1)), ((x1, z1), (x0, z1)), ((x0, z1), (x0, z0))):
                self.face([(q[0], 0, q[1]), (q[0], d, q[1]), (p[0], d, p[1]), (p[0], 0, p[1])], mat, [c0, c1, c1, c0])
        if kind in ('void', 'blank'):
            return
        y = d if near else 0.
        rim = [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)]
        frame = o.get('frame', 'dfe0dd')
        if kind == 'vent':                      # perforated panel
            self.face(rim, 'paint', '6a5743' if near else '8d7a62')
            if near:
                self.face([(a, y-.05, c) for a, _, c in rim], 'mesh', 'c0a888')
            return
        if kind == 'louvre':
            self.face(rim, 'paint', mul(frame, .45) if near else mul(frame, .8))
            if near:
                n = max(2, int(h/o.get('pitch', .16)))
                for k in range(n):
                    z = z0+h*k/n
                    self.face([(x0, y-.1, z), (x1, y-.1, z), (x1, y-.01, z+h/n*.8), (x0, y-.01, z+h/n*.8)], 'metal', frame)
            return
        pal = o.get('glass') or ('3c4a50', '4b5a5f', '2f3a40', '59686b', '6f7568')
        gl = pal if isinstance(pal, str) else pal[int(r*len(pal))]
        seed = min(254, int(h01(self.seed, key, 5)*255))
        if kind == 'door':
            self.face(rim, 'glass' if o.get('glass') else 'paint', gl if o.get('glass') else o.get('tint', '5a3a2a'), a=seed if o.get('glass') else 255)
        else:
            self.face(rim, 'glass', gl if near else mix(gl, frame, .22), a=seed)
        if not near:
            return
        t, fine = o.get('bar', .055), z0 < 5
        nx, nz = o.get('nx', max(1, round(w/.8))), o.get('nz', 1)
        cur = o.get('curtain')
        if cur and h01(self.seed, key, 11) < cur[0]:              # drawn curtain behind the glass line
            f = .35+.65*h01(self.seed, key, 12)
            c = cur[1+int(h01(self.seed, key, 13)*(len(cur)-1))]
            xa, xb = (x0, x0+w*f) if h01(self.seed, key, 14) < .5 else (x1-w*f, x1)
            self.face([(xa, y-.008, z0+.03), (xb, y-.008, z0+.03), (xb, y-.008, z1), (xa, y-.008, z1)], 'fabric', [mul(c, .8), mul(c, .8), c, c])
        def bar(a0, a1, b0, b1, q=0., c=frame, m='metal'):
            if fine:
                self.box(a0, a1, y-t-q, y-.012-q, b0, b1, m, c, skip='nbt' if b1-b0 > a1-a0 else 'newb')
            else:
                self.face([(a0, y-t-q, b0), (a1, y-t-q, b0), (a1, y-t-q, b1), (a0, y-t-q, b1)], m, c)
        wood = 'paint' if o.get('timber') else 'metal'
        for k in range(nx+1):
            x = min(max(x0+w*k/nx, x0+t/2), x1-t/2)
            bar(x-t/2, x+t/2, z0, z1, m=wood)
        for k in range(nz+1):
            z = min(max(z0+h*k/nz, z0+t/2), z1-t/2)
            bar(x0, x1, z-t/2, z+t/2, m=wood)
        if h01(self.seed, key, 21) < o.get('leaf', 0):               # one timber leaf swung out
            s, ang = (1, 100+50*r) if r < .5 else (-1, 100+50*r)
            with self.at(x0 if s > 0 else x1, .02, 0, -ang if s > 0 else 180+ang):
                W2 = w/2
                for side in (0, 1):
                    yy = -.02 if side == 0 else .02
                    P = [(0, yy, z0+.02), (W2, yy, z0+.02), (W2, yy, z1-.02), (0, yy, z1-.02)]
                    self.face(P if side == 0 else P[::-1], 'paint', frame)
                    for k in range(3):
                        a, b = z0+.1+(h-.2)*k/3, z0+.04+(h-.2)*(k+1)/3
                        P = [(.07, yy*1.4, a), (W2-.07, yy*1.4, a), (W2-.07, yy*1.4, b), (.07, yy*1.4, b)]
                        self.face(P if side == 0 else P[::-1], 'glass', '6b7a7e')
        if h01(self.seed, key, 22) < o.get('tilt', 0):               # top-hung sash propped open
            k = int(r*nx)
            xa, xb = x0+w*k/nx+.03, x0+w*(k+1)/nx-.03
            y2 = -.28-.2*r
            zt, zb = z1-.04, z0+.16
            P = [(xa, y2, zb), (xb, y2, zb), (xb, d-.08, zt), (xa, d-.08, zt)]
            self.face(P, 'glass', '7f9aa6'); self.face(P[::-1], 'glass', '5c727c')
            for xx in (xa, xb-.05):
                self.face([(xx, y2-.01, zb), (xx+.05, y2-.01, zb), (xx+.05, d-.09, zt), (xx, d-.09, zt)], 'metal', frame)
            self.face([(xa, y2-.012, zb), (xb, y2-.012, zb), (xb, y2, zb+.06), (xa, y2, zb+.06)], 'metal', frame)
        g = o.get('grille', 0)
        if g:
            gc, zt = o.get('grille_tint', '3a3d3e'), z0+h*g
            for k in range(1, int(h*g/.15)+1):
                z = z0+k*.15
                if z < zt+.01:
                    self.face([(x0, .03, z-.01), (x1, .03, z-.01), (x1, .03, z+.012), (x0, .03, z+.012)], 'metal', gc)
            for k in range(1, max(2, round(w/.55))):
                x = x0+w*k/max(2, round(w/.55))
                self.face([(x-.012, .028, z0), (x+.012, .028, z0), (x+.012, .028, zt), (x-.012, .028, zt)], 'metal', gc)
        if o.get('sill'):
            self.box(x0-.08, x1+.08, -.08, .02, z0-.08, z0, 'concrete', o['sill'], skip='nb')
        if o.get('hood'):
            hd = o['hood']
            c = rgb(o.get('hood_tint', OFF))
            self.box(x0-.18, x1+.18, -hd, 0, z1+.1, z1+.18, 'concrete', c, skip='n', top=('concrete', mix(c, ALGAE, .55)))
        if kind == 'door':
            self.box((x0+x1)/2+.05, (x0+x1)/2+.09, y-t-.05, y-t, z0+.9, z0+1.3, 'metal', '8d9092', skip='n')
        if h01(self.seed, key, 31) < o.get('ac', 0):
            self.ac(x1+.55, z0+.35)

    def recess(self, x0, x1, z0, z1, d, mat, tint, floor=None, back=True):
        """Inside faces of a box cut d deep into the current wall frame."""
        c, k = rgb(tint), mul(tint, .7)
        self.face([(x0, 0, z0), (x0, 0, z1), (x0, d, z1), (x0, d, z0)][::-1], mat, [k, k, c, c])
        self.face([(x1, 0, z0), (x1, d, z0), (x1, d, z1), (x1, 0, z1)][::-1], mat, [c, k, k, c])
        if back:
            self.face([(x0, d, z0), (x1, d, z0), (x1, d, z1), (x0, d, z1)], mat, [c, c, k, k])
        self.face([(x0, 0, z1), (x1, 0, z1), (x1, d, z1), (x0, d, z1)][::-1], mat, k)
        m, t = floor or (mat, tint)
        self.face([(x0, 0, z0), (x1, 0, z0), (x1, d, z0), (x0, d, z0)], m, t)

    def ledge(self, x0, x1, z, out=.45, h=.1, tint=OFF, dirt=.7, ends=True, lod1=True):
        """Sunshade slab on a wall frame with the black top every slab here has."""
        if self.lod == 2 or (self.lod and not lod1):
            return
        t = mix(tint, ALGAE, dirt)
        self.box(x0, x1, -out, 0, z, z+h, 'plaster_old', mix(tint, ALGAE, dirt*.45), skip='n' if ends else 'new', top=('concrete', t))

    def stripe(self, x0, x1, z0, z1, tint, out=.02, mat='paint'):
        if self.lod < 2:
            self.face([(x0, -out, z0), (x1, -out, z0), (x1, -out, z1), (x0, -out, z1)], mat, tint)

    def frame(self, x0, x1, z0, z1, t, tint, out=.06, mat='plaster'):
        """Raised rectangular surround on a wall frame."""
        if self.lod == 2:
            return
        for a, b, c, d in ((x0, x1, z0, z0+t), (x0, x1, z1-t, z1), (x0, x0+t, z0+t, z1-t), (x1-t, x1, z0+t, z1-t)):
            if self.lod:
                self.face([(a, -out, c), (b, -out, c), (b, -out, d), (a, -out, d)], mat, tint)
            else:
                self.box(a, b, -out, 0, c, d, mat, tint, skip='n')

    # ---- services ----
    def ac(self, x, z, y=-.02):
        """Split-unit condenser on wall brackets."""
        if self.lod:
            return
        with self.at(x, y, z):
            self.box(-.42, .42, -.36, -.04, 0, .56, 'metal', 'e3e2db', skip='n')
            n = 10
            ring = [(-.1+.22*cos(2*pi*k/n), -.365, .28+.22*sin(2*pi*k/n)) for k in range(n)]
            self.face(ring, 'metal', '4a4d4f')
            self.face([(q[0]*.35-.065, -.37, .28+(q[2]-.28)*.3) for q in ring[::2]], 'metal', 'c9c9c4')
            self.box(-.38, -.33, -.34, 0, -.05, 0, 'metal', '77706a', skip='nt')
            self.box(.33, .38, -.34, 0, -.05, 0, 'metal', '77706a', skip='nt')

    def pipe(self, x, z0, z1, y=-.08, r=.045, tint='e6e4da'):
        if self.lod == 0:
            self.tube([(x, y, z0), (x, y, z1)], r, 'metal', tint, 5)

    def tank(self, x, y, z, r=.75, h=1.5, tint='26282a', stand=.35):
        if self.lod == 2:
            return
        if self.lod == 0 and stand:
            self.box(x-r, x+r, y-r, y+r, z, z+stand, 'concrete', '8f8c84', skip='b')
        self.lathe([(r, z+stand), (r, z+stand+h*.82), (r*.55, z+stand+h*.95), (r*.3, z+stand+h)], 'paint', tint, 12, x, y)
        self.lathe([(r*.3, z+stand+h), (0, z+stand+h+.04)], 'paint', tint, 12, x, y)

    def heater(self, x, y, z, deg=0.):
        """Tilted solar water heater panel facing south with its tank."""
        if self.lod == 2:
            return
        with self.at(x, y, z, deg):
            P = [(-1, -.75, .3), (1, -.75, .3), (1, .65, 1.15), (-1, .65, 1.15)]
            self.face(P, 'solar', 'e8ecf4')
            if self.lod == 0:
                self.face(P[::-1], 'metal', '8b8f92')
                self.box(-.95, -.88, .55, .62, 0, 1.1, 'metal', '9a9d9f', skip='tb')
                self.box(.88, .95, .55, .62, 0, 1.1, 'metal', '9a9d9f', skip='tb')

    def floor_grid(self, poly, z, mat, tint, step=3., jitter=.12):
        """Flat roof broken into cells with uneven dirt."""
        if self.lod:
            return self.flat(poly, z, mat, tint)
        x0, y0, x1, y1 = poly.bounds
        nx, ny = max(1, round((x1-x0)/step)), max(1, round((y1-y0)/step))
        sh.prepare(poly)
        P = lambda i, j: (x0+(x1-x0)*i/nx, y0+(y1-y0)*j/ny)
        T = lambda i, j: mul(tint, 1-jitter+2*jitter*h01(self.seed, i, j, 41))
        for i in range(nx):
            for j in range(ny):
                q = [P(i, j), P(i+1, j), P(i+1, j+1), P(i, j+1)]
                c = [T(i, j), T(i+1, j), T(i+1, j+1), T(i, j+1)]
                cell = Polygon(q)
                if poly.covers(cell):
                    self.face([(*a, z) for a in q], mat, c)
                elif poly.intersects(cell):
                    self.flat(poly.intersection(cell), z, mat, T(i, j))

    def parapet(self, poly, z, h=.9, t=.2, tint=OFF, cap=None, mat='plaster_old'):
        """Parapet ring with streaked outside, plain inside and a dark coping."""
        cap = cap or mix(tint, ALGAE, .55)
        if self.lod == 2:
            return
        inner = poly.buffer(-t, join_style='mitre')
        self.flat(poly.difference(inner), z+h, 'concrete', cap)
        for part in sh.get_parts(inner):
            cs = list(sh.orient_polygons(part).exterior.coords)
            for a, b in zip(cs, cs[1:]):
                self.face([(*b[:2], z), (*a[:2], z), (*a[:2], z+h), (*b[:2], z+h)], mat, [mul(tint, .8), mul(tint, .8), cap, cap])


def edges(poly):
    cs = [c[:2] for c in sh.orient_polygons(poly).exterior.coords]
    return list(zip(cs, cs[1:]))


def dress(p, seed, wear=.5, run=2.6, mud=.35):
    p.__class__ = H
    p.seed, p.wear, p.run, p.mud = seed, wear, run, mud
    return p


def grid(L, z0, floors, H_, pitch, w, h, sill=.95, margin=.8, **kw):
    n = max(1, int((L-2*margin+pitch-w)//pitch)) if L > w+2*margin else 0
    s = (L-(n-1)*pitch)/2 if n else 0
    return [dict(x0=s+i*pitch-w/2, x1=s+i*pitch+w/2, z0=z0+f*H_+sill, z1=z0+f*H_+sill+h, **kw) for f in range(floors) for i in range(n)]


def door_spot(p, n, x, y, z, deg=90., label=None, id=None):
    p.spot(id or f'b{n}-door', 'door', x, y, z, deg, label=label or f'Block {n}', block=str(n).upper())


# --------------------------------------------------------------------------------------------- rough stand-in
def rough(p, lod, name, n, H_, floors, tint, door, seed):
    """Plain weathered block: replaced family by family below."""
    dress(p, seed)
    b = place.get(name)
    poly = sh.orient_polygons(b['poly'])
    top = .3+floors*H_
    with p.at(-p.origin[0], -p.origin[1]):
        for ring in (poly.exterior, *poly.interiors):
            cs = [c[:2] for c in ring.coords]
            for a, q in zip(cs, cs[1:]):
                L = hypot(q[0]-a[0], q[1]-a[1])
                if L > .05:
                    p.skin(a, q, -2, top+.9, tint=tint, holes=grid(L, .3, floors, H_, 3.3, 1.5, 1.4), bays=(round(L/3.3), floors))
        p.floor_grid(poly, top, 'concrete', '8f8d86')
        p.parapet(poly, top, tint=tint)
        p.solid(poly, -2, top+.9)
        a, q, x = door
        a, q = poly.exterior.coords[a][:2], poly.exterior.coords[q][:2]
        with p.along(a, q) as L:
            p.sign(f'BLOCK-{n}', x*L, -.1, 3.6, 3.4, .9, bg='765130', fg='f2ead8')
            door_spot(p, n, x*L, -.9, 0)


DONE = set()
# --------------------------------------------------------------------------------------------- A: old tile-roof courtyard blocks
FL, HA = .6, 3.15                       # ground floor above the pad, floor pitch
EAVE = FL+3*HA
CLOTHES = ('8c2f39', '2b3a67', 'd9d4c8', '1f2226', '5b7f95', 'c98a3b', '4d6b4a', 'a94f7c', 'e8e4da', '39424e')


def old_windows(L, floors=range(3), pitch=2.05, margin=.9, **kw):
    n = max(1, round((L-2*margin)/pitch))
    g = (L-2*margin)/n
    return [dict(x0=margin+(i+.5)*g-.43, x1=margin+(i+.5)*g+.43, z0=FL+f*HA+.95, z1=FL+f*HA+2.35, d=.28, frame=TIMBER, timber=1,
                 bar=.07, nx=2, nz=3, leaf=.3, grille=1 if f == 0 else 0, glass=('2c3236', '3a4347', '20262a', '4a5357'), **kw)
            for f in floors for i in range(n)]


def old_wall(p, a, b, z1=EAVE, skip=(), pipes=True, ledges=2, tint=OFF, **kw):
    """One long wall: evenly spaced timber windows, black-topped sunshades, red sill bands, downpipes."""
    L = hypot(b[0]-a[0], b[1]-a[1])
    holes = [o for o in old_windows(L) if not any(s0 < o['x1'] and o['x0'] < s1 for s0, s1 in skip)]
    n = max(1, round((L-1.8)/2.05))
    p.skin(a, b, -2, z1, tint=tint, holes=holes, bays=(n, 3), **kw)
    if p.lod == 2:
        return
    with p.along(a, b):
        for f in range(3):
            z = FL+f*HA
            if f < ledges:
                p.ledge(0, L, z+2.42)
            p.stripe(0, L, z+.8, z+.92, RED, .025)
        if pipes and p.lod == 0:
            for k in range(1, int(L/6.2)+1):
                x = .9+(L-1.8)*round(k*3)/n
                if x < L-.4 and not any(s0 < x < s1 for s0, s1 in skip):
                    p.pipe(x, .2, z1-.2, y=-.1, r=.05)
        if p.lod == 0:
            p.box(0, L, -.05, 0, -2, .32, 'concrete', mix('8a7a68', MUD, .5), skip='nb')


def ring_roof(p, W, D, court, clip, zr):
    """Four tiled wings round a court: outer and inner slopes meet on one ring ridge."""
    ov, iv, (c0, d0, c1, d1), ze = .65, .3, (court[0]-2, court[1]-2, court[2]+2, court[3]+2), EAVE-.12
    O = [(-ov, -ov), (W+ov, -ov), (W+ov, D+ov), (-ov, D+ov)]
    R = [(c0/2, d0/2), ((W+c1)/2, d0/2), ((W+c1)/2, (D+d1)/2), (c0/2, (D+d1)/2)]
    I = [(c0+iv, d0+iv), (c1-iv, d0+iv), (c1-iv, d1-iv), (c0+iv, d1-iv)]
    def facet(a, b, c, d, za, zc, key):                       # a,b on the lower edge, c,d on the ridge
        L = hypot(b[0]-a[0], b[1]-a[1])
        nx, ny = (max(1, round(L/2.4)), 2) if p.lod == 0 else (1, 1)
        def P(i, j):
            q, r = lerp(a, b, i/nx), lerp(d, c, i/nx)
            return (*lerp(q, r, j/ny), za+(zc-za)*j/ny)
        def T(i, j):
            h = h01(p.seed, key, i, j)
            return mix(mul(TILE, .82+.3*h), ALGAE, .55*max(0, h01(p.seed, key, i, j+50)-.55)/.45)
        for i in range(nx):
            for j in range(ny):
                q = [P(i, j), P(i+1, j), P(i+1, j+1), P(i, j+1)]
                t = [T(i, j), T(i+1, j), T(i+1, j+1), T(i, j+1)] if p.lod == 0 else TILE
                cell = Polygon([w[:2] for w in q])
                if clip is not None and cell.intersects(clip):
                    e = _unit(_cross(_sub(q[1], q[0]), _sub(q[2], q[0])))
                    f = lambda x, y: q[0][2]-(e[0]*(x-q[0][0])+e[1]*(y-q[0][1]))/e[2]
                    p.flat(cell.difference(clip), f, 'clay_tile', T(i, j))
                else:
                    p.face(q, 'clay_tile', t)
    for k in range(4):
        m = (k+1) % 4
        facet(O[k], O[m], R[m], R[k], ze, zr, k)
        facet(I[m], I[k], R[k], R[m], ze+.3, zr, k+4)
    e0, e1, e2, e3 = court
    lip = rect2(e0+.35, e1+.35, e2-.35, e3-.35)
    p.floor_grid(rect2(c0, d0, c1, d1).difference(lip), EAVE+.12, 'concrete', '7f7c72', 2.5, .25)
    if p.lod == 2:
        return
    p.prism(rect2(e0, e1, e2, e3).difference(lip), EAVE-.12, EAVE+.121, 'plaster_old', mix(OFF, ALGAE, .45), top=False, bottom=True)
    for k in range(4):
        m = (k+1) % 4
        for ring, s in ((O, 1),):
            a, b = (ring[k], ring[m]) if s > 0 else (ring[m], ring[k])
            line = LineString([a, b])
            for part in sh.get_parts(line.difference(clip) if clip is not None else line):
                u, v = part.coords[0], part.coords[-1]
                with p.along(u, v) as L:
                    p.face([(0, 0, ze-.2), (L, 0, ze-.2), (L, 0, ze+.02), (0, 0, ze+.02)], 'paint', '5b4436')
                    if p.lod == 0:
                        p.face([(0, 0, ze-.2), (0, ov, ze-.2), (L, ov, ze-.2), (L, 0, ze-.2)], 'plaster_old', 'b9b3a4')
                        p.tube([(0, -.07, ze-.02), (L, -.07, ze-.02)], .075, 'metal', 'b8b7b0', 5)
        if p.lod == 0:
            cap = mul(TILE, .85)
            for a, b, za in ((R[k], R[m], zr), (O[k], R[k], ze), ):
                ln = LineString([a, b])
                if clip is not None and ln.intersects(clip):
                    ln = ln.difference(clip)
                for part in sh.get_parts(ln):
                    if part.length > .1:
                        u, v = part.coords[0], part.coords[-1]
                        f = lambda q: za+(zr-za)*(hypot(q[0]-a[0], q[1]-a[1])/max(.01, hypot(b[0]-a[0], b[1]-a[1])))
                        p.tube([(*u[:2], f(u)+.02), (*v[:2], f(v)+.02)], .13, 'clay_tile', cap, 6)


def court_side(p, L, k, stairs_at=None):
    """Galleries on one side of the court. Frame: x along the court edge, the court is at -y, rooms behind y = 2."""
    n = max(2, round(L/3.2))
    room = mul(OFF, .98)
    for f in range(3):
        z = FL+f*HA
        gap = (L/2-1, L/2+1) if f == 0 else None
        spans = [(0, gap[0]), (gap[1], L)] if gap else [(0, L)]
        if p.lod == 2:
            p.face([(0, 0, z-.3), (L, 0, z-.3), (L, 0, z+1), (0, 0, z+1)], 'plaster_old', mul(OFF, .95))
            p.face([(0, .3, z+1), (L, .3, z+1), (L, .3, z+2.85), (0, .3, z+2.85)], 'paint', '4a4640')
            continue
        # back wall with doors and small barred windows
        m = max(2, round((L+4)/3.6))
        holes = []
        if p.lod == 0:
            for i in range(m):
                x = (i+.5)*(L+4)/m
                holes.append(dict(x0=x-1.25, x1=x-.35, z0=z, z1=z+2.1, d=.12, kind='door', tint=('5a3a2a', '4a3226', '6a4532')[int(3*h01(p.seed, k, f, i))], frame='4a2f22', timber=1, nx=1))
                holes.append(dict(x0=x+.35, x1=x+1.15, z0=z+1, z1=z+2.1, d=.12, frame=TIMBER, timber=1, nx=2, grille=1))
        wear, p.wear = p.wear, .12
        p.skin((-2, 2), (L+2, 2), z, z+3, 'plaster', mul(room, .82) if p.lod == 0 else mul(room, .55), holes, key=k*10+f)
        p.wear = wear
        if p.lod == 0:
            p.face([(-2, 2, z), (0, 0, z), (L, 0, z), (L+2, 2, z)][::1], 'floor_tile', 'b3aca0')
            p.stripe(-2, L+2, z, z+.15, '6b4038', -1.985)
            if True:
                p.face([(-2, 2, z+3), (L+2, 2, z+3), (L, 0, z+3), (0, 0, z+3)], 'plaster', mul(OFF, .8))
            p.face([(0, .22, z+2.75), (0, .22, z+3), (L, .22, z+3), (L, .22, z+2.75)][::-1], 'plaster', mul(OFF, .7))
        # slab edge and beam, streaked
        p.skin((0, 0), (L, 0), z+2.75, z+3.15, tint=OFF, key=k*10+f+3)
        if f == 0:
            p.face([(0, 0, -1), (L, 0, -1), (L, 0, z), (0, 0, z)], 'concrete', mix('8f8878', ALGAE, .35))
        for a, b in spans:
            p.skin((a, 0), (b, 0), z, z+.78, tint=OFF, key=k*10+f+6)
            p.face([(a, 0, z+.78), (b, 0, z+.78), (b, 0, z+1), (a, 0, z+1)], 'paint', MAROON)
            if p.lod == 0:
                t = [mix(MAROON, 'b58a3c', .5*max(0, h01(p.seed, k, f, i, a)-.5)) for i in range(4)]
                p.face([(a, .13, z+1), (a, 0, z+1), (b, 0, z+1), (b, .13, z+1)][::-1], 'paint', mul(MAROON, .8))
                p.face([(b, .13, z), (a, .13, z), (a, .13, z+1), (b, .13, z+1)], 'paint', t)
        for i in range(n+1):
            x = min(max(L*i/n, .13), L-.13)
            if gap and gap[0]-.1 < x < gap[1]+.1:
                continue
            if p.lod == 0:
                p.box(x-.13, x+.13, 0, .24, z+1, z+2.75, 'plaster_old', OFF, skip='tb')
            else:
                p.face([(x-.13, 0, z+1), (x+.13, 0, z+1), (x+.13, 0, z+2.75), (x-.13, 0, z+2.75)], 'plaster_old', OFF)
        if p.lod == 0:
            for i in range(n):
                if h01(p.seed, k, f, i, 3) < (.75 if f else .3) and not (gap and abs(L*(i+.5)/n-L/2) < 1.7):
                    washing(p, L*i/n+.2, L*(i+1)/n-.2, .45, z+2.1, k*100+f*10+i)
            p.light(L/2, 1, z+2.9, 'tube', 'e8f0ff', .6)


def washing(p, x0, x1, y, z, key):
    """Clothes line with shirts, towels and trousers."""
    p.tube([(x0, y, z), (x1, y, z)], .008, 'fabric', '3a5a8c', 3)
    x, i = x0+.1, 0
    while x < x1-.5:
        w, h = .32+.35*h01(p.seed, key, i), .4+.6*h01(p.seed, key, i, 1)
        if h01(p.seed, key, i, 2) < .8:
            c = CLOTHES[int(len(CLOTHES)*h01(p.seed, key, i, 3))]
            s = .03*(h01(p.seed, key, i, 4)-.5)
            q = [(x, y+s, z-h), (x+w, y-s, z-h), (x+w, y, z), (x, y, z)]
            p.face(q, 'fabric', [mul(c, .8), mul(c, .85), c, c]); p.face([(a, b+.01, d) for a, b, d in q][::-1], 'fabric', mul(c, .75))
        x += w+.06; i += 1


OLD = {  # corner vertex, angle, mirrored, W, D, court (x0, y0, x1, y1), road box projection, wear, seed
    '1': ((-31., 222.6), 12., 0, 32.8, 43.1, (7.4, 7.3, 25.5, 35.9), 4.0, .42, 11),
    '2': ((-24.1, 203.7), 191.3, 1, 31.1, 41.3, (7.4, 7.6, 23.6, 33.8), 4.0, .5, 12),
    '3': ((-4.6, 104.4), 11.8, 0, 33.3, 40.6, (7.6, 7.6, 25.5, 32.9), 4.2, .4, 13),
    '4': ((-1.1, 85.3), 191.4, 1, 35., 44., (6.9, 6.9, 28.1, 37.3), 3., .45, 14),
    '5': ((32.7, -77.7), 11.1, 0, 34.5, 44.5, (8.6, 8.7, 25.8, 35.8), 3.3, .5, 15),
    '6': ((39.9, -92.7), 191.0, 1, 32., 42.9, (8., 8., 24., 34.9), 5.9, .85, 16)}
ARMS = {'5': [(34.5, 56.6, 8.2, 14.9)], '6': [(32., 38.4, 2.8, 6.4), (38.2, 53.2, 1.6, 7.8)]}
T, BOX = 6.2, 6.4


@contextmanager
def old_frame(p, n):
    c, deg, mirrored = OLD[n][:3]
    with p.at(-p.origin[0], -p.origin[1]), p.at(*c, 0, deg):
        if mirrored:
            with p.mirror():
                yield p
        else:
            yield p


def old_block(p, lod, n):
    """x runs along the entrance side, y away from it; the road is on the low-x side."""
    _, _, _, W, D, court, P, wear, seed = OLD[n]
    dress(p, seed, wear*.9, 2.6, .45)
    c0, d0, c1, d1 = court
    top = 12.4
    arms = ARMS.get(n, [])
    with old_frame(p, n):
        # wings
        old_wall(p, (0, D), (0, T+BOX))
        old_wall(p, (T, 0), (W, 0))
        old_wall(p, (W, 0), (W, D), skip=[(a[2]-.3, a[3]+.3) for a in arms if a[0] < W+.1])
        old_wall(p, (W, D), (0, D))
        ring_roof(p, W, D, court, rect2(-2, -2, T, T).union(rect2(-2, T-.1, .02, T+BOX)), EAVE+1.7)
        # court
        for k, (a, b) in enumerate((((c0, d0), (c0, d1)), ((c0, d1), (c1, d1)), ((c1, d1), (c1, d0)), ((c1, d0), (c0, d0)))):
            with p.along(a, b) as L:
                court_side(p, L, k+1)
                if lod == 0:
                    p.stairs(L/2-1, L/2+1, -1.2, 0, 4, mat='concrete', tint='a8a090')
                    p.walk([(-.0, 0), (L, 0), (L+2, 2), (-2, 2)], FL)
                    for s0, s1 in ((0, L/2-1), (L/2+1, L)):
                        p.block([(s0, 0), (s1, 0), (s1, .14), (s0, .14)], FL-2, FL+1)
        if lod == 0:                                  # tanks on the court-side slabs
            for k in range(4):
                p.tank(c0-.95 if k % 2 else c1+.95, d0+2+(d1-d0-4)*h01(seed, k), EAVE+.12, .7, 1.5, ('26282a', 'b7a27c')[k == 3])
        gable_box(p, n, P)
        stair_tower(p, n, top)
        for k, (x0, x1, y0, y1) in enumerate(arms):
            service_arm(p, x0, x1, y0, y1, 10.6 if k == len(arms)-1 else 10., k)
        body = rect2(0, 0, W, D).difference(rect2(c0-2, d0-2, c1+2, d1+2))
        if n == '5':
            body = body.difference(lobby_space(p))
        p.solid(body, -2, EAVE)
        p.solid(rect2(0, 0, W, D).difference(rect2(c0, d0, c1, d1)), EAVE, EAVE+1)
        p.solid(rect2(-P, T, 0, T+BOX), -2, 11.2)
        for x0, x1, y0, y1 in arms:
            p.solid(rect2(x0, y0, x1, y1), -2, 10.5)


def gable_box(p, n, P):
    """Flat-topped end bay by the road: three rows of windows each side and the slot-lit stair wall."""
    w0, p.wear = p.wear, p.wear*1.6
    ztop, B0, B1 = 11.1, T, T+BOX
    m = max(1, round((P-.6)/1.75))
    for a, b in (((0, B1), (-P, B1)), ((-P, B0), (0, B0))):
        g = (P-.5)/m
        holes = [dict(x0=.25+(i+.5)*g-.45, x1=.25+(i+.5)*g+.45, z0=FL+f*HA+.95, z1=FL+f*HA+2.35, d=.28, frame=TIMBER, timber=1, bar=.07,
                      nx=2, nz=3, leaf=.25, grille=f == 0, glass=('2c3236', '3a4347', '20262a')) for f in range(3) for i in range(m)]
        p.skin(a, b, -2, ztop, holes=holes, bays=(m, 3), step=.8)
        with p.along(a, b) as L:
            for f in range(3):
                z = FL+f*HA
                p.ledge(0, L, z+2.42, .5, dirt=.85)
                p.stripe(0, L, z+.8, z+.92, RED, .025)
    a, b = (-P, B1), (-P, B0)
    xs = BOX-1.35
    slots = [dict(x0=xs-.18, x1=xs+.18, z0=1.35+k*1.05, z1=1.71+k*1.05, d=.25, kind='blank') for k in range(9)]
    p.skin(a, b, -2, ztop, holes=slots, step=.55)
    if p.lod < 2:
        with p.along(a, b) as L:
            for o in slots:
                if p.lod == 0:
                    p.recess(o['x0'], o['x1'], o['z0'], o['z1'], .25, 'plaster', '6d5a50')
                else:
                    p.face([(o['x0'], 0, o['z0']), (o['x1'], 0, o['z0']), (o['x1'], 0, o['z1']), (o['x0'], 0, o['z1'])], 'paint', '4a3a34')
                p.frame(o['x0']-.12, o['x1']+.12, o['z0']-.12, o['z1']+.12, .12, RED, .1)
            p.sign(f'BLOCK-{n}', 2.35, -.12, 5.15, 2.7, .82, bg='765130', fg='efe6d2')
            if p.lod == 0:
                p.box(.98, 3.72, -.09, 0, 4.72, 5.58, 'paint', '6b4a2c', skip='n')
                p.box(0, L, -.05, 0, -2, .32, 'concrete', mix('8a7a68', MUD, .5), skip='nb')
                p.pipe(L-.25, .3, ztop-.2)
    p.wear = w0
    # shallow corrugated sheet roof
    q = [(-P-.35, B0-.35), (.3, B0-.35), (.3, B1+.35), (-P-.35, B1+.35)]
    p.face([(*q[0], ztop+.02), (*q[1], ztop+.3), (*q[2], ztop+.3), (*q[3], ztop+.02)], 'sheet_metal', '8f8c86')
    if p.lod == 0:
        p.face([(*q[0], ztop), (*q[1], ztop+.28), (*q[2], ztop+.28), (*q[3], ztop)][::-1], 'sheet_metal', '6f6c66')


def stair_tower(p, n, top):
    """Corner tower: framed blank wall to the road, open landings and red porch to the entrance side."""
    w0, p.wear = p.wear, p.wear*1.9
    p.skin((0, T), (0, 0), -2, top, holes=[dict(x0=T/2-.5, x1=T/2+.5, z0=6.4, z1=7.4, d=.2, kind='louvre', frame='b9b5aa', pitch=.2)], step=.55)
    X0, X1 = .75, T-.75
    z1, z2 = FL+HA, FL+2*HA
    voids = [(FL, 3.35), (z1+1, z1+2.85), (z2+1, z2+2.95)]
    if p.lod == 2:
        p.skin((0, 0), (T, 0), -2, top)
        with p.along((0, 0), (T, 0)):
            for a, b in voids:
                p.face([(X0, -.05, a), (X1, -.05, a), (X1, -.05, b), (X0, -.05, b)], 'paint', '5a2020' if a == FL else '6b665c')
    else:
        p.skin((0, 0), (T, 0), -2, top, holes=[dict(x0=X0, x1=X1, z0=a, z1=b, d=.2, kind='blank') for a, b in voids], step=.55,
               tops=(z1-.05, z1+1, z2+1))
    p.skin((T, 0), (T, T), EAVE-.4, top); p.skin((T, T), (0, T), EAVE-.4, top)
    roof = rect2(0, 0, T, T)
    p.flat(roof, top-.5, 'concrete', '77746b')
    p.parapet(roof, top-.5, .5)
    if p.lod == 2:
        p.wear = w0
        return
    with p.along((0, T), (0, 0)) as L:
        p.frame(L/2-1.95, L/2+1.95, 4.7, 9.05, .16, mix(RED, '3a2a26', .3), .09)
        p.face([(L/2-.75, -.03, 10.95), (L/2+.95, -.03, 10.95), (L/2+.95, -.03, 11.35), (L/2-.75, -.03, 11.35)], 'paint', '6e4f38')
        if p.lod == 0:
            p.box(0, L, -.05, 0, -2, .32, 'concrete', mix('8a7a68', MUD, .5), skip='nb')
            p.pipe(.25, .2, top-.3); p.pipe(.42, .2, EAVE)
    with p.along((0, 0), (T, 0)):
        dark = '7a1a1c'
        for i, (a, b) in enumerate(voids):
            d = 1.6
            zf = FL if i == 0 else (z1 if i == 1 else z2)
            red = i == 0
            p.recess(X0, X1, zf, b, d, 'floor_tile' if red else 'plaster', dark if red else mul(OFF, .93),
                     ('granite', 'e6b8a6') if red else ('concrete', 'a8a295'), back=not red)
            if i:
                p.face([(X1, .14, zf), (X0, .14, zf), (X0, .14, a), (X1, .14, a)], 'plaster', mul(OFF, .7))
                p.face([(X0, 0, a), (X1, 0, a), (X1, .14, a), (X0, .14, a)], 'concrete', mix(OFF, ALGAE, .6))
                if p.lod == 0:
                    p.face([(2.4, d-.02, zf+.9), (3.2, d-.02, zf+.9), (3.2, d-.02, zf+2), (2.4, d-.02, zf+2)], 'paint', '2b2826')
                    with p.at(0, d):
                        p.frame(2.33, 3.27, zf+.83, zf+2.07, .07, '8f8a7c', .04)
        p.light(T/2, .9, 3.2, 'tube', 'fff0d8', .9)
        p.sign(f'BLOCK-{n}', T/2, -.03, 4.2, 2.6, .62, style='painted', fg='5c2a22')
        porch(p, n, X0, X1, 1.6)
    p.wear = w0


def porch(p, n, X0, X1, d):
    """Ground-floor recess: red tile back wall with the hostel door, steps down to the path."""
    red, z1 = '7a1a1c', 3.35
    m = (X0+X1)/2
    for a, b, lo, hi in ((X0, m-1, FL, z1), (m+1, X1, FL, z1), (m-1, m+1, FL+2.35, z1)):
        p.face([(a, d, lo), (b, d, lo), (b, d, hi), (a, d, hi)], 'floor_tile', red)
    if n == '5' and p.lod == 0:                    # open double door, leaves folded against the lobby wall
        for x, s in ((m-1, 1), (m+1, -1)):
            with p.at(x, d+.3, 0, 100 if s > 0 else 80):
                glass_leaf(p, 0, .95, FL, FL+2.3)
        p.face([(m-1, d, FL+2.35), (m+1, d, FL+2.35), (m+1, d+.3, FL+2.35), (m-1, d+.3, FL+2.35)][::-1], 'plaster', 'cfc8b8')
        for x, s in ((m-1, 1), (m+1, -1)):
            q = [(x, d, FL), (x, d+.3, FL), (x, d+.3, FL+2.35), (x, d, FL+2.35)]
            p.face(q if s > 0 else q[::-1], 'plaster', 'e8e0cf')
    else:
        p.face([(m-1, d+.02, FL), (m+1, d+.02, FL), (m+1, d+.02, FL+2.35), (m-1, d+.02, FL+2.35)], 'glass', '4a5552')
        if p.lod == 0:
            for x in (m-1, m-.04, m+.94):
                p.box(x, x+.07, d-.04, d+.02, FL, FL+2.35, 'metal', 'e6dfc8', skip='nbt')
            for z in (FL, FL+.85, FL+2.1, FL+2.28):
                p.box(m-1, m+1, d-.04, d+.02, z, z+.07, 'metal', 'e6dfc8', skip='newb')
    if p.lod == 0:
        p.stairs(X0, X1, -1.2, 0, 4, cheeks=True, tint='e6c4b4')
        p.walk([(X0, 0), (X1, 0), (X1, d), (X0, d)], FL)
        for x, s in ((X0, 1), (X1, -1)):
            p.rail([(x+.08*s, -1.25, 0), (x+.08*s, -.1, FL)], .9, 'b9bcbd', collide=False)
        for x in (m-1.6, m+1.6):                  # potted plants by the door
            pot(p, x, .45, FL)
        door_spot(p, n, m, d-.55, FL)
        notice(p, X0+.75, d-.03, FL+1.5, 1.1, .8)


def glass_leaf(p, x0, x1, z0, z1, tint='e6dfc8'):
    for y, s in ((-.02, 1), (.02, -1)):
        q = [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)][::s]
        p.face(q, 'glass', '7d8f8c')
        for a, b, c, d in ((x0, x0+.08, z0, z1), (x1-.08, x1, z0, z1), (x0, x1, z0, z0+.12), (x0, x1, z0+.9, z0+1), (x0, x1, z1-.1, z1)):
            yy = y*1.6
            p.face([(a, yy, c), (b, yy, c), (b, yy, d), (a, yy, d)][::s], 'metal', tint)


def pot(p, x, y, z, r=.2, tint='9c3a2c'):
    if p.lod:
        return
    p.lathe([(r*.7, z), (r, z+r*1.6), (r*1.12, z+r*1.6), (r*1.12, z+r*1.9)], 'plaster', tint, 9, x, y)
    for k in range(7):
        a = 2*pi*k/7+h01(p.seed, int(x*10), k)
        h, o = r*(4.5+2.5*h01(p.seed, int(x*9), k, 2)), r*2.2
        c, s_ = cos(a), sin(a)
        q = [(x-.05*s_, y+.05*c, z+r*1.8), (x+.05*s_, y-.05*c, z+r*1.8), (x+c*o*.6+.07*s_, y+s_*o*.6-.07*c, z+h), (x+c*o, y+s_*o, z+h*.8)]
        g = ('3f6b33', '55803a', '4a7a3f')[k % 3]
        p.face(q, 'fabric', g); p.face(q[::-1], 'fabric', mul(g, .8))


def notice(p, x, y, z, w=1.4, h=1., post=False):
    """Notice board with pinned sheets, facing -y."""
    if p.lod:
        return
    p.box(x-w/2, x+w/2, y-.05, y, z-h/2, z+h/2, 'paint', '5d4030', skip='n')
    p.face([(x-w/2+.05, y-.055, z-h/2+.05), (x+w/2-.05, y-.055, z-h/2+.05), (x+w/2-.05, y-.055, z+h/2-.05), (x-w/2+.05, y-.055, z+h/2-.05)], 'fabric', '3f6b4c')
    for k in range(int(w*h*5)):
        a, b = x-w/2+.1+(w-.42)*h01(p.seed, k, 71), z-h/2+.1+(h-.45)*h01(p.seed, k, 72)
        ww, hh = .19+.06*h01(k, 1), .26
        c = ('f4f2ea', 'f4f2ea', 'f0e39a', 'cfe3ee', 'efc6c0')[int(5*h01(p.seed, k, 73))]
        p.face([(a, y-.058-.0006*k, b), (a+ww, y-.058-.0006*k, b), (a+ww, y-.058-.0006*k, b+hh), (a, y-.058-.0006*k, b+hh)], 'paint', c)


def service_arm(p, x0, x1, y0, y1, top, k):
    """Flat-roofed toilet and service wing on the valley side, heavily streaked."""
    w0, p.wear = p.wear, p.wear*1.5
    box = rect2(x0, y0, x1, y1)
    for a, b in edges(box):
        L = hypot(b[0]-a[0], b[1]-a[1])
        o = grid(L, FL, 3, HA, 2.6, .6, .6, sill=1.5, margin=.6, kind='louvre', frame='c9c4b6', d=.12)
        p.skin(a, b, -2.5, top+.5, holes=o, bays=(round(L/2.6), 3), key=k*7+int(a[0]))
        if p.lod == 0:
            with p.along(a, b):
                for q in o[:len(o)//3:2]:
                    p.pipe(q['x1']+.35, .1, top, tint='9a958a')
    p.floor_grid(box, top, 'concrete', '858177')
    p.parapet(box, top, .5)
    if p.lod < 2:
        p.band(box, top+.35, top+.5, .06, 'paint', RED)
    if p.lod == 0:
        p.tank((x0+x1)/2, (y0+y1)/2, top, .7, 1.3)
    p.wear = w0


def lobby_space(p):
    return Polygon()


for _n in OLD:
    piece('b'+_n, {'1': '1st', '2': '2nd', '3': '3rd'}.get(_n, _n+'th')+' Block')(lambda p, lod, n=_n: old_block(p, lod, n))
    DONE.add('b'+_n)


# piece, place name, block, floor pitch, floors, tint, (door edge, position along it)
ROUGH = [('b1', '1st Block', '1', 3.15, 3, OFF, (1, 2, .09)), ('b2', '2nd Block', '2', 3.15, 3, OFF, (3, 0, .91)),
         ('b3', '3rd Block', '3', 3.15, 3, OFF, (1, 2, .09)), ('b4', '4th Block', '4', 3.15, 3, OFF, (3, 0, .91)),
         ('b5', '5th Block', '5', 3.15, 3, OFF, (1, 2, .09)), ('b6', '6th Block', '6', 3.15, 3, OFF, (16, 0, .87)),
         ('b7', 'Block 7', '7', 3.15, 4, OFF, (0, 1, .5)), ('b8', 'Block 8', '8', 3.15, 4, OFF, (1, 2, .8)),
         ('b9', '9th Block', '9', 3.15, 4, 'e2ded2', (2, 3, .5)), ('b10', '10th Block', '10', 3.15, 4, 'd9b988', (10, 11, .5)),
         ('b11', '11th Block', '11', 3.15, 3, OFF, (3, 4, .9)), ('b12', '12th Block', '12', 3.15, 3, OFF, (8, 9, .4)),
         ('b13', 'Block 13', '13', 3.15, 6, 'e0d6c2', (0, 1, .66)), ('b21n', 'Block 21 N', '21', 3.15, 5, 'de9f40', (2, 3, .5)),
         ('b21s', 'Block 21 S', '21S', 3.15, 5, 'de9f40', (2, 3, .5)), ('b22', 'Block 22', '22', 3.15, 5, 'e9e8e3', (8, 9, .5)),
         ('b23', 'Block 23', '23', 3.15, 5, 'e4ddcf', (2, 3, .5))]


def register(rows, done=()):
    for i, (piece_name, at, n, H_, floors, tint, door) in enumerate(rows):
        if piece_name not in done:
            piece(piece_name, at)(lambda p, lod, a=(at, n, H_, floors, tint, door, i+3): rough(p, lod, *a))


register(ROUGH, DONE)
