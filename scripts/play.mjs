import {findAsset} from './web-assets.mjs';
import {height,inputTime} from '../movement.mjs';
import {transit,updateRider} from '../buggy.mjs';
import {ACCOUNT_CAN,PROTOCOL,ROOM_CAN,ack,applyInput,createPlayer,landing,motion,place,settle as settleBody,spawn} from '../shared/room.mjs';
import {shopNear} from '../shared/seats.mjs';
import http from 'node:http';
import { randomUUID, createHash, createHmac, timingSafeEqual } from 'node:crypto';
import { readFile, stat } from 'node:fs/promises';
import { networkInterfaces } from 'node:os';
import {getAccount,saveAccount,settle,blocked,publicProfile,roster,accountAction,moderate,issueIntent,confirmIntent,signInWithCollegeId,setLook,mission} from './pilot-store.mjs';
import {carryOf} from './store-menus.mjs';
import {partyService} from './parties.mjs';
const adminKey=randomUUID();let pilotOpen=true;
const realtimeSecret=process.env.PLAZA_REALTIME_SECRET||'';
if(process.env.REALTIME_WS_URL&&realtimeSecret.length<32)throw Error('Set PLAZA_REALTIME_SECRET to the shared 32+ character secret before enabling REALTIME_WS_URL');
function realtimeToken(account,player){
  if(!process.env.REALTIME_WS_URL)return undefined;
  if(realtimeSecret.length<32)throw Error('PLAZA_REALTIME_SECRET must be at least 32 characters when REALTIME_WS_URL is set');
  const claims={uid:String(account.id),room:player.room,epoch:player.epoch,exp:Date.now()+24*60*60*1000,
    profile:publicProfile(account),blockedIds:account.blocked.map(String),equipped:account.equipped||'none',
    effect:account.effects?{...account.meters,napEnd:account.napEnd,useStart:account.useStart||0,useEnd:account.useEnd||0,lastUsed:account.lastUsed||''}:{chai:0,noodles:0}};
  const payload=Buffer.from(JSON.stringify(claims)).toString('base64url');
  const signature=createHmac('sha256',realtimeSecret).update(payload).digest('base64url');
  return `${payload}.${signature}`;
}
function acceptPositionProof(value,player){
  if(!process.env.REALTIME_WS_URL||!value||realtimeSecret.length<32)return false;
  const [payload,signature,...extra]=value.split('.');if(!payload||!signature||extra.length)return false;
  let supplied;try{supplied=Buffer.from(signature,'base64url');}catch{return false;}
  const expected=createHmac('sha256',realtimeSecret).update(payload).digest();if(supplied.length!==expected.length||!timingSafeEqual(supplied,expected))return false;
  let claims;try{claims=JSON.parse(Buffer.from(payload,'base64url').toString('utf8'));}catch{return false;}
  const age=Date.now()-Number(claims.iat);
  if(claims.uid!==String(player.id)||claims.room!==player.room||claims.epoch!==player.epoch||!Number.isFinite(age)||age< -1000||age>10000||![claims.x,claims.y,claims.z].every(Number.isFinite)||claims.v!==PROTOCOL&&height(claims.x,claims.z,claims.y)===null||claims.y< -80||claims.y>80)return false;
  player.x=claims.x;player.y=claims.y;player.z=claims.z;player.realtimeProofAt=claims.iat;return true;
}
async function notifyRealtimeControl(updates){
  if(!process.env.REALTIME_WS_URL||!realtimeSecret||!updates.length)return;
  const endpoint=new URL(process.env.REALTIME_CONTROL_URL||'/control',process.env.REALTIME_WS_URL);
  endpoint.protocol=endpoint.protocol==='wss:'?'https:':endpoint.protocol==='ws:'?'http:':endpoint.protocol;
  endpoint.search='';
  const groups=new Map();for(const update of updates){const list=groups.get(update.fromRoom)||[];list.push(update);groups.set(update.fromRoom,list);}
  for(const roomUpdates of groups.values())for(let i=0;i<roomUpdates.length;i+=16){
    const body=JSON.stringify({updates:roomUpdates.slice(i,i+16)}),signature=createHmac('sha256',realtimeSecret).update(body).digest('base64url');
    try{
      const response=await fetch(endpoint,{method:'POST',headers:{'content-type':'application/json','x-plaza-control':signature},body,signal:AbortSignal.timeout(3500)});
      if(!response.ok)console.warn('Realtime room control returned HTTP',response.status);
    }catch(error){console.warn('Realtime room control could not reach Cloudflare:',error.message);}
  }
}
// Kiosk is centred at 223° in bay 219–227°. The interaction pad is just in front of its counter.
const SHOP_X=24.05*Math.cos(223*Math.PI/180),SHOP_Z=24.05*Math.sin(223*Math.PI/180);
const nearShop=p=>p.v===PROTOCOL?!!shopNear(p):Math.hypot(p.x-SHOP_X,p.z-SHOP_Z)<2.2&&p.y<2;

