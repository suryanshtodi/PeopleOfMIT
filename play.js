import * as T from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {chooseAccount,createPilotMenu} from './pilot-ui.js';
let menuOpen=false,updateMenu=()=>{},roomEpoch='';
const reducedMotion=matchMedia('(prefers-reduced-motion: reduce)').matches;

const status=document.querySelector('#status'),action=document.querySelector('#action'),pad=document.querySelector('#pad');
const renderer=new T.WebGLRenderer({antialias:true});document.body.append(renderer.domElement);
const scene=new T.Scene();scene.background=new T.Color(0xc5dfe0);
scene.add(new T.HemisphereLight(0xfff7e8,0xb29b80,2));
const sun=new T.DirectionalLight(0xffefd7,2);sun.position.set(-16,35,20);scene.add(sun);
const camera=new T.PerspectiveCamera(55,1,.08,140);
function resize(){renderer.setPixelRatio(Math.min(devicePixelRatio,1.5));renderer.setSize(innerWidth,innerHeight);camera.aspect=innerWidth/innerHeight;camera.updateProjectionMatrix();}
resize();addEventListener('resize',resize);
const plaza=(await new GLTFLoader().loadAsync('/plaza.glb')).scene;scene.add(plaza);
const canteenMarker=new T.Mesh(new T.CylinderGeometry(1.2,1.2,.04,32),new T.MeshStandardMaterial({color:0xffa132,emissive:0x583000}));canteenMarker.position.set(-15.94,1.27,-14.87);scene.add(canteenMarker);
function label(text){const canvas=document.createElement('canvas');canvas.width=512;canvas.height=96;const ctx=canvas.getContext('2d');ctx.fillStyle='#fff6df';ctx.fillRect(0,0,512,96);ctx.fillStyle='#352820';ctx.font='bold 32px sans-serif';ctx.textAlign='center';ctx.fillText(text.slice(0,32),256,59);const map=new T.CanvasTexture(canvas);const sprite=new T.Sprite(new T.SpriteMaterial({map,depthTest:true}));sprite.scale.set(2.3,.43,1);return sprite;}
const canteenSign=label('CHAI & NOODLES');canteenSign.position.set(-17.55,3.2,-16.37);scene.add(canteenSign);
const counter=new T.Mesh(new T.BoxGeometry(2,.9,.6),new T.MeshStandardMaterial({color:0x985337}));counter.position.set(-17.55,1.69,-16.37);counter.rotation.y=-.82;scene.add(counter);
const menuSign=label('Chai 10   Noodles 15');menuSign.position.set(-15.94,2.8,-14.87);scene.add(menuSign);
// Partition triangles once so the five camera probes only visit nearby geometry.
plaza.updateMatrixWorld(true);
const cells=new Map(),vertex=new T.Vector3();
plaza.traverse(mesh=>{
 if(!mesh.isMesh)return;
 const geo=mesh.geometry,groups=new Map(),indices=geo.index,positions=geo.attributes.position;
 for(let i=0;i<indices.count;i+=3){
   const id=indices.getX(i);vertex.fromBufferAttribute(positions,id);
   const key=Math.floor(vertex.x/4)+','+Math.floor(vertex.z/4);
   if(!groups.has(key))groups.set(key,[]);groups.get(key).push(id,indices.getX(i+1),indices.getX(i+2));
 }
 for(const [key,ids] of groups){const g=new T.BufferGeometry();g.setAttribute('position',positions);g.setIndex(ids);
 g.boundingBox=new T.Box3();for(const id of ids)g.boundingBox.expandByPoint(vertex.fromBufferAttribute(positions,id));
 g.boundingSphere=g.boundingBox.getBoundingSphere(new T.Sphere());
 const proxy=new T.Mesh(g,new T.MeshBasicMaterial({side:T.DoubleSide}));proxy.matrixWorld.copy(mesh.matrixWorld);
 if(!cells.has(key))cells.set(key,[]);cells.get(key).push(proxy);}
});
const cameraMeshes=[...cells.values()].flat();
const keys=new Set(),avatars=new Map();let token='',self,angle=-1.9,stickX=0,stickY=0,queued='',seated=false;
function part(parent,color,size,pos){
 const mesh=new T.Mesh(new T.BoxGeometry(...size),new T.MeshStandardMaterial({color}));mesh.position.set(...pos);parent.add(mesh);return mesh;
}
function avatar(id){
 const root=new T.Group(),body=new T.Group();root.add(body);scene.add(root);
 const shirt=id===1?0x343b3a:0x80708c,skin=0xad7959;
 const trousers=id===1?0x85785c:0x414b55;
 function oval(parent,color,size,pos){
   const mesh=new T.Mesh(new T.SphereGeometry(1,12,9),new T.MeshStandardMaterial({color}));
   mesh.scale.set(...size);mesh.position.set(...pos);parent.add(mesh);return mesh;
 }
 // Boxy dropped-shoulder tee with a broad hem and small chest print.
 part(body,shirt,[.53,.46,.32],[0,1.21,0]);
 oval(body,shirt,[.265,.105,.16],[0,1.43,0]);
 part(body,shirt,[.54,.045,.33],[0,.975,0]);
 part(body,trousers,[.44,.15,.26],[0,.895,0]);
 part(body,0xe0d5b4,[.09,.035,.008],[-.14,1.3,.165]);
 part(body,0xe0d5b4,[.06,.012,.008],[-.14,1.265,.165]);
 oval(body,skin,[.085,.10,.085],[0,1.49,0]);oval(body,skin,[.155,.19,.143],[0,1.65,0]);
 for(const side of [-1,1])oval(body,skin,[.032,.055,.035],[side*.153,1.64,0]);
 // A small silver ear stud and short necklace.
 oval(body,0xc5c9c6,[.013,.013,.013],[-.18,1.62,.013]);
 const chain=new T.Mesh(new T.TorusGeometry(.098,.006,4,20,Math.PI),new T.MeshStandardMaterial({color:0xc5c9c6,metalness:.4,roughness:.5}));
 chain.rotation.z=Math.PI;chain.position.set(0,1.45,.16);body.add(chain);
 for(const x of [-.064,.064]){
   oval(body,0x312521,[.018,.015,.013],[x,1.665,.141]);
   part(body,0x382720,[.046,.012,.012],[x,1.697,.14]);
 }
 oval(body,skin,[.024,.036,.027],[0,1.628,.145]);
 part(body,0x764d41,[.064,.009,.011],[0,1.576,.139]);
 oval(body,0x241e1a,[.186,.117,.163],[0,1.76,-.012]);
 const curl=new T.InstancedMesh(new T.IcosahedronGeometry(.053,1),new T.MeshStandardMaterial({color:0x29211d,roughness:1}),44);
 const matrix=new T.Matrix4();
 for(let i=0;i<44;i++){const h=(i+.5)/44,r=Math.sqrt(1-h*h),a=i*2.4;
 const size=.8+(i%5)*.09;
 matrix.makeScale(size,size,size);matrix.setPosition(.174*r*Math.cos(a),1.738+.104*h,-.013+.153*r*Math.sin(a));
 curl.setMatrixAt(i,matrix);}
 body.add(curl);
 const legs=[-.14,.14].map(x=>{const hip=new T.Group();hip.position.set(x,.84,0);body.add(hip);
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
 return {hip,knee,shoulder,elbow};});
 const cup=new T.Group();legs[1].elbow.add(cup);cup.position.set(0,-.22,.09);
 cup.add(new T.Mesh(new T.CylinderGeometry(.065,.05,.12,12),new T.MeshStandardMaterial({color:0xd59c60})));
 const tea=new T.Mesh(new T.CylinderGeometry(.059,.059,.006,12),new T.MeshStandardMaterial({color:0x714323}));tea.position.y=.061;cup.add(tea);
 const bowl=new T.Group();legs[0].elbow.add(bowl);bowl.position.set(0,-.22,.1);
 const dish=new T.Mesh(new T.SphereGeometry(.12,12,8,0,Math.PI*2,0,Math.PI/2),new T.MeshStandardMaterial({color:0xf4e9cf,side:T.DoubleSide}));dish.rotation.x=Math.PI;bowl.add(dish);
 for(let i=0;i<5;i++){const noodle=part(bowl,0xe3b751,[.14,.012,.012],[0,.005,i*.025-.05]);noodle.rotation.y=i*.55;}
 const spoon=new T.Group();legs[1].elbow.add(spoon);spoon.position.set(0,-.22,.09);part(spoon,0xb8c4c8,[.018,.02,.17],[0,0,.04]);oval(spoon,0xb8c4c8,[.035,.012,.05],[0,0,.13]);
 const umbrella=new T.Group();body.add(umbrella);umbrella.position.set(.28,.84,-.08);umbrella.add(new T.Mesh(new T.ConeGeometry(.10,.08,8),new T.MeshStandardMaterial({color:0xe89b39})));part(umbrella,0x503d2e,[.012,.16,.012],[0,-.08,0]);
 const napLabel=label('z z z');napLabel.scale.set(.5,.12,1);napLabel.position.set(.25,2.02,0);root.add(napLabel);
 for(const prop of [cup,bowl,spoon,umbrella,napLabel])prop.visible=false;
 return {root,body,legs,cup,bowl,spoon,umbrella,napLabel,target:new T.Vector3(),phase:0,speed:0,yaw:0};
}
function reset(){keys.clear();stickX=stickY=0;pad.firstElementChild.style.transform='';}
addEventListener('blur',reset);document.addEventListener('visibilitychange',reset);
onkeydown=e=>{if(menuOpen)return;if(e.code.startsWith('Arrow'))e.preventDefault();keys.add(e.code);if(e.code==='KeyE'&&!e.repeat)action.click();};onkeyup=e=>keys.delete(e.code);
action.onclick=()=>{queued=seated?'stand':'sit';action.disabled=true;};
function joystick(e){const r=pad.getBoundingClientRect();stickX=(e.clientX-r.left-r.width/2)/42;stickY=(e.clientY-r.top-r.height/2)/42;const n=Math.max(1,Math.hypot(stickX,stickY));stickX/=n;stickY/=n;pad.firstElementChild.style.transform='translate('+stickX*30+'px,'+stickY*30+'px)';}
let movementPointer=null;
function releaseStick(){movementPointer=null;stickX=stickY=0;pad.firstElementChild.style.transform='';}
pad.onpointerdown=e=>{if(movementPointer!==null)return;movementPointer=e.pointerId;pad.setPointerCapture(e.pointerId);joystick(e);};
pad.onpointermove=e=>{if(e.pointerId===movementPointer)joystick(e);};
pad.onpointerup=pad.onpointercancel=pad.onlostpointercapture=e=>{if(e.pointerId===movementPointer)releaseStick();};
const canvas=renderer.domElement;let previous=0,previousY=0,pitch=.44,mobileRun=false;
const jump=document.createElement('button');jump.textContent='Jump';document.querySelector('footer').prepend(jump);jump.onclick=()=>queued='jump';
addEventListener('keydown',e=>{if(!menuOpen&&e.code==='Space'){e.preventDefault();if(!e.repeat)queued='jump';}});
document.querySelector('#run').onclick=e=>{mobileRun=!mobileRun;e.currentTarget.setAttribute('aria-pressed',String(mobileRun));};
const cameraHint=document.querySelector('#camera-hint');
function look(horizontal,vertical){
 angle-=horizontal*.007;
 pitch=T.MathUtils.clamp(pitch+vertical*.006,-1.2,1.48);
}
function captureFailed(){
 cameraHint.textContent='Mouse capture unavailable here. Drag to look, or open this address in your browser.';
}
canvas.onpointerdown=e=>{
 if(e.pointerType==='mouse'&&e.button===0&&canvas.requestPointerLock){
   if(document.pointerLockElement!==canvas){
     try{canvas.requestPointerLock()?.catch(captureFailed);}catch{captureFailed();}
   }
 }
 canvas.setPointerCapture(e.pointerId);previous=e.clientX;previousY=e.clientY;
};
canvas.onpointermove=e=>{
 if(document.pointerLockElement===canvas)return;
 if(canvas.hasPointerCapture(e.pointerId)){
   look(e.clientX-previous,e.clientY-previousY);
   previous=e.clientX;previousY=e.clientY;
 }
};
document.addEventListener('mousemove',e=>{
 if(document.pointerLockElement===canvas)look(e.movementX,e.movementY);
});
document.addEventListener('pointerlockchange',()=>{
 const captured=document.pointerLockElement===canvas;
 cameraHint.textContent=captured?'Move mouse to look · Escape releases cursor':'Click the plaza to capture mouse · Escape releases cursor';
 if(!captured)reset();
});
document.addEventListener('pointerlockerror',captureFailed);
async function post(path){return fetch(path,{method:'POST',headers:{'x-plaza':'1',authorization:token},cache:'no-store',signal:AbortSignal.timeout(2000)});}
let sequence=0,inFlight=0,lastSnapshot=0,clockOffset=Infinity,renderClock=0,networkDelay=100;
let actionSequence=0,pendingAction=null;
async function enter(){const selected=await chooseAccount();const r=await post('/join?account='+selected);if(!r.ok){status.textContent=(await r.json()).error||'Could not join. Reload to try again.';return false;}({token,id:self}=await r.json());updateMenu=createPilotMenu(token,open=>{menuOpen=open;reset();});return true;}
async function tick(){
 if(inFlight>=6)return;
 inFlight++;const sent=performance.now();
 try{
 const x=stickX+Number(keys.has('KeyD')||keys.has('ArrowRight'))-Number(keys.has('KeyA')||keys.has('ArrowLeft'));
 const z=stickY+Number(keys.has('KeyS')||keys.has('ArrowDown'))-Number(keys.has('KeyW')||keys.has('ArrowUp'));
 if(queued){pendingAction={id:++actionSequence,command:queued};queued='';}
 const cmd=pendingAction?.command??'',actionId=pendingAction?.id??0;
 const sprint=mobileRun||keys.has('ShiftLeft')||keys.has('ShiftRight');
 const r=await post('/tick?'+new URLSearchParams({...(roomEpoch?{epoch:roomEpoch}:{}),seq:++sequence,actionId,x:x*Math.cos(angle)+z*Math.sin(angle),z:z*Math.cos(angle)-x*Math.sin(angle),action:cmd,sprint:sprint?'1':'0'}));
 if(r.status===401){status.textContent='Session expired. Reload to join again.';return;}
 const state=await r.json();
 updateMenu(state);
 if(pendingAction&&state.actionAck>=pendingAction.id)pendingAction=null;
 if(state.time<=lastSnapshot)return;
 if(roomEpoch&&roomEpoch!==state.epoch){for(const a of avatars.values()){scene.remove(a.root);a.root.traverse(o=>{o.geometry?.dispose();o.material?.map?.dispose();o.material?.dispose();});}avatars.clear();pendingAction=null;queued='';reset();renderClock=0;}
 roomEpoch=state.epoch;
 lastSnapshot=state.time;
 const received=performance.now();clockOffset=Math.min(clockOffset,received-state.time);
 networkDelay=T.MathUtils.lerp(networkDelay,Math.min(500,100+(received-sent)*.35),.1);
 if(!renderClock)renderClock=state.time-networkDelay;
 for(const p of state.players){let a=avatars.get(p.id);if(a&&a.shirt!==p.shirt){scene.remove(a.root);a.root.traverse(o=>{o.geometry?.dispose();o.material?.dispose();});avatars.delete(p.id);a=null;}if(!a){a=avatar(p.shirt==='charcoal'?1:2);a.shirt=p.shirt;avatars.set(p.id,a);a.root.position.set(p.x,p.y,p.z);}a.effect=p.effect;
 a.umbrella.visible=p.umbrella;
 a.samples??=[];a.samples.push({time:state.time,pos:new T.Vector3(p.x,p.y,p.z),yaw:p.yaw,sitting:p.seat>=0,airborne:p.airborne,vy:p.vy});if(a.samples.length>40)a.samples.shift();
 if(a.name!==p.name){if(a.nameLabel){a.root.remove(a.nameLabel);a.nameLabel.material.map.dispose();a.nameLabel.material.dispose();}a.nameLabel=label(p.name);a.nameLabel.scale.set(1.25,.24,1);a.nameLabel.position.y=2.15;a.root.add(a.nameLabel);a.name=p.name;}
 if(p.id===self){seated=p.seat>=0;action.disabled=!seated&&!state.tier;action.textContent=seated?'Stand up':state.tier?'Sit · tier '+state.tier:'Approach the steps';}}
 for(const [id,a] of avatars)if(!state.players.some(p=>p.id===id)){scene.remove(a.root);a.root.traverse(o=>{o.geometry?.dispose();o.material?.dispose();});avatars.delete(id);}
 status.textContent=(state.players.find(p=>p.id===self)?.name||'Student')+' · '+state.players.length+'/16 in plaza'+(state.nearShop?' · Canteen nearby':'');
 }catch{status.textContent='Reconnecting…';action.disabled=true;}finally{inFlight--;}
}
addEventListener('pagehide',()=>{if(token)fetch('/leave',{method:'POST',headers:{'x-plaza':'1',authorization:token},keepalive:true}).catch(()=>{});});
if(await enter()){tick();setInterval(tick,50);}
for(const type of ['keydown','keyup'])addEventListener(type,e=>{if(!menuOpen&&!e.repeat&&/^(Key[WASD]|Arrow|Shift|Space)/.test(e.code))tick();});
const ray=new T.Raycaster(),focus=new T.Vector3(),offset=new T.Vector3();
let lastTime=performance.now(),boom=4.7;
const probe=new T.Vector3(),right=new T.Vector3(),up=new T.Vector3();
renderer.setAnimationLoop(time=>{
 const dt=T.MathUtils.clamp((time-lastTime)/1000,.001,.075),blend=1-Math.exp(-12*dt);lastTime=time;
 // A monotonic server-time playhead avoids rewinds when packet latency changes.
 renderClock+=Math.min(dt*1100,Math.max(0,time-clockOffset-networkDelay-renderClock));
 for(const a of avatars.values()){
 const samples=a.samples,local=a===avatars.get(self),renderAt=local?(samples?.at(-1)?.time??renderClock):renderClock;
 if(samples?.length){while(samples.length>1&&samples[1].time<=renderAt)samples.shift();
 const [first,next]=samples;a.target.copy(first.pos);a.yaw=first.yaw;a.sitting=first.sitting;a.airborne=first.airborne;a.vy=first.vy;
 if(next){const alpha=T.MathUtils.clamp((renderAt-first.time)/(next.time-first.time||1),0,1);
 a.target.lerp(next.pos,alpha);
 a.yaw+=Math.atan2(Math.sin(next.yaw-first.yaw),Math.cos(next.yaw-first.yaw))*alpha;
 if(next.sitting!==first.sitting)a.sitting=next.sitting;}}
 const pos=a.root.position;
 // Bound catch-up after a stalled frame instead of visibly teleporting.
 const correction=a.target.clone().sub(pos).multiplyScalar(local?1-Math.exp(-24*dt):blend).clampLength(0,Math.min(.28,9*dt));
 const distance=Math.hypot(correction.x,correction.z);
 pos.add(correction);const turn=a.yaw-a.root.rotation.y;
 a.root.rotation.y+=Math.atan2(Math.sin(turn),Math.cos(turn))*blend;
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
 if(a.airborne){hip.rotation.x=T.MathUtils.lerp(hip.rotation.x,-.25,blend);knee.rotation.x=T.MathUtils.lerp(knee.rotation.x,(a.vy||0)>0?.65:.25,blend);shoulder.rotation.x=T.MathUtils.lerp(shoulder.rotation.x,-.65,blend);elbow.rotation.x=T.MathUtils.lerp(elbow.rotation.x,-.7,blend);}
 if(using){const lift=reducedMotion?.9:.8+.2*Math.sin((serverNow-a.effect.useStart)*.006);shoulder.rotation.x=T.MathUtils.lerp(shoulder.rotation.x,i===1?-1.2:-.5,blend);elbow.rotation.x=T.MathUtils.lerp(elbow.rotation.x,i===1?-1.7*lift:-1.2,blend);}
 a.cup.rotation.x=-a.legs[1].shoulder.rotation.x-a.legs[1].elbow.rotation.x+(sip?.15:0);
 a.bowl.rotation.x=-a.legs[0].shoulder.rotation.x-a.legs[0].elbow.rotation.x;
 });}
 const a=avatars.get(self);if(a){
 a.focusHeight=T.MathUtils.lerp(a.focusHeight??1.48,a.sitting?.98:1.48,blend);
 focus.copy(a.root.position);focus.y+=a.focusHeight;
 offset.set(Math.sin(angle)*Math.cos(pitch),Math.sin(pitch),Math.cos(angle)*Math.cos(pitch));
 right.set(Math.cos(angle),0,-Math.sin(angle));up.crossVectors(offset,right);
 let limit=4.7;
 for(const [h,v] of [[0,0],[-1,-1],[1,-1],[-1,1],[1,1]]){
 probe.copy(focus).addScaledVector(right,h*Math.max(.12,.06*camera.aspect)).addScaledVector(up,v*.12);
 ray.set(probe,offset);ray.far=limit+.16;const hit=ray.intersectObjects(cameraMeshes,false)[0];
 if(hit)limit=Math.min(limit,Math.max(.03,hit.distance-.16));}
 // Keep one continuous focus; switching to a raised focus at a threshold
 // caused camera popping and bypassed the four corner collision probes.
 boom=Math.min(limit,T.MathUtils.lerp(boom,limit,1-Math.exp(-5*dt)));
 a.root.visible=boom>.48;camera.position.copy(focus).addScaledVector(offset,boom);camera.lookAt(focus);}
 renderer.render(scene,camera);
});
