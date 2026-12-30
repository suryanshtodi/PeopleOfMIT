"""Ground of the whole site: one command regenerates every file the terrain owner publishes.

  python world/terrain.py              roads, ground tiles, groundmap, physics, planting, minimap, shuttle (about a minute)
  python world/terrain.py --ground     only the ground mesh, groundmap and physics triangles

How it works. place.grounds() gives the height field. Each 122 m tile gets one adaptive Delaunay mesh (the TIN); the
land cover (asphalt, pavers, paint, lawns...) is then cut into that mesh, so everything is one coplanar surface: no
z-fighting, and lod 0 and the physics triangles are the same planes. Tiles share their border points at every lod.
"""
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from math import cos, hypot, pi, sin
from pathlib import Path
from types import SimpleNamespace
import base64, gzip, json, os, pickle, sys, time
os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
import numpy as np
import shapely as sh
import shapely.affinity, shapely.ops
from shapely.geometry import LineString, MultiPoint, Point, Polygon, box
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import place, roads
from build import pack
from kit import LAYER, rgb

SIZE, NC, NR = 122, 7, 14
E0, N0 = -332, -862
E1, N1 = E0+SIZE*NC, N0+SIZE*NR
ZLO = -70.                        # shared quantisation lattice, so equal points stay equal across tiles
RANGES = (130, 420, 100000)
OUT = place.ROOT/'public/world/ground'
CACHE = HERE/'.meta/ground.pkl'
KINDS = ['none', 'asphalt', 'paver', 'grass', 'lawn_short', 'laterite', 'forest', 'stone', 'turf', 'track', 'water', 'building']
K = {k: i for i, k in enumerate(KINDS)}

# Where players may walk. Physics triangles exist only inside it, and thick planting hides the edge.
FENCE = Polygon([(-232, 652), (-214, 600), (-206, 580), (-190, 531), (-177, 491), (-166, 447), (-159, 423), (-160, 356), (-161, 284), (-160, 255),
                 (-150, 220), (-138, 190), (-125, 155), (-114, 82), (-110, 40), (-108, 12), (-165, 10), (-215, 12), (-226, 8), (-232, -40), (-250, -116), (-266, -150), (-290, -205),
                 (-300, -250), (-297, -300), (-294, -350), (-300, -400), (-296, -470), (-296, -515), (-262, -527), (-203, -580), (-160, -622),
                 (-60, -664), (22, -698), (92, -728), (146, -832), (232, -793), (182, -676), (215, -668), (262, -650), (257, -604), (250, -545),
                 (222, -520), (212, -495), (236, -455), (250, -440), (247, -392), (250, -345), (262, -326), (330, -316), (400, -313), (455, -314), (468, -300),
                 (452, -215), (438, -120), (430, -80), (424, -30), (420, 30), (404, 92), (360, 82), (250, 66), (190, 62), (165, 92), (125, 100), (106, 130), (102, 200),
                 (92, 285), (62, 300), (58, 400), (62, 462), (132, 474), (131, 540), (126, 600), (168, 620), (166, 662), (122, 668), (108, 740), (100, 792),
                 (20, 790), (-56, 728), (-70, 690), (-100, 668), (-180, 690)])
WOODS = [sh.make_valid(Polygon(p)) for p in (
    [(-148, 600), (-126, 560), (-126, 430), (-104, 372), (-74, 296), (-60, 240), (-46, 200), (-112, 190), (-140, 230), (-150, 260), (-148, 400), (-158, 450), (-190, 560), (-196, 600)],
    [(-190, 706), (-128, 684), (-90, 712), (-52, 735), (-55, 716), (-28, 684), (-14, 655), (4, 628), (-40, 668), (-80, 664), (-106, 640), (-185, 625)],
    [(125, -9), (160, -3), (228, 36), (246, 40), (262, 10), (275, -25), (296, -58), (296, -100), (258, -120), (200, -128), (165, -90), (140, -45)],
    [(112, 10), (160, 18), (225, 54), (290, 66), (400, 82), (380, 40), (318, -58), (302, -48), (285, -20), (272, 14), (254, 50), (225, 47), (160, 13)],
    [(118, 60), (150, 66), (180, 58), (165, 100), (100, 125), (96, 270), (70, 300), (112, 300), (130, 200), (175, 110), (240, 70), (110, 8)],
    [(440, -80), (520, -80), (520, -660), (300, -660), (255, -470), (260, -400), (300, -340), (450, -330), (462, -300), (446, -200)],
    [(-179, -70), (-122, -75), (-134, -124), (-152, -156), (-192, -136)],
    [(64, 400), (62, 470), (130, 474), (150, 400), (110, 310), (62, 310)], [(20, 408), (30, 462), (22, 505), (55, 512), (62, 470), (62, 405), (40, 396)],
    [(-70, -615), (60, -620), (68, -580), (30, -600), (-26, -600), (-95, -570), (-165, -596), (-120, -628)], [(60, -650), (240, -660), (180, -676), (100, -704), (30, -676), (-20, -650)],
    [(212, -495), (238, -460), (262, -440), (270, -530), (268, -580), (270, -640), (252, -600), (246, -545)],
    [(182, -285), (205, -292), (236, -300), (262, -320), (250, -300), (212, -240), (202, -200), (198, -240)],
    [(320, -165), (300, -120), (300, -100), (316, -112), (342, -150)], [(255, -290), (300, -285), (292, -200), (285, -180), (297, -250)],
    [(196, -152), (203, -150), (228, -147), (236, -157), (256, -156), (254, -118), (205, -116)], [(98, 755), (62, 772), (30, 768), (-5, 748), (-42, 715), (-34, 695), (-10, 725), (30, 765), (70, 745)])]
LAWNS = [sh.make_valid(Polygon(p)) for p in (
    [(-27, -56), (2, -50), (22, -150), (-30, -152), (-38, -90)], [(24, -28), (90, -20), (94, -60), (90, -134), (36, -136)], [(-40, 100), (45, 40), (45, 100), (100, 290), (-42, 280)],
    [(13, -160), (45, -160), (42, -205), (28, -252), (5, -255), (-8, -205)], [(-72, 640), (-20, 640), (12, 600), (-20, 540), (-105, 560), (-108, 612), (-90, 640)],
    [(300, -100), (420, -60), (440, -290), (390, -300), (360, -300)], [(304, -220), (330, -224), (352, -240), (350, -275), (330, -292), (314, -282)],
    [(318, -72), (380, 30), (404, 24), (366, -58), (344, -92)], [(200, -170), (300, -170), (308, -292), (240, -300), (200, -240)], [(166, -290), (250, -290), (250, -400), (170, -400)],
    [(58, -533), (217, -520), (232, -660), (60, -652)], [(118, -678), (178, -670), (232, -790), (150, -826)], [(-206, -405), (-140, -405), (-140, -472), (-206, -472)],
    [(-292, -262), (-272, -230), (-252, -240), (-272, -282)], [(-210, -10), (-130, -8), (-130, -50), (-205, -56)])]


def areas(g):
    """Polygons of any geometry, valid and on the 1 mm grid."""
    if g.is_empty:
        return Polygon()
    return sh.union_all([q for q in sh.get_parts(sh.get_parts(sh.make_valid(g))) if q.geom_type == 'Polygon' and q.area > 1e-4] or [Polygon()], grid_size=.001)


def coarse(g, lod):
    return sh.union_all([q for q in sh.get_parts(g) if q.area > 60] or [Polygon()]) if lod == 2 else g


def smoothnoise(x, y, scale, seed=0):
    """Hashed value noise in 0..1."""
    u, v = np.asarray(x)/scale+seed*17.3, np.asarray(y)/scale+seed*9.7
    i, j = np.floor(u), np.floor(v)
    u, v = u-i, v-j
    u, v = u*u*(3-2*u), v*v*(3-2*v)
    f = lambda a, b: np.modf(np.abs(np.sin(a*127.1+b*311.7+seed*74.7)*43758.5453))[0]
    return (f(i, j)*(1-u)+f(i+1, j)*u)*(1-v)+(f(i, j+1)*(1-u)+f(i+1, j+1)*u)*v


