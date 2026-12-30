// All trees and shrubs of the campus: instanced leaf-card plants near the camera, impostors rendered at load beyond.
import * as T from 'three';
import {run} from './jobs.js';
import {G} from '../render/shared.js';
import {CARDS,SPEC,plant} from './flora.js';
import {createImpostors} from './impostors.js';

const base=new URL('../../public/world/',import.meta.url).href,SHADOW_LAYER=3,rest=()=>new Promise(f=>setTimeout(f,0));
export const eyeU={value:new T.Vector3()};

// Placement, wind and level fades shared by the lit and the shadow shader.
export const PLACE=/*glsl*/`
attribute vec4 iA,iB;uniform vec4 mWind;uniform vec3 uEye;uniform vec4 uBand;varying vec2 vFadeP;
vec3 pTurn(vec3 v){v.x*=sign(iA.w);return vec3(v.x*iB.x+v.z*iB.y,v.y,v.z*iB.x-v.x*iB.y);}
vec3 pSway(float y,float ph){float t=mWind.w;return vec3(mWind.x,0.,mWind.y)*(y*y*.0011*mWind.z*(.62+.38*sin(t*1.15+ph)))+vec3(-mWind.y,0.,mWind.x)*(y*y*.0003*mWind.z*sin(t*.83+ph*1.7));}
void pFade(){float d=distance(uEye,iA.xyz);vFadeP=vec2(smoothstep(uBand.x,uBand.y,d),smoothstep(uBand.z,uBand.w,d));}
`;
const VERT=/*glsl*/`
attribute vec4 tone,data;varying vec4 vTone;varying vec2 vLeafUv;varying float vPaint;flat varying vec3 vKind;
`+PLACE+/*glsl*/`
vec3 pPlace(){
  float s=abs(iA.w),ph=dot(iA.xz,vec2(.13,.17));vec3 p=pTurn(position*s);
  float t=mWind.w,a=data.y*40.,f=data.w*(.025+.13*mWind.z);
  p+=pSway(p.y,ph)+f*vec3(sin(t*(1.7+data.y)+a+ph),.7*sin(t*(2.6+data.y*1.3)+a*1.7),cos(t*(2.1+data.y)+a*1.3+ph));
  pFade();vTone=tone;vLeafUv=uv;vKind=vec3(data.x,data.z,data.y);
  float v=fract(iB.z*7.31);
  vTone.rgb*=2.*mix(vec3(.80,.89,.88),vec3(1.24,1.12,.88),v);
  vPaint=data.z<.5&&iB.w>.5?1.3-position.y*s:-9.; // whitewashed foot
  return p+iA.xyz;
}`;
const ALPHA=/*glsl*/`
#define P_BUMP
vec3 pBump=vec3(0.);
uniform sampler2DArray uLeaf;varying vec4 vTone;varying vec2 vLeafUv,vFadeP;varying float vPaint;flat varying vec3 vKind;
// levels change leaf by leaf: every card has its own moment to wither or grow
float pStay(){if(vKind.y<.5)return vFadeP.x>=.5&&vFadeP.y<.5?1.:0.;vec2 k=clamp((vFadeP*1.3-vKind.z)/.3,0.,1.);return k.x*(1.-k.y);}
float pAlpha(float a){vec2 w=fwidth(vLeafUv)*float(textureSize(uLeaf,0).x);return a*(1.+.24*max(0.,log2(max(max(w.x,w.y),1.))));}
`;

