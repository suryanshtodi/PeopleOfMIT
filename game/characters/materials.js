// Materials of all people. The vertex shader reads bones and personal data from two float textures, so one draw call shows everybody who wears a part.
import * as T from 'three';
import {ROW} from './rig.js';

export const FIELDS = 16;            // texels per person: see person() in crowd.js
export const U = {uPose: {value: null}, uData: {value: null}, uBaked: {value: null}, uNow: {value: 0}, uLash: {value: 1}};

const VERT = /*glsl*/`
attribute vec4 iA;attribute float aKind;attribute vec4 aJoint,aWeight;attribute vec3 aHeavy,aSlim,aStrong;
uniform highp sampler2D uPose,uData,uBaked;uniform highp sampler2D uLayers;uniform vec4 uLayer;uniform float uBuild,uInset;uniform vec4 uBox;uniform mat4 uPlace;uniform float uBone;
varying vec2 vUv2;varying vec3 vRest;flat varying float vKind;varying vec4 vC1,vC2,vP;
vec4 dat(int i){return texelFetch(uData,ivec2(i,int(iA.x)),0);}
void bones(float row,float k,bool baked,inout vec4 a,inout vec4 b,inout vec4 c){
#ifdef P_ITEM
  for(int i=0;i<1;i++){float w=k;int x=int(uBone)*3,y=int(row);
#else
  for(int i=0;i<4;i++){float w=aWeight[i]*k;if(w<=0.)continue;int x=int(aJoint[i]+.5)*3,y=int(row);
#endif
    if(baked){a+=w*texelFetch(uBaked,ivec2(x,y),0);b+=w*texelFetch(uBaked,ivec2(x+1,y),0);c+=w*texelFetch(uBaked,ivec2(x+2,y),0);}
    else{a+=w*texelFetch(uPose,ivec2(x,y),0);b+=w*texelFetch(uPose,ivec2(x+1,y),0);c+=w*texelFetch(uPose,ivec2(x+2,y),0);}}
}
vec4 lay(int l,int o){int i=(l*int(uLayer.x)+gl_VertexID)*2+o;return (texelFetch(uLayers,ivec2(i&2047,i>>11),0)*255.-128.)/127.;}
bool person(inout vec3 n,out vec3 p){
  vec4 d0=dat(0),d1=dat(1),d2=dat(2),d3=dat(3),d13=dat(13);p=position*uBox.w+uBox.xyz;vKind=aKind;vUv2=uv;vRest=p;
#ifdef P_LIMBS
  if((int(d1.z)>>int(aKind+.5)&1)==1){p=vec3(0.);return false;}
#endif
#ifdef P_ITEM
  if(floor(aKind/16.)>iA.y){p=vec3(0.);return false;}
  p=(uPlace*vec4(p,1.)).xyz;n=mat3(uPlace)*n;vKind=mod(aKind,16.);
#endif
  p+=uBuild*(d3.x*aHeavy+d3.y*aSlim+d3.z*aStrong);
#ifdef P_FACE
  if(uLayer.y>0.){vec4 a=dat(10),b=dat(11),c=dat(12),e=dat(13);
    for(int i=0;i<int(uLayer.y);i++){float w=i<4?a[i]:i<8?b[i-4]:i<12?c[i-8]:e[i-12];if(abs(w)<.01)continue;p+=lay(i,0).xyz*uLayer.z*w;n+=lay(i,1).xyz*uLayer.w*w;}}
#endif
  vec4 a=vec4(0.),b=vec4(0.),c=vec4(0.);bool baked=d2.w>.5;
  bones(d2.x,1.-d2.z,baked,a,b,c);if(d2.z>0.)bones(d2.y,d2.z,baked,a,b,c);
#ifdef P_TUCK
  if(d13.z>0.)p-=n*mix(.034,.065,smoothstep(.72,.66,d13.z))*smoothstep(d13.z-.030,d13.z+.012,vRest.y);  // under the hem of the top, deep under a kurta
#endif
  p-=n*uInset;
  vec4 q=vec4(p,1.);p=vec3(dot(a,q),dot(b,q),dot(c,q))*d0.w;n=vec3(dot(a.xyz,n),dot(b.xyz,n),dot(c.xyz,n));
  p=vec3(p.x*d1.y+p.z*d1.x,p.y,p.z*d1.y-p.x*d1.x)+d0.xyz;n=vec3(n.x*d1.y+n.z*d1.x,n.y,n.z*d1.y-n.x*d1.x);
  return true;
}
`;
const PASS = {
  skin: 'vC1=dat(4);vC2=dat(5);vP=vec4(dat(14).xy,dat(3).w,dat(14).z);',
  top: 'vC1=dat(6);vC2=dat(7);vP=vec4(dat(3).w,iA.yzw);', bottom: 'vC1=dat(8);vC2=vec4(dat(8).rgb*.5,0.);vP=vec4(dat(3).w,iA.yzw);', shoes: 'vC1=dat(9);vC2=vec4(.8,.8,.78,0.);vP=vec4(dat(3).w,iA.yzw);',
  fur: 'vC1=dat(4);vC2=dat(5);vP=vec4(0.);', item: 'vC1=dat(15);vC2=dat(5);vP=vec4(dat(3).w,0.,0.,0.);', wrap: 'vC1=vec4(dat(7).rgb,0.);vC2=dat(7);vP=vec4(dat(3).w,0.,0.,0.);', hair: 'vC1=dat(5);vC2=dat(4);vP=vec4(dat(3).w,iA.yzw);', plain: 'vC1=dat(15);vC2=dat(5);vP=vec4(dat(3).w,iA.yzw);'};

