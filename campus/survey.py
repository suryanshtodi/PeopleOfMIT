"""Extract exterior footprints and terrain, with Student Plaza at (0, 0)."""
import gzip, json, sys, xml.etree.ElementTree as ET
from pathlib import Path
import numpy as np
from shapely.geometry import Polygon, LineString

from shapely import orient_polygons
here=Path(__file__).resolve().parent
src=Path(sys.argv[1])
root=ET.parse(src/'campus.osm')
lon,lat=74.793324,13.347325
def project(x,y):
    return (round((float(x)-lon)*108329.5,2),round((float(y)-lat)*110633.5,2))
nodes={n.get('id'):project(n.get('lon'),n.get('lat')) for n in root.iter('node')}
def tags(w):return {t.get('k'):t.get('v') for t in w.iter('tag')}
ways={w.get('id'):(tags(w),[nodes[n.get('ref')] for n in w.iter('nd')]) for w in root.iter('way')}
campus=Polygon(ways['171870089'][1]).buffer(0)
dem=np.frombuffer(gzip.open(src/'terrain.gz').read(),'>i2').reshape(3601,3601)
def sample(x,y):
    c=(lon+x/108329.5-74)*3600
    r=(14-lat-y/110633.5)*3600
    i,j=int(r),int(c)
    return sum(float(dem[i+a,j+b])*(1-abs(i+a-r))*(1-abs(j+b-c)) for a in [0,1] for b in [0,1])
ref=sample(0,0)
def height(x,y):return round(sample(x,y)-ref,2)
# Names cross-checked against Nakshatra and the two aerial tours.
records={
 '186263424':('Workshop 3',1,'plain'),'408570365':('Workshop 1',1,'plain'),
 '408570426':('Workshop 4',1,'plain'),'408570438':('Workshop 2',1,'plain'),
 '408612989':('Library south wing',4,'library'),
 '3833343':('AB1',4,'ivory'),'364434830':('AB2',6,'cream'),
 '364433280':('AB3',4,'rust'),'186259823':('AB4 Innovation Centre',6,'glass'),
 '3833342':('AB5',7,'modern'),'186263437':('Central Library',5,'library'),
 '186259825':('NLH',3,'cream'),'186263439':('Chemical Block',4,'cream'),
 '1279985829':('KEF',4,'library'),'186260324':('Food Court 1',3,'court'),
 '1174034502':('Food Court 2',2,'hall'),'524421532':('Block 19',5,'gold'),
 '524421533':('Block 18',5,'gold'),'524421534':('Block 20',5,'gold'),
 '186260309':('Block 7',4,'cream'),'408597541':('Utility',1,'plain'),
 '408501654':('SP Workshop',2,'plain'),'408612867':('Department of Design',4,'cream'),
 '613492726':('Faculty quarters',4,'cream'),'408597527':('Block 8',4,'cream'),
 '613492727':('Block 21 N',5,'gold'),'613492728':('Block 21 S',5,'gold'),
 '1461499639':('Block 22',5,'gold'),'186260308':('Block 13',5,'gold'),
}
features=[]
def add(key,t,p):
    if p.area<8 or not campus.covers(p.representative_point()):return
    p=orient_polygons(p.buffer(0).simplify(.12))
    if p.geom_type!='Polygon':return
    x,y=p.centroid.coords[0]
    label=t.get('name','Annex '+key)
    floors=int(t.get('building:levels',1 if p.area<500 else 2))
    style='plain' if floors==1 else 'cream'
    if label[0].isdigit() and 'Block' in label:
        num=int(label.split('th')[0].split('st')[0].split('rd')[0].split('nd')[0])
        if num<=6:style='clay';floors=int(t.get('building:levels',4))
        elif num in (14,15,16,17):style='tower'
        else:style='gold';floors=int(t.get('building:levels',4))
    label,floors,style=records.get(key,(label,floors,style))
    pitch=3.15 if style in ['gold','clay','tower'] else 3.85
    if style=='hall':pitch=4.6
    features.append(dict(id=key,name=label,floors=floors,style=style,metres=round(pitch*floors,2),
        levelsSource='MTTN level count' if label in ('AB2','AB4 Innovation Centre') else 'OSM' if 'building:levels' in t else 'estimate',
        base=height(x,y),rings=[list(r.coords)[:-1] for r in [p.exterior,*p.interiors]]))
for r in root.iter('relation'):
    t=tags(r)
    if 'building' not in t:continue
    rings=[ways[i.get('ref')][1] for i in r.iter('member') if i.get('role')=='outer']
    holes=[ways[i.get('ref')][1] for i in r.iter('member') if i.get('role')=='inner']
    if len(rings)==1:add(r.get('id'),t,Polygon(rings[0],holes))
roads=[]
for k,(t,p) in ways.items():
    if 'building' in t and k not in ['706734277','706734278'] and len(p)>2:add(k,t,Polygon(p))
    if 'highway' in t:
        line=LineString(p).intersection(campus)
        for q in getattr(line,'geoms',[line]):
            if q.geom_type=='LineString' and q.length>2:
                roads.append([2.4 if t['highway'] in ('steps','footway','path','pedestrian') else 6,list(q.coords)])
# Approximate missing envelope and gate structures from reference map positions.
for label,x,y,w,d,angle,n in [
    ('Block 23',139,639,33,15,4,5),('First year workshop',36,325,19,51,3,1),
    ('Gate 1',-171,622,6,6,5,1),('Gate 3',-216,-63,6,6,0,1),
    ('Gate 4',-274,-281,7,6,0,1),('Gate 5',-282,-509,8,6,0,1),
    ('Gate 8',92,780,7,6,0,1),('Mechanical workshops',39,417,23,40,2,1),
    ('Automotive workshop',61,376,15,36,2,1),('Robotics workshops',141,430,48,15,0,1),
    ('CNC workshops',179,471,44,14,0,1)]:
    from shapely.affinity import rotate
    from shapely.geometry import box
    poly=rotate(box(x-w/2,y-d/2,x+w/2,y+d/2),angle)
    if any(poly.intersection(Polygon(b['rings'][0],b['rings'][1:])).area>.01 for b in features):continue
    features.append(dict(id='estimate-'+label,name=label,floors=n,style='plain' if n==1 else 'gold',
        metres=n*3.4,levelsSource='estimate',base=height(x,y),rings=[[(round(a,2),round(b,2)) for a,b in poly.exterior.coords[:-1]]]))
from grades import calibrate
calibrate(features)
doc=dict(credit='© OpenStreetMap contributors, ODbL 1.0 | https://www.openstreetmap.org/copyright',
    origin=[lon,lat,round(ref,2)],buildings=features,roads=roads,
    grid=[[height(x,y) for x in range(-360,541,15)] for y in range(-855,841,15)])
(here/'site.json').write_text(json.dumps(doc,separators=(',',':')),encoding='utf8')
print('origin',doc['origin'],len(features),'buildings',len(roads),'road segments')
for b in features:
    if not b['name'].startswith('Annex'):print(b['name'],b['floors'],b['base'])


