import {DatabaseSync} from 'node:sqlite';
import {mkdirSync} from 'node:fs';
import {createStore} from './accounts.mjs';
import {fileURLToPath} from 'node:url';
import {withLook} from './store-look.mjs';
import {withMissions} from './store-missions.mjs';
import {withMenus} from './store-menus.mjs';


mkdirSync(new URL('../data/',import.meta.url),{recursive:true});
const db=new DatabaseSync(process.env.PLAZA_DB||fileURLToPath(new URL('../data/pilot.sqlite',import.meta.url)));
db.exec("PRAGMA journal_mode=WAL");
export const transaction=fn=>{db.exec('BEGIN IMMEDIATE');try{const r=fn();db.exec('COMMIT');return r;}catch(e){db.exec('ROLLBACK');throw e;}};
export const {getAccount,saveAccount,settle,blocked,publicProfile,roster,accountAction,moderate,issueIntent,confirmIntent,signInWithCollegeId,normalizeCollegeId,validateRealName,SHIRT_PALETTE,catalogue,setLook,mission}=withMenus(withMissions(withLook(createStore(db,transaction)),db),db,transaction);
for(let id=1;id<=16;id++)db.prepare('INSERT OR IGNORE INTO accounts VALUES (?,?)').run(id,JSON.stringify({id,collegeId:'',name:`Student ${id}`,bio:'',course:'BTech',branch:'Undecided',year:'',shareYear:false,shirt:id%2?'charcoal':'lilac',blocked:[],friends:[],requests:[],balance:120,ledger:[{amount:120,reason:'Welcome',time:Date.now()}],inventory:{chai:0,noodles:0,umbrella:0},meters:{chai:0,noodles:0},decay:0,napEnd:0,lockEnd:0,status:'active',effects:true,recent:[]}));
