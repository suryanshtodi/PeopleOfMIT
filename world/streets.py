"""Street furniture: painted kerbs, lamps, festoon bulbs, humps, gullies, stops, benches, signs and the Temple Run roof.

Everything is placed along the roads of roads.py and sorted into square pieces. Ground paint and paving belong to terrain.py.
Rebuild with `python world/build.py @streets` after the road network or the ground changes.
"""
from functools import lru_cache
from math import atan2, cos, degrees, hypot, pi, sin
from array import array
import json, pickle, random
import numpy as np
import shapely as sh
import shapely.ops
from shapely.geometry import LineString, Point, Polygon
import place, roads
from build import piece
from kit import GROUP, lerp, rgb

CELL, C0, R0 = 120, -400, -880
STONE = .6                                         # length of one painted kerb stone
KERB = {'gw': ('2f6d4c', 'dcd8ca'), 'bw': ('2e2f30', 'd9d4c6'), 'plain': ('a7a297', 'b1ac9f'), 'worn': ('9a978b', 'a5a194')}
STEEL, DARK, GREEN = 'a9afb2', '2c2f31', '2f6b45'
FENCE = json.loads((place.ROOT/'public/world/ground.json').read_text())['fence'] if (place.ROOT/'public/world/ground.json').exists() else []

# road: (lamp, spacing, side)
LAMPS = {**{k: ('twin', 30, s) for k, s in {'Academic avenue': 'left', 'West avenue': 'right', 'Gate 1 road': 'right', 'Library road': 'left', 'West road': 'left', 'Hostel road': 'left', 'Temple road': 'right',
                                           'Hostel ridge road': 'right', 'FC1 road': 'right', 'Block 22 road': 'right', 'M. Visvesvaraya Road': 'left', 'Tech Shop road': 'left'}.items()},
         **{k: ('arm', 36, s) for k, s in {'AB1 east road': 'right', 'AB4 link': 'right', 'KEF road': 'right', 'AB5 drive': 'right', 'Block 16 link': 'right', 'Block 20 road': 'left', 'Block 19 link': 'right', 'Block 17 link': 'left',
                                          'Block 18 loop': 'right', 'Block 14 drive': 'right', 'Block 15 drive': 'right', 'Sports Park road': 'left', 'Block 10 road': 'left', 'Block 7 lane': 'right', 'Mess lane': 'right',
                                          'Gate 3 road': 'right', 'Quarters road': 'right', 'Garden road': 'left', 'Quarters cross road': 'left', 'Forest lane': 'right', 'Workshop end road': 'left', 'Pavilion lane': 'left',
                                          'Gate 4 road': 'left', 'Gate 3 lane': 'left', 'Workshop street west': 'left', 'Workshop street east': 'right', 'Temple Run': 'left', 'Design loop': 'left'}.items()},
         'Workshop road': ('lantern', 15, 'left')}
FESTOON = [('West road', 'left', 7, 62), ('Academic avenue', 'left', 12, 122), ('FC1 road', 'right', 10, 46), ('Block 22 road', 'left', 190, 268)]       # strings of bulbs on the roads round the plaza
BENCHES = [('West road', 'left', 26), ('West road', 'left', 48), ('Academic avenue', 'left', 40), ('Academic avenue', 'left', 72), ('Academic avenue', 'left', 104), ('Academic avenue', 'left', 172),
           ('Library road', 'left', 150), ('Hostel road', 'left', 128), ('Block 22 road', 'left', 240), ('Hostel ridge road', 'right', 128), ('Hostel ridge road', 'right', 214), ('Temple road', 'right', 96),
           ('Gate 1 road', 'left', 120), ('West avenue', 'right', 150)]
LIMITS = [('Academic avenue', 'left', 30), ('Academic avenue', 'right', 235), ('West road', 'left', 34), ('West road', 'right', 90), ('Hostel road', 'left', 24), ('Hostel ridge road', 'left', 30), ('Hostel ridge road', 'right', 330),
          ('Library road', 'left', 120), ('Gate 1 road', 'left', 60), ('Temple road', 'left', 40), ('Block 22 road', 'left', 40), ('FC1 road', 'left', 24)]
POSTS = [('Academic avenue', 'left', 16, -1, ['↑ BLOCKS 1-4', '↑ LIBRARY  AB3  AB4', '↑ AB1  AB2  AB5']), ('FC1 road', 'left', 6, -1, ['↑ FOOD COURT 1', '↑ TEMPLE RUN  B16-18']),
         ('Hostel road', 'left', 12, -1, ['↑ BLOCKS 5-8', '↑ TECHSHOP', '← BLOCKS 14-20  FC2']), ('Hostel road', 'left', 154, -1, ['← BLOCKS 14-20', '← FOOD COURT 2', '↑ TECHSHOP']),
         ('Library road', 'right', 10, 1, ['↑ LIBRARY', '→ KEF']), ('West road', 'left', 12, -1, ['↑ GATE 3', '→ GATE 1'])]


# --- parts -------------------------------------------------------------------------------------
def post_block(p, r, h):
    p.block([(-r, -r), (r, -r), (r, r), (-r, r)], -.2, h)


def twin(p, lod, arms=2, h=7.4, tint='eef3ff'):
    """Steel column with LED heads on arms along local +-y; the first head hangs over the road (-y)."""
    if lod == 0:
        p.box(-.16, .16, -.16, .16, -.3, .12, 'concrete', 'b9b4a8', skip='b')
        p.cyl(0, 0, .1, h, .075, 'metal', STEEL, 8, .045, caps=False)
        p.box(.05, .1, -.05, .05, .9, 1.25, 'metal', '8d9396', skip='b')
        post_block(p, .12, 3)
    else:
        p.box(-.06, .06, -.06, .06, 0, h, 'metal', STEEL, skip='tb')
    for s in (-1, 1)[:arms]:
        p.tube([(0, 0, h-.12), (0, s*.6, h+.12), (0, s*1.35, h+.2)], .028, 'metal', STEEL, 5)
        y0, y1 = sorted((s*1.3, s*1.95))
        p.box(-.12, .12, y0, y1, h+.16, h+.23, 'metal', '6d7376', skip='b')
        p.face([(-.1, y1-.04, h+.155), (.1, y1-.04, h+.155), (.1, y0+.04, h+.155), (-.1, y0+.04, h+.155)], 'glow', tint)
    p.light(0, -1.3, h+.1, 'street', tint, 1.2 if arms == 2 else 1.)


