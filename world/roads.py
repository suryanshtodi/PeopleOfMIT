"""Road and path network: centrelines, widths, levels, paving polygons, paint and the shuttle route.

Centrelines follow OpenStreetMap (ODbL, 29 Dec 2026 extract), moved only where a corrected building
footprint needs the room. `python world/roads.py` rewrites road-levels.json (read by place.ground) and shared/drive.mjs.
Everything here is in the modelling frame: x east, y north, z up, metres.
"""
from functools import lru_cache
from math import atan2, ceil, cos, hypot, pi, radians, sin
from pathlib import Path
import json, os, sys
os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')        # many small solves: threads only fight each other
import numpy as np
import shapely as sh
import shapely.affinity, shapely.ops
from shapely.geometry import LineString, MultiLineString, Point, Polygon, box
sys.path.insert(0, str(Path(__file__).resolve().parent))
import place

RING_R, RING_W = 35.5, 8.2
RED, GREY, STRIPE = 'paver_red', 'paver_grey', 'stripe'
ROADS = []


def road(name, cls, w, pts, left=None, right=None, kerb=None, paint='', mat='asphalt', free=False):
    """left/right: footpath (width, material) seen along the points. kerb: gw, bw, plain or None.
    paint: 'c' dashed centre line, 'e' edge lines. free: allowed to touch footprints (gates, alleys)."""
    ROADS.append(dict(name=name, cls=cls, w=w, pts=[tuple(map(float, p)) for p in pts], left=left, right=right,
                      kerb=kerb, paint=paint, mat=mat, free=free))


ring = [(RING_R*cos(a), RING_R*sin(a)) for a in np.linspace(0, 2*pi, 73)]
road('Plaza ring', 'main', RING_W, ring, kerb='gw', paint='c', free=True)
# Academic avenue, north from Gate 2
road('Academic avenue', 'main', 7, [(-2.9, 35.3), (-17.7, 105.9), (-27.4, 148.7), (-41.8, 211.3), (-55.7, 269.6), (-63.4, 289.1), (-69.7, 303)],
     left=(2.0, RED), right=(1.8, RED), kerb='gw', paint='ce')
road('West avenue', 'main', 6.4, [(-69.7, 303), (-102.2, 380.5), (-121.1, 428.7), (-121.9, 490.8), (-122, 496.5), (-119.5, 558.1), (-136, 609.8), (-145.2, 622)],
     right=(1.8, RED), kerb='gw', paint='ce')
road('Gate 1 road', 'main', 7, [(-213.5, 616), (-180.9, 619.2), (-145.2, 622), (-105.7, 633.2), (-83.6, 653.2), (-68.3, 660.9), (-49.9, 663.3), (-34.8, 658.6), (-20.5, 644.3), (-8.3, 631.9), (4.5, 623.5), (13.5, 616), (17.2, 604)],
     left=(1.8, RED), right=(2.0, RED), kerb='gw', paint='ce', free=True)
road('AB1 east road', 'lane', 4.8, [(17.2, 604), (17.2, 597), (13.5, 581), (6.3, 569.5), (2.2, 561.8), (.5, 556.8), (.6, 548), (7.2, 529), (11.5, 516)],   # 4.7 m pinch between AB1 and AB2
     left=(1.4, RED), kerb='gw', free=True)
road('Library road', 'main', 6.4, [(11.5, 516), (18.6, 505), (22.4, 492), (26.2, 460.7), (21, 414.5), (14.3, 405.6), (-10, 403.4), (-49.3, 400.6), (-63.1, 399.5), (-70.5, 393), (-73.5, 385), (-71.8, 338.3), (-69.7, 303)],
     left=(1.6, RED), right=(1.8, RED), kerb='gw', paint='ce')
road('AB4 link', 'lane', 5, [(-119.5, 558.1), (-87.1, 530.9), (-79.4, 503.8), (-75.6, 491), (-62, 480.5)], right=(1.5, RED), kerb='gw')
road('AB4 west link', 'lane', 5, [(-75.6, 491), (-90, 489.5), (-121.9, 490.8)], kerb='gw')
road('KEF road', 'lane', 5.4, [(11.5, 516), (40, 519), (55, 517.6), (59, 500), (61, 481), (68, 479), (95, 481.5), (125.3, 486), (126.5, 495), (124.9, 539.5), (123.9, 563), (120.8, 611), (111.2, 653.5), (109.6, 668.7), (99.7, 729.6), (91.3, 780.1), (87.6, 813.1)],
     right=(1.5, GREY), kerb='gw')
road('AB5 drive', 'lane', 5, [(91.3, 777), (62, 779), (24.8, 773), (-10, 750), (-34.6, 733.4), (-49.5, 718), (-44, 703), (-30, 686), (-14, 672)], kerb='gw')
road('Block 13 lane', 'lane', 4.6, [(-27.4, 148.7), (0, 154.7), (34, 162.5)], left=(1.3, GREY), kerb='plain')
road('West road', 'main', 7, [(-35.3, 3.7), (-59.5, 5.1), (-85.4, 4.6), (-100.6, 0.5), (-117.6, -2.4), (-141.1, -1.2), (-162.6, -0.6), (-196.6, -4.4), (-208.7, -1.8), (-218.4, 0.2), (-244.9, 9.5), (-279.2, 36), (-303.3, 54.8), (-336, 73.5)],
     right=(1.8, RED), kerb='gw', paint='ce')                  # south side: lawn right up to the kerb
road('M. Visvesvaraya Road', 'town', 8.4, [(-100.6, 0.5), (-101.9, 25.6), (-104.8, 51), (-107.6, 81.9), (-118, 155.1), (-132.2, 190.3), (-143.8, 220.6), (-153.7, 255.7), (-155.3, 284.1), (-155.1, 331.3), (-154.2, 357.2), (-152.9, 399.1), (-152.6, 423.5), (-159.1, 447.1), (-170.7, 491.5), (-183.3, 530.9), (-200, 580.2), (-208.9, 607.4), (-224.9, 643.1), (-236.4, 667.3), (-248.5, 692)],
     left=(1.6, GREY), kerb='bw', paint='ce')
