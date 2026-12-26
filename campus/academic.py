"""Academic Block 1 and the Innovation Centre. Coordinates are metres east and north."""
from math import hypot,pi,sin,cos
from PIL import ImageFont
import shapely as sh
from shapely.geometry import Polygon, Point

def paint_academic(draw):
    # Use two existing facade slots for all brick, lettering, grille and glass detail.
    def text(x,y,w,h,value,font_size,ink):
        draw.rectangle((x,y,x+w-1,y+h-1),'#f3e9d4')
        try:font=ImageFont.truetype('timesbd.ttf',font_size)
        except OSError:font=ImageFont.load_default(size=font_size-3)
        draw.text((x+w/2,y+h/2),value,fill=ink,anchor='mm',font=font)
    text(10,8,636,58,'MANIPAL INSTITUTE OF TECHNOLOGY',30,'#383835')
    text(10,74,330,56,'Academic Block - 1',28,'#353431')
    # Old building's closely spaced tall metal frames, upper ventilation lights and peach reveals.
    for i in range(16):
        x=10+40*i
        draw.rectangle((x,148,x+39,470),'#f5e4c7')
        draw.rectangle((x,148,x+3,470),'#ce865c')
        for j in range(3):
            y=148+j*107
            if j==0:
                draw.rectangle((x+13,y+10,x+29,y+24),'#c1aaa0')
                draw.rectangle((x+14,y+11,x+28,y+21),'#6f6964')
            draw.rectangle((x+9,y+32,x+33,y+82),'#c1a694')
            draw.rectangle((x+10,y+32,x+32,y+80),'#413935')
            draw.rectangle((x+11,y+40,x+31,y+80),['#5a5350','#675d56','#4d4c49'][i%3])
            for k in [12,20,29]:draw.line((x+k,y+41,x+k,y+79),'#948780',2)
            for k in [41,54,66,77]:draw.line((x+12,y+k,x+30,y+k),'#80746b',1)
    # IC blue curtain wall, varying tint and seams. Brushed metal strips span entire floors.
    for row in range(6):
        for col in range(24):
            x,y=690+26*col,486+78*row
            draw.rectangle((x,y,x+25,y+77),'#346781')
            for j in range(3):
                shade=min(5,max(0,5-row+(col*7%5==0)-(col%7==0)))
                draw.rectangle((x+1,y+1+j*19,x+25,y+18+j*19),['#163445','#1e465c','#255473','#25648a','#357ea1','#5196b8'][shade])
            draw.rectangle((x,y+57,x+25,y+76),'#d2d5d3')
            draw.line((x,y+57,x,y+76),'#a8aeae',1)
            draw.line((x,y+58,x+24,y+58),'#f4f4e9',1)

def uv(x,y,w,h):
    u,v,U,V=(x+.5)/2048,(y+.5)/2048,(x+w-.5)/2048,(y+h-.5)/2048
    return [(u,V),(U,V),(U,v),(u,v)]

def between(a,b,t):
    return (a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t)

def frame(a,b):
    length=hypot(b[0]-a[0],b[1]-a[1])
    dx,dy=(b[0]-a[0])/length,(b[1]-a[1])/length
    def pt(x,y):return a[0]+dx*x+dy*y,a[1]+dy*x-dx*y
    return pt,length

def ledge(m,pt,l,r,d0,d1,z,h,c):
    corners=[pt(l,d0),pt(l,d1),pt(r,d1),pt(r,d0)]
    m.face([(*p,z) for p in corners[::-1]],c)
    m.face([(*p,h) for p in corners],c)
    for i in range(4):m.wall(corners[i-1],corners[i],z,h,c)

