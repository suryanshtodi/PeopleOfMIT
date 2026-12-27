import {unstable_dev} from 'wrangler';
import {randomBytes,createHash} from 'node:crypto';
import assert from 'node:assert/strict';
import {CAMPUS_LANDMARKS} from '../campus-data.mjs';
import {landing} from './landing.mjs';
import {height} from '../movement.mjs';

for(const id of [...CAMPUS_LANDMARKS.map(p=>p.id),'upper-left','upper-right','steps']){
  const spot=landing(id,[]);
  assert.ok(spot,id);
  assert.equal(height(spot.x,spot.z,spot.y),spot.y,id);
}
assert.equal(landing({x:99999,z:1},[]),null);

const origin='http://127.0.0.1:8787',key=()=>randomBytes(24).toString('base64url');
const passes=[key(),key(),key()],ownerPass=key();
const vars={ALLOWED_ORIGIN:origin,PLAZA_REALTIME_SECRET:key(),PLAZA_OWNER_HASH:createHash('sha256').update(ownerPass).digest('base64url'),PLAZA_PASSES:JSON.stringify(
  passes.map((code,i)=>({hash:createHash('sha256').update(code).digest('base64url'),student:i===2}))
)};
const server=await unstable_dev('cloudflare/worker.mjs',{config:'wrangler.jsonc',env:'staging',ip:'127.0.0.1',port:8787,persist:false,local:true,vars,logLevel:'error'});
try{
  const post=(path,body,authorization='')=>fetch(origin+path,{method:'POST',headers:{origin,'x-plaza':'1',authorization},body:JSON.stringify(body)});
  const join=(i,adult=true)=>post('/join',{pass:passes[i],adult,fullName:'Arjun',student:true,collegeVerified:true,owner:true,room:'studio'});
  assert.equal((await post('/join',{collegeId:'230905123',fullName:'Arjun'})).status,403);
  assert.equal((await join(0,false)).status,403);
  assert.equal((await post('/join?account=demo',{})).status,404);
  const {token,id}=await (await join(2)).json();
  assert.ok(token);
  assert.equal((await (await post('/account',{},token)).json()).collegeVerified,true);
  assert.equal((await post('/account',{type:'refill'},token)).status,400);
  const intent=await (await post('/intent',{type:'refill'},token)).json();
  assert.ok(intent.id);
  for(let i=0;i<2;i++)assert.equal((await (await post('/confirm',{intent:intent.id},token)).json()).balance,150);
  const second=await (await join(2)).json();
  assert.equal(second.id,id);
  assert.equal((await post('/account',{},token)).status,401);
  assert.equal((await (await post('/account',{},second.token)).json()).balance,150);
  const guest=await (await join(1)).json();
  assert.ok(!guest.owner&&guest.room!=='studio');
  const ownerJoin=()=>post('/join',{pass:ownerPass,adult:true,fullName:'Host'}).then(r=>r.json());
  const host=await ownerJoin();
  assert.equal(host.owner,true);
  assert.equal(host.room,'studio');
  for(const type of ['kit','recover','visit']){
    assert.equal((await post('/owner',{type,destination:'ab1',owner:true,target:host.id},guest.token)).status,403);
  }
  assert.equal((await post('/party',{type:'move',room:'studio'},guest.token)).status,400);
  assert.equal((await post('/party',{type:'solo'},guest.token)).status,403);
  for(const [user,target] of [[guest,host],[host,guest]])assert.ok((await post('/account',{type:'friend',target:target.id},user.token)).ok);
  assert.equal((await post('/party',{type:'joinFriend',target:host.id},guest.token)).status,400);
  assert.ok((await post('/owner',{type:'kit',target:guest.id},host.token)).ok);
  const use={type:'use',item:'chai'};
  assert.equal((await post('/intent',use,guest.token)).status,400);
  const serving=await (await post('/intent',use,host.token)).json();
  assert.ok(serving.id);
  assert.equal((await (await post('/confirm',{intent:serving.id},host.token)).json()).meters.chai,1);
  assert.ok((await post('/owner',{type:'recover'},host.token)).ok);
  assert.equal((await (await post('/account',{},host.token)).json()).meters.chai,0);
  assert.equal((await (await post('/account',{},host.token)).json()).inventory.umbrella,1);
  assert.equal((await (await post('/account',{},guest.token)).json()).inventory.umbrella,0);
  assert.equal((await post('/owner',{type:'visit',destination:'unknown'},host.token)).status,400);
  const replacement=await ownerJoin();
  assert.equal((await post('/owner',{type:'kit'},host.token)).status,401);
  assert.ok((await post('/leave',{},replacement.token)).ok);
  assert.equal((await (await post('/account',{},guest.token)).json()).collegeVerified,false);
  assert.equal((await post('/party',{type:'move',room:'plaza-2'},guest.token)).status,200);
  assert.equal((await (await post('/realtime-token',{},guest.token)).json()).room,'plaza-2');
  for(const user of [second,guest])assert.ok((await post('/leave',{},user.token)).ok);
  console.log('Invite, student status, sessions, receipts and room transfer passed');
  if(!process.argv.includes('--accounts-only')){
    await (await import('./owner.browser.mjs')).checkOwner(origin,ownerPass,passes[2]);
    if(!process.argv.includes('--owner')){
      process.env.TEST_LOCAL_EDGE='1';
      process.env.TEST_PASSES=JSON.stringify(passes);
      await import('../campus/ride.mjs');
    }
  }
}finally{await server.stop()}
