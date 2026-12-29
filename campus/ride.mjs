// End-to-end tour using production movement and assets, isolated in-memory accounts.
import {chromium, devices} from '@playwright/test';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import assert from 'node:assert/strict';
import {BUGGY_STOP_WORLD,getBuggySchedule} from '../buggy.mjs';
import {mkdir} from 'node:fs/promises';
const edge=process.env.TEST_LOCAL_EDGE==='1';
const passes=JSON.parse(process.env.TEST_PASSES||'null');
const base=process.env.TEST_SITE||(edge?'http://127.0.0.1:8787':'http://127.0.0.1:4196');
const out='test-results/campus';
await mkdir(out,{recursive:true});
const server=edge?null:spawn(process.execPath,['scripts/play.mjs','--local'],{env:{...process.env,PEOPLEOFMIT_PLAY_PORT:'4196',PLAZA_DB:':memory:'},stdio:['ignore','pipe','inherit']});
let browser;
try{
  if(server)await once(server.stdout,'data');
  browser=await chromium.launch({channel:'msedge'});
  const pages=[],issues=[];
  for(let i=0;i<2;i++){
    const page=await browser.newPage(i?{...devices['iPhone 13'],defaultBrowserType:undefined}:{viewport:{width:1200,height:750}});
    pages.push(page);
    page.on('pageerror',e=>issues.push(e.message));
    page.on('console',m=>{if(m.type()==='error')issues.push(m.text()+" "+m.location().url)});
    if(edge){
      page.on('pageerror',e=>console.error(e.message));
      page.on('console',m=>{if(m.type()==='error')console.error(m.text(),m.location().url)});
      page.on('response',res=>{if(res.status()>=400)console.error(res.url(),res.status())});
    }
    page.setDefaultTimeout(14000);
    await page.route('**/play.js',async route=>{
      const response=await route.fetch();
      await route.fulfill({response,body:(await response.text())+`
      window.exitTest=()=>post("/leave");
      window.aim=(d)=>{angle=-Math.PI/2-d*Math.PI/180;pitch=.17};
      window.probe=()=>({time:(performance.now()-clockOffset)/1000,self,me:realtimePlayers.get(self),ride:ridingBuggyId,active:buggies.fleet[ridingBuggyId]?.state,server:[...realtimePlayers.values()].map(({id,x,y,z})=>({id,x,y,z})),
         rendered:[...avatars].map(([id,a])=>({id,...a.root.position})),
         tiles:scene.children.filter(o=>o.name?.endsWith('.glb')&&o.visible).map(o=>o.name),calls:renderer.info.render.calls});
      `});
    });
    await page.goto((process.env.TEST_HOME||base)+(edge?'/':'/home'));
    await page.waitForTimeout(1250);
    await page.screenshot({path:out+'/landing-'+i+'.png',scale:'css'});
    await page.waitForFunction(()=>window.plazaLanding);
    await page.locator('[data-mood=morning]').click();
    assert.equal(await page.evaluate(()=>window.plazaLanding.getState().mood),'morning');
    await page.locator('a.play-btn').first().click();
    await page.waitForURL(base+(edge?'/play':'/'));
    if(!edge)await page.goto(base+'/classic');
    if(passes){
      if(i){
        await page.evaluate(code=>{location.hash='pass='+code;location.reload();},passes[i]);
        await page.locator('.invite').waitFor();
        await page.waitForFunction(()=>location.hash==='');
        assert.equal(await page.locator('input[name=pass]').count(),0);
      }else await page.locator('input[name=pass]').fill(passes[i]);
      await page.screenshot({path:out+'/signin-'+i+'.png',scale:'css'});
    }
    else await page.locator('input[name=collegeId]').fill('23090510'+(1+i));
    await page.locator('input[name=fullName]').fill(i?'Diya Patel':'Aarav Sharma');
    await page.locator('dialog input[type=checkbox]').check();
    await page.getByRole('button',{name:'Enter Student Plaza',exact:true}).click();
    await page.waitForFunction(()=>window.probe?.().me&&window.probe().tiles.length);
    await page.evaluate(d=>window.aim(d),i?-19:-35);
  }
  const [desk,mobile]=pages;
  async function both(fn){await Promise.all(pages.map(fn));}
  await both(async(page,i)=>{
    await page.screenshot({path:out+'/hud-'+i+'.png',scale:'css'});
    await page.locator('#map-button').click();
    await page.waitForTimeout(300);
    await page.locator('#map-search').fill('apoorva');
    assert.equal(await page.locator('.map-item').count(),1);
    await page.locator('#map-detail .btn-primary').click();
    await page.locator('#map-search').fill('');
    await page.locator('#map-search').blur();
    await page.screenshot({path:out+'/map-'+i+'.png',scale:'css'});
    await page.locator('#map-close').click();
    await page.locator('#buggy-button').click();
    assert.equal(await page.locator('#buggy-body .ui-card').count(),BUGGY_STOP_WORLD.length,'Published stop count');
    await page.screenshot({path:out+'/transit-'+i+'.png',scale:'css'});
  });
  await both(page=>page.waitForFunction(()=>window.probe().server.length>=2));
  const plan=getBuggySchedule(await desk.evaluate(()=>window.probe().time)).filter(s=>s.etaSec>=6).sort((a,b)=>a.etaSec-b.etaSec)[0];
  console.log('Meet at',plan.id,plan.etaSec);
  await both(async(page,i)=>{
    const card=page.locator('#buggy-body .ui-card').filter({has:page.getByRole('heading',{name:plan.name,exact:true})});
    await card.locator('.btn-secondary').click();
    await page.waitForFunction(st=>Math.hypot(window.probe().me.x-st.wx,window.probe().me.z-st.wz)<8,plan);
    if(i){
      await page.locator('#buggy-button').tap();
      await card.locator('.btn-primary').tap({timeout:(plan.etaSec+10)*1000});
    }else{
      await page.locator('#action').filter({hasText:'Board Buggy'}).waitFor({timeout:(plan.etaSec+10)*1000});
      await page.keyboard.press('e');
    }
    await page.waitForFunction(()=>window.probe().ride>=0);
  });
  const states=await Promise.all(pages.map(p=>p.evaluate(()=>window.probe().me)));
  assert.equal(states[0].buggyId,states[1].buggyId);
  assert.notEqual(states[0].buggySeat,states[1].buggySeat);
  await desk.waitForFunction(()=>window.probe().active.speedMps>3);
  await both(async(page,i)=>{
    const ride=await page.evaluate(()=>window.probe());
    console.log('Seat',ride.me.buggySeat,'speed',ride.active.speedMps,'calls',ride.calls);
    await page.screenshot({path:out+'/ride-'+i+'.png',scale:'css'});
    assert.equal(await page.locator('#pad').isVisible(),false);
    assert.equal(await page.locator('footer').isVisible(),false);
    if(i)await page.locator('#ride-alight').tap();else await page.keyboard.press('e');
    await page.waitForFunction(()=>window.probe().ride===-1);
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
  });
  await mobile.setViewportSize({width:844,height:390});
  await mobile.waitForTimeout(400);
  await mobile.screenshot({path:out+'/landscape.png',scale:'css'});
  assert.deepEqual(issues,[]);
  await both(page=>page.evaluate(()=>window.exitTest().then(r=>r.ok)).then(ok=>assert.ok(ok)));
}finally{await browser?.close();server?.kill()}
