// Quality tiers and automatic tuning from measured frame time.
export const TIERS={
  low:{msaa:0,fxaa:true,sharpen:.14,maxDpr:1,scale:.85,minScale:.55,cascades:[18,75],shadowSize:1024,shadowEvery:[1,3],ao:0,shafts:0,bloom:4,ssr:false,coverSize:256,coverSpan:120,
    cloudVolume:32,cloudMap:512,cloudSteps:40,cloudLight:3,cloudTiles:16,envSize:64,envEvery:160,range:.4,ground:.55,jobs:3,signs:90,
    grass:{radius:15,density:.9},plants:{near:16,mid:55,far:520,shadow:45},rain:1400,defines:{MIT_FAST:true,MIT_LEAN:true,MIT_LAMPS:3}},
  medium:{msaa:2,fxaa:true,sharpen:.10,maxDpr:1.25,scale:1,minScale:.62,cascades:[15,50,160],shadowSize:1536,shadowEvery:[1,2,5],ao:1,shafts:0,bloom:5,ssr:false,coverSize:512,coverSpan:140,
    cloudVolume:64,cloudMap:1024,cloudSteps:64,cloudLight:4,cloudTiles:16,envSize:128,envEvery:110,range:.72,ground:.8,jobs:5,signs:130,
    grass:{radius:32,density:.65},plants:{near:26,mid:95,far:900,shadow:110},rain:3500,defines:{MIT_LEAN:true,MIT_LAMPS:5,MIT_STOCHASTIC:true}},
  high:{msaa:4,fxaa:false,sharpen:0,maxDpr:1.5,scale:1,minScale:.7,cascades:[13,40,120,340],shadowSize:2048,shadowEvery:[1,2,5,14],ao:1,shafts:1,bloom:6,ssr:true,coverSize:512,coverSpan:150,
    cloudVolume:96,cloudMap:1536,cloudSteps:110,cloudLight:5,cloudTiles:16,envSize:128,envEvery:80,range:1,jobs:6,signs:170,
    grass:{radius:44,density:1},plants:{near:36,mid:130,far:1500,shadow:190},rain:7000,defines:{MIT_LAMPS:8,MIT_STOCHASTIC:true,MIT_SSR:true}},
  ultra:{msaa:4,fxaa:false,sharpen:0,maxDpr:2,scale:1,minScale:.8,cascades:[13,42,130,380],shadowSize:3072,shadowEvery:[1,2,3,10],ao:2,shafts:1,bloom:6,ssr:true,coverSize:1024,coverSpan:180,
    cloudVolume:128,cloudMap:2048,cloudSteps:128,cloudLight:6,cloudTiles:16,envSize:256,envEvery:60,range:1.35,jobs:8,signs:240,
    grass:{radius:62,density:1.4},plants:{near:55,mid:190,far:2000,shadow:260},rain:11000,defines:{MIT_LAMPS:8,MIT_STOCHASTIC:true,MIT_SSR:true}}
};
export const ORDER=['low','medium','high','ultra'];

export function gpuName(r){const gl=r.getContext(),e=gl.getExtension('WEBGL_debug_renderer_info');return String(e?gl.getParameter(e.UNMASKED_RENDERER_WEBGL):gl.getParameter(gl.RENDERER));}
export function guess(name){
  const phone=matchMedia('(pointer: coarse)').matches&&!matchMedia('(any-pointer: fine)').matches;
  if(phone||/swiftshader|llvmpipe|basic render|intel.*(uhd|hd graphics)|mali|adreno|powervr/i.test(name))return 'low';
  if(/intel|vega|radeon\(tm\) graphics|radeon graphics|mx\d{3}|gtx (9|10[0-5])/i.test(name))return 'medium';
  if(/rtx [45]0[789]0|rx (79|90)/i.test(name))return 'ultra';
  return /nvidia|geforce|radeon|apple m/i.test(name)?'high':'medium';
}

/** Amounts of a tier on this device. Phones have dense screens, so the picture may be finer there and is scaled as time allows.
 *  Their chips smooth edges in place at next to no cost, while it takes an eighth of the frame on the Intel chips that use the lowest tier. */
export function amounts(t,{phone=false,light=false}={}){
  const q={...TIERS[t]};if(phone){q.maxDpr=2;q.minScale=.36;q.msaa=2;}
  if(light)Object.assign(q,{maxDpr:1,scale:.6,minScale:.45,range:.3,ground:.45,envEvery:240,grass:{radius:8,density:.6},plants:{near:10,mid:35,far:300,shadow:25}});
  return q;}

/** three asks for the unpack state before every partial texture update, and the browser answers only after the GPU has caught up.
 *  All writes to that state pass through here, so the answer is known without asking. */
