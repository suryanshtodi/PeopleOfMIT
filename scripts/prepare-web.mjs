// Assemble the public file list of the hosted site. Never publish the repository root.
import {readFile,writeFile,mkdir,readdir,lstat,rm} from 'node:fs/promises';
import {resolve,dirname,relative,sep} from 'node:path';
import {createHash} from 'node:crypto';
import {assets,FOLDERS,HOSTED_GAME,LANDING,isPublicFile} from './web-assets.mjs';
import {packGround,packMesh,packModel} from './pack.mjs';

const out=resolve('.web-assets'),ledger='.wrangler/web-assets.json';
const files=new Map();
const add=(name,source)=>files.set(name,source);
const inNew=path=>path==='/home'||path==='/landing-scene.js'||path==='/weather.js'||path==='/plaza.glb'||path==='/profanity-filter.js'||path.startsWith('/fonts/');
function* classicFiles(manifest){
  const campus='public/models/campus/';
  for(const name of ['manifest.json','facades.png',...manifest.zones.flatMap(z=>[z.near.file,z.far.file])]){
    if(!/^(manifest\.json|facades\.png|zone-\d+-\d+(-far)?\.glb)$/.test(name))throw Error(name);
    yield campus+name;
  }
}
// Everything an earlier build of the old game published. Files of ours may be removed again, unknown files stop the build.
const known=new Set(['play.html','index.html','_headers','three/LICENSE','three/build/three.core.js','three/build/three.module.js','three/examples/jsm/loaders/GLTFLoader.js','three/examples/jsm/utils/BufferGeometryUtils.js']);
const manifest=JSON.parse(await readFile('public/models/campus/manifest.json','utf8'));
for(const [path] of assets)known.add(path.slice(1));
for(const name of classicFiles(manifest))known.add(name);

for(const [path,[source]] of assets){
  if(HOSTED_GAME==='new'&&path!=='/'&&!inNew(path))continue;
  add(path==='/'?'play.html':path==='/home'?'index.html':path.slice(1),path==='/'&&HOSTED_GAME==='new'?'game.html':source);
}
for(const family of ['bricolage-grotesque','plus-jakarta-sans']){
  add('fonts/'+family+'-license.txt','node_modules/@fontsource-variable/'+family+'/LICENSE');
  known.add('fonts/'+family+'-license.txt');
}
const skipped=[];
async function folder(name){
  const info=await lstat(name).catch(()=>null);
  if(!info)return;
  if(info.isSymbolicLink())throw Error('Link in a public folder: '+name);
  if(info.isDirectory()){
    if(name==='public/models/campus')return;            // only the old game reads it
    for(const entry of (await readdir(name)).sort())await folder(name+'/'+entry);
  }else if(isPublicFile(name))add(name,name);
  else skipped.push(name);
}
for(const name of HOSTED_GAME==='new'?FOLDERS:LANDING)await folder(name);
if(HOSTED_GAME!=='new')for(const name of classicFiles(manifest))add(name,name);
if(skipped.length)console.warn('Not published because of their name or type: '+skipped.join(', '));