/** Foliage lighting for a Lambert material whose colour is set by `colour` and whose vertices come from `place`. */
export function leafMaterial(msaa,uniforms,vertPars,placeFn,normalFn,fragPars,colour,extra=''){
  const m=new T.MeshLambertMaterial({side:T.DoubleSide,alphaToCoverage:!!msaa});
  // Written alpha is zero: these leaves carry their own occlusion, screen-space occlusion only adds noise.
  Object.assign(m,{blending:T.CustomBlending,blendSrc:T.OneFactor,blendDst:T.ZeroFactor,blendSrcAlpha:T.ZeroFactor,blendDstAlpha:T.ZeroFactor,forceSinglePass:true});
  m.defines={...m.defines,MIT_LEAF:'',MIT_CROWN:''};m.mitKey='leaf'+(msaa?1:0)+extra;
  m.onBeforeCompile=sh=>{
    Object.assign(sh.uniforms,uniforms);
    sh.vertexShader=sh.vertexShader.replace('#include <common>','#include <common>\n'+vertPars).replace('#include <beginnormal_vertex>',`vec3 objectNormal=${normalFn};`).replace('#include <begin_vertex>',`vec3 transformed=${placeFn};`);
    sh.fragmentShader=sh.fragmentShader.replace('#include <common>','#include <common>\n'+fragPars)
      .replace('#include <map_fragment>',colour+(msaa?'\ndiffuseColor.a=clamp((pa-.5)/max(fwidth(pa),.001)+.5,0.,1.);if(diffuseColor.a<=0.)discard;':'\nif(pa<.5)discard;diffuseColor.a=1.;'))
      .replace('#include <alphatest_fragment>','').replace('#include <normal_fragment_begin>','float faceDirection=1.;vec3 normal=normalize(vNormal+vec3(0.,1e-4,0.));vec3 nonPerturbedNormal=normal;\n#ifdef P_BUMP\nnormal=normalize(normal+pBump);\n#endif\n')
      .replace('#include <aomap_fragment>','reflectedLight.indirectDiffuse*=pAo;reflectedLight.directDiffuse*=mix(.55,1.,pAo);');
  };
  return m;
}
export function leafDepth(uniforms,vertPars,placeFn,fragPars,test,key){
  const m=new T.MeshDepthMaterial({side:T.DoubleSide});m.mitKey=key;
  m.onBeforeCompile=sh=>{Object.assign(sh.uniforms,uniforms);
    sh.vertexShader=sh.vertexShader.replace('#include <common>','#include <common>\n'+vertPars).replace('#include <begin_vertex>',`vec3 transformed=${placeFn};`);
    sh.fragmentShader=sh.fragmentShader.replace('#include <common>','#include <common>\n'+fragPars).replace('#include <map_fragment>',test);};
  return m;
}

