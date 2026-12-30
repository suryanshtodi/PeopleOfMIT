"""Corrected site registry for the MIT game. Frame: x east, y north, z up, metres, origin at Student Plaza.

Footprints come from OpenStreetMap (ODbL, see campus/README.md). Corrections come from the
2025-26 research briefs. Everything that needs an elevation asks this module, so that
buildings, roads, collision and planting always agree.
"""
from functools import lru_cache
from math import cos, hypot, pi, sin
from pathlib import Path
import json
import numpy as np
import shapely as sh
from shapely.affinity import rotate, translate
from shapely.geometry import LineString, Point, Polygon, box

ROOT = Path(__file__).resolve().parent.parent
_raw = json.loads((ROOT/'campus/site.json').read_text(encoding='utf8'))
CREDIT = _raw['credit']
GRID = np.asarray(_raw['grid'])          # 15 m cells, row 0 at north -855, column 0 at east -360
ROADS = _raw['roads']                    # [width, [[e,n],...]] from OSM

# Guessed sheds and stalls that the 2025 satellite image disproves, or that a new module replaces.
REMOVE = {'CNC workshops', 'Robotics workshops', 'Mechanical workshops', 'Automotive workshop',
          'Annex 408597543',             # an overgrown clearing in the 2025 aerial, no roof; its pad cut 7 m into the bank
          'Annex 408597537', 'Annex 1525429601', 'Annex 1525429602', 'Annex 1525429603'}


def rect(e, n, w, d, deg=0):
    """Rectangle centred at (e, n), width w along its local x, depth d along local y, turned deg anticlockwise."""
    return translate(rotate(box(-w/2, -d/2, w/2, d/2), deg, origin=(0, 0)), e, n)


B = {}
for b in _raw['buildings']:
    if b['name'] in REMOVE:
        continue
    B[b['name']] = dict(name=b['name'], id=b['id'], poly=Polygon(b['rings'][0], b['rings'][1:]),
                        base=b['base'], floors=b['floors'], metres=b['metres'])


def edit(name, **kw):
    B[name].update(kw)


edit('AB1', floors=3, metres=11.)
edit('AB2', floors=4, metres=13.)
edit('AB4 Innovation Centre', floors=6, metres=27.)
edit('KEF', floors=3, metres=10.)
edit('Chemical Block', floors=2, metres=8.)
edit('Block 13', floors=6, metres=18.9)
for k in ('1st Block', '2nd Block', '3rd Block', '4th Block', '5th Block', '6th Block'):
    edit(k, floors=3, metres=10.)
edit('11th Block', floors=3, metres=10.)
edit('12th Block', floors=3, metres=10.)
edit('Block 7', metres=12.6)
edit('Block 8', metres=12.6)
edit('Gate 2', base=.35)                  # the hut stands on the paved strip between the two carriageways
# Gates 1 and 5 moved to the places measured in the April 2025 aerial, (-190, 619) and (-270, -508): the booths of gates.py
edit('Gate 1', poly=rect(-188.2, 626.1, 2.5, 2.5, 5.2), base=.93)
edit('Gate 5', poly=rect(-268.3, -507.8, 3.1, 3.1, -23.3), base=4.6)

# Sports Park axes, measured from the contractor's drone photo. +x runs to the east side, +y to the north end.
PARK_DEG = 22.5


def park(u, v):
    """Sports Park axes to campus: u metres towards the south end, v towards the east side, from the centre of the track."""
    return 90+.38268*u+.92388*v, -392-.92388*u+.38268*v


# Track level continues under the promenade, stand and services building; behind them the hockey side stands 2.5 m higher.
PARK_LOW = Polygon([park(*q) for q in ((-91, -66.12), (13.12, -66.12), (13.12, -85.88), (61, -85.88), (61, -51), (-91, -51))])
_park = [rect(90, -392, 104, 190, PARK_DEG), rect(-18, -392, 63, 102, PARK_DEG), Point(-26, -528).buffer(67),
         rect(116.6, -509.2, 122, 36, PARK_DEG), PARK_LOW]

