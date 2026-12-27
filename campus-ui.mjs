// Interactive MIT Manipal Campus Map, Live Radar Mini-Map, and Buggy Transit UI.
import {walls} from './public/models/campus/ground.mjs';
import {streets} from './public/models/campus/streets.mjs';
import {CAMPUS_LANDMARKS, BUGGY_STOPS, BUGGY_COUNT, campusToWorld, worldToCampus, SPORTS_PARK_BOUNDS, COURTS, CUSTOM_BUILDINGS} from './campus-data.mjs';
import {BUGGY_WORLD_POINTS, getBuggySchedule, sampleBuggy} from './buggy.mjs';

function drawSport(ctx,x,y,s,area){
  ctx.save();
  ctx.translate(x,y);
  ctx.scale(s,s);
  ctx.fillStyle='#225641';
  ctx.fillRect(-area.w/2,-area.d/2,area.w,area.d);
  if(area===COURTS){
    ctx.fillStyle='#c4baac';
    for(const u of [-10,10])ctx.fillRect(u-8,-15,16,30);
  }else{
    ctx.fillStyle='#2064b0';
    ctx.fillRect(-75,-86,60,98);
    ctx.beginPath();
    ctx.roundRect(-6,-86,88,172,44);
    ctx.lineWidth=10;
    ctx.strokeStyle='#c95b4c';
    ctx.stroke();
  }
  ctx.restore();
}

const CAT_COLORS = {
  hub: '#f4b844',
  academic: '#5ec0f2',
  hostel: '#f1e7d5',
  mess: '#ff8a4c',
  sports: '#57e396',
  shop: '#4ee0d2'
};

const CAT_LABELS = [
  ['all', 'All'],
  ['hostel', 'Hostels'],
  ['academic', 'Academics'],
  ['mess', 'Messes'],
  ['sports', 'Sports'],
  ['shop', 'Shops']
];