def blobs(region, n, r0, r1, seed):
    """Irregular natural patches scattered in a region."""
    rng = np.random.default_rng(seed)
    x0, y0, x1, y1 = region.bounds
    sh.prepare(region)
    out = []
    while len(out) < n:
        x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
        if region.contains(Point(x, y)):
            r, ph = rng.uniform(r0, r1), rng.uniform(0, 6.28, 3)
            out.append(Polygon([(x+r*(1+.28*sin(2*t+ph[0])+.16*sin(3*t+ph[1])+.08*sin(5*t+ph[2]))*cos(t)*1.3, y+r*(1+.28*sin(2*t+ph[0])+.16*sin(3*t+ph[1]))*sin(t)) for t in np.linspace(0, 2*pi, 23)[:-1]]).buffer(0))
    return sh.union_all(out)


def wiggle(g, amp, scale, seed):
    """Push an outline about by smooth noise, so natural edges are never ruled lines."""
    def move(p):
        n = [smoothnoise(p[:, 0], p[:, 1], scale, seed+k)-.5+.45*(smoothnoise(p[:, 0], p[:, 1], scale/3.3, seed+k+2)-.5) for k in (0, 1)]
        return p+2*amp*np.c_[n[0], n[1]]
    return areas(sh.transform(sh.segmentize(sh.make_valid(g), scale/4), move))


# Different soils meet in one shared earth colour and return to their own over `width` metres on either side.
EARTH = np.array([92., 84, 49])
MEAN = {'grass': (94, 121, 51), 'forest_floor': (104, 84, 63), 'laterite': (150, 84, 58)}      # average texture colours


def wild(x, y):
    """Canopy green of the land beyond the campus, shared by the outer tiles and the backdrop."""
    a = (smoothnoise(x, y, 150, 1)*.7+smoothnoise(x, y, 45, 6)*.3)[..., None]
    return np.array([92, 120, 70])*(1-a)+np.array([136, 158, 96])*a


def yards():
    """Paving laid by the hostel pieces, by material, so no grass or shrub grows through it."""
    out = {}
    try:
        import build
        build.load()
        for mat, pts in sys.modules['hostels'].paths():
            out.setdefault(mat, []).append(sh.make_valid(Polygon([q[:2] for q in pts])))
    except Exception as e:                           # their module may be mid-edit; the ground must still build
        print('  !! hostel paths skipped:', repr(e))
    return {k: sh.union_all(v) for k, v in out.items()}


def sports():
    """Outlines of the playing surfaces, for the map and for the kinds of ground."""
    track = LineString([(-0, -42.2), (0, 42.2)]).buffer(46.2, quad_segs=16)
    inner = LineString([(0, -42.2), (0, 42.2)]).buffer(36.5, quad_segs=16)
    turn = lambda g: sh.affinity.translate(sh.affinity.rotate(g, place.PARK_DEG, origin=(0, 0)), 90, -392)
    B = place.B
    return {'running track': turn(track.difference(inner).union(track.difference(box(-60, -57.5, 60, 57.5)))), 'football': turn(inner.intersection(box(-60, -57.5, 60, 57.5))),
            'hockey': B['Sports Park hockey']['poly'], 'cricket': B['Sports Park cricket']['poly'], 'courts': B['Sports Park courts']['poly'].union(B['Older courts']['poly'])}


