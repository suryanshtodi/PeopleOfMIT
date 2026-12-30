// Rain around the camera, splashes on whatever the drops hit, lightning and its thunder.
import * as T from 'three';
import {G,NOISE} from './shared.js';

const LIGHT=/*glsl*/`
uniform highp usampler2D mLampG;uniform highp sampler2D mLampD;uniform vec4 mLampP,mWet,mCoverP;uniform highp sampler2D mCover;uniform sampler2D mSky;uniform vec3 uKey;
vec3 lampsAt(vec3 p,int n){vec3 c=vec3(0.);if(mLampP.w<=0.)return c;ivec2 g=ivec2(floor((p.xz-mLampP.xy)*mLampP.z));if(any(lessThan(g,ivec2(0)))||any(greaterThanEqual(g,ivec2(64))))return c;
  for(int k=0;k<n;k++){uint id=texelFetch(mLampG,ivec2(g.x*2+(k>>2),g.y),0)[k&3];if(id==0u)break;vec4 a=texelFetch(mLampD,ivec2(0,int(id)),0),b=texelFetch(mLampD,ivec2(1,int(id)),0);vec3 l=a.xyz-p;float d=dot(l,l),q=d/(a.w*a.w);if(q>=1.)continue;
    c+=b.rgb*((1.-q*q)*(1.-q*q)*mLampP.w/(d+.5))*mix(1.,smoothstep(-.05,.45,l.y*inversesqrt(d)),b.w);}return c;}
float topAt(vec2 xz){vec2 u=(xz-mCoverP.xy)*mCoverP.z+.5;if(mCoverP.w<.5||any(greaterThan(abs(u-.5),vec2(.495))))return -1e3;return textureLod(mCover,u,0.).r;}
vec3 skyAvg(){return mix(textureLod(mSky,vec2(.25,.70),0.).rgb,textureLod(mSky,vec2(.75,.70),0.).rgb,.5);}
`;
const RAIN_V=/*glsl*/`
in vec4 iR;uniform vec3 uEye,uVel;uniform vec4 uBox;uniform float uT,uPx;out vec3 vC;out vec2 vQ;out float vA; // box: near size, far size, share of far drops
${NOISE}${LIGHT}
void main(){
  float far=step(1.-uBox.z,iR.w),S=mix(uBox.x,uBox.y,far);vec3 vel=uVel*(.85+.3*iR.w);
  vec3 p=mod(iR.xyz*S+vel*uT-uEye,S)-.5*S;vec3 w=p+uEye;                     // wraps with the camera
  float top=topAt(w.xz);
  vec3 view=normalize(p),dir=normalize(vel),side=normalize(cross(dir,view));float d=length(p),L=mix(.34,1.5,far)*(.7+.6*iR.x),W=max(mix(.0016,.0045,far),d*uPx*.62);
  float edge=1.-smoothstep(S*.36,S*.5,max(abs(p.x),max(abs(p.y),abs(p.z))));
  vA=edge*smoothstep(.25,.9,d)*min(1.,mix(.0016,.0045,far)/(d*uPx*.62))*step(iR.y,uBox.w)*step(top+.05,w.y);
  vec3 lamp=lampsAt(w,4);vC=skyAvg()*.85+uKey*.05+lamp*.30;
  vQ=position.xy;vec3 q=p+side*position.x*W+dir*position.y*L*.5;gl_Position=vA<=.001?vec4(2.,2.,2.,1.):projectionMatrix*vec4(mat3(viewMatrix)*q,1.);
}`;
const RAIN_F=/*glsl*/`precision highp float;in vec3 vC;in vec2 vQ;in float vA;layout(location=0) out vec4 o;uniform float uGain;
void main(){float a=(1.-vQ.x*vQ.x)*(1.-abs(vQ.y))*vA*uGain;o=vec4(vC*a,a*.55);}`;
const DROP_V=/*glsl*/`
in vec4 iR;uniform vec3 uEye;uniform float uT,uRain,uPx;out vec3 vC;out vec2 vQ;flat out vec2 vL;
${NOISE}${LIGHT}
void main(){
  float life=.20+.12*iR.w,k=uT/life+iR.z*7.,cyc=floor(k),t=k-cyc;vec2 h=mHash2(vec2(cyc,iR.w*731.)+iR.xy*97.);
  const float S=30.;vec2 xz=mod(h*S-uEye.xz,S)-.5*S+uEye.xz;float y=topAt(xz);vec3 p=vec3(xz.x,y+.012,xz.y)-uEye;float d=length(p);
  float on=step(iR.w,uRain)*(1.-smoothstep(S*.3,S*.5,d))*step(-900.,y);
  float r=mix(.05,.11,iR.x),grow=mix(.35,1.,sqrt(t));vec3 right=normalize(vec3(-p.z,0.,p.x)+1e-5);
  vQ=position.xy;vL=vec2(t,on*min(1.,r/(d*uPx*3.)));
  vec3 q=p+right*position.x*r*grow+vec3(0.,(position.y*.5+.5)*r*1.1,0.);
  vC=skyAvg()*.75+uKey*.05+lampsAt(p+uEye+vec3(0.,.1,0.),4)*.34;
  gl_Position=vL.y<=.01?vec4(2.,2.,2.,1.):projectionMatrix*vec4(mat3(viewMatrix)*q,1.);
}`;
const DROP_F=/*glsl*/`precision highp float;in vec3 vC;in vec2 vQ;flat in vec2 vL;layout(location=0) out vec4 o;
void main(){vec2 p=vec2(vQ.x,vQ.y*.5+.5);float t=vL.x,a=0.; // a crown of small drops thrown outwards, over a flat ring
  for(int i=0;i<5;i++){float s=(float(i)-2.)*.42,up=(1.-abs(s)*.45)*(2.6*t-2.7*t*t);vec2 c=vec2(s*(.25+.95*t),max(up,0.)*.9);a+=exp(-dot(p-c,p-c)*260.);}
  float r=length(vec2(p.x,p.y*4.));a+=.55*exp(-pow((r-t*.95)*9.,2.))*(1.-t);a*=(1.-t*t)*vL.y;o=vec4(vC*a,a*.4);}`;
