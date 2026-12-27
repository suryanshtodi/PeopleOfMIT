import {checkProfanity} from './profanity-filter.js';
import {CAMPUS_LANDMARKS} from './campus-data.mjs';

const SETTINGS_KEY='plaza-settings-v1';
const SIGNIN_CACHE_KEY='plaza-last-signin';

export const DEFAULT_SETTINGS={
  quality:'auto',
  resScale:'auto',
  showFps:false,
  shadows:false,
  reducedMotion:false,
  sensitivity:1.0,
  invertY:false,
  fov:55,
  showHints:true
};

const SHIRT_SWATCHES=[
  ['charcoal','#343b3a'],
  ['lilac','#80708c'],
  ['terracotta','#9e4735'],
  ['sage','#4e7058'],
  ['navy','#28415c'],
  ['mustard','#c78d32']
];

export function loadSettings(){
  try{
    const parsed=JSON.parse(localStorage.getItem(SETTINGS_KEY)||'{}');
    return {...DEFAULT_SETTINGS,...parsed};
  }catch{return {...DEFAULT_SETTINGS};}
}

export function saveSettings(next){
  try{localStorage.setItem(SETTINGS_KEY,JSON.stringify(next));}catch{}
}

function showToast(text){
  const el=document.querySelector('#hud-toast');
  if(!el)return;
  el.textContent=text;
  el.classList.add('visible');
  clearTimeout(el._timer);
  el._timer=setTimeout(()=>el.classList.remove('visible'),2200);
}

export async function chooseAccount(tryJoin){
  const hosted=document.body.hasAttribute('data-hosted');
  const invite=hosted&&(location.hash.startsWith('#pass=')||
    (await fetch('/status',{cache:'no-store'}).then(r=>r.json()).catch(()=>({access:'invite'}))).access==='invite');
  const pass=invite?new URLSearchParams(location.hash.slice(1)).get('pass'):'';
  if(pass)history.replaceState(null,'',location.pathname);
  let saved={};
  if(!invite)try{saved=JSON.parse(localStorage.getItem(SIGNIN_CACHE_KEY)||'{}');}catch{}

  const dialog=document.createElement('dialog');
  dialog.setAttribute('aria-label','Sign in with MIT College ID');
  dialog.innerHTML=`
    <div class="dlg-shell">
      <div class="dlg-head">
        <div>
          <h2>Sign in to Student Plaza</h2>
          <p class="dlg-sub">Use your MIT College ID and real name as on your ID card</p>
        </div>
      </div>
      <div class="dlg-body">
        <p class="message" role="status"></p>
        <form method="dialog" novalidate>
          <label class="field">College ID or Learner Email
            <input name="collegeId" type="text" required autocomplete="username" placeholder="e.g. 230905123 or name@learner.manipal.edu">
          </label>
          <label class="field">Full Name (as on College ID — becomes your locked in-game name)
            <input name="fullName" type="text" required maxlength="32" autocomplete="name" placeholder="e.g. Aarav Sharma">
          </label>
          <div class="card-grid two">
            <label class="field">Course
              <input name="course" type="text" maxlength="40" placeholder="BTech">
            </label>
            <label class="field">Branch
              <input name="branch" type="text" maxlength="60" placeholder="CSE">
            </label>
          </div>
          <div class="field">T-shirt colour
            <div class="swatch-row" role="radiogroup" aria-label="T-shirt colour"></div>
          </div>
          <label class="check-row">
            <input type="checkbox" required>
            <span>I am 18 or older, using my real College ID name, and will follow community rules.</span>
          </label>
          <div class="row-actions">
            <button type="submit" class="btn-primary">Enter Student Plaza</button>
          </div>
          <div class="row-actions"><button type="button" class="btn-secondary" data-quick-test>Quick local test · Demo student</button></div>
        </form>
      </div>
    </div>`;

  const msg=dialog.querySelector('.message');
  const form=dialog.querySelector('form');
  const idInput=form.querySelector('input[name=collegeId]');
  const nameInput=form.querySelector('input[name=fullName]');
  const courseInput=form.querySelector('input[name=course]');
  const branchInput=form.querySelector('input[name=branch]');
  const agreeBox=form.querySelector('input[type=checkbox]');
  const submitBtn=form.querySelector('button[type=submit]');
  const quickTestBtn=form.querySelector('[data-quick-test]');
  let joinResolve;
  if(invite){
    dialog.classList.add('invite');
    dialog.setAttribute('aria-label','Student Plaza invite');
    dialog.querySelector('h2').textContent='Meet at Student Plaza';
    dialog.querySelector('.dlg-sub').textContent='Private playtest · Each invite saves one player and their kit.';
    idInput.name='pass';
    idInput.type='password';
    idInput.autocomplete='off';
    idInput.placeholder='Paste your 32-character pass';
    idInput.parentElement.firstChild.textContent='Player pass';
    nameInput.parentElement.firstChild.textContent='Name your friends will see';
    nameInput.autocomplete='nickname';
    courseInput.closest('.card-grid').remove();
    agreeBox.nextElementSibling.textContent='I’m 18 or older and agree to respect other players.';
    quickTestBtn.parentElement.remove();
    if(pass&&/^[\w-]{32}$/.test(pass))idInput.parentElement.remove();
  }

  idInput.value=invite?pass||'':saved.collegeId||'';
  nameInput.value=saved.fullName||'';
  courseInput.value=saved.course||'BTech';
  branchInput.value=saved.branch||'Undecided';
  let chosenShirt=SHIRT_SWATCHES.some(([k])=>k===saved.shirt)?saved.shirt:'charcoal';

  const swatchRow=dialog.querySelector('.swatch-row');
  for(const [name,hex] of SHIRT_SWATCHES){
    const btn=document.createElement('button');
    btn.type='button';btn.className='swatch-btn';btn.setAttribute('role','radio');
    btn.setAttribute('aria-checked',String(name===chosenShirt));
    btn.innerHTML=`<span class="swatch-dot" style="background:${hex}"></span>${name}`;
    btn.onclick=()=>{
      chosenShirt=name;
      for(const child of swatchRow.children)child.setAttribute('aria-checked','false');
      btn.setAttribute('aria-checked','true');
    };
    swatchRow.append(btn);
  }

  nameInput.addEventListener('input',()=>{
    const check=checkProfanity(nameInput.value);
    if(check.blocked)msg.textContent='Name blocked: '+check.reason;
    else if(msg.textContent.startsWith('Name blocked:'))msg.textContent='';
  });

  document.body.append(dialog);
  dialog.addEventListener('cancel',e=>e.preventDefault());
  dialog.showModal();

  if(hosted)quickTestBtn.hidden=true;
  quickTestBtn.onclick=async()=>{
    if(!tryJoin){msg.textContent='Quick test is available from the local game server.';return;}
    quickTestBtn.disabled=true;quickTestBtn.textContent='Joining demo…';
    try{
      const response=await tryJoin({demoAccount:'demo'});
      if(!response.ok){const err=await response.json().catch(()=>({}));msg.textContent=err.error||'Could not join the demo account.';return;}
      const data=await response.json();dialog.remove();joinResolve?.(data);
    }catch{msg.textContent='Connection interrupted. Try again.';}
    finally{quickTestBtn.disabled=false;quickTestBtn.textContent='Quick local test · Demo student';}
  };

  return new Promise(resolve=>{
    joinResolve=resolve;
    form.onsubmit=async e=>{
      e.preventDefault();
      msg.textContent='';
      const collegeId=idInput.value.trim();
      const fullName=nameInput.value.replace(/\s+/g,' ').trim();
      if(!collegeId){msg.textContent=invite?'Use the private link your host sent.':'Enter your MIT College ID or learner email.';idInput.focus();return;}
      if(fullName.length<2){msg.textContent=invite?'Choose a name with at least two letters.':'Enter your full real name as on your College ID.';nameInput.focus();return;}
      const prof=checkProfanity(fullName);
      if(prof.blocked){msg.textContent='Name blocked: '+prof.reason;nameInput.focus();return;}
      if(!agreeBox.checked){msg.textContent='Confirm the 18+ and community rules checkbox first.';agreeBox.focus();return;}

      const payload=invite?{pass:collegeId,adult:true,fullName,shirt:chosenShirt}:{
        collegeId,
        fullName,
        course:courseInput.value.trim(),
        branch:branchInput.value.trim(),
        shirt:chosenShirt
      };
      if(!tryJoin){
        dialog.remove();
        resolve(payload);
        return;
      }
      submitBtn.disabled=true;
      submitBtn.textContent='Signing in…';
      try{
        const response=await tryJoin(payload);
        if(!response.ok){
          const err=await response.json().catch(()=>({}));
          msg.textContent=err.error||'Could not sign in with that College ID.';
          return;
        }
        if(!invite)try{localStorage.setItem(SIGNIN_CACHE_KEY,JSON.stringify(payload));}catch{}
        const data=await response.json();
        dialog.remove();
        resolve(data);
      }catch{
        msg.textContent='Connection interrupted. Try entering again.';
      }finally{
        submitBtn.disabled=false;
        submitBtn.textContent='Enter Student Plaza';
      }
    };
  });
}

