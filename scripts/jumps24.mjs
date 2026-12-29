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
 if(url.endsWith('/scripts/play.mjs'))mod.source=String(mod.source).replace('Array(16)','Array(24)').replace('.length<16);','.length<24);').replace(/const spawn=occupants.*;/,'const lane=account.id-1,d=[13,23,33,43,263,273,283,293,115,195,63,83,103,203,233,243,0,45,90,135,180,225,270,315][lane]*Math.PI/180,r=lane<8?24.42:lane<10?26.65:lane<16?23.6:3,spawn={x:r*Math.cos(d),z:r*Math.sin(d)};');
 if(url.endsWith('/scripts/play.mjs'))mod.source=mod.source.replace("let input=Buffer.alloc(0)", "const upstream=lag(),downstream=lag();let input=Buffer.alloc(0)").replace("socket.write(wsFrame(value))","downstream(()=>{if(!closed)socket.write(wsFrame(value))})").replace("socket.on('data',chunk=>{input=", "socket.on('data',chunk=>upstream(()=>{if(closed)return;input=").replace("catch{}});});","catch{}});}));");
 if(url.endsWith('/scripts/play.mjs'))mod.source=mod.source.replace('z:spawn.z,y:.6,dx','z:spawn.z,y:height(spawn.x,spawn.z),dx');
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
const paired=false;
const report='jumps24';
try{
async function join(i){
 const p=await browser.newPage(i%2?{...devices['iPhone 13'],deviceScaleFactor:1}:{viewport:{width:800,height:500}});
 pages[i]=p;p.setDefaultTimeout(45000);
 p.on('pageerror',e=>errors.push(e.message));
 await p.route('**/join?account=demo',route=>route.continue({url:'http://127.0.0.1:4198/join?account='+(i+1)}));
 await p.route('**/play.js',async r=>{const response=await r.fetch();await r.fulfill({response,body:await response.text()+`
 window.qa={face(){const pos=avatars.get(self).root.position;angle=-Math.PI/2-Math.atan2(pos.z,pos.x)+(self<=16?Math.PI:0)},net:()=>[self,sequence,realtimePlayers.get(self)?.seq,performance.now()-clockOffset-lastSnapshot],count:()=>avatars.size,frames:[],start(){
 const pos=avatars.get(self).root.position,d=Math.atan2(pos.z,pos.x);
 angle=-Math.PI/2-d+(self<=16?Math.PI:0);
 const pad=document.querySelector('#pad'),rect=pad.getBoundingClientRect();
 const input=(down)=>navigator.maxTouchPoints?pad.dispatchEvent(new PointerEvent(down?'pointerdown':'pointerup',{pointerType:'touch',pointerId:7,clientX:rect.x+rect.width/2,clientY:rect.y+rect.height/2-45,bubbles:true})):window.dispatchEvent(new KeyboardEvent(down?'keydown':'keyup',{code:'KeyW'}));
 const run=()=>navigator.maxTouchPoints?document.querySelector('#run').click():window.dispatchEvent(new KeyboardEvent('keydown',{code:'ShiftLeft'}));
 const track=t=>{qa.frames.push([t,Math.hypot(pos.x,pos.z),renderer.info.render.frame,renderer.getContext().isContextLost(),renderer.info.render.calls,renderer.info.render.triangles,renderer.getPixelRatio(),pos.y,height(pos.x,pos.z,pos.y),boom,...[...avatars.entries()].sort(([i],[j])=>i-j).map(([,a])=>a.root.position.y)]);if(!qa.stop||t<qa.stop+2500)requestAnimationFrame(track)};
 track(performance.now());run();input(true);
 setTimeout(()=>{
   if(navigator.maxTouchPoints)document.querySelector('#jump-btn').click();
   else window.dispatchEvent(new KeyboardEvent('keydown',{code:'Space'}));
 },55);setTimeout(()=>{input(false);qa.stop=performance.now()},1140);
 },read:()=>[...avatars].map(([id,a])=>[id,a.root.position.x,a.root.position.z])};`})});
 await p.goto('http://127.0.0.1:4198/classic');await p.locator('[data-quick-test]').click();await p.waitForFunction(()=>window.qa?.count()>0);
}
for(let i=0;i<24;i+=4){await Promise.all(Array.from({length:4},(_,j)=>join(i+j)));console.log('joined',i+4)}
const all=f=>Promise.all(pages.map(f));
await all(p=>p.waitForFunction(()=>qa.count()===24));
await all(p=>p.evaluate(()=>qa.face()));
await pages[0].waitForTimeout(5000);
await all(p=>p.evaluate(()=>qa.start()));
await all(p=>p.waitForFunction(()=>qa.frames.at(-1)?.[0]>qa.stop+2400));
const rows=await all(p=>p.evaluate(()=>({frames:qa.frames,stop:qa.stop,view:qa.read(),net:qa.net()})));
fs.mkdirSync("test-results",{recursive:true});
fs.writeFileSync('test-results/'+report+'-motion.json',JSON.stringify(rows));
const results=rows.map(({frames,view,net},i)=>{
 const id=net[0],start=frames[0][7],ys=frames.map(f=>f[7]),top=Math.max(...ys),final=frames.at(-1);
 let penetration=0,blocked=0,drift=0,remoteBounce=0;
 function rises(values){
   let up=0;
   for(let j=values.indexOf(Math.max(...values))+1;j<values.length;j++)up+=Math.max(0,values[j]-values[j-1]);
   return up;
 }
 for(const f of frames){if(f[8]===null)blocked++;else penetration=Math.max(penetration,f[8]-f[7])}
 for(const [uid,x,z] of view){
   const ref=rows[0].view.find(v=>v[0]===uid);
   drift=Math.max(drift,Math.hypot(x-ref[1],z-ref[2]));
   if(uid!==id)remoteBounce=Math.max(remoteBounce,rises(frames.map(f=>f[9+uid])));
 }
 return {id,touch:!!(i%2),start,top,end:final[7],ground:final[8],r:final[1],bounce:rises(ys),remoteBounce,penetration,blocked,drift,draws:final[2]-frames[0][2],lost:frames.some(f=>f[3])};
});
fs.writeFileSync('test-results/jumps24.json',JSON.stringify({results,errors},null,2));
for(const r of results)console.log([r.id,r.touch,r.start.toFixed(2),r.top.toFixed(2),r.end.toFixed(2),r.r.toFixed(1),r.bounce.toFixed(3),r.remoteBounce.toFixed(3),r.penetration.toFixed(3),r.blocked,r.drift.toFixed(3)].join(' '));
assert.deepEqual(errors,[]);
assert.ok(results.every(r=>r.draws>0&&!r.lost&&r.top>r.start+.32&&Math.abs(r.end-r.ground)<.01&&!r.blocked&&r.penetration<.02&&r.bounce<.02&&r.remoteBounce<.03&&r.drift<.05));
}finally{await browser.close();srv.kill()}