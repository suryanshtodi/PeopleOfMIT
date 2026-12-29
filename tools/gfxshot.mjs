// Screenshots in the real game renderer, on the graphics card. Same argument style as tools/shot.mjs.
//   node tools/gfxshot.mjs out.png p=ab3 az=215 el=12 d=1.5 t=17.5
//   node tools/gfxshot.mjs out.png from=-60,420,1.7 to=-35,445,6 eye t=16 rain=.6 q=high fov=60
// `eye` measures the two heights from the ground. Several shots in one browser: separate them with "--". Coordinates are east,north,up.
// size=1920x1080 (default 1600x900), perf measures frame time in that view, gpu=intel asks for the integrated chip.
import {chromium} from '@playwright/test';
import http from 'node:http';
import {readFile,mkdir} from 'node:fs/promises';
import {dirname,extname,resolve,sep} from 'node:path';
const root=resolve('.'),types={'.html':'text/html','.js':'text/javascript','.mjs':'text/javascript','.json':'application/json','.webp':'image/webp','.png':'image/png'};
const csp="default-src 'self'; script-src 'self' 'unsafe-inline'; worker-src 'self'; img-src 'self' blob: data:; style-src 'self' 'unsafe-inline'; connect-src 'self'";
const server=http.createServer(async(q,r)=>{
  const f=resolve(root,'.'+decodeURIComponent(new URL(q.url,'http://x').pathname));
  try{if(!f.startsWith(root+sep)||/[\\/](data|\.git)[\\/]/.test(f))throw 0;const b=await readFile(f);r.writeHead(200,{'content-type':types[extname(f)]||'application/octet-stream','content-security-policy':csp});r.end(b);}catch{r.writeHead(404);r.end();}
});
await new Promise(r=>server.listen(0,'127.0.0.1',r));
const shots=[[]];for(const a of process.argv.slice(2))a==='--'?shots.push([]):shots.at(-1).push(a);
const intel=process.argv.includes('gpu=intel');
const browser=await chromium.launch({channel:'msedge',args:['--use-angle=d3d11','--enable-gpu','--ignore-gpu-blocklist',intel?'--force_low_power_gpu':'--force_high_performance_gpu','--disable-frame-rate-limit','--disable-gpu-vsync']});
let bad=0;
try{for(const [out,...args] of shots){
  const opt=Object.fromEntries(args.map(a=>a.includes('=')?[a.slice(0,a.indexOf('=')),a.slice(a.indexOf('=')+1)]:[a,'1'])),[w,h]=(opt.size||'1600x900').split('x').map(Number);
  const page=await browser.newPage({viewport:{width:w,height:h}}),seen=new Set();
  page.on('pageerror',e=>{bad=1;console.error('page error:',e.message);});
  page.on('console',m=>{if(!['error','warning'].includes(m.type()))return;const t=m.text().slice(0,1800);if(seen.has(t))return;seen.add(t);console.error(m.type()+':',t);});
  const t0=Date.now();await page.goto(`http://127.0.0.1:${server.address().port}/tools/gfx.html?`+Object.entries({shot:1,...opt}).map(([k,v])=>k+'='+encodeURIComponent(v)).join('&'));
  await page.waitForFunction(()=>window.ready,null,{timeout:+(opt.wait||60000)}).catch(async()=>{bad=1;console.error('not ready in time',JSON.stringify(await page.evaluate(()=>window.gfx?.stats()).catch(()=>null)));});
  await mkdir(dirname(resolve(out)),{recursive:true});await page.screenshot({path:out});
  let extra='';if(opt.perf){extra=await page.evaluate(async()=>{gfx.stream.instant=false;await new Promise(r=>setTimeout(r,3500));const t=times.slice(-200).sort((a,b)=>a-b);return ` median ${t[t.length>>1].toFixed(1)} ms, 95% ${t[t.length*.95|0].toFixed(1)} ms`;});}
  const s=await page.evaluate(()=>gfx.stats()).catch(()=>({}));
  console.log(out,`${((Date.now()-t0)/1000).toFixed(1)}s`,`${s.tier} ${s.width}x${s.height} gpu ${s.gpuMs} ms cpu ${s.cpuMs} ms ${s.calls} calls ${(s.triangles/1e6).toFixed(2)}M tris`+extra,'|',s.gpu);await page.close();
}}finally{await browser.close();server.close();process.exitCode=bad;}
