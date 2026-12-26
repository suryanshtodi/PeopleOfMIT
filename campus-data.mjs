// Shared MIT Manipal campus directory, coordinate transforms, custom landmark
// colliders (Apoorva Mess, Om Xerox strip, Sports Park fixtures, Buggy stops),
// and the road-aligned electric Buggy route connecting Block 17, Block 16/FC2,
// Student Plaza, and AB3.
import {campusHeight,campusRotation} from './campus-surface.mjs';

const COS = Math.cos(campusRotation);
const SIN = Math.sin(campusRotation);

/** Convert campus (east, north) metres to game world (x, z) metres. */
export function campusToWorld(east, north) {
  return {
    x: COS * east - SIN * north,
    z: -SIN * east - COS * north
  };
}

/** Convert game world (x, z) metres back to campus (east, north) metres. */
export function worldToCampus(wx, wz) {
  return {
    east: COS * wx - SIN * wz,
    north: -(SIN * wx + COS * wz)
  };
}

// Palms along the academic drive and hostel approaches. Only plant on open terrain.
const avenues=[
  [-96,614,-53,644,7],[-107,596,-119,536,7],[-88,413,-92,310,10],
  [-69,282,-35,125,13],[-26,101,-15,62,5],[41,-19,80,-22,5],
  [99,-41,109,-96,6],[196,-188,257,-180,6],[309,-225,324,-274,6],
  [333,-151,356,-155,4],[89,86,113,14,8],[-148,123,-148,220,10]
];
export const palms=avenues.flatMap(([x,y,X,Y,n])=>Array.from({length:n},(_,i)=>({
  x:x+(X-x)*i/(n-1), y:y+(Y-y)*i/(n-1)
}))).filter(p=>{
  const w=campusToWorld(p.x,p.y);
  p.base=campusHeight(w.x,w.z);
  return p.base!=null;
});
export const CUSTOM_BUILDINGS = [
  ...[[-13.2,6.2],[-13.2,34.2],[-4.2,-35.5],[4.2,-35.5],[-4.2,-1.5],[4.2,-1.5]].map(([x,z])=>({
    x:-103+x,y:165-z,w:.22,d:.22,solid:true,kind:'post'
  })),
  // Slender sports fixtures.
  ...[[-28,-38],[28,-38],[-28,38],[28,38],[4.8,20],[24.2,20]].map(([x,z])=>({
    x:-103+x,y:165-z,w:.38,d:.38,solid:true,kind:'post'
  })),
  {x:-88.5,y:145,w:19.4,d:.12,solid:true,kind:'net'},
  // Student's Sports Park spectator stand & shaded pavilion (west side of park).
  {
    id: 'sports-bleachers',
    name: 'Sports Park Bleachers',
    x: -135,
    y: 165,
    w: 6.0,
    d: 36,
    h: 4.0,
    kind: 'sports',
    solid: true
  },
  {
    id: 'sports-pavilion',
    name: 'Sports Park Pavilion',
    x: -105,
    y: 212,
    w: 18,
    d: 7.5,
    h: 4.2,
    kind: 'sports',
    solid: true
  }
];

export const SPORTS_PARK_BOUNDS = {
  x: -103,
  y: 165,
  w: 60,
  d: 82
};

