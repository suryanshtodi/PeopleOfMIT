// Time of day: physically based atmosphere (Hillaire 2020), ray-marched clouds baked into a drifting dome map,
// sun, moon and stars, plus the ambient light derived from them.
import * as T from 'three';
import {G,Pass,target,NOISE,SKYUV} from './shared.js';

export const SUN_E=20;                       // sun strength above the air, in scene units
const MOON_E=.085,LAT=13.35*Math.PI/180,DECL=-9*Math.PI/180;
const ATM=/*glsl*/`
const float RG=6360.,RT=6460.,PI=3.14159265;
uniform float uMie;
void medium(float h,out vec3 sr,out float sm,out vec3 ext){float r=exp(-h/8.),m=exp(-h/1.2)*uMie,oz=max(0.,1.-abs(h-25.)/15.);
  sr=vec3(5.802,13.558,33.1)*1e-3*r;sm=3.996e-3*m;ext=sr+vec3(sm*1.11)+vec3(.650,1.881,.085)*1e-3*oz;}
float hitS(float r,float mu,float R){float d=r*r*(mu*mu-1.)+R*R;return d<0.?-1.:-r*mu+sqrt(d);}
float hitG(float r,float mu){float d=r*r*(mu*mu-1.)+RG*RG;return d<0.||mu>0.?-1.:-r*mu-sqrt(d);}
vec2 trUv(float r,float mu){float H=sqrt(RT*RT-RG*RG),rho=sqrt(max(r*r-RG*RG,0.)),d=max(hitS(r,mu,RT),0.),a=RT-r,b=rho+H;return vec2((d-a)/(b-a),rho/H);}
`;
const TRANS=ATM+/*glsl*/`
void main(){float H=sqrt(RT*RT-RG*RG),rho=H*uv.y,r=sqrt(rho*rho+RG*RG),a=RT-r,b=rho+H,d=a+uv.x*(b-a),mu=d<1e-4?1.:clamp((H*H-rho*rho-d*d)/(2.*r*d),-1.,1.);
  float L=hitS(r,mu,RT);vec3 od=vec3(0.);for(int i=0;i<40;i++){float t=(float(i)+.5)/40.*L,h=sqrt(r*r+t*t+2.*r*t*mu)-RG;vec3 sr,e;float sm;medium(h,sr,sm,e);od+=e*L/40.;}
  o=vec4(exp(-od),1.);}`;
const MULTI=ATM+/*glsl*/`
uniform sampler2D tT;
void main(){float mus=uv.x*2.-1.,r=RG+max(uv.y,.002)*(RT-RG);vec3 sd=vec3(sqrt(1.-mus*mus),mus,0.),L=vec3(0.),F=vec3(0.);
  for(int k=0;k<64;k++){float ct=1.-2.*(float(k)+.5)/64.,ph=float(k)*2.39996,st=sqrt(1.-ct*ct);vec3 d=vec3(st*cos(ph),ct,st*sin(ph));
    float g=hitG(r,ct),len=g>0.?g:hitS(r,ct,RT);vec3 T=vec3(1.);
    for(int i=0;i<20;i++){float dt=len/20.,t=(float(i)+.5)*dt;vec3 p=vec3(0.,r,0.)+d*t;float pr=length(p),h=pr-RG;vec3 sr,e;float sm;medium(h,sr,sm,e);
      vec3 st_=exp(-e*dt),s=sr+vec3(sm),ms=dot(p/pr,sd)>-9.?texture(tT,trUv(pr,dot(p/pr,sd))).rgb:vec3(0.);if(hitG(pr,dot(p/pr,sd))>0.)ms=vec3(0.);
      L+=T*s*ms/(4.*PI)*(1.-st_)/max(e,1e-6);F+=T*s*(1.-st_)/max(e,1e-6);T*=st_;}
    if(g>0.){vec3 p=normalize(vec3(0.,r,0.)+d*g);float c=max(dot(p,sd),0.);L+=T*c*.3/PI*texture(tT,trUv(RG,c)).rgb;}}
  L/=64.;F/=64.;o=vec4(L/(1.-F*.97),1.);}`; // isotropic, so both averages use the uniform sphere
