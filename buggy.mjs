// Pure deterministic MIT Manipal electric buggy simulation shared by server & client.
// Zero Three.js dependencies so Node servers and browsers agree on every buggy position.
import {height} from './movement.mjs';
import {campusHeight} from './campus-surface.mjs';
import {
  campusToWorld,
  BUGGY_WAYPOINTS_CAMPUS,
  BUGGY_STOPS,
  BUGGY_COUNT,
  BUGGY_SPEED_MPS,
  BUGGY_DWELL_SEC
} from './campus-data.mjs';

// Round bends once, retaining each stop on its exact centreline.
const worldPts=[],stopIndices=[];
const road=BUGGY_WAYPOINTS_CAMPUS;
function add(e,n){
  const {x,z}=campusToWorld(e,n);
  const y=campusHeight(x,z);
  if(y==null)throw new Error('Unroutable buggy waypoint '+[e,n]);
  worldPts.push({x,z,y,e,n});
}
road.forEach(([x,y],i)=>{
  const a=road[(i+road.length-1)%road.length], b=road[(i+1)%road.length];
  const incoming=Math.hypot(a[0]-x,a[1]-y), outgoing=Math.hypot(b[0]-x,b[1]-y);
  const trim=Math.min(9,incoming*.48,outgoing*.48);
  const u=trim/incoming,v=trim/outgoing;
  for(let j=0;j<=12;j++){
    if(j===6)stopIndices[i]=worldPts.length;
    const t=j/12,p=(1-t)**2*u,q=t*t*v;
    add(x+(a[0]-x)*p+(b[0]-x)*q,y+(a[1]-y)*p+(b[1]-y)*q);
  }
});

// Precompute cumulative arc-lengths along the closed road polyline.
const cumLen = [0];
for (let i = 0; i < worldPts.length; i++) {
  const a = worldPts[i];
  const b = worldPts[(i + 1) % worldPts.length];
  cumLen.push(cumLen[i] + Math.hypot(b.x - a.x, b.z - a.z));
}
export const LOOP_LENGTH = cumLen[worldPts.length];

const stopArcs = BUGGY_STOPS.map(stop => ({
  ...stop,
  arc: cumLen[stopIndices[stop.wpIndex]],
  ...stopPosition(cumLen[stopIndices[stop.wpIndex]])
}));

// Build time-distance schedule with smooth ease-in/ease-out around every stop.
const segments = [];
let totalCycleSec = 0;
for (let i = 0; i < stopArcs.length; i++) {
  const s0 = stopArcs[i];
  const s1 = stopArcs[(i + 1) % stopArcs.length];
  const dist = ((s1.arc - s0.arc) + LOOP_LENGTH) % LOOP_LENGTH;
  // Allow time to accelerate from rest and brake at the next stop.
  const travelSec = Math.max(6, dist / BUGGY_SPEED_MPS + 3);
  segments.push({
    fromIdx: i,
    toIdx: (i + 1) % stopArcs.length,
    startArc: s0.arc,
    dist,
    dwellStart: totalCycleSec,
    driveStart: totalCycleSec + BUGGY_DWELL_SEC,
    driveEnd: totalCycleSec + BUGGY_DWELL_SEC + travelSec
  });
  totalCycleSec += BUGGY_DWELL_SEC + travelSec;
}
export const BUGGY_CYCLE_SEC = totalCycleSec;
export const BUGGY_STOP_WORLD = stopArcs;
export const BUGGY_WORLD_POINTS = worldPts;

// Cosine speed ramps integrate to half the distance of cruising.
function travel(seconds, duration, dist) {
  const ramp=3, cruise=dist/(duration-ramp);
  const t=Math.min(seconds,duration-seconds);
  if(t>=ramp)return [cruise*(seconds-ramp/2),cruise];
  const phase=Math.PI*t/ramp;
  const offset=cruise*(t-ramp*Math.sin(phase)/Math.PI)/2;
  return [seconds<=ramp?offset:dist-offset,cruise*(1-Math.cos(phase))/2];
}

function position(rawArc) {
  const s = ((rawArc % LOOP_LENGTH) + LOOP_LENGTH) % LOOP_LENGTH;
  let lo = 0;
  let hi = worldPts.length - 1;
  while (lo < hi) {
    const mid = (lo + hi + 1) >> 1;
    if (cumLen[mid] <= s) lo = mid;
    else hi = mid - 1;
  }
  const a = worldPts[lo];
  const b = worldPts[(lo + 1) % worldPts.length];
  const segLen = Math.max(1e-4, cumLen[lo + 1] - cumLen[lo]);
  const t = Math.min(1, Math.max(0, (s - cumLen[lo]) / segLen));

  const x=a.x+(b.x-a.x)*t,z=a.z+(b.z-a.z)*t;
  return {x,z,y:campusHeight(x,z)??(a.y+(b.y-a.y)*t),arc:s};
}

function pointAtArc(arc) {
  const p=position(arc), a=position(arc-1.52), b=position(arc+1.52);
  const dx=b.x-a.x,dz=b.z-a.z;
  p.y=(a.y+2*p.y+b.y)/4;
  p.yaw=Math.atan2(dx,dz);
  p.pitch=Math.atan2(b.y-a.y,Math.hypot(dx,dz));
  return p;
}

/**
 * Sample buggy `index` (0..BUGGY_COUNT-1) at `timeSec` (epoch seconds).
 */
