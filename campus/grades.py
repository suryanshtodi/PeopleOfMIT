"""Estimated campus grades in metres relative to the Student Plaza roadway.

A DEM reading can include a roof or tree canopy. Keep the large-scale relief
but fit adjoining pads together before interpolating streets between them.
"""
from functools import lru_cache
from sports import SITES
from math import hypot

import shapely as sh
from shapely.geometry import Polygon, Point, LineString

# These are modelling constraints, not surveyed elevations.
_BASE = {'AB1':6.5, 'AB2':4.0, 'NLH':7.8, 'AB3':6.8, 'AB4 Innovation Centre':7.4,
         'AB5':-7., 'Food Court 1':-2.6, 'Central Library':6.4, 'Library south wing':6.35}
_WALL = {'AB1':15.4, 'AB4 Innovation Centre':23.1, 'AB5':25.2, 'Food Court 1':13.6}
_CLEARANCE = .055


def grade_pads(buildings):
    """Include approach slabs in the flat area around each mapped outline."""
    pads = []
    for b in buildings:
        ring = b['rings'][0]
        p = Polygon(ring)
        if b['name']=='AB1':
            p = p.union(Polygon([(-68,639),(-73,656),(-49,662),(-44,642)]))
        elif b['name']=='AB5':
            p = p.union(LineString([(-24,657),(-5,671)]).buffer(7,quad_segs=3))
        elif b['name']=='Food Court 1':
            p = p.union(LineString(ring[:2]).buffer(2,quad_segs=2))
        elif b['style']=='tower':
            p = p.union(LineString(ring[5:7]).buffer(4.8,cap_style='square'))
        pads.append(p)
    return pads+[Point(0,0).buffer(32,quad_segs=24)]


def calibrate(buildings):
    """Limit incompatible heights across nearby foundations and their doors."""
    pads = grade_pads(buildings)
    fixed = [b['name'] in _BASE for b in buildings]+[True]
    z = [_BASE.get(b['name'],b['base']) for b in buildings]+[0.]
    tree = sh.STRtree(pads)
    limits = []
    for i,p in enumerate(pads):
        for j in sorted(tree.query(p,predicate='dwithin',distance=60.)):
            if j>=i or (fixed[i] and fixed[j]):
                continue
            gap = p.distance(pads[j])
            limits.append((i,j,max(0.,gap-1.5)*.225))
    # Relax local differences on the DEM. Split corrections equally unless
    # one end is a known entrance, in which case move only the other end.
    for _ in range(48):
        worst = 0.
        for i,j,bound in limits:
            diff = z[i]-z[j]
            adjust = diff-max(-bound,min(bound,diff))
            worst = max(worst,abs(adjust))
            move = adjust if fixed[j] else 0. if fixed[i] else .5*adjust
            z[i] -= move
            z[j] += adjust-move
        if worst<.001:break
    for b,h in zip(buildings,z):
        b['base'] = round(h,2)
        b['metres'] = _WALL.get(b['name'],b['metres'])


def make_level(buildings,grid):
    """Return a cached, continuous surface in east/north coordinates."""
    pads = grade_pads(buildings)+[p for _,p,_ in SITES]
    z = [b['base'] for b in buildings]+[0.]+[base for _,_,base in SITES]
    names = [b['name'] for b in buildings]+['SP']+[name for name,_,_ in SITES]
    tree = sh.STRtree(pads)
    ab1 = names.index('AB1')

    def pad_height(i,pt,x,y):
        if names[i]=='AB5':
            # The uphill entrance is three storeys above the lower side.
            # Align the plateau with its southwest-facing portico.
            along = .827*(x+8.17)+.562*(y-668.44)
            return z[i]+10.8*max(0.,min(1.,(78.-along)/64.))
        if names[i] in ('NLH','AB2'):
            # NLH touches AB1. On AB2 the narrow lane cannot accommodate
            # the entire 2.5 m difference, so carry some grade up its plinth.
            gap = max(0.,pads[ab1].distance(pt)-.68)
            run = 11. if names[i]=='NLH' else 18.
            return z[i]+(z[ab1]-z[i])*max(0.,1.-gap/run)
        return z[i]

    @lru_cache(maxsize=65536)
    def level(x,y):
        if hypot(x,y)<=32:
            return -_CLEARANCE
        u,v = (x+360)/15,(y+855)/15
        col,row = int(u),int(v)
        dem = sum(grid[row+j,col+i]*(1-abs(col+i-u))*(1-abs(row+j-v))
                  for i in (0,1) for j in (0,1))
        pt = Point(x,y)
        # Compact inverse-distance weights die away smoothly at the edge.
        # A linear singularity gives a roughly uniform grade in narrow gaps.
        total,weight = dem/65.,1/65.
        radius = 62.
        for i in tree.query(pt,predicate='dwithin',distance=radius):
            dist = pads[i].distance(pt)-.68
            h = pad_height(i,pt,x,y)
            if dist<=0:
                return h-_CLEARANCE
            w = (1.-dist/radius)**2/dist
            total += w*h
            weight += w
        h=float(total/weight)
        # Grade the turning bay as one surface across all paving and paint seams.
        r=hypot(x-146,y+373)
        if r<20:
            h=-.55+(h+.55)*max(0.,(r-9)/11)
        return h-_CLEARANCE

    return level

