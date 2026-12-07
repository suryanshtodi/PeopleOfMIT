import * as T from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
const host=document.querySelector('#world'),button=document.querySelector('#motion');
const renderer=new T.WebGLRenderer({antialias:true,alpha:false});renderer.setPixelRatio(Math.min(devicePixelRatio,1.25));host.append(renderer.domElement);
const scene=new T.Scene();scene.background=new T.Color(0x486c81);scene.fog=new T.Fog(0x486c81,65,130);scene.add(new T.HemisphereLight(0xa9d9f5,0x644735,2));const sun=new T.DirectionalLight(0xffd59c,2.2);sun.position.set(-30,35,12);scene.add(sun);
const camera=new T.PerspectiveCamera(43,1,.1,160);const model=(await new GLTFLoader().loadAsync('/plaza.glb')).scene;scene.add(model);
const floor=new T.Mesh(new T.PlaneGeometry(300,300),new T.MeshStandardMaterial({color:0x314a51,roughness:.9}));floor.rotation.x=-Math.PI/2;floor.position.y=-.1;scene.add(floor);
const positions=new Float32Array(900*3);for(let i=0;i<900;i++){positions[i*3]=(Math.random()-.5)*90;positions[i*3+1]=Math.random()*45;positions[i*3+2]=(Math.random()-.5)*90;}
const geo=new T.BufferGeometry();geo.setAttribute('position',new T.BufferAttribute(positions,3));const rain=new T.Points(geo,new T.PointsMaterial({color:0xd4e9ef,size:.065,transparent:true,opacity:.5}));scene.add(rain);
const media=matchMedia('(prefers-reduced-motion: reduce)');let paused=media.matches,phase=.4,last=0;
function resize(){const {width,height}=host.getBoundingClientRect();renderer.setSize(width,height,false);camera.aspect=width/height;camera.updateProjectionMatrix();render(0);}
function render(dt){if(!paused){phase+=dt*.025;for(let i=1;i<positions.length;i+=3){positions[i]-=dt*8;if(positions[i]<0)positions[i]=45;}geo.attributes.position.needsUpdate=true;}camera.position.set(Math.cos(phase)*48,30,Math.sin(phase)*48);camera.lookAt(0,1,0);renderer.render(scene,camera);}
function sync(){button.textContent=paused?'Animate scenery':'Pause scenery';button.setAttribute('aria-pressed',String(paused));}button.onclick=()=>{paused=!paused;sync();};media.onchange=()=>{paused=media.matches;sync();};sync();resize();addEventListener('resize',resize);
renderer.setAnimationLoop(time=>{const dt=Math.min(.05,(time-last)/1000);last=time;if(!document.hidden&&!paused)render(dt);});
document.addEventListener('visibilitychange',()=>{last=performance.now();});
