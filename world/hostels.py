"""Hostel blocks 1-13, 21, 22 and 23, plus the hostel kit that towers.py shares.

Facts come from the 2026 hostel brief. Guesses are marked GUESS where they are made.
"""
from array import array
from base64 import b64decode
from contextlib import contextmanager
from functools import lru_cache
from math import atan2, ceil, cos, degrees, exp, hypot, pi, radians, sin, sqrt
import re
import numpy as np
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
    coat = 'plaster_old'                # wall finish; repainted blocks (10, 14, 22) set clean 'plaster'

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
        if mat == 'plaster_old':
            mat = self.coat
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

    def walk(self, poly, z):
        """A raised floor also gets a solid base, so nobody walks in underneath it from the side."""
        Piece.walk(self, poly, z)
        if self.lod == 0 and isinstance(z, (int, float)):
            q = poly if isinstance(poly, Polygon) else Polygon(poly)
            low = min(gz(self, *c[:2]) for c in (*q.exterior.coords, q.representative_point().coords[0]))
            if .3 < z-low < 2.2:
                self.block(q, low-.3, z-.01)

    def solid(self, poly, z0, z1):
        """Collision for any shape, courtyards allowed."""
        if self.lod == 0:
            for part in hole_free(poly):
                self.block(part, z0, z1)

    # ---- walls ----
    def soil(self, tint, x, z, z0, z1, key, tops=()):
        """Weathered colour of a wall point: algae streaks hanging from ledges, mud splash at the foot."""
        u = x*2.6+3000
        i, t_ = int(u), u-int(u)
        n = lambda j: h01(self.seed, key, i, j)*(1-t_)+h01(self.seed, key, i+1, j)*t_        # smooth along the wall
        a = 0.
        for j, t in enumerate((z1, *tops)):
            if z <= t+.01:
                s = n(j)
                a = max(a, (.1+1.4*s*s)*exp(-(t-z)/(self.run*(.2+1.6*n(j+7)**1.5))))
        c = mix(tint, ALGAE, min(.82, a*self.wear*1.25))
        m = max(0., 1-(z-z0)/.9)*self.mud*(.5+n(99)) if z0 < 2 else 0.
        return mix(c, MUD, m) if m > 0 else c

    def skin(self, a, b, z0, z1, mat='plaster_old', tint=None, holes=(), depth=.2, reveal=None, step=2.2, tops=(),
             foot=0., bays=None, key=None, y=0.):
        """Outside wall with real openings and streaks. `bays`=(across, up) draws lod 2 windows. foot: ground height."""
        key = int(a[0]*31+a[1]*17+b[0]*7) if key is None else key
        tint = tint or self.wall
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
            cuts = [step*(k+.75*(h01(self.seed, key, k, 61)-.5)) for k in range(1, int(L/step)+1)] if fine else []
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
                    cut = [xa, *(c for c in cuts if xa+.12 < c < xb-.12), xb]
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
            c = o.get('panel', '7d6b56')
            self.face(rim, 'paint', mul(c, .72) if near else c)
            if near:
                self.face([(a, y-.05, b) for a, _, b in rim], 'mesh', mul(c, 1.45))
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
            if o.get('lit'):                    # open corridor behind the bars, lit all night
                self.face(rim, 'glow', o.get('back', '80817a'), a=o['lit'])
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

    def ledge(self, x0, x1, z, out=.45, h=.1, tint=None, dirt=.7, ends=True, lod1=True):
        """Sunshade slab on a wall frame with the black top every slab here has."""
        if self.lod == 2 or (self.lod and not lod1):
            return
        tint = tint or self.wall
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
            self.face(ring, 'metal', '6f7476')
            self.face([(-.1+(q[0]+.1)*.8, -.368, .28+(q[2]-.28)*.8) for q in ring], 'metal', '8f9495')
            self.face([(q[0]*.35-.065, -.372, .28+(q[2]-.28)*.3) for q in ring[::2]], 'metal', 'dededa')
            self.box(.2, .36, -.375, -.36, .36, .5, 'metal', 'cfcec8', skip='n')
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

    def parapet(self, poly, z, h=.9, t=.2, tint=None, cap=None, mat='plaster_old'):
        """Parapet ring with streaked outside, plain inside and a dark coping."""
        tint = tint or self.wall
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


def dress(p, seed, wear=.5, run=2.6, mud=.35, coat='plaster_old', wall=OFF, line=RED):
    p.__class__ = H
    p.wall, p.line = wall, line                        # wall paint, and the painted line under the windows (None = plain)
    p.coat = coat
    p.seed, p.wear, p.run, p.mud = seed, wear, run, mud
    return p