def covers():
    """Land cover, top layer first: (name, material, tint, variation, kind, geometry, lods); and the soil edges to soften."""
    P, ink, B = roads.paving(), roads.paint(), place.B
    site = box(E0, N0, E1, N1)
    solid = {k: b['poly'] for k, b in B.items() if b['floors'] > 0 and not k.startswith('Gate')}
    solid['Gate 2'] = B['Gate 2']['poly']
    walls = sh.union_all(list(solid.values()))
    net, asphalt = roads.network(), P['asphalt']
    kerbed = sh.union_all([r['line'].buffer(r['w']/2+2.5, cap_style='flat') for r in net if r['kerb']])
    out = []

    def add(name, mat, tint, var, kind, geo, lods=(0, 1, 2)):
        geo = areas(geo)
        if not geo.is_empty:
            out.append((name, mat, rgb(tint), var, K[kind], geo, lods))
    # AB1's parking forecourt, confirmed by the owner's photo; its outer edge is an estimate
    park = Polygon([(-67, 642), (-63, 628), (-60.8, 626.6), (-88.5, 600.3), (-100, 612), (-103, 633), (-92, 647), (-80, 652.5), (-76, 650)]).difference(walls)
    a, d = np.array([-66.5, 624.]), np.array([-22., -21.])/30.4
    n = np.array([d[1], -d[0]])
    bays = sh.union_all([LineString([a+d*s+n*1.2, a+d*s+n*6.]).buffer(.05, cap_style='flat') for s in np.arange(1.5, 29, 2.6)])
    add('tree pits', 'laterite', 'c8d8c8', .2, 'laterite', sh.union_all([Point(q).buffer(.95, quad_segs=4) for q in place.TREE_PITS]), (0, 1))
    add('parking bays', 'paint', 'e9e6da', .12, 'asphalt', bays.intersection(park), (0,))
    # paint and roads
    add('white', 'paint', 'e9e6da', .10, 'asphalt', ink['white'], (0,))
    add('zebra', 'paint', 'eeebe2', .08, 'asphalt', ink['zebra'].union(ink['hump']), (0, 1))
    add('patch', 'concrete', '9c968b', .3, 'asphalt', ink['patch'], (0, 1))
    add('crack', 'asphalt', '5c5855', .3, 'asphalt', ink['crack'], (0,))
    add('worn asphalt', 'concrete', '55514f', .34, 'asphalt', asphalt.intersection(roads.worn_road(.3)).difference(asphalt.difference(asphalt.buffer(-.36))))
    add('dust', 'asphalt', 'e3cbb0', .10, 'asphalt', asphalt.difference(asphalt.buffer(-.5)).difference(kerbed), (0,))
    add('gutter', 'laterite', 'a0eaf4', .22, 'asphalt', asphalt.difference(asphalt.buffer(-.36)).intersection(kerbed), (0,))         # soil gathers against the kerb
    quiet = sh.union_all([r['line'].buffer(r['w']/2) for r in net if r['cls'] == 'lane'])
    add('old asphalt', 'asphalt', 'efe6da', .16, 'asphalt', asphalt.intersection(quiet), (0, 1))
    add('asphalt', 'asphalt', 'ffffff', .12, 'asphalt', asphalt)
    add('amphitheatre', 'paver_red', 'ecdcd2', .12, 'paver', place.PIT)
    # footpaths
    hostel = next(r['line'] for r in net if r['name'] == 'Hostel road')
    bands = sh.union_all([sh.ops.substring(hostel, s, s+1.2).buffer(6.5, cap_style='flat') for s in np.arange(0, hostel.length, 2.4)])
    add('stripe dark', 'paver_grey', '4c4d50', .10, 'paver', P['stripe'].intersection(bands), (0, 1))
    add('stripe', 'paver_grey', 'f6ecd4', .08, 'paver', P['stripe'])
    add('red path', 'paver_red', 'f4ece8', .12, 'paver', P['paver_red'])
    add('worn path', 'paver_grey', 'ccd3bd', .22, 'paver', P['worn'])
    add('concrete path', 'concrete', 'a89c8c', .22, 'paver', P['concrete'], (0, 1))
    add('grey path', 'paver_grey', 'eee9e0', .10, 'paver', P['paver_grey'], (0, 1))
    add('cobble', 'cobble', 'f2ebdf', .08, 'paver', P['cobble'], (0, 1))
    add('temple run', 'paver_grey', 'efd2c6', .14, 'paver', P['paver_temple'])
    add('track road', 'laterite', 'd2f2ea', .14, 'laterite', P['laterite'].buffer(.4))
    # under and round the buildings
    compound = Polygon([(-250, -243), (-203, -254), (-203, -262), (-222, -300), (-262, -284), (-266, -272)]).difference(asphalt.buffer(.8))
    add('temple lawn', 'grass', 'dcecc6', .10, 'lawn_short', compound.difference(Point(-235, -273).buffer(9.5)))
    add('channel', 'concrete', 'a9b2ad', .12, 'stone', place.TRENCH.union(place.POOL.buffer(8.5)))
    add('garden beds', 'forest_floor', 'd8cbb8', .2, 'laterite', sh.union_all([place.garden_box(2.4, 79.6, 5.6*k, 9.6*k) for k in (1, -1)]), (0, 1))
    add('gate mouth', 'asphalt', 'ffffff', .12, 'asphalt', sh.union_all([place.garden_box(-8.9, -4.5, 9.5, -9.5), place.garden_box(-20, -15.1, 6.5, -6.5)]))
    add('floor', 'concrete', '99937f', .14, 'building', walls.buffer(-.05))
    big = sh.union_all([p for k, p in solid.items() if p.area > 60])
    add('ab1 parking', 'asphalt', 'efe8dc', .14, 'asphalt', park)
    add('apron', 'concrete', 'b7b1a2', .16, 'paver', big.buffer(1., join_style='mitre', mitre_limit=2).difference(walls), (0, 1))
    disc = lambda r: Point(0, 0).buffer(r, quad_segs=32)
    inner = roads.RING_R-roads.RING_W/2
    add('plaza bed', 'plaza_stone', 'f2ead8', .05, 'stone', disc(place.PLAZA_R))
    add('plaza skirt', 'paver_red', 'c98f88', .10, 'paver', disc(inner+.05).difference(disc(place.PLAZA_R)), (0, 1))
    # sports pads: plain paving under the surfaces the sports modeller lays; the kinds stay for footsteps and grass
    S = sports()
    for name, kind in (('running track', 'track'), ('football', 'turf'), ('hockey', 'turf')):
        add(name, 'paver_grey', 'd6d8d6', .12, kind, S[name], (0, 1))
    add('cricket square', 'grass', 'dcd6a8', .16, 'laterite', Point(-26, -528).buffer(14), (0, 1))
    add('cricket', 'grass', 'e2eec4', .10, 'lawn_short', S['cricket'])
    add('park apron', 'paver_grey', 'd6d8d6', .12, 'paver', sh.union_all([B[k]['poly'] for k in ('Sports Park track', 'Sports Park stand', 'Sports Park hockey', 'Sports Park courts', 'Older courts')]))
    bays = [b['poly'] for k, b in B.items() if k.startswith('Annex 408597') and 55 < b['poly'].centroid.x < 195 and -263 < b['poly'].centroid.y < -165]
    add('bay paving', 'paver_grey', 'e6e2d8', .14, 'paver', sh.union_all(bays).buffer(2.5, join_style='mitre', mitre_limit=2).buffer(2.2).buffer(-2.2).difference(asphalt), (0, 1))
    strip = lambda *q: Polygon([place.park(*w) for w in q])
    add('park walk', 'paver_grey', 'd6d8d6', .12, 'paver', strip((95, -80), (95, 52), (90, 52), (90, 60), (104, 60), (104, 52), (101, 52), (101, -80)).union(strip((-112, 7.1), (-112, 12.1), (-93, 12.1), (-93, 7.1))).difference(asphalt))      # the last strip leads to the north gate
    add('park lawn', 'grass', 'e4f4c8', .10, 'lawn_short', strip((-104, 13), (-104, 28), (-94, 28), (-94, 13)).difference(asphalt), (0, 1))
    # forecourts
    poly = lambda *p: Polygon(p).buffer(0)
    add('ab plaza', 'paver_red', 'f2e4d8', .10, 'paver', poly((-67, 399), (-12, 403), (-12, 421), (-28, 440), (-26, 476), (-18, 486), (6, 500), (10, 506), (5, 510), (-62, 485), (-74, 489), (-72, 478), (-60, 462)))
    add('chemical court', 'paver_grey', 'd9d8d2', .12, 'paver', box(-66, 377, -44, 400))
    add('library bay', 'asphalt', 'f2ece2', .16, 'asphalt', poly((7, 412), (20, 412), (25, 458), (14, 459), (8, 450)), (0, 1))
    add('ab1 front', 'paver_red', 'f4e8e0', .10, 'paver', poly((-67, 642), (-76, 650), (-70, 655), (-50, 659.5), (-42, 653), (-44, 628), (-60, 626)))
    add('ab1 walk', 'paver_red', 'ecdcd4', .10, 'paver', LineString([(-52, 612), (-40.5, 542)]).buffer(1.6, cap_style='flat'), (0, 1))
    add('ab5 court', 'asphalt', 'efe8dc', .14, 'asphalt', Point(-17, 668).buffer(9.5))
    add('fc1 lawn strip', 'grass', 'e4f4c8', .10, 'lawn_short', Polygon([(r*cos(a), r*sin(a)) for r, a in [(39, t) for t in np.linspace(-.3, .92, 12)]+[(44.5, t) for t in np.linspace(.92, -.3, 12)]]), (0, 1))
    add('fc1 forecourt', 'paver_red', 'f2dcd2', .10, 'paver', poly((44, -15), (57, -13), (58, -7), (45, 46.5), (36, 42), (33, 33), (44, 8)))
    add('fc1 south', 'paver_red', 'eeddd4', .10, 'paver', poly((56, -13.5), (112, -2.5), (115, 6), (56, -7)))
    add('gate 2 strip', 'paver_red', 'e8c8bc', .12, 'paver', poly((-27, 33), (-6, 37), (-9.5, 56), (-22, 56)), (0, 1))
    add('plot', 'laterite', 'bef6ee', .12, 'laterite', poly((-97, 12), (-62, 9), (-44, 22), (-56, 62), (-98, 84), (-101, 40)))
    add('techshop court', 'cobble', 'e6e3dc', .10, 'paver', place.YARDS['Tech Shop court'][0].buffer(1.2).union(poly((32, -243), (54.5, -226), (57.5, -243), (52, -242), (46, -245))))
    add('techshop rear', 'paver_grey', 'eee6d8', .10, 'paver', place.YARDS['Tech Shop rear'][0].union(LineString([(13.4, -263), (46.1, -245.6)]).buffer(2.5, single_sided=True)).union(poly((27.9, -290.4), (6.5, -267), (8, -299), (24, -304), (36, -299))).difference(asphalt), (0, 1))
    add('techshop side', 'concrete', 'b3aea2', .14, 'paver', poly((60.6, -273), (27.9, -290.4), (31, -299), (52, -290), (70, -280), (71, -271)).difference(asphalt), (0, 1))
    add('workshop yard', 'concrete', 'b3a998', .18, 'paver', poly((-46, 298), (44, 300), (43, 398), (-48, 396)))
    add('fc2 deck', 'paver_grey', 'efe6da', .10, 'paver', poly((364, -172), (361, -165), (347, -153), (341, -152), (306, -181), (320, -196), (318, -222), (364, -226), (369, -205)).difference(place.BANK.buffer(.6)))
    add('cut bank', 'laterite', 'e4ece2', .24, 'laterite', place.BANK_FACE.buffer(.9, single_sided=True).union(place.BANK_FACE.buffer(-.4, single_sided=True)), (0, 1, 2))
    add('amphitheatre rim', 'concrete', 'b7b1a2', .16, 'paver', place.PIT.buffer(1.1, quad_segs=2))
    for mat, g in yards().items():
        add('yard '+mat, mat, 'b7b1a2' if mat == 'concrete' else 'eee6da', .12, 'paver', g, (0, 1))
    for k, (g, _, surface) in place.YARDS.items():
        if surface not in ('earth', 'lawn'):
            mat, tint = {'floor': ('concrete', '99937f'), 'paver': ('paver_grey', 'eee6da'), 'concrete': ('concrete', 'c4beb0')}[surface]
            add('yard '+k, mat, tint, .14, 'building' if surface == 'floor' else 'paver', g, (0, 1, 2) if g.area > 300 else (0, 1))
    ridge = sh.union_all([solid[k] for k in ('14th Block', '15th Block', '16th Block', '17th Block', 'Block 18', 'Block 19', 'Block 20', 'Block 22', 'Block 21 N', 'Block 21 S', '9th Block', '10th Block', 'Block 13')])
    add('hostel apron', 'paver_grey', 'e8e0d4', .12, 'paver', ridge.buffer(3.4, join_style='mitre', mitre_limit=2), (0, 1))
    add('gate 3 plot', 'asphalt', 'efe8dc', .14, 'asphalt', poly((-214, -8), (-203, -10), (-206, -55), (-216, -58)))
    add('ab5 parking', 'asphalt', 'efe8dc', .14, 'asphalt', poly((48, 772), (88, 766), (96, 725), (86, 728), (66, 752), (50, 764)))
    add('garden', 'grass', 'd9ebc4', .10, 'lawn_short', B['Temple garden']['poly'])
    # beside the Block 14 garden (owner's photo): gravelly shoulder, strip of grass, ditch, cut bank with a lawn on top
    add('ditch', 'laterite', 'd6e6da', .24, 'laterite', place.DITCH.buffer(.62).union(place.DITCH_FACE.buffer(.7, single_sided=True)), (0, 1))
    shoulder = roads.garden_side(1.2)
    add('gravel', 'laterite', 'e6e4de', .3, 'laterite', shoulder.intersection(wiggle(asphalt.buffer(.72), .22, 2.2, 31)), (0, 1))
    add('shoulder', 'grass', 'e2ecbc', .16, 'lawn_short', shoulder, (0, 1))
    add('garden lawn', 'grass', 'dff0c0', .12, 'lawn_short', place._shelf.union(place.DITCH_FACE.buffer(4.5, single_sided=True)), (0, 1, 2))
    # soft ground
    verge = asphalt.buffer(.75).difference(kerbed)
    verge = sh.union_all([verge, blobs(verge, 420, .7, 1.5, 5).intersection(asphalt.buffer(2.1))]).difference(kerbed)
    beyond = site.difference(FENCE.buffer(4))
    houses = Polygon([(-240, -70), (-40, -60), (-14, -150), (0, -285), (-60, -285), (-140, -262), (-155, -340), (-70, -345), (-120, -500), (-200, -560), (-285, -500), (-285, -260)])
    waste = Polygon([(-255, 380), (-172, 385), (-164, 300), (-172, 240), (-240, 230), (-250, 300)])
    oval = place.B['Sports Park cricket']['poly']
    woods = sh.union_all([place.BANK, wiggle(sh.union_all(WOODS), 4, 24, 20), wiggle(beyond.intersection(FENCE.buffer(36)), 15, 48, 30),
                          blobs(beyond.difference(FENCE.buffer(40)), 46, 5, 17, 17)])
    bare = sh.union_all([blobs(houses, 40, 1.3, 3.6, 11), blobs(waste, 12, 4, 9, 12), blobs(FENCE, 80, .9, 2.4, 13), blobs(oval.buffer(12).difference(oval), 16, 1.5, 4, 14)]).difference(woods)
    court = sh.offset_curve(LineString([(27.7, 740.9), (69.8, 687.9)]), -5.5)          # worn path along the north-east side of AB5's courtyard
    soil = areas(sh.union_all([*(wiggle(g, .8, 7, 60) for g, _, s in place.YARDS.values() if s == 'earth'), verge, bare, wiggle(court.buffer(2.3), .7, 9, 40)]))
    far = areas(beyond.difference(woods))
    lawns = wiggle(sh.union_all(LAWNS), 1.5, 14, 50)
    edges = [(areas(g).simplify(.15).boundary.difference(site.boundary.buffer(.5)), w) for g, w in ((soil, 1.3), (woods, 3.2), (far, 11.))]
    rims = areas(sh.union_all([g.buffer(w, quad_segs=2).simplify(.12*w) for g, w in edges]))
    for name, mat, tint, var, kind, geo in (('soil', 'laterite', 'bcf6f0', .16, 'laterite', soil), ('woods', 'forest_floor', 'f6f2e6', .18, 'forest', woods), ('wild', 'grass', 'ffffff', .10, 'forest', far),
                                            ('lawn', 'grass', 'f0f8e0', .14, 'lawn_short', lawns), ('grass', 'grass', 'f2f2dc', .18, 'grass', site)):
        add(name+' rim', mat, tint, var, kind, geo.intersection(rims), (0, 1))
        add(name, mat, tint, var, kind, geo, (0, 1) if name == 'soil' else (0, 1, 2))
    return out, [(sh.segmentize(g, 40), w) for g, w in edges]


