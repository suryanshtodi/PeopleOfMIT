import {DatabaseSync} from 'node:sqlite';
import {mkdirSync} from 'node:fs';
import {randomUUID} from 'node:crypto';
import {fileURLToPath} from 'node:url';
import {checkProfanity} from './profanity-filter.mjs';

mkdirSync(new URL('../data/',import.meta.url),{recursive:true});
const db=new DatabaseSync(process.env.PLAZA_DB||fileURLToPath(new URL('../data/pilot.sqlite',import.meta.url)));
db.exec(`PRAGMA journal_mode=WAL; CREATE TABLE IF NOT EXISTS accounts(id INTEGER PRIMARY KEY, data TEXT NOT NULL); CREATE TABLE IF NOT EXISTS receipts(id TEXT PRIMARY KEY, account INTEGER, data TEXT); CREATE TABLE IF NOT EXISTS reports(id TEXT PRIMARY KEY, data TEXT);`);
db.exec('CREATE TABLE IF NOT EXISTS intents(id TEXT PRIMARY KEY, data TEXT NOT NULL)');

export const SHIRT_PALETTE=['charcoal','lilac','terracotta','sage','navy','mustard'];
export const catalogue={revision:1,prices:{chai:10,noodles:15,umbrella:90}};
const indiaDay=()=>new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Kolkata'}).format(new Date());

function assertCleanText(label,value){
 const check=checkProfanity(value);
 if(check.blocked)throw Error(`${label}: ${check.reason}`);
}

export function normalizeCollegeId(raw){
 const trimmed=String(raw||'').trim();
 if(!trimmed)throw Error('Enter your MIT College ID or learner email');
 if(trimmed.includes('@')){
  const lower=trimmed.toLowerCase();
  if(!/^[a-z0-9][a-z0-9._-]{1,48}@(?:learner\.)?manipal\.edu$/.test(lower))throw Error('Use a valid @learner.manipal.edu or @manipal.edu email, or a 6–20 digit/alphanumeric College ID');
  assertCleanText('College ID',lower.split('@')[0]);
  return lower;
 }
 const upper=trimmed.toUpperCase();
 const digits=(upper.match(/\d/g)||[]).length;
 if(!/^[A-Z0-9][A-Z0-9_-]{5,19}$/.test(upper)||digits<4)throw Error('College ID must be 6–20 letters/digits with at least 4 digits (e.g. 230905123) or a @learner.manipal.edu email');
 assertCleanText('College ID',upper);
 return upper;
}

