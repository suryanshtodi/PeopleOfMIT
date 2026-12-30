// Menus of the new game on top of the account store both servers use. Players of the classic game keep their own three items.
import {BAG,EAT_MS,itemById,menuFor,sells,served} from '../shared/menus.mjs';
import {gameTime} from '../shared/clock.mjs';

export function withMenus(store,db,transaction){
  const context=c=>({...c,nearShop:!!c.counter});
  function issueIntent(id,body,at){
    if(!at.menus||body.type==='refill')return store.issueIntent(id,body,at.menus?context(at):at);
    const item=typeof body.item==='string'?itemById(body.item):null;
    if(!item||!['purchase','use'].includes(body.type))throw Error('Unknown item');
    if(body.type==='purchase'){
      if(!at.counter)throw Error('Walk to a counter first');
      const menu=menuFor(at.counter,gameTime(Date.now()));
      if(!menu.open)throw Error(`${menu.title} is closed. It opens at ${menu.opens}.`);
      if(!menu.items.includes(item))throw Error(sells(at.counter.id,item.id)?`${item.name} is not served at this hour`:`${item.name} is not sold here`);
    }else if(!['food','drink'].includes(item.kind))throw Error('This is a keepsake');
    const intent={id:crypto.randomUUID(),account:id,type:body.type,item:item.id,name:item.name,price:body.type==='purchase'?item.price:0,counter:at.counter?.id??'',menus:1,expires:Date.now()+60000,room:at.room,epoch:at.epoch};
    db.prepare("DELETE FROM intents WHERE json_extract(data,'$.expires') < ? AND id NOT IN (SELECT id FROM receipts)").run(Date.now()-86400000);
    db.prepare('INSERT INTO intents VALUES (?,?)').run(intent.id,JSON.stringify(intent));
    return intent;
  }
  function confirmIntent(id,key,at){
    const row=db.prepare('SELECT data FROM intents WHERE id=?').get(String(key)),intent=row&&JSON.parse(row.data);
    if(!intent?.menus)return store.confirmIntent(id,key,at.menus?context(at):at);
    if(intent.account!==id)throw Error('Confirmation belongs to another account');
    return transaction(()=>{
      const receipt=db.prepare('SELECT data FROM receipts WHERE id=?').get(intent.id);
      if(receipt)return JSON.parse(receipt.data);
      let result;
      try{
        if(intent.expires<Date.now())throw Error('That took too long. Order again.');
        if(intent.room!==at.room||intent.epoch!==at.epoch)throw Error('You changed rooms. Confirm again');
        if(intent.type==='purchase'&&at.counter?.id!==intent.counter)throw Error('Go back to the counter first');
        result=intent.type==='purchase'?buy(id,intent):eat(id,intent);
      }catch(error){result={error:error.message,terminal:true,intent:intent.id};}
      db.prepare('INSERT INTO receipts VALUES (?,?,?)').run(intent.id,id,JSON.stringify(result));
      return result;
    });
  }
  const account=id=>{const a=store.settle(store.getAccount(id));if(a.status!=='active')throw Error('Account suspended');return a;};
  function buy(id,{item:key,price}){
    const a=account(id),item=itemById(key);
    if(!item||item.price!==price)throw Error('The price changed. Order again.');
    if(a.balance<price)throw Error('Not enough Machaas');
    if(key==='umbrella'&&a.inventory.umbrella)throw Error('You already have an umbrella');
    if(item.kind!=='service'){
      if((a.inventory[key]??0)>=BAG)throw Error('Your bag is full of that');
      a.inventory[key]=(a.inventory[key]??0)+1;
      if(key==='umbrella')a.equipped='umbrella';
    }
    a.balance-=price;
    a.ledger.push({amount:-price,reason:item.name,time:Date.now()});
    store.saveAccount(a);
    return {...a,served:item.kind==='service'?served(key):''};
  }
  function eat(id,{item:key}){
    const a=account(id),now=Date.now();
    if(a.napEnd>now||a.lockEnd>now)throw Error('You are too full. Walk a little.');
    if((a.useEnd||0)>now)throw Error('One thing after the other');
    if(!a.inventory[key])throw Error('Buy this first');
    if(!--a.inventory[key]&&!['chai','noodles'].includes(key))delete a.inventory[key];
    a.meters[itemById(key).kind==='drink'?'chai':'noodles']++;
    Object.assign(a,{lastUsed:key,useStart:now,useEnd:now+EAT_MS});
    if(!a.decay)a.decay=now+90000;
    // Five servings in a row end in a short nap, as in the classic game.
    if(a.meters.chai+a.meters.noodles>=5){a.napEnd=now+6000;a.lockEnd=a.napEnd+120000;}
    store.saveAccount(a);
    return a;
  }
  return {...store,issueIntent,confirmIntent};
}
/** What a player holds while eating or drinking. */
export const carryOf=(a,now=Date.now())=>a.useEnd>now?itemById(a.lastUsed)?.carry??'':'';
