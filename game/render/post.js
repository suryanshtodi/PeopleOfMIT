// HDR pipeline: scene in linear half floats with multisampling, then ambient occlusion, light shafts, bloom,
// eye adaptation, filmic tone curve and grade. Reflections of the next frame read the half-size copy made here.
import * as T from 'three';
import {G,Pass,target,NOISE} from './shared.js';

const LINZ='uniform vec4 uCam;float lz(float d){return uCam.x*uCam.y/(uCam.y-d*(uCam.y-uCam.x));}\n';  // near, far, tan half fov x, y
const HALF=LINZ+/*glsl*/`uniform sampler2D tC;uniform highp sampler2D tZ;uniform vec2 px;
void main(){vec3 c=min(texture(tC,uv).rgb,vec3(400.));if(any(isnan(c)))c=vec3(0.);
  float a=texture(tZ,uv+px*vec2(.5,.5)).r,b=texture(tZ,uv+px*vec2(-.5,.5)).r,e=texture(tZ,uv+px*vec2(.5,-.5)).r,f=texture(tZ,uv-px*.5).r;
  float d=mod(floor(gl_FragCoord.x)+floor(gl_FragCoord.y),2.)<1.?min(min(a,b),min(e,f)):max(max(a,b),max(e,f));o=vec4(c,lz(d));}`;
const AO=NOISE+LINZ+/*glsl*/`uniform sampler2D tH;uniform vec2 px;uniform float uR;
vec3 P(vec2 u){float z=textureLod(tH,u,0.).a;return vec3((u*2.-1.)*uCam.zw*z,-z);}
void main(){vec3 p=P(uv);if(-p.z>220.){o=vec4(1.);return;}
  vec3 a=P(uv+vec2(px.x,0.)),b=P(uv-vec2(px.x,0.)),c=P(uv+vec2(0.,px.y)),d=P(uv-vec2(0.,px.y));
  vec3 dx=abs(a.z-p.z)<abs(b.z-p.z)?a-p:p-b,dy=abs(c.z-p.z)<abs(d.z-p.z)?c-p:p-d,n=normalize(cross(dx,dy)),v=normalize(-p);p+=n*(-p.z)*.0016;
  float rad=clamp(uR/(-p.z*uCam.w*2.),.006,.16);vec2 asp=vec2(uCam.w/uCam.z,1.);
  vec2 g=floor(mod(gl_FragCoord.xy,4.));float r1=(g.x+g.y*4.+.5)/16.,r2=fract(r1*7.+.25*g.x),sum=0.;
  for(int s=0;s<SLICES;s++){float phi=(float(s)+r1)*3.14159/float(SLICES);vec2 w=vec2(cos(phi),sin(phi));
    vec3 dir=vec3(w,0.),ort=dir-dot(dir,v)*v,ax=normalize(cross(dir,v)),pn=n-ax*dot(n,ax);float pl=length(pn),cn=clamp(dot(pn,v)/max(pl,1e-4),-1.,1.),na=sign(dot(ort,pn))*acos(cn);
    float h[2];h[0]=-1.;h[1]=-1.;
    for(int k=0;k<2;k++){float sg=k==0?-1.:1.;for(int j=0;j<TAPS;j++){float t=(float(j)+r2)/float(TAPS);t=t*t+.012;vec2 u=uv+sg*w*asp*rad*t;if(any(greaterThan(abs(u-.5),vec2(.5))))break;
      vec3 q=P(u)-p;float l=length(q),cs=dot(q/l,v),f=clamp(1.-(l*l)/(uR*uR*1.6),0.,1.);h[k]=max(h[k],mix(-1.,cs,f));}}
    float h0=-acos(h[0]),h1=acos(h[1]);h0=na+max(h0-na,-1.5708);h1=na+min(h1-na,1.5708);
    sum+=pl*.25*((-cos(2.*h0-na)+cn+2.*h0*sin(na))+(-cos(2.*h1-na)+cn+2.*h1*sin(na)));}
  float ao=clamp(sum/float(SLICES),0.,1.);o=vec4(mix(pow(ao,1.25),1.,smoothstep(120.,220.,-p.z)));}`;