def grid(L, z0, floors, H_, pitch, w, h, sill=.95, margin=.8, **kw):
    n = max(1, int((L-2*margin+pitch-w)//pitch)) if L > w+2*margin else 0
    s = (L-(n-1)*pitch)/2 if n else 0
    return [dict(x0=s+i*pitch-w/2, x1=s+i*pitch+w/2, z0=z0+f*H_+sill, z1=z0+f*H_+sill+h, **kw) for f in range(floors) for i in range(n)]


def door_spot(p, n, x, y, z, deg=90., label=None, id=None):
    p.spot(id or f'b{n}-door', 'door', x, y, z, deg, label=label or f'Block {n}', block=str(n).upper())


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


def old_wall(p, a, b, z1=EAVE, skip=(), pipes=True, ledges=2, tint=None, ends=(0, 0), **kw):
    """One long wall: evenly spaced timber windows set back under solid bands .42 m proud of the wall, a painted line on each
    sill and downpipes over the bands (photos 6338 and 2018). ends: 1 where the wall meets the next one at an outer corner."""
    tint, D = tint or p.wall, .42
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
                za, zb, u0, u1 = z+2.42, z+HA+.93, -D*ends[0], L+D*ends[1]
                if p.lod:
                    p.face([(u0, -D, za), (u1, -D, za), (u1, -D, zb), (u0, -D, zb)], 'plaster_old', tint)
                else:
                    p.skin((u0, -D), (u1, -D), za, zb, tint=tint, step=1.8, key=f+int(a[0])+71)
                p.face([(0, 0, za), (L, 0, za), (u1, -D, za), (u0, -D, za)], 'plaster', mul(tint, .72))
                p.face([(u0, -D, zb), (u1, -D, zb), (L, 0, zb+.02), (0, 0, zb+.02)], 'concrete', mix(tint, ALGAE, .3+.6*p.wear))
                for e, x, y0, y1 in ((ends[0], 0, 0, -D), (ends[1], L, -D, 0)):
                    if not e:
                        p.face([(x, y0, za), (x, y1, za), (x, y1, zb), (x, y0, zb)], 'plaster', mul(tint, .9))
                if p.line:
                    p.stripe(u0, u1, zb-.13, zb, p.line, D+.02)
        if p.line:
            p.stripe(0, L, FL+.8, FL+.92, p.line, .025)
        if pipes and p.lod == 0:
            for k in range(1, int(L/6.2)+1):
                x = .9+(L-1.8)*round(k*3)/n
                if x < L-.4 and not any(s0 < x < s1 for s0, s1 in skip):
                    p.pipe(x, .2, z1-.2, y=-D-.08, r=.05, tint=mul(tint, .93))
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
    p.prism(rect2(e0, e1, e2, e3).difference(lip), EAVE-.12, EAVE+.121, 'plaster_old', mix(p.wall, ALGAE, .45), top=False, bottom=True)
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
    room = mul(p.wall, .98)
    for f in range(3):
        z = FL+f*HA
        gap = (L/2-1, L/2+1) if f == 0 else None
        spans = [(0, gap[0]), (gap[1], L)] if gap else [(0, L)]
        if p.lod == 2:
            p.face([(0, 0, z-.3), (L, 0, z-.3), (L, 0, z+1), (0, 0, z+1)], 'plaster_old', mul(p.wall, .95))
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
                p.face([(-2, 2, z+3), (L+2, 2, z+3), (L, 0, z+3), (0, 0, z+3)], 'plaster', mul(p.wall, .8))
            p.face([(0, .22, z+2.75), (0, .22, z+3), (L, .22, z+3), (L, .22, z+2.75)][::-1], 'plaster', mul(p.wall, .7))
        # slab edge and beam, streaked
        p.skin((0, 0), (L, 0), z+2.75, z+3.15, tint=None, key=k*10+f+3)
        if f == 0:
            p.face([(0, 0, -1), (L, 0, -1), (L, 0, z), (0, 0, z)], 'concrete', mix('8f8878', ALGAE, .35))
        for a, b in spans:
            p.skin((a, 0), (b, 0), z, z+.78, tint=None, key=k*10+f+6)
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
                p.box(x-.13, x+.13, 0, .24, z+1, z+2.75, 'plaster_old', p.wall, skip='tb')
            else:
                p.face([(x-.13, 0, z+1), (x+.13, 0, z+1), (x+.13, 0, z+2.75), (x-.13, 0, z+2.75)], 'plaster_old', p.wall)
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
# wall paint, line under the windows (None: plain), wear, coat. Owner, Dec 2026: 5 is white and plain, 6 is cream with brown lines.
PAINT = {'5': ('eeece6', None, .16, 'plaster'), '6': ('e9dcc0', '8a4c35', .18, 'plaster')}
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
    wall, line, wear, coat = PAINT.get(n, (OFF, RED, wear*.9, 'plaster_old'))
    dress(p, seed, wear, 2.6, .45 if wear > .3 else .25, coat, wall, line)
    c0, d0, c1, d1 = court
    top = 12.4
    arms = ARMS.get(n, [])
    with old_frame(p, n):
        # wings
        old_wall(p, (0, D), (0, T+BOX), ends=(1, 0))
        old_wall(p, (T, 0), (W, 0), ends=(0, 1))
        old_wall(p, (W, 0), (W, D), ends=(1, 1), skip=[(a[2]-.3, a[3]+.3) for a in arms if a[0] < W+.1])
        old_wall(p, (W, D), (0, D), ends=(1, 1))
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
        body = rect2(0, 0, W, D).difference(rect2(c0-2, d0-2, c1+2, d1+2)).difference(rect2(.75, -1, T-.75, 1.6))
        p.solid(body, -2, EAVE)
        p.solid(rect2(.75, 0, T-.75, 1.6), 3.35, EAVE)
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
                p.ledge(0, L, z+2.42, .5, dirt=.85 if p.wear > .5 else .45)
                if p.line:
                    p.stripe(0, L, z+.8, z+.92, p.line, .025)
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
                p.frame(o['x0']-.12, o['x1']+.12, o['z0']-.12, o['z1']+.12, .12, p.line or mul(p.wall, .86), .1)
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
        p.frame(L/2-1.95, L/2+1.95, 4.7, 9.05, .16, mix(p.line, '3a2a26', .3) if p.line else mul(p.wall, .86), .09)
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
            p.recess(X0, X1, zf, b, d, 'floor_tile' if red else 'plaster', dark if red else mul(p.wall, .93),
                     ('granite', 'e6b8a6') if red else ('concrete', 'a8a295'), back=not red)
            if i:
                p.face([(X1, .14, zf), (X0, .14, zf), (X0, .14, a), (X1, .14, a)], 'plaster', mul(p.wall, .7))
                p.face([(X0, 0, a), (X1, 0, a), (X1, .14, a), (X0, .14, a)], 'concrete', mix(p.wall, ALGAE, .6))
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
    p.face([(m-1, d+.02, FL), (m+1, d+.02, FL), (m+1, d+.02, FL+2.35), (m-1, d+.02, FL+2.35)], 'glass', '4a5552')
    if p.lod == 0:
        for x in (m-1, m-.04, m+.94):
            p.box(x, x+.07, d-.04, d+.02, FL, FL+2.35, 'metal', 'e6dfc8', skip='nbt')
        for z in (FL, FL+.85, FL+2.1, FL+2.28):
            p.box(m-1, m+1, d-.04, d+.02, z, z+.07, 'metal', 'e6dfc8', skip='newb')
    if p.lod == 0:
        approach(p, X0, X1, 0, FL, tint='e6c4b4')
        p.walk([(X0, 0), (X1, 0), (X1, d), (X0, d)], FL)
        for x in (m-1.6, m+1.6):                  # potted plants by the door
            pot(p, x, .45, FL)
        door_spot(p, n, m, d-.55, FL)
        notice(p, X0+.75, d-.03, FL+1.5, 1.1, .8)


def approach(p, x0, x1, y, zf, mat='granite', tint='dcc9b8', rise=.165, run=.3, rails=True):
    """Steps down from a landing edge at y until they reach the finished ground. Returns the number of steps."""
    if p.lod == 2:
        return 0
    oz, m = p.world((0, 0, 0))[2], (x0+x1)/2
    for n in range(40):
        gz = place.ground(*p.world((m, y-n*run))[:2])-oz
        if zf-gz <= n*rise+.03:
            break
    if not n:
        return 0
    r = (zf-gz)/n
    with p.at(0, y, 0):
        p.stairs(x0, x1, -n*run, gz, n, r, run, mat=mat, tint=tint)
        p.box(x0, x1, -n*run, 0, gz-1.2, gz, 'concrete', mix(tint, ALGAE, .3), skip='tb')
        if rails and p.lod == 0 and n > 2:
            for x in (x0+.06, *((m,) if x1-x0 > 5 else ()), x1-.06):
                p.rail([(x, -n*run, gz), (x, 0, zf)], .92, 'bfc3c5', collide=False)
    return n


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
        p.band(box, top+.35, top+.5, .06, 'paint', p.line or mul(p.wall, .8))
    if p.lod == 0:
        p.tank((x0+x1)/2, (y0+y1)/2, top, .7, 1.3)
    p.wear = w0


for _n in OLD:
    piece('b'+_n, {'1': '1st', '2': '2nd', '3': '3rd'}.get(_n, _n+'th')+' Block')(lambda p, lod, n=_n: old_block(p, lod, n))


# --------------------------------------------------------------------------------------------- shared wall types for the later blocks
def gallery(p, a, b, z0, floors, tint, cap, top, bay=3.4, H_=3.15, deep=1.6, bars=False, key=0):
    """Court side with open corridors: solid parapets, columns, doors in the shade behind."""
    L = hypot(b[0]-a[0], b[1]-a[1])
    n = max(1, round(L/bay))
    if p.lod == 2:
        p.skin(a, b, z0-2, top, tint=tint, bays=(n, floors))
        return
    p.skin(a, b, z0-2, z0+.9, tint=tint, key=key)
    with p.along(a, b):
        for f in range(floors):
            z = z0+f*H_
            zt = z+H_-.45 if f < floors-1 else z+H_-.35
            zn = z+H_+.9 if f < floors-1 else top
            p.face([(0, deep, z), (L, deep, z), (L, deep, zt), (0, deep, zt)], 'plaster', [mul(tint, .72), mul(tint, .72), mul(tint, .5), mul(tint, .5)])
            p.face([(0, deep, zt), (L, deep, zt), (L, 0, zt), (0, 0, zt)], 'plaster', mul(tint, .55))
            p.face([(0, 0, z), (0, 0, zt), (0, deep, zt), (0, deep, z)][::-1], 'plaster', mul(tint, .6))
            p.face([(L, 0, z), (L, deep, z), (L, deep, zt), (L, 0, zt)][::-1], 'plaster', mul(tint, .6))
            p.skin((0, 0), (L, 0), zt, zn, tint=tint, key=key+f+1)
            for i in range(n+1):
                x = min(max(L*i/n, .15), L-.15)
                if p.lod == 0:
                    p.box(x-.15, x+.15, 0, .28, z+.9, zt, 'plaster_old', tint, skip='tb')
                else:
                    p.face([(x-.15, 0, z+.9), (x+.15, 0, z+.9), (x+.15, 0, zt), (x-.15, 0, zt)], 'plaster_old', tint)
            if p.lod == 0:
                p.face([(0, .14, z+.9), (0, 0, z+.9), (L, 0, z+.9), (L, .14, z+.9)][::-1], 'concrete', cap)
                p.face([(0, deep, z+.02), (0, .0, z+.02), (L, .0, z+.02), (L, deep, z+.02)][::-1], 'concrete', '9a958a')
                if bars:
                    p.tube([(0, .07, z+1.15), (L, .07, z+1.15)], .02, 'metal', '55585a', 4)
                for i in range(n):
                    x = L*(i+.5)/n
                    c = ('5a3a2a', '6a4a36', '4a3226')[int(3*h01(p.seed, key, f, i))]
                    p.face([(x-1.1, deep-.02, z), (x-.2, deep-.02, z), (x-.2, deep-.02, z+2.1), (x-1.1, deep-.02, z+2.1)], 'paint', c)
                    p.face([(x+.3, deep-.02, z+1), (x+1.2, deep-.02, z+1), (x+1.2, deep-.02, z+2.1), (x+.3, deep-.02, z+2.1)], 'glass', '39454a', a=int(250*h01(key, f, i)))
                    if h01(p.seed, key, f, i, 4) < .3:
                        washing(p, x-1.4, x+1.4, .5, zt-.25, key*50+f*20+i)


def banded(p, a, b, z0, floors, top, tint, band, col=None, pitch=3.3, w=1.5, h=1.4, sill=.95, H_=3.15, hood=0., fascia=1., out=.5,
           skip=(), key=0, step=1.6, win=None, beams=True, low=-2.5):
    """Plain wall with painted floor beams, optional columns, sunshades and a deep roof fascia."""
    L = hypot(b[0]-a[0], b[1]-a[1])
    win = dict(frame='7a5440', timber=1, nx=2, nz=2, bar=.06, d=.2, glass=('343d40', '465154', '2b3336'), ac=0) | (win or {})
    holes = [o for o in grid(L, z0, floors, H_, pitch, w, h, sill, .7, **win) if not any(s0 < o['x1'] and o['x0'] < s1 for s0, s1 in skip)]
    cols = sorted({round((o['x0']+o['x1'])/2, 3) for o in holes})
    if hood and p.lod == 0:
        for o in holes:
            o['hood'], o['hood_tint'] = hood, tint
    p.skin(a, b, low, top, tint=tint, holes=holes, bays=(max(1, len(cols)), floors), tops=[z0+f*H_-.2 for f in range(1, floors)], step=step, key=key)
    if p.lod == 2:
        if fascia:
            with p.along(a, b):
                p.face([(-out, -out, top-fascia), (L+out, -out, top-fascia), (L+out, -out, top), (-out, -out, top)], 'plaster', band)
        return holes
    with p.along(a, b):
        for f in range(1, floors) if beams else ():
            z = z0+f*H_
            if p.lod == 0:
                p.box(0, L, -.12, 0, z-.2, z+.1, 'plaster_old', band, skip='n', top=('concrete', mix(band, ALGAE, .6)))
            else:
                p.stripe(0, L, z-.2, z+.1, band, .1)
        if col and len(cols) > 1:
            for x in [cols[0]-pitch/2, *((q+r)/2 for q, r in zip(cols, cols[1:]) if r-q < pitch*1.5), cols[-1]+pitch/2]:
                if .2 < x < L-.2 and not any(s0 < x < s1 for s0, s1 in skip):
                    if p.lod == 0:
                        p.box(x-.17, x+.17, -.1, 0, .2, top-fascia, 'plaster_old', col, skip='ntb')
                    else:
                        p.stripe(x-.17, x+.17, .2, top-fascia, col, .08)
        if fascia:
            p.box(-out if out > .2 else 0, L+out if out > .2 else L, -out, 0, top-fascia, top, 'plaster_old', band, skip='n', top=('concrete', mix(band, ALGAE, .6)))
        if p.lod == 0:
            p.box(0, L, -.05, 0, low, .3, 'concrete', mix('8a7a68', MUD, .5), skip='nb')
            for i, x in enumerate(cols[1::3]):
                p.pipe(x+pitch/2+.3 if x+pitch/2+.3 < L else L-.2, .1, top-fascia, y=-.17, r=.055)
    return holes


def flat_top(p, poly, z, tint, h=.6, clutter=6, key=0):
    """Weathered flat roof with parapet inside faces, tanks and condensers."""
    p.floor_grid(poly, z, 'concrete', '86827a', 3.6, .2)
    if p.lod < 2:
        inner = poly.buffer(-.25, join_style='mitre')
        for part in sh.get_parts(inner):
            part = sh.orient_polygons(part)
            for ring in (part.exterior, *part.interiors):
                cs = [c[:2] for c in ring.coords]
                for a, b in zip(cs, cs[1:]):
                    p.face([(*b, z), (*a, z), (*a, z+h), (*b, z+h)], 'plaster_old', mix(tint, ALGAE, .4))
        p.flat(poly.difference(inner), z+h, 'concrete', mix(tint, ALGAE, .6))
    x0, y0, x1, y1 = poly.bounds
    room = poly.buffer(-1.6)
    k = n = 0
    while n < clutter and k < clutter*8:
        q = (x0+(x1-x0)*h01(p.seed, key, k, 81), y0+(y1-y0)*h01(p.seed, key, k, 82)); k += 1
        if room.contains(sh.Point(q)):
            n += 1
            if n % 3:
                p.tank(*q, z, .75, 1.5, ('26282a', 'c8c4b6')[n % 2], .4)
            elif p.lod == 0:
                p.heater(*q, z, 180)


# --------------------------------------------------------------------------------------------- D: blocks 9 and 10
B9W, B9R = 'e2ded2', '7e2d28'


@piece('b9', '9th Block')
def b9(p, lod):
    dress(p, 9, .4, 2.4, .4)
    poly = sh.orient_polygons(place.get('9th Block')['poly'])
    z0, top = .3, .3+4*3.15+.9
    with p.at(-p.origin[0], -p.origin[1]):
        E = edges(poly)
        ei = 2                                           # east side, facing the campus road
        a, b = E[ei]
        L = hypot(b[0]-a[0], b[1]-a[1])
        m = 41.5
        for i, (q, r) in enumerate(E):
            banded(p, q, r, z0, 4, top, B9W, B9R, B9R, 3.4, 1.7, 1.45, key=i*20+1, skip=[(m-5.6, m+10.6)] if i == ei else ())
        for i, ring in enumerate(poly.interiors):
            cs = [c[:2] for c in ring.coords]
            for j, (q, r) in enumerate(zip(cs, cs[1:])):
                gallery(p, q, r, z0, 4, B9W, B9R, top, key=200+i*40+j*9)
        flat_top(p, poly, top-.3, B9W, .3, 9)
        p.solid(poly, -2.5, top)
        with p.along(a, b):
            # entrance bay: three tall windows a floor, framed in dark red
            win = [dict(x0=m-3.9+k*2.6, x1=m-2.2+k*2.6, z0=z0+f*3.15+.8, z1=z0+f*3.15+2.6, d=.2, frame='eceae2', nx=3, nz=2, grille=1 if f < 2 else 0,
                        grille_tint='d8d6cc', glass=('4a5558', '5c686a', '39444a')) for f in range(1, 4) for k in range(3)]
            with p.at(m-5.4, -.9):
                X = 10.
                p.skin((0, 0), (X, 0), 3.3, top, tint=B9W, holes=[dict(o, x0=o['x0']-m+5.4, x1=o['x1']-m+5.4) for o in win], bays=(3, 3), key=91)
                p.skin((0, .9), (0, 0), 3.3, top, tint=B9W); p.skin((X, 0), (X, .9), 3.3, top, tint=B9W)
                if lod < 2:
                    for f in range(1, 4):
                        p.box(0, X, -.14, 0, z0+f*3.15-.2, z0+f*3.15+.12, 'plaster_old', B9R, skip='n')
                    for x in (0, X-.35):
                        p.box(x, x+.35, -.14, 0, 3.3, top, 'plaster_old', B9R, skip='ntb')
                    p.box(-.4, X+.4, -.6, .9, top-1, top+.02, 'plaster_old', B9R, skip='n')
                p.sign('BLOCK-9', 5., -.22, z0+2*3.15-.05, 3., .9, bg='a76939', fg='f6f1e6')
                # recessed ground floor with folding doors
                p.box(-.2, X+.2, -1.6, .9, 2.75, 3.35, 'plaster_old', B9R, skip='n')
                p.face([(.3, .85, z0), (X-.3, .85, z0), (X-.3, .85, 2.75), (.3, .85, 2.75)], 'plaster', 'd9cfa8')
                if lod == 0:
                    for k in range(6):
                        x = 1.3+k*1.25
                        dark = k == 3
                        p.face([(x, .8, z0), (x+1.1, .8, z0), (x+1.1, .8, z0+2.1), (x, .8, z0+2.1)], 'paint', '2a2520' if dark else 'cfc39a')
                        if not dark:
                            p.face([(x+.15, .79, z0+1), (x+.95, .79, z0+1), (x+.95, .79, z0+1.95), (x+.15, .79, z0+1.95)], 'glass', '5a676a')
                    p.box(-.2, X+.2, -1.6, .9, -1, z0, 'granite', 'dcc6b6', skip='nb')
                    p.walk([(-.2, -1.6), (X+.2, -1.6), (X+.2, .85), (-.2, .85)], z0)
                    p.light(3, -.4, 2.7, 'tube', 'fff2dc', 1.)
                    door_spot(p, 9, 5.6, .1, z0)
            # louvred stair tower, one storey taller
            with p.at(m+4.6, -1.5):
                X, zt = 6., top+3.4
                hs = [dict(x0=x, x1=x+2, z0=z0+f*3.15+.75, z1=z0+f*3.15+2.55, d=.2, kind='louvre', frame='5a5850', pitch=.18) for f in range(5) for x in (.75, 3.4)]
                p.skin((0, 0), (X, 0), -2, zt, tint=B9W, holes=hs, bays=(2, 5), key=92)
                for q, r in (((0, 5.5), (0, 0)), ((X, 0), (X, 5.5))):
                    p.skin(q, r, -2, zt, tint=B9W, key=93)
                p.skin((X, 5.5), (0, 5.5), top-.4, zt, tint=B9W, key=94)
                p.box(-.6, X+.6, -.7, 6.1, zt, zt+.95, 'plaster_old', B9R, top=('concrete', '6d5a50'))
                if lod < 2:
                    for f in range(1, 5):
                        p.box(0, X, -.12, 0, z0+f*3.15-.2, z0+f*3.15+.12, 'plaster_old', B9R, skip='n')
                    for x in (0, 2.9, X-.3):
                        p.box(x, x+.3, -.16, 0, 0, zt, 'plaster_old', B9R, skip='ntb')
                p.sign('IX.BLOCK', 3., -.78, zt+.48, 3.6, .75, style='letters', fg='8a5a3c')
                p.solid(rect2(0, 0, X, 1.6), -2, zt)


TERRA, BTAN, BCRE = 'b5653f', 'd9b988', 'e9dfc8'


@piece('b10', '10th Block')
def b10(p, lod):
    dress(p, 10, .14, 2.2, .25, 'plaster')
    poly = sh.orient_polygons(place.get('10th Block')['poly'])
    z0, top = .4, .4+4*3.15+.7
    W = dict(frame='7d5a44', timber=1, nx=3, nz=1)
    with p.at(-p.origin[0], -p.origin[1]):
        E = edges(poly)
        cen = min(range(len(E)), key=lambda i: hypot((E[i][0][0]+E[i][1][0])/2-133.3, (E[i][0][1]+E[i][1][1])/2+584.3))
        nx_, pv = (cen+1) % len(E), (cen-1) % len(E)
        for i, (q, r) in enumerate(E):
            if i == cen:
                continue
            L = hypot(r[0]-q[0], r[1]-q[1])
            sk = [(9.5, 28.)] if i == nx_ else [(L-28., L-9.5)] if i == pv else ()
            banded(p, q, r, z0, 4, top, BTAN, TERRA, None, 3.4, 1.7, 1.3, key=i*20+1, skip=sk, win=W, beams=False, hood=.4, fascia=1.2, out=.5)
            if sk:
                x0, x1 = sk[0]
                with p.along(q, r):                      # stepped-forward wing, one parapet higher
                    d, zt = 3., top+1.3
                    P = [(x0, 0), (x0, -d), (x1, -d), (x1, 0)]
                    for j, (s, t) in enumerate(zip(P, P[1:])):
                        banded(p, s, t, z0, 4, zt, BTAN, TERRA, TERRA if j == 1 else None, 3.5, 2.2, 1.35, key=i*20+5+j, fascia=1.4, out=.45, beams=False, hood=0,
                               win=dict(frame='5f4334', timber=1, nx=4, nz=1, glass=('3a3f40', '2e3436', '4c4a42')))
                        if j == 1 and lod < 2:
                            for f in range(1, 5):
                                for k in range(5):       # projecting box panels in a staggered pattern
                                    xx = x0+.3+k*3.62
                                    if xx+2.9 < x1:
                                        s_ = .32 if (k+f) % 2 else .14
                                        zz = z0+f*3.15-.75
                                        p.box(xx+.25, xx+3.1, -d-s_, -d, zz, zz+.75, 'plaster_old', BCRE if (k+f) % 2 else BTAN, skip='n', top=('concrete', TERRA))
                    p.flat(rect2(x0, -d, x1, 1), zt-.35, 'concrete', '86827a')
                    p.skin((x1, 1), (x0, 1), top-.4, zt, tint=BTAN, key=i+300)
                    p.solid(rect2(x0, -d, x1, 0), -2, zt)
        for i, ring in enumerate(poly.interiors):
            cs = [c[:2] for c in ring.coords]
            for j, (q, r) in enumerate(zip(cs, cs[1:])):
                gallery(p, q, r, z0, 4, BCRE, TERRA, top, key=400+i*40+j*9)
        flat_top(p, poly, top-.3, BTAN, .3, 12)
        p.solid(poly, -2.5, top)
        a, b = E[cen]
        with p.along(a, b) as L:
            m, zf = L/2, top+.4
            win = [dict(x0=m+s*1.95-1.6, x1=m+s*1.95+1.6, z0=3.9+f*3.12, z1=6.86+f*3.12, d=.25, frame='d9ddd9', nx=4, nz=4, bar=.045, glass=('33434a', '41535b', '53666d'))
                   for f in range(3) for s in (-1, 1)]
            p.skin((0, 0), (L, 0), -2, zf-1.3, tint=BCRE, holes=win, bays=(2, 3), key=95)
            for x, s in ((m-4.4, -1), (m+4.4, 1)):        # white fins angled out either side of the glazing
                q, r = (x, 0.), (x+s*1.5, -3.6)
                pts = [q, r, (r[0]+s*.3, r[1]+.12), (q[0]+s*.3, q[1])]
                p.prism(sh.orient_polygons(Polygon(pts)), 0, zf-1.3, 'plaster', 'f0ead9', top=False)
                p.solid(Polygon(pts), -1, zf)
            # five-sided fascia bridging the bay
            F = [(-2.6, -2.2), (m-5.7, -4.), (m+5.7, -4.), (L+2.6, -2.2)]
            for u, v in zip(F, F[1:]):
                with p.along(u, v) as q:
                    p.face([(0, 0, zf-1.3), (q, 0, zf-1.3), (q, 0, zf), (0, 0, zf)], 'plaster_old', TERRA)
            slab = Polygon([*F, (L+2.6, 1), (-2.6, 1)])
            p.flat(slab, zf, 'concrete', '8a857a'); p.flat(slab, zf-1.3, 'plaster', 'd8cdb4', up=False)
            p.sign('X.BLOCK', m, -4.14, zf-.2, 7.2, 1.7, style='letters', fg='f4f4f2')
            p.sign('BLOCK-10', m, -.36, 6.96, 3.4, .9, bg='a98a5e', fg='ffffff')
            if lod == 0:
                p.box(m-1.7, m+1.7, -.33, 0, 6.5, 7.42, 'paint', '9a7c52', skip='n')
            # porch: two overlapping slabs with terracotta edges and three stub posts
            for x0, x1, d, z in ((m-7.2, m+1.6, 5.6, 3.15), (m-.6, m+7.4, 6.4, 2.95)):
                p.box(x0, x1, -d, 0, z, z+.38, 'plaster_old', TERRA, skip='n', top=('concrete', '8d7f6c'))
                p.box(x0+.15, x1-.15, -d+.15, 0, z-.12, z, 'plaster', 'cfc6b2', skip='nt')
            if lod < 2:
                for x in (m-1., m-.35, m+3.2):
                    p.box(x-.2, x+.2, -5.2, -4.8, 3.5, 4.05, 'plaster', TERRA, skip='b')
                for x in (m-6.2, m-2.2, m+2., m+6.4):
                    p.box(x-.25, x+.25, -4.9, -4.4, -1, 3.05, 'plaster', BCRE, skip='tb')
                    p.solid(rect2(x-.25, -4.9, x+.25, -4.4), -1, 3.2)
            p.box(m-6.8, m+7., -5.2, 0, -1.5, z0, 'granite', 'dcc9b8', skip='nb')
            p.face([(m-2.2, -.05, z0), (m+2.2, -.05, z0), (m+2.2, -.05, z0+2.4), (m-2.2, -.05, z0+2.4)], 'glass', '39464a', a=210)
            if lod == 0:
                for k in range(5):
                    p.box(m-2.2+k*1.1-.04, m-2.2+k*1.1+.04, -.12, -.05, z0, z0+2.4, 'metal', 'e9e6da', skip='nb')
                p.box(m-2.2, m+2.2, -.12, -.05, z0+2.34, z0+2.42, 'metal', 'e9e6da', skip='n')
                approach(p, m-3, m+3, -5.2, z0, rails=False)
                p.walk([(m-6.8, -5.2), (m+7, -5.2), (m+7, 0), (m-6.8, 0)], z0)
                p.light(m-3, -2.5, 3, 'tube', 'fff2dc', 1.); p.light(m+3, -2.5, 2.8, 'tube', 'fff2dc', 1.)
                notice(p, m+4, -.08, z0+1.5, 1.4, 1.); notice(p, m-4, -.08, z0+1.5, 1.2, .9)
                door_spot(p, 10, m, -.8, z0)


# --------------------------------------------------------------------------------------------- B: small later bars, exteriors are a GUESS
def small_bar(p, lod, name, n, floors, door, tint, band, seed, extra=False, z0=.45):
    """GUESS: no photo of blocks 7, 8 and 11 exists, so they speak the Block 9 language."""
    dress(p, seed, .42, 2.4, .4)
    poly = sh.orient_polygons(place.get(name)['poly'])
    if n == '11':
        poly = Polygon([c for i, c in enumerate(poly.exterior.coords[:-1]) if i != 4])
    top = z0+floors*3.15+.8
    with p.at(-p.origin[0], -p.origin[1]):
        E = edges(poly)
        for i, (a, b) in enumerate(E):
            L = hypot(b[0]-a[0], b[1]-a[1])
            m = L*door[1]
            sk = [(m-2.4, m+2.4)] if i == door[0] else ()
            banded(p, a, b, z0, floors, top, tint, band, None if i % 2 else band, 3.3, 1.5, 1.35, key=i*20+seed, skip=sk, fascia=.8, out=.45,
                   win=dict(ac=.28, frame='e6e3da', timber=0, nx=2, nz=1, grille=1, grille_tint='6a5a50'))
            if not sk:
                continue
            with p.along(a, b):
                hs = [dict(x0=.9, x1=3.5, z0=z0+f*3.15+.9, z1=z0+f*3.15+2.5, d=.15, kind='louvre', frame='cfcabb') for f in range(1, floors)]
                p.box(m-2.5, m-2.2, -.5, 0, 0, top+1.2, 'plaster_old', tint, skip='nb'); p.box(m+2.2, m+2.5, -.5, 0, 0, top+1.2, 'plaster_old', tint, skip='nb')
                p.skin((m-2.2, -.3), (m+2.2, -.3), z0+2.6, top+1.2, tint=tint, holes=hs, key=96) if lod < 2 else None
                p.box(m-2.5, m+2.5, -.5, 3, top+1.2, top+1.5, 'plaster_old', band)
                p.box(m-2.9, m+2.9, -2.6, 0, z0+2.55, z0+3., 'plaster_old', band, skip='n', top=('concrete', '8a7c70'))
                p.sign(f'BLOCK-{n}', m, -2.68, z0+3.35, 3., .8, bg='765130', fg='f2ead8')
                p.box(m-2.9, m+2.9, -2.6, 0, -1.5, z0, 'granite', 'dcc9b8', skip='nb')
                p.face([(m-1.1, -.32, z0), (m+1.1, -.32, z0), (m+1.1, -.32, z0+2.2), (m-1.1, -.32, z0+2.2)], 'glass', '39464a', a=190)
                p.skin((m-2.2, -.3), (m+2.2, -.3), z0, z0+2.6, 'plaster', mul(tint, .92), key=97)
                if lod == 0:
                    p.box(m-1.5, m+1.5, -2.66, -2.6, z0+2.95, z0+3.8, 'paint', '6b4a2c')
                    for x in (m-1.1, m-.04, m+1.03):
                        p.box(x, x+.08, -.38, -.32, z0, z0+2.2, 'metal', 'e6e3da', skip='nb')
                    p.box(m-1.1, m+1.1, -.38, -.32, z0+2.12, z0+2.2, 'metal', 'e6e3da', skip='n')
                    for x in (m-2.7, m+2.7):
                        p.box(x-.16, x+.16, -2.5, -2.18, z0, z0+2.55, 'plaster', tint, skip='tb')
                        p.solid(rect2(x-.16, -2.5, x+.16, -2.18), z0, z0+2.6)
                    approach(p, m-1.8, m+1.8, -2.6, z0)
                    p.walk([(m-2.9, -2.6), (m+2.9, -2.6), (m+2.9, 0), (m-2.9, 0)], z0)
                    p.light(m, -1.4, z0+2.5, 'tube', 'fff2dc', 1.)
                    pot(p, m-2.1, -2.2, z0); pot(p, m+2.1, -2.2, z0)
                    door_spot(p, n, m, -.95, z0)
        flat_top(p, poly, top-.3, tint, .3, 5)
        p.solid(poly, -2.5, top)
        if extra:                                        # the small fifth-floor TV room of Block 8
            c = poly.centroid
            a, b = E[1]
            r = place.rect(c.x, c.y, 7, 5, degrees(atan2(b[1]-a[1], b[0]-a[0])))
            for i, (u, v) in enumerate(edges(r)):
                banded(p, u, v, top-.3, 1, top+2.9, tint, band, None, 2.4, 1.2, 1.2, key=300+i, fascia=.4, out=.3, low=top-.4, beams=False)
            p.flat(r, top+2.8, 'concrete', '86827a')
            p.solid(r, top-.3, top+2.9)


for _n, _a in {'7': ('Block 7', '7', 4, (0, .5), 'e0dacb', '8a4a3c', 7), '8': ('Block 8', '8', 4, (1, .82), 'e4d9bd', '7e2d28', 8, True, 1.35),
               '11': ('11th Block', '11', 3, (3, .5), 'dcd9cf', '6f3a30', 21)}.items():
    piece('b'+_n, _a[0])(lambda p, lod, a=_a: small_bar(p, lod, *a))


# --------------------------------------------------------------------------------------------- H: louvred blocks 22 and 21
UNITS = dict(G=5.6, L=2.2, W=1.9, H=2.2, P=3.9, N=2., Y=2.2)


def louvred(p, a, b, pat, z0, floors, top, tint, louvre, key, dark, skip=None, ledge=None):
    """Pattern wall: G stair glazing, L full-height louvre, W window, H hooded window, P plumbing bay with vents."""
    L = hypot(b[0]-a[0], b[1]-a[1])
    if p.lod == 2:
        return p.skin(a, b, -2.5, top, tint=tint, bays=(max(1, sum(k in 'WHGL' for k in pat)), floors))
    s = L/sum(UNITS[k] for k in pat)
    holes, panels, x = [], [], 0.
    win = dict(frame='f1f0ea', nx=2, nz=1, d=.2, bar=.06, curtain=(.4, '77808a', '8a8f98', 'd8d2c4', 'a8988a'), glass=('46555b', '3a474c', '5a6a70'), hood_tint=tint)
    for i, k in enumerate(pat):
        w = UNITS[k]*s
        c = x+w/2
        for f in range(floors):
            z = z0+f*3.15
            if skip and f == 0 and skip[0] < c < skip[1]:
                continue
            if k == 'G' and f:
                holes.append(dict(win, x0=c-2.6, x1=c+2.6, z0=z+.35, z1=z+2.75, nx=6, nz=2, curtain=None, glass=('41525a', '556870', '35444b')))
            elif k == 'W':
                holes.append(dict(win, x0=c-.75, x1=c+.75, z0=z+.95, z1=z+2.45, grille=f == 0))
            elif k == 'H':
                holes.append(dict(win, x0=c-.65, x1=c+.65, z0=z+.95, z1=z+2.3, hood=.55, grille=f == 0, ac=.12))
            elif k == 'P':
                for u in (-1.05, 1.05):
                    holes.append(dict(x0=c+u-.24, x1=c+u+.24, z0=z+1.3, z1=z+2.35, d=.1, kind='louvre', frame=louvre))
            elif k in 'LY':
                panels.append((c, z, k == 'Y' and f == 0))
        x += w
    led = ledge or z0+3.15
    p.skin(a, b, -2.5, top, tint=tint, holes=holes, tops=[led-.15], key=key, step=1.4)
    with p.along(a, b):
        for c, z, yel in panels:                       # louvre panel standing just proud of the wall
            x0, x1, y = c-1.05, c+1.05, -.14
            if yel:
                p.box(x0, x1, y, 0, z+.06, z+3.0, 'paint', 'dfac5b', skip='n')
                continue
            p.face([(x0, y, z+.06), (x1, y, z+.06), (x1, y, z+3.04), (x0, y, z+3.04)], 'paint', mul(louvre, .62) if p.lod == 0 else mul(louvre, .9))
            if p.lod == 0:
                for u in (x0, x1):
                    q = [(u, 0, z+.06), (u, y, z+.06), (u, y, z+3.04), (u, 0, z+3.04)]
                    p.face(q if u == x0 else q[::-1], 'paint', louvre)
                n = 17
                for k in range(n):
                    q = z+.1+2.9*k/n
                    p.face([(x0, y-.05, q), (x1, y-.05, q), (x1, y-.005, q+.13), (x0, y-.005, q+.13)], 'metal', louvre)
                for u in (x0, c-.03, x1-.06):
                    p.face([(u, y-.055, z+.06), (u+.06, y-.055, z+.06), (u+.06, y-.055, z+3.04), (u, y-.055, z+3.04)], 'metal', mul(louvre, 1.05))
        t = mix(tint, ALGAE, .3)
        p.box(0, L, -.3, 0, led-.15, led, 'plaster_old', t, skip='n', top=('concrete', mix(tint, ALGAE, .7)))
        if p.lod == 0:
            p.box(0, L, -.05, 0, -2.5, .35, 'concrete', mix(tint, MUD, .55), skip='nb')
            for k in range(2, int(L/8)):
                if h01(p.seed, key, k) < .7:
                    p.pipe(k*8+.4, .2, top-.3, r=.055, y=-.09)


def reps(L):
    if L < 6:
        return 'N'
    n = max(1, round(L/10.5))
    return ('HLHP'*n)[:-1] if L-10.5*n < -2 else 'HLHP'*n


def louvre_block(p, lod, name, n, floors, z0, tint, louvre, dark, front, seed, wear, portal, border, yellow_panel=False, coat='plaster_old'):
    dress(p, seed, wear, 2.6, .35 if wear > .15 else .15, coat)
    poly = sh.orient_polygons(place.get(name)['poly'])
    top = z0+floors*3.15+.6
    with p.at(-p.origin[0], -p.origin[1]):
        E = edges(poly)
        for i, (a, b) in enumerate(E):
            L = hypot(b[0]-a[0], b[1]-a[1])
            if i == front:
                half = 'LWLP'+'HLHP'*max(1, round((L/2-13)/10.5))
                pat = half[::-1]+'G'+half
                if yellow_panel:
                    pat = half[::-1]+'GY'+half[1:]
                louvred(p, a, b, pat, z0, floors, top, tint, louvre, i*13+1, dark, skip=(L/2-3, L/2+3))
            else:
                louvred(p, a, b, reps(L), z0, floors, top, tint, louvre, i*13+1, dark)
        flat_top(p, poly, top-.6, tint, .6, 5)
        p.solid(poly, -2.5, top)
        a, b = E[front]
        with p.along(a, b) as L:
            m = L/2
            hr = rect2(m-3.4, .05, m+3.4, 6)              # stair head room
            for u, v in edges(hr):
                p.skin(u, v, top-.65, top+2.4, tint=tint, key=int(u[0])+400)
            p.floor_grid(hr, top+2.4, 'concrete', '8a867e')
            p.solid(hr, top-.6, top+2.4)
            if lod == 0:                                  # long white pipe run and horizontal solar tanks
                p.tube([(2, 4.5, top-.3), (L-2, 4.5, top-.3)], .11, 'metal', 'e6e6e2', 6)
                p.tube([(2, 4.9, top-.35), (L-2, 4.9, top-.35)], .07, 'metal', 'd9d9d4', 5)
                for k in range(int(L/11)):
                    x = 5+k*11+3*h01(seed, k)
                    if abs(x-m) > 6:
                        p.heater(x, 7.4, top-.6, 0)
                        p.tube([(x-1.1, 8.3, top+.65), (x+1.1, 8.3, top+.65)], .32, 'paint', 'f0f0ec', 8)
            square_portal(p, n, m, z0, tint, border, dark, portal)


def square_portal(p, n, m, z0, tint, border, dark, w):
    """Square frame one and a half floors high over wide dark steps, glazed doors behind."""
    lod, d, h = p.lod, 2.3, z0+4.35
    x0, x1 = m-w/2, m+w/2
    for u in (x0, x1-1.):
        p.box(u, u+1., -d, 0, -1.5, h, 'plaster_old', border, skip='nb')
        p.solid(rect2(u, -d, u+1., 0), -1.5, h)
    p.box(x0+1, x1-1, -d, 0, h-1.05, h, 'plaster_old', border, skip='newb' if lod == 2 else 'new', top=('concrete', mix(border, ALGAE, .5)))
    p.box(x0-.2, x1+.2, -d-.6, 0, -1.5, z0, 'granite_dark', 'e8e4de', skip='nb', top=('granite', 'cdbfae'))
    p.sign(f'BLOCK-{n[:2]}', m, -1.24, z0+2.95, 3.2, .62, style='letters', fg='f4f2ee')
    if lod == 2:
        return
    p.box(m-2.6, m+2.6, -1.2, 0, z0+2.5, z0+3.35, 'paint', dark, skip='n')
    p.face([(m-3.6, -.03, z0), (m+3.6, -.03, z0), (m+3.6, -.03, z0+2.5), (m-3.6, -.03, z0+2.5)], 'glass', '3f4d52', a=215)
    if lod:
        return
    for k in range(7):
        x = m-3.6+1.2*k
        p.box(x-.04, x+.04, -.1, -.03, z0, z0+2.5, 'metal', 'e4e4df', skip='nb')
    for z in (z0, z0+2.1, z0+2.44):
        p.box(m-3.6, m+3.6, -.1, -.03, z, z+.07, 'metal', 'e4e4df', skip='n')
    approach(p, x0+1.2, x1-1.2, -d-.6, z0, 'granite_dark', 'e8e4de', .17, .27)
    gz = place.ground(*p.world((x1+6, -1.6))[:2])-p.world((0, 0, 0))[2]
    p.walk([(x0-.2, -d-.6), (x1+.2, -d-.6), (x1+.2, 0), (x0-.2, 0)], z0)
    for x in (x0+1.35, x1-1.35):
        pot(p, x, -d+.6, z0, .26)
    # ramp along the building on the right-hand side
    rl = max(3., (z0-gz)*8)
    p.walk([(x1+.2, -2.4), (x1+rl, -2.4), (x1+rl, -.9), (x1+.2, -.9)], [z0, gz, gz, z0])
    p.face([(x1+.2, -2.4, z0), (x1+rl, -2.4, gz), (x1+rl, -.9, gz), (x1+.2, -.9, z0)], 'concrete', 'b5aea0')
    p.face([(x1+.2, -2.4, gz-.4), (x1+rl, -2.4, gz-.4), (x1+rl, -2.4, gz), (x1+.2, -2.4, z0)], 'concrete', '9f988a')
    p.rail([(x1+.2, -2.4, z0), (x1+rl, -2.4, gz)], .95, 'c4c8ca')
    p.light(m-2, -2.4, z0+3.2, 'tube', 'f4f4ff', 1.); p.light(m+2, -2.4, z0+3.2, 'tube', 'f4f4ff', 1.)
    notice(p, m+4., -.03, z0+1.5, .7, 1.)
    door_spot(p, n, m, -.85, z0)


@piece('b22', 'Block 22')
def b22(p, lod):
    louvre_block(p, lod, 'Block 22', '22', 5, .45, 'e9e8e3', 'c9c1b0', '3a3d42', 8, 22, .1, 11., 'eeede8', True, 'plaster')        # repainted August 2026


# Block 21: two bars and a taller link between them. Measured on three aerial photos of the TechShop (2026): mustard walls with pale bays, teal
# sheet roofs on posts, open terraces with solar heaters, black tanks on a steel frame over the link. The far north end is a guess.
MUST, PALE, TEAL = 'c89f1f', 'd6c67c', '74968f'
F21, T21 = 3.15, .6+5*3.15+.45                             # floor pitch, wall top above the pad


def banded21(p, a, b, pat, z0, key):
    """Wall of bands: M plain mustard, B pale bay with a window pair on each floor, V narrow pale bay with small vents, W one window on mustard."""
    units = dict(M=2.55, B=3.35, V=1.35, W=3.6)
    top = z0+T21-.6
    with p.along(a, b) as L:
        s = L/sum(units[k] for k in pat)
        x = 0.
        win = dict(frame='f2f2ec', nx=2, nz=1, d=.14, bar=.055, curtain=(.3, '77808a', '8a8f98', 'd8d2c4', 'a8988a'), glass=('3d4a50', '46555b', '34424a', '7fa3b8'))
        for i, k in enumerate(pat):
            w = units[k]*s
            x0, x1, c = x, x+w, x+w/2
            x += w
            tint = PALE if k in 'BV' else MUST
            if p.lod == 2:
                if k == 'B':
                    p.skin((x0, 0), (x1, 0), -2.5, z0, tint=tint); p.skin((x0, 0), (x1, 0), z0+5*F21, top, tint=tint)
                    p.skin((x0, 0), (x1, 0), z0, z0+5*F21, tint=tint, bays=(2, 5))
                else:
                    p.skin((x0, 0), (x1, 0), -2.5, top, tint=tint)
                continue
            holes = []
            for f in range(5):
                z = z0+f*F21
                if k == 'B':
                    holes += [dict(win, x0=w/2+u-.7, x1=w/2+u+.7, z0=z+1.08, z1=z+2.24) for u in (-.84, .84)]
                elif k == 'W':
                    holes.append(dict(win, x0=w/2-.7, x1=w/2+.7, z0=z+1.08, z1=z+2.24)) if f else None
                elif k == 'V':
                    holes.append(dict(x0=w/2-.42, x1=w/2+.42, z0=z+1.6, z1=z+2.15, d=.12, kind='louvre', frame='5c5a52'))
            p.skin((x0, 0), (x1, 0), -2.5, top, tint=tint, holes=holes, key=key*31+i, step=1.7)
            if p.lod:
                continue
            for f in range(5):
                z = z0+f*F21
                if k == 'B':
                    p.box(c-1.6, c+1.6, -.07, 0, z+1.0, z+1.08, 'plaster', mul(PALE, .9), skip='n')
                    if not f:
                        p.box(x0, x1, -.3, 0, z+2.36, z+2.48, 'plaster', PALE, skip='n', top=('concrete', mix(PALE, ALGAE, .35)))
                if k in 'BW':                              # a few sashes pushed open at the bottom
                    for u in ((-.84, .84) if k == 'B' else (0,)):
                        for q in (-.34, .34):
                            if (k == 'B' or f) and h01(p.seed, key, i, f, int(u*50+q*100)) < .1:
                                l, r, t, o = c+u+q-.32, c+u+q+.32, z+2.2, .22
                                P = [(l, -.03-o, z+1.16), (r, -.03-o, z+1.16), (r, -.03, t), (l, -.03, t)]
                                p.face(P, 'paint', 'eef0ec'); p.face(P[::-1], 'paint', 'dfe2de')
                                p.face([(l+.05, -.04-o*.95, z+1.21), (r-.05, -.04-o*.95, z+1.21), (r-.05, -.04-o*.05, t-.05), (l+.05, -.04-o*.05, t-.05)], 'paint', 'a9c3cf')
            if k == 'B':
                for q in range(4):                         # split units on the ground slab
                    if h01(p.seed, key, i, q, 5) < .8:
                        p.ac(x0+.5+q*.8, .06)
        if p.lod < 2:
            for z, d, h, c in ((z0+3*F21+2.42, .06, .12, mul(MUST, .9)), (z0+F21+2.42, .16, .16, mul(MUST, 1.08))):
                p.box(0, L, -d, 0, z, z+h, 'plaster', c, skip='n', top=('concrete', mix(MUST, ALGAE, .3)))
        if p.lod == 0:
            for u in (.25, .5, L-.3):
                p.pipe(u, -.3, top-.1, r=.06, y=-.1, tint='6f7472')
            p.box(0, L, -.04, 0, -2.5, .3, 'concrete', mix(MUST, MUD, .5), skip='nb')


def bar21(p, W, S, E, N, open_, z0, second=False):
    """One bar with corners W->S side wall, S->E end wall, E->N side wall; the N-W end meets the link. open_: share of the first (or second) side's roof left open."""
    lod, top = p.lod, z0+T21-.6
    side = 'MBMBMBMVMBMBMBM'
    banded21(p, W, S, side, z0, 1); banded21(p, S, E, 'MMVMM', z0, 2); banded21(p, E, N, side, z0, 3)
    poly = sh.orient_polygons(sh.Polygon([W, S, E, N]))
    p.solid(poly, -2.5, top)
    p.floor_grid(poly, top-.5, 'concrete', '8e8a80', 3.6, .2)
    inner = sh.orient_polygons(poly.buffer(-.2, join_style='mitre'))
    p.flat(poly.difference(inner), top, 'concrete', mix(MUST, ALGAE, .35))
    if lod < 2:
        for a, b in edges(inner):
            p.face([(*b, top-.5), (*a, top-.5), (*a, top), (*b, top)], 'plaster', mul(MUST, .8))
    # sheet roof: hip at the outer end, ridge up to the link
    mid = lambda a, b, t=.5: (a[0]+(b[0]-a[0])*t, a[1]+(b[1]-a[1])*t)
    def out(a, b, c, o=.75):                               # corner b pushed out past both walls
        return tuple(b[i]+(b[i]-a[i])/hypot(b[0]-a[0], b[1]-a[1])*o+(b[i]-c[i])/hypot(b[0]-c[0], b[1]-c[1])*o for i in (0, 1))
    s, e = out(W, S, E), out(S, E, N)
    k = .75/hypot(S[0]-E[0], S[1]-E[1])
    w, n = mid(W, N, -k), mid(N, W, -k)
    posts = ((W, S), (S, E), (E, N))
    if second:
        s, e, w, n, W, S, E, N = e, s, n, w, N, E, S, W
    eave, rise = top+.5, 1.75
    r0, r1 = mid(mid(s, e), mid(w, n), .19), mid(w, n)
    H = lambda q, z: (*q, z)
    cut = mid(w, s, open_)
    rc = mid(r1, r0, open_)
    # `eave` side faces: closed side, end hip, and the first side with its open terrace
    F = [[H(e, eave), H(n, eave), H(r1, eave+rise), H(r0, eave+rise)], [H(s, eave), H(e, eave), H(r0, eave+rise)],
         [H(cut, eave), H(s, eave), H(r0, eave+rise), H(rc, eave+rise)]]
    for i, q in enumerate(F):
        q = q[::-1] if second else q
        p.face(q, 'sheet_metal', (TEAL, mul(TEAL, 1.12), mul(TEAL, 1.05))[i])
        if lod < 2:
            p.face([(a, b, c-.05) for a, b, c in q][::-1], 'sheet_metal', mul(TEAL, .5))
    if lod == 2:
        return
    ring = [cut, s, e, n]
    for a, b in zip(ring, ring[1:]):
        p.tube([H(a, eave-.03), H(b, eave-.03)], .075, 'metal', 'e4e8e6', 5 if lod == 0 else 3)
    if lod:
        return
    for a, b in posts:                                     # posts and rail under the eave
        L = hypot(b[0]-a[0], b[1]-a[1])
        m = round(L/2.6)
        for i in range(m+1):
            q = mid(a, b, (i*L/m*.985+.1)/L)
            p.tube([H(q, top-.05), H(q, eave+.12)], .035, 'metal', '4a4d4c', 4)
        p.tube([H(mid(a, b, .004), eave+.1), H(mid(a, b, .996), eave+.1)], .03, 'metal', '3d403f', 4)
    if open_ > .05:                                        # steel frame and heaters on the open terrace
        for t in (0., .5, 1.):
            a, b = mid(w, s, open_*t), mid(r1, r0, open_*t)
            p.tube([H(b, top-.5), H(b, eave+rise-.06)], .05, 'metal', '4a4d4c', 5)
            p.tube([H(a, eave), H(b, eave+rise-.08)], .04, 'metal', '4a4d4c', 4)
        L = hypot(W[0]-S[0], W[1]-S[1])*open_
        for i in range(int(L/2.7)):
            for v in (.2, .36):
                q = mid(mid(W, S, open_*(i+.6)/max(1, int(L/2.7))), mid(N, E, open_*(i+.6)/max(1, int(L/2.7))), v)
                p.heater(*q, top-.5, 12)
                with p.at(*q, top-.5, 12):
                    p.tube([(-.95, .82, 1.32), (.95, .82, 1.32)], .24, 'paint', 'eceeea', 8)


def link21(p, z0):
    """Taller middle part: door on the lawn side, two-storey porch with a flat canopy on the road side, water tanks on a steel frame."""
    lod = p.lod
    a, b, c, d = (6.8, -212.4), (20.7, -209.), (17.8, -202.), (5.6, -206.1)
    poly = sh.orient_polygons(sh.Polygon([a, b, c, d]))
    top = z0+T21-.6
    crown = top+2.75
    p.solid(poly, -2.5, crown)
    for q0, q1, key in ((b, c, 5), (d, a, 6)):
        banded21(p, q0, q1, 'WM' if key == 5 else 'M', z0, key)
        p.skin(q0, q1, top, crown, tint=MUST, key=key+40, step=1.7)
    for q0, q1, key in ((a, b, 7), (c, d, 8)):
        p.skin(q0, q1, top-.55, crown, tint=MUST, key=key+40, step=1.7)
    p.floor_grid(poly, crown-.5, 'concrete', '8e8a80', 3.6, .2)
    inner = sh.orient_polygons(poly.buffer(-.2, join_style='mitre'))
    p.flat(poly.difference(inner), crown, 'concrete', mix(MUST, ALGAE, .35))
    if lod < 2:
        for u, v in edges(inner):
            p.face([(*v, crown-.5), (*u, crown-.5), (*u, crown), (*v, crown)], 'plaster', mul(MUST, .8))
    with p.along(a, b) as L:                               # tank stand: two rows of four, and one pale blue panel tank
        z, h = crown-.5, 2.1
        for k in range(4):
            x = 4.2+k*2.3+(.6 if k > 1 else 0)
            for y in (2.1, 4.3):
                if lod < 2:
                    p.tank(x, y, z+h, .92, 1.75, '1f2224', 0)
                else:
                    p.box(x-.8, x+.8, y-.8, y+.8, z+h, z+h+1.65, 'paint', '1f2224', skip='b')
            if lod == 0:
                for u in (x-1., x+1.):
                    for y in (1.1, 3.2, 5.3):
                        p.tube([(u, y, z), (u, y, z+h)], .045, 'metal', '3a3533', 4)
                    p.tube([(u, 1.1, z+.2), (u, 5.3, z+h-.1)], .025, 'metal', '3a3533', 3)
                for y in (1.1, 3.2, 5.3):
                    p.box(x-1.08, x+1.08, y-.05, y+.05, z+h-.12, z+h, 'metal', '3a3533')
                p.tube([(x-1., 1.1, z+.2), (x+1., 1.1, z+h-.1)], .025, 'metal', '3a3533', 3)
        p.box(1., 3., 1.6, 4., z+.6, z+2.7, 'paint', 'a9c2cf', skip='b')
        if lod == 0:
            for u in (1.05, 1.68, 2.32, 2.95):
                for y in (1.7, 2.8, 3.9):
                    p.tube([(u, y, z), (u, y, z+.6)], .04, 'metal', '3a3533', 4)
                p.box(u-.025, u+.025, 1.56, 1.6, z+.6, z+2.7, 'paint', '8fabba', skip='n')
            for h2 in (1.3, 2.):
                p.box(1., 3., 1.56, 1.6, z+h2-.025, z+h2+.025, 'paint', '8fabba', skip='n')
    for (q0, q1), n, m_, porch in (((b, c), '21S', 5.2, False), ((d, a), '21', None, True)):
        with p.along(q0, q1) as L:
            m = L/2
            D = 2.5 if porch else 1.7
            w = 2.1 if porch else 1.9
            y = -.04
            p.box(m-w-.3, m+w+.3, -D-.5, 0, -1.5, z0, 'granite_dark', 'e8e4de', skip='nb', top=('granite', 'cdbfae'))
            H_ = z0+(F21+2.55 if porch else 3.05)
            if porch:                                      # side walls, wall over the opening, canopy
                for u, s in ((m-w, 1), (m+w-.3, -1)):
                    p.box(u, u+.3, -D, 0, z0, H_, 'plaster', MUST, skip='nb')
                    p.solid(rect2(u, -D, u+.3, 0), -1.5, H_)
                p.box(m-w+.3, m+w-.3, -D, -D+.25, z0+2.75, H_, 'plaster', MUST, skip='ew')
                if lod == 0:
                    p.box(m-1., m+1., -D-.03, -D+.02, z0+4.15, z0+5.2, 'paint', 'f2f2ec', skip='n')
                    for u in (-.94, .04):
                        p.face([(m+u, -D-.04, z0+4.21), (m+u+.9, -D-.04, z0+4.21), (m+u+.9, -D-.04, z0+5.14), (m+u, -D-.04, z0+5.14)], 'glass', '46555b', a=200)
            else:
                for u in (m-w, m+w-.22):
                    p.box(u, u+.22, -D, -D+.22, z0, H_, 'plaster', '7a2b26', skip='tb')
                    p.solid(rect2(u, -D, u+.22, -D+.22), -1.5, H_)
            p.box(m-w-.6, m+w+.6, -D-.7, 0, H_, H_+.2, 'plaster', mul(MUST, 1.06), skip='n', top=('concrete', mix(MUST, ALGAE, .5)))
            p.face([(m-1.6, y, z0), (m+1.6, y, z0), (m+1.6, y, z0+2.5), (m-1.6, y, z0+2.5)], 'glass', '3f4d52', a=215)
            p.sign('BLOCK-21', m, (-D-.03 if porch else -D-.72), (z0+3.1 if porch else H_+.42), 2.6, .5, style='letters', fg='f4f2ee' if porch else '7a2b26')
            if lod == 0:
                for u in (-1.6, -.82, -.03, .76, 1.54):
                    p.box(m+u, m+u+.06, -.1, y, z0, z0+2.5, 'metal', 'e4e4df', skip='nb')
                for z in (z0, z0+2.1, z0+2.44):
                    p.box(m-1.6, m+1.6, -.1, y, z, z+.06, 'metal', 'e4e4df', skip='n')
                p.light(m, -D/2, H_-.08 if not porch else z0+2.7, 'tube', 'fff4e0', 1.)
                pot(p, m-w-.0+.55, -D-.2, z0, .2); pot(p, m+w-.55, -D-.2, z0, .2)
            if lod < 2:
                approach(p, m-w-.3, m+w+.3, -D-.5, z0, 'granite_dark', 'e8e4de', .17, .27, rails=False)
            p.walk([(m-w-.3, -D-.5), (m+w+.3, -D-.5), (m+w+.3, 0), (m-w-.3, 0)], z0)
            if lod == 0:
                door_spot(p, n, m, -.85, z0, label='Block 21')


@piece('b21n', 'Block 21 N')
def b21n(p, lod):
    dress(p, 41, .1, 2.6, .15, 'plaster')
    with p.at(-p.origin[0], -p.origin[1]):
        bar21(p, (17.8, -202.), (9.1, -161.6), (-5.4, -165.1), (5.6, -206.1), .25, .25, True)


@piece('b21s', 'Block 21 S')
def b21s(p, lod):
    dress(p, 42, .1, 2.6, .15, 'plaster')
    with p.at(-p.origin[0], -p.origin[1]):
        bar21(p, (6.8, -212.4), (14.9, -251.1), (26.6, -248.8), (20.7, -209.), .55, .6)
        link21(p, .6)


# --------------------------------------------------------------------------------------------- E: block 13
P13, BR13, FR13, CORN = 'e0d6c2', '9a4d3b', '7a2a2a', 'a28672'


def strips13(p, a, b, z0, pairs, top, key, front, skip=()):
    """Projecting and recessed bays; tall red strips each join two floors: window, brick panel, window."""
    L = hypot(b[0]-a[0], b[1]-a[1])
    pat = [('P', 8.6), ('N', 5.2), ('V', 1.3)]
    n = max(1, round(L/15.1))
    s = L/(n*15.1+8.6) if L > 25 else 1
    seq = [q for _ in range(n) for q in pat]+[('P', 8.6)] if L > 25 else [('P', L)]
    if p.lod == 2:
        return p.skin(a, b, -3, top, tint=P13, bays=(max(1, round(L/3.6)), pairs*2))
    x = 0.
    with p.along(a, b):
        for i, (k, w) in enumerate(seq):
            w *= s
            out, zt = (.9, top+1.15) if k == 'P' else (0., top)
            c = w/2
            cols = {'P': (c-2.35, c+2.35), 'N': (c-1.05, c+1.05), 'V': ()}[k]
            if L <= 25 and w > 14:
                cols = (w*.22, w*.5, w*.78)
            holes, frames = [], []
            for g in range(pairs):
                zb = z0+g*6.3+.72
                for u in cols:
                    if any(q0 < x+u < q1 and g < gm for q0, q1, gm in skip):
                        continue
                    for lo in (zb, zb+3.3):
                        holes.append(dict(x0=u-.58, x1=u+.58, z0=lo+.1, z1=lo+1.45, d=.14, frame='cfcabd', nx=2, nz=2, bar=.045, grille=1, grille_tint='55504a',
                                          glass=('3b4648', '566163', '2f393c'), curtain=(.4, 'c9b98a', '9a8574', 'd8d2c4', '8a929a')))
                    frames.append((u, zb))
            if k == 'V':
                holes = [dict(x0=.08, x1=w-.08, z0=z0+.4, z1=top-1.2, d=.25, kind='louvre', frame='cfc9ba', pitch=.24)]
            with p.at(x, -out):
                p.skin((0, 0), (w, 0), -3, zt, tint=P13, holes=holes if p.lod == 0 or k == 'V' else (), key=key*50+i, step=1.3)
                if out:
                    for u, v in (((0, out), (0, 0)), ((w, 0), (w, out))):
                        p.skin(u, v, -3, zt, tint=mul(P13, .97), key=key*50+i+20)
                    p.box(0, w, out, out+.3, top-.6, zt, 'plaster_old', mix(P13, ALGAE, .4), skip='sb')
                    p.face([(0, 0, zt), (w, 0, zt), (w, out, zt), (0, out, zt)], 'concrete', mix(CORN, ALGAE, .5))
                for u, zb in frames if p.lod else ():         # far away: flat strip, brick panel and two panes
                    for q0, q1, z1, z2, o, m_, t in ((u-.72, u+.72, zb-.04, zb+4.9, .03, 'plaster', FR13), (u-.59, u+.59, zb+1.55, zb+3.3, .05, 'brick', 'e6d2c6'),
                                                     (u-.55, u+.55, zb+.1, zb+1.45, .05, 'glass', '4a5659'), (u-.55, u+.55, zb+3.4, zb+4.75, .05, 'glass', '4a5659')):
                        p.face([(q0, -o, z1), (q1, -o, z1), (q1, -o, z2), (q0, -o, z2)], m_, t, a=int(254*h01(p.seed, key, i, int(z1*9))) if m_ == 'glass' else 255)
                for u, zb in frames if p.lod == 0 else ():
                    p.frame(u-.72, u+.72, zb-.04, zb+4.9, .13, FR13, .07)
                    p.stripe(u-.59, u+.59, zb+1.45+.1, zb+3.3, 'e6d2c6', .015, 'brick')
                    if p.lod == 0:
                        p.box(u-.59, u+.59, -.1, 0, zb+1.5, zb+1.6, 'plaster', FR13, skip='n')
                hc = .5
                p.box(-.12 if out else 0, w+.12 if out else w, -.35, 0 if not out else out, zt-hc, zt, 'plaster_old', CORN, skip='n', top=('concrete', mix(CORN, ALGAE, .5)))
                for f in range(1, pairs):
                    if k != 'V':
                        p.box(0, w, -.1, 0, z0+f*6.3-.12, z0+f*6.3+.06, 'plaster', FR13, skip='n')
                if p.lod == 0:
                    p.box(0, w, -.05, 0, -3, .3, 'concrete', mix(P13, MUD, .5), skip='nb')
                    if k == 'N' and h01(p.seed, key, i) < .7:
                        p.pipe(.25, .1, top-.5, r=.055)
                    if k == 'P' and h01(p.seed, key, i, 2) < .6:
                        for q in (0, 1):
                            p.ac(c-.5+q, .5, -.02)
            x += w
    return s


@piece('b13', 'Block 13')
def b13(p, lod):
    dress(p, 13, .3, 2.6, .35)
    poly = sh.orient_polygons(place.get('Block 13')['poly'])
    z0, pairs = .6, 3
    top = z0+pairs*6.3+.7
    with p.at(-p.origin[0], -p.origin[1]):
        E = edges(poly)
        a, b = E[0]
        L = hypot(b[0]-a[0], b[1]-a[1])
        n = round(L/15.1); s = L/(n*15.1+8.6)
        m = (7*15.1+4.3)*s                                 # projecting bay that the gate road runs into
        for i, (q, r) in enumerate(E):
            strips13(p, q, r, z0, pairs, top, i, i == 0, [(m-4.4, m+4.4, 1)] if i == 0 else ())
        flat_top(p, poly, top-.6, P13, .6, 12)
        p.solid(poly, -3, top)
        with p.along(a, b):
            hr = rect2(m-3.6, .2, m+3.6, 7)
            for u, v in edges(hr):
                p.skin(u, v, top-.6, top+3, tint=P13, key=int(u[0])+400)
            p.floor_grid(hr, top+3, 'concrete', '8a867e')
            p.solid(hr, top-.6, top+3)
            p.solid(rect2(m-4.3, -.9, m+4.3, 0), 3.4, top+1)
            p.sign('BLOCK-13', m, -1.02, z0+6.55, 2.9, .72, bg='b08a62', fg='ffffff')
            # low canopy on the right-hand side of the bay, red ramp and steps
            F = z0+.35
            p.box(m-5.2, m+5.2, -4.4, -.9, F+2.55, F+2.95, 'plaster_old', 'cbbca6', skip='n', top=('concrete', '8a7f72'))
            p.box(m-5.2, m+5.2, -3.6, -.9, -2, F, 'granite', 'd8a898', skip='nb')
            p.face([(m-1.7, -.93, F), (m+1.7, -.93, F), (m+1.7, -.93, F+2.3), (m-1.7, -.93, F+2.3)], 'glass', '39464a', a=205)
            if lod == 0:
                for k in range(5):
                    x = m-1.7+.85*k
                    p.box(x-.035, x+.035, -1., -.93, F, F+2.3, 'metal', 'd9d4c4', skip='nb')
                p.box(m-1.7, m+1.7, -1., -.93, F+2.23, F+2.3, 'metal', 'd9d4c4', skip='n')
                for x in (m-4.8, m+4.8):
                    p.box(x-.18, x+.18, -3.5, -3.14, F, F+2.55, 'plaster', P13, skip='tb')
                    p.solid(rect2(x-.18, -3.5, x+.18, -3.14), F-1, F+2.6)
                gz = place.ground(*p.world((m, -6))[:2])-p.world((0, 0, 0))[2]
                ns = max(1, ceil((F-gz)/.16))
                with p.at(m, -3.6, 0):
                    p.stairs(-4.6, .6, -ns*.32, gz, ns, (F-gz)/ns, .32, tint='d8a898')
                    p.rail([(.65, -ns*.32, gz), (.65, 0, F)], .95, 'a9a49a', collide=False)
                    rl = (F-gz)*7
                    p.face([(1., -rl, gz), (4.6, -rl, gz), (4.6, 0, F), (1., 0, F)], 'paver_red', 'e6c8c0')
                    p.walk([(1., -rl, ), (4.6, -rl), (4.6, 0), (1., 0)], [gz, gz, F, F])
                    p.face([(4.6, -rl, gz-.3), (4.6, 0, gz-.3), (4.6, 0, F), (4.6, -rl, gz)], 'concrete', 'b5a898')
                    p.rail([(4.6, -rl, gz), (4.6, 0, F)], .95, 'a9a49a')
                p.walk([(m-5.2, -3.6), (m+5.2, -3.6), (m+5.2, -.9), (m-5.2, -.9)], F)
                p.light(m, -2.4, F+2.5, 'tube', 'fff2dc', 1.)
                notice(p, m+3, -.95, F+1.4, 1.2, .9)
                pot(p, m-2.6, -1.4, F); pot(p, m-3.4, -1.4, F); pot(p, m+4.4, -1.4, F)
                door_spot(p, 13, m, -1.75, F)


# --------------------------------------------------------------------------------------------- C: block 12
@piece('b12', '12th Block')
def b12(p, lod):
    dress(p, 12, .5, 3.2, .45)
    poly = sh.orient_polygons(place.get('12th Block')['poly'])
    tint, z0 = 'dedacd', .45
    top = z0+3*3.15+.9
    with p.at(-p.origin[0], -p.origin[1]):
        E = [(a, b) for a, b in edges(poly)]
        fi = min(range(len(E)), key=lambda i: hypot((E[i][0][0]+E[i][1][0])/2+190.2, (E[i][0][1]+E[i][1][1])/2+417))
        body = Polygon([(-204., -452.2), (-168., -469.8), (-151.6, -434.4), (-190.6, -415.2)])
        court = body.buffer(-9.2, join_style='mitre')
        for i, (a, b) in enumerate(E):
            L = hypot(b[0]-a[0], b[1]-a[1])
            if i == fi or L < 1:
                continue
            banded(p, a, b, z0, 3, top, tint, '8a6a52', None, 3.2, 1.3, 1.45, key=i*20, hood=.55, fascia=.7, out=.55, beams=False,
                   win=dict(frame='6b4f3e', timber=1, nx=2, nz=2, ac=.4))
        cs = [c[:2] for c in sh.orient_polygons(court, exterior_cw=True).exterior.coords]
        for j, (q, r) in enumerate(zip(cs, cs[1:])):
            gallery(p, q, r, z0, 3, 'e6dcc0', 'cdbf98', top, bars=True, key=60+j*11)
        roof = poly.difference(court)
        flat_top(p, roof, top-.3, tint, .3, 6)
        p.solid(poly, -2.5, top)
        a, b = E[fi]
        with p.along(a, b) as L:
            # great blank entrance wall, black with rain, free-standing letters near its top left
            w, d, zt, zc = 14., 1.2, top+.9, 3.45
            x0 = (L-w)/2; x1 = x0+w; m = x0+w*.42
            p.skin((0, 0), (x0, 0), -2, top, tint=tint, key=70); p.skin((x1, 0), (L, 0), -2, top, tint=tint, key=71)
            w0, p.wear = p.wear, .95
            p.run = 6.5
            p.skin((x0, -d), (x1, -d), zc, zt, tint='d3cfc4', step=.5, key=72)
            p.wear = w0
            p.skin((x0, 0), (x0, -d), -2, zt, tint=OFF, key=73, step=.6); p.skin((x1, -d), (x1, 0), -2, zt, tint=OFF, key=74, step=.6)
            p.skin((x1, .3), (x0, .3), top-.4, zt, tint=OFF, key=75)
            p.face([(x0, -d, zt), (x1, -d, zt), (x1, .3, zt), (x0, .3, zt)], 'concrete', '6a675e')
            for q0, q1 in ((x0, m-3.6), (m+3.6, x1)):
                p.skin((q0, -d), (q1, -d), -2, zc, tint=OFF, key=int(q0)+76)
            p.sign('XII.BLOCK', x0+3.6, -d-.12, zt-1.1, 5., 1.05, style='letters', fg='f4f4f0')
            # recessed porch under a terracotta canopy
            if lod < 2:
                with p.at(0, -d):
                    p.recess(m-3.6, m+3.6, z0, zc, 1.15, 'plaster', 'e6dfce', ('granite', 'd6c6b2'))
            p.box(m-3.9, m+3.9, -d-1.5, -d, zc-.75, zc+.2, 'plaster_old', 'a8553a', skip='n', top=('concrete', '7d6a5c'))
            p.sign('BLOCK-12', m-.3, -d-1.56, zc-.27, 4., .72, style='letters', fg='ffffff')
            p.box(m-3.9, m+3.9, -d-1.5, -d, -1.5, z0, 'granite', 'd6c6b2', skip='nb')
            p.solid(rect2(x0, -d, m-3.6, 0), -2, zt); p.solid(rect2(m+3.6, -d, x1, 0), -2, zt); p.solid(rect2(m-3.6, -d, m+3.6, 0), zc, zt)
            if lod == 0:
                p.face([(m-1.6, -.08, z0), (m+1.6, -.08, z0), (m+1.6, -.08, z0+2.3), (m-1.6, -.08, z0+2.3)], 'glass', '3a4648', a=180)
                for k in range(5):
                    p.box(m-1.64+.8*k, m-1.56+.8*k, -.15, -.08, z0, z0+2.3, 'metal', '6f4a34', skip='nb')
                p.box(m-1.6, m+1.6, -.15, -.08, z0+2.22, z0+2.3, 'metal', '6f4a34', skip='n')
                approach(p, m-3.4, m+2, -d-1.5, z0, tint='d6c6b2')
                p.walk([(m-3.9, -d-1.5), (m+3.9, -d-1.5), (m+3.9, 0), (m-3.9, 0)], z0)
                p.light(m, -1.4, 2.6, 'tube', 'fff2dc', 1.)
                pot(p, m+3, -d-.6, z0); pot(p, m-3.2, -d+.5, z0)
                notice(p, m+2.6, -.08, z0+1.4, 1., .8)
                door_spot(p, 12, m, -.75, z0)
        # water tank on its tall open frame
        tx, ty = -176.5, -458.
        zb = top-.3
        if lod < 2:
            for x in (-1.6, 1.6):
                for y in (-1.6, 1.6):
                    p.box(tx+x-.16, tx+x+.16, ty+y-.16, ty+y+.16, zb, zb+4.6, 'concrete', 'cfcabd', skip='tb')
            for z, e in ((zb+2.2, 1.7), (zb+4.6, 2.3)):
                p.box(tx-e, tx+e, ty-e, ty+e, z, z+.22, 'concrete', 'b9b3a4' if z < zb+4 else 'a8806a')
            for x, y in ((-1, -.9), (1, -.9), (0, 1.)):
                p.tank(tx+x, ty+y, zb+4.8, .85, 1.6, '26282a', 0)
            if lod == 0:
                for u in (-.22, .22):
                    p.tube([(tx+2.5, ty+u, zb), (tx+2.3, ty+u, zb+5)], .025, 'metal', '8a8d8f', 4)
                for k in range(12):
                    p.tube([(tx+2.49-.016*k, ty-.22, zb+.3+.4*k), (tx+2.49-.016*k, ty+.22, zb+.3+.4*k)], .015, 'metal', '8a8d8f', 3)


# --------------------------------------------------------------------------------------------- I: block 23
@piece('b23', 'Block 23')
def b23(p, lod):
    """GUESS: a former hotel with no open photo. Modelled as a small-town hotel front with balconies and an AC on every room."""
    dress(p, 23, .5, 3., .4)
    poly = sh.orient_polygons(place.get('Block 23')['poly'])
    tint, trim, z0 = 'e6dcc6', '8a5a44', .2
    top = z0+5*3.1+.9
    with p.at(-p.origin[0], -p.origin[1]):
        E = edges(poly)
        for i, (a, b) in enumerate(E):
            L = hypot(b[0]-a[0], b[1]-a[1])
            sk = [(L/2-2.6, L/2+2.6)] if i == 2 else ()
            banded(p, a, b, z0, 5, top, tint, trim, None, 3.3, 1.6, 1.5, H_=3.1, key=i*20, skip=sk, fascia=.9, out=.35, hood=.4,
                   win=dict(frame='5a4a40', timber=0, nx=2, nz=1, ac=.85, curtain=(.6, '8a4a3a', 'c9b98a', '6a5a4a')))
            if i % 2 and i != 2 or L > 20:
                with p.along(a, b):                       # balconies on the long sides
                    for f in range(1, 5):
                        for k in range(3):
                            x = L*(.2+.3*k)
                            if lod < 2:
                                z = z0+f*3.1
                                p.box(x-1.7, x+1.7, -1.15, 0, z-.15, z, 'plaster_old', tint, skip='n', top=('concrete', 'a39c8e'))
                                p.box(x-1.7, x+1.7, -1.15, -1.05, z, z+.95, 'plaster_old', mul(tint, .97), skip='b', top=('concrete', trim))
                                for u, v in ((x-1.7, x-1.6), (x+1.6, x+1.7)):
                                    p.box(u, v, -1.05, 0, z, z+.95, 'plaster_old', tint, skip='bn', top=('concrete', trim))
        flat_top(p, poly, top-.3, tint, .3, 7)
        p.solid(poly, -2.5, top)
        a, b = E[2]
        with p.along(a, b) as L:
            m = L/2
            hs = [dict(x0=.7, x1=3.7, z0=z0+f*3.1+.5, z1=z0+f*3.1+2.7, nx=3, nz=2, d=.15, frame='6a5248', glass=('41525a', '556870', '35444b')) for f in range(1, 5)]
            p.skin((m-2.2, -.6), (m+2.2, -.6), z0+3, top+.9, tint=mul(tint, .9), holes=hs, bays=(1, 5), key=90)
            for u, v in (((m-2.2, 0), (m-2.2, -.6)), ((m+2.2, -.6), (m+2.2, 0))):
                p.skin(u, v, -2, top+.9, tint=mul(tint, .9), key=91)
            p.box(m-2.4, m+2.4, -.8, 1, top+.9, top+1.3, 'plaster_old', trim)
            p.skin((m-2.2, -.6), (m+2.2, -.6), z0+2.5, z0+3, tint=trim, key=92)
            p.face([(m-2.2, -.55, z0), (m+2.2, -.55, z0), (m+2.2, -.55, z0+2.5), (m-2.2, -.55, z0+2.5)], 'glass', '3d4a4d', a=225)
            p.box(m-3.6, m+3.6, -3.2, -.6, z0+2.75, z0+3.4, 'plaster_old', trim, top=('concrete', '7d6a5c'))
            p.box(m-3.6, m+3.6, -3.2, 0, -3, z0, 'granite', 'd6c2ae', skip='nb')
            p.sign('BLOCK-23', m, -3.28, z0+3.08, 3.6, .56, style='letters', fg='f6efe0')
            if lod < 2:
                for x in (m-3.2, m+3.2):
                    p.box(x-.25, x+.25, -3., -2.5, z0, z0+2.75, 'plaster', tint, skip='tb')
                    p.solid(rect2(x-.25, -3., x+.25, -2.5), z0-1, z0+2.8)
            if lod == 0:
                for k in range(5):
                    p.box(m-2.24+1.1*k, m-2.16+1.1*k, -.62, -.55, z0, z0+2.5, 'metal', '6a5248', skip='nb')
                approach(p, m-3, m+3, -3.2, z0, tint='d6c2ae')
                p.walk([(m-3.6, -3.2), (m+3.6, -3.2), (m+3.6, -.55), (m-3.6, -.55)], z0)
                p.light(m, -2.6, z0+2.7, 'tube', 'fff2dc', 1.)
                pot(p, m-2.6, -1.1, z0, .28); pot(p, m+2.6, -1.1, z0, .28)
                door_spot(p, 23, m, -1.4, z0)


# --------------------------------------------------------------------------------------------- yards: gates, fences, booths, cycles, scooters, benches
# Door positions and the way out of each block, copied from the door spots: east, north, heading.
DOORS = {'1': (-28.2, 224.3, 282.), '2': (-20.9, 203.3, 101.3), '3': (-1.8, 106.1, 281.8), '4': (2.1, 84.9, 101.4), '5': (35.5, -76.1, 281.1),
         '6': (43.1, -93.1, 101.), '7': (53.4, -170.9, 192.4), '8': (145.1, -148.3, 190.1), '9': (240.4, -344.8, 11.3), '10': (133., -583.6, 111.9),
         '11': (-101.6, -470.3, 153.9), '12': (-190.4, -415.7, 151.9), '13': (60., 169.7, 191.1), '14': (231.8, -237., 192.7), '15': (272.7, -228.4, 192.7),
         '16': (350.5, -134.3, 215.), '17': (375.4, -247., 165.5), '18': (355.6, -17., 150.6), '19': (382.5, -125.3, 209.), '20': (409.4, -236.2, 177.7),
         '21N': (6.2, -209.25, 190.8), '21S': (19.25, -205.5, 22.5), '22': (15., -102.2, 11.2), '23': (121.1, 637.8, 184.)}
YARD = (150,)                            # small things: one level, gone past 150 m
IRON_, GALV, GREEN_ = '1f2124', 'c3c8ca', '2f8a57'
CYCLE = ('a32a30', '2a5f9e', '34383b', '35784c', '6d9fbd', 'b8651f', '84898c', '59357a', 'c9b23a')
SCOOT = ('8f1d26', '2b3f63', 'c9ccce', '1d1f22', '5b6e7a', '9a4a34', '4f5a58')
PATHS = []                               # paved polygons laid here, for terrain and grass: (material, [(e, n), ...])


def yard(name, at, seed=1, ranges=YARD, coat='plaster_old', wear=.5):
    """Register a yard whose function draws in campus coordinates: x east, y north, z above the plaza."""
    def add(fn):
        def run(p, lod):
            dress(p, seed, wear, 1.2, .3, coat)
            with p.at(*(-v for v in p.origin)):
                fn(p)
        return piece(name, at, ranges=ranges)(run)
    return add


def out_frame(p, n, x=0., y=0.):
    """Frame at a block's door: x along the wall to the right when facing the block, -y straight out to the road."""
    e, n_, d = DOORS[n]
    a = radians(d+90)
    return p.at(e+x*cos(a)-y*cos(radians(d)), n_+x*sin(a)-y*sin(radians(d)), 0, d+90)


def gz(p, x, y):
    """Finished ground at a local point, in local height."""
    w = p.world((x, y, 0))
    return place.ground(round(w[0], 2), round(w[1], 2))-w[2]


def slab(p, pts, y0, y1, mat, tint, ends=True):
    """Extrude a convex outline in the x-z plane (anticlockwise seen from -y) between y0 and y1."""
    if ends:
        p.face([(x, y0, z) for x, z in pts], mat, tint)
        p.face([(x, y1, z) for x, z in pts][::-1], mat, tint)
    for (a, b), (c, d) in zip(pts, pts[1:]+pts[:1]):
        p.face([(a, y1, b), (c, y1, d), (c, y0, d), (a, y0, b)], mat, tint)


@lru_cache(maxsize=1)
def terrain_mesh():
    """Triangles of the built terrain, so paving can lie exactly on it. None before the terrain exists."""
    f = place.ROOT/'shared/ground-data.mjs'
    if not f.exists():
        return None
    t = f.read_text()
    read = lambda name, kind: np.frombuffer(b64decode(re.search('const '+name+" ?= ?'([^']+)'", t).group(1)), kind)
    v, ix = read('vertices', '<f4').reshape(-1, 3), read('triangles', '<u4').reshape(-1, 3)
    q = v[ix].astype(float)
    return q, sh.STRtree(sh.polygons(np.concatenate([q[:, :, :2], q[:, :1, :2]], 1)))


def pave(p, poly, mat='paver_red', tint='e2d2c8', step=1.5, lift=.035):
    """Paving laid on the terrain triangles. Also recorded for the terrain and grass owners, see paths()."""
    ring = [p.world((*q, 0))[:2] for q in poly]
    if p.lod == 0:
        PATHS.append((mat, [(round(a, 1), round(b, 1)) for a, b in ring]))
    g = Polygon(ring)
    g = g.difference(sh.union_all([b['poly'] for b in place.B.values() if b['floors'] and b['poly'].intersects(g)]))
    tris, tree = terrain_mesh() or (None, None)
    old, p._m = p._m, [(1., 0., 0., 0., 0.)]              # campus coordinates
    mir, p.mir = p.mir, None
    if tris is None:
        p.flat(g, max(place.ground(*q) for q in ring)+lift, mat, tint)
    else:
        for k in tree.query(g, predicate='intersects'):
            t = tris[k]
            n = np.cross(t[1]-t[0], t[2]-t[0])
            if abs(n[2]) < 1e-9:
                continue
            for part in sh.get_parts(Polygon(t[:, :2]).intersection(g)):
                if part.geom_type == 'Polygon' and part.area > .004:
                    q = [c[:2] for c in sh.orient_polygons(part).exterior.coords][:-1]
                    p.face([(x, y, t[0][2]-(n[0]*(x-t[0][0])+n[1]*(y-t[0][1]))/n[2]+lift) for x, y in q], mat,
                           [mul(tint, .9+.16*h01(p.seed, round(x/3), round(y/3))) for x, y in q])
    p._m, p.mir = old, mir


def paths():
    """Every paved polygon of the hostel yards and the temple as (material, points), for terrain covers and the grass map."""
    from build import PIECES
    PATHS.clear()
    for name, d in PIECES.items():
        if name.endswith(('-yard', '-gate')) and d['module'] in ('hostels', 'towers') or name in ('temple-court', 'temple-garden', 'meadow'):
            q = Piece(name, d['origin'], 0)
            with q.at(*d['origin']):
                d['fn'](q, 0)
    return list(PATHS)


def wheel(p, x, z, r, y, w=.045, seg=12, hub='9a9ea0'):
    """Upright tyre of width w with a light disc of spokes."""
    an = [2*pi*k/seg for k in range(seg)]
    ring = [(x+r*cos(a), z+r*sin(a)) for a in an]
    slab(p, ring, y-w/2, y+w/2, 'fabric', '1b1c1d', ends=False)
    for s in (-1, 1):
        for k in range(seg):
            a, b = an[k], an[(k+1) % seg]
            q = [(x+r*cos(a), y+s*w/2, z+r*sin(a)), (x+r*cos(b), y+s*w/2, z+r*sin(b)), (x+(r-.045)*cos(b), y+s*w/2, z+(r-.045)*sin(b)), (x+(r-.045)*cos(a), y+s*w/2, z+(r-.045)*sin(a))]
            p.face(q if s < 0 else q[::-1], 'fabric', '232425')
    if hub:
        for k in range(3):
            a = pi*k/3+.4
            p.tube([(x+(r-.03)*cos(a), y, z+(r-.03)*sin(a)), (x-(r-.03)*cos(a), y, z-(r-.03)*sin(a))], .006, 'metal', hub, 3)


def bike(p, x, y, deg, key, basket=False):
    """Student bicycle along local x, leaning on its stand."""
    with p.at(x, y, gz(p, x, y)+.02, deg):
        c = CYCLE[int(h01(p.seed, key, 1)*len(CYCLE))]
        for u in (-.52, .52):
            wheel(p, u, .33, .33, 0.)
        P = dict(b=(-.08, 0, .3), s=(-.24, 0, .84), h=(.33, 0, .84), r=(-.52, 0, .33), f=(.52, 0, .33), t=(-.2, 0, .7))
        for a, b in ('bs', 'bh', 'rb', 'rt'):
            p.tube([P[a], P[b]], .017, 'paint', c, 4)
        p.tube([(-.21, 0, .74), (.33, 0, .76)], .017, 'paint', c, 4)
        p.tube([P['f'], (.31, 0, 1.)], .016, 'paint', c, 4)
        p.tube([(.29, -.27, 1.02), (.33, 0, 1.), (.29, .27, 1.02)], .014, 'metal', '2a2c2e', 4)
        slab(p, [(-.37, .85), (-.1, .87), (-.12, .92), (-.36, .93)], -.06, .06, 'fabric', '232426')
        p.tube([(-.08, -.12, .28), (-.08, .12, .32)], .018, 'metal', '8a8e90', 4)
        p.tube([(-.46, 0, .34), (-.42, -.18, 0)], .011, 'metal', '7b7f82', 3)
        if basket:
            p.box(.42, .72, -.15, .15, .74, .98, 'mesh', 'aeb3b6')


def cycles(p, a, b, n, name, ride=2, rail=True):
    """Bicycles parked side by side along a->b, noses towards +y. `ride` of them can be taken."""
    L = hypot(b[0]-a[0], b[1]-a[1])
    with p.along(a, b):
        got = 0
        for k in range(n):
            x = L*(k+.5)/n
            if h01(p.seed, k, 91) < .12 and n > 4:
                continue
            bike(p, x, 0., 90+10*(h01(p.seed, k, 92)-.5), k, h01(p.seed, k, 93) < .3)
            if got < ride and k % 3 == 1:
                got += 1
                p.spot(f'{name}-cycle-{got}', 'cycle', x, -1.1, gz(p, x, -1.1), 90.)
        z = min(gz(p, 0, 0), gz(p, L, 0))
        p.block(rect2(0, -.7, L, .75), z-.3, z+1.4)
        if rail:                                     # steel wheel rack
            z0, z1 = gz(p, 0, .5), gz(p, L, .5)
            for h, y in ((.28, .42), (.28, .72)):
                p.tube([(0, y, z0+h), (L, y, z1+h)], .02, 'metal', GALV, 5)
            for k in range(int(L/1.8)+1):
                x = min(L, k*1.8)
                p.tube([(x, .42, gz(p, x, .5)-.05), (x, .42, z0+(z1-z0)*x/L+.28)], .02, 'metal', GALV, 4)


def scooter(p, x, y, deg, key):
    """Parked gearless scooter along local x, no maker's marks."""
    with p.at(x, y, gz(p, x, y)+.01, deg):
        c = SCOOT[int(h01(p.seed, key, 2)*len(SCOOT))]
        dark = '1b1c1e'
        for u in (-.5, .66):
            wheel(p, u, .23, .23, 0., .1, 10, None)
            slab(p, [(u+.12*cos(2*pi*k/6), .23+.12*sin(2*pi*k/6)) for k in range(6)], -.045, .045, 'metal', '8f9395')
        slab(p, [(-.78, .56), (-.5, .33), (-.14, .3), (-.04, .62), (-.12, .74), (-.74, .78)], -.17, .17, 'paint', c)
        slab(p, [(-.74, .78), (-.1, .73), (-.04, .78), (-.2, .84), (-.72, .87)], -.15, .15, 'fabric', dark)
        slab(p, [(-.18, .27), (.36, .27), (.4, .34), (-.12, .36)], -.18, .18, 'paint', dark)
        slab(p, [(.34, .28), (.47, .32), (.45, .96), (.35, .98)], -.2, .2, 'paint', c)
        slab(p, [(.44, .5), (.6, .5), (.52, .92), (.45, .95)], -.13, .13, 'paint', mul(c, .92))
        slab(p, [(.46, .43), (.86, .4), (.76, .5), (.56, .53)], -.07, .07, 'paint', c)
        slab(p, [(.36, .96), (.5, .94), (.48, 1.08), (.38, 1.1)], -.13, .13, 'paint', mul(c, .85))
        p.box(.485, .505, -.08, .08, .97, 1.06, 'glass', 'dfe4e6', skip='nswtb')
        p.tube([(.34, -.33, 1.07), (.4, 0, 1.04), (.34, .33, 1.07)], .018, 'metal', dark, 4)
        for s in (-1, 1):
            p.tube([(.38, s*.2, 1.06), (.34, s*.3, 1.26)], .007, 'metal', dark, 3)
            p.box(.32, .34, s*.3-.05, s*.3+.05, 1.23, 1.31, 'metal', '3a3d40', skip='tb')
        p.box(-.8, -.77, -.09, .09, .6, .7, 'paint', 'a02020', skip='e')
        p.box(-.84, -.82, -.08, .08, .42, .52, 'paint', 'e8e6da', skip='tb')
        p.tube([(-.1, 0, .3), (-.06, -.22, 0)], .014, 'metal', '7b7f82', 3)


def scooters(p, a, b, n, lean=0.):
    """Row of scooters across the line a->b, tails towards -y."""
    L = hypot(b[0]-a[0], b[1]-a[1])
    with p.along(a, b):
        for k in range(n):
            if h01(p.seed, k, 71) < .85:
                scooter(p, L*(k+.5)/n, 0, 90+lean+8*(h01(p.seed, k, 72)-.5), k+50)
        z = min(gz(p, 0, 0), gz(p, L, 0))
        p.block(rect2(0, -.8, L, .85), z-.3, z+1.4)


def bench(p, x, y, deg, name, tint='7d8a80'):
    """Garden bench facing local -y with two seats."""
    with p.at(x, y, gz(p, x, y), deg):
        for u in (-.72, .72):
            p.box(u-.05, u+.05, -.24, .2, -.1, .42, 'concrete', 'a9a598', skip='b')
            p.box(u-.04, u+.04, .16, .24, .42, .86, 'concrete', 'a9a598', skip='b')
        for k in range(3):
            p.box(-.9, .9, -.26+k*.16, -.14+k*.16, .42, .46, 'paint', tint)
        for k in range(2):
            p.box(-.9, .9, .13, .16, .54+k*.17, .66+k*.17, 'paint', tint)
        for k, u in enumerate((-.42, .42)):
            p.spot(f'{name}-{k+1}', 'seat', u, -.02, .46)
        p.block(rect2(-.9, .1, .9, .26), 0, .9)


def chair_(p, x, y, deg, name):
    """The guard's plain wooden chair."""
    with p.at(x, y, gz(p, x, y), deg):
        for u in (-.2, .2):
            for v in (-.2, .2):
                p.box(u-.02, u+.02, v-.02, v+.02, 0, .44 if v < 0 else .9, 'paint', '6d4d33', skip='b')
        p.box(-.23, .23, -.23, .23, .42, .46, 'wood', 'e8d8c4')
        p.box(-.2, .2, .185, .215, .6, .84, 'wood', 'e8d8c4')
        p.spot(name, 'seat', 0, -.02, .46)


def litter(p, x, y, style='green'):
    """green: campus bin with a yellow lid. blue: big swing-lid drum by the mess gate."""
    z = gz(p, x, y)
    if style == 'green':
        p.lathe([(.2, z), (.24, z+.68)], 'paint', '1f5b46', 12, x, y)
        p.lathe([(.26, z+.66), (.26, z+.74), (.16, z+.92), (0, z+.94)], 'paint', 'c9a52e', 12, x, y)
        p.box(x-.09, x+.09, y-.262, y-.2, z+.7, z+.82, 'paint', '17181a', skip='n')
    else:
        p.lathe([(.25, z), (.31, z+.72), (.33, z+.73), (.33, z+.78)], 'paint', '2447a6', 14, x, y)
        if style == 'blue':
            p.lathe([(.33, z+.78), (.28, z+.9), (.12, z+1.), (0, z+1.02)], 'paint', '2b52b8', 14, x, y)
        else:
            p.lathe([(.31, z+.76), (0, z+.7)], 'fabric', '2a2b2c', 14, x, y)
    p.block(sh.Point(x, y).buffer(.3, 2), z, z+.9)


def gate_lamp(p, x, y, z):
    """Urn-shaped gate lamp with a metal hat."""
    p.lathe([(.09, z), (.05, z+.05), (.05, z+.16), (.11, z+.22), (.13, z+.32)], 'metal', '4b4e50', 10, x, y)
    p.lathe([(.13, z+.32), (.21, z+.5), (.22, z+.66)], 'glow', 'f3ead2', 12, x, y)
    p.lathe([(.3, z+.65), (.17, z+.82), (.05, z+.93), (.03, z+1.02), (0, z+1.06)], 'metal', '6a6d6f', 12, x, y)
    p.light(x, y, z+.55, 'bollard', 'ffe2b0', 1.)


def pier(p, x, y, style, h=2.3, w=.72, lamp=True):
    """Gate pier: 'old' cream with a maroon band, 'brick', 'mustard' with a pyramid cap, 'laterite', 'white'."""
    z, r = gz(p, x, y), w/2
    if style == 'old':
        for u, a, b in ((r, z-.5, z+h-.42), (r+.06, z+h-.42, z+h-.26)):
            P = [(x-u, y-u), (x+u, y-u), (x+u, y+u), (x-u, y+u)]
            for q0, q1 in zip(P, P[1:]+P[:1]):
                p.skin(q0, q1, a, b, tint=OFF, foot=z, step=.8, key=int(x*7+q0[0]*5))
        p.box(x-r-.12, x+r+.12, y-r-.12, y+r+.12, z+h-.26, z+h, 'plaster_old', RED, top=('concrete', '5d3a33'))
        p.box(x-r+.02, x+r-.02, y-r+.02, y+r-.02, z+h, z+h+.22, 'plaster_old', 'cfc9ba', skip='b')
        top = z+h+.22
    elif style == 'brick':
        p.box(x-r, x+r, y-r, y+r, z-.5, z+h, 'brick', 'e2b9ae', skip='b', top=('concrete', '9b7466'))
        top = z+h
    elif style == 'mustard':
        c = 'd8b060'
        p.box(x-r, x+r, y-r, y+r, z-.5, z+h-.35, 'plaster', c, skip='tb')
        p.box(x-r-.07, x+r+.07, y-r-.07, y+r+.07, z+h-.35, z+h-.2, 'plaster', mul(c, 1.05))
        P = [(x-r-.07, y-r-.07), (x+r+.07, y-r-.07), (x+r+.07, y+r+.07), (x-r-.07, y+r+.07)]
        for q0, q1 in zip(P, P[1:]+P[:1]):
            p.face([(*q0, z+h-.2), (*q1, z+h-.2), (x, y, z+h+.12)], 'plaster', mul(c, 1.02))
        top = z+h+.12
    else:
        m, c = ('brick', 'd9a896') if style == 'laterite' else ('plaster_old', 'd5d1c6')
        p.box(x-r, x+r, y-r, y+r, z-.5, z+h, m, c, skip='b', top=('concrete', '8f887a'))
        top = z+h
    p.block(rect2(x-r, y-r, x+r, y+r), z-.5, z+h)
    if lamp:
        gate_lamp(p, x, y, top)


def leaf(p, x, y, w, deg, style='sheet', h=1.95):
    """Open gate leaf hinged at (x, y), swung to `deg` in the local frame."""
    z = gz(p, x+w*cos(radians(deg)), y+w*sin(radians(deg)))
    z = max(z, gz(p, x, y))+.08
    tint = {'green': '1d4a38', 'pale': 'a9a294'}.get(style, IRON_)
    with p.at(x, y, z, deg):
        for a, b in ((0, .05), (w-.05, w)):
            p.box(a, b, -.025, .025, 0, h, 'metal', tint)
        rails = {'sheet': (0, .95, h-.06), 'deco': (0, .62, 1.25, h-.05)}.get(style, (0, h*.5, h-.06))
        for q in rails:
            p.box(.05, w-.05, -.02, .02, q, q+.05, 'metal', tint, skip='ew')
        z0 = 0.
        if style == 'sheet':                          # blind lower half
            p.box(.05, w-.05, -.008, .008, .05, .95, 'metal', '2a2c2f', skip='ew')
            z0 = 1.
        if style == 'deco':                           # welded pattern of uneven rectangles
            n = max(2, round(w/.42))
            for k in range(1, n):
                u = w*k/n
                p.box(u-.014, u+.014, -.014, .014, .05, h-.05, 'metal', tint, skip='tb')
            for k in range(n):
                u0, u1 = w*k/n, w*(k+1)/n
                for j in range(1, 7):
                    q = h*(j+.5*(k % 2))/7
                    if h01(k, j, 5) < .7:
                        p.box(u0, u1, -.01, .01, q, q+.022, 'metal', tint, skip='ew')
                    elif h01(k, j, 6) < .5:
                        for s in (1, -1):
                            f = [(u0, 0, q-h/7), (u1, 0, q-h/7), (u1, 0, q), (u0, 0, q)]
                            p.face(f[::s], 'mesh', '55585a')
        else:
            n = max(3, round(w/.13))
            for k in range(1, n):
                u = w*k/n
                for s in (1, -1):
                    p.face([(u-.011, -.004*s, z0), (u+.011, -.004*s, z0), (u+.011, -.004*s, h), (u-.011, -.004*s, h)][::s], 'metal', tint)
        p.block(rect2(0, -.06, w, .06), -.2, h)


def boundary(p, a, b, style='old', h=1.45, rail=True):
    """Boundary wall in 2.5 m steps that follow the ground: 'old' grooved cream wall with a maroon coping, or 'brick'."""
    L = hypot(b[0]-a[0], b[1]-a[1])
    n = max(1, round(L/2.5))
    with p.along(a, b):
        for k in range(n):
            x0, x1 = L*k/n, L*(k+1)/n
            lo, hi = sorted((gz(p, x0, 0), gz(p, x1, 0)))
            t = hi+h
            if style == 'brick':
                p.box(x0, x1, -.12, .12, lo-.4, t, 'brick', 'e2b9ae', skip='b', top=('concrete', '9b7466'))
            else:
                for y, q0, q1 in ((-.1, (x0, 0), (x1, 0)), (.1, (x1, 0), (x0, 0))):
                    p.skin((q0[0], y), (q1[0], y), lo-.4, t, tint=OFF, foot=lo, step=1.2, key=k*9+int(y*10))
                for j in range(1, 4):                  # cast grooves
                    p.stripe(x0, x1, t-h*j/4-.012, t-h*j/4+.012, mul(OFF, .62), .104, 'plaster')
                for x in (x0, x1):
                    q = [(x, .1, lo-.4), (x, -.1, lo-.4), (x, -.1, t), (x, .1, t)]
                    p.face(q if x == x0 else q[::-1], 'plaster', mul(OFF, .85))
                p.box(x0, x1, -.13, .13, t, t+.07, 'plaster_old', RED, top=('concrete', '5d3a33'))
            if rail:                                   # spear railing
                r = t+(.07 if style == 'old' else 0)
                H_ = .75 if style == 'old' else .32
                for q in (.08, H_-.12):
                    p.tube([(x0, 0, r+q), (x1, 0, r+q)], .012, 'metal', IRON_, 4)
                m = round((x1-x0)/.17)
                for i in range(m+1):
                    u = x0+(x1-x0)*i/m
                    for s in (1, -1):
                        p.face([(u-.01, -.003*s, r), (u+.01, -.003*s, r), (u+.01, -.003*s, r+H_-.08), (u, -.003*s, r+H_), (u-.01, -.003*s, r+H_-.08)][::s], 'metal', IRON_)
            p.block(rect2(x0, -.13, x1, .13), lo-.4, t+.8)


def chain(p, pts, h=2.1, plinth=.3):
    """Green chain-link panels in angle frames on a low white plinth, along a polyline of ground points."""
    for a, b in zip(pts, pts[1:]):
        L = hypot(b[0]-a[0], b[1]-a[1])
        n = max(1, round(L/2.7))
        with p.along(a, b):
            for k in range(n):
                x0, x1 = L*k/n, L*(k+1)/n
                z0, z1 = gz(p, x0, 0), gz(p, x1, 0)
                if plinth:
                    P = [(x0, z0-.3), (x1, z1-.3), (x1, z1+plinth), (x0, z0+plinth)]
                    slab(p, P, -.1, .1, 'plaster_old', 'd3d0c6')
                b0, b1 = z0+plinth+.04, z1+plinth+.04
                for s in (1, -1):
                    p.face([(x0+.05, -.002*s, b0), (x1-.05, -.002*s, b1), (x1-.05, -.002*s, z1+h), (x0+.05, -.002*s, z0+h)][::s], 'mesh', '8ea79a')
                for x, q0, q1 in ((x0+.04, z0-.1, z0+h), (x1-.04, z1-.1, z1+h)):
                    p.box(x-.025, x+.025, -.025, .025, q0, q1, 'metal', GREEN_, skip='b')
                for q0, q1 in ((b0, b1), (z0+h-.02, z1+h-.02)):
                    p.tube([(x0+.05, 0, q0), (x1-.05, 0, q1)], .02, 'metal', GREEN_, 4)
                p.block(rect2(x0, -.1, x1, .1), min(z0, z1)-.3, max(z0, z1)+h)


def booth(p, x, y, deg, name=None):
    """White guard cabin, 1.3 m square, windows all round and a pyramid roof."""
    z = max(gz(p, x+a, y+b) for a in (-.6, .6) for b in (-.6, .6))+.12
    with p.at(x, y, z, deg):
        r = .66
        p.box(-r-.1, r+.1, -r-.1, r+.1, -.8, 0, 'concrete', 'a39d90', skip='b')
        P = [(-r, -r), (r, -r), (r, r), (-r, r)]
        for k, (a, b) in enumerate(zip(P, P[1:]+P[:1])):
            with p.along(a, b) as L:
                p.box(0, L, 0, .04, 0, .95, 'sheet_metal', 'e6e6e0', skip='bnew')
                p.box(0, L, 0, .04, 2.0, 2.3, 'sheet_metal', 'e6e6e0', skip='tnew')
                for u in (0, L/2-.03, L-.06):
                    p.box(u, u+.06, -.012, .03, .95, 2.0, 'metal', 'f0f0ec', skip='tbn')
                p.face([(.06, .02, .95), (L-.06, .02, .95), (L-.06, .02, 2.), (.06, .02, 2.)], 'glass', '5c6b70', a=120)
                p.box(-.02, L+.02, -.03, 0, .92, .97, 'metal', 'cfd2d0', skip='n')
                if k == 0 and name:
                    p.sign(name, L/2, -.03, 2.16, 1.1, .17, style='painted', fg='23356b')
        e = r+.22
        Q = [(-e, -e), (e, -e), (e, e), (-e, e)]
        for a, b in zip(Q, Q[1:]+Q[:1]):
            p.face([(*a, 2.3), (*b, 2.3), (0, 0, 2.95)], 'sheet_metal', '8c857a')
        p.face([(*q, 2.3) for q in Q[::-1]], 'sheet_metal', 'c9c6bd')
        p.light(0, 0, 2.2, 'wall', 'fff0d8', .6)
        p.block(rect2(-r, -r, r, r), -.5, 2.6)


def path_out(p, n, width, length, mat='paver_red', tint='e2d2c8', x=0., start=.6):
    """Paved walk from a block's door out to the road."""
    with out_frame(p, n):
        pave(p, [(x-width/2, -length), (x+width/2, -length), (x+width/2, -start), (x-width/2, -start)], mat, tint)


def old_gate(p, A, B, x0, wicket=1.5, main=4.8, guard=''):
    """Cream and maroon hostel gate along A->B (road on the right-hand side): wall, wicket, main gate, wall. x0: start of the wicket pier."""
    L = hypot(B[0]-A[0], B[1]-A[1])
    c, s = (B[0]-A[0])/L, (B[1]-A[1])/L
    P = lambda x, y=0.: (A[0]+c*x-s*y, A[1]+s*x+c*y)
    w = .72
    xs = [x0, x0+w+wicket, x0+2*w+wicket+main]            # pier centres
    if x0-w/2 > .4:
        boundary(p, P(0), P(x0-w/2), rail=False, h=1.75)
    boundary(p, P(xs[2]+w/2), P(L))
    with p.along(A, B):
        for k, x in enumerate(xs):
            pier(p, x, 0, 'old', 1.95 if k == 0 else 2.35, w, lamp=k > 0)
        leaf(p, xs[0]+w/2+.03, .3, wicket-.1, 82., 'sheet', 1.75)
        leaf(p, xs[1]+w/2+.03, .3, main/2-.05, 84., 'sheet')
        leaf(p, xs[2]-w/2-.03, .3, main/2-.05, 96., 'sheet')
        g0, g1 = xs[1]+w/2, xs[2]-w/2                       # cattle grid
        n = 9
        for k in range(n):
            y = -1.45+.13*k
            p.box(g0, g1, y-.03, y+.03, gz(p, g0, y)-.02, gz(p, (g0+g1)/2, y)+.05, 'metal', '4a4c4e', skip='nb')
        if guard:
            chair_(p, x0-1.1, -.55, 0., guard)
    return P, xs


@yard('b5-yard', (34., -89.), 5, wear=.8)
def b5_yard(p):
    """Gate between Blocks 5 and 6 on the way to Adithya Mess, as filmed in August 2026."""
    P, xs = old_gate(p, (32.7, -78.6), (35.7, -100.4), 2.2, guard='')
    pave(p, [(26., -83.3), (27.4, -90.2), (47.4, -87.6), (45.8, -77.8), (34.6, -79.6)], 'concrete', 'b9b1a2')
    for x, y, s in ((11.6, -1.1, 'blue'), (12.35, -1.25, 'open'), (12.1, -1.85, 'open')):
        litter(p, *P(x, y), s)
    e, n = P(13., -.8)                                    # refuse bag and a carton beside the drums
    z = gz(p, e, n)
    p.lathe([(.2, z), (.34, z+.16), (.3, z+.36), (.1, z+.5), (.05, z+.58)], 'fabric', '2f8a4c', 9, e, n)
    p.box(e+.3, e+.75, n-1.1, n-.7, z-.1, z+.32, 'paint', 'a07b53', skip='b')
    cycles(p, P(20.6, 1.7), P(13.4, 1.7), 11, 'b5', 3)


@yard('b3-yard', (-3., 95.), 3, wear=.45)
def b3_yard(p):
    """Gate between Blocks 3 and 4 towards Ashraya Mess, from the 2018 photo."""
    P, xs = old_gate(p, (-5.1, 103.8), (-1.7, 85.4), 4.6, guard='b3-guard-seat')
    pave(p, [(-10.4, 99.4), (-9.2, 92.6), (9., 95.6), (8., 102.)], 'concrete', 'b0a493')
    cycles(p, P(18., 1.6), P(12.4, 1.6), 8, 'b3', 2)


@yard('b1-yard', (-28., 213.), 1, wear=.5)
def b1_yard(p):
    """GUESS: Blocks 1 and 2 share one entrance; the gate copies the one at Block 3."""
    P, xs = old_gate(p, (-31.2, 222.), (-24.6, 204.4), 4., guard='b1-guard-seat')
    pave(p, [(-37., 216.6), (-34.4, 209.4), (-17., 214.4), (-18.6, 220.8)], 'concrete', 'b0a493')
    cycles(p, P(17., 1.7), P(12., 1.7), 7, 'b1', 2)


@yard('b13-gate', (-13., 151.), 13)
def b13_gate(p):
    """Red brick gate with a security booth across the Block 13 lane."""
    u = _unit((27.4, 6., 0))
    P = lambda x, y=0.: (-14.6+u[1]*x+u[0]*y, 151.5-u[0]*x+u[1]*y)          # x southwards across the lane, y in along it
    boundary(p, P(-11.4), P(-3.45), 'brick', 1.85)
    boundary(p, P(5.75), P(6.9), 'brick', 1.85)
    with p.along(P(0), P(1)):
        for x, lamp in ((-3.1, True), (3.1, True), (5.4, False)):
            pier(p, x, 0, 'brick', 2.05, .7, lamp)
        leaf(p, -2.7, .3, 2.6, 86., 'deco')
        leaf(p, 2.7, .3, 2.6, 94., 'deco')
        leaf(p, 5.0, .3, 1.35, 100., 'deco', 1.85)
        booth(p, 5.7, 1.75, 0., 'SECURITY')
    pots = [(-8., 1.5), (-9.1, 1.1), (-7., 1.2)]
    for x, y in pots:
        e, n = P(x, y)
        pot(p, e, n, gz(p, e, n), .24)
    cycles(p, (8.6, 151.2), (.6, 149.4), 13, 'b13-gate', 3, rail=False)


def road_line(n, xs, y):
    """Campus points at offsets xs along a block's front, y out from its door."""
    e, n_, d = DOORS[n]
    a, o = radians(d+90), radians(d)
    return [(e+x*cos(a)+y*cos(o), n_+x*sin(a)+y*sin(o)) for x in xs]


def beside(name, d, a, b, step=8.):
    """Polyline offset d to the right of a road, between two distances along it."""
    import roads
    line = LineString(roads.smooth(roads.BY[name]['pts'])).simplify(.05)
    out = []
    for k in range(int((b-a)/step)+1):
        s = a+k*step
        q, r = line.interpolate(s), line.interpolate(s+.5)
        u = _unit((r.x-q.x, r.y-q.y, 0))
        out.append((q.x+u[1]*d, q.y-u[0]*d))
    return out


@yard('b22-yard', (19., -100.), 22, ranges=(190,))
def b22_yard(p):
    """Green chain-link on a white plinth, mustard piers and an open barred gate in front of Block 22 (August 2026)."""
    line = beside('Hostel road', 5.95, 24., 116., 4.)
    e, n_, d = DOORS['22']
    o = radians(d+90)
    side = lambda q: (q[0]-e)*cos(o)+(q[1]-n_)*sin(o)       # along the front, northwards positive
    north = [q for q in line if side(q) > 7.4]
    south = [q for q in line if side(q) < -7.4]
    gate = [min(line, key=lambda q: abs(side(q)-v)) for v in (7.4, -7.4)]
    chain(p, north); chain(p, south)
    for q, s in ((north[-1], -1), (south[0], 1)):
        v = _unit((south[0][0]-north[-1][0], south[0][1]-north[-1][1], 0))
        pier(p, q[0]-v[0]*s*.45, q[1]-v[1]*s*.45, 'mustard', 2.45, .7, lamp=False)
    for q in (north[0], south[-1]):
        pier(p, *q, 'mustard', 2.45, .6, lamp=False)
    with p.along(north[-1], south[0]) as L:
        leaf(p, .9, .3, 3.2, 100., 'green', 1.9)
        leaf(p, L-.9, .3, 3.2, 80., 'green', 1.9)
    with out_frame(p, '22'):
        for x in (-12.5, 13.5):
            bench(p, x, -3.2, 0., f'b22-bench-{"a" if x < 0 else "b"}')
        litter(p, 9.2, -4.)
        scooters(p, (22.5, -7.8), (17.5, -7.8), 6)
    cycles(p, *road_line('22', (-15., -21.), 3.2), 9, 'b22', 3)


@yard('b12-yard', (-198., -414.), 12, wear=.6)
def b12_yard(p):
    """Barred fence between rough white posts and laterite gate piers in front of Block 12 (2018)."""
    with out_frame(p, '12'):
        y = -13.
        for x0, x1 in ((-17., -3.4), (3.4, 17.)):
            n = round((x1-x0)/2.7)
            for k in range(n+1):
                x = x0+(x1-x0)*k/n
                if abs(abs(x)-3.4) > .1:
                    pier(p, x, y, 'white', 2.1, .32, lamp=False)
                if k < n:
                    a, b = x+.16, x+(x1-x0)/n-.16
                    z = min(gz(p, a, y), gz(p, b, y))
                    p.box(a, b, y-.1, y+.1, z-.4, z+.35, 'plaster_old', 'cfcabd', skip='b')
                    for q in (.45, 1.15, 1.8):
                        p.tube([(a, y, z+q), (b, y, z+q)], .016, 'metal', '3b352f', 4)
                    m = round((b-a)/.15)
                    for i in range(m+1):
                        u = a+(b-a)*i/m
                        for s in (1, -1):
                            p.face([(u-.01, y-.003*s, z+.35), (u+.01, y-.003*s, z+.35), (u+.01, y-.003*s, z+1.95), (u-.01, y-.003*s, z+1.95)][::s], 'metal', 'a79f92')
                    p.block(rect2(a, y-.12, b, y+.12), z-.4, z+2.)
        for x in (-3.4, 3.4):
            pier(p, x, y, 'laterite', 2.35, .66, lamp=False)
        leaf(p, -3., y+.3, 2.7, 95., 'pale', 2.)
        leaf(p, 3., y+.3, 2.7, 85., 'pale', 2.)
        pave(p, [(-2.6, -19.2), (2.6, -19.2), (2.6, -.6), (-2.6, -.6)], 'paver_grey', 'd8d0c4')
        litter(p, 3.8, -3.4)
        bench(p, -6.2, -3.2, 0., 'b12-bench')
    cycles(p, *road_line('12', (-6., -12.), 5.), 8, 'b12', 2)


def plain_yard(n, tag, length, width=3.2, mat='paver_grey', tint='d8d0c4', cyc=(5., 10.5), cy=3., bx=-5.6, seats=1, fence=None):
    """Walk to the road, cycle rack, benches and a bin in front of a block that has no photo of its forecourt. GUESS."""
    e, n_, d = DOORS[n]
    at = (round(e+4*cos(radians(d)), 2), round(n_+4*sin(radians(d)), 2))

    def fn(p):
        path_out(p, n, width, length, mat, tint)
        if cyc:
            cycles(p, *road_line(n, cyc[::-1] if cyc[0] < cyc[1] else cyc, cy)[::1], 8, tag, 2)
        with out_frame(p, n):
            for k in range(seats):
                bench(p, bx-k*2.6, -cy, 0., f'{tag}-bench-{k+1}')
            litter(p, bx+1.8, -cy)
    yard(tag+'-yard', at, sum(map(ord, tag)))(fn)


plain_yard('7', 'b7', 5.4, cy=2.6)
plain_yard('8', 'b8', 5.8, cy=2.6)
plain_yard('9', 'b9', 9., 6.4, 'concrete', 'a9a294', cyc=(8., 14.), cy=3.4, bx=-7.2, seats=2)
plain_yard('10', 'b10', 45., 3., 'paver_red', 'e2d2c8', cyc=(-4., -8.6), cy=8., bx=9.5, seats=2)
plain_yard('11', 'b11', 22.8, 3., cy=3.)
plain_yard('13', 'b13', 24.6, 5., 'concrete', 'b5ad9f', cyc=(7., 13.), cy=3.2, bx=-7., seats=2)
plain_yard('21N', 'b21n', 10.6, 3.4, cyc=(6., 12.), cy=4., bx=-6., seats=2)
plain_yard('21S', 'b21s', 23.6, 3.4, cyc=(-6., -12.), cy=5., bx=8.5, seats=2)
plain_yard('23', 'b23', 4.8, 5., cyc=(6., 9.), cy=2.4, bx=-6.)
