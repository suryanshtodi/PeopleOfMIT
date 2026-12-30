import {forward} from './gateway.mjs';
import {transit,updateRider} from '../buggy.mjs';
import {height,inputTime} from '../movement.mjs';
import {landing} from './landing.mjs';
import {PROTOCOL,ROOM_CAN,ack,applyInput,createPlayer,landing as openLanding,motion,place,settle,spawn} from '../shared/room.mjs';
import { DurableObject } from 'cloudflare:workers';

import {signed,verify,unb64url} from './tickets.mjs';
export {PilotAccounts} from './accounts.mjs';
const encoder=new TextEncoder();
const deadline=180000;
async function verifySignature(signature,raw,secret){
  if(!signature||typeof signature!=='string')return false;
  try{
    const key=await crypto.subtle.importKey('raw',encoder.encode(secret),{name:'HMAC',hash:'SHA-256'},false,['verify']);
    return await crypto.subtle.verify('HMAC',key,unb64url(signature),encoder.encode(raw));
  }catch{return false;}
}

function isAllowedOrigin(origin, allowed) {
  if (!origin || !allowed) return false;
  return allowed.split(',').map((entry) => entry.trim()).filter(Boolean).includes(origin);
}

export default {
  async fetch(request,env){
    const url=new URL(request.url);
    if(['/play','/play/','/play.html'].includes(url.pathname)){
      if(!env.PLAYTEST_ORIGIN)return env.ASSETS.fetch(request);
      return new Response(null,{status:302,headers:{location:env.PLAYTEST_ORIGIN+'/play','cache-control':'no-store'}});
    }
    if(url.pathname==='/status'&&env.PLAYTEST_ORIGIN&&env.PILOT&&request.method==='GET'){
      return env.PILOT.fetch(env.PLAYTEST_ORIGIN+'/status');
    }
    if(url.pathname==='/health'){
      return Response.json({
        ok:true,
        service:'peopleofmit-realtime',
        originConfigured:Boolean(env.ACCOUNTS&&env.PLAZA_PASSES||env.API_ORIGIN&&env.PLAZA_ORIGIN_KEY?.length>=32),
        configured:Boolean(env.PLAZA_REALTIME_SECRET&&env.PLAZA_REALTIME_SECRET.length>=32),
        origins:Boolean(env.ALLOWED_ORIGIN&&env.ALLOWED_ORIGIN.trim())
      });
    }
    if(url.pathname==='/control'){
      if(env.ACCOUNTS)return new Response('Not found',{status:404});
      if(request.method!=='POST'||!env.PLAZA_REALTIME_SECRET||env.PLAZA_REALTIME_SECRET.length<32)return new Response('Control endpoint unavailable',{status:404});
      const raw=await request.text();if(raw.length>20000)return new Response('Payload too large',{status:413});
      if(!await verifySignature(request.headers.get('x-plaza-control'),raw,env.PLAZA_REALTIME_SECRET))return new Response('Unauthorized',{status:403});
      let body;try{body=JSON.parse(raw);}catch{return new Response('Invalid JSON',{status:400});}
      if(!Array.isArray(body.updates)||body.updates.length<1||body.updates.length>16)return new Response('Invalid updates',{status:400});
      const grouped=new Map();
      for(const update of body.updates){
        if(update.action==='revoke'){
          if(!update.uid||!/^plaza-[1-3]$/.test(update.fromRoom||''))return new Response('Invalid revocation',{status:403});
          const list=grouped.get(update.fromRoom)||[];list.push(update);grouped.set(update.fromRoom,list);continue;
        }
        const claims=await verify(update.token,env.PLAZA_REALTIME_SECRET);
        if(!claims||claims.uid!==String(update.uid)||claims.room!==update.toRoom||!/^plaza-[1-3]$/.test(update.fromRoom||''))return new Response('Invalid session update',{status:403});
        const list=grouped.get(update.fromRoom)||[];list.push({...update,token:update.token});grouped.set(update.fromRoom,list);
      }
      for(const [room,updates] of grouped){
        const id=env.ROOMS.idFromName(room),stub=env.ROOMS.get(id);
        const result=await stub.fetch(new Request('https://room.internal/control',{method:'POST',headers:{'content-type':'application/json','x-plaza-room':room,'x-plaza-internal':'1'},body:JSON.stringify({updates})}));
        if(!result.ok)return new Response('Room update failed',{status:502});
      }
      return Response.json({ok:true});
    }
    if(url.pathname!=='/realtime')return forward(request,env,url,isAllowedOrigin(request.headers.get('Origin'),env.ALLOWED_ORIGIN));
    if(request.headers.get('Upgrade')?.toLowerCase()!=='websocket')return new Response('WebSocket upgrade required',{status:426});
    const origin=request.headers.get('Origin');
    if(!isAllowedOrigin(origin,env.ALLOWED_ORIGIN))return new Response('Origin not allowed',{status:403});
    if(!env.PLAZA_REALTIME_SECRET||env.PLAZA_REALTIME_SECRET.length<32)return new Response('Realtime service is not configured',{status:503});
    const room=url.searchParams.get('room');
    if(!/^plaza-[1-3]$/.test(room||'')&&!(env.ACCOUNTS&&room==='studio'))return new Response('Unknown room',{status:400});
    const id=env.ROOMS.idFromName(room);
    const headers=new Headers(request.headers);headers.set('x-plaza-room',room);
    return env.ROOMS.get(id).fetch(new Request(request,{headers}));
  }
};