const AOBLUR=/*glsl*/`uniform sampler2D tA,tH;uniform vec2 px;
void main(){float z=textureLod(tH,uv,0.).a,s=0.,w=0.;for(int y=-2;y<2;y++)for(int x=-2;x<2;x++){vec2 u=uv+(vec2(x,y)+.5)*px;float k=exp(-abs(textureLod(tH,u,0.).a-z)*22./(z*.12+.35));s+=textureLod(tA,u,0.).r*k;w+=k;}o=vec4(s/max(w,1e-4));}`;
// sunlight scattered by humid air, stopped by the shadow cascades
const SHAFT=NOISE+LINZ+/*glsl*/`uniform sampler2D tH;uniform highp sampler2DShadow mShadow;uniform mat4 mShMat,uInv;uniform vec4 mShC[4],mShP;uniform vec3 uEye,uL,uC;uniform float uDens,uSkip;
float sh(vec3 w){vec3 l=(mShMat*vec4(w,1.)).xyz;for(int i=1;i<int(mShP.x);i++){vec2 u=(l.xy-mShC[i].xy)*mShC[i].z;if(max(abs(u.x),abs(u.y))<.48)return texture(mShadow,vec3((u+.5+vec2(i&1,i>>1))*vec2(.5,1./mShP.w),l.z));}return 1.;}
void main(){if(uSkip>.5){o=vec4(0.);return;}float z=min(textureLod(tH,uv,0.).a,130.);vec3 r=vec3((uv*2.-1.)*uCam.zw,-1.);float k=length(r);r=(uInv*vec4(r/k,0.)).xyz;float L=z*k,s=0.,j=mIGN(gl_FragCoord.xy);
  for(int i=0;i<18;i++){float t=(float(i)+j)/18.;t=t*t*L;s+=sh(uEye+r*t)*(2.*sqrt(t/max(L,.01)));}
  s*=L/18.;float c=dot(r,uL),g=.72,ph=(1.-g*g)/(12.566*pow(1.+g*g-2.*g*c,1.5));o=vec4(uC*s*ph*uDens,1.);}`;
const DOWN=/*glsl*/`uniform sampler2D t;uniform vec2 px;uniform float uFirst;
vec3 S(vec2 d){return textureLod(t,uv+d*px,0.).rgb;}float kw(vec3 c){return 1./(1.+max(c.r,max(c.g,c.b))*uFirst);}
void main(){vec3 a=S(vec2(-1,-1)),b=S(vec2(1,-1)),c=S(vec2(-1,1)),d=S(vec2(1,1)),e=S(vec2(-2,-2)),f=S(vec2(0,-2)),g=S(vec2(2,-2)),h=S(vec2(-2,0)),i=S(vec2(0)),j=S(vec2(2,0)),k=S(vec2(-2,2)),l=S(vec2(0,2)),m=S(vec2(2,2));
  vec3 q0=(a+b+c+d)*.25,q1=(e+f+h+i)*.25,q2=(f+g+i+j)*.25,q3=(h+i+k+l)*.25,q4=(i+j+l+m)*.25;
  if(uFirst>0.){float w0=kw(q0)*.5,w1=kw(q1)*.125,w2=kw(q2)*.125,w3=kw(q3)*.125,w4=kw(q4)*.125;o=vec4((q0*w0+q1*w1+q2*w2+q3*w3+q4*w4)/(w0+w1+w2+w3+w4),1.);}
  else o=vec4(q0*.5+(q1+q2+q3+q4)*.125,1.);}`;
const UP=/*glsl*/`uniform sampler2D t,tB;uniform vec2 px;uniform float uMix;
void main(){vec3 s=vec3(0.);for(int y=-1;y<2;y++)for(int x=-1;x<2;x++)s+=textureLod(t,uv+vec2(x,y)*px,0.).rgb*float((2-abs(x))*(2-abs(y)));o=vec4(mix(textureLod(tB,uv,0.).rgb,s/16.,uMix),1.);}`;
const EXPO=/*glsl*/`uniform sampler2D t,tP;uniform vec4 uX;uniform float uRate;
void main(){float s=0.,w=0.;for(int y=0;y<9;y++)for(int x=0;x<12;x++){vec2 u=(vec2(x,y)+.5)/vec2(12.,9.);vec2 c=u-vec2(.5,.45);float k=exp(-dot(c,c)*3.2);s+=k*log(max(dot(textureLod(t,u,0.).rgb,vec3(.2126,.7152,.0722)),1e-5));w+=k;}
  float e=clamp(uX.x/exp(s/w),uX.y,uX.z),p=textureLod(tP,vec2(.5),0.).r;o=vec4(uRate>=1.||p<=0.||isnan(p)?e:exp(mix(log(p),log(e),uRate)));}`;
