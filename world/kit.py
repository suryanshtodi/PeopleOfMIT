"""Modelling kit for the MIT game world. Read world/CONTRACT.md first.

Local frame: x right, y forward, z up, metres. `with p.at(e, n, z, deg):` moves and turns it.
Every face gets world-scaled UVs automatically, so textures keep a constant real size.
"""
from array import array
from contextlib import contextmanager
from math import atan2, ceil, cos, degrees, hypot, pi, radians, sin, sqrt
import shapely as sh
from shapely.geometry import LineString, Point, Polygon, box as rect2

# Layer index in the shared texture array. Tintable layers are near-neutral: the tint sets their colour.
MATS = ['plaster', 'plaster_old', 'concrete', 'brick', 'brick_dark', 'clay_tile', 'sheet_metal', 'metal',
        'granite', 'granite_dark', 'plaza_stone', 'paver_red', 'paver_grey', 'asphalt', 'cobble', 'grass',
        'laterite', 'forest_floor', 'stone_wall', 'track', 'turf', 'court', 'floor_tile', 'wood',
        'solar', 'fabric', 'paint', 'marble', 'sand', 'glass', 'glow', 'mesh', 'windows']
LAYER = {k: i for i, k in enumerate(MATS)}
# Which draw group a material belongs to. Everything not listed is 'solid'.
GROUP = {'glass': 'glass', 'windows': 'glass', 'glow': 'glow', 'mesh': 'cut'}
WHITE, CREAM = 'f3f0e8', 'efe3be'


def rgb(c):
    if isinstance(c, str):
        c = c.lstrip('#')
        return tuple(int(c[i:i+2], 16) for i in (0, 2, 4))
    return c


def lerp(a, b, t):
    return tuple(x+(y-x)*t for x, y in zip(a, b))


def _sub(a, b): return (a[0]-b[0], a[1]-b[1], a[2]-b[2])
def _cross(a, b): return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])


def _unit(v):
    n = sqrt(v[0]*v[0]+v[1]*v[1]+v[2]*v[2])
    return (v[0]/n, v[1]/n, v[2]/n) if n > 1e-12 else (0., 0., 1.)


