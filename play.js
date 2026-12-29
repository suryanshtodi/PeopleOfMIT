import {loadCampus} from './campus-view.mjs';
import {buildCampusLandmarks} from './campus-landmarks.mjs';
import {createBuggyFleet} from './buggy-view.mjs';
import {createCampusUI} from './campus-ui.mjs';
import {BUGGY_STOP_WORLD,passenger} from './buggy.mjs';
import {nearestLandmark} from './campus-data.mjs';
import {campusHeight} from './campus-surface.mjs';
import {height} from './movement.mjs';
import * as T from 'three';
import {mergeGeometries} from 'three/addons/utils/BufferGeometryUtils.js';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {chooseAccount,createPilotMenu,loadSettings,saveSettings} from './pilot-ui.js';
import {createMonsoonWeather,createSkyDome} from './weather.js';

let menuOpen=false,updateMenu=()=>{},roomEpoch='';
const systemReduced=matchMedia('(prefers-reduced-motion: reduce)').matches;
let settings=loadSettings();
const isLowDevice=matchMedia('(pointer: coarse)').matches||(navigator.hardwareConcurrency&&navigator.hardwareConcurrency<=4)||(navigator.deviceMemory&&navigator.deviceMemory<=4);
let autoQuality=isLowDevice?'low':'balanced';

const status=document.querySelector('#status'),action=document.querySelector('#action'),pad=document.querySelector('#pad');
const fpsBadge=document.querySelector('#fps-badge');
const qualityBadge=document.querySelector('#quality-badge');

const renderer=new T.WebGLRenderer({antialias:!isLowDevice,powerPreference:'high-performance',stencil:false});
renderer.toneMapping=T.ACESFilmicToneMapping;
renderer.toneMappingExposure=1.06;
document.body.append(renderer.domElement);

const scene=new T.Scene();
scene.background=new T.Color(0xaecdd4);
scene.fog=new T.FogExp2(0xaecdd4,0.0046);
const hemi=new T.HemisphereLight(0xf6f7ea,0x856a52,1.95);
scene.add(hemi);
const sun=new T.DirectionalLight(0xffe4be,2.25);
sun.position.set(-22,38,22);
scene.add(sun,sun.target);
const shadowBasis=new T.Quaternion();
const lightOffset=sun.position.clone().multiplyScalar(1.7);

const camera=new T.PerspectiveCamera(settings.fov||55,1,.1,135);

// Dynamic sky dome blending smoothly between golden dry spells and monsoon overcast.
const skyDome=createSkyDome({radius:340});
scene.add(skyDome);

function activeQuality(){return settings.quality==='auto'?autoQuality:settings.quality;}
function applyRendererSettings(){
  const q=activeQuality();
  const baseDpr=q==='low'?1:q==='balanced'?1.25:Math.min(devicePixelRatio,1.75);
  const dpr=settings.resScale==='auto'?(q==='low'&&settings.quality==='auto'?baseDpr*.8:baseDpr):Math.min(devicePixelRatio,Math.max(.65,Number(settings.resScale)||1));
  renderer.setPixelRatio(dpr);
  renderer.setSize(innerWidth,innerHeight);
  camera.aspect=innerWidth/innerHeight;
  camera.fov=T.MathUtils.clamp(Number(settings.fov)||55,48,78);
  camera.far=420;
  camera.updateProjectionMatrix();
  const shadowsOn=settings.shadows&&q==='high';
  renderer.shadowMap.enabled=shadowsOn;
  sun.castShadow=shadowsOn;
  if(shadowsOn&&sun.shadow.mapSize.x!==1024){
    sun.shadow.mapSize.set(1024,1024);
    sun.shadow.camera.left=sun.shadow.camera.bottom=-36;
    sun.shadow.camera.right=sun.shadow.camera.top=36;
    sun.shadow.camera.far=175;
    sun.shadow.camera.updateProjectionMatrix();
    sun.shadow.normalBias=.032;
  }
  if(fpsBadge)fpsBadge.hidden=!settings.showFps;
  if(qualityBadge)qualityBadge.textContent=`${q.toUpperCase()}`;
  document.body.classList.toggle('hide-hints',!settings.showHints);
  weather?.setQualityRatio(q==='low'?0.38:q==='balanced'?0.72:1.0);
}

const weather=createMonsoonWeather(scene,{
  maxDrops:isLowDevice?750:1500,
  maxRipples:isLowDevice?120:230,
  boxWidth:42,
  boxHeight:22,
  courtyardRadius:19.3,
  floorY:0.614,
  shelterOverhangs:true,
  initialTime:26
});
let weatherLabel='Light drizzle';

// Pre-allocated color palette endpoints for zero-GC atmosphere interpolation.
const ATM={
  clearTop:new T.Color(0x4b7796),stormTop:new T.Color(0x2b4052),
  clearMid:new T.Color(0x9dc7d0),stormMid:new T.Color(0x809dab),
  clearHor:new T.Color(0xc2d6d3),stormHor:new T.Color(0x889ca6),
  clearFog:new T.Color(0xaecdd4),stormFog:new T.Color(0x889ca6),
  clearHemiSky:new T.Color(0xf6f7ea),stormHemiSky:new T.Color(0xbcd0da),
  clearHemiGnd:new T.Color(0x856a52),stormHemiGnd:new T.Color(0x534840),
  clearSun:new T.Color(0xffe4be),stormSun:new T.Color(0xcadce6),
  clearRain:new T.Color(0xdaf0f8),stormRain:new T.Color(0xb8d1de)
};

applyRendererSettings();
addEventListener('resize',applyRendererSettings);

const cameraSolids=[];
const plaza=(await new GLTFLoader().loadAsync('/plaza.glb')).scene;
scene.add(plaza);
const campus=await loadCampus(scene);
const landmarks=buildCampusLandmarks(scene);
const rigidCache=new Map(),rigidMaterial=new T.MeshLambertMaterial({vertexColors:true});
function bakeRigid(group,key){
  const parts=group.children.filter(m=>m.isMesh&&!m.isInstancedMesh&&m.material.isMeshLambertMaterial&&!m.material.transparent&&!m.material.map&&!m.userData.animated);
  if(parts.length<2)return;
  if(!rigidCache.has(key)){
    const pieces=parts.map(m=>{
      m.updateMatrix();
      const g=m.geometry.clone().applyMatrix4(m.matrix);
      g.deleteAttribute('uv');
      const colors=new T.BufferAttribute(new Float32Array(g.attributes.position.count*3),3);
      const {r,g:green,b}=m.material.color;
      for(let i=0;i<colors.count;i++)colors.setXYZ(i,r,green,b);
      g.setAttribute('color',colors);
      return g;
    });
    const geometry=mergeGeometries(pieces);
    if(!geometry)return;
    rigidCache.set(key,geometry);
  }
  group.remove(...parts);
  group.add(new T.Mesh(rigidCache.get(key),rigidMaterial));
}
const buggies=createBuggyFleet(scene,bakeRigid);
let ridingBuggyId=-1,nearbyBuggy=null,nextBoardCheck=0;
let campusUI=null;
const isAnyDialogOpen=()=>Boolean(document.querySelector('dialog[open]'));

// Styled Canteen Approach Ring + Mounted Fascia Signboard + Menu Chalkboard (shop itself is modeled in GLB).
const canteenRing=new T.Mesh(
  new T.RingGeometry(1.02,1.24,32),
  new T.MeshBasicMaterial({color:0xf8b944,side:T.DoubleSide,transparent:true,opacity:.78})
);
canteenRing.rotation.x=-Math.PI/2;
canteenRing.position.set(24.05*Math.cos(223*Math.PI/180),1.255,24.05*Math.sin(223*Math.PI/180));
scene.add(canteenRing);

function makeSign(lines,bg='#2b201b',fg='#fff5dc',accent='#f8b944',w=512,h=128){
  const canvas=document.createElement('canvas');canvas.width=w;canvas.height=h;
  const ctx=canvas.getContext('2d');
  ctx.fillStyle=bg;ctx.fillRect(0,0,w,h);
  ctx.strokeStyle=accent;ctx.lineWidth=6;ctx.strokeRect(6,6,w-12,h-12);
  ctx.fillStyle=fg;ctx.textAlign='center';
  if(lines.length===1){
    ctx.font='700 36px system-ui,sans-serif';
    ctx.fillText(lines[0],w/2,h/2+12);
  }else{
    ctx.font='700 30px system-ui,sans-serif';ctx.fillStyle=accent;ctx.fillText(lines[0],w/2,48);
    ctx.font='600 24px system-ui,sans-serif';ctx.fillStyle=fg;ctx.fillText(lines[1],w/2,92);
  }
  const map=new T.CanvasTexture(canvas);
  map.generateMipmaps=false;map.minFilter=T.LinearFilter;
  return new T.MeshBasicMaterial({map});
}
const fascia=new T.Mesh(new T.PlaneGeometry(3.05,.46),makeSign(['MIT CANTEEN · CHAI & NOODLES']));
fascia.position.set(23.42*Math.cos(223*Math.PI/180),3.93,23.42*Math.sin(223*Math.PI/180));
fascia.lookAt(0,3.93,0);
scene.add(fascia);

const menuBoard=new T.Mesh(new T.PlaneGeometry(1.45,.72),makeSign(['FRESH COUNTER','Chai 10 · Noodles 15 · Umbrella 90'],'#1f2822','#f4eedc','#f4c152',512,256));
menuBoard.position.set(22.9*Math.cos(219.5*Math.PI/180),1.82,22.9*Math.sin(219.5*Math.PI/180));
menuBoard.lookAt(0,1.82,0);
scene.add(menuBoard);