const VIEW=ATM+SKYUV+/*glsl*/`
uniform sampler2D tT,tM;uniform vec3 uSun,uMoon;uniform vec2 uE;uniform vec4 uCast;uniform vec3 uNight;
void main(){float az=(uv.x-.5)*2.*PI,k=uv.y*2.-1.,el=sign(k)*k*k*PI*.5;vec3 d=vec3(cos(az)*cos(el),sin(el),sin(az)*cos(el));
  float r=RG+.06,mu=d.y,g=hitG(r,mu),len=g>0.?g:hitS(r,mu,RT);vec3 L=vec3(0.),T=vec3(1.);float last=0.;
  for(int i=0;i<36;i++){float f=(float(i)+1.)/36.;f*=f;float t1=f*len,dt=t1-last,t=last+dt*.4;last=t1;vec3 p=vec3(0.,r,0.)+d*t;float pr=length(p),h=pr-RG;vec3 sr,e;float sm;medium(h,sr,sm,e);
    vec3 S=vec3(0.),tr=exp(-e*dt);
    for(int j=0;j<2;j++){vec3 s=j==0?uSun:uMoon;float c=dot(d,s),ms=dot(p/pr,s),gg=.80;
      float pR=3./(16.*PI)*(1.+c*c),pM=3./(8.*PI)*(1.-gg*gg)*(1.+c*c)/((2.+gg*gg)*pow(1.+gg*gg-2.*gg*c,1.5));
      vec3 t0=hitG(pr,ms)>0.?vec3(0.):texture(tT,trUv(pr,ms)).rgb;
      S+=(j==0?vec3(uE.x):uE.y*vec3(.62,.80,1.))*(t0*(sr*pR+vec3(sm*pM))+texture(tM,vec2(ms*.5+.5,h/(RT-RG))).rgb*(sr+vec3(sm)));}
    L+=T*S*(1.-tr)/max(e,1e-6);T*=tr;}
  L+=uNight*(.55+.45*exp(-abs(d.y)*5.));
  float gy=dot(L,vec3(.30,.55,.15));                         // an overcast sky is a grey dome, brightest overhead
  vec3 grey=uCast.rgb*(.72+.38*max(d.y,0.));
  o=vec4(mix(L,mix(vec3(gy),grey,.85),uCast.a),1.);}`;

// Low-frequency cloud volume: r Perlin-Worley, gba finer Worley octaves.
const VOL=NOISE+/*glsl*/`
uniform float uZ,uN;
vec3 h3(vec3 p){p=fract(p*vec3(.1031,.1030,.0973));p+=dot(p,p.yxz+33.33);return fract((p.xxy+p.yxx)*p.zyx);}
float wor(vec3 p,float n){p*=n;vec3 c=floor(p),f=p-c;float m=1.;for(int x=-1;x<2;x++)for(int y=-1;y<2;y++)for(int z=-1;z<2;z++){vec3 q=vec3(x,y,z),k=h3(mod(c+q,n)+n*3.1)+q-f;m=min(m,dot(k,k));}return 1.-min(1.,sqrt(m));}
float per(vec3 p,float n){p*=n;vec3 c=floor(p),f=p-c,u=f*f*(3.-2.*f);float s=0.;for(int i=0;i<8;i++){vec3 q=vec3(i&1,(i>>1)&1,(i>>2)&1),g=h3(mod(c+q,n)+7.7)*2.-1.;vec3 w=mix(1.-u,u,q);s+=w.x*w.y*w.z*dot(normalize(g+1e-4),f-q);}return s;}
void main(){vec3 p=vec3(uv,uZ);float w1=wor(p,6.)*.625+wor(p,12.)*.25+wor(p,24.)*.125,w2=wor(p,12.)*.625+wor(p,24.)*.25+wor(p,40.)*.125,w3=wor(p,24.)*.7+wor(p,40.)*.3;
  float b=(per(p,4.)*.6+per(p,8.)*.3+per(p,16.)*.15)*.9+.5;b=abs(b);float pw=clamp((b-(w1-1.))/(1.-(w1-1.)),0.,1.);pw=clamp(mix(b,1.,0.)*.55+w1*.55,0.,1.);
  o=vec4(pw,w1,w2,w3);}`;