export class PlazaRoom extends DurableObject {
  constructor(ctx,env){
    super(ctx,env);this.ctx=ctx;this.env=env;
    ctx.blockConcurrencyWhile(async()=>{
      ctx.storage.sql.exec('CREATE TABLE IF NOT EXISTS room_meta(key TEXT PRIMARY KEY, value TEXT NOT NULL)');
      ctx.storage.sql.exec("INSERT OR IGNORE INTO room_meta(key,value) VALUES('schema','1')");
    });
  }

  async fetch(request){
    const requestRoom=request.headers.get('x-plaza-room')||'';
    if(/^(plaza-[1-3]|studio)$/.test(requestRoom))this.roomName=requestRoom;
    if(new URL(request.url).pathname==='/control'){
      if(request.method!=='POST'||request.headers.get('x-plaza-internal')!=='1')return new Response('Forbidden',{status:403});
      const room=requestRoom;if(room!==this.roomName)return new Response('Room mismatch',{status:403});
      let body;try{body=await request.json();}catch{return new Response('Invalid JSON',{status:400});}
      for(const update of body.updates||[]){
        if(update.action==='revoke'){
          for(const ws of this.ctx.getWebSockets())if(ws.deserializeAttachment()?.claims?.uid===String(update.uid)&&(!update.epoch||ws.deserializeAttachment().claims.epoch===update.epoch))ws.close(4003,'Session inactive');
          continue;
        }
        const next=await verify(update.token,this.env.PLAZA_REALTIME_SECRET);
        if(!next||next.uid!==String(update.uid)||next.room!==update.toRoom||update.fromRoom!==room)return new Response('Invalid update',{status:403});
        for(const ws of this.ctx.getWebSockets()){
          const attachment=ws.deserializeAttachment()||{};
          if(attachment.claims?.uid!==next.uid)continue;
          if(next.room!==room){ws.send(JSON.stringify({type:'room-move',room:next.room,token:update.token}));ws.close(4000,'Room changed');continue;}
          attachment.claims=next;ws.serializeAttachment(attachment);
        }
      }
      await this.broadcast();return Response.json({ok:true});
    }
    if(request.headers.get('Upgrade')?.toLowerCase()!=='websocket')return new Response('WebSocket upgrade required',{status:426});
    this.roomName=request.headers.get('x-plaza-room')||'';
    const pair=new WebSocketPair(),[client,server]=Object.values(pair);
    const tag=crypto.randomUUID();
    this.ctx.acceptWebSocket(server,['plaza']);
    server.serializeAttachment({tag,room:this.roomName});
    server.send(JSON.stringify({type:'ready',tag}));
    return new Response(null,{status:101,webSocket:client});
  }