// Complete MIT Manipal map directory (every requested block, mess, AB, hub, sports park, and shop).
export const CAMPUS_LANDMARKS = [
  // Core Hubs & Sports
  { id: 'sp', name: 'Student Plaza (SP)', short: 'SP', cat: 'hub', x: 0, y: 0, desc: 'Circular heart of MIT Manipal. Chai, steps, and 92% talk of Malpe plans.' },
  { id: 'sports-park', name: "Student's Sports Park", short: 'Sports Park', cat: 'sports', x: -103, y: 165, desc: 'FIFA mini-turf football pitch, acrylic basketball & volleyball courts, bleachers, and floodlights.' },
  { id: 'om-xerox', name: 'Om Xerox & Shops', short: 'Om Xerox', cat: 'shop', x: -44.7, y: 486.75, desc: 'Notes and spiral binding by NLH, across from AB3 and AB4.' },
  { id: 'sp-canteen', name: 'SP Chai & Noodles', short: 'Canteen', cat: 'shop', x: -8.22, y: 22.6, desc: 'Arcade kiosk inside Student Plaza serving cutting chai, noodles, and monsoon umbrellas.' },

  // Academic Blocks
  { id: 'ab1', name: 'Academic Block 1 (AB1)', short: 'AB1', cat: 'academic', x: -46.0, y: 588.5, desc: 'Iconic main administrative & lecture block with the grand portico stairs.' },
  { id: 'ab2', name: 'Academic Block 2 (AB2)', short: 'AB2', cat: 'academic', x: 65.2, y: 577.9, desc: 'Six-floor engineering block next to AB1 and KEF.' },
  { id: 'ab3', name: 'Academic Block 3 (AB3)', short: 'AB3', cat: 'academic', x: -33.7, y: 444.5, desc: 'Core first-year lectures & labs. Buggy drop-off & Om Xerox right outside.' },
  { id: 'ab4', name: 'AB4 Innovation Centre', short: 'AB4', cat: 'academic', x: -68.9, y: 454.6, desc: 'Blue curved-glass innovation tower flanking AB3 and NLH.' },
  { id: 'ab5', name: 'Academic Block 5 (AB5)', short: 'AB5', cat: 'academic', x: 36.1, y: 699.0, desc: 'Massive north campus courtyard block — lifts always full at 7:58 AM.' },
  { id: 'nlh', name: 'New Lecture Hall (NLH)', short: 'NLH', cat: 'academic', x: -34.7, y: 511.5, desc: 'Theatre-style lecture halls right between AB1, AB3, and Central Library.' },
  { id: 'library', name: 'Central Library', short: 'Library', cat: 'academic', x: 1.5, y: 476.2, desc: 'Five-floor quiet study haven packed solid during end-sem weeks.' },

  // Messes & Food Courts
  { id: 'fc1', name: 'Food Court 1 (FC1)', short: 'FC1', cat: 'mess', x: 79.7, y: 25.4, desc: 'Book-shaped ribbed hall right east of SP. AC dining & ground-floor shops.' },
  { id: 'fc2', name: 'Food Court 2 (FC2)', short: 'FC2', cat: 'mess', x: 341.4, y: -193.0, desc: 'The Indian Kitchen & giant hostel mess hall serving Blocks 14–20.' },
  { id: 'adithya-mess', name: 'Adithya Mess', short: 'Adithya', cat: 'mess', x: 58.1, y: -80.9, desc: 'Tucked right between Blocks 5 & 6 — zero wet shoes during monsoons.' },
  { id: 'apoorva-mess', name: 'Apoorva Mess', short: 'Apoorva', cat: 'mess', x: 128.8, y: -125.5, desc: 'Near Block 8 on the downhill route towards Blocks 14 and 15.' },
  { id: 'annapoorna', name: 'Annapoorna Mess', short: 'Annapoorna', cat: 'mess', x: 209.6, y: -425.5, desc: 'Classic campus mess serving the 9th Block / south-east hostel cluster.' },
  { id: 'sindhi-mess', name: 'Sindhi Mess', short: 'Sindhi', cat: 'mess', x: 140.1, y: -19.7, desc: 'Small residential mess east of 5th Block and FC1.' },

  {id:'ananya',name:'Ananya Mess',short:'Ananya',cat:'mess',x:13,y:222,desc:'Between Blocks 1 and 2.'},
  {id:'ashraya',name:'Ashraya Mess',short:'Ashraya',cat:'mess',x:47,y:104,desc:'East of the lane between Blocks 3 and 4.'},
  {id:'cafe',name:'Campus Café',short:'Café',cat:'shop',x:-11,y:491,desc:'Coffee stop between NLH and the library, on the way to AB1.'},
  {id:'classic',name:'Classic Xerox',short:'Classic',cat:'shop',x:-57.3,y:482.5,desc:'West end of the print shops facing AB4.'},
  {id:'maggi',name:'Maggi Stall',short:'Maggi',cat:'shop',x:-51,y:484.6,desc:'Between Classic and Om Xerox, behind AB3.'},

  // Hostel Blocks (1–7, 9, 10, 13–22)
  { id: 'b1', name: 'Block 1', short: 'B1', cat: 'hostel', x: -19.5, y: 247.1, desc: 'Fresher girls hostel along the academic avenue.' },
  { id: 'b2', name: 'Block 2', short: 'B2', cat: 'hostel', x: -4.8, y: 186.4, desc: 'Girls hostel opposite the Student’s Sports Park.' },
  { id: 'b3', name: 'Block 3', short: 'B3', cat: 'hostel', x: 7.4, y: 127.6, desc: 'Senior girls hostel close to Student Plaza.' },
  { id: 'b4', name: 'Block 4', short: 'B4', cat: 'hostel', x: 20.5, y: 67.2, desc: 'Closest girls block right beside Gate 2 & SP.' },
  { id: 'b5', name: 'Block 5', short: 'B5', cat: 'hostel', x: 49.0, y: -53.1, desc: 'Fresher boys block steps away from FC1 & Adithya Mess.' },
  { id: 'b6', name: 'Block 6', short: 'B6', cat: 'hostel', x: 61.1, y: -108.6, desc: 'Prime boys block sharing Adithya Mess right downstairs.' },
  { id: 'b7', name: 'Block 7', short: 'B7', cat: 'hostel', x: 60.6, y: -169.3, desc: 'Central boys block near Block 6 and Block 21.' },
  {id:'b8',name:'Block 8',short:'B8',cat:'hostel',x:149.6,y:-136,desc:'Alongside Apoorva Mess.'},
  {id:'b9', name: 'Block 9', short: 'B9', cat: 'hostel', x: 208.9, y: -345.7, desc: 'Courtyard senior boys block north of Annapoorna Mess.' },
  { id: 'b10', name: 'Block 10', short: 'B10', cat: 'hostel', x: 139.7, y: -595.5, desc: 'Large twin-courtyard senior boys block in the south.' },
  {id:'b11',name:'Block 11',short:'B11',cat:'hostel',x:-93.9,y:-474.6,desc:'West of the southern playing fields.'},
  {id:'b12',name:'Block 12',short:'B12',cat:'hostel',x:-177.7,y:-441.4,desc:'West of Block 11.'},
  {id:'b13', name: 'Block 13', short: 'B13', cat: 'hostel', x: 65.4, y: 192.6, desc: 'Senior girls hostel east of Block 2.' },
  { id: 'b14', name: 'Block 14', short: 'B14', cat: 'hostel', x: 234.7, y: -231.2, desc: '12-storey twin-wing tower facing the FC2 valley.' },
  { id: 'b15', name: 'Block 15', short: 'B15', cat: 'hostel', x: 275.6, y: -222.6, desc: '12-storey tower right next to 14th Block and FC2.' },
  { id: 'b16', name: 'Block 16', short: 'B16', cat: 'hostel', x: 351.3, y: -130.9, desc: 'Iconic 12-storey fresher tower. Catch the buggy right outside!' },
  { id: 'b17', name: 'Block 17', short: 'B17', cat: 'hostel', x: 380.6, y: -243.2, desc: 'Start of the morning Temple Run climb — buggy terminal outside!' },
  { id: 'b18', name: 'Block 18', short: 'B18', cat: 'hostel', x: 365.5, y: -22.6, desc: 'Senior hostel block at the east ridge beyond Block 16.' },
  { id: 'b19', name: 'Block 19', short: 'B19', cat: 'hostel', x: 393.0, y: -120.0, desc: 'Multi-storey hostel directly east of 16th Block.' },
  { id: 'b20', name: 'Block 20', short: 'B20', cat: 'hostel', x: 421.1, y: -237.4, desc: 'Easternmost hostel perched beside 17th Block.' },
  { id: 'b21', name: 'Block 21', short: 'B21', cat: 'hostel', x: 12.0, y: -207.0, desc: 'Twin north & south modern hostel blocks.' },
  { id: 'b22', name: 'Block 22', short: 'B22', cat: 'hostel', x: -1.7, y: -103.8, desc: 'Modern block just south of Student Plaza.' }
];

