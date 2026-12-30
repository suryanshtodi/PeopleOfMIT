// Streams building pieces (world.json) and terrain tiles (ground.json) by distance, with cross-faded levels of detail.
import * as T from 'three';
import {run} from './jobs.js';
import {MATS} from '../render/materials.js';
import {STATIC} from '../render/shadows.js';

const FADE=.4,base=new URL('../../public/world/',import.meta.url).href;
const getJson=async u=>{const r=await fetch(u);if(!r.ok)throw Error(r.status);return r.json();};

export async function createStream(ctx,mats){
  const root=new T.Group();root.name='world';root.matrixAutoUpdate=false;ctx.scene.add(root);
  const items=[],byName=new Map(),shown=new Set(),fades=[],ready=[],hooks={show:[],hide:[]};
  const S={root,items,world:{pieces:[],lights:[],signs:[],spots:[]},version:0,range:1,groundRange:1,jobs:6,hooks,busy:0,triangles:0,bytes:0,flat:null};
  const pool={};

  const add=(list,dir,kind,ranges)=>{for(const p of list){const lods=p.lods||[p];
    const it={n:p.n||p.name||lods[0].f,kind,dir,lods:lods.map(l=>({...l,state:0,fails:0,retry:0,data:null})),ranges:(p.ranges||ranges||[110,320,1500]).slice(),
      min:p.min,max:p.max,cur:-1,want:-1,group:p.group||'',i:items.length,d:1e9};
    while(it.ranges.length<it.lods.length)it.ranges.push(it.ranges.at(-1)*3);
    items.push(it);byName.set(it.n,it);}};
  try{S.world=await getJson(base+'world.json');add(S.world.pieces,base+'pieces/','piece');}catch(e){console.warn('world.json',e.message);}
  try{const g=await getJson(base+'ground.json');add(g.tiles,base+'ground/','ground',g.ranges);add(g.backdrop||[],base+'ground/','backdrop',[1e6]);S.ground=g;}catch(e){console.warn('ground.json',e.message);}
  if(!S.ground)root.add(S.flat=flatGround(mats.solid));

  function build(it,k,{head,buf,cols}){
    const g=new T.Group();g.matrixAutoUpdate=false;let bytes=0,tris=0;
    for(const q of head.groups){
      if(!q.ni||!mats[q.g])continue;
      const geo=new T.BufferGeometry(),p=new T.InterleavedBuffer(new Uint16Array(buf,q.off[0],q.nv*4),4);
      geo.setAttribute('position',new T.InterleavedBufferAttribute(p,3,0,true));
      geo.setAttribute('layer',new T.InterleavedBufferAttribute(p,1,3,false));
      geo.setAttribute('normal',new T.BufferAttribute(new Int8Array(buf,q.off[1],q.nv*4),4,true));
      geo.setAttribute('uv',new T.BufferAttribute(new Int16Array(buf,q.off[2],q.nv*2),2,false));
      geo.setAttribute('color',new T.BufferAttribute(new Uint8Array(buf,q.off[3],q.nv*4),4,true));
      geo.setIndex(new T.BufferAttribute(new (q.wide?Uint32Array:Uint16Array)(buf,q.off[4],q.ni),1));
      const b=q.box;geo.boundingBox=new T.Box3(new T.Vector3(b[0],b[1],b[2]),new T.Vector3(b[3],b[4],b[5]));
      geo.boundingSphere=geo.boundingBox.getBoundingSphere(new T.Sphere());
      const m=new T.Mesh(geo,mats[q.g]);m.userData.g=q.g;m.position.set(...head.o);m.scale.setScalar(head.s);m.updateMatrix();m.matrixAutoUpdate=false;
      m.castShadow=q.g!=='cut'&&(it.kind==='piece'||(it.kind==='ground'&&k===0));m.receiveShadow=true;m.name=it.n+'/'+q.g;if(it.kind!=='backdrop'&&q.g!=='cut')m.layers.enable(STATIC);
      if(q.g==='cut')m.renderOrder=5;
      g.add(m);bytes+=q.nv*20+q.ni*(q.wide?4:2);tris+=q.ni/3;
    }
    g.name=it.n+'.'+k;g.updateMatrixWorld(true);
    return {g,cols:cols||null,bytes,tris};
  }
  function fetchLod(it,k){
    const l=it.lods[k];l.state=1;S.busy++;
    run('mesh',[it.dir+l.f+(l.h?'?'+l.h:''),k===0]).then(d=>{l.raw=d;l.state=2;ready.push([it,k]);},e=>{
      l.state=0;l.fails++;l.retry=performance.now()+Math.min(30000,800*2**l.fails);if(l.fails<3)console.warn('world mesh',it.n,k,e.message);
    }).finally(()=>S.busy--);
  }
  function drop(it,k){const l=it.lods[k];if(!l.data)return;S.bytes-=l.data.bytes;for(const m of l.data.g.children)m.geometry.dispose();l.data=null;l.state=0;}
  const paint=(g,f)=>{for(const m of g.children){const key=m.userData.g;
    if(f===1){if(m.material!==mats[key]){(pool[key]??=[]).push(m.material);m.material=mats[key];}}
    else{if(m.material===mats[key])m.material=(pool[key]??=[]).pop()||mats[key].fader();m.material.mFade.value=f;}}};
  function show(it,k){
    const old=it.cur>=0?it.lods[it.cur].data:null,neu=k>=0?it.lods[k].data:null;
    for(let i=fades.length;i--;)if(fades[i].it===it)endFade(fades.splice(i,1)[0]);
    if(neu){root.add(neu.g);S.triangles+=neu.tris;}
    if(it.cur<0&&k>=0)shown.add(it);if(k<0)shown.delete(it);
    const was=it.cur;it.cur=k;S.version++;
    if(k===0&&was!==0)for(const f of hooks.show)f(it);if(was===0&&k!==0)for(const f of hooks.hide)f(it);
    const f={it,old,oldK:was,neu,t:0};if(S.instant||(!old&&it.d<25)){endFade(f);return;}
    fades.push(f);if(neu)paint(neu.g,.001);if(old)paint(old.g,1.0001);
  }
  function endFade(f){if(f.neu)paint(f.neu.g,1);if(f.old){paint(f.old.g,1);root.remove(f.old.g);S.triangles-=f.old.tris;f.it.lods[f.oldK].last=performance.now();}}

  const eye=new T.Vector3(),look=new T.Vector3();let next=0;
  const dist=it=>{const a=it.min,b=it.max,x=Math.max(a[0]-eye.x,0,eye.x-b[0]),y=Math.max(a[1]-eye.y,0,eye.y-b[1]),z=Math.max(a[2]-eye.z,0,eye.z-b[2]);return Math.sqrt(x*x+y*y+z*z);};
  S.update=(dt,now)=>{
    ctx.camera.getWorldPosition(eye);
    for(let i=fades.length;i--;){const f=fades[i];f.t+=dt/FADE;
      if(f.t>=1){endFade(f);fades.splice(i,1);S.version++;}
      else{if(f.neu)paint(f.neu.g,Math.max(f.t,.001));if(f.old)paint(f.old.g,1+Math.max(f.t,.0001));}}
    const t0=performance.now();
    while(ready.length&&performance.now()-t0<(S.instant?50:2.5)){const [it,k]=ready.shift(),l=it.lods[k];l.data=build(it,k,l.raw);l.raw=null;l.state=3;l.last=t0;S.bytes+=l.data.bytes;for(const f of S.loaded)f(it.n,k,l.data);}
    if(now<next)return;next=now+(S.instant?0:90);
    ctx.camera.getWorldDirection(look);
    const wants=[];
    for(const it of items){
      const d=it.d=dist(it);let w=-1;
      for(let k=0;k<it.lods.length;k++){const r=it.ranges[k]*(it.kind==='piece'?S.range:S.groundRange)*(it.cur>=0&&it.cur<=k?1.08:1);if(d<r){w=k;break;}}
      it.want=w;
      if(w<0){if(it.cur>=0)show(it,-1);}
      else if(it.cur!==w){
        if(it.lods[w].state===3)show(it,w);
        else{
          // while the right level loads, show whichever other level is already here
          if(it.cur<0||it.cur<w){const alt=it.lods.findIndex(l=>l.state===3);if(alt>=0&&it.cur<0)show(it,alt);}
          if(it.lods[w].state===0&&it.lods[w].retry<t0){
            const cx=(it.min[0]+it.max[0])/2-eye.x,cy=(it.min[1]+it.max[1])/2-eye.y,cz=(it.min[2]+it.max[2])/2-eye.z,l=Math.hypot(cx,cy,cz)||1,facing=(cx*look.x+cy*look.y+cz*look.z)/l;
            wants.push([d*(facing<0&&d>20?2.2:1)+(it.kind!=='piece'?-40:0)+(it.cur>=0?60:0),it,w]);
            // far away things first appear at their cheapest level, then sharpen
            const c=it.lods.length-1;if(it.cur<0&&w<c&&it.lods[c].state===0&&it.lods[c].retry<t0&&it.lods[w].b>60000)wants.push([d-50,it,c]);
          }}}
      for(let k=0;k<it.lods.length;k++){const l=it.lods[k];if(l.state===3&&k!==it.cur&&k!==w&&t0-(l.last||0)>(k===2?120000:20000)&&!fades.some(f=>f.it===it))drop(it,k);}
    }
    wants.sort((a,b)=>a[0]-b[0]);
    for(const [,it,k] of wants){if(S.busy>=S.jobs)break;if(it.lods[k].state===0)fetchLod(it,k);}
    S.pending=wants.length+S.busy+ready.length;
  };
  /** Share of the pieces within `rad` metres of the camera that stand at their final level; a file that failed does not count against it. */
  S.near=rad=>{let all=0,done=0;for(const it of items)if(it.kind!=='backdrop'&&it.want>=0&&it.d<rad){all++;if(it.cur===it.want||it.lods[it.want].fails)done++;}return all?done/all:0;};
  S.loaded=[];S.pending=1;S.shown=shown;S.fades=fades;
  S.setMaterials=m=>{for(const k in m){mats[k]=m[k];}for(const it of items)for(const l of it.lods)if(l.data)for(const o of l.data.g.children)o.material=mats[o.userData.g];for(const k in pool)delete pool[k];if(S.flat)S.flat.material=mats.solid;};

  // ---- queries on near geometry -------------------------------------------------------------------
  const near=function*(x0,x1,z0,z1){for(const it of shown){const c=it.lods[0].data?.cols;if(!c||it.max[0]<x0||it.min[0]>x1||it.max[2]<z0||it.min[2]>z1)continue;yield c;}};
  /** Appends nine numbers per triangle near `pos` to `out` and returns the triangle count. */
  S.collectColliders=(pos,r,out)=>{let n=0;
    for(const c of near(pos.x-r,pos.x+r,pos.z-r,pos.z+r)){const seen=new Set(),cl=q=>Math.max(0,Math.min(c.nx-1,Math.floor(q)));
      for(let z=cl((pos.z-r-c.z)/c.cell);z<=cl((pos.z+r-c.z)/c.cell);z++)for(let x=cl((pos.x-r-c.x)/c.cell);x<=cl((pos.x+r-c.x)/c.cell);x++)
        for(let i=c.start[z*c.nx+x],e=c.start[z*c.nx+x+1];i<e;i++){const t=c.list[i];if(seen.has(t))continue;seen.add(t);const a=t*9,v=c.v;
          if(Math.max(v[a+1],v[a+4],v[a+7])<pos.y-r||Math.min(v[a+1],v[a+4],v[a+7])>pos.y+r)continue;
          for(let k=0;k<9;k++)out.push(v[a+k]);n++;}}
    return n;};
  const hit=(v,a,o,d)=>{ // Moeller-Trumbore, both sides
    const e1x=v[a+3]-v[a],e1y=v[a+4]-v[a+1],e1z=v[a+5]-v[a+2],e2x=v[a+6]-v[a],e2y=v[a+7]-v[a+1],e2z=v[a+8]-v[a+2];
    const px=d.y*e2z-d.z*e2y,py=d.z*e2x-d.x*e2z,pz=d.x*e2y-d.y*e2x,det=e1x*px+e1y*py+e1z*pz;if(Math.abs(det)<1e-9)return -1;
    const k=1/det,tx=o.x-v[a],ty=o.y-v[a+1],tz=o.z-v[a+2],u=(tx*px+ty*py+tz*pz)*k;if(u<0||u>1)return -1;
    const qx=ty*e1z-tz*e1y,qy=tz*e1x-tx*e1z,qz=tx*e1y-ty*e1x,w=(d.x*qx+d.y*qy+d.z*qz)*k;if(w<0||u+w>1)return -1;
    return (e2x*qx+e2y*qy+e2z*qz)*k;};
  /** Distance to the first near triangle along a unit direction, or `max`. */
  S.raycast=(o,d,max=50)=>{let best=max;const ex=o.x+d.x*max,ez=o.z+d.z*max;
    for(const c of near(Math.min(o.x,ex),Math.max(o.x,ex),Math.min(o.z,ez),Math.max(o.z,ez))){
      const steps=Math.max(1,Math.ceil(Math.hypot(d.x,d.z)*max/(c.cell*.5)));let last=-1;
      for(let s=0;s<=steps;s++){const t=max*s/steps;if(t-c.cell>best)break;
        const x=Math.floor((o.x+d.x*t-c.x)/c.cell),z=Math.floor((o.z+d.z*t-c.z)/c.cell);if(x<0||z<0||x>=c.nx||z>=c.nx)continue;const q=z*c.nx+x;if(q===last)continue;last=q;
        for(let i=c.start[q],e=c.start[q+1];i<e;i++){const h=hit(c.v,c.list[i]*9,o,d);if(h>1e-4&&h<best)best=h;}}}
    return best;};
  const down=new T.Vector3(0,-1,0),from=new T.Vector3();
  /** Height of the first surface under (x, y, z), or null. */
  S.raycastDown=(x,z,y=200,drop=400)=>{const t=S.raycast(from.set(x,y,z),down,drop);return t<drop?y-t:null;};
  S.dispose=()=>{for(const it of items)for(let k=0;k<it.lods.length;k++)drop(it,k);root.removeFromParent();};
  return S;
}

/** Grass plane for the time before terrain exists. */
function flatGround(mat){
  const n=32,q=64,pos=[],nor=[],uv=[],col=[],lay=[],ix=[],L=MATS.indexOf('grass');
  for(let j=0;j<n;j++)for(let i=0;i<n;i++){const b=pos.length/3,x=(i-n/2)*q,z=(j-n/2)*q;
    for(const [a,c] of [[0,0],[1,0],[1,1],[0,1]]){pos.push(x+a*q,-.05,z+c*q);nor.push(0,1,0);uv.push(a*q*256,-c*q*256);col.push(255,255,255,255);lay.push(L);}
    ix.push(b,b+2,b+1,b,b+3,b+2);}
  const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(pos,3));g.setAttribute('normal',new T.Float32BufferAttribute(nor,3));g.setAttribute('uv',new T.Float32BufferAttribute(uv,2));
  g.setAttribute('color',new T.BufferAttribute(new Uint8Array(col),4,true));g.setAttribute('layer',new T.Float32BufferAttribute(lay,1));g.setIndex(ix);
  const m=new T.Mesh(g,mat);m.receiveShadow=true;m.name='flat-ground';return m;
}
