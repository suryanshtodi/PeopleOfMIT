"""Small buildings nobody models by hand: staff quarters, sheds and houses at the edge of the campus.

Footprints are from OpenStreetMap. Roof type and colour were read off the April 2025 aerial; walls, windows and doors are
invented in the style of the quarters around them. Neighbours are put into one piece, so far fewer things have to be drawn.
"""
from math import floor, hypot
from random import Random
import re
import shapely as sh
from shapely.geometry import LineString, Point, Polygon
import place, roads
from build import piece
from dining import rear_door
from plaza import mix, real

# built elsewhere: project workshops and halls (techshop, sports), sheds 434 and 444 (workshops), Apoorva Mess, a clearing
SKIP = {'408570434', '408570444', *('408597'+k for k in '498 554 606 595 495 490 635 508 642 513 505 492 621 500 510 646 644 515 532 543 627'.split())}
FLAT = {'1525428315', '1525428316', '1525428317', '1525428318', '1525428319', '1525428320', '6115982', '408597523', '408597525', '408597548', '408597585', '408597587',
        '408597633', '408597640', '408597564', '408597631', '1525428312', '1525428313', '408612936', '408612940', '410155423', '410155462', '410155503', '408217080', '408501650'}
SHEET = {'408597560': '41706e', '408612816': '7d8488', '408612928': '7d8488', '408612951': '8a7f74', '408217254': '476e62', '410155422': '9a8f84'}
TILES = ['9b4e33', '8c4830', '96503a', '84452f', '9b4a30']
WALLS = ['efe6cf', 'f1eee5', 'e9dcb2', 'e6d5bd', 'dfe3da', 'ecd9c4']
TRIM = ['6a4a38', '3f5a4a', '7a2e24', '4a4f55', 'e8e6df']


def edges(poly):
    c = list(sh.orient_polygons(poly).exterior.coords)
    return [(a[:2], b[:2]) for a, b in zip(c, c[1:])]


