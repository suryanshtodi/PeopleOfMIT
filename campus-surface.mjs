// Student Plaza stays in game coordinates. Rotate the georeferenced campus
// 27 degrees so its east-west approach lines up with the two colonnades.
import {packedVertices,packedIndices,walls} from './public/models/campus/ground.mjs';
export const campusRotation=27*Math.PI/180;
const C=Math.cos(campusRotation),S=Math.sin(campusRotation);
const unpack=s=>{
  const bytes=atob(s), values=new Uint16Array(bytes.length/2);
  for(let i=0;i<values.length;i++)values[i]=bytes.charCodeAt(i*2)|(bytes.charCodeAt(i*2+1)<<8);
  return values;
};
const raw=unpack(packedVertices);
export const positions=new Float32Array(raw.length/5*3),uv=new Float32Array(raw.length/5*2);
export const indices=unpack(packedIndices);
for(let i=0;i<raw.length/5;i++){
  positions[3*i]=raw[5*i]/50-360;
  positions[3*i+1]=raw[5*i+1]/200-80;
  positions[3*i+2]=raw[5*i+2]/32-900;
  uv[2*i]=raw[5*i+3]/2048;
  uv[2*i+1]=raw[5*i+4]/2048;
}

// Broad phase for server, predictor and camera. No spatial scans per movement tick.
const triangles=new Map(),buildings=new Map();
const cell=(x,z)=>Math.floor(x/20)+128*Math.floor(z/20);
function cover(map,id,x0,z0,x1,z1){
  for(let x=Math.floor(x0/20);x<=Math.floor(x1/20);x++)
    for(let z=Math.floor(z0/20);z<=Math.floor(z1/20);z++){
      const key=x+128*z;
      if(!map.has(key))map.set(key,[]);
      map.get(key).push(id);
    }
}
for(let i=0;i<indices.length;i+=3){
  const a=indices[i]*3,b=indices[i+1]*3,c=indices[i+2]*3;
  cover(triangles,i,Math.min(positions[a],positions[b],positions[c]),
    Math.min(positions[a+2],positions[b+2],positions[c+2]),
    Math.max(positions[a],positions[b],positions[c]),
    Math.max(positions[a+2],positions[b+2],positions[c+2]));
}
for(const ring of walls){
  const xs=ring.map(p=>p[0]),zs=ring.map(p=>-p[1]);
  cover(buildings,ring,Math.min(...xs),Math.min(...zs),Math.max(...xs),Math.max(...zs));
}
function inside(x,y,ring){
  let hit=false;
  for(let i=0,j=ring.length-1;i<ring.length;j=i++){
    const a=ring[i],b=ring[j];
    if((a[1]>y)!==(b[1]>y)&&x<(b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0])hit=!hit;
  }
  return hit;
}
export function campusHeight(wx,wz,ignoreWalls=false){
  const x=C*wx-S*wz,z=S*wx+C*wz;
  if(x< -305||x>505||z< -820||z>835)return null;
  const key=cell(x,z),list=triangles.get(key);
  if(!list)return null;
  const nearby=buildings.get(key);
  if(!ignoreWalls&&nearby)for(const ring of nearby)if(inside(x,-z,ring))return null;
  for(const i of list){
    const a=indices[i]*3,b=indices[i+1]*3,c=indices[i+2]*3;
    const bx=positions[b]-positions[a],bz=positions[b+2]-positions[a+2];
    const cx=positions[c]-positions[a],cz=positions[c+2]-positions[a+2];
    const dx=x-positions[a],dz=z-positions[a+2],det=bx*cz-bz*cx;
    const u=(dx*cz-dz*cx)/det;
    if(!(u>=-1e-6&&u<=1.000001))continue;
    const v=(bx*dz-bz*dx)/det;
    if(v>=-1e-6&&u+v<=1.000001)
      return positions[a+1]*(1-u-v)+positions[b+1]*u+positions[c+1]*v;
  }
  return null;
}
