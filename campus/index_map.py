"""North-up index and editable reference inventory for the exterior model."""
from build import data,buildings,footprint,here,route,SITES
import csv,math
from PIL import Image,ImageDraw,ImageFont
img=Image.new('RGB',(1940,2920),'#faf7ee')
d=ImageDraw.Draw(img)
ink='#1a3937'
def text(x,y,s,n=24,bold=False,c=ink,anchor='la'):
    f=ImageFont.truetype('arialbd.ttf' if bold else 'arial.ttf',n)
    d.text((x,y),s,font=f,fill=c,anchor=anchor)
def pt(p):return (round(530+1.5*p[0]),round(1450-1.5*p[1]))
text(68,56,'MIT MANIPAL',61,True)
text(69,130,'Campus exterior study   /   Heights estimated   /   North up',29)
d.line((68,189,1870,189),ink,3)
d.line((1330,230,1330,2740),'#c5cfc7',2)
for w,path in data['roads']:d.line([pt(q) for q in path],'#d2cabe',round(w*1.5),joint='curve')
for name,p,z in SITES:
    d.polygon([pt(q) for q in p.exterior.coords],fill='#7fa572')
    text(*pt(p.centroid.coords[0]),'Courts' if name.startswith('B') else 'Sports Park',16,True,anchor='mm')
d.line([pt(q) for q in route['lanes']],'#428986',4,joint='curve')
buildings.sort(key=lambda b:-footprint(b).centroid.y)
keys=[]
with (here/'buildings.csv').open('w',encoding='utf-8-sig',newline='') as out:
    writer=csv.writer(out)
    writer.writerow(['Map','Building','Geometry ID','Footprint source','East m','North m','Area m2','Estimated base vs plaza m','Levels','Levels source','Estimated eave height m'])
    for b in buildings:
        poly=footprint(b)
        tag=b['name']
        named=not tag.startswith('Annex')
        est=b['id'].startswith('estimate')
        for i,ring in enumerate(b['rings']):
            colour='#d79152' if est else '#22685e' if named else '#93a8a0'
            d.polygon([pt(p) for p in ring],fill='#faf7ee' if i else colour)
        if named:keys.append((tag,pt(poly.centroid.coords[0])))
        writer.writerow([len(keys) if named else '',tag,b['id'],'Approximate' if est else 'OpenStreetMap',round(poly.centroid.x,1),round(poly.centroid.y,1),round(poly.area),b['base'],b['floors'],b['levelsSource'],b['metres']])
x,y=pt((0,0))
d.ellipse((x-43,y-43,x+43,y+43),'#f1d7ac',ink,4)
text(x,y,'SP',24,True,anchor='mm')
text(1380,242,'BUILDING INDEX',32,True)
used=[(x,y)]
for i,(name,(x,y)) in enumerate(keys,1):
    X,Y=x,y
    for k in range(150):
        r=k*1.4
        X,Y=x+r*math.cos(k*2.4),y+r*math.sin(k*2.4)
        if all(math.hypot(X-a,Y-b)>38 for a,b in used):break
    used.append((X,Y))
    if r>10:d.line((x,y,X,Y),ink,3)
    d.ellipse((X-17,Y-17,X+17,Y+17),ink,'white',2)
    text(X,Y,str(i),18,True,'white','mm')
    text(1380,270+37*i,str(i).zfill(2),22,True,'#827762')
    text(1440,270+37*i,name,24)
text(1380,335+37*len(keys),'SP     Student Plaza',24,True)
for j,(c,s) in enumerate([('#22685e','Mapped building'),('#93a8a0','Unidentified footprint'),('#d79152','Approximate outline')]):
    y=2570+j*54
    d.rectangle((1380,y,1412,y+28),c)
    text(1436,y,s)
d.line((82,2660,232,2660),ink,7)
text(82,2680,'100 m',25,True)
d.line((68,2780,1870,2780),ink,2)
text(68,2810,'© OpenStreetMap contributors   /   openstreetmap.org/copyright   /   ODbL 1.0',24)
img.save(here/'plan.png')

