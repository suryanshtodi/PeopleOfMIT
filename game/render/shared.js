// Uniforms and shader code shared by every material in the scene, whoever created it.
// Three's lighting and fog chunks are replaced, so any MeshStandard, Lambert or Phong material automatically gets
// cascaded sun shadows, sky visibility, lamp light, cloud shadows and coloured haze.
import * as T from 'three';

const v4=(x=0,y=0,z=0,w=0)=>new T.Vector4(x,y,z,w);
const px=(data,fmt=T.RGBAFormat,type=T.UnsignedByteType)=>{const t=new T.DataTexture(data,1,1,fmt,type);t.needsUpdate=true;return t;};
const blank=px(new Uint8Array([128,128,128,255]));
const farDepth=new T.DepthTexture(1,1);farDepth.compareFunction=T.LessEqualCompare;farDepth.needsUpdate=true;
const noLamp=px(new Uint8Array(4),T.RGBAIntegerFormat);noLamp.internalFormat='RGBA8UI';

export const G={
  mTime:{value:0},
  mShadow:{value:farDepth},mShMat:{value:new T.Matrix4()},mShC:{value:[v4(),v4(),v4(),v4()]},mShP:{value:v4(0,1,1.4,1)}, // cascades, atlas px, normal offset, rows
  mCover:{value:blank},mCoverP:{value:v4(0,0,1,0)},           // heights from above: centre x z, 1/size, on
  mGround:{value:blank},mGroundP:{value:v4(0,0,0,0)},         // terrain height and kind: x0 z0 1/w 1/h, w=0 means missing
  mCanopy:{value:px(new Uint8Array(4))},                      // tree cover over the same area as mGround: density, underside height
  mLampG:{value:noLamp},mLampD:{value:blank},mLampP:{value:v4(0,0,1,0)}, // x0 z0 1/cell brightness
  mNoise:{value:blank},
  mSky:{value:blank},mFog:{value:v4(.00025,.02,0,.97)},mFogAdd:{value:new T.Vector3()},
  mWet:{value:v4(0,0,0,1)},                                   // wetness, rain now, lightning, wind
  mCloud:{value:v4(0,0,0,0)},                                 // drift x z, coverage, strength
  mAmb:{value:v4(1,.16,0,0)},                                 // ambient scale, floor under cover, sun bounce
  mPrev:{value:blank},mPrevVP:{value:new T.Matrix4()},mPrevCam:{value:new T.Vector3()},mPrevOn:{value:0},
  mNight:{value:0},                                           // 0 day, 1 lamps on
  mWind:{value:v4(1,0,.3,0)}                                  // direction x z, strength, gust phase
};

