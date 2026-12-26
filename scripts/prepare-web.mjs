// Assemble an explicit public file list. Never publish the repository root.
import {readFile,writeFile,mkdir,readdir,lstat} from 'node:fs/promises';
import {resolve,dirname,relative,sep} from 'node:path';
import {createHash} from 'node:crypto';
import {assets} from './web-assets.mjs';

const out=resolve('.web-assets');
const files=new Map();
for(const [path,[source]] of assets){
  const name=path==='/'?'play.html':path==='/home'?'index.html':path.slice(1);
  files.set(name,source);
}
for(const file of ['build/three.core.js','build/three.module.js','examples/jsm/loaders/GLTFLoader.js','examples/jsm/utils/BufferGeometryUtils.js','LICENSE']){
  files.set('three/'+file,'node_modules/three/'+file);
}
for(const family of ['bricolage-grotesque','plus-jakarta-sans']){
  files.set('fonts/'+family+'-license.txt','node_modules/@fontsource-variable/'+family+'/LICENSE');
}
const campus='public/models/campus/';
const manifest=JSON.parse(await readFile(campus+'manifest.json','utf8'));
for(const name of ['manifest.json','facades.png',...manifest.zones.flatMap(z=>[z.near.file,z.far.file])]){
  if(!/^(manifest\.json|facades\.png|zone-\d+-\d+(-far)?\.glb)$/.test(name))throw Error(name);
  files.set(campus+name,campus+name);
}
files.set('_headers','cloudflare/headers.txt');
await mkdir(out,{recursive:true});
if((await lstat(out)).isSymbolicLink())throw Error('Invalid asset directory');
for(const entry of await readdir(out,{recursive:true,withFileTypes:true})){
  const name=relative(out,resolve(entry.parentPath,entry.name)).split(sep).join('/');
  if(entry.isSymbolicLink()||(!entry.isDirectory()&&!files.has(name)))throw Error('Unexpected deployment file '+name);
}
const hashes=new Set();
let size=0;
for(const [name,source] of files){
  const path=resolve(out,name);
  if(!path.startsWith(out+sep))throw Error(name);
  let bytes=await readFile(source);
  if(name==='index.html')bytes=Buffer.from(bytes.toString().replaceAll('href="/"','href="/play"').replaceAll('href="/home"','href="/"'));
  if(name==='play.html')bytes=Buffer.from(bytes.toString().replace('<body>','<body data-hosted>').replace('href="/home"','href="/"'));
  if(name.endsWith('.html')){
    for(const [,body] of bytes.toString().matchAll(/<script(?: [^>]*)?>([\s\S]*?)<\/script>/g)){
      if(body)hashes.add("'sha256-"+createHash('sha256').update(body.replaceAll('\r\n','\n')).digest('base64')+"'");
    }
  }
  if(name==='_headers')bytes=Buffer.from(bytes.toString().replace('SCRIPT_HASHES',[...hashes].join(' ')));
  await mkdir(dirname(path),{recursive:true});
  await writeFile(path,bytes);
  size+=bytes.length;
}
console.log(files.size+' public files, '+(size/1048576).toFixed(2)+' MiB including every terrain zone and detail level.');
