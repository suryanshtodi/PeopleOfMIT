import {chromium,devices} from '@playwright/test';
import {mkdir} from 'node:fs/promises';
import assert from 'node:assert/strict';

export async function checkOwner(site,key,guest){
  const home=process.env.TEST_HOME||site;
  const out='test-results/owner';
  await mkdir(out,{recursive:true});
  const browser=await chromium.launch({channel:'msedge'});
  const errors=[];
  try{
    for(const mode of ['guest','desktop','mobile']){
      const mobile=mode==='mobile';
      const page=await browser.newPage(mobile?{...devices['iPhone 13'],defaultBrowserType:undefined}:{viewport:{width:1200,height:750}});
      page.setDefaultTimeout(20000);
      page.on('pageerror',e=>errors.push(e.message));
      const button=name=>page.getByRole('button',{name,exact:true});
      const press=locator=>mobile?locator.tap():locator.click();
      const snapshot=name=>page.screenshot({path:out+'/'+mode+'-'+name+'.png',scale:'css'});
      const menu=()=>press(page.locator('#pilot-menu'));
      await page.goto(home+'/play');
      await page.waitForURL(site+'/play');
      await page.locator('input[name=pass]').fill(mode==='guest'?guest:key);
      await page.locator('input[name=fullName]').fill(mode==='guest'?'Diya Patel':'Campus Host');
      await page.locator('dialog input[type=checkbox]').check();
      await press(button('Enter Student Plaza'));
      await page.locator('#status').filter({hasText:mode==='guest'?'plaza-':'Solo'}).waitFor();
      await menu();
      if(mode==='guest'){
        await button('Save profile').waitFor();
        assert.equal(await button('God Mode').count(),0);
        await page.keyboard.press('7');
        assert.equal(await page.locator('.owner-panel').count(),0);
        await page.close();
        console.log('An ordinary invite opens the standard menu.');
        continue;
      }
      await button('Fly over campus').waitFor();
      const fits=()=>page.evaluate(()=>{
        const nav=document.querySelector('.owner-menu .dlg-nav');
        return nav.scrollHeight<=nav.clientHeight+1&&[...document.querySelectorAll('dialog[open],dialog[open] .dlg-body')].every(el=>el.scrollWidth<=el.clientWidth+1);
      });
      assert.ok(await fits());
      await snapshot('menu');
      await press(button('Restock'));
      await page.getByText('Test inventory stocked.',{exact:true}).waitFor();
      await press(button('Clear effects'));
      await page.getByText('Effects and cooldown cleared.',{exact:true}).waitFor();
      await press(button('Storm'));
      assert.equal(await button('Storm').getAttribute('aria-pressed'),'true');
      await press(button('Clear'));
      await page.getByLabel('Teleport to').selectOption('sp-canteen');
      await press(button('Go'));
      await page.locator('body.by-canteen').waitFor();
      await menu();
      await page.getByLabel('Teleport to').selectOption('sports-park');
      await press(button('Go'));
      await page.locator('header h1').filter({hasText:'Sports Park'}).waitFor();
      await menu();
      await press(button('Fly over campus'));
      await button('Land here').waitFor();
      if(mobile){
        const r=await page.locator('#pad').boundingBox();
        await page.touchscreen.tap(r.x+r.width/2,r.y+10);
      }else{
        await page.keyboard.down('w');
        await page.waitForTimeout(340);
        await page.keyboard.up('w');
      }
      await page.waitForTimeout(750);
      await snapshot('flight');
      const hint=await page.locator('#hud-toast').boundingBox(),controls=await page.locator('#survey-controls').boundingBox();
      assert.ok(hint.y+hint.height<controls.y||hint.x+hint.width<controls.x);
      await press(button('Zoom in'));
      await press(button('Land here'));
      await page.locator('body.survey').waitFor({state:'detached'});
      await menu();
      await press(button('Join friends'));
      await press(page.getByRole('button',{name:/^plaza-2 \(/}));
      await page.locator('#status').filter({hasText:'plaza-2'}).waitFor();
      await press(button('God Mode'));
      await press(button('Go solo'));
      await page.locator('#status').filter({hasText:'Solo'}).waitFor();
      if(mobile)await page.setViewportSize({width:844,height:390});
      await menu();
      await button('Fly over campus').waitFor();
      assert.ok(await fits());
      if(mobile)await snapshot('landscape');
      await press(button('Sign out'));
      await page.locator('input[name=pass]').waitFor();
      assert.equal(await page.locator('input[name=pass]').inputValue(),'');
      await page.close();
      console.log(mode,'owner login, travel, flight, weather, room transitions and sign-out passed');
    }
    assert.deepEqual(errors,[]);
  }finally{await browser.close();}
}
