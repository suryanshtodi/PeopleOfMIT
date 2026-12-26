"""Exterior details shared by the four curved hostel towers around Food Court 2."""
from math import hypot

from shapely.geometry import Polygon


def paint_towers(draw):
    """The 640 x 468 tower region contains 12 storeys and both entrance skins."""
    def rect(x, y, X, Y, colour):
        draw.rectangle((10+x, 966+y, 10+X, 966+Y), '#' + colour)

    rect(0, 0, 639, 467, 'e9e3d4')
    for floor in range(12):
        y = floor * 39
        for bay in range(12):
            x = bay * 36
            tint = ('394142', '4a4945', '575047', '343c40', '4b5050')[(bay*7+floor*3+bay*floor)%5]
            wall = 'e6beac' if floor >= 10 else ('ebe6db' if bay%3 else 'dedbd1')
            rect(x, y, x+35, y+38, wall)
            if bay % 3 == 1:
                # Perforated ventilation screens between pairs of dorm windows.
                rect(x+3, y, x+6, y+38, 'c6bbae')
                rect(x+10, y+2, x+24, y+36, '827d73')
                for row in range(4, 36, 3):
                    rect(x+10, y+row, x+24, y+row, 'a7a395')
                rect(x+28, y, x+30, y+38, 'f8f2e2')
            else:
                rect(x+4, y, x+31, y+38, 'c7bbaf')
                rect(x+6, y, x+31, y+37, 'f1ebdd')
                rect(x+6, y+1, x+29, y+24, '7b5a4c')
                rect(x+7, y+4, x+28, y+22, tint)
                rect(x+7, y+5, x+28, y+6, '222b30')
                for col in (14, 21):
                    rect(x+col, y+6, x+col, y+22, 'a99f92')
                rect(x+5, y+24, x+30, y+25, '964b38')
                rect(x+6, y+26, x+30, y+27, 'b2a18d')
                if (bay+floor*3) % 5 == 2:
                    rect(x+20, y+28, x+31, y+36, '91847b')
                    rect(x+19, y+27, x+30, y+34, 'ded7c7')
                    rect(x+21, y+29, x+27, y+32, '8c8c81')
            if floor in (4, 8):
                rect(x, y, x+35, y+3, 'a96c26')
                rect(x, y+4, x+35, y+6, '856344')

        # Paired glass stair shafts, with pale spandrels on alternate landings.
        for col in range(3):
            x = 436+col*20
            tint = ('5295a6', '6baabb', '82b4bd')[col] if floor < 8 else ('2c6072', '396a7a', '4d7883')[col]
            if floor >= 10:tint = ('243d45', '2d454b', '23363f')[col]
            rect(x, y, x+19, y+38, tint)
            rect(x, y, x, y+38, '314d56')
            rect(x, y+18, x+19, y+18, '496671')
        rect(436, y, 495, y+1, '345667')
        if floor%2 == 0:
            rect(436, y, 495, y+5, 'd9ddd7')

        rect(500, y, 635, y+38, 'e3b299')
        if 1 <= floor <= 9:
            rect(544, y, 591, y+38, 'ac7d68')
            rect(548, y, 588, y+38, 'ceb69e')
            rect(552, y+4, 584, y+24, '3c3937')
            for col in (560, 568, 576):
                rect(col, y+6, col, y+24, 'aba594')
        if floor == 0:
            rect(557, y+9, 578, y+28, '903d31')
            rect(561, y+14, 574, y+24, '593630')
        if floor >= 10:
            rect(500, y, 635, y+38, '99503c')
            rect(544, y, 591, y+38, '1e3238')
            for col in (548, 568, 588):
                rect(col, y, col+1, y+38, '746958')


def _skin(left, right):
    u, U = (left+10.5)/2048, (right+10.5)/2048
    v, V = 966.5/2048, 1433.5/2048
    return [(u,V), (U,V), (U,v), (u,v)]


def _point(a, b, t, depth=0):
    dx, dy = b[0]-a[0], b[1]-a[1]
    k = depth/hypot(dx,dy)
    return a[0]+t*dx+k*dy, a[1]+t*dy-k*dx