// Three.js modules: exactly the ones the published scripts reach.
const three=new Set(['build/three.module.js']),links=/(?:from\s*|import\s*\(?\s*)(['"])([^'"]+)\1/g;
async function follow(source,base){
  for(const [,,to] of (await readFile(source,'utf8')).matchAll(links)){
    const path=to.startsWith('three/addons/')?'examples/jsm/'+to.slice(13):to.startsWith('/three/')?to.slice(7):base&&to.startsWith('.')?new URL(to,'file:///'+base).pathname.slice(1):null;
    if(path&&!three.has(path)&&/^(build|examples\/jsm)\/[\w/.-]+\.js$/.test(path)){three.add(path);await follow('node_modules/three/'+path,path);}
  }
}
for(const [name,source] of [...files])if(/\.(m?js|html)$/.test(name))await follow(source,'');
await follow('node_modules/three/build/three.module.js','build/three.module.js');
for(const name of [...three,'LICENSE'])add('three/'+name,'node_modules/three/'+name);
add('_headers','cloudflare/headers.txt');

for(const name of JSON.parse(await readFile(ledger,'utf8').catch(()=>'[]')))known.add(name);
await mkdir(out,{recursive:true});
if((await lstat(out)).isSymbolicLink())throw Error('Invalid asset directory');
const stale=[];
for(const entry of await readdir(out,{recursive:true,withFileTypes:true})){
  const name=relative(out,resolve(entry.parentPath,entry.name)).split(sep).join('/');
  if(entry.isSymbolicLink())throw Error('Unexpected deployment file '+name);
  if(entry.isDirectory()||files.has(name))continue;
  if(!known.has(name))throw Error('Unexpected deployment file '+name);
  stale.push(name);
}
// Written before anything changes, so that an interrupted build can be cleaned up by the next one.
await mkdir(dirname(ledger),{recursive:true});
await writeFile(ledger,JSON.stringify([...new Set([...stale,...files.keys()])]));
for(const name of stale)await rm(resolve(out,name));

// World and people files are packed tighter here than they lie in the project; the game reads both forms.
const packed=new Map(),map=files.has('public/world/ground.json')?JSON.parse(await readFile(files.get('public/world/ground.json'),'utf8')).map:null;
{ const queue=[...files].filter(([name])=>/^public\/world\/(pieces|ground)\/.*\.mesh$|^public\/world\/groundmap\.bin$|^public\/models\/(people|vehicles)\/.*\.(glb|bin)$/.test(name));let before=0,after=0;
  await Promise.all(Array.from({length:6},async()=>{for(let job;job=queue.pop();){
    const [name,source]=job,own=await readFile(source),small=name.endsWith('.mesh')?await packMesh(own):name.endsWith('groundmap.bin')?map?await packGround(own,map.w,map.h):own:await packModel(own);
    packed.set(name,small);before+=own.length;after+=small.length;}}));
  if(packed.size)console.log('Packed '+packed.size+' world and people files: '+(before/1048576).toFixed(1)+' to '+(after/1048576).toFixed(1)+' MiB'); }

const hashes=new Set();
let size=0;
for(const [name,source] of files){
  const path=resolve(out,name);
  if(!path.startsWith(out+sep))throw Error(name);
  let bytes=packed.get(name)??await readFile(source);
  if(name==='index.html')bytes=Buffer.from(bytes.toString().replaceAll('href="/"','href="/play"').replaceAll('href="/home"','href="/"'));
  if(name==='play.html')bytes=Buffer.from(bytes.toString().replace('<body>','<body data-hosted>').replace('href="/home"','href="/"'));
  if(name==='play.html'&&HOSTED_GAME==='new'){
    // The browser would find these files one import after another; the list lets it fetch them together.
    const main='<link rel="modulepreload" href="/game/main.js">',page=bytes.toString();
    if(!page.includes(main))throw Error('game.html has lost its preload line');
    const modules=[...files.keys()].filter(f=>/^(game|shared)\/.*\.m?js$/.test(f)&&!/^game\/stubs\/|\/worker\.js$|^game\/main\.js$/.test(f)||f==='three/build/three.core.js');
    bytes=Buffer.from(page.replace(main,[main,...modules.map(f=>`<link rel="modulepreload" href="/${f}">`)].join('\n  ')));
  }
  if(name.endsWith('.html')){
    for(const [,body] of bytes.toString().matchAll(/<script(?: [^>]*)?>([\s\S]*?)<\/script>/g)){
      if(body)hashes.add("'sha256-"+createHash('sha256').update(body.replaceAll('\r\n','\n')).digest('base64')+"'");
    }
  }
  if(name==='_headers')bytes=Buffer.from(bytes.toString().replace('SCRIPT_HASHES',[...hashes].join(' ')));
  if(bytes.length>25*1048576)throw Error(name+' is larger than the 25 MiB the host accepts');
  await mkdir(dirname(path),{recursive:true});
  await writeFile(path,bytes);
  size+=bytes.length;
}
await writeFile(ledger,JSON.stringify([...files.keys()]));
console.log(HOSTED_GAME+' game at /play: '+files.size+' public files, '+(size/1048576).toFixed(2)+' MiB, '+three.size+' Three.js modules'+(stale.length?', '+stale.length+' old files removed':'')+'.');