road('Highway west', 'town', 8.6, [(-336, 657.2), (-287.2, 676.8), (-247.9, 692.2), (-226.3, 699.9), (-210.8, 702.8), (-195.6, 703.2), (-180.9, 701.5), (-140.6, 689), (-130.5, 687.6), (-121.3, 687.7), (-111.6, 691.4), (-102.8, 697), (-25.3, 764.2), (1.2, 785.8), (21.2, 797), (45.2, 805.8), (94.7, 813.6), (270.3, 841.5), (300, 846)], paint='ce', kerb='bw')
road('Highway east', 'town', 8.6, [(-336, 666.5), (-290.9, 684.5), (-251.5, 699.8), (-231, 706.7), (-213.4, 711.4), (-196, 713.4), (-183.3, 712.4), (-170.5, 709.6), (-136.3, 700.4), (-126.2, 699.4), (-116.4, 701), (-107.7, 705.7), (-81.4, 728.7), (-27.9, 776.4), (-2.3, 797), (22.3, 809.6), (43.8, 816.6), (72.1, 822), (200, 842)], paint='ce', kerb='bw')
# South from the plaza
road('Hostel road', 'main', 7, [(11.1, -32.8), (14.9, -42), (20.4, -71.4), (24.3, -92.7), (33.2, -132), (35.5, -144.1), (45.2, -180.8), (47.8, -195.8), (53.5, -224), (58.8, -243)],
     left=(1.9, RED), right=(1.9, STRIPE), kerb='gw', paint='ce')
road('Tech Shop road', 'main', 6, [(58.8, -243), (66, -257), (69.5, -265.5), (69, -272.5), (64.5, -278), (47, -287.5), (31, -296), (22, -298.5), (9.5, -292.5), (-20, -290), (-57.8, -292.2)],
     left=(1.4, GREY), right=(1.6, 'cobble'), kerb='bw', paint='ce')
road('Temple road', 'main', 7, [(-57.8, -292.2), (-93.2, -293.7), (-115.6, -288.5), (-146.5, -271.9), (-197.3, -251), (-227.7, -238.5), (-242, -232.2), (-251, -234.5), (-269.6, -271.5), (-273.9, -281), (-284.9, -298.4)],
     left=(1.6, GREY), right=(1.8, RED), kerb='gw', paint='ce', free=True)
road('Workshop road', 'main', 6, [(69.5, -268.5), (80, -270.6), (107.6, -264.8), (150.6, -254.8), (199.7, -243.5)], right=(1.6, GREY), kerb='bw', paint='e')
road('Workshop street west', 'lane', 5.4, [(94, -186), (111, -264)], left=(1.8, 'cobble'), right=(1.8, 'cobble'), kerb='plain')
road('Workshop street east', 'lane', 5.4, [(139, -176.5), (147.5, -216), (150.6, -254.8)], left=(1.6, 'cobble'), right=(1.2, 'cobble'), kerb='plain')
road('Workshop end road', 'lane', 5.6, [(199.7, -243.5), (190, -207), (183, -174)], kerb='gw')
road('Hostel ridge road', 'main', 6.8, [(47.8, -195.8), (93.7, -185.2), (112, -180.5), (133.1, -177.2), (163, -169.6), (180.5, -172), (197.1, -174), (232.3, -166.5), (239.8, -164.5), (254.4, -163.5), (269, -165.5), (282, -176.5), (294.5, -196.4), (303.5, -240), (307.5, -278), (316, -293.5), (324, -297.5), (333.8, -297.2), (346.8, -291), (359, -268), (366.2, -245), (371.2, -208), (367.5, -189), (360.2, -167.5), (322, -118.5), (303.2, -101.5), (302.5, -88), (311.1, -76.6), (323, -76.5), (344.9, -90.5), (365.5, -113.8), (389.8, -151.5), (399, -168), (402.5, -178.8)],
     left=(1.6, RED), right=(1.8, RED), kerb='gw', paint='ce')
road('Block 16 link', 'lane', 6, [(402.5, -178.8), (385, -183.5), (367.8, -189)], kerb='gw')
road('Block 20 road', 'lane', 5.6, [(402.5, -178.8), (405, -212), (402, -248), (397.5, -277), (394.2, -296), (400, -298), (434, -297.6), (440.5, -291), (440.8, -270), (439.6, -205), (436.5, -165), (430.5, -146), (393.5, -85.5), (374, -60.5), (365.5, -55.5)], kerb='gw')
road('Block 19 link', 'lane', 5.2, [(402.5, -178.8), (437, -164.5)], kerb='gw')
road('Block 17 link', 'lane', 5.4, [(333.8, -297.2), (359.7, -308.1), (369.6, -308.5), (394.2, -296)], kerb='gw')
road('Block 18 loop', 'lane', 5.4, [(312.5, -76.6), (319.5, -66), (377, 31.5), (384, 34), (402, 25.5), (404.5, 18), (402, 6), (390.5, -16.7), (367.5, -57), (346.5, -92)], kerb='gw')
road('Block 14 drive', 'lane', 4.8, [(197.1, -174), (203.7, -192), (223, -248.4), (230.5, -287.5), (238, -294.3), (250, -295)], kerb='gw')
road('Block 15 drive', 'lane', 4.8, [(232.3, -166.5), (243.5, -184.6), (256, -204.2), (264, -229), (269.5, -250.4), (272.2, -271.2), (278, -288), (285, -294)], kerb='gw')
road('Sports Park road', 'lane', 5.6, [(107.6, -264.8), (150.8, -377), (198.5, -502.2), (189, -506), (80.3, -553), (71, -567), (54, -622.9)], left=(1.5, GREY), kerb='gw')
road('Block 10 road', 'lane', 5, [(198.5, -502.2), (211.7, -524), (220.5, -531.5), (234.5, -545), (239.5, -551.3), (243, -560), (246, -581.1), (248, -604), (264.3, -636.1), (279.4, -672.8), (284.7, -694.5), (285.5, -710.9), (283.2, -752.2)])
road('Block 14 turning', 'lane', 9.6, [(245, -294.7), (247.5, -294.9), (250, -295)], kerb='gw', free=True)       # both drives end in a turning head
road('Block 15 turning', 'lane', 9.6, [(280.5, -290.8), (282.6, -292.7), (284.5, -294.4)], kerb='gw', free=True)
road('Block 7 lane', 'lane', 4.8, [(35.5, -144.1), (57.2, -140.6), (84.2, -137), (105.2, -134.6), (130.1, -138), (143.5, -159.5)], kerb='plain')
road('Mess lane', 'lane', 4.4, [(105.2, -134.6), (105.7, -124.5), (103.1, -101.1), (95.3, -68.2), (90.5, -40.5), (83, -11.8)])
road('Block 22 road', 'main', 6.2, [(9.5, -292.5), (8.4, -282), (-0.9, -242), (-11, -192.3), (-16.5, -170), (-20.5, -155), (-25.5, -136), (-35, -86.2), (-39, -56.2), (-30.4, -37.9), (-24.5, -26)],
     left=(1.6, GREY), right=(1.6, GREY), kerb='gw', paint='ce')