const FINAL=NOISE+/*glsl*/`uniform sampler2D tC,tB,tA,tH,tE,tS;uniform vec4 uP,uG,uV;uniform vec2 uLoc,pxL;uniform sampler2D tL;uniform vec3 uTint,uLift;uniform vec2 px;uniform float uTime;
vec3 aces(vec3 v){v=mat3(.59719,.07600,.02840,.35458,.90834,.13383,.04823,.01566,.83777)*v;v=(v*(v+.0245786)-.000090537)/(v*(.983729*v+.4329510)+.238081);return clamp(mat3(1.60475,-.10208,-.00327,-.53108,1.10813,-.07276,-.07367,-.00605,1.07602)*v,0.,1.);}
vec3 tone(vec3 c){ // filmic curve, with part of the original hue kept in the highlights
  vec3 a=aces(c*1.28);float l=dot(c,vec3(.2126,.7152,.0722));vec3 k=c/max(l,1e-5)*aces(vec3(l*1.28)).g;return mix(a,clamp(k,0.,1.),.22);}
void main(){vec2 u=uv;vec4 s=textureLod(tC,u,0.);vec3 c=s.rgb;
#ifdef M_AO
  // depth-aware upsample of the half-size occlusion
  float z=textureLod(tH,u,0.).a,w=0.,ao=0.;vec2 h=px*2.;for(int i=0;i<4;i++){vec2 q=u+(vec2(i&1,i>>1)-.5)*h;float k=1./(.004+abs(textureLod(tH,q,0.).a-z)/z);ao+=k*textureLod(tA,q,0.).r;w+=k;}ao/=w;
  c*=mix(1.,ao,clamp(s.a*uP.x,0.,1.));
#endif
#ifdef M_SHAFT
  c+=textureLod(tS,u,0.).rgb;
#endif
  c=mix(c,textureLod(tB,u,0.).rgb,uP.y);
  c*=textureLod(tE,vec2(.5),0.).r*uP.z;
  { // the eye opens up a little where it looks into shade; neighbours across a brightness edge do not count
    const vec3 W=vec3(.2126,.7152,.0722);float e=textureLod(tE,vec2(.5),0.).r*uP.z,l0=log(max(dot(c,W),1e-4)),s=l0*.6,w=.6;
    for(int i=0;i<NEAR;i++){vec2 d=i==0?vec2(0.):i==1?vec2(1.3,.5):i==2?vec2(-.5,1.3):i==3?vec2(-1.3,-.5):vec2(.5,-1.3);float l=log(max(dot(textureLod(tL,u+d*pxL,0.).rgb,W)*e,1e-4)),k=exp(-(l-l0)*(l-l0)*.45);s+=l*k;w+=k;}
    c*=exp(clamp((log(uLoc.y)-s/w)*uLoc.x,0.,.95));}
  vec2 v=(u-.5)*vec2(1.,.82);c*=mix(1.,smoothstep(.98,.18,length(v)*1.05),uP.w);
  c*=uTint;c=tone(c);
  c=pow(c,vec3(1./2.2));
  float l=dot(c,vec3(.25,.6,.15));c=mix(vec3(l),c,uG.x*mix(1.03,.96,l));                // richer shadows, calmer highlights
  c=mix(c,c*c*(3.-2.*c),uG.y);c+=uLift*(1.-c)*(1.-c);
  c+=(mHash(gl_FragCoord.xy+fract(uTime)*61.)-.5)*uG.z;
  o=vec4(clamp(c,0.,1.),uG.w>0.?1.:dot(c,vec3(.299,.587,.114)));}`;
