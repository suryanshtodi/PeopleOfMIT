"""Food Court 1, the ribbed elevation on the east side of Student Plaza."""
from math import cos, dist, pi, sin

# Pixel bounds inside the court slot in the shared facade atlas.
_FRONT = (696, 1452, 1188, 1612)
_SIDE = (696, 1623, 1320, 1815)
_SHOPS = (696, 1823, 1320, 1905)
_RIB = (1198, 1452, 1320, 1612)


def paint_court(draw):
    """Bake glass variation, joints, shutters and fascia into one existing atlas."""
    for bounds, rows, bays, tones in [
        (_FRONT, 7, 36, ('1b2d3f', '192633', '202e3f', '23364b')),
        (_SIDE, 7, 33, ('40597a', '496784', '425c72', '37516b')),
    ]:
        x, y, w, h = bounds
        draw.rectangle(bounds, '#1b2935')
        for i in range(bays):
            a, b = round(x + i*(w-x)/bays), round(x + (i+1)*(w-x)/bays)
            for j in range(rows):
                u, v = round(y + j*(h-y)/rows), round(y + (j+1)*(h-y)/rows)
                tint = tones[(i+2*(i//3)+j//3)%4]
                draw.rectangle((a+1, u+1, b-1, v-1), '#'+tint)
            if bounds == _SIDE and i % 5 == 3:
                draw.rectangle((a+1, y, a+4, h), '#708599')
        draw.rectangle((x, y, w, y+6), '#263344')

    # Dark shutter reveals sit below the elevated glazed hall.
    x, y, w, h = _SHOPS
    draw.rectangle(_SHOPS, '#473529')
    for i in range(8):
        a, b = x + i*78, x + (i+1)*78
        draw.rectangle((a+3, y+5, b-3, h), '#18252c')
        if i in (0, 3, 6):
            draw.rectangle((a+5, y+18, b-5, h), '#857366')
            for j in range(y+21,h,4):
                draw.line((a+5,j,b-5,j), '#655a50')
        else:
            draw.line((a+39,y+20,a+39,h), '#716762', 2)
        draw.rectangle((a+5, y+4, b-5, y+17), '#34455e' if i%2 else '#805538')
        draw.line((a+20, y+10, b-20, y+10), '#c1b6a4', 2)

    x, y, w, h = _RIB
    draw.rectangle(_RIB, '#e4b185')
    for off, tone in [(0,'#ab7355'), (3,'#c08c70'), (6,'#efc69e'),
                      (12,'#dbab84'), (89,'#e1ac83'), (106,'#edbe90'),
                      (113,'#c79476'), (118,'#af7856')]:
        draw.rectangle((x+off, y, x+off+3, h), tone)


def _uv(rect, top=0, bottom=1):
    x, y, w, h = rect
    u, v = (x+.5)/2048, (w-.5)/2048
    a, b = [(y+.5+(h-y-1)*s)/2048 for s in (top,bottom)]
    return [(u,b),(v,b),(v,a),(u,a)]


def food_court(m, b, p, near):
    """Local X follows the frontage and Y points back into the quadrilateral."""
    a, end, rear, back = p.exterior.coords[:4]
    width, depth = dist(a,end), dist(a,back)
    base, terrace, top = b['base'], 2.7, b['metres']
    radius = (top-terrace)*.5
    center = radius+.12

    def pt(x,y,z):
        t, s = x/width, y/depth
        return (*(a[i]*(1-t)*(1-s)+end[i]*t*(1-s)+rear[i]*t*s+back[i]*(1-t)*s
                  for i in (0,1)), base+z)

    def quad(points, colour):
        m.face([pt(*v) for v in points], colour)

    def panel(x,y,X,Y,z,Z,col):
        quad([(x,y,z),(X,Y,z),(X,Y,Z),(x,y,Z)],col)

    def flat(x,y,X,Y,z,col,underside=False):
        pts=[(x,y,z),(X,y,z),(X,Y,z),(x,Y,z)]
        quad(pts[::-1] if underside else pts,col)

    def block(x,y,X,Y,z,Z,col,cap=None):
        panel(x,y,X,y,z,Z,col)
        panel(X,y,X,Y,z,Z,col)
        panel(X,Y,x,Y,z,Z,col)
        panel(x,Y,x,y,z,Z,col)
        flat(x,y,X,Y,Z,cap or col)

    # Continuous closed exterior behind the freestanding curved shell.
    block(0,center,width,depth,-1,terrace,'bc8763','d6bf9f')
    panel(0,center,width,center,terrace,top-.22,_uv(_FRONT))
    panel(width,depth,0,depth,terrace,top-.22,'dbad87')
    for left in (False, True):
        x = 0 if left else width
        split = depth*.56
        y0,y2 = (depth,center) if left else (center,depth)
        panel(x,y0,x,y2,terrace,top-.22,_uv(_SIDE))
        # Solid end panel starts partway along the blue ribbon window.
        panel(x+(-.04 if left else .04),depth if left else split,
              x+(-.04 if left else .04),split if left else depth,terrace,top-3,'dfac85')
        if near:
            # Shop row, slab and short cantilever along both side elevations.
            side = -.09 if left else width+.09
            panel(side,y0,side,y2,.03,terrace-.18,_uv(_SHOPS))
            for i in range(9):
                d=center+(depth-center)*i/8
                block(min(x,side)-.055,d-.13,max(x,side)+.055,d+.13,-.1,terrace,'dea577')
    block(-.46,center,width+.46,depth+.36,top-.22,top,'c69b78','ded6c8')
    flat(-.46,center,width+.46,depth+.36,top-.22,'aa886d',True)

    # The tan half-barrel wraps outward from the terrace to the roof. Its
    # two exposed edges and pale reveals remain visible from oblique angles.
    def arc(x,r,t):
        return (x,center-r*cos(t),terrace+radius+r*sin(t))

    def sweep(lo,hi,start,stop,count,opening):
        for j in range(count):
            u=start+(stop-start)*j/count
            v=start+(stop-start)*(j+1)/count
            r=radius
            inner=r-.23
            quad([arc(lo,r,u),arc(hi,r,u),arc(hi,r,v),arc(lo,r,v)],
                 _uv(_RIB,(pi/2-v)/pi,(pi/2-u)/pi) if near and not opening else 'e3b287')
            if not near:
                continue
            quad([arc(hi,inner,u),arc(lo,inner,u),arc(lo,inner,v),arc(hi,inner,v)],'cca383')
            for x,sign in ((lo,-1),(hi,1)):
                edge=[arc(x,r,u),arc(x,r,v),arc(x,inner,v),arc(x,inner,u)]
                quad(edge if sign<0 else edge[::-1],'ffdfb8')
        if opening and near:
            quad([arc(lo,r,start),arc(lo,inner,start),arc(hi,inner,start),arc(hi,r,start)],'e7c29c')

    # Nine bays, with the wider doors in the middle.
    ribs=[(0,2.55), (4.85,7.4), (9.7,12.25), (14.55,17.1), (19.4,21.95),
          (32.45,35), (37.3,39.85), (42.15,44.7), (47,49.55), (51.85,width)]
    for i,(lo,hi) in enumerate(ribs):
        sweep(lo,hi,-pi/2,pi/2,14 if near else 5,False)
        if i:
            sweep(ribs[i-1][1],lo,.86,pi/2,4 if near else 2,True)
    if not near:
        return

    # Central stairs rise to the glass doors. Outer bays have a slender guard.
    left,right=21.97,32.43
    for i in range(16):
        d=.16+i*.30
        z=terrace*i/16
        Z=terrace*(i+1)/16
        panel(left,d,right,d,z if i else -.18,Z,'ac8067')
        flat(left,d,right,d+.30,Z,'dbc3a5')
        panel(left,d+.30,left,d,-.12,Z,'b88964')
        panel(right,d,right,d+.30,-.12,Z,'b88964')
    flat(0,4.96,width,center,terrace,'c19c7a')
    for x in (24,27.2,30.4):
        panel(x-1.55,center-.03,x+1.55,center-.03,terrace,terrace+2.75,'162128')
        panel(x-.055,center-.06,x+.055,center-.06,terrace,terrace+2.75,'b1a391')
    panel(22.43,center-.07,31.97,center-.07,terrace+2.75,terrace+2.9,'9f9482')
    for lo,hi in ((0,left),(right,width)):
        block(lo,4.85,hi,center,-1,terrace-.02,'aaa3a4')
        block(lo,3.45,hi,4.9,-.25,.7,'a29b95','d6d0c6')
        for j in range(4):
            z=terrace+.28+j*.26
            panel(lo,4.92,hi,4.92,z,z+.044,'b3b2ac')
        for j in range(11):
            x=lo+(hi-lo)*j/10
            panel(x-.03,4.9,x+.03,4.9,terrace,terrace+1.1,'a7a397')
    for i in range(1,17):
        x=i*width/17
        flat(x,center,x+.06,depth,top+.03,'b8aea0')

