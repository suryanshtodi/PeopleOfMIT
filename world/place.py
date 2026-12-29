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
PLAZA_R = 32.
_names = list(B)
_pads = [B[k]['poly'] for k in _names]
_tree = sh.STRtree(_pads)
_ab1 = _names.index('AB1')


def dem(x, y):
    u, v = (min(max(x, -355), 505)+360)/15, (min(max(y, -850), 830)+855)/15
    c, r = min(int(u), GRID.shape[1]-2), min(int(v), GRID.shape[0]-2)
    return float(sum(GRID[r+j, c+i]*(1-abs(c+i-u))*(1-abs(r+j-v)) for i in (0, 1) for j in (0, 1)))


def _pad_height(i, pt, x, y):
    name, z = _names[i], B[_names[i]]['base']
    if name == 'AB5':     # the uphill entrance is three storeys above the lower side
        along = .827*(x+8.17)+.562*(y-668.44)
        return z+10.8*max(0., min(1., (78.-along)/64.))
    if name in ('NLH', 'AB2'):
        gap = max(0., _pads[_ab1].distance(pt)-.68)
        return z+(B['AB1']['base']-z)*max(0., 1.-gap/(11. if name == 'NLH' else 18.))
    return z


@lru_cache(maxsize=400000)
def ground(x, y):
    """Finished ground level. Flat under every registered footprint, smooth in between."""
    r = hypot(x, y)
    pt = Point(x, y)
    total, weight = dem(x, y)/65., 1/65.
    if r <= PLAZA_R:
        return 0.
    d = r-PLAZA_R
    if d < 62:
        w = (1-d/62)**2/d
        weight += w
    for i in _tree.query(pt, predicate='dwithin', distance=62.):
        dist = _pads[i].distance(pt)-1.4
        h = _pad_height(i, pt, x, y)
        if dist <= 0:
            return h
        w = (1.-dist/62.)**2/dist
        total += w*h
        weight += w
    return float(total/weight)