# name: polygon, base elevation above the plaza roadway, floors, eave height
NEW = {
    'Tech Shop': (rect(37, -268, 37, 31, 28), 1.9, 5, 16.),
    'Temple': (rect(-235, -273, 30, 30, 63.3-90), 4.7, 1, 9.),
    'Temple garden': (Polygon([(-236, -227), (-200, -245), (-158, -159), (-195, -145)]), 4.55, 0, 0),
    'Older courts': (rect(-83, 160, 46, 44, -11), 3.2, 0, 0),
    'Sports Park track': (_park[0], 1.5, 0, 0),
    'Sports Park hockey': (_park[1], 4.0, 0, 0),
    'Sports Park cricket': (_park[2], 3.4, 0, 0),
    'Sports Park courts': (_park[3], 1.3, 0, 0),
    'Sports Park stand': (_park[4], 1.5, 0, 0),
}
for name, (poly, base, floors, metres) in NEW.items():
    B[name] = dict(name=name, id='new-'+name, poly=poly, base=base, floors=floors, metres=metres)


# Level ground asked for by the modellers outside the registry: polygon, ground level (None: leave the slope), surface, map category.
# Surfaces: floor (a building stands there), paver, concrete, earth.
_q = Polygon
YARDS = {
    'Ananya Mess': (_q([(15.9, 244.1), (1.2, 241), (9.7, 200.9), (24.4, 204)]), 6.55, 'floor'),
    'Ananya yard': (_q([(-21, 219.5), (-18.5, 208.5), (7, 214), (4.5, 225.5)]), 6.55, 'paver'),
    'Ashraya Mess': (_q([(54, 122.5), (31.9, 116.1), (40.8, 85.3), (62.9, 91.7)]), -.05, 'floor'),
    'Ashraya yard': (_q([(1, 101.5), (3, 90.5), (38.5, 96.5), (35.5, 107)]), -.05, 'paver'),
    'Campus Store': (_q([(-21.8, 94.8), (-32.3, 93.3), (-28.2, 72.8), (-17.7, 74.9)]), .5, 'floor'),
    'Courier Counter': (_q([(-49, 70.6), (-41.5, 71.7), (-37.4, 42.3), (-43.4, 41.6)]), .65, 'floor'),
    'Kamath Cafe': (_q([(-47.4, -97.5), (-54.6, -112.5), (-40, -115.5), (-33.4, -106)]), 3.15, 'floor'),
    'Xerox and tea stall': (_q([(160.5, -155), (162, -162.2), (169.4, -161), (168.2, -153.8)]), -4.4, 'floor'),
    'Hit and Run': (_q([(379.6, -59.6), (386.1, -52.1), (402.3, -70.1), (394.6, -77.4)]), None, 'floor'),
    'Maggi Point': (_q([(35.4, -100.6), (31.2, -101.4), (32.7, -108.6), (36.9, -107.8)]), None, 'floor'),
    'Poornima Canteen': (_q([(139, -297.1), (152.6, -293.9), (153.8, -298.7), (140, -301.4)]), None, 'floor'),
    'Library Canteen': (_q([(-13.9, 428.3), (-8.1, 427.9), (-8.2, 414.6), (-14, 414.7)]), None, 'floor'),
    'Polytechnic Canteen': (_q([(206, 468.7), (206, 480.8), (200.1, 480.4), (200.1, 468.6)]), None, 'floor'),
    'Merch store': (_q([(-28.1, 517.1), (-31.5, 516.3), (-30.2, 509.8), (-26.7, 510.7)]), None, 'floor'),
    'Apoorva terrace': (_q([(127.6, -170.2), (134.6, -168.8), (132.6, -158.8), (125.6, -160.2)]), -1.32, 'paver'),
    'Ashraya front': (_q([(28.5, 111.4), (33.8, 92), (39.4, 93.6), (33.9, 112.9)]), -.05, 'paver'),
    'Ananya front': (_q([(.5, 228.5), (4.4, 210.1), (8.6, 211), (4.7, 229.4)]), 6.55, 'paver'),
    'Annapoorna yard': (_q([(190.5, -408.4), (199.3, -449.5), (208.6, -447.5), (199.8, -406.4)]), -3.74, 'paver'),
    'Sindhi yard': (_q([(130.6, -14.3), (133.2, -29.6), (139.7, -28.5), (137.1, -13.2)]), -8.82, 'earth'),
    'Tech Shop court': (_q([(46.1, -245.6), (52.5, -242), (63.5, -263.5), (65, -271), (60.6, -273)]), 1.85, 'lawn'),
    'Tech Shop rear': (_q([(13.4, -263), (27.9, -290.4), (21, -294), (6.5, -267)]), 1.85, 'lawn'),
    'Tennis courts': (rect(172.4, -283, 46, 43, -12), -2.1, 'concrete'),
    'Pool deck': (rect(-112, -28, 47, 37, 1), 2.0, 'concrete'),
    'Older courts steps': (rect(-80.6, 156.5, 52, 50, -11), 3.15, 'concrete'),
    'Hockey edge': (_q([park(*q) for q in ((-91, -73), (9, -73), (9, -92), (13.12, -92), (13.12, -66.12), (-91, -66.12))]), 3.95, 'concrete'),
    'Services back': (_q([park(*q) for q in ((13, -91), (61, -91), (61, -85.88), (13, -85.88))]), 3.45, 'earth'),
    'Sports gatehouse': (rect(175, -462, 6, 5.5, PARK_DEG), 1.2, 'concrete'),
    'Cricket pavilion': (rect(-103, -562.5, 36, 40, PARK_DEG), 3.9, 'concrete'),
    'Practice nets': (rect(-113, -505, 16, 32, -28), 8.2, 'earth'),
    'Temple forecourt': (rect(-226, -257, 15, 15, -26.7), 4.6, 'lawn'),
    'Temple shrine west': (Point(-244.5, -245).buffer(4.5), 4.6, 'lawn'),
    'Temple shrine east': (Point(-212, -270.5).buffer(4.5), 4.6, 'lawn'),
    'Shed 931 yard': (box(67, 406, 101, 440), -6.45, 'concrete'),
    'Shed 537 yard': (box(70, 364, 103, 402), -6.65, 'concrete'),
    'Shed 864 yard': (box(50, 360.5, 62, 389.5), -.25, 'earth'),
    'Shed 860 yard': (rect(54, 424, 15, 31, 8), -.95, 'earth'),
    'Ridge guard hut': (rect(260.2, -157.8, 4.4, 4.4), -13.8, 'earth'),
}