road('Gate 3 road', 'lane', 6, [(-30.4, -37.9), (-60.1, -44.2), (-75, -48.2), (-88.5, -51.1), (-97.5, -52.3), (-125, -55.7), (-152.7, -58.6), (-185, -61.5), (-217.9, -64.2)], right=(1.4, RED), kerb='gw', free=True)
road('Quarters road', 'lane', 5.6, [(-39, -56.2), (-55.7, -93.3), (-85.1, -148.8), (-102.1, -183.7), (-146.5, -271.9), (-165.8, -309.7), (-190.5, -359.7), (-242.8, -468.7), (-265.7, -514.7)])
road('Garden road', 'lane', 5, [(-97.5, -52.3), (-130.7, -121), (-150.4, -159.3), (-189.7, -237.1), (-197.3, -251)], free=True)
road('Quarters cross road', 'lane', 4.8, [(-150.4, -159.3), (-144.1, -162.9), (-102.1, -183.7), (-63.3, -203), (-44.2, -205.1), (-11, -192.3)])
road('Grove road', 'lane', 4.8, [(-152.7, -58.6), (-174.3, -97.9), (-193.8, -136.5), (-241, -116.3), (-292, -91.5)])
road('Gate 3 lane', 'lane', 5.4, [(-208.7, -1.8), (-217.9, -64.2), (-241, -116.3), (-280.5, -201)], free=True)
road('Gate 4 road', 'lane', 6, [(-273.9, -281), (-253.9, -293.4), (-220.2, -309.9), (-176.3, -330.6)], free=True)
road('Temple lane', 'lane', 4.4, [(-220.2, -309.9), (-205.5, -271), (-197.3, -251)], free=True)
road('Pavilion lane', 'lane', 4.8, [(-165.8, -309.7), (-139.1, -324), (-101.6, -342.5), (-79, -353.5), (-73, -362.1), (-79, -378.9), (-95.7, -408.4), (-118.8, -449.3), (-150.8, -513.4), (-162.9, -537.7), (-183, -578.7)])
road('Quarters lane A', 'lane', 4.4, [(-190.5, -359.7), (-95.7, -408.4)])
road('Quarters lane B', 'lane', 4.4, [(-242.8, -468.7), (-150.8, -513.4)])
road('Gate 5 road', 'town', 7, [(-287.2, -506.8), (-265.7, -514.7), (-231, -543), (-197.5, -570.7), (-186, -579.5)], paint='ce', free=True, kerb='bw')
road('South road out', 'town', 6.2, [(-186, -579.5), (-149.8, -608.5), (-82.5, -634.2), (-19.6, -658.3), (28.2, -680.6), (103.8, -709.8)], paint='e', kerb='bw')
road('South road in', 'town', 6.2, [(101, -721), (24.2, -690.5), (-24.2, -670.4), (-83.9, -646.4), (-153.7, -617.5), (-188, -588), (-197.5, -570.7)], paint='e', kerb='bw')
road('Design loop', 'lane', 5, [(101, -721), (103.8, -709.8), (175.5, -678.5), (223.5, -788.5), (150, -824), (101, -721)])
road('South lane', 'lane', 4, [(28.2, -680.6), (24.2, -690.5), (-7.6, -753.4), (-1.2, -770), (-7.1, -794.9), (20.6, -823.5)])
road('Town road north', 'town', 7.2, [(-581.8, -37.1), (-534.6, -82.1), (-474.1, -120.2), (-428.5, -146.3), (-382.2, -173.6), (-351.6, -195.6), (-327, -223.6), (-315.4, -243.7), (-302.8, -272.8), (-291, -310), (-288.6, -337.1), (-289.8, -356.8), (-297, -401.8), (-299, -414.2), (-296.5, -444.5), (-292, -466.7), (-290, -488), (-287.2, -506.8)], paint='ce', kerb='bw')
road('Town road south', 'town', 6.6, [(-287.2, -506.8), (-305.1, -505.8), (-322.1, -494.9), (-340, -491)], paint='ce', kerb='bw')
road('FC1 road', 'main', 7, [(28.8, -20.7), (42.7, -20), (57, -17.4), (80.5, -11), (98, -7.5), (116.5, -4.6)], left=(2.4, RED), right=(1.6, RED), kerb='gw', paint='ce')
road('Forest lane', 'lane', 5.2, [(116.5, -4.6), (128, 0), (142.9, 5.8), (159.1, 11), (171.5, 18.4), (198, 32.9), (228.7, 48.2), (241.2, 52.4), (250.8, 55.7)])
road('Forest track', 'track', 3.8, [(250.8, 55.7), (270.2, 59), (299.9, 62.6), (325.4, 64.9), (369, 73), (397.7, 77.3)], mat='laterite')
road('East lane', 'lane', 4.6, [(397.7, 77.3), (402.6, 58.5), (413.1, 10.6), (417.5, -23.5), (423.9, -68.8), (433, -101.1), (440.3, -142.7), (449.5, -189.2), (457.5, -231.3), (466, -272.9), (474.5, -303), (471.5, -312.8), (461.7, -317.4), (450.1, -318.2), (425.3, -314.8), (384.3, -318.1), (331.5, -319.1), (307.1, -322.3), (285.9, -329.5), (268.1, -332.7), (254.5, -335.1), (250.5, -343), (253, -374.1), (256, -392.3), (256.5, -443.7), (273, -530.2), (271, -578.7)])
road('Apoorva lane', 'track', 4, [(116.5, -4.6), (120, -12), (131, -33.8), (144.7, -68.8), (153.7, -93.6), (160.5, -112), (167, -135), (170, -146)], mat='laterite')
road('Sindhi lane', 'track', 3.4, [(131, -33.8), (150, -27), (185, -6), (212.6, 8.4)], mat='laterite')
road('Town lane east', 'town', 5.4, [(270.3, 846), (270.6, 759.6), (271.4, 694.6), (270.7, 656.8), (280.9, 610.3), (290.5, 562.7), (309.5, 515.1), (343.1, 434.1), (366.2, 382.6), (387.8, 338), (420, 281), (421, 270), (404, 252), (402.9, 225.4), (410.8, 202.3), (433.2, 127.5), (443.6, 86), (457.9, 24.5), (452, 12), (443, 8), (441.3, -4.7), (447.1, -45.7), (455.8, -92.2), (470, -99), (508.4, -97.9), (530, -100)])
# Footpaths
road('Temple Run', 'path', 2.8, [(117.5, -10.6), (128, -6.6), (145, -1.2), (160.7, 3.2), (174, 10.2), (200, 24.8), (230.8, 41.2), (243, 44.6), (249.5, 41.5), (254, 33), (266, 8.1), (278.3, -22.6), (290, -40), (300.9, -56), (311, -66)], mat='paver_temple', free=True)
road('AB5 path', 'path', 2.4, [(-36, 664), (-26, 668), (-14, 672)], mat=RED, free=True)
road('AB5 east path', 'path', 2.2, [(20.5, 616.5), (24.5, 626), (45, 629), (75, 628), (111, 654)], mat=GREY, free=True)
road('Block 18 steps path', 'path', 2, [(390.5, -16.7), (405, -30), (419.5, -40.1)], mat=GREY, free=True)
road('Older courts path', 'path', 2.2, [(-33, 168), (-46, 165), (-58, 162.5)], mat=RED, free=True)
road('Stadium path', 'path', 3, [(9.5, -296), (13, -308), (16, -318)], mat=GREY, free=True)
road('Temple garden walk', 'path', 2, [(-150.4, -159.3), (-166, -152), (-192, -140)], mat=GREY, free=True)
BY = {r['name']: r for r in ROADS}


