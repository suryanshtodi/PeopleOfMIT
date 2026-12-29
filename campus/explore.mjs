// End-to-end tour using production movement and assets, isolated in-memory accounts.
import {chromium, devices} from '@playwright/test';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import assert from 'node:assert/strict';
import {mkdir} from 'node:fs/promises';
const out='test-results/campus';
await mkdir(out,{recursive:true});
const server=spawn(process.execPath,['scripts/play.mjs','--local'],{env:{...process.env,PEOPLEOFMIT_PLAY_PORT:'4196',PLAZA_DB:':memory:'},stdio:['ignore','pipe','inherit']});
let browser;
try{
  await once(server.stdout,'data');
  browser=await chromium.launch({channel:'msedge'});
  const pages=[],issues=[];
  for(let i=0;i<2;i++){
    const page=await browser.newPage(i?{...devices['iPhone 13'],defaultBrowserType:undefined}:{viewport:{width:1200,height:750}});
    pages.push(page);
    page.on('pageerror',e=>issues.push(e.message));
    page.on('console',m=>{if(m.type()==='error')issues.push(m.text()+" "+m.location().url)});
    await page.route('**/play.js',async route=>{
      const response=await route.fetch();
      await route.fulfill({response,body:(await response.text())+`
      window.aim=(d)=>{angle=-Math.PI/2-d*Math.PI/180;pitch=.17};
      window.probe=()=>({self,server:[...realtimePlayers.values()].map(({id,x,y,z})=>({id,x,y,z})),
         rendered:[...avatars].map(([id,a])=>({id,...a.root.position})),
         tiles:scene.children.filter(o=>o.name?.endsWith('.glb')&&o.visible).map(o=>o.name),calls:renderer.info.render.calls});
      `});
    });
    await page.goto('http://127.0.0.1:4196/classic');
    await page.locator('input[name=collegeId]').fill('23090510'+(1+i));
    await page.locator('input[name=fullName]').fill(i?'Diya Patel':'Aarav Sharma');
    await page.locator('dialog input[type=checkbox]').check();
    await page.getByRole('button',{name:'Enter Student Plaza',exact:true}).click();
    await page.waitForFunction(()=>window.probe?.().self&&window.probe().tiles.length);
    await page.evaluate(d=>window.aim(d),i?-19:-35);
  }
  const [desk,mobile]=pages;
  await desk.screenshot({path:out+'/start.png'});
  const cdp=await mobile.context().newCDPSession(mobile);
  const pad=await mobile.locator('#pad').boundingBox();
  await mobile.locator('#run').dispatchEvent('click');
  await cdp.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{x:pad.x+pad.width/2,y:pad.y+pad.height/2-42}]});
  await desk.keyboard.down('Shift');
  await desk.keyboard.down('w');
  await desk.waitForTimeout(5100);
  await desk.keyboard.up('w');await desk.keyboard.up('Shift');
  await cdp.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});
  await desk.waitForTimeout(750);
  for(const [i,page] of pages.entries()){
    const s=await page.evaluate(()=>window.probe());
    console.log({self:s.self,tiles:s.tiles.length,calls:s.calls,positions:s.server});
    await page.screenshot({path:out+'/outside-'+i+'.png'});
    assert.equal(s.server.length,2);
    for(const player of s.server){
      const shown=s.rendered.find(p=>p.id===player.id);
      assert.ok(Math.hypot(player.x,player.z)>32,'Exit through colonnade');
      assert.ok(Math.hypot(shown.x-player.x,shown.z-player.z,shown.y-player.y)<.12,'Rendered/server positions agree');
    }
  }
  assert.deepEqual(issues,[]);
}finally{await browser?.close();server.kill()}