const players = new Map();
const isNew=p=>p?.v===PROTOCOL;
const parties=partyService(players,{getAccount,blocked,arrive:(p,others)=>{if(isNew(p))place(p,spawn(others.filter(isNew)));}});
const seats = [8,258].flatMap(start => [0,1,2,3].flatMap(row=>Array.from({length:15},(_,i)=>{
  const angle=(start+3+i*2.4)*Math.PI/180;
  const radius=22.38+row*.65;
  return {x:radius*Math.cos(angle),z:radius*Math.sin(angle),row:row+1};
})));
function nearest(p){
  if(Math.hypot(p.x,p.z)<19.98)return -1;
  let best=-1,limit=2.4**2;
  for(let i=0;i<seats.length;i++){
    const seat=seats[i],d=(p.x-seat.x)**2+(p.z-seat.z)**2;
    if(d>=limit)continue;
    let occupied=false;
    for(const q of players.values())if(q.room===p.room&&q.seat===i){occupied=true;break;}
    if(!occupied){best=i;limit=d;}
  }
  return best;
}
setInterval(()=>{
  const now=Date.now();
  for(const [key,p] of players){
    const account=getAccount(p.id);if(account.status!=='active'||!pilotOpen){
      if(process.env.REALTIME_WS_URL)void notifyRealtimeControl([{uid:p.id,fromRoom:p.room,action:'revoke'}]);
      removePlayer(key);continue;
    }
    if(settle(account).napEnd>Date.now()){p.dx=p.dz=0;continue;}
    if(now-p.seen>180000){removePlayer(key);continue;}
    if(isNew(p)){if(settleBody(p,now))broadcastNew(p);continue;}
    if(p.buggyId>=0){
      updateRider(p,now);
      p.simTime=now;
      continue;
    }
    if(p.seat>=0)continue;
    if(now-p.seen>650)p.dx=p.dz=0;
    // Keep a small uncommitted interval for late direction changes.
    advance(p,account,p.inputOrigin==null?now:now-110);
  }
},25).unref();
// Players of the old and the new game may share a room but stand in different worlds, so they never see each other.
function roomPeers(p){return [...players.values()].filter(q=>q.room===p.room&&isNew(q)===isNew(p));}
function advance(p,account,now){
  if(now<=p.simTime)return;
  const elapsed=Math.min(650,now-(p.simTime??now))/1000;
  p.simTime=now;
  if(p.buggyId>=0||p.seat>=0||account.napEnd>now)return;
  const ticks=Math.ceil(elapsed/.025);
  for(let tick=0;tick<ticks;tick++){
    const dt=elapsed/ticks;
    const falling=!!p.vy||p.y>(height(p.x,p.z,p.y)??p.y)+.01;
    if(!falling&&!p.dx&&!p.dz&&p.y<=(height(p.x,p.z,p.y)??p.y)+.01)break;
    const step=(p.sprint?7.6:3.8)*dt;
    // Only players within one simulation step can block this sweep.
    const nearby=[];
    for(const q of players.values()){
      if(q===p||q.room!==p.room||isNew(q)||Math.abs(q.x-p.x)>.88+step||Math.abs(q.z-p.z)>.88+step)continue;
      if(!blocked(account,getAccount(q.id)))nearby.push(q);
    }
    for(let i=0;i<4;i++){
      const x=p.x+p.dx*step/4,z=p.z+p.dz*step/4,y=height(x,z,p.y);
      if(y===null||y-p.y>.36)break;
      // Keep bodies apart, including players already sitting on the steps.
      if(nearby.some(q=>Math.abs(q.y-p.y)<1.5&&Math.hypot(x-q.x,z-q.z)<.88))break;
      Object.assign(p,{x,z});
      if(!p.vy&&Math.abs(y-p.y)<=.36)p.y=y;
    }
    const floor=height(p.x,p.z,p.y)??.6;
    if(p.vy||p.y>floor+.01){p.y+=((p.vy||0)-9*dt)*dt;p.vy=(p.vy||0)-18*dt;if(p.y<=floor){p.y=floor;p.vy=0;}}
    if(falling&&(!p.vy||now-(p.jumpSent||0)>=65)){p.jumpSent=now;broadcastMotion(p);}
    if(p.dx||p.dz)p.yaw=Math.atan2(p.dx,p.dz);
  }
}
const server=http.createServer(async(req,res)=>{
  const reply=(status,data)=>{res.writeHead(status,{'Content-Type':'application/json','Cache-Control':'no-store'});res.end(JSON.stringify(data));};
  try{
    const url=new URL(req.url,'http://localhost');
    if(process.env.PLAZA_ORIGIN_KEY&&req.headers['x-plaza-origin-key']!==process.env.PLAZA_ORIGIN_KEY)return reply(403,{});
    if(req.method==='GET'){
      if(url.pathname==='/status')return reply(200,{open:pilotOpen,online:players.size});
      if(url.pathname==='/accounts')return reply(200,{accounts:roster(),open:pilotOpen,online:players.size});
      const asset=await findAsset(url.pathname);
      if(!asset)return reply(404,{});
      const file=new URL('../'+asset[0],import.meta.url),info=await stat(file),etag='"'+info.size.toString(36)+'-'+Math.round(info.mtimeMs).toString(36)+'"';
      // A name with its content hash (?h=1a2b3c4d or ?1a2b3c4d) never changes meaning; everything else is checked on every load.
      const headers={'Content-Type':asset[1],'X-Content-Type-Options':'nosniff',ETag:etag,'Cache-Control':/^\?(h=)?[0-9a-f]{8,}$/.test(url.search)?'public, max-age=31536000, immutable':'no-cache'};
      if(req.headers['if-none-match']===etag){res.writeHead(304,headers);return res.end();}
      const bytes=await readFile(file);res.writeHead(200,headers);return res.end(bytes);
    }
    const originHost=req.headers.origin?new URL(req.headers.origin).host:'';
    const forwardedHost=String(req.headers['x-forwarded-host']||'').split(',')[0].trim();
    if(req.method!=='POST'||req.headers['x-plaza']!=='1'||(originHost&&originHost!==req.headers.host&&originHost!==forwardedHost))return reply(403,{});
    if(url.pathname==='/admin'){
      if(req.headers.authorization!==adminKey)return reply(403,{error:'Moderator key required'});
      let raw='';for await(const chunk of req){raw+=chunk;if(raw.length>4096)return reply(413,{});}const body=JSON.parse(raw);
      if(body.type==='toggle'){
        pilotOpen=body.open===true;
        if(!pilotOpen){await notifyRealtimeControl([...players.values()].map(p=>({uid:p.id,fromRoom:p.room,action:'revoke'})));for(const key of players.keys())removePlayer(key);}
        return reply(200,{open:pilotOpen});
      }
      return reply(200,moderate(body));
    }
    if(url.pathname==='/join'){
      if(!pilotOpen)return reply(403,{error:'Pilot paused by moderator'});
      let account=null,body={};
      let raw='';for await(const chunk of req){raw+=chunk;if(raw.length>4096)return reply(413,{});}
      try{body=JSON.parse(raw||'{}')||{};}catch{return reply(400,{error:'Invalid request'});}
      if(url.searchParams.has('account')){
        if(process.env.PLAZA_ORIGIN_KEY)return reply(403,{error:'Demo accounts are local only'});
        const requested=url.searchParams.get('account');
        const id=requested==='demo'?[...Array(16)].map((_,i)=>i+1).find(candidate=>getAccount(candidate)?.status==='active'&&![...players.values()].some(q=>q.id===candidate)):Number(requested);
        account=getAccount(id);
        if(!account||account.status!=='active')return reply(403,{error:'Choose an active test account'});
      }else{
        try{account=signInWithCollegeId(body);}
        catch(e){return reply(e.message.includes('suspended')?403:400,{error:e.message});}
      }
      if(body.look)account=setLook(account,body.look);
      for(const [key,q] of players)if(q.id===account.id)removePlayer(key);
      const room=['plaza-1','plaza-2','plaza-3'].find(rm=>[...players.values()].filter(q=>q.room===rm).length<16);
      if(!room)return reply(403,{error:'All plaza rooms are full right now'});
      const occupants=[...players.values()].filter(q=>q.room===room).length;
      // Spawn around the exact plaza centre without stacking players on top of one another.
      const spawn=occupants===0?{x:0,z:0}:{x:Math.cos(occupants*2.399)*Math.min(4.2,1.1+occupants*.24),z:Math.sin(occupants*2.399)*Math.min(4.2,1.1+occupants*.24)};
      const token=randomUUID();
      const player={id:account.id,room,epoch:randomUUID(),x:spawn.x,z:spawn.z,y:.6,dx:0,dz:0,yaw:0,seen:Date.now(),seat:-1};
      players.set(token,player);
      return reply(200,{token,id:account.id,name:account.name,collegeId:account.collegeId||'',room,can:ACCOUNT_CAN,realtimeUrl:process.env.REALTIME_WS_URL||'',realtimeToken:realtimeToken(account,player)});
    }
    const p=players.get(req.headers.authorization);
    if(!p)return reply(401,{});
    if(getAccount(p.id).status!=='active'||!pilotOpen){
      if(process.env.REALTIME_WS_URL)await notifyRealtimeControl([{uid:p.id,fromRoom:p.room,action:'revoke'}]);
      removePlayer(req.headers.authorization);return reply(401,{});
    }
    if(url.pathname==='/session-heartbeat'){p.seen=Date.now();return reply(200,{});}
    if(url.pathname==='/realtime-token')return reply(200,{token:realtimeToken(getAccount(p.id),p),room:p.room});
    if(['/account','/intent','/confirm','/party','/owner','/mission'].includes(url.pathname)){
      let raw='';for await(const chunk of req){raw+=chunk;if(raw.length>4096)return reply(413,{});}const body=JSON.parse(raw||'{}');
      if(players.get(req.headers.authorization)!==p||!pilotOpen||getAccount(p.id).status!=='active')return reply(401,{error:'Session changed; sign in again'});
      const positionVerified=acceptPositionProof(req.headers['x-plaza-position']||'',p);
      if(process.env.REALTIME_WS_URL&&!positionVerified&&(['intent','confirm'].includes(url.pathname)||['purchase','use','refill'].includes(body.type)))return reply(403,{error:'Reconnect to the plaza before completing this action'});
      try{const context={nearShop:nearShop(p),room:p.room,epoch:p.epoch,...(isNew(p)?{menus:true,counter:shopNear(p)}:{})};let result,controlUpdates=[];
      if(url.pathname==='/mission')return reply(200,mission(p.id,body,p.run));
      if(url.pathname==='/owner')result=testTool(p,body);
      else if(url.pathname==='/intent')result=issueIntent(p.id,body,context);
      else if(url.pathname==='/confirm')result=confirmIntent(p.id,body.intent,context);
      else if(url.pathname==='/party'){
        if(body.type){const rooms=new Map([...players.values()].map(q=>[q,q.room]));result=parties.action(p.id,body);for(const [q,oldRoom] of rooms)if(q.room!==oldRoom){moveSockets(q,oldRoom);if(process.env.REALTIME_WS_URL)controlUpdates.push({uid:q.id,fromRoom:oldRoom,toRoom:q.room,token:realtimeToken(getAccount(q.id),q)});}}
        else result=parties.state(p.id);
      }
      else {if(['purchase','use','refill'].includes(body.type))throw Error('Request a confirmation first');result=body.type?accountAction(p.id,body,nearShop(p)):settle(getAccount(p.id));}
      if(body.type==='block'){parties.onBlock(p.id,Number(body.target));if(isNew(p))place(p,spawn(roomPeers(p).filter(q=>q!==p)));else{p.x=0;p.z=0;p.y=.6;p.seat=-1;p.dx=p.dz=0;}p.epoch=randomUUID();}
      const refresh=process.env.REALTIME_WS_URL&&(url.pathname==='/confirm'||!!body.type)?realtimeToken(getAccount(p.id),p):'';
      if(body.type==='block'&&refresh)controlUpdates.push({uid:p.id,fromRoom:p.room,toRoom:p.room,token:refresh});
      await notifyRealtimeControl(controlUpdates);
      if(body.type==='block'&&!process.env.REALTIME_WS_URL)for(const peer of sockets.get(p.room)||[])peer.send(snapshotFor(peer.player));
      else if(isNew(p)&&(url.pathname==='/confirm'||body.type&&['/account','/owner'].includes(url.pathname)))announce(p.room);
      return reply(200,refresh?{...result,realtimeToken:refresh,realtimeRoom:p.room}:result);}catch(e){return reply(400,{error:e.message});}
    }
    if(url.pathname==='/leave'){removePlayer(req.headers.authorization);return reply(200,{});}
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
    if(act==='jump'&&p.seat<0&&!(p.buggyId>=0)&&!p.vy&&Math.abs(p.y-(height(p.x,p.z,p.y)??.6))<.03)p.vy=5.4;
    if(act==='stand')p.seat=-1;
    if(act==='sit'&&p.seat<0&&!(p.buggyId>=0)&&!p.vy){const i=nearest(p);if(i>=0){const s=seats[i];Object.assign(p,{seat:i,x:s.x,z:s.z,y:height(s.x,s.z),vy:0,dx:0,dz:0,yaw:Math.atan2(-s.x,-s.z)});}}
    if(act)transit(p,act,Date.now(),roomPeers(p));
    }
    const viewer=getAccount(p.id),visible=roomPeers(p).filter(q=>!blocked(viewer,getAccount(q.id)));
    const encountered=visible.filter(q=>q.id!==p.id).map(q=>q.id),recent=[...new Set([...viewer.recent,...encountered])];if(recent.length!==viewer.recent.length){viewer.recent=recent;saveAccount(viewer);}
    reply(200,{time:Date.now(),room:p.room,epoch:p.epoch,actionAck:p.actionAck??0,tier:seats[nearest(p)]?.row,nearShop:nearShop(p),shopDistance:Math.round(Math.hypot(p.x-SHOP_X,p.z-SHOP_Z)),players:visible.map(q=>{const a=settle(getAccount(q.id));return {id:q.id,seq:q.wsSeq,dx:q.dx,dz:q.dz,sprint:q.sprint,x:q.x,y:q.y,z:q.z,yaw:q.yaw,seat:q.seat,buggyId:q.buggyId??-1,buggySeat:q.buggySeat??-1,vy:q.vy||0,airborne:!!q.vy||!(q.buggyId>=0)&&q.y>(height(q.x,q.z,q.y)??.6)+.03,...publicProfile(a),equipped:a.equipped||'none',umbrella:a.equipped==='umbrella',effect:viewer.effects?{...a.meters,napEnd:a.napEnd,useStart:a.useStart||0,useEnd:nearShop(q)?a.useEnd||0:0,lastUsed:a.lastUsed||''}:{chai:0,noodles:0}};})});
  }catch{if(!res.headersSent)reply(404,{});}
});
// Tiny local WebSocket endpoint for the offline pilot. The production realtime
// endpoint is a room Durable Object (see cloudflare/worker.mjs).
const wsFrame=(value)=>{
  const payload=Buffer.from(JSON.stringify(value));
  if(payload.length<126)return Buffer.concat([Buffer.from([0x81,payload.length]),payload]);
  if(payload.length<=65535){const head=Buffer.alloc(4);head[0]=0x81;head[1]=126;head.writeUInt16BE(payload.length,2);return Buffer.concat([head,payload]);}
  const head=Buffer.alloc(10);head[0]=0x81;head[1]=127;head.writeBigUInt64BE(BigInt(payload.length),2);return Buffer.concat([head,payload]);
};
function readFrames(buffer,onText,onClose,onPong){
  let offset=0;
  while(buffer.length-offset>=2){
    const start=offset,b0=buffer[offset++],b1=buffer[offset++],opcode=b0&15,masked=!!(b1&128);let length=b1&127;
    if((b0&0x70)||!(b0&0x80)){onClose(1002);return Buffer.alloc(0);}
    if(length===126){if(buffer.length-offset<2)return buffer.subarray(start);length=buffer.readUInt16BE(offset);offset+=2;}
    else if(length===127){if(buffer.length-offset<8)return buffer.subarray(start);const wide=buffer.readBigUInt64BE(offset);if(wide>4096n){onClose(1009);return Buffer.alloc(0);}length=Number(wide);offset+=8;}
    const maskBytes=masked?4:0;if(!masked){onClose(1002);return Buffer.alloc(0);}if(length>4096){onClose(1009);return Buffer.alloc(0);}if(buffer.length-offset<maskBytes+length)return buffer.subarray(start);
    if(opcode>=8&&length>125){onClose(1002);return Buffer.alloc(0);}
    const mask=buffer.subarray(offset,offset+4);offset+=4;const body=Buffer.from(buffer.subarray(offset,offset+length));offset+=length;
    if(masked)for(let i=0;i<body.length;i++)body[i]^=mask[i&3];
    if(opcode===8){onClose(1000);return buffer.subarray(offset);}
    if(opcode===9){onPong(body);continue;}
    if(opcode===1)onText(body.toString('utf8'));
    else if(opcode!==10){onClose(1003);return Buffer.alloc(0);}
  }
  return buffer.subarray(offset);
}
let stateTime=Date.now();
const nextStateTime=()=>stateTime=Math.max(Date.now(),stateTime+.01);
function broadcastMotion(player){
  const cache=new Map();
  function account(id){
    if(!cache.has(id))cache.set(id,getAccount(id));
    return cache.get(id);
  }
  for(const peer of sockets.get(player.room)||[]){
    if(isNew(peer.player))continue;
    const state=snapshotFor(peer.player,player,account);
    if(peer.player===player||!state.players.length){peer.send(state);continue;}
    // Group concurrent movement into one socket write per observer per frame.
    const queue=peer.motion??=new Map();
    if(!queue.size)setTimeout(()=>{
      if(!queue.size)return;
      const latest=peer.latest;
      const players=[...queue.values()];queue.clear();
      peer.send({...latest,time:nextStateTime(),players});
    },40).unref();
    peer.latest=state;
    queue.set(player.id,{...state.players[0],sampleTime:state.time});
  }
}
// New game: everything about everybody on arrival and departure, only movement in between.
function snapshotNew(p){
  const viewer=getAccount(p.id),rows=roomPeers(p).filter(q=>q===p||!blocked(viewer,getAccount(q.id)));
  const recent=[...new Set([...viewer.recent,...rows.filter(q=>q!==p).map(q=>q.id)])];
  if(recent.length!==viewer.recent.length){viewer.recent=recent;saveAccount(viewer);}
  return {type:'state',v:PROTOCOL,time:nextStateTime(),room:p.room,epoch:p.epoch,interval:100,can:ROOM_CAN,partial:false,players:rows.map(q=>{
    const a=settle(getAccount(q.id)),effect=viewer.effects?{...a.meters,napEnd:a.napEnd,useStart:a.useStart||0,useEnd:a.useEnd||0,lastUsed:a.lastUsed||'',carry:carryOf(a)}:{chai:0,noodles:0};
    return {...publicProfile(a),equipped:a.equipped||'none',effect,...motion(q,q.id,q===p),...(q===p?ack(q):{})};
  })};
}
function broadcastNew(p,trail){
  const own=getAccount(p.id),time=nextStateTime(),others={type:'state',time,partial:true,players:[{...motion(p,p.id),trail}]};
  for(const peer of sockets.get(p.room)||[]){
    if(!isNew(peer.player))continue;
    if(peer.player===p)peer.send({type:'state',time,partial:true,players:[{...motion(p,p.id,true),...ack(p)}]});
    else if(!blocked(own,getAccount(peer.player.id)))peer.send(others);
  }
}
const waiting=new Set();
/** Names, looks or effects changed. Several changes at once become one message. */
function announce(room){
  if(waiting.has(room))return;
  waiting.add(room);
  setTimeout(()=>{waiting.delete(room);for(const peer of sockets.get(room)||[])if(isNew(peer.player))peer.send(snapshotNew(peer.player));},60).unref();
}
// Teleport and restock for test accounts, only while the server answers this computer alone.
function testTool(p,body){
  if(host!=='127.0.0.1'||!isNew(p)||p.id>16)throw Error('Owner pass required');
  if(body.type==='visit'){
    const spot=landing(body.destination,roomPeers(p).filter(q=>q!==p));
    if(!spot)throw Error('No clear landing here. Try another spot.');
    place(p,spot);broadcastNew(p);
    return spot;
  }
  const a=settle(getAccount(p.id));
  if(body.type==='kit'){a.balance=Math.max(1000,a.balance);for(const item of ['chai','noodles'])a.inventory[item]=Math.max(10,a.inventory[item]);a.inventory.umbrella=1;}
  else if(body.type==='recover')Object.assign(a,{meters:{chai:0,noodles:0},napEnd:0,lockEnd:0,decay:0,useStart:0,useEnd:0,lastUsed:''});
  else throw Error('Unknown owner action');
  saveAccount(a);
  return {ok:true};
}
function inputNew(p,msg){
  const now=Date.now(),account=getAccount(p.id),peers=roomPeers(p).filter(q=>q!==p&&!blocked(account,getAccount(q.id)));
  const result=applyInput(p,msg,now,peers,settle(account).napEnd>now);
  if(!result)return;
  p.seen=now;
  broadcastNew(p,result.trail);
}
function snapshotFor(p,changed=null,account=getAccount){
  if(isNew(p))return snapshotNew(p);
  const viewer=account(p.id),visible=(changed?[changed]:[...players.values()]).filter(q=>q.room===p.room&&!isNew(q)&&!blocked(viewer,account(q.id)));
  const encountered=visible.filter(q=>q.id!==p.id).map(q=>q.id),recent=[...new Set([...viewer.recent,...encountered])];
  if(recent.length!==viewer.recent.length){viewer.recent=recent;saveAccount(viewer);}
  const profile=q=>{const a=settle(account(q.id));return {id:q.id,emote:q.emote,emoteEnd:q.emoteEnd,seq:q.wsSeq,dx:q.dx,dz:q.dz,sprint:q.sprint,x:q.x,y:q.y,z:q.z,yaw:q.yaw,seat:q.seat,buggyId:q.buggyId??-1,buggySeat:q.buggySeat??-1,vy:q.vy||0,airborne:!!q.vy||!(q.buggyId>=0)&&q.y>(height(q.x,q.z,q.y)??.6)+.03,...publicProfile(a),equipped:a.equipped||'none',umbrella:a.equipped==='umbrella',effect:viewer.effects?{...a.meters,napEnd:a.napEnd,useStart:a.useStart||0,useEnd:nearShop(q)?a.useEnd||0:0,lastUsed:a.lastUsed||''}:{chai:0,noodles:0}};};
  return {type:'state',time:nextStateTime(),room:p.room,epoch:p.epoch,actionAck:p.actionAck??0,tier:seats[nearest(p)]?.row,nearShop:nearShop(p),shopDistance:Math.round(Math.hypot(p.x-SHOP_X,p.z-SHOP_Z)),partial:!!changed,players:changed?(visible.some(q=>q===changed)?[profile(changed)]:[]):visible.map(profile)};
}
const sockets=new Map();
function removePlayer(key){
  const player=players.get(key);if(!player)return;
  for(const peer of sockets.get(player.room)||[])if(peer.player===player)peer.close(1001);
  players.delete(key);
  for(const peer of sockets.get(player.room)||[])peer.send(snapshotFor(peer.player));
}
function moveSockets(player,oldRoom){
  const oldSet=sockets.get(oldRoom),moving=oldSet?[...oldSet].filter(peer=>peer.player===player):[];
  for(const peer of moving)oldSet.delete(peer);
  if(oldSet&&!oldSet.size)sockets.delete(oldRoom);
  for(const peer of oldSet||[])peer.send(snapshotFor(peer.player));
  if(moving.length){const next=sockets.get(player.room)||new Set();for(const peer of moving)next.add(peer);sockets.set(player.room,next);}
  for(const peer of sockets.get(player.room)||[])peer.send(snapshotFor(peer.player));
}
server.on('upgrade',(req,socket)=>{
  const url=new URL(req.url,'http://localhost');
  if(process.env.PLAZA_ORIGIN_KEY||url.pathname!=='/realtime'||req.headers.upgrade?.toLowerCase()!=='websocket'||!req.headers['sec-websocket-key']){socket.destroy();return;}
  if(req.headers.origin&&new URL(req.headers.origin).host!==req.headers.host){socket.destroy();return;}
  const accept=createHash('sha1').update(req.headers['sec-websocket-key']+'258EAFA5-E914-47DA-95CA-C5AB0DC85B11').digest('base64');
  socket.write('HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: '+accept+'\r\n\r\n');
  let input=Buffer.alloc(0),player=null,closed=false;
  const close=(code=1000)=>{if(closed)return;closed=true;try{socket.write(Buffer.from([0x88,0x02,(code>>8)&255,code&255]));}catch{}socket.end();if(player){const set=sockets.get(player.room);set?.delete(connection);if(!set?.size)sockets.delete(player.room);}};
  const connection={player:null,send(value){if(!value.partial)this.motion?.clear();if(!closed&&socket.writable)socket.write(wsFrame(value));},close};
  socket.on('data',chunk=>{input=Buffer.concat([input,chunk]);input=readFrames(input,raw=>{
    let msg;try{msg=JSON.parse(raw);}catch{close(1007);return;}
    if(!msg||typeof msg!=='object'){close(1007);return;}
    if(!player){if(msg.type!=='join'||typeof msg.token!=='string'){close(1008);return;}player=players.get(msg.token);if(!player||!pilotOpen||getAccount(player.id).status!=='active'){close(1008);return;}connection.player=player;
      if(msg.v===PROTOCOL&&!isNew(player))Object.assign(player,createPlayer(spawn(roomPeers({...player,v:PROTOCOL}).filter(q=>q!==player)),Date.now()),{v:PROTOCOL});
      const set=sockets.get(player.room)||new Set();set.add(connection);sockets.set(player.room,set);
      if(isNew(player)){for(const peer of set)if(isNew(peer.player))peer.send(snapshotNew(peer.player));return;}
      connection.send(snapshotFor(player));for(const peer of set)if(peer!==connection)peer.send(snapshotFor(peer.player,player));return;}
    if(isNew(player)){if(msg?.type==='input')inputNew(player,msg);return;}
    if(msg.type!=='input'||!Number.isSafeInteger(msg.seq)||msg.seq<=(player.wsSeq??-1))return;
    const x=Number(msg.x),z=Number(msg.z);if(!Number.isFinite(x)||!Number.isFinite(z))return;
    const received=Date.now();
    if(!player.dx&&!player.dz&&!player.vy&&(x||z))player.inputOrigin=null;
    advance(player,getAccount(player.id),inputTime(player,msg.stamp,received));
    if(Number.isInteger(msg.emote)&&msg.emote>=0&&msg.emote<8&&!(player.emoteEnd>Date.now())){
      player.emote=msg.emote;player.emoteEnd=Date.now()+2800;
    }
    player.wsSeq=msg.seq;const mag=Math.max(1,Math.hypot(x,z));Object.assign(player,{dx:x/mag,dz:z/mag,seen:Date.now(),sprint:msg.sprint===true});
    if(msg.actionId>(player.actionAck||0)&&msg.action==='jump'&&player.seat<0&&!(player.buggyId>=0)&&!player.vy&&Math.abs(player.y-(height(player.x,player.z,player.y)??.6))<.03)player.vy=5.4;
    if(msg.actionId>(player.actionAck||0)&&msg.action==='stand')player.seat=-1;
    if(msg.actionId>(player.actionAck||0)&&msg.action==='sit'&&player.seat<0&&!(player.buggyId>=0)&&!player.vy){const i=nearest(player);if(i>=0){const seat=seats[i];Object.assign(player,{seat:i,x:seat.x,z:seat.z,y:height(seat.x,seat.z),vy:0,dx:0,dz:0,yaw:Math.atan2(-seat.x,-seat.z)});}}
    if(msg.actionId>(player.actionAck||0)&&typeof msg.action==='string'){
      if(msg.action)transit(player,msg.action,received,roomPeers(player));
    }
    if(Number.isSafeInteger(msg.actionId))player.actionAck=Math.max(player.actionAck||0,msg.actionId);
    broadcastMotion(player);
  },close,payload=>{try{socket.write(Buffer.concat([Buffer.from([0x8a,payload.length]),payload]));}catch{}});});
  socket.on('close',()=>{closed=true;if(player){const set=sockets.get(player.room);set?.delete(connection);if(!set?.size)sockets.delete(player.room);}});
  socket.on('error',()=>close());
});
const rawPort=String(process.env.PEOPLEOFMIT_PLAY_PORT||'').trim();
const parsedPort=Number.parseInt(rawPort,10);
const port=/^\d+$/.test(rawPort)&&parsedPort>0&&parsedPort<65536?parsedPort:3000;
const host=process.argv.includes('--local')?'127.0.0.1':'0.0.0.0';
server.listen(port,host,()=>{
  console.log('Desktop: http://127.0.0.1:'+port);
  if(process.env.REALTIME_WS_URL)console.log('Realtime Durable Object: '+process.env.REALTIME_WS_URL);
  console.log('Local moderator key: '+adminKey);
  if(process.argv.includes('--lan'))for(const n of Object.values(networkInterfaces()).flat())if(n?.family==='IPv4'&&!n.internal)console.log('LAN: http://'+n.address+':'+port);
});
