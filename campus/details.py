"""Street-level additions. Keep the source survey separate from inferred geometry."""
from math import hypot, sin, cos, pi
import shapely as sh
from shapely.geometry import Polygon, box, Point
from shapely.affinity import rotate

def add_sites(buildings):
    # Estimated envelopes adjacent to the Nakshatra pins. The academic kiosks
    # occupy the open lane in front of NLH, clear of the mapped building.
    for b in buildings:
        if b['id']=='6115982':b['name']='Apoorva Mess'
    for name,x,y,w,d,angle,base in [
        ('Ananya Mess',13,222,18,11,13,6.4),
        ('Ashraya Mess',47,104,18,11,12,0.2),
        ('Om Xerox row',-51,484.6,20,3.4,18.8,7.36),
        ('Campus Cafe',-11,491,8,4,18,6.65)
    ]:
        site=rotate(box(x-w/2,y-d/2,x+w/2,y+d/2),angle)
        assert not any(site.intersects(Polygon(b['rings'][0])) for b in buildings), name
        buildings.append(dict(id='estimate-'+name,name=name,floors=1,style='plain',
            metres=3.6 if d<5 else 4.1,levelsSource='estimate',base=base,
            rings=[[(round(a,2),round(b,2)) for a,b in site.exterior.coords[:-1]]]))

def exterior(m,b,p,near):
    name=b['name']
    z=b['base']
    h=z+b['metres']
    if name=='Food Court 2':
        # A single shallow convex white roof over the polygonal yellow fascia.
        # Clip the strips to the angled ends rather than filling the bounding box.
        rim=p.buffer(.55,join_style='mitre')
        def roof(x,y):return h+.63+2.35*max(0,1-((x-339)/27)**2)
        n=10 if near else 3
        for j in range(n):
            strip=rim.intersection(box(311+j*55/n,-230,311+(j+1)*55/n,-150))
            for tri in sh.constrained_delaunay_triangles(strip).geoms:
                m.face([(x,y,roof(x,y)) for x,y in tri.exterior.coords[:-1]],'ede9dc' if j%2 else 'e6e3d9')
            for a,e in zip(strip.exterior.coords,strip.exterior.coords[1:]):
                if rim.boundary.distance(Point((a[0]+e[0])/2,(a[1]+e[1])/2))<.002:
                    m.face([(*a,h),(*e,h),(*e,roof(*e)),(*a,roof(*a))],'edaa36')
        if near:
            # Recessed dark glazing and white mullions along the eastern slope.
            a,e=p.exterior.coords[4:6]
            def at(t,s):return (a[0]+(e[0]-a[0])*t+s,a[1]+(e[1]-a[1])*t+.2*s)
            m.wall(at(.04,.14),at(.96,.14),z+.4,h-1.65,'294250')
            m.bar(at(.03,1.3),at(.97,1.3),z+3.4,z+3.67,2.7,'f3e4c9')
            for i in range(11):
                t=.04+.092*i
                m.bar(at(t,.15),at(t,.38),z+.05,h-1.63,.17,'e4dbca')
    if not near:return
    if name in ('AB2','Block 18','Block 19','Block 20','Block 21 S','Block 21 N','Block 22','Block 13'):
        for a,e in zip(p.exterior.coords,p.exterior.coords[1:]):
            dx,dy=e[0]-a[0],e[1]-a[1]
            length=hypot(dx,dy)
            if length<17:continue
            def at(t,s):return a[0]+t*dx+s*dy/length,a[1]+t*dy-s*dx/length
            # Deep stairwell recesses set off by light projecting edge fins.
            for t in ([.25,.75] if length>48 else [.5]):
                w=1.55/length
                m.wall(at(t-w,.05),at(t+w,.05),z+.34,h,'354953')
                for k in (t-w,t+w):m.bar(at(k,.01),at(k,.64),z,h+.58,.24,'ece1d1')
                for i in range(1,b['floors']+1):
                    y=z+(h-z)*i/b['floors']
                    m.wall(at(t-w,.14),at(t+w,.14),y-.62,y,'9d6046' if name=='AB2' else 'c9b4a1')
    if name.endswith('Mess') or name in ('Campus Cafe','Om Xerox row','Annapoorna'):
        a,e=p.exterior.coords[0:2]
        if name in ('Ananya Mess','Ashraya Mess','Om Xerox row','Campus Cafe'):
            a,e=p.exterior.coords[3],p.exterior.coords[0]
        if name=='Adithya Mess':a,e=p.exterior.coords[2:4]
        if name=='Apoorva Mess':a,e=p.exterior.coords[:2]
        L=hypot(e[0]-a[0],e[1]-a[1])
        def at(t,s):return (a[0]+(e[0]-a[0])*t+(e[1]-a[1])*s/L,a[1]+(e[1]-a[1])*t-(e[0]-a[0])*s/L)
        n=3 if name=='Om Xerox row' else max(1,round(L/5))
        for i in range(n):
            left,right=(i+.04)/n,(i+.96)/n
            # Reflected sky, transom, and sliding windows. The serving bays
            # stay closed shells, with a tiled apron below the counter.
            m.wall(at(left,.06),at(right,.06),z+.25,z+2.9,'233843')
            mid=(left+right)/2
            for lo,hi in [(left,mid),(mid,right)]:
                m.wall(at(lo,.071),at(hi,.071),z+1.17,z+2.15,'456673' if lo==left else '3a5662')
                m.face([(*at(lo,.074),z+1.55),(*at(hi,.074),z+1.93),
                        (*at(hi,.074),z+2.14),(*at(lo,.074),z+2.14)],'61808b')
            for level in (1.1,2.14,2.48):
                m.wall(at(left,.09),at(right,.09),z+level,z+level+.055,'acb9b4')
            for k in (1,2,3):
                t=left+(right-left)*k/4
                m.wall(at(t-.03/L,.1),at(t+.03/L,.1),z+1.05,z+2.5,'c4c5ba')
            # Roll-up shutter, serving ledge and a small posted notice.
            if i==0 or name=='Om Xerox row':
                for j in range(5):
                    m.wall(at(left,.135),at(mid,.135),z+2.15-j*.09,z+2.23-j*.09,'968675')
            if name=='Om Xerox row' or i==1:
                for k,color in enumerate(['e3ddd2','ddae60','edd9ba']):
                    u=mid+.18/L+k*.39/L
                    m.wall(at(u,.155),at(u+.31/L,.155),z+1.43,z+1.88,color)
            m.wall(at(left,.61),at(right,.61),z+.12,z+.25,'a26953')
            m.wall(at(left,.61),at(right,.61),z+.85,z+.99,'89513b')

            m.bar(at(left,.28),at(right,.28),z+.05,z+1,.62,'d1ae86')
            m.bar(at(left,.31),at(right,.31),z+1,z+1.08,.74,'fff1dc')
            c=['235779','a75034','25675c'][i%3] if name=='Om Xerox row' else '97452e'
            m.bar(at(left,.36),at(right,.36),z+2.6,z+3.54,.68,c)
            m.face([(*at(left,.1),z+2.77),(*at(right,.1),z+2.77),(*at(right,1.7),z+2.48),(*at(left,1.7),z+2.48)],c)
            m.wall(at(left,1.7),at(right,1.7),z+2.37,z+2.49,c)
            for t in (left,right):m.bar(at(t,.08),at(t,.2),z,z+3.6,.14,'f7ebd8')
        m.bar(at(0,.12),at(1,.12),h,h+.23,.62,'eee2c9')