const OCT=/*glsl*/`
vec3 octDir(vec2 e){vec2 p=(e*2.-1.);p=vec2(p.x+p.y,p.x-p.y)*.5;vec3 d=vec3(p.x,1.-abs(p.x)-abs(p.y),p.y);return normalize(d);}
vec2 octUv(vec3 d){vec2 p=d.xz/(abs(d.x)+abs(d.y)+abs(d.z));return vec2(p.x+p.y,p.x-p.y)*.5+.5;}
`;
const CLOUD=NOISE+SKYUV+OCT+/*glsl*/`
uniform highp sampler3D tV;uniform sampler2D tN,tS;uniform vec3 uL,uLc,uAmb,uBounce;uniform vec4 uWx;uniform vec2 uDrift;uniform float uFlash;uniform vec4 uRect;
const float R=6360.,H0=.95,H1=3.1;
float shell(vec3 d,float h){float r=R+.05,b=r*d.y,c=r*r-(R+h)*(R+h);return -b+sqrt(max(b*b-c,0.));}
float cover(vec2 p){vec2 q=p*.055;float a=texture(tN,q).r,b=texture(tN,q*2.3+.37).g,c=texture(tN,q*.31+.7).g;return clamp(a*.55+b*.30+(c-.5)*.55+.10,0.,1.);}
float dens(vec3 p,float h,bool fine){ // p in km, h 0..1 inside the layer
  // the outline is bent by the volume noise and narrows with height, so heaps get round heads instead of straight walls
  vec4 n=textureLod(tV,p*vec3(.155,.21,.155),0.),k=textureLod(tV,p*vec3(.36,.44,.36)+.31,0.);
  float cv=uWx.x,c=cover(p.xz+(vec2(n.g,k.g)-.62)*1.5+(vec2(k.b,k.r)-.6)*.55-h*vec2(.35,.12));c=smoothstep(.80-cv*.72,1.06-cv*.62,c);if(c<=.001)return 0.;
  float top=mix(.34,1.,clamp(c*1.1+cv*.25-.1,0.,1.)),r=h/top;if(r>=1.)return 0.;
  c*=mix(1.-r*r*.72,1.,cv*cv*.8);float g=smoothstep(0.,.05+.05*k.g,h)*(1.-smoothstep(.62,1.,r));
  float b=n.r*.55+n.g*.25+k.g*.30;float d=clamp((b*g-(1.-c*.92))/max(c*.92,.02),0.,1.);
  if(d<=0.)return 0.;
  if(fine){vec4 m=textureLod(tV,p*.62+vec3(0.,h*.35,0.),0.);float e=mix(m.b,1.-m.b,clamp(h*3.,0.,1.))*.55+m.a*.25;d=clamp((d-e*.42*(1.-d*.55))/(1.-e*.30),0.,1.);}
  return d*mix(1.1,.75,uWx.x);}
float hg(float c,float g){return (1.-g*g)/(12.566*pow(1.+g*g-2.*g*c,1.5));}
void main(){vec2 e=(uRect.xy+uv0*uRect.zw);vec3 d=octDir(e);
  if(d.y<.004){d.y=.004;d=normalize(d);}
  float t0=shell(d,H0),t1=shell(d,H1),span=min(t1-t0,9.);float jit=mHash(gl_FragCoord.xy+uRect.xy*977.);
  vec3 L=vec3(0.);float T=1.,c=dot(d,uL),wd=0.,ws=0.;int N=STEPS;float dt=span/float(N),t=t0+dt*jit;vec3 org=vec3(uDrift.x,0.,uDrift.y);
  float fadeFar=1.-smoothstep(28.,60.,t0);
  if(fadeFar>0.)for(int i=0;i<STEPS;i++){vec3 p=d*t;float alt=length(p+vec3(0.,R+.05,0.))-R,h=clamp((alt-H0)/(H1-H0),0.,1.);vec3 q=vec3(p.x,alt,p.z)+org;
    float s=dens(q,h,true)*fadeFar;
    if(s>.002){float od=0.,l=.07;for(int j=0;j<LSTEPS;j++){vec3 qq=q+uL*l;od+=dens(qq,clamp((qq.y-H0)/(H1-H0),0.,1.),j<2)*l*.9;l*=1.9;}
      vec3 S=vec3(0.);float a=1.,b=1.,g=1.;for(int k=0;k<3;k++){S+=b*uLc*exp(-od*26.*a)*(mix(hg(c,.72*g),hg(c,-.22*g),.35));a*=.28;b*=.55;g*=.5;}
      S*=1.55*(1.-.55*exp(-s*8.)*(.5+.5*max(-c,0.)));               // powder: edges facing the light glow, cores do not
      S+=uAmb*(.32+.68*h)*(.45+.55*exp(-s*2.))+uBounce*(1.-h)*.55+vec3(.6,.72,1.)*uFlash*exp(-h*2.);
      float tr=exp(-s*dt*34.);L+=T*S*(1.-tr)*1.0;wd+=T*(1.-tr)*t;ws+=T*(1.-tr);T*=tr;if(T<.012){T=0.;break;}}
    t+=dt;}
  if(ws>0.){float far=wd/ws,k=exp(-max(far-1.5,0.)*uWx.y);vec3 hz=textureLod(tS,mSkyUv(normalize(vec3(d.x,max(d.y,.02),d.z))),0.).rgb;L=L*k+hz*(1.-T)*(1.-k);}
  o=vec4(L,T);}`;