// Centreline in metres. Offset both lanes from the same path, then join
// them around a short turning circle at each terminus.
const road = [
  [366,-176],[372,-202],[365,-242],[348,-289],[334,-296],[319,-296],
  [308,-286],[298,-230],[278,-177],[254,-166],[222,-171],[181,-172],
  [141,-157],[132,-136],[120,-138],[105,-133],[100,-90],[91,-40],[81,-13],
  [56,-13],[36,-8],[35,8],[25,26],[2,36],[-18,106],[-30,160],
  [-45,224],[-62,286],[-73,326],[-75,380],[-64,404]
];
function lane(i, side) {
  const [x,y]=road[i], a=road[Math.max(i-1,0)], b=road[Math.min(i+1,road.length-1)];
  const dx=b[0]-a[0], dy=b[1]-a[1];
  const d=side*(i===0||i===road.length-1?4.6:1.65)/Math.hypot(dx,dy);
  return [x+dy*d,y-dx*d];
}
const outbound=road.map((_,i)=>lane(i,1));
const inbound=road.map((_,i)=>lane(i,-1)).reverse();
export const BUGGY_WAYPOINTS_CAMPUS = [
  [366,-171], ...outbound, [-62,408.5], ...inbound
];
function stop(id,name,sub,wpIndex){
  const [x,y]=BUGGY_WAYPOINTS_CAMPUS[wpIndex];
  return {id,name,sub,x,y,wpIndex};
}
export const BUGGY_STOPS = [
  stop('block16','Block 16 / FC2','B16, B19 & Food Court 2',0),
  stop('block17','Block 17','B17 & B20',3),
  stop('adithya','Adithya Mess','Blocks 5, 6, 7 & Apoorva',17),
  stop('sp','Student Plaza','Gate 2 & Food Court 1',24),
  stop('sports','Sports Park','Courts & Blocks 1-3',26),
  stop('ab3','AB3 / Om Xerox','AB3, AB4 & NLH',road.length+1),
  stop('return','SP southbound','To Adithya & Block 16',2*road.length+1-23)
];
export const BUGGY_COUNT = 4;
export const BUGGY_SPEED_MPS = 13;
export const BUGGY_DWELL_SEC = 7;