  async authorized({uid,room,epoch}){
    return !this.env.ACCOUNTS||this.env.ACCOUNTS.getByName('pilot').active(uid,room,epoch);
  }
  // Private Durable Object call from PilotAccounts. No client movement message can call this.
  async visit(uid,epoch,destination){
    const sockets=this.ctx.getWebSockets().filter(ws=>ws.readyState===WebSocket.OPEN);
    const ws=sockets.find(socket=>{
      const claims=socket.deserializeAttachment()?.claims;
      return claims?.uid===uid&&claims.epoch===epoch&&claims.exp>Date.now();
    });
    if(!ws)return null;
    const data=ws.deserializeAttachment();
    if(data.v===PROTOCOL){
      const spot=openLanding(destination,this.rowsNew().filter(row=>row.data.claims.uid!==uid).map(row=>row.data.player));
      if(!spot)return null;
      place(data.player,spot);
      ws.serializeAttachment(data);
      this.sendMotion(data);
      return spot;
    }
    const spot=landing(destination,this.activePlayers().filter(row=>row.claims.uid!==uid&&row.v!==PROTOCOL).map(row=>row.player));
    if(!spot)return null;
    Object.assign(data.player,spot,{dx:0,dz:0,vy:0,buggyId:-1,buggySeat:-1,seat:-1,sprint:false,updated_ms:Date.now(),transfer:(data.player.transfer||0)+1});
    ws.serializeAttachment(data);
    await this.broadcast(uid);
    return spot;
  }
  async webSocketMessage(ws,message){
    if(typeof message!=='string'||message.length>4096){ws.close(1009,'Message too large');return;}
    let msg;try{msg=JSON.parse(message);}catch{ws.close(1007,'Invalid JSON');return;}
    const attachment=ws.deserializeAttachment()||{};
    if(attachment.joining)return;
    if(!msg||typeof msg!=='object'){ws.close(1007,'Invalid input');return;}
    if(!attachment.claims){
      if(msg.type!=='join'){ws.close(1008,'Join required');return;}
      ws.serializeAttachment({...attachment,joining:true});
      const claims=await verify(msg.token,this.env.PLAZA_REALTIME_SECRET);
      if(!claims||claims.room!==attachment.room||!await this.authorized(claims)){ws.close(1008,'Session expired');return;}
      const sockets=this.ctx.getWebSockets();
      let resumed=null;
      for(const other of sockets){
        if(other===ws)continue;
        const data=other.deserializeAttachment()||{};
        if(data.claims?.uid===claims.uid){if(data.v===PROTOCOL&&data.claims.epoch===claims.epoch)resumed=data.player;other.close(4001,'Session replaced');}
      }
      const active=this.activePlayers().filter(row=>row.claims.uid!==claims.uid);
      if(active.length>=16){ws.close(4003,'Room full');return;}
      if(msg.v===PROTOCOL){this.enterNew(ws,attachment,claims,active,resumed);return;}
      const spawn=this.spawnPoint(active.length),now=Date.now();
      const data={tag:attachment.tag,room:attachment.room,claims,seq:-1,lastInput:now,lastFrameAt:0,player:{x:spawn.x,y:.6,z:spawn.z,yaw:0,dx:0,dz:0,sprint:false,seat:-1,vy:0,seq:-1,action_ack:0,updated_ms:now}};
      ws.serializeAttachment(data);
      await this.broadcast();return;
    }
    const claims=attachment.claims;
    if(claims.exp<=Date.now()){ws.close(1008,'Session expired');return;}
    if(msg.type==='refresh'){
      const next=await verify(msg.token,this.env.PLAZA_REALTIME_SECRET);
      if(!next||next.uid!==claims.uid||next.room!==claims.room||!await this.authorized(next)){ws.close(1008,'Session changed');await this.broadcast();return;}
      const current=ws.deserializeAttachment();
      current.claims=next;ws.serializeAttachment(current);
      await this.broadcast();return;
    }
    if(attachment.v===PROTOCOL){await this.messageNew(ws,attachment,msg);return;}
    if(msg.type!=='input'||!Number.isSafeInteger(msg.seq)||msg.seq<=attachment.seq)return;
    const x=Number(msg.x),z=Number(msg.z);
    if(!Number.isFinite(x)||!Number.isFinite(z)||Math.abs(x)>2||Math.abs(z)>2)return;
    const now=Date.now(),player=attachment.player;if(!player)return;
    // Preserve the regular input budget while allowing short bursts for key transitions.
    const credit=Math.min(4,(attachment.credit??4)+(now-attachment.lastFrameAt)/250);
    if(credit<1)return;
    attachment.credit=credit-1;
    const simTime=Math.max(player.updated_ms,inputTime(player,msg.stamp,now));
    const elapsed=Math.min(.65,(simTime-player.updated_ms)/1000);
    let {x:px,y:py,z:pz,vy}=player;
    const fresh=Number.isSafeInteger(msg.actionId)&&msg.actionId>player.action_ack;
    if(player.seat<0&&!(player.buggyId>=0)){
      const mag=Math.max(1,Math.hypot(player.dx,player.dz)),speed=player.sprint?7.6:3.8;
      const count=Math.ceil(elapsed/.02), peers=this.activePlayers().filter(row=>row.v!==PROTOCOL);
      for(let i=0;i<count;i++){
        const dt=elapsed/count;
        const safe=this.clampMove(px+player.dx/mag*speed*dt,pz+player.dz/mag*speed*dt,px,pz,py,claims.uid,peers);
        px=safe.x;pz=safe.z;
        const floor=this.height(px,pz,py)??py;
        if(vy||py>floor+.36){py+=(vy-9*dt)*dt;vy-=18*dt;if(py<=floor){py=floor;vy=0;}}
        else py=floor;
      }
      if(fresh&&msg.action==='jump'&&!vy)vy=5.4;
    }
    if(Number.isInteger(msg.emote)&&msg.emote>=0&&msg.emote<8&&!(player.emoteEnd>now)){
      player.emote=msg.emote;player.emoteEnd=now+2800;
    }
    attachment.seq=msg.seq;attachment.lastInput=now;attachment.lastFrameAt=now;
    let seat=player.seat,yaw=x||z?Math.atan2(x,z):player.yaw;
    if(fresh&&msg.action==='stand')seat=-1;
    if(fresh&&msg.action==='sit'&&seat<0&&!(player.buggyId>=0)&&!vy){const nearest=this.nearestSeat(px,pz);if(nearest&&nearest.distance<2.4){seat=nearest.index;px=nearest.x;pz=nearest.z;py=nearest.y;vy=0;yaw=Math.atan2(-px,-pz);}}
    const ack=Number.isSafeInteger(msg.actionId)?Math.max(player.action_ack,msg.actionId):player.action_ack;
    attachment.player={...player,x:px,y:py,z:pz,yaw,dx:x,dz:z,sprint:msg.sprint===true,seat,vy,seq:msg.seq,action_ack:ack,updated_ms:simTime};
    if(fresh&&msg.action)transit(attachment.player,msg.action,now,this.activePlayers().filter(r=>r.claims.uid!==claims.uid&&r.v!==PROTOCOL).map(r=>r.player));
    updateRider(attachment.player,now);
    ws.serializeAttachment(attachment);
    await this.broadcast(claims.uid);
  }