export function sampleBuggy(index, timeSec) {
  const offset = (index / BUGGY_COUNT) * BUGGY_CYCLE_SEC;
  const t = (((timeSec + offset) % BUGGY_CYCLE_SEC) + BUGGY_CYCLE_SEC) % BUGGY_CYCLE_SEC;
  let seg = segments[0];
  for (let i = 0; i < segments.length; i++) {
    if (t >= segments[i].dwellStart && t <= segments[i].driveEnd) { seg = segments[i]; break; }
  }
  const stop = stopArcs[seg.fromIdx];
  const nextStop = stopArcs[seg.toIdx];
  if (t < seg.driveStart) {
    const p = pointAtArc(seg.startArc);
    return {
      index,
      ...p,
      speedMps: 0,
      dwellLeft: Math.max(0, seg.driveStart - t),
      atStop: stop,
      nextStop,
      stopped: true
    };
  }
  const [offsetMetres,speedMps]=travel(t-seg.driveStart,seg.driveEnd-seg.driveStart,seg.dist);
  const p=pointAtArc(seg.startArc+offsetMetres);
  return {
    index,
    ...p,
    speedMps,
    dwellLeft: 0,
    atStop: null,
    nextStop,
    stopped: false
  };
}

/** Return nearest stop & ETAs across all active buggies. */
export function getBuggySchedule(timeSec) {
  return stopArcs.map((stop, stopIdx) => {
    let bestEta = Infinity;
    let bestBuggy = 0;
    for (let b = 0; b < BUGGY_COUNT; b++) {
      const offset = (b / BUGGY_COUNT) * BUGGY_CYCLE_SEC;
      const t = (((timeSec + offset) % BUGGY_CYCLE_SEC) + BUGGY_CYCLE_SEC) % BUGGY_CYCLE_SEC;
      const stopTime = segments[stopIdx].dwellStart;
      const eta = t >= stopTime && t < segments[stopIdx].driveStart ? 0 : ((stopTime - t) + BUGGY_CYCLE_SEC) % BUGGY_CYCLE_SEC;
      if (eta < bestEta) { bestEta = eta; bestBuggy = b; }
    }
    return { ...stop, etaSec: Math.ceil(bestEta), buggyIndex: bestBuggy };
  });
}

// Both servers and all viewers use the same seat transform, even between
// sparse input packets. Rotate the offsets with the vehicle on slopes.
function stopPosition(arc) {
  const {x,y,z,yaw}=pointAtArc(arc);
  return {wx:x,wy:y,wz:z,yaw};
}
export function passenger(b,slot) {
  const lateral=slot%2 ? .44 : -.44, row=.76-1.2*Math.floor(slot/2);
  const forward=row*Math.cos(b.pitch)-1.14*Math.sin(b.pitch);
  return {
    x:b.x+forward*Math.sin(b.yaw)+lateral*Math.cos(b.yaw),
    z:b.z+forward*Math.cos(b.yaw)-lateral*Math.sin(b.yaw),
    y:b.y+1.14*Math.cos(b.pitch)+row*Math.sin(b.pitch),yaw:b.yaw,
    seat:-1,dx:0,dz:0,vy:0
  };
}
export function updateRider(player,now) {
  if(player.buggyId>=0) Object.assign(player,passenger(sampleBuggy(player.buggyId,now/1000),player.buggySeat));
}
export function transit(player,action,now,peers) {
  if(typeof action!=='string')return false;
  const occupied=Array.from(peers).filter(p=>p!==player);
  if(/^board:[0-9]$/.test(action)){
    const id=Number(action.slice(6));
    if(id>=BUGGY_COUNT||player.buggyId>=0||player.seat>=0||player.vy)return false;
    const b=sampleBuggy(id,now/1000);
    if(!b.stopped||Math.hypot(player.x-b.x,player.z-b.z)>8)return false;
    const slot=[0,1,2,3,4,5].find(i=>!occupied.some(p=>p.buggyId===id&&p.buggySeat===i));
    if(slot===undefined)return false;
    Object.assign(player,passenger(b,slot),{buggyId:id,buggySeat:slot});
    return true;
  }
  const stop=action.startsWith('stop:')&&stopArcs.find(s=>s.id===action.slice(5));
  const b=stop?{x:stop.wx,y:stop.wy,z:stop.wz,yaw:stop.yaw}:
    action==='alight'&&player.buggyId>=0?sampleBuggy(player.buggyId,now/1000):null;
  if(!b)return false;
  // Spawn off the road, on a real surface. Avoid stacked arrivals.
  for(const d of [2.35,-2.35,3.45,-3.45,4.55,-4.55]){
    for(const along of [0,1.1,-1.1,2.2,-2.2,3.3,-3.3]){
      const x=b.x+Math.cos(b.yaw)*d+Math.sin(b.yaw)*along;
      const z=b.z-Math.sin(b.yaw)*d+Math.cos(b.yaw)*along;
      const y=height(x,z,b.y);
      if(y==null||Math.abs(y-b.y)>1.25||occupied.some(p=>Math.hypot(p.x-x,p.z-z)<.9))continue;
      Object.assign(player,{buggyId:-1,buggySeat:-1,seat:-1,x,y,z,dx:0,dz:0,vy:0,yaw:b.yaw});
      return true;
    }
  }
  return false;
}
