"""Food Court 2. The tower-side approach is one storey below the doors."""
from shapely.geometry import Polygon
from shapely import constrained_delaunay_triangles,orient_polygons
from academic import frame

def hall(m,b,p,near):
    z=b['base']
    a,e=p.exterior.coords[5:7]
    pt,_=frame(a,e)
    def bow(t,d=0):
        return pt(t,d-.0057*(t-16)**2)
    def slab(t,u,left,right,lo,hi,color,top=None):
        poly=Polygon([bow(t,left),bow(t,right),bow(u,right),bow(u,left)])
        m.solid(poly,z+lo,z+hi,color,top)
    def side(t,u,d,lo,hi,color):
        m.wall(bow(t,d),bow(u,d),z+lo,z+hi,color)

    # Retain the survey's western returns. Replace the eastern chord with a bowed entry.
    count=24 if near else 12
    nodes=[-14+60*i/count for i in range(count+1)]
    arc=[bow(t,-5.3) for t in nodes]
    back=list(p.exterior.coords[:4])
    shell=Polygon(back+arc)
    m.solid(shell,z-3,z+3.45,'b4a899')
    for t,u in zip(nodes,nodes[1:]):
        slab(t,u,-5.4,.25,-2.5,3.48,'ab998a','c8b6a2')
        slab(t,u,-5.4,-2.8,3.46,4.36,'e3c6a4','af917f')
        side(t,u,-5.3,4.36,12.68,'1c3945')
        side(t,u,-5.28,11.23,12.7,'f2d2a5')
        slab(t,u,-5.55,.15,12.6,13.55,'e9a444','f3ead5')
        m.face([(*bow(k,v),z+12.6) for k,v in [(t,-5.55),(u,-5.55),(u,.15),(t,.15)]],'d99540')
    def ridge(x,y):
        return z+6.95+6.6*max(0,min(1,1+((x-a[0])*.982+(y-a[1])*.189+5.3)/34))
    for v,w in zip(back,back[1:]+[arc[0]]):
        m.face([(*v,z+3.4),(*w,z+3.4),(*w,ridge(*w)),(*v,ridge(*v))],'e7d7c0')
    end=arc[-1]
    m.face([(*end,z+3.4),(*back[0],z+3.4),(*back[0],ridge(*back[0])),(*end,ridge(*end))],'ede1cf')
    for tri in constrained_delaunay_triangles(shell).geoms:
        m.face([(x,y,ridge(x,y)) for x,y in orient_polygons(tri).exterior.coords[:-1]],'e8dfcd')
    if not near:return

    # Glazed triangular return and the projecting yellow rake above it.
    for v,w in [(back[-1],arc[0]),(arc[-1],back[0])]:
        at,length=frame(v,w)
        for j in range(1,11):
            t=length*j/12
            u=t+length/12-.12
            m.wall(at(t,.05),at(u,.05),z+4,z+6.24,'295863')
            m.face([(*at(t,.05),z+6.62),(*at(u,.05),z+6.62),
                    (*at(u,.05),ridge(*at(u,0))-.38),(*at(t,.05),ridge(*at(t,0))-.38)],'365d66')
        m.face([(*at(0,.14),ridge(*v)-.26),(*at(length,.14),ridge(*w)-.26),
                (*at(length,.14),ridge(*w)+.16),(*at(0,.14),ridge(*v)+.16)],'e89c4d')

    for j,t in enumerate(nodes[:-1]):
        u=nodes[j+1]
        for row,color in enumerate(['47808a','26444e','203844','33525b']):
            if 9<=t<=20:color=['78b1ae','519497','2d5058','6499a1'][row]
            side(t+.045,u-.045,-5.25,4.49+row*1.68,6.08+row*1.68,color)
        if t<9 or t>20:
            # Bronze fins widen above the dark windows, beneath the roof.
            for d,shade in [(0,'ae6534'),(.24,'bc7640')]:
                m.face([(*bow(t+d,r),z+h) for r,h in [(-5.3,4.31),(-3.26,4.31),(-2.5,12.62),(-5.3,12.62)]],shade)
            m.face([(*bow(t,-3.26),z+4.31),(*bow(t+.24,-3.26),z+4.31),
                    (*bow(t+.24,-2.5),z+12.62),(*bow(t,-2.5),z+12.62)],'e1a462')
    for t in [9,11.45,13.9,16.35,18.8,21.25]:
        slab(t,t+.14,-5.25,-5,4.32,12.6,'d9cfb9')
        m.face([(*bow(t,-5),z+9.6),(*bow(t,-.85),z+8.31),
                (*bow(t+.09,-.85),z+8.31),(*bow(t+.09,-5),z+9.6)],'695842')
    for j in range(2):
        t=13.05+1.96*j
        side(t,t+1.92,-5.16,4.32,7.24,'25515e')
        slab(t+.08,t+.14,-5.17,-5.05,4.52,7.25,'c3d6ce')
        slab(t+.9,t+.95,-5.1,-5.02,5.3,6.12,'dbd8c7')
    for i in range(5):
        slab(9+2.45*i,11.45+2.45*i,-5.25,-.82,8.08,8.26,'e6dfcc','62919a')
    for i in range(6):
        slab(11,19,-3.1+i*.31,-2.78+i*.31,3.47,4.35-i*.145,'846f63','a28e7d')
    # Split flights rise from the lower drive to one shared landing.
    slab(12,17,.22,2.34,3.1,3.48,'aa9988')
    for t in [12.3,16.4]:slab(t,t+.3,.26,2.19,-1,3.22,'998a76')
    for t in [12,14.5,16.9]:slab(t,t+.07,2.24,2.32,3.48,4.49,'69746d')
    for v in (3.81,4.15,4.48):m.bar(bow(12,2.27),bow(17,2.27),z+v,z+v+.05,.05,'d2d4c7')
    for t,sgn in [(12,-1),(17,1)]:
        for j in range(20):
            l=t+sgn*j*.335
            h=3.48-.174*j
            slab(l,l+sgn*.335,.31,2.29,h-.42,h,'87796c','af9c87')
            if j%4==0:
                for d in [.36,2.24]:slab(l,l+.068,d,d+.06,h-.08,h+1,'626762')
        for d in [.37,2.25]:
            for h in [.52,1.03]:
                for k in range(4):
                    l=t+sgn*k*1.675
                    r=l+sgn*1.675
                    high=z+3.48-.87*k+h
                    m.face([(*bow(l,d),high),(*bow(r,d),high-.87),(*bow(r,d),high-.79),(*bow(l,d),high+.08)],'d2d4c7')
    for t,u in zip(nodes,nodes[1:]):
        if 11<=t<18.5:continue
        slab(t,t+.085,.08,.16,3.47,4.6,'6c685c')
        for h in [3.8,4.16,4.51]:
            m.bar(bow(t,.1),bow(u,.1),z+h,z+h+.055,.065,'b5b8b5')
