// The renderer. `create(ctx)` returns gfx: update(dt, now) once per frame, then render(dt, now) instead of renderer.render.
import * as T from 'three';
import {G,setTierDefines,makeNoise,passes} from './shared.js';
import {TIERS,ORDER,amounts,guess,gpuName,gpuTimer,createTuner,soften,rememberUnpack} from './quality.js';
import {loadArrays,createMaterials} from './materials.js';
import {createSky} from './sky.js';
import {createShadows} from './shadows.js';
import {createLamps} from './lamps.js';
import {createPost} from './post.js';
import {createStream} from '../world/stream.js';
import {createGroundmap} from '../world/groundmap.js';

const optional=async(path,name,...a)=>{try{return await (await import(path))[name](...a);}catch(e){console.warn(name+' unavailable: '+e.message);return null;}};
const ss=(a,b,x)=>{x=Math.min(1,Math.max(0,(x-a)/(b-a)));return x*x*(3-2*x);};

export async function create(ctx){
  const {renderer:r,scene,camera,bus,clock}=ctx,gpu=gpuName(r),timer=gpuTimer(r);rememberUnpack(r.getContext());
  r.debug.checkShaderErrors=!!globalThis.game;                 // reading shader logs stops the game; `game` exists only locally and with ?debug
  // where these cards end up anyway: starting there saves the slow first seconds, and the tuner raises it when there is room
  const own=ctx.guard??{},give=t=>amounts(t,own),best=()=>{const t=guess(gpu);return own.limit?.(t)??t;};
  const start=()=>own.light?.6:!auto?q.scale:tier==='low'&&own.phone?.65:tier==='low'&&/intel/i.test(gpu)?.65:tier==='high'&&/laptop|max-q|mobile/i.test(gpu)?.75:q.scale;
  const pref=()=>ctx.query?.get?.('q')||ctx.settings?.values?.quality||'auto';
  let auto=!TIERS[pref()],tier=auto?best():pref(),load=tier,q=give(tier),scale=start(),busy=null;
  const say=(f,text)=>bus?.emit('load',{fraction:.32+f*.12,text});
  setTierDefines(q.defines);G.mNoise.value=makeNoise();
  scene.fog=new T.FogExp2(0,.0001);scene.background=null;
  const sun=new T.DirectionalLight(0xffffff,1);sun.name='key light';scene.add(sun,sun.target);sun.matrixAutoUpdate=true;
  let tex=await loadArrays(tier,f=>say(f,'Painting walls and roads')),mats=createMaterials(tex);
  const ground=await createGroundmap(),stream=await createStream(ctx,mats);
  stream.range=q.range;stream.groundRange=q.ground??Math.max(1,q.range);stream.jobs=q.jobs;
  let sky,shadows,post,lamps=createLamps(ctx,stream.world.lights,q);
  const sizeOf=()=>{r.setPixelRatio(Math.min(devicePixelRatio||1,q.maxDpr));const c=r.domElement;r.setSize(ctx.width||innerWidth,ctx.height||innerHeight,false);return c;};
  const build=()=>{sizeOf();sky=createSky(ctx,q);shadows=createShadows(ctx,q);post=createPost(ctx,q);post.setScale(scale);};
  build();
  const extra={},parts=[];
  const gfx={sun,get tier(){return tier;},get auto(){return auto;},get sky(){return sky;},get post(){return post;},stream,ground,G,gpu,
    /** Things that want to know when a piece level arrives: fn(name, lod, {g, tris}). */
    onPieceLoaded(fn){stream.loaded.push(fn);return ()=>{const i=stream.loaded.indexOf(fn);if(i>=0)stream.loaded.splice(i,1);};},
    groundKind:(x,z)=>ground.kind(x,z),groundHeight:(x,z)=>ground.height(x,z),
    collectColliders:(p,rad,out=[])=>{stream.collectColliders(p,rad,out);return out;},raycast:stream.raycast,raycastDown:stream.raycastDown,
    resize(w,h){ctx.width=w;ctx.height=h;sizeOf();},
    async setQuality(name){auto=!TIERS[name];const t=auto?best():name;if(auto)scale=give(t).scale;await change(t);},
    /** Depth of field for photo mode: {focus m, aperture 0..2} or null. */
    photo(o){post.dof=o;},
    stats:()=>({tier,auto,scale:+scale.toFixed(2),width:post.w,height:post.h,gpu,gpuMs:+timer.ms.toFixed(2),cpuMs:+cpu.toFixed(2),calls:info.calls,triangles:info.triangles,pieces:stream.shown.size,pending:stream.pending,meshMB:+(stream.bytes/1e6).toFixed(1),textures:r.info.memory.textures,geometries:r.info.memory.geometries,lamps:lamps.count,plants:extra.plants?.count||0}),
    ready:()=>stream.pending===0&&!stream.fades.length&&(!extra.plants||extra.plants.ready!==false),
    dispose(){for(const p of [sky,shadows,post,lamps,stream,...parts])p?.dispose?.();}};
  let cpu=0;const info={calls:0,triangles:0};r.info.autoReset=false;
  /** Compile the materials of these meshes in the background, so that their first frame does not stall. */
  const asked=new WeakSet(),busyWarm=new Set();
  const compile=async(meshes,...at)=>{post.resize();const stage=new T.Scene(),old=r.getRenderTarget();stage.children.push(...meshes);r.setRenderTarget(post.target());const wait=r.compileAsync(stage,camera,...at);r.setRenderTarget(old);await wait;
    // the first question about a program waits for the driver for 50 to 200 ms: ask here, one per task, instead of all in one frame
    for(const o of meshes){const p=o.material&&r.properties.get(o.material).currentProgram;if(p&&!asked.has(p)){asked.add(p);p.getUniforms();await new Promise(go=>setTimeout(go));}}};
  const flip={[T.FrontSide]:T.BackSide,[T.BackSide]:T.FrontSide,[T.DoubleSide]:T.DoubleSide};
  /** Lit meshes, each optionally followed by a mesh with its depth material. The shadow pass draws those without a scene and with
   *  the settings below; compiled any other way they are programs that nobody uses. */
  gfx.warm=(...meshes)=>{const lit=[],deep=[];let m=null;
    for(const o of meshes){const d=o.material;if(!d.isMeshDepthMaterial){m=d;lit.push(o);continue;}
      if(m){d.side=m.shadowSide??flip[m.side];d.alphaTest=m.alphaToCoverage?.5:m.alphaTest;d.map=m.map;d.alphaMap=m.alphaMap;}deep.push(o);}
    const work=Promise.all([lit.length&&compile(lit,scene),deep.length&&compile([...deep,new T.DirectionalLight()])]);busyWarm.add(work);const end=()=>busyWarm.delete(work);work.then(end,end);return work;};
  /** Resolves when every material that was handed in so far can be drawn without a stall, or after `ms`. */
  gfx.warmed=(ms=8000)=>Promise.race([(async()=>{while(busyWarm.size)await Promise.allSettled([...busyWarm]);})(),new Promise(go=>setTimeout(go,ms))]);
  const probe=new T.BufferGeometry();probe.setAttribute('position',new T.BufferAttribute(new Float32Array(9),3));
  const probes=(list,shade=false)=>list.map(m=>{const o=new T.Mesh(probe,m);o.receiveShadow=shade;return o;});
  /** Passes and environment shaders are drawn without lights, which makes them programs of their own. */
  gfx.warmFlat=(...list)=>compile(probes(list));
  const warmFlat=()=>compile(probes([...passes].map(p=>p.mat).concat(sky.materials)));
  const warmWorld=()=>{const seen=new Map();scene.traverse(o=>{if(o.isMesh&&!seen.has(o.material)){seen.set(o.material,o);if(o.customDepthMaterial)seen.set(o.customDepthMaterial,new T.Mesh(o.geometry,o.customDepthMaterial));}});
    return gfx.warm(...probes(Object.values(mats),true),...seen.values());};
  /** Another tier. `soft` changes amounts only and is safe while playing; a full change recompiles shaders in the background with the last image standing. */
  async function change(t,soft){
    if(busy)await busy;if(t===tier&&(soft||load===t)&&post.q===q){post.setScale(scale=Math.min(1,scale));return;}
    const work=async()=>{
      tier=t;q=soft?soften(give(load),t):give(t);
      if(soft){scale=Math.max(q.minScale,Math.min(1,scale+.12));shadows.dispose();shadows=createShadows(ctx,q);post.setQuality(q);sizeOf();}
      else{const px={low:256,medium:512,high:1024,ultra:1024};scale=q.scale;setTierDefines(q.defines);
        if(px[load]!==px[t]){const next=await loadArrays(t);tex.albedo.dispose();tex.detail.dispose();tex=next;mats=createMaterials(tex);stream.setMaterials(mats);}
        load=t;sky.dispose();shadows.dispose();post.dispose();passes.clear();build();first=true;scene.traverse(o=>{for(const m of [].concat(o.material||[]))m.needsUpdate=true;});}
      shadows.force=true;stream.range=q.range;stream.groundRange=q.ground??Math.max(1,q.range);stream.jobs=q.jobs;post.setScale(scale);
      for(const p of parts)await p.setQuality?.(q,soft?null:t);
      if(!soft){post.resize();const flat=warmFlat();sky.update(1/60,performance.now(),clock.hour,Object.assign(wx,clock.weather),0,true);await Promise.all([flat,warmWorld()]);}
      tuner.reset();};
    if(soft)await work();else{busy=work();await busy;busy=null;}
    bus?.emit('quality',{tier,auto,load});
  }
  const tuner=createTuner({low60:!!own.phone,get:()=>({scale,min:q.minScale,tier,top:load}),set:v=>{if(v.scale){scale=v.scale;post.setScale(scale);}if(v.tier)change(v.tier,true);}});
  for(const [name,path,fn] of [['plants','../world/plants.js','createPlants'],['grass','../world/grass.js','createGrass'],['signs','../world/signs.js','createSigns'],['weather','./weather.js','createWeather']]){
    const p=await optional(path,fn,ctx,{q,tier,stream,ground,G,gfx});if(p){extra[name]=p;parts.push(p);gfx[name]=p;}
  }
  let first=true,time=0,steady=0,drawn=0;const wx={rain:0,wet:0,cloud:.2,wind:.2,thunder:0};
  gfx.update=(dt,now)=>{
    if(busy)return;const t0=performance.now(),w=Object.assign(wx,clock.weather),hour=clock.hour;time+=dt;
    G.mTime.value=time%3600;
    const a=.7+Math.sin(time*.013)*.5,gust=.5+.5*Math.sin(time*.23)*Math.sin(time*.071+1.);
    G.mWind.value.set(Math.cos(a),Math.sin(a),.12+.88*w.wind*(.65+.35*gust),time);
    const flash=extra.weather?.flash||0;
    if(first)gfx.weather?.snap?.();
    sky.update(dt,now,hour,w,flash,first);
    const lum=c=>c.r*.2126+c.g*.7152+c.b*.0722,E=lum(sky.keyColor)*Math.max(sky.key.y,0),am=sky.ambient,A=(am.x*.2126+am.y*.7152+am.z*.0722)*Math.PI;
    sun.position.copy(sky.key).multiplyScalar(100);sun.color.copy(sky.keyColor);
    if(flash>0){sun.color.r+=flash*5;sun.color.g+=flash*6;sun.color.b+=flash*8;}
    const dark=ss(.075,-.045,sky.sun.y),lampsOn=Math.max(dark,.55*ss(.75,1,w.cloud)*ss(.4,.9,w.rain)*ss(.5,.2,sky.sun.y));
    G.mAmb.value.set(1.3+1.45*sky.day,.24+.10*sky.day,E*.050+A*.06+dark*.05,A*.10+.002);
    lamps.update(lampsOn);
    G.mFog.value.set(.00013+.00016*w.cloud+.0024*w.rain*w.rain+.0004*w.rain,.011,-5,.985);
    const glow=dark*.0065;G.mFogAdd.value.set(glow*1.25,glow*.95,glow*.7);
    G.mCloud.value.set(G.mWind.value.x*time*7,G.mWind.value.y*time*7,Math.min(1,w.cloud*1.05),sky.isMoon?.5:.86*ss(.02,.16,w.cloud)*(1-ss(.72,.95,w.cloud)));
    G.mWet.value.set(w.wet,w.rain,flash,w.wind);
    // eye: middle grey follows the light, a little darker at night so that night stays night
    const L=.17*(E*1.05+A)/Math.PI+dark*.016,key=.205-.115*dark;post.expo.key=key;const e0=key/Math.max(L,1e-4);post.expo.lo=e0*.50;post.expo.hi=Math.min(e0*1.75,9);
    post.shaft=(.0009+.0010*w.cloud+.002*w.rain)*(1-sky.over*.9)*(sky.isMoon?.6:1);
    const gold=ss(.38,.02,sky.sun.y)*ss(-.12,.03,sky.sun.y)*(1-sky.over),g=post.grade;
    g.sat=1.05+.05*gold-.05*w.rain-.10*dark;g.contrast=.16+.06*gold;g.tint.set(1+.030*gold-.012*w.rain,1-.004*gold,1-.045*gold+.02*w.rain);g.lift.set(.002*dark,.004*dark,.010*dark+.004*gold);
    stream.update(dt,now);
    for(const p of parts)p.update?.(dt,now,{sky,w,night:dark,first});
    shadows.update(sky,stream.version+(extra.plants?.version||0),now);
    cpu+=(performance.now()-t0-cpu)*.05;
  };
  gfx.render=(dt,now)=>{
    if(busy)return;const t0=performance.now();steady=t0-drawn<120?steady+1:0;drawn=t0;
    r.info.reset();timer.begin();post.snap=first;post.render(dt,sky);timer.end();info.calls=r.info.render.calls;info.triangles=r.info.render.triangles;
    if(first){first=false;shadows.force=true;}
    cpu+=(performance.now()-t0)*.05;
    if(auto)tuner.update(dt,dt*1000,timer.ms);
  };
  /** For the loading screen: resolves once everything handed in is compiled and four frames in a row came without a stall, or after `ms`. */
  gfx.smooth=async(ms=2500)=>{const end=performance.now()+ms;await gfx.warmed(ms);steady=0;while(steady<4&&performance.now()<end)await new Promise(go=>setTimeout(go,16));};
  gfx.snap=()=>{first=true;shadows.force=true;};
  /** Bring in everything within `rad` metres of the camera at its final level, for behind a loading screen. Gives up after `ms`. */
  gfx.settle=async(rad=70,ms=9000,on)=>{
    const end=performance.now()+ms,{instant,jobs}=stream;stream.instant=true;stream.jobs=Math.max(jobs,10);let f=0;
    while(f<1&&performance.now()<end){stream.update(1/60,performance.now());f=stream.near(rad);on?.(f);await new Promise(go=>setTimeout(go,8));}
    stream.instant=instant;stream.jobs=jobs;return f;};
  // bake sky and light once and compile the world's materials while the loading screen is still up
  await Promise.all([warmFlat(),warmWorld(),gfx.settle(70,9000,f=>say(.5+.5*f,'Opening the plaza'))]);gfx.update(1/60,performance.now());await warmWorld();
  gfx.shadows=()=>shadows;
  bus?.on?.('settings',({key,value})=>{if(key==='quality')gfx.setQuality(value);});
  bus?.emit('quality',{tier,auto,load});
  return gfx;
}
