import { chromium, devices } from '@playwright/test';
import { spawn } from 'node:child_process';
import { once } from 'node:events';
import assert from 'node:assert/strict';
import { mkdir } from 'node:fs/promises';

// Start the seating regression next to the steps. Normal accounts now spawn at SP centre.
const fixture=`
import {registerHooks} from 'node:module';
registerHooks({load(url,context,next){
  const mod=next(url,context);
  if(url.endsWith('/scripts/play.mjs'))mod.source=String(mod.source).replace(/const spawn=occupants.*;/,
    'const bearing=(23+2.4*occupants)*Math.PI/180;const spawn={x:21.97*Math.cos(bearing),z:21.97*Math.sin(bearing)};');
  return mod;
}});
await import('./scripts/play.mjs');`;
const server=spawn(process.execPath,['--input-type=module','-e',fixture],{env:{...process.env,PEOPLEOFMIT_PLAY_PORT:'4192',PLAZA_DB:':memory:'},stdio:['ignore','pipe','pipe']});
const slow=process.env.PLAZA_SLOW==='1';
 let browser;
try {
 await once(server.stdout,'data');
 browser=await chromium.launch({channel:'msedge',headless:true});
 const desktop=await browser.newContext({viewport:{width:1280,height:800}});
 const mobile=await browser.newContext({...devices['iPhone 13'],defaultBrowserType:undefined});
 const pages=await Promise.all([desktop.newPage(),mobile.newPage()]);
 // Test-only instrumentation observes rendered positions, never changes game state.
 for(const page of pages)await page.route('**/play.js',async route=>{
  const response=await route.fetch();
  await route.fulfill({response,body:(await response.text())+'\nwindow.readPlayers=()=>[...realtimePlayers.values()].map(({id,x,y,z,seat})=>({id,x,y,z,seat}));window.readPlazaFrame=()=>({clock:renderClock,avatars:[...avatars].map(([id,a])=>({id,x:a.root.position.x,y:a.root.position.y,z:a.root.position.z,sitting:a.sitting}))});'});
 });
 const errors=[];
 pages.forEach((page,i)=>{
  page.on('pageerror',e=>errors.push(e.message));

 });
 await Promise.all(pages.map(p=>p.goto('http://127.0.0.1:4192/',{waitUntil:'domcontentloaded'})));
 for(let i=0;i<pages.length;i++){await pages[i].locator('input[name=collegeId]').fill(`23090510${i+1}`);await pages[i].locator('input[name=fullName]').fill(i===0?'Aarav Sharma':'Diya Patel');await pages[i].locator('dialog input[type=checkbox]').check();await pages[i].getByRole('button',{name:'Enter Student Plaza',exact:true}).click();}
 await Promise.all(pages.map(p=>p.getByText(/2\/16/).waitFor()));
 if(slow){
  for(let i=0;i<pages.length;i++){
   const session=await pages[i].context().newCDPSession(pages[i]);
   await session.send('Network.enable');
   await session.send('Network.emulateNetworkConditions',{offline:false,latency:i?300:150,downloadThroughput:64*1024,uploadThroughput:32*1024});
   let packets=0;
   await pages[i].route('**/tick?*',async route=>{
    const n=packets++;
    await new Promise(r=>setTimeout(r,[0,120,30,220][n%4]));
    const response=await route.fetch();
    await new Promise(r=>setTimeout(r,[160,0,90,20][n%4]));
    await route.fulfill({response});
   });
  }
  await pages[0].waitForTimeout(1800);
 }
 for(const page of pages)await page.evaluate(()=>{
  window.plazaFrames=[];
  const record=()=>{window.plazaFrames.push({t:performance.now(),...window.readPlazaFrame()});window.frameHandle=requestAnimationFrame(record);};record();
 });
 await pages[1].locator('#pad').waitFor({state:'visible'});
 assert.equal(await pages[1].evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
 await Promise.all(pages.map(p=>p.locator('#action').click()));
 await Promise.all(pages.map(p=>p.getByRole('button',{name:'Stand up'}).waitFor()));
 await pages[0].waitForTimeout(slow?1800:600);
 const seated=await pages[0].evaluate(()=>window.readPlayers());
 assert.equal(new Set(seated.map(p=>p.seat)).size,2);
 assert.ok(seated.every(p=>p.seat>=0));
 const separation=Math.hypot(seated[0].x-seated[1].x,seated[0].z-seated[1].z);
 assert.ok(separation>=.8&&separation<1.5,'Adjacent seats without body overlap');
 await mkdir('test-results',{recursive:true});
 await pages[1].screenshot({path:'test-results/mobile-seated.png'});
 await pages[0].screenshot({path:'test-results/desktop-seated.png'});
 await Promise.all(pages.map(p=>p.locator('#action').click()));
 await Promise.all(pages.map(p=>p.getByRole('button',{name:/Sit · tier/}).waitFor()));
 await pages[0].waitForTimeout(slow?1200:350);
 // Exercise the actual mobile joystick with a touch sequence while desktop walks.
 const cdp=await mobile.newCDPSession(pages[1]);
 const box=await pages[1].locator('#pad').boundingBox();
 const touch={x:box.x+box.width/2,y:box.y+box.height/2+40};
 await pages[0].evaluate(()=>{addEventListener('keydown',function measure(e){if(e.code!=='KeyS')return;removeEventListener('keydown',measure);const start=performance.now(),initial=window.readPlazaFrame().avatars[0];function sample(){const p=window.readPlazaFrame().avatars.find(a=>a.id===initial.id);if(Math.hypot(p.x-initial.x,p.z-initial.z)>.03)window.inputResponseMs=performance.now()-start;else requestAnimationFrame(sample);}requestAnimationFrame(sample);});});
 await pages[0].keyboard.down('s');
 await cdp.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[touch]});
 await pages[0].waitForTimeout(1100);
 console.log(JSON.stringify({slow,inputResponseMs:await pages[0].evaluate(()=>window.inputResponseMs)}));
 await pages[0].keyboard.down('Shift');
 await pages[1].getByRole('button',{name:'Sprint',exact:true}).dispatchEvent('click');
 await pages[0].waitForTimeout(1100);
 await pages[1].screenshot({path:'test-results/mobile-running.png'});
 await cdp.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});
 await pages[0].keyboard.up('s');await pages[0].keyboard.up('Shift');
 await pages[0].waitForTimeout(slow?1800:500);
 const stopped=await pages[0].evaluate(()=>window.readPlayers());
 await pages[0].waitForTimeout(500);
 const latest=await pages[0].evaluate(()=>window.readPlayers());
 for(const p of stopped){const now=latest.find(q=>q.id===p.id);assert.ok(Math.hypot(now.x-p.x,now.z-p.z)<.01,'Release stops movement');}
 assert.ok(stopped.every(p=>Math.hypot(p.x,p.z)<21),'Both players moved off the steps');
 await pages[1].setViewportSize({width:844,height:390});
 await pages[1].screenshot({path:'test-results/mobile-landscape.png'});
 const controls=await pages[1].locator('footer').boundingBox();
 const joystick=await pages[1].locator('#pad').boundingBox();
 assert.ok(controls.x>=joystick.x+joystick.width,'Landscape controls do not overlap');
 assert.ok(controls.y>=0&&controls.y+controls.height<=390,'Landscape buttons stay on screen');
 assert.deepEqual(errors,[]);
 const metrics=[];
 for(const page of pages){
  const frames=await page.evaluate(()=>{cancelAnimationFrame(window.frameHandle);return window.plazaFrames;});
  let maxStep=0,maxNormalFrameStep=0,rewinds=0;
  for(let i=1;i<frames.length;i++){
   if(frames[i].clock<frames[i-1].clock)rewinds++;
   for(const p of frames[i].avatars){const q=frames[i-1].avatars.find(a=>a.id===p.id);if(q){const step=Math.hypot(p.x-q.x,p.y-q.y,p.z-q.z);maxStep=Math.max(maxStep,step);if(frames[i].t-frames[i-1].t<34)maxNormalFrameStep=Math.max(maxNormalFrameStep,step);}}
  }
  assert.equal(rewinds,0,'Render clock must never run backwards');
  assert.ok(maxStep<.65,'No large single-frame teleport');
  assert.ok(maxNormalFrameStep<.3,'No teleport on frames running at 30 FPS or above');
  metrics.push({frames:frames.length,rewinds,maxStep,maxNormalFrameStep});
 }
 console.log(JSON.stringify({slow,metrics}));
 console.log(JSON.stringify({result:'passed',players:2,mobile:'iPhone 13 emulation, Chromium touch input',adjacentSeatDistance:separation,checks:['join','adjacent seats','walking','sprinting','touch release','viewport overflow','browser errors']}));
} finally {if(browser)for(const context of browser.contexts())for(const page of context.pages())await page.unrouteAll({behavior:'ignoreErrors'});await browser?.close();server.kill();}