const SHOW=NOISE+SKYUV+OCT+/*glsl*/`
uniform sampler2D tS,tC0,tC1,tN;uniform vec4 uMix;uniform vec2 uD0,uD1;uniform vec3 uSun,uMoon,uSunC,uAmb;uniform vec4 uP;uniform float uTime;uniform float uEnv;uniform vec3 uGround;
in vec3 vD;
vec4 cl(sampler2D t,vec3 d,vec2 dr){float h=1.55/max(d.y,.02);vec3 q=normalize(vec3(d.x*h-dr.x,1.55,d.z*h-dr.y));q=normalize(mix(d,q,smoothstep(.02,.14,d.y)));vec2 u=octUv(q),e=vec2(.85)/vec2(textureSize(t,0));
  return .25*(texture(t,u+e*vec2(.4,1.))+texture(t,u+e*vec2(-1.,.4))+texture(t,u+e*vec2(1.,-.4))+texture(t,u+e*vec2(-.4,-1.)));}
void main(){vec3 d=normalize(vD);
  if(uEnv>.5&&d.y<0.){vec3 hz=textureLod(tS,mSkyUv(normalize(vec3(d.x,.03,d.z))),0.).rgb;o=vec4(mix(hz*.8,uGround,smoothstep(0.,-.12,d.y)),1.);return;}
  vec3 L=textureLod(tS,mSkyUv(normalize(vec3(d.x,max(d.y,.012),d.z))),0.).rgb;float up=max(d.y,0.),clear=1.-uP.x;
  // stars turn slowly with the sky
  if(uP.y>.01&&d.y>0.&&uEnv<.5){float a=uTime*.00004;vec3 s=vec3(d.x*cos(a)-d.y*sin(a),d.x*sin(a)+d.y*cos(a),d.z);vec3 as=abs(s);vec2 f=as.x>as.y&&as.x>as.z?s.yz/as.x:as.y>as.z?s.xz/as.y:s.xy/as.z;
    float st=0.;for(int k=0;k<2;k++){vec2 g=f*(k==0?90.:170.)+float(k)*31.+(as.x>as.y&&as.x>as.z?0.:as.y>as.z?500.:900.),c=floor(g);vec2 h=mHash2(c);float b=mHash(c+9.1);vec2 q=fract(g)-.2-h*.6;
      st+=smoothstep(.985,1.,b)*exp(-dot(q,q)*(k==0?260.:330.))*(.4+.6*fract(b*977.))*(.75+.25*sin(uTime*(2.+b*5.)+b*70.));}
    float mw=smoothstep(.35,0.,abs(dot(s,normalize(vec3(.35,.42,.84)))))*(.4+.9*texture(tN,f*.6).g*texture(tN,f*1.7).r);
    L+=(vec3(.85,.92,1.)*st*1.0+vec3(.55,.62,.8)*mw*.007)*uP.y*smoothstep(0.,.25,d.y)*clear;}
  // thin high cirrus
  vec2 cp=d.xz/max(d.y+.08,.05);float ci=texture(tN,cp*vec2(.045,.11)+uTime*.00012).r*texture(tN,cp*vec2(.16,.31)+.4).g;ci=smoothstep(.20,.62,ci)*uP.z*smoothstep(.02,.35,d.y);
  L=mix(L,(uSunC*.050*(1.+3.*pow(max(dot(d,uSun),0.),6.))+uAmb*.9),ci*.55);
  // moon
  float mc=dot(d,uMoon);if(mc>.9994&&uEnv<.5){vec3 r=normalize(cross(vec3(0.,1.,0.),uMoon)),u=cross(uMoon,r);vec2 p=vec2(dot(d,r),dot(d,u))/.0125;float q=dot(p,p);if(q<1.){vec3 n=vec3(p,sqrt(1.-q));float seas=.72+.5*(texture(tN,p*.16+.3).r-.45);
    L+=vec3(1.,.97,.9)*seas*smoothstep(-.1,.4,dot(n,normalize(vec3(-.6,.25,.75))))*smoothstep(1.,.86,q)*.55*(.25+uP.y)*clear;}}
  L+=vec3(.6,.72,1.)*uP.y*.02*pow(max(mc,0.),220.)*clear;
  // sun disc with soft limb
  float sc=dot(d,uSun);if(uEnv<.5)L+=uSunC*(420.*smoothstep(.99997,.999988,sc)+.9*pow(max(sc,0.),1800.)+.05*pow(max(sc,0.),90.))*step(-.02,uSun.y);
  if(d.y>0.){vec4 a=cl(tC0,d,uD0),b=cl(tC1,d,uD1),c=mix(a,b,uMix.x);L=L*mix(1.,c.a,smoothstep(0.,.03,d.y))+c.rgb*smoothstep(0.,.03,d.y);}
  if(uEnv>.5)L=min(L,vec3(60.));
  o=vec4(max(L,0.),0.);}`;