export const NOISE=/*glsl*/`
float mHash(vec2 p){vec3 q=fract(vec3(p.xyx)*.1031);q+=dot(q,q.yzx+33.33);return fract((q.x+q.y)*q.z);}
vec2 mHash2(vec2 p){vec3 q=fract(vec3(p.xyx)*vec3(.1031,.1030,.0973));q+=dot(q,q.yzx+33.33);return fract((q.xx+q.yz)*q.zy);}
float mIGN(vec2 p){return fract(52.9829189*fract(dot(p,vec2(.06711056,.00583715))));}
`;
export const SKYUV=/*glsl*/`
vec2 mSkyUv(vec3 d){float e=asin(clamp(d.y,-1.,1.))/1.5707963;return vec2(atan(d.z,d.x)*.15915494+.5,.5+.5*sign(e)*sqrt(abs(e)));}
`;
const FOG=/*glsl*/`
uniform sampler2D mSky;uniform vec4 mFog;uniform vec3 mFogAdd;
${SKYUV}
vec4 mHaze(vec3 rel){ // rgb haze colour, a opacity
  float L=length(rel);vec3 d=rel/max(L,1e-3);
  float x=clamp(d.y*L*mFog.y,-20.,20.),k=abs(x)<1e-3?1.:(1.-exp(-x))/x;
  float a=min(1.-exp(-mFog.x*exp(-max(cameraPosition.y-mFog.z,-20.)*mFog.y)*L*k),mFog.w);
  return vec4(textureLod(mSky,mSkyUv(normalize(vec3(d.x,max(d.y,.03),d.z))),0.).rgb+mFogAdd,a);
}
`;
const LIT=/*glsl*/`
#define MIT_LIT
varying vec3 vRel;
uniform float mTime;
uniform highp sampler2DShadow mShadow;uniform mat4 mShMat;uniform vec4 mShC[4];uniform vec4 mShP;
uniform highp sampler2D mCover;uniform vec4 mCoverP;
uniform highp usampler2D mLampG;uniform highp sampler2D mLampD;uniform vec4 mLampP;
uniform sampler2D mNoise;uniform vec4 mWet,mCloud,mAmb;
uniform highp sampler2D mCanopy;uniform vec4 mGroundP;
${NOISE}
float mPCF(vec2 uv,float z){
#if defined(MIT_FAST)||defined(MIT_CROWN)
  vec2 o=vec2(.75)/vec2(mShP.y,mShP.y*mShP.w*.5);
  return .25*(texture(mShadow,vec3(uv+o,z))+texture(mShadow,vec3(uv-o,z))+texture(mShadow,vec3(uv+vec2(o.x,-o.y),z))+texture(mShadow,vec3(uv+vec2(-o.x,o.y),z)));
#else // 5x5 tent in nine hardware-filtered taps
  vec2 size=vec2(mShP.y,mShP.y*mShP.w*.5),st=uv*size,b=floor(st+.5),f=st+.5-b,w0=4.-3.*f,w2=1.+3.*f;
  vec2 a0=(3.-2.*f)/w0-2.,a1=(3.+f)/7.,a2=f/w2+2.;b=(b-.5)/size;
  float s=w0.x*w0.y*texture(mShadow,vec3(b+a0/size,z))+7.*w0.y*texture(mShadow,vec3(b+vec2(a1.x,a0.y)/size,z))+w2.x*w0.y*texture(mShadow,vec3(b+vec2(a2.x,a0.y)/size,z));
  s+=w0.x*7.*texture(mShadow,vec3(b+vec2(a0.x,a1.y)/size,z))+49.*texture(mShadow,vec3(b+a1/size,z))+w2.x*7.*texture(mShadow,vec3(b+vec2(a2.x,a1.y)/size,z));
  s+=w0.x*w2.y*texture(mShadow,vec3(b+vec2(a0.x,a2.y)/size,z))+7.*w2.y*texture(mShadow,vec3(b+vec2(a1.x,a2.y)/size,z))+w2.x*w2.y*texture(mShadow,vec3(b+a2/size,z));
  return s/144.;
#endif
}
float mCascade(int i,vec3 wp,vec3 n,out float e){
  vec4 c=mShC[i];vec3 l=(mShMat*vec4(wp+n*c.w*mShP.z,1.)).xyz;vec2 u=(l.xy-c.xy)*c.z;e=max(abs(u.x),abs(u.y));
  if(e>.485)return 1.;
  return mPCF((u+.5+vec2(i&1,i>>1))*vec2(.5,1./mShP.w),l.z-c.w*.0005-.000012);
}
float mSunShadow(vec3 wp,vec3 n){
  int N=int(mShP.x);
  for(int i=0;i<N;i++){float e,s=mCascade(i,wp,n,e);
    if(e<.485){
#ifdef MIT_CROWN
      return s;
#endif
      float k=smoothstep(.42,.482,e);
      if(k>0.){float e2,t=1.;if(i+1<N)t=mCascade(i+1,wp,n,e2);s=mix(s,t,k);}
      return s;}}
  return 1.;
}
float mCloudShade(vec3 wp){
  if(mCloud.w<=0.)return 1.;
  vec2 p=(wp.xz+mCloud.xy)/1100.;float c=textureLod(mNoise,p,0.).r*.65+textureLod(mNoise,p*2.7+.3,0.).g*.35;
  return 1.-mCloud.w*smoothstep(.62-mCloud.z*.5,.76-mCloud.z*.38,c);
}
vec2 mCoverUv(vec3 p){return (p.xz-mCoverP.xy)*mCoverP.z+.5;}
float mOpen(vec3 wp){ // 1 where rain can reach
  if(mCoverP.w<.5)return 1.;vec2 u=mCoverUv(wp);if(any(greaterThan(abs(u-.5),vec2(.49))))return 1.;
  return 1.-smoothstep(.25,.8,textureLod(mCover,u,.5).r-wp.y);
}
float mSkyVis(vec3 wp,vec3 n){ // share of the sky seen from here, from heights around the point
  if(mCoverP.w<.5)return 1.;
  // a wall only looks at what stands in front of it, never at its own coarse outline in the height map
  float side=length(n.xz);vec2 nx=side>.01?n.xz/side:vec2(0.);side=smoothstep(.2,.7,side);
  vec3 p=wp+n*.8;p.y+=.4;vec2 u=mCoverUv(p),fr=nx*side*mCoverP.z;float edge=max(abs(u.x-.5),abs(u.y-.5));if(edge>.49)return 1.;
  float h=max(textureLod(mCover,u+fr*1.4,2.).r-p.y,0.),o=1.7*h/sqrt(h*h+.8+side*2.),w=1.7;
  for(int i=0;i<4;i++){vec2 d=i==0?vec2(1.,.35):i==1?vec2(-.35,1.):i==2?vec2(-1.,-.35):vec2(.35,-1.);
    float k=mix(1.,clamp(1.2*dot(d,nx)-.1,0.,1.),side);if(k<=0.)continue;
    h=max(textureLod(mCover,u+d*2.6*mCoverP.z+fr*1.2,3.).r-p.y,0.);o+=k*h/sqrt(h*h+7.);
#ifndef MIT_FAST
    h=max(textureLod(mCover,u+vec2(d.x-d.y,d.x+d.y)*mix(6.,3.,side)*mCoverP.z+d*side*5.*mCoverP.z,4.6).r-p.y,0.);o+=.9*k*h/sqrt(h*h+60.);w+=.9*k;
#endif
    w+=k;}
  return mix(1.-o/w,1.,smoothstep(.40,.49,edge));
}
float mUnder(vec3 wp){ // how much foliage hangs above this point
  if(mGroundP.w<=0.)return 0.;vec2 u=(wp.xz-mGroundP.xy)*mGroundP.zw;if(any(greaterThan(abs(u-.5),vec2(.499))))return 0.;
  vec2 c=textureLod(mCanopy,u,0.).rg;return c.x*smoothstep(c.y+1.5,c.y-1.5,wp.y);
}
float mAmbLum=0.;
`;
// ---- chunk surgery ------------------------------------------------------------------------------
const C=T.ShaderChunk,NEED='#if defined(USE_FOG)||defined(STANDARD)||defined(LAMBERT)||defined(PHONG)||defined(TOON)\n';
if(!C.mitPatched){
  C.mitPatched='1';
  C.fog_pars_vertex=NEED+'varying vec3 vRel;\n#endif\n';
  C.fog_vertex=NEED+'vRel=mvPosition.xyz*mat3(viewMatrix);\n#endif\n';     // world axes, relative to the camera
  C.fog_pars_fragment=`#ifdef USE_FOG\n#if !defined(STANDARD)&&!defined(LAMBERT)&&!defined(PHONG)&&!defined(TOON)\nvarying vec3 vRel;\n#endif\n#define MIT_FOG\n#endif\n`+
    `#if defined(USE_FOG)||defined(STANDARD)||defined(LAMBERT)||defined(PHONG)||defined(TOON)\n${FOG}\n#endif\n`;
  // MeshStandard includes fog before lights; the others include it after common, so the varying is declared once in lights_pars_begin.
  C.lights_pars_begin=LIT+C.lights_pars_begin;
  C.fog_fragment=`#ifdef USE_FOG
  {vec4 mz=mHaze(vRel);
  #if defined(OPAQUE)&&defined(MIT_LIT)
    gl_FragColor.a*=1.-mz.a;
  #endif
  gl_FragColor.rgb=mix(gl_FragColor.rgb,mz.rgb,mz.a);}
#endif\n`;
  // Alpha of opaque surfaces carries the share of ambient light, so occlusion later darkens ambient light only.
  C.opaque_fragment=C.opaque_fragment.replace('gl_FragColor = vec4( outgoingLight, diffuseColor.a );',
    `gl_FragColor = vec4( outgoingLight, diffuseColor.a );
#if defined(OPAQUE)&&defined(MIT_LIT)
  gl_FragColor.a=clamp(mAmbLum/max(dot(outgoingLight,vec3(.2126,.7152,.0722)),1e-4),0.,1.);
#endif`);
  C.lights_fragment_begin=C.lights_fragment_begin
    .replace('IncidentLight directLight;',`IncidentLight directLight;
vec3 mWp=vRel+cameraPosition;
vec3 mNw=inverseTransformDirection(nonPerturbedNormal,viewMatrix);
#ifdef MIT_CROWN
float mVis=mix(.3,1.,mOpen(mWp));
#else
float mVis=mSkyVis(mWp,mNw);
  float mTree=mUnder(mWp);mVis*=1.-.42*mTree;
#endif`)
    .replace('getDirectionalLightInfo( directionalLight, directLight );',`getDirectionalLightInfo( directionalLight, directLight );
#if UNROLLED_LOOP_INDEX == 0
  float mSh=1.;
  #ifdef MIT_LEAF
    mSh=mSunShadow(mWp+inverseTransformDirection(directLight.direction,viewMatrix)*mLeafShift,mNw*(1.-step(.01,mLeafThin)))*mCloudShade(mWp);
  #else
    if(receiveShadow&&dot(mNw,inverseTransformDirection(directLight.direction,viewMatrix))>-.02)mSh=mSunShadow(mWp,mNw);
    mSh*=mCloudShade(mWp);
  #endif
  #ifndef MIT_CROWN // forest floor beyond the last shadow cascade
    {float R=mShP.x>0.?.5/mShC[int(mShP.x)-1].z:1.;mSh*=1.-.8*mTree*smoothstep(.6*R,1.1*R,length(vRel));}
  #endif
  directLight.color*=mSh;
  #ifdef MIT_LEAF
  { // light through the leaf: strongest when looking towards the sun
    float bl=saturate(dot(-geometryNormal,directLight.direction)),fw=pow(saturate(dot(geometryViewDir,-directLight.direction)),3.);
    reflectedLight.directDiffuse+=directLight.color*(bl*.42+fw*.38)*mLeafThin*BRDF_Lambert(material.diffuseColor*vec3(1.30,1.20,.62));
    float gz=pow(saturate(dot(geometryNormal,normalize(directLight.direction+geometryViewDir))),20.);
    reflectedLight.directDiffuse+=directLight.color*gz*(.005+.05*mWet.x)*mLeafThin; // waxy glint
  }
  #endif
#endif`)
    .replace('#if ( NUM_RECT_AREA_LIGHTS > 0 ) && defined( RE_Direct_RectArea )',`#ifdef RE_Direct
if(mLampP.w>0.){
  ivec2 mc=ivec2(floor((mWp.xz-mLampP.xy)*mLampP.z));
  if(all(greaterThanEqual(mc,ivec2(0)))&&all(lessThan(mc,ivec2(64)))){
#ifdef MIT_LEAN // lamps without a mirrored highlight: a full light in this loop costs Intel chips 5 ms, even by day
    vec3 mLamp=vec3(0.),mLn=inverseTransformDirection(geometryNormal,viewMatrix);
#endif
    for(int k=0;k<MIT_LN;k++){
      uint id=texelFetch(mLampG,ivec2(mc.x*2+(k>>2),mc.y),0)[k&3];if(id==0u)break;
      vec4 la=texelFetch(mLampD,ivec2(0,int(id)),0),lb=texelFetch(mLampD,ivec2(1,int(id)),0);
      vec3 l=la.xyz-mWp;float d2=dot(l,l),q=d2/(la.w*la.w);if(q>=1.)continue;
      l*=inversesqrt(d2);q=1.-q*q;
      directLight.color=lb.rgb*(q*q*mLampP.w/(d2+MIT_LS))*mix(1.,smoothstep(-.05,.45,lb.w<0.?-l.y:l.y),abs(lb.w));
#ifdef MIT_LEAN
      mLamp+=directLight.color*saturate(dot(mLn,l));
    }
    reflectedLight.directDiffuse+=mLamp*BRDF_Lambert(material.diffuseColor);
#else
      directLight.direction=normalize((viewMatrix*vec4(l,0.)).xyz);
      RE_Direct( directLight, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight );
    }
#endif
  }
}
#endif
#if ( NUM_RECT_AREA_LIGHTS > 0 ) && defined( RE_Direct_RectArea )`);
  C.lights_pars_begin+='\n#ifndef MIT_LAMPS\n#define MIT_LAMPS 8\n#endif\n#ifdef MIT_CROWN\n#define MIT_LN 3\n#define MIT_LS 5.\n#else\n#define MIT_LN MIT_LAMPS\n#define MIT_LS 1.\n#endif\n#ifdef MIT_LEAF\nfloat mLeafThin=1.,mLeafShift=0.;\n#endif\n';
  // Under cover the sky contributes less, but light still bounces in from the sunlit ground outside.
  C.lights_fragment_maps+=`
#if defined( RE_IndirectDiffuse )
{ float k=mix(mAmb.y,1.,mVis)*mAmb.x;vec3 bounce=vec3(1.,.86,.66)*mAmb.z*(1.-mVis*.6)*(1.15-.35*mNw.y);
#ifndef STANDARD // these have no environment map, so give them the average sky
  {vec3 sa=mix(textureLod(mSky,vec2(.25,.62),0.).rgb,textureLod(mSky,vec2(.75,.8),0.).rgb,.5);irradiance+=PI*mix(vec3(dot(sa,vec3(.2126,.7152,.0722))),sa,.26)*(.65+.35*mNw.y);}
  irradiance=irradiance*k+bounce;
#else
  irradiance*=k;
#endif
  iblIrradiance=mix(vec3(dot(iblIrradiance,vec3(.2126,.7152,.0722))),iblIrradiance,.30);   // light bounced between walls and ground is less blue than the open sky
  iblIrradiance=iblIrradiance*k+bounce; }
#endif
#if defined( RE_IndirectSpecular )
  radiance*=mix(.3,1.,smoothstep(.0,.7,mVis))*min(mAmb.x,1.3);
#endif
`;
  // Rough surfaces mirror nearly the average sky, which is already at hand.
  C.lights_fragment_maps=C.lights_fragment_maps.replace('radiance += getIBLRadiance( geometryViewDir, geometryNormal, material.roughness );',`#ifdef MIT_LEAN
  if(material.roughness>.5)radiance+=iblIrradiance*RECIPROCAL_PI;else
#endif
  radiance += getIBLRadiance( geometryViewDir, geometryNormal, material.roughness );`);
  C.lights_fragment_end+='\nmAmbLum=dot(reflectedLight.indirectDiffuse+reflectedLight.indirectSpecular,vec3(.2126,.7152,.0722));\n';
}
// Every material receives the shared uniforms, also materials that set their own onBeforeCompile later.
const P=T.Material.prototype;
if(!P.mitHook){
  P.mitHook=true;
  Object.defineProperty(P,'onBeforeCompile',{configurable:true,
    get(){const own=this._obc;return (shader,r)=>{for(const k in G)shader.uniforms[k]??=G[k];own?.call(this,shader,r);shader.fragmentShader=tierText+shader.fragmentShader;shader.vertexShader=tierText+shader.vertexShader;};},
    set(f){this._obc=f;}});
  P.customProgramCacheKey=function(){return (this._obc?this._obc.toString():'')+(this.mitKey||'')+tierKey;};
}
// Compile-time options that follow the quality tier. Changing them recompiles materials.
let tierText='',tierKey='';
export function setTierDefines(d){tierText=Object.entries(d).filter(([,v])=>v!==false).map(([k,v])=>`#define ${k} ${v===true?'':v}\n`).join('');const changed=tierText!==tierKey;tierKey=tierText;return changed;}