const trunks=new Map();
for(const p of palms){
  const cell=Math.floor(p.x/10)+Math.floor(p.y/10)*128;
  for(const shift of [-129,-128,-127,-1,0,1,127,128,129]){
    if(!trunks.has(cell+shift))trunks.set(cell+shift,[]);
    trunks.get(cell+shift).push(p);
  }
}

/** Check if campus point (cx, cy) collides with any custom building pad. */
export function hitCustomBuilding(cx, cy, pad = 0.45) {
  const nearby=trunks.get(Math.floor(cx/10)+Math.floor(cy/10)*128);
  if(nearby)for(const p of nearby)if((cx-p.x)**2+(cy-p.y)**2<(.18+pad)**2)return p;
  for (const b of CUSTOM_BUILDINGS) {
    if (!b.solid) continue;
    if (Math.abs(cx - b.x) <= b.w * 0.5 + pad && Math.abs(cy - b.y) <= b.d * 0.5 + pad) {
      return b;
    }
  }
  return null;
}

/** Check if world (wx, wz) collides with any custom building pad. */
export function hitCustomBuildingWorld(wx, wz, pad = 0.45) {
  const { east, north } = worldToCampus(wx, wz);
  return hitCustomBuilding(east, north, pad);
}

/** Nearest named campus landmark label for HUD context. */
export function nearestLandmark(wx, wz, maxDist = 60) {
  if (Math.hypot(wx, wz) <= 30) return CAMPUS_LANDMARKS[0];
  const { east, north } = worldToCampus(wx, wz);
  let best = null;
  let bestD = maxDist;
  for (const lm of CAMPUS_LANDMARKS) {
    const d = Math.hypot(east - lm.x, north - lm.y);
    if (d < bestD) { bestD = d; best = { ...lm, distance: Math.round(d) }; }
  }
  return best;
}
