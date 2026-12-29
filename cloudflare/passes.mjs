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
const ownerFile=dir+'owner.txt';
if(action==='owner'||action==='rotate-owner'){
  await writeFile(ownerFile,makePass().pass,{flag:action==='owner'?'wx':'w',mode:0o600});
}
const ownerPass=await readFile(ownerFile,'utf8').catch(e=>{if(e.code!=='ENOENT')throw e;return '';});
if(ownerPass&&!/^[\w-]{32}$/.test(ownerPass))throw Error('Invalid owner pass file');
if(action==='test'){
  const files=['play.js','pilot-ui.js','weather.js','drive.mjs','campus-ui.mjs','buggy.mjs','campus-surface.mjs','public/models/campus/manifest.json'];
  await Promise.all(files.map(async file=>{
    const expected=await readFile('.web-assets/'+file);
    for(let attempt=0;attempt<12;attempt++){
      const response=await fetch(site+'/'+file,{cache:'no-store',signal:AbortSignal.timeout(10000)});
      if(response.ok&&Buffer.from(await response.arrayBuffer()).equals(expected))return;
      await new Promise(resolve=>setTimeout(resolve,2500));
    }
    throw Error('Staging is still serving a different build of '+file);
  }));
  console.log('Route, menu, coordinate frame and model manifest match staging');
  process.env.TEST_LOCAL_EDGE='1';
  process.env.TEST_SITE=site;
  if(process.argv.includes('--main'))process.env.TEST_HOME=JSON.parse(await readFile('wrangler.jsonc','utf8')).vars.ALLOWED_ORIGIN;
  process.env.TEST_PASSES=JSON.stringify(data.players.slice(-2).map(p=>p.pass));
  if(process.argv.includes('--owner')){
    if(!ownerPass)throw Error('Set up the owner pass first.');
    await (await import('./owner.browser.mjs')).checkOwner(site,ownerPass,data.players.at(-1).pass);
  }else await import('../campus/ride.mjs');
}else{
  if(!['init','owner','rotate-owner'].includes(action)){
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
  const bindings={PLAZA_REALTIME_SECRET:data.secret,PLAZA_PASSES:JSON.stringify(hashes)};
  if(ownerPass)bindings.PLAZA_OWNER_HASH=createHash('sha256').update(ownerPass).digest('base64url');
  await writeFile(dir+'bindings.json',JSON.stringify(bindings),{mode:0o600});
  console.log('Private links saved in data/staging/invites.txt. Publish the staging secrets to apply changes.');
}
