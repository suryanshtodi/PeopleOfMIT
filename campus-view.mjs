import * as T from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {positions,indices,uv,campusRotation} from './campus-surface.mjs';

const root='/public/models/campus/';
const rotation=new T.Matrix4().makeRotationY(campusRotation);

// Index nearby triangles once, including every cell touched by long walls.
// Only the active, high-detail tiles and terrain participate in camera probes.
function probeGrid(mesh){
  const positions=mesh.geometry.attributes.position, index=mesh.geometry.index;
  const bins=new Map(),proxies=new Map();
  for(let i=0;i<index.count;i+=3){
    const a=index.getX(i),b=index.getX(i+1),c=index.getX(i+2);
    const left=Math.floor(Math.min(positions.getX(a),positions.getX(b),positions.getX(c))/12);
    const right=Math.floor(Math.max(positions.getX(a),positions.getX(b),positions.getX(c))/12);
    const top=Math.floor(Math.min(positions.getZ(a),positions.getZ(b),positions.getZ(c))/12);
    const bottom=Math.floor(Math.max(positions.getZ(a),positions.getZ(b),positions.getZ(c))/12);
    for(let x=left;x<=right;x++)for(let z=top;z<=bottom;z++){
      const key=x+z*256;
      if(!bins.has(key))bins.set(key,[]);
      bins.get(key).push(a,b,c);
    }
  }
  return (x,z,out)=>{
    for(let i=Math.floor((x-5)/12);i<=Math.floor((x+5)/12);i++){
      for(let j=Math.floor((z-5)/12);j<=Math.floor((z+5)/12);j++){
        const k=i+j*256;
        if(!bins.has(k))continue;
        if(!proxies.has(k)){
          const g=new T.BufferGeometry();
          g.setAttribute('position',positions);
          g.setIndex(bins.get(k));
          g.boundingSphere=mesh.geometry.boundingSphere;
          proxies.set(k,new T.Mesh(g,mesh.material));
        }
        out.push(proxies.get(k));
      }
    }
  };
}

export async function loadCampus(scene){
  const textureLoader=new T.TextureLoader();
  const [manifest,atlas]=await Promise.all([
    fetch(root+'manifest.json').then(r=>{if(!r.ok)throw Error('Campus index unavailable');return r.json();}),
    textureLoader.loadAsync(root+'facades.png')
  ]);
  atlas.flipY=false;
  atlas.colorSpace=T.SRGBColorSpace;
  atlas.anisotropy=2;
  const material=new T.MeshStandardMaterial({map:atlas,flatShading:true,roughness:.87,side:T.DoubleSide});
  const loader=new GLTFLoader().register(()=>({name:'CampusAtlas',loadTexture:()=>Promise.resolve(atlas)}));
  function install(g,name){
    g.applyMatrix4(rotation);
    g.computeBoundingSphere();
    const mesh=new T.Mesh(g,material);
    mesh.name=name;
    mesh.receiveShadow=true;
    mesh.matrixAutoUpdate=false;
    scene.add(mesh);
    return mesh;
  }
  const g=new T.BufferGeometry();
  // Copy because Three rotates positions into the plaza's coordinate frame.
  g.setAttribute('position',new T.BufferAttribute(positions.slice(),3));
  g.setAttribute('uv',new T.BufferAttribute(uv,2));
  g.setIndex(new T.BufferAttribute(indices,1));
  const terrain=install(g,'Campus terrain');
  // Keep the grass behind thin court overlays at long viewing distances.
  terrain.material=material.clone();
  terrain.material.polygonOffset=true;
  terrain.material.polygonOffsetUnits=3;
  const groundProbes=probeGrid(terrain);
  const zones=manifest.zones.map(zone=>({
    ...zone,bounds:new T.Box3(new T.Vector3(...zone.min),new T.Vector3(...zone.max)).applyMatrix4(rotation)
  }));
  let version=0,loading=0,next=0;
  const position=new T.Vector3();
  async function request(zone,level){
    loading++;
    zone.busy=true;
    try{
      const {scene:tile}=await loader.loadAsync(root+zone[level].file);
      const part=tile.children[0];
      const mesh=install(part.geometry,zone[level].file);
      part.material.dispose();
      const probes=level==='near'?probeGrid(mesh):null;
      mesh.castShadow=level==='near';
      if(zone.mesh){scene.remove(zone.mesh);zone.mesh.geometry.dispose();}
      zone.mesh=mesh;zone.level=level;zone.probes=probes;
      version++;
    }catch(err){
      console.error('Campus tile failed',zone[level].file,err);
      zone.retry=performance.now()+5000;
    }finally{zone.busy=false;loading--;next=0;}
  }
  function update(x,z,low,now){
    if(now<next)return;
    next=now+240;
    position.set(x,0,z);
    for(const tile of zones){
      const distance=tile.bounds.distanceToPoint(position);
      tile.distance=distance;
      const near=low?70:105;
      const wanted=distance<near+(tile.level==='near'?24:0)?'near':distance<(low?200:290)?'far':null;
      tile.wanted=wanted;
      if(tile.mesh)tile.mesh.visible=!!wanted;
    }
    zones.sort((a,b)=>a.distance-b.distance);
    for(const tile of zones){
      if(loading>=3)break;
      if(tile.wanted&&!tile.busy&&tile.wanted!==tile.level&&!(tile.retry>now))request(tile,tile.wanted);
    }
  }
  update(0,0,false,0);
  return {
    update,get version(){return version;},
    collect(x,z,out){
      if(x*x+z*z<20*20)return;
      groundProbes(x,z,out);
      for(const tile of zones)if(tile.probes&&tile.distance<24)tile.probes(x,z,out);
    }
  };
}
