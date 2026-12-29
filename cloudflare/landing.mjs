import {CAMPUS_LANDMARKS,campusToWorld} from '../campus-data.mjs';
import {height} from '../movement.mjs';

const ledge=(degrees,r,y)=>({x:r*Math.cos(degrees*Math.PI/180),z:r*Math.sin(degrees*Math.PI/180),y});
const plaza=new Map([
  ['sp-canteen',ledge(223,23.75,1.24)],
  ['upper-left',ledge(95,23.5,4.85)],['upper-right',ledge(205,23.5,4.85)],
  ['steps',ledge(27,22.4,.94)]
]);

export function landing(destination,peers){
  const landmark=CAMPUS_LANDMARKS.find(l=>l.id===destination);
  const fixed=plaza.get(destination);
  const target=fixed||(landmark?campusToWorld(landmark.x,landmark.y):destination);
  if(!Number.isFinite(target?.x)||!Number.isFinite(target?.z)||Math.hypot(target.x,target.z)>1000)return null;
  const limit=fixed?1:landmark?64:10;
  // Building markers often point inside walls. Search outwards for open ground.
  for(let r=0;r<=limit;r+=1){
    for(let i=0;i<(r?24:1);i++){
      const angle=i*Math.PI/12,x=target.x+r*Math.cos(angle),z=target.z+r*Math.sin(angle);
      const y=height(x,z,fixed?.y);
      if(y===null||fixed&&Math.abs(y-fixed.y)>.35)continue;
      if(peers.some(p=>Math.abs(p.y-y)<2&&Math.hypot(p.x-x,p.z-z)<1))continue;
      if(!fixed&&[[-1,0],[1,0],[0,-1],[0,1]].some(([dx,dz])=>height(x+dx,z+dz,y)===null))continue;
      return {x,y,z,yaw:r?Math.atan2(target.x-x,target.z-z):Math.atan2(-x,-z)};
    }
  }
  return null;
}