export function createPilotMenu(token,onPause,onSettingsChange,getPositionProof=()=> '',owner=null){
  let state={},account=null,busy=false,activeTab='Profile',confirmOpen=false,inspectTargetId=null;
  const TABS=[
    ['Profile','1'],
    ['People','2'],
    ['Party','3'],
    ['Canteen','4'],
    ['Settings','5'],
    ['Inventory','6']
  ];
  if(owner)TABS.unshift(['God Mode','7']);

  const shop=document.querySelector('#shop-button');
  const menuBtn=document.querySelector('#pilot-menu');
  const partyBtn=document.querySelector('#party-button');
  const peopleBtn=document.querySelector('#people-button');
  const settingsBtn=document.querySelector('#settings-button');
  const helpBtn=document.querySelector('#help-button');

  const dialog=document.createElement('dialog');
  dialog.setAttribute('aria-label','Student Plaza menu');
  if(owner)dialog.classList.add('owner-menu');
  dialog.innerHTML=`
    <div class="dlg-shell">
      <div class="dlg-head">
        <div>
          <h2>Student Plaza</h2>
          <p class="dlg-sub" id="dlg-subtitle">Connected</p>
        </div>
        <div class="dlg-head-right">
          <span class="bal-pill" id="dlg-balance">0 Machaas</span>
          <button type="button" class="close-btn">Back to plaza <kbd class="kbd-badge" aria-hidden="true">Esc</kbd></button>
        </div>
      </div>
      <nav class="dlg-nav" aria-label="Menu sections"></nav>
      <div class="dlg-body">
        <p class="message" role="status"></p>
        <section></section>
      </div>
    </div>`;
  document.body.append(dialog);

  const nav=dialog.querySelector('.dlg-nav');
  const section=dialog.querySelector('section');
  const message=dialog.querySelector('.message');
  const balPill=dialog.querySelector('#dlg-balance');
  const subtitle=dialog.querySelector('#dlg-subtitle');

  function setMsg(text,ok=false){
    message.textContent=text||'';
    message.classList.toggle('ok',Boolean(ok&&text));
  }

  async function api(body={},key=token,path='/account'){
    const proof=getPositionProof();
    const r=await fetch(path,{method:'POST',headers:{'x-plaza':'1',authorization:key,...(proof?{'x-plaza-position':proof}:{}),'Content-Type':'application/json'},body:JSON.stringify(body)});
    const data=await r.json();
    if(!r.ok)throw Error(data.error||'Session ended. Reload to sign in again.');
    if(data.realtimeToken){window.dispatchEvent(new CustomEvent('plaza-realtime-refresh',{detail:{token:data.realtimeToken,room:data.realtimeRoom}}));}
    return data;
  }
  function node(tag,text='',parent=section,cls=''){
    const n=document.createElement(tag);
    if(text)n.textContent=text;
    if(cls)n.className=cls;
    parent.append(n);
    return n;
  }
  function act(label,fn,parent=section,cls='btn-secondary'){
    const b=node('button',label,parent,cls);
    b.type='button';
    b.onclick=async()=>{
      if(busy)return;
      busy=true;b.disabled=true;setMsg('');
      try{await fn();}catch(e){setMsg(e.message);}finally{busy=false;b.disabled=false;}
    };
    return b;
  }

  async function refresh(){
    account=await api();
    balPill.textContent=`${account.balance} Machaas`;
    subtitle.textContent=account.collegeId?`${account.name} · ${account.collegeId}`:account.name;
  }

  async function purchasePrompt(type,item){
    const key='plaza-pending-'+account.id;
    let pending;
    try{pending=JSON.parse(sessionStorage.getItem(key));}catch{}
    if(!pending){
      pending=await api({type,item},token,'/intent');
      sessionStorage.setItem(key,JSON.stringify(pending));
    }
    confirmOpen=true;
    section.replaceChildren();
    const card=node('div','',section,'ui-card');
    node('h3',pending.type==='purchase'?`Buy ${pending.item} for ${pending.price} Machaas?`:pending.type==='use'?`Enjoy one ${pending.item}?`:'Claim 30 free Machaas?',card);
    node('p','This confirmation expires after one minute. If the connection drops, retry this same confirmation without a second charge.',card);
    const row=node('div','',card,'row-actions');
    const confirmBtn=act('Confirm',async()=>{
      confirmOpen=false;
      const result=await api({intent:pending.id},token,'/confirm');
      sessionStorage.removeItem(key);
      await show('Canteen');
      if(result.error)setMsg(result.error);
      else setMsg(`Done! Balance: ${result.balance} Machaas.`,true);
    },row,'btn-primary');
    confirmBtn.id='confirm-action-btn';
    act('Cancel',async()=>{
      confirmOpen=false;
      sessionStorage.removeItem(key);
      await show('Canteen');
    },row,'btn-secondary');
  }

  function updateTabHighlights(){
    for(const btn of nav.children){
      btn.classList.toggle('active',btn.dataset.tab===activeTab);
    }
  }

  async function openTab(tab,scrollTarget=''){
    document.exitPointerLock?.();
    onPause(true);
    setMsg('');
    if(!dialog.open){section.replaceChildren();dialog.showModal();}
    try{
      await show(tab);
      if(scrollTarget){
        const el=dialog.querySelector(scrollTarget);
        el?.scrollIntoView({behavior:'smooth',block:'start'});
      }
    }catch(e){setMsg(e.message);}
  }

  async function toggleTab(tab){
    if(dialog.open&&activeTab===tab){dialog.close();return;}
    await openTab(tab);
  }

  async function show(tab){
    activeTab=tab;
    confirmOpen=false;
    updateTabHighlights();
    if(tab!=='Settings'&&tab!=='Rules')await refresh();
    else if(!account)await refresh();
    section.replaceChildren();

    if(tab==='God Mode'&&owner){
      const panel=node('div','',section,'owner-panel');
      const solo=state.room==='studio';
      const room=node('div','',panel,'owner-room');
      node('strong',solo?'Solo room':'Playing in '+state.room,room);
      act(solo?'Join friends':'Go solo',async()=>{
        if(solo)return openTab('Party');
        await api({type:'solo'},token,'/party');
        dialog.close();
      },room);
      const travel=node('div','',panel,'owner-travel');
      const field=node('label','Teleport to',travel,'field');
      const select=node('select','',field);
      for(const [cat,title] of Object.entries({hub:'Student Plaza',academic:'Academic blocks',mess:'Food courts and messes',hostel:'Hostels',sports:'Sports',shop:'Shops'})){
        const group=node('optgroup','',select);
        group.label=title;
        for(const lm of CAMPUS_LANDMARKS.filter(l=>l.cat===cat&&l.id!=='sp-canteen'))group.append(new Option(lm.name,lm.id));
        if(cat==='hub')for(const [id,name] of [['sp-canteen','Chai counter'],['steps','Seating steps'],['upper-left','Left balcony'],['upper-right','Right balcony']])group.append(new Option(name,id));
      }
      select.value=owner.destination;
      act('Go',async()=>{await owner.visit(select.value);dialog.close();},travel,'btn-primary');
      act('Fly over campus',()=>{owner.fly();dialog.close();},travel);
      const sky=node('div','',panel,'owner-sky');
      node('h3','Weather on this screen',sky);
      const modes=node('div','',sky,'row-actions');
      for(const [label,time] of [['Auto',null],['Clear',0],['Drizzle',24],['Storm',66]]){
        const btn=act(label,()=>{
          owner.weather=time;
          for(const b of modes.children)b.setAttribute('aria-pressed',String(b===btn));
        },modes);
        btn.setAttribute('aria-pressed',String(owner.weather===time));
      }
      const kit=node('div','',panel,'owner-kit');
      node('h3','Test inventory',kit);
      node('p','Restock to 1,000 Machaas, 10 chai, 10 noodles and an umbrella. You can use the canteen anywhere.',kit);
      const actions=node('div','',kit,'row-actions');
      act('Restock',async()=>{await api({type:'kit'},token,'/owner');await refresh();setMsg('Test inventory stocked.',true);},actions,'btn-primary');
      act('Clear effects',async()=>{await api({type:'recover'},token,'/owner');setMsg('Effects and cooldown cleared.',true);},actions);
      act('Open canteen',()=>openTab('Canteen'),actions);
      act('Sign out',async()=>{await api({},token,'/leave');location.reload();},panel,'owner-exit');
    }else if(tab==='Profile'){
      const card=node('div','',section,'ui-card');
      const title=node('h3',account.name,card);
      if(account.collegeVerified){
        const badge=node('span','Student checked',title,'badge-verified');
        badge.title='The host checked this player’s student status.';
      }
      const form=node('form','',card);
      const fields={};

      const nameLabel=node('label','In-game display name',form,'field');
      const nameInput=document.createElement('input');
      nameInput.value=account.name;
      nameInput.maxLength=32;
      if(account.collegeId)nameInput.readOnly=true;
      nameLabel.append(nameInput);
      fields.name=nameInput;
      if(account.collegeId)node('p','Locked to your real name from College ID ('+account.collegeId+').',form);

      for(const [key,labelText,max] of [['bio','Vibe bubble (shown above your head)',160],['course','Course',40],['branch','Branch',60],['year','Graduation year',4]]){
        const l=node('label',labelText,form,'field');
        const input=document.createElement('input');
        input.value=account[key]||'';input.maxLength=max;
        if(key==='bio')input.placeholder='e.g. Chai break? / Steps hangout / Gaming squad';
        l.append(input);fields[key]=input;
        if(key==='bio'){
          const presets=node('div','',form,'row-actions');
          presets.style.marginTop='-4px';
          for(const preset of ['Chai at SP?','Maggi run!','75% club','Malpe plan?','Bunking 8 AM','Filter kaapi','KC hangout','Steps chill']){
            const chip=node('button',preset,presets,'btn-secondary');
            chip.type='button';
            chip.style.cssText='min-height:30px;padding:4px 10px;font-size:12px;border-radius:999px';
            chip.onclick=()=>{fields.bio.value=preset;fields.bio.focus();};
          }
        }
      }

      const swatchWrap=node('div','',form,'field');
      swatchWrap.textContent='T-shirt colour';
      const swatchRow=node('div','',swatchWrap,'swatch-row');
      let selectedShirt=account.shirt||'charcoal';
      for(const [name,hex] of SHIRT_SWATCHES){
        const b=document.createElement('button');
        b.type='button';b.className='swatch-btn';
        b.setAttribute('aria-checked',String(name===selectedShirt));
        b.innerHTML=`<span class="swatch-dot" style="background:${hex}"></span>${name}`;
        b.onclick=()=>{
          selectedShirt=name;
          for(const ch of swatchRow.children)ch.setAttribute('aria-checked','false');
          b.setAttribute('aria-checked','true');
        };
        swatchRow.append(b);
      }

      const yearRow=node('label','',form,'check-row');
      const share=document.createElement('input');share.type='checkbox';share.checked=account.shareYear;
      yearRow.append(share,document.createTextNode('Share graduation year publicly'));

      const effRow=node('label','',form,'check-row');
      const effect=document.createElement('input');effect.type='checkbox';effect.checked=account.effects;
      effRow.append(effect,document.createTextNode('Show canteen props and mood effects'));

      const actions=node('div','',form,'row-actions');
      act('Save profile',async()=>{
        await api({
          type:'profile',
          ...Object.fromEntries(Object.entries(fields).map(([k,v])=>[k,v.value])),
          shareYear:share.checked,
          effects:effect.checked,
          shirt:selectedShirt
        });
        setMsg('Profile saved.',true);
      },actions,'btn-primary');
      form.onsubmit=e=>e.preventDefault();

    }else if(tab==='People'){
      node('p','Friend requests become mutual friendships when accepted. Blocking hides players from each other immediately.');
      const ids=[...new Set([...state.players?.map(p=>p.id)||[],...account.recent,...account.requests,...account.blocked])].filter(id=>id!==account.id);
      if(!ids.length){
        const empty=node('div','',section,'ui-card');
        node('h3','No encounters yet',empty);
        node('p','Walk around the plaza to meet other students.',empty);
      }
      const grid=node('div','',section,'card-grid');
      for(const id of ids){
        const p=state.players?.find(q=>q.id===id);
        const card=node('div','',grid,'ui-card');
        card.id=`player-card-${id}`;
        if(inspectTargetId===id){
          card.style.outline='2px solid #f5b942';
          card.style.outlineOffset='2px';
        }
        const h=node('h3',p?.name||`Student ${id}`,card);
        if(p?.collegeVerified)node('span','Student checked',h,'badge-verified');
        if(p)node('p',[p.course,p.branch,p.year,p.bio].filter(Boolean).join(' · ')||'In the plaza',card);
        const row=node('div','',card,'row-actions');
        if(account.blocked.includes(id)){
          act('Unblock',async()=>{await api({type:'unblock',target:id});await show(tab);},row,'btn-secondary');
        }else{
          act(account.friends.includes(id)?'Friends ✓':account.requests.includes(id)?'Accept request':'Request friendship',async()=>{await api({type:'friend',target:id});await show(tab);},row,'btn-primary');
          act('Block',async()=>{await api({type:'block',target:id});await show(tab);},row,'btn-danger');
        }
        const reason=document.createElement('input');
        reason.placeholder='Report reason';reason.style.cssText='flex:1;min-width:140px;padding:8px 10px;border:1px solid #cbbba2;border-radius:10px;font:inherit';
        reason.setAttribute('aria-label',`Report reason for student ${id}`);
        row.append(reason);
        act('Report',async()=>{await api({type:'report',target:id,reason:reason.value});setMsg('Report saved for the moderator.',true);},row,'btn-secondary');
      }

    }else if(tab==='Party'){
      const data=await api({},token,'/party');
      const card=node('div','',section,'ui-card');
      node('h3','Current room: '+(state.room||'plaza-1'),card);
      const command=async body=>{await api(body,token,'/party');await show('Party');};
      const row=node('div','',card,'row-actions');
      if(data.party){
        node('p',`Leader: Student ${data.party.leader} · Members: ${data.party.members.join(', ')}`,card);
        act('Leave party',()=>command({type:'leave'}),row,'btn-danger');
        if(data.party.leader===account.id)for(const id of account.friends)act('Invite Student '+id,()=>command({type:'invite',target:id}),row,'btn-primary');
      }else{
        act('Create party',()=>command({type:'create'}),row,'btn-primary');
      }
      for(const invitation of data.invitations)act('Accept invite from Student '+invitation.from,()=>command({type:'accept',invite:invitation.id}),row,'btn-primary');

      const roomsCard=node('div','',section,'ui-card');
      roomsCard.style.marginTop='12px';
      node('h3','Switch plaza room',roomsCard);
      node('p','The leader moves all connected party members together if space allows.',roomsCard);
      const roomsRow=node('div','',roomsCard,'row-actions');
      for(const room of data.rooms)act(`${room.room} (${room.count}/16)`,()=>command({type:'move',room:room.room}),roomsRow,'btn-secondary');
      for(const id of account.friends)act('Join friend #'+id,()=>command({type:'joinFriend',target:id}),roomsRow,'btn-secondary');

    }else if(tab==='Canteen'){
      const statusCard=node('div','',section,'ui-card');
      node('h3',`${account.balance} Machaas`,statusCard);
      node('p',owner?'Owner access · Order and use items anywhere.':state.nearShop?'You are at the Chai & Noodles kiosk counter. Ready to order!':`Walk to the lantern-lit canteen kiosk (${state.shopDistance??'?'} m away) to buy or enjoy items.`,statusCard);
      const topRow=node('div','',statusCard,'row-actions');
      if(sessionStorage.getItem('plaza-pending-'+account.id))act('Resume pending confirmation',()=>purchasePrompt(),topRow,'btn-primary');
      act('Claim daily 30 Machaas',()=>purchasePrompt('refill'),topRow,'btn-primary');
      act('Free recovery',async()=>{await api({type:'recover'});await show(tab);setMsg('Meters cleared.',true);},topRow,'btn-secondary');

      const servings=(account.meters.chai||0)+(account.meters.noodles||0);
      node('p',`Warmth & Snack Meter: Chai ${account.meters.chai} · Noodles ${account.meters.noodles} (${servings}/5 before quick nap)${account.lockEnd>Date.now()?' · Rest cooldown active':''}`,statusCard);
      const bar=node('div','',statusCard,'meter-bar');
      const fill=node('div','',bar,'meter-fill');
      fill.style.width=`${Math.min(100,servings*20)}%`;

      const menuGrid=node('div','',section,'card-grid two');
      menuGrid.style.marginTop='12px';
      const items=[
        ['chai',10,'Hot masala kulhad chai. Gives a sipping animation.'],
        ['noodles',15,'Steaming canteen bowl. Great between lectures.'],
        ['umbrella',90,'Wearable monsoon umbrella charm keepsake.']
      ];
      for(const [item,price,desc] of items){
        const card=node('div','',menuGrid,'ui-card');
        node('h3',`${item[0].toUpperCase()+item.slice(1)} · ${price} Machaas`,card);
        node('p',`${desc} (Owned: ${account.inventory[item]})`,card);
        const row=node('div','',card,'row-actions');
        act('Buy',()=>purchasePrompt('purchase',item),row,'btn-primary');
        if(item!=='umbrella')act('Enjoy',()=>purchasePrompt('use',item),row,'btn-secondary');
      }

      const ledgerCard=node('div','',section,'ui-card');
      ledgerCard.style.marginTop='12px';
      node('h3','Recent transactions',ledgerCard);
      for(const entry of account.ledger.slice(-6).reverse())node('p',`${entry.amount>0?'+':''}${entry.amount} Machaas · ${entry.reason}`,ledgerCard);

    }else if(tab==='Inventory'){
      const card=node('div','',section,'ui-card');
      node('h3','Your plaza inventory',card);
      node('p','Items you collect stay with your character. Choose what to carry before heading into the monsoon.',card);
      for(const item of ['chai','noodles','umbrella']){
        const count=account.inventory?.[item]||0,row=node('div','',card,'row-actions');
        node('p',`${item[0].toUpperCase()+item.slice(1)} · ${count} owned${item==='umbrella'&&account.equipped==='umbrella'?' · equipped':''}`,row);
        if(item==='umbrella'&&count)act(account.equipped==='umbrella'?'Unequip':'Equip',async()=>{await api({type:'equip',item:account.equipped==='umbrella'?'none':'umbrella'});await show('Inventory');},row,'btn-secondary');
        if(item!=='umbrella'&&count)act(owner?'Use now':'Use at canteen',()=>owner?purchasePrompt('use',item):openTab('Canteen'),row,'btn-secondary');
      }
      act('Visit canteen shop',()=>openTab('Canteen'),card,'btn-primary');

    }else if(tab==='Settings'){
      let cur=loadSettings();
      const applyAndSave=()=>{
        saveSettings(cur);
        onSettingsChange?.(cur);
      };

      const gfx=node('div','',section,'ui-card');
      node('h3','Graphics & Performance (FPS)',gfx);
      node('p','Lower presets boost FPS on low-end laptops and phones without restarting.',gfx);

      const qLabel=node('label','Graphics quality preset',gfx,'field');
      const qSel=document.createElement('select');
      for(const [val,lbl] of [['auto','Auto (Adapts to device & FPS)'],['low','Low (Best FPS / Battery / Phones)'],['balanced','Balanced (Crisp & fast)'],['high','High (Full shadows & effects)']]){
        const o=document.createElement('option');o.value=val;o.textContent=lbl;qSel.append(o);
      }
      qSel.value=cur.quality;
      qSel.onchange=()=>{cur={...cur,quality:qSel.value};applyAndSave();showToast('Graphics preset: '+qSel.value);};
      qLabel.append(qSel);

      const rLabel=node('label','Resolution scale',gfx,'field');
      const rSel=document.createElement('select');
      for(const [val,lbl] of [['auto','Auto'],['0.75','0.75x (Fastest on weak GPUs)'],['1','1.0x (Native)'],['1.25','1.25x (Sharpest)']]){
        const o=document.createElement('option');o.value=val;o.textContent=lbl;rSel.append(o);
      }
      rSel.value=String(cur.resScale);
      rSel.onchange=()=>{cur={...cur,resScale:rSel.value};applyAndSave();showToast('Resolution scale updated');};
      rLabel.append(rSel);

      for(const [key,labelText] of [
        ['showFps','Show live FPS counter in HUD'],
        ['shadows','Enable sun shadows (applies on High preset)'],
        ['reducedMotion','Reduce camera sway & steam animations']
      ]){
        const row=node('label','',gfx,'check-row');
        const cb=document.createElement('input');cb.type='checkbox';cb.checked=!!cur[key];
        cb.onchange=()=>{cur={...cur,[key]:cb.checked};applyAndSave();};
        row.append(cb,document.createTextNode(labelText));
      }

      const cam=node('div','',section,'ui-card');
      cam.style.marginTop='12px';
      node('h3','Camera & Interface',cam);

      const sensRow=node('div','',cam,'range-row');
      const sensText=node('span',`Look sensitivity (${Number(cur.sensitivity).toFixed(1)}x)`,sensRow);
      const sensInput=document.createElement('input');
      sensInput.type='range';sensInput.min='0.4';sensInput.max='2.0';sensInput.step='0.1';sensInput.value=String(cur.sensitivity);
      sensInput.oninput=()=>{cur={...cur,sensitivity:Number(sensInput.value)};sensText.textContent=`Look sensitivity (${cur.sensitivity.toFixed(1)}x)`;applyAndSave();};
      sensRow.append(sensInput);

      const fovRow=node('div','',cam,'range-row');
      const fovText=node('span',`Field of view (${cur.fov}°)`,fovRow);
      const fovInput=document.createElement('input');
      fovInput.type='range';fovInput.min='48';fovInput.max='78';fovInput.step='1';fovInput.value=String(cur.fov);
      fovInput.oninput=()=>{cur={...cur,fov:Number(fovInput.value)};fovText.textContent=`Field of view (${cur.fov}°)`;applyAndSave();};
      fovRow.append(fovInput);

      for(const [key,labelText] of [
        ['invertY','Invert vertical camera look'],
        ['showHints','Show keyboard shortcut badges on buttons']
      ]){
        const row=node('label','',cam,'check-row');
        const cb=document.createElement('input');cb.type='checkbox';cb.checked=!!cur[key];
        cb.onchange=()=>{cur={...cur,[key]:cb.checked};applyAndSave();};
        row.append(cb,document.createTextNode(labelText));
      }

      const resetRow=node('div','',cam,'row-actions');
      act('Reset settings to defaults',async()=>{
        cur={...DEFAULT_SETTINGS};
        applyAndSave();
        await show('Settings');
        setMsg('Settings restored to recommended defaults.',true);
      },resetRow,'btn-secondary');

      const rules=node('div','',section,'ui-card');rules.style.marginTop='12px';
      node('h3','Community rules & privacy',rules);
      node('p','Respect other players. Block or report a player if someone makes the plaza uncomfortable.',rules);
      node('p','Profiles, relationships, reports, inventory, and Machaas transactions are stored locally for this pilot.',rules);
      const modDetails=document.createElement('details');modDetails.style.marginTop='10px';rules.append(modDetails);
      const modSummary=document.createElement('summary');modSummary.textContent='Local support access';modDetails.append(modSummary);
      act('Open support tools',()=>openTab('Moderator'),modDetails,'btn-secondary');

      const sc=node('div','',section,'ui-card');
      sc.id='shortcuts-section';
      sc.style.marginTop='12px';
      node('h3','Keyboard shortcuts',sc);
      const grid=node('div','',sc,'shortcut-grid');
      for(const [desc,keyLabel] of [
        ['Walk / Strafe','W A S D / Arrows'],
        ['Sprint','Shift'],
        ['Jump','Space'],
        ['Sit / Stand / Board Buggy','E'],
        ['Campus Map (Blocks 1–22)','N'],
        ['MIT Buggy Express','V'],
        ['Open Canteen shop','C'],
        ['Open Menu / Profile','M'],
        ['Open People & Friends','F'],
        ['Open Party rooms','P'],
        ['Open Settings','O or ,'],
        ['Shortcuts help','H or ?'],
        ['Switch open tabs','1 – 7'],
        ['Close menu / unlock cursor','Esc']
      ]){
        const item=node('div','',grid,'shortcut-item');
        node('span',desc,item);
        const k=document.createElement('kbd');k.textContent=keyLabel;item.append(k);
      }

    }else if(tab==='Moderator'){
      const card=node('div','',section,'ui-card');
      node('h3','Moderator controls',card);
      node('p','Enter the moderator key printed in the server terminal.',card);
      const keyLabel=node('label','Moderator key',card,'field');
      const key=document.createElement('input');key.type='password';key.placeholder='Moderator key';keyLabel.append(key);
      const reports=node('div','',card);
      const row1=node('div','',card,'row-actions');
      act('Load reports',async()=>{
        const all=await api({type:'reports'},key.value,'/admin');
        reports.replaceChildren();
        for(const r of all){
          const item=node('div','',reports,'ui-card');
          item.style.marginTop='8px';
          node('p',`Student ${r.reporter} reported ${r.target}: ${r.reason} (${r.status})`,item);
          act('Resolve',async()=>{await api({type:'resolve',id:r.id},key.value,'/admin');item.remove();},item,'btn-secondary');
        }
      },row1,'btn-primary');

      const targetLabel=node('label','Target account ID',card,'field');
      const target=document.createElement('input');target.type='number';target.min=1;target.placeholder='Account ID';targetLabel.append(target);
      const row2=node('div','',card,'row-actions');
      for(const type of ['suspend','restore'])act(type,async()=>{await api({type,target:Number(target.value)},key.value,'/admin');setMsg('Account updated.',true);},row2,'btn-secondary');
      act('Pause pilot',async()=>{await api({type:'toggle',open:false},key.value,'/admin');setMsg('Pilot paused.',true);},row2,'btn-danger');
      act('Reopen pilot',async()=>{await api({type:'toggle',open:true},key.value,'/admin');setMsg('Pilot open.',true);},row2,'btn-primary');

    }else{
      const card=node('div','',section,'ui-card');
      node('h3','Campus rules & privacy',card);
      node('p','Respect other students. Harassment and impersonation are not allowed.',card);
      node('p','Profiles, relationships, reports, inventory, and Machaas transactions are stored locally in data/pilot.sqlite.',card);
      node('p','Use the People menu [F] anytime to block a student or file a report for the local moderator.',card);
    }
  }

  for(const [tab,num] of TABS){
    const b=document.createElement('button');
    b.type='button';b.className='tab-btn';b.dataset.tab=tab;
    b.setAttribute('aria-label',tab);
    b.innerHTML=`${tab} <kbd class="kbd-badge" aria-hidden="true">${num}</kbd>`;
    b.onclick=()=>openTab(tab);
    nav.append(b);
  }

  menuBtn.onclick=()=>openTab(TABS[0][0]);
  shop.onclick=()=>openTab('Canteen');
  partyBtn.onclick=()=>openTab('Party');
  peopleBtn.onclick=()=>openTab('People');
  settingsBtn.onclick=()=>openTab('Settings');
  helpBtn.onclick=()=>openTab('Settings','#shortcuts-section');
  dialog.querySelector('.close-btn').onclick=()=>dialog.close();
  dialog.onclose=()=>{confirmOpen=false;onPause(false);};

  // Comprehensive global keyboard shortcuts for every menu/tab button & quick confirmation.
  addEventListener('keydown',e=>{
    if(e.ctrlKey||e.metaKey||e.altKey)return;
    const el=e.target;
    if(el&&(el.tagName==='INPUT'||el.tagName==='TEXTAREA'||el.tagName==='SELECT'||el.isContentEditable))return;
    if(document.querySelector('dialog[aria-label="Sign in with MIT College ID"]'))return;

    if(dialog.open&&confirmOpen&&e.code==='Enter'){
      const btn=document.querySelector('#confirm-action-btn');
      if(btn&&document.activeElement?.tagName!=='BUTTON'){e.preventDefault();btn.click();return;}
    }

    const shortcutMap={
      KeyM:TABS[0][0],
      KeyC:'Canteen',
      KeyP:'Party',
      KeyF:'People',
      KeyO:'Settings',
      Comma:'Settings',
    };
    if(shortcutMap[e.code]){
      e.preventDefault();
      toggleTab(shortcutMap[e.code]);
      return;
    }
    if(e.code==='KeyH'||e.key==='?'){
      e.preventDefault();
      if(dialog.open&&activeTab==='Settings')dialog.close();
      else openTab('Settings','#shortcuts-section');
      return;
    }
    if((dialog.open||owner&&e.code==='Digit7')&&/^Digit[1-7]$/.test(e.code)){
      const tab=TABS.find(([,num])=>num===e.code.slice(5));
      if(tab){e.preventDefault();openTab(tab[0]);}
    }
  });

  window.openPlazaPlayer=async id=>{
    inspectTargetId=id;
    await openTab('People',`#player-card-${id}`);
  };

  // Hold-to-select radial inventory & emote wheel (GTA / RDR / Fortnite style).
  const wheelEl=document.querySelector('#radial-wheel');
  const wheelSvg=document.querySelector('#wheel-svg');
  const wheelTitle=document.querySelector('#wheel-title');
  const wheelHint=document.querySelector('#wheel-hint');
  const wheelBtn=document.querySelector('#wheel-button');
  let wheelOpen=false,wheelIndex=-1,wheelHoldKey=false,wheelHoldPtr=false;

  const WHEEL_ITEMS=[
    {id:'chai',label:'Chai',sub:'Use / shop',run:async()=>{
      if((owner||state.nearShop)&&account?.inventory?.chai){
        try{await api({type:'use',item:'chai'});showToast('Sipping hot cutting chai!');return;}catch{}
      }
      await openTab('Canteen');
    }},
    {id:'noodles',label:'Noodles',sub:'Use / shop',run:async()=>{
      if((owner||state.nearShop)&&account?.inventory?.noodles){
        try{await api({type:'use',item:'noodles'});showToast('Eating hot noodles!');return;}catch{}
      }
      await openTab('Canteen');
    }},
    {id:'umbrella',label:'Umbrella',sub:'Charm',run:async()=>{
      try{
        await refresh();
        if(account?.inventory?.umbrella){
          const next=account.equipped==='umbrella'?'none':'umbrella';
          await api({type:'equip',item:next});
          showToast(next==='umbrella'?'Umbrella equipped!':'Umbrella stowed.');
        }else{await openTab('Canteen');}
      }catch{await openTab('Backpack');}
    }},
    {id:'emote',label:'Shout!',sub:'Manipal [G]',run:()=>{window.triggerPlazaEmote?.();}},
    {id:'action',label:'Meet / Sit',sub:'Context [E]',run:()=>{document.querySelector('#action')?.click();}},
    {id:'bag',label:'Backpack',sub:'All items',run:async()=>{await openTab('Backpack');}}
  ];

  function wheelSubText(item){
    if(!account?.inventory)return item.sub;
    if(item.id==='chai')return `${account.inventory.chai||0} owned`;
    if(item.id==='noodles')return `${account.inventory.noodles||0} owned`;
    if(item.id==='umbrella')return account.inventory.umbrella?(account.equipped==='umbrella'?'Equipped':'Tap equip'):'Canteen';
    return item.sub;
  }

  function renderWheel(){
    if(!wheelSvg)return;
    const cx=160,cy=160,outer=148,inner=60,count=WHEEL_ITEMS.length,step=(Math.PI*2)/count;
    const svgNS='http://www.w3.org/2000/svg';
    wheelSvg.innerHTML='';
    WHEEL_ITEMS.forEach((item,i)=>{
      const a0=-Math.PI/2+i*step-step/2+0.025;
      const a1=-Math.PI/2+i*step+step/2-0.025;
      const mid=(a0+a1)/2;
      const x1=cx+Math.cos(a0)*outer,y1=cy+Math.sin(a0)*outer;
      const x2=cx+Math.cos(a1)*outer,y2=cy+Math.sin(a1)*outer;
      const x3=cx+Math.cos(a1)*inner,y3=cy+Math.sin(a1)*inner;
      const x4=cx+Math.cos(a0)*inner,y4=cy+Math.sin(a0)*inner;
      const path=document.createElementNS(svgNS,'path');
      path.setAttribute('d',`M ${x1} ${y1} A ${outer} ${outer} 0 0 1 ${x2} ${y2} L ${x3} ${y3} A ${inner} ${inner} 0 0 0 ${x4} ${y4} Z`);
      path.setAttribute('class',i===wheelIndex?'wheel-slice active':'wheel-slice');
      wheelSvg.append(path);
      const tx=cx+Math.cos(mid)*106,ty=cy+Math.sin(mid)*106;
      const t1=document.createElementNS(svgNS,'text');
      t1.setAttribute('x',String(tx));t1.setAttribute('y',String(ty-7));
      t1.setAttribute('class',i===wheelIndex?'wheel-label active':'wheel-label');
      t1.textContent=item.label;
      const t2=document.createElementNS(svgNS,'text');
      t2.setAttribute('x',String(tx));t2.setAttribute('y',String(ty+10));
      t2.setAttribute('class',i===wheelIndex?'wheel-sub active':'wheel-sub');
      t2.textContent=wheelSubText(item);
      wheelSvg.append(t1,t2);
    });
    if(wheelTitle&&wheelHint){
      if(wheelIndex>=0){
        wheelTitle.textContent=WHEEL_ITEMS[wheelIndex].label;
        wheelHint.textContent=wheelSubText(WHEEL_ITEMS[wheelIndex]);
      }else{
        wheelTitle.textContent='Hold & aim';
        wheelHint.textContent='Release to pick';
      }
    }
  }

  function updateWheelFromPoint(clientX,clientY){
    if(!wheelEl)return;
    const r=wheelEl.getBoundingClientRect();
    const dx=clientX-(r.left+r.width/2);
    const dy=clientY-(r.top+r.height/2);
    const dist=Math.hypot(dx,dy);
    const nextIdx=dist<48?-1:((Math.round((Math.atan2(dy,dx)+Math.PI/2)/((Math.PI*2)/WHEEL_ITEMS.length))%WHEEL_ITEMS.length)+WHEEL_ITEMS.length)%WHEEL_ITEMS.length;
    if(nextIdx!==wheelIndex){wheelIndex=nextIdx;renderWheel();}
  }

  function openWheel(){
    if(!wheelEl||dialog.open||wheelOpen)return;
    wheelOpen=true;wheelIndex=-1;
    renderWheel();
    wheelEl.classList.add('open');
    onPause(true);
    refresh().then(()=>{if(wheelOpen)renderWheel();}).catch(()=>{});
  }

  function closeWheel(commit){
    if(!wheelOpen)return;
    const chosen=commit&&wheelIndex>=0?WHEEL_ITEMS[wheelIndex]:null;
    wheelOpen=false;wheelHoldKey=false;wheelHoldPtr=false;wheelIndex=-1;
    wheelEl?.classList.remove('open');
    onPause(false);
    if(chosen)Promise.resolve(chosen.run()).catch(()=>{});
  }

  if(wheelEl){
    addEventListener('pointermove',e=>{if(wheelOpen)updateWheelFromPoint(e.clientX,e.clientY);});
    addEventListener('pointerup',()=>{if(wheelOpen&&wheelHoldPtr)closeWheel(true);});
    addEventListener('pointercancel',()=>{if(wheelOpen&&wheelHoldPtr)closeWheel(false);});
    wheelBtn?.addEventListener('pointerdown',e=>{
      e.preventDefault();
      wheelHoldPtr=true;
      openWheel();
    });
    addEventListener('keydown',e=>{
      if(e.ctrlKey||e.metaKey||e.altKey)return;
      const el=e.target;
      if(el&&(el.tagName==='INPUT'||el.tagName==='TEXTAREA'||el.tagName==='SELECT'||el.isContentEditable))return;
      if(e.code==='KeyQ'&&!e.repeat){
        e.preventDefault();
        wheelHoldKey=true;
        openWheel();
      }else if(wheelOpen&&e.code==='Escape'){
        e.preventDefault();
        closeWheel(false);
      }
    });
    addEventListener('keyup',e=>{
      if(e.code==='KeyQ'&&wheelHoldKey)closeWheel(true);
    });
  }

  return next=>{
    const changed=next.nearShop!==state.nearShop||next.shopDistance!==state.shopDistance;
    state=next;
    if(changed)shop.innerHTML=(next.nearShop?'At Canteen ':'Canteen · '+next.shopDistance+' m ')+'<kbd class="kbd-badge" aria-hidden="true">C</kbd>';
  };
}