export function createSky(ctx,q){
  const {renderer:r,scene}=ctx;
  const tT=target(256,64),tM=target(32,32),tS=target(256,144);tS.texture.wrapS=T.RepeatWrapping;
  const mie={value:1.6};
  const trans=new Pass(TRANS,{uMie:mie}),multi=new Pass(MULTI,{uMie:mie,tT:{value:tT.texture}});
  const view=new Pass(VIEW,{uMie:mie,tT:{value:tT.texture},tM:{value:tM.texture},uSun:{value:new T.Vector3()},uMoon:{value:new T.Vector3()},uE:{value:new T.Vector2(SUN_E,0)},uCast:{value:new T.Vector4()},uNight:{value:new T.Vector3()}});
  G.mSky.value=tS.texture;
  const sky={sun:new T.Vector3(),moon:new T.Vector3(),key:new T.Vector3(0,1,0),keyColor:new T.Color(),day:1,night:0,ambient:new T.Vector3(.5,.6,.8),irradiance:1,cloudMap:null,sunColor:new T.Vector3(),version:0,exposure:1};
  // ---- cloud volume -----
  const vn=q.cloudVolume,vol=new T.WebGL3DRenderTarget(vn,vn,vn,{type:T.UnsignedByteType,format:T.RGBAFormat,depthBuffer:false,minFilter:T.LinearFilter,magFilter:T.LinearFilter});
  vol.texture.wrapS=vol.texture.wrapT=vol.texture.wrapR=T.RepeatWrapping;
  const vp=new Pass(VOL,{uZ:{value:0},uN:{value:vn}});let slice=0;
  const cs=q.cloudMap,maps=[0,1,2].map(()=>target(cs,cs)),drift=[0,1,2].map(()=>new T.Vector2());
  for(const m of maps){r.setRenderTarget(m);const c=r.getClearColor(new T.Color()),a=r.getClearAlpha();r.setClearColor(0,1);r.clear();r.setClearColor(c,a);}r.setRenderTarget(null);
  const TILES=q.cloudTiles,cloud=new Pass(CLOUD.replaceAll('LSTEPS',String(q.cloudLight)).replaceAll('STEPS',String(q.cloudSteps)),{tV:{value:vol.texture},tN:G.mNoise,tS:{value:tS.texture},uL:{value:new T.Vector3()},uLc:{value:new T.Vector3()},uAmb:{value:new T.Vector3()},uBounce:{value:new T.Vector3()},uWx:{value:new T.Vector4()},uDrift:{value:new T.Vector2()},uFlash:{value:0},uRect:{value:new T.Vector4()}});
  let tile=0,a=0,b=1,c=2,blend=1;const wind=new T.Vector2();
  // ---- the dome drawn in the scene -----
  const show={tS:{value:tS.texture},tC0:{value:maps[0].texture},tC1:{value:maps[1].texture},tN:G.mNoise,uMix:{value:new T.Vector4()},uD0:{value:new T.Vector2()},uD1:{value:new T.Vector2()},uSun:{value:sky.sun},uMoon:{value:sky.moon},uSunC:{value:sky.sunColor},uAmb:{value:sky.ambient},uP:{value:new T.Vector4()},uTime:G.mTime,uEnv:{value:0},uGround:{value:new T.Vector3()}};
  const mk=(env,side)=>new T.ShaderMaterial({glslVersion:T.GLSL3,side,depthWrite:false,fog:false,toneMapped:false,uniforms:env?{...show,uEnv:{value:1}}:show,
    vertexShader:'out vec3 vD;void main(){vD=mat3(modelMatrix)*position;vec4 p=projectionMatrix*vec4(mat3(viewMatrix)*vD,1.);gl_Position=p.xyww;}',
    fragmentShader:'precision highp float;layout(location=0) out vec4 o;\n'+SHOW});
  const box=new T.BoxGeometry(2,2,2),dome=new T.Mesh(box,mk(false,T.BackSide));dome.frustumCulled=false;dome.renderOrder=900;dome.name='sky';dome.onBeforeRender=()=>{};scene.add(dome);
  // ---- ambient cube, one face per frame -----
  const envScene=new T.Scene(),envDome=new T.Mesh(box,mk(true,T.DoubleSide));envDome.frustumCulled=false;envScene.add(envDome);
  const cube=new T.WebGLCubeRenderTarget(q.envSize,{type:T.HalfFloatType,format:T.RGBAFormat,generateMipmaps:false,minFilter:T.LinearFilter,magFilter:T.LinearFilter,depthBuffer:false});
  const rig=new T.CubeCamera(.1,10,cube),pmrem=new T.PMREMGenerator(r);rig.coordinateSystem=r.coordinateSystem;rig.updateCoordinateSystem();rig.updateMatrixWorld(true);
  pmrem._setSize(q.envSize);let face=0,env=null,envs=[pmrem._allocateTargets()];scene.environment=envs[0].texture; // empty for now, but shaders compiled from here on are the final ones
  /** Materials drawn outside the main scene, made early so that they can compile in the background. */
  sky.materials=[envDome.material,pmrem._ggxMaterial];pmrem.compileCubemapShader();
  function renderFace(i){const old=r.getRenderTarget();r.setRenderTarget(cube,i);r.render(envScene,rig.children[i]);r.setRenderTarget(old);}
  function bakeEnv(){
    const next=envs.length>1?envs.shift():null;const rt=pmrem.fromCubemap(cube.texture,next);envs.push(rt);env=rt;scene.environment=rt.texture;sky.version++;}
  // ---- light on the CPU -----
  const tr=(mu,h=.05)=>{const RG=6360,RT=6460,r0=RG+h,L=-r0*mu+Math.sqrt(Math.max(r0*r0*(mu*mu-1)+RT*RT,0));let o=[0,0,0];
    const ground=r0*r0*(mu*mu-1)+RG*RG;if(mu<0&&ground>0&&-r0*mu-Math.sqrt(ground)>0)return [0,0,0];
    for(let i=0;i<48;i++){const t=(i+.5)/48*L,y=Math.sqrt(r0*r0+t*t+2*r0*t*mu)-RG,R=Math.exp(-y/8),M=Math.exp(-y/1.2)*mie.value*4.436e-3,Z=Math.max(0,1-Math.abs(y-25)/15);
      o[0]+=(5.802e-3*R+M+.650e-3*Z)*L/48;o[1]+=(13.558e-3*R+M+1.881e-3*Z)*L/48;o[2]+=(33.1e-3*R+M+.085e-3*Z)*L/48;}
    return o.map(v=>Math.exp(-v));};
  const dirAt=(h,out,dec)=>{const H=(h-12.2)/24*2*Math.PI,s=Math.sin(LAT)*Math.sin(dec)+Math.cos(LAT)*Math.cos(dec)*Math.cos(H);
    const n=Math.cos(LAT)*Math.sin(dec)-Math.sin(LAT)*Math.cos(dec)*Math.cos(H),e=-Math.cos(dec)*Math.sin(H);return out.set(e,s,-n).normalize();};
  const ss=(a,b,x)=>{x=Math.min(1,Math.max(0,(x-a)/(b-a)));return x*x*(3-2*x);};
  let lastHour=-9,lastWx='',lastDraw=-9,drawn=false;
  function light(hour,w){
    dirAt(hour,sky.sun,DECL);dirAt(hour+11.2,sky.moon,.16);
    const sy=sky.sun.y,over=ss(.55,.98,w.cloud),t=tr(Math.max(sy,-.09)),fade=ss(-.075,.0,sy);
    sky.day=ss(-.10,.12,sy);sky.night=1-ss(-.10,.035,sy);
    sky.sunColor.set(t[0],t[1],t[2]).multiplyScalar(SUN_E);
    // direct light: the sun, or the moon once the sun is well gone. Both are dimmed by a closed cloud deck.
    const block=1-.965*over,mUp=ss(.02,.25,sky.moon.y)*(1-ss(-.16,-.06,sy));
    if(sy>-.05||mUp<=0){sky.key.copy(sky.sun);if(sky.key.y<.02){sky.key.y=.02;sky.key.normalize();}sky.keyColor.setRGB(t[0],t[1],t[2]).multiplyScalar(SUN_E*block*fade);sky.isMoon=false;}
    else{const m=tr(sky.moon.y);sky.key.copy(sky.moon);sky.keyColor.setRGB(m[0]*.62,m[1]*.80,m[2]).multiplyScalar(MOON_E*block*mUp);sky.isMoon=true;}
    // ambient level used for haze, clouds and window interiors
    const el=Math.max(sy,0),clear=[.55+2.1*el,.85+3.1*el,1.35+4.6*el].map(v=>v*.36*ss(-.13,.10,sy)+.0);
    const gl=.62*SUN_E*(.02+el*t[1])/Math.PI*(.62-.30*ss(.7,1,w.cloud)*(.6+.4*w.rain))*ss(-.12,.06,sy);
    const grey=[gl*.98,gl*1.0,gl*1.04];
    for(let i=0;i<3;i++)sky.ambient.setComponent(i,clear[i]*(1-over)+grey[i]*over+[.0035,.0055,.0105][i]);
    sky.over=over;sky.grey=grey;
  }
  sky.light=light;
  function draw(w){
    mie.value=1.35+w.cloud*1.1+w.rain*2.2;
    trans.render(r,tT);multi.render(r,tM);
    const u=view.u;u.uSun.value.copy(sky.sun);u.uMoon.value.copy(sky.moon);u.uE.value.set(SUN_E,MOON_E*ss(-.02,.1,sky.moon.y));
    u.uCast.value.set(...sky.grey,sky.over*.96);u.uNight.value.set(.0022,.0040,.0088).multiplyScalar(.4+.6*sky.night);
    view.render(r,tS);
  }
  let elapsed=0;
  sky.update=(dt,now,hour,w,flash=0,force=false)=>{
    elapsed+=dt;
    const angle=Math.abs(hour-lastHour),wx=(w.cloud*50|0)+'/'+(w.rain*20|0);
    if(force||angle>.004||wx!==lastWx){light(hour,w);if(force||elapsed-lastDraw>.12){draw(w);lastHour=hour;lastWx=wx;lastDraw=elapsed;}}
    wind.set(G.mWind.value.x,G.mWind.value.y).multiplyScalar(-(.012+.030*w.wind)*dt);
    for(const d of drift)d.sub(wind);                              // how far each finished map has moved since it was drawn, km
    cloud.u.uDrift.value.add(wind);
    if(slice<vn){for(let k=0;k<(force?vn:4)&&slice<vn;k++){vp.u.uZ.value=(slice+.5)/vn;vp.render(r,vol,slice++);}if(!force)return refreshEnv(force,w);}
    const u=cloud.u,E=sky.isMoon?1:1;
    u.uL.value.copy(sky.key);u.uLc.value.setFromColor(sky.keyColor).multiplyScalar(E/Math.max(1-.965*sky.over,.05)*(1-.75*sky.over)); // clouds see the sun from above the deck
    u.uAmb.value.copy(sky.ambient).multiplyScalar(.95);u.uBounce.value.setFromColor(sky.keyColor).multiplyScalar(Math.max(sky.key.y,0)*.05).addScaledVector(sky.ambient,.20);
    if(sky.night>.5){u.uBounce.value.x+=.010*sky.night;u.uBounce.value.y+=.0065*sky.night;u.uBounce.value.z+=.003*sky.night;}
    u.uWx.value.set(.18+.82*w.cloud,.030+.05*w.rain,w.rain,0);u.uFlash.value=flash;
    const n=force?TILES*TILES:1;
    if(tile===0)drift[c].set(0,0);
    for(let k=0;k<n;k++){const x=tile%TILES,y=(tile/TILES)|0,s=cs/TILES,m=maps[c];u.uRect.value.set(x/TILES,y/TILES,1/TILES,1/TILES);
      m.viewport.set(x*s,y*s,s,s);m.scissor.set(x*s,y*s,s,s);m.scissorTest=true;cloud.render(r,m);m.scissorTest=false;m.viewport.set(0,0,cs,cs);
      if(++tile===TILES*TILES){tile=0;[a,b,c]=[b,c,a];blend=0;if(force){a=b;blend=1;}break;}}
    if(force)drift[b].set(0,0);
    blend=Math.min(1,blend+dt/(TILES*TILES/55));
    show.tC0.value=maps[a].texture;show.tC1.value=maps[b].texture;show.uMix.value.x=blend;show.uD0.value.copy(drift[a]);show.uD1.value.copy(drift[b]);
    show.uP.value.set(Math.min(1,sky.over*1.05),ss(-.08,-.22,sky.sun.y),.55*(1-sky.over),0);
    const alb=.13,k=(sky.keyColor.g*Math.max(sky.key.y,0)/Math.PI+sky.ambient.y)*alb;show.uGround.value.set(k*1.12,k*1.02,k*.74);
    refreshEnv(force,w);
  };
  function refreshEnv(force){
    if(force||!env){for(let i=0;i<6;i++)renderFace(i);bakeEnv();face=0;return;}
    if(face<6)renderFace(face++);else if(face===6){bakeEnv();face++;}else if(++face>q.envEvery)face=0;
  }
  sky.dispose=()=>{for(const t of [tT,tM,tS,vol,cube,...maps,...envs])t.dispose();pmrem.dispose();dome.removeFromParent();};
  return sky;
}
