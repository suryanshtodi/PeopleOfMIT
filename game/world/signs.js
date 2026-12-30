// All lettering of the campus in one draw call: texts are drawn once into a coverage atlas, colours and sizes come with each sign.
import * as T from 'three';
import {G} from '../render/shared.js';

const SHELLS=6,FACE='MIT Sign',DISPLAY='MIT Sign Display';
const urls={[FACE]:'plus-jakarta-sans.woff2',[DISPLAY]:'bricolage-grotesque.woff2'};
async function fonts(){
  for(const [name,file] of Object.entries(urls)){
    try{const f=new FontFace(name,`url(${new URL('/fonts/'+file,location.origin).href})`,{weight:'200 800'});await f.load();document.fonts.add(f);}catch(e){console.info('sign font',name,'not available, using a system font');}}
}
const font=(s,px,part)=>s.style==='painted'?`700 ${px}px "${DISPLAY}","Arial Narrow",sans-serif`:s.style==='neon'?`italic 700 ${px}px "${FACE}","Trebuchet MS",sans-serif`:`${part==='sub'?600:s.style==='letters'?800:750} ${px}px "${FACE}","Segoe UI",Arial,sans-serif`;

/** One line of text inside a box: as tall as asked, narrowed a little if needed, then made smaller. */
function line(x,s,text,cx,cy,w,h,part){
  x.font=font(s,100,part);x.letterSpacing='0px';const caps=x.measureText('H'),cap=caps.actualBoundingBoxAscent||72;let px=100*h/cap;
  const track=part==='sub'?.04:s.style==='letters'?.05:.02;x.letterSpacing=track*100+'px';const wide=x.measureText(text).width*px/100;let k=1;
  if(wide>w){k=Math.max(.78,w/wide);px*=Math.min(1,w/(wide*k));}
  x.font=font(s,px,part);x.letterSpacing=track*px+'px';x.save();x.translate(cx+track*px*k/2,cy+px*cap/200);x.scale(k,1);x.fillText(text,0,0);x.restore();
}
function draw(x,s,X,Y,w,h){
  const text=s.text.trim().replace(/\s{2,}/g,'  \u00b7  '),sub=(s.sub||'').trim();x.save();x.beginPath();x.rect(X,Y,w,h);x.clip();x.fillStyle='#fff';x.textAlign='center';x.textBaseline='alphabetic';
  if(s.style==='board'){const pad=h*.16;if(sub){line(x,s,text,X+w/2,Y+h*.38,w-pad*2,h*.32);line(x,s,sub,X+w/2,Y+h*.76,w-pad*2,h*.15,'sub');}else line(x,s,text,X+w/2,Y+h*.5,w-pad*2,h*(w/h<1.6?.34:.46));}
  else if(sub){line(x,s,text,X+w/2,Y+h*.34,w*.99,h*.56);line(x,s,sub,X+w/2,Y+h*.84,w*.99,h*.22,'sub');}
  else line(x,s,text,X+w/2,Y+h/2,w*.99,h*.92);
  x.restore();
}
const VERT=/*glsl*/`
attribute vec3 aP,aFg,aBg;attribute vec4 aD,aUv;attribute float aS;varying vec2 vU,vB;varying vec3 vFg,vBg;flat varying vec2 vS;
vec3 sPut(){
  float dist=distance(aP,cameraPosition),k=position.z,on=step(dist,aD.w*430.+25.)*(k<.5?1.:step(dist,70.));vec3 n=vec3(aD.x,0.,-aD.y),r=vec3(n.z,0.,-n.x);
  vU=mix(aUv.xy,aUv.zw,position.xy+.5);vB=position.xy*vec2(aD.z,aD.w);vFg=aFg;vBg=aBg;vS=vec2(aS,k);
  float deep=aS<.5?.018:aS<1.5?min(.05,aD.w*.10):aS<2.5?.0:.02;                              // board, letters, painted, neon
  if(aS>1.5&&aS<2.5&&k>.5)on=0.;
  return on<.5?vec3(0.,-1e4,0.):aP+r*position.x*aD.z+vec3(0.,position.y*aD.w,0.)+n*(.006+dist*.0004+deep*k/${(SHELLS-1).toFixed(1)});
}`;
const FRAG=/*glsl*/`
uniform sampler2D uAtlas;uniform vec2 uHalf;uniform float mNight;varying vec2 vU,vB;varying vec3 vFg,vBg;flat varying vec2 vS;float sGlow=0.;
`;
const COLOUR=/*glsl*/`
{float c=texture(uAtlas,vU).r;float w=max(fwidth(c),.02);
if(vS.x<.5){diffuseColor.rgb=mix(vBg,vFg,smoothstep(.5-w,.5+w,c)*step(${(SHELLS-1.5).toFixed(1)},vS.y+step(vS.y,.5)*${SHELLS}.));diffuseColor.a=1.;sGlow=.16;}
else{ // raised letters, paint and tubes: only the glyphs exist
  float a=c;if(vS.x>1.5&&vS.x<2.5)a*=.72+.5*texture(mNoise,vB*.9).r-.35*smoothstep(.60,.80,texture(mNoise,vB*2.7+.3).g);
  a=clamp((a-.45)/max(fwidth(a),.001)+.5,0.,1.);if(a<=.01)discard;diffuseColor.a=a;diffuseColor.rgb=vFg*(vS.y<${(SHELLS-1.5).toFixed(1)}&&vS.x<1.5&&vS.y>.5?.72:1.);if(vS.x>2.5)sGlow=4.;}
}`;

