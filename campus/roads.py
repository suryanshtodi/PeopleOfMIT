"""Build the road surface from the exact curves sampled by the vehicles."""
import json,subprocess
from pathlib import Path
import shapely as sh
from shapely.geometry import LineString,Polygon

def routes():
    js="""import {spine,spur,lanes,BUGGY_STOPS,stopIndices} from './drive.mjs';
    console.log(JSON.stringify({spine,spur,lanes,stops:BUGGY_STOPS.map(s=>stopIndices[s.wpIndex])}));"""
    return json.loads(subprocess.check_output(['node','--input-type=module','-e',js],cwd=Path(__file__).resolve().parent.parent))

route=routes()
main=LineString(route['spine'])
south=LineString([route['spine'][15],*route['spur']])
lanes=route['lanes']
track=LineString(lanes+[lanes[0]]).simplify(.12)
asphalt=sh.union_all([track.buffer(2.12,quad_segs=4),main.buffer(3.85),south.buffer(3.85)]).simplify(.09)
def road_zones():
    waiting=[]
    for i in route['stops']:
        x,y=lanes[i]
        a,b=lanes[i-3],lanes[i+3]
        dx,dy=b[0]-a[0],b[1]-a[1]
        length=(dx**2+dy**2)**.5
        def point(u,v):return x+(dx*u-dy*v)/length,y+(dy*u+dx*v)/length
        waiting.append(Polygon([point(u,v) for u,v in [(-5,2),(5,2),(4,4.7),(-4,4.7)]]))
    stripes=[]
    for line in [main,south]:
        for s in range(12,int(line.length)-10,9):
            stripes.append(LineString([line.interpolate(s),line.interpolate(s+3.3)]).buffer(.088,cap_style='flat'))
    paths=sh.union_all([LineString([(147,-376),(121,-376)]).buffer(1.8),
                        LineString([(-32,160),(-78,160)]).buffer(1.8)])
    workshops=LineString([(-65.6,399.21),(14.3,405.56)])
    paths=paths.union(workshops.buffer(5.6,cap_style='flat'))
    return [(sh.union_all(waiting),'d59c58'),(sh.union_all(stripes),'f1deb4'),
            (asphalt.union(workshops.buffer(3.1)),'4c5052'),(paths,'bd9474'),(asphalt.buffer(1.35,quad_segs=2).simplify(.15),'ad765d')]


def edging(m,level):
    # Painted kerb blocks on the hostel drive. Sample both ends on the slope.
    for a,b in [((98,-81),(91,-40)),((105,-133),(98,-81)),((91,-40),(81,-13))]:
        length=LineString([a,b]).length
        dx,dy=(b[0]-a[0])/length,(b[1]-a[1])/length
        for side in [-1,1]:
            def xyz(i,d,h):
                l=2+(length-4)*i/n
                x,y=a[0]+l*dx+d*side*dy,a[1]+l*dy-d*side*dx
                return (x,y,level(x,y)+h)
            n=round((length-4)/1.2)
            for i in range(n):
                c='f4ebda' if i%2 else '2a7956'
                m.face([xyz(i,3.82,-.14),xyz(i+1,3.82,-.14),xyz(i+1,3.82,.14),xyz(i,3.82,.14)],c)
                m.face([xyz(i,3.82,.14),xyz(i+1,3.82,.14),xyz(i+1,4.06,.14),xyz(i,4.06,.14)],c)
                if side==1:
                    m.face([xyz(i,5.4,-.1),xyz(i+1,5.4,-.1),xyz(i+1,5.4,.68),xyz(i,5.4,.68)],'3e7342')
                    m.face([xyz(i,5.4,.68),xyz(i+1,5.4,.68),xyz(i+1,6.1,.68),xyz(i,6.1,.68)],'72a447')