export function rememberUnpack(gl){
  const known=new Map(),reset=()=>{for(const k of [gl.UNPACK_ROW_LENGTH,gl.UNPACK_SKIP_PIXELS,gl.UNPACK_SKIP_ROWS,gl.UNPACK_SKIP_IMAGES,gl.UNPACK_IMAGE_HEIGHT])known.set(k,gl.getParameter(k));};
  const get=gl.getParameter,put=gl.pixelStorei;reset();
  gl.pixelStorei=(k,v)=>{put.call(gl,k,v);if(known.has(k))known.set(k,v);};
  gl.getParameter=k=>known.has(k)?known.get(k):get.call(gl,k);
  gl.canvas.addEventListener('webglcontextrestored',()=>{for(const k of known.keys())known.set(k,0);});
}

/** GPU time of whole frames where the driver answers; `ms` is 0 while it does not. Some drivers stop answering, so old questions are dropped. */
export function gpuTimer(r){
  const gl=r.getContext(),e=gl.getExtension('EXT_disjoint_timer_query_webgl2'),open=[];let cur=null,frame=0,heard=0;const t={ms:0,ok:!!e};
  t.begin=()=>{frame++;if(!e||cur||open.length>3||frame%3)return;cur=gl.createQuery();gl.beginQuery(e.TIME_ELAPSED_EXT,cur);};
  t.end=()=>{if(cur){gl.endQuery(e.TIME_ELAPSED_EXT);open.push({q:cur,frame});cur=null;}
    if(frame-heard>150)t.ms=0;
    while(open.length&&(frame-open[0].frame>2)){const o=open[0],done=gl.getQueryParameter(o.q,gl.QUERY_RESULT_AVAILABLE);if(!done&&frame-o.frame<90)break;open.shift();
      if(done&&!gl.getParameter(e.GPU_DISJOINT_EXT)){const ms=gl.getQueryParameter(o.q,gl.QUERY_RESULT)/1e6;if(ms>0&&ms<500){heard=frame;t.ms=t.ms?t.ms+(ms-t.ms)*.15:ms;}}gl.deleteQuery(o.q);}};
  return t;
}

/** The lower tier's amounts without anything that would recompile a shader: used while playing. */
export function soften(q,t){const l=TIERS[t],o={...q};for(const k of ['msaa','cascades','shadowSize','shadowEvery','range','ground','grass','plants','rain','maxDpr','minScale'])o[k]=l[k];
  if(q.msaa&&!l.msaa)o.msaa=2;                                  // leaves were built for coverage samples
  o.skipAO=!l.ao;o.skipShafts=!l.shafts;return o;}

/** Dynamic resolution first, then lower amounts. Raises again when the GPU timer shows room; without a timer it tries, and waits longer after every failed try. */
export function createTuner({frame=16.9,low60=false,get,set}){
  const s=[];let since=0,low=0,calm=0,jerk=0,tried=-1e9,wait=20,clock=0,warm=6;        // shaders compile and the campus loads in the first seconds
  return {update(dt,ms,gpu){
    clock+=dt;if((warm-=dt)>0)return;
    if(dt>.25&&++jerk<4){s.length=0;since=0;return;}     // a hidden tab or a level change; four in a row mean a slow machine
    if(dt<=.25)jerk=0;
    s.push(ms);since+=dt;if(since<1.4||s.length<(dt>.12?6:24))return;
    s.sort((a,b)=>a-b);const m=s[s.length>>1];s.length=0;since=0;const {scale,min,tier,top}=get(),budget=tier==='low'?low60?frame:20.5:frame;   // about 50 steady frames on the weakest computers, 60 on phones
    if(m>budget*1.16){calm=0;if(clock-tried<8)wait=Math.min(300,wait*2);
      if(scale>min+.01){set({scale:Math.max(min,scale-(m>budget*1.6?.14:.07))});low=0;}else if(++low>=3&&tier!=='low'){low=0;set({tier:ORDER[ORDER.indexOf(tier)-1]});}}
    else{low=0;calm+=1.4;const up=ORDER[ORDER.indexOf(tier)+1];
      // back towards the tier the game was loaded with, once full resolution runs with time to spare
      if(scale>=1&&up&&ORDER.indexOf(up)<=ORDER.indexOf(top)&&calm>Math.max(12,wait*.6)&&(gpu>0?gpu<frame*.5:m<frame*.62)){calm=0;tried=clock;set({tier:up});}
      else if(scale<1&&(gpu>0?gpu<budget*.62&&calm>4:m<budget*.7&&calm>4||calm>wait)){calm=0;tried=clock;set({scale:Math.min(1,scale+.05)});}}
  },reset(){warm=5;s.length=0;since=0;low=0;calm=0;}};
}