# --- adaptive mesh -----------------------------------------------------------------------------
def tolerance(p, lod):
    """Allowed height error at p: fine on roads and by buildings, loose in the woods outside the fence."""
    near = sh.contains_xy(_near_built(), p[:, 0], p[:, 1])
    play = sh.contains_xy(_play(), p[:, 0], p[:, 1])
    t = np.where(near, .055, np.where(play, .14, .45))
    return t*(1, 4, 12)[lod]


@lru_cache(maxsize=1)
def _play():
    g = FENCE.buffer(3)
    sh.prepare(g)
    return g


@lru_cache(maxsize=1)
def _near_built():
    g = sh.union_all([r['line'].buffer(roads.level_half(r)+.3, quad_segs=2) for r in roads.network()]).intersection(FENCE.buffer(45)).simplify(.3)
    sh.prepare(g)
    return g


@lru_cache(maxsize=1)
def skeleton():
    """Points the mesh must have: pad rims and the edges of every road bed."""
    rows, fence = [], FENCE.buffer(45)
    sh.prepare(fence)
    for (k, b), pad in zip(place.B.items(), place._pads):
        rim = (b['poly'] if k == 'AB5' else pad).buffer(1.4, quad_segs=1).simplify(.12).segmentize(11)
        c = sh.get_coordinates(rim)
        rows.append(np.c_[c, np.full(len(c), 2 if b['poly'].area > 100 else 1)])
    for r in roads.network():
        h, q = roads.level_half(r), r['q']
        s = r['line'].length
        n = max(2, int(s/(7.5 if r['cls'] != 'town' else 11))+1)
        at = np.linspace(0, s, n)
        a = sh.get_coordinates(sh.line_interpolate_point(r['line'], np.maximum(at-.6, 0)))
        b = sh.get_coordinates(sh.line_interpolate_point(r['line'], np.minimum(at+.6, s)))
        d = (b-a)/np.maximum(np.hypot(*(b-a).T), 1e-6)[:, None]
        m = (a+b)/2
        off = np.c_[-d[:, 1], d[:, 0]]*h
        level = np.where(np.arange(n) % 2 == 0, 1, 0)
        rows += [np.c_[m+off, level], np.c_[m-off, level]]
    for d in (-.95, -.35, .1):
        c = sh.get_coordinates(sh.segmentize(sh.offset_curve(place.DITCH, d), 3))
        rows.append(np.c_[c, np.ones(len(c))])
    for k in place._level:
        c = sh.get_coordinates(place.YARDS[k][0].buffer(1.4, quad_segs=1).segmentize(6))
        rows.append(np.c_[c, np.full(len(c), 2)])
    t = np.linspace(0, 2*pi, 41)[:-1]
    for r in (place.PLAZA_R-.02, place.PLAZA_R+.35, place.RING_OUT):
        rows.append(np.c_[r*np.cos(t), r*np.sin(t), np.full(40, 2)])
    p = np.concatenate(rows)
    inside = sh.contains_xy(fence, p[:, 0], p[:, 1])
    return p[inside | (p[:, 2] > 0)]


def border(a, b, axis, at, lod=0):
    """Shared points along one tile edge, thinned from a 1 m profile."""
    s = np.arange(a, b+.5, 1.)
    p = np.c_[np.full(len(s), at), s] if axis else np.c_[s, np.full(len(s), at)]
    z = place.grounds(p)
    tol = tolerance(p, 0)*.8
    keep = {0, len(s)-1}
    todo = [(0, len(s)-1)]
    while todo:
        i, j = todo.pop()
        if j-i < 2:
            continue
        k = np.arange(i+1, j)
        err = np.abs(z[i]+(z[j]-z[i])*(k-i)/(j-i)-z[k])/tol[k]
        m = i+1+int(err.argmax())
        if err.max() > 1 or j-i > 41:
            if err.max() <= 1:
                m = (i+j)//2
            keep.add(m); todo += [(i, m), (m, j)]
    p = p[sorted(keep)]
    line = LineString([p[0], p[-1]])               # both sides of every sharp drop that crosses this edge
    q = [np.round(sh.get_coordinates(sh.intersection(line, g)), 3) for c in place.CUTS if c.distance(line) < .1 for g in pair(c)]
    if q:
        p = np.unique(np.concatenate([p, *q]), axis=0)
    return p[np.argsort(p[:, axis])]