const FRAG = /*glsl*/`
varying vec2 vUv2;varying vec3 vRest;flat varying float vKind;varying vec4 vC1,vC2,vP;
uniform sampler2D uMap,uFine,uMask;uniform vec4 uTex;uniform highp float uNow;
float pH(vec2 p){vec3 q=fract(vec3(p.xyx)*.1031);q+=dot(q,q.yzx+33.33);return fract((q.x+q.y)*q.z);}
float pN(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(pH(i),pH(i+vec2(1,0)),f.x),mix(pH(i+vec2(0,1)),pH(i+1.),f.x),f.y);}
vec3 bend(vec3 n,vec2 g){ // normal from a tangent-space slope along vUv2
  vec3 a=dFdx(-vViewPosition),b=dFdy(-vViewPosition);vec2 s=dFdx(vUv2),t=dFdy(vUv2);
  vec3 p=cross(b,n),q=cross(n,a),u=p*s.x+q*t.x,v=p*s.y+q*t.y;float m=max(dot(u,u),dot(v,v));
  return m>0.?normalize(n+(u*g.x+v*g.y)*inversesqrt(m)):n;}
vec2 slope=vec2(0.);float rough=.9,fold=1.,skinny=0.,gloss=1.,specK=1.;
`;
const COLOR = {
  // ---- skin, eyes, teeth, lashes ----
  skin: /*glsl*/`
  {vec3 tone=vC1.rgb;float k=vKind;rough=.52;skinny=1.;
#ifdef P_FACE
  if(k<.5){
    vec3 d=pow(texture2D(uMap,vUv2).rgb,vec3(2.2))*2.;vec4 f=texture2D(uFine,vUv2),m=texture2D(uMask,vUv2);
    slope=(f.rg-.5)*2.2;vec3 lip=vec3(.80,.52,.50);float dark=clamp(1.-dot(tone,vec3(.5)),0.,1.);
    diffuseColor.rgb=tone*mix(vec3(1.),d,.9);
    diffuseColor.rgb=mix(diffuseColor.rgb,tone*mix(vec3(.80,.56,.56),vec3(.74,.60,.60),dark),f.b*.75);
    diffuseColor.rgb*=mix(vec3(1.),vec3(1.06,.95,.93),smoothstep(.03,.0,abs(abs(vRest.x)-.036))*smoothstep(.03,.0,abs(vRest.y-uTex.y+.036)));
    float pore=pN(vUv2*900.);diffuseColor.rgb*=.97+.06*pore;
    vec3 hc=vC2.rgb;float brow=m.r*1.05,area=texture2D(uMask,vUv2,3.5).g,scalp=m.b*vC2.a;
    float beard=clamp(area*vC1.a*(.55+.6*vC1.a)+(m.g-area*.75)*smoothstep(.0,.25,vC1.a)*(.35+.65*vC1.a),0.,1.)*smoothstep(.02,.3,area);
    diffuseColor.rgb=mix(diffuseColor.rgb,hc*1.1,clamp(max(brow*.9,max(beard,scalp)),0.,.96));
    rough=mix(.50,.42,smoothstep(.02,.0,abs(vRest.x))*step(uTex.y-.04,vRest.y));rough=mix(rough,.36,f.b*.8);rough=mix(rough,.75,max(beard,max(brow,scalp)));skinny=1.-max(beard,scalp);
  }else if(k<1.5){diffuseColor.rgb=tone*.97;}
  else if(k<2.5){ // the eye: iris around the gaze direction
    vec2 e=vec2(vUv2.x*2.-1.,1.-vUv2.y*2.)-vP.xy;float r=length(e),a=atan(e.y,e.x);skinny=0.;
    float iris=smoothstep(.465,.425,r),pupil=smoothstep(.215,.185,r);
    vec3 ic=mix(vec3(.050,.022,.010),vec3(.16,.075,.028),pN(vec2(a*7.,r*5.))*smoothstep(.12,.42,r));ic*=.45+.75*smoothstep(.47,.2,abs(r-.30)*2.);ic*=1.-.7*smoothstep(.36,.46,r);
    vec3 white=vec3(.66,.61,.57)*(1.-.35*smoothstep(.55,1.,r))*mix(vec3(1.),vec3(1.,.86,.82),smoothstep(.5,.95,abs(vUv2.x*2.-1.)));
    diffuseColor.rgb=mix(white,ic,iris)*(1.-pupil*.93);float lid=smoothstep(.0,.55,1.-vUv2.y*2.);diffuseColor.rgb*=1.-.68*lid;vec2 g=e+vP.xy*.6;diffuseColor.rgb+=1.1*smoothstep(.115,.06,length(g-vec2(.15,.20)))+.10*smoothstep(.20,.05,length(g-vec2(-.17,-.16)));rough=.12;specK=.22;gloss=1.;
  }else if(k<3.5){diffuseColor.rgb=vec3(.17,.15,.13);fold=.35;rough=.45;skinny=0.;}
  else if(k<4.5){float x=vUv2.x*34.,h=abs(fract(x+vUv2.y*1.4)-.5)*2.,far=fwidth(x),low=step(vRest.y,uTex.y);float line=(1.-low)*step(vUv2.y,.42);if((h<.30+.35*low+vUv2.y*.55||far>.9)&&line<.5||low*far>.22)discard;diffuseColor.rgb=vec3(.012,.009,.008);skinny=0.;rough=.9;}
  else{diffuseColor.rgb=vec3(.5);skinny=0.;}
#else
  vec3 d=pow(texture2D(uMap,vUv2).rgb,vec3(2.2))*2.;float pore=pN(vUv2*1500.);
  diffuseColor.rgb=tone*mix(vec3(1.),d,.8)*(.965+.07*pore);if(k>.5&&k<1.5||k>4.5&&k<5.5)diffuseColor.rgb*=.94;rough=.58;
#endif
  rough=mix(rough,.26,vP.z*.7);}`,
  // ---- cloth ----
  cloth: /*glsl*/`
  {vec4 m=texture2D(uMap,vUv2);slope=(m.rg-.5)*2.*uTex.w;fold=m.b*1.15;vec2 w=vUv2*uTex.x;vec3 c1=vC1.rgb,c2=vC2.rgb,c=c1;float id=vC1.a,s=max(vC2.a,.02);
    float px=max(fwidth(w.x),fwidth(w.y));
    if(id>.5){ // checks, stripes, prints; faded out where they are finer than a pixel
      vec2 g=w/s,aa=vec2(px/s*1.2);vec2 b=smoothstep(.25-aa,.25+aa,abs(fract(g)-.5));float far=clamp(1.-aa.x*1.6,0.,1.);
      if(id<1.5)c=mix(c1,c2,mix(.5,(b.x+b.y)*.5,far));                                   // gingham
      else if(id<2.5){vec2 l=smoothstep(.40-aa,.44+aa,abs(fract(g)-.5)),t=smoothstep(.45-aa,.47+aa,abs(fract(g+.27)-.5));c=mix(c1,c2,mix(.16,max(l.x,l.y)*.8,far));c=mix(c,c*.45,max(t.x,t.y)*far*.8);} // tattersall
      else if(id<3.5)c=mix(c1,c2,mix(.5,b.y,far));                                       // bands
      else if(id<4.5)c=mix(c1,c2,mix(.2,smoothstep(.38-aa.x,.42+aa.x,abs(fract(g.x)-.5)),far)); // pinstripe
      else if(id<5.5){vec2 q=fract(g+vec2(0.,step(1.,mod(g.x,2.))*.5))-.5;float d=length(q),p=abs(sin(atan(q.y,q.x)*2.5))*.12+.17;c=mix(c1,c2,smoothstep(p+aa.x,p-aa.x,d)*far*.9);} // small flowers
      else if(id<6.5){float y=vRest.y-uTex.y;c=mix(c1,c2,smoothstep(.0,.004,y)*smoothstep(.13,.126,y));}  // chest band
    }
#ifdef P_DENIM
    float wear=pN(w*9.)*.6+pN(w*31.)*.4;c*=1.+uTex.z*.42*(fold-1.)+.10*(wear-.5);c=mix(c,c*1.55+.035,uTex.z*.42*smoothstep(.95,1.13,fold));
    float tw=sin((w.x+w.y)*2600.),th=sin(w.x*3900.);float f=clamp(1.-px*900.,0.,1.);c*=1.+f*(.16*tw+.08*th);c=mix(c,vec3(.52,.30,.12),m.a*.85*step(.5,vP.w+.6));
#else
    c=mix(c,c2,m.a*step(.5,vP.y));float f=clamp(1.-px*700.,0.,1.);c*=1.+f*.09*(sin(w.x*3600.)*sin(w.y*3600.));c*=.97+.06*pN(w*60.);
#endif
    c*=mix(1.,clamp(fold,.35,1.1),.62);
    float nv=clamp(dot(normalize(vNormal),normalize(vViewPosition)),0.,1.);c*=1.+.30*pow(1.-nv,3.);
    rough=.88;specK=.55;c*=1.-.42*vP.x;rough=mix(rough,.42,vP.x*.7);diffuseColor.rgb=c;}`,
  // ---- things in one colour with a soft shade from vertex kind: shoes, straps, glasses ----
  plain: /*glsl*/`{vec4 m=texture2D(uMap,vUv2);vec3 c=vKind<.5?vC1.rgb:vKind<1.5?vC2.rgb:vKind<2.5?vec3(.02):vKind<3.5?vec3(.55):vC1.rgb*.6;slope=(m.rg-.5)*2.;fold=m.b*1.15;c*=mix(1.,fold,.7);diffuseColor.rgb=c;rough=vKind>1.5&&vKind<2.5?.45:.72;rough=mix(rough,.3,vP.x*.7);}`,
  // ---- dogs and cats: ginger parts of the picture take the first coat colour, white parts the second ----
  fur: /*glsl*/`{vec3 t=pow(texture2D(uMap,vUv2).rgb,vec3(2.2));float l=dot(t,vec3(.3,.55,.15)),g=clamp((t.r-t.b*1.6)*3.2,0.,1.),dark=smoothstep(.10,.03,l);
    float n=pN(vec2(vRest.x*260.+vRest.z*90.,vRest.y*70.+vRest.z*260.));vec3 a=vC1.rgb*(.55+1.5*l),b=vC2.rgb*(.55+.75*l);
    if(uTex.z>.5){float s=sin(vRest.z*95.+sin(vRest.y*40.)*1.3);a*=1.-.45*smoothstep(.1,.7,s)*step(.3,fract(vC1.a*7.));}
    vec3 c=mix(b,a,g);c*=.82+.36*n;float pink=clamp((t.r-t.g)*2.-(t.g-t.b)*8.,0.,1.);c=mix(c,t,pink*.6);diffuseColor.rgb=mix(c,t*.8,dark);rough=mix(.92,.18,dark);specK=mix(.4,.9,dark);}`,
  // ---- carried things: kinds as in tools/people/items.py ----
  item: /*glsl*/`{const vec4 C[16]=vec4[](vec4(.42,.27,.14,.9),vec4(.78,.77,.74,.4),vec4(.55,.56,.57,.25),vec4(.20,.085,.035,.15),vec4(.55,.60,.60,.08),vec4(.74,.71,.64,.85),vec4(.86,.80,.66,.6),vec4(.52,.27,.09,.8),vec4(.12,.32,.06,.7),vec4(.50,.03,.02,.3),vec4(.80,.42,.05,.5),vec4(.015,.015,.017,.35),vec4(0.),vec4(.05,.09,.14,.08),vec4(.40,.23,.11,.6),vec4(.05,.16,.42,.35));
    int k=int(vKind+.5);vec4 c=C[k];if(k==12)c=vec4(vC1.rgb,.55);diffuseColor.rgb=c.rgb;rough=c.a;if(k==13)totalEmissiveRadiance=vec3(.25,.4,.6)*.5;}`,
  // ---- hair cards: r strand shade, g root to tip, b strand id, a cover ----
  hair: /*glsl*/`{vec4 m=texture2D(uMap,vUv2);float a=vKind>.5?1.:clamp((m.a-.42)/max(fwidth(m.a),1e-3)+.5,0.,1.);if(a<.02)discard;
    vec3 c=vC1.rgb*(.55+.9*m.r)*mix(.55,1.12,smoothstep(0.,.55,m.g));
    if(vKind>.5&&uTex.w>.5)c=mix(c,vC2.rgb*.55,smoothstep(.0045,.0015,abs(vRest.x-uTex.x))*step(uTex.y,vRest.z)*step(uTex.z,vRest.y));c=mix(c,c*vec3(1.35,1.1,.9),m.b*.35);diffuseColor.rgb=c;diffuseColor.a=a;fold=mix(.45,1.,smoothstep(0.,.4,m.g));fold*=.35+.9*m.r;rough=.5;rough=mix(rough,.34,vP.x*.7);specK=.28;}`};