export function validateRealName(raw){
 const clean=String(raw||'').replace(/\s+/g,' ').trim();
 if(clean.length<2||clean.length>32)throw Error('Enter your real name as on your College ID (2–32 characters)');
 if(!/^[\p{L}][\p{L}\s.'-]{1,31}$/u.test(clean)||(clean.match(/\p{L}/gu)||[]).length<2)throw Error('Name must use real-name letters only (no numbers or symbols)');
 assertCleanText('Name',clean);
 return clean;
}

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

for(let id=1;id<=16;id++)db.prepare('INSERT OR IGNORE INTO accounts VALUES (?,?)').run(id,JSON.stringify({id,collegeId:'',name:`Student ${id}`,bio:'',course:'BTech',branch:'Undecided',year:'',shareYear:false,shirt:id%2?'charcoal':'lilac',blocked:[],friends:[],requests:[],balance:120,ledger:[{amount:120,reason:'Welcome',time:Date.now()}],inventory:{chai:0,noodles:0,umbrella:0},meters:{chai:0,noodles:0},decay:0,napEnd:0,lockEnd:0,status:'active',effects:true,recent:[]}));

const accountLookup=db.prepare('SELECT data FROM accounts WHERE id=?');
export const getAccount=id=>{const row=accountLookup.get(id);return row?JSON.parse(row.data):null;};
export const saveAccount=a=>db.prepare('UPDATE accounts SET data=? WHERE id=?').run(JSON.stringify(a),a.id);
export const transaction=fn=>{db.exec('BEGIN IMMEDIATE');try{const r=fn();db.exec('COMMIT');return r;}catch(e){db.exec('ROLLBACK');throw e;}};
export const blocked=(a,b)=>a.blocked.includes(b.id)||b.blocked.includes(a.id);
export function settle(a){const now=Date.now();if(a.napEnd&&now>=a.napEnd){a.meters={chai:0,noodles:0};a.napEnd=0;}while(a.decay&&a.decay<=now){if(a.meters.chai)a.meters.chai--;else if(a.meters.noodles)a.meters.noodles--;a.decay+=30000;if(!a.meters.chai&&!a.meters.noodles)a.decay=0;}return a;}
export const publicProfile=(a)=>({id:a.id,name:a.name,collegeVerified:!!a.collegeId,bio:a.bio,course:a.course,branch:a.branch,year:a.shareYear?a.year:'',shirt:a.shirt});
export const roster=()=>db.prepare('SELECT data FROM accounts ORDER BY id').all().map(r=>{const a=JSON.parse(r.data);return {id:a.id,name:a.name,collegeVerified:!!a.collegeId};});

export function signInWithCollegeId(body){
 const collegeId=normalizeCollegeId(body?.collegeId);
 const fullName=validateRealName(body?.fullName);
 const course=typeof body?.course==='string'?body.course.trim().slice(0,40):'';
 const branch=typeof body?.branch==='string'?body.branch.trim().slice(0,60):'';
 if(course)assertCleanText('Course',course);
 if(branch)assertCleanText('Branch',branch);
 const shirt=SHIRT_PALETTE.includes(body?.shirt)?body.shirt:'charcoal';
 return transaction(()=>{
  const existingRow=db.prepare("SELECT data FROM accounts WHERE json_extract(data,'$.collegeId')=?").get(collegeId);
  if(existingRow){
   const a=settle(JSON.parse(existingRow.data));
   if(a.status!=='active')throw Error('This College ID account is suspended');
   a.name=fullName;
   if(course)a.course=course;
   if(branch)a.branch=branch;
   if(SHIRT_PALETTE.includes(body?.shirt))a.shirt=body.shirt;
   saveAccount(a);
   return a;
  }
  const maxRow=db.prepare('SELECT COALESCE(MAX(id),16) AS maxId FROM accounts').get();
  const id=Math.max(17,(maxRow?.maxId||16)+1);
  const a={id,collegeId,name:fullName,bio:'',course:course||'BTech',branch:branch||'Undecided',year:'',shareYear:false,shirt,blocked:[],friends:[],requests:[],balance:120,ledger:[{amount:120,reason:'Welcome',time:Date.now()}],inventory:{chai:0,noodles:0,umbrella:0},equipped:'none',meters:{chai:0,noodles:0},decay:0,napEnd:0,lockEnd:0,status:'active',effects:true,recent:[]};
  db.prepare('INSERT INTO accounts VALUES (?,?)').run(id,JSON.stringify(a));
  return a;
 });
}

export function accountAction(id,body,nearShop){return transaction(()=>{
 const a=settle(getAccount(id));if(a.status!=='active')throw Error('Account suspended');
 const target=Number(body.target),b=getAccount(target);
 if(body.type==='equip'){
  const item=body.item==='umbrella'?'umbrella':'none';
  if(item==='umbrella'&&!a.inventory.umbrella)throw Error('Buy an umbrella first');
  a.equipped=item;
 }else if(body.type==='profile'){
  const fields=[['bio',160],['course',40],['branch',60],['year',4]];
  if(!a.collegeId)fields.unshift(['name',32]);
  for(const [key,max] of fields){
   if(typeof body[key]==='string'){
    const val=body[key].trim().slice(0,max);
    if(key==='name'&&val)assertCleanText('Name',val);
    else if(val&&key!=='year')assertCleanText(key[0].toUpperCase()+key.slice(1),val);
    a[key]=val;
   }
  }
  a.shareYear=body.shareYear===true;a.effects=body.effects!==false;
  a.shirt=SHIRT_PALETTE.includes(body.shirt)?body.shirt:'charcoal';
 }else if(body.type==='block'&&b&&id!==target){a.blocked=[...new Set([...a.blocked,target])];a.friends=a.friends.filter(x=>x!==target);a.requests=a.requests.filter(x=>x!==target);b.friends=b.friends.filter(x=>x!==id);b.requests=b.requests.filter(x=>x!==id);saveAccount(b);
 }else if(body.type==='unblock'){a.blocked=a.blocked.filter(x=>x!==target);
 }else if(body.type==='friend'&&b&&id!==target&&!blocked(a,b)){if(a.requests.includes(target)){a.friends=[...new Set([...a.friends,target])];b.friends=[...new Set([...b.friends,id])];a.requests=a.requests.filter(x=>x!==target);b.requests=b.requests.filter(x=>x!==id);}else b.requests=[...new Set([...b.requests,id])];saveAccount(b);
 }else if(body.type==='report'&&b&&id!==target){const reason=String(body.reason||'').trim().slice(0,500);if(!reason)throw Error('Add a report reason');const report={id:randomUUID(),reporter:id,target,reason,time:Date.now(),status:'open'};db.prepare('INSERT INTO reports VALUES (?,?)').run(report.id,JSON.stringify(report));
 }else if(['purchase','refill','use'].includes(body.type)){
  const key=String(body.intent||'');if(!/^[\w-]{16,80}$/.test(key))throw Error('Missing action identifier');
  const previous=db.prepare('SELECT * FROM receipts WHERE id=?').get(key);if(previous){if(previous.account!==id)throw Error('Invalid action');return JSON.parse(previous.data);}
  if(body.type==='refill'){const day=new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Kolkata'}).format(new Date());if(a.refillDay===day)throw Error('Today’s refill is already claimed');a.refillDay=day;a.balance+=30;a.ledger.push({amount:30,reason:'Daily refill',time:Date.now()});}
  else {if(!nearShop)throw Error('Walk to the canteen marker first');const item=body.item;if(!['chai','noodles','umbrella'].includes(item))throw Error('Unknown item');
   if(body.type==='purchase'){const cost={chai:10,noodles:15,umbrella:90}[item];if(item==='umbrella'&&a.inventory.umbrella)throw Error('Already owned');if(a.balance<cost)throw Error('Not enough Machaas');a.balance-=cost;a.inventory[item]++;if(item==='umbrella')a.equipped='umbrella';a.ledger.push({amount:-cost,reason:item,time:Date.now()});}
   else {if(item==='umbrella')throw Error('This is a keepsake');if(a.lockEnd>Date.now()||(a.useEnd||0)>Date.now())throw Error('Take a break before another serving');if(!a.inventory[item])throw Error('Buy this item first');a.inventory[item]--;a.meters[item]++;a.lastUsed=item;a.useStart=Date.now();a.useEnd=Date.now()+2500;if(!a.decay)a.decay=Date.now()+90000;if(a.meters.chai+a.meters.noodles>=5){a.napEnd=Date.now()+6000;a.lockEnd=a.napEnd+300000;}}
  }
  saveAccount(a);db.prepare('INSERT INTO receipts VALUES (?,?,?)').run(key,id,JSON.stringify(a));return a;
 }else if(body.type==='recover'){a.meters={chai:0,noodles:0};a.napEnd=0;a.decay=0;a.useEnd=0;
 }else if(body.type!=='profile')throw Error('Action unavailable');
 saveAccount(a);return a;
});}

export function moderate(body){if(body.type==='reports')return db.prepare('SELECT data FROM reports').all().map(r=>JSON.parse(r.data));if(body.type==='resolve'){const row=db.prepare('SELECT data FROM reports WHERE id=?').get(body.id);if(!row)throw Error('Report not found');const r=JSON.parse(row.data);r.status='resolved';db.prepare('UPDATE reports SET data=? WHERE id=?').run(JSON.stringify(r),r.id);return r;}const a=getAccount(Number(body.target));if(!a)throw Error('Unknown account');a.status=body.type==='suspend'?'suspended':'active';saveAccount(a);return {id:a.id,status:a.status};}
