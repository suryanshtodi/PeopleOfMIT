import {chromium,devices} from '@playwright/test';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import assert from 'node:assert/strict';
const srv=spawn(process.execPath,['scripts/play.mjs','--local'],{env:{...process.env,PLAZA_DB:':memory:',PEOPLEOFMIT_PLAY_PORT:'4197'}});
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
 await p.goto('http://127.0.0.1:4197/classic');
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
await a.evaluate(()=>qa.face(76));await b.evaluate(()=>qa.face(332));
await a.keyboard.down('Shift');await a.keyboard.down('w');await b.locator('#run').dispatchEvent('click');await touch(true);await wait(3100);await touch(false);await a.keyboard.up('w');await a.keyboard.up('Shift');await wait(800);
console.log(JSON.stringify(await both(p=>p.evaluate(()=>[qa.read(),document.querySelector('#action').textContent]))));
await shot(a,'notice');await shot(b,'kaapi');await both(p=>p.locator('#action').click());await wait(400);await shot(a,'board');await shot(b,'toast');assert.deepEqual(errors,[]);
}finally{await browser.close();srv.kill()}