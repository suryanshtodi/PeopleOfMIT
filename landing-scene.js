import * as T from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {createMonsoonWeather} from './weather.js';

const host=document.querySelector('#world'),button=document.querySelector('#motion'),sceneStatus=document.querySelector('#scene-status');
const isMobile=matchMedia('(pointer: coarse)').matches||innerWidth<760;
const renderer=new T.WebGLRenderer({antialias:!isMobile,alpha:false,powerPreference:'high-performance'});
renderer.setPixelRatio(Math.min(devicePixelRatio,isMobile?1.0:1.35));
renderer.toneMapping=T.ACESFilmicToneMapping;
renderer.toneMappingExposure=1.08;
host.append(renderer.domElement);

const scene=new T.Scene();
scene.background=new T.Color(0x1b3749);
scene.fog=new T.FogExp2(0x28495c,0.0075);
const hemi=new T.HemisphereLight(0x9fd0ea,0x5a3e2e,1.85);
scene.add(hemi);
const sun=new T.DirectionalLight(0xffcb88,2.4);
sun.position.set(-34,32,18);
scene.add(sun);

const camera=new T.PerspectiveCamera(42,1,.2,150);
const model=(await new GLTFLoader().loadAsync('/plaza.glb')).scene;
scene.add(model);

const weather=createMonsoonWeather(scene,{
  maxDrops:isMobile?750:1500,
  maxRipples:isMobile?120:240,
  boxWidth:64,
  boxHeight:30,
  courtyardRadius:19.3,
  floorY:0.614,
  shelterOverhangs:true,
  initialTime:42
});
weather.setQualityRatio(isMobile?0.55:0.88);

// Pre-allocated dusk atmosphere endpoints (zero GC per frame).
const DUSK={
  clearBg:new T.Color(0x1f3f53),stormBg:new T.Color(0x122634),
  clearFog:new T.Color(0x2b4e62),stormFog:new T.Color(0x1c3442),
  clearHemiSky:new T.Color(0xa6d6ee),stormHemiSky:new T.Color(0x789cb0),
  clearHemiGnd:new T.Color(0x634433),stormHemiGnd:new T.Color(0x3f332c),
  clearSun:new T.Color(0xffcb88),stormSun:new T.Color(0x9eb8c9),
  clearRain:new T.Color(0xdaf0f7),stormRain:new T.Color(0xb6d1df)
};

const media=matchMedia('(prefers-reduced-motion: reduce)');
let paused=media.matches,phase=2.8,last=0,lastLabel='';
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
  }
  const wx=weather.update(dt,{anchorX:0,anchorZ:0,reducedMotion:media.matches,paused});
  const oc=wx.overcast;
  scene.background.lerpColors(DUSK.clearBg,DUSK.stormBg,oc);
  scene.fog.color.lerpColors(DUSK.clearFog,DUSK.stormFog,oc);
  scene.fog.density=T.MathUtils.lerp(0.0068,0.0124,oc);
  hemi.color.lerpColors(DUSK.clearHemiSky,DUSK.stormHemiSky,oc);
  hemi.groundColor.lerpColors(DUSK.clearHemiGnd,DUSK.stormHemiGnd,oc);
  hemi.intensity=T.MathUtils.lerp(1.9,1.35,oc);
  sun.color.lerpColors(DUSK.clearSun,DUSK.stormSun,oc);
  sun.intensity=T.MathUtils.lerp(2.45,1.05,oc);
  weather.rainMat.uniforms.uColor.value.lerpColors(DUSK.clearRain,DUSK.stormRain,oc);
  weather.rainMat.uniforms.uOpacity.value=T.MathUtils.lerp(0.28,0.48,wx.rain);
  weather.rippleMat.uniforms.uOpacity.value=T.MathUtils.lerp(0.32,0.52,wx.rain);
  if(sceneStatus&&wx.label!==lastLabel){
    lastLabel=wx.label;
    sceneStatus.textContent=`Student Plaza at dusk · ${wx.label}`;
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
