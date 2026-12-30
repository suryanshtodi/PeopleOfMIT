// The shared world materials: solid, glass, glow, cut. All read the compact vertex format written by world/build.py.
import * as T from 'three';
import {G} from './shared.js';
import {run} from '../world/jobs.js';

// Same order as kit.MATS.
export const MATS=['plaster','plaster_old','concrete','brick','brick_dark','clay_tile','sheet_metal','metal','granite','granite_dark','plaza_stone','paver_red','paver_grey','asphalt','cobble','grass','laterite','forest_floor','stone_wall','track','turf','court','floor_tile','wood','solar','fabric','paint','marble','sand','glass','glow','mesh','windows'];
const id=Object.fromEntries(MATS.map((m,i)=>[m,i]));
const N=29;
// weathering on walls, how much rain darkens it, metalness
const WEAR={plaster:.14,plaster_old:.8,concrete:.9,brick:.4,brick_dark:.3,stone_wall:.55,clay_tile:.35,sheet_metal:.3,paint:.12,granite:.15};
const SOAK={plaster:.55,plaster_old:.7,concrete:.85,brick:.75,brick_dark:.6,clay_tile:.7,sheet_metal:.15,metal:.05,granite:.45,granite_dark:.35,plaza_stone:.62,paver_red:.85,paver_grey:.9,asphalt:1,cobble:.8,grass:.4,laterite:.95,forest_floor:.8,stone_wall:.8,track:.6,turf:.35,court:.5,floor_tile:.08,wood:.6,solar:0,fabric:.6,paint:.15,marble:.08,sand:.95};
const METAL={sheet_metal:.25,metal:.45};

export async function loadArrays(tier,onProgress=()=>{},maxAniso=8){
  const px={low:256,medium:512,high:1024,ultra:1024}[tier],half=px>256?px/2:128,base=new URL('../../public/world/textures/',import.meta.url).href;
  const info=await (await fetch(base+'layers.json')).json();
  const A=new Uint8Array(px*px*4*N),B=new Uint8Array(half*half*4*N);let done=0;
  await Promise.all(MATS.slice(0,N).map(async(m,i)=>{
    let d;try{d=await run('layer',[base+px+'/'+m,px,half]);}catch(e){try{d=await run('layer',[base+px+'/'+m,px,half]);}catch{console.warn('texture',m,e.message);}}
    if(d){A.set(d.a,i*px*px*4);B.set(d.b,i*half*half*4);}
    else{A.fill(200,i*px*px*4,(i+1)*px*px*4);for(let k=i*half*half*4;k<(i+1)*half*half*4;k+=4)B.set([128,128,200,255],k);}
    onProgress(++done/N);
  }));
  const mk=(data,s,cs)=>{const t=new T.DataArrayTexture(data,s,s,N);t.format=T.RGBAFormat;t.type=T.UnsignedByteType;t.colorSpace=cs;t.wrapS=t.wrapT=T.RepeatWrapping;
    t.minFilter=T.LinearMipmapLinearFilter;t.magFilter=T.LinearFilter;t.generateMipmaps=true;t.anisotropy=Math.min(maxAniso,tier==='low'?2:tier==='medium'?4:8);t.needsUpdate=true;return t;};
  return {info,px,albedo:mk(A,px,T.SRGBColorSpace),detail:mk(B,half,T.NoColorSpace)};
}