# Trees asked for in the middle of paving, each in a small bed of soil: the copy shops stand under trees at the mouth of the AB plaza.
TREE_PITS = [(-55.2, 473.6), (-46., 479.4), (-36.6, 484.2)]


def get(name):
    return B[name]


# --- one continuous ground surface -------------------------------------------------------------
# Blend of building pads, road levels (road-levels.json, solved by roads.py) and the elevation model.
# Every pad finishes PAD_DROP below its base, so floors, aprons and steps modelled at local z = 0 never fight the ground.
PLAZA_R, RING_OUT, PAD_DROP = 28.5, 39.9, .05
LEVELS = ROOT/'world/road-levels.json'
_level = [k for k, y in YARDS.items() if y[1] is not None]
_names = list(B)+_level
# A courtyard belongs to its pad: without its hole filled, the ground inside would bulge up to the elevation model.
_pads = np.array([sh.union_all([Polygon(g.exterior) for g in sh.get_parts(B[k]['poly'])]) for k in B]+[YARDS[k][0] for k in _level])
_rims = sh.boundary(_pads)
_base = np.array([B[k]['base'] for k in B]+[YARDS[k][1]+PAD_DROP for k in _level])
for _i, _k in enumerate(B):                        # a small building inside a yard stands at the yard's level
    for _y in _level:
        if _pads[_i].intersection(YARDS[_y][0]).area > .5*_pads[_i].area:
            _base[_i] = YARDS[_y][1]+PAD_DROP
_firm = np.array([3e6 if B[k]['floors'] > 0 else 1e-3 if k == 'Temple garden' else 1e4 for k in B]+[3e6]*len(_level))   # buildings win over open courts and gardens
_tree = sh.STRtree(_pads)
_ab1, _fc2 = _names.index('AB1'), _names.index('Food Court 2')
# AB5's courtyard is one sloping lawn, fitted to its W, N and S corners (heights above the base).
_court = Polygon(B['AB5']['poly'].interiors[0])
_slope = np.linalg.solve([(-3., 716.7, 1), (27.7, 740.9, 1), (39., 663.8, 1)], [6.8, 5.3, 5.])
_soft = GRID.copy()                     # the 30 m model contains roofs and tree tops: soften it
_soft[1:-1, 1:-1] = sum(w*GRID[1+a:GRID.shape[0]-1+a, 1+b:GRID.shape[1]-1+b] for a, b, w in
                        [(0, 0, .25)]+[(a, b, .125) for a, b in ((0, 1), (1, 0), (0, -1), (-1, 0))]+[(a, b, .0625) for a in (-1, 1) for b in (-1, 1)])


@lru_cache(maxsize=1)
def pads():
    """Union of the level pads of real buildings."""
    g = sh.union_all(_pads[_firm > 1e5])
    sh.prepare(g)
    return g


