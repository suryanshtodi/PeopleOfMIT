"""Outdoor courts and south playing fields in east/north metres."""
from math import pi,sin,cos
from shapely.geometry import Point,LineString,box
from shapely.affinity import scale

COURTS=box(-128,142,-78,188)
PARK=box(-47,-513,121,-327)
SITES=[('Basketball Courts',COURTS,5.6),("Student's Sports Park",PARK,3.5)]
WHITE='f3f2df'

def paint(m,p,z,c=WHITE,width=.13):
    m.cap(p.difference(p.buffer(-width)),z,c)

def goal(m,x,y,z,w,h,d):
    for side in [-1,1]:
        u=x+side*w/2
        m.bar((u-.07,y),(u+.07,y),z,z+h,.13,WHITE)
        m.bar((u,y),(u,y+d),z,z+.08,.09,WHITE)
        m.bar((u,y+d),(u+.09,y+d),z,z+h,.07,'8caaa2')
        m.bar((u,y),(u,y+d),z+h-.05,z+h,.08,'b1bbaa')
    m.bar((x-w/2,y),(x+w/2,y),z+h-.07,z+h+.07,.13,WHITE)
    m.bar((x-w/2,y+d),(x+w/2,y+d),z+h-.08,z+h,.1,'95a5a4')

def courts(m,z,near):
    m.cap(box(-125,145,-81,185),z,'afaaa2')
    for x in [-113,-93]:
        y=165
        field=box(x-7.5,y-14,x+7.5,y+14)
        m.cap(field,z+.012,'a19e96')
        if not near:continue
        paint(m,field,z+.035)
        paint(m,Point(x,y).buffer(1.8,quad_segs=8),z+.035)
        m.cap(box(x-7.5,y-.065,x+7.5,y+.065),z+.035,WHITE)
        for side in (-1,1):
            v=y+side*14
            hoop=v-1.58*side
            key=box(x-2.45,v,x+2.45,v-5.8*side)
            m.cap(key,z+.02,'968f83')
            paint(m,key,z+.04)
            paint(m,Point(x,v-5.8*side).buffer(1.8,quad_segs=8),z+.04)
            arc=Point(x,hoop).buffer(6.75,quad_segs=12)
            m.cap(arc.difference(arc.buffer(-.12)).intersection(field),z+.035,WHITE)
            m.bar((x-.11,v+side),(x+.11,v+side),z,z+3.5,.22,'2c4148')
            m.bar((x,v+side),(x,v-side*1.2),z+3.34,z+3.52,.18,'405260')
            m.bar((x-.9,v-side*1.2),(x+.9,v-side*1.2),z+2.9,z+4.03,.08,WHITE)
            board=box(x-.31,z+3.04,x+.31,z+3.5)
            for a,b in zip(board.exterior.coords,board.exterior.coords[1:]):
                m.bar((a[0]-.025,v-side*1.25),(b[0]+.025,v-side*1.25),min(a[1],b[1]),max(a[1],b[1])+.045,.03,'b73f28')
            rim=Point(x,hoop).buffer(.265,quad_segs=4)
            m.solid(rim.difference(rim.buffer(-.05)),z+3,z+3.06,'e85525')

def grounds(m,z,near):
    x,y=75,-420
    oval=LineString([(x,y-42),(x,y+42)])
    m.cap(oval.buffer(44),z,'bb483f')
    m.cap(oval.buffer(35),z+.015,'296344')
    blue=box(-38,-432,22,-334)
    m.cap(blue,z,'184387')
    m.cap(scale(Point(-9,-474).buffer(34),1,1.04),z,'98a34e')
    m.cap(box(24,-495,28,-338),z,'beaa8d')
    if not near:return
    for lane in range(9):
        paint(m,oval.buffer(35+lane*1.11,quad_segs=13),z+.04,'e9b29c',.085)
    for i in range(10):
        a=y-52.5+i*10.5
        m.cap(box(x-32,a,x+32,a+10.5),z+.029,'296b47' if i%2 else '2d734d')
    for u,v,w,d in ((x,y,64,105),(-8,-383,55,91.4)):
        pitch=box(u-w/2,v-d/2,u+w/2,v+d/2)
        paint(m,pitch,z+.055)
        m.cap(box(u-w/2,v-.07,u+w/2,v+.07),z+.055,WHITE)
        if u==x:paint(m,Point(u,v).buffer(9.15),z+.055)
        for side in (-1,1):
            end=v+d/2*side
            if u==x:
                goal(m,u,end,z,7.32,2.44,1.75*side)
                for a,b in [(40.32,16.5),(18.32,5.5)]:
                    paint(m,box(u-a/2,end,u+a/2,end-b*side),z+.055)
                m.cap(Point(u,end-11*side).buffer(.21),z+.055,WHITE)
            else:
                goal(m,u,end,z,3.66,2.14,1.3*side)
                circle=LineString([(u-1.83,end),(u+1.83,end)]).buffer(14.63)
                m.cap(circle.difference(circle.buffer(-.15)).intersection(pitch),z+.055,WHITE)
                m.cap(box(u-w/2,end-22.9*side,u+w/2,end-22.9*side+.13),z+.055,WHITE)
    for i in range(4):
        m.solid(box(29+i*1.1,-438,30+i*1.1,-394),z,z+.38*(4-i),'ada798','ded5bc')
    for a in [-43,31,118]:
        for b in [-334,-505]:
            m.bar((a-.2,b),(a+.2,b),z,z+17,.4,'455760')
            m.bar((a-2,b),(a+2,b),z+16.5,z+18,.46,'36454d')
            for i in range(5):
                m.bar((a-1.88+.78*i,b),(a-1.24+.78*i,b),z+16.7,z+17.8,.52,'fff4c4')
