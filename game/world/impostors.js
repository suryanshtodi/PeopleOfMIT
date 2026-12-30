// Far trees: every species photographed from 8 sides and 3 heights into one atlas at load, then drawn as two triangles each.
import * as T from 'three';
import {G} from '../render/shared.js';
import {PLACE,eyeU,leafMaterial,leafDepth} from './plants.js';

const AZ=8,EL=[4,30,62].map(d=>d*Math.PI/180),COLS=16;           // two species per atlas row block: 8 sides across, 3 heights up
const BAKE_V=/*glsl*/`
attribute vec4 tone,data;out vec4 tn;out vec2 tu;out vec3 no;flat out vec2 kd;out float hi;
void main(){tn=tone;tu=uv;no=normal;kd=vec2(data.x,data.z);hi=position.y;gl_Position=projectionMatrix*viewMatrix*vec4(position,1.);}`;
const BAKE_F=/*glsl*/`
precision highp float;precision highp sampler2DArray;uniform sampler2DArray uLeaf;uniform float pass;in vec4 tn;in vec2 tu;in vec3 no;flat in vec2 kd;in float hi;layout(location=0) out vec4 o;
void main(){vec4 t=texture(uLeaf,vec3(tu,kd.x));if(kd.y>.5&&t.a<.32)discard;
  if(pass<.5)o=vec4(sqrt(clamp(t.rgb*tn.rgb*2.,0.,1.)),1.);else o=vec4(normalize(no)*.5+.5,tn.a);}`;

