import {DurableObject} from 'cloudflare:workers';
import {createStore} from '../scripts/accounts.mjs';
import {partyService} from '../scripts/parties.mjs';
import {signed,verify} from './tickets.mjs';
import {withLook} from '../scripts/store-look.mjs';
import {withMissions} from '../scripts/store-missions.mjs';
import {carryOf,withMenus} from '../scripts/store-menus.mjs';
import {ACCOUNT_CAN,PROTOCOL} from '../shared/room.mjs';
import {shopNear} from '../shared/seats.mjs';

const reply=(value,status=200)=>Response.json(value,{status,headers:{'Cache-Control':'no-store'}});
const invalid=()=>reply({error:'Open your private invite link and confirm you are 18 or older.'},403);
const expired=()=>reply({error:'Session ended. Open your invite to play again.'},401);
const rooms=['plaza-1','plaza-2','plaza-3'];
const ownerId=1000000;
const deadline=180000;
const encode=new TextEncoder();

function database(storage){
  const exec=(sql,...args)=>storage.sql.exec(sql,...args);
  return {exec,prepare:sql=>({
    run:(...args)=>exec(sql,...args),
    get:(...args)=>exec(sql,...args).next().value,
    all:(...args)=>exec(sql,...args).toArray()
  })};
}

export class PilotAccounts extends DurableObject {
  constructor(ctx,env){
    super(ctx,env);
    const db=database(ctx.storage);
    const transaction=fn=>ctx.storage.transactionSync(fn);
    this.store=withMenus(withMissions(withLook(createStore(db,transaction)),db),db,transaction);
    this.passes=JSON.parse(env.PLAZA_PASSES);
    const {players=[],groups=[],invites=[]}=ctx.storage.kv.get('lobby')||{};
    this.players=new Map(players);
    this.groups=new Map(groups);
    this.invites=new Map(invites);
    this.parties=partyService(this.players,this.store,this.groups,this.invites);
  }

  save(){
    this.ctx.storage.kv.put('lobby',{players:[...this.players],groups:[...this.groups],invites:[...this.invites]});
  }

  active(uid,room,epoch){
    return [...this.players.values()].some(p=>String(p.id)===uid&&p.room===room&&p.epoch===epoch&&this.valid(p));
  }

  valid(p){
    const expected=p.id===ownerId?this.env.PLAZA_OWNER_HASH:this.passes[p.id-1]?.hash;
    return !!expected&&Date.now()-p.seen<deadline&&expected===p.hash;
  }

  drop(key){
    const player=this.players.get(key);
    this.parties.leave(player.id);
    this.players.delete(key);
    return {action:'revoke',fromRoom:player.room,uid:player.id,epoch:player.epoch};
  }

  ticket(p){
    const a=this.store.settle(this.store.getAccount(p.id));
    const effect=a.effects?{...a.meters,napEnd:a.napEnd,useStart:a.useStart,useEnd:a.useEnd,lastUsed:a.lastUsed,carry:carryOf(a)}:{chai:0,noodles:0};
    return signed({uid:String(p.id),room:p.room,epoch:p.epoch,exp:Date.now()+deadline,
      profile:this.store.publicProfile(a),blockedIds:a.blocked.map(String),equipped:a.equipped,effect},this.env.PLAZA_REALTIME_SECRET);
  }

  async notify(updates){
    for(const room of new Set(updates.map(u=>u.fromRoom))){
      const result=await this.env.ROOMS.getByName(room).fetch('https://room.internal/control',{
        method:'POST',headers:{'x-plaza-internal':'1','x-plaza-room':room},
        body:JSON.stringify({updates:updates.filter(u=>u.fromRoom===room)})
      });
      if(!result.ok)throw Error('Room update failed');
    }
  }

  async join(body){
    if(body.adult!==true||typeof body.pass!=='string'||!/^[\w-]{32}$/.test(body.pass))return invalid();
    const digest=await crypto.subtle.digest('SHA-256',encode.encode(body.pass));
    const hash=btoa(String.fromCharCode(...new Uint8Array(digest))).replaceAll('+','-').replaceAll('/','_').replace(/=+$/,'');
    const owner=hash===this.env.PLAZA_OWNER_HASH;
    const id=owner?ownerId:this.passes.findIndex(pass=>pass.hash===hash)+1;
    if(!id)return invalid();
    const {saveAccount,validateRealName,SHIRT_PALETTE,setLook}=this.store;
    const fullName=validateRealName(body.fullName);
    const remove=[...this.players].filter(([,p])=>p.id===id);
    const room=owner?'studio':rooms.find(r=>[...this.players.values()].filter(p=>p.id!==id&&p.room===r).length<16);
    if(!room)return reply({error:'Every room is full. Try again shortly.'},409);
    let a=this.store.getAccount(id);
    if(!a){
      a=this.store.newAccount(id,fullName);
    }
    if(a.status!=='active')return invalid();
    a.collegeVerified=!owner&&this.passes[id-1].student===true;
    a.name=fullName;
    if(SHIRT_PALETTE.includes(body.shirt))a.shirt=body.shirt;
    if(body.look)setLook(a,body.look);
    saveAccount(a);
    const updates=remove.map(([key])=>this.drop(key));
    const token=crypto.randomUUID(),p={id,hash,room,epoch:crypto.randomUUID(),seen:Date.now(),x:0,z:0,y:.6};
    this.players.set(token,p);
    this.save();
    if(updates.length)await this.notify(updates);
    return reply({token,id,name:a.name,owner,room,can:ACCOUNT_CAN,realtimeUrl:'/realtime',realtimeToken:await this.ticket(p)});
  }

