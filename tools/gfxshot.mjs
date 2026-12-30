// Screenshots in the real game renderer, on the graphics card. Same argument style as tools/shot.mjs.
//   node tools/gfxshot.mjs out.png p=ab3 az=215 el=12 d=1.5 t=17.5
//   node tools/gfxshot.mjs out.png from=-60,420,1.7 to=-35,445,6 eye t=16 rain=.6 q=high fov=60
// `eye` measures the two heights from the ground. Several shots in one browser: separate them with "--". Coordinates are east,north,up.
// size=1920x1080 (default 1600x900), perf measures frame time in that view, try="js;;js" runs snippets one after the other and measures after each, gpu=intel asks for the integrated chip.
import {chromium} from '@playwright/test';
import http from 'node:http';
import {readFile,mkdir} from 'node:fs/promises';
import {exec} from 'node:child_process';
import {dirname,extname,resolve,sep} from 'node:path';
const root=resolve('.'),types={'.html':'text/html','.js':'text/javascript','.mjs':'text/javascript','.json':'application/json','.woff2':'font/woff2','.webp':'image/webp','.png':'image/png'};
const csp="default-src 'self'; script-src 'self' 'unsafe-inline'; worker-src 'self'; img-src 'self' blob: data:; style-src 'self' 'unsafe-inline'; connect-src 'self'; font-src 'self'";
const server=http.createServer(async(q,r)=>{
  const u=decodeURIComponent(new URL(q.url,'http://x').pathname),font=u.match(/^\/fonts\/([a-z-]+)\.woff2$/);   // same address as in the game
  const f=resolve(root,font?`node_modules/@fontsource-variable/${font[1]}/files/${font[1]}-latin-wght-normal.woff2`:'.'+u);
  try{if(!f.startsWith(root+sep)||/[\\/](data|\.git)[\\/]/.test(f))throw 0;const b=await readFile(f);r.writeHead(200,{'content-type':types[extname(f)]||'application/octet-stream','content-security-policy':csp});r.end(b);}catch{r.writeHead(404);r.end();}
});
await new Promise(r=>server.listen(0,'127.0.0.1',r));
// the card's clock while measuring: laptop power profiles change it by a factor of two
const clock=()=>new Promise(f=>exec('nvidia-smi --query-gpu=clocks.sm,clocks.max.sm --format=csv,noheader,nounits',(e,o)=>f(e?'':` [card at ${o.trim().replace(', ',' of ')} MHz]`)));
const shots=[[]];for(const a of process.argv.slice(2))a==='--'?shots.push([]):shots.at(-1).push(a);
const intel=process.argv.includes('gpu=intel');
const browser=await chromium.launch({channel:'msedge',args:['--use-angle=d3d11','--enable-gpu','--ignore-gpu-blocklist',intel?'--force_low_power_gpu':'--force_high_performance_gpu','--disable-frame-rate-limit','--disable-gpu-vsync']});
let bad=0;
try{for(const [out,...args] of shots){
  const opt=Object.fromEntries(args.map(a=>a.includes('=')?[a.slice(0,a.indexOf('=')),a.slice(a.indexOf('=')+1)]:[a,'1'])),[w,h]=(opt.size||'1600x900').split('x').map(Number);
  const page=await browser.newPage({viewport:{width:w,height:h}}),seen=new Set();
  page.on('pageerror',e=>{bad=1;console.error('page error:',e.message);});
  page.on('console',m=>{if(!['error','warning'].includes(m.type()))return;const t=m.text().slice(0,1800);if(seen.has(t))return;seen.add(t);console.error(m.type()+':',t);});
  // trace: which shader programs still make the page wait
  if(opt.trace)await page.addInitScript(()=>{const P=WebGL2RenderingContext.prototype,f=P.getProgramInfoLog,l=P.linkProgram,at=new Map();let n=0;P.linkProgram=function(p){at.set(p,[performance.now(),++n]);return l.call(this,p);};
    P.getProgramInfoLog=function(p){const t=performance.now(),x=f.call(this,p),d=performance.now()-t;if(d>40){const s=this.getAttachedShaders(p).map(s=>this.getShaderSource(s)).join(' '),[l0,i]=at.get(p);console.warn(`waited ${d.toFixed(0)} ms for program ${i}, linked ${(t-l0).toFixed(0)} ms before:`,(s.match(/#define SHADER_NAME [^\n]*/)||['?'])[0].slice(20),['MIT_CROWN','uAtlas','mFade','gBlade','uCol','iS;','M_AO','tV;','uLeaf','CUBEUV','sampleGGX','DEPTH_PACKING','lampsAt','uEnv','aSide'].filter(k=>s.includes(k)).join(' '));}return x;};});
  const t0=Date.now();await page.goto(`http://127.0.0.1:${server.address().port}/tools/gfx.html?`+Object.entries({shot:1,...opt}).map(([k,v])=>k+'='+encodeURIComponent(v)).join('&'));
  await page.waitForFunction(()=>window.ready,null,{timeout:+(opt.wait||60000)}).catch(async()=>{bad=1;console.error('not ready in time',JSON.stringify(await page.evaluate(()=>window.gfx?.stats()).catch(()=>null)));});
  await mkdir(dirname(resolve(out)),{recursive:true});await page.screenshot({path:out});
  // eval prints the value of an expression; lum=x,y,x,y.. prints the linear light (r g b) of 9x9 pixels around screen points given in 0..1
  if(opt.eval)console.log('  ',opt.eval.slice(0,60),'->',JSON.stringify(await page.evaluate(opt.eval)));
  if(opt.lum)console.log('   light',await page.evaluate(l=>{const r=gfx.ctx.renderer,rt=gfx.ctx.gfx.post.target(),o=[];const a=l.split(',').map(Number);
    const h=v=>{const s=v>>15?-1:1,e=v>>10&31,m=v&1023;return s*(e?2**(e-15)*(1+m/1024):2**-14*m/1024);};
    for(let i=0;i<a.length;i+=2){const b=new Uint16Array(9*9*4),c=[0,0,0];r.readRenderTargetPixels(rt,Math.round(a[i]*rt.width)-4,Math.round((1-a[i+1])*rt.height)-4,9,9,b);for(let k=0;k<b.length;k+=4)for(let j=0;j<3;j++)c[j]+=h(b[k+j])/81;o.push([...c,c[0]*.2126+c[1]*.7152+c[2]*.0722].map(v=>v.toPrecision(3)).join(' '));}return o.join(' | ');},opt.lum));
  // try="js;;js" runs each snippet and measures again, to find out what costs what
  if(opt.perf||opt.try)for(const t of ['0',...(opt.try||'').split(';;').filter(Boolean)]){await page.evaluate(t);
    const run=page.evaluate(()=>bench(60));await page.waitForTimeout(700);const mhz=intel?'':await clock();console.log('  ',t==='0'?'as shown':t.slice(0,120),'->',await run+mhz);}
  const s=await page.evaluate(()=>gfx.stats()).catch(()=>({}));
  console.log(out,`${((Date.now()-t0)/1000).toFixed(1)}s`,`${s.tier} ${s.width}x${s.height} gpu ${s.gpuMs} ms cpu ${s.cpuMs} ms ${s.calls} calls ${(s.triangles/1e6).toFixed(2)}M tris`,'|',s.gpu);await page.close();
}}finally{await browser.close();server.close();process.exitCode=bad;}