  // The new game (protocol 2). Movement, seats and vehicles live in shared/room.mjs; this part only stores and sends.
  rowsNew(){
    return this.ctx.getWebSockets().filter(ws=>ws.readyState===WebSocket.OPEN).map(ws=>({ws,data:ws.deserializeAttachment()}))
      .filter(row=>row.data?.v===PROTOCOL&&row.data.claims&&row.data.player);
  }
  sees(a,b){return a.uid===b.uid||!a.blockedIds?.includes(b.uid)&&!b.blockedIds?.includes(a.uid);}
  enterNew(ws,attachment,claims,active,resumed){
    const now=Date.now(),peers=active.filter(row=>row.v===PROTOCOL).map(row=>row.player),kv=this.ctx.storage.kv;
    // A lost connection comes back to the same place for a few minutes. Older notes are removed on the way.
    for(const [key,saved] of [...kv.list({prefix:'pos:'})]){
      if(key==='pos:'+claims.uid&&saved.epoch===claims.epoch&&now-saved.at<deadline)resumed??=saved.player;
      if(key==='pos:'+claims.uid||now-saved.at>=deadline)kv.delete(key);
    }
    const player=createPlayer(spawn(peers),now);
    if(resumed&&!(resumed.spot&&peers.some(q=>q.spot===resumed.spot)))Object.assign(player,resumed,{at:now,sampled:now,origin:null,budget:player.budget});
    ws.serializeAttachment({tag:attachment.tag,room:attachment.room,v:PROTOCOL,claims,credit:8,lastFrameAt:now,player});
    this.sendFull();
  }
  async messageNew(ws,data,msg){
    if(msg.type!=='input'&&msg.type!=='proof')return;
    const now=Date.now(),{claims,player}=data;
    const credit=Math.min(8,data.credit+(now-data.lastFrameAt)/250);
    if(credit<1)return;
    data.credit=credit-1;data.lastFrameAt=now;
    if(msg.type==='proof'){
      ws.serializeAttachment(data);
      const {x,y,z,run}=player;
      ws.send(JSON.stringify({type:'proof',positionProof:await signed({kind:'position',v:PROTOCOL,exp:now+10000,iat:now,uid:claims.uid,room:claims.room,epoch:claims.epoch,x,y,z,...(run?{run}:{})},this.env.PLAZA_REALTIME_SECRET)}));
      return;
    }
    const others=this.rowsNew().filter(row=>row.data.claims.uid!==claims.uid);
    const result=applyInput(player,msg,now,others.filter(row=>this.sees(claims,row.data.claims)).map(row=>row.data.player),claims.effect?.napEnd>now);
    ws.serializeAttachment(data);
    if(result)this.sendMotion(data,result.trail);
    // Hibernation leaves no timers, so whoever is active also lands players who fell silent in mid-air.
    for(const row of others)if(settle(row.data.player,now)){row.ws.serializeAttachment(row.data);this.sendMotion(row.data);}
  }
  sendMotion(data,trail){
    const {claims,player}=data,id=Number(claims.uid),time=this.nextSnapshotTime();
    const others=JSON.stringify({type:'state',time,partial:true,players:[{...motion(player,id),trail}]});
    for(const row of this.rowsNew()){
      if(row.data.claims.uid===claims.uid)row.ws.send(JSON.stringify({type:'state',time,partial:true,players:[{...motion(player,id,true),...ack(player)}]}));
      else if(this.sees(claims,row.data.claims))row.ws.send(others);
    }
  }
  sendFull(){
    const rows=this.rowsNew(),time=this.nextSnapshotTime();
    for(const {ws,data:{claims}} of rows)ws.send(JSON.stringify({type:'state',v:PROTOCOL,time,room:claims.room,epoch:claims.epoch,interval:333,can:ROOM_CAN,partial:false,
      players:rows.filter(row=>this.sees(claims,row.data.claims)).map(({data:{claims:c,player}})=>({...c.profile,equipped:c.equipped||'none',effect:c.effect||{chai:0,noodles:0},
        ...motion(player,Number(c.uid),c.uid===claims.uid),...(c.uid===claims.uid?ack(player):{})}))}));
  }