def towers(m, b, p, near):
    """Use the actual twin projections in the mapped perimeter as the shaft fronts."""
    ring = list(p.exterior.coords)
    z = b['base']
    h = z+b['metres']
    core = h+1.9
    # The first ten vertices follow the same sequence on all four mapped towers.
    end_wall = 12 if b['name'] != '16th Block' else 14
    for i, (a, e) in enumerate(zip(ring, ring[1:])):
        length = hypot(e[0]-a[0], e[1]-a[1])
        if i in (3, 7):
            for start, end, col in ((0,.16,'e7dece'),(.16,.84,_skin(436,495)),(.84,1,'e7dece')):
                m.wall(_point(a,e,start), _point(a,e,end), z-.2, core, col)
            m.wall(a, e, core, core+.85, 'c6bda9')
            if near:
                for edge in (.14,.86):
                    m.bar(_point(a,e,edge),_point(a,e,edge,.22),z,core+.85,.16,'ede6d9')
        elif i == 5:
            m.wall(a, e, z-.2, core, _skin(500,635))
        elif i in (2, 4, 6, 8):
            m.wall(a,e,z-.2,h,'e5ddce')
        elif length < 7.0 or i == end_wall:
            m.wall(a,e,z-.2,h,'e6ded1')
        else:
            bays = min(12, max(2, round(length/3.25)))
            m.wall(a,e,z-.2,h,_skin(0,36*bays-1))
            if near:
                for t in range(1,bays,3):
                    m.bar(_point(a,e,t/bays),_point(a,e,t/bays,.27),z,h,.38,'eee8d9')
        if near:
            m.wall(a,e,z-3,z-.2,'877566')
            # Exposed, projecting ochre courses divide the three groups of four floors.
            if i not in range(2,9) and length > 3:
                for floor in (4,8):
                    y = z+b['metres']*floor/12
                    m.wall(_point(a,e,0,.17),_point(a,e,1,.17),y-.21,y+.06,'ba772c')
            if i not in range(2,9):
                m.wall(a,e,h,h+.62,'cbc4b6')
                m.wall(e,a,h,h+.62,'938d80')
    m.cap(p,h,'aaa59a')
    a,e = ring[5],ring[6]
    def local(t, depth):return _point(a,e,t,depth)
    def slab(l,r,d,D,bottom,top,wall,roof=None):
        poly=Polygon([local(l,d),local(l,D),local(r,D),local(r,d)])
        m.solid(poly,bottom,top,wall,roof)
    # Connect both stair heads through a stepped lift house above the roof.
    slab(0,1,-4.1,-.02,h,core,'d6a58d','bcb6ab')
    for i in (3,7):
        a1,e1=ring[i],ring[i+1]
        top=Polygon([a1,e1,_point(a1,e1,1,-4),_point(a1,e1,0,-4)])
        # Only the side and rear walls need a roof extension.
        for j in range(1,4):
            m.wall(top.exterior.coords[j],top.exterior.coords[j+1],h,core+.85,'e0d9cc')
        m.cap(top,core+.85,'aaa399')
        if near:
            q = _point(a1,e1,.53,-1.85)
            m.bar(q,(q[0]+.14,q[1]),core+.85,core+2.9,.14,'7f786c')
            m.bar(q,(q[0]+.27,q[1]),core+1.5,core+2.52,.35,'aea9a1')
    if near:
        slab(-.42,1.42,0,4.54,z-.22,z+.035,'ae967c','b59577')
        slab(.32,.68,.02,.36,z+6.15,h-1.23,'b98068')
        m.wall(local(.34,.37),local(.66,.37),z+6.15,h-1.23,
               [(555/2048,1355/2048),(598/2048,1355/2048),(598/2048,1006/2048),(555/2048,1006/2048)])
        for t in (.08,.92):
            slab(t-.034,t+.034,0,3.43,z-.22,z+5.83,'b06954')
        slab(-.43,1.43,0,4.62,z+5.83,z+6.38,'a8b5b7','c7c5bc')
        m.face([(*local(l,d),z+5.83) for l,d in ((-.43,0),(1.43,0),(1.43,4.62),(-.43,4.62))],'746e65')