# Amphitheatre west of Food Court 2, cut into the slope with a sharp edge. dining.py builds its retaining walls.
PIT_Z = -22.6
PIT = Polygon([(330+27.7*cos(a*pi/180), -203+27.7*sin(a*pi/180)) for a in range(140, 221, 2)]
              + [(324.5, -222.5), (325, -203), (322, -192), (314.5, -181), (311, -182)]).difference(B['Food Court 2']['poly'])
sh.prepare(PIT)
# AB1's west forecourt meets the walls 1.55 m below the floor (owner's photo). The drop hides half a metre inside the walls.
FORE_Z = 4.9
FORE = Polygon([(-67.4, 642.4), (-63.3, 628), (-60.8, 626.6), (-81.3, 607.3), (-87.5, 613.7), (-90, 628), (-84, 640), (-76, 648)])
_under = sh.buffer(B['AB1']['poly'], -.5, join_style='mitre')
# Cut laterite faces. The visible face is a fine mesh in streets.py that may reach .3 m in front of the drop in the ground.
FACE_STEPS = [(.34, 0), (.42, .92), (1.1, 1)]         # (metres behind the line, share of the height)
# 1. Garden beside Block 14 (owner's photo): a grass shelf above a ditch along the north side of the ridge road.
MEADOW_AT = (216.5, -157.1)
MEADOW = rect(*MEADOW_AT, 25, 8, 12)
DITCH = LineString([(192.7, -167.6), (194.9, -167.9), (199.2, -167.8), (203.7, -167.1), (227.6, -162.1), (238.7, -159.5), (242.7, -159.), (254.3, -158.5)])
DITCH_FACE = sh.offset_curve(DITCH, .3)
_north = DITCH_FACE.buffer(16, single_sided=True)
_shelf = sh.union_all([MEADOW, _north.intersection(rect(MEADOW_AT[0]+.9, MEADOW_AT[1]-5, 25, 12, 12))]).buffer(.05)
# 2. Bank between the ridge road and Food Court 2's north end (owner's pictures of Block 16's road). Heights and lines
# agreed with dining.py: its cross wall and the hall's north wall stand on BANK_WALL, the face runs beside the footpath.
BANK_FACE = LineString([(345.5, -157.6), (343.2, -154.2), (340.83, -151.02), (338.31, -147.88), (335.82, -144.73), (333.33, -141.58), (330.85, -138.43), (328.38, -135.28), (325.91, -132.12), (323.56, -129.17)])
BANK_WALL = sh.offset_curve(LineString([(345.5, -157.6), (339.5, -162.5), (327, -171.3), (314.8, -179.7)]), .12)      # just inside the walls
BANK = Polygon([*BANK_FACE.coords, (318, -121), (305, -125), (296, -150), (300, -170), *list(BANK_WALL.coords)[::-1]])
FACES = [BANK_FACE, DITCH_FACE]
sh.prepare(BANK); sh.prepare(_north); sh.prepare(_shelf)


def _bank(x, y, z):
    u, d = sh.line_locate_point(BANK_FACE, sh.points(x, y)), sh.distance(BANK_FACE, sh.points(x, y))
    top = np.interp(u, [0, 18, 26, 37], [-20.95, -20.5, -20.75, -23.8])+(.17*np.sin(u*1.27+1)+.1*np.sin(u*2.9))*np.clip((u-2)/4, 0, 1)*np.clip(1.6-d/3, 0, 1)*np.clip((30-u)/6, 0, 1)
    v = np.clip((-(x-339.5)*.818-(y+162.5)*.576-15.2)/14.6, 0, 1)
    top = top-1.55*v*v*(3-2*v)
    high = np.maximum(z, top)+np.maximum(.5-np.abs(z-top), 0)**2/2
    return z+(high-z)*np.interp(d, *zip(*FACE_STEPS))


def _meadow(x, y, z):
    pts = sh.points(x, y)
    u, d, north = sh.line_locate_point(DITCH, pts), sh.distance(DITCH_FACE, pts), sh.contains_xy(_north, x, y)
    low = z-.5*np.clip((.95-sh.distance(DITCH, pts))/.6, 0, 1)*np.clip(np.minimum(u, DITCH.length-u)/3, 0, 1)
    f = np.clip(1-sh.distance(_shelf, pts)/2.6, 0, 1)
    f = f*f*(3-2*f)
    high = z*(1-f)+(-7.75-.055*((x-MEADOW_AT[0])*.978+(y-MEADOW_AT[1])*.208))*f
    foot = np.where(d < 1.2, low, z)
    return np.where(north, foot+(high-foot)*np.interp(d, *zip(*FACE_STEPS)), low)