// === Vibrant Student Plaza Decorations & Interactive Campus Stalls ===
const interactiveKiosks=[];
{
  // 1. Warm overhead fairy string lights arcing above the courtyard & seating steps.
  const bulbGeo=new T.SphereGeometry(.09,6,5);
  const bulbColors=[0xffdf8c,0xffae52,0xfff4cf].map(c=>new T.Color(c));
  const arcs=[[20,58,6.6],[60,115,6.8],[192,252,6.8],[260,300,6.6]];
  for(const [aStart,aEnd,topY] of arcs){
    const count=12;
    const lights=new T.InstancedMesh(bulbGeo,new T.MeshBasicMaterial(),count+1);
    scene.add(lights);
    for(let i=0;i<=count;i++){
      const t=i/count;
      const deg=aStart+(aEnd-aStart)*t;
      const rad=deg*Math.PI/180;
      const r=19.8;
      const sag=Math.sin(t*Math.PI)*1.15;
      lights.setMatrixAt(i,new T.Matrix4().makeTranslation(Math.cos(rad)*r,topY-sag,Math.sin(rad)*r));
      lights.setColorAt(i,bulbColors[i%bulbColors.length]);
    }
  }

  // 2. Terracotta planters with coastal greenery & magenta/marigold bougainvillea accents.
  const potGeo=new T.CylinderGeometry(.42,.32,.56,8);
  const potMat=new T.MeshStandardMaterial({color:0xa64b37,roughness:.85});
  const bushGeo=new T.DodecahedronGeometry(.48,0);
  const leafMat=new T.MeshStandardMaterial({color:0x3f7a4d,roughness:.9});
  const bloomMats=[
    new T.MeshStandardMaterial({color:0xe84a7a,roughness:.75}),
    new T.MeshStandardMaterial({color:0xf5a623,roughness:.75})
  ];
  const planterAngles=[4,50,122,184,256,304];
  planterAngles.forEach((deg,idx)=>{
    const rad=deg*Math.PI/180,r=19.2;
    const x=Math.cos(rad)*r,z=Math.sin(rad)*r;
    const group=new T.Group();
    group.position.set(x,.6,z);
    const pot=new T.Mesh(potGeo,potMat);pot.position.y=.28;group.add(pot);
    const bush=new T.Mesh(bushGeo,leafMat);bush.position.y=.76;bush.scale.set(1.05,.92,1.05);group.add(bush);
    const bloom=new T.Mesh(new T.DodecahedronGeometry(.22,0),bloomMats[idx%bloomMats.length]);
    bloom.position.set(.26,.95,.18);group.add(bloom);
    const bloom2=new T.Mesh(new T.DodecahedronGeometry(.18,0),bloomMats[(idx+1)%bloomMats.length]);
    bloom2.position.set(-.22,.88,-.16);group.add(bloom2);
    scene.add(group);
  });

  // 3. Approachable stair-edge accent strips along the circular seating tiers.
  const stripMat=new T.MeshBasicMaterial({color:0xf5b942,side:T.DoubleSide,transparent:true,opacity:.36});
  for(const [startDeg,endDeg] of [[8,48],[258,298]]){
    const arc=(endDeg-startDeg)*Math.PI/180;
    for(let row=0;row<4;row++){
      const r=22.06+row*.65,y=.955+row*.34;
      const ring=new T.Mesh(new T.RingGeometry(r,r+.09,24,1,startDeg*Math.PI/180,arc),stripMat);
      ring.rotation.x=Math.PI/2;
      ring.position.y=y;
      scene.add(ring);
    }
  }

  // 4. Extra interactive campus stalls & notice board around the courtyard perimeter.
  const stallRingGeo=new T.RingGeometry(.92,1.12,28);
  function addKiosk({id,deg,radius=17.4,title,sub,bg,accent,prompt,messages}){
    const rad=deg*Math.PI/180,x=Math.cos(rad)*radius,z=Math.sin(rad)*radius;
    const g=new T.Group();g.position.set(x,.6,z);
    // Wooden counter + colorful awning
    const base=new T.Mesh(new T.BoxGeometry(2.1,1.02,.85),new T.MeshStandardMaterial({color:0x6b432b,roughness:.88}));
    base.position.y=.51;g.add(base);
    const top=new T.Mesh(new T.BoxGeometry(2.26,.09,.98),new T.MeshStandardMaterial({color:0xeee2c9,roughness:.75}));
    top.position.y=1.05;g.add(top);
    for(const px of [-.95,.95]){
      const post=new T.Mesh(new T.CylinderGeometry(.045,.045,2.25,6),new T.MeshStandardMaterial({color:0x422c20,roughness:.85}));
      post.position.set(px,1.12,-.32);g.add(post);
    }
    const awning=new T.Mesh(new T.BoxGeometry(2.45,.12,1.28),new T.MeshStandardMaterial({color:new T.Color(accent),roughness:.7}));
    awning.position.set(0,2.24,.08);awning.rotation.x=.16;g.add(awning);
    const board=new T.Mesh(new T.PlaneGeometry(2.2,.56),makeSign([title,sub],bg,'#fff9eb',accent,512,128));
    board.position.set(0,2.52,.18);g.add(board);
    g.lookAt(0,.6,0);
    scene.add(g);g.updateMatrixWorld(true);cameraSolids.push(base,top,awning,...g.children.filter(m=>m.geometry.type==="CylinderGeometry"));

    const ring=new T.Mesh(stallRingGeo,new T.MeshBasicMaterial({color:new T.Color(accent),side:T.DoubleSide,transparent:true,opacity:.72}));
    ring.rotation.x=-Math.PI/2;
    ring.position.set(Math.cos(rad)*(radius-1.35),.618,Math.sin(rad)*(radius-1.35));
    scene.add(ring);

    interactiveKiosks.push({id,x:Math.cos(rad)*(radius-1.35),z:Math.sin(rad)*(radius-1.35),prompt,messages,idx:0,ring});
  }

  addKiosk({
    id:'kaapi',deg:148,title:'FILTER KAAPI & GOLI BAJE',sub:'Udupi Style · Hot & Frothy',
    bg:'#241b16',accent:'#f5a623',prompt:'Check Kaapi stall [E]',
    messages:[
      'Filter kaapi poured from 2 feet up — aroma unlocked!',
      'Fresh goli baje + coconut chutney just hit the counter.',
      'Warning: “just one quick kaapi” lasts two lectures.'
    ]
  });
  addKiosk({
    id:'xerox',deg:76,title:'XEROX & MAGGI CORNER',sub:'Notes ₹2 · Extra Masala',
    bg:'#172633',accent:'#4ecdc4',prompt:'Check Xerox & Maggi [E]',
    messages:[
      'Lab record spiral-binding queue: 14 people ahead of you.',
      '2-minute Maggi with extra masala — estimated wait 12 mins.',
      'Tip: ask for the previous batch’s solved assignment.'
    ]
  });
  addKiosk({
    id:'notice',deg:332,title:'CAMPUS NOTICE BOARD',sub:'Post Ads · Events · Promos',
    bg:'#231f2e',accent:'#ff758f',prompt:'Open Notice Board [E]',
    messages:[
      'End Point sunrise walk: 5:30 AM (actual turnout: 2 people).',
      'Lost & Found: 37 black umbrellas currently claiming immunity.',
      'Reminder: check your attendance before skipping that 8 AM!'
    ]
  });
}

// Subtle steam puffs over the brass chai samovar (disabled automatically on low quality / reduced motion).
const steamPuffs=[];
{
  const puffGeo=new T.SphereGeometry(.07,6,5);
  const puffMat=new T.MeshBasicMaterial({color:0xfff7e8,transparent:true,opacity:.32,depthWrite:false});
  const sx=24.02*Math.cos(224.8*Math.PI/180),sz=24.02*Math.sin(224.8*Math.PI/180);
  for(let i=0;i<4;i++){
    const m=new T.Mesh(puffGeo,puffMat);
    m.position.set(sx,2.8+i*.18,sz);
    m.userData={baseX:sx,baseZ:sz,offset:i*.25};
    scene.add(m);steamPuffs.push(m);
  }
}

function label(text){
  const canvas=document.createElement('canvas');canvas.width=512;canvas.height=96;
  const ctx=canvas.getContext('2d');
  ctx.fillStyle='rgba(20, 34, 46, 0.88)';ctx.fillRect(0,8,512,80);
  ctx.strokeStyle='rgba(248, 200, 91, 0.75)';ctx.lineWidth=4;ctx.strokeRect(2,10,508,76);
  ctx.fillStyle='#fff9eb';ctx.font='600 32px system-ui,sans-serif';ctx.textAlign='center';
  ctx.fillText(text.slice(0,28),256,59);
  const map=new T.CanvasTexture(canvas);
  map.generateMipmaps=false;map.minFilter=T.LinearFilter;
  const sprite=new T.Sprite(new T.SpriteMaterial({map,depthTest:true}));
  sprite.scale.set(1.3,.25,1);
  return sprite;
}

function statusBubble(text){
  const canvas=document.createElement('canvas');canvas.width=512;canvas.height=96;
  const ctx=canvas.getContext('2d');
  ctx.fillStyle='rgba(255, 250, 240, 0.94)';
  ctx.strokeStyle='rgba(245, 185, 66, 0.9)';
  ctx.lineWidth=4;
  ctx.beginPath();
  ctx.roundRect(14,8,484,66,33);
  ctx.fill();ctx.stroke();
  // Small speech pointer tail
  ctx.beginPath();
  ctx.moveTo(244,72);ctx.lineTo(256,88);ctx.lineTo(268,72);
  ctx.closePath();ctx.fill();ctx.stroke();
  ctx.fillStyle='#1d262e';ctx.font='700 28px system-ui,sans-serif';ctx.textAlign='center';
  ctx.fillText(text.slice(0,30),256,50);
  const map=new T.CanvasTexture(canvas);
  map.generateMipmaps=false;map.minFilter=T.LinearFilter;
  const sprite=new T.Sprite(new T.SpriteMaterial({map,depthTest:true,transparent:true}));
  sprite.scale.set(1.48,.28,1);
  return sprite;
}

function playerIntentText(p){
  const bio=(p.bio||'').trim();
  if(bio)return bio.length>30?bio.slice(0,29)+'…':bio;
  if(p.effect?.lastUsed==='noodles'&&(p.effect?.useEnd||0)>Date.now()-clockOffset)return 'Eating hot noodles';
  if(p.effect?.lastUsed==='chai'&&(p.effect?.useEnd||0)>Date.now()-clockOffset)return 'Grabbing chai';
  if(p.nearShop)return 'At Chai & Noodles';
  if(p.seat>=0)return 'Chilling on steps';
  if(p.umbrella)return 'Monsoon stroll';
  return '';
}

// Spatial grid cells (5x5m) so camera probes only intersect 1–4 nearby cells instead of the entire plaza.
plaza.updateMatrixWorld(true);
plaza.traverse(node=>{node.matrixAutoUpdate=false;node.matrixWorldAutoUpdate=false;});
const CELL_SIZE=5;
const cells=new Map(),vertex=new T.Vector3();
plaza.traverse(mesh=>{
  if(!mesh.isMesh)return;
  const geo=mesh.geometry,groups=new Map(),indices=geo.index,positions=geo.attributes.position;
  for(let i=0;i<indices.count;i+=3){
    const id=indices.getX(i);vertex.fromBufferAttribute(positions,id);
    const key=Math.floor(vertex.x/CELL_SIZE)+','+Math.floor(vertex.z/CELL_SIZE);
    if(!groups.has(key))groups.set(key,[]);
    groups.get(key).push(id,indices.getX(i+1),indices.getX(i+2));
  }
  for(const [key,ids] of groups){
    const g=new T.BufferGeometry();g.setAttribute('position',positions);g.setIndex(ids);
    g.boundingBox=new T.Box3();
    for(const id of ids)g.boundingBox.expandByPoint(vertex.fromBufferAttribute(positions,id));
    g.boundingSphere=g.boundingBox.getBoundingSphere(new T.Sphere());
    const proxy=new T.Mesh(g,new T.MeshBasicMaterial({side:T.DoubleSide}));
    proxy.matrixWorld.copy(mesh.matrixWorld);
    if(!cells.has(key))cells.set(key,[]);
    cells.get(key).push(proxy);
  }
});