def arm(p, lod):
    twin(p, lod, 1, 6., 'ffe2b4')


def lantern(p, lod, h=3.3):
    """Black post with a warm lantern, as beside the project workshops."""
    if lod:
        p.box(-.035, .035, -.035, .035, 0, h-.4, 'metal', DARK, skip='tb'); p.box(-.1, .1, -.1, .1, h-.4, h, 'glow', 'ffb765', skip='b')
        return
    p.lathe([(.15, -.1), (.15, .1), (.08, .2), (.06, .75), (.075, .8), (.04, .9), (.032, h-.5), (.06, h-.46), (.08, h-.42)], 'metal', DARK, 10)
    p.lathe([(.075, h-.42), (.13, h-.12)], 'glow', 'ffb765', 6)
    p.lathe([(.17, h-.13), (.1, h-.02), (.03, h+.04), (.015, h+.14)], 'metal', DARK, 6)
    for k in range(6):
        a = pi*k/3
        p.tube([(.078*cos(a), .078*sin(a), h-.42), (.135*cos(a), .135*sin(a), h-.12)], .008, 'metal', DARK, 3)
    p.light(0, 0, h-.25, 'street', 'ffb765', .7)
    post_block(p, .1, 2.6)


def bowl(p, lod, h=3.5):
    """Low post with an upward bowl, at the north-east corner of the plaza."""
    if lod:
        p.box(-.04, .04, -.04, .04, 0, h-.3, 'metal', '55595c', skip='tb'); p.box(-.26, .26, -.26, .26, h-.12, h, 'metal', '55595c', skip='b')
        return
    p.cyl(0, 0, -.2, .3, .08, 'metal', '4a4e51', 8)
    p.cyl(0, 0, .3, h-.45, .05, 'metal', '55595c', 8, caps=False)
    p.lathe([(.05, h-.45), (.14, h-.28), (.34, h-.05), (.35, h)], 'metal', '55595c', 14)
    p.lathe([(.34, h-.01), (.1, h-.1), (0, h-.11)], 'glow', 'fff0d0', 12)
    p.light(0, 0, h+.05, 'street', 'ffe9c8', .7)
    post_block(p, .1, 3)


def bench(p, lod, id):
    """Green slatted bench facing local -y, two seats."""
    if lod:
        p.box(-.75, .75, -.22, .22, .4, .46, 'paint', GREEN, skip='b'); p.box(-.75, .75, .2, .26, .5, .85, 'paint', GREEN, skip='b')
        return
    for x in (-.6, .6):
        p.box(x-.03, x+.03, -.22, .24, 0, .05, 'metal', DARK, skip='b'); p.box(x-.03, x+.03, -.2, -.15, .05, .42, 'metal', DARK, skip='tb')
        p.box(x-.03, x+.03, .14, .2, .05, .42, 'metal', DARK, skip='tb'); p.box(x-.03, x+.03, -.2, .2, .38, .42, 'metal', DARK, skip='t')
        p.face([(x-.03, .19, .42), (x+.03, .19, .42), (x+.03, .29, .88), (x-.03, .29, .88)], 'metal', DARK); p.face([(x+.03, .24, .42), (x-.03, .24, .42), (x-.03, .34, .88), (x+.03, .34, .88)], 'metal', DARK)
    for y in (-.2, -.09, .02, .13):
        p.box(-.75, .75, y-.045, y+.045, .42, .455, 'paint', GREEN)
    for k, z in enumerate((.52, .65, .78)):
        y = .2+.029*(k+.3)
        p.box(-.75, .75, y-.02, y+.015, z, z+.09, 'paint', GREEN)
    for k in (0, 1):
        p.spot(f'{id}-{k+1}', 'seat', -.36+.72*k, -.02, .455)
    p.block([(-.75, .16), (.75, .16), (.75, .3), (-.75, .3)], 0, .88)


def bins(p, lod):
    """Green and yellow litter bins side by side."""
    for x, c in ((-.33, '3a7a4b'), (.33, 'd9b32a')):
        if lod:
            p.box(x-.2, x+.2, -.2, .2, .08, .85, 'paint', c, skip='b')
            continue
        p.lathe([(.2, .1), (.23, .82), (.25, .84), (.25, .9), (.2, .94)], 'paint', c, 12, x)
        p.cyl(x, 0, .9, .945, .2, 'metal', '26282a', 12)
        p.box(x-.02, x+.02, .22, .27, 0, 1., 'metal', '6f7578', skip='b')
    p.block([(-.6, -.26), (.6, -.26), (.6, .28), (-.6, .28)], 0, .95)


def limit(p, lod):
    """Round 20 km/h sign on a steel tube, readable from local -y."""
    p.tube([(0, 0, -.2), (0, 0, 2.45)], .025, 'metal', STEEL, 6)
    ring = lambda r, y, n: [(r*cos(2*pi*k/n), y, 2.2+r*sin(2*pi*k/n)) for k in range(n)]
    n = 20 if lod == 0 else 8
    p.face(ring(.3, -.03, n), 'paint', 'c0272d'); p.face(ring(.3, -.026, n)[::-1], 'metal', '9aa0a3')
    p.face(ring(.232, -.033, n), 'paint', 'f1efe8')
    p.sign('20', 0, -.037, 2.2, .34, .26, 'letters', '1d1d1f')
    if lod == 0:
        post_block(p, .05, 2.4)


