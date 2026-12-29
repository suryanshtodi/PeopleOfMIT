import {chromium,devices} from '@playwright/test';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import assert from 'node:assert/strict';
import fs from 'node:fs';
const fixture=`
import {registerHooks} from 'node:module';
registerHooks({load(url,context,next){
 const mod=next(url,context);
 if(url.endsWith('/pilot-store.mjs'))mod.source=String(mod.source).replace('id<=16','id<=24');
 if(url.endsWith('/scripts/play.mjs'))mod.source=String(mod.source).replace('Array(16)','Array(24)').replace('.length<16);','.length<24);').replace(/const spawn=occupants.*;/,'const spawn={x:5*Math.cos(occupants*Math.PI/12),z:5*Math.sin(occupants*Math.PI/12)};');
 if(url.endsWith('/scripts/play.mjs'))mod.source=mod.source.replace("let input=Buffer.alloc(0)", "const upstream=lag(),downstream=lag();let input=Buffer.alloc(0)").replace("socket.write(wsFrame(value))","downstream(()=>{if(!closed)socket.write(wsFrame(value))})").replace("socket.on('data',chunk=>{input=", "socket.on('data',chunk=>upstream(()=>{if(closed)return;input=").replace("catch{}});});","catch{}});}));");
 return mod;
}});
// A WebSocket preserves ordering even when successive packets have different delays.
globalThis.lag=()=>{
 const queue=[];
 function drain(){
   while(queue.length&&queue[0].at<=performance.now())queue.shift().fn();
   if(queue.length)setTimeout(drain,Math.max(1,queue[0].at-performance.now()));
 }
 return fn=>{
   queue.push({at:performance.now()+80+Math.random()*65,fn});
   if(queue.length===1)drain();
 };
};
await import('./scripts/play.mjs');`;
const srv=spawn(process.execPath,['--input-type=module','-e',fixture,'--','fixture','--local'],{env:{...process.env,PLAZA_DB:':memory:',PEOPLEOFMIT_PLAY_PORT:'4198',REALTIME_WS_URL:''},stdio:['ignore','pipe','inherit']});
await once(srv.stdout,'data');
const browser=await chromium.launch({channel:'msedge',args:['--max-active-webgl-contexts=48','--disable-background-timer-throttling','--disable-renderer-backgrounding']});
const pages=[],errors=[],bots=[];
const paired=process.env.PLAZA_PAIRED==='1';
const report=paired?'paired24':'rendered24';
try{
async function join(i){
 const p=await browser.newPage(i%2?{...devices['iPhone 13'],deviceScaleFactor:1}:{viewport:{width:800,height:500}});
 pages[i]=p;p.setDefaultTimeout(45000);
 p.on('pageerror',e=>errors.push(e.message));
 await p.route('**/play.js',async r=>{const response=await r.fetch();await r.fulfill({response,body:await response.text()+`
 window.qa={net:()=>[self,sequence,realtimePlayers.get(self)?.seq,performance.now()-clockOffset-lastSnapshot],count:()=>avatars.size,frames:[],start(){
 const pos=avatars.get(self).root.position,d=Math.atan2(pos.z,pos.x);
 angle=-Math.PI/2-d;
 const pad=document.querySelector('#pad'),rect=pad.getBoundingClientRect();
 const input=(down)=>navigator.maxTouchPoints?pad.dispatchEvent(new PointerEvent(down?'pointerdown':'pointerup',{pointerType:'touch',pointerId:7,clientX:rect.x+rect.width/2,clientY:rect.y+rect.height/2-45,bubbles:true})):window.dispatchEvent(new KeyboardEvent(down?'keydown':'keyup',{code:'KeyW'}));
 const run=()=>navigator.maxTouchPoints?document.querySelector('#run').click():window.dispatchEvent(new KeyboardEvent('keydown',{code:'ShiftLeft'}));
 const track=t=>{qa.frames.push([t,Math.hypot(pos.x,pos.z),renderer.info.render.frame,renderer.getContext().isContextLost(),renderer.info.render.calls,renderer.info.render.triangles,renderer.getPixelRatio(),...[...avatars.values()].map(a=>Math.hypot(a.root.position.x,a.root.position.z))]);if(!qa.stop||t<qa.stop+2500)requestAnimationFrame(track)};
 requestAnimationFrame(track);input(true);setTimeout(run,800);setTimeout(()=>{input(false);qa.stop=performance.now()},1750);
 },read:()=>[...avatars].map(([id,a])=>[id,a.root.position.x,a.root.position.z])};`})});
 await p.goto('http://127.0.0.1:4198/classic');await p.locator('[data-quick-test]').click();await p.waitForFunction(()=>window.qa?.count()>0);
}
if(paired){
 await join(0);await join(1);
 for(let i=2;i<24;i++){
   const res=await fetch('http://127.0.0.1:4198/join?account=demo',{method:'POST',headers:{'x-plaza':'1'}});
   const {token}=await res.json();
   const ws=new WebSocket('ws://127.0.0.1:4198/realtime');
   await once(ws,'open');ws.send(JSON.stringify({type:'join',token}));
   bots.push(ws);
 }
}else for(let i=0;i<24;i+=4){await Promise.all(Array.from({length:4},(_,j)=>join(i+j)));console.log('joined',i+4)}
const all=f=>Promise.all(pages.map(f));
await all(p=>p.waitForFunction(()=>qa.count()===24));
await pages[0].waitForTimeout(2500);
await all(p=>p.evaluate(()=>qa.start()));
for(const [index,ws] of bots.entries()){
 const d=(index+2)*Math.PI/12;
 let seq=0;
 for(const ms of [0,250,500,750,800,1050,1300,1550,1750]){
   setTimeout(()=>{const v=ms===1750?0:1;ws.send(JSON.stringify({type:'input',seq:++seq,stamp:performance.now(),x:v*Math.cos(d),z:v*Math.sin(d),sprint:ms>=800}))},ms);
 }
}
await all(p=>p.waitForFunction(()=>qa.frames.at(-1)?.[0]>qa.stop+2400));
const rows=await all(p=>p.evaluate(()=>({frames:qa.frames,stop:qa.stop,view:qa.read(),net:qa.net()})));
fs.mkdirSync("test-results",{recursive:true});
fs.writeFileSync('test-results/'+report+'-motion.json',JSON.stringify(rows));
const results=rows.map(({frames,stop,view},i)=>{
let back=0,reverse=0,peak=0,drift=0;
for(let j=1;j<frames.length;j++){
 const [t,r]=frames[j],delta=r-frames[j-1][1];
 if(delta<0){if(t>=stop)back-=delta;else reverse-=delta}
 peak=Math.max(peak,Math.abs(delta));
}
for(const [id,x,z] of view){const other=rows[0].view.find(v=>v[0]===id);drift=Math.max(drift,Math.hypot(x-other[1],z-other[2]))}
const intervals=frames.slice(1).map((f,j)=>f[0]-frames[j][0]).sort((a,b)=>a-b);
let peerBack=0;
for(let k=7;k<31;k++){
 let sum=0;
 for(let j=1;j<frames.length;j++)sum+=Math.max(0,frames[j-1][k]-frames[j][k]);
 peerBack=Math.max(peerBack,sum);
}
const moving=frames.filter(f=>f[0]<stop);
const movingFPS=(moving.length-1)*1000/(moving.at(-1)[0]-moving[0][0]);
return {i,movingFPS,peerBack,p95:intervals[Math.floor(intervals.length*.95)],calls:frames[0][4],triangles:frames[0][5],dpr:frames[0][6],fps:Math.round((frames.length-1)*1000/(frames.at(-1)[0]-frames[0][0])),draws:frames.at(-1)[2]-frames[0][2],lost:frames.some(f=>f[3]),back,reverse,peak,drift,r:frames.at(-1)[1]}});
fs.mkdirSync('test-results',{recursive:true});fs.writeFileSync('test-results/'+report+'.json',JSON.stringify({results,errors},null,2));
for(const group of [0,1]){
const a=results.filter(v=>v.i%2===group),max=k=>Math.max(...a.map(v=>v[k]));
console.log(group?'touch':'desktop',{minMovingFPS:Math.min(...a.map(v=>v.movingFPS)),peerBack:max("peerBack"),p95:max("p95"),calls:max("calls"),triangles:max("triangles"),dpr:max("dpr"),minFPS:Math.min(...a.map(v=>v.fps)),maxFPS:max('fps'),back:max('back'),reverse:max('reverse'),drift:max('drift'),peak:max('peak'),minRadius:Math.min(...a.map(v=>v.r)),maxRadius:max('r')})}
assert.deepEqual(errors,[]);assert.ok(results.every(v=>v.draws>0&&!v.lost&&v.r>10&&v.drift<.05&&v.back<.001&&v.reverse<.001&&v.peerBack<.001));
}finally{for(const ws of bots)ws.close();await browser.close();srv.kill()}