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
from shapely.geometry import Point, Polygon, box

ROOT = Path(__file__).resolve().parent.parent
_raw = json.loads((ROOT/'campus/site.json').read_text(encoding='utf8'))
CREDIT = _raw['credit']
GRID = np.asarray(_raw['grid'])          # 15 m cells, row 0 at north -855, column 0 at east -360
ROADS = _raw['roads']                    # [width, [[e,n],...]] from OSM

# Guessed sheds and stalls that the 2025 satellite image disproves, or that a new module replaces.
REMOVE = {'CNC workshops', 'Robotics workshops', 'Mechanical workshops', 'Automotive workshop',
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

# Sports Park axes, measured from the contractor's drone photo. +x runs to the east side, +y to the north end.
PARK_DEG = 22.5
_park = [rect(90, -392, 104, 190, PARK_DEG), rect(-18, -392, 63, 102, PARK_DEG), Point(-26, -528).buffer(67),
         rect(117, -509, 118, 34, PARK_DEG), rect(34, -435, 20, 72, PARK_DEG)]

# name: polygon, base elevation above the plaza roadway, floors, eave height
NEW = {
    'Tech Shop': (rect(37, -268, 31, 37, 62-90), 1.9, 5, 16.),
    'Temple': (rect(-235, -273, 30, 30, 63.3-90), 4.7, 1, 9.),
    'Temple garden': (rect(-206, -214, 62, 100, -26.7), 4.6, 0, 0),
    'Older courts': (rect(-83, 160, 46, 44, -11), 3.2, 0, 0),
    'Sports Park track': (_park[0], 1.5, 0, 0),
    'Sports Park hockey': (_park[1], 4.0, 0, 0),
    'Sports Park cricket': (_park[2], 3.4, 0, 0),
    'Sports Park courts': (_park[3], 1.3, 0, 0),
    'Sports Park stand': (_park[4], 2.0, 0, 0),
}
for name, (poly, base, floors, metres) in NEW.items():
    B[name] = dict(name=name, id='new-'+name, poly=poly, base=base, floors=floors, metres=metres)


def get(name):
    return B[name]


# --- one continuous ground surface -------------------------------------------------------------
# Blend of building pads, road levels (road-levels.json, solved by roads.py) and the elevation model.
# Every pad finishes PAD_DROP below its base, so floors, aprons and steps modelled at local z = 0 never fight the ground.
PLAZA_R, RING_OUT, PAD_DROP = 28.5, 39.9, .05
LEVELS = ROOT/'world/road-levels.json'
_names = list(B)
# A courtyard belongs to its pad: without its hole filled, the ground inside would bulge up to the elevation model.
_pads = np.array([sh.union_all([Polygon(g.exterior) for g in sh.get_parts(B[k]['poly'])]) for k in _names])
_rims = sh.boundary(_pads)
_base = np.array([B[k]['base'] for k in _names])
_firm = np.array([3e6 if B[k]['floors'] > 0 else 1e4 for k in _names])   # buildings win over open courts and gardens
_tree = sh.STRtree(_pads)
_ab1 = _names.index('AB1')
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


def grounds(p, roads=True):
    """Vectorised ground(): p is (n, 2) east, north."""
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
    return np.where(r <= PLAZA_R, -PAD_DROP, np.where(r <= RING_OUT, 0., z))


@lru_cache(maxsize=400000)
def ground(x, y):
    """Finished ground level: flat (base - 0.05) under every registered footprint, level across roads, smooth in between."""
    return float(grounds([(x, y)])[0])
