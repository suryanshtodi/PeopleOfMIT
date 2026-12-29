// Terrain owner's viewer: ground tiles at their real lod distances, backdrop, pieces, simple plants and data overlays.
//   from=e,n,z to=e,n,z  z is height above the ground there. fov=60, lod=0..2 forces a lod, wire, plants, pieces, phys, trunks, lanes, top=e,n,width (map view)
import * as T from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
const q=new URLSearchParams(location.search),num=(k,d)=>q.has(k)?q.get(k).split(',').map(Number):d;
// Average albedo of each texture layer, in kit.MATS order, so own-colour layers read correctly.
const BASE=['ffffff','ffffff','ffffff','a4634a','6d4038','b5573c','ffffff','ffffff','a39787','5b4a44','d9cba8','9c5a4c','a5a097','4b4d4f','a39c90','5f7a35','b0693c','6b5a3c','8a8074',
  'b2473a','2f7a3c','ffffff','ffffff','8a6242','20283c','ffffff','ffffff','ffffff','e0c890','ffffff','ffffff','ffffff','ffffff'].map(c=>new T.Color('#'+c));
const r=new T.WebGLRenderer({antialias:true,preserveDrawingBuffer:true});
r.setSize(innerWidth,innerHeight);r.shadowMap.enabled=true;r.shadowMap.type=T.PCFSoftShadowMap;r.toneMapping=T.ACESFilmicToneMapping;document.body.append(r.domElement);
const s=new T.Scene();s.background=new T.Color(0xa9c8dc);s.fog=new T.FogExp2(0xb4cbd8,+(q.get('fog')||.00022));
s.add(new T.HemisphereLight(0xdcecff,0x8a7a62,1.7));
const sun=new T.DirectionalLight(0xfff0d8,3);sun.castShadow=true;sun.shadow.mapSize.set(4096,4096);sun.shadow.normalBias=.08;s.add(sun,sun.target);
async function read(url){
  const res=await fetch(url);if(!res.ok)throw Error(url+' '+res.status);
  const buf=await new Response(res.body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
  const n=new DataView(buf).getUint32(4,true),head=JSON.parse(new TextDecoder().decode(new Uint8Array(buf,8,n))),at=8+n;
  return head.groups.map(g=>{
    const geo=new T.BufferGeometry(),p=new T.InterleavedBuffer(new Uint16Array(buf,at+g.off[0],g.nv*4),4);
    geo.setAttribute('position',new T.InterleavedBufferAttribute(p,3,0,true));geo.setAttribute('layer',new T.InterleavedBufferAttribute(p,1,3,false));
    geo.setAttribute('normal',new T.BufferAttribute(new Int8Array(buf,at+g.off[1],g.nv*4),4,true));
    geo.setAttribute('uv',new T.BufferAttribute(new Int16Array(buf,at+g.off[2],g.nv*2),2,false));
    geo.setAttribute('color',new T.BufferAttribute(new Uint8Array(buf,at+g.off[3],g.nv*4),4,true));
    geo.setIndex(new T.BufferAttribute(new (g.wide?Uint32Array:Uint16Array)(buf,at+g.off[4],g.ni),1));
    const m=new T.Mesh(geo,M[g.g]);m.position.set(...head.o);m.scale.setScalar(head.s);m.castShadow=g.g!=='cut';m.receiveShadow=true;m.userData.tris=g.ni/3;return m;});
}
const M={solid:new T.MeshStandardMaterial({vertexColors:true,roughness:.9,wireframe:q.has('wire')}),glass:new T.MeshStandardMaterial({vertexColors:true,roughness:.1,metalness:.6}),
  glow:new T.MeshBasicMaterial({vertexColors:true}),cut:new T.MeshBasicMaterial({vertexColors:true,transparent:true,opacity:.28,side:T.DoubleSide,depthWrite:false})};
M.solid.onBeforeCompile=sh=>{sh.uniforms.base={value:BASE};
  sh.vertexShader=sh.vertexShader.replace('#include <common>','#include <common>\nattribute float layer;uniform vec3 base['+BASE.length+'];varying vec3 vB;varying vec2 vM;varying vec3 vW;').replace('#include <begin_vertex>','#include <begin_vertex>\nvB=base[int(layer+.5)];vM=uv/256.;vW=(modelMatrix*vec4(position,1.)).xyz;');
  sh.fragmentShader=sh.fragmentShader.replace('#include <common>',`#include <common>
varying vec3 vB;varying vec2 vM;varying vec3 vW;
float hh(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
float nn(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(hh(i),hh(i+vec2(1,0)),f.x),mix(hh(i+vec2(0,1)),hh(i+vec2(1,1)),f.x),f.y);}`)
  .replace('#include <color_fragment>','#include <color_fragment>\nfloat dd=length(vW-cameraPosition);diffuseColor.rgb=pow(diffuseColor.rgb,vec3(2.2))*vB*mix(1.,.72+.56*nn(vM*9.),clamp(1.-dd/60.,0.,1.))*(.86+.28*nn(vM*.9));');};
const G=await(await fetch('/public/world/ground.json')).json(),forced=q.has('lod')?+q.get('lod'):-1;
const gz=async u=>new Response((await fetch(u)).body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
const map=await gz('/public/world/'+G.map.f),W=G.map.w,H=G.map.h,HI=new Int16Array(map,W*H,W*H);
const level=(e,n)=>{const c=Math.floor(e-G.map.e0),k=Math.floor(n-G.map.n0);return c<0||k<0||c>=W||k>=H?-10:HI[k*W+c]/100;};
const at=([e,n,z])=>new T.Vector3(e,level(e,n)+z,-n);
let cam;const top=num('top');
if(top){const w=top[2],h=w*innerHeight/innerWidth;cam=new T.OrthographicCamera(-w/2,w/2,h/2,-h/2,1,3000);cam.position.set(top[0],1500,-top[1]);cam.up.set(0,0,-1);cam.lookAt(top[0],0,-top[1]);s.fog=null;}
else{cam=new T.PerspectiveCamera(+(q.get('fov')||60),innerWidth/innerHeight,.15,20000);cam.position.copy(at(num('from',[-60,-60,40])));}
const to=top?new T.Vector3(top[0],0,-top[1]):at(num('to',[0,0,1]));cam.lookAt(to);
let tris=0;const jobs=[];
const dist=t=>{const c=cam.position,d=k=>Math.max(t.min[k]-[c.x,c.y,c.z][k],[c.x,c.y,c.z][k]-t.max[k],0);return Math.hypot(d(0),d(1),d(2));};
for(const t of [...G.tiles,...G.backdrop]){const d=dist(t),l=forced>=0?forced:G.ranges.findIndex(x=>d<x),L=t.lods[Math.min(l,t.lods.length-1)];
  jobs.push(read('/public/world/ground/'+L.f+'?'+L.h).then(ms=>ms.forEach(m=>{tris+=m.userData.tris;if(L.f.startsWith('back'))m.castShadow=m.receiveShadow=false;s.add(m);})));}
if(q.has('pieces')){const w=await(await fetch('/public/world/world.json')).json();
  for(const p of w.pieces){const d=dist(p),l=p.ranges.findIndex(x=>d<(top?1e9:x));if(l<0)continue;jobs.push(read('/public/world/pieces/'+p.lods[top?p.lods.length-1:l].f).then(ms=>ms.forEach(m=>s.add(m))).catch(()=>{}));}}
await Promise.all(jobs);
if(q.has('plants')){const P=await(await fetch('/public/world/plants.json')).json(),o=new T.Object3D(),col=new T.Color();
  for(const [k,a] of Object.entries(P.species)){const d=P.info[k],n=a.length/6,crown=new T.InstancedMesh(new T.IcosahedronGeometry(1,1),new T.MeshStandardMaterial({color:'#'+d.color,roughness:1,flatShading:true}),n),
      trunk=new T.InstancedMesh(new T.CylinderGeometry(.7,1,1,6),new T.MeshStandardMaterial({color:d.painted?0xd8d2c4:0x6b5a48}),n);
    for(let i=0;i<n;i++){const [e,nn,z,yaw,sc,t]=a.slice(i*6,i*6+6),h=d.h*sc,w=d.w*sc/2,c=d.trunk?h*.38:0;
      o.rotation.set(0,yaw*Math.PI/180,0);o.position.set(e,z+(h+c)/2,-nn);o.scale.set(d.len?d.len*sc/2:w,(h-c)/2,w);o.updateMatrix();crown.setMatrixAt(i,o.matrix);crown.setColorAt(i,col.setScalar(.75+t/255*.5));
      o.position.set(e,z+c*.6,-nn);o.scale.set(d.trunk*sc,c*1.2||.01,d.trunk*sc);o.updateMatrix();trunk.setMatrixAt(i,o.matrix);}
    crown.castShadow=trunk.castShadow=crown.receiveShadow=true;s.add(crown);if(d.trunk)s.add(trunk);}}
if(q.has('phys')){const m=await import('/shared/ground-data.mjs'),b=x=>Uint8Array.from(atob(x),c=>c.charCodeAt(0)).buffer,v=new Float32Array(b(m.vertices)),p=new Float32Array(v.length);
  for(let i=0;i<v.length;i+=3){p[i]=v[i];p[i+1]=v[i+2]+.03;p[i+2]=-v[i+1];}const g=new T.BufferGeometry();g.setAttribute('position',new T.BufferAttribute(p,3));g.setIndex(new T.BufferAttribute(new Uint32Array(b(m.triangles)),1));s.add(new T.Mesh(g,new T.MeshBasicMaterial({color:0xff3080,wireframe:true})));}
if(q.has('lanes')){const m=await import('/shared/drive.mjs'),L=(p,c)=>s.add(new T.LineLoop(new T.BufferGeometry().setFromPoints(p.map(([e,n])=>at([e,n,.4]))),new T.LineBasicMaterial({color:c})));L(m.lanes,0xff00ff);
  for(const b of m.BUGGY_STOPS){const x=new T.Mesh(new T.ConeGeometry(1,4,8),new T.MeshBasicMaterial({color:0xffe000}));x.position.copy(at([b.x,b.y,3]));s.add(x);}}
const R=top?top[2]/1.4:+(q.get('sr')||170),f=top?to:cam.position.clone().lerp(to,Math.min(1,R*.6/cam.position.distanceTo(to)));sun.target.position.copy(f);sun.position.copy(f).add(new T.Vector3(-.62,.85,.5).multiplyScalar(600));
Object.assign(sun.shadow.camera,{left:-R,right:R,top:R,bottom:-R,near:1,far:1500});sun.shadow.camera.updateProjectionMatrix();
if(!top){const c=new OrbitControls(cam,r.domElement);c.target.copy(to);c.update();}
(function loop(){r.render(s,cam);requestAnimationFrame(loop);})();
document.title=Math.round(tris)+' ground triangles, '+r.info.render.calls+' calls';window.ready=true;