def smooth(pts, trim=10., step=4.5):
    """Round every bend with a short curve and resample."""
    closed = hypot(pts[0][0]-pts[-1][0], pts[0][1]-pts[-1][1]) < .01
    p = np.asarray(pts, float)
    out = []
    n = len(p)
    for i in range(n):
        if (i in (0, n-1)) and not closed:
            out.append(p[i]); continue
        if i == n-1:
            out.append(out[0]); continue
        a, b = p[i-1] if i else p[-2], p[i+1]
        la, lb = np.hypot(*(a-p[i])), np.hypot(*(b-p[i]))
        t = min(trim, .46*la, .46*lb)
        u, v = p[i]+(a-p[i])*t/la, p[i]+(b-p[i])*t/lb
        turn = abs((atan2(*(b-p[i])[::-1])-atan2(*(p[i]-a)[::-1])+pi) % (2*pi)-pi)
        k = max(1, ceil(turn/radians(7)))
        for s in np.linspace(0, 1, k+1):
            out.append((1-s)**2*u+2*s*(1-s)*p[i]+s*s*v)
    line = LineString(out)
    line = line.segmentize(step)
    q = np.asarray(line.coords)
    keep = np.r_[True, np.hypot(*np.diff(q, axis=0).T) > .3]
    keep[-1] = True
    return q[keep]


def obstacles():
    return sh.union_all([b['poly'] for k, b in place.B.items() if b['floors'] > 0 and not k.startswith('Gate')
                         or k in ('Gate 2', 'Sports Park track', 'Sports Park courts', 'Older courts')])


def clear(q, need, solid):
    """Nudge a centreline off footprints, spreading each nudge smoothly along the road."""
    base, push = q.copy(), np.zeros_like(q)
    for _ in range(40):
        near = sh.shortest_line(sh.points(base+push), solid)
        c = sh.get_coordinates(near).reshape(-1, 2, 2)
        d = np.hypot(*(c[:, 0]-c[:, 1]).T)
        lack = np.maximum(0, need-d)
        if lack.max() < .03:
            break
        push += (c[:, 0]-c[:, 1])/np.maximum(d, .2)[:, None]*lack[:, None]*.7
        soft = push.copy()
        soft[1:-1] = push[1:-1]*.5+(push[:-2]+push[2:])*.25
        push = soft
    return base+push


@lru_cache(maxsize=1)
def network():
    """All roads with their final centrelines `q`."""
    solid = obstacles()
    sh.prepare(solid)
    out = []
    for r in ROADS:
        r = dict(r)
        q = np.asarray(r['pts']) if r['name'] == 'Plaza ring' else smooth(r['pts'])
        if not r['free']:
            q = clear(q, r['w']/2+1.1, solid)
        r['q'], r['line'] = q, LineString(q)
        out.append(r)
    return out


def level_half(r):
    side = max([p[0] for p in (r['left'], r['right']) if p] or [0])
    return r['w']/2+(side+.35 if side else .5)


