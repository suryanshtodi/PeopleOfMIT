// Every lamp of the campus as a real light: a 2D grid around the camera tells each pixel its strongest lamps.
// Halos are cheap billboards, so distant lamps still read as lights.
import * as T from 'three';
import {G} from './shared.js';

const KIND={ // reach m, intensity, downward cone 0..1 (negative: upward), halo m
  wash:{r:26,i:150,cone:-1,halo:.45},  street:{r:19,i:34,cone:.85,halo:1.5},flood:{r:52,i:110,cone:.9,halo:2.4},wall:{r:7.5,i:6,cone:0,halo:.55},tube:{r:8,i:3.6,cone:.35,halo:.0},
  bollard:{r:5.5,i:3.2,cone:.3,halo:.35},string:{r:4.5,i:1.6,cone:0,halo:.28}};
const W=64,CELL=6,MAX=8;

export function createLamps(ctx,list,q){
  const lamps=[];
  const add=l=>{const k=KIND[l.kind]||KIND.wall,c=new T.Color('#'+(l.tint||'ffd9a0')),p=l.power??1;
    lamps.push({x:l.p[0],y:l.p[2],z:-l.p[1],r:k.r*Math.min(1.6,Math.sqrt(p)),c:[c.r*k.i*p,c.g*k.i*p,c.b*k.i*p],cone:k.cone,halo:k.halo*Math.min(1.5,Math.sqrt(p)),tint:c});};
  for(const l of list)add(l);
  const n=lamps.length+1,data=new Float32Array(Math.max(n,2)*8),tex=new T.DataTexture(data,2,Math.max(n,2),T.RGBAFormat,T.FloatType);
  lamps.forEach((l,i)=>data.set([l.x,l.y,l.z,l.r,...l.c,l.cone],(i+1)*8));tex.needsUpdate=true;
  const wide=n>255,grid=new (wide?Uint16Array:Uint8Array)(W*2*W*4),gt=new T.DataTexture(grid,W*2,W,T.RGBAIntegerFormat,wide?T.UnsignedShortType:T.UnsignedByteType);gt.internalFormat=wide?'RGBA16UI':'RGBA8UI';gt.unpackAlignment=1;gt.needsUpdate=true;
  G.mLampG.value=gt;G.mLampD.value=tex;
  const score=new Float32Array(W*W*MAX);let gx=1e9,gz=1e9;
  function fill(x0,z0){
    grid.fill(0);score.fill(0);
    lamps.forEach((l,i)=>{const a=Math.max(0,Math.floor((l.x-l.r-x0)/CELL)),b=Math.min(W-1,Math.floor((l.x+l.r-x0)/CELL)),c=Math.max(0,Math.floor((l.z-l.r-z0)/CELL)),d=Math.min(W-1,Math.floor((l.z+l.r-z0)/CELL));
      for(let z=c;z<=d;z++)for(let x=a;x<=b;x++){const dx=Math.max(x0+x*CELL-l.x,0,l.x-x0-(x+1)*CELL),dz=Math.max(z0+z*CELL-l.z,0,l.z-z0-(z+1)*CELL),d2=dx*dx+dz*dz;if(d2>l.r*l.r)continue;
        const s=(l.c[0]+l.c[1]+l.c[2])*(1-d2/(l.r*l.r))**2/(d2+6),o=(z*W+x)*MAX;let k=MAX-1;if(score[o+k]>=s)continue;
        const g=z*W*8+x*8;while(k>0&&score[o+k-1]<s){score[o+k]=score[o+k-1];grid[g+k]=grid[g+k-1];k--;}score[o+k]=s;grid[g+k]=i+1;}});
    gt.needsUpdate=true;
  }
  // halos
  const hal=lamps.filter(l=>l.halo),geo=new T.InstancedBufferGeometry();geo.setAttribute('position',new T.Float32BufferAttribute([-1,-1,0,1,-1,0,1,1,0,-1,1,0],3));geo.setIndex([0,1,2,0,2,3]);
  const at=new Float32Array(hal.length*4),co=new Float32Array(hal.length*3);hal.forEach((l,i)=>{at.set([l.x,l.y,l.z,l.halo],i*4);co.set([l.tint.r,l.tint.g,l.tint.b],i*3);});
  geo.setAttribute('at',new T.InstancedBufferAttribute(at,4));geo.setAttribute('tint',new T.InstancedBufferAttribute(co,3));geo.instanceCount=hal.length;
  const mat=new T.ShaderMaterial({glslVersion:T.GLSL3,transparent:true,depthWrite:false,blending:T.CustomBlending,blendSrc:T.OneFactor,blendDst:T.OneFactor,blendSrcAlpha:T.ZeroFactor,blendDstAlpha:T.OneFactor,fog:false,uniforms:{mNight:G.mNight,mWet:G.mWet,mFog:G.mFog},
    vertexShader:`in vec4 at;in vec3 tint;out vec2 p;out vec3 c;uniform float mNight;uniform vec4 mWet,mFog;
      void main(){vec4 v=viewMatrix*vec4(at.xyz,1.);float d=-v.z,s=at.w*(1.+d*.010)*(1.+mWet.y*.9);p=position.xy;v.xyz+=normalize(-v.xyz)*min(.35,d*.3);v.xy+=position.xy*s;
      c=tint*mNight*exp(-d*mFog.x*.8)*(d<650.?1.:0.);gl_Position=mNight<.02?vec4(2.,2.,2.,1.):projectionMatrix*v;}`,
    fragmentShader:`in vec2 p;in vec3 c;layout(location=0) out vec4 o;uniform vec4 mWet;void main(){float d=length(p);if(d>1.)discard;float k=1.-d;float g=exp(-d*d*90.)*5.+pow(k,3.2)*(.13+.22*mWet.y);o=vec4(c*g,0.);}`});
  const halos=new T.Mesh(geo,mat);halos.frustumCulled=false;halos.renderOrder=950;halos.name='lamp halos';halos.visible=hal.length>0;ctx.scene.add(halos);
  const eye=new T.Vector3();
  return {count:lamps.length,lamps,
    update(night){
      ctx.camera.getWorldPosition(eye);const x=Math.floor(eye.x/CELL)-W/2,z=Math.floor(eye.z/CELL)-W/2;
      if(Math.abs(x-gx)>2||Math.abs(z-gz)>2){gx=x;gz=z;fill(x*CELL,z*CELL);}
      G.mLampP.value.set(gx*CELL,gz*CELL,1/CELL,lamps.length?night:0);G.mNight.value=night;halos.visible=night>.02&&hal.length>0;
    },
    dispose(){tex.dispose();gt.dispose();geo.dispose();mat.dispose();halos.removeFromParent();}};
}
