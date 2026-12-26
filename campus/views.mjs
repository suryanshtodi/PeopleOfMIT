// In-game exterior review. Set a photographic camera in this test browser
// only, keeping the production sky, material, streaming and landmark code.
import {chromium} from '@playwright/test';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import {mkdir} from 'node:fs/promises';
import assert from 'node:assert/strict';
import {campusToWorld} from '../campus-data.mjs';
const views={
  fc1:[[32,8,4],[55,18,5]],
  fc2:[[385,-180,-15],[351,-193,-17]],
  om:[[-49,472.5,9.5],[-48,484,9.25]],
  apoorva:[[134,-143,-2.65],[129,-131,-3.3]],
  adithya:[[82,-81,2.6],[69,-79,1.4]],
  park:[[-64,141,15],[-104,162,7]],
  ab1:[[-81,673,11],[-58,631,14]],
  ab5:[[-28,654,6.3],[0,674,9]],
  ridge:[[328,-278,14],[341,-191,-13]]
};
const dir='test-results/campus';
await mkdir(dir,{recursive:true});
const server=spawn(process.execPath,['scripts/play.mjs','--local'],{env:{...process.env,PEOPLEOFMIT_PLAY_PORT:'4195',PLAZA_DB:':memory:'},stdio:['ignore','pipe','inherit']});
let browser;
try{
  await once(server.stdout,'data');
  browser=await chromium.launch({channel:'msedge'});
  const page=await browser.newPage({viewport:{width:960,height:570}});
  const errors=[];
  page.on('pageerror',e=>{errors.push(e.message);console.error(e.message)});
  await page.route('**/play.js',async route=>{
    const response=await route.fetch();
    const body=(await response.text())
      .replace('const anchorX=localAvatar?', 'const anchorX=window.eye?window.eye[0]:localAvatar?')
      .replace('const anchorZ=localAvatar?', 'const anchorZ=window.eye?window.eye[2]:localAvatar?')
      .replace('  if(sun.castShadow){','  if(window.eye){camera.position.set(...eye);focus.set(...aim);camera.lookAt(focus);camera.updateMatrixWorld();} if(sun.castShadow){');
    await route.fulfill({response,body:body+'\nwindow.inspectView=(e,a)=>{window.eye=e;window.aim=a;settings.quality="high";settings.shadows=true;applyRendererSettings()};'});
  });
  await page.goto('http://127.0.0.1:4195/');
  await page.locator('[data-quick-test]').click();
  await page.waitForFunction(()=>window.inspectView);
  await page.addStyleTag({content:'body>*:not(canvas){display:none!important}'});
  const world=([e,n,y])=>{const {x,z}=campusToWorld(e,n);return [x,y,z]};
  let count=0;
  for(const [name,[eye,aim]] of Object.entries(views)){
    if(process.argv[2]&&name!==process.argv[2])continue;
    await page.evaluate(([a,b])=>window.inspectView(a,b),[world(eye),world(aim)]);
    await page.waitForTimeout(850);
    await page.screenshot({path:dir+'/'+name+'-game.png'});
    count++;
  }
  assert.deepEqual(errors,[]);
  assert.ok(count>0);
  console.log(count+' in-game views rendered');
}finally{await browser?.close();server.kill()}
