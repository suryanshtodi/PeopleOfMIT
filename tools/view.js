// Neutral clay-and-colour viewer for modellers. The game's own renderer lives in game/render.
// real=1 adds the surface textures, the ground tiles and haze, for overview pictures.
import * as T from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
const q=new URLSearchParams(location.search);
const num=(k,d)=>q.has(k)?q.get(k).split(',').map(Number):d;
const up=([e,n,z])=>new T.Vector3(e,z,-n);
const r=new T.WebGLRenderer({antialias:true,preserveDrawingBuffer:true});
r.setSize(innerWidth,innerHeight);r.shadowMap.enabled=true;r.shadowMap.type=T.PCFSoftShadowMap;
r.toneMapping=T.ACESFilmicToneMapping;document.body.append(r.domElement);
const s=new T.Scene();s.background=new T.Color(0x9cc3dc);
s.add(new T.HemisphereLight(0xdcecff,0x8a7a62,1.6));
const sun=new T.DirectionalLight(0xfff0d8,3);sun.castShadow=true;sun.shadow.mapSize.set(2048,2048);sun.shadow.normalBias=.05;s.add(sun,sun.target);
export async function readMesh(url){
  const res=await fetch(url);if(!res.ok)throw Error(url+' '+res.status);
  const buf=await new Response(res.body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
  const n=new DataView(buf).getUint32(4,true),head=JSON.parse(new TextDecoder().decode(new Uint8Array(buf,8,n))),at=8+n;
  return {...head,groups:head.groups.map(g=>{
    const geo=new T.BufferGeometry(),p=new T.InterleavedBuffer(new Uint16Array(buf,at+g.off[0],g.nv*4),4);
    geo.setAttribute('position',new T.InterleavedBufferAttribute(p,3,0,true));
    geo.setAttribute('layer',new T.InterleavedBufferAttribute(p,1,3,false));
    geo.setAttribute('normal',new T.BufferAttribute(new Int8Array(buf,at+g.off[1],g.nv*4),4,true));
    geo.setAttribute('uv',new T.BufferAttribute(new Int16Array(buf,at+g.off[2],g.nv*2),2,false)); // 1/256 m
    geo.setAttribute('color',new T.BufferAttribute(new Uint8Array(buf,at+g.off[3],g.nv*4),4,true));
    geo.setIndex(new T.BufferAttribute(new (g.wide?Uint32Array:Uint16Array)(buf,at+g.off[4],g.ni),1));
    return [g.g,geo];
  })};
}
const M={
  solid:new T.MeshStandardMaterial({vertexColors:true,roughness:.85}),
  glass:new T.MeshStandardMaterial({vertexColors:true,roughness:.1,metalness:.6}),
  glow:new T.MeshBasicMaterial({vertexColors:true}), // rgb is stored as sRGB and decoded in the shader
  cut:new T.MeshBasicMaterial({vertexColors:true,transparent:true,opacity:.28,side:T.DoubleSide,depthWrite:false})};
for(const m of [M.solid,M.glass])m.onBeforeCompile=sh=>{ // faint 1 m grid to judge texture scale
  sh.vertexShader=sh.vertexShader.replace('#include <common>','#include <common>\nvarying vec2 vM;').replace('#include <begin_vertex>','#include <begin_vertex>\nvM=uv/256.;');
  sh.fragmentShader=sh.fragmentShader.replace('#include <common>','#include <common>\nvarying vec2 vM;').replace('#include <color_fragment>','#include <color_fragment>\ndiffuseColor.rgb=pow(diffuseColor.rgb,vec3(2.2));vec2 gg=abs(fract(vM)-.5);diffuseColor.rgb*=mix(1.,.9,step(.485,max(gg.x,gg.y)));');
};
const real=q.has('real');
if(real){
  const info=await (await fetch('/public/world/textures/layers.json')).json(),MATS=Object.keys(info),px=512,N=33; // same order as kit.MATS
  const data=new Uint8Array(px*px*4*N).fill(255),rep=new Float32Array(N).fill(32),cv=new OffscreenCanvas(px,px),cx=cv.getContext('2d',{willReadFrequently:true});
  for(const [i,m] of MATS.entries()){rep[i]=info[m].repeat;
    const b=await createImageBitmap(await (await fetch(`/public/world/textures/512/${m}_c.webp`)).blob(),{premultiplyAlpha:'none'});
    cx.clearRect(0,0,px,px);cx.drawImage(b,0,0);const d=cx.getImageData(0,0,px,px).data;for(let k=3;k<d.length;k+=4)d[k]=255;data.set(d,i*px*px*4);}
  const t=new T.DataArrayTexture(data,px,px,N);t.colorSpace=T.SRGBColorSpace;t.wrapS=t.wrapT=T.RepeatWrapping;t.minFilter=T.LinearMipmapLinearFilter;t.magFilter=T.LinearFilter;t.generateMipmaps=true;t.anisotropy=8;t.needsUpdate=true;
  M.solid.onBeforeCompile=sh=>{sh.uniforms.arr={value:t};sh.uniforms.rep={value:rep};
    sh.vertexShader=sh.vertexShader.replace('#include <common>','#include <common>\nattribute float layer;varying vec2 vM;flat varying float vL;').replace('#include <begin_vertex>','#include <begin_vertex>\nvM=uv/256.;vL=layer;');
    sh.fragmentShader=sh.fragmentShader.replace('#include <common>','#include <common>\nvarying vec2 vM;flat varying float vL;uniform highp sampler2DArray arr;uniform float rep[33];')
      .replace('#include <color_fragment>','#include <color_fragment>\ndiffuseColor.rgb=pow(diffuseColor.rgb,vec3(2.2))*texture(arr,vec3(vM/64.*rep[int(vL+.5)],floor(vL+.5))).rgb;');};
  s.background=new T.Color(0xbfd6e6);s.fog=new T.Fog(0xbfd6e6,500,2600);
  const g=await (await fetch('/public/world/ground.json')).json();
  for(const o of [...g.tiles,...g.backdrop]){const m=await readMesh('/public/world/ground/'+o.lods[0].f+'?'+o.lods[0].h);
    for(const [k,geo] of m.groups){const x=new T.Mesh(geo,M[k]);x.position.set(...m.o);x.scale.setScalar(m.s);x.receiveShadow=true;s.add(x);}}
}
const world=await (await fetch('/public/world/world.json')).json();
const names=(q.get('p')||'').split(',').filter(Boolean),lod=+(q.get('lod')||0);
const box=new T.Box3();let tris=0;
for(const p of world.pieces){
  if(names.length&&!names.some(n=>n.endsWith('*')?p.n.startsWith(n.slice(0,-1)):n===p.n))continue;
  const L=p.lods[Math.min(lod,p.lods.length-1)];tris+=L.t;
  const m=await readMesh('/public/world/pieces/'+L.f+'?'+L.h);
  for(const [g,geo] of m.groups){const o=new T.Mesh(geo,M[g]);o.position.set(...m.o);o.scale.setScalar(m.s);o.castShadow=g!=='cut';o.receiveShadow=true;s.add(o);}
  box.union(new T.Box3(new T.Vector3(...p.min),new T.Vector3(...p.max)));
}
const draw=(text,o)=>{ // simple sign stand-ins
  const c=document.createElement('canvas');c.width=512;c.height=Math.max(32,Math.round(512*o.h/o.w));const x=c.getContext('2d');
  if(o.style==='board'){x.fillStyle='#'+o.bg;x.fillRect(0,0,512,c.height);}x.fillStyle='#'+o.fg;x.textAlign='center';x.textBaseline='middle';
  x.font=`700 ${Math.min(c.height*.7,900/text.length)}px Arial`;x.fillText(text,256,c.height/2);const t=new T.CanvasTexture(c);t.colorSpace=T.SRGBColorSpace;return t;};
for(const o of world.signs){if(names.length&&!names.some(n=>n.endsWith('*')?world.pieces[o.i].n.startsWith(n.slice(0,-1)):n===world.pieces[o.i].n))continue;
  const m=new T.Mesh(new T.PlaneGeometry(o.w,o.h),new T.MeshBasicMaterial({map:draw(o.text,o),transparent:true}));m.position.copy(up(o.p));m.rotation.y=(o.deg+90)*Math.PI/180;s.add(m);}
if(q.has('spots'))for(const o of world.spots){const m=new T.Mesh(new T.ConeGeometry(.15,.5,6),new T.MeshBasicMaterial({color:0xff00aa}));m.position.copy(up(o.p)).y+=.25;s.add(m);}
if(q.has('solids')){ // collision overlay: green floors, red solids
  const {solids}=await import('/shared/solids-data.mjs');const f=new Float32Array(Uint8Array.from(atob(solids),c=>c.charCodeAt(0)).buffer);
  for(let i=0;i<f.length;){const k=f[i],n=f[i+1];
    if(k===0){const P=[];for(let j=0;j<n;j++)P.push(up([f[i+2+j*3],f[i+3+j*3],f[i+4+j*3]+.03]));i+=2+n*3;if(!box.containsPoint(P[0])&&names.length)continue;
      s.add(new T.LineLoop(new T.BufferGeometry().setFromPoints(P),new T.LineBasicMaterial({color:0x00ff66})));}
    else{const z0=f[i+2],z1=f[i+3],P=[];for(let j=0;j<n;j++)P.push([f[i+4+j*2],f[i+5+j*2]]);i+=4+n*2;if(!box.containsPoint(up([...P[0],z0+.2]))&&names.length)continue;
      for(const z of [z0,z1])s.add(new T.LineLoop(new T.BufferGeometry().setFromPoints(P.map(a=>up([...a,z]))),new T.LineBasicMaterial({color:0xff2020})));}}
}
const c=box.getCenter(new T.Vector3()),R=box.getSize(new T.Vector3()).length()/2;
if(!real&&!q.has('noground')){const g=new T.Mesh(new T.PlaneGeometry(4000,4000),new T.MeshStandardMaterial({color:0x7d8a63}));g.rotation.x=-Math.PI/2;g.position.y=num('gz',[box.min.y])[0]-.02;g.receiveShadow=true;s.add(g);}
const cam=new T.PerspectiveCamera(+(q.get('fov')||55),innerWidth/innerHeight,.1,5000);
const to=q.has('to')?up(num('to')):c;
if(q.has('from'))cam.position.copy(up(num('from')));
else{const a=(+(q.get('az')||215))*Math.PI/180,el=(+(q.get('el')||25))*Math.PI/180,d=R*(+(q.get('d')||1.9));cam.position.set(to.x+d*Math.cos(el)*Math.cos(a),to.y+d*Math.sin(el),to.z-d*Math.cos(el)*Math.sin(a));}
cam.lookAt(to);
sun.position.copy(to).add(new T.Vector3(-.6,.9,.45).multiplyScalar(300));sun.target.position.copy(to);
const S=num('sr',[R])[0];sun.shadow.mapSize.setScalar(real?4096:2048);
Object.assign(sun.shadow.camera,{left:-S,right:S,top:S,bottom:-S,near:1,far:900});sun.shadow.camera.updateProjectionMatrix();
const ctl=new OrbitControls(cam,r.domElement);ctl.target.copy(to);ctl.update();
const loop=()=>{r.render(s,cam);requestAnimationFrame(loop);};loop();
document.title=tris+' triangles';window.ready=true;
