// Terrain kind and height on a 1 m grid: for grass, footsteps, damp walls and puddles.
import * as T from 'three';
import {G} from '../render/shared.js';
import {run} from './jobs.js';
import {unpackGround} from './pack.js';

const base=new URL('../../public/world/',import.meta.url).href;
export async function createGroundmap(){
  const M={ok:false,kinds:['grass'],kind:()=>'grass',height:()=>0,texture:null};
  try{
    const info=await (await fetch(base+'ground.json')).json(),m=info.map,w=m.w,h=m.h,buf=unpackGround(await run('gunzip',[base+m.f+'?'+m.b]),w,h);
    const kind=new Uint8Array(buf,0,w*h),high=new Int16Array(w*h%2?buf.slice(w*h):buf,w*h%2?0:w*h,w*h),x0=m.e0,z0=-(m.n0+h),green=info.kinds.map(k=>k==='grass'?1:k==='lawn_short'?.45:k==='forest'?.75:0);
    // r height, g how grassy: 1 wild, .45 mown. Rows run north to south, like z.
    const half=T.DataUtils.toHalfFloat,data=new Uint16Array(w*h*2);
    for(let y=0;y<h;y++)for(let x=0;x<w;x++){const s=(h-1-y)*w+x,o=(y*w+x)*2;data[o]=half(high[s]/100);data[o+1]=half(green[kind[s]]||0);}
    const t=new T.DataTexture(data,w,h,T.RGFormat,T.HalfFloatType);t.minFilter=t.magFilter=T.LinearFilter;t.unpackAlignment=1;t.needsUpdate=true;
    G.mGround.value=t;G.mGroundP.value.set(x0,z0,1/w,1/h);
    const at=(x,z)=>{const c=Math.floor(x-x0),r=h-1-Math.floor(z-z0);return c<0||r<0||c>=w||r>=h?-1:r*w+c;};
    Object.assign(M,{ok:true,kinds:info.kinds,texture:t,w,h,x0,z0,kindAt:(x,z)=>{const i=at(x,z);return i<0?0:kind[i];},kind:(x,z)=>{const i=at(x,z);return i<0?'none':info.kinds[kind[i]];},
      height:(x,z)=>{const fx=x-x0-.5,fz=z-z0-.5,a=Math.max(0,Math.min(w-2,Math.floor(fx))),b=Math.max(0,Math.min(h-2,Math.floor(fz))),u=Math.min(1,Math.max(0,fx-a)),v=Math.min(1,Math.max(0,fz-b)),H=(i,j)=>high[(h-1-j)*w+i]/100;
        return (H(a,b)*(1-u)+H(a+1,b)*u)*(1-v)+(H(a,b+1)*(1-u)+H(a+1,b+1)*u)*v;}});
  }catch(e){console.warn('groundmap',e.message);}
  return M;
}