def triangulate(p):
    """Delaunay triangles (indices, anticlockwise) of points inside one tile."""
    t = sh.get_parts(sh.delaunay_triangles(sh.multipoints(p)))
    c = sh.get_coordinates(t).reshape(-1, 4, 2)[:, :3]
    key = lambda q: np.rint(q[..., 0]*1000).astype('i8')*10000000+np.rint(q[..., 1]*1000).astype('i8')
    ids = key(p)
    order = np.argsort(ids)
    ix = order[np.searchsorted(ids[order], key(c))]
    area = (c[:, 1, 0]-c[:, 0, 0])*(c[:, 2, 1]-c[:, 0, 1])-(c[:, 1, 1]-c[:, 0, 1])*(c[:, 2, 0]-c[:, 0, 0])
    ix[area < 0] = ix[area < 0][:, ::-1]
    return ix[np.abs(area) > 1e-5]


def pair(c):
    """The two lines 3 cm on either side of a drop."""
    return sh.get_parts(sh.boundary(sh.buffer(c, .03, cap_style='flat', join_style='mitre')))


def straight(c):
    return len(sh.get_coordinates(c)) < 12


@lru_cache(maxsize=1)
def pit_edge():
    """Two rows of points 6 cm apart along every sharp drop, so the mesh falls straight down there."""
    rows = []
    for c in place.CUTS:
        for g in pair(c):
            if straight(c):                        # both rows get the same stations: a staggered lower row pokes through and dents the ground beside it
                corners = sh.points(sh.get_coordinates(c))
                at = sh.points(sh.get_coordinates(sh.segmentize(c, 2.4)))
                at = at[sh.distance(sh.multipoints(corners), at) > .3]
                rows += [sh.get_coordinates(g), sh.get_coordinates(sh.line_interpolate_point(g, sh.line_locate_point(g, at)))]
            else:
                rows.append(sh.get_coordinates(sh.segmentize(g, 1.)))
    return np.round(np.concatenate(rows), 3)


@lru_cache(maxsize=3)
def face_edge(lod):
    """Rows of points along the drop behind each cut laterite face."""
    rows = []
    for line in place.FACES:
        u = np.linspace(0, line.length, int(line.length/(1., 2., 5.)[lod])+2)
        a, b = (sh.get_coordinates(sh.line_interpolate_point(line, np.clip(u+e, 0, line.length))) for e in (-.3, .3))
        d = (b-a)/np.hypot(*(b-a).T)[:, None]
        m = sh.get_coordinates(sh.line_interpolate_point(line, u))
        rows += [m+np.c_[-d[:, 1], d[:, 0]]*k for k, _ in place.FACE_STEPS]
    return np.round(np.concatenate(rows), 3)


def mesh_tile(c, r, rim, lod):
    x0, y0 = E0+c*SIZE, N0+r*SIZE
    sk = skeleton()
    m = (sk[:, 0] > x0+.8) & (sk[:, 0] < x0+SIZE-.8) & (sk[:, 1] > y0+.8) & (sk[:, 1] < y0+SIZE-.8) & (sk[:, 2] >= lod)
    p = [np.round(sk[m, :2], 3)]
    g = np.arange(3 if lod == 0 else 5, SIZE-1, (6, 12, 24)[lod]) if lod else np.arange(2, SIZE-1, 3.)
    gx, gy = np.meshgrid(x0+g, y0+g)
    cand = np.c_[gx.ravel(), gy.ravel()]
    czs, tol = place.grounds(cand), tolerance(cand, lod)
    pts = np.concatenate([rim]+p)
    q = np.unique(np.floor(pts[len(rim):]/.6).astype(int), axis=0, return_index=True)[1]
    pts = np.concatenate([rim, pts[len(rim):][np.sort(q)]])
    pit = np.concatenate([pit_edge(), face_edge(lod)])
    pit = pit[sh.contains_xy(box(x0, y0, x0+SIZE, y0+SIZE), pit[:, 0], pit[:, 1])]
    if len(pit):
        cuts = sh.union_all([*(c for c in place.CUTS if not straight(c)), *(sh.offset_curve(f, .6) for f in place.FACES)])
        long = sh.union_all([c for c in place.CUTS if straight(c)])          # wider spacing needs a wider empty strip beside it
        away = lambda s: (sh.distance(cuts, sh.points(s)) > .75) & (sh.distance(long, sh.points(s)) > 1.35)
        pts, keep = np.concatenate([rim, pts[len(rim):][away(pts[len(rim):])], np.unique(pit, axis=0)]), away(cand)          # the shared border always stays
        cand, czs, tol = cand[keep], czs[keep], tol[keep]
    z = place.grounds(pts)
    for _ in range(9 if lod == 0 else 6):
        tri = triangulate(pts)
        polys = sh.polygons(pts[tri])
        i, t = sh.STRtree(polys).query(sh.points(cand), predicate='intersects')
        a, b, d = (pts[tri[t, k]] for k in range(3))
        det = (b[:, 0]-a[:, 0])*(d[:, 1]-a[:, 1])-(d[:, 0]-a[:, 0])*(b[:, 1]-a[:, 1])
        u = ((cand[i, 0]-a[:, 0])*(d[:, 1]-a[:, 1])-(d[:, 0]-a[:, 0])*(cand[i, 1]-a[:, 1]))/det
        v = ((b[:, 0]-a[:, 0])*(cand[i, 1]-a[:, 1])-(cand[i, 0]-a[:, 0])*(b[:, 1]-a[:, 1]))/det
        e = np.abs(z[tri[t, 0]]*(1-u-v)+z[tri[t, 1]]*u+z[tri[t, 2]]*v-czs[i])/tol[i]
        bad = e > 1
        if not bad.any():
            break
        order = np.argsort(-e[bad])          # worst candidate of each triangle, kept apart from its neighbours
        first = np.unique(t[bad][order], return_index=True)[1]
        new = np.unique(i[bad][order][first])
        pts, z = np.r_[pts, cand[new]], np.r_[z, czs[new]]
        keep = np.ones(len(cand), bool); keep[new] = False
        cand, czs, tol = cand[keep], czs[keep], tol[keep]
    return pts, z, triangulate(pts)


def interp(pts, z, tri, at, tid):
    a, b, d = (pts[tri[tid, k]] for k in range(3))
    det = (b[:, 0]-a[:, 0])*(d[:, 1]-a[:, 1])-(d[:, 0]-a[:, 0])*(b[:, 1]-a[:, 1])
    u = ((at[:, 0]-a[:, 0])*(d[:, 1]-a[:, 1])-(d[:, 0]-a[:, 0])*(at[:, 1]-a[:, 1]))/det
    v = ((b[:, 0]-a[:, 0])*(at[:, 1]-a[:, 1])-(at[:, 0]-a[:, 0])*(b[:, 1]-a[:, 1]))/det
    return np.c_[1-u-v, u, v]


def cut(pts, tri, layers, tile):
    """Divide the triangles between the land covers. Yields (layer index, corner xy (n,3,2), triangle id)."""
    polys = sh.polygons(pts[tri])
    tree = sh.STRtree(polys)
    left = tile
    for n, layer in enumerate(layers):
        if left.is_empty:
            break
        geo = areas(sh.intersection(layer, left, grid_size=.001))
        if geo.is_empty:
            continue
        left = areas(sh.difference(left, geo, grid_size=.001))
        for part in sh.get_parts(geo):
            sh.prepare(part)
            ids = tree.query(part, predicate='intersects')
            whole = sh.covers(part, polys[ids])
            if whole.any():
                yield n, pts[tri[ids[whole]]], ids[whole]
            ids = ids[~whole]
            if not len(ids):
                continue
            bits, src = sh.get_parts(sh.intersection(polys[ids], part), return_index=True)
            ok = (sh.get_type_id(bits) == 3) & (sh.area(bits) > 2e-5)
            nested = sh.get_type_id(bits) == 7
            if nested.any():
                more, s2 = sh.get_parts(bits[nested], return_index=True)
                bits, src = np.r_[bits[~nested], more], np.r_[src[~nested], src[nested][s2]]
                ok = (sh.get_type_id(bits) == 3) & (sh.area(bits) > 2e-5)
            bits, src = bits[ok], src[ok]
            if not len(bits):
                continue
            t, s = sh.get_parts(sh.constrained_delaunay_triangles(bits), return_index=True)
            q = sh.get_coordinates(t).reshape(-1, 4, 2)[:, :3].copy()
            ar = (q[:, 1, 0]-q[:, 0, 0])*(q[:, 2, 1]-q[:, 0, 1])-(q[:, 1, 1]-q[:, 0, 1])*(q[:, 2, 0]-q[:, 0, 0])
            q[ar < 0] = q[ar < 0][:, ::-1]
            fine = np.abs(ar) > 2e-5
            yield n, q[fine], ids[src[s[fine]]]