// The map is static. Reuse the broad-phase candidates while probes stay in the same cells.
const rayKeys=new Int32Array(8).fill(-2147483648),seenCells=new Set();
let lastCampusVersion=-1;
function collectRayCells(origin,dir,dist,out){
  let changed=lastCampusVersion!==campus.version;
  lastCampusVersion=campus.version;
  for(let i=0;i<4;i++){
    const t=i===3?1:i*.35;
    const x=Math.floor((origin.x+dir.x*dist*t)/CELL_SIZE);
    const z=Math.floor((origin.z+dir.z*dist*t)/CELL_SIZE);
    if(rayKeys[i*2]!==x||rayKeys[i*2+1]!==z)changed=true;
    rayKeys[i*2]=x;rayKeys[i*2+1]=z;
  }
  if(!changed)return;
  out.length=0;out.push(...cameraSolids);
  campus.collect(origin.x,origin.z,out);
  const seen=seenCells;seen.clear();
  for(let i=0;i<4;i++){
    const cx=rayKeys[i*2],cz=rayKeys[i*2+1];
    for(let dx=-1;dx<=1;dx++)for(let dz=-1;dz<=1;dz++){
      const k=(cx+dx)+','+(cz+dz);
      if(!seen.has(k)){seen.add(k);const list=cells.get(k);if(list)for(const m of list)out.push(m);}
    }
  }
  return out;
}

const keys=new Set(),avatars=new Map(),realtimePlayers=new Map();
let token='',self,angle=-1.9,stickX=0,stickY=0,queued='',seated=false;
let realtimeUrl='',realtimeToken='',realtimeRoom='',positionProof='';

// Shared geometry & material cache across all 16 avatars (cuts draw-call state churn dramatically).
const SHIRT_THEMES={
  charcoal:{shirt:0x343b3a,trousers:0x85785c},
  lilac:{shirt:0x80708c,trousers:0x414b55},
  terracotta:{shirt:0x9e4735,trousers:0xa6987a},
  sage:{shirt:0x4e7058,trousers:0x383e42},
  navy:{shirt:0x28415c,trousers:0x9c8e72},
  mustard:{shirt:0xc78d32,trousers:0x333e4a}
};
const unitBox=new T.BoxGeometry(1,1,1);
const unitSphere=new T.SphereGeometry(1,8,6);
const curlGeo=new T.IcosahedronGeometry(.053,0);
const chainGeo=new T.TorusGeometry(.098,.006,4,14,Math.PI);
const cupGeo=new T.CylinderGeometry(.065,.05,.12,10);
const teaGeo=new T.CylinderGeometry(.059,.059,.006,10);
const dishGeo=new T.SphereGeometry(.12,8,6,0,Math.PI*2,0,Math.PI/2);
const umbConeGeo=new T.ConeGeometry(.10,.08,7);
const matCache=new Map();
function getMat(color){
  if(!matCache.has(color))matCache.set(color,new T.MeshLambertMaterial({color}));
  return matCache.get(color);
}
function part(parent,color,size,pos){
  const mesh=new T.Mesh(unitBox,getMat(color));
  mesh.scale.set(...size);mesh.position.set(...pos);parent.add(mesh);return mesh;
}
function oval(parent,color,size,pos){
  const mesh=new T.Mesh(unitSphere,getMat(color));
  mesh.scale.set(...size);mesh.position.set(...pos);parent.add(mesh);return mesh;
}
// Bake rigid pieces once per outfit. Keep each animated joint and prop independent.
function avatar(shirtKey){
  const theme=SHIRT_THEMES[shirtKey]||SHIRT_THEMES.charcoal;
  const root=new T.Group(),body=new T.Group();root.add(body);scene.add(root);
  const shirt=theme.shirt,trousers=theme.trousers,skin=0xad7959;
  part(body,shirt,[.53,.46,.32],[0,1.21,0]);
  oval(body,shirt,[.265,.105,.16],[0,1.43,0]);
  part(body,shirt,[.54,.045,.33],[0,.975,0]);
  part(body,trousers,[.44,.15,.26],[0,.895,0]);
  part(body,0xe0d5b4,[.09,.035,.008],[-.14,1.3,.165]);
  part(body,0xe0d5b4,[.06,.012,.008],[-.14,1.265,.165]);
  oval(body,skin,[.085,.10,.085],[0,1.49,0]);oval(body,skin,[.155,.19,.143],[0,1.65,0]);
  for(const side of [-1,1])oval(body,skin,[.032,.055,.035],[side*.153,1.64,0]);
  oval(body,0xc5c9c6,[.013,.013,.013],[-.18,1.62,.013]);
  const chain=new T.Mesh(chainGeo,getMat(0xc5c9c6));
  chain.rotation.z=Math.PI;chain.position.set(0,1.45,.16);body.add(chain);
  for(const x of [-.064,.064]){
    oval(body,0x312521,[.018,.015,.013],[x,1.665,.141]);
    part(body,0x382720,[.046,.012,.012],[x,1.697,.14]);
  }
  oval(body,skin,[.024,.036,.027],[0,1.628,.145]);
  part(body,0x764d41,[.064,.009,.011],[0,1.576,.139]);
  oval(body,0x241e1a,[.186,.117,.163],[0,1.76,-.012]);
  const curlCount=26;
  const curl=new T.InstancedMesh(curlGeo,getMat(0x29211d),curlCount);
  const matrix=new T.Matrix4();
  for(let i=0;i<curlCount;i++){
    const h=(i+.5)/curlCount,r=Math.sqrt(1-h*h),a=i*2.4,size=.88+(i%4)*.1;
    matrix.makeScale(size,size,size);
    matrix.setPosition(.174*r*Math.cos(a),1.738+.104*h,-.013+.153*r*Math.sin(a));
    curl.setMatrixAt(i,matrix);
  }
  body.add(curl);
  const legs=[-.14,.14].map(x=>{
    const hip=new T.Group();hip.position.set(x,.84,0);body.add(hip);
    part(hip,trousers,[.235,.42,.25],[0,-.21,0]);
    part(hip,trousers,[.055,.17,.18],[Math.sign(x)*.13,-.24,.015]);
    part(hip,0x635f50,[.057,.025,.19],[Math.sign(x)*.13,-.17,.015]);
    const knee=new T.Group();hip.add(knee);knee.position.y=-.42;
    part(knee,trousers,[.21,.33,.23],[0,-.165,0]);
    part(knee,0xeee4cd,[.23,.07,.35],[0,-.395,.065]);
    oval(knee,0xbab5a9,[.113,.085,.163],[0,-.335,.065]);
    for(const z of [.055,.09,.125])part(knee,0xf5edda,[.105,.009,.014],[0,-.26,z]);
    const shoulder=new T.Group();body.add(shoulder);shoulder.position.set(x*2.34,1.39,0);
    part(shoulder,shirt,[.19,.23,.27],[0,-.09,0]);
    oval(shoulder,skin,[.067,.12,.068],[0,-.25,0]);
    const elbow=new T.Group();elbow.position.y=-.30;shoulder.add(elbow);
    oval(elbow,skin,[.057,.115,.061],[0,-.11,.012]);
    oval(elbow,skin,[.063,.07,.042],[0,-.22,.017]);
    if(x<0){part(elbow,0x262b2a,[.125,.04,.13],[0,-.165,.012]);part(elbow,0xa4b4ab,[.065,.035,.014],[0,-.165,.082]);}
    return {hip,knee,shoulder,elbow};
  });
  const cup=new T.Group();legs[1].elbow.add(cup);cup.position.set(0,-.22,.09);
  cup.add(new T.Mesh(cupGeo,getMat(0xd59c60)));
  const tea=new T.Mesh(teaGeo,getMat(0x714323));tea.position.y=.061;cup.add(tea);
  const bowl=new T.Group();legs[0].elbow.add(bowl);bowl.position.set(0,-.22,.1);
  const dish=new T.Mesh(dishGeo,new T.MeshLambertMaterial({color:0xf4e9cf,side:T.DoubleSide}));dish.rotation.x=Math.PI;bowl.add(dish);
  for(let i=0;i<5;i++){const noodle=part(bowl,0xe3b751,[.14,.012,.012],[0,.005,i*.025-.05]);noodle.rotation.y=i*.55;}
  const spoon=new T.Group();legs[1].elbow.add(spoon);spoon.position.set(0,-.22,.09);
  part(spoon,0xb8c4c8,[.018,.02,.17],[0,0,.04]);oval(spoon,0xb8c4c8,[.035,.012,.05],[0,0,.13]);
  const umbrella=new T.Group();body.add(umbrella);umbrella.position.set(.30,.79,-.02);
  part(umbrella,0x503d2e,[.014,.82,.014],[0,.30,0]);
  const canopy=new T.Mesh(new T.ConeGeometry(.56,.24,12),getMat(0xe89b39));canopy.position.y=.90;umbrella.add(canopy);
  const canopyUnder=new T.Mesh(new T.ConeGeometry(.54,.20,12),getMat(0xc77b2e));canopyUnder.position.y=.89;canopyUnder.rotation.y=Math.PI/12;umbrella.add(canopyUnder);
  bakeRigid(body,shirtKey+'-body');
  legs.forEach((leg,side)=>{
    for(const [name,joint] of Object.entries(leg))bakeRigid(joint,shirtKey+'-'+side+name);
  });
  const napLabel=label('z z z');napLabel.scale.set(.5,.12,1);napLabel.position.set(.25,2.02,0);root.add(napLabel);
  for(const prop of [cup,bowl,spoon,umbrella,napLabel])prop.visible=false;
  return {root,body,legs,cup,bowl,spoon,umbrella,napLabel,target:new T.Vector3(),phase:0,speed:0,yaw:0,sitting:false,equipped:'none'};
}

function disposeAvatar(a){
  scene.remove(a.root);
  a.body.traverse(m=>{if(m.isInstancedMesh)m.dispose();});
  if(a.nameLabel){a.nameLabel.material.map?.dispose();a.nameLabel.material.dispose();}
  if(a.statusBubble){a.statusBubble.material.map?.dispose();a.statusBubble.material.dispose();}
  if(a.napLabel){a.napLabel.material.map?.dispose();a.napLabel.material.dispose();}
}