def house(p, b, streets):
    """One building on local z = 0 of the piece, at campus coordinates."""
    ident, lod, rnd = b['id'], p.lod, Random(int(b['id']) % 99991)
    poly, z, n = b['poly'], b['base']-p.origin[2], b['floors']
    poly = poly.simplify(.25)
    H = 3.2*n
    kind = 'flat' if ident in FLAT else 'sheet' if ident in SHEET else 'tile'
    wall, trim = rnd.choice(WALLS), rnd.choice(TRIM)
    if kind == 'sheet':
        wall = mix(wall, 'b8b2a4', .5)
    E = edges(poly)
    size = [hypot(v[0]-u[0], v[1]-u[1]) for u, v in E]
    near = lambda k: streets.distance(Point((E[k][0][0]+E[k][1][0])/2, (E[k][0][1]+E[k][1][1])/2))
    front = min((k for k in range(len(E)) if size[k] > min(4., max(size)-.1)), key=near)

    def openings(i, u, v, L):
        if L < 2.2:
            return []
        k = min(range(len(E)), key=lambda j: hypot(E[j][0][0]-u[0], E[j][0][1]-u[1])+hypot(E[j][1][0]-v[0], E[j][1][1]-v[1]))
        out, m = [], max(1, int((L-.8)//2.9))
        for f in range(n):
            for j in range(m):
                x = L*(j+.5)/m
                if k == front and f == 0 and j == m//2:
                    out.append(rear_door(x-.5, 1., trim) | dict(z0=z, z1=z+2.15) if kind != 'sheet' else dict(x0=x-1.1, x1=x+1.1, z0=z, z1=z+2.5, fill='louvre', frame='7f8a8c'))
                elif rnd.random() < (.8 if kind != 'sheet' else .5):
                    out.append(dict(x0=x-.6, x1=x+.6, z0=z+3.2*f+1., z1=z+3.2*f+2.2, frame=trim, glass='46545a', nx=3 if lod == 0 else 1, sill=kind != 'sheet'))
        return out
    p.shell(poly, z, z+H, 'plaster_old', wall, openings, depth=.14)
    p.shell(poly.buffer(.07, join_style='mitre'), z-1.6, z+.35, 'plaster_old' if kind != 'sheet' else 'stone_wall', mix(wall, '7a5a44', .55) if kind != 'sheet' else 'ffffff')
    if kind == 'flat':
        p.roof_flat(poly, z+H, tint='8f8e88', parapet=.55, thick=.15, wall=('plaster_old', wall))
        if lod < 2:
            p.band(poly, z+H-.12, z+H+.02, .3, 'plaster_old', 'cfcabd')
            c = poly.representative_point()
            for k in range(1 if poly.area < 250 else 3):            # black water tanks on a block
                x, y = c.x+1.7*k-.8, c.y+.4*k
                if poly.buffer(-.9).contains(Point(x, y)):
                    p.box(x-.7, x+.7, y-.7, y+.7, z+H, z+H+.5, 'brick', 'ffffff', skip='b')
                    p.lathe([(.58, z+H+.5), (.6, z+H+1.35), (.42, z+H+1.6), (.2, z+H+1.66), (0, z+H+1.68)], 'paint', '1d1f21', 12 if lod == 0 else 7, x, y)
    else:
        p.roof_pitched(poly, z+H, 25. if kind == 'tile' else 13., .65, 'clay_tile' if kind == 'tile' else 'sheet_metal', rnd.choice(TILES) if kind == 'tile' else SHEET[ident], soffit='d8d2c2')
    u, v = E[front]
    if lod < 2:
        with p.along(u, v) as L:
            x = L*(max(1, int((L-.8)//2.9))//2+.5)/max(1, int((L-.8)//2.9))
            p.box(x-.9, x+.9, -1.1, 0, z-1.2, z, 'concrete', 'b5ada0', skip='bn')
            if kind != 'sheet':                                     # small sheet canopy over the door
                q = [(x-1.1, -1.2, z+2.35), (x+1.1, -1.2, z+2.35), (x+1.1, 0, z+2.6), (x-1.1, 0, z+2.6)]
                p.face(q, 'sheet_metal', '7d6a5a'); p.face([(a, b_, c-.03) for a, b_, c in q[::-1]], 'sheet_metal', '6d6258')
            if lod == 0:
                if L > 5 and rnd.random() < .6:                     # air conditioner on a bracket
                    y = min(L-.6, x+1.9)
                    p.box(y-.4, y+.4, -.34, -.02, z+2.45, z+2.98, 'paint', 'e9e9e4', skip='n'); p.cyl(y-.1, -.35, z+2.6, z+2.61, .01, 'metal', '55595b', 5)
                p.tube([(.18, -.06, z), (.18, -.06, z+H-.1)], .045, 'plaster', 'd9d4c4', 6)
        p.walk([(u[0]+(v[0]-u[0])*t+o*(v[1]-u[1])/size[front], u[1]+(v[1]-u[1])*t-o*(v[0]-u[0])/size[front]) for t, o in
                ((x/size[front]-.9/size[front], 1.1), (x/size[front]+.9/size[front], 1.1), (x/size[front]+.9/size[front], 0), (x/size[front]-.9/size[front], 0))], z)
    p.block(Polygon(poly.exterior), z-1.6, z+H+.5)


def groups(cell=62.):
    out = {}
    for k, b in place.B.items():
        if k.startswith('Annex') and b['id'] not in SKIP:
            c = b['poly'].centroid
            out.setdefault((floor(c.x/cell), floor(c.y/cell)), []).append(b)
    return out


STREETS = sh.union_all([r['line'] for r in roads.network()])
for _i, (_, _g) in enumerate(sorted(groups().items())):
    _c = sh.union_all([b['poly'] for b in _g]).envelope.centroid
    _z = round(min(b['base'] for b in _g), 2)

    @piece(f'annex-{_i+1}', (round(_c.x, 1), round(_c.y, 1), _z), (120, 330, 1200))
    def _build(p, lod, g=_g):
        real(p)
        with p.at(-p.origin[0], -p.origin[1]):
            for b in g:
                house(p, b, STREETS)
