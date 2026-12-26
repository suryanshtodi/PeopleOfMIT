"""Rebuild web tiles and editable Blender input from site.json. Python 3.12."""
from pathlib import Path
from math import ceil, hypot, sin, cos, pi
from collections import defaultdict
import io, json, struct
import numpy as np
import shapely as sh
from shapely.geometry import Point, Polygon, LineString, box
from shapely.affinity import rotate
from PIL import Image,ImageDraw
here=Path(__file__).resolve().parent
out=here.parent/'public/models/campus'
out.mkdir(parents=True,exist_ok=True)
data=json.loads((here/'site.json').read_text(encoding='utf8'))
from details import add_sites,exterior
buildings=data['buildings']
add_sites(buildings)
for building in buildings:
    if building['name']=='Food Court 2':building['metres']=13.55
styles=dict(ivory='f5f1e5',cream='e9d9ba',rust='ae5137',modern='c56745',glass='d9dad4',library='c28062',
            tower='ead8be',gold='dfae58',plain='d5bfa2',clay='f0e4ce',court='e9b876',hall='f7b942')
size=2048
atlas=Image.new('RGB',(size,size),'#e4ddcc')
draw=ImageDraw.Draw(atlas)
palette={}
def colour(hexcode):
    if hexcode not in palette:
        i=len(palette)
        x,y=16+i%64*32,1928+16*(i//64)
        assert y+7<size
        draw.rectangle((x-15,y-7,x+15,y+7),'#'+hexcode)
        palette[hexcode]=(x/size,y/size)
    return palette[hexcode]
def start(style):
    n=list(styles).index(style)
    return (n%3)*680+10,(n//3)*480+6
# Repeated window bays shaded in the texture, with geometry for the larger projections.
for style,wall in styles.items():
    if style in {'ivory','modern','glass','court','tower'}:continue
    ox,oy=start(style)
    for j in range(12):
        for i in range(16):
            x,y=ox+i*40,oy+j*39
            def rect(a,b,c,d,col):draw.rectangle((x+a,y+b,x+c,y+d),'#'+col)
            rect(0,0,39,38,wall)
            rect(0,0,39,2,'887b69')
            rect(0,3,39,4,'b2a08a')
            glass=['34454c','3e5154','445657','2d4044','596360'][(j*17+i*7+i*j)%5]
            if style=='library':
                rect(2,2,37,32,'24495d')
                for t in [4,16,28]:rect(t,5,t+8,30,'3e6472')
                rect(0,33,39,38,'f3e6cf')
            elif style=='hall':
                rect(0,2,39,30,'214352')
                rect(1,4,18,29,'376375')
                rect(21,4,38,29,'396978')
                rect(0,25,39,27,'294a53')
                rect(0,31,39,32,'fcf3e0')
            elif style=='clay':
                rect(0,3,39,30,'564c44')
                rect(5,7,18,28,'2e3938')
                rect(26,8,35,23,'273335')
                rect(0,1,4,37,'ebe2d4')
                rect(0,23,39,24,'b2a99a')
                rect(0,26,39,35,'eee4d3')
                rect(0,36,39,38,'8f6352')
            else:
                w={'ivory':10,'tower':11,'rust':4,'library':3,'plain':8}.get(style,6)
                rect(w-2,8,41-w,29,'b79f84')
                rect(w,7,39-w,27,glass)
                rect(w,7,39-w,10,'1e2b2f')
                rect(19,10,20,27,'8d9086')
                rect(w,18,39-w,19,'26373b')
                rect(w-3,28,42-w,29,'f5e7cc')
                rect(w-2,30,41-w,31,'85745e')
                if style=='gold':rect(0,5,2,36,'ffdf91')
                if style=='rust':rect(0,33,39,34,'773520')

from academic import main_block, innovation, paint_academic
from ab5 import academic_five, paint_five
from foodcourt import food_court, paint_court
from towers import towers, paint_towers
from grades import grade_pads, make_level
from navigation import encode_ground
from fc2 import hall
from academic import academic_three
from sports import SITES,courts as basketball,grounds
from roads import road_zones,route,edging

for paint in (paint_academic,paint_five,paint_court,paint_towers):
    paint(draw)

LANDMARKS={'ivory':main_block,'modern':academic_five,'glass':innovation,
           'hall':hall,'court':food_court,'tower':towers}

class Mesh:
    def __init__(self): self.vertices=[];self.faces=[]
    def face(self,pts,c):
        uv=[colour(c)]*len(pts) if isinstance(c,str) else c
        n=len(self.vertices)
        self.vertices.extend((x,z,-y,u,v) for (x,y,z),(u,v) in zip(pts,uv))
        for k in range(2,len(pts)):self.faces.append((n,n+k-1,n+k))
    def wall(self,a,b,z,h,c):
        self.face([(*a,z),(*b,z),(*b,h),(*a,h)],c)
    def cap(self,poly,z,c):
        for tri in sh.constrained_delaunay_triangles(poly).geoms:
            self.face([(*p,z) for p in sh.orient_polygons(tri).exterior.coords[:-1]],c)
    def solid(self,poly,z,h,c,top=None):
        for a,b in edges(sh.orient_polygons(poly)):self.wall(a,b,z,h,c)
        self.cap(poly,h,top or c)
    def bar(self,a,b,z,h,width,c):
        self.solid(LineString([a,b]).buffer(width/2,cap_style='flat'),z,h,c)
    def join(self,other):
        n=len(self.vertices)
        self.vertices.extend(other.vertices)
        self.faces.extend((a+n,b+n,c+n) for a,b,c in other.faces)
def edges(p):
    for ring in [p.exterior,*p.interiors]:
        yield from zip(ring.coords,ring.coords[1:])
def mix(a,b,t):return tuple(x+(y-x)*t for x,y in zip(a,b))
def shift(a,v,d):return tuple(x+y*d for x,y in zip(a,v))
def footprint(b):return Polygon(b['rings'][0],b['rings'][1:])
def shell(b,near):
    m=Mesh()
    p=footprint(b)
    s=b['style'];name=b['name'];levels=b['floors'];z=b['base'];h=z+b['metres']
    if s in LANDMARKS:
        LANDMARKS[s](m,b,p,near)
        return m
    if name=='AB3':academic_three(m,p,z,h,near)
    exterior(m,b,p,near)
    tone=styles[s]
    roof={'clay':'b96746','rust':'ae9a82','cream':'c0b6a6','hall':'cfc3a8'}.get(s,'bcb5a8')
    if not near:
        m.solid(p,z-3,h,tone,roof)
        return m
    # Plinth, wall courses, parapets, bays and vertical fins.
    for a,e in edges(p):
        length=hypot(e[0]-a[0],e[1]-a[1])
        if length<.01:continue
        normal=((e[1]-a[1])/length,(a[0]-e[0])/length)
        m.wall(a,e,z-4,z+.34,'8b7968')
        step=3.45 if s=='clay' else 3.35
        count=max(1,round(length/step))
        blank=length<1.85
        if blank:m.wall(a,e,z+.34,h,tone)
        else:
            x,y=start(s)
            for i in range(0,count,16):
                end=min(count,i+16)
                u,v=(x+.5)/size,(y+.5)/size
                U,V=(x+40*(end-i)-.5)/size,(y+levels*39-.5)/size
                m.wall(mix(a,e,i/count),mix(a,e,end/count),z+.34,h,[(u,V),(U,V),(U,v),(u,v)])
        if p.area<310:continue
        m.wall(a,e,h,h+.55,'f4e7d0')
        m.wall(e,a,h,h+.55,'b3a990')
        if length>=6:
            if s in ['rust','library','clay','gold']:
                m.bar(a,e,h+.46,h+.63,.43,'f5eddc')
            if s in ['rust','library','clay']:
                for j in range(1,levels):
                    level=z+(h-z)*j/levels
                    m.bar(a,e,level-.19,level,.74,'e1d4ba' if s!='rust' else '86402f')
            if s in ['rust','gold']:
                stride=5 if s=='gold' else 4
                for i in range(0,count,stride):
                    v=mix(a,e,i/count)
                    m.bar(v,shift(v,normal,.42),z,h+.44,.55,'f6ebd9')
    m.cap(p,h,roof)
    if p.area>900 and s not in ['hall','clay']:
        v=sh.maximum_inscribed_circle(p,tolerance=.3).coords[0]
        x,y=v
        m.solid(box(x-3,y-2,x+3,y+2),h,h+2.15,tone,'a59b8e')
        for i in [-1.6,1.6]:
            m.solid(Point(x+i,y).buffer(1,quad_segs=3),h+2.15,h+3.3,'585852','78776f')
    if s=='clay':
        # A single connected pitched surface follows all corners and light wells.
        rim=p.buffer(.34,join_style='mitre',mitre_limit=2)
        ridge=p.buffer(-2.85,join_style='mitre',mitre_limit=2)
        high=h+1.84
        for tri in sh.constrained_delaunay_triangles(rim.difference(ridge)).geoms:
            pts=list(sh.orient_polygons(tri).exterior.coords[:-1])
            m.face([(x,y,h+.65 if rim.boundary.distance(Point(x,y))<.01 else high) for x,y in pts],roof)
        if not ridge.is_empty:m.cap(ridge,high,roof)
    if p.area>300:
        # Estimated street-facing doors. Keep the enclosure solid.
        a,e=max(zip(p.exterior.coords,p.exterior.coords[1:]),key=lambda pair:LineString(pair).length)
        length=hypot(e[0]-a[0],e[1]-a[1])
        v=((e[1]-a[1])/length,(a[0]-e[0])/length)
        def front(t,r):return shift(mix(a,e,.5+t/length),v,r)
        w=min(length*.29,4.5 if s in ['library','modern','court','rust'] else 2.65)
        m.bar(front(-w,.16),front(w,.16),z,z+3.03,.32,'5b4d44')
        m.bar(front(-w+.26,.34),front(w-.26,.34),z,z+2.7,.08,'213541')
        for i in [-1,0,1]:
            m.bar(front(i*w*.51,.4),front(i*w*.51,.45),z,z+2.78,.095,'c0bcaf')
        m.bar(front(-w-.4,.8),front(w+.4,.8),z+2.93,z+3.22,1.65,'f1dfc1')
        for side in [-1,1]:
            m.bar(front(side*w,1.25),front(side*w,1.57),z-.2,z+2.94,.32,'d8ccb4')
    if s=='library':
        for a,e in edges(p):
            L=hypot(e[0]-a[0],e[1]-a[1])
            if L<21:continue
            v=((e[1]-a[1])/L,(a[0]-e[0])/L)
            def wing(t,d):return shift(mix(a,e,.5+t/L),v,d)
            width=2.55
            m.bar(wing(-width,.22),wing(width,.22),z-.1,h+.56,.66,'394d50')
            for i in [-1,1]:
                m.bar(wing(i*width,.12),wing(i*width,.92),z-.1,h+.97,.39,'faebd6')
            for j in range(levels):
                level=z+j*b['metres']/levels
                m.bar(wing(-width,.6),wing(width,.6),level,level+.28,.24,'aaaa9f')
            m.bar(wing(-width-.33,.42),wing(width+.33,.42),h+.56,h+.98,1.39,'ebdecb')
    if s=='hall':
        for a,e in edges(p):m.bar(a,e,h-1.65,h+.3,.79,'eea73a')
    if name.startswith('Gate '):
        x,y=p.centroid.coords[0]
        m.solid(box(x-4.6,y-4.6,x+4.6,y+4.6),h+.46,h+.75,'d9c4a6')
    return m

def landscape():
    pads=grade_pads(buildings)
    level=make_level(buildings,np.asarray(data['grid']))
    domain=box(-310,-840,510,825)
    # Break the ground into coplanar road, verge, footpath and building pad regions.
    # AB1 portico and plaza approach.
    roads=data['roads']+[
        [2.4, [[-57,642],[-61,658],[-62,660]]],
        [2.4, [[-22,646],[-24,657],[-8.17,668.44]]],
        [2.4, [[26,18],[39,17],[53,20]]],
    ]
    zones=[]
    remaining=domain
    for shape,col in [*((area,'839261') for _,area,_ in SITES),*road_zones()]:
        zones.append((shape.intersection(remaining),col))
        remaining=remaining.difference(shape)
    for width,col in [(6,'545452'),(2.4,'b17b62')]:
        strips=[LineString(pts).buffer(w/2,quad_segs=2) for w,pts in roads if w==width]
        shape=sh.union_all(strips).simplify(.1).intersection(remaining)
        zones.append((shape,col))
        remaining=remaining.difference(shape)
    # Forecourts end at the exterior stairs. Cut them into the ground to avoid z fighting.
    paving=sh.union_all([
        Polygon([(-102,608),(-74,636),(-68,653),(-45,655),(-15,625),(-28,617),(-65,620),(-92,597)]),
        Polygon([(68,-87),(86,-83),(83,-69),(66,-72)]),
        Polygon([(118,-133),(139,-128),(140,-135),(120,-140)]),
        Polygon([(360,-207),(355,-171),(364,-170),(371,-202)]),
        Polygon([(-62,483),(-42,490),(-40,483),(-60,477)]),
        Polygon([(41,42),(53,-11),(62,-9),(54,47)]),
        Polygon([(-62,455),(-56,427),(-39,437),(-38,457),(-45,470)]),
        Polygon([(-58,477),(-43,480),(-47,453),(-58,451)]),
        Polygon([(-26,659),(-22,652),(-2,667),(-10,677)]),
    ]).intersection(remaining)
    zones.append((paving,'b6967e'))
    zones.append((remaining.difference(paving),'77935a'))
    pads_union=sh.union_all([p.buffer(.62,quad_segs=1) for p in pads])
    courts=sh.union_all([Polygon(ring) for b in buildings for ring in b['rings'][1:]])
    m=Mesh()
    def add_part(shape,c):
        for piece in sh.get_parts(shape):
            if piece.geom_type!='Polygon' or piece.area<.00001:continue
            for tri in sh.constrained_delaunay_triangles(piece).geoms:
                pts=list(sh.orient_polygons(tri).exterior.coords[:-1])
                if tri.area>.000001:m.face([(x,y,level(x,y)) for x,y in pts],c)
    for y in range(-840,825,20):
        for x in range(-310,510,20):
            cell=box(x,y,x+20,min(y+20,825))
            for shape,c in zones:
                if not shape.intersects(cell):continue
                region=shape.intersection(cell)
                add_part(region.difference(pads_union),c)
                pad=region.intersection(pads_union)
                add_part(pad.difference(courts),'ad9b81')
                add_part(pad.intersection(courts),'82965c')
    return m

def glb(path,parts):
    buf=bytearray()
    g=dict(asset=dict(version='2.0',generator='MIT exterior study',copyright=data['credit']),scenes=[dict(nodes=[])],
           scene=0,nodes=[],meshes=[],bufferViews=[],accessors=[],textures=[dict(source=0)],
           materials=[dict(name='Campus facade atlas',pbrMetallicRoughness=dict(baseColorTexture=dict(index=0),
                   metallicFactor=0,roughnessFactor=.85))])
    def view(raw):
        g['bufferViews'].append(dict(buffer=0,byteOffset=len(buf),byteLength=len(raw)))
        buf.extend(raw);buf.extend(bytes(-len(buf)%4))
        return len(g['bufferViews'])-1
    tex=io.BytesIO()
    if path.parent==out:
        g['images']=[dict(uri='facades.png')]
    else:
        atlas.save(tex,format='PNG',optimize=True)
        g['images']=[dict(bufferView=view(tex.getvalue()),mimeType='image/png')]
    def accessor(values,kind):
        a=dict(bufferView=view(values.tobytes()),componentType=5126 if kind!='SCALAR' else (5123 if values.itemsize==2 else 5125),count=len(values),type=kind)
        if kind=='VEC3':a.update(min=values.min(axis=0).tolist(),max=values.max(axis=0).tolist())
        g['accessors'].append(a)
        return len(g['accessors'])-1
    for name,m in parts.items():
        # Weld identical corners within each draw. Flat normals are computed on import.
        verts,remap=np.unique(np.asarray(m.vertices,dtype='<f4'),axis=0,return_inverse=True)
        faces=remap.reshape(-1)[np.asarray(m.faces)].astype('<u2' if len(verts)<65536 else '<u4')
        good=np.all(faces!=np.roll(faces,1,axis=1),axis=1)
        pos=accessor(verts[:,:3],'VEC3')
        uv=accessor(verts[:,3:],'VEC2')
        ix=accessor(faces[good].ravel(),'SCALAR')
        g['scenes'][0]['nodes'].append(len(g['nodes']))
        g['nodes'].append(dict(name=name,mesh=len(g['meshes'])))
        g['meshes'].append(dict(name=name,primitives=[dict(attributes=dict(POSITION=pos,TEXCOORD_0=uv),indices=ix,material=0)]))
    g['buffers']=[dict(byteLength=len(buf))]
    js=json.dumps(g,separators=(',',':')).encode()
    js+=b' '*(-len(js)%4)
    path.write_bytes(struct.pack('<4s4I',b'glTF',2,28+len(js)+len(buf),len(js),0x4e4f534a)+js+struct.pack('<II',len(buf),0x004e4942)+buf)
    return dict(file=path.name,bytes=path.stat().st_size,triangles=sum(a['count']//3 for a in g['accessors'] if a['type']=='SCALAR'),draws=len(parts))

def build():
    near=defaultdict(Mesh)
    low=defaultdict(Mesh)
    objects={}
    tiles={}
    for b in buildings:
        p=footprint(b)
        x,y=p.centroid.coords[0]
        key=f'zone-{int((x+360)//200)}-{int((840-y)//200)}'
        tiles.setdefault(key,[]).append(b['name'])
        m=shell(b,True)
        objects[b['name']]=m
        near[key].join(m)
        low[key].join(shell(b,False))
    for (name,area,z),make in zip(SITES,[basketball,grounds]):
        x,y=area.centroid.coords[0]
        key=f'zone-{int((x+360)//200)}-{int((840-y)//200)}'
        tiles.setdefault(key,[]).append(name)
        m=Mesh()
        make(m,z-.04,True)
        objects[name]=m
        near[key].join(m)
        make(low[key],z-.04,False)
    curbs=Mesh()
    edging(curbs,make_level(buildings,np.asarray(data['grid'])))
    objects['Hostel drive kerbs']=curbs
    near['zone-2-4'].join(curbs)
    # Share the shell index with Blender. The website only needs the much
    # smaller street centreline file for the interactive map.
    (here/'envelopes.json').write_text(json.dumps([{k:b[k] for k in ('id','name','metres','base','floors','levelsSource','style')} for b in buildings],indent=2),encoding='utf8')
    streets=[[[round(x,1),round(y,1)] for x,y in pts] for w,pts in data['roads'] if w==6]
    streets.extend([route['spine'],route['spur']])
    (out/'streets.mjs').write_text('// OpenStreetMap contributors, ODbL 1.0\nexport const streets='+json.dumps(streets,separators=(',',':'))+';\n',encoding='utf8')
    ground=landscape()
    encode_ground(out,ground,buildings)
    objects['Contour and roads']=ground
    glb(here/'exteriors.glb',objects)
    atlas.save(out/'facades.png',optimize=True)
    manifest=dict(texture='facades.png',origin=data['origin'],credit=data['credit'],units='metres, X east, Y up, -Z north',
                  ground=glb(out/'terrain.glb',{'Terrain':ground}),zones=[])
    for key,m in near.items():
        verts=np.asarray(m.vertices)[:,:3]
        manifest['zones'].append(dict(names=tiles[key],min=verts.min(0).tolist(),max=verts.max(0).tolist(),
            near=glb(out/(key+'.glb'),{key:m}),far=glb(out/(key+'-far.glb'),{key:low[key]})))
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf8')
    print(manifest['ground'],len(tiles),'tiles')
    for variant in ['near','far']:
        print(variant,{k:sum(z[variant][k] for z in manifest['zones']) for k in ['triangles','bytes','draws']})
if __name__=='__main__':build()