export function createCampusUI({
  getPlayer,
  getPeers,
  getServerTimeSec,
  onSetWaypoint,
  onBoardBuggy,
  onAlightBuggy,
  onGoStop,
  onVisit,
  onPause
}) {
  // Campus bounding box for map projection (in campus east/north metres).
  const BOUNDS = { minE: -205, maxE: 465, minN: -645, maxN: 755 };
  const mapSpanE = BOUNDS.maxE - BOUNDS.minE;
  const mapSpanN = BOUNDS.maxN - BOUNDS.minN;

  let activeWaypoint = null;
  let selectedId = 'sp';
  let activeCat = 'all';

  // --- 1. Live Corner Mini-Map ---
  const miniBtn = document.createElement('button');
  miniBtn.id = 'mini-map-btn';
  miniBtn.type = 'button';
  miniBtn.setAttribute('aria-label', 'Open Campus Map');
  miniBtn.innerHTML = '<canvas id="mini-map" width="164" height="164"></canvas><span class="mini-label">Map <kbd class="kbd-badge" aria-hidden="true">N</kbd></span>';
  document.body.append(miniBtn);
  const miniCanvas = miniBtn.querySelector('canvas');
  const miniCtx = miniCanvas.getContext('2d');

  // --- 2. Live Buggy Ride HUD Capsule ---
  const rideHud = document.createElement('div');
  rideHud.id = 'buggy-hud';
  rideHud.hidden = true;
  rideHud.innerHTML = `
    <div class="ride-info">
      <strong id="ride-title">MIT Buggy Express</strong>
      <span id="ride-meta">0 km/h · Next: Student Plaza</span>
    </div>

    <button type="button" id="ride-alight" class="btn-primary">Hop off <kbd class="kbd-badge" aria-hidden="true">E</kbd></button>
  `;
  document.body.append(rideHud);
  rideHud.querySelector('#ride-alight').onclick = () => onAlightBuggy();

  // --- 3. Interactive Full Campus Map Modal ([N]) ---
  const mapDlg = document.createElement('dialog');
  mapDlg.id = 'campus-map-dialog';
  mapDlg.setAttribute('aria-label', 'MIT Manipal Campus Map');
  mapDlg.innerHTML = `
    <div class="dlg-shell">
      <div class="dlg-head">
        <div>
          <h2>Campus map</h2>
          <p class="dlg-sub">Choose a destination or tap a marker.</p>
        </div>
        <div class="dlg-head-right">
          <button type="button" class="close-btn" id="map-close">Close <kbd class="kbd-badge" aria-hidden="true">Esc</kbd></button>
        </div>
      </div>
      <div class="map-layout">
        <div class="map-canvas-wrap">
          <canvas id="big-campus-map" width="540" height="640"></canvas>
          <div class="map-legend">
            <span><i style="background:${CAT_COLORS.hub}"></i>SP</span>
            <span><i style="background:${CAT_COLORS.academic}"></i>AB1–5</span>
            <span><i style="background:${CAT_COLORS.hostel}"></i>Hostels</span>
            <span><i style="background:${CAT_COLORS.mess}"></i>Messes</span>
            <span><i style="background:${CAT_COLORS.sports}"></i>Sports</span>
            <span><i style="background:${CAT_COLORS.shop}"></i>Shops</span>
            <span><i style="background:#38d1c2"></i>Buggy</span>
          </div>
        </div>
        <div class="map-side">
          <input id="map-search" type="search" placeholder="Search blocks, shops or messes" aria-label="Search campus" autocomplete="off">
          <div class="map-cats"></div>
          <div class="ui-card" id="map-detail"></div>
          <div class="map-list"></div>
        </div>
      </div>
    </div>`;
  document.body.append(mapDlg);

  const bigCanvas = mapDlg.querySelector('#big-campus-map');
  const bigCtx = bigCanvas.getContext('2d');
  const mapCats = mapDlg.querySelector('.map-cats');
  const mapDetail = mapDlg.querySelector('#map-detail');
  const labelHits=[];
  const mapList = mapDlg.querySelector('.map-list');

  const search=mapDlg.querySelector('#map-search');
  const normalise=s=>s.toLowerCase().replace(/[^a-z0-9]/g,'');
  const matches=lm=>(activeCat==='all'||lm.cat===activeCat)&&normalise(lm.name+' '+lm.short).includes(normalise(search.value));
  function filterMap(){
    const first=CAMPUS_LANDMARKS.find(matches);
    if(first)selectedId=first.id;
    mapDetail.hidden=!first;
    renderList();renderDetail();drawBigMap();
  }
  search.oninput=filterMap;

  // --- 4. Buggy Transit Sheet ([V]) ---
  const buggyDlg = document.createElement('dialog');
  buggyDlg.id = 'buggy-dialog';
  buggyDlg.setAttribute('aria-label', 'MIT Buggy Express');
  buggyDlg.innerHTML = `
    <div class="dlg-shell">
      <div class="dlg-head">
        <div>
          <h2>MIT Buggy Express</h2>
          <p class="dlg-sub">Eight stops · Four buggies · Six seats per ride</p>
        </div>
        <div class="dlg-head-right">
          <button type="button" class="close-btn" id="buggy-close">Close <kbd class="kbd-badge" aria-hidden="true">Esc</kbd></button>
        </div>
      </div>
      <div class="dlg-body" id="buggy-body"></div>
    </div>`;
  document.body.append(buggyDlg);
  const buggyBody = buggyDlg.querySelector('#buggy-body');

  function proj(east, north, w, h) {
    const pad = 26;
    const sx = (w - pad * 2) / mapSpanE;
    const sy = (h - pad * 2) / mapSpanN;
    const s = Math.min(sx, sy);
    const ox = (w - mapSpanE * s) / 2;
    const oy = (h - mapSpanN * s) / 2;
    return [ox + (east - BOUNDS.minE) * s, oy + (BOUNDS.maxN - north) * s, s];
  }

  function nearestStopFor(lm) {
    let best = BUGGY_STOPS[0];
    let bestD = Infinity;
    for (const st of BUGGY_STOPS) {
      const d = Math.hypot(lm.x - st.x, lm.y - st.y);
      if (d < bestD) { bestD = d; best = st; }
    }
    return best;
  }

  function renderDetail() {
    const lm = CAMPUS_LANDMARKS.find(l => l.id === selectedId) || CAMPUS_LANDMARKS[0];
    const p = getPlayer();
    const dist = p ? Math.round(Math.hypot(worldToCampus(p.x, p.z).east - lm.x, worldToCampus(p.x, p.z).north - lm.y)) : 0;
    const nearSt = nearestStopFor(lm);
    const isWp = activeWaypoint?.id === lm.id;
    mapDetail.innerHTML = '';
    const h = document.createElement('h3');
    h.textContent = lm.name;
    const badge = document.createElement('span');
    badge.className = 'badge-verified';
    badge.style.background = CAT_COLORS[lm.cat] || '#ddd';
    badge.style.color = '#12222d';
    badge.textContent = `${dist} m`;
    h.append(badge);
    const desc = document.createElement('p');
    desc.textContent = lm.desc;
    const row = document.createElement('div');
    row.className = 'row-actions';
    const wpBtn = document.createElement('button');
    wpBtn.type = 'button';
    wpBtn.className = 'btn-primary';
    wpBtn.textContent = isWp ? 'Clear pin' : 'Pin on map';
    wpBtn.onclick = () => {
      activeWaypoint = isWp ? null : lm;
      onSetWaypoint(activeWaypoint);
      renderDetail();drawBigMap();
    };
    const goBtn = document.createElement('button');
    goBtn.type = 'button';
    goBtn.className = 'btn-secondary';
    goBtn.textContent = `Travel to ${nearSt.name}`;
    goBtn.onclick = () => {
      onGoStop(nearSt.id);
      activeWaypoint = lm;
      onSetWaypoint(lm);
      mapDlg.close();
    };
    row.append(wpBtn, goBtn);
    if(onVisit){
      const visit=document.createElement('button');
      visit.className='btn-secondary';
      visit.textContent='Teleport here';
      visit.onclick=()=>{mapDlg.close();onVisit(lm.id);};
      row.append(visit);
    }
    mapDetail.append(h, desc, row);
  }

  function renderList() {
    mapList.innerHTML = '';
    const items=CAMPUS_LANDMARKS.filter(matches);
    if(!items.length)mapList.textContent='No matches. Try another name or category.';
    for (const lm of items) {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'map-item' + (lm.id === selectedId ? ' active' : '');
      btn.innerHTML = `<i style="background:${CAT_COLORS[lm.cat]}"></i><span>${lm.name}</span>`;
      btn.onclick = () => { selectedId = lm.id; renderDetail(); renderList(); drawBigMap(); };
      mapList.append(btn);
    }
  }

  for (const [cat, label] of CAT_LABELS) {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'tab-btn' + (cat === activeCat ? ' active' : '');
    b.textContent = label;
    b.onclick = () => {
      activeCat = cat;
      for (const ch of mapCats.children) ch.classList.toggle('active', ch === b);
      search.value="";filterMap();
    };
    mapCats.append(b);
  }

  bigCanvas.addEventListener('click', e => {
    const rect = bigCanvas.getBoundingClientRect();
    const mx = (e.clientX - rect.left) * (bigCanvas.width / rect.width);
    const my = (e.clientY - rect.top) * (bigCanvas.height / rect.height);
    let best = null, bestD = 22;
    for (const lm of CAMPUS_LANDMARKS) {
      if(!matches(lm))continue;
      const [px, py] = proj(lm.x, lm.y, bigCanvas.width, bigCanvas.height);
      const d = Math.hypot(mx - px, my - py);
      if (d < bestD) { bestD = d; best = lm; }
    }
    const label=labelHits.find(l=>mx>=l.x&&mx<=l.x+l.width&&Math.abs(my-l.y)<9);
    if(label)best=label.lm;
    if (best) { selectedId = best.id; renderDetail(); renderList(); drawBigMap(); mapDetail.scrollIntoView({block:"nearest"}); }
  });

  function drawPlan(ctx,project,width){
    ctx.fillStyle='#304753';
    ctx.strokeStyle='#57717b';
    ctx.lineWidth=width;
    function trace(path){
      for(let i=0;i<path.length;i++){
        const [x,y]=project(...path[i]);
        if(i)ctx.lineTo(x,y);else ctx.moveTo(x,y);
      }
    }
    ctx.beginPath();
    for(const ring of walls){trace(ring);ctx.closePath();}
    ctx.fill();
    ctx.beginPath();
    for(const road of streets)trace(road);
    ctx.stroke();
  }

  let cachedKey='',backdrop=document.createElement('canvas');
  function drawBigMap() {
    const w = bigCanvas.width, h = bigCanvas.height;
    const key=[activeCat,selectedId,search.value,activeWaypoint?.id].join('/');
    if(cachedKey!==key){
      cachedKey=key;
      backdrop.width=w;backdrop.height=h;
      drawStaticMap(w,h);
      backdrop.getContext('2d').drawImage(bigCanvas,0,0);
    }else bigCtx.drawImage(backdrop,0,0);
    drawLive(w,h);
  }

  function drawStaticMap(w,h){
    bigCtx.fillStyle = '#0c1d29';
    bigCtx.fillRect(0, 0, w, h);

    // Subtle blueprint grid
    bigCtx.strokeStyle = 'rgba(246,239,226,0.06)';
    bigCtx.lineWidth = 1;
    for (let x = 0; x < w; x += 36) { bigCtx.beginPath(); bigCtx.moveTo(x, 0); bigCtx.lineTo(x, h); bigCtx.stroke(); }
    for (let y = 0; y < h; y += 36) { bigCtx.beginPath(); bigCtx.moveTo(0, y); bigCtx.lineTo(w, y); bigCtx.stroke(); }

    drawPlan(bigCtx,(x,y)=>proj(x,y,w,h),1.45);
    const s=proj(0,0,w,h)[2];
    for(const area of [SPORTS_PARK_BOUNDS,COURTS]){
      const [x,y]=proj(area.x,area.y,w,h);
      drawSport(bigCtx,x,y,s,area);
    }

    // Custom added buildings
    for (const cb of CUSTOM_BUILDINGS) {
      const [bx, by] = proj(cb.x, cb.y, w, h);
      bigCtx.fillStyle = 'rgba(246,239,226,0.22)';
      bigCtx.fillRect(bx - cb.w * s / 2, by - cb.d * s / 2, cb.w * s, cb.d * s);
    }

    // Buggy express route polyline
    bigCtx.strokeStyle = '#38d1c2';
    bigCtx.lineWidth = 3;
    bigCtx.setLineDash([7, 5]);
    bigCtx.beginPath();
    BUGGY_WORLD_POINTS.forEach((pt, i) => {
      const c = worldToCampus(pt.x, pt.z);
      const [rx, ry] = proj(c.east, c.north, w, h);
      if (i === 0) bigCtx.moveTo(rx, ry);
      else bigCtx.lineTo(rx, ry);
    });
    bigCtx.closePath();
    bigCtx.stroke();
    bigCtx.setLineDash([]);

    // Student Plaza circle
    const [cx0, cy0] = proj(0, 0, w, h);
    bigCtx.fillStyle = 'rgba(166,72,51,0.45)';
    bigCtx.strokeStyle = '#f4b844';
    bigCtx.lineWidth = 2;
    bigCtx.beginPath();
    bigCtx.arc(cx0, cy0, Math.max(9, 29 * s), 0, Math.PI * 2);
    bigCtx.fill(); bigCtx.stroke();

    // Landmarks & labels
    labelHits.length=0;
    // Preserve north-to-south order in each column so leaders never cross.
    const layout=new Map();
    for(const left of [true,false]){
      const labels=CAMPUS_LANDMARKS.filter(lm=>matches(lm)&&(lm.id!=='sp-canteen'||search.value)&&(lm.x<100)===left)
        .sort((a,b)=>b.y-a.y);
      const gap=Math.min(18,(h-30)/Math.max(1,labels.length-1));
      let previous=13-gap;
      labels.forEach((lm,i)=>{
        const [,y]=proj(lm.x,lm.y,w,h);
        previous=Math.min(h-14-(labels.length-1-i)*gap,Math.max(y,previous+gap));
        layout.set(lm.id,previous);
      });
    }
    bigCtx.font='bold 14px system-ui,sans-serif';
    bigCtx.textAlign = 'center';
    for (const lm of CAMPUS_LANDMARKS) {
      if (lm.id === 'sp-canteen'&&!search.value) continue;
      const dim=!matches(lm);
      const [lx, ly] = proj(lm.x, lm.y, w, h);
      bigCtx.globalAlpha = dim ? 0.25 : 1;
      const isSel = lm.id === selectedId;
      const isWp = activeWaypoint?.id === lm.id;
      if (isSel || isWp) {
        bigCtx.strokeStyle = isWp ? '#f4b844' : '#ffffff';
        bigCtx.lineWidth = 2.5;
        bigCtx.beginPath(); bigCtx.arc(lx, ly, 10, 0, Math.PI * 2); bigCtx.stroke();
      }
      bigCtx.fillStyle = CAT_COLORS[lm.cat] || '#fff';
      bigCtx.beginPath(); bigCtx.arc(lx, ly, isSel ? 5.5 : 4.2, 0, Math.PI * 2); bigCtx.fill();
      bigCtx.fillStyle = '#fff9eb';
      if(dim)continue;
      const left=lm.x<100;
      const tx=left?112:w-112;
      const ty=layout.get(lm.id);
      const width=bigCtx.measureText(lm.short).width;
      labelHits.push({lm,y:ty,width,x:left?tx-width-5:tx+5});
      bigCtx.strokeStyle='#9abdca88';bigCtx.lineWidth=1;
      bigCtx.beginPath();bigCtx.moveTo(lx,ly);bigCtx.lineTo(tx,ty);bigCtx.stroke();
      bigCtx.fillStyle=isSel?'#ffcd6b':'#edf6f7';
      bigCtx.textAlign=left?'right':'left';
      bigCtx.fillText(lm.short,tx+(left?-5:5),ty+5);

    }
    bigCtx.globalAlpha = 1;

  }
  function drawLive(w,h){
    // Live Buggy positions
    const nowSec = getServerTimeSec();
    for (let i = 0; i < BUGGY_COUNT; i++) {
      const b = sampleBuggy(i, nowSec);
      const c = worldToCampus(b.x, b.z);
      const [bx, by] = proj(c.east, c.north, w, h);
      bigCtx.fillStyle = '#38d1c2';
      bigCtx.strokeStyle = '#0c1d29';
      bigCtx.lineWidth = 2;
      bigCtx.beginPath(); bigCtx.arc(bx, by, 6, 0, Math.PI * 2); bigCtx.fill(); bigCtx.stroke();
    }

    // Peers
    for (const peer of getPeers()) {
      const c = worldToCampus(peer.x, peer.z);
      const [px, py] = proj(c.east, c.north, w, h);
      bigCtx.fillStyle = '#ff92b2';
      bigCtx.beginPath(); bigCtx.arc(px, py, 4, 0, Math.PI * 2); bigCtx.fill();
    }

    // Player live marker
    const me = getPlayer();
    if (me) {
      const c = worldToCampus(me.x, me.z);
      const [px, py] = proj(c.east, c.north, w, h);
      bigCtx.fillStyle = '#f4b844';
      bigCtx.strokeStyle = '#0c1d29';
      bigCtx.lineWidth = 2;
      bigCtx.beginPath(); bigCtx.arc(px, py, 7, 0, Math.PI * 2); bigCtx.fill(); bigCtx.stroke();
    }
  }

  // Retain the map outlines in metre space. Panning then only changes the
  // transform instead of allocating new arrays for every vertex on each tick.
  function traced(paths,closed){
    const path=new Path2D();
    for(const points of paths){
      points.forEach(([x,y],i)=>i?path.lineTo(x,-y):path.moveTo(x,-y));
      if(closed)path.closePath();
    }
    return path;
  }
  const outlines=traced(walls,true),lanes=traced(streets,false);
  const transitPath=traced([BUGGY_WORLD_POINTS.map(pt=>[pt.e,pt.n])],true);
  function drawMiniMap() {
    const w = miniCanvas.width, h = miniCanvas.height;
    const me = getPlayer();
    miniCtx.fillStyle = '#0d202d';
    miniCtx.fillRect(0, 0, w, h);
    if (!me) return;
    const mc = worldToCampus(me.x, me.z);
    const scale = 0.24; // ~340m radius visible
    const toMini = (east, north) => [w / 2 + (east - mc.east) * scale, h / 2 - (north - mc.north) * scale];

    miniCtx.save();
    miniCtx.translate(w/2-mc.east*scale,h/2+mc.north*scale);
    miniCtx.scale(scale,scale);
    miniCtx.fillStyle='#304753';miniCtx.fill(outlines);
    miniCtx.strokeStyle='#57717b';miniCtx.lineWidth=1.35/scale;miniCtx.stroke(lanes);
    miniCtx.strokeStyle='#38d1c2';miniCtx.lineWidth=2/scale;miniCtx.stroke(transitPath);
    miniCtx.restore();
    for(const area of [SPORTS_PARK_BOUNDS,COURTS]){
      const [x,y]=toMini(area.x,area.y);
      drawSport(miniCtx,x,y,scale,area);
    }

    // SP circle
    const [sx, sy] = toMini(0, 0);
    miniCtx.fillStyle = 'rgba(166,72,51,0.7)';
    miniCtx.beginPath(); miniCtx.arc(sx, sy, Math.max(4, 28 * scale), 0, Math.PI * 2); miniCtx.fill();

    // Landmarks
    for (const lm of CAMPUS_LANDMARKS) {
      if (lm.id === 'sp-canteen') continue;
      const [lx, ly] = toMini(lm.x, lm.y);
      if (lx < -10 || lx > w + 10 || ly < -10 || ly > h + 10) continue;
      miniCtx.fillStyle = CAT_COLORS[lm.cat] || '#fff';
      miniCtx.beginPath(); miniCtx.arc(lx, ly, activeWaypoint?.id === lm.id ? 4.5 : 2.6, 0, Math.PI * 2); miniCtx.fill();
    }

    // Live buggies
    const nowSec = getServerTimeSec();
    for (let i = 0; i < BUGGY_COUNT; i++) {
      const b = sampleBuggy(i, nowSec);
      const bc = worldToCampus(b.x, b.z);
      const [bx, by] = toMini(bc.east, bc.north);
      miniCtx.fillStyle = '#38d1c2';
      miniCtx.beginPath(); miniCtx.arc(bx, by, 3.8, 0, Math.PI * 2); miniCtx.fill();
    }

    if(activeWaypoint){
      const dx=activeWaypoint.x-mc.east,dy=mc.north-activeWaypoint.y;
      const d=Math.min(scale,(w/2-10)/Math.max(1,Math.hypot(dx,dy)));
      miniCtx.strokeStyle='#ffd361';miniCtx.lineWidth=3;
      miniCtx.beginPath();miniCtx.arc(w/2+dx*d,h/2+dy*d,6,0,2*Math.PI);miniCtx.stroke();
    }
    // Player dot at center
    miniCtx.fillStyle = '#f4b844';
    miniCtx.strokeStyle = '#0d202d';
    miniCtx.lineWidth = 2;
    miniCtx.beginPath(); miniCtx.arc(w / 2, h / 2, 5, 0, Math.PI * 2); miniCtx.fill(); miniCtx.stroke();
  }

  const stopCards=new Map();
  function renderBuggyPanel() {
    if(!stopCards.size){
      const intro=document.createElement('p');
      intro.textContent='Meet on the ochre strip by the road. Board while the buggy is parked.';
      const grid=document.createElement('div');
      grid.className='card-grid two';
      for(const st of BUGGY_STOPS){
        const card=document.createElement('div');
        card.className='ui-card';
        card.innerHTML=`<h3>${st.name}</h3><p>${st.sub}</p><strong></strong><div class="row-actions"><button type="button" class="btn-secondary">Go to stop</button><button type="button" class="btn-primary" hidden>Board</button></div>`;
        const [go,board]=card.querySelectorAll('button');
        go.onclick=()=>{onGoStop(st.id);buggyDlg.close();};
        board.onclick=()=>{onBoardBuggy(Number(board.dataset.index));buggyDlg.close();};
        stopCards.set(st.id,{eta:card.querySelector('strong'),board});
        grid.append(card);
      }
      buggyBody.append(intro,grid);
    }
    const me=getPlayer();
    for(const st of getBuggySchedule(getServerTimeSec())){
      const {eta,board}=stopCards.get(st.id);
      eta.textContent=st.etaSec?`Next in ${st.etaSec} s`:`Buggy #${st.buggyIndex+1} at stop`;
      board.dataset.index=st.buggyIndex;
      board.hidden=!!st.etaSec||!me||Math.hypot(me.x-st.wx,me.z-st.wz)>7.75||!rideHud.hidden;
    }
  }

  function openMap() {
    document.exitPointerLock?.();
    onPause(true);
    renderDetail();
    renderList();
    drawBigMap();
    if (!mapDlg.open) mapDlg.showModal();
  }
  function openBuggy() {
    document.exitPointerLock?.();
    onPause(true);
    renderBuggyPanel();
    if (!buggyDlg.open) buggyDlg.showModal();
  }

  miniBtn.onclick = openMap;
  mapDlg.querySelector('#map-close').onclick = () => mapDlg.close();
  buggyDlg.querySelector('#buggy-close').onclick = () => buggyDlg.close();
  mapDlg.onclose = () => onPause(false);
  buggyDlg.onclose = () => onPause(false);

  const mapDockBtn = document.querySelector('#map-button');
  const buggyDockBtn = document.querySelector('#buggy-button');
  if (mapDockBtn) mapDockBtn.onclick = openMap;
  if (buggyDockBtn) buggyDockBtn.onclick = openBuggy;

  // Keyboard shortcuts: [N] / [Tab] Map, [V] Buggy Transit Sheet
  addEventListener('keydown', e => {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    const el = e.target;
    if (el && (el.tagName === 'INPUT' || el.tagName === 'TEXTAREA' || el.tagName === 'SELECT' || el.isContentEditable)) return;
    if (e.repeat || (document.querySelector('dialog[open]')&&!mapDlg.open&&!buggyDlg.open))return;
    if (e.code === 'KeyN'&&!buggyDlg.open) {
      e.preventDefault();
      if (mapDlg.open) mapDlg.close(); else openMap();
    } else if (e.code === 'KeyV'&&!mapDlg.open) {
      e.preventDefault();
      if (buggyDlg.open) buggyDlg.close(); else openBuggy();
    }
  });

  let lastRideDraw=0, lastDraw = 0, lastBuggyDraw = 0;
  function tick(now, ridingBuggyState) {
    if (now - lastDraw > 175) {
      lastDraw = now;
      if(!mapDlg.open&&!ridingBuggyState&&!buggyDlg.open)drawMiniMap();
      if (mapDlg.open) drawBigMap();
    }
    if (buggyDlg.open && now - lastBuggyDraw > 1000) {
      lastBuggyDraw = now;
      renderBuggyPanel();
    }
    if (ridingBuggyState && (rideHud.hidden || now-lastRideDraw>200)) {
      rideHud.hidden = false;
      const kmh = Math.round(ridingBuggyState.speedMps * 3.6);
      rideHud.querySelector('#ride-title').textContent = `MIT Buggy #${ridingBuggyState.index + 1}`;
      rideHud.querySelector('#ride-meta').textContent = ridingBuggyState.stopped
        ? `At ${ridingBuggyState.atStop?.name || 'Stop'} · Departing in ${Math.ceil(ridingBuggyState.dwellLeft)}s`
        : `${kmh} km/h · Next: ${ridingBuggyState.nextStop?.name || 'SP'}`;
      lastRideDraw=now;
    } else if(!ridingBuggyState) {
      rideHud.hidden = true;
    }
  }

  return { openMap, openBuggy, tick, isOpen: () => mapDlg.open || buggyDlg.open };
}