function reset(){keys.clear();queueMicrotask(()=>sendInput(true));stickX=stickY=0;pad.firstElementChild.style.transform='';}
addEventListener('blur',reset);
document.addEventListener('visibilitychange',()=>{if(document.hidden)reset();else{keys.clear();canvas.focus?.();sendInput(true);}});
window.addEventListener('focus',()=>{keys.clear();canvas.focus?.();sendInput(true);});
function isTyping(e){
  const el=e?.target;
  return el&&(el.tagName==='INPUT'||el.tagName==='TEXTAREA'||el.tagName==='SELECT'||el.isContentEditable);
}
onkeydown=e=>{
  if(isAnyDialogOpen()||isTyping(e))return;
  if(e.code.startsWith('Arrow'))e.preventDefault();
  keys.add(e.code);
  if(e.code==='KeyE'&&!e.repeat)action.click();
};
onkeyup=e=>keys.delete(e.code);
let nearbyStudent=null,nearbyKiosk=null,currentTier=null,emoteText='',emoteUntil=0;
function showPlazaToast(text,ms=2800){
  const toast=document.querySelector('#hud-toast');
  if(!toast)return;
  toast.textContent=text;
  toast.classList.add('visible');
  clearTimeout(window._emoteToastTimer);
  window._emoteToastTimer=setTimeout(()=>toast.classList.remove('visible'),ms);
}
const EMOTES=['Hey Machaa!','Chai at SP?','75% pls','KC in 5?','Malpe plan?','8 AM? Nah.','Scene guru?','Auto? Meter!'];
let emoteIndex=0,pendingEmote;
function triggerEmote(){
  emoteText=EMOTES[emoteIndex%EMOTES.length];
  pendingEmote=emoteIndex++%EMOTES.length;
  sendInput(true);
  emoteUntil=performance.now()+2800;
  showPlazaToast(`You yelled: “${emoteText}” [G]`,2000);
  const me=avatars.get(self);
  if(me){
    if(me.statusBubble){me.root.remove(me.statusBubble);me.statusBubble.material.map?.dispose();me.statusBubble.material.dispose();me.statusBubble=null;}
    me.statusBubble=statusBubble(emoteText);me.statusBubble.position.y=2.48;me.root.add(me.statusBubble);
    me.intent=emoteText;
  }
}
window.triggerPlazaEmote=triggerEmote;
addEventListener('keydown',e=>{
  if(isAnyDialogOpen()||isTyping(e)||e.repeat)return;
  if(e.code==='KeyG')triggerEmote();
});
const NOTICE_KEY='peopleofmit_notice_board_v1';
const DEFAULT_NOTICES=[
  {id:'seed-1',title:'TechTatva Mini Hackathon',pitch:'Form a 3-person squad. Free samosas & bragging rights at AB5.',tag:'Club / Event',pinned:true,author:'Featured Slot'},
  {id:'seed-2',title:'Acoustic Jam @ Circular Steps',pitch:'Bring a guitar or just vibe after 6 PM. Rain contingency: arcade roof.',tag:'Club / Event',pinned:false,author:'Student Music Crew'},
  {id:'seed-3',title:'Selling Hero Cycle (barely used)',pitch:'Bought for 8 AM classes. Stopped going by week 2. DM at SP!',tag:'Sell / Trade',pinned:false,author:'Block 16 Resident'},
  {id:'seed-4',title:'Lost & Found: 37 Black Umbrellas',pitch:'If yours flipped inside-out near KC, come claim its twin.',tag:'Lost & Found',pinned:false,author:'SP Security Desk'}
];
function loadNotices(){
  try{
    const saved=JSON.parse(localStorage.getItem(NOTICE_KEY)||'[]');
    if(Array.isArray(saved)&&saved.length)return saved;
  }catch{}
  return DEFAULT_NOTICES;
}
function openNoticeBoard(){
  let dlg=document.querySelector('#notice-board-dialog');
  if(!dlg){
    dlg=document.createElement('dialog');
    dlg.id='notice-board-dialog';
    dlg.setAttribute('aria-label','Campus Notice Board');
    dlg.innerHTML=`
      <div class="dlg-shell">
        <div class="dlg-head">
          <div>
            <h2>Campus Notice Board</h2>
            <p class="dlg-sub">Promote events, clubs, side-projects, trades &amp; gigs right in Student Plaza</p>
          </div>
          <div class="dlg-head-right">
            <span class="bal-pill">Local preview · Paywall soon</span>
            <button type="button" class="close-btn" id="notice-close">Close</button>
          </div>
        </div>
        <div class="dlg-body">
          <div class="ui-card" style="background:linear-gradient(135deg,#fff8e6,#fff);border-color:#f5b942;margin-bottom:14px">
            <h3>Featured Ad Slot <span class="badge-verified" style="background:#f5b942;color:#1e1814">SPONSORED</span></h3>
            <p>Pin your fest, startup, tutoring gig, or café promo to the top of Student Plaza. <strong>Paid boost paywall coming soon</strong> — try posting locally below for free right now.</p>
          </div>
          <form id="notice-form" class="ui-card" style="margin-bottom:14px">
            <h3>Post an ad or announcement</h3>
            <label class="field">Headline
              <input id="notice-title" maxlength="60" placeholder="e.g. Selling scientific calculator / Club auditions Friday" required>
            </label>
            <label class="field">Short pitch
              <input id="notice-pitch" maxlength="140" placeholder="What should students do? Where to meet at SP?" required>
            </label>
            <label class="field">Category
              <select id="notice-tag">
                <option>Club / Event</option>
                <option>Sell / Trade</option>
                <option>Gig / Startup</option>
                <option>Roommate</option>
                <option>Lost &amp; Found</option>
              </select>
            </label>
            <label class="check-row">
              <input type="checkbox" id="notice-pin">
              <span>Pin to Featured Spot (Future paid boost — free preview locally)</span>
            </label>
            <div class="row-actions">
              <button type="submit" class="btn-primary">Post to Notice Board</button>
              <button type="button" class="btn-secondary" id="notice-boost-info">See future ad pricing</button>
            </div>
            <p id="notice-msg" class="message" role="status" style="margin-top:10px"></p>
          </form>
          <div id="notice-list" class="card-grid"></div>
        </div>
      </div>`;
    document.body.append(dlg);
    dlg.querySelector('#notice-close').onclick=()=>dlg.close();
    dlg.onclose=()=>{menuOpen=false;};
    dlg.querySelector('#notice-boost-info').onclick=()=>{
      const msg=dlg.querySelector('#notice-msg');
      msg.className='message ok';
      msg.textContent='Planned paywall tiers: Free standard post (24h) · ₹49 Featured Pin (3 days) · ₹199 Fest/Brand Banner (7 days). No real payments enabled yet.';
    };
    dlg.querySelector('#notice-form').onsubmit=e=>{
      e.preventDefault();
      const title=dlg.querySelector('#notice-title').value.trim();
      const pitch=dlg.querySelector('#notice-pitch').value.trim();
      const tag=dlg.querySelector('#notice-tag').value;
      const pinned=dlg.querySelector('#notice-pin').checked;
      if(!title||!pitch)return;
      const list=loadNotices();
      const author=realtimePlayers.get(self)?.name||'Student';
      list.unshift({id:'ad-'+Date.now(),title,pitch,tag,pinned,author});
      localStorage.setItem(NOTICE_KEY,JSON.stringify(list.slice(0,25)));
      dlg.querySelector('#notice-title').value='';
      dlg.querySelector('#notice-pitch').value='';
      dlg.querySelector('#notice-pin').checked=false;
      const msg=dlg.querySelector('#notice-msg');
      msg.className='message ok';
      msg.textContent=pinned?'Ad posted & pinned locally! (Future paywall preview)':'Ad posted to your local Notice Board!';
      renderNotices();
    };
  }
  function renderNotices(){
    const listEl=dlg.querySelector('#notice-list');
    const items=loadNotices().slice().sort((a,b)=>Number(!!b.pinned)-Number(!!a.pinned));
    listEl.innerHTML='';
    for(const item of items){
      const card=document.createElement('div');
      card.className='ui-card';
      if(item.pinned)card.style.borderColor='#f5b942';
      const h=document.createElement('h3');
      h.textContent=item.title;
      const badge=document.createElement('span');
      badge.className='badge-verified';
      badge.textContent=item.pinned?`★ PINNED · ${item.tag}`:item.tag;
      if(item.pinned){badge.style.background='#f5b942';badge.style.color='#1d262e';}
      h.append(badge);
      const p=document.createElement('p');p.textContent=item.pitch;
      const meta=document.createElement('p');meta.style.fontSize='12px';meta.style.color='#7a6d60';meta.textContent=`Posted by ${item.author||'Student'}`;
      card.append(h,p,meta);
      listEl.append(card);
    }
  }
  renderNotices();
  menuOpen=true;
  reset();
  dlg.showModal();
}

action.onclick=()=>{
  if(ridingBuggyId>=0){
    queued='alight';action.disabled=true;sendInput(true);
    return;
  }
  if(!seated&&!currentTier&&nearbyBuggy!==null){
    queued=`board:${nearbyBuggy}`;action.disabled=true;sendInput(true);
    return;
  }
  if(!seated&&!currentTier&&nearbyStudent){
    window.openPlazaPlayer?.(nearbyStudent.id);
    return;
  }
  if(!seated&&!currentTier&&nearbyKiosk){
    if(nearbyKiosk.id==='notice'){
      openNoticeBoard();
      return;
    }
    const msg=nearbyKiosk.messages[nearbyKiosk.idx%nearbyKiosk.messages.length];
    nearbyKiosk.idx++;
    showPlazaToast(msg,3400);
    return;
  }
  queued=seated?'stand':'sit';action.disabled=true;sendInput(true);
};
function joystick(e){
  const r=pad.getBoundingClientRect();
  stickX=(e.clientX-r.left-r.width/2)/42;stickY=(e.clientY-r.top-r.height/2)/42;
  const n=Math.max(1,Math.hypot(stickX,stickY));
  stickX/=n;stickY/=n;
  pad.firstElementChild.style.transform='translate('+stickX*30+'px,'+stickY*30+'px)';
}
let movementPointer=null;
function releaseStick(){queueMicrotask(()=>sendInput(true));movementPointer=null;stickX=stickY=0;pad.firstElementChild.style.transform='';}
pad.onpointerdown=e=>{if(movementPointer!==null)return;movementPointer=e.pointerId;try{pad.setPointerCapture(e.pointerId);}catch{}joystick(e);sendInput(true);};
pad.onpointermove=e=>{if(e.pointerId===movementPointer)joystick(e);};
pad.onpointerup=pad.onpointercancel=pad.onlostpointercapture=e=>{if(e.pointerId===movementPointer)releaseStick();};

const canvas=renderer.domElement;canvas.tabIndex=0;canvas.setAttribute('aria-label','Student Plaza 3D scene');let previous=0,previousY=0,pitch=.44,mobileRun=false,lookPointer=null;
const jump=document.querySelector('#jump-btn')||(()=>{const b=document.createElement('button');b.textContent='Jump';document.querySelector('footer').prepend(b);return b;})();
jump.onclick=()=>{queued='jump';sendInput(true);};
addEventListener('keydown',e=>{if(!isAnyDialogOpen()&&!isTyping(e)&&e.code==='Space'){e.preventDefault();if(!e.repeat)queued='jump';}});
document.querySelector('#run').onclick=e=>{mobileRun=!mobileRun;sendInput(true);e.currentTarget.setAttribute('aria-pressed',String(mobileRun));};
const cameraHint=document.querySelector('#camera-hint');