class Piece:
    """One streamed asset at one level of detail: lod 0 near, 1 middle, 2 far."""

    def __init__(self, name, origin, lod=0):
        self.name, self.origin, self.lod = name, tuple(origin), lod
        self.v = {}        # group -> array('f'): x y z nx ny nz u v
        self.c = {}        # group -> array('B'): layer r g b a
        self.i = {}        # group -> array('I')
        self.walks, self.blocks, self.lights, self.spots, self.signs = [], [], [], [], []
        self._m = [(1., 0., 0., 0., 0.)]      # cos, sin, tx, ty, tz

    # ---- frames ----
    @contextmanager
    def at(self, x=0., y=0., z=0., deg=0.):
        """Nested local frame: translate to (x, y, z), then turn deg anticlockwise."""
        c, s, tx, ty, tz = self._m[-1]
        r = radians(deg)
        self._m.append((c*cos(r)-s*sin(r), s*cos(r)+c*sin(r), tx+c*x-s*y, ty+s*x+c*y, tz+z))
        try:
            yield self
        finally:
            self._m.pop()

    @contextmanager
    def along(self, a, b, z=0.):
        """Frame on the wall line a->b: x runs along it, -y points OUTWARD for an anticlockwise footprint."""
        with self.at(a[0], a[1], z, degrees(atan2(b[1]-a[1], b[0]-a[0]))):
            yield hypot(b[0]-a[0], b[1]-a[1])

    def world(self, q):
        c, s, tx, ty, tz = self._m[-1]
        return (tx+c*q[0]-s*q[1], ty+s*q[0]+c*q[1], tz+(q[2] if len(q) > 2 else 0.))

    def heading(self, deg=0.):
        """World angle (degrees anticlockwise from east) of a local direction."""
        c, s = self._m[-1][:2]
        return degrees(atan2(s, c))+deg

    # ---- raw faces ----
    def face(self, pts, mat, tint=WHITE, a=255, normals=None, uv=None):
        """Convex planar polygon, anticlockwise seen from the front. `a` is 255 normally (see CONTRACT)."""
        q = [self.world(p) for p in pts]
        n = None
        for k in range(1, len(q)-1):
            w = _cross(_sub(q[k], q[0]), _sub(q[k+1], q[0]))
            if w[0]*w[0]+w[1]*w[1]+w[2]*w[2] > 1e-14:
                n = _unit(w)
                break
        if n is None:
            return
        g = GROUP.get(mat, 'solid')
        v = self.v.setdefault(g, array('f'))
        c = self.c.setdefault(g, array('B'))
        ix = self.i.setdefault(g, array('I'))
        ox, oy, oz = self.origin
        if uv is None:
            if abs(n[2]) > .8:
                uv = [(x-ox, y-oy) for x, y, z in q]
            else:
                h = hypot(n[0], n[1])
                tx, ty = -n[1]/h, n[0]/h              # horizontal tangent
                k = 1/h                                # keeps texture scale on slopes
                uv = [((x-ox)*tx+(y-oy)*ty, (z-oz)*k) for x, y, z in q]
        if max(abs(t) for w in uv for t in w) > 120:          # packed UVs span 128 m; every texture repeats at 64 m
            ku, kv = 64*round(uv[0][0]/64), 64*round(uv[0][1]/64)
            uv = [(a_-ku, b_-kv) for a_, b_ in uv]
        if normals is not None:
            cc, ss = self._m[-1][:2]
            normals = [(cc*a_-ss*b_, ss*a_+cc*b_, c_) for a_, b_, c_ in normals]
        base = len(v)//8
        r, gg, b = rgb(tint)
        layer = LAYER[mat]
        for k, (x, y, z) in enumerate(q):
            m = normals[k] if normals is not None else n
            v.extend((x-ox, y-oy, z-oz, m[0], m[1], m[2], uv[k][0], uv[k][1]))
            c.extend((layer, r, gg, b, a))
        for k in range(1, len(q)-1):
            ix.extend((base, base+k, base+k+1))

    def quad(self, a, b, c, d, mat, tint=WHITE, **kw):
        self.face((a, b, c, d), mat, tint, **kw)

    def flat(self, poly, z, mat, tint=WHITE, up=True, **kw):
        """Horizontal shapely polygon (holes allowed) at height z, or z(x, y) callable."""
        f = z if callable(z) else (lambda x, y: z)
        for part in sh.get_parts(poly):
            if part.geom_type != 'Polygon' or part.area < 1e-6:
                continue
            for t in sh.constrained_delaunay_triangles(part).geoms:
                p = list(sh.orient_polygons(t).exterior.coords)[:3]
                if not up:
                    p.reverse()
                self.face([(x, y, f(x, y)) for x, y, *_ in p], mat, tint, **kw)

    # ---- solids ----
    def box(self, x0, x1, y0, y1, z0, z1, mat, tint=WHITE, skip='', top=None):
        """Axis-aligned box in the local frame. skip any of 'n s e w t b' (n is +y, e is +x)."""
        A, B_, C, D = (x0, y0), (x1, y0), (x1, y1), (x0, y1)
        for k, p, q in (('s', A, B_), ('e', B_, C), ('n', C, D), ('w', D, A)):
            if k not in skip:
                self.face([(*p, z0), (*q, z0), (*q, z1), (*p, z1)], mat, tint)
        if 't' not in skip:
            m, t = top or (mat, tint)
            self.face([(*A, z1), (*B_, z1), (*C, z1), (*D, z1)], m, t)
        if 'b' not in skip:
            self.face([(*D, z0), (*C, z0), (*B_, z0), (*A, z0)], mat, tint)

    def prism(self, poly, z0, z1, mat, tint=WHITE, top=None, bottom=False):
        """Extrude a shapely polygon. top=(mat, tint) overrides the cap, top=False omits it."""
        for part in sh.get_parts(poly):
            part = sh.orient_polygons(part)
            for ring in (part.exterior, *part.interiors):
                cs = list(ring.coords)
                for a, b in zip(cs, cs[1:]):
                    self.face([(*a[:2], z0), (*b[:2], z0), (*b[:2], z1), (*a[:2], z1)], mat, tint)
            if top is not False:
                m, t = top or (mat, tint)
                self.flat(part, z1, m, t)
            if bottom:
                self.flat(part, z0, mat, tint, up=False)

    def lathe(self, profile, mat, tint=WHITE, seg=16, x=0., y=0., deg0=0., deg1=360.):
        """Spin [(radius, z), ...] listed bottom to top round a vertical axis, with smooth sides."""
        seg = max(5, seg//(1+self.lod))
        full = abs(deg1-deg0-360) < 1e-6
        an = [radians(deg0+(deg1-deg0)*k/seg) for k in range(seg+1)]
        for (r0, z0), (r1, z1) in zip(profile, profile[1:]):
            L = hypot(r1-r0, z1-z0) or 1
            nr, nz = (z1-z0)/L, (r0-r1)/L
            for k in range(seg):
                a, b = an[k], an[(k+1) % seg if full and k == seg-1 else k+1]
                ca, sa, cb, sb = cos(a), sin(a), cos(b), sin(b)
                P = [(x+r0*ca, y+r0*sa, z0), (x+r0*cb, y+r0*sb, z0), (x+r1*cb, y+r1*sb, z1), (x+r1*ca, y+r1*sa, z1)]
                N = [(nr*ca, nr*sa, nz), (nr*cb, nr*sb, nz), (nr*cb, nr*sb, nz), (nr*ca, nr*sa, nz)]
                if r0 < 1e-6:
                    P, N = P[1:], N[1:]
                elif r1 < 1e-6:
                    P, N = P[:3], N[:3]
                self.face(P, mat, tint, normals=N)

    def cyl(self, x, y, z0, z1, r, mat, tint=WHITE, seg=12, r1=None, caps=True):
        r1 = r if r1 is None else r1
        self.lathe([(r, z0), (r1, z1)], mat, tint, seg, x, y)
        if caps and self.lod < 2:
            n = max(5, seg//(1+self.lod))
            ring = [(x+r1*cos(2*pi*k/n), y+r1*sin(2*pi*k/n), z1) for k in range(n)]
            self.face(ring, mat, tint)

    def tube(self, pts, r, mat='metal', tint='c9ccce', seg=6):
        """Round bar through 3D points. Becomes a flat ribbon at lod 1 and vanishes at lod 2."""
        if self.lod == 2:
            return
        seg = seg if self.lod == 0 else 3
        for a, b in zip(pts, pts[1:]):
            d = _unit(_sub(b, a))
            u = _unit(_cross(d, (0, 0, 1) if abs(d[2]) < .9 else (1, 0, 0)))
            w = _cross(u, d)
            for k in range(seg):
                s, t = 2*pi*k/seg, 2*pi*(k+1)/seg
                n0 = tuple(u[j]*cos(s)+w[j]*sin(s) for j in range(3))
                n1 = tuple(u[j]*cos(t)+w[j]*sin(t) for j in range(3))
                P = [tuple(a[j]+r*n0[j] for j in range(3)), tuple(b[j]+r*n0[j] for j in range(3)),
                     tuple(b[j]+r*n1[j] for j in range(3)), tuple(a[j]+r*n1[j] for j in range(3))]
                self.face(P, mat, tint, normals=[n0, n0, n1, n1])

    # ---- architecture ----
    def wall(self, a, b, z0, z1, mat, tint=WHITE, openings=(), depth=.18, reveal=None, back=False):
        """Outside wall face from a to b with real holes.

        Openings are dicts: x0, x1 along the wall, z0, z1 absolute local heights, and
          arch=True      round-headed: z1 is the crown
          fill='window' | 'door' | 'void' | 'louvre' (default 'window')
          frame, glass   tints; nx, nz panes across and up; sill=True adds a projecting sill
        """
        with self.along(a, b) as L:
            if self.lod == 2:
                openings = ()
            holes = sorted((dict(o) for o in openings), key=lambda o: o['x0'])
            zs = sorted({z0, z1, *(z for o in holes for z in (o['z0'], o['z1']) if z0 < z < z1)})
            for lo, hi in zip(zs, zs[1:]):
                x = 0.
                mid = (lo+hi)/2
                for o in holes:
                    if o['z0'] < mid < o['z1']:
                        if o['x0'] > x+1e-4:
                            self.face([(x, 0, lo), (o['x0'], 0, lo), (o['x0'], 0, hi), (x, 0, hi)], mat, tint)
                        x = max(x, o['x1'])
                if L > x+1e-4:
                    self.face([(x, 0, lo), (L, 0, lo), (L, 0, hi), (x, 0, hi)], mat, tint)
            for o in holes:
                self._opening(o, mat, tint, depth, reveal or tint)
            if back:
                self.face([(L, depth, z0), (0, depth, z0), (0, depth, z1), (L, depth, z1)], mat, tint)

    def _opening(self, o, mat, tint, d, reveal):
        x0, x1, z0, z1 = o['x0'], o['x1'], o['z0'], o['z1']
        fill, w = o.get('fill', 'window'), x1-x0
        arch = o.get('arch')
        rim = [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]
        if arch:
            r, cx = w/2, (x0+x1)/2
            rise = min(r, z1-z0-.05)
            n = 14 if self.lod == 0 else 6
            top = [(cx+r*cos(pi*k/n), z1-rise+rise*sin(pi*k/n)) for k in range(n+1)]
            for side, pts in ((x1, top[:n//2+1]), (x0, top[n//2:])):        # spandrels
                for p, q in zip(pts, pts[1:]):
                    self.face([(side, 0, z1), (q[0], 0, q[1]), (p[0], 0, p[1])], mat, tint)
            rim = [(x0, z0), (x1, z0), *top]
        if self.lod == 0 or fill == 'void':
            for p, q in zip(rim, rim[1:]+rim[:1]):
                if hypot(p[0]-q[0], p[1]-q[1]) > 1e-5:
                    self.face([(p[0], 0, p[1]), (p[0], d, p[1]), (q[0], d, q[1]), (q[0], 0, q[1])], mat, reveal)
        if fill == 'void':
            return
        y = d if self.lod == 0 else -.015
        frame, glass = o.get('frame', 'e8e6df'), o.get('glass', '8fa9b5')
        if fill == 'louvre':
            for k in range(int((z1-z0)/.14)) if self.lod == 0 else ():
                z = z0+k*.14
                self.face([(x0, y-.09, z), (x1, y-.09, z), (x1, y, z+.12), (x0, y, z+.12)], 'metal', frame)
            self.face([(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], 'paint', '2b2d2e')
            return
        self.face([(px, y, pz) for px, pz in rim], 'glass', glass)
        if self.lod:
            return
        t = o.get('bar', .055)
        nx, nz = o.get('nx', max(1, round(w/.75))), o.get('nz', 1 if z1-z0 < 1.5 else 2)
        spring = z1-(w/2 if arch else 0)
        for k in range(nx+1):
            x = x0+w*k/nx
            top_z = z1 if not arch else spring+sqrt(max(0, (w/2)**2-(x-(x0+x1)/2)**2))
            xx = min(max(x, x0+t/2), x1-t/2)
            self.box(xx-t/2, xx+t/2, y-t, y-.004, z0, top_z, 'metal', frame, skip='nbt')
        for k in range(nz+1):
            z = z0+(spring-z0)*k/nz
            zz = min(max(z, z0+t/2), z1-t/2)
            self.box(x0, x1, y-t, y-.004, zz-t/2, zz+t/2, 'metal', frame, skip='newb')
        if o.get('sill'):
            self.box(x0-.08, x1+.08, -.09, .02, z0-.09, z0, 'concrete', o.get('sill_tint', 'd9d4c6'), skip='n')
        if fill == 'door':
            self.box((x0+x1)/2-.02, (x0+x1)/2+.02, y-t-.03, y-t, z0+.9, z0+1.25, 'metal', '8d9092', skip='n')

    def bays(self, L, z0, floors, floor_h, bay, w, h, sill=.95, margin=.6, **kw):
        """Regular window grid for wall(openings=...): returns floors x n openings centred on length L."""
        n = max(1, int((L-2*margin)//bay))
        s = (L-n*bay)/2
        return [dict(x0=s+(i+.5)*bay-w/2, x1=s+(i+.5)*bay+w/2, z0=z0+f*floor_h+sill, z1=z0+f*floor_h+sill+h, **kw)
                for f in range(floors) for i in range(n)]

    def shell(self, poly, z0, z1, mat, tint=WHITE, openings=None, **kw):
        """Walls round a footprint and its courtyards. openings(i, a, b, L) -> list, called for every edge."""
        i = 0
        for part in sh.get_parts(poly):
            part = sh.orient_polygons(part)
            for ring in (part.exterior, *part.interiors):
                cs = [c[:2] for c in ring.coords]
                for a, b in zip(cs, cs[1:]):
                    L = hypot(b[0]-a[0], b[1]-a[1])
                    if L > .02:
                        self.wall(a, b, z0, z1, mat, tint, openings(i, a, b, L) if openings else (), **kw)
                    i += 1

    def band(self, poly, z0, z1, out, mat, tint=WHITE):
        """Projecting course, cornice, chajja or slab edge that follows a footprint."""
        ring = poly.buffer(out, join_style='mitre', mitre_limit=2).difference(poly.buffer(-.02, join_style='mitre'))
        self.prism(ring, z0, z1, mat, tint, bottom=self.lod < 2)

    def roof_flat(self, poly, z, mat='concrete', tint='a9a79f', parapet=.9, thick=.2, wall=('plaster', WHITE)):
        self.flat(poly, z, mat, tint)
        if parapet and self.lod < 2:
            ring = poly.difference(poly.buffer(-thick, join_style='mitre'))
            self.prism(ring, z, z+parapet, *wall)
        elif parapet:
            self.prism(poly, z, z+parapet, *wall, top=(mat, tint))

    def roof_pitched(self, poly, z, pitch=24., overhang=.7, mat='clay_tile', tint='b5573c', run=None, soffit=WHITE):
        """Hip roof over any footprint. With a courtyard, or run=..., both slopes meet on a ring ridge."""
        rim = poly.buffer(overhang, join_style='mitre', mitre_limit=2.5)
        run = run or sh.maximum_inscribed_circle(poly, tolerance=.1).length
        k = sin(radians(pitch))/cos(radians(pitch))
        steps = 1 if self.lod == 2 else 3
        cur, d0 = rim, -overhang
        for s in range(1, steps+1):
            d1 = -overhang+(run+overhang)*(s/steps if s < steps else .985)
            nxt = poly.buffer(-d1, join_style='mitre', mitre_limit=2.5)
            lo, hi, bnd = z+k*d0, z+k*d1, cur.boundary
            strip = cur.difference(nxt)
            self.flat(strip, lambda x, y: lo if bnd.distance(Point(x, y)) < .02 else hi, mat, tint)
            cur, d0 = nxt, d1
            if nxt.is_empty:
                break
        if not cur.is_empty:
            self.flat(cur, z+k*d0, mat, tint)
        if self.lod == 0:
            self.flat(rim.difference(poly), z-k*overhang-.02, 'plaster', soffit, up=False)
            self.prism(rim.difference(rim.buffer(-.05, join_style='mitre')), z-k*overhang-.14, z-k*overhang+.04, 'wood', '6d4a38')

    def stairs(self, x0, x1, y0, z0, n, rise=.15, run=.3, mat='granite', tint='a39787', collide=True, cheeks=False):
        """Straight flight climbing towards +y from (y0, z0), with a matching walkable ramp."""
        if self.lod < 2:
            for k in range(n):
                y, z = y0+k*run, z0+k*rise
                self.face([(x0, y, z), (x1, y, z), (x1, y, z+rise), (x0, y, z+rise)], mat, tint)
                self.face([(x0, y, z+rise), (x1, y, z+rise), (x1, y+run, z+rise), (x0, y+run, z+rise)], mat, tint)
        else:
            self.face([(x0, y0, z0), (x1, y0, z0), (x1, y0+n*run, z0+n*rise), (x0, y0+n*run, z0+n*rise)], mat, tint)
        for x, flip in ((x0, 0), (x1, 1)):
            q = [(x, y0, z0), (x, y0+n*run, z0+n*rise), (x, y0+n*run, z0)]
            self.face(q if flip == 0 else q[::-1], 'concrete', tint)
        if cheeks and self.lod < 2:
            for x in (x0-.2, x1):
                self.box(x, x+.2, y0-.1, y0+n*run, z0-.3, z0+n*rise+.1, 'concrete', WHITE)
        if collide:
            self.walk([(x0, y0-run*.5), (x1, y0-run*.5), (x1, y0+n*run), (x0, y0+n*run)],
                      [z0, z0, z0+n*rise, z0+n*rise])

    def rail(self, pts, h=1., tint='c9ccce', post=1.6, bars=2, r=.022, collide=True):
        """Tubular guard rail along 3D floor points."""
        self.tube([(x, y, z+h) for x, y, z in pts], r*1.25, 'metal', tint)
        if self.lod == 0:
            for j in range(1, bars+1):
                self.tube([(x, y, z+h*j/(bars+1)) for x, y, z in pts], r*.7, 'metal', tint, 4)
            for a, b in zip(pts, pts[1:]):
                n = max(1, round(hypot(b[0]-a[0], b[1]-a[1])/post))
                for k in range(n+1):
                    x, y, z = lerp(a, b, k/n)
                    self.tube([(x, y, z), (x, y, z+h)], r, 'metal', tint, 5)
        if collide:
            for a, b in zip(pts, pts[1:]):
                self.block_line(a, b, .1, min(a[2], b[2])-.1, max(a[2], b[2])+h)

    def fence(self, a, b, z, h=1.8, post_tint='1f6b45', mesh_tint='8f9994', gap=2.4, collide=True):
        """Chain-link fence. z may be a callable z(x, y) in the local frame."""
        f = z if callable(z) else (lambda x, y: z)
        L = hypot(b[0]-a[0], b[1]-a[1])
        n = max(1, round(L/gap))
        for k in range(n):
            p, q = lerp(a, b, k/n), lerp(a, b, (k+1)/n)
            zp, zq = f(*p), f(*q)
            if self.lod < 2:
                self.face([(*p, zp), (*q, zq), (*q, zq+h), (*p, zp+h)], 'mesh', mesh_tint)
            if self.lod == 0:
                self.tube([(*p, zp-.1), (*p, zp+h)], .03, 'metal', post_tint, 5)
                self.tube([(*p, zp+h), (*q, zq+h)], .02, 'metal', post_tint, 4)
        if collide:
            self.block_line(a, b, .12, min(f(*a), f(*b))-.5, max(f(*a), f(*b))+h)

    # ---- things that are not triangles ----
    def walk(self, poly, z):
        """Walkable floor: polygon points plus one height, or one height per corner (planar ramps). lod 0 only."""
        if self.lod:
            return
        if isinstance(poly, Polygon):
            poly = [c[:2] for c in list(poly.exterior.coords)[:-1]]
        zs = [z]*len(poly) if isinstance(z, (int, float)) else list(z)
        self.walks.append([tuple(round(v, 3) for v in self.world((x, y, h))) for (x, y), h in zip(poly, zs)])

    def block(self, poly, z0, z1):
        """Solid volume players cannot enter, between two local heights. Convex or concave, no holes."""
        if self.lod:
            return
        for part in sh.get_parts(poly) if hasattr(poly, 'geom_type') else [Polygon(poly)]:
            if len(part.interiors):
                raise ValueError(self.name+': block() needs polygons without holes; use block_line per wall')
            pts = [self.world((c[0], c[1], 0)) for c in list(sh.orient_polygons(part).exterior.coords)[:-1]]
            tz = self._m[-1][4]
            self.blocks.append(dict(p=[(round(x, 3), round(y, 3)) for x, y, _ in pts], z0=round(z0+tz, 3), z1=round(z1+tz, 3)))

    def block_line(self, a, b, width, z0, z1):
        self.block(LineString([a[:2], b[:2]]).buffer(width/2, cap_style='flat'), z0, z1)

    def light(self, x, y, z, kind='street', tint='ffd9a0', power=1.):
        """kind: street, wall, tube, flood, bollard, string. The renderer decides which become real lights."""
        if self.lod == 0:
            w = self.world((x, y, z))
            self.lights.append(dict(p=[round(v, 2) for v in w], kind=kind, tint=tint, power=power, deg=round(self.heading(-90), 1)))

    def spot(self, id, kind, x, y, z, deg=-90., **data):
        """Interaction point. kind: seat, shop, door, board, cycle, bed, desk, npc, view, court, pump, info.

        deg is the local direction a player faces when using it (default -y, i.e. outward from a wall frame).
        """
        if self.lod == 0:
            self.spots.append(dict(id=id, kind=kind, p=[round(v, 3) for v in self.world((x, y, z))],
                                   deg=round(self.heading(deg), 1), **data))

    def sign(self, text, x, y, z, w, h, style='board', fg='ffffff', bg='20394a', sub='', deg=0.):
        """Lettering centred at (x, y, z), readable from local -y (outside a wall frame).

        style: board (filled panel), letters (raised lettering, no background), painted (weathered paint), neon.
        Drawn by the client in high resolution, so there is no need to model letters.
        """
        if self.lod == 0:
            self.signs.append(dict(text=text, sub=sub, p=[round(v, 3) for v in self.world((x, y, z))], w=w, h=h,
                                   deg=round(self.heading(deg-90), 2), style=style, fg=fg, bg=bg))