const LIGHT = /*glsl*/`
#include <lights_physical_pars_fragment>
void RE_Direct_People(const in IncidentLight l,const in vec3 gp,const in vec3 gn,const in vec3 gv,const in vec3 gc,const in PhysicalMaterial m,inout ReflectedLight o){
  float nl=dot(gn,l.direction);vec3 w=vec3(.075,.050,.038)*skinny;vec3 d=clamp((nl+w)/((1.+w)*(1.+w)),0.,1.);
  o.directDiffuse+=d*l.color*BRDF_Lambert(m.diffuseColor);
#ifdef P_HAIR
  { // two shifted bands across the strands
    vec3 t=normalize(cross(gn,cross((viewMatrix*vec4(0.,1.,0.,0.)).xyz,gn))+1e-4),h=normalize(l.direction+gv);float th=dot(normalize(t+gn*.12),h),t2=dot(normalize(t-gn*.18),h);
    float s=pow(max(1.-th*th,0.),70.)*.055,r=pow(max(1.-t2*t2,0.),22.)*.3;o.directSpecular+=l.color*clamp(nl+.25,0.,1.)*(vec3(s)+m.diffuseColor*r)*fold*.6;}
#else
  o.directSpecular+=clamp(nl,0.,1.)*l.color*BRDF_GGX_Multiscatter(l.direction,gv,gn,m)*gloss;
#endif
}
#undef RE_Direct
#define RE_Direct RE_Direct_People
`;
const white = new T.DataTexture(new Uint8Array([128, 128, 222, 0]), 1, 1);
white.needsUpdate = true;
const none = new T.DataTexture(new Uint8Array([128, 128, 128, 128]), 1, 1);
none.needsUpdate = true;

