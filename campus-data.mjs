// Shared MIT Manipal campus directory, coordinate transforms, custom landmark
// colliders (Apoorva Mess, Om Xerox strip, Sports Park fixtures, Buggy stops),
// and the road-aligned electric Buggy route connecting Block 17, Block 16/FC2,
// Student Plaza, and AB3.
import {campusRotation} from './campus-surface.mjs';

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

export const CUSTOM_BUILDINGS = [
  // Apoorva Mess right east of Block 13 (authentic real-life campus location).
  {
    id: 'apoorva-mess',
    name: 'Apoorva Mess',
    x: 113,
    y: 162,
    w: 21,
    d: 16,
    h: 5.4,
    kind: 'mess',
    solid: true
  },
  // Om Xerox & adjacent campus shops west of AB3 / AB4 Innovation Centre.
  {
    id: 'om-xerox',
    name: 'Om Xerox & Shops',
    x: -101,
    y: 451,
    w: 9.5,
    d: 32,
    h: 4.3,
    kind: 'shops',
    solid: true
  },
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
  { id: 'om-xerox', name: 'Om Xerox & Shops', short: 'Om Xerox', cat: 'shop', x: -94, y: 451, desc: 'Run by legend Om Xerox Akka. Notes, PYQs, spiral binding, stationery, juice & Amul parlour right beside AB3.' },
  { id: 'sp-canteen', name: 'SP Chai & Noodles', short: 'Canteen', cat: 'shop', x: -16, y: 15, desc: 'Arcade kiosk inside Student Plaza serving cutting chai, noodles, and monsoon umbrellas.' },

  // Academic Blocks
  { id: 'ab1', name: 'Academic Block 1 (AB1)', short: 'AB1', cat: 'academic', x: -45.3, y: 576.8, desc: 'Iconic main administrative & lecture block with the grand portico stairs.' },
  { id: 'ab2', name: 'Academic Block 2 (AB2)', short: 'AB2', cat: 'academic', x: 56.2, y: 582.7, desc: 'Six-floor engineering block next to AB1 and KEF.' },
  { id: 'ab3', name: 'Academic Block 3 (AB3)', short: 'AB3', cat: 'academic', x: -37.4, y: 449.3, desc: 'Core first-year lectures & labs. Buggy drop-off & Om Xerox right outside.' },
  { id: 'ab4', name: 'AB4 Innovation Centre', short: 'AB4', cat: 'academic', x: -67.0, y: 460.6, desc: 'Blue curved-glass innovation tower flanking AB3 and NLH.' },
  { id: 'ab5', name: 'Academic Block 5 (AB5)', short: 'AB5', cat: 'academic', x: 35.1, y: 703.2, desc: 'Massive north campus courtyard block — lifts always full at 7:58 AM.' },
  { id: 'nlh', name: 'New Lecture Hall (NLH)', short: 'NLH', cat: 'academic', x: -34.5, y: 516.9, desc: 'Theatre-style lecture halls right between AB1, AB3, and Central Library.' },
  { id: 'library', name: 'Central Library', short: 'Library', cat: 'academic', x: 7.4, y: 478.9, desc: 'Five-floor quiet study haven packed solid during end-sem weeks.' },

  // Messes & Food Courts
  { id: 'fc1', name: 'Food Court 1 (FC1)', short: 'FC1', cat: 'mess', x: 79.7, y: 25.4, desc: 'Book-shaped ribbed hall right east of SP. AC dining & ground-floor shops.' },
  { id: 'fc2', name: 'Food Court 2 (FC2)', short: 'FC2', cat: 'mess', x: 338.8, y: -194.0, desc: 'The Indian Kitchen & giant hostel mess hall serving Blocks 14–20.' },
  { id: 'adithya-mess', name: 'Adithya Mess', short: 'Adithya', cat: 'mess', x: 58.1, y: -80.9, desc: 'Tucked right between Blocks 5 & 6 — zero wet shoes during monsoons.' },
  { id: 'apoorva-mess', name: 'Apoorva Mess', short: 'Apoorva', cat: 'mess', x: 113, y: 162, desc: 'Popular Block 13 hangout mess known for rolls, shakes & match screenings.' },
  { id: 'annapoorna', name: 'Annapoorna Mess', short: 'Annapoorna', cat: 'mess', x: 209.6, y: -425.5, desc: 'Classic campus mess serving the 9th Block / south-east hostel cluster.' },
  { id: 'sindhi-mess', name: 'Sindhi Mess', short: 'Sindhi', cat: 'mess', x: 140.1, y: -19.7, desc: 'Small residential mess east of 5th Block and FC1.' },

  // Hostel Blocks (1–7, 9, 10, 13–22)
  { id: 'b1', name: 'Block 1', short: 'B1', cat: 'hostel', x: -19.5, y: 247.1, desc: 'Fresher girls hostel along the academic avenue.' },
  { id: 'b2', name: 'Block 2', short: 'B2', cat: 'hostel', x: -4.8, y: 186.4, desc: 'Girls hostel opposite the Student’s Sports Park.' },
  { id: 'b3', name: 'Block 3', short: 'B3', cat: 'hostel', x: 7.4, y: 127.6, desc: 'Senior girls hostel close to Student Plaza.' },
  { id: 'b4', name: 'Block 4', short: 'B4', cat: 'hostel', x: 20.5, y: 67.2, desc: 'Closest girls block right beside Gate 2 & SP.' },
  { id: 'b5', name: 'Block 5', short: 'B5', cat: 'hostel', x: 60.4, y: -55.0, desc: 'Fresher boys block steps away from FC1 & Adithya Mess.' },
  { id: 'b6', name: 'Block 6', short: 'B6', cat: 'hostel', x: 64.8, y: -98.0, desc: 'Prime boys block sharing Adithya Mess right downstairs.' },
  { id: 'b7', name: 'Block 7', short: 'B7', cat: 'hostel', x: 60.6, y: -169.3, desc: 'Central boys block near Block 6 and Block 21.' },
  { id: 'b9', name: 'Block 9', short: 'B9', cat: 'hostel', x: 208.9, y: -345.7, desc: 'Courtyard senior boys block north of Annapoorna Mess.' },
  { id: 'b10', name: 'Block 10', short: 'B10', cat: 'hostel', x: 140.5, y: -601.2, desc: 'Large twin-courtyard senior boys block in the south.' },
  { id: 'b13', name: 'Block 13', short: 'B13', cat: 'hostel', x: 65.4, y: 192.6, desc: 'Senior girls hostel right beside Apoorva Mess.' },
  { id: 'b14', name: 'Block 14', short: 'B14', cat: 'hostel', x: 232.9, y: -230.8, desc: '12-storey twin-wing tower facing the FC2 valley.' },
  { id: 'b15', name: 'Block 15', short: 'B15', cat: 'hostel', x: 273.8, y: -222.2, desc: '12-storey tower right next to 14th Block and FC2.' },
  { id: 'b16', name: 'Block 16', short: 'B16', cat: 'hostel', x: 354.8, y: -135.9, desc: 'Iconic 12-storey fresher tower. Catch the buggy right outside!' },
  { id: 'b17', name: 'Block 17', short: 'B17', cat: 'hostel', x: 379.3, y: -241.9, desc: 'Start of the morning Temple Run climb — buggy terminal outside!' },
  { id: 'b18', name: 'Block 18', short: 'B18', cat: 'hostel', x: 365.2, y: -23.0, desc: 'Senior hostel block at the east ridge beyond Block 16.' },
  { id: 'b19', name: 'Block 19', short: 'B19', cat: 'hostel', x: 392.8, y: -119.6, desc: 'Multi-storey hostel directly east of 16th Block.' },
  { id: 'b20', name: 'Block 20', short: 'B20', cat: 'hostel', x: 421.1, y: -236.6, desc: 'Easternmost hostel perched beside 17th Block.' },
  { id: 'b21', name: 'Block 21', short: 'B21', cat: 'hostel', x: 12.0, y: -207.0, desc: 'Twin north & south modern hostel blocks.' },
  { id: 'b22', name: 'Block 22', short: 'B22', cat: 'hostel', x: -5.3, y: -106.8, desc: 'Modern block just south of Student Plaza.' }
];