def normals(p):
    e = .7
    h = lambda dx, dy: place.grounds(p+[dx, dy], pit=False)
    n = np.c_[(h(-e, 0)-h(e, 0))/(2*e), (h(0, -e)-h(0, e))/(2*e), np.ones(len(p))]
    for g in (place.PIT, *(g for g, _ in place.SUNK)):
        n[sh.contains_xy(g, p[:, 0], p[:, 1])] = 0, 0, 1
    return n/np.linalg.norm(n, axis=1)[:, None]


def dress(xy, z, bary_n, face_n, cover, moss, earth=None):
    """Vertex rows for pack(): position, normal, uv and tinted colour. xy, z are (n, 3) corners per triangle."""
    name, mat, tint, var, kind = cover
    n = len(xy)
    flat = np.einsum('ij,ikj->ik', face_n, bary_n).min(1) < .82
    nor = np.where(flat[:, None, None], face_n[:, None], bary_n)
    x, y = xy[..., 0], xy[..., 1]
    soft = KINDS[kind] in ('grass', 'forest', 'laterite', 'lawn_short')
    wall = (face_n[:, 2] < (.6 if soft else .74)) & (soft or KINDS[kind] == 'paver')       # cut banks show soil, paved edges get a retaining wall
    layer = np.where(wall, LAYER['laterite' if soft else 'stone_wall'], LAYER[mat])
    h = np.hypot(face_n[:, 0], face_n[:, 1])+1e-9
    tx, ty = -face_n[:, 1]/h, face_n[:, 0]/h
    steep = face_n[:, 2] < .8
    u = np.where(steep[:, None], x*tx[:, None]+y*ty[:, None], x)
    v = np.where(steep[:, None], z/h[:, None], y)
    u, v = (a-64*np.round(a.mean(1)/64)[:, None] for a in (u, v))      # every texture repeats at 64 m, packed uvs span 128 m
    fade = 1+var*((smoothnoise(x, y, 31)-.5)*1.1+(smoothnoise(x, y, 8, 3)-.5)*.9)
    col = np.array(tint)[None, None]*fade[..., None]
    if KINDS[kind] in ('asphalt', 'paver'):          # grime and moss in shade
        g = np.clip(moss*(smoothnoise(x, y, 6, 7)*1.3-.15), 0, .55)[..., None]*(.12 if name in ('worn asphalt', 'concrete path') or mat == 'paint' else .35 if mat == 'concrete' else 1)
        col = col*(1-g)+np.array([168, 186, 140])*g
    if KINDS[kind] in ('grass', 'lawn_short'):       # drier, yellower swells
        g = np.clip(smoothnoise(x, y, 44, 5)*1.5-.75, 0, .5)[..., None]
        col = col*(1-g)+np.array([238, 222, 168])*g
    if KINDS[kind] == 'forest':                      # leaf litter with green undergrowth coming through
        if mat == 'forest_floor':
            g = np.clip(smoothnoise(x, y, 23, 9)*1.7-.45, 0, .85)[..., None]
            col = col*(1-g)+np.array([176, 236, 150])*fade[..., None]*g
        else:
            col = wild(x, y)
    if soft:                                         # steep banks wear through to earth
        g = np.clip((.86-bary_n[..., 2])/.2, 0, 1)
        earth = np.maximum(g, 0 if earth is None else earth)
    if earth is not None and mat in MEAN:
        col = col*(1-earth[..., None])+EARTH/MEAN[mat]*255*earth[..., None]
    col = np.where(wall[:, None, None], np.array([168, 240, 214] if soft else [190, 214, 206])*fade[..., None], col)
    rows = np.empty((n*3, 8), 'f4')
    rows[:, 0], rows[:, 1], rows[:, 2] = x.ravel(), y.ravel(), z.ravel()
    rows[:, 3:6] = nor.reshape(-1, 3)
    rows[:, 6], rows[:, 7] = u.ravel(), v.ravel()
    c = np.empty((n*3, 5), 'u1')
    c[:, 0] = np.repeat(layer, 3)
    c[:, 1:4] = np.clip(np.rint(col), 0, 255).reshape(-1, 3)
    c[:, 4] = 255
    return rows, c


_state = {}


def state():
    if not _state:
        _state.update(pickle.loads(CACHE.read_bytes()))
        _state['edges'] = [(sh.STRtree(np.concatenate([sh.get_parts(sh.multilinestrings([sh.linestrings(np.stack([c[:-1], c[1:]], 1))])) for c in (sh.get_coordinates(q) for q in sh.get_parts(g)) if len(c) > 1])), w) for g, w in _state['edges']]
    return _state