export async function createPlants(ctx,{q,tier,stream,G:_,gfx}){
  const D=await (await fetch(base+'plants.json')).json(),names=Object.keys(D.species),group=new T.Group();group.name='plants';group.matrixAutoUpdate=false;ctx.scene.add(group);
  const P={ready:false,count:0,version:0,near:0,shadow:0},kinds=[];let Q=q,msaa=q.msaa>0,far=null,atX=1e9,atZ=1e9,atY=0,dead=false,tex=null,dirty=true;
  const leafU={value:null},wind={mWind:G.mWind,uEye:eyeU,uLeaf:leafU};

  // instance tables: x y z scale(sign mirrors), cos sin tint white
  for(const n of names){const a=D.species[n],c=a.length/6,inst=new Float32Array(c*8),info=D.info[n];
    for(let i=0;i<c;i++){const o=i*6,y=a[o+3]*Math.PI/180,t=a[o+5],w=info.h>3&&t>=200;inst.set([a[o],a[o+2],-a[o+1],a[o+4]*(n!=='hedge'&&(i*2654435761>>>5&1)?-1:1),Math.cos(y),Math.sin(y),(t%200)/200,w?1:0],i*8);}
    kinds.push({n,info,c,inst,tall:info.h>3,order:[new Uint32Array(c),new Uint32Array(c)],len:[0,0],lod:[]});P.count+=c;}
  P.kinds=kinds;
  fillCanopy(kinds,gfx.ground);

  async function cards(t){
    const px=t==='low'?256:512,data=new Uint8Array(px*px*4*CARDS.length);
    await Promise.all(CARDS.map(async(c,i)=>{try{data.set(await run('leaf',[base+'textures/leaf'+px+'/'+c+'.webp',px]),i*px*px*4);}catch(e){console.warn('leaf card',c,e.message);for(let k=i*px*px*4;k<(i+1)*px*px*4;k+=4)data.set([70,95,45,255],k);}}));
    const a=new T.DataArrayTexture(data,px,px,CARDS.length);a.format=T.RGBAFormat;a.colorSpace=T.SRGBColorSpace;a.wrapS=a.wrapT=T.RepeatWrapping;a.minFilter=T.LinearMipmapLinearFilter;a.magFilter=T.LinearFilter;a.generateMipmaps=true;a.anisotropy=t==='low'?1:4;a.needsUpdate=true;a.px=px;return a;
  }
  const COLOUR=/*glsl*/`
float stay=pStay();if(stay<=.01)discard;
vec4 tx=texture(uLeaf,vec3(vLeafUv,vKind.x));float pa=1.;
if(vKind.y>.5){pa=pAlpha(tx.a);if(vKind.x<8.||vKind.x>9.){vec3 cn=cross(dFdx(vRel),dFdy(vRel));float pd=length(vRel);pa*=smoothstep(.10,.40,abs(dot(cn,vRel))/max(length(cn)*pd,1e-9))*smoothstep(.35,.9,pd);}
  float bd=length(vRel);if(bd<12.){float lm=dot(tx.rgb,vec3(.4,.5,.1));vec2 g=vec2(dFdx(lm),dFdy(lm))/max(length(dFdx(vRel)),1e-4)*.045;pBump=-vec3(clamp(g,-1.1,1.1),0.)*smoothstep(12.,3.,bd)*step(.5,tx.a);}} // cards seen from the side vanish
float pWhite=smoothstep(-.012,.012,vPaint+(tx.g-.35)*.10);diffuseColor.rgb=mix(tx.rgb*vTone.rgb,vec3(.66,.64,.58)*(.62+.8*tx.g),pWhite);pa*=stay;mLeafThin=vKind.y*.85;float pAo=vTone.a;
`;
  const TEST=`if(vFadeP.x<.5||vFadeP.y>=.5)discard;if(vKind.y>.5&&pAlpha(texture(uLeaf,vec3(vLeafUv,vKind.x)).a)<.5)discard;`;
  const lit=band=>leafMaterial(msaa,{...wind,uBand:band},VERT,'pPlace()','pTurn(normal)',ALPHA,COLOUR);
  const dep=band=>leafDepth({...wind,uBand:band},VERT,'pPlace()','#ifndef saturate\n#define saturate(a) clamp(a,0.,1.)\n#endif\n'+ALPHA,TEST,'plant-depth');

  const instanced=(g,n)=>{const o=new T.InstancedBufferGeometry();for(const k in g.attributes)o.setAttribute(k,g.attributes[k]);o.setIndex(g.index);
    const b=new T.InstancedInterleavedBuffer(new Float32Array(n*8),8);b.setUsage(T.DynamicDrawUsage);o.setAttribute('iA',new T.InterleavedBufferAttribute(b,4,0));o.setAttribute('iB',new T.InterleavedBufferAttribute(b,4,4));o.instanceCount=0;o.table=b;return o;};
  function ranges(k){const s=k.tall?Math.min(1.25,Math.max(.75,k.info.h/12)):.55,a=Q.plants.near*s,b=k.tall?Q.plants.mid*Math.min(1.15,Math.max(.8,k.info.h/12)):Q.plants.mid*(k.n==='hedge'?1.9:k.n==='fern'?.55:.95);return [a,b];}
  function bands(k){const [a,b]=ranges(k),L=k.lod;L[0].band.value.set(-2,-1,a*.93,a);L[1].band.value.set(a*.93,a,k.tall?b*.94:b*.8,b);k.near=a;k.mid=b;}

  function make(k){
    for(let l=0;l<2;l++){
      const a=plant(k.n,k.info,l),g=new T.BufferGeometry(),set=(n,d,s,f)=>g.setAttribute(n,new T.BufferAttribute(d,s,f));
      set('position',a.p,3);set('normal',a.n,4,true);set('uv',a.t,2);set('tone',a.c,4,true);
      const d=new Float32Array(a.d.length);for(let i=0;i<d.length;i++)d[i]=i%4?a.d[i]/255:a.d[i];set('data',d,4);g.setIndex(new T.BufferAttribute(a.ix,1));
      const band={value:new T.Vector4()},main=new T.Mesh(instanced(g,k.c),lit(band)),cast=new T.Mesh(instanced(g,k.c),main.material);
      main.name=k.n+l;cast.name=k.n+l+' shadow';main.frustumCulled=cast.frustumCulled=main.matrixAutoUpdate=cast.matrixAutoUpdate=false;
      main.receiveShadow=true;main.castShadow=false;main.layers.set(0);cast.castShadow=true;cast.layers.set(SHADOW_LAYER);cast.customDepthMaterial=dep(band);
      // the small near cascades only need the first instances, which are sorted by distance
      cast.onBeforeShadow=(r,o,c,sc)=>{const R=sc.right*1.7+k.info.w,t=o.cuts||[];let n=0;while(n<t.length&&t[n]<R)n++;o.geometry.instanceCount=Math.min(o.total||0,n*8);};
      cast.onAfterShadow=(r,o)=>{o.geometry.instanceCount=o.total||0;};
      group.add(main,cast);if(a.cut)cast.geometry.setDrawRange(0,a.cut+Math.round((a.ix.length-a.cut)*(l?.8:.45)/6)*6);   // half of the leaves already cast a full shadow
      k.lod.push({g,band,main,cast,tris:a.ix.length/3});}
    bands(k);
  }

  const dist=new Float32Array(Math.max(...kinds.map(k=>k.c)));
  /** Sort plants into levels around the camera. */
  function sort(){
    const e=eyeU.value,sh=Q.plants.shadow;
    for(const k of kinds){if(!k.lod.length)continue;const t=k.inst,A=(k.near+4)**2,B0=Math.max(0,k.near*.86-4)**2,B=(k.mid+4)**2;let a=0,b=0;
      for(let i=0,o=0;i<k.c;i++,o+=8){const x=t[o]-e.x,y=t[o+1]-e.y,z=t[o+2]-e.z,d=x*x+y*y+z*z;if(d>B)continue;dist[i]=d;if(d<A)k.order[0][a++]=i;if(d>B0)k.order[1][b++]=i;}
      k.len[0]=a;k.len[1]=b;
      for(let l=0;l<2;l++){const list=k.order[l].subarray(0,k.len[l]).sort((p,q)=>dist[p]-dist[q]),{cast}=k.lod[l],out=cast.geometry.table;let n=0;const cuts=[];
        for(const i of list){const d=Math.sqrt(dist[i]);if(d>sh)break;if(n%8===0)cuts.push(d);out.array.set(t.subarray(i*8,i*8+8),n++*8);}
        cast.cuts=cuts;cast.total=cast.geometry.instanceCount=n;cast.visible=n>0;out.clearUpdateRanges();out.addUpdateRange(0,n*8);out.needsUpdate=true;}}
  }
  const fr=new T.Frustum(),pm=new T.Matrix4(),ball=new T.Sphere(),old=new T.Matrix4();
  /** Keep only what the camera sees. */
  function cull(){
    const c=ctx.camera;pm.multiplyMatrices(c.projectionMatrix,c.matrixWorldInverse);if(!dirty&&pm.equals(old))return;old.copy(pm);dirty=false;fr.setFromProjectionMatrix(pm);let near=0,tris=0;
    for(const k of kinds)for(let l=0;l<k.lod.length;l++){const {main,tris:tr}=k.lod[l],out=main.geometry.table,list=k.order[l],t=k.inst;let n=0;
      for(let j=0;j<k.len[l];j++){const o=list[j]*8,s=Math.abs(t[o+3]);ball.center.set(t[o],t[o+1]+k.info.h*.5*s,t[o+2]);ball.radius=Math.hypot(k.info.h,k.info.w)*.62*s;if(fr.intersectsSphere(ball))out.array.set(t.subarray(o,o+8),n++*8);}
      main.geometry.instanceCount=n;main.visible=n>0;near+=n;tris+=n*tr;out.clearUpdateRanges();out.addUpdateRange(0,n*8);if(n)out.needsUpdate=true;}
    P.near=near;P.triangles=tris;
  }
  P.update=()=>{
    ctx.camera.updateMatrixWorld();ctx.camera.getWorldPosition(eyeU.value);const e=eyeU.value;
    if(dirty||Math.hypot(e.x-atX,e.y-atY,e.z-atZ)>2){sort();atX=e.x;atY=e.y;atZ=e.z;dirty=true;far?.sort(e);}
    cull();
  };
  P.setQuality=async(nq,t)=>{Q=nq;const m=nq.msaa>0;for(const k of kinds)if(k.lod.length)bands(k);
    if(m!==msaa){msaa=m;for(const k of kinds)for(const l of k.lod){l.main.material.dispose();l.main.material=l.cast.material=lit(l.band);}}
    far?.setQuality(nq,t,msaa);dirty=true;atX=1e9;
    if(t&&tex&&tex.px!==(t==='low'?256:512)){const n=await cards(t);tex.dispose();leafU.value=tex=n;}};
  P.dispose=()=>{dead=true;group.removeFromParent();for(const k of kinds)for(const l of k.lod){l.g.dispose();l.main.geometry.dispose();l.cast.geometry.dispose();l.main.material.dispose();l.cast.customDepthMaterial.dispose();}tex?.dispose();far?.dispose();};

  (async()=>{
    leafU.value=tex=await cards(tier);
    for(const k of kinds){if(dead)return;make(k);if(k===kinds[0]){group.visible=false;await gfx.warm(k.lod[0].main,new T.Mesh(k.lod[0].g,k.lod[0].cast.customDepthMaterial));group.visible=true;}dirty=true;await rest();}
    try{far=await createImpostors(ctx,{kinds:kinds.filter(k=>k.tall),group,q:Q,tier,msaa,tex,warm:gfx.warm,flat:gfx.warmFlat});}catch(e){console.warn('impostors',e.message);}
    dirty=true;P.version++;P.ready=true;
  })().catch(e=>{console.error('plants',e);P.ready=true;});
  return P;
}

