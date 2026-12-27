import {unstable_dev} from 'wrangler';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';

const config=JSON.parse(await readFile('wrangler.jsonc','utf8'));
assert.equal(config.name,config.env.production.name);
assert.equal(config.vars.PLAYTEST_ORIGIN,config.env.staging.vars.ALLOWED_ORIGIN);
assert.deepEqual(config.vars,config.env.production.vars);
assert.deepEqual(config.services,config.env.production.services);
assert.equal(config.services.find(s=>s.binding==='PILOT')?.service,config.env.staging.name);

const port=8789;
const worker=await unstable_dev(config.main,{config:'wrangler.jsonc',env:'production',ip:'127.0.0.1',port,persist:false,local:true,logLevel:'error'});
try{
  const origin='http://127.0.0.1:'+port;
  const home=await fetch(origin+'/');
  assert.equal(home.status,200);
  const html=await home.text();
  assert.match(html,/<title>People of MIT/i);
  assert.match(html,/href="\/play"/);
  for(const path of ['/play','/play/','/play.html']){
    const link=await fetch(origin+path,{redirect:'manual'});
    assert.equal(link.status,302);
    assert.equal(link.headers.get('location'),config.vars.PLAYTEST_ORIGIN+'/play');
  }
  for(const path of ['/data/staging/roster.json','/data/staging/owner.txt','/data/staging/bindings.json','/.dev.vars','/cloudflare/accounts.mjs','/admin','/owner']){
    assert.equal((await fetch(origin+path)).status,404);
  }
  console.log('Main landing and private play redirects passed locally.');
}finally{await worker.stop()}