def earthy(xy, lod):
    """0..1 closeness of each corner to an edge between soils."""
    p, t = sh.points(xy.reshape(-1, 2)), np.zeros(xy.size//2)
    for tree, width in state()['edges'][1 if lod == 2 else 0:]:
        (i, _), d = tree.query_nearest(p, max_distance=width, return_distance=True, all_matches=False)
        t[i] = np.maximum(t[i], 1-d/width)
    return (t*t*(3-2*t)).reshape(xy.shape[:2])


def tile(job):
    """Build one tile at every lod. Returns manifest entry, physics triangles and raster rows."""
    c, r = job
    st = state()
    x0, y0 = E0+c*SIZE, N0+r*SIZE
    here = box(x0, y0, x0+SIZE, y0+SIZE)
    rim = st['rims'][job]
    info = dict(n=f'g_{c}_{r}', lods=[])
    phys = raster = None
    for lod in range(3):
        pts, z, tri = mesh_tile(c, r, rim, lod)
        nor = normals(pts)
        P = np.c_[pts, z][tri]
        fn = np.cross(P[:, 1]-P[:, 0], P[:, 2]-P[:, 0])
        fn /= np.linalg.norm(fn, axis=1)[:, None]
        names = [cv for cv in st['covers'] if lod in cv[6]]
        layers = []
        for cv in names:
            g = sh.clip_by_rect(cv[5], x0, y0, x0+SIZE, y0+SIZE)
            layers.append(coarse(areas(g.simplify((0, .15, 1.)[lod]) if lod else g), lod))
        rows, cols = [], []
        for n, xy, tid in cut(pts, tri, layers, here):
            cv = names[n]
            w = interp(pts, z, tri, xy.reshape(-1, 2), np.repeat(tid, 3))
            t3 = np.repeat(tid, 3)
            zz = (z[tri[t3]]*w).sum(1).reshape(-1, 3)
            nn = (nor[tri[t3]]*w[..., None]).sum(1)
            nn = (nn/np.linalg.norm(nn, axis=1)[:, None]).reshape(-1, 3, 3)
            shade = sh.contains_xy(st['shade'], xy[..., 0], xy[..., 1])*.8+.12 if cv[4] in (1, 2) else 0.
            a, b = dress(xy, zz, nn, fn[tid], cv[:5], shade, earthy(xy, lod) if cv[1] in MEAN else None)
            rows.append(a); cols.append(b)
        rows, cols = np.concatenate(rows), np.concatenate(cols)
        lo, hi = rows[:, :3].min(0), rows[:, :3].max(0)
        # Short curtains hide pinholes along the tile edges; the outer rim gets deeper ones.
        e = np.concatenate([rows.reshape(-1, 3, 8)[:, [i, (i+1) % 3]] for i in range(3)])
        ec = np.concatenate([cols.reshape(-1, 3, 5)[:, [i, (i+1) % 3]] for i in range(3)])
        for axis, at, out in ((0, x0, c == 0), (0, x0+SIZE, c == NC-1), (1, y0, r == 0), (1, y0+SIZE, r == NR-1)):
            m = np.all(np.abs(e[:, :, axis]-at) < 1e-3, axis=1)
            if m.any():
                a, b = e[m], ec[m]
                low = a.copy(); low[:, :, 2] -= 8. if out else .35
                quad = np.concatenate([a[:, 1], a[:, 0], low[:, 0], a[:, 1], low[:, 0], low[:, 1]], 1).reshape(-1, 8)
                rows = np.r_[rows, quad]
                cols = np.r_[cols, np.concatenate([b[:, 1], b[:, 0], b[:, 0], b[:, 1], b[:, 0], b[:, 1]], 1).reshape(-1, 5)]
        rows[:, 0] -= x0; rows[:, 1] -= y0; rows[:, 2] -= ZLO
        n = len(rows)
        pad = np.zeros((2, 8), 'f4'); pad[0, 1] = pad[1, 0] = SIZE; pad[:, 5] = 1
        v = np.r_[rows, pad].astype('f4')
        p = SimpleNamespace(origin=(x0, y0, ZLO), v={'solid': np.ascontiguousarray(v).tobytes()}, c={'solid': np.r_[cols, np.zeros((2, 5), 'u1')].tobytes()},
                            i={'solid': np.arange(n, dtype='u4').tobytes()})
        f, _, _ = pack(p, OUT/f'g_{c}_{r}.{lod}.mesh')
        info['lods'].append(f)
        if lod == 0:
            info['min'], info['max'] = [round(float(lo[0]), 2), round(float(lo[2]), 2), round(float(-hi[1]), 2)], [round(float(hi[0]), 2), round(float(hi[2]), 2), round(float(-lo[1]), 2)]
            cen = pts[tri].mean(1)
            phys = pts, z, tri[sh.intersects(st['fence'], sh.polygons(pts[tri]))]
            raster = grid_rows(x0, y0, pts, z, tri, names, layers)
    return job, info, phys, raster


def grid_rows(x0, y0, pts, z, tri, names, layers):
    """1 m cells: kind at the cell centre and mesh height."""
    g = np.arange(SIZE)+.5
    gx, gy = np.meshgrid(x0+g, y0+g)
    at = np.c_[gx.ravel(), gy.ravel()]
    i, t = sh.STRtree(sh.polygons(pts[tri])).query(sh.points(at), predicate='intersects')
    h = np.zeros(len(at))
    h[i] = (z[tri[t]]*interp(pts, z, tri, at[i], t)).sum(1)
    kind = np.zeros(len(at), 'u1')
    for cv, geo in zip(names[::-1], layers[::-1]):
        if not geo.is_empty and cv[0] not in ('white', 'zebra'):
            sh.prepare(geo)
            kind[sh.contains_xy(geo, at[:, 0], at[:, 1])] = cv[4]
    return kind.reshape(SIZE, SIZE), np.rint(h*100).astype('<i2').reshape(SIZE, SIZE)


# --- beyond the edge ---------------------------------------------------------------------------
def backdrop(rims):
    """Real relief out to 9.9 km: wooded hills falling east to the valley, the coastal plain and sea to the west."""
    far = json.loads((HERE/'far-relief.json').read_text())
    G, step = np.array(far['z'], float), far['step']

    def relief(p):
        u, v = np.clip((p[:, 0]-far['x0'])/step, 0, G.shape[1]-1.001), np.clip((p[:, 1]-far['y0'])/step, 0, G.shape[0]-1.001)
        c, r = u.astype(int), v.astype(int)
        u, v = u-c, v-r
        u, v = u*u*(3-2*u), v*v*(3-2*v)
        return (G[r, c]*(1-u)+G[r, c+1]*u)*(1-v)+(G[r+1, c]*(1-u)+G[r+1, c+1]*u)*v
    edge = np.concatenate([rims['s'], rims['e'], rims['n'], rims['w']])
    edge = np.unique(np.round(edge, 3), axis=0)
    out = lambda p: np.maximum(np.maximum(E0-p[:, 0], p[:, 0]-E1), np.maximum(N0-p[:, 1], p[:, 1]-N1))
    rings = [edge]
    rng = np.random.default_rng(4)
    for d0, d1, s in ((14, 110, 24), (110, 420, 44), (420, 1200, 100), (1200, 3200, 260), (3200, 9900, 700)):
        x, y = np.arange(E0-d1, E1+d1, s), np.arange(N0-d1, N1+d1, s)
        gx, gy = np.meshgrid(x, y)
        p = np.c_[gx.ravel(), gy.ravel()]+rng.uniform(-.3, .3, (gx.size, 2))*s
        d = out(p)
        rings.append(p[(d > d0) & (d <= d1) & (np.abs(p) < 9890).all(1)])
    p = np.round(np.concatenate(rings), 3)
    d = out(p)
    near = np.c_[np.clip(p[:, 0], E0, E1), np.clip(p[:, 1], N0, N1)]
    zn = place.grounds(near)
    k = np.clip(d/900, 0, 1); k = k*k*(3-2*k)
    z = zn*(1-k)+relief(p)*k
    canopy = np.clip((d-10)/60, 0, 1)*(5+9*smoothnoise(p[:, 0], p[:, 1], 38, 2))*np.clip(1.6-d/2500, .25, 1)
    town = np.clip(smoothnoise(p[:, 0], p[:, 1], 420, 8)*4-2.6, 0, 1)*np.clip(d/200, 0, 1)
    z = z+canopy*(1-town)
    sea = p[:, 0] < -7600+500*np.sin(p[:, 1]/2600)
    z = np.where(sea, -93.5, np.maximum(z, -91))
    tri = triangulate(p)
    cen = p[tri].mean(1)
    tri = tri[out(cen) > .01]
    P = np.c_[p, z]
    f = np.cross(P[tri[:, 1]]-P[tri[:, 0]], P[tri[:, 2]]-P[tri[:, 0]])
    nor = np.zeros((len(p), 3))
    for j in range(3):
        np.add.at(nor, tri[:, j], f)
    nor /= np.linalg.norm(nor, axis=1)[:, None]
    green = wild(p[:, 0], p[:, 1])
    col = green*(1-town[:, None])+np.array([196, 178, 156])*town[:, None]
    col = np.where(sea[:, None], np.array([120, 150, 168]), col)
    out_info = []
    zones = {'near': out(cen[out(cen) > .01]) <= 420, 'far': out(cen[out(cen) > .01]) > 420}
    for name, m in zones.items():
        t = tri[m]
        ix = t.ravel()
        o = p[ix].min(0)
        k = 1 if name == 'near' else .08
        uv = (p[ix]*k).reshape(-1, 3, 2)
        uv = np.clip(uv-64*np.round(uv.mean(1)/64)[:, None], -127, 127).reshape(-1, 2)
        rows = np.c_[p[ix]-o, z[ix]+100, nor[ix], uv].astype('f4')
        lay = np.where(sea[ix], LAYER['paint'], LAYER['grass'])
        cols = np.c_[lay, np.clip(col[ix], 0, 255), np.full(len(ix), 255)].astype('u1')
        q = SimpleNamespace(origin=(float(o[0]), float(o[1]), -100.), v={'solid': rows.tobytes()}, c={'solid': cols.tobytes()}, i={'solid': np.arange(len(ix), dtype='u4').tobytes()})
        f, lo, hi = pack(q, OUT/f'backdrop_{name}.mesh')
        out_info.append(dict(n='backdrop_'+name, min=[round(float(v), 1) for v in lo], max=[round(float(v), 1) for v in hi], lods=[f]))
    return out_info


# --- shared data -------------------------------------------------------------------------------
def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix+'.tmp')
    tmp.write_bytes(text if isinstance(text, bytes) else text.encode('utf8')); os.replace(tmp, path)


def write_physics(parts):
    """Same planes as render lod 0, in the format shared/collision.mjs loads (see CONTRACT.md)."""
    allp, alli, n = [], [], 0
    for pts, z, tri in parts:
        used, ix = np.unique(tri, return_inverse=True)
        allp.append(np.c_[pts, z][used]); alli.append(ix.reshape(-1, 3)+n); n += len(used)
    p, tri = np.concatenate(allp), np.concatenate(alli)
    key = np.rint(p[:, :2]*1000).astype('i8')
    _, first, inv = np.unique(key[:, 0]*10000000+key[:, 1], return_index=True, return_inverse=True)
    p, tri = p[first], inv.reshape(-1)[tri]
    b64 = lambda a: base64.b64encode(a.tobytes()).decode()
    x0, y0, x1, y1 = FENCE.bounds
    text = ('// Generated by world/terrain.py. Ground triangles of render lod 0 inside the playable area, modelling frame (e, n, z up), metres.\n'
            '// vertices: base64 little-endian Float32 e,n,z. triangles: base64 Uint32 indices, anticlockwise from above.\n'
            '// No triangle under a point means it is off the map. fence is the playable outline [[e,n],...] for maps and warnings.\n'
            f"export const vertices='{b64(p.astype('<f4'))}';\nexport const triangles='{b64(tri.astype('<u4'))}';\n"
            f'export const bounds={json.dumps([x0, y0, x1, y1])};\nexport const fence={json.dumps([[float(a), float(b)] for a, b in FENCE.exterior.coords[:-1]], separators=(",", ":"))};\n')
    write(place.ROOT/'shared/ground-data.mjs', text)
    return len(p), len(tri), len(text)


