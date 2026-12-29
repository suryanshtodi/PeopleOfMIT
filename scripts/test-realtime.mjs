import {chromium,devices} from '@playwright/test';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import assert from 'node:assert/strict';
const srv=spawn(process.execPath,['scripts/play.mjs','--local'],{env:{...process.env,PLAZA_DB:':memory:',PEOPLEOFMIT_PLAY_PORT:'4196'}});
await once(srv.stdout,'data');
const browser=await chromium.launch({channel:'msedge'});
const slow=!!process.env.PLAZA_SLOW;
try{
const errors=[],pages=[];
for(const options of [{viewport:{width:1024,height:640}},{...devices['iPhone 13'],deviceScaleFactor:1}]){
 const p=await browser.newPage(options);pages.push(p);
 p.setDefaultTimeout(9000);
 p.on('pageerror',e=>{errors.push(e.message);console.log(e.message)});
 await p.addInitScript(delay=>{
 window.WebSocket=class extends WebSocket{
 constructor(...args){super(...args);this.inTime=this.outTime=0}
 defer(key,fn){if(!delay)return fn();const t=performance.now();this[key]=Math.max(this[key]+1,t+80+Math.random()*65);setTimeout(fn,this[key]-t)}
 send(data){this.defer('outTime',()=>{if(this.readyState===1)super.send(data)})}
 addEventListener(type,f,...args){super.addEventListener(type,type==='message'?e=>this.defer('inTime',()=>f(e)):f,...args)}
 };
 },slow);
 await p.route('**/play.js',async r=>{const response=await r.fetch();await r.fulfill({response,body:await response.text()+`
 window.qa={face(d){angle=(-90-d)*Math.PI/180},frames:[],read(){return [...avatars].map(([id,a])=>[id===self,a.root.position.x,a.root.position.z,a.root.position.y,a.sitting])}};
 qa.shout=()=>[...avatars].some(([id,a])=>id!==self&&a.intent==='Hey Machaa!');function logFrame(t){qa.frames.push([t,qa.read()]);requestAnimationFrame(logFrame)}logFrame();`})});
 await p.goto('http://127.0.0.1:4196/classic');
 await p.locator('[data-quick-test]').click();
 await p.waitForFunction(()=>window.qa?.read().length);
}
const [a,b]=pages,wait=t=>a.waitForTimeout(t),both=f=>Promise.all(pages.map(f));
await both(p=>p.waitForFunction(()=>qa.read().length===2));
const shot=(p,name)=>p.screenshot({path:'test-results/qa-'+name+'.jpg',quality:76});
await shot(a,'spawn');await shot(b,'phone');
await a.keyboard.down('q');await wait(300);await shot(a,'wheel');await a.keyboard.up('q');
const cdp=await b.context().newCDPSession(b),box=await b.locator('#pad').boundingBox();
const touch=down=>cdp.send('Input.dispatchTouchEvent',{type:down?'touchStart':'touchEnd',touchPoints:down?[{x:box.x+box.width/2,y:box.y+box.height/2-45}]:[]});
await both(p=>p.evaluate(()=>{qa.face(283);qa.frames=[]}));
await a.keyboard.down('w');await touch(true);await wait(900);
await a.keyboard.down('Shift');await b.locator('#run').dispatchEvent('click');await wait(1800);
await both(p=>p.evaluate(()=>qa.released=performance.now()));
await touch(false);await a.keyboard.up('w');await a.keyboard.up('Shift');await wait(1400);
for(const p of pages)console.log(await p.evaluate(()=>({end:qa.read(),motion:[true,false].map(local=>{
const vs=[];let prev,back=0,after=0;
for(const [t,list] of qa.frames){const q=list.find(v=>v[0]===local);if(!q)continue;if(prev&&q[2]>prev.z){if(t<qa.released)back+=q[2]-prev.z;else after+=q[2]-prev.z;}if(prev&&t-prev.t>5)vs.push((prev.z-q[2])*1000/(t-prev.t));prev={t,z:q[2]}}
return [vs.length,vs.filter(v=>v<-.2).length,Math.max(...vs).toFixed(2),back.toFixed(3),after.toFixed(3)]})})));
const views=await both(p=>p.evaluate(()=>qa.read().sort((a,b)=>a[1]-b[1])));
for(let i=0;i<2;i++)assert.ok(Math.hypot(views[0][i][1]-views[1][i][1],views[0][i][2]-views[1][i][2])<.05,'Views converge after release');
await shot(b,'run');await shot(a,'steps');
await a.keyboard.down('w');await touch(true);
await both(p=>p.waitForFunction(()=>qa.read().some(v=>v[0]&&Math.hypot(v[1],v[2])>21.8),null,{timeout:5500}).catch(()=>{}));
await touch(false);await a.keyboard.up('w');await wait(800);
console.log(await both(p=>p.evaluate(()=>[qa.read(),document.querySelector('#action').textContent])));
await both(p=>p.locator('#action').dispatchEvent('click'));await wait(1100);
await both(p=>p.waitForFunction(()=>qa.read().filter(v=>v[4]).length===2));
await shot(a,'sit');await shot(b,'sitphone');
console.log(JSON.stringify(await both(p=>p.evaluate(()=>qa.read()))));
await b.setViewportSize({width:844,height:390});await wait(500);await shot(b,'wide');
await both(p=>p.locator('#action').dispatchEvent('click'));await wait(800);
await a.keyboard.press('g');await b.waitForFunction(()=>qa.shout());
await a.keyboard.press('Space');await b.locator('#jump-btn').dispatchEvent('click');await wait(370);await shot(a,'jump');await wait(950);
const bots=[];
for(let id=3;id<=16;id++){
 const r=await fetch('http://127.0.0.1:4196/join?account='+id,{method:'POST',headers:{'x-plaza':'1'}});
 const {token}=await r.json();const ws=new WebSocket('ws://127.0.0.1:4196/realtime');bots.push(ws);
 ws.onopen=()=>ws.send(JSON.stringify({type:'join',token}));
}
await both(p=>p.waitForFunction(()=>qa.read().length===16));
for(let seq=1;seq<=12;seq++){for(const [i,ws] of bots.entries())ws.send(JSON.stringify({type:'input',x:Math.sin(i),z:Math.cos(i),seq,sprint:seq<6}));await wait(250)}
await shot(a,'full');await shot(b,'wide');console.log('16 connected, remote shout received');
for(const ws of bots)ws.close();
assert.deepEqual(errors,[]);
}finally{await browser.close();srv.kill()}