def main_block(m,b,p,near):
    z=b['base']; h=z+b['metres']
    ivory='f5e4c7';peach='c98358';rust='a45a3e';ridge='88aba1'
    for ring in [p.exterior,*p.interiors]:
        for a,e in zip(ring.coords,ring.coords[1:]):
            pt,L=frame(a,e)
            if not near or L<3 or a[1]>640 or e[1]>640:
                m.wall(a,e,z-2,h,ivory)
                continue
            n=max(1,round(L/1.84))
            m.wall(a,e,z-2,z+1.9,'c8b5a1')
            m.bar(a,e,z+1.78,z+1.98,.52,rust)
            for i in range(0,n,16):
                k=min(n-i,16)
                m.wall(pt(L*i/n,0),pt(L*(i+k)/n,0),z+1.9,h,uv(10,148,40*k,321))
            if L>11:
                for i in range(n):
                    u=L*(i+.05)/n
                    m.bar(pt(u,-.025),pt(u,.27),z+1.95,h,.14,peach)
            m.bar(a,e,h-.18,h+.05,.65,'b27b5e')
            if a[1]>620 and e[1]>595 and L>30:
                m.wall(pt(L*.36,.33),pt(L*.36+4.35,.33),z+6,z+6.76,uv(10,74,330,56))
    if near:
        rim=p.buffer(.43,join_style='mitre',mitre_limit=2)
        crown=p.buffer(-3.65,join_style='mitre',mitre_limit=2)
        for tri in sh.constrained_delaunay_triangles(rim.difference(crown)).geoms:
            m.face([(*pt,h+.08 if rim.boundary.distance(Point(pt))<.01 else h+1.07)
                    for pt in sh.orient_polygons(tri).exterior.coords[:-1]],ridge)
        m.cap(crown,h+1.07,'80a49a')
        for ring in [rim.exterior,*rim.interiors]:
            for a,e in zip(ring.coords,ring.coords[1:]):m.wall(a,e,h-.16,h+.08,'535959')
        for a,e,w in [((-56,609),(-38,540),3.35),((-53,611),(-84,586),2.1),
                        ((-57,611),(-14,600),2.1),((-38,540),(-48,550),2.6),((-38,540),(-30,553),2.6)]:
            m.bar(a,e,z-.15,z+.035,w,'bc7354')
    else:m.cap(p,h+.4,ridge)
    # The north entrance is the closing edge, not two copies of the first vertex.
    line,L=frame(p.exterior.coords[-2],p.exterior.coords[0])
    def local(x,d):return line(x+L*.5,d)
    def slab(l,r,front,back,bottom,top,c):
        ledge(m,local,l,r,front,back,z+bottom,z+top,c)
    def sign(l,r,d,bottom,top):
        m.wall(local(l,d),local(r,d),z+bottom,z+top,uv(10,8,636,58))
    slab(-9.9,9.9,-16,.25,15.36,17.32,ivory)
    slab(-10,10,-16.16,.53,17.32,17.55,'8c998e')
    slab(-8.55,8.55,.2,10.72,-1,2.49,'e9dbc0')
    slab(-11.95,11.95,-.2,10.42,6.62,6.94,'eee4cd')
    if not near:return
    slab(-9.71,9.71,-.05,.36,2.45,16.32,'493d38')
    for i in range(5):
        x=(i-2)*3.8
        for k in range(3):
            t=6.92+3.08*k
            # Slightly bowed, solid balcony aprons.
            for j in range(4):
                m.wall(local(x-1.66+.83*j,.42+.36*sin(pi*j/4)),
                       local(x-1.66+.83*(j+1),.42+.36*sin(pi*(j+1)/4)),z+t,z+t+.89,ivory)
            slab(x-.025,x+.025,.35,.4,t+.9,t+3,'ada292')
    for i in range(6):
        x=-9.5+i*3.8
        for dx in (-.19,.19):slab(x+dx-.13,x+dx+.13,.31,.96,6.92,16.66,peach)
    slab(-10.1,10.1,-.25,1.1,16.53,16.76,ivory)
    slab(-9.35,9.35,.24,.72,17.53,19.05,'dedbc9')
    sign(-9.3,9.3,.74,17.57,19.0)
    sign(-7.45,7.45,10.74,.94,2.22)
    # The portico is raised, with a canopy that has an open slatted leading edge.
    for x in (-7.72,-2.6,2.6,7.72):
        slab(x-.26,x+.26,6.35,6.92,2.49,6.65,'bb714d')
    for i in range(32):
        x=-11.82+i*.75
        slab(x-.12,x+.12,10.4,12.83,6.62,6.94,'eee2c8')
    slab(-12,12,12.81,13.04,6.6,7.01,ivory)
    for i in range(18):
        x=-8.48+i
        slab(x-.033,x+.033,10.5,10.58,2.49,3.5,'41474a')
    for y in [2.78,3.15,3.48]:slab(-8.55,8.55,10.5,10.57,y,y+.06,'46494a')
    for side in [-1,1]:
        for i in range(15):
            x=side*(8.56+i*.29)
            slab(x-.148,x+.148,6.8,10.68,-.52,2.34-i*.166,'a58068')
        for d in (6.85,10.54):
            m.face([(*local(8.53*side,d),z+3.46),(*local(12.88*side,d),z+1),
                    (*local(12.88*side,d),z+1.09),(*local(8.53*side,d),z+3.55)],'565450')