def finger(p, lod, lines):
    """Direction boards between two posts, readable from local -y."""
    h = .3*len(lines)
    for x in (-1.02, 1.02):
        p.tube([(x, 0, -.2), (x, 0, 1.55+h)], .035, 'metal', '6d7376', 6)
    p.box(-1.05, 1.05, -.03, .03, 1.45, 1.5+h, 'metal', '1f5a45')
    for k, t in enumerate(lines):
        p.sign(t, 0, -.045, 1.33+h-.3*k, 1.96, .25, 'board', 'f3f2ea', '1f5a45')
    if lod == 0:
        for x in (-1.02, 1.02):
            p.block([(x-.05, -.05), (x+.05, -.05), (x+.05, .05), (x-.05, .05)], -.2, 2.6)


def stop(p, lod, id, name):
    """Buggy stop post."""
    p.tube([(0, 0, -.2), (0, 0, 2.7)], .032, 'metal', '3a5f52', 6)
    p.box(-.36, .36, -.025, .025, 1.95, 2.62, 'metal', '2b6a52')
    p.sign('BUGGY STOP', 0, -.035, 2.43, .66, .16, 'board', 'ffffff', '2b6a52'); p.sign(name, 0, -.035, 2.15, .66, .26, 'board', '21352d', 'eef0e4')
    if lod == 0:
        p.spot(f'st-stop-{id}', 'info', 0, -.5, 0, 90, name=name+' buggy stop')
        post_block(p, .06, 2.7)


def bollard(p, lod):
    if lod:
        p.box(-.05, .05, -.05, .05, 0, .9, 'metal', 'b8bdc0', skip='b')
        return
    p.cyl(0, 0, -.1, .92, .055, 'metal', 'b8bdc0', 10); p.lathe([(.058, .7), (.058, .8)], 'paint', 'b3262b', 10)
    post_block(p, .06, .92)


def gully(p, lod):
    """Cast grate in the gutter; x runs along the kerb."""
    if lod:
        return
    p.box(-.3, .3, -.2, .2, -.05, .012, 'metal', '1c1e1f', skip='b')
    for k in range(7):
        x = -.27+.09*k
        p.box(x-.018, x+.018, -.19, .19, .01, .024, 'metal', '63686a', skip='b')


# --- where things go ---------------------------------------------------------------------------
def beside(name, side, s, gap):
    """Point `gap` metres outside the kerb or footpath of a road, with the road's heading there and the ground level."""
    r = next(r for r in roads.network() if r['name'] == name)
    L = r['line'].length
    s = min(max(s, .6), L-.6)
    a, b = r['line'].interpolate(s-.5), r['line'].interpolate(s+.5)
    t = atan2(b.y-a.y, b.x-a.x)
    off = (r['w']/2+gap)*(1 if side == 'left' else -1)
    return (a.x+b.x)/2-sin(t)*off, (a.y+b.y)/2+cos(t)*off, degrees(t), r


def width(r, side):
    return r[side][0]+.1 if r[side] else 0