def build_ground(pool):
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True); CACHE.parent.mkdir(exist_ok=True)
    roads.levels(); roads.network.cache_clear(); roads.paving.cache_clear(); roads.paint.cache_clear()
    cov, edges = covers()
    print(f'  land cover {time.time()-t0:.1f}s', flush=True)
    vert = {(c, r): border(N0+r*SIZE, N0+(r+1)*SIZE, 1, E0+c*SIZE) for c in range(NC+1) for r in range(NR)}
    hori = {(c, r): border(E0+c*SIZE, E0+(c+1)*SIZE, 0, N0+r*SIZE) for c in range(NC) for r in range(NR+1)}
    rims = {(c, r): np.unique(np.round(np.concatenate([vert[c, r], vert[c+1, r], hori[c, r], hori[c, r+1]]), 3), axis=0) for c in range(NC) for r in range(NR)}
    shade = sh.union_all(WOODS+[p.buffer(5) for p in [b['poly'] for k, b in place.B.items() if b['floors'] > 1]]).simplify(.5)
    sh.prepare(shade)
    write(CACHE, pickle.dumps(dict(covers=cov, rims=rims, shade=shade, fence=FENCE, edges=edges)))
    jobs = [(c, r) for r in range(NR) for c in range(NC)]
    kinds, high = np.zeros((SIZE*NR, SIZE*NC), 'u1'), np.zeros((SIZE*NR, SIZE*NC), '<i2')
    tiles, phys = [], []
    for (c, r), info, ph, (k, h) in pool.map(tile, jobs, chunksize=3):
        tiles.append(info); phys.append(ph)
        kinds[r*SIZE:(r+1)*SIZE, c*SIZE:(c+1)*SIZE] = k
        high[r*SIZE:(r+1)*SIZE, c*SIZE:(c+1)*SIZE] = h
    print(f'  {len(tiles)} tiles {time.time()-t0:.1f}s', flush=True)
    outer = dict(s=np.concatenate([hori[c, 0] for c in range(NC)]), n=np.concatenate([hori[c, NR] for c in range(NC)]),
                 w=np.concatenate([vert[0, r] for r in range(NR)]), e=np.concatenate([vert[NC, r] for r in range(NR)]))
    back = backdrop(outer)
    data = gzip.compress(kinds.tobytes()+high.tobytes(), 9, mtime=0)
    write(place.ROOT/'public/world/groundmap.bin', data)
    nv, nt, size = write_physics(phys)
    write(place.ROOT/'public/world/ground.json', json.dumps(dict(
        note='Tiles use the piece .mesh format (game frame after its own origin and scale). ranges: distance from the tile box where lod 0, 1, 2 stop showing. Backdrop is always drawn, without shadows.',
        ranges=RANGES, size=SIZE, e0=E0, n0=N0, cols=NC, rows=NR, tiles=tiles, backdrop=back, kinds=KINDS,
        map=dict(f='groundmap.bin', e0=E0, n0=N0, w=SIZE*NC, h=SIZE*NR, cell=1, b=len(data),
                 layout='gzip of w*h uint8 kinds then w*h little-endian int16 heights in cm; row 0 is the south edge, index = floor(e-e0)+w*floor(n-n0), values are taken at cell centres'),
        fence=[[float(a), float(b)] for a, b in FENCE.exterior.coords[:-1]]), separators=(',', ':')))
    t = [sum(i['lods'][k]['t'] for i in tiles) for k in range(3)]
    b = [sum(i['lods'][k]['b'] for i in tiles)/1e6 for k in range(3)]
    print(f'  triangles {t}, MB {[round(v, 2) for v in b]}, backdrop {[i["lods"][0]["t"] for i in back]}, groundmap {len(data)/1e3:.0f} kB')
    print(f'  physics {nv} vertices, {nt} triangles, {size/1e3:.0f} kB; {time.time()-t0:.1f}s', flush=True)


def category(name):
    if name.startswith(('AB', 'NLH', 'KEF', 'Chemical', 'Central Library', 'Library', 'Department', 'Tech Shop', 'Workshop', 'SP Workshop')):
        return 'academic'
    if name.startswith(('Food Court', 'Adithya', 'Annapoorna', 'Sindhi')):
        return 'food'
    if name.startswith('Gate'):
        return 'gate'
    return {'Faculty quarters': 'staff', 'Temple': 'landmark'}.get(name) or ('hostel' if 'Block' in name else 'other')


def build_minimap():
    """Vector layers for the UI map, in the game frame [x, z] = [east, -north]. Draw them in the order of `layers`."""
    xz = lambda ring: [[round(float(a), 1), round(float(-b), 1)] for a, b in ring.coords]
    rings = lambda q: [xz(q.exterior)[:-1]]+[xz(h)[:-1] for h in q.interiors if Polygon(h).area > 30]
    flat = lambda g, tol, least: [rings(q) for q in sh.get_parts(sh.simplify(g, tol)) if q.geom_type == 'Polygon' and q.area > least]
    cover = {c[0]: c[5] for c in state()['covers']}
    pick = lambda *names: sh.union_all([cover[k] for k in names if k in cover])
    net = roads.network()
    line = lambda r: xz(r['line'].simplify(.5))
    p, stops, _ = roads.route()
    doc = dict(
        note='Game frame [x, z] metres, x east, z south. Area layers are lists of polygons, each a list of rings (outer first, then holes; fill evenodd). roads: c class, w width, p centre line. '
             'buildings: n registry name (empty for small annexes), c category, p rings.',
        layers=['fence', 'woods', 'lawns', 'bare', 'paving', 'sports', 'water', 'roads', 'plaza', 'buildings', 'shuttle'],
        bounds=[round(FENCE.bounds[0], 1), round(-FENCE.bounds[3], 1), round(FENCE.bounds[2], 1), round(-FENCE.bounds[1], 1)],
        fence=[[float(a), float(-b)] for a, b in FENCE.exterior.coords[:-1]],
        woods=flat(cover['woods'].buffer(1).intersection(FENCE.buffer(30)), 1.5, 150), lawns=flat(cover['lawn'].intersection(FENCE), 1.2, 120), bare=flat(cover['plot'], .8, 60),
        paving=flat(pick('ab plaza', 'ab1 front', 'ab5 court', 'ab5 parking', 'fc1 forecourt', 'fc1 south', 'techshop court', 'workshop yard', 'fc2 deck', 'gate 2 strip', 'library bay'), .6, 30),
        sports=[dict(k=k, p=flat(g, .5, 30)) for k, g in sports().items()], water=flat(sh.union_all([place.rect(-112, -23, 34, 14, 1), place.POOL.buffer(5.5), place.TRENCH]), .3, 10),
        plaza=dict(r=place.PLAZA_R, ring=roads.RING_R, w=roads.RING_W),
        roads=[dict(c=r['cls'], w=r['w'], p=line(r)) for r in sorted(net, key=lambda r: ('path', 'track', 'lane', 'town', 'main').index(r['cls']))],
        buildings=[dict(n='' if k.startswith('Annex') else k, c=category(k), p=rings(b['poly'].simplify(.4))) for k, b in place.B.items() if b['floors'] > 0]
                  +[dict(n=k, c='gate' if 'hut' in k else 'food' if k not in ('Campus Store', 'Courier Counter', 'Merch store') else 'other', p=rings(g)) for k, (g, _, s) in place.YARDS.items() if s == 'floor'],
        shuttle=[[round(float(a), 1), round(float(-b), 1)] for a, b in LineString(p[:, :2]).simplify(1.).coords])
    text = json.dumps(doc, separators=(',', ':'))
    write(place.ROOT/'public/world/minimap.json', text)
    print(f'  minimap {len(text)/1e3:.0f} kB:', {k: len(doc[k]) for k in doc['layers']})


if __name__ == '__main__':
    t0 = time.time()
    with ProcessPoolExecutor(3) as pool:
        build_ground(pool)
    if '--ground' not in sys.argv:
        import planting
        planting.build(); roads.write_drive(); build_minimap()
    print(f'done in {time.time()-t0:.1f}s')
