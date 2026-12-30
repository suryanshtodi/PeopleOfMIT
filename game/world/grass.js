// Grass around the player: instanced tufts in small square tiles; only visible tiles with something green are drawn, near ones first. The ground map says where grass grows and how tall.
import * as T from 'three';
import {G} from '../render/shared.js';
import {leafMaterial} from './plants.js';

const LAYERS=[ // spacing m, radius share, blades per tuft, height factor
  {step:.17,reach:.36,blades:5,segs:2,wide:1},
  {step:.34,reach:1,blades:6,segs:1,wide:1.9}
];
const TILE=12,GREEN=new Set(['grass','lawn_short','forest']);
function tuft(blades,segs,wide,seed){
  const p=[],n=[],u=[],ix=[];let s=seed;const R=()=>((s=Math.imul(s^s>>>15,s|1),s^=s+Math.imul(s^s>>>7,s|61),(s^s>>>14)>>>0)/4294967296);
  for(let b=0;b<blades;b++){const a=b/blades*6.283+R()*1.1,r=.55*Math.sqrt(R()),x=Math.cos(a*2.3)*r,z=Math.sin(a*2.3)*r,w=.0065*wide*(.7+.6*R()),h=.62+.38*R(),lean=.25+.55*R(),dx=Math.cos(a),dz=Math.sin(a),o=p.length/3;
    for(let i=0;i<=segs;i++){const t=i/(segs+1),k=w*(1-t*.55);for(const q of [-1,1]){p.push(x,t*h,z);n.push(-dz*q*k,lean*t*t*h,dx*q*k);u.push(dx,dz,t);}}
    p.push(x,h,z);n.push(0,lean*h,0);u.push(dx,dz,1);
    for(let i=0;i<segs;i++)ix.push(o+i*2,o+i*2+1,o+i*2+3,o+i*2,o+i*2+3,o+i*2+2);ix.push(o+segs*2,o+segs*2+1,o+segs*2+2);}
  return {p:new Float32Array(p),n:new Float32Array(n),u:new Float32Array(u),ix};
}
const VERT=/*glsl*/`
attribute vec3 aSide,aDir;attribute vec2 iCell;uniform highp sampler2D mGround;uniform vec4 mGroundP,mWind;uniform vec3 uEye;uniform vec4 uG;uniform sampler2D mNoise; // step, -, radius, inner radius
varying vec4 vTone;varying vec3 vGn;
float gH(vec2 a){vec3 q=fract(vec3(a.xyx)*.1031);q+=dot(q,q.yzx+33.33);return fract((q.x+q.y)*q.z);}
vec3 gBlade(){
  vec2 c=iCell,j=vec2(gH(c),gH(c+17.3)),at=(c+j)*uG.x;
  vec2 uv=(at-mGroundP.xy)*mGroundP.zw,px=mGroundP.zw;float d=distance(at,uEye.xz);
  vec2 g=textureLod(mGround,uv,0.).rg;                      // height, grassiness: 1 wild, .45 mown, .75 forest
  // all four neighbours must be green, so no blade stands on a kerb
  float m=min(g.g,min(min(textureLod(mGround,uv+vec2(px.x*.6,0.),0.).g,textureLod(mGround,uv-vec2(px.x*.6,0.),0.).g),min(textureLod(mGround,uv+vec2(0.,px.y*.6),0.).g,textureLod(mGround,uv-vec2(0.,px.y*.6),0.).g)));
  vec4 n=textureLod(mNoise,at/31.,0.),n2=textureLod(mNoise,at/7.3+.2,0.);
  float wild=smoothstep(.80,.97,g.g),wood=smoothstep(.55,.72,g.g)*(1.-wild);
  float fade=(1.-smoothstep(uG.z*.72,uG.z,d+gH(c+3.)*uG.z*.18))*smoothstep(uG.w*.72,uG.w,d+gH(c+3.)*uG.w*.18+.0001);
  float h=mix(mix(.050,.030,n2.g)+.02*gH(c+5.),.13+.30*n.r*n.r+.10*n2.g,wild);h=mix(h,(.06+.16*n2.r)*step(.52,n2.g+.35*gH(c+8.)),wood);
  h*=fade*smoothstep(.40,.44,m)*step(.001,mGroundP.z);
  float a=j.x*6.283,s=sin(a),k=cos(a);mat2 R=mat2(k,s,-s,k);float spread=uG.x*1.25;
  vec2 dir=R*aDir.xy,side=R*aSide.xz;float t=aDir.z,ph=dot(at,vec2(.21,.17));
  float gust=.45+.55*sin(mWind.w*1.35-dot(at,mWind.xy)*.33+n.g*3.),w=mWind.z*gust;
  vec2 bend=dir*aSide.y+mWind.xy*w*t*t*.75+vec2(sin(mWind.w*5.1+ph*23.),cos(mWind.w*4.3+ph*29.))*.10*mWind.z*t*t;
  float wid=mix(1.,1.7,wild)*(1.+d*.045);
  vec3 p=vec3(at.x,g.r,at.y)+vec3(R*position.xz*spread,0.).xzy+vec3(bend.x*h,position.y*h*(1.-.35*dot(bend,bend)),bend.y*h)+vec3(side.x,0.,side.y)*wid;
  if(h<.004)p=vec3(0.,-1e4,0.);
  vec3 lush=mix(vec3(.050,.105,.016),vec3(.085,.135,.026),gH(c+11.)),dry=vec3(.19,.165,.062),wd=mix(vec3(.055,.095,.022),vec3(.115,.15,.040),gH(c+12.));
  vec3 col=mix(lush,wd,max(wild,wood));col=mix(col,dry,smoothstep(.58,.86,n.g+.22*(n2.r-.5))*.60*(.35+.65*wild));
  vTone=vec4(col*(.55+.75*t),mix(.45,1.,t));
  vGn=normalize(vec3(dir.x*.45,1.,dir.y*.45));
  return p;
}`;
const FRAG=/*glsl*/`varying vec4 vTone;varying vec3 vGn;`;
export async function createGrass(ctx,{q,ground}){
  if(!ground.ok)return null;
  const root=new T.Group();root.name='grass';root.matrixAutoUpdate=false;ctx.scene.add(root);const eye={value:new T.Vector3()};let Q=q,meshes=[];
  function build(){
    for(const m of meshes){m.geometry.dispose();m.material.dispose();m.removeFromParent();}meshes=[];
    const {radius,density}=Q.grass;if(!radius)return;
    LAYERS.forEach((L,li)=>{
      const step=L.step/Math.sqrt(density),R=radius*L.reach,inner=li?radius*LAYERS[0].reach:0,n=Math.ceil((R*2/step/TILE+2)**2*.86)*TILE*TILE,t=tuft(Q.msaa?L.blades:4,L.segs,L.wide,li*7+3),g=new T.InstancedBufferGeometry();
      const nor=new Float32Array(t.p.length);for(let i=1;i<nor.length;i+=3)nor[i]=1;
      g.setAttribute('position',new T.BufferAttribute(t.p,3));g.setAttribute('normal',new T.BufferAttribute(nor,3));g.setAttribute('aSide',new T.BufferAttribute(t.n,3));g.setAttribute('aDir',new T.BufferAttribute(t.u,3));g.setIndex(t.ix);
      const cell=new T.InstancedBufferAttribute(new Int16Array(n*2),2);cell.setUsage(T.DynamicDrawUsage);g.setAttribute('iCell',cell);g.instanceCount=0;
      const u={mGround:G.mGround,mGroundP:G.mGroundP,mWind:G.mWind,mNoise:G.mNoise,uEye:eye,uG:{value:new T.Vector4(step,0,R,inner)}};
      const m=leafMaterial(false,u,VERT,'gBlade()','vec3(0.,1.,0.)',FRAG,'diffuseColor.rgb=vTone.rgb;mLeafThin=.75;float pAo=vTone.a,pa=1.;','grass');
      const own=m._obc;m.onBeforeCompile=function(sh){own.call(this,sh);sh.vertexShader=sh.vertexShader.replace('#include <project_vertex>','vNormal=normalMatrix*vGn;\n#include <project_vertex>');};
      const mesh=new T.Mesh(g,m);mesh.frustumCulled=mesh.matrixAutoUpdate=false;mesh.name='grass'+li;mesh.receiveShadow=true;mesh.castShadow=false;root.add(mesh);meshes.push(mesh);Object.assign(mesh.userData,{step,R,inner:inner*.7,cell,max:n,green:new Map(),key:''});
    });
  }
  build();
  const fr=new T.Frustum(),pm=new T.Matrix4(),ball=new T.Sphere();
  /** Something green within this tile? Remembered, since the ground never changes. */
  const green=(u,i,j,w)=>{const k=i*65536+j;let v=u.green.get(k);if(v===undefined){v=false;const x=i*w,z=j*w,m=Math.ceil(w)+1;for(let b=0;b<=m&&!v;b++)for(let a=0;a<=m&&!v;a++)v=GREEN.has(ground.kind(x+a*w/m,z+b*w/m));if(u.green.size>20000)u.green.clear();u.green.set(k,v);}return v;};
  function pick(m){
    const u=m.userData,w=u.step*TILE,e=eye.value,ci=Math.floor(e.x/w),cj=Math.floor(e.z/w),n=Math.ceil(u.R/w),list=[];
    for(let j=cj-n;j<=cj+n;j++)for(let i=ci-n;i<=ci+n;i++){const x=(i+.5)*w,z=(j+.5)*w,d=Math.hypot(x-e.x,z-e.z);if(d-w*.72>u.R||d+w*.72<u.inner||!green(u,i,j,w))continue;
      ball.center.set(x,ground.height(x,z)+.2,z);ball.radius=w*.75+.6;if(fr.intersectsSphere(ball))list.push([d,i,j]);}
    let key='';for(const t of list)key+=t[1]+','+t[2]+';';if(key===u.key)return;u.key=key;list.sort((a,b)=>a[0]-b[0]);
    const a=u.cell.array;let o=0;for(const [,i,j] of list){if(o/2+TILE*TILE>u.max)break;for(let y=0;y<TILE;y++)for(let x=0;x<TILE;x++){a[o++]=i*TILE+x;a[o++]=j*TILE+y;}}
    m.geometry.instanceCount=o/2;m.visible=o>0;u.cell.clearUpdateRanges();u.cell.addUpdateRange(0,o);u.cell.needsUpdate=true;}
  return {root,off:false,update(){ctx.camera.getWorldPosition(eye.value);const h=eye.value.y-ground.height(eye.value.x,eye.value.z);root.visible=!this.off&&h<Q.grass.radius*.8;if(!root.visible)return;
      const c=ctx.camera;fr.setFromProjectionMatrix(pm.multiplyMatrices(c.projectionMatrix,c.matrixWorldInverse));for(const m of meshes)pick(m);},
    setQuality(nq){Q=nq;build();},dispose(){for(const m of meshes){m.geometry.dispose();m.material.dispose();}root.removeFromParent();}};
}