// Buggy stops matching real-life MIT Manipal shuttle stands: Block 17 -> Block 16/FC2 -> SP -> AB3.
export const BUGGY_STOPS = [
  { id: 'block17', name: 'Block 17', sub: 'B17 & B20 terminal', x: 366, y: -242, wpIndex: 0 },
  { id: 'block16', name: 'Block 16 / FC2', sub: 'B16, B19 & Food Court 2', x: 366, y: -176, wpIndex: 2 },
  { id: 'sp', name: 'Student Plaza', sub: 'SP · Gate 2 · FC1', x: 2, y: 36, wpIndex: 23 },
  { id: 'ab3', name: 'AB3 / Om Xerox', sub: 'AB3, AB4, NLH & Xerox', x: -64, y: 400, wpIndex: 30 }
];

// Continuous closed polyline following actual 6m paved roads in campus/site.json.
export const BUGGY_WAYPOINTS_CAMPUS = [
  [366, -242], // 0  STOP: Block 17
  [372, -202], // 1
  [366, -176], // 2  STOP: Block 16 / FC2
  [372, -202], // 3  east road between FC2 & B17
  [366, -248], // 4
  [348, -289], // 5
  [334, -296], // 6
  [319, -296], // 7
  [308, -286], // 8
  [298, -230], // 9
  [278, -177], // 10
  [254, -166], // 11
  [222, -171], // 12
  [181, -174], // 13
  [144, -157], // 14
  [130, -137], // 15 exact R6[25] corner clearing Annex
  [105, -132], // 16
  [100, -90],  // 17 past Block 6 / Adithya Mess
  [90, -40],   // 18 past Block 5
  [80, -10],   // 19 past FC1
  [35, -8],    // 20 SP east ring road
  [34, 8],     // 21 SP outer ring road NE
  [24, 26],    // 22 SP outer ring road N
  [2, 36],     // 23 STOP: Student Plaza (north Gate 2)
  [-18, 106],  // 22 past Block 3
  [-30, 160],  // 23 past Block 2 & Sports Park
  [-45, 224],  // 24 past Block 1
  [-62, 286],  // 25
  [-70, 326],  // 26 past Chemical Block
  [-71, 386],  // 27
  [-64, 400],  // 28 STOP: AB3 & Om Xerox
  [-102, 380], // 29 loop return via main avenue
  [-70, 303],  // 30
  [-56, 270],  // 31
  [-42, 211],  // 32
  [-27, 149],  // 33
  [-18, 106],  // 34
  [2, 36],     // 37 back past Student Plaza
  [24, 26],    // 38 SP outer ring road N
  [34, 8],     // 39 SP outer ring road NE
  [35, -4],    // 40
  [80, -10],   // 38
  [90, -40],   // 39
  [100, -90],  // 40
  [105, -132], // 41
  [130, -137], // 42
  [144, -157], // 43
  [181, -174], // 44
  [222, -171], // 45
  [254, -166], // 46
  [278, -177], // 47
  [298, -230], // 48
  [308, -286], // 49
  [319, -296], // 50
  [334, -296], // 51
  [348, -289], // 52
  [364, -260]  // 53 back into Block 17
];

export const BUGGY_COUNT = 3;
export const BUGGY_SPEED_MPS = 22; // ~79 km/h feel across campus so rides are super smooth & fast
export const BUGGY_DWELL_SEC = 3.5;

/** Check if campus point (cx, cy) collides with any custom building pad. */
export function hitCustomBuilding(cx, cy, pad = 0.45) {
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