def levels(write=True):
    """Solve one smooth long section for every road, sharing heights at junctions."""
    net = network()
    n0, idx = 0, []
    for r in net:
        idx.append(np.arange(n0, n0+len(r['q']))); n0 += len(r['q'])
    P = np.concatenate([r['q'] for r in net])
    g = place.grounds(P, roads=False)
    y, trust = g.copy(), np.ones(n0)
    beside = sh.distance(place.pads(), sh.points(P))-np.concatenate([np.full(len(r['q']), level_half(r)) for r in net])
    firm = 60*np.clip(1-(beside-.6)/1.9, 0, 1)          # beside a building the road must meet its pad, not cut a trench
    trust += 10*np.clip(1-(beside-1.4)/3, 0, 1)
    arc = [np.r_[0, np.cumsum(np.hypot(*np.diff(r['q'], axis=0).T))] for r in net]
    bend = []                                      # stiffness of each road on its own
    for r, ix, s in zip(net, idx, arc):
        S = np.zeros((len(ix), len(ix)))
        if r['name'] == 'Plaza ring':
            trust[ix], y[ix] = 1e5, 0
        else:
            lam = 150. if r['cls'] != 'path' else 40.
            for k in range(1, len(ix)-1):          # second difference on uneven spacing
                a, b = s[k]-s[k-1], s[k+1]-s[k]
                c = np.array([2/(a*(a+b)), -2/(a*b), 2/(b*(a+b))])*16
                S[k-1:k+2, k-1:k+2] += lam*np.outer(c, c)
        bend.append(S)
    lines, ties = [r['line'] for r in net], []
    for i, (r, ix) in enumerate(zip(net, idx)):    # tie road ends to the road they meet
        for e in (0, -1):
            pt = Point(r['q'][e])
            for j, other in enumerate(net):
                if j != i and lines[j].distance(pt) < other['w']/2+.5:
                    d = np.hypot(*(other['q']-r['q'][e]).T)
                    k = np.argsort(d)[:2]
                    w = 1/np.maximum(d[k], .01); w /= w.sum()
                    c = np.zeros(n0); c[ix[e]] = 1; c[idx[j][k]] -= w
                    ties.append(c)
    west, east = (next(i for i, r in enumerate(net) if r['name'] == 'Highway '+k) for k in ('west', 'east'))
    for j, q in zip(idx[west], net[west]['q']):    # the two carriageways share one level across the median
        d = np.hypot(*(net[east]['q']-q).T)
        k = int(d.argmin())
        if d[k] < 24:
            c = np.zeros(n0); c[j], c[idx[east][k]] = 1, -1
            ties.append(c)
    U = np.array(ties).T

    def solve(hold):
        """(bend + hold + 400 ties) h = hold y, one small system per road joined through the ties."""
        R = np.empty((n0, U.shape[1]+1))
        for S, ix in zip(bend, idx):
            R[ix] = np.linalg.solve(S+np.diag(hold[ix]), np.c_[U[ix], hold[ix]*y[ix]])
        return R[:, -1]-R[:, :-1]@np.linalg.solve(np.eye(U.shape[1])/400+U.T@R[:, :-1], U.T@R[:, -1])
    for _ in range(9):                             # where the land is too steep, trust it less and let the road cut and fill
        h = solve(trust+firm)
        calm = True
        for r, ix, s in zip(net, idx, arc):
            steep = np.abs(np.diff(h[ix])/np.maximum(np.diff(s), .5)) > (.15 if r['cls'] in ('path', 'track') else .105)
            if r['name'] != 'Plaza ring' and steep.any():
                calm = False
                mid = (s[1:]+s[:-1])[steep]/2
                near = np.abs(s[:, None]-mid[None]).min(1) < 28
                trust[ix[near]] *= .4
        if calm:
            break
    out = []
    for r, ix in zip(net, idx):
        r['h'] = h[ix]
        out.append([round(level_half(r), 2), [[round(float(a), 2), round(float(b), 2), round(float(c), 3)] for (a, b), c in zip(r['q'], h[ix])]])
    if write:
        f = place.LEVELS
        tmp = f.with_suffix('.tmp')
        tmp.write_text(json.dumps(out, separators=(',', ':'))); os.replace(tmp, f)
        place.reload_roads()
    return net


# --- paving polygons ---------------------------------------------------------------------------
def garden_side(wide, start=0.):
    """Strip north of the ridge road beside the Block 14 garden: no footpath or kerb there, only soil and a ditch."""
    r = next(r for r in network() if r['name'] == 'Hostel ridge road')
    band = lambda d: sh.ops.substring(r['line'], 150, 232).buffer(r['w']/2+d, single_sided=True)
    return band(wide+.4).difference(band(start)) if start else band(wide+.4)


def tower_side():
    """South side of the ridge road at the ends of Blocks 14 and 15: lawn directly behind the kerb, no footpath."""
    r = next(r for r in network() if r['name'] == 'Hostel ridge road')
    return sh.ops.substring(r['line'], 156, 252).buffer(-(r['w']/2+2.4), single_sided=True)


def beside16(side, s0, s1, wide):
    """Band beside the ridge road; near Block 16 side 1 is Food Court 2 and -1 is Block 16."""
    r = next(r for r in network() if r['name'] == 'Hostel ridge road')
    return sh.ops.substring(r['line'], s0, s1).buffer(side*(r['w']/2+wide), single_sided=True)


WORN = (483, 592)                                  # stretches of the ridge road with bare, cracked asphalt (owner's pictures): Block 16
WORN14 = (146, 262)                                # and Blocks 14 and 15


def worn_road(wide):
    return sh.union_all([beside16(side, *w, wide) for w in (WORN, WORN14) for side in (1, -1)])


@lru_cache(maxsize=1)
def paving():
    """Named unions: asphalt, tracks, footpaths by material, paint. Shared by terrain, streets, planting and the map."""
    net = network()
    solid = sh.union_all([b['poly'] for k, b in place.B.items() if b['floors'] > 0 and not k.startswith('Gate')])
    asphalt = sh.union_all([r['line'].buffer(r['w']/2, quad_segs=6, cap_style='round' if r['cls'] != 'town' else 'flat') for r in net if r['mat'] == 'asphalt'])
    plaza = Point(0, 0).buffer(RING_R-RING_W/2, quad_segs=32)
    mouths = sh.union_all([Point(r['q'][e]).buffer(16) for r in net for e in (0, -1) if r['mat'] == 'asphalt'
                           and any(o is not r and o['line'].distance(Point(r['q'][e])) < 5 for o in net if o['mat'] == 'asphalt')])
    corners = asphalt.buffer(6.5, quad_segs=6).buffer(-6.5, quad_segs=6).intersection(mouths)     # rounded junction corners
    asphalt = asphalt.union(corners).difference(plaza)
    asphalt = asphalt.difference(solid.buffer(.4)).buffer(0)
    out = {'asphalt': sh.set_precision(asphalt.simplify(.02), .001)}
    strips = {}
    for r in net:
        for side, sign in (('left', 1), ('right', -1)):
            if r[side]:
                pw, mat = r[side]
                s = r['line'].buffer(sign*(r['w']/2+pw+.2), single_sided=True, join_style='mitre', mitre_limit=2)
                strips.setdefault(mat, []).append(s)
        if r['mat'] != 'asphalt':
            strips.setdefault(r['mat'], []).append(r['line'].buffer(r['w']/2, quad_segs=4))
    strips[RED].append(Polygon())
    strips[RED] = [sh.union_all(strips[RED]).difference(garden_side(1.5).union(tower_side()))]
    # beside Block 16: worn grey-green pavers, red only from the entrance to the south-east end; opposite, a narrow concrete path
    yard = place.B['16th Block']['poly'].buffer(6)
    strips[RED] = [strips[RED][0].difference(beside16(1, *WORN, 2.6)).difference(beside16(-1, 566, 606, 2.6)), beside16(-1, 519, 566, 7).intersection(yard)]
    strips['worn'] = [beside16(-1, 566, 606, 11).intersection(yard)]
    strips['concrete'] = [beside16(1, *WORN, 1.62)]
    temple = next(r for r in net if r['name'] == 'Temple road')['line']
    quiet = temple.intersection(Polygon([(-250, -224), (-190, -238), (-190, -262), (-250, -250)])).buffer(7, cap_style='flat')       # gate posts and garden come straight to the asphalt
    strips = {k: [sh.union_all(v).difference(quiet)] if k in (RED, GREY) else v for k, v in strips.items()}
    open_pads = sh.union_all([place.B[k]['poly'] for k in ('Sports Park track', 'Sports Park courts', 'Sports Park hockey', 'Sports Park cricket', 'Sports Park stand', 'Older courts')])
    taken = sh.union_all([asphalt, solid.buffer(.3), Point(0, 0).buffer(RING_R)])
    for mat in ('paver_temple', RED, 'worn', 'concrete', STRIPE, 'cobble', GREY, 'laterite'):
        g = sh.union_all(strips.get(mat, [])).difference(taken)
        if mat != 'laterite':
            g = g.difference(open_pads)
        g = sh.union_all([p for p in sh.get_parts(g.buffer(-.15).buffer(.15)) if p.area > 3])
        out[mat] = sh.set_precision(g.simplify(.02), .001)
        taken = taken.union(g)
    return out