/** Tileable RGBA noise: r and g smooth fractal noise, b cells, a white. Made here to save a download. */
export function makeNoise(size=256){
  let s=7;const rnd=()=>((s=Math.imul(s^s>>>15,s|1),s^=s+Math.imul(s^s>>>7,s|61),(s^s>>>14)>>>0)/4294967296);
  const layer=cells=>{const g=Float32Array.from({length:cells*cells},rnd),o=new Float32Array(size*size);
    for(let y=0;y<size;y++)for(let x=0;x<size;x++){const u=x*cells/size,v=y*cells/size,i=u|0,j=v|0,f=u-i,h=v-j,a=f*f*(3-2*f),b=h*h*(3-2*h),I=(i+1)%cells,J=(j+1)%cells;
      o[y*size+x]=(g[j*cells+i]*(1-a)+g[j*cells+I]*a)*(1-b)+(g[J*cells+i]*(1-a)+g[J*cells+I]*a)*b;}return o;};
  const fbm=base=>{const o=new Float32Array(size*size);let w=.5;for(let c=base;c<size;c*=2){const l=layer(c);for(let i=0;i<o.length;i++)o[i]+=l[i]*w;w*=.55;}
    let a=1e9,b=-1e9;for(const v of o){if(v<a)a=v;if(v>b)b=v;}for(let i=0;i<o.length;i++)o[i]=(o[i]-a)/(b-a);return o;};
  const A=fbm(4),B=fbm(7),n=12,pts=Array.from({length:n*n},()=>[rnd(),rnd()]),d=new Uint8Array(size*size*4);
  for(let y=0;y<size;y++)for(let x=0;x<size;x++){const k=y*size+x,u=x*n/size,v=y*n/size,i=u|0,j=v|0;let m=9;
    for(let q=-1;q<2;q++)for(let p=-1;p<2;p++){const c=pts[(j+q+n)%n*n+(i+p+n)%n];m=Math.min(m,(i+p+c[0]-u)**2+(j+q+c[1]-v)**2);}
    d.set([A[k]*255,B[k]*255,Math.min(1,Math.sqrt(m))*255,rnd()*255],k*4);}
  const t=new T.DataTexture(d,size,size);t.wrapS=t.wrapT=T.RepeatWrapping;t.minFilter=T.LinearMipmapLinearFilter;t.magFilter=T.LinearFilter;t.generateMipmaps=true;t.anisotropy=4;t.needsUpdate=true;return t;
}

