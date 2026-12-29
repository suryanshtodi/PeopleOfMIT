// Screenshot pieces in the neutral viewer.
//   node tools/shot.mjs out.png p=ab3,ab4 az=215 el=20 d=1.6
//   node tools/shot.mjs out.png p=ab3 from=-60,420,12 to=-35,445,14 fov=60 lod=1 solids spots
// Several shots in one browser: separate them with "--". Coordinates are east,north,up.
import {chromium} from '@playwright/test';
import http from 'node:http';
import {readFile,mkdir} from 'node:fs/promises';
import {dirname,extname,resolve,sep} from 'node:path';
const root=resolve('.'),types={'.html':'text/html','.js':'text/javascript','.mjs':'text/javascript','.json':'application/json','.webp':'image/webp','.png':'image/png'};
const server=http.createServer(async(q,r)=>{
  const f=resolve(root,'.'+decodeURIComponent(new URL(q.url,'http://x').pathname));
  try{if(!f.startsWith(root+sep)||/[\\/](data|\.git)[\\/]/.test(f))throw 0;const b=await readFile(f);r.writeHead(200,{'content-type':types[extname(f)]||'application/octet-stream'});r.end(b);}catch{r.writeHead(404);r.end();}
});
await new Promise(r=>server.listen(0,'127.0.0.1',r));
const shots=[[]];for(const a of process.argv.slice(2))a==='--'?shots.push([]):shots.at(-1).push(a);
const browser=await chromium.launch({channel:'msedge',args:['--use-angle=d3d11','--enable-gpu','--ignore-gpu-blocklist']});
let bad=0;
try{for(const [out,...args] of shots){
  const page=await browser.newPage({viewport:{width:1280,height:760}});
  page.on('pageerror',e=>{bad=1;console.error(e.message)});page.on('console',m=>m.type()==='error'&&console.error(m.text()));
  await page.goto(`http://127.0.0.1:${server.address().port}/tools/view.html?`+args.map(a=>a.includes('=')?a:a+'=1').join('&'));
  await page.waitForFunction(()=>window.ready,null,{timeout:45000});await page.waitForTimeout(250);
  await mkdir(dirname(resolve(out)),{recursive:true});await page.screenshot({path:out});console.log(out,await page.title());await page.close();
}}finally{await browser.close();server.close();process.exitCode=bad;}