/** kind: skin | cloth | plain | hair; colours: skin | top | bottom | shoes | hair | plain. */
export function material(kind, colours, {defines = {}, map = white, fine = none, mask = none, tex = [1, 0, 0, 1], build = 0, box = [0, 0, 0, 1], layers = null, layer = [0, 0, 0, 0], side = T.FrontSide, cutout = false, place = new T.Matrix4(), bone = 0} = {}) {
  const own = {uMap: {value: map}, uFine: {value: fine}, uMask: {value: mask}, uTex: {value: new T.Vector4(...tex)}, uBuild: {value: build}, uBox: {value: new T.Vector4(...box)}, uInset: {value: 0}, uPlace: {value: place}, uBone: {value: bone}, uLayers: {value: layers ?? none}, uLayer: {value: new T.Vector4(...layer)}};
  const m = new T.MeshStandardMaterial({side, roughness: .8, metalness: 0});
  m.defines = {...m.defines, ...defines};
  if (cutout) m.alphaToCoverage = true;
  m.mitKey = 'people-' + kind + colours + (cutout ? 'c' : '');
  m.onBeforeCompile = s => {
    Object.assign(s.uniforms, U, own);
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\n' + VERT)
      .replace('#include <beginnormal_vertex>', 'vec3 objectNormal=normal,pPos;bool pOn=person(objectNormal,pPos);' + PASS[colours])
      .replace('#include <begin_vertex>', 'vec3 transformed=pPos;').replace('#include <project_vertex>', '#include <project_vertex>\nif(!pOn)gl_Position=vec4(2.,2.,2.,1.);');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nuniform float uLash;\n' + FRAG)
      .replace('#include <map_fragment>', COLOR[kind])
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor=rough;')
      .replace('#include <normal_fragment_maps>', 'normal=bend(normal,slope*(gl_FrontFacing?1.:-1.));')
      .replace('#include <lights_physical_pars_fragment>', LIGHT)
      .replace('#include <lights_physical_fragment>', '#include <lights_physical_fragment>\nmaterial.specularColor*=specK;material.specularF90*=specK;')
      .replace('#include <aomap_fragment>', '#include <aomap_fragment>\nreflectedLight.indirectDiffuse*=mix(1.,clamp(fold,.3,1.),.8);reflectedLight.indirectSpecular*=clamp(fold,.2,1.);\nif(skinny>.5)reflectedLight.indirectDiffuse*=vec3(1.05,.99,.96);');
  };
  m.own = own;
  return m;
}
/** Depth for the sun's shadow maps; `inset` keeps the coarse shadow body inside the fine one. */
export function depth(source, cutout = false) {
  const m = new T.MeshDepthMaterial({side: T.DoubleSide}), own = {...source.own, uInset: {value: cutout ? .004 : .009}};
  m.defines = {...source.defines, STANDARD: undefined};
  delete m.defines.STANDARD; delete m.defines.PHYSICAL;
  m.mitKey = 'people-depth' + cutout;
  m.onBeforeCompile = s => {
    Object.assign(s.uniforms, U, own);
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\n' + VERT).replace('#include <begin_vertex>', 'vec3 pn=normal,transformed;bool pOn=person(pn,transformed);').replace('#include <project_vertex>', '#include <project_vertex>\nif(!pOn)gl_Position=vec4(2.,2.,2.,1.);');
    if (cutout) s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec2 vUv2;flat varying float vKind;uniform sampler2D uMap;').replace('#include <map_fragment>', 'if(vKind<.5&&texture2D(uMap,vUv2).a<.4)discard;');
  };
  return m;
}
export {ROW};
