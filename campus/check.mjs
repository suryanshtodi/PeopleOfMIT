// Load both LOD sets via the game's Three.js version. No changes to the pilot.
import {chromium} from '@playwright/test';
import {readFile} from 'node:fs/promises';
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';
const root=fileURLToPath(new URL('../',import.meta.url));
const app=await chromium.launch({channel:'msedge'});
try {
  const page=await app.newPage();
  const errors=[];
  page.on('pageerror',e=>errors.push(String(e)));
  page.on('console',e=>{if(e.type()==='error')errors.push(e.text())});
  await page.route('**/*',async route=>{
    const url=new URL(route.request().url());
    if(url.host!=='campus.test')return route.abort();
    if(url.pathname==='/')return route.fulfill({contentType:'text/html',body:
      '<script type="importmap">{"imports":{"three":"/node_modules/three/build/three.module.js","three/addons/":"/node_modules/three/examples/jsm/"}}</script>'});
    if(!/^\/(public\/models\/campus|node_modules\/three)\/[a-zA-Z0-9_./-]+$/.test(url.pathname))return route.abort();
    return route.fulfill({path:root+url.pathname.slice(1)});
  });
  await page.goto('http://campus.test/');
  const result=await page.evaluate(async()=>{
    const T=await import('three');
    const {GLTFLoader}=await import('three/addons/loaders/GLTFLoader.js');
    const folder='/public/models/campus/';
    const manifest=await fetch(folder+'manifest.json').then(r=>r.json());
    const atlas=await new T.TextureLoader().loadAsync(folder+manifest.texture);
    atlas.flipY=false;atlas.colorSpace=T.SRGBColorSpace;
    const material=new T.MeshStandardMaterial({map:atlas,roughness:.85});
    const loader=new GLTFLoader().register(()=>({name:'SharedAtlas',loadTexture:()=>Promise.resolve(atlas)}));
    const renderer=new T.WebGLRenderer();
    const camera=new T.OrthographicCamera(-1450,1450,1450,-1450,1,5000);
    camera.position.set(0,1800,900);camera.lookAt(0,0,0);
    const stats={};
    for(const lod of ['near','far']){
      const scene=new T.Scene();
      scene.add(new T.HemisphereLight(0xffffff,0x444444,2));
      let expected=0;
      for(const item of [manifest.ground,...manifest.zones.map(z=>z[lod])]){
        const {scene:tile}=await loader.loadAsync(folder+item.file);
        tile.traverse(o=>{
          if(!o.isMesh)return;
          if(o.material.map!==atlas || !o.geometry.attributes.position.array.every(Number.isFinite))throw Error(item.file);
          o.material=material;
        });
        expected+=item.triangles;
        scene.add(tile);
      }
      renderer.render(scene,camera);
      const {calls,triangles}=renderer.info.render;
      if(triangles!==expected || calls!==manifest.zones.length+1)throw Error('Incomplete draw '+lod);
      stats[lod]={calls,triangles,textures:renderer.info.memory.textures};
    }
    return stats;
  });
  assert.deepEqual(errors,[]);
  const site=JSON.parse(await readFile(root+'campus/site.json','utf8'));
  const zones=JSON.parse(await readFile(root+'public/models/campus/manifest.json','utf8')).zones;
  const names=zones.flatMap(z=>z.names);
  for(const b of site.buildings)assert.ok(names.includes(b.id==='6115982'?'Apoorva Mess':b.name),b.name);
  for(const name of ['Ananya Mess','Ashraya Mess','Om Xerox row','Campus Cafe'])assert.ok(names.includes(name));
  console.log(result);
} finally {await app.close()}