def _dash(line, on=3., gap=4.5, w=.13, skip=None):
    out, s = [], gap/2
    while s+on < line.length:
        seg = sh.ops.substring(line, s, s+on)
        if skip is None or not skip.intersects(seg):
            out.append(seg.buffer(w/2, cap_style='flat'))
        s += on+gap
    return out


# Zebra crossings: (road, position nearest to, walking length along the road)
ZEBRAS = [('Academic avenue', (-6, 48), 3.4), ('FC1 road', (45, -20), 3.2), ('Hostel road', (24, -88), 3.2), ('Academic avenue', (-30.5, 162), 3.2),
          ('Library road', (-52, 400.4), 3.4), ('Library road', (24, 478), 3.2), ('Gate 1 road', (-45, 662), 3.2), ('AB1 east road', (9, 522), 3.2),
          ('Tech Shop road', (61, -250), 3.2), ('Hostel ridge road', (318, -113), 3.2),
          ('Hostel ridge road', (56, -194), 3.), ('Hostel ridge road', (240, -164.5), 3.)]
HUMPS = [('Academic avenue', (-20, 116)), ('Academic avenue', (-47, 233)), ('Hostel road', (17.7, -57)), ('Hostel road', (40, -161)), ('Hostel ridge road', (103, -183)),
         ('Hostel ridge road', (300, -222)), ('Library road', (25, 440)), ('West avenue', (-110, 400)), ('Gate 1 road', (-125, 627)), ('Workshop road', (128, -260)),
         ('Block 22 road', (-29.5, -112)), ('Sports Park road', (165, -414)), ('West road', (-72, 5))]


def station(name, at):
    r = next(r for r in network() if r['name'] == name)
    s = r['line'].project(Point(at))
    p, a, b = (r['line'].interpolate(v) for v in (s, max(0, s-1), min(r['line'].length, s+1)))
    L = hypot(b.x-a.x, b.y-a.y)
    return (p.x, p.y), ((b.x-a.x)/L, (b.y-a.y)/L), r


@lru_cache(maxsize=1)
def paint():
    """White and yellow road paint as flat polygons, all lying inside the asphalt."""
    net, asphalt = network(), paving()['asphalt']
    white, zebra, hump = [], [], []
    for name, at, wide in ZEBRAS:
        (x, y), (dx, dy), r = station(name, at)
        k = int(r['w']/.95)
        for j in range(k):
            o = (j-(k-1)/2)*.95
            a, b = (x-dy*o-dx*wide/2, y+dx*o-dy*wide/2), (x-dy*o+dx*wide/2, y+dx*o+dy*wide/2)
            zebra.append(LineString([a, b]).buffer(.25, cap_style='flat'))
        for e in (-1, 1):                          # stop line before the crossing on the approach side
            o = e*(r['w']/4)
            c = (x-dy*o+dx*e*-(wide/2+1.1), y+dx*o-dy*e*(wide/2+1.1))
            zebra.append(LineString([(c[0]+dy*(r['w']/4-.4), c[1]-dx*(r['w']/4-.4)), (c[0]-dy*(r['w']/4-.4), c[1]+dx*(r['w']/4-.4))]).buffer(.14, cap_style='flat'))
    for name, at in HUMPS:
        (x, y), (dx, dy), r = station(name, at)
        for j in range(int(r['w']/1.2)):
            o = (j-(int(r['w']/1.2)-1)/2)*1.2
            hump.append(Polygon([(x-dy*(o-.3)-dx*1.1, y+dx*(o-.3)-dy*1.1), (x-dy*(o+.3)-dx*1.1, y+dx*(o+.3)-dy*1.1), (x-dy*(o+.02)+dx*1.1, y+dx*(o+.02)+dy*1.1), (x-dy*(o-.02)+dx*1.1, y+dx*(o-.02)+dy*1.1)]))
    cross = sh.union_all(zebra+hump).buffer(1.)
    for r in net:
        if 'c' in r['paint']:
            other = sh.union_all([o['line'].buffer(o['w']/2) for o in net if o['name'] != r['name'] and o['mat'] == 'asphalt'
                                  and not (o['paint'] and (LineString(o['q'][:3]).distance(Point(r['q'][-1])) < .5 or LineString(o['q'][-3:]).distance(Point(r['q'][0])) < .5) and min(r['w'], o['w'], 6) >= 6 and _inline(r, o))] or [Point(1e4, 1e4)])
            white += _dash(r['line'], skip=other.union(cross))
    lined = sh.union_all([r['line'].buffer(r['w']/2+3, cap_style='flat') for r in net if 'e' in r['paint'] or r['name'] == 'Plaza ring'])
    unlined = sh.union_all([r['line'].buffer(r['w']/2+1.2) for r in net if 'e' not in r['paint'] and r['name'] != 'Plaza ring'])
    edge = asphalt.buffer(-.5).difference(asphalt.buffer(-.62)).intersection(lined).difference(unlined).difference(cross.buffer(-.7))
    white += [p for p in sh.get_parts(edge) if p.area > .15]
    tri = Polygon([(29.5, -28.4), (34.3, -25.6), (34.3, -31.2)])       # give-way mark seen from the air at the FC1 mouth
    tri = sh.affinity.translate(sh.affinity.rotate(tri, 40), 3.2, 4.)
    white += [tri.difference(tri.buffer(-.28, join_style='mitre'))]
    for k in range(5):                             # worn hatching at the north-east corner of the plaza
        white.append(LineString([(3.2+1.5*k, 40.2+.2*k), (1.2+1.5*k, 45.2+.2*k)]).buffer(.13, cap_style='flat'))
    inside = asphalt.buffer(-.02)
    out = {}
    for k, v in (('white', white), ('zebra', zebra), ('hump', hump)):
        u = sh.union_all(v).intersection(inside)
        out[k] = sh.set_precision(u, .001)
    bare = worn_road(1)
    out['white'] = out['white'].difference(out['zebra']).difference(out['hump']).difference(bare)
    line = next(r for r in net if r['name'] == 'Hostel ridge road')['line']
    at = lambda s, o: (lambda a, b: ((a.x+b.x)/2-(b.y-a.y)*o, (a.y+b.y)/2+(b.x-a.x)*o))(line.interpolate(s-.5), line.interpolate(s+.5))
    rng = np.random.default_rng(16)
    out['patch'] = LineString([at(551.2, 3.3), at(551, 1.2), at(551.6, -.9), at(552.2, -3.3)]).buffer(.13, cap_style='flat').intersection(inside)    # filled trench
    cracks = []
    for s in np.r_[np.arange(WORN[0]+3, WORN[1]-3, 2.6), np.arange(WORN14[0]+3, WORN14[1]-3, 2.6)]:
        o, a = rng.uniform(-2.6, 2.6), rng.uniform(-.5, .5)+(pi/2 if rng.random() < .35 else 0)
        a0 = a
        q = []
        for _ in range(int(rng.integers(9, 30))):
            q.append(at(s, o)); s += .17*cos(a); o += .17*sin(a); a = .8*a+.2*a0+rng.normal(0, .5)
            if abs(o) > 3.1:
                break
        if len(q) > 3:
            cracks.append(LineString(q).buffer(.007+.007*rng.random(), cap_style='flat', join_style='mitre', mitre_limit=2))
    out['crack'] = sh.set_precision(sh.union_all(cracks).intersection(inside), .001)
    return out