@lru_cache(maxsize=1)
def layout():
    """{(col, row): [(x, y, z, deg, draw), ...]} and {(col, row): kerb stones}."""
    asphalt = roads.paving()['asphalt']
    solid = sh.union_all([b['poly'] for b in place.B.values() if b['floors'] > 0])
    inside = Polygon(FENCE).buffer(28)
    keep_off = [asphalt.buffer(.18), solid.buffer(.9), place.PIT.buffer(.5), Point(0, 0).buffer(roads.RING_R)]
    zebra = sh.union_all([sh.convex_hull(sh.union_all([g for g in sh.get_parts(roads.paint()['zebra']) if g.distance(Point(roads.station(n, at)[0])) < 5])) for n, at, _ in roads.ZEBRAS])
    keep_off.append(zebra.buffer(2.2))
    for g in keep_off+[inside]:
        sh.prepare(g)
    out, spots = {}, []

    def add(x, y, deg, draw, room=1.6, force=False, z=None):
        if not force and (not inside.contains(Point(x, y)) or any(g.contains(Point(x, y)) for g in keep_off) or any((x-a)**2+(y-b)**2 < max(room, c)**2 for a, b, c in spots)):
            return False
        spots.append((x, y, room))
        out.setdefault((int((x-C0)//CELL), int((y-R0)//CELL)), []).append((x, y, place.ground(x, y) if z is None else z, deg, draw))
        return True
    flip = {'left': 0, 'right': 180}               # local -y towards the road
    # signs, stops and benches first: they have fixed places, lamps then keep clear of them
    p, at, _ = roads.route()
    for (id, name, *_), k in zip(roads.STOPS, at):
        d = p[(k+2) % len(p)]-p[k-2]; d /= hypot(*d)
        q = p[k].copy()
        while asphalt.buffer(.7).contains(Point(q)):
            q += np.array([-d[1], d[0]])*.2
        t = degrees(atan2(d[1], d[0]))
        add(*q, t, lambda p, lod, i=id, n=name: stop(p, lod, i, n), force=not any(g.contains(Point(q)) for g in keep_off[1:2]))
        for along, back, what in () if id == 'block16' else ((2.3, 1.1, lambda p, lod, i=id: bench(p, lod, 'st-stop-seat-'+i)), (4.2, 1.1, bins)):
            add(q[0]+d[0]*along-d[1]*back, q[1]+d[1]*along+d[0]*back, t, what)
    for k, (name, side, s) in enumerate(BENCHES):
        x, y, t, r = beside(name, side, s, 0)
        g = width(r, side)+1.9
        x, y, t, r = beside(name, side, s, g)
        add(x, y, t+flip[side], lambda p, lod, i=k: bench(p, lod, f'st-bench-{i+1:02d}'))
        x, y, t, r = beside(name, side, s+2.2, g)
        if k % 2 == 0:
            add(x, y, t+flip[side], bins)
    for name, side, s in LIMITS:
        x, y, t, r = beside(name, side, s, .45)
        add(x, y, t+(-90 if side == 'left' else 90), limit)
    for name, side, s, way, lines in POSTS:
        r = next(r for r in roads.network() if r['name'] == name)
        x, y, t, r = beside(name, side, s, width(r, side)+1.5)
        add(x, y, t-90 if way < 0 else t+90, lambda p, lod, q=lines: finger(p, lod, q), 2.)
    # lamps
    kinds = dict(twin=twin, arm=arm, lantern=lantern)
    for name, (kind, gap, side) in LAMPS.items():
        r = next(r for r in roads.network() if r['name'] == name)
        for s in np.arange(gap*.45, r['line'].length-4, gap):
            for ds in (0, 3, -3, 6, -6):
                x, y, t, r = beside(name, side, s+ds, .42 if kind != 'arm' or r['kerb'] else .7)
                if add(x, y, t+flip[side], kinds[kind], 2.2):
                    break
    for a in (38, 62, 110):                        # low bowls outside the ring at the north-east corner
        for r in (42.6, 44.5, 47):
            if add(r*cos(a*pi/180), r*sin(a*pi/180), a+90, bowl):
                break
    for x, y, t in ((118.6, -10.4, 20), (118.2, -9., 20), (119, -11.8, 20), (307.5, -64., 130), (308.8, -62.6, 130)):
        add(x, y, t, bollard, .5)
    # festoon bulbs between steel poles
    for name, side, s0, s1 in FESTOON:
        r = next(r for r in roads.network() if r['name'] == name)
        n = round((s1-s0)/9)
        q = [beside(name, side, s0+(s1-s0)*k/n, width(r, side)+.9)[:2] for k in range(n+1)]
        q = [(x, y, place.ground(x, y)) for x, y in q if not any(g.contains(Point(x, y)) for g in keep_off[:4])]
        for a, b in zip(q, q[1:]+[None]):
            add(a[0], a[1], 0, lambda p, lod, a=a, b=b: string(p, lod, a, b), .3, True)
    # humps, gullies and the drain across the avenue
    for name, at in roads.HUMPS:
        (x, y), (dx, dy), r = roads.station(name, at)
        add(x, y, degrees(atan2(dy, dx)), lambda p, lod, w=r['w']: hump(p, lod, w), 0, True)
    for r in roads.network():
        if r['kerb'] and r['cls'] == 'main' and r['name'] != 'Plaza ring':
            for s in np.arange(17, r['line'].length-8, 27):
                for side in ('left', 'right'):
                    x, y, t, _ = beside(r['name'], side, s+(8 if side == 'left' else 0), -.28)
                    if inside.contains(Point(x, y)) and not zebra.contains(Point(x, y)) and asphalt.buffer(-.15).contains(Point(x, y)) and not asphalt.buffer(-.9).contains(Point(x, y)):
                        add(x, y, t, gully, 0, True)
    foot = place.BANK_FACE                         # old water pipe along the foot of the laterite bank
    q = [foot.interpolate(s) for s in np.arange(.4, foot.length, 2.5)]
    q = [(a.x+.1*sin(k*1.7)+.12, a.y+.12) for k, a in enumerate(q)]
    q = [(x, y, place.ground(x, y)) for x, y in q]
    for a, b in zip(q, q[1:]):
        add(a[0], a[1], 0, lambda p, lod, a=a, b=b: pipe(p, lod, a, b), 0, True)
    x, y, t, r = beside('Academic avenue', 'left', 11, -3.5)
    add(x, y, t, lambda p, lod, w=r['w']: drain(p, lod, w), 0, True)
    fences(add)
    stones = {}
    for row in kerbs(asphalt, solid, zebra, inside):
        stones.setdefault((int((row[0]-C0)//CELL), int((row[1]-R0)//CELL)), []).append(row)
    return out, stones


def kerbs(asphalt, solid, zebra, inside):
    """Painted stones along the asphalt edge: (x0, y0, x1, y1, z0, z1, nx, ny, style, k). Normals point away from the road."""
    net = roads.network()
    lines, half = np.array([r['line'] for r in net]), np.array([r['w']/2 for r in net])
    style = np.array([r['kerb'] or '' for r in net], object)
    black = np.array([r['mat'] == 'asphalt' for r in net])
    tree = sh.STRtree(lines)
    ends = sh.union_all([Point(r['q'][e]).buffer(15) for r in net for e in (0, -1)])
    lots = [solid.buffer(.62), zebra.buffer(.5), Point(0, 0).buffer(33)]
    cache = place.ROOT/'world/.meta/ground.pkl'
    if cache.exists():                             # open the kerb where parking lots and paved yards join the road
        lots += [c[5] for c in pickle.loads(cache.read_bytes())['covers'] if c[0].startswith('yard') or c[0] in ('library bay', 'ab5 court', 'ab1 parking', 'gate 3 plot', 'ab5 parking', 'fc2 deck', 'track road', 'gravel', 'shoulder', 'park walk', 'gate mouth')]
    lots = sh.union_all(lots)
    worn = roads.beside16(1, roads.WORN[0], 606, .6).union(roads.beside16(-1, roads.WORN[0], 606, .6))      # low kerb, paint nearly gone
    sh.prepare(lots); sh.prepare(ends); sh.prepare(worn)
    rows = []
    for part in sh.get_parts(sh.orient_polygons(asphalt)):
        for ring in (part.exterior, *part.interiors):
            n = max(4, int(ring.length/STONE))
            q = sh.get_coordinates(sh.line_interpolate_point(ring, np.linspace(0, ring.length, n+1)))
            a, b = q[:-1], q[1:]
            m = (a+b)/2
            d = b-a
            L = np.maximum(np.hypot(*d.T), 1e-6)
            nor = np.c_[d[:, 1], -d[:, 0]]/L[:, None]
            pts = sh.points(m)
            i, j = tree.query(pts, predicate='dwithin', distance=14)
            over = sh.distance(lines[j], pts[i])-half[j]
            own, other = np.full(len(m), 99.), np.full(len(m), 99.)
            who = np.full(len(m), -1)
            k = black[j] & (style[j] != '')
            order = np.argsort(-over[k])           # nearest kerbed road wins
            own[i[k][order]], who[i[k][order]] = over[k][order], j[k][order]
            np.minimum.at(other, i[black[j] & (style[j] == '')], over[black[j] & (style[j] == '')])
            out = m+nor*.6
            ok = (who >= 0) & ((own < .5) | ((own < 7) & sh.contains_xy(ends, m[:, 0], m[:, 1]))) & (other > .45) & ~sh.contains_xy(lots, out[:, 0], out[:, 1]) & ~sh.contains_xy(lots, m[:, 0], m[:, 1]) & sh.contains_xy(inside, m[:, 0], m[:, 1])
            for k in np.nonzero(ok)[0]:
                rows.append((*a[k], *b[k], 0, 0, *nor[k], 'worn' if worn.contains(Point(m[k])) else style[who[k]], int(k)))
    # the footpath stops where the Block 14 garden begins: the kerb turns the corner and closes its end
    n = min(range(len(rows)), key=lambda i: hypot(rows[i][0]-194.45, rows[i][1]+169.7))
    x, y, k = rows[n][0], rows[n][1], rows[n][-1]
    q = [(x+.36, y+1.72), (x+.32, y+.95), (x+.2, y+.24), (x, y)]
    rows[n:n] = [(*a, *b, 0, 0, (b[1]-a[1])/hypot(b[0]-a[0], b[1]-a[1]), (a[0]-b[0])/hypot(b[0]-a[0], b[1]-a[1]), rows[n][8], k-3+i) for i, (a, b) in enumerate(zip(q, q[1:]))]
    A = np.array([r[:4] for r in rows])
    z0, z1 = place.grounds(A[:, :2]), place.grounds(A[:, 2:])
    return [(*r[:4], float(u), float(v), *r[6:]) for r, u, v in zip(rows, z0, z1)]


def draw_kerbs(p, lod, stones):
    if lod == 1:                                   # every second stone, stretched over two
        stones = [(s[0], s[1], t[2], t[3], s[4], t[5], *s[6:9], s[9]//2) for s, t in zip(stones, stones[1:]) if s[9] % 2 == 0 and t[9] == s[9]+1]
    w = .16
    first, last = {(round(t[0], 2), round(t[1], 2)) for t in stones}, {(round(t[2], 2), round(t[3], 2)) for t in stones}
    for x0, y0, x1, y1, z0, z1, nx, ny, style, k in stones:
        c, h = KERB[style][k % 2], .15
        if style == 'worn':
            c, h = {0: '7d9080', 3: 'bdbaae'}.get(k*7 % 23, c), .1
        v = .93+.12*((k*37) % 11)/10
        c = tuple(min(255, int(int(c[i:i+2], 16)*v)) for i in (0, 2, 4))
        a, b = (x0, y0, z0+h), (x1, y1, z1+h)
        a2, b2 = (x0+nx*w, y0+ny*w, z0+h), (x1+nx*w, y1+ny*w, z1+h)
        p.face([(x1, y1, z1-.12), (x0, y0, z0-.12), a, b], 'paint', c)
        p.face([a2, b2, b, a], 'paint', c)
        if lod == 0:
            p.face([(x0+nx*w, y0+ny*w, z0-.12), (x1+nx*w, y1+ny*w, z1-.12), b2, a2], 'paint', c)
            if (round(x0, 2), round(y0, 2)) not in last:            # closed ends
                p.face([(x0, y0, z0-.12), (x0+nx*w, y0+ny*w, z0-.12), a2, a], 'paint', c)
            if (round(x1, 2), round(y1, 2)) not in first:
                p.face([(x1+nx*w, y1+ny*w, z1-.12), (x1, y1, z1-.12), b, b2], 'paint', c)


def string(p, lod, a, b):
    """Steel pole at a and a hanging wire of bulbs to b; drawn in campus coordinates relative to a."""
    h = 3.9
    p.cyl(0, 0, -.2, h, .03, 'metal', STEEL, 6 if lod == 0 else 3, caps=False)
    if lod == 0:
        post_block(p, .05, 3)
    if b is None:
        return
    d = (b[0]-a[0], b[1]-a[1], b[2]-a[2])
    L = hypot(d[0], d[1])
    at = lambda t: (d[0]*t, d[1]*t, h-.08+d[2]*t-.5*4*t*(1-t))
    n = 6 if lod == 0 else 2
    p.tube([at(k/n) for k in range(n+1)], .008, 'fabric', '3b3427', 3)
    for k in range(1, int(L/.95)):
        x, y, z = at(k*.95/L)
        if lod:
            if k % 2:
                p.face([(x-.05, y, z-.14), (x+.05, y, z-.14), (x+.05, y, z-.04), (x-.05, y, z-.04)], 'glow', 'ffd48a')
            continue
        r, zz = .045, z-.12
        p.box(x-.012, x+.012, y-.012, y+.012, z-.07, z, 'fabric', '2a2622', skip='tb')
        c = [(x+r, y, zz), (x, y+r, zz), (x-r, y, zz), (x, y-r, zz)]
        for i in range(4):
            u, v = c[i], c[(i+1) % 4]
            p.face([u, v, (x, y, zz+.055)], 'glow', 'ffd48a'); p.face([v, u, (x, y, zz-.055)], 'glow', 'ffd48a')
    p.light(d[0]/2, d[1]/2, at(.5)[2]-.1, 'string', 'ffd08a', .5)


def pipe(p, lod, a, b):
    """Length of rusty pipe lying on the ground from a to b, relative to a."""
    if lod < 2:
        d = [v-u for u, v in zip(a, b)]
        p.tube([(0, 0, .07), (d[0]/2, d[1]/2, d[2]/2+.085), (d[0], d[1], d[2]+.07)], .055, 'metal', '6b4636', 7 if lod == 0 else 4)


def hump(p, lod, w):
    """Speed hump across the road; x runs along it."""
    n, bars = (6, max(4, int((w-.5)/.62))) if lod == 0 else (2, 1)
    f = lambda x: .012+.06*(1-(x/1.1)**2)
    y0 = -(w-.5)/2
    step = (w-.5)/bars
    g = lambda x, y: roads_z(p, x, y)
    for j in range(bars):
        a, b = y0+j*step, y0+(j+1)*step
        for k in range(n):
            u, v = -1.1+2.2*k/n, -1.1+2.2*(k+1)/n
            c = 'e6e0cd' if lod == 0 and (j+(k >= n//2)) % 2 == 0 and k not in (0, n-1) else None
            p.face([(u, a, f(u)+g(u, a)), (v, a, f(v)+g(v, a)), (v, b, f(v)+g(v, b)), (u, b, f(u)+g(u, b))], 'paint' if c else 'asphalt', c or 'e8e4dc')


def roads_z(p, x, y):
    """Finished ground at a local point, relative to the current frame."""
    e, n, z = p.world((x, y, 0))
    return place.ground(round(e, 3), round(n, 3))-z


def drain(p, lod, w):
    """Steel grating across the road at the north-east corner of the plaza; y runs across."""
    L = w/2+.2
    if lod:
        p.face([(-.22, -L, .02), (.22, -L, .02), (.22, L, .02), (-.22, L, .02)], 'metal', '3c4042')
        return
    p.box(-.3, .3, -L, L, -.1, .008, 'concrete', 'a8a294', skip='b'); p.box(-.23, .23, -L, L, -.1, .014, 'metal', '17191a', skip='b')
    for k in range(int(2*L/.11)):
        y = -L+.05+.11*k
        p.box(-.225, .225, y-.02, y+.02, .012, .028, 'metal', '6c7173', skip='b')


def fences(add):
    """Green mesh fence opposite the project workshops, with the orange mess board."""
    r = next(r for r in roads.network() if r['name'] == 'Workshop road')
    asphalt = roads.paving()['asphalt'].buffer(.6)
    q = [beside('Workshop road', 'right', s, width(r, 'right')+.7)[:2] for s in np.arange(16, r['line'].length-5, 2.4)]
    for a, b in zip(q, q[1:]):
        if not asphalt.intersects(LineString([a, b])):
            add(*a, 0, lambda p, lod, a=a, b=b: p.fence((0, 0), (b[0]-a[0], b[1]-a[1]), lambda x, y: roads_z(p, x, y), 1.9, '24603f', '4f7f63', 2.4), 0, True)
    x, y, t, _ = beside('Workshop road', 'left', 96, 3.4)
    add(x, y, t-90, lambda p, lod: board(p, lod))


def board(p, lod):
    for x in (-.8, .8):
        p.tube([(x, 0, -.2), (x, 0, 2.3)], .03, 'metal', '8a5a2a', 5)
    p.box(-.9, .9, -.025, .025, 1.1, 2.25, 'metal', 'd0701f'); p.sign('APOORVA MESS →', 0, -.04, 1.68, 1.7, .9, 'board', 'fff4e0', 'd0701f')
    if lod == 0:
        p.block([(-.9, -.05), (.9, -.05), (.9, .05), (-.9, .05)], 0, 2.25)


# --- pieces ------------------------------------------------------------------------------------
def cells():
    """Cells crossed by a road that carries furniture, from the saved levels, so importing stays quick."""
    if not place.LEVELS.exists() or not FENCE:
        return []
    fence, seen = Polygon(FENCE).buffer(20), {}
    for r, (_, q) in zip(roads.ROADS, json.loads(place.LEVELS.read_text())):
        if r['kerb'] or r['name'] in LAMPS:
            q = np.array(q)[:, :2]
            for x, y in q[sh.contains_xy(fence, q[:, 0], q[:, 1])]:
                k = int((x-C0)//CELL), int((y-R0)//CELL)
                seen[k] = seen.get(k, 0)+1
    return sorted(k for k, n in seen.items() if n >= 4)


def make_cell(c, r):
    x, y = C0+(c+.5)*CELL, R0+(r+.5)*CELL

    @piece(f'st-{c}-{r}', (x, y, round(place.ground(x, y), 2)), ranges=(100, 300), group='streets')
    def cell(p, lod):
        items, stones = layout()
        with p.at(-p.origin[0], -p.origin[1], -p.origin[2]):
            draw_kerbs(p, lod, stones.get((c, r), []))
            for x, y, z, deg, draw in items.get((c, r), []):
                with p.at(x, y, z, deg):
                    draw(p, lod)
        if not p.v:
            p.face([(0, 0, -3), (.1, 0, -3), (0, .1, -3)], 'concrete')


for _c, _r in cells():
    make_cell(_c, _r)


# --- cut laterite banks ------------------------------------------------------------------------
def fbm(x, y, seed):
    """Smooth noise in about -1..1 with three octaves."""
    from terrain import smoothnoise
    return sum((smoothnoise(x, y, 1/f, seed+k)*2-1)*w for k, (f, w) in enumerate(((1, .6), (2.3, .3), (5.1, .16))))


def cut_face(p, lod, line, u0, u1, seed):
    """Vertical earth face along a line, warped and smoothly shaded, from its foot up over the lip onto the ground behind."""
    fine = lod == 0
    step, rows = (.24, 13) if fine else (.8, 5) if lod == 1 else (2.6, 3)
    n = max(2, round((u1-u0)/step))
    u = np.linspace(u0, u1, n+1)
    at = lambda s: sh.get_coordinates(sh.line_interpolate_point(line, np.clip(s, 0, line.length)))
    mid, d = at(u), at(u+.5)-at(u-.5)
    d /= np.hypot(*d.T)[:, None]
    into = np.c_[-d[:, 1], d[:, 0]]
    foot, top = place.grounds(mid+into*.05), place.grounds(mid+into*1.12)
    tall = np.maximum(top-foot, 0)
    ends = np.clip(np.minimum(u-u0, u1-u)/.6, 0, 1)
    t = np.linspace(0, 1, rows)
    lip = 1-np.array([.0, .06]) if fine else np.array([1.])
    U, T = np.meshgrid(u, t, indexing='ij')
    Z = foot[:, None]-.12+(tall[:, None]+.1)*T
    depth = .15+.13*fbm(U*.55, Z*.5, seed)+.05*fbm(U*1.9, Z*2.4, seed+5)+.03*np.sin(Z*9.5+1.4*fbm(U*.35, Z*.2, seed+9))      # broad hollows, crumbs, layers
    depth = np.clip(depth, .0, .3)*np.minimum(1, tall[:, None]/.8)+.05*T
    back = [(.45, .015), (1.05, -.05)] if lod < 2 else [(1.05, -.05)]           # the lip rolls over onto the lawn or wood behind
    P = np.stack([mid[:, None, 0]+into[:, None, 0]*depth, mid[:, None, 1]+into[:, None, 1]*depth, Z], -1)
    over = [np.c_[mid+into*b, place.grounds(mid+into*max(b, .5))+z+(.05*fbm(u*.9, u*0, seed+3) if b < 1 else 0)] for b, z in back]
    P = np.concatenate([P, np.stack(over, 1)], 1)
    P[:, :, 2] = np.where(tall[:, None] < .12, np.minimum(P[:, :, 2], foot[:, None]-.06), P[:, :, 2])          # sinks away where there is no bank
    du, dv = np.gradient(P, axis=0), np.gradient(P, axis=1)
    N = np.cross(du, dv)
    N *= -np.sign((N[..., :2]*into[:, None]).sum(-1).sum()) if (N[..., :2]*into[:, None]).sum() > 0 else 1
    N /= np.maximum(np.linalg.norm(N, axis=2), 1e-9)[..., None]
    m = P.shape[1]
    F = np.minimum(np.arange(m)/(rows-1), 1)[None]
    layer = .5+.5*np.sin(P[..., 2]*6.3+1.6*fbm(U[:, :1]*.3, U[:, :1]*0, seed+2)+.8)
    blot = fbm(P[..., 0]*.8+P[..., 1]*.5, P[..., 2]*1.1, seed+7)
    shade = np.clip(.84+.26*layer+.42*blot-.22*(depth.mean()-np.pad(depth, ((0, 0), (0, m-rows)), mode='edge'))*-4, .55, 1.25)
    col = np.array([214, 216, 204])*shade[..., None]*np.array([1, .95, .9])**(1-shade[..., None])
    stain = np.clip(fbm(P[..., 0]*2.1+P[..., 1]*1.4, P[..., 2]*.35, seed+11)*1.5-.25, 0, .75)*np.clip(F*1.5-.45, 0, 1)      # dark streaks of washed-down soil and algae
    col = col*(1-stain[..., None])+np.array([92, 96, 84])*stain[..., None]
    col[:, rows-1] = col[:, rows-1]*.62
    col[:, rows:] = [118, 128, 92]
    foul = np.clip(1-(P[..., 2]-foot[:, None])/.3, 0, 1)[..., None]*.35
    col = np.clip(col*(1-foul)+np.array([150, 118, 92])*foul, 0, 255)
    hexa = lambda c: '%02x%02x%02x' % tuple(int(v) for v in c)
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(mid, axis=0).T))]
    for i in range(n):
        for j in range(m-1):
            q = [(i, j), (i+1, j), (i+1, j+1), (i, j+1)]
            quad(p, [tuple(P[k]) for k in q], 'laterite', [hexa(col[k]) for k in q], [tuple(N[k]) for k in q], [(s[k[0]], P[k][2] if k[1] < rows else P[k][2]+.5*(k[1]-rows+1)) for k in q])
    if lod == 0:
        rnd = random.Random(seed)
        look = lambda a, h: (lambda i, j: (P[i, j], N[i, j]))(min(n, max(0, round((a-u0)/(u1-u0)*n))), min(rows-1, max(0, round(h*(rows-1)))))
        for k in range(int((u1-u0)*5)):            # pick marks: short slanting grooves
            a, h = rnd.uniform(u0+.3, u1-.3), rnd.uniform(.12, .86)
            (q, nn), i = look(a, h), min(n, max(0, round((a-u0)/(u1-u0)*n)))
            if tall[i] < .5 or nn[2] > .5:
                continue
            L, w, s1 = rnd.uniform(.07, .17), rnd.uniform(.006, .012), rnd.choice((1, 1, 1, -.6))
            e = np.array([d[i, 0]*.35*s1, d[i, 1]*.35*s1, 1.]); e -= nn*(e@nn); e /= np.linalg.norm(e)
            r, c = np.cross(nn, e)*w, q+nn*.012
            p.face([tuple(c-e*L-r*.4), tuple(c-e*L+r*.4), tuple(c+e*L+r), tuple(c+e*L-r)][::-1 if np.cross(r, e)@nn < 0 else 1], 'laterite', rnd.choice(('8f8375', '9c8f80', '82766a')))
        for k in range(int((u1-u0)*1.5)):          # roots hanging from the lip
            i = rnd.randrange(1, n)
            if tall[i] < .7:
                continue
            q, nn = P[i, rows-1]+N[i, rows-1]*.02, N[i, rows-2]
            L, w = rnd.uniform(.2, min(.9, tall[i]*.5)), rnd.uniform(-.25, .25)
            pts = [tuple(q+nn*(.02+.07*sin(3*f))+np.r_[d[i]*w*f*L, -L*f]) for f in (0, .35, .7, 1)]
            p.tube(pts, rnd.uniform(.004, .009), 'wood', rnd.choice(('a58a68', '8d7152', 'b89a76')), 3)


def quad(p, pts, mat, tints, normals, uv):
    """Quad with its own colour, normal and texture position at every corner."""
    g = GROUP.get(mat, 'solid')
    n = len(p.c.get(g, ()))
    p.face(pts, mat, tints[0], normals=normals, uv=uv)
    c = p.c.get(g, ())
    if len(c) > n:                                 # a face without area is left out
        for k, t in enumerate(tints):
            c[n+5*k+1:n+5*k+4] = array('B', rgb(t))


for _name, _line, _seed in (('bank-fc2', place.BANK_FACE, 3), ('bank-garden', place.DITCH_FACE, 8)):
    @piece(_name, (round(_line.centroid.x), round(_line.centroid.y), round(place.ground(_line.centroid.x, _line.centroid.y))), ranges=(70, 220, 900), group='streets')
    def bank(p, lod, line=_line, seed=_seed):
        """Laterite bank beside Food Court 2's road; low one below the Block 14 garden."""
        with p.at(-p.origin[0], -p.origin[1], -p.origin[2]):
            cut_face(p, lod, line, .02, line.length-.3, seed)


@piece('temple-walk', (285, -30), ranges=(110, 320, 1000), group='streets')
def temple_walk(p, lod):
    """Arched sheet roof on steel posts over the lower part of Temple Run, with pipe rails and litter bins."""
    line = next(r for r in roads.network() if r['name'] == 'Temple Run')['line']
    s0, s1 = line.project(Point(268, 3.5)), line.project(Point(302, -57))
    n = round((s1-s0)/3.4)
    W, H, RISE = 1.62, 2.62, .5
    arc = (10, 4, 2)[lod]

    def frame(s):
        a, b = line.interpolate(s-.4), line.interpolate(s+.4)
        t = atan2(b.y-a.y, b.x-a.x)
        x, y = (a.x+b.x)/2, (a.y+b.y)/2
        return x, y, place.ground(x, y), -sin(t), cos(t)
    F = [frame(s0+(s1-s0)*k/n) for k in range(n+1)]
    at = lambda f, o, z: (f[0]+f[3]*o, f[1]+f[4]*o, f[2]+z)
    top = lambda o: H+RISE*(1-(o/(W+.35))**2)
    with p.at(-p.origin[0], -p.origin[1], -p.origin[2]):
        for k, f in enumerate(F):
            for o in (-W, W):
                q = at(f, o, 0)
                g = place.ground(q[0], q[1])
                if lod == 0:
                    p.cyl(q[0], q[1], g-.3, f[2]+H+.02, .05, 'metal', 'b9beb8', 8, caps=False); p.cyl(q[0], q[1], g-.2, g+.05, .11, 'concrete', 'aaa598', 8)
                    p.block([(q[0]-.07, q[1]-.07), (q[0]+.07, q[1]-.07), (q[0]+.07, q[1]+.07), (q[0]-.07, q[1]+.07)], g-.2, f[2]+H)
                elif lod == 1:
                    p.box(q[0]-.05, q[0]+.05, q[1]-.05, q[1]+.05, g-.2, f[2]+H, 'metal', 'b9beb8', skip='tb')
            if lod == 0:                           # bent rib and tie
                p.tube([at(f, -W+2*W*j/8, top(-W+2*W*j/8)-.05) for j in range(9)], .03, 'metal', 'b0b6b0', 5)
                p.tube([at(f, -W, H-.02), at(f, W, H-.02)], .02, 'metal', 'b0b6b0', 5)
                if k % 2:
                    p.light(f[0], f[1], f[2]+H-.12, 'tube', 'eef4ff', .8)
                    p.box(*[v for c in ((f[0]-.55*abs(f[4])-.03, f[0]+.55*abs(f[4])+.03), (f[1]-.55*abs(f[3])-.03, f[1]+.55*abs(f[3])+.03)) for v in c], f[2]+H-.11, f[2]+H-.06, 'glow', 'eef4ff')
        for f, g in zip(F, F[1:]):
            for j in range(arc):
                a, b = (-(W+.35)+2*(W+.35)*i/arc for i in (j, j+1))
                q = [at(f, a, top(a)), at(g, a, top(a)), at(g, b, top(b)), at(f, b, top(b))]
                p.face(q[::-1], 'sheet_metal', 'c3c8c4')
                if lod < 2:
                    p.face([(x, y, z-.012) for x, y, z in q], 'sheet_metal', 'a7ada8')
            if lod == 0:
                for o in (-W-.3, W+.3, 0):
                    p.tube([at(f, o, top(o)-.03), at(g, o, top(o)-.03)], .018, 'metal', 'b0b6b0', 4)
            for o in (-W+.02, W-.02):
                for h in (.5, .98):
                    if lod < 2:
                        p.tube([at(f, o, h), at(g, o, h)], .024, 'metal', 'a9b0aa', 6)
                p.block_line(at(f, o, 0), at(g, o, 0), .08, min(f[2], g[2])-.2, max(f[2], g[2])+1.)
        if lod < 2:
            for k in (1, n-1):
                f = F[k]
                q = at(f, W+1.1, 0)
                with p.at(q[0], q[1], place.ground(q[0], q[1]), degrees(atan2(f[4], f[3]))+90):
                    bins(p, lod)
