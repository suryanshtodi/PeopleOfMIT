import {unstable_dev} from 'wrangler';
import {randomBytes,createHash} from 'node:crypto';
import assert from 'node:assert/strict';

const origin='http://127.0.0.1:8787',key=()=>randomBytes(24).toString('base64url');
const passes=[key(),key(),key()];
const vars={ALLOWED_ORIGIN:origin,PLAZA_REALTIME_SECRET:key(),PLAZA_PASSES:JSON.stringify(
  passes.map((code,i)=>({hash:createHash('sha256').update(code).digest('base64url'),student:i===2}))
)};
const server=await unstable_dev('cloudflare/worker.mjs',{config:'wrangler.jsonc',env:'staging',ip:'127.0.0.1',port:8787,persist:false,local:true,vars,logLevel:'error'});
try{
  const post=(path,body,authorization='')=>fetch(origin+path,{method:'POST',headers:{origin,'x-plaza':'1',authorization},body:JSON.stringify(body)});
  const join=(i,adult=true)=>post('/join',{pass:passes[i],adult,fullName:'Arjun',student:true,collegeVerified:true});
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
  assert.equal((await (await post('/account',{},guest.token)).json()).collegeVerified,false);
  assert.equal((await post('/party',{type:'move',room:'plaza-2'},guest.token)).status,200);
  assert.equal((await (await post('/realtime-token',{},guest.token)).json()).room,'plaza-2');
  for(const user of [second,guest])assert.ok((await post('/leave',{},user.token)).ok);
  console.log('Invite, student status, sessions, receipts and room transfer passed');
  process.env.TEST_LOCAL_EDGE='1';
  process.env.TEST_PASSES=JSON.stringify(passes);
  await import('../campus/ride.mjs');
}finally{await server.stop()}