def _inline(a, b):
    """True when road b simply continues road a, so the centre line should not break."""
    d = lambda q: np.array([q[1]-q[0], q[-1]-q[-2]])
    u, v = d(a['q']), d(b['q'])
    if np.hypot(*(a['q'][-1]-b['q'][0])) < 1.5:
        x, y = u[1], v[0]
    elif np.hypot(*(b['q'][-1]-a['q'][0])) < 1.5:
        x, y = v[1], u[0]
    else:
        return False
    return x@y/np.hypot(*x)/np.hypot(*y) > .85


# --- shuttle -----------------------------------------------------------------------------------
# (road, start, end). Reading order along the road or against it follows from the two points. Traffic keeps left.
ROUTE = [('Hostel ridge road', (47.8, -195.8), (402.5, -178.8)), ('Block 16 link', (402.5, -178.8), (367.8, -189)),
         ('Hostel ridge road', (367.8, -189), (47.8, -195.8)), ('Hostel road', (47.8, -195.8), (58.8, -243)), ('Tech Shop road', (58.8, -243), (9.5, -292.5)),
         ('Block 22 road', (9.5, -292.5), (-24.5, -26)), ('ring', 226, 94.7), ('Academic avenue', (-2.9, 35.3), (-69.7, 303)), ('West avenue', (-69.7, 303), (-145.2, 622)),
         ('Gate 1 road', (-145.2, 622), (17.2, 604)), ('AB1 east road', (17.2, 604), (11.5, 516)), ('Library road', (11.5, 516), (-69.7, 303)),
         ('Academic avenue', (-69.7, 303), (-2.9, 35.3)), ('ring', 94.7, -71.3), ('Hostel road', (11.1, -32.8), (47.8, -195.8))]
STOPS = [('block16', 'Block 16 / FC2', 'B16, B19 & Food Court 2', (341, -143), 0), ('block17', 'Block 17', 'B17 & B20', (365.5, -243), 2),
         ('techshop', 'Tech Shop', 'Tech Shop & workshops', (55.5, -232), 3), ('sports', 'Sports Park', 'Running track, football and hockey', (28, -299), 4),
         ('sp', 'Student Plaza', 'Gate 2 & west colonnade', (-31, 17.5), 6), ('courts', 'Basketball Courts', 'Courts & Blocks 1-3', (-33.5, 176), 7),
         ('ab5', 'AB1 / AB5', 'Main building & AB5 path', (-52, 663), 9), ('ab3', 'AB3 / Om Xerox', 'AB3, AB4 & NLH', (-36, 401.6), 11),
         ('return', 'FC1 southbound', 'Food Court 1, Adithya & Block 16', (35.3, 4), 13), ('adithya', 'Adithya Mess', 'Blocks 5, 6, 7 & 22', (25.5, -98), 14)]