  async fetch(request){
    const url=new URL(request.url),path=url.pathname;
    let body={};
    if(request.body){
      const reader=request.body.getReader(),decoder=new TextDecoder();
      let raw='',size=0;
      while(true){
        const {done,value}=await reader.read();
        if(done)break;
        if((size+=value.length)>4096){await reader.cancel();return reply({},413);}
        raw+=decoder.decode(value,{stream:true});
      }
      try{body=JSON.parse(raw+decoder.decode()||'{}');}catch{return reply({},400);}
      if(!body||typeof body!=='object'||Array.isArray(body))return reply({},400);
    }
    const proof=await verify(request.headers.get('x-plaza-position'),this.env.PLAZA_REALTIME_SECRET,'position');
    for(const [key,p] of this.players)if(!this.valid(p))this.drop(key);
    if(path==='/status')return reply({open:true,online:[...this.players.values()].filter(p=>p.room!=='studio').length,access:'invite'});
    const key=request.headers.get('authorization'),p=this.players.get(key);
    try{
      if(path==='/join')return await this.join(body);
      if(!p)return expired();
      if(path==='/leave'){
        const update=this.drop(key);
        this.save();
        await this.notify([update]);
        return reply({});
      }
      if(path==='/session-heartbeat'||path==='/realtime-token'){
        p.seen=Date.now();
        this.save();
        return reply({token:await this.ticket(p),room:p.room});
      }
      const current=proof?.uid===String(p.id)&&proof.room===p.room&&proof.epoch===p.epoch&&Math.abs(Date.now()-proof.iat)<10000;
      const counter=current&&proof.v===PROTOCOL?shopNear(proof):null;
      const nearShop=current&&(proof.v===PROTOCOL?!!counter:proof.y<2&&Math.hypot(proof.x-24.05*Math.cos(223*Math.PI/180),proof.z-24.05*Math.sin(223*Math.PI/180))<2.2);
      const owner=p.id===ownerId;
      const context={nearShop:owner||nearShop,room:p.room,epoch:p.epoch,...(proof?.v===PROTOCOL?{menus:true,counter}:{})};
      const {getAccount,accountAction,settle,issueIntent,confirmIntent}=this.store;
      let result;
      const prior=new Map([...this.players.values()].map(q=>[q,q.room]));
      if(path==='/owner'){
        if(!owner)return reply({error:'Owner pass required'},403);
        if(body.type==='visit'){
          const spot=await this.env.ROOMS.getByName(p.room).visit(String(p.id),p.epoch,body.destination);
          return spot?reply(spot):reply({error:'No clear landing here. Try another spot.'},400);
        }
        const a=settle(getAccount(p.id));
        if(body.type==='kit'){
          const amount=Math.max(0,1000-a.balance);
          if(amount)a.ledger.push({amount,reason:'Owner test credit',time:Date.now()});
          a.balance+=amount;
          for(const item of ['chai','noodles'])a.inventory[item]=Math.max(10,a.inventory[item]);
          a.inventory.umbrella=1;
        }else if(body.type==='recover'){
          Object.assign(a,{meters:{chai:0,noodles:0},napEnd:0,lockEnd:0,decay:0,useStart:0,useEnd:0,lastUsed:''});
        }else throw Error('Unknown owner action');
        this.store.saveAccount(a);
        result={ok:true};
      }
      // The room signs what it saw of the run together with the position.
      if(path==='/mission')return reply(this.store.mission(p.id,body,current?proof.run:null));
      if(path==='/intent')return reply(issueIntent(p.id,body,context));
      if(path==='/confirm')result=confirmIntent(p.id,body.intent,context);
      if(path==='/party'){
        if(!body.type)return reply(this.parties.state(p.id));
        if(body.type==='solo'){
          if(!owner)return reply({error:'Owner pass required'},403);
          if(this.parties.state(p.id).party)throw Error('Leave the party before testing solo.');
          Object.assign(p,{room:'studio',epoch:crypto.randomUUID()});
          result=this.parties.state(p.id);
        }else result=this.parties.action(p.id,body);
        this.save();
      }
      if(path==='/account'){
        if(!body.type)return reply(settle(getAccount(p.id)));
        if(['use','refill','purchase'].includes(body.type))throw Error('Confirm this action first');
        result=accountAction(p.id,body,nearShop);
        if(body.type==='block'){
          this.parties.onBlock(p.id,Number(body.target));
          p.epoch=crypto.randomUUID();
          this.save();
        }
      }
      const updates=[];
      for(const [q,fromRoom] of prior){
        if(q.room!==fromRoom||q===p&&(path==='/account'||path==='/owner')){
          updates.push({fromRoom,uid:q.id,toRoom:q.room,token:await this.ticket(q)});
        }
      }
      if(updates.length)await this.notify(updates);
      return reply({...result,realtimeToken:await this.ticket(p),realtimeRoom:p.room});
    }catch(error){
      return reply({error:error.message},400);
    }
  }
}
