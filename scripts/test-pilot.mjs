import {fixture} from './seat-fixture.mjs';
import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {randomUUID} from 'node:crypto';
process.env.PLAZA_DB=':memory:';
const {getAccount,saveAccount,accountAction,moderate,blocked,issueIntent,confirmIntent}=await import('./pilot-store.mjs');
const intent=randomUUID();
accountAction(1,{type:'purchase',item:'chai',intent},true);
accountAction(1,{type:'purchase',item:'chai',intent},true);
assert.equal(getAccount(1).balance,110);assert.equal(getAccount(1).inventory.chai,1);
assert.throws(()=>accountAction(2,{type:'purchase',item:'chai',intent},true));
assert.throws(()=>accountAction(1,{type:'purchase',item:'chai',intent:randomUUID()},false));
accountAction(1,{type:'friend',target:2});accountAction(2,{type:'friend',target:1});assert.ok(getAccount(1).friends.includes(2));
accountAction(1,{type:'block',target:2});assert.ok(blocked(getAccount(2),getAccount(1)));assert.equal(getAccount(2).friends.length,0);
accountAction(1,{type:'report',target:2,reason:'Test report'});assert.equal(moderate({type:'reports'}).length,1);
for(let i=0;i<5;i++){accountAction(3,{type:'purchase',item:'chai',intent:randomUUID()},true);const a=getAccount(3);a.useEnd=0;saveAccount(a);accountAction(3,{type:'use',item:'chai',intent:randomUUID()},true);}
const context={nearShop:true,room:'plaza-1',epoch:'a'};
const purchase=issueIntent(4,{type:'purchase',item:'chai'},context);confirmIntent(4,purchase.id,context);confirmIntent(4,purchase.id,context);assert.equal(getAccount(4).balance,110);
assert.throws(()=>confirmIntent(5,purchase.id,context));
const wrongRoom=issueIntent(4,{type:'purchase',item:'chai'},context);assert.ok(confirmIntent(4,wrongRoom.id,{...context,epoch:'b'}).terminal);assert.ok(confirmIntent(4,wrongRoom.id,context).error);assert.equal(getAccount(4).balance,110);
const expensive=issueIntent(4,{type:'purchase',item:'umbrella'},context);confirmIntent(4,expensive.id,context);const insufficient=issueIntent(4,{type:'purchase',item:'umbrella'},context);assert.ok(confirmIntent(4,insufficient.id,context).terminal);
const expired=issueIntent(5,{type:'purchase',item:'chai'},context),clock=Date.now;try{Date.now=()=>clock()+61000;assert.match(confirmIntent(5,expired.id,context).error,/expired/);}finally{Date.now=clock;}assert.equal(getAccount(5).balance,120);
assert.ok(getAccount(3).napEnd>Date.now());const lock=getAccount(3).lockEnd;accountAction(3,{type:'recover'});assert.equal(getAccount(3).lockEnd,lock);assert.equal(getAccount(3).meters.chai,0);
for(let id=1;id<=16;id++){const a=getAccount(id);assert.equal(a.balance,a.ledger.reduce((n,e)=>n+e.amount,0));}
const server=spawn(process.execPath,['--input-type=module','-e',fixture],{env:{...process.env,PEOPLEOFMIT_PLAY_PORT:'4193',PLAZA_DB:':memory:'},stdio:['ignore','pipe','pipe']});
try{
 let output='';const key=await new Promise((resolve,reject)=>{server.once('exit',()=>reject(Error('Server exited')));server.stdout.on('data',chunk=>{output+=chunk;const match=output.match(/Local moderator key: ([\w-]+)/);if(match)resolve(match[1]);});});
 const call=async(path,token='',body)=>{const r=await fetch('http://127.0.0.1:4193'+path,{method:'POST',headers:{'x-plaza':'1',authorization:token},body:body?JSON.stringify(body):undefined});return {status:r.status,data:await r.json()};};
 const sessions=[];for(let id=1;id<=16;id++){const r=await call('/join?account='+id);assert.equal(r.status,200);sessions.push(r.data.token);}
 const tick=token=>call('/tick?seq=1&x=0&z=0',token);
 assert.equal((await tick(sessions[0])).data.players.length,16);
 await Promise.all(sessions.map(token=>call('/tick?seq=2&x=0&z=0&action=sit&actionId=1',token)));
 const sitting=(await tick(sessions[0])).data.players.filter(p=>p.seat>=0);assert.equal(new Set(sitting.map(p=>p.seat)).size,sitting.length);assert.equal(sitting.length,16);
 await call('/account',sessions[2],{type:'friend',target:4});await call('/account',sessions[3],{type:'friend',target:3});
 await call('/party',sessions[2],{type:'create'});await call('/party',sessions[2],{type:'invite',target:4});const invite=(await call('/party',sessions[3],{})).data.invitations[0];await call('/party',sessions[3],{type:'accept',invite:invite.id});
 assert.equal((await call('/party',sessions[2],{type:'move',room:'plaza-2'})).status,200);
 assert.equal((await tick(sessions[2])).data.players.length,2);assert.equal((await tick(sessions[0])).data.players.length,14);
 await call('/party',sessions[2],{type:'move',room:'plaza-1'});
 await call('/account',sessions[2],{type:'block',target:4});assert.equal((await call('/party',sessions[2],{})).data.party,null);
 await call('/account',sessions[0],{type:'block',target:2});assert.equal((await tick(sessions[0])).data.players.length,15);assert.equal((await tick(sessions[1])).data.players.length,15);
 assert.equal((await call('/admin',sessions[0],{type:'reports'})).status,403);
 await call('/admin',key,{type:'suspend',target:2});assert.equal((await tick(sessions[1])).status,401);
 const replacement=await call('/join?account=1');assert.equal((await tick(sessions[0])).status,401);assert.equal((await tick(replacement.data.token)).status,200);
 await call('/admin',key,{type:'toggle',open:false});assert.equal((await tick(replacement.data.token)).status,401);
 console.log('PASS: 16 accounts, block filtering, report storage, mutual friendship, suspension, session fencing, pilot pause, purchase replay, proximity guard, recovery cooldown and ledger reconciliation');
}finally{server.kill();}
