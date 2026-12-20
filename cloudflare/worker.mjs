import { DurableObject } from 'cloudflare:workers';

const encoder=new TextEncoder();
const b64url=value=>btoa(String.fromCharCode(...new Uint8Array(value))).replaceAll('+','-').replaceAll('/','_').replace(/=+$/,'');
const unb64url=value=>Uint8Array.from(atob(value.replaceAll('-','+').replaceAll('_','/').padEnd(Math.ceil(value.length/4)*4,'=')),c=>c.charCodeAt(0));
async function signed(claims,secret){
  const payload=b64url(encoder.encode(JSON.stringify(claims)));
  const key=await crypto.subtle.importKey('raw',encoder.encode(secret),{name:'HMAC',hash:'SHA-256'},false,['sign']);
  return `${payload}.${b64url(await crypto.subtle.sign('HMAC',key,encoder.encode(payload)))}`;
}
async function verify(token,secret){
  if(typeof token!=='string'||token.length>4096)return null;
    const parts=token.split('.');if(parts.length!==2)return null;
    const [payload,signature]=parts;if(!payload||!signature)return null;
  try{
    const key=await crypto.subtle.importKey('raw',encoder.encode(secret),{name:'HMAC',hash:'SHA-256'},false,['verify']);
    const okay=await crypto.subtle.verify('HMAC',key,unb64url(signature),encoder.encode(payload));if(!okay)return null;
    const claims=JSON.parse(new TextDecoder().decode(unb64url(payload)));
    return claims.exp>Date.now()&&claims.uid&&claims.room&&claims.epoch?claims:null;
  }catch{return null;}
}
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
    if(url.pathname==='/health'){
      return Response.json({
        ok:true,
        service:'peopleofmit-realtime',
        configured:Boolean(env.PLAZA_REALTIME_SECRET&&env.PLAZA_REALTIME_SECRET.length>=32),
        origins:Boolean(env.ALLOWED_ORIGIN&&env.ALLOWED_ORIGIN.trim())
      });
    }
    if(url.pathname==='/control'){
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
    if(url.pathname!=='/realtime')return new Response('Realtime endpoint',{status:404});
    if(request.headers.get('Upgrade')?.toLowerCase()!=='websocket')return new Response('WebSocket upgrade required',{status:426});
    const origin=request.headers.get('Origin');
    if(!isAllowedOrigin(origin,env.ALLOWED_ORIGIN))return new Response('Origin not allowed',{status:403});
    if(!env.PLAZA_REALTIME_SECRET||env.PLAZA_REALTIME_SECRET.length<32)return new Response('Realtime service is not configured',{status:503});
    const room=url.searchParams.get('room');
    if(!/^plaza-[1-3]$/.test(room||''))return new Response('Unknown room',{status:400});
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
    if(/^plaza-[1-3]$/.test(requestRoom))this.roomName=requestRoom;
    if(new URL(request.url).pathname==='/control'){
      if(request.method!=='POST'||request.headers.get('x-plaza-internal')!=='1')return new Response('Forbidden',{status:403});
      const room=requestRoom;if(room!==this.roomName)return new Response('Room mismatch',{status:403});
      let body;try{body=await request.json();}catch{return new Response('Invalid JSON',{status:400});}
      for(const update of body.updates||[]){
        if(update.action==='revoke'){
          for(const ws of this.ctx.getWebSockets())if(ws.deserializeAttachment()?.claims?.uid===String(update.uid))ws.close(4003,'Session inactive');
          continue;
        }
        const next=await verify(update.token,this.env.PLAZA_REALTIME_SECRET);
        if(!next||next.uid!==String(update.uid)||next.room!==update.toRoom||update.fromRoom!==room)return new Response('Invalid update',{status:403});
        for(const ws of this.ctx.getWebSockets()){
          const attachment=ws.deserializeAttachment()||{};
          if(attachment.claims?.uid!==next.uid)continue;
          if(next.room!==room){ws.send(JSON.stringify({type:'room-move',room:next.room,token:update.token}));continue;}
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

  async webSocketMessage(ws,message){
    if(typeof message!=='string'||message.length>4096){ws.close(1009,'Message too large');return;}
    let msg;try{msg=JSON.parse(message);}catch{ws.close(1007,'Invalid JSON');return;}
    const attachment=ws.deserializeAttachment()||{};
    if(!attachment.claims){
      if(msg.type!=='join'){ws.close(1008,'Join required');return;}
      const claims=await verify(msg.token,this.env.PLAZA_REALTIME_SECRET);
      if(!claims||claims.room!==attachment.room){ws.close(1008,'Session expired');return;}
      const sockets=this.ctx.getWebSockets();
      for(const other of sockets){
        if(other===ws)continue;
        const data=other.deserializeAttachment()||{};
        if(data.claims?.uid===claims.uid){other.close(4001,'Session replaced');}
      }
      const active=this.activePlayers().filter(row=>row.claims.uid!==claims.uid);
      if(active.length>=16){ws.close(4003,'Room full');return;}
      const spawn=this.spawnPoint(active.length),now=Date.now();
      const data={tag:attachment.tag,room:attachment.room,claims,seq:-1,lastInput:now,lastFrameAt:0,player:{x:spawn.x,y:.6,z:spawn.z,yaw:0,dx:0,dz:0,sprint:false,seat:-1,vy:0,seq:-1,action_ack:0,updated_ms:now}};
      ws.serializeAttachment(data);
      await this.broadcast();return;
    }
    const claims=attachment.claims;
    if(claims.exp<=Date.now()){ws.close(1008,'Session expired');return;}
    if(msg.type==='refresh'){
      const next=await verify(msg.token,this.env.PLAZA_REALTIME_SECRET);
      if(!next||next.uid!==claims.uid||next.room!==claims.room){ws.close(1008,'Session changed');await this.broadcast();return;}
      attachment.claims=next;ws.serializeAttachment(attachment);
      await this.broadcast();return;
    }
    if(msg.type!=='input'||!Number.isSafeInteger(msg.seq)||msg.seq<=attachment.seq)return;
    const x=Number(msg.x),z=Number(msg.z);
    if(!Number.isFinite(x)||!Number.isFinite(z)||Math.abs(x)>2||Math.abs(z)>2)return;
    const now=Date.now(),player=attachment.player;if(!player||attachment.lastFrameAt&&now-attachment.lastFrameAt<250)return;
    const elapsed=Math.min(.4,Math.max(0,(now-player.updated_ms)/1000));
    let {x:px,y:py,z:pz,vy}=player;
    if(player.seat<0&&now-attachment.lastInput<12000){
      const mag=Math.max(1,Math.hypot(x,z)),speed=msg.sprint===true?7.6:3.8;
      const nx=px+(x/mag)*speed*elapsed,nz=pz+(z/mag)*speed*elapsed;
      const safe=this.clampMove(nx,nz,px,pz,py,claims.uid);px=safe.x;pz=safe.z;py=safe.y;
      if(msg.action==='jump'&&Math.abs(py-(this.height(px,pz,py)??.6))<.03&&!vy)vy=5.4;
    }
    attachment.seq=msg.seq;attachment.lastInput=now;attachment.lastFrameAt=now;
    let seat=player.seat,yaw=x||z?Math.atan2(x,z):player.yaw;
    if(msg.action==='stand')seat=-1;
    if(msg.action==='sit'&&seat<0&&!vy){const nearest=this.nearestSeat(px,pz);if(nearest&&nearest.distance<2.4){seat=nearest.index;px=nearest.x;pz=nearest.z;py=nearest.y;vy=0;yaw=Math.atan2(-px,-pz);}}
    const floor=this.height(px,pz,py)??.6;
    if(vy||py>floor){vy-=9.8*elapsed;py+=vy*elapsed;if(py<=floor){py=floor;vy=0;}}
    const ack=Number.isSafeInteger(msg.actionId)?Math.max(player.action_ack,msg.actionId):player.action_ack;
    attachment.player={...player,x:px,y:py,z:pz,yaw,dx:x,dz:z,sprint:msg.sprint===true,seat,vy,seq:msg.seq,action_ack:ack,updated_ms:now};
    ws.serializeAttachment(attachment);
    await this.broadcast(claims.uid);
  }

  async webSocketClose(ws,code,reason){
    if(code>=1000&&code<5000&&![1004,1005,1006,1015].includes(code))ws.close(code,reason);else ws.close();
    await this.broadcast();
  }
  async webSocketError(){await this.broadcast();}
  activePlayers(){return this.ctx.getWebSockets().filter(ws=>ws.readyState===WebSocket.OPEN).map(ws=>ws.deserializeAttachment()).filter(data=>data?.claims&&data?.player);}
  spawnPoint(count){const angle=count*2.399;const radius=Math.min(4.2,1.1+count*.24);return count?{x:Math.cos(angle)*radius,z:Math.sin(angle)*radius}:{x:0,z:0};}
  clampMove(x,z,oldX,oldZ,y,uid){
    const radius=Math.hypot(x,z),a=(Math.atan2(z,x)*180/Math.PI+360)%360;
    if(radius>27.1){const s=27.1/radius;x*=s;z*=s;}
    const posts=[8,258].flatMap(start=>[0,10,20,30,40].map(d=>{const t=(start+d)*Math.PI/180;return[20.75*Math.cos(t),20.75*Math.sin(t)];}));
    if(posts.some(([px,pz])=>Math.hypot(x-px,z-pz)<.39)){x=oldX;z=oldZ;}
    if(a>=219&&a<=227&&radius>24.72&&radius<27.55){x=oldX;z=oldZ;}
    const floor=this.height(x,z,y);if(floor===null||floor-y>.36)return{x:oldX,z:oldZ,y};
    const crowded=this.activePlayers().some(data=>data.claims.uid!==uid&&Math.abs(data.player.y-y)<1.5&&Math.hypot(x-data.player.x,z-data.player.z)<.88);
    if(crowded)return{x:oldX,z:oldZ,y};
    return{x,z,y:floor};
  }
  height(x,z,last=.6){
    const r=Math.hypot(x,z),a=(Math.atan2(z,x)*180/Math.PI+360)%360;
    if(r>=24.72&&r<=27.55&&a>=219&&a<=227)return null;
    const seating=a>=8&&a<=48||a>=258&&a<=298,shops=a>=48&&a<=118||a>=188&&a<=258;
    const posts=[8,258].flatMap(start=>[0,10,20,30,40].map(d=>{const t=(start+d)*Math.PI/180;return[20.75*Math.cos(t),20.75*Math.sin(t)];}));
    if(posts.some(([px,pz])=>Math.hypot(x-px,z-pz)<.39))return null;
    if(r>(seating?24.47:shops?27.32:24.8))return null;
    if(shops){
      const t=a-(a>=188?188:48),bay=a>=188?t:t-60;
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
  nearestSeat(x,z){
    let best=null;let index=0;const occupied=new Set(this.activePlayers().map(row=>row.player.seat).filter(seat=>seat>=0));
    for(const start of [8,258])for(let row=0;row<4;row++)for(let i=0;i<15;i++){
      const a=(start+3+i*2.4)*Math.PI/180,r=22.38+row*.65,sx=r*Math.cos(a),sz=r*Math.sin(a),distance=Math.hypot(x-sx,z-sz);
      const y=.6+.34*(1+Math.floor((r-22.05)/.65));if(!occupied.has(index)&&(!best||distance<best.distance))best={index,x:sx,z:sz,y,distance};index++;
    }
    return best;
  }
  async broadcast(changedUid=null){
    const rows=this.activePlayers();
    const now=this.nextSnapshotTime();
    for(const ws of this.ctx.getWebSockets()){
      if(ws.readyState!==WebSocket.OPEN)continue;
      const data=ws.deserializeAttachment()||{},self=data.claims;if(!data.player)continue;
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
        const positionProof=ownUpdate?await signed({uid:self.uid,room:self.room,epoch:self.epoch,x:me.x,y:me.y,z:me.z,iat:Date.now()},this.env.PLAZA_REALTIME_SECRET):undefined;
        ws.send(JSON.stringify({type:'state',time:now,room:self.room,epoch:self.epoch,actionAck:me.action_ack,tier:this.tierFor(me),nearShop:near,
          shopDistance:Math.round(Math.hypot(me.x-24.05*Math.cos(223*Math.PI/180),me.z-24.05*Math.sin(223*Math.PI/180))),...(positionProof?{positionProof}:{}),partial:!!changedUid,players:visible}));
      }
    }
  }
  tierFor(player){const r=Math.hypot(player.x,player.z);return r>=22.05&&r<24.6?1+Math.min(3,Math.floor((r-22.05)/.65)):null;}
  profile(data){
    const c=data.claims,p=data.player,sx=24.05*Math.cos(223*Math.PI/180),sz=24.05*Math.sin(223*Math.PI/180);
    return{...c.profile,id:Number(c.uid),x:p.x,y:p.y,z:p.z,yaw:p.yaw,seat:p.seat,vy:p.vy,airborne:!!p.vy,
      collegeVerified:!!c.profile?.collegeVerified,shirt:c.profile?.shirt||'teal',equipped:c.equipped||'none',umbrella:c.equipped==='umbrella',effect:c.effect||{chai:0,noodles:0},nearShop:Math.hypot(p.x-sx,p.z-sz)<1.85&&p.y<2};
  }
  nextSnapshotTime(){
    return this.lastSnapshotTime=Math.max(Date.now(),(this.lastSnapshotTime||0)+.01);
  }
}