const FXAA=/*glsl*/`uniform sampler2D t;uniform vec2 px;uniform float uSharp,uAA;
void main(){vec4 m=textureLod(t,uv,0.);vec3 c=m.rgb;float lm=m.a,nw=textureLod(t,uv+vec2(-1,-1)*px,0.).a,ne=textureLod(t,uv+vec2(1,-1)*px,0.).a,sw=textureLod(t,uv+vec2(-1,1)*px,0.).a,se=textureLod(t,uv+px,0.).a;
  float lo=min(lm,min(min(nw,ne),min(sw,se))),hi=max(lm,max(max(nw,ne),max(sw,se)));
  if(uAA>0.&&hi-lo>max(.045,hi*.11)){vec2 d=vec2(-((nw+ne)-(sw+se)),(nw+sw)-(ne+se));float k=1./(min(abs(d.x),abs(d.y))+max((nw+ne+sw+se)*.03125,.0078));d=clamp(d*k,-8.,8.)*px;
    vec4 a=.5*(textureLod(t,uv+d*(1./3.-.5),0.)+textureLod(t,uv+d*(2./3.-.5),0.)),b=a*.5+.25*(textureLod(t,uv-d*.5,0.)+textureLod(t,uv+d*.5,0.));c=b.a<lo||b.a>hi?a.rgb:b.rgb;}
  else if(uSharp>0.){vec3 n=textureLod(t,uv+vec2(0.,px.y),0.).rgb+textureLod(t,uv-vec2(0.,px.y),0.).rgb+textureLod(t,uv+vec2(px.x,0.),0.).rgb+textureLod(t,uv-vec2(px.x,0.),0.).rgb;c=clamp(c+(c*4.-n)*uSharp*(1.-min((hi-lo)*2.2,.85)),0.,1.);}
  o=vec4(c,1.);}`;
const DOF=LINZ+/*glsl*/`uniform sampler2D tC,tH;uniform vec4 uF;uniform vec2 px;
float coc(float z){return clamp((abs(z-uF.x)-uF.x*uF.z)/max(z,.1)*uF.y,0.,1.);}
void main(){vec4 s=textureLod(tC,uv,0.);float z=textureLod(tH,uv,0.).a,r=coc(z);vec3 c=s.rgb;float w=1.;
  for(int i=1;i<49;i++){float a=float(i)*2.39996,d=sqrt(float(i)/48.);vec2 u=uv+vec2(cos(a),sin(a))*d*px*uF.w;float q=textureLod(tH,u,0.).a,k=coc(q);k=q>z+.3?min(k,r):k;float g=smoothstep(d-.12,d+.02,k);c+=textureLod(tC,u,0.).rgb*g;w+=g;}
  o=vec4(c/w,s.a);}`;

