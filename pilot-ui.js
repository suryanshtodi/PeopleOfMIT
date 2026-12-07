export async function chooseAccount(){
 const data=await fetch('/accounts').then(r=>r.json());
 const dialog=document.createElement('dialog');dialog.innerHTML='<h2>Welcome to the local pilot</h2><p>Choose a test student. Profiles and Machaas are saved on this computer. These accounts are shared test identities, not verified student accounts.</p><form method="dialog"><label>Test account <select name="account"></select></label><label><input type="checkbox" required> I am 18 or older and will respect other players.</label><p>No harassment, impersonation, or personal information in profiles. Report problems from the People menu.</p><button>Enter Student Plaza</button></form>';
 for(const a of data.accounts){const o=document.createElement('option');o.value=a.id;o.textContent=a.name;dialog.querySelector('select').append(o);}
 document.body.append(dialog);dialog.addEventListener('cancel',e=>e.preventDefault());dialog.showModal();
 return new Promise(resolve=>dialog.querySelector('form').onsubmit=()=>{const id=dialog.querySelector('select').value;dialog.remove();resolve(id);});
}
export function createPilotMenu(token,onPause){
 let state={},account=null,busy=false;const button=document.createElement('button');button.id='pilot-menu';button.textContent='People & backpack';document.body.append(button);
 const dialog=document.createElement('dialog');dialog.innerHTML='<button class="close">Back to plaza ×</button><h2>Your plaza</h2><nav></nav><p class="message" role="status"></p><section></section>';document.body.append(dialog);
 const section=dialog.querySelector('section'),message=dialog.querySelector('.message');
 const shop=document.createElement('button');shop.id='shop-button';shop.textContent='Canteen';document.body.append(shop);shop.style.cssText='position:fixed;right:12px;top:65px;z-index:2';
 shop.onclick=async()=>{document.exitPointerLock?.();onPause(true);dialog.showModal();try{await show('Canteen');}catch(e){message.textContent=e.message;}};
 async function api(body={},key=token,path='/account'){const r=await fetch(path,{method:'POST',headers:{'x-plaza':'1',authorization:key,'Content-Type':'application/json'},body:JSON.stringify(body)});const data=await r.json();if(!r.ok)throw Error(data.error||'Session ended. Reload to choose a test account.');return data;}
 function node(tag,text,parent=section){const n=document.createElement(tag);n.textContent=text;parent.append(n);return n;}
 function act(label,fn,parent=section){const b=node('button',label,parent);b.type='button';b.onclick=async()=>{if(busy)return;busy=true;b.disabled=true;message.textContent='';try{await fn();}catch(e){message.textContent=e.message;}finally{busy=false;b.disabled=false;}};return b;}
 async function refresh(){account=await api();}
 async function purchasePrompt(type,item){
  const key='plaza-pending-'+account.id;let pending;try{pending=JSON.parse(sessionStorage.getItem(key));}catch{}
  if(!pending){pending=await api({type,item},token,'/intent');sessionStorage.setItem(key,JSON.stringify(pending));}
  section.replaceChildren();node('h3',pending.type==='purchase'?`Buy ${pending.item} for ${pending.price} Machaas?`:pending.type==='use'?`Enjoy one ${pending.item}?`:'Claim 30 free Machaas?');node('p','This confirmation expires after one minute. If the connection drops, retry this same confirmation to avoid a second charge.');
  act('Confirm',async()=>{const result=await api({intent:pending.id},token,'/confirm');sessionStorage.removeItem(key);await show('Canteen');if(result.error)message.textContent=result.error;else message.textContent='Done. Balance: '+result.balance+' Machaas.';});
  act('Cancel',async()=>{sessionStorage.removeItem(key);await show('Canteen');});
 }
 async function show(tab){await refresh();section.replaceChildren();
 if(tab==='Profile'){
  const form=node('form','');const fields={};for(const [key,label] of [['name','Display name'],['bio','Short bio'],['course','Course'],['branch','Branch'],['year','Graduation year']]){const l=node('label',label,form);const input=document.createElement('input');input.value=account[key];input.maxLength=key==='bio'?160:key==='year'?4:60;l.append(input);fields[key]=input;}
  const year=node('label','Share graduation year',form),share=document.createElement('input');share.type='checkbox';share.checked=account.shareYear;year.prepend(share);
  const effects=node('label','Show canteen effects',form),effect=document.createElement('input');effect.type='checkbox';effect.checked=account.effects;effects.prepend(effect);
  const l=node('label','T-shirt',form),shirt=document.createElement('select');for(const color of ['charcoal','lilac']){const option=node('option',color,shirt);option.value=color;}shirt.value=account.shirt;l.append(shirt);
  act('Save profile',async()=>{await api({type:'profile',...Object.fromEntries(Object.entries(fields).map(([k,v])=>[k,v.value])),shareYear:share.checked,effects:effect.checked,shirt:shirt.value});message.textContent='Profile saved.';},form);form.onsubmit=e=>e.preventDefault();
 }else if(tab==='People'){
  node('p','Friend requests become friendships when both students accept. Blocking hides you from each other and moves you to the centre.');
  const ids=[...new Set([...state.players?.map(p=>p.id)||[],...account.recent,...account.requests,...account.blocked])].filter(id=>id!==account.id);
  for(const id of ids){const p=state.players?.find(p=>p.id===id),row=node('article','');node('h3',p?.name||`Student ${id}`,row);if(p)node('p',[p.course,p.branch,p.year,p.bio].filter(Boolean).join(' · '),row);
   if(account.blocked.includes(id))act('Unblock',async()=>{await api({type:'unblock',target:id});await show(tab);},row);
   else {act(account.friends.includes(id)?'Friends ✓':account.requests.includes(id)?'Accept request':'Request friendship',async()=>{await api({type:'friend',target:id});await show(tab);},row);act('Block',async()=>{await api({type:'block',target:id});await show(tab);},row);}
   const reason=document.createElement('input');reason.placeholder='Report reason';reason.setAttribute('aria-label',`Report reason for student ${id}`);row.append(reason);act('Report',async()=>{await api({type:'report',target:id,reason:reason.value});message.textContent='Report saved for the local moderator.';},row);
  }
 }else if(tab==='Party'){
  const data=await api({},token,'/party');node('h3','Room: '+(state.room||'plaza-1'));
  const command=async body=>{await api(body,token,'/party');await show('Party');};
  if(data.party){node('p',`Party leader: Student ${data.party.leader}. Members: ${data.party.members.join(', ')}`);act('Leave party',()=>command({type:'leave'}));if(data.party.leader===account.id)for(const id of account.friends)act('Invite Student '+id,()=>command({type:'invite',target:id}));}
  else act('Create party',()=>command({type:'create'}));
  for(const invitation of data.invitations)act('Accept invitation from Student '+invitation.from,()=>command({type:'accept',invite:invitation.id}));
  node('p','The leader moves all connected party members together. A full or blocked room leaves everyone where they are.');
  for(const room of data.rooms)act(`${room.room} (${room.count}/16)`,()=>command({type:'move',room:room.room}));
  for(const id of account.friends)act('Join Student '+id,()=>command({type:'joinFriend',target:id}));
 }else if(tab==='Canteen'){
  node('h3',`${account.balance} Machaas`);node('p',state.nearShop?'You are at the canteen.':'Walk to the orange canteen marker inside the shop arcade to buy or use items.');
  if(sessionStorage.getItem('plaza-pending-'+account.id))act('Resume pending confirmation',()=>purchasePrompt());
  act('Claim daily 30 Machaas',()=>purchasePrompt('refill'));
  for(const [item,price] of [['chai',10],['noodles',15],['umbrella',90]]){const row=node('article','');node('h3',`${item} · ${price} Machaas · owned ${account.inventory[item]}`,row);act('Buy',()=>purchasePrompt('purchase',item),row);if(item!=='umbrella')act('Enjoy',()=>purchasePrompt('use',item),row);}
  node('p',`Chai ${account.meters.chai} · Noodles ${account.meters.noodles}${account.lockEnd>Date.now()?' · Rest cooldown active':''}`);act('Free recovery',async()=>{await api({type:'recover'});await show(tab);});
  node('h3','Recent transactions');for(const entry of account.ledger.slice(-8).reverse())node('p',`${entry.amount>0?'+':''}${entry.amount} · ${entry.reason}`);
 }else if(tab==='Moderator'){
  node('p','Use the moderator key printed in the server terminal. Never share it with testers.');const key=node('input','');key.type='password';key.placeholder='Moderator key';key.setAttribute('aria-label','Moderator key');
  const reports=node('div','');act('Load reports',async()=>{const all=await api({type:'reports'},key.value,'/admin');reports.replaceChildren();for(const r of all){const row=node('article',`Student ${r.reporter} reported ${r.target}: ${r.reason} (${r.status})`,reports);act('Resolve',async()=>{await api({type:'resolve',id:r.id},key.value,'/admin');row.remove();},row);}},section);
  const target=node('input','');target.type='number';target.min=1;target.max=16;target.placeholder='Account number';target.setAttribute('aria-label','Account number');for(const type of ['suspend','restore'])act(type,async()=>{await api({type,target:Number(target.value)},key.value,'/admin');message.textContent='Account updated.';});act('Pause pilot',async()=>{await api({type:'toggle',open:false},key.value,'/admin');message.textContent='Pilot paused.';});act('Reopen pilot',async()=>{await api({type:'toggle',open:true},key.value,'/admin');message.textContent='Pilot open.';});
 }else {node('h3','Local pilot rules & privacy');node('p','Respect other players. No harassment, impersonation or private information. Use People to block or report, including recent encounters.');node('p','Profiles, relationships, reports, inventory and transactions are stored in data/pilot.sqlite on the host computer. No emails or student IDs are collected. The host can inspect and reset test data. Reports include the selected account, reason and time.');node('p','This local build uses shared test identities. Do not enter real personal information. Online verification, real student invitations and payments are not enabled.');}
 }
 for(const tab of ['Profile','People','Party','Canteen','Moderator','Rules'])act(tab,()=>show(tab),dialog.querySelector('nav'));
 button.onclick=async()=>{document.exitPointerLock?.();onPause(true);dialog.showModal();try{await show('Profile');}catch(e){message.textContent=e.message;}};
 dialog.querySelector('.close').onclick=()=>dialog.close();dialog.onclose=()=>onPause(false);
 return next=>{state=next;shop.textContent=next.nearShop?'Shop at canteen':'Canteen · '+next.shopDistance+' m';};
}
