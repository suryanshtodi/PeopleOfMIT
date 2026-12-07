import {DatabaseSync} from 'node:sqlite';
import {mkdirSync} from 'node:fs';
import {randomUUID} from 'node:crypto';
import {fileURLToPath} from 'node:url';
mkdirSync(new URL('../data/',import.meta.url),{recursive:true});
const db=new DatabaseSync(process.env.PLAZA_DB||fileURLToPath(new URL('../data/pilot.sqlite',import.meta.url)));
db.exec(`PRAGMA journal_mode=WAL; CREATE TABLE IF NOT EXISTS accounts(id INTEGER PRIMARY KEY, data TEXT NOT NULL); CREATE TABLE IF NOT EXISTS receipts(id TEXT PRIMARY KEY, account INTEGER, data TEXT); CREATE TABLE IF NOT EXISTS reports(id TEXT PRIMARY KEY, data TEXT);`);
db.exec('CREATE TABLE IF NOT EXISTS intents(id TEXT PRIMARY KEY, data TEXT NOT NULL)');
export const catalogue={revision:1,prices:{chai:10,noodles:15,umbrella:90}};
const indiaDay=()=>new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Kolkata'}).format(new Date());
export function issueIntent(id,body,context){
 if(!['purchase','use','refill'].includes(body.type))throw Error('Unknown confirmation');
 if(body.type!=='refill'&&!Object.hasOwn(catalogue.prices,body.item))throw Error('Unknown item');
 if(body.type!=='refill'&&!context.nearShop)throw Error('Walk to the canteen first');
 const intent={id:randomUUID(),account:id,type:body.type,item:body.item||'',price:body.type==='purchase'?catalogue.prices[body.item]:0,revision:catalogue.revision,day:indiaDay(),expires:Date.now()+60000,room:context.room,epoch:context.epoch};
 db.prepare('DELETE FROM intents WHERE json_extract(data,\'$.expires\') < ? AND id NOT IN (SELECT id FROM receipts)').run(Date.now()-86400000);
 db.prepare('INSERT INTO intents VALUES (?,?)').run(intent.id,JSON.stringify(intent));return intent;
}
export function confirmIntent(id,key,context){
 const row=db.prepare('SELECT data FROM intents WHERE id=?').get(String(key));if(!row)throw Error('Confirmation not found');const intent=JSON.parse(row.data);if(intent.account!==id)throw Error('Confirmation belongs to another account');
 const receipt=db.prepare('SELECT data FROM receipts WHERE id=?').get(key);if(receipt)return JSON.parse(receipt.data);
 let error='';if(intent.expires<Date.now())error='Confirmation expired';else if(intent.revision!==catalogue.revision)error='Price changed';else if(intent.room!==context.room||intent.epoch!==context.epoch)error='You changed rooms. Confirm again';else if(intent.type==='refill'&&intent.day!==indiaDay())error='Refill day changed';
 if(!error)try{return accountAction(id,{type:intent.type,item:intent.item,intent:key},context.nearShop);}catch(e){error=e.message;}
 const result={error,terminal:true,intent:key};db.prepare('INSERT INTO receipts VALUES (?,?,?)').run(key,id,JSON.stringify(result));return result;
}
for(let id=1;id<=16;id++)db.prepare('INSERT OR IGNORE INTO accounts VALUES (?,?)').run(id,JSON.stringify({id,name:`Student ${id}`,bio:'',course:'BTech',branch:'Undecided',year:'',shareYear:false,shirt:id%2?'charcoal':'lilac',blocked:[],friends:[],requests:[],balance:120,ledger:[{amount:120,reason:'Welcome',time:Date.now()}],inventory:{chai:0,noodles:0,umbrella:0},meters:{chai:0,noodles:0},decay:0,napEnd:0,lockEnd:0,status:'active',effects:true,recent:[]}));
export const getAccount=id=>{const row=db.prepare('SELECT data FROM accounts WHERE id=?').get(id);return row?JSON.parse(row.data):null;};
export const saveAccount=a=>db.prepare('UPDATE accounts SET data=? WHERE id=?').run(JSON.stringify(a),a.id);
export const transaction=fn=>{db.exec('BEGIN IMMEDIATE');try{const r=fn();db.exec('COMMIT');return r;}catch(e){db.exec('ROLLBACK');throw e;}};
export const blocked=(a,b)=>a.blocked.includes(b.id)||b.blocked.includes(a.id);
export function settle(a){const now=Date.now();if(a.napEnd&&now>=a.napEnd){a.meters={chai:0,noodles:0};a.napEnd=0;}while(a.decay&&a.decay<=now){if(a.meters.chai)a.meters.chai--;else if(a.meters.noodles)a.meters.noodles--;a.decay+=30000;if(!a.meters.chai&&!a.meters.noodles)a.decay=0;}return a;}
export const publicProfile=(a)=>({id:a.id,name:a.name,bio:a.bio,course:a.course,branch:a.branch,year:a.shareYear?a.year:'',shirt:a.shirt});
export const roster=()=>Array.from({length:16},(_,i)=>{const a=getAccount(i+1);return {id:a.id,name:a.name};});
export function accountAction(id,body,nearShop){return transaction(()=>{
 const a=settle(getAccount(id));if(a.status!=='active')throw Error('Account suspended');
 const target=Number(body.target),b=getAccount(target);
 if(body.type==='profile'){
  for(const [key,max] of [['name',32],['bio',160],['course',40],['branch',60],['year',4]])if(typeof body[key]==='string')a[key]=body[key].trim().slice(0,max);
  a.shareYear=body.shareYear===true;a.effects=body.effects!==false;a.shirt=body.shirt==='lilac'?'lilac':'charcoal';
 }else if(body.type==='block'&&b&&id!==target){a.blocked=[...new Set([...a.blocked,target])];a.friends=a.friends.filter(x=>x!==target);a.requests=a.requests.filter(x=>x!==target);b.friends=b.friends.filter(x=>x!==id);b.requests=b.requests.filter(x=>x!==id);saveAccount(b);
 }else if(body.type==='unblock'){a.blocked=a.blocked.filter(x=>x!==target);
 }else if(body.type==='friend'&&b&&id!==target&&!blocked(a,b)){if(a.requests.includes(target)){a.friends=[...new Set([...a.friends,target])];b.friends=[...new Set([...b.friends,id])];a.requests=a.requests.filter(x=>x!==target);b.requests=b.requests.filter(x=>x!==id);}else b.requests=[...new Set([...b.requests,id])];saveAccount(b);
 }else if(body.type==='report'&&b&&id!==target){const reason=String(body.reason||'').trim().slice(0,500);if(!reason)throw Error('Add a report reason');const report={id:randomUUID(),reporter:id,target,reason,time:Date.now(),status:'open'};db.prepare('INSERT INTO reports VALUES (?,?)').run(report.id,JSON.stringify(report));
 }else if(['purchase','refill','use'].includes(body.type)){
  const key=String(body.intent||'');if(!/^[\w-]{16,80}$/.test(key))throw Error('Missing action identifier');
  const previous=db.prepare('SELECT * FROM receipts WHERE id=?').get(key);if(previous){if(previous.account!==id)throw Error('Invalid action');return JSON.parse(previous.data);}
  if(body.type==='refill'){const day=new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Kolkata'}).format(new Date());if(a.refillDay===day)throw Error('Today’s refill is already claimed');a.refillDay=day;a.balance+=30;a.ledger.push({amount:30,reason:'Daily refill',time:Date.now()});}
  else {if(!nearShop)throw Error('Walk to the canteen marker first');const item=body.item;if(!['chai','noodles','umbrella'].includes(item))throw Error('Unknown item');
   if(body.type==='purchase'){const cost={chai:10,noodles:15,umbrella:90}[item];if(item==='umbrella'&&a.inventory.umbrella)throw Error('Already owned');if(a.balance<cost)throw Error('Not enough Machaas');a.balance-=cost;a.inventory[item]++;a.ledger.push({amount:-cost,reason:item,time:Date.now()});}
   else {if(item==='umbrella')throw Error('This is a keepsake');if(a.lockEnd>Date.now()||(a.useEnd||0)>Date.now())throw Error('Take a break before another serving');if(!a.inventory[item])throw Error('Buy this item first');a.inventory[item]--;a.meters[item]++;a.lastUsed=item;a.useStart=Date.now();a.useEnd=Date.now()+2500;if(!a.decay)a.decay=Date.now()+90000;if(a.meters.chai+a.meters.noodles>=5){a.napEnd=Date.now()+6000;a.lockEnd=a.napEnd+300000;}}
  }
  saveAccount(a);db.prepare('INSERT INTO receipts VALUES (?,?,?)').run(key,id,JSON.stringify(a));return a;
 }else if(body.type==='recover'){a.meters={chai:0,noodles:0};a.napEnd=0;a.decay=0;a.useEnd=0;
 }else if(body.type!=='profile')throw Error('Action unavailable');
 saveAccount(a);return a;
});}
export function moderate(body){if(body.type==='reports')return db.prepare('SELECT data FROM reports').all().map(r=>JSON.parse(r.data));if(body.type==='resolve'){const row=db.prepare('SELECT data FROM reports WHERE id=?').get(body.id);if(!row)throw Error('Report not found');const r=JSON.parse(row.data);r.status='resolved';db.prepare('UPDATE reports SET data=? WHERE id=?').run(JSON.stringify(r),r.id);return r;}const a=getAccount(Number(body.target));if(!a)throw Error('Unknown account');a.status=body.type==='suspend'?'suspended':'active';saveAccount(a);return {id:a.id,status:a.status};}