function look(horizontal,vertical){
  const sens=Number(settings.sensitivity)||1.0;
  const inv=settings.invertY?-1:1;
  angle-=horizontal*.007*sens;
  pitch=T.MathUtils.clamp(pitch+vertical*.006*sens*inv,-1.2,1.48);
}
function captureFailed(){
  if(cameraHint)cameraHint.textContent='Drag on the plaza to look around';
}
canvas.onpointerdown=e=>{
  if(e.pointerType==='mouse'&&e.button===0&&canvas.requestPointerLock){
    if(document.pointerLockElement!==canvas){
      try{canvas.requestPointerLock()?.catch(captureFailed);}catch{captureFailed();}
    }
  }
  lookPointer=e.pointerId;
  try{canvas.setPointerCapture(e.pointerId);}catch{}
  previous=e.clientX;previousY=e.clientY;
};
canvas.onpointermove=e=>{
  if(document.pointerLockElement===canvas)return;
  if(canvas.hasPointerCapture(e.pointerId)||(lookPointer===e.pointerId&&(e.pointerType!=='mouse'||e.buttons!==0))){
    look(e.clientX-previous,e.clientY-previousY);
    previous=e.clientX;previousY=e.clientY;
  }
};
canvas.onpointerup=canvas.onpointercancel=canvas.onlostpointercapture=e=>{
  if(e.pointerId===lookPointer)lookPointer=null;
};
document.addEventListener('mousemove',e=>{if(document.pointerLockElement===canvas)look(e.movementX,e.movementY);});
document.addEventListener('pointerlockchange',()=>{
  const captured=document.pointerLockElement===canvas;
  if(cameraHint)cameraHint.textContent=captured?'Move mouse to look · Esc releases cursor':'Click plaza to look · Esc releases cursor';
  if(!captured)reset();
});
document.addEventListener('pointerlockerror',captureFailed);

async function post(path,body){
  return fetch(path,{
    method:'POST',
    headers:{'x-plaza':'1',...(token?{authorization:token}:{}),...(positionProof?{'x-plaza-position':positionProof}:{}),...(body?{'Content-Type':'application/json'}:{})},
    body:body?JSON.stringify(body):undefined,
    cache:'no-store',
    signal:AbortSignal.timeout(path==='/join'?10000:5000)
  });
}

const sentInputs=new Map();
let lastDirection=null;
let sequence=0,lastSnapshot=0,clockOffset=Infinity,renderClock=0,networkDelay=260,realtime=null,reconnectTimer=0,lastInputSent=0;
let actionSequence=0,pendingAction=null;
let owner=null,survey=null;

async function visit(destination){
  const response=await post('/owner',{type:'visit',destination});
  const spot=await response.json();
  if(!response.ok)throw Error(spot.error||'Unable to teleport');
  if(typeof destination==='string')owner.destination=destination;
  stopSurvey();
  angle=spot.yaw+Math.PI;
  pitch=.32;
  reset();
}
function visitFromMap(destination){
  visit(destination).catch(error=>showPlazaToast(error.message));
}
function stopSurvey(){
  if(!survey)return;
  survey.controls.remove();
  document.body.classList.remove('survey');
  pitch=survey.oldPitch;
  survey=null;
  reset();
}
function fly(){
  const me=realtimePlayers.get(self);
  if(!me||ridingBuggyId>=0)throw Error('Step off the buggy first.');
  const controls=document.createElement('div');
  controls.id='survey-controls';
  controls.innerHTML='<button class="btn-secondary">Zoom in</button><button class="btn-primary">Land here</button><button class="btn-secondary">Return</button>';
  const [zoom,land,back]=controls.children;
  survey={x:me.x,y:me.y,z:me.z,oldPitch:pitch,distance:110,controls};
  pitch=1.12;
  document.body.append(controls);
  document.body.classList.add('survey');
  zoom.onclick=()=>{
    survey.distance=survey.distance===110?66:110;
    zoom.textContent=survey.distance===110?'Zoom in':'Zoom out';
  };
  land.onclick=async()=>{
    land.disabled=true;
    try{await visit({x:survey.x,z:survey.z});}
    catch(e){showPlazaToast(e.message);land.disabled=false;}
  };
  back.onclick=stopSurvey;
  showPlazaToast(isLowDevice?'Use the joystick to fly. Drag to look.':'WASD to fly · Shift for speed · E to land · Esc to return');
}
addEventListener('keydown',e=>{
  if(!survey||e.ctrlKey||e.metaKey||e.altKey||/^(Key[WASD]|Arrow|Shift)/.test(e.code))return;
  e.stopImmediatePropagation();
  if(e.code==='Escape')stopSurvey();
  if(e.code==='KeyE'&&!e.repeat)survey.controls.children[1].click();
},true);

async function enter(){
  const joined=await chooseAccount(payload=>payload.demoAccount?post(`/join?account=${payload.demoAccount}`,{}):post('/join',payload));
  if(!joined?.token){status.textContent='Could not join. Reload to try again.';return false;}
  ({token,id:self}=joined);realtimeUrl=joined.realtimeUrl||'';realtimeToken=joined.realtimeToken||'';realtimeRoom=joined.room||'';
  if(joined.owner===true)owner={destination:'sp',weather:null,visit,fly};
  updateMenu=createPilotMenu(token,open=>{menuOpen=open;reset();},nextSettings=>{
    settings=nextSettings;
    saveSettings(settings);
    applyRendererSettings();
  },()=>positionProof,owner);
  campusUI=createCampusUI({
    getPlayer:()=>avatars.get(self)?{x:avatars.get(self).root.position.x,z:avatars.get(self).root.position.z}:null,
    getPeers:()=>[...realtimePlayers.values()].filter(p=>p.id!==self),
    getServerTimeSec:()=>(Number.isFinite(clockOffset)?performance.now()-clockOffset:Date.now())/1000,
    onSetWaypoint:lm=>{landmarks.setWaypoint(lm);if(lm)showPlazaToast(`GPS Beacon set: ${lm.name}`,2200);},
    onBoardBuggy:idx=>{queued=`board:${idx}`;sendInput(true);},
    onAlightBuggy:()=>{queued='alight';sendInput(true);},
    onGoStop:stopId=>{queued=`stop:${stopId}`;sendInput(true);},
    onVisit:owner?visitFromMap:null,
    onPause:open=>{menuOpen=open;if(open)reset();}
  });
  document.body.classList.add("joining");
  connectRealtime(true);
  return true;
}