/** Density of foliage overhead and the height of its underside, on the groundmap's area at 2 m. */
function fillCanopy(kinds,ground){
  if(!ground.ok)return;const w=ground.w>>1,h=ground.h>>1,half=T.DataUtils.toHalfFloat,den=new Float32Array(w*h),low=new Float32Array(w*h).fill(1e3),out=new Uint16Array(w*h*2);
  for(const k of kinds)if(k.tall&&k.info.w>3.3)for(let i=0;i<k.c;i++){const t=k.inst,o=i*8,s=Math.abs(t[o+3]),R=k.info.w*.5*s/2,cx=(t[o]-ground.x0)/2-.5,cz=(t[o+2]-ground.z0)/2-.5,b=t[o+1]+k.info.h*s*.45,thick=k.n==='coconut'?.45:.85;
    for(let z=Math.max(0,Math.ceil(cz-R));z<=Math.min(h-1,cz+R);z++)for(let x=Math.max(0,Math.ceil(cx-R));x<=Math.min(w-1,cx+R);x++){const d=Math.hypot(x-cx,z-cz)/R;if(d>1)continue;const j=z*w+x,v=thick*Math.min(1,(1-d)*2.2);den[j]=1-(1-den[j])*(1-v);if(b<low[j])low[j]=b;}}
  for(let i=0;i<w*h;i++){let l=low[i];if(l>999)for(const j of [i-1,i+1,i-w,i+w])if(low[j]<l)l=low[j];out[i*2]=half(den[i]);out[i*2+1]=half(l>999?0:l);}
  const t=new T.DataTexture(out,w,h,T.RGFormat,T.HalfFloatType);t.minFilter=t.magFilter=T.LinearFilter;t.needsUpdate=true;G.mCanopy.value=t;
}
