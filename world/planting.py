"""Trees, palms, hedges and shrubs -> public/world/plants.json, and tree trunks -> shared/trunks-data.mjs.

Positions are deterministic. Run after terrain (needs groundmap.bin). Rerun after buildings change: porches and steps
that modellers add outside a footprint are read from world/.meta so nothing grows through them.
"""
from math import atan2, cos, degrees, hypot, pi, radians, sin, sqrt
from pathlib import Path
import base64, gzip, json, sys
import numpy as np
import shapely as sh
import shapely.ops
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, box
sys.path.insert(0, str(Path(__file__).resolve().parent))
import place, roads, terrain

# Reference size in metres of each species at scale 1: height, crown width, trunk radius, and a flat colour for the map viewer.
INFO = {
    'rain_tree': (14, 17, .42, '4c6b2c'), 'broadleaf_a': (12, 9, .24, '4a6f2f'), 'broadleaf_b': (10, 8, .2, '567a35'), 'jackfruit': (11, 7.5, .24, '3f5f2a'),
    'gulmohar': (9, 12, .28, '6b8a3a'), 'banyan': (15, 18, .9, '44622a'), 'ashoka': (14, 2.6, .15, '3c5c2a'), 'coconut': (12, 7, .16, '6f8f45'),
    'areca': (5.5, 3.4, .22, '6d9440'), 'casuarina': (15, 5, .19, '5a6f45'), 'bamboo': (10, 6, .55, '7f9a48'),
    'shrub': (1.3, 1.7, 0, '55792f'), 'ixora': (1., 1.2, 0, '8a5a35'), 'hibiscus': (1.7, 1.6, 0, '5c7d35'), 'bougainvillea': (2., 2.4, 0, 'a0487a'), 'fern': (.7, 1.1, 0, '5f8f3a'), 'hedge': (.85, .8, 0, '4f7a2c')}
HEDGE_LEN = 1.5
TREES = [k for k, v in INFO.items() if v[2]]
WILD = dict(broadleaf_a=26, broadleaf_b=24, jackfruit=14, rain_tree=6, coconut=8, casuarina=7, bamboo=6, areca=5, gulmohar=2, banyan=.7)
GARDEN = dict(broadleaf_b=20, jackfruit=20, coconut=26, gulmohar=8, areca=12, broadleaf_a=12, rain_tree=3)
LAWN = dict(broadleaf_a=20, broadleaf_b=18, rain_tree=10, gulmohar=11, coconut=9, areca=9, ashoka=8, jackfruit=8)