function applyState(state,received=performance.now(),sent=received){
  if(!lastSnapshot)document.body.classList.remove('joining');
  if(state.positionProof)positionProof=state.positionProof;
  if(pendingAction&&state.actionAck>=pendingAction.id&&state.players.some(p=>p.id===self)){
    const cmd=pendingAction.command,me=state.players.find(p=>p.id===self);
    if(cmd.startsWith('stop:')){
      const stop=BUGGY_STOP_WORLD.find(s=>s.id===cmd.slice(5));
      const arrived=stop&&Math.hypot(me.x-stop.wx,me.z-stop.wz)<8;
      showPlazaToast(arrived?`Arrived at ${stop.name}`:'That stop is crowded. Try again in a moment.',2000);
    }
    if(cmd.startsWith('board:')&&me?.buggyId!==Number(cmd.slice(6)))showPlazaToast('Board at the stop while the buggy is parked.',2300);
    if(cmd==='alight'&&me?.buggyId>=0)showPlazaToast('No room here. Try the next stop.',2000);
    pendingAction=null;
  }
  if(state.time<lastSnapshot)return;
  if(roomEpoch&&roomEpoch!==state.epoch){
    stopSurvey();
    for(const a of avatars.values())disposeAvatar(a);
    avatars.clear();sentInputs.clear();clockOffset=Infinity;pendingAction=null;queued='';reset();renderClock=0;
  }
  roomEpoch=state.epoch;
  lastSnapshot=state.time;
  clockOffset=Math.min(clockOffset,received-state.time);
  const interpolationDelay=realtimeUrl?410:325;
  networkDelay=T.MathUtils.lerp(networkDelay,T.MathUtils.clamp(Math.max(interpolationDelay,received-sent),interpolationDelay,420),.06);
  if(!renderClock)renderClock=state.time-networkDelay;

  if(!state.partial)realtimePlayers.clear();
  for(const p of state.players)realtimePlayers.set(p.id,p);
  if(!state.partial||state.players.some(p=>p.id===self))updateMenu(state.partial?{...state,players:[...realtimePlayers.values()]}:state);
  for(const p of state.players){
      let a=avatars.get(p.id);
      if(a&&a.shirt!==p.shirt){disposeAvatar(a);avatars.delete(p.id);a=null;}
      if(!a){a=avatar(p.shirt);a.shirt=p.shirt;avatars.set(p.id,a);a.root.position.set(p.x,p.y,p.z);}
      // Do not blend through walls on station transfers or on exit.
      if(a.transfer!==p.transfer||(a.buggyId>=0&&!(p.buggyId>=0))||(!(p.buggyId>=0)&&a.root.position.distanceToSquared(p)>100)){
        a.samples=[];a.jumpArc=null;a.predicted=null;a.integratedAt=null;a.cameraY=p.y;
        a.root.position.set(p.x,p.y,p.z);a.errorX=a.errorZ=a.pendingX=a.pendingZ=0;
        if(p.id===self)sentInputs.clear();
      }
      a.transfer=p.transfer;
      a.buggyId=p.buggyId??-1;a.buggySeat=p.buggySeat??-1;
      a.effect=p.effect;
      a.equipped=p.equipped||'none';
      a.umbrella.visible=p.umbrella&&a.buggyId<0;
      a.samples??=[];
      if(a.jumpArc&&(p.seat>=0||(state.actionAck>=a.jumpArc.id&&!p.airborne)))a.jumpArc=null;
      const prev=a.samples.at(-1);
      const sampleTime=p.sampleTime??state.time;
      if(prev&&sampleTime<prev.time)continue;
      const moving=!!(p.dx||p.dz)&&p.seat<0&&!(p.buggyId>=0);
      // Idle players send sparse updates. Hold the last pose until movement actually starts.
      if(prev&&!prev.moving&&!prev.airborne&&sampleTime-prev.time>100&&p.seat===prev.seat){
        a.samples.push({...prev,time:sampleTime-1});
      }
      if(p.id===self&&sentInputs.has(p.seq)){
        const sent=sentInputs.get(p.seq);
        if(!moving&&sent.idle&&(!lastDirection?.x&&!lastDirection?.z))a.stopped=true;
        if(sent.pos&&p.seat<0&&!seated){
          a.errorX=p.x-sent.pos.x-((a.appliedX||0)-sent.cx);
          a.errorZ=p.z-sent.pos.z-((a.appliedZ||0)-sent.cz);
        }
        for(const seq of sentInputs.keys())if(seq<=p.seq)sentInputs.delete(seq);
      }
      a.samples.push({time:sampleTime,seat:p.seat,moving,x:p.x,y:p.y,z:p.z,yaw:p.yaw,sitting:p.seat>=0||p.buggyId>=0,airborne:p.airborne,vy:p.vy});
      if(a.samples.length>36)a.samples.shift();
      const displayName=p.name+(p.collegeVerified?' ✓':'');
      if(a.name!==displayName){
        if(a.nameLabel){a.root.remove(a.nameLabel);a.nameLabel.material.map.dispose();a.nameLabel.material.dispose();}
        a.nameLabel=label(displayName);a.nameLabel.position.y=2.16;a.root.add(a.nameLabel);a.name=displayName;
      }
      a.emoteEnd=p.emoteEnd||0;
      const intent=EMOTES[p.emoteEnd>state.time?p.emote:-1]??((p.id===self&&performance.now()<emoteUntil)?emoteText:playerIntentText(p));
      if(a.intent!==intent){
        if(a.statusBubble){a.root.remove(a.statusBubble);a.statusBubble.material.map.dispose();a.statusBubble.material.dispose();a.statusBubble=null;}
        if(intent){a.statusBubble=statusBubble(intent);a.statusBubble.position.y=2.48;a.root.add(a.statusBubble);}
        a.intent=intent;
      }
      if(p.id===self){
        seated=p.seat>=0;
        currentTier=state.tier||null;
      }
  }
  const me=realtimePlayers.get(self);
  nearbyStudent=null;
  nearbyKiosk=null;
  if(me){
    ridingBuggyId=me.buggyId>=0?me.buggyId:-1;
    document.body.classList.toggle('in-transit',ridingBuggyId>=0);
    const outside=Math.hypot(me.x,me.z)>28;
    const place=document.querySelector('header h1 a');
    const lm=nearestLandmark(me.x,me.z,75);
    const label=ridingBuggyId>=0?`MIT Buggy #${ridingBuggyId+1}`:outside?(lm?.name||'MIT Manipal'):'Student Plaza';
    if(place&&place.textContent!==label)place.textContent=label;
    let bestDist=3.6;
    for(const other of realtimePlayers.values()){
      if(other.id===self||Math.abs(other.y-me.y)>2.2)continue;
      const d=Math.hypot(other.x-me.x,other.z-me.z);
      if(d<bestDist){bestDist=d;nearbyStudent=other;}
    }
    let bestKioskDist=2.9;
    for(const k of interactiveKiosks){
      const d=Math.hypot(k.x-me.x,k.z-me.z);
      if(d<bestKioskDist){bestKioskDist=d;nearbyKiosk=k;}
    }
    document.body.classList.toggle('by-canteen',!!state.nearShop);
    syncAction(me);
  }
  if(!state.partial)for(const [id,a] of avatars)if(!realtimePlayers.has(id)){disposeAvatar(a);avatars.delete(id);}
  const selfName=realtimePlayers.get(self)?.name||'Student';
  const room=state.room==='studio'?'Solo':state.room+' · '+realtimePlayers.size+'/16';
  const summary=`${selfName} · ${room}`+(state.nearShop?' · At Canteen':'')+` · ${weatherLabel}`;
  if(status.textContent!==summary)status.textContent=summary;
}
// A parked vehicle can arrive and leave during a single idle heartbeat.
function syncAction(me,onlyOnChange=false){
  const previous=nearbyBuggy;
  nearbyBuggy=null;
  let closest=7.75;
  if(ridingBuggyId<0)for(const {state:b} of buggies.fleet){
    const distance=Math.hypot(b.x-me.x,b.z-me.z);
    if(b.dwellLeft>.25&&distance<closest){nearbyBuggy=b.index;closest=distance;}
  }
  if(onlyOnChange&&nearbyBuggy===previous)return;
  const disabled=ridingBuggyId<0&&nearbyBuggy===null&&!seated&&!currentTier&&!nearbyStudent&&!nearbyKiosk;
  if(action.disabled!==disabled)action.disabled=disabled;
  const meetName=(nearbyStudent?.name||'Student').split(/\s+/)[0];
  const prompt=ridingBuggyId>=0?'Hop off buggy [E]':seated?'Stand up [E]':currentTier?'Sit · tier '+currentTier+' [E]':nearbyBuggy!==null?`Board Buggy #${nearbyBuggy+1} [E]`:nearbyStudent?`Meet ${meetName} [E]`:nearbyKiosk?nearbyKiosk.prompt:'Approach steps';
  if(action.textContent!==prompt)action.textContent=prompt;
}
function moveDirection(){
  const x=stickX+Number(keys.has('KeyD')||keys.has('ArrowRight'))-Number(keys.has('KeyA')||keys.has('ArrowLeft'));
  const z=stickY+Number(keys.has('KeyS')||keys.has('ArrowDown'))-Number(keys.has('KeyW')||keys.has('ArrowUp'));
  return {x:x*Math.cos(angle)+z*Math.sin(angle),z:z*Math.cos(angle)-x*Math.sin(angle)};
}
function inputFrame(){
  if(queued){pendingAction={id:++actionSequence,command:queued};queued='';}
  return {type:'input',seq:++sequence,...moveDirection(),sprint:mobileRun||keys.has('ShiftLeft')||keys.has('ShiftRight'),action:pendingAction?.command??'',actionId:pendingAction?.id??0};
}
// Integrate the exact part of each frame for which an input was held.
function integrateIntent(a,now){
  const elapsed=Math.max(0,Math.min(250,now-(a.integratedAt??now)));
  a.integratedAt=now;
  if(!lastDirection||a.sitting||isAnyDialogOpen())return;
  const {x,z,sprint}=lastDirection;
  const amount=elapsed*(sprint?7.6:3.8)/1000/Math.max(1,Math.hypot(x,z));
  a.pendingX=(a.pendingX||0)+x*amount;
  a.pendingZ=(a.pendingZ||0)+z*amount;
}
function sendInput(force=false){
  if(realtime?.readyState!==WebSocket.OPEN)return;
  const now=performance.now();
  const inputInterval=realtimeUrl?333:250;
  if(!force&&now-lastInputSent<inputInterval-3){
    // Flush steering changes without waiting for the next movement heartbeat.
    if(now-lastInputSent<90||!lastDirection)return;
    const dir=moveDirection();
    if(Math.hypot(dir.x-lastDirection.x,dir.z-lastDirection.z)<.18)return;
  }
  const frame={...inputFrame(),stamp:now,emote:pendingEmote},a=avatars.get(self);
  if(survey){frame.x=0;frame.z=0;}
  // Start on the input edge, never on a retransmission of the same action.
  if(a&&ridingBuggyId<0&&frame.action==='jump'&&frame.actionId!==a.lastJumpId){
    a.lastJumpId=frame.actionId;
    if(!seated&&!a.airborne&&!a.jumpArc){
      const pos=a.predicted??a.root.position;
      a.jumpArc={id:frame.actionId,start:now,base:height(pos.x,pos.z,pos.y)??pos.y};
    }
  }
  if(a)integrateIntent(a,now);
  lastDirection=frame;
  if(a&&(frame.x||frame.z))a.stopped=false;
  sentInputs.set(frame.seq,{idle:!frame.x&&!frame.z,cx:a?.appliedX||0,cz:a?.appliedZ||0,pos:a?(a.predicted??a.root.position).clone().add(new T.Vector3(a.pendingX||0,0,a.pendingZ||0)):null});
  if(sentInputs.size>32)sentInputs.delete(sentInputs.keys().next().value);
  realtime.send(JSON.stringify(frame));pendingEmote=undefined;lastInputSent=now;window._lastRealtimeInput=Date.now();
}
async function connectRealtime(first=false){
  if(!token)return;
  clearTimeout(reconnectTimer);
  if(realtimeUrl&&(!first||!realtimeToken)){
    try{const refreshed=await post('/realtime-token');if(refreshed.status===401){status.textContent='Open your invite again.';return;}if(!refreshed.ok)throw Error('Offline');const data=await refreshed.json();realtimeToken=data.token;realtimeRoom=data.room||realtimeRoom;}
    catch{status.textContent='Reconnecting…';reconnectTimer=setTimeout(connectRealtime,2000);return;}
  }
  const url=new URL(realtimeUrl||'/realtime',location.href);url.protocol=url.protocol==='https:'?'wss:':url.protocol==='http:'?'ws:':url.protocol;
  if(realtimeUrl&&realtimeRoom)url.searchParams.set('room',realtimeRoom);
  const ws=new WebSocket(url);realtime=ws;let openedAt=performance.now();
  ws.addEventListener('open',()=>{ws.send(JSON.stringify({type:'join',token:realtimeToken||token}));sendInput(true);});
  ws.addEventListener('message',event=>{try{const state=JSON.parse(event.data);if(state.type==='state')applyState(state);else if(state.type==='room-move'){realtimeToken=state.token||realtimeToken;realtimeRoom=state.room||realtimeRoom;ws.close();}}catch{}});
  ws.addEventListener('close',event=>{if(realtime===ws){realtime=null;if(event.code===4003||event.code===4001){status.textContent='Session ended. Reload to sign in again.';action.disabled=true;return;}status.textContent='Reconnecting…';action.disabled=true;reconnectTimer=setTimeout(connectRealtime,1500);}});
  ws.addEventListener('error',()=>ws.close());
}
addEventListener('plaza-realtime-refresh',event=>{
  realtimeToken=event.detail?.token||realtimeToken;
  const nextRoom=event.detail?.room||realtimeRoom;
  if(nextRoom!==realtimeRoom){realtimeRoom=nextRoom;realtime?.close();return;}
  if(realtime?.readyState===WebSocket.OPEN)realtime.send(JSON.stringify({type:'refresh',token:realtimeToken}));
});

addEventListener('pagehide',()=>{clearTimeout(reconnectTimer);realtime?.close();if(token)fetch('/leave',{method:'POST',headers:{'x-plaza':'1',authorization:token},keepalive:true}).catch(()=>{});});
if(await enter())setInterval(()=>{
  const moving=!survey&&(Math.hypot(stickX,stickY)>0.02||['KeyW','KeyA','KeyS','KeyD','ArrowUp','ArrowDown','ArrowLeft','ArrowRight'].some(k=>keys.has(k)));
  const latest=avatars.get(self)?.samples?.at(-1);
  if(moving||latest?.moving||queued||pendingAction||avatars.get(self)?.samples?.at(-1)?.airborne||Date.now()-(window._lastRealtimeInput||0)>10000)sendInput();
},25);
if(realtimeUrl)setInterval(()=>{post('/session-heartbeat').then(async r=>{
  if(r.status===401)return realtime?.close(4003,'Session inactive');
  if(!r.ok)return;
  const detail=await r.json();
  if(detail.token)dispatchEvent(new CustomEvent('plaza-realtime-refresh',{detail}));
}).catch(()=>{});},20000);
for(const type of ['keydown','keyup'])addEventListener(type,e=>{if(!isAnyDialogOpen()&&!isTyping(e)&&/^(Key[WASD]|Arrow|Shift|Space)/.test(e.code)){if(type==='keydown')keys.add(e.code);else keys.delete(e.code);if(!e.repeat)sendInput(true);}});