def innovation(m,b,p,near):
    z=b['base'];h=z+b['metres'];step=b['metres']/6
    silver='d4d7d4'
    # Replace the mapped curved return with a continuous glass drum.
    pts=list(p.exterior.coords[:-1])
    body=Polygon(pts[:12]+[(-65.42,468.26)])
    for i,(a,e) in enumerate(zip(body.exterior.coords,body.exterior.coords[1:])):
        pt,L=frame(a,e)
        m.wall(a,e,z-2,z+1.28,'b4ab96')
        if i in (0,8) or L<4:
            m.wall(a,e,z+1.28,h,'b4694a' if i!=8 else 'd9b68d')
        elif near:
            bays=max(1,round(L/1.48))
            m.wall(a,e,z+1.28,h,uv(690,486,min(bays,24)*26,468))
            if i in (9,10):
                for j in range(1,6):m.bar(a,e,z+1.28+j*(h-z-1.28)/6-.84,z+1.28+j*(h-z-1.28)/6,.32,silver)
        else:m.wall(a,e,z+1.28,h,'407796')
    m.cap(body,h,'879294')
    rim=body.buffer(.22,join_style='mitre')
    for a,e in zip(rim.exterior.coords,rim.exterior.coords[1:]):m.wall(a,e,h-.2,h+.65,silver)
    m.cap(rim,h+.65,'9d9e96')
    x,y=-60.9,460.67
    n=32 if near else 12
    ring=[(x+7.18*cos(i*2*pi/n),y+7.18*sin(i*2*pi/n)) for i in range(n)]
    for i,a in enumerate(ring):
        e=ring[(i+1)%n]
        m.wall(a,e,z-.4,h+2.12,['235578','275d7b','2e6684','337599'][int((1+cos(i*2*pi/n)) *1.95)])
        if near:m.bar(a,between(a,(x,y),.015),z+1.2,h+2.12,.07,'254254')
    m.solid(Point(x,y).buffer(7.55,quad_segs=n//4),h+2.1,h+2.84,silver,'959b9b')
    if not near:return
    for k in range(1,12):
        t=z+k*2.08
        for i in range(n):
            a,e=ring[i],ring[(i+1)%n]
            if a[0]>x-1:m.bar(a,e,t,t+.062,.08,'24425a')
    # Silver cantilevers taper toward the south, clearing the exterior entrance steps.
    for j in (4,5):
        t=z+j*step+.65
        pts=[(-59,467),(-59,447),(-50.6,436),(-52.1,460)]
        m.solid(Polygon(pts),t,t+.93,silver)
        m.face([(*q,t) for q in pts[::-1]],'868888')
    for i in range(8):
        m.solid(Polygon([(-56,455),(-49-i*.37,455),(-49-i*.37,465),(-56,465)]),z-.28,z+.16*(i+1),'a6a195')
    # Recessed dark glass doors and aluminium transoms at the top landing.
    m.solid(Polygon([(-55,457.1),(-53.3,457.1),(-53.3,463.3),(-55,463.3)]),z+1.26,z+4.64,'16343e')
    for i in range(5):
        y0=457.15+1.52*i
        m.bar((-53.35,y0),(-53.20,y0),z+1.28,z+4.66,.085,silver)
    for t in (3.96,4.64):m.bar((-53.22,457),(-53.22,463.36),z+t,z+t+.1,.18,silver)
    # The inner staircase handrails follow the eight risers.
    for y0 in (455.3,464.7):
        for j in (0,4,7):
            x0=-49.2-.37*j
            m.bar((x0,y0),(x0+.06,y0),z+.16*(1+j),z+1.11+.16*(1+j),.055,silver)
        m.face([(-49.2,y0,z+1.11),(-51.79,y0,z+2.23),(-51.79,y0,z+2.3),(-49.2,y0,z+1.18)],silver)
    # Enclosed bridge crossing the path to AB3, exterior surfaces only.
    m.solid(Polygon([(-56,459),(-43,460),(-43,463),(-56,462)]),z+5.38,z+8.61,'2d5f79')
    for t in (5.3,7.99):
        m.bar((-55,460.5),(-43,461.5),z+t,z+t+.65,3.25,silver)
    for j in range(5):
        m.bar((-80,450+j*4),(-63,450+j*4),h+.82,h+1.1,3,'415d6b')
    m.solid(Point(-71.5,470).buffer(3.65,quad_segs=5),h+.6,h+2.7,'bec0ba')