const BOLT_V=/*glsl*/`in vec3 aSide;out float vS;uniform float uW;void main(){vS=aSide.z;vec4 a=viewMatrix*vec4(position,1.);a.x+=aSide.x*uW*(-a.z);gl_Position=projectionMatrix*a;}`;
const BOLT_F=/*glsl*/`precision highp float;in float vS;uniform float uI;layout(location=0) out vec4 o;void main(){float c=exp(-vS*vS*9.),g=exp(-vS*vS*1.6)*.12;o=vec4((vec3(1.)*c+vec3(.45,.55,1.)*g)*uI,0.);}`;

export async function createWeather(ctx,{q}){
  const {scene,camera,clock,bus}=ctx,W={flash:0},over={transparent:true,depthWrite:false,fog:false,toneMapped:false,glslVersion:T.GLSL3,side:T.DoubleSide,
    blending:T.CustomBlending,blendEquation:T.AddEquation,blendSrc:T.OneFactor,blendDst:T.OneMinusSrcAlphaFactor,blendSrcAlpha:T.ZeroFactor,blendDstAlpha:T.OneFactor};   // leaves the ambient share in alpha alone
  const shared={mLampG:G.mLampG,mLampD:G.mLampD,mLampP:G.mLampP,mWet:G.mWet,mCoverP:G.mCoverP,mCover:G.mCover,mSky:G.mSky,uKey:{value:new T.Color()},uEye:{value:new T.Vector3()},uT:{value:0},uPx:{value:.001}};
  const quad=n=>{const g=new T.InstancedBufferGeometry();g.setAttribute('position',new T.BufferAttribute(new Float32Array([-1,-1,0,1,-1,0,1,1,0,-1,1,0]),3));g.setIndex([0,1,2,0,2,3]);
    const a=new Float32Array(n*4);for(let i=0;i<a.length;i++)a[i]=Math.random();g.setAttribute('iR',new T.InstancedBufferAttribute(a,4));g.instanceCount=n;return g;};
  const rainU={...shared,uVel:{value:new T.Vector3(0,-9,0)},uBox:{value:new T.Vector4(13,46,.42,1)},uGain:{value:1}},dropU={...shared,uRain:{value:0}};
  const mesh=(n,v,f,u,name)=>{const m=new T.Mesh(quad(n),new T.ShaderMaterial({...over,uniforms:u,vertexShader:v,fragmentShader:f}));m.frustumCulled=m.matrixAutoUpdate=false;m.renderOrder=950;m.name=name;m.visible=false;scene.add(m);return m;};
  const rain=mesh(q.rain,RAIN_V,RAIN_F,rainU,'rain'),drops=mesh(Math.round(q.rain*.5),DROP_V,DROP_F,dropU,'splashes');
  const boltU={uW:{value:.004},uI:{value:0}},bolt=new T.Mesh(new T.BufferGeometry(),new T.ShaderMaterial({...over,uniforms:boltU,vertexShader:BOLT_V,fragmentShader:BOLT_F}));bolt.frustumCulled=bolt.matrixAutoUpdate=false;bolt.visible=false;bolt.renderOrder=905;scene.add(bolt);
  let struck=null,heard=null,time=0;
  /** A forked channel from the cloud base to the ground. */
  function strikeAt(s){
    let k=s.id>>>0||1;const R=()=>((k=Math.imul(k^k>>>15,k|1),k^=k+Math.imul(k^k>>>7,k|61),(k^k>>>14)>>>0)/4294967296),a=s.bearing*(Math.abs(s.bearing)>6.3?Math.PI/180:1),e=shared.uEye.value,D=Math.max(180,s.distance),x=e.x+Math.sin(a)*D,z=e.z-Math.cos(a)*D,p=[],d=[],ix=[];
    const path=(from,to,n,rough,w)=>{let last=null;for(let i=0;i<=n;i++){const t=i/n,j=rough*Math.sin(Math.PI*Math.min(1,t*1.2+.08)),q=[from[0]+(to[0]-from[0])*t+(R()-.5)*j,from[1]+(to[1]-from[1])*t,from[2]+(to[2]-from[2])*t+(R()-.5)*j],o=p.length/3;for(const v of [-1,1]){p.push(...q);d.push(v*w*(1-.5*t),0,v*2);}if(last!==null)ix.push(last,last+1,o+1,last,o+1,o);last=o;if(w>.6&&n>9&&R()<.22)path(q,[q[0]+(R()-.5)*420,q[1]-120-R()*260,q[2]+(R()-.5)*420],7,40,w*.35);}};
    path([x+(R()-.5)*300,950,z+(R()-.5)*300],[x,-10,z],26,90,1);const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(p,3));g.setAttribute('aSide',new T.Float32BufferAttribute(d,3));g.setIndex(ix);bolt.geometry.dispose();bolt.geometry=g;
  }
  W.update=(dt,now,{sky,w})=>{
    time+=dt;camera.getWorldPosition(shared.uEye.value);shared.uPx.value=2*Math.tan(camera.fov*Math.PI/360)/(ctx.renderer.domElement.height||900);shared.uT.value=time%997;shared.uKey.value.copy(sky.keyColor);
    const r=w.rain,on=r>.01&&shared.uEye.value.y<260;rain.visible=drops.visible=on;
    if(on){const g=G.mWind.value;rainU.uVel.value.set(g.x*(1+6.5*w.wind),-(8+2*r),g.y*(1+6.5*w.wind));rainU.uBox.value.w=.12+.88*r;rainU.uGain.value=.42+.38*r;dropU.uRain.value=.1+.9*r;}
    // lightning: a few quick pulses, thunder when the sound arrives
    const s=clock.strike;let f=0;
    if(s){if(struck!==s.id){struck=s.id;heard=null;strikeAt(s);}
      const a=s.age,near=Math.min(1.5,500/Math.max(150,s.distance)+.25),p=(at,k)=>a<at?0:Math.exp(-(a-at)*k);f=near*(p(0,16)+.75*p(.13,20)+.5*p(.31,9));if(f<.01)f=0;
      if(heard===null&&a>=s.distance/340){heard=true;if(a-s.distance/340<2)bus?.emit('thunder',{id:s.id,distance:s.distance,bearing:s.bearing,strength:near});}}
    W.flash=f;bolt.visible=f>.03&&s.age<.55;boltU.uI.value=60*f;
  };
  W.snap=()=>{};
  W.setQuality=n=>{for(const [m,c] of [[rain,n.rain],[drops,Math.round(n.rain*.5)]]){m.geometry.dispose();m.geometry=quad(c);}};
  W.dispose=()=>{for(const m of [rain,drops,bolt]){m.removeFromParent();m.geometry.dispose();m.material.dispose();}};
  return W;
}