  async webSocketClose(ws,code,reason){
    const data=ws.deserializeAttachment();
    if(data?.v===PROTOCOL&&data.player&&![4000,4001,4003].includes(code))this.ctx.storage.kv.put('pos:'+data.claims.uid,{epoch:data.claims.epoch,at:Date.now(),player:data.player});
    if(code>=1000&&code<5000&&![1004,1005,1006,1015].includes(code))ws.close(code,reason);else ws.close();
    await this.broadcast();
  }
  async webSocketError(){await this.broadcast();}
  activePlayers(){return this.ctx.getWebSockets().filter(ws=>ws.readyState===WebSocket.OPEN).map(ws=>ws.deserializeAttachment()).filter(data=>data?.claims&&data?.player);}
  spawnPoint(count){const angle=count*2.399;const radius=Math.min(4.2,1.1+count*.24);return count?{x:Math.cos(angle)*radius,z:Math.sin(angle)*radius}:{x:0,z:0};}
  clampMove(x,z,oldX,oldZ,y,uid,peers){
    const floor=this.height(x,z,y);if(floor===null||floor-y>.36)return{x:oldX,z:oldZ,y};
    const crowded=peers.some(data=>data.claims.uid!==uid&&Math.abs(data.player.y-y)<1.5&&Math.hypot(x-data.player.x,z-data.player.z)<.88);
    if(crowded)return{x:oldX,z:oldZ,y};
    return{x,z,y:floor};
  }
  height(x,z,last){return height(x,z,last);}
  nearestSeat(x,z){
    let best=null;let index=0;const occupied=new Set(this.activePlayers().map(row=>row.player.seat).filter(seat=>seat>=0));
    for(const start of [8,258])for(let row=0;row<4;row++)for(let i=0;i<15;i++){
      const a=(start+3+i*2.4)*Math.PI/180,r=22.38+row*.65,sx=r*Math.cos(a),sz=r*Math.sin(a),distance=Math.hypot(x-sx,z-sz);
      const y=.6+.34*(1+Math.floor((r-22.05)/.65));if(!occupied.has(index)&&(!best||distance<best.distance))best={index,x:sx,z:sz,y,distance};index++;
    }
    return best;
  }
  async broadcast(changedUid=null){
    if(!changedUid)this.sendFull();
    const rows=this.activePlayers().filter(row=>row.v!==PROTOCOL);
    const now=this.nextSnapshotTime();
    for(const ws of this.ctx.getWebSockets()){
      if(ws.readyState!==WebSocket.OPEN)continue;
      const data=ws.deserializeAttachment()||{},self=data.claims;if(!data.player||data.v===PROTOCOL)continue;
      const roomRows=rows.filter(row=>{
        const claim=row.claims;
        return !self.blockedIds?.includes(claim.uid)&&!claim.blockedIds?.includes(self.uid);
      });
      const visible=(changedUid?roomRows.filter(row=>row.claims.uid===changedUid):roomRows).map(row=>this.profile(row));
      const me=rows.find(row=>row.claims.uid===self.uid)?.player;
      if(me){
        const selfRow=roomRows.find(row=>row.claims.uid===self.uid);
        const selfPlayer=selfRow?this.profile(selfRow):null;
        const near=!!selfPlayer?.nearShop;
        const ownUpdate=!changedUid||changedUid===self.uid;
        const positionProof=ownUpdate?await signed({kind:'position',exp:Date.now()+10000,uid:self.uid,room:self.room,epoch:self.epoch,x:me.x,y:me.y,z:me.z,iat:Date.now()},this.env.PLAZA_REALTIME_SECRET):undefined;
        ws.send(JSON.stringify({type:'state',time:now,room:self.room,epoch:self.epoch,actionAck:me.action_ack,tier:this.tierFor(me),nearShop:near,
          shopDistance:Math.round(Math.hypot(me.x-24.05*Math.cos(223*Math.PI/180),me.z-24.05*Math.sin(223*Math.PI/180))),...(positionProof?{positionProof}:{}),partial:!!changedUid,players:visible}));
      }
    }
  }
  tierFor(player){const r=Math.hypot(player.x,player.z);return r>=22.05&&r<24.6?1+Math.min(3,Math.floor((r-22.05)/.65)):null;}
  profile(data){
    const c=data.claims,p=data.player,sx=24.05*Math.cos(223*Math.PI/180),sz=24.05*Math.sin(223*Math.PI/180);
    return{...c.profile,id:Number(c.uid),emote:p.emote,emoteEnd:p.emoteEnd,seq:p.seq,dx:p.dx,dz:p.dz,sprint:p.sprint,x:p.x,y:p.y,z:p.z,yaw:p.yaw,seat:p.seat,buggyId:p.buggyId??-1,buggySeat:p.buggySeat??-1,vy:p.vy,airborne:!!p.vy,
      transfer:p.transfer,collegeVerified:!!c.profile?.collegeVerified,shirt:c.profile?.shirt||'teal',equipped:c.equipped||'none',umbrella:c.equipped==='umbrella',effect:c.effect||{chai:0,noodles:0},nearShop:Math.hypot(p.x-sx,p.z-sz)<1.85&&p.y<2};
  }
  nextSnapshotTime(){
    return this.lastSnapshotTime=Math.max(Date.now(),(this.lastSnapshotTime||0)+.01);
  }
}
