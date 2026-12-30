// Records and rewards of the missions, on top of the account store both servers use.
import {book,judge,mission,recordKey} from '../shared/missions.mjs';
const day=()=>new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Kolkata'}).format(new Date());

export function withMissions(store,db){
  /** run: what the room noted about this player. A run counts once, however often the claim arrives. */
  function finish(id,claim,run){
    const now=Date.now(),a=store.settle(store.getAccount(id));
    if(a.status!=='active')throw Error('Account suspended');
    if(run&&a.lastRun?.at===run.at)return a.lastRun.result;
    if(run&&a.lastRun&&run.at<a.lastRun.at)throw Error('This run is too old');
    const result=judge(run,claim,now);
    if(typeof result==='string')throw Error(result);
    const booked=book(a,result,day(),now);
    a.lastRun={at:run.at,result:booked};
    store.saveAccount(a);
    return booked;
  }
  /** The ten best and the player's own line. Blocked players do not appear. */
  function records(id,claim){
    const m=mission(claim?.id);
    if(!m)throw Error('Unknown mission');
    const key=recordKey(m.id,typeof claim.variant==='string'?claim.variant:''),me=store.getAccount(id),rows=[];
    if(!/^[\w.-]{1,60}$/.test(key))throw Error('Unknown mission');
    const best=`json_extract(data,'$.best."${key}".v')`;
    for(const {data} of db.prepare(`SELECT data FROM accounts WHERE ${best} IS NOT NULL ORDER BY ${best} ${m.order==='time'?'ASC':'DESC'} LIMIT 60`).all()){
      const a=JSON.parse(data);
      if(a.id===id||a.status==='active'&&!store.blocked(me,a))rows.push({name:a.name,value:a.best[key].v,stars:a.best[key].s,self:a.id===id});
    }
    const own=me.best?.[key],at=rows.findIndex(r=>r.self);
    const list=rows.slice(0,10).map((r,i)=>({...r,rank:i+1}));
    if(own&&(at<0||at>9))list.push({name:me.name,value:own.v,stars:own.s,self:true,rank:at<0?0:at+1});
    return {records:list};
  }
  return {...store,mission:(id,body,run)=>{
    if(body.type==='finish')return finish(id,body,run);
    if(body.type==='records')return records(id,body);
    if(body.type==='mine'){const a=store.getAccount(id);return {best:a.best??{},xp:a.xp??0};}
    throw Error('Unknown request');
  }};
}