def route():
    """Closed lane, about 1.5 m between points, plus the lane index of every stop."""
    legs, mids = [], []
    for name, a, b in ROUTE:
        if name == 'ring':
            t = np.radians(np.linspace(a, b, max(3, int(abs(a-b)/4))))
            q, w = np.c_[RING_R*np.cos(t), RING_R*np.sin(t)], RING_W
        else:
            r = next(r for r in network() if r['name'] == name)
            s0, s1 = r['line'].project(Point(a)), r['line'].project(Point(b))
            q = np.asarray(sh.ops.substring(r['line'], min(s0, s1), max(s0, s1)).segmentize(3).coords)
            q, w = (q if s1 > s0 else q[::-1]), r['w']
        d = np.gradient(q, axis=0)
        d /= np.hypot(*d.T)[:, None]
        q2 = q+np.c_[-d[:, 1], d[:, 0]]*(w/4-.05 if w > 5 else 0)      # one-way through the AB1 pinch, so run down its middle
        legs.append(LineString(q2)); mids.append(q)
    out, tags = [], []
    n = len(legs)
    ends = []
    for i in range(n):
        a, b = legs[i], legs[(i+1) % n]
        u, v = np.subtract(*[a.coords[k] for k in (-1, -3)]), np.subtract(*[b.coords[k] for k in (2, 0)])
        bend = (atan2(v[1], v[0])-atan2(u[1], u[0])+pi) % (2*pi)-pi
        ends.append(min(3+abs(bend)*(4.6 if bend > 0 else 7.5), .4*min(a.length, b.length)))
    for i in range(n):
        a, b = legs[i], legs[(i+1) % n]
        body = sh.ops.substring(a, ends[i-1], a.length-ends[i])
        body = np.asarray(body.segmentize(1.5).coords)
        c = np.asarray(sh.ops.substring(b, ends[i], ends[i]+2).coords)
        p0, p3 = body[-1], c[0]
        u, v = body[-1]-body[-3], c[-1]-c[0]
        L = hypot(*(p3-p0))*.42
        p1, p2 = p0+u/hypot(*u)*L, p3-v/hypot(*v)*L
        t = np.linspace(0, 1, max(3, int(hypot(*(p3-p0))/1.4)))[1:-1, None]
        turn = (1-t)**3*p0+3*t*(1-t)**2*p1+3*t*t*(1-t)*p2+t**3*p3
        out += [body, turn]; tags += [np.full(len(body), i), np.full(len(turn), -1)]
    p, tag = np.concatenate(out), np.concatenate(tags)
    for _ in range(6):                             # settle the joints without drifting off the lane
        p = p*.5+(np.roll(p, 1, 0)+np.roll(p, -1, 0))*.25
    stops = [int(np.where(tag == leg, np.hypot(*(p-np.array(at)).T), 1e9).argmin()) for *_, at, leg in STOPS]
    return p, stops, mids


def write_drive():
    p, stops, mids = route()
    fmt = lambda q: '['+','.join(f'[{a:.2f},{b:.2f}]' for a, b in q)+']'
    thin = lambda ids: np.asarray(LineString(np.concatenate([mids[i] for i in ids])).simplify(.6).coords)
    js = ['// Generated by world/roads.py. Shuttle route in campus metres [east, north]. Traffic keeps left.',
          '// lanes: the closed line every buggy follows. stopIndices[wpIndex] is the lane point of a stop, in driving order.',
          'export const spine='+fmt(thin(range(6, 13)))+';', 'export const spur='+fmt(thin([14, 3, 4, 5]))+';', 'export const lanes='+fmt(p)+';', f'export const stopIndices={json.dumps(stops)};',
          'const stop=(wpIndex,id,name,sub)=>({id,name,sub,x:lanes[stopIndices[wpIndex]][0],y:lanes[stopIndices[wpIndex]][1],wpIndex});', 'export const BUGGY_STOPS=[']
    js += [f"  stop({i},{json.dumps(s[0])},{json.dumps(s[1])},{json.dumps(s[2])})," for i, s in enumerate(STOPS)]+['];', '']
    f = place.ROOT/'shared/drive.mjs'
    f.parent.mkdir(exist_ok=True)
    f.with_suffix('.tmp').write_text('\n'.join(js), encoding='utf8'); os.replace(f.with_suffix('.tmp'), f)


def check_drive():
    """Every lane sample on asphalt with half a buggy to spare, clear of buildings, pads and the track, on the left, and drivable."""
    p, stops, _ = route()
    pts = sh.points(p)
    road, solid = paving()['asphalt'], sh.union_all([b['poly'] for k, b in place.B.items() if not k.startswith('Gate') or k == 'Gate 2'])
    sh.prepare(road)
    room, gap = sh.distance(road.boundary, pts), sh.distance(solid, pts)
    a, b = p-np.roll(p, 3, 0), np.roll(p, -3, 0)-p
    turn = np.abs((np.arctan2(b[:, 1], b[:, 0])-np.arctan2(a[:, 1], a[:, 0])+pi) % (2*pi)-pi)
    radius = (np.hypot(*a.T)+np.hypot(*b.T))/2/np.maximum(turn, 1e-6)
    z = place.grounds(p)
    step = np.hypot(*(np.roll(p, -1, 0)-p).T)
    grade = np.abs(np.roll(z, -4)-z)/np.maximum(sum(np.roll(step, -k) for k in range(4)), .1)
    side = []
    for r in network():                            # signed offset from the centreline: positive is left of travel
        if r['w'] > 5.5 and r['name'] != 'Plaza ring':
            m = sh.distance(r['line'], pts) < r['w']/2-.6
            s = sh.line_locate_point(r['line'], pts[m])
            q0, q1 = (sh.get_coordinates(sh.line_interpolate_point(r['line'], np.clip(s+e, 0, r['line'].length))) for e in (-.5, .5))
            d, o, t = q1-q0, p[m]-(q0+q1)/2, (np.roll(p, -1, 0)-p)[m]
            along = (d*t).sum(1)/np.maximum(np.hypot(*d.T)*np.hypot(*t.T), 1e-9)
            side.append(((d[:, 0]*o[:, 1]-d[:, 1]*o[:, 0])*np.sign(along))[np.abs(along) > .97])
    side = np.concatenate(side)
    ok = bool(sh.contains_xy(road, p[:, 0], p[:, 1]).all() and room.min() > .9 and gap.min() > 1 and radius.min() > 4.5 and np.diff(stops).min() > 0)
    print(f"shuttle: {len(p)} points, {step.sum():.0f} m, edge room {room.min():.2f} m at {p[room.argmin()].round(1)}, building gap {gap.min():.2f} m at {p[gap.argmin()].round(1)}, "
          f"tightest radius {radius.min():.1f} m at {p[radius.argmin()].round(1)}, steepest {grade.max()*100:.0f}%, keeps left {np.mean(side > 0)*100:.1f}%, largest step {step.max():.2f} m -> {'OK' if ok else 'FAILED'}")
    return ok


if __name__ == '__main__':
    net = levels()
    bad = 0
    solid = obstacles()
    for r in net:
        gap = solid.distance(r['line'])-r['w']/2
        s = np.r_[0, np.cumsum(np.hypot(*np.diff(r['q'], axis=0).T))]
        grade = np.abs(np.diff(r['h'])/np.maximum(np.diff(s), .5)).max()
        flag = ' <<' if gap < .5 and not r['free'] or grade > .16 else ''
        print(f"{r['name']:22s} {r['w']:4.1f} m wide {r['line'].length:6.0f} m, clear {gap:5.1f} m, steepest {grade*100:4.0f}%, z {r['h'].min():6.1f}..{r['h'].max():5.1f}{flag}")
    write_drive()
    sys.exit(0 if check_drive() else 1)