// ---- full-screen passes ----------------------------------------------------------------------------
const tri=new T.BufferGeometry();tri.setAttribute('position',new T.BufferAttribute(new Float32Array([-1,-1,0,3,-1,0,-1,3,0]),3));
const fsScene=new T.Scene(),fsMesh=new T.Mesh(tri),fsCam=new T.Camera();fsMesh.frustumCulled=false;fsScene.add(fsMesh);fsScene.matrixWorldAutoUpdate=false;
/** Every live pass, so that their shaders can be compiled together. */
export const passes=new Set();
/** Full-screen pass. The fragment shader gets `vec2 uv` and writes `vec4 o`. */
export class Pass{
  constructor(frag,uniforms={},opt={}){
    this.u=uniforms;
    this.mat=new T.ShaderMaterial({glslVersion:T.GLSL3,uniforms,depthTest:false,depthWrite:false,toneMapped:false,fog:false,
      vertexShader:'out vec2 uv0;void main(){uv0=position.xy*.5+.5;gl_Position=vec4(position.xy,0.,1.);}',
      fragmentShader:'precision highp float;precision highp int;precision highp sampler3D;in vec2 uv0;layout(location=0) out vec4 o;\n#define uv uv0\n'+frag,...opt});
    passes.add(this);
  }
  render(r,target,layer){const old=r.getRenderTarget(),ac=r.autoClear;fsMesh.material=this.mat;r.autoClear=false;r.setRenderTarget(target,layer||0);r.render(fsScene,fsCam);r.autoClear=ac;r.setRenderTarget(old);}
}
export const target=(w,h,o={})=>new T.WebGLRenderTarget(w,h,{type:T.HalfFloatType,format:T.RGBAFormat,depthBuffer:false,minFilter:T.LinearFilter,magFilter:T.LinearFilter,generateMipmaps:false,...o});
