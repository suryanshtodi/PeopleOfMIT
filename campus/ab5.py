"""Exterior shell of the stepped Academic Block 5. All dimensions in metres."""
from math import hypot
from PIL import ImageFont
from shapely.geometry import Polygon


def paint_five(draw):
    """One 640 x 468 slot of the shared campus atlas. UV origin is upper left."""
    def fill(x, y, x1, y1, col):
        draw.rectangle((690+x, 6+y, 690+x1, 6+y1), '#'+col)

    def brick(x, y, width, height, dark=False):
        fill(x,y,x+width-1,y+height-1,'97614c' if dark else 'ac7a61')
        tones = ('a74430','b34e35','ae4b35') if dark else ('b0684c','b76e4c','a86047')
        for j in range(0,height,3):
            for i in range(-3 if j%6 else 0,width,7):
                fill(x+max(i,0),y+j,x+min(i+5,width-1),y+min(j+1,height-1),tones[(j+i)%3])

    fill(0,0,639,467,'f0e3d4')
    # Seven storeys, alternating cream reveals and laterite aprons.
    for i in range(10):
        x=50*i
        for j in range(7):
            y=44*j
            if j in (2,5): brick(x,y-5,50,21)
            if i%5 in (0,4) and 1<j<5: brick(x,y,50,44)
            if j==0: fill(x,0,x+49,2,'baada3')
            fill(x+6,y+11,x+43,y+31,'f9efe1')
            fill(x+7,y+12,x+42,y+28,'332f31')
            glass=('294456','214459','254457','173847','2e4f63')[(3*i+j)%5]
            fill(x+8,y+14,x+41,y+27,glass)
            fill(x+8,y+14,x+41,y+17,'416078' if j<4 else '254352')
            fill(x+24,y+13,x+25,y+28,'767671')
            fill(x+6,y+31,x+43,y+32,'ba9f85')
    for i in range(5):
        for j in range(14):
            x,y=510+i*24,j*22
            fill(x,y,x+23,y+21,'78858a')
            fill(x+1,y+1,x+23,y+21,('193946','1d3d51','234b5e','25495f','376082')[min(4,(14-j)//3)])
            fill(x+1,y+1,x+23,y+2,'223a43')
    brick(2,314,90,150,True)
    fill(99,316,492,364,'f6efe4')
    try:
        font=ImageFont.truetype('arial.ttf',34)
    except OSError:
        font=ImageFont.load_default(size=32)
    draw.text((690+296,6+339),'Academic Block - 5',fill='#483c35',anchor='mm',font=font)
    fill(100,373,297,459,'31465a')
    for i in range(8):
        for j in range(3):
            x=101+i*24
            y=374+j*28
            fill(x,y,x+22,y+26,'1c3148' if (i+j)%3 else '1a2e43')


def uv(x,y,w,h):
    left,right=(690.5+x)/2048,(689.5+x+w)/2048
    top,bottom=(6.5+y)/2048,(5.5+y+h)/2048
    return [(left,bottom),(right,bottom),(right,top),(left,top)]


def academic_five(m,b,p,near):
    def edges(poly):
        for loop in [poly.exterior,*poly.interiors]:
            yield from zip(loop.coords,loop.coords[1:])
    def shift(a,v,d):
        return a[0]+v[0]*d,a[1]+v[1]*d
    def mix(a,c,t):
        return a[0]*(1-t)+c[0]*t,a[1]*(1-t)+c[1]*t
    z=b['base']
    h=z+b['metres']
    entry=z+10.8
    cream,brick,roof='eee2d4','af5c40','c8bcae'
    # The outer lip of the portico is included in OSM. Set back the wall
    # behind it so the canopy has an open underside.
    ring=list(p.exterior.coords[:-1])
    left,right=ring[2],ring[5]
    shell=Polygon(ring[:3]+ring[5:],p.interiors)
    if not near:
        m.solid(shell,z-2,h+.68,brick,roof)
    else:
        for a,c in edges(shell):
            length=hypot(c[0]-a[0],c[1]-a[1])
            m.wall(a,c,z-2,z,'9d8474')
            count=max(1,round(length/3.9))
            glass=a in (ring[0],ring[16],ring[27],ring[38],ring[8])
            if a==left:
                m.wall(a,c,z,entry,brick)
                m.wall(a,c,entry,h,cream)
            elif a==ring[1]:
                # The uphill stairwell is a full-height glazed strip beside the portico.
                m.wall(a,mix(a,c,.47),z,h,uv(0,0,150,308))
                m.wall(mix(a,c,.47),mix(a,c,.64),z,h,uv(510,0,120,308))
                m.wall(mix(a,c,.64),c,z,h,uv(0,0,150,308))
            elif glass:
                m.wall(a,c,z,h,uv(510,0,120,308))
            elif length<4:
                m.wall(a,c,z,h,cream)
            else:
                for i in range(0,count,10):
                    end=min(i+10,count)
                    m.wall(mix(a,c,i/count),mix(a,c,end/count),z,h,uv(0,0,(end-i)*50,308))
            m.wall(a,c,h,h+.68,'e4d4be')
            m.wall(c,a,h,h+.68,'aa9788')
            if length>16:
                m.bar(a,c,h+.62,h+.76,.37,'bbac9f')
        m.cap(shell,h,roof)
        # The aerial view shows repeated collector racks along both long edges.
        for a,c in zip(p.interiors[0].coords,p.interiors[0].coords[1:]):
            length=hypot(c[0]-a[0],c[1]-a[1])
            if length<45:continue
            inside=((a[1]-c[1])/length,(c[0]-a[0])/length)
            for i in range(5):
                s=mix(a,c,.043+.188*i)
                e=mix(a,c,.185+.188*i)
                def rack(pt,dist,dz):return (*shift(pt,inside,dist),h+dz)
                m.face([rack(s,1.35,.51),rack(e,1.35,.51),rack(e,6,1.26),rack(s,6,1.26)],uv(100,373,198,87))
                for pt in [mix(s,e,.16),mix(s,e,.84)]:
                    m.bar(shift(pt,inside,2),shift(pt,inside,5.4),h,h+.56,.26,'796f66')
        for i in [0,8,17,28]:
            a,c=ring[i],ring[(i+1)%len(ring)]
            length=hypot(c[0]-a[0],c[1]-a[1])
            inside=((a[1]-c[1])/length,(c[0]-a[0])/length)
            m.bar(shift(mix(a,c,.3),inside,4.5),shift(mix(a,c,.7),inside,4.5),h,h+2.25,4.9,cream)

    length=hypot(right[0]-left[0],right[1]-left[1])
    tangent=((right[0]-left[0])/length,(right[1]-left[1])/length)
    normal=(tangent[1],-tangent[0])
    origin=mix(left,right,.5)
    depth=sum((a-b)*v for a,b,v in zip(mix(ring[3],ring[4],.5),origin,normal))
    def loc(u,v):return shift(shift(origin,tangent,u),normal,v)
    def point(u,v,w):return (*loc(u,v),entry+w)
    def slab(x1,x2,y1,y2,z1,z2,col):
        m.bar(loc(x1,(y1+y2)/2),loc(x2,(y1+y2)/2),entry+z1,entry+z2,y2-y1,col)
    def panel(x1,x2,y,z1,z2,col):
        m.wall(loc(x1,y),loc(x2,y),entry+z1,entry+z2,col)

    # Barrel-vaulted, ribbed pedestrian entrance, crossing the short axis.
    samples=12 if near else 5
    def vault(start,end,drop,thickness):
        def at(i,v,offset):
            u=i*2/samples-1
            return point(6.35*u,v,7.65+1.54*(1-u*u)+offset-drop)
        for i in range(samples):
            a,b1,c,d=at(i,start,0),at(i+1,start,0),at(i+1,end,0),at(i,end,0)
            A,B,C,D=at(i,start,thickness),at(i+1,start,thickness),at(i+1,end,thickness),at(i,end,thickness)
            m.face([a,b1,c,d],'f9edd5')
            m.face([d,c,C,D],'efd6ae')
            if not drop:m.face([D,C,B,A],'dac7aa')
            if start>0:m.face([b1,a,A,B],'e9dcbd')
            if i==0:m.face([a,d,D,A],cream)
            if i==samples-1:m.face([c,b1,B,C],cream)
    vault(-.1,depth+.22,0,.48)
    for side in (-1,1):
        x=side*5.48
        # Full-height end piers keep the distant silhouette legible.
        for v in ([1,depth*.36,depth*.66,depth-.7] if near else [depth-.7]):
            slab(x-.48,x+.48,v-.47,v+.47,-.12,7.9,brick)
            if near:panel(x-.48,x+.48,v+.485,0,4.02,uv(2,314,90,150))
        slab(x-.48,x+.48,-.1,depth-.22,4.02,8.08,cream)
        if near:
            for u in [1.48,4.31]:
                cx=side*u
                for level in [4.18,10.1,13.02]:
                    panel(cx-1.12,cx+1.12,.025,level,level+1.12,'19384b')
                    panel(cx-.036,cx+.036,.036,level,level+1.12,'777872')
    if not near:return
    for i in range(7):
        pos=(i+1)*depth/8
        vault(pos,pos+.24,.23,.24)
    # Opaque glass keeps the entrance closed to the player.
    panel(-3.95,3.95,.06,0,2.56,'132434')
    for u in [-3.95,-2,0,2,3.95]:
        slab(u-.04,u+.04,.065,.12,0,2.56,'beb9a9')
    panel(-2.85,2.85,.085,2.88,3.59,uv(99,316,394,49))
    slab(-3,3,-.03,.18,14.21,14.98,'f6efe4')
    panel(-3,3,.19,14.21,14.98,uv(99,316,394,49))
    slab(-6.1,6.1,.12,depth,-.22,.07,'cdbda8')
    slab(-1.47,1.47,.14,depth,.075,.09,'45664d')
    for side in (-1,1):
        x=side*4.68
        slab(x-.043,x+.043,.8,depth,.98,1.06,'a1aaa8')
        for v in [.8,depth*.35,depth*.67,depth-.1]:
            slab(x-.035,x+.035,v-.036,v+.036,.07,1,'959b96')

