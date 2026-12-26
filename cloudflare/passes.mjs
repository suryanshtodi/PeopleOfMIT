// Private operator files stay outside the web build and Git.
import {readFile,writeFile,mkdir} from 'node:fs/promises';
import {randomBytes,createHash} from 'node:crypto';
const dir='data/staging/';
const site=JSON.parse(await readFile('wrangler.jsonc','utf8')).env.staging.vars.ALLOWED_ORIGIN;
const [action,slot]=process.argv.slice(2);
const makePass=()=>({pass:randomBytes(24).toString('base64url'),student:false});
await mkdir(dir,{recursive:true});
const path=dir+'roster.json';
if(action==='init'){
  const data={secret:randomBytes(32).toString('base64url'),players:Array.from({length:18},makePass)};
  await writeFile(path,JSON.stringify(data),{flag:'wx',mode:0o600});
}
const data=JSON.parse(await readFile(path,'utf8'));
if(action==='test'){
  process.env.TEST_LOCAL_EDGE='1';
  process.env.TEST_SITE=site;
  process.env.TEST_PASSES=JSON.stringify(data.players.slice(-2).map(p=>p.pass));
  await import('../campus/ride.mjs');
}else{
  if(action!=='init'){
    if(!/^(?:[1-9]|1[0-6])$/.test(slot))throw Error('Choose a player number from 1 to 16.');
    if(action==='verify')data.players[slot-1].student=true;
    else if(action==='unverify')data.players[slot-1].student=false;
    else if(action==='replace')data.players[slot-1]=makePass();
    else throw Error('Use init, verify, unverify, replace or test.');
    await writeFile(path,JSON.stringify(data),{mode:0o600});
  }
  const links=data.players.slice(0,16).map(({pass,student},i)=>
    'Player '+(i+1)+(student?' (checked)':'')+'   '+site+'/play#pass='+pass);
  await writeFile(dir+'invites.txt',['Keep this file private. Each link opens one saved account.',
    'Keep the first link for yourself. Send each friend only their own link.','',...links].join('\n'),{mode:0o600});
  const hashes=data.players.map(({pass,student})=>({student,hash:createHash('sha256').update(pass).digest('base64url')}));
  await writeFile(dir+'bindings.json',JSON.stringify({PLAZA_REALTIME_SECRET:data.secret,PLAZA_PASSES:JSON.stringify(hashes)}),{mode:0o600});
  console.log('Private links saved in data/staging/invites.txt. Publish the staging secrets to apply changes.');
}