const VERT_PARS=/*glsl*/`
attribute vec4 color;attribute float layer;
varying vec2 vM;varying vec4 vTint;varying vec3 vNo;flat varying float vL;
void main() {`;
const VERT=/*glsl*/`#include <begin_vertex>
vM=uv/256.;vL=layer;vTint=vec4(pow(color.rgb,vec3(2.2)),color.a);vNo=normalize(mat3(modelMatrix)*normal);`;
const FRAG_PARS=/*glsl*/`
varying vec2 vM;varying vec4 vTint;varying vec3 vNo;flat varying float vL;
uniform float mFade;
#ifdef MIT_FADE // only while a piece changes its level: a shader that can discard stops the card from skipping hidden surfaces
#define M_FADE if(mFade!=1.){float fd=mIGN(gl_FragCoord.xy);if(mFade<1.?fd>=mFade:fd<mFade-1.)discard;}
#else
#define M_FADE
#endif
// tangent frame in world axes from screen derivatives of position and texture coordinates
mat3 mFrame(vec3 n,vec2 m){vec3 a=dFdx(vRel),b=dFdy(vRel);vec2 s=dFdx(m),t=dFdy(m);vec3 p=cross(b,n),q=cross(n,a),X=p*s.x+q*t.x,Y=p*s.y+q*t.y;float k=inversesqrt(max(max(dot(X,X),dot(Y,Y)),1e-12));return mat3(X*k,Y*k,n);}
`;
const SSR=/*glsl*/`
uniform sampler2D mPrev;uniform mat4 mPrevVP;uniform vec3 mPrevCam;uniform float mPrevOn;
vec4 mTrace(vec3 rel,vec3 r,float rough){ // reflection from last frame's image; alpha is confidence
  if(mPrevOn<.5||r.y<-.15)return vec4(0.);
  vec3 o=rel+cameraPosition-mPrevCam;float t=.2+.06*mIGN(gl_FragCoord.xy),last=0.;
  for(int i=0;i<18;i++){
    vec4 c=mPrevVP*vec4(o+r*t,1.);if(c.w<.1)break;vec2 u=c.xy/c.w*.5+.5;if(any(greaterThan(abs(u-.5),vec2(.5))))break;
    float z=textureLod(mPrev,u,0.).a,d=c.w-z;
    if(d>.02*t&&d<.35+t*.35){
      float a=last,b=t;for(int k=0;k<4;k++){float m=(a+b)*.5;vec4 q=mPrevVP*vec4(o+r*m,1.);vec2 w=q.xy/q.w*.5+.5;if(q.w-textureLod(mPrev,w,0.).a>.01*m){b=m;u=w;}else a=m;}
      vec2 e=smoothstep(vec2(.5),vec2(.40),abs(u-.5));return vec4(min(textureLod(mPrev,u,max(rough*9.,.7)).rgb,textureLod(mPrev,u,4.).rgb*2.5+.02),e.x*e.y*(1.-smoothstep(45.,60.,t)));}
    last=t;t=t*1.32+.10;if(t>60.)break;
  }
  return vec4(0.);
}
`;
const RIPPLE=/*glsl*/`
// px: metres of floor under one pixel. The rings are 6 cm wide, so they fade out before a pixel covers one
vec2 mRipple(vec2 p,vec2 px){vec2 s=vec2(0.);float seen=smoothstep(.055,.012,max(px.x,px.y));if(seen<=0.)return s;
  for(int l=0;l<2;l++){vec2 q=p*(l==0?3.1:4.7)+float(l)*17.3,c=floor(q),f=fract(q)-.5;float h=mHash(c+float(l)*31.),t=fract(mTime*(.9+h*.5)+h*7.);
    vec2 o=f-(mHash2(c+floor(mTime*(.9+h*.5)+h*7.)*.37)-.5)*.4;float d=length(o)+1e-4,w=(d-t*.45)*34.;
    s+=o/d*cos(w)*exp(-abs(w)*.55)*(1.-t)*smoothstep(.5,.3,d);}
  return s*mWet.y*seen;}
`;


