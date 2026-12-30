// Real renderer on its own, with a fly camera. Coordinates are east,north,up in metres.
//   from=e,n,z to=e,n,z fov=60   or   p=ab3 az=215 el=20 d=1.6 (same framing as tools/view.js; h=1.7 eye above ground instead of el)
//   strike=.05 lightning of that age in s, with bearing=30 (degrees from north) and far=900 m
//   perf keeps the loop running after the shot is ready; otherwise it stops so that the capture is quick
//   t=17.5 hour   rain=.6 wet=1 cloud=.4 wind=.5 thunder=1   q=low|medium|high|ultra   eye (from z is height above ground)
// Keys: WASD move, Q E down up, Shift fast, drag to look, [ ] change the hour, R rain, H hide text.
import * as T from 'three';
import {create} from '/game/render/index.js';
const q=new URLSearchParams(location.search),num=(k,d)=>q.has(k)?q.get(k).split(',').map(Number):d,one=(k,d)=>q.has(k)?+q.get(k):d;
const canvas=document.getElementById('c'),r=new T.WebGLRenderer({canvas,antialias:false,powerPreference:'high-performance',preserveDrawingBuffer:q.has('shot')});
const scene=new T.Scene(),camera=new T.PerspectiveCamera(one('fov',62),innerWidth/innerHeight,.12,6000),lists={};
const bus={on:(k,f)=>{(lists[k]??=[]).push(f);return ()=>{};},emit:(k,d)=>{for(const f of lists[k]||[])f(d);return d;}};
const rain=one('rain',0),clock={hour:one('t',16),weather:{rain,wet:one('wet',Math.min(1,rain*1.6)),cloud:one('cloud',rain?.6+.4*rain:.32),wind:one('wind',.2+.5*rain),thunder:one('thunder',0)},strike:q.has('strike')?{id:1,age:one('strike',.05),bearing:one('bearing',0),distance:one('far',900)}:null,now:()=>Date.now()};
if(!q.has('q')&&q.has('shot'))q.set('q','high');
const ctx={T,scene,camera,renderer:r,canvas,bus,clock,query:q,settings:{values:{quality:q.get('q')||'auto'}},width:innerWidth,height:innerHeight};
const gfx=window.gfx=await create(ctx);window.ctx=ctx;if(q.has('noshadow'))gfx.shadows().enabled=false;
const up=([e,n,z])=>new T.Vector3(e,z,-n);let to=new T.Vector3(0,3,0);
const names=(q.get('p')||'').split(',').filter(Boolean),match=p=>names.some(n=>n.endsWith('*')?p.n.startsWith(n.slice(0,-1)):n===p.n);
if(q.has('from')){const f=num('from');if(q.has('eye'))f[2]=(f[2]||1.7)+gfx.groundHeight(f[0],-f[1]);camera.position.copy(up(f));const t=num('to',[0,0,3]);if(q.has('eye'))t[2]=(t[2]??1.7)+gfx.groundHeight(t[0],-t[1]);to=up(t);}
else{const b=new T.Box3();for(const p of gfx.stream.world.pieces)if(names.length?match(p):/plaza/.test(p.n))b.union(new T.Box3(new T.Vector3(...p.min),new T.Vector3(...p.max)));
  if(b.isEmpty())b.set(new T.Vector3(-30,0,-30),new T.Vector3(30,8,30));b.getCenter(to);const R=b.getSize(new T.Vector3()).length()/2,a=one('az',215)*Math.PI/180,el=one('el',25)*Math.PI/180,d=R*one('d',1.9);
  camera.position.set(to.x+d*Math.cos(el)*Math.cos(a),to.y+d*Math.sin(el),to.z-d*Math.cos(el)*Math.sin(a));
  if(q.has('h'))camera.position.y=gfx.groundHeight(camera.position.x,camera.position.z)+one('h',1.7);}