class Field:
    """Random points that keep their distance from each other and from forbidden ground."""

    def __init__(self, seed):
        self.rng = np.random.default_rng(seed)
        self.cells, self.rows = {}, {k: [] for k in INFO}
        self.map = json.loads((place.ROOT/'public/world/ground.json').read_text())['map']
        raw = gzip.decompress((place.ROOT/'public/world/groundmap.bin').read_bytes())
        n = self.map['w']*self.map['h']
        self.kind = np.frombuffer(raw, 'u1', n).reshape(self.map['h'], self.map['w'])
        self.high = np.frombuffer(raw, '<i2', n, n).reshape(self.map['h'], self.map['w'])/100.

    def z(self, x, y):
        u, v = x-self.map['e0']-.5, y-self.map['n0']-.5
        c, r = min(max(int(u), 0), self.map['w']-2), min(max(int(v), 0), self.map['h']-2)
        u, v = u-c, v-r
        h = self.high
        return (h[r, c]*(1-u)+h[r, c+1]*u)*(1-v)+(h[r+1, c]*(1-u)+h[r+1, c+1]*u)*v

    def free(self, x, y, gap, layer):
        c, r = int(x//10), int(y//10)
        k = int(gap//10)+1
        for i in range(c-k, c+k+1):
            for j in range(r-k, r+k+1):
                for a, b, g in self.cells.get((i, j, layer), ()):
                    if (a-x)**2+(b-y)**2 < min(max(gap, g), (gap+g)*.62)**2:
                        return False
        return True

    def put(self, kind, x, y, gap=0., layer='tree', scale=None, yaw=None, white=False, up=0.):
        s = scale if scale is not None else float(np.clip(self.rng.normal(1, .16), .66, 1.42))
        yaw = float(self.rng.uniform(0, 360)) if yaw is None else yaw
        tint = int(self.rng.integers(200, 256) if white else self.rng.integers(0, 200))
        self.rows[kind].append((round(x, 2), round(y, 2), round(self.z(x, y)-.04+up, 2), round(yaw % 360), round(s, 2), tint))
        self.cells.setdefault((int(x//10), int(y//10), layer), []).append((x, y, gap))

    def pick(self, mix):
        k = list(mix); w = np.array([mix[a] for a in k], float)
        return k[int(self.rng.choice(len(k), p=w/w.sum()))]

    def scatter(self, region, gap, mix, ban, layer='tree', tries=9, scale=None, limit=10**6):
        """Fill a region at a spacing. gap may be a function of an (n, 2) array."""
        n0 = 0
        for part in sh.get_parts(region):
            if part.geom_type != 'Polygon' or part.area < 4:
                continue
            x0, y0, x1, y1 = part.bounds
            g0 = gap(np.array([[part.centroid.x, part.centroid.y]]))[0] if callable(gap) else gap
            n = int((x1-x0)*(y1-y0)/g0**2*tries)+4
            p = self.rng.uniform((x0, y0), (x1, y1), (n, 2))
            p = p[sh.contains_xy(part, p[:, 0], p[:, 1])]
            p = p[~sh.contains_xy(ban, p[:, 0], p[:, 1])]
            g = gap(p) if callable(gap) else np.full(len(p), gap)
            for (x, y), d in zip(p, g):
                if self.free(x, y, d, layer):
                    self.put(self.pick(mix), x, y, d, layer, scale=None if scale is None else float(self.rng.uniform(*scale)))
                    n0 += 1
                    if n0 >= limit:
                        return n0
        return n0


# Ground in front of the name wall of each gate: road centre and direction as in gates.py, then the wall's x range beside the road.
GATE_WALLS = [((-189.9, 618.3), 5.2, 6.5, 16), ((-272., -512.6), -23.3, 5, 14), ((-204.5, -63.1), 4.7, 4, 8), ((-269.6, -283.6), -31.8, 8.5, 16.5), ((90.6, 787.), -82.1, 4, 8)]


def gate_views():
    out = []
    for (e, n), deg, x0, x1 in GATE_WALLS:
        c, s = cos(radians(deg-90)), sin(radians(deg-90))
        out.append(Polygon([(e+x*c-y*s, n+x*s+y*c) for x, y in ((x0, .5), (x0-3, -14), (x1, -14), (x1, .5))]))
    return out


def forbidden():
    """(for trees, for shrubs, for hedges): paving, footprints with a margin, forecourts, courts and modelled steps."""
    P = roads.paving()
    paved = sh.union_all([P['asphalt']]+[g for k, g in P.items() if k != 'asphalt'])
    solid = sh.union_all([b['poly'] for k, b in place.B.items() if b['floors'] > 0]+[y[0] for y in place.YARDS.values() if y[2] == 'floor'])
    courts = sh.union_all([b['poly'] for k, b in place.B.items() if b['floors'] == 0 and k != 'Temple garden'])
    hard = [g for name, _, _, _, kind, g, _ in terrain.state()['covers'] if name.startswith('yard') or name in ('ab1 parking', 'chemical court', 'ab plaza', 'library bay', 'ab1 front', 'ab1 walk', 'ab5 court', 'fc1 forecourt', 'fc1 south', 'gate 2 strip',
            'techshop court', 'techshop rear', 'fc2 deck', 'gate 3 plot', 'ab5 parking', 'park walk', 'bay paving')]
    steps, doors = [], []
    for f in (place.ROOT/'world/.meta').glob('*.json'):
        m = json.loads(f.read_text(encoding='utf8'))
        steps += [Polygon([q[:2] for q in w]).buffer(0) for w in m.get('walks', ()) if len(w) > 2]
        steps += [Polygon(b['p']).buffer(0) for b in m.get('blocks', ()) if len(b['p']) > 2]
        doors += [Point(q['p'][:2]) for q in m.get('spots', ()) if q['kind'] == 'door']
    steps = sh.union_all(steps) if steps else Polygon()
    doors = sh.union_all(doors) if doors else Point(0, 0)
    ring = Point(0, 0).buffer(place.RING_OUT)
    garden = sh.union_all([place.GARDEN.buffer(1), place.POOL.buffer(9), LineString([place.garden_at(-8), place.garden_at(92)]).buffer(11.5, cap_style='flat'),      # laid out by hand below
                           LineString([(-235, -273), place.garden_at(0)]).buffer(8, cap_style='flat')])      # nothing in front of the temple
    core = sh.union_all([courts, ring, garden, place.PIT.buffer(1), place.MEADOW.buffer(.6), place.DITCH.buffer(1.2), place.BANK_FACE.buffer(1.2), place.BANK_WALL.buffer(1.7), place.PARK_LOW, *gate_views(), Polygon([place.park(*w) for w in ((-111, 6.5), (-111, 29), (-93, 29), (-93, 6.5))])]+[y[0].buffer(.6) for y in place.YARDS.values()]+hard)
    out = [sh.union_all([paved.buffer(a), solid.buffer(b), core.buffer(c), steps.buffer(d), doors.buffer(e)]) for a, b, c, d, e in ((1., 3.2, 1.3, 2.2, 6), (.55, 2.6, .5, 1.5, 2.6), (.18, 2.6, .25, 1.2, 2.6))]      # doors stay open to the view
    for g in out:
        sh.prepare(g)
    return out, solid, paved


def along(line, start, step, offset):
    """Stations beside a line: (x, y, heading). Positive offset is left."""
    s = start
    while s < line.length:
        p, q = line.interpolate(max(s-.5, 0)), line.interpolate(min(s+.5, line.length))
        L = hypot(q.x-p.x, q.y-p.y) or 1
        dx, dy = (q.x-p.x)/L, (q.y-p.y)/L
        yield (p.x+q.x)/2-dy*offset, (p.y+q.y)/2+dx*offset, degrees(atan2(dy, dx))
        s += step


def build():
    f = Field(2026)
    (no_tree, no_shrub, no_hedge), solid, paved = forbidden()
    rng, fence = f.rng, terrain.FENCE
    canopy = solid.buffer(5.6); sh.prepare(canopy)            # big crowns stay further from walls
    ridge = next(r for r in roads.network() if r['name'] == 'Hostel ridge road')['line']
    no_tree = sh.union_all([no_tree, place.B['Tech Shop']['poly'].buffer(7), sh.ops.substring(ridge, 158, 256).buffer(-17, single_sided=True), sh.ops.substring(ridge, 158, 256).buffer(4),
                           Polygon([place.park(*w) for w in ((-109, 5), (-109, 32), (-90, 32), (-90, 5))])]); sh.prepare(no_tree)      # the park's name wall stays in view
    hit = lambda g, x, y: bool(sh.contains_xy(g, x, y))
    net = {r['name']: r for r in roads.network()}

    # 1. surveyed planting from the research brief
    fixed = json.loads((Path(__file__).parent/'planting-survey.json').read_text())
    # temple garden: mast trees in two rows on each side of the channel; palms and broad trees in the temple's compound
    for o in (14.7, 20, -15.3, -20.3):
        for s in np.arange(5, 86, 3.5):
            f.put('ashoka', *place.garden_at(s+rng.normal(0, .12), o+rng.normal(0, .1)), 2.5, scale=float(rng.uniform(.8, 1.)), white=True)
    for o in (8.8, -9.1):                          # clipped hedge and a loose bed on each side of the paths
        for s in np.arange(3.75, 79, HEDGE_LEN):
            f.put('hedge', *place.garden_at(s, o), .6, 'low', scale=1., yaw=degrees(atan2(.8991, .43774)))
        for s in np.arange(3.6, 79, 1.5):
            f.put(f.pick(dict(ixora=5, shrub=3, hibiscus=2)), *place.garden_at(s+rng.uniform(-.4, .4), rng.uniform(6., 7.7)*(1 if o > 0 else -1)), .7, 'low', scale=float(rng.uniform(.6, .9)))
    for sp, q in (('coconut', ((-250, -262), (-252, -270.1), (-250, -279), (-222, -287.1), (-214, -280))), ('broadleaf_a', ((-259, -283), (-211, -256), (-203.5, -259), (-201, -277)))):
        for x, y in q:
            f.put(sp, x, y, 6)
    for x, y in place.TREE_PITS:
        f.put('broadleaf_a', x, y, 6, scale=float(rng.uniform(.78, .95)))
    for k, (x, y) in enumerate(((-53., 455.6), (-52.3, 453.7), (-53.4, 452.4), (-52.6, 450.6), (-53.5, 449.2))):         # palm clump left of the AB4 steps
        f.put('areca', x, y, 1.2, scale=.62+.09*(k*2 % 5))
        f.put(('ixora', 'hibiscus')[k % 2], x+1.05, y-.6, .8, 'low', scale=.8)
    court = Polygon(place.B['AB1']['poly'].interiors[0]).buffer(-3.6)
    for k, (x, y, _) in enumerate(along(court.exterior, 2, 5.6, 0)):            # mast trees and a few palms against the wings of AB1's court
        if not hit(no_tree, x, y):
            f.put('areca' if k % 5 == 3 else 'ashoka', x, y, 3.5, scale=float(rng.uniform(.75, 1.05)))
    for e in fixed:
        pts, sp = e['p'], e['s']
        if place.GARDEN.buffer(8).contains(Point(pts[0])) or sp == 'coconut':          # placed above
            continue
        if e['k'] == 'line':
            for x, y, _ in along(LineString(pts), 1., e['gap'], 0):
                x, y = x+rng.normal(0, .12), y+rng.normal(0, .12)
                kind = sp if sp in INFO else f.pick(LAWN)
                if not hit(no_tree, x, y) and f.free(x, y, e['gap']*.8, 'tree'):
                    f.put(kind, x, y, e['gap']*.8, white=e.get('white', False))
        elif e['k'] == 'hedge':
            for x, y, a in along(LineString(pts), HEDGE_LEN/2, HEDGE_LEN, 0):
                if not hit(no_hedge, x, y):
                    f.put('hedge', x, y, .6, 'low', scale=1., yaw=a)
        elif e['k'] == 'points':
            for x, y in pts:
                if not hit(no_shrub, x, y):
                    f.put(sp, x, y, 5, scale=e.get('scale', 1.))
    for x, y, up in ((-68.17, 636.49, .34), (-66.43, 635.11, 0), (-68.68, 640.92, 0)):        # mast trees at AB1's tower, one in its planter
        f.put('ashoka', x, y, 1, scale=1.07, white=True, up=up)
    # beside Block 16's road (owner's pictures): slim trees on top of the laterite bank, two medium trees before Block 17
    face, wall = place.BANK_FACE, place.BANK_WALL
    top = sh.ops.substring(face, 0, 31).buffer(15, single_sided=True).difference(face.buffer(2.4)).difference(wall.buffer(3.2))
    f.scatter(top, 3.3, dict(broadleaf_b=5, broadleaf_a=2, casuarina=.6), no_tree, tries=14, scale=(.7, .98))
    lip = sh.ops.substring(face, 1, 32).buffer(3.2, single_sided=True).difference(face.buffer(1.25)).difference(wall.buffer(1.8))
    f.scatter(lip, 1.5, dict(fern=5, shrub=4, hibiscus=1), no_shrub, 'low', tries=8)
    for x, y, s in ((375.4, -178.3, .82), (382.2, -179.9, .72)):
        f.put('broadleaf_a', x, y, 6.5, scale=s)
    # ends of Blocks 14 and 15 (owner's picture): open lawn behind the kerb, a few palms and clipped shrubs
    for x, y, s in ((268.6, -183.2, .56), (274.2, -186.4, .5), (206.5, -183.5, .54)):
        f.put('coconut', x, y, 5, scale=s, white=True)
    for x, y, s in ((264.6, -181.4, 1.3), (266.6, -179.6, 1.), (271.4, -183.6, 1.2), (209.4, -182.2, 1.1)):
        f.put('shrub', x, y, 1.6, 'low', scale=s)
    # roads round the plaza (owner's picture): single palms with white feet on the lawn side, clipped round shrubs between them
    for name, side, a, b in (('Academic avenue', 1, 13, 124), ('West road', 1, 9, 64), ('FC1 road', -1, 12, 48), ('Block 22 road', 1, 192, 268), ('Hostel road', 1, 12, 74)):
        r = net[name]
        key = 'left' if side > 0 else 'right'
        off = r['w']/2+(r[key][0] if r[key] else 0)+2.15
        for k, (x, y, _) in enumerate(along(sh.ops.substring(r['line'], a, min(b, r['line'].length-3)), 1.5, 3.2, side*off)):
            if k % 4 == 0 and not hit(no_tree, x, y) and f.free(x, y, 5, 'tree'):
                f.put('coconut', x, y, 5.5, scale=float(rng.uniform(.5, .62)), white=True)
            elif k % 4 and not hit(no_shrub, x, y) and f.free(x, y, 1.6, 'low'):
                f.put('shrub', x, y, 1.7, 'low', scale=.78)
    # 2. avenue trees with whitewashed trunks
    for name, gap, mix in (('Academic avenue', 11.5, dict(rain_tree=6, broadleaf_a=3, gulmohar=1)), ('West avenue', 11, dict(rain_tree=6, broadleaf_a=4)), ('Gate 1 road', 11, dict(rain_tree=6, broadleaf_a=3, gulmohar=1)),
                           ('Library road', 12, dict(rain_tree=4, broadleaf_a=3, gulmohar=2)), ('Hostel road', 11, dict(rain_tree=7, broadleaf_a=3)), ('West road', 12, dict(rain_tree=6, broadleaf_a=4)),
                           ('Block 22 road', 12, dict(rain_tree=5, broadleaf_a=4)), ('Hostel ridge road', 12, dict(broadleaf_a=4, gulmohar=2, rain_tree=3)), ('Temple road', 12, dict(rain_tree=5, broadleaf_a=4, gulmohar=1)),
                           ('Workshop road', 13, dict(rain_tree=5, broadleaf_a=3)), ('Tech Shop road', 13, dict(rain_tree=1, gulmohar=1, broadleaf_a=2)), ('M. Visvesvaraya Road', 12, dict(rain_tree=6, broadleaf_a=4)), ('Gate 3 road', 12, dict(rain_tree=3, gulmohar=2, broadleaf_a=3)),
                           ('Sports Park road', 11, dict(broadleaf_a=4, broadleaf_b=3, gulmohar=1)), ('KEF road', 13, dict(broadleaf_a=4, broadleaf_b=3)), ('Block 20 road', 14, dict(broadleaf_b=4, gulmohar=2)), ('Quarters road', 14, dict(rain_tree=3, jackfruit=3, broadleaf_a=3)),
                           ('Gate 5 road', 12, dict(rain_tree=3, broadleaf_a=3)), ('Town road north', 13, dict(rain_tree=5, broadleaf_a=3)), ('Workshop street west', 13, dict(rain_tree=1)), ('Workshop street east', 13, dict(rain_tree=1)), ('Forest lane', 9, dict(broadleaf_a=4, broadleaf_b=3, coconut=1))):
        r = net[name]
        for side, key in ((1, 'left'), (-1, 'right')):
            off = r['w']/2+(r[key][0] if r[key] else 0)+1.7
            for x, y, _ in along(r['line'], rng.uniform(2, gap), gap, side*off):
                x, y = x+rng.normal(0, .5), y+rng.normal(0, .5)
                kind = f.pick(mix)
                if hit(no_tree, x, y) or not f.free(x, y, gap*.62, 'tree'):
                    continue
                if hit(canopy, x, y):
                    kind = 'ashoka' if rng.random() < .4 else 'broadleaf_b'
                f.put(kind, x, y, gap*.62, scale=float(rng.uniform(.8, 1.15)), white=True)
    # 3. columns of mast trees and palms beside the academic buildings, food court and hostels
    for name, sp, gap in (('AB1', 'ashoka', 4.6), ('AB2', 'ashoka', 6.5), ('Central Library', 'areca', 5), ('AB3', 'areca', 4.4), ('AB4 Innovation Centre', 'areca', 4.8), ('NLH', 'ashoka', 5.5), ('Food Court 1', 'areca', 6), ('Chemical Block', 'ashoka', 5.5),
                          ('AB5', 'ashoka', 6.5), ('Block 22', 'areca', 9), ('14th Block', 'ashoka', 8), ('15th Block', 'ashoka', 8), ('16th Block', 'areca', 9), ('17th Block', 'areca', 9), ('Block 13', 'ashoka', 7), ('10th Block', 'coconut', 13),
                          ('9th Block', 'coconut', 12), ('5th Block', 'areca', 9), ('6th Block', 'areca', 9), ('Block 20', 'coconut', 12), ('Block 18', 'coconut', 13), ('Faculty quarters', 'coconut', 10)):
        for ring in sh.get_parts(place.B[name]['poly'].buffer(3.7).boundary):
            for x, y, _ in along(ring, 1.5, gap, 0):
                if rng.random() < .68 and not hit(no_tree, x, y) and f.free(x, y, gap*.7, 'tree'):
                    f.put(sp, x, y, gap*.7)
    # 4. woodland, thickest along the edge of the playable area and thinning far outside it
    edge = fence.boundary
    sh.prepare(edge)
    rim = edge.buffer(5).difference(no_tree)
    f.scatter(rim, 4.2, dict(WILD, bamboo=16), no_tree, tries=7)
    f.scatter(sh.union_all(terrain.WOODS).intersection(fence), 6.5, WILD, no_tree)
    outside = box(terrain.E0+4, terrain.N0+4, terrain.E1-4, terrain.N1-4).difference(fence.buffer(3))
    spread = lambda p: np.interp(sh.distance(edge, sh.points(p)), [0, 20, 60, 140, 300], [6.8, 10.5, 18, 25, 32])
    for part in sh.get_parts(sh.make_valid(outside)):
        x0, y0, x1, y1 = part.bounds
        for x in np.arange(x0, x1, 90):                      # small cells so the spacing follows the distance to the fence
            for y in np.arange(y0, y1, 90):
                f.scatter(part.intersection(box(x, y, x+90, y+90)), spread, WILD, no_tree, tries=6, scale=(.9, 1.35))
    # 5. garden trees round the staff houses, then lawns
    houses = Polygon([(-240, -70), (-40, -60), (-14, -150), (0, -285), (-60, -285), (-140, -262), (-155, -340), (-70, -345), (-120, -500), (-200, -560), (-285, -500), (-285, -260)])
    f.scatter(sh.make_valid(houses).intersection(fence), 9.5, GARDEN, no_tree)
    f.scatter(fence.difference(sh.union_all(terrain.WOODS)), 14.5, LAWN, no_tree, tries=5)
    # 6. hedges: the FC1 bend, avenue lengths, AB1 front, library, hostels
    for name, side, a, b in (('Academic avenue', 1, 12, 95), ('Academic avenue', -1, 60, 120), ('Academic avenue', 1, 150, 262), ('Gate 1 road', 1, 40, 190), ('Gate 1 road', -1, 120, 200), ('Library road', -1, 20, 96), ('Library road', 1, 200, 285), ('FC1 road', -1, 12, 70),
                             ('Hostel ridge road', 1, 20, 130), ('Hostel ridge road', 1, 330, 420), ('West road', 1, 12, 60), ('West road', -1, 70, 180), ('Temple road', -1, 130, 230), ('Tech Shop road', 1, 70, 150),
                             ('Block 22 road', -1, 20, 230), ('Hostel road', 1, 150, 205), ('West avenue', -1, 20, 240), ('Gate 3 road', 1, 20, 150), ('Sports Park road', 1, 15, 230)):
        r = net[name]
        key = 'left' if side > 0 else 'right'
        off = r['w']/2+(r[key][0] if r[key] else 0)+.75
        for x, y, h in along(sh.ops.substring(r['line'], a, min(b, r['line'].length)), .7, HEDGE_LEN, side*off):
            if not hit(no_hedge, x, y) and f.free(x, y, .55, 'trunk') and f.free(x, y, 1.3, 'low'):
                f.put('hedge', x, y, .6, 'low', scale=1., yaw=h)
    for a0, a1, r0 in ((-.24, .62, 41.2), (.75, 1.25, 41.2), (1.95, 2.8, 41.2), (3.35, 3.85, 41.2)):       # clipped hedge round the plaza ring
        for t in np.arange(a0, a1, HEDGE_LEN/r0):
            x, y = r0*cos(t), r0*sin(t)
            if not hit(sh.union_all([paved.buffer(.2), solid.buffer(2.6)]), x, y):
                f.put('hedge', x, y, .6, 'low', scale=1., yaw=degrees(t)+90)
    # 7. shrubs: flower beds by the buildings and roads, undergrowth in the woods
    beds = solid.buffer(4.6).difference(solid.buffer(2.7)).intersection(fence)
    f.scatter(beds, 2.5, dict(ixora=30, hibiscus=22, shrub=26, bougainvillea=8, fern=8, areca=0), no_shrub, 'low', tries=2.2, limit=60)
    verge = paved.buffer(2.3).difference(paved.buffer(.7)).intersection(fence).difference(sh.union_all(terrain.WOODS))
    f.scatter(verge, 4.4, dict(ixora=26, hibiscus=16, shrub=34, bougainvillea=9, fern=6), no_shrub, 'low', tries=.6)
    temple = paved.buffer(4.5).intersection(sh.union_all([net['Temple Run']['line'].buffer(8), net['Forest lane']['line'].buffer(9)])).difference(paved.buffer(.6))
    f.scatter(temple, 1.7, dict(fern=46, shrub=34, ixora=5, hibiscus=5), no_shrub, 'low', tries=4)
    f.scatter(sh.union_all(terrain.WOODS).intersection(fence), 7.2, dict(fern=40, shrub=50, hibiscus=6), no_shrub, 'low', tries=3)
    f.scatter(rim, 2.3, dict(shrub=60, hibiscus=14, bougainvillea=10, fern=10), no_shrub, 'low', tries=4)
    f.scatter(fence.difference(sh.union_all(terrain.WOODS)), 15, dict(shrub=50, ixora=22, hibiscus=16, bougainvillea=8), no_shrub, 'low', tries=2)
    for x, y in ((43, 12), (43, 3), (42.6, 21), (40.8, 28.5), (36.5, 33.5)):                              # clipped round bushes on the FC1 strip
        f.put('shrub', x, y, 2, 'low', scale=1.25)

    rows = {k: v for k, v in f.rows.items()}
    trees = sum(len(rows[k]) for k in TREES)
    low = sum(len(v) for k, v in rows.items() if k not in TREES)
    doc = dict(note='species: flat arrays [east, north, z, yaw degrees anticlockwise, scale, tint] * n in the modelling frame. z is the ground. tint 0-255 seeds colour variation; trees with tint >= 200 have the trunk whitewashed to 1.3 m. '
                    'info: size in metres at scale 1 (h height, w crown width, trunk radius). hedge is a clipped box, len long along its yaw direction, w wide.',
               fields=['e', 'n', 'z', 'yaw', 'scale', 'tint'],
               info={k: dict(h=v[0], w=v[1], trunk=v[2], color=v[3], **({'len': HEDGE_LEN} if k == 'hedge' else {})) for k, v in INFO.items()},
               species={k: [n for row in v for n in row] for k, v in rows.items()})
    text = json.dumps(doc, separators=(',', ':'))
    terrain.write(place.ROOT/'public/world/plants.json', text)
    keep = fence.buffer(1.5); sh.prepare(keep)
    trunks = [(x, y, z, INFO[k][2]*s) for k in TREES for x, y, z, _, s, _ in rows[k] if hit(keep, x, y)]
    terrain.write(place.ROOT/'shared/trunks-data.mjs', '// Generated by world/planting.py. Tree trunks inside the playable area, modelling frame, metres.\n'
                  "// base64 little-endian Float32 e,n,z,radius per trunk.\nexport const trunks='"+base64.b64encode(np.array(trunks, '<f4').tobytes()).decode()+"';\n")
    print(f'  plants: {trees} trees, {low} shrubs and hedge lengths, {len(text)/1e3:.0f} kB; {len(trunks)} trunks')
    print('  '+', '.join(f'{k} {len(v)}' for k, v in rows.items()))
    # self-check: nothing on paving, floors or against walls
    bad = 0
    walls3 = solid.buffer(2.55); sh.prepare(walls3)
    for k, v in rows.items():
        p = np.array([r[:2] for r in v]).reshape(-1, 2)
        if len(p):
            bad += int((sh.contains_xy(paved, p[:, 0], p[:, 1]) | sh.contains_xy(walls3, p[:, 0], p[:, 1])).sum())
    print(f'  check: {bad} plants on paving or within 2.5 m of a wall')
    return bad


if __name__ == '__main__':
    build()