# Temple garden: the lawn falls 1.2 m from the elephants to the round pool, with a water channel down the axis.
GARDEN = B['Temple garden']['poly']
_garden_rim = GARDEN.exterior


def garden_at(s, o=0.):
    """Point s metres down the garden's axis and o metres to its west side."""
    return -214+.43774*s-.8991*o, -231+.8991*s+.43774*o


def garden_box(s0, s1, o0, o1):
    return Polygon([garden_at(s0, o0), garden_at(s0, o1), garden_at(s1, o1), garden_at(s1, o0)])


TRENCH = garden_box(0, 84, 1.6, -1.6)                 # 1 m deep; temple.py draws the basins in it
POOL = Point(-174, -148.7)
SUNK = [(PARK_LOW, 1.45), (POOL.buffer(8.5), 3.3)]
sh.prepare(TRENCH)
for _g, _ in SUNK:
    sh.prepare(_g)
CUTS = [PIT.exterior, BANK_WALL, _under.exterior.intersection(Polygon([(-72, 644), (-66.2, 642.6), (-56, 626), (-86, 598), (-95, 604)])),       # lines where the ground drops sharply
        LineString([park(*q) for q in ((-91, -66.12), (13.12, -66.12), (13.12, -85.88), (61, -85.88))]), LineString(TRENCH.exterior.coords)]


def dems(x, y):
    u, v = (np.clip(x, -355, 505)+360)/15, (np.clip(y, -850, 830)+855)/15
    c, r = np.minimum(u.astype(int), GRID.shape[1]-2), np.minimum(v.astype(int), GRID.shape[0]-2)
    u, v = u-c, v-r
    u, v = u*u*(3-2*u), v*v*(3-2*v)
    return (_soft[r, c]*(1-u)+_soft[r, c+1]*u)*(1-v)+(_soft[r+1, c]*(1-u)+_soft[r+1, c+1]*u)*v


def dem(x, y):
    return float(dems(np.array([x], float), np.array([y], float))[0])


@lru_cache(maxsize=1)
def _road_levels():
    if not LEVELS.exists():
        return None
    rows = json.loads(LEVELS.read_text())
    q = [np.array(p) for _, p in rows]
    lines = np.array([sh.linestrings(p[:, :2]) for p in q])
    return dict(half=np.array([h for h, _ in rows]), lines=lines, tree=sh.STRtree(lines), h=[p[:, 2] for p in q],
                s=[np.r_[0, np.cumsum(np.hypot(*np.diff(p[:, :2], axis=0).T))] for p in q])


def reload_roads():
    _road_levels.cache_clear(); ground.cache_clear()


def _bumps(x, y):
    """Gentle natural unevenness, about +-0.3 m."""
    return .13*np.sin(x*.21+1.3*np.sin(y*.11))+.11*np.sin(y*.24+1.1*np.sin(x*.13+2))+.09*np.sin((x+y)*.37+.9*np.sin((x-y)*.19))