const probeHits=[],lastFocus=new T.Vector3(Infinity,Infinity,Infinity),lastOffset=new T.Vector3();
let lastAspect=0,lastProbes=null,lastLimit=4.7;
const cameraProbes=[[0,0],[-1,-1],[1,-1],[-1,1],[1,1]],centerProbe=cameraProbes.slice(0,1);
const viewFrustum=new T.Frustum(),viewMatrix=new T.Matrix4(),avatarBounds=new T.Sphere(new T.Vector3(),2.3);
const ray=new T.Raycaster(),focus=new T.Vector3(),offset=new T.Vector3();
const probe=new T.Vector3(),right=new T.Vector3(),up=new T.Vector3(),_corr=new T.Vector3(),_localCells=[];
let warmUntil=performance.now()+1800;
let lastTime=performance.now(),boom=4.7,fpsSamples=[],lastFpsUpdate=performance.now(),autoChecked=false;

renderer.setAnimationLoop(time=>{
  const rawDt=time-lastTime;
  const dt=T.MathUtils.clamp(rawDt/1000,.001,.25),blend=1-Math.exp(-12*dt);
  lastTime=time;
  const reducedMotion=systemReduced||settings.reducedMotion;
  const q=activeQuality();

  const localAvatar=avatars.get(self);
  if(survey){
    const {x,z}=moveDirection();
    const distance=dt*(keys.has('ShiftLeft')||keys.has('ShiftRight')?95:42)/Math.max(1,Math.hypot(x,z));
    const nx=survey.x+x*distance,nz=survey.z+z*distance;
    const y=campusHeight(nx,nz,true);
    if(y!==null){
      survey.x=nx;survey.z=nz;
      survey.y=T.MathUtils.lerp(survey.y,y,blend);
    }
  }
  const anchorX=survey?.x??localAvatar?.root.position.x??0;
  const anchorZ=survey?.z??localAvatar?.root.position.z??0;
  const serverTimeSec=(Number.isFinite(clockOffset)?time-clockOffset:Date.now())/1000;
  buggies.update(dt,serverTimeSec,anchorX,anchorZ,q==='low');
  if(time>=nextBoardCheck&&localAvatar){
    syncAction(localAvatar.root.position,true);
    nextBoardCheck=time+120;
  }
  campus.update(anchorX,anchorZ,q==='low',time);
  landmarks.update(anchorX,anchorZ,time,q==='low');
  const activeRide=ridingBuggyId>=0?buggies.fleet[ridingBuggyId]?.state:null;
  campusUI?.tick(time,activeRide);
  const wx=weather.update(dt,{anchorX,anchorZ,anchorY:localAvatar?.root.position.y??0,reducedMotion,preview:owner?.weather});
  weatherLabel=wx.label;

  const oc=wx.overcast;
  skyDome.material.uniforms.uTopColor.value.lerpColors(ATM.clearTop,ATM.stormTop,oc);
  skyDome.material.uniforms.uMidColor.value.lerpColors(ATM.clearMid,ATM.stormMid,oc);
  skyDome.material.uniforms.uHorColor.value.lerpColors(ATM.clearHor,ATM.stormHor,oc);
  skyDome.material.uniforms.uOvercast.value=oc;
  skyDome.material.uniforms.uTime.value=time*0.001;
  scene.fog.color.lerpColors(ATM.clearFog,ATM.stormFog,oc);
  scene.background.copy(scene.fog.color);
  scene.fog.density=survey?T.MathUtils.lerp(.003,.006,oc):T.MathUtils.lerp(q==='low'?.008:.0054,q==='low'?.0102:.0088,oc);
  hemi.color.lerpColors(ATM.clearHemiSky,ATM.stormHemiSky,oc);
  hemi.groundColor.lerpColors(ATM.clearHemiGnd,ATM.stormHemiGnd,oc);
  hemi.intensity=T.MathUtils.lerp(2.08,1.66,oc);
  sun.color.lerpColors(ATM.clearSun,ATM.stormSun,oc);
  sun.intensity=T.MathUtils.lerp(2.25,0.68,oc);
  weather.rainMat.uniforms.uColor.value.lerpColors(ATM.clearRain,ATM.stormRain,oc);
  weather.rainMat.uniforms.uOpacity.value=T.MathUtils.lerp(0.36,0.56,wx.rain);

  // Lightweight FPS sampler + one-time auto-downscale on sluggish devices.
  if(time>warmUntil&&rawDt>0&&rawDt<500){
    fpsSamples.push(rawDt);
    if(time-lastFpsUpdate>500&&fpsSamples.length>=15){
      const avgMs=fpsSamples.reduce((s,v)=>s+v,0)/fpsSamples.length;
      if(fpsBadge&&!fpsBadge.hidden)fpsBadge.textContent=Math.round(1000/avgMs)+' FPS';
      if(settings.quality==='auto'&&!autoChecked&&fpsSamples.length>=15){
        autoChecked=true;
        if(avgMs>28&&autoQuality!=='low'){autoQuality='low';applyRendererSettings();}
      }
      fpsSamples.length=0;lastFpsUpdate=time;
    }
  }

  // Gentle shop ambiance (ring pulse + tea steam) skipped on Low / Reduced Motion.
  if(!reducedMotion&&q!=='low'){
    canteenRing.material.opacity=.62+.22*Math.sin(time*.004);
    for(const puff of steamPuffs){
      puff.visible=true;
      const cycle=((time*.0006)+puff.userData.offset)%1;
      puff.position.y=2.76+cycle*.58;
      puff.position.x=puff.userData.baseX+Math.sin(time*.002+puff.userData.offset*6)*.03;
      puff.scale.setScalar(.7+cycle*.85);
    }
  }else{
    for(const puff of steamPuffs)puff.visible=false;
  }

  // Monotonic server-time playhead avoids rewinds when packet latency changes.
  const gap=time-clockOffset-networkDelay-renderClock;
  renderClock+=gap>750?gap:Math.min(rawDt*1.1,Math.max(0,gap));

  for(const a of avatars.values()){
    const samples=a.samples,local=a===avatars.get(self),renderAt=local?(samples?.at(-1)?.time??renderClock):renderClock;
    if(a.statusBubble&&EMOTES.includes(a.intent)&&time-clockOffset>=a.emoteEnd&&(!local||time>=emoteUntil)){
      a.root.remove(a.statusBubble);a.statusBubble.material.map.dispose();a.statusBubble.material.dispose();a.statusBubble=null;a.intent='';
    }
    const pos=a.root.position;
    let distance=0;

    if(samples?.length){
      while(samples.length>1&&samples[1].time<=renderAt)samples.shift();
      const [first,next]=samples;
      a.target.set(first.x,first.y,first.z);a.yaw=first.yaw;a.sitting=first.sitting;a.airborne=first.airborne;a.vy=first.vy;
      if(next){
        const span=Math.max(1,next.time-first.time);
        const alpha=T.MathUtils.clamp((renderAt-first.time)/span,0,1);
        a.target.set(T.MathUtils.lerp(first.x,next.x,alpha),T.MathUtils.lerp(first.y,next.y,alpha),T.MathUtils.lerp(first.z,next.z,alpha));
        // Interpolate the vertical arc between authoritative samples.
        if(first.airborne&&!next.sitting){
          const seconds=span/1000;
          const duration=next.airborne?Math.max(0,(first.vy-next.vy)/18):seconds;
          const t=next.airborne?Math.min(seconds,duration):Math.min(seconds,Math.sqrt(Math.abs(first.y-next.y)/9));
          a.target.y+=9*t*t*alpha*(1-alpha);
          a.vy=first.vy-18*t*alpha;
        }
        a.yaw+=Math.atan2(Math.sin(next.yaw-first.yaw),Math.cos(next.yaw-first.yaw))*alpha;
        if(next.sitting!==first.sitting&&alpha>.5)a.sitting=next.sitting;
      }
    }

    if(a.buggyId>=0){
      const ride=passenger(buggies.fleet[a.buggyId].state,a.buggySeat);
      a.sitting=true;
      a.predicted=null;a.pendingX=a.pendingZ=0;a.errorX=a.errorZ=0;
      pos.set(ride.x,ride.y,ride.z);a.airborne=false;a.jumpArc=null;
      a.root.rotation.y=ride.yaw;a.body.position.y=-.705;
      distance=0;
    }else if(local&&!survey&&!a.sitting&&!isAnyDialogOpen()){
      // Simulate independently from the displayed body and camera.
      const display=a.root.position;
      const pos=a.predicted??=display.clone();
      const ix=stickX+Number(keys.has('KeyD')||keys.has('ArrowRight'))-Number(keys.has('KeyA')||keys.has('ArrowLeft'));
      const iz=stickY+Number(keys.has('KeyS')||keys.has('ArrowDown'))-Number(keys.has('KeyW')||keys.has('ArrowUp'));
      const mag=Math.hypot(ix,iz);
      const wx=(ix*Math.cos(angle)+iz*Math.sin(angle))/Math.max(1,mag);
      const wz=(iz*Math.cos(angle)-ix*Math.sin(angle))/Math.max(1,mag);
      integrateIntent(a,performance.now());
      if(mag>.02)a.yaw=Math.atan2(wx,wz);
      // Consume each acknowledged error once. Never chase a stale server position between packets.
      const correction=1-Math.exp(-(mag>.02?5:8)*dt);
      let ex=a.errorX||0,ez=a.errorZ||0;
      if(!a.stopped&&mag<=.02)ex=ez=0;
      if(a.stopped&&mag<=.02){
        // The final acknowledgement already includes the full input duration.
        // Ease the display directly to it, without a second correction spring.
        pos.x=a.target.x;pos.z=a.target.z;ex=ez=0;
      }
      if(Math.hypot(ex,ez)>8){pos.copy(a.target);ex=ez=0;}

      const predict=realtime?.readyState===WebSocket.OPEN&&time-lastInputSent<650;
      const weight=Math.min(correction,dt*(mag>.02?2:1.5)/Math.max(.001,Math.hypot(ex,ez)));
      a.errorX=ex*(1-weight);a.errorZ=ez*(1-weight);
      const dx=(predict&&!a.stopped?a.pendingX||0:0)+ex*weight,dz=(predict&&!a.stopped?a.pendingZ||0:0)+ez*weight;
      a.pendingX=a.pendingZ=0;
      const steps=Math.ceil(Math.hypot(dx,dz)/.05);
      let floor=a.airborne?a.target.y:height(pos.x,pos.z,a.target.y)??a.target.y;
      for(let i=0;i<steps;i++){
        const x=pos.x+dx/steps,z=pos.z+dz/steps,y=height(x,z,floor);
        if(y===null||y-floor>.36)break;
        let blocked=false;
        for(const other of avatars.values()){
          const q=other.root.position;
          if(!a.stopped&&other!==a&&!other.samples?.at(-1)?.moving&&Math.abs(q.y-pos.y)<1.5&&Math.hypot(x-q.x,z-q.z)<.88&&Math.hypot(x-q.x,z-q.z)<Math.hypot(pos.x-q.x,pos.z-q.z)){blocked=true;break;}
        }
        if(blocked)break;
        a.appliedX=(a.appliedX||0)+ex*weight/steps;
        a.appliedZ=(a.appliedZ||0)+ez*weight/steps;
        pos.x=x;pos.z=z;floor=y;distance+=Math.hypot(dx,dz)/steps;
      }
      if(!a.airborne)a.target.y=floor;
      if(a.jumpArc){
        // Use the same launch speed and gravity as the simulation. Delayed packets
        // must not lift the character a second time after the predicted landing.
        const age=Math.max(0,(time-a.jumpArc.start)/1000);
        const ground=height(pos.x,pos.z,a.jumpArc.base)??floor;
        const y=a.jumpArc.base+age*(5.4-9*age);
        a.vy=5.4-18*age;
        a.airborne=a.vy>0||y>ground;
        pos.y=Math.max(ground,y);
        if(age>1.5)a.jumpArc=null;
      }else{
        pos.y=T.MathUtils.lerp(pos.y,a.target.y,1-Math.exp(-18*dt));
      }
      const oldX=display.x,oldZ=display.z;
      // Keep a short braking distance until the stop is acknowledged.
      if(mag>.02||a.stopped||!predict||display.distanceToSquared(pos)>.16){
        const follow=mag>.02?Math.min(1-Math.exp(-22*dt),dt/(dt+.045)):
          a.stopped?1-Math.exp(-14*dt):Math.min(.45,1-Math.exp(-9*dt));
        // A long frame (for instance during a tile upload) must not consume
        // the entire prediction gap at once. Keep the remaining error for later frames.
        const gain=Math.min(follow,9*Math.min(dt,1/16)/Math.max(.001,Math.hypot(pos.x-display.x,pos.z-display.z)));
        display.x+=(pos.x-display.x)*gain;
        display.z+=(pos.z-display.z)*gain;
      }
      // A trailing camera/body can still be over the last tread when prediction lands.
      const surface=height(display.x,display.z,a.jumpArc?.base??pos.y);
      display.y=Math.max(pos.y,surface??pos.y);
      distance=Math.hypot(display.x-oldX,display.z-oldZ);
      const turn=a.yaw-a.root.rotation.y;
      a.root.rotation.y+=Math.atan2(Math.sin(turn),Math.cos(turn))*(1-Math.exp(-14*dt));
    }else{
      a.predicted=null;a.integratedAt=null;a.pendingX=a.pendingZ=0;a.errorX=a.errorZ=0;
      const remoteBlend=1-Math.exp(-22*dt);
      _corr.copy(a.target).sub(pos).multiplyScalar(remoteBlend);
      if(!a.sitting)_corr.clampLength(0,9*Math.min(dt,1/16));
      if(pos.distanceToSquared(a.target)>5**2){pos.copy(a.target);distance=0;}
      else{distance=Math.hypot(_corr.x,_corr.z);pos.add(_corr);}
      if(!a.sitting)pos.y=Math.max(pos.y,height(pos.x,pos.z,pos.y)??pos.y);
      const turn=a.yaw-a.root.rotation.y;
      a.root.rotation.y+=Math.atan2(Math.sin(turn),Math.cos(turn))*remoteBlend;
    }
    a.speed=T.MathUtils.lerp(a.speed,a.sitting?0:Math.min(7,distance/dt),blend);
    const running=T.MathUtils.smoothstep(a.speed,4,7);
    a.phase+=distance*(3.3-running*.7);
    const stride=a.airborne?0:Math.min(.8,a.speed*.13);
    if(a.wasAirborne&&!a.airborne)a.landing=1;
    a.wasAirborne=a.airborne;a.landing=Math.max(0,(a.landing||0)-dt*5);
    a.body.position.y=T.MathUtils.lerp(a.body.position.y,a.sitting?-.705:a.airborne?0:Math.abs(Math.sin(a.phase))*.025*stride-a.landing*.07,blend);
    const serverNow=time-clockOffset,nap=(a.effect?.napEnd||0)>serverNow;
    const using=(a.effect?.useEnd||0)>serverNow&&!nap;
    const sip=using&&a.effect.lastUsed==='chai',eat=using&&a.effect.lastUsed==='noodles';
    a.cup.visible=sip;a.bowl.visible=eat;a.spoon.visible=eat;a.napLabel.visible=nap;
    a.body.rotation.x=T.MathUtils.lerp(a.body.rotation.x,nap?.12:0,blend);
    const servings=(a.effect?.chai||0)+(a.effect?.noodles||0);
    a.body.rotation.z=!reducedMotion&&servings>=2?Math.sin(time*.0015)*(a.effect.chai===2&&a.effect.noodles===2?.055:.035):0;
    a.legs.forEach(({hip,knee,shoulder,elbow},i)=>{
      const phase=a.phase+i*Math.PI,swing=Math.sin(phase)*stride;
      hip.rotation.x=T.MathUtils.lerp(hip.rotation.x,a.sitting?-1.5:swing,blend);
      knee.rotation.x=T.MathUtils.lerp(knee.rotation.x,a.sitting?1.5:.08*stride+Math.max(0,-Math.sin(phase))*(.55+running*.7)*stride,blend);
      shoulder.rotation.x=T.MathUtils.lerp(shoulder.rotation.x,a.sitting?-.24:-swing*.7,blend);
      shoulder.rotation.z=T.MathUtils.lerp(shoulder.rotation.z,(i===0?-1:1)*(a.sitting?.10:.06),blend);
      elbow.rotation.x=T.MathUtils.lerp(elbow.rotation.x,a.sitting?-1.1:-.18-running*.9,blend);
      if(a.airborne){hip.rotation.x=T.MathUtils.lerp(hip.rotation.x,-.25,blend);knee.rotation.x=T.MathUtils.lerp(knee.rotation.x,.25+.4*T.MathUtils.smoothstep(a.vy||0,-2,2),blend);shoulder.rotation.x=T.MathUtils.lerp(shoulder.rotation.x,-.65,blend);elbow.rotation.x=T.MathUtils.lerp(elbow.rotation.x,-.7,blend);}
      if(using){const lift=reducedMotion?.9:.8+.2*Math.sin((serverNow-a.effect.useStart)*.006);shoulder.rotation.x=T.MathUtils.lerp(shoulder.rotation.x,i===1?-1.2:-.5,blend);elbow.rotation.x=T.MathUtils.lerp(elbow.rotation.x,i===1?-1.7*lift:-1.2,blend);}
      if(a.equipped==='umbrella'&&!a.sitting){shoulder.rotation.x=T.MathUtils.lerp(shoulder.rotation.x,i===1?-.86:-.06,blend);elbow.rotation.x=T.MathUtils.lerp(elbow.rotation.x,i===1?-1.02:-.12,blend);}
      a.cup.rotation.x=-a.legs[1].shoulder.rotation.x-a.legs[1].elbow.rotation.x+(sip?.15:0);
      a.bowl.rotation.x=-a.legs[0].shoulder.rotation.x-a.legs[0].elbow.rotation.x;
    });
  }

  const a=avatars.get(self);
  if(a){
    a.focusHeight=T.MathUtils.lerp(a.focusHeight??1.48,a.sitting?.98:1.48,blend);
    focus.copy(a.root.position);
    // Smooth takeoff and landing without adding lag to horizontal camera input.
    a.cameraY=T.MathUtils.lerp(a.cameraY??focus.y,focus.y,1-Math.exp(-23*dt));
    focus.y=a.cameraY+a.focusHeight;
    if(survey){focus.copy(survey);pitch=Math.max(.89,pitch);}
    offset.set(Math.sin(angle)*Math.cos(pitch),Math.sin(pitch),Math.cos(angle)*Math.cos(pitch));
    right.set(Math.cos(angle),0,-Math.sin(angle));up.crossVectors(offset,right);
    let limit=ridingBuggyId>=0?7.6:4.7;

    const probes=q==='low'?centerProbe:cameraProbes;
    if(survey){
      limit=survey.distance;
    }else if(lastCampusVersion===campus.version&&lastProbes===probes&&lastAspect===camera.aspect&&lastFocus.distanceToSquared(focus)<1e-10&&lastOffset.equals(offset)){
      limit=lastLimit;
    }else{
      collectRayCells(focus,offset,limit+.2,_localCells);
      for(const [h,v] of probes){
      probe.copy(focus).addScaledVector(right,h*Math.max(.12,.06*camera.aspect)).addScaledVector(up,v*.12);
      ray.set(probe,offset);ray.far=limit+.16;
      probeHits.length=0;
      const hit=ray.intersectObjects(_localCells,false,probeHits)[0];
      if(hit)limit=Math.min(limit,Math.max(.03,hit.distance-.16));
      }
      lastFocus.copy(focus);lastOffset.copy(offset);lastAspect=camera.aspect;lastProbes=probes;lastLimit=limit;
    }
    boom=survey?limit:Math.min(limit,T.MathUtils.lerp(boom,limit,1-Math.exp(-5*dt)));
    a.root.visible=boom>.48;
    if(a.nameLabel)a.nameLabel.visible=false;
    camera.position.copy(focus).addScaledVector(offset,boom);
    camera.lookAt(focus);
    camera.updateMatrixWorld();
    viewFrustum.setFromProjectionMatrix(viewMatrix.multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse));
    for(const other of avatars.values())if(other!==a){
      avatarBounds.center.copy(other.root.position);avatarBounds.center.y+=1.3;
      other.root.visible=viewFrustum.intersectsSphere(avatarBounds);
      if(other.nameLabel)other.nameLabel.visible=other.buggyId<0&&other.root.position.distanceToSquared(camera.position)>2.8**2&&other.root.position.distanceToSquared(a.root.position)<40**2;
    }
  }
  // Keep the high-quality shadow map on the active neighbourhood. An integer
  // texel grid prevents shimmering while the camera follows a moving buggy.
  if(sun.castShadow){
    const step=72/1024;
    const center=sun.target.position;
    center.copy(focus).applyQuaternion(shadowBasis.copy(sun.shadow.camera.quaternion).invert());
    center.multiplyScalar(1/step).round().multiplyScalar(step).applyQuaternion(sun.shadow.camera.quaternion);
    sun.position.copy(center).add(lightOffset);
  }
  skyDome.position.copy(camera.position);
  // Three traverses hidden descendants during matrix updates. Update only visible
  // scene roots, including newly visible characters, before rendering.
  scene.matrixWorldAutoUpdate=false;
  for(const node of scene.children)if(node.visible&&node!==plaza)node.updateMatrixWorld();
  renderer.render(scene,camera);
});