camera.lookAt(to);
const e=new T.Euler(0,0,0,'YXZ').setFromQuaternion(camera.quaternion),keys=new Set(),v=new T.Vector3(),hud=document.getElementById('hud');if(q.has('shot'))hud.style.display='none';
addEventListener('keydown',k=>{keys.add(k.code);if(k.key==='[')clock.hour=(clock.hour+23.75)%24;if(k.key===']')clock.hour=(clock.hour+.25)%24;if(k.key==='r'){const w=clock.weather;w.rain=w.rain?0:.8;w.wet=w.rain?1:.6;w.cloud=w.rain?1:.35;}if(k.key==='h')hud.hidden=!hud.hidden;});
addEventListener('keyup',k=>keys.delete(k.code));addEventListener('blur',()=>keys.clear());
canvas.addEventListener('pointermove',m=>{if(m.buttons&1){e.y-=m.movementX*.0032;e.x=Math.max(-1.55,Math.min(1.55,e.x-m.movementY*.0032));}});
addEventListener('resize',()=>{camera.aspect=innerWidth/innerHeight;camera.updateProjectionMatrix();gfx.resize(innerWidth,innerHeight);});
const shot=q.has('shot');gfx.stream.instant=shot;
let last=performance.now(),frames=0,quiet=0,t0=last,slow=16;const times=[];window.times=times;
let still=false;
function loop(now){
  if(!still)requestAnimationFrame(loop);const ms=now-last,dt=Math.min(.1,ms/1000);last=now;slow+=(ms-slow)*.05;times.push(ms);if(times.length>400)times.shift();
  const s=(keys.has('ShiftLeft')?45:9)*dt;v.set((keys.has('KeyD')?1:0)-(keys.has('KeyA')?1:0),(keys.has('KeyE')?1:0)-(keys.has('KeyQ')?1:0),(keys.has('KeyS')?1:0)-(keys.has('KeyW')?1:0)).multiplyScalar(s);
  camera.quaternion.setFromEuler(e);camera.position.add(v.applyQuaternion(camera.quaternion));
  if(shot&&frames>2&&quiet===0&&gfx.ready()){gfx.snap();}
  gfx.update(shot?1/30:dt,now);gfx.render(shot?1/30:dt,now);frames++;
  if(gfx.ready())quiet++;else quiet=0;
  if(quiet>(shot?+(q.get('settle')||24):60)){window.ready=true;still=shot&&!q.has('perf');}
  if(frames%20===0){const s=gfx.stats();hud.textContent=`${s.tier} x${s.scale} ${s.width}x${s.height}  ${slow.toFixed(1)} ms  gpu ${s.gpuMs}  cpu ${s.cpuMs}\n${s.calls} calls  ${(s.triangles/1e6).toFixed(2)} M tris  ${s.pieces} parts  ${s.pending} pending\n${s.gpu}\nhour ${clock.hour.toFixed(2)}  at ${camera.position.x.toFixed(1)},${(-camera.position.z).toFixed(1)},${camera.position.y.toFixed(1)}`;}
}
requestAnimationFrame(loop);
/** Frames one at a time, each waited for: total ms (script + graphics card) and script ms alone. Not disturbed by queueing. */
window.bench=async(n=40)=>{
  still=true;await new Promise(f=>setTimeout(f,120));const gl=r.getContext(),px=new Uint8Array(4),sync=()=>gl.readPixels(0,0,1,1,gl.RGBA,gl.UNSIGNED_BYTE,px),js=[],all=[];
  for(let i=0;i<n+6;i++){sync();const a=performance.now();gfx.update(1/60,performance.now());gfx.render(1/60,performance.now());const b=performance.now();sync();const c=performance.now();if(i>5){js.push(b-a);all.push(c-a);}if(i%10===9)await new Promise(f=>setTimeout(f,0));}
  const mid=a=>+a.sort((x,y)=>x-y)[a.length>>1].toFixed(2),s=gfx.stats();return `total ${mid(all)} ms (best tenth ${all[all.length*.1|0].toFixed(1)}, worst ${all[all.length*.9|0].toFixed(1)}), script ${mid(js)} ms, ${s.calls} calls ${(s.triangles/1e6).toFixed(2)}M tris, ${s.tier} x${s.scale} ${s.width}x${s.height}`;
};