def grounds(p, roads=True, pit=True):
    """Vectorised ground(): p is (n, 2) east, north. pit=False leaves out the amphitheatre cut."""
    p = np.asarray(p, float).reshape(-1, 2)
    x, y, pts = p[:, 0], p[:, 1], sh.points(p)
    n, r = len(p), np.hypot(p[:, 0], p[:, 1])
    natural = 1/65.
    total, weight = dems(x, y)*natural, np.full(n, natural)

    def add(i, w, h):
        nonlocal total, weight
        total = total+np.bincount(i, w*h, n)
        weight = weight+np.bincount(i, w, n)
    d = r-RING_OUT
    k = np.nonzero(d < 62)[0]
    add(k, np.where(d[k] <= 0, 1e7, (1-np.maximum(d[k], 0)/62)**2/np.maximum(d[k], 1e-4)), 0.)
    i, j = _tree.query(pts, predicate='dwithin', distance=62.)
    if len(i):
        dist = sh.distance(_pads[j], pts[i])
        inside = dist <= 0
        dist[inside] = -sh.distance(_rims[j[inside]], pts[i[inside]])
        dist -= 1.4
        dist += 2.4*(j == _fc2)*np.clip((x[i]-345)/1.5, 0, 1)          # its deck wall stands in the slope: the footpath beside it stays at road level
        h = _base[j]-PAD_DROP
        five, side = j == _names.index('AB5'), np.isin(j, [_names.index('NLH'), _names.index('AB2')])
        if five.any():                  # the uphill entrance is three storeys above the lower side
            along = .827*(x[i[five]]+8.17)+.562*(y[i[five]]-668.44)
            h[five] += 10.8*np.clip((78.-along)/64., 0, 1)
            k = np.clip(1.1-sh.distance(_court, pts[i[five]])/4.5, 0, 1)      # step between court and pad hides under the wings
            k = k*k*(3-2*k)
            h[five] = h[five]*(1-k)+(B['AB5']['base']+_slope[0]*x[i[five]]+_slope[1]*y[i[five]]+_slope[2])*k
        if side.any():                  # these two share a narrow lane with AB1 and carry the grade up their plinths
            gap = np.maximum(0., sh.distance(_pads[_ab1], pts[i[side]])-.68)
            run = np.where(j[side] == _names.index('NLH'), 11., 18.)
            h[side] += (_base[_ab1]-_base[j[side]])*np.maximum(0., 1.-gap/run)
        w = np.where(dist <= 0, _firm[j]*(1+np.clip(-dist, 0, 4)*4), (1.-np.clip(dist, 0, 62)/62.)**2/np.maximum(dist, 1e-4))
        add(i, w, h)
    lv = _road_levels() if roads else None
    if lv:
        reach = 30.
        i, j = lv['tree'].query(pts, predicate='dwithin', distance=reach+8)
        if len(i):
            dist = sh.distance(lv['lines'][j], pts[i])-lv['half'][j]
            ok = dist < reach
            i, j, dist = i[ok], j[ok], dist[ok]
            s = sh.line_locate_point(lv['lines'][j], pts[i])
            h = np.empty(len(i))
            for k in np.unique(j):
                m = j == k
                h[m] = np.interp(s[m], lv['s'][k], lv['h'][k])
            w = np.where(dist <= 0, 20*(1+np.clip(-dist, 0, 3)*3), (1.-np.clip(dist, 0, reach)/reach)**2/np.maximum(dist, .05))
            add(i, w, h)
    share = natural/weight
    z = total/weight+_bumps(x, y)*np.clip(share*1.6-.12, 0, 1)
    if pit:
        z = np.where(sh.contains_xy(PIT, x, y), PIT_Z, z)
        k = np.nonzero(sh.contains_xy(BANK, x, y))[0]
        if len(k):
            z[k] = _bank(x[k], y[k], z[k])
    k = np.nonzero((x > -112) & (x < -50) & (y > 588) & (y < 662))[0]
    if len(k):
        reach = 4+7*np.clip((622-y[k])/8, 0, 1)    # long ramp back up beside the wing
        f = np.clip(1-sh.distance(FORE, pts[k])/reach, 0, 1)*~sh.contains_xy(_under, x[k], y[k])
        f = f*f*(3-2*f)
        z[k] = z[k]*(1-f)+FORE_Z*f
    if pit:
        k = np.nonzero((x > 188) & (x < 258) & (y > -172) & (y < -145))[0]
        if len(k):
            z[k] = _meadow(x[k], y[k], z[k])
        k = np.nonzero(sh.contains_xy(GARDEN, x, y))[0]
        if len(k):
            f = np.clip(sh.distance(_garden_rim, pts[k])/3, 0, 1)
            f = f*f*(3-2*f)
            z[k] = z[k]*(1-f)+(4.5-1.2*((x[k]+214)*.43774+(y[k]+231)*.8991)/84.5)*f-sh.contains_xy(TRENCH, x[k], y[k])
        k = np.nonzero(np.hypot(x+174, y+148.7) < 14)[0]          # the pool sits on the garden's edge: ease the bank behind it
        f = np.clip((14-np.hypot(x[k]+174, y[k]+148.7))/5.5, 0, 1)
        z[k] = z[k]*(1-f)+3.3*f
        for g, level in SUNK:
            z = np.where(sh.contains_xy(g, x, y), level, z)
    return np.where(r <= PLAZA_R, -PAD_DROP, np.where(r <= RING_OUT, 0., z))


@lru_cache(maxsize=400000)
def ground(x, y):
    """Finished ground level: flat (base - 0.05) under every registered footprint, level across roads, smooth in between."""
    return float(grounds([(x, y)])[0])
