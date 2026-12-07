import * as T from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';

const host=document.querySelector('#world'),button=document.querySelector('#motion');
const isMobile=matchMedia('(pointer: coarse)').matches||innerWidth<760;
const renderer=new T.WebGLRenderer({antialias:!isMobile,alpha:false,powerPreference:'high-performance'});
renderer.setPixelRatio(Math.min(devicePixelRatio,isMobile?1.0:1.35));
renderer.toneMapping=T.ACESFilmicToneMapping;
renderer.toneMappingExposure=1.08;
host.append(renderer.domElement);

const scene=new T.Scene();
scene.background=new T.Color(0x1b3749);
scene.fog=new T.FogExp2(0x28495c,0.0075);
scene.add(new T.HemisphereLight(0x9fd0ea,0x5a3e2e,1.85));
const sun=new T.DirectionalLight(0xffcb88,2.4);
sun.position.set(-34,32,18);
scene.add(sun);

const camera=new T.PerspectiveCamera(42,1,.2,150);
const model=(await new GLTFLoader().loadAsync('/plaza.glb')).scene;
scene.add(model);

// Lightweight monsoon drizzle particles (half count on mobile for steady 60 FPS).
const dropCount=isMobile?260:480;
const positions=new Float32Array(dropCount*3);
for(let i=0;i<dropCount;i++){
  positions[i*3]=(Math.random()-.5)*80;
  positions[i*3+1]=Math.random()*38;
  positions[i*3+2]=(Math.random()-.5)*80;
}
const geo=new T.BufferGeometry();
geo.setAttribute('position',new T.BufferAttribute(positions,3));
const rain=new T.Points(geo,new T.PointsMaterial({color:0xdbeff5,size:.065,transparent:true,opacity:.45,depthWrite:false}));
scene.add(rain);

const media=matchMedia('(prefers-reduced-motion: reduce)');
let paused=media.matches,phase=2.8,last=0;
function resize(){
  const {width,height}=host.getBoundingClientRect();
  if(!width||!height)return;
  renderer.setSize(width,height,false);
  camera.aspect=width/height;
  camera.updateProjectionMatrix();
  render(0);
}
function render(dt){
  if(!paused){
    phase+=dt*.032;
    for(let i=1;i<positions.length;i+=3){
      positions[i]-=dt*7.5;
      if(positions[i]<0)positions[i]=38;
    }
    geo.attributes.position.needsUpdate=true;
  }
  camera.position.set(Math.cos(phase)*44,22+Math.sin(phase*.7)*3,Math.sin(phase)*44);
  camera.lookAt(-3,2.2,-3);
  renderer.render(scene,camera);
}
function sync(){
  button.textContent=paused?'Animate scenery':'Pause scenery';
  button.setAttribute('aria-pressed',String(paused));
}
button.onclick=()=>{paused=!paused;sync();};
media.onchange=()=>{paused=media.matches;sync();};
sync();resize();
addEventListener('resize',resize);
renderer.setAnimationLoop(time=>{
  const dt=Math.min(.05,(time-last)/1000);
  last=time;
  if(!document.hidden&&!paused)render(dt);
});
document.addEventListener('visibilitychange',()=>{last=performance.now();});