export function createMaterials(tex){
  const U={mA:{value:tex.albedo},mB:{value:tex.detail}};
  // What a layer needs travels with the triangle. Tables in the fragment shader cost Intel chips a quarter of the frame.
  const rate=m=>(tex.info[m]?.repeat||32)/64,k0={value:MATS.map(m=>new T.Vector4(rate(m),tex.info[m]?.stoch||0,tex.info[m]?.puddle||0,WEAR[m]||0))},k1={value:MATS.map(m=>new T.Vector2(SOAK[m]??.5,METAL[m]||0))};
  const KIND_VERT='uniform vec4 mKind0[33];uniform vec2 mKind1[33];flat varying vec4 vK0;flat varying vec2 vK1;\n',KIND_FRAG='flat varying vec4 vK0;flat varying vec2 vK1;\n#define M_RATE vK0.x\n#define M_STO vK0.y\n#define M_PUD vK0.z\n#define M_WEAR vK0.w\n#define M_SOAK vK1.x\n#define M_MET vK1.y\n';
  const SOLID_PARS=FRAG_PARS+RIPPLE+KIND_FRAG+/*glsl*/`
uniform mediump sampler2DArray mA,mB;
uniform highp sampler2D mGround;
#ifdef MIT_SSR
${SSR}
#endif
float mGroundY(vec2 p){return textureLod(mGround,(p-mGroundP.xy)*mGroundP.zw,0.).r;}
`;
  const SOLID=/*glsl*/`
M_FADE
int L=int(vL+.5);vec3 Nw=normalize(vNo),Wp=vRel+cameraPosition;float far=length(vRel);
vec2 m=vM;
if((L==${id.clay_tile}||L==${id.sheet_metal})&&Nw.y>.12&&Nw.y<.9995){vec2 d=normalize(Nw.xz);m=vec2(dot(Wp.xz,vec2(-d.y,d.x)),-dot(Wp.xz,d)/Nw.y);} // courses follow the slope
mat3 F=mFrame(Nw,m);
vec2 q=m*M_RATE,gx=dFdx(q),gy=dFdy(q);vec4 A,B;
#ifdef MIT_STOCHASTIC
if(M_STO>.5&&dot(gx,gx)+dot(gy,gy)<.04){ // two shifted copies chosen by slow noise, so no repeat is ever recognisable
  float k=textureLod(mNoise,q*.043,0.).r*9.,f=fract(k),i=floor(k);vec2 a=sin(vec2(3.1,7.3)*i),b=sin(vec2(3.1,7.3)*(i+1.));
  if(f<.12||f>.88){a=f<.5?a:b;A=textureGrad(mA,vec3(q+a,L),gx,gy);B=textureGrad(mB,vec3(q+a,L),gx,gy);}
  else{vec4 A0=textureGrad(mA,vec3(q+a,L),gx,gy),A1=textureGrad(mA,vec3(q+b,L),gx,gy);
  f=smoothstep(.2,.8,f-.35*dot(A0.rgb-A1.rgb,vec3(1.))*smoothstep(.0,.2,min(f,1.-f)-.12));A=mix(A0,A1,f);
  B=mix(textureGrad(mB,vec3(q+a,L),gx,gy),textureGrad(mB,vec3(q+b,L),gx,gy),f);}
}else
#endif
{A=textureGrad(mA,vec3(q,L),gx,gy);B=textureGrad(mB,vec3(q,L),gx,gy);}
vec3 base=vTint.rgb;
if((L==${id.grass}||L==${id.laterite}||L==${id.forest_floor})&&far<150.&&mGroundP.w>0.){ // lawn and soil grow into each other, by map, slope and chance, instead of along triangle edges
  vec3 w=texture(mNoise,Wp.xz/2.3).rgb;float c=w.r*.45+w.g*.25+texture(mNoise,Wp.xz/.61+.2).g*.30-.5,g=textureLod(mGround,(Wp.xz+(w.rg-.5)*1.1-mGroundP.xy)*mGroundP.zw,0.).g;bool soil=L==${id.laterite};
  float veg=(soil?smoothstep(.13,.42,g+c*.55):smoothstep(-.02,.20,g+c*.30))*smoothstep(.52,.74,Nw.y+c*.30),k=(soil?veg:1.-veg)*(1.-smoothstep(110.,150.,far));
  if(k>.004){int O=soil?${id.grass}:${id.laterite};vec2 s=vec2((soil?${rate('grass').toFixed(5)}:${rate('laterite').toFixed(5)})/M_RATE);A=mix(A,textureGrad(mA,vec3(q*s,O),gx*s,gy*s),k);B=mix(B,textureGrad(mB,vec3(q*s,O),gx*s,gy*s),k);base=mix(base,soil?vec3(.80,.90,.68):vec3(.60,.72,.66),k);}
}
vec3 alb=A.rgb*base;vec2 nt=B.xy*2.-1.;float rough=B.z,ao=B.w;
bool floorish=Nw.y>.7;
vec2 W=abs(Nw.y)>.7?Wp.xz:vec2(dot(Wp.xz,vec2(-Nw.z,Nw.x)),Wp.y);
vec4 n1=textureLod(mNoise,W/41.,0.),n2=texture(mNoise,W/9.3+.37);
float macro=(n1.r-.5)*.34+(n2.g-.5)*.22;
bool green=L==${id.grass}||L==${id.turf}||L==${id.forest_floor};
alb*=1.+macro*(green?1.25:floorish?.9:.55);
if(L==${id.grass}){alb=mix(alb,alb*vec3(1.32,1.10,.62),smoothstep(.52,.80,n1.g+.25*(n2.r-.5)));alb*=mix(1.,.8,smoothstep(.55,.8,n2.r));} // dry and lush patches
if(green&&far>180.){vec2 gu=abs((Wp.xz-mGroundP.xy)*mGroundP.zw-.5);float k=smoothstep(180.,520.,far)*smoothstep(.49,.53,max(gu.x,gu.y)); // wooded hills around the campus
  if(k>0.){float t=texture(mNoise,Wp.xz/210.).b*.6+texture(mNoise,Wp.xz/67.+.3).b*.4,c=textureLod(mNoise,Wp.xz/2300.,0.).g;alb=mix(alb,mix(vec3(.030,.058,.017),vec3(.095,.115,.040),smoothstep(.45,.75,c))*(1.55-1.35*t),k*.9);}}
if(L==${id.asphalt}){float o=smoothstep(.60,.78,n2.r);alb*=1.-.22*o;alb=mix(alb,alb*vec3(1.10,1.03,.97),smoothstep(.5,.85,n1.g)*.5);}
float open=mOpen(Wp+Nw*.3),wear=M_WEAR;
#ifndef MIT_FAST
if(wear>0.&&!floorish&&Nw.y>-.3){ // rain streaks from the parapet, damp and laterite dust at the foot
  float s=texture(mNoise,vec2(W.x*.11,W.y*.006)).g*.62+texture(mNoise,vec2(W.x*.43,W.y*.015)+.4).r*.38;
  float dh=9.;if(mCoverP.w>.5)dh=max(textureLod(mCover,mCoverUv(Wp-Nw*.5),0.).r-Wp.y,0.);
  float str=smoothstep(.54,.90,s+.10*exp(-dh*1.4))*exp(-dh*.42)*mix(.25,1.,smoothstep(.45,.70,n1.b*.4+n1.r*.6))*.55*wear; // sparse, only below parapets
  alb*=1.-str*vec3(.50,.51,.55);rough=mix(rough,.95,str*.5);
  if(mGroundP.w>0.){float h=Wp.y-mGroundY(Wp.xz+Nw.xz*.7),d=exp(-max(h,0.)*2.6)*(.45+n2.r*.9);
    alb=mix(alb,alb*vec3(.62,.44,.32),clamp(d,0.,1.)*max(wear,.22)*.55);
    alb=mix(alb,vec3(.045,.055,.028),smoothstep(.62,.95,d*n2.g*1.9)*wear*.45);}
}
#endif
float wet=mWet.x*open*(Nw.y<-.2?0.:floorish?1.:.55+.35*n2.r),soak=M_SOAK;
alb*=mix(1.,.46,wet*soak);bool earth=L==${id.grass}||L==${id.laterite}||L==${id.forest_floor}||L==${id.sand}; // drinks the rain: darker, hardly glossier, no mirror
rough=earth?max(mix(rough,.62,wet*.8),.55):mix(rough,rough*(.62-.28*soak),wet);
float pud=0.;vec2 mPx=fwidth(vRel.xz);
if(wet>.02&&!earth&&Nw.y>.93&&M_PUD>0.){
  float lv=wet*M_PUD,b=textureLod(mNoise,Wp.xz/13.,0.).r*.62+texture(mNoise,Wp.xz/3.7+.2).g*.38+(1.-ao)*.18;
  pud=smoothstep(.69-.20*lv,.755-.20*lv,b)*smoothstep(.25,.6,lv);
  nt*=1.-pud*.96;rough=mix(rough,.03,pud);alb*=1.-.35*pud;
  rough=mix(rough,.16,.45*wet*(1.-pud)*M_PUD);
#ifndef MIT_FAST
  if(mWet.y>.02&&far<42.)nt+=mRipple(Wp.xz,mPx)*(pud*.42+.10)*(1.-far/42.);
#endif
}
nt*=1.-smoothstep(40.,160.,far)*.6;
alb*=mix(1.,ao,.35);
diffuseColor.rgb=alb;
`;
  const NORMAL=/*glsl*/`
normal=normalize((viewMatrix*vec4(normalize(F*vec3(nt,sqrt(max(1.-dot(nt,nt),.05)))),0.)).xyz);
// relief finer than a pixel becomes roughness instead of single bright pixels
vec3 mDn=max(abs(dFdx(normal)),abs(dFdy(normal)));float mVar=min(dot(mDn,mDn),1.),mR0=roughnessFactor;
roughnessFactor=sqrt(sqrt(pow(roughnessFactor,4.)+min(mVar*.3,.07)));
`;
  const swap=(sh,map)=>{for(const [k,v] of Object.entries(map)){if(!sh.fragmentShader.includes(k))console.warn('missing chunk',k);sh.fragmentShader=sh.fragmentShader.replace(k,()=>v);}};
  const vertex=sh=>{sh.vertexShader=sh.vertexShader.replace('void main() {',()=>VERT_PARS).replace('#include <begin_vertex>',()=>VERT);};
  const reflect=/*glsl*/`#include <lights_fragment_maps>
if(earth)radiance*=mVis*mix(1.,.55,wet);
#ifdef MIT_SSR
if(mR0<.34&&mNw.y>.7&&length(vRel)<90.){
  float calm=min(mVar*8.,.9);vec3 rn=normalize(mix(normal,(viewMatrix*vec4(mNw,0.)).xyz,calm));
  vec3 rv=inverseTransformDirection(reflect(-geometryViewDir,rn),viewMatrix);
  vec4 hit=mTrace(vRel,rv,mR0+calm*.16);radiance=mix(radiance,hit.rgb,hit.a*smoothstep(.34,.2,mR0));
}
#endif`;
  const base=(o,obc,key,fade)=>{const m=new T.MeshStandardMaterial({color:0xffffff,roughness:1,metalness:0,...o});m.mFade={value:1};m.mitKey=key;if(fade)m.defines.MIT_FADE='';m.onBeforeCompile=function(sh){sh.uniforms.mFade=m.mFade;Object.assign(sh.uniforms,U);vertex(sh);obc(sh);};
    m.fader=()=>{const c=base(o,obc,key,true);c.name=m.name+'-fade';return c;};return m;};

  const solid=base({shadowSide:T.DoubleSide},sh=>{
    sh.uniforms.mKind0=k0;sh.uniforms.mKind1=k1;sh.vertexShader=sh.vertexShader.replace('attribute vec4 color;attribute float layer;',()=>KIND_VERT+'attribute vec4 color;attribute float layer;').replace('vL=layer;',()=>'vL=layer;vK0=mKind0[int(layer+.5)];vK1=mKind1[int(layer+.5)];');
    sh.fragmentShader=sh.fragmentShader.replace('void main() {',()=>SOLID_PARS+'void main() {');
    swap(sh,{'#include <map_fragment>':SOLID,'#include <roughnessmap_fragment>':'float roughnessFactor=clamp(rough,.03,1.);','#include <metalnessmap_fragment>':'float metalnessFactor=M_MET;',
      '#include <normal_fragment_maps>':NORMAL,'#include <lights_fragment_maps>':reflect,
      '#include <aomap_fragment>':'reflectedLight.indirectDiffuse*=ao;reflectedLight.indirectSpecular*=mix(ao,1.,pud);reflectedLight.directDiffuse*=mix(1.,ao,.3);'});
  },'solid');

  // ---- glass ----
  const GLASS=/*glsl*/`
M_FADE
int L=int(vL+.5);vec3 Nw=normalize(vNo),Wp=vRel+cameraPosition,V=normalize(-vRel);vec2 m=vM;float far=length(vRel);
mat3 F=mFrame(Nw,m);float wall=0.,frame=0.,ta=floor(vTint.a*255.+.5);vec3 tint=vTint.rgb; // ta: seed of the window, rounded because interpolation wobbles
vec2 bay=vec2(1.35,1.6);
if(L==${id.windows}){ // repeated facade: one texture unit is one bay across and one floor up
  vec2 f=fract(m),w=max(fwidth(m),vec2(1e-4)),lo=vec2(.17,.29),hi=vec2(.83,.80);
  vec2 a=smoothstep(lo-w,lo+w,f)*(1.-smoothstep(hi-w,hi+w,f));float in_=mix(a.x*a.y,.34,smoothstep(.35,.9,max(w.x,w.y)));
  wall=1.-in_;vec2 g=abs(f-.5);frame=in_*(1.-smoothstep(.012,.012+w.x*1.5,g.x));tint=vec3(.10,.15,.18);m*=vec2(3.2,3.3);
}
vec2 cell=floor(m/bay),jit=mHash2(cell+ta)-.5;
vec3 vt=vec3(dot(V,F[0]),dot(V,F[1]),max(dot(V,Nw),.02));
// a furnished room behind the pane, by intersecting the view ray with a box
vec3 room=vec3(3.6,3.15,4.6);vec2 rc=floor(m.xy/room.xy);float rh=mHash(rc+ta*.71);
vec3 ro=vec3(m-rc*room.xy,0.),rd=vec3(-vt.xy,vt.z);
vec3 tt=abs((mix(vec3(0.),room,step(vec3(0.),rd))-ro)/(rd+sign(rd+1e-6)*1e-4));float te=min(tt.x,min(tt.y,tt.z));vec3 hp=ro+rd*te;
vec3 wallc=mix(vec3(.62,.58,.50),vec3(.50,.56,.58),rh),rcol=te==tt.z?wallc*.75:te==tt.y?(rd.y>0.?vec3(.7):vec3(.26,.21,.17)):wallc*.55;
float lamp=te==tt.y&&rd.y>0.?smoothstep(.10,.06,abs(hp.x/room.x-.5))*step(abs(hp.z/room.z-.5),.32):0.;
if(te==tt.z){vec2 h=hp.xy/room.xy;rcol*=mix(1.,.45,step(abs(h.x-.32),.14)*step(h.y,.62)*step(.4,rh));rcol*=mix(1.,.6,step(h.y,.26));} // cupboards and desks
rcol*=1.-.45*hp.z/room.z;
float drape=step(.52,fract(rh*7.3)),dw=.18+.32*fract(rh*3.7),cx=ro.x/room.x;float cu=drape*max(step(cx,dw),step(1.-dw,cx));
rcol=mix(rcol,mix(vec3(.58,.50,.38),vec3(.36,.42,.48),fract(rh*5.1))*(.75+.25*sin(m.x*26.)),cu);lamp*=1.-cu;
float seed=vTint.a>.998?mHash(rc*1.7+3.1):fract(ta/254.*13.7+rh);
float lit=step(vTint.a>.998?.70:.46,seed)*mNight;vec3 lc=mix(vec3(1.,.66,.34),vec3(.82,.93,1.),step(.55,fract(seed*17.)));
vec3 inside=rcol*(mAmb.w*vec3(.95,1.,1.05)+lit*lc*(cu>.5?.34:.55))+lamp*lit*lc*3.;
inside*=mix(1.,.0,smoothstep(150.,420.,far)*(1.-lit)*.5);
float thru=clamp(.30+dot(tint,vec3(.5)),.25,.75);
vec3 glassEm=inside*thru*mix(vec3(1.),tint/max(max(tint.r,tint.g),max(tint.b,.04)),.75)*(1.-wall)*(1.-frame);
diffuseColor.rgb=mix(tint*.10,vTint.rgb*.82,wall);if(frame>.5)diffuseColor.rgb=vec3(.55);
vec2 nt=(jit*.016+(texture(mNoise,m*.21).rg-.5)*.010)*(1.-wall);
bool water=L==${id.glass}&&Nw.y>.7&&ta<.5; // a pane that looks up with vertex alpha 0 is shallow water over a painted basin
vec2 mPx=fwidth(vRel.xz);
if(water){
  vec4 a=texture(mNoise,Wp.xz*.31+mTime*vec2(.021,.013)),b=texture(mNoise,Wp.xz*.83-mTime*vec2(.034,.027));float c=1.-abs(a.g+b.r-1.);c=c*c;c=c*c*c;
  nt=((a.rg-.5)*.10+(b.gr-.5)*.07)*(1.-smoothstep(20.,90.,far)*.7);
#ifndef MIT_FAST
  if(mWet.y>.02&&far<42.)nt+=mRipple(Wp.xz,mPx)*.4*(1.-far/42.);
#endif
  diffuseColor.rgb=vTint.rgb*(.42+.30*c);glassEm=vTint.rgb*mNight*(.10+.16*c);
}
`;
  const glass=base({shadowSide:T.DoubleSide},sh=>{
    sh.fragmentShader=sh.fragmentShader.replace('void main() {',()=>FRAG_PARS+RIPPLE+'uniform float mNight;\nvoid main() {');sh.uniforms.mNight=G.mNight;
    swap(sh,{'#include <map_fragment>':GLASS,'#include <roughnessmap_fragment>':'float roughnessFactor=water?.04:mix(.045+.05*mWet.y,.85,max(wall,frame));','#include <metalnessmap_fragment>':'float metalnessFactor=0.;',
      '#include <normal_fragment_maps>':NORMAL,'#include <emissivemap_fragment>':'totalEmissiveRadiance=glassEm;',
      '#include <lights_physical_fragment>':`#include <lights_physical_fragment>
material.specularColor=mix(vec3(.05)+.16*mix(vec3(dot(tint,vec3(.33))),tint,.7)+.05,vec3(.04),max(wall,frame));if(water)material.specularColor=vec3(.025); // coated glass mirrors more than plain glass`});
  },'glass');

  const glow=base({},sh=>{
    sh.fragmentShader=sh.fragmentShader.replace('void main() {',()=>FRAG_PARS+'uniform float mNight;\nvoid main() {');sh.uniforms.mNight=G.mNight;
    swap(sh,{'#include <map_fragment>':'M_FADE\ndiffuseColor.rgb=vTint.rgb*.75;','#include <roughnessmap_fragment>':'float roughnessFactor=.35;',
      '#include <emissivemap_fragment>':'totalEmissiveRadiance=vTint.rgb*vTint.a*(mNight*5.5+.02);'});
  },'glow');

  const cut=base({transparent:true,depthWrite:false,side:T.DoubleSide,forceSinglePass:true},sh=>{
    sh.fragmentShader=sh.fragmentShader.replace('void main() {',()=>FRAG_PARS+'void main() {');
    swap(sh,{'#include <map_fragment>':/*glsl*/`M_FADE
{ // chain link: two diagonal wire families, widened to pixel size and thinned in opacity so it never shimmers
  vec2 p=vec2(vM.x+vM.y,vM.x-vM.y)/.085,w=max(fwidth(p),vec2(1e-4)),d=abs(fract(p)-.5);d=.5-d;
  vec2 hw=max(vec2(.030),w*.5),a=(1.-smoothstep(hw-w*.5,hw+w*.5,d))*min(vec2(1.),.030/hw);a=mix(a,vec2(.060),smoothstep(.3,.9,w));
  diffuseColor=vec4(vTint.rgb*.85,1.-(1.-a.x)*(1.-a.y));if(diffuseColor.a<.004)discard;}
`,'#include <roughnessmap_fragment>':'float roughnessFactor=.45;','#include <metalnessmap_fragment>':'float metalnessFactor=.35;'});
  },'cut');
  const out={solid,glass,glow,cut};for(const k in out)out[k].name='mit-'+k;return out;
}
