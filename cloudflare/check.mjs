// Ephemeral local origin, server secrets and Durable Object state.
import {unstable_dev} from 'wrangler';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import {randomBytes} from 'node:crypto';
import assert from 'node:assert/strict';

const secrets={PLAZA_REALTIME_SECRET:randomBytes(32).toString('hex'),PLAZA_ORIGIN_KEY:randomBytes(32).toString('hex')};
const origin='http://127.0.0.1:8787';
const server=spawn(process.execPath,['scripts/play.mjs','--local'],{
  env:{...process.env,...secrets,PEOPLEOFMIT_PLAY_PORT:'4198',PLAZA_DB:':memory:',REALTIME_WS_URL:'ws://127.0.0.1:8787/realtime'},
  stdio:['ignore','pipe','inherit']
});
let worker;
try{
  await once(server.stdout,'data');
  worker=await unstable_dev('cloudflare/worker.mjs',{
    config:'wrangler.jsonc',env:'local',ip:'127.0.0.1',port:8787,persist:false,local:true,logLevel:'error',
    vars:{...secrets,ALLOWED_ORIGIN:origin,API_ORIGIN:'http://127.0.0.1:4198'}
  });
  assert.equal((await fetch('http://127.0.0.1:4198/accounts')).status,403);
  console.log(await (await fetch(origin+'/health')).text());
  const status=await fetch(origin+'/status');
  assert.equal((await status.json()).open,true);
  assert.equal(status.headers.get('cache-control'),'no-store');
  for(const path of ['/accounts','/join?account=demo','/admin','/campus/site.json','/data/pilot.sqlite','/.dev.vars']){
    assert.equal((await fetch(origin+path)).status,404,path);
  }
  assert.equal((await fetch(origin+'/join',{method:'POST',headers:{origin:'http://localhost:5555','x-plaza':'1'}})).status,403);
  console.log('Origin, asset boundaries and status endpoint passed.');
  process.env.TEST_LOCAL_EDGE='1';
  await import('../campus/ride.mjs');
  console.log('Passed desktop and touch rides through Worker assets, API gateway and Durable Objects.');
}finally{
  server.kill();
  await worker?.stop();
}
