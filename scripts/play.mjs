import http from 'node:http';
import { randomUUID } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import { networkInterfaces } from 'node:os';
import {getAccount,saveAccount,settle,blocked,publicProfile,roster,accountAction,moderate,issueIntent,confirmIntent,signInWithCollegeId} from './pilot-store.mjs';
import {partyService} from './parties.mjs';
const adminKey=randomUUID();let pilotOpen=true;
// Kiosk is centred at 223° in bay 219–227°. The interaction pad is just in front of its counter.
const SHOP_X=24.05*Math.cos(223*Math.PI/180),SHOP_Z=24.05*Math.sin(223*Math.PI/180);
const nearShop=p=>Math.hypot(p.x-SHOP_X,p.z-SHOP_Z)<1.85&&p.y<2;

const players = new Map();
const parties=partyService(players);
const seats = [8,258].flatMap(start => [0,1,2,3].flatMap(row=>Array.from({length:15},(_,i)=>{
  const angle=(start+3+i*2.4)*Math.PI/180;
  const radius=22.38+row*.65;
  return {x:radius*Math.cos(angle),z:radius*Math.sin(angle),row:row+1};
})));
const posts=[8,258].flatMap(start=>[0,10,20,30,40].map(d=>{const a=(start+d)*Math.PI/180;return [20.75*Math.cos(a),20.75*Math.sin(a)];}));
function height(x,z,last=.6){
  const r=Math.hypot(x,z), a=(Math.atan2(z,x)*180/Math.PI+360)%360;
  // Solid stall body and counter; retain a clear standing point in front for ordering.
  if(r>=24.72&&r<=27.55&&a>=219&&a<=227)return null;
  const seating=a>=8&&a<=48||a>=258&&a<=298;
  const shops=a>=48&&a<=118||a>=188&&a<=258;
  if(posts.some(([px,pz])=>Math.hypot(x-px,z-pz)<.39))return null;
  if(r>(seating?24.47:shops?27.32:24.8))return null;
  if(shops){
    const t=a-(a>=188?188:48);
    const bay=a>=188?t:t-60;
    if(r>=24&&bay>=1&&bay<=9){
      if(r>=26.8)return 3.045;
      if(bay>=5.3)return 1.24+(Math.floor((r-24)/.28)+1)*.1805;
      if(bay<=4.7)return 4.85-Math.floor((r-24)/.28)*.1805;
      return null;
    }
    if(r>=22){
      if(last>=4.35&&last<5.8&&r<22.58)return null;
      if(t<1.25||t>68.75)return null;
      const passage=last<3.69&&t>=22.8&&t<=27.2;
      if(r>24.72&&(t<32.8||t>37.2)&&!(bay>=1&&bay<=9)&&!passage)return null;
      if(r<22.7&&Math.abs(t-Math.round(t/10)*10)<1.25)return null;
      return last>4.35?4.85:1.24;
    }
  }
  if(seating&&r>=22.05)return .6+.34*(1+Math.floor((r-22.05)/.65));
  if(shops&&r>=20.4)return .6+.16*Math.min(4,1+Math.floor((r-20.4)/.38));
  return .6;
}
function nearest(p){
  return seats.map((s,i)=>({i,d:Math.hypot(p.x-s.x,p.z-s.z)}))
    .filter(s=>s.d<2.4&&![...players.values()].some(q=>q.room===p.room&&q.seat===s.i)).sort((a,b)=>a.d-b.d)[0]?.i??-1;
}
setInterval(()=>{
  const now=Date.now();
  for(const [key,p] of players){
    const account=getAccount(p.id);if(account.status!=='active'||!pilotOpen){players.delete(key);continue;}
    if(settle(account).napEnd>Date.now()){p.dx=p.dz=0;continue;}
    if(now-p.seen>30000){players.delete(key);continue;}
    if(p.seat>=0)continue;
    if(now-p.seen>350)p.dx=p.dz=0;
    const step=p.sprint ? .19 : .095;
    for(let i=0;i<4;i++){
      const x=p.x+p.dx*step/4,z=p.z+p.dz*step/4,y=height(x,z,p.y);
      if(y===null||y-p.y>.36)break;
      // Keep bodies apart, including players already sitting on the steps.
      if([...players.values()].some(q=>q!==p&&q.room===p.room&&!blocked(account,getAccount(q.id))&&Math.abs(q.y-p.y)<1.5&&Math.hypot(x-q.x,z-q.z)<.88))break;
      Object.assign(p,{x,z});
      if(!p.vy&&Math.abs(y-p.y)<=.36)p.y=y;
    }
    const floor=height(p.x,p.z,p.y)??.6;
    if(p.vy||p.y>floor+.01){p.vy=(p.vy||0)-.45;p.y+=p.vy*.025;if(p.y<=floor){p.y=floor;p.vy=0;}}
    if(p.dx||p.dz)p.yaw=Math.atan2(p.dx,p.dz);
  }
},25).unref();
const assets=new Map([['/',['play.html','text/html']],['/home',['landing.html','text/html']],['/landing-scene.js',['landing-scene.js','text/javascript']],['/pilot-ui.js',['pilot-ui.js','text/javascript']],['/play.js',['play.js','text/javascript']],['/weather.js',['weather.js','text/javascript']],['/profanity-filter.js',['scripts/profanity-filter.mjs','text/javascript']],['/plaza.glb',['public/models/mit-student-plaza.glb','model/gltf-binary']]]);
const server=http.createServer(async(req,res)=>{
  const reply=(status,data)=>{res.writeHead(status,{'Content-Type':'application/json','Cache-Control':'no-store'});res.end(JSON.stringify(data));};
  try{
    const url=new URL(req.url,'http://localhost');
    if(req.method==='GET'){
      if(url.pathname==='/accounts')return reply(200,{accounts:roster(),open:pilotOpen,online:players.size});
      let asset=assets.get(url.pathname);
      if(/^\/three\/(build|examples\/jsm)\/[\w/.-]+\.js$/.test(url.pathname)&&!url.pathname.includes('..'))asset=['node_modules'+url.pathname,'text/javascript'];
      if(!asset)return reply(404,{});
      const bytes=await readFile(new URL('../'+asset[0],import.meta.url));res.writeHead(200,{'Content-Type':asset[1]});return res.end(bytes);
    }
    const originHost=req.headers.origin?new URL(req.headers.origin).host:'';
    const forwardedHost=String(req.headers['x-forwarded-host']||'').split(',')[0].trim();
    if(req.method!=='POST'||req.headers['x-plaza']!=='1'||(originHost&&originHost!==req.headers.host&&originHost!==forwardedHost))return reply(403,{});
    if(url.pathname==='/admin'){
      if(req.headers.authorization!==adminKey)return reply(403,{error:'Moderator key required'});
      let raw='';for await(const chunk of req){raw+=chunk;if(raw.length>4096)return reply(413,{});}const body=JSON.parse(raw);
      if(body.type==='toggle'){pilotOpen=body.open===true;return reply(200,{open:pilotOpen});}
      return reply(200,moderate(body));
    }
    if(url.pathname==='/join'){
      if(!pilotOpen)return reply(403,{error:'Pilot paused by moderator'});
      let account=null;
      if(url.searchParams.has('account')){
        const requested=url.searchParams.get('account');
        const id=requested==='demo'?[...Array(16)].map((_,i)=>i+1).find(candidate=>getAccount(candidate)?.status==='active'&&![...players.values()].some(q=>q.id===candidate)):Number(requested);
        account=getAccount(id);
        if(!account||account.status!=='active')return reply(403,{error:'Choose an active test account'});
      }else{
        let raw='';for await(const chunk of req){raw+=chunk;if(raw.length>4096)return reply(413,{});}
        try{account=signInWithCollegeId(JSON.parse(raw||'{}'));}
        catch(e){return reply(e.message.includes('suspended')?403:400,{error:e.message});}
      }
      for(const [key,q] of players)if(q.id===account.id)players.delete(key);
      const room=['plaza-1','plaza-2','plaza-3'].find(rm=>[...players.values()].filter(q=>q.room===rm).length<16);
      if(!room)return reply(403,{error:'All plaza rooms are full right now'});
      const occupants=[...players.values()].filter(q=>q.room===room).length;
      // Spawn around the exact plaza centre without stacking players on top of one another.
      const spawn=occupants===0?{x:0,z:0}:{x:Math.cos(occupants*2.399)*Math.min(4.2,1.1+occupants*.24),z:Math.sin(occupants*2.399)*Math.min(4.2,1.1+occupants*.24)};
      const token=randomUUID();
      players.set(token,{id:account.id,room,epoch:randomUUID(),x:spawn.x,z:spawn.z,y:.6,dx:0,dz:0,yaw:0,seen:Date.now(),seat:-1});
      return reply(200,{token,id:account.id,name:account.name,collegeId:account.collegeId||''});
    }
    const p=players.get(req.headers.authorization);
    if(!p)return reply(401,{});
    if(getAccount(p.id).status!=='active'||!pilotOpen){players.delete(req.headers.authorization);return reply(401,{});}
    if(['/account','/intent','/confirm','/party'].includes(url.pathname)){
      let raw='';for await(const chunk of req){raw+=chunk;if(raw.length>4096)return reply(413,{});}const body=JSON.parse(raw||'{}');
      if(players.get(req.headers.authorization)!==p||!pilotOpen||getAccount(p.id).status!=='active')return reply(401,{error:'Session changed; sign in again'});
      try{const context={nearShop:nearShop(p),room:p.room,epoch:p.epoch};let result;
      if(url.pathname==='/intent')result=issueIntent(p.id,body,context);
      else if(url.pathname==='/confirm')result=confirmIntent(p.id,body.intent,context);
      else if(url.pathname==='/party')result=body.type?parties.action(p.id,body):parties.state(p.id);
      else {if(['purchase','use','refill'].includes(body.type))throw Error('Request a confirmation first');result=body.type?accountAction(p.id,body,nearShop(p)):settle(getAccount(p.id));}
      if(body.type==='block'){parties.onBlock(p.id,Number(body.target));p.x=0;p.z=0;p.y=.6;p.seat=-1;p.dx=p.dz=0;p.epoch=randomUUID();}
      return reply(200,result);}catch(e){return reply(400,{error:e.message});}
    }
    if(url.pathname==='/leave'){players.delete(req.headers.authorization);return reply(200,{});}
    if(url.pathname!=='/tick')return reply(404,{});
    const dx=Number(url.searchParams.get('x')),dz=Number(url.searchParams.get('z'));
    if(!Number.isFinite(dx)||!Number.isFinite(dz))return reply(400,{});
    const seq=Number(url.searchParams.get('seq'));
    if(!Number.isSafeInteger(seq)||seq<0)return reply(400,{});
    const epochMatches=!url.searchParams.has('epoch')||url.searchParams.get('epoch')===p.epoch;
    const fresh=epochMatches&&seq>(p.seq??-1);
    if(fresh){
    p.seq=seq;
    const mag=Math.max(1,Math.hypot(dx,dz));Object.assign(p,{dx:dx/mag,dz:dz/mag,seen:Date.now()});
    p.sprint=url.searchParams.get('sprint')==='1';
    }
    const act=url.searchParams.get('action');
    const actionId=Number(url.searchParams.get('actionId'));
    if(epochMatches&&Number.isSafeInteger(actionId)&&actionId>(p.actionAck??0)){
    p.actionAck=actionId;
    if(act==='jump'&&p.seat<0&&!p.vy&&Math.abs(p.y-(height(p.x,p.z,p.y)??.6))<.03)p.vy=5.4;
    if(act==='stand')p.seat=-1;
    if(act==='sit'&&p.seat<0&&!p.vy){const i=nearest(p);if(i>=0){const s=seats[i];Object.assign(p,{seat:i,x:s.x,z:s.z,y:height(s.x,s.z),vy:0,dx:0,dz:0,yaw:Math.atan2(-s.x,-s.z)});}}
    }
    const viewer=getAccount(p.id),visible=[...players.values()].filter(q=>q.room===p.room&&!blocked(viewer,getAccount(q.id)));
    const encountered=visible.filter(q=>q.id!==p.id).map(q=>q.id),recent=[...new Set([...viewer.recent,...encountered])];if(recent.length!==viewer.recent.length){viewer.recent=recent;saveAccount(viewer);}
    reply(200,{time:Date.now(),room:p.room,epoch:p.epoch,actionAck:p.actionAck??0,tier:seats[nearest(p)]?.row,nearShop:nearShop(p),shopDistance:Math.round(Math.hypot(p.x-SHOP_X,p.z-SHOP_Z)),players:visible.map(q=>{const a=settle(getAccount(q.id));return {id:q.id,x:q.x,y:q.y,z:q.z,yaw:q.yaw,seat:q.seat,vy:q.vy||0,airborne:!!q.vy||q.y>(height(q.x,q.z,q.y)??.6)+.03,...publicProfile(a),equipped:a.equipped||'none',umbrella:a.equipped==='umbrella',effect:viewer.effects?{...a.meters,napEnd:a.napEnd,useStart:a.useStart||0,useEnd:nearShop(q)?a.useEnd||0:0,lastUsed:a.lastUsed||''}:{chai:0,noodles:0}};})});
  }catch{if(!res.headersSent)reply(404,{});}
});
const rawPort=String(process.env.PEOPLEOFMIT_PLAY_PORT||'').trim();
const parsedPort=Number.parseInt(rawPort,10);
const port=/^\d+$/.test(rawPort)&&parsedPort>0&&parsedPort<65536?parsedPort:3000;
const host=process.argv.includes('--local')?'127.0.0.1':'0.0.0.0';
server.listen(port,host,()=>{
  console.log('Desktop: http://127.0.0.1:'+port);
  console.log('Local moderator key: '+adminKey);
  if(process.argv.includes('--lan'))for(const n of Object.values(networkInterfaces()).flat())if(n?.family==='IPv4'&&!n.internal)console.log('LAN: http://'+n.address+':'+port);
});