export async function createImpostors(ctx,{kinds,group,q,tier,msaa,tex,warm,flat}){
  const r=ctx.renderer,px={low:64,medium:96,high:128,ultra:160}[tier],rows=Math.ceil(kinds.length/2)*3,W=COLS*px,H=rows*px;
  const rt=()=>new T.WebGLRenderTarget(W,H,{type:T.UnsignedByteType,format:T.RGBAFormat,generateMipmaps:false,minFilter:T.LinearMipmapLinearFilter,magFilter:T.LinearFilter,anisotropy:1});
  const col=rt(),nor=rt(),mat=new T.ShaderMaterial({glslVersion:T.GLSL3,vertexShader:BAKE_V,fragmentShader:BAKE_F,uniforms:{uLeaf:{value:tex},pass:{value:0}},side:T.DoubleSide,fog:false,toneMapped:false});
  const scene=new T.Scene(),mesh=new T.Mesh(kinds[0].lod[0].g,mat),cam=new T.OrthographicCamera();mesh.frustumCulled=false;scene.add(mesh);
  await flat?.(mat);
  const boxes=[],cc=new T.Color(),oldC=new T.Color(),wait=()=>new Promise(f=>setTimeout(f,0));
  for(let s=0;s<kinds.length;s++){
    const k=kinds[s],g=k.lod[0].g;g.computeBoundingBox();const b=g.boundingBox,R=Math.max(-b.min.x,b.max.x,-b.min.z,b.max.z)*1.03,h=(b.max.y+.2)/2,cy=h-.2,half=Math.max(R,h);
    boxes.push(new T.Vector4(half,cy,k.info.h>=11&&k.n!=='ashoka'?1:.8,Math.min(R,half)));mesh.geometry=g;
    const old=r.getRenderTarget(),alpha=r.getClearAlpha(),ac=r.autoClear;r.getClearColor(oldC);cc.set('#'+k.info.color);
    for(const [t,pass] of [[col,0],[nor,1]]){
      mat.uniforms.pass.value=pass;t.scissorTest=true;
      for(let e=0;e<3;e++)for(let a=0;a<AZ;a++){
        const x=((s&1)*AZ+a)*px,y=((s>>1)*3+e)*px,az=a/AZ*2*Math.PI,ce=Math.cos(EL[e]),d=half*3;
        t.viewport.set(x,y,px,px);t.scissor.set(x,y,px,px);
        cam.left=-half;cam.right=half;cam.top=half;cam.bottom=-half;cam.near=.1;cam.far=d*2;cam.updateProjectionMatrix();
        cam.position.set(Math.cos(az)*ce*d,cy+Math.sin(EL[e])*d,Math.sin(az)*ce*d);cam.up.set(0,1,0);cam.lookAt(0,cy,0);cam.updateMatrixWorld();
        // the empty part keeps an average leaf colour, so that smaller mips do not get a dark rim
        r.setRenderTarget(t);r.setClearColor(pass?0x80c080:cc,0);r.autoClear=false;r.clear(true,true,false);r.render(scene,cam);}
    }
    r.setRenderTarget(old);r.setClearColor(oldC,alpha);r.autoClear=ac;await wait();
  }
  for(const t of [col,nor]){t.scissorTest=false;t.viewport.set(0,0,W,H);}
  // coverage-true mip chain, limited so that neighbours in the atlas stay apart
  const levels=Math.log2(px)-2|0;
  for(const t of [col,nor]){t.texture.generateMipmaps=true;const gl=r.getContext(),h=r.properties.get(t.texture).__webglTexture;r.state.bindTexture(gl.TEXTURE_2D,h);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR_MIPMAP_LINEAR);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAX_LEVEL,levels);gl.generateMipmap(gl.TEXTURE_2D);t.texture.generateMipmaps=false;}
  mat.dispose();

  const total=kinds.reduce((n,k)=>n+k.c,0),band={value:new T.Vector4()},U={mWind:G.mWind,uEye:eyeU,uBand:band,uCol:{value:col.texture},uNor:{value:nor.texture},uBox:{value:boxes},uMid:{value:q.plants.mid}};
  const VERT=PLACE+/*glsl*/`
attribute float iS;uniform vec4 uBox[${kinds.length}];uniform float uMid;varying vec2 vQ;varying float vMixA,vAz,vHalf,vVar;flat varying vec4 vCell;flat varying vec4 vRot;
const float ELS[3]=float[3](${EL.map(e=>e.toFixed(4)).join(',')});
vec3 pBoard(){
  int s=int(iS+.5);vec4 b=uBox[s];float k=abs(iA.w);vec3 c=iA.xyz+vec3(0.,b.y*k,0.),d=normalize(cameraPosition-c);
  vec3 r=normalize(vec3(d.z,0.,-d.x)+vec3(1e-5,0.,0.)),u=cross(d,r);
  vec3 l=vec3(d.x*iB.x-d.z*iB.y,d.y,d.x*iB.y+d.z*iB.x);l.x*=sign(iA.w); // view direction in the plant's own frame
  float a=atan(l.z,l.x)*${(AZ/2/Math.PI).toFixed(6)};a=a<0.?a+${AZ}.:a;float e=asin(clamp(d.y,-1.,1.));int row=e<.30?0:e<.80?1:2;
  vCell=vec4(float((s&1)*${AZ}),float((s>>1)*3+row),floor(a),sign(iA.w));vMixA=fract(a);vHalf=b.x*k;vRot=vec4(iB.x,iB.y,b.z,0.);
  vQ=position.xy;vVar=fract(iB.z*7.31);
  float dist=distance(uEye,iA.xyz),m=uMid*b.z;vFadeP=vec2(smoothstep(m*.94,m,dist),smoothstep(uBand.z,uBand.w,dist));
  float ph=dot(iA.xz,vec2(.13,.17));vec3 p=c+(r*position.x+u*position.y)*b.x*k;
  return p+pSway(max(0.,p.y-iA.y),ph);
}`;
  const PARS=/*glsl*/`
uniform sampler2D uCol,uNor;varying vec2 vFadeP,vQ;varying float vMixA,vHalf,vVar;flat varying vec4 vCell;flat varying vec4 vRot;
vec2 pUv(float a){a=mod(a,${AZ}.);vec2 q=vec2(vQ.x*vCell.w,vQ.y)*.5+.5;return (vec2(vCell.x+a,vCell.y)+clamp(q,.012,.988))/vec2(${COLS}.,${rows}.);}
vec4 pTap(sampler2D t,float w,vec2 gx,vec2 gy){return mix(textureGrad(t,pUv(vCell.z),gx,gy),textureGrad(t,pUv(vCell.z+1.),gx,gy),w);}
#define P_GRAD vec2 qs=vec2(.5)/vec2(${COLS}.,${rows}.);vec2 gx=dFdx(vQ)*qs,gy=dFdy(vQ)*qs;
`;
  const COLOUR=/*glsl*/`
{float n=mIGN(gl_FragCoord.xy);if(n>=vFadeP.x||n<vFadeP.y)discard;}
P_GRAD float pw=smoothstep(.25,.75,vMixA);vec4 tx=pTap(uCol,pw,gx,gy),tn=pTap(uNor,pw,gx,gy);
float pm=log2(max(length(gx)*${W}.,1.));float pa=tx.a*(1.12+.20*pm);
diffuseColor.rgb=tx.rgb*tx.rgb*mix(vec3(.80,.89,.88),vec3(1.24,1.12,.88),vVar);mLeafThin=.8;mLeafShift=vHalf*.75;float pAo=mix(.55,1.,tn.a);
vec3 pn=normalize(tn.xyz*2.-1.+vec3(0.,.002,0.));pn.x*=vCell.w;pn=vec3(pn.x*vRot.x+pn.z*vRot.y,pn.y,pn.z*vRot.x-pn.x*vRot.y);
`;
  const lit=()=>{const m=leafMaterial(msaa,U,VERT,'pBoard()','vec3(0.,1.,0.)',PARS,COLOUR,'far'+kinds.length+'-'+px);const f=m._obc;m.onBeforeCompile=function(sh,rr){f.call(this,sh,rr);sh.fragmentShader=sh.fragmentShader.replace('vec3 normal=normalize(vNormal+vec3(0.,1e-4,0.));','vec3 normal=normalize((viewMatrix*vec4(pn,0.)).xyz);');};return m;};
  let msaaNow=msaa;
  const TEST='P_GRAD if(vFadeP.x<.5||vFadeP.y>=.5||pTap(uCol,step(.5,vMixA),gx,gy).a<.42)discard;';
  const geo=()=>{const g=new T.InstancedBufferGeometry();g.setAttribute('position',new T.BufferAttribute(new Float32Array([-1,-1,0,1,-1,0,1,1,0,-1,1,0]),3));g.setAttribute('normal',new T.BufferAttribute(new Float32Array(12).fill(0),3));g.setIndex([0,1,2,0,2,3]);
    const b=new T.InstancedInterleavedBuffer(new Float32Array(total*9),9);b.setUsage(T.DynamicDrawUsage);g.setAttribute('iA',new T.InterleavedBufferAttribute(b,4,0));g.setAttribute('iB',new T.InterleavedBufferAttribute(b,4,4));g.setAttribute('iS',new T.InterleavedBufferAttribute(b,1,8));g.instanceCount=0;g.table=b;return g;};
  const main=new T.Mesh(geo(),lit()),cast=new T.Mesh(geo(),main.material);main.name='far trees';cast.name='far tree shadows';
  for(const m of [main,cast]){m.frustumCulled=m.matrixAutoUpdate=false;group.add(m);}main.castShadow=false;main.receiveShadow=true;cast.castShadow=true;cast.layers.set(3);
  cast.customDepthMaterial=leafDepth(U,VERT,'pBoard()',PARS,TEST,'far-depth'+kinds.length+'-'+px);
  cast.onBeforeShadow=(rr,o,c,sc)=>{o.geometry.instanceCount=sc.right*1.7<Q.plants.mid*.7?0:o.total||0;};cast.onAfterShadow=(rr,o)=>{o.geometry.instanceCount=o.total||0;};
  let Q=q,lx=1e9,lz=1e9;const F={count:0,atlas:[W,H]};
  const setup=()=>{band.value.set(0,0,Q.plants.far*.9,Q.plants.far);U.uMid.value=Q.plants.mid;kinds.forEach((k,i)=>{boxes[i].z=k.mid/Q.plants.mid;});lx=1e9;};setup();
  F.sort=e=>{
    if(Math.hypot(e.x-lx,e.z-lz)<8)return;lx=e.x;lz=e.z;const a=main.geometry.table,b=cast.geometry.table,reach=(Q.cascades.at(-1)*1.6)**2,out=Q.plants.far**2;let n=0,m=0;
    kinds.forEach((k,s)=>{const t=k.inst,near=Math.max(0,k.mid*.94-10)**2;for(let i=0,o=0;i<k.c;i++,o+=8){const d=(t[o]-e.x)**2+(t[o+1]-e.y)**2+(t[o+2]-e.z)**2;if(d<near||d>out)continue;
      a.array.set(t.subarray(o,o+8),n*9);a.array[n++*9+8]=s;if(d<reach){b.array.set(t.subarray(o,o+8),m*9);b.array[m++*9+8]=s;}}});
    main.geometry.instanceCount=F.count=n;cast.total=cast.geometry.instanceCount=m;for(const [x,c] of [[a,n],[b,m]]){x.clearUpdateRanges();x.addUpdateRange(0,c*9);x.needsUpdate=true;}};
  F.setQuality=(nq,t,ms)=>{Q=nq;setup();if(ms!==msaaNow){msaaNow=msaa=ms;main.material.dispose();main.material=cast.material=lit();}};
  F.dispose=()=>{col.dispose();nor.dispose();for(const m of [main,cast]){m.geometry.dispose();m.removeFromParent();}main.material.dispose();cast.customDepthMaterial.dispose();};
  main.visible=cast.visible=false;await warm(main,new T.Mesh(cast.geometry,cast.customDepthMaterial));main.visible=cast.visible=true;
  F.targets=[col,nor];return F;
}