export function createPost(ctx,q){
  const {renderer:r,camera}=ctx,size=new T.Vector2(),P={q,scale:1,grade:{ao:1,bloom:.055,exposure:1,vignette:.42,sat:1.10,contrast:.26,grain:.010,local:.34,tint:new T.Vector3(1,1,1),lift:new T.Vector3(0,0,0)},dof:null,expo:{key:.2,lo:.05,hi:4}};
  let w=0,h=0,rt,half,ao,ao2,shaft,mips=[],ups=[],ldr,dofRT;const cam=new T.Vector4(),v2=()=>new T.Vector2();
  const ex=[0,1].map(()=>target(1,1,{format:T.RedFormat,minFilter:T.NearestFilter,magFilter:T.NearestFilter}));
  const pHalf=new Pass(HALF,{tC:{value:null},tZ:{value:null},px:{value:v2()},uCam:{value:cam}});
  const pAO=q.ao&&new Pass(AO.replaceAll('SLICES',q.ao>1?'3':'2').replaceAll('TAPS',q.ao>1?'4':'3'),{tH:{value:null},px:{value:v2()},uCam:{value:cam},uR:{value:1.5}});
  const pBlur=new Pass(AOBLUR,{tA:{value:null},tH:{value:null},px:{value:v2()}});
  const pShaft=q.shafts&&new Pass(SHAFT,{tH:{value:null},uCam:{value:cam},mShadow:G.mShadow,mShMat:G.mShMat,mShC:G.mShC,mShP:G.mShP,uInv:{value:new T.Matrix4()},uEye:{value:new T.Vector3()},uL:{value:new T.Vector3()},uC:{value:new T.Color()},uDens:{value:0},uSkip:{value:0}});
  const pDown=new Pass(DOWN,{t:{value:null},px:{value:v2()},uFirst:{value:0}}),pUp=new Pass(UP,{t:{value:null},tB:{value:null},px:{value:v2()},uMix:{value:.5}});
  const pEx=new Pass(EXPO,{t:{value:null},tP:{value:null},uX:{value:new T.Vector4()},uRate:{value:1}});
  const pF=new Pass(`#define NEAR ${q.defines.MIT_FAST?3:5}\n`+(q.ao?'#define M_AO\n':'')+(q.shafts?'#define M_SHAFT\n':'')+FINAL,{tC:{value:null},tB:{value:null},tA:{value:null},tH:{value:null},tE:{value:null},tS:{value:null},tL:{value:null},pxL:{value:v2()},uLoc:{value:v2()},uP:{value:new T.Vector4()},uG:{value:new T.Vector4()},uV:{value:new T.Vector4()},uTint:{value:P.grade.tint},uLift:{value:P.grade.lift},px:{value:v2()},uTime:G.mTime});
  const pFX=new Pass(FXAA,{t:{value:null},px:{value:v2()},uSharp:{value:.12},uAA:{value:1}});
  const pDof=new Pass(DOF,{tC:{value:null},tH:{value:null},uF:{value:new T.Vector4()},px:{value:v2()},uCam:{value:cam}});
  const free=()=>{for(const t of [rt,half,ao,ao2,shaft,ldr,dofRT,...mips,...ups])t?.dispose();rt?.depthTexture?.dispose();mips=[];ups=[];dofRT=null;};
  function resize(){
    r.getDrawingBufferSize(size);const W=Math.max(16,Math.round(size.x*P.scale)),H=Math.max(16,Math.round(size.y*P.scale));if(W===w&&H===h)return;free();w=W;h=H;
    rt=new T.WebGLRenderTarget(w,h,{type:T.HalfFloatType,format:T.RGBAFormat,samples:q.msaa,minFilter:T.LinearFilter,magFilter:T.LinearFilter,generateMipmaps:false});
    rt.depthTexture=new T.DepthTexture(w,h,T.UnsignedIntType);
    const a=w>>1,b=h>>1;half=target(a,b,{generateMipmaps:q.ssr,minFilter:q.ssr?T.LinearMipmapLinearFilter:T.LinearFilter});
    const one={type:T.UnsignedByteType,format:T.RedFormat};if(q.ao){ao=target(a,b,one);ao2=target(a,b,one);}else ao=ao2=null;shaft=q.shafts?target(a>>1,b>>1):null;
    for(let x=a>>1,y=b>>1,i=0;i<q.bloom&&Math.min(x,y)>3;i++,x>>=1,y>>=1){mips.push(target(x,y));ups.push(target(x,y));}
    ldr=target(w,h,{type:T.UnsignedByteType});P.w=w;P.h=h;G.mPrevOn.value=0;
  }
  const rot=new T.Matrix4();let flip=0,first=true;
  P.setScale=s=>{P.scale=s;};P.resize=resize;P.target=()=>rt;
  P.setQuality=n=>{const s=n.msaa!==q.msaa;P.q=q=n;if(s)w=0;};              // amounts only, the shaders stay
  P.render=(dt,sky)=>{
    resize();const {scene}=ctx,tm=r.toneMapping,oc=r.outputColorSpace;r.toneMapping=T.NoToneMapping;
    cam.set(camera.near,camera.far,Math.tan(camera.fov*Math.PI/360)/camera.zoom*camera.aspect,Math.tan(camera.fov*Math.PI/360)/camera.zoom);
    r.setRenderTarget(rt);r.render(scene,camera);r.setRenderTarget(null);r.toneMapping=tm;
    pHalf.u.tC.value=rt.texture;pHalf.u.tZ.value=rt.depthTexture;pHalf.u.px.value.set(1/w,1/h);pHalf.render(r,half);
    if(q.ssr){rot.copy(camera.matrixWorldInverse).setPosition(0,0,0);G.mPrevVP.value.multiplyMatrices(camera.projectionMatrix,rot);camera.getWorldPosition(G.mPrevCam.value);G.mPrev.value=half.texture;G.mPrevOn.value=1;}
    const hx=1/half.width,hy=1/half.height;
    if(q.ao&&q.skipAO){if(!ao2.clean){const old=r.getRenderTarget(),c=r.getClearColor(new T.Color()),k=r.getClearAlpha();r.setRenderTarget(ao2);r.setClearColor(0xffffff,1);r.clear();r.setClearColor(c,k);r.setRenderTarget(old);ao2.clean=true;}}
    else if(q.ao){ao2.clean=false;pAO.u.tH.value=half.texture;pAO.u.px.value.set(hx,hy);pAO.render(r,ao);pBlur.u.tA.value=ao.texture;pBlur.u.tH.value=half.texture;pBlur.u.px.value.set(hx,hy);pBlur.render(r,ao2);}
    if(q.shafts){const u=pShaft.u;u.uSkip.value=q.skipShafts?1:0;u.tH.value=half.texture;u.uInv.value.copy(camera.matrixWorld).setPosition(0,0,0);camera.getWorldPosition(u.uEye.value);u.uL.value.copy(sky.key);u.uC.value.copy(sky.keyColor);u.uDens.value=P.shaft??.0006;pShaft.render(r,shaft);}
    let src=half;mips.forEach((m,i)=>{pDown.u.t.value=src.texture;pDown.u.px.value.set(1/src.width,1/src.height);pDown.u.uFirst.value=i?0:1;pDown.render(r,m);src=m;});
    let up=mips.at(-1);for(let i=mips.length-2;i>=0;i--){pUp.u.t.value=up.texture;pUp.u.tB.value=mips[i].texture;pUp.u.px.value.set(1/up.width,1/up.height);pUp.u.uMix.value=.62;pUp.render(r,ups[i]);up=ups[i];}
    const e0=ex[flip],e1=ex[flip^=1];pEx.u.t.value=mips.at(-2>=-mips.length?-2:-1).texture;pEx.u.tP.value=e0.texture;pEx.u.uX.value.set(P.expo.key,P.expo.lo,P.expo.hi,0);pEx.u.uRate.value=first||P.snap?1:1-Math.exp(-dt*1.7);pEx.render(r,e1);first=false;
    let col=rt.texture;
    if(P.dof){dofRT??=target(w,h);const u=pDof.u;u.tC.value=col;u.tH.value=half.texture;u.uF.value.set(P.dof.focus||4,P.dof.aperture||1,P.dof.sharp||.08,P.dof.radius||h*.016);u.px.value.set(1/w,1/h);pDof.render(r,dofRT);col=dofRT.texture;}
    const u=pF.u,g=P.grade;u.tC.value=col;u.tB.value=up.texture;u.tA.value=ao2?.texture;u.tH.value=half.texture;u.tE.value=e1.texture;u.tS.value=shaft?.texture;u.px.value.set(1/w,1/h);{const m=mips[Math.min(2,mips.length-1)];u.tL.value=m.texture;u.pxL.value.set(1/m.width,1/m.height);}u.uLoc.value.set(g.local,.17);
    u.uP.value.set(g.ao,g.bloom,g.exposure,g.vignette);const two=q.fxaa||P.scale<.99||q.sharpen||q.skipAO;u.uG.value.set(g.sat,g.contrast,g.grain,two?0:1); // last pass: opaque, or the page shows through
    pF.render(r,two?ldr:null);
    if(two){pFX.u.t.value=ldr.texture;pFX.u.px.value.set(1/w,1/h);pFX.u.uAA.value=q.fxaa?1:0;pFX.u.uSharp.value=q.sharpen||0;pFX.render(r,null);}
    r.outputColorSpace=oc;
  };
  P.textures=()=>({rt,half,ao:ao2,shaft,mips});
  P.dispose=()=>{free();ex.forEach(e=>e.dispose());G.mPrevOn.value=0;w=h=0;};
  return P;
}