export async function createSigns(ctx,{q,stream}){
  const list=stream.world.signs||[];if(!list.length)return null;await fonts();
  const unique=new Map(),low=q.defines.MIT_FAST,W=low?2048:4096,top=Math.min(low?4096:8192,ctx.renderer.capabilities.maxTextureSize);
  for(const s of list){const key=[s.text,s.sub,s.style,s.w,s.h].join('|');let u=unique.get(key);if(!u)unique.set(key,u={s,full:Math.min(low?72:120,Math.max(30,s.h*(low?130:230)))});s.cell=u;}
  // rows of equal height; if the campus gets more signs than the sheet holds, all of them become a little smaller
  const cells=[...unique.values()].sort((a,b)=>b.full-a.full);let H=0;
  for(let k=1;;k*=.93){
    let x=2,y=2,row=0;for(const c of cells){c.h=Math.round(c.full*k);c.w=Math.min(W-4,Math.round(c.h*c.s.w/c.s.h));if(x+c.w+2>W){x=2;y+=row+4;row=0;}c.x=x;c.y=y;x+=c.w+4;row=Math.max(row,c.h);}
    H=Math.ceil((y+row+4)/64)*64;if(H<=top)break;}
  // drawn in strips: some tablets refuse canvases above 16 million pixels
  const S=1024,can=document.createElement('canvas');can.width=W;can.height=S;const g=can.getContext('2d',{willReadFrequently:true}),data=new Uint8Array(W*H);
  for(let y0=0;y0<H;y0+=S){g.setTransform(1,0,0,1,0,0);g.clearRect(0,0,W,S);g.translate(0,-y0);for(const c of cells)if(c.y<y0+S&&c.y+c.h>y0)draw(g,c.s,c.x,c.y,c.w,c.h);
    const n=Math.min(S,H-y0),px=g.getImageData(0,0,W,n).data;for(let i=0,o=y0*W;i<W*n;i++)data[o+i]=px[i*4+3];}
  can.width=can.height=1;
  const tex=new T.DataTexture(data,W,H,T.RedFormat,T.UnsignedByteType);tex.minFilter=T.LinearMipmapLinearFilter;tex.magFilter=T.LinearFilter;tex.generateMipmaps=true;tex.anisotropy=low?2:8;tex.unpackAlignment=1;tex.needsUpdate=true;

  const n=list.length,geo=new T.InstancedBufferGeometry(),pos=[],ix=[];for(let k=0;k<SHELLS;k++){pos.push(-.5,-.5,k,.5,-.5,k,.5,.5,k,-.5,.5,k);ix.push(...[0,1,2,0,2,3].map(i=>i+k*4));}
  geo.setAttribute('position',new T.Float32BufferAttribute(pos,3));geo.setAttribute('normal',new T.Float32BufferAttribute(pos.map((_,i)=>i%3===2?1:0),3));geo.setIndex(ix);
  const A={aP:3,aD:4,aUv:4,aFg:3,aBg:3,aS:1},col=new T.Color();for(const k in A)A[k]=new T.InstancedBufferAttribute(new Float32Array(n*A[k]),A[k]);
  list.forEach((s,i)=>{const c=s.cell,a=s.deg*Math.PI/180;delete s.cell;A.aP.setXYZ(i,s.p[0],s.p[2],-s.p[1]);A.aD.setXYZW(i,Math.cos(a),Math.sin(a),s.w,s.h);A.aUv.setXYZW(i,c.x/W,(c.y+c.h)/H,(c.x+c.w)/W,c.y/H);
    col.set('#'+s.fg);A.aFg.setXYZ(i,col.r,col.g,col.b);col.set('#'+s.bg);A.aBg.setXYZ(i,col.r,col.g,col.b);A.aS.setX(i,Math.max(0,['board','letters','painted','neon'].indexOf(s.style)));});
  for(const k in A)geo.setAttribute(k,A[k]);geo.instanceCount=n;
  const mat=new T.MeshStandardMaterial({roughness:.5,metalness:0,side:T.FrontSide,alphaToCoverage:q.msaa>0});mat.mitKey='signs';
  Object.assign(mat,{blending:T.CustomBlending,blendSrc:T.OneFactor,blendDst:T.ZeroFactor,blendSrcAlpha:T.ZeroFactor,blendDstAlpha:T.ZeroFactor});
  mat.onBeforeCompile=sh=>{sh.uniforms.uAtlas={value:tex};sh.uniforms.mNight=G.mNight;
    sh.vertexShader=sh.vertexShader.replace('#include <common>','#include <common>\n'+VERT).replace('#include <beginnormal_vertex>','vec3 objectNormal=vec3(aD.x,0.,-aD.y);').replace('#include <begin_vertex>','vec3 transformed=sPut();');
    sh.fragmentShader=sh.fragmentShader.replace('void main() {',FRAG+'void main() {').replace('#include <map_fragment>',COLOUR).replace('#include <alphatest_fragment>','').replace('#include <emissivemap_fragment>','totalEmissiveRadiance+=diffuseColor.rgb*sGlow*max(mNight,step(3.,sGlow)*.35);');};
  const mesh=new T.Mesh(geo,mat);mesh.name='signs';mesh.frustumCulled=mesh.matrixAutoUpdate=false;mesh.receiveShadow=true;ctx.scene.add(mesh);
  return {mesh,atlas:[W,H],count:n,dispose(){mesh.removeFromParent();geo.dispose();mat.dispose();tex.dispose();}};
}
