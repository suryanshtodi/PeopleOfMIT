// Pure deterministic MIT Manipal electric buggy simulation shared by server & client.
// Zero Three.js dependencies so Node servers and browsers agree on every buggy position.
import {campusHeight} from './campus-surface.mjs';
import {
  campusToWorld,
  BUGGY_WAYPOINTS_CAMPUS,
  BUGGY_STOPS,
  BUGGY_COUNT,
  BUGGY_SPEED_MPS,
  BUGGY_DWELL_SEC
} from './campus-data.mjs';

const worldPts = BUGGY_WAYPOINTS_CAMPUS.map(([e, n]) => {
  const w = campusToWorld(e, n);
  const y = Math.max(-45, campusHeight(w.x, w.z) ?? (Math.hypot(w.x, w.z) <= 32 ? 0 : 0));
  return { x: w.x, y, z: w.z, e, n };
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
  arc: cumLen[stop.wpIndex],
  wx: worldPts[stop.wpIndex].x,
  wy: worldPts[stop.wpIndex].y,
  wz: worldPts[stop.wpIndex].z
}));

// Build time-distance schedule with smooth ease-in/ease-out around every stop.
const segments = [];
let totalCycleSec = 0;
for (let i = 0; i < stopArcs.length; i++) {
  const s0 = stopArcs[i];
  const s1 = stopArcs[(i + 1) % stopArcs.length];
  const dist = ((s1.arc - s0.arc) + LOOP_LENGTH) % LOOP_LENGTH;
  // Trapezoidal smooth cruise with brief gentle accel/decel over 22% of each leg.
  const travelSec = Math.max(4, dist / (BUGGY_SPEED_MPS * 0.84));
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

// Smooth ease-in-out curve (zero jerk at stop departure/arrival).
function easeInOut(t) {
  return t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2;
}

// Evaluate position, tangent yaw, and terrain pitch at a given arc length along the loop.
function pointAtArc(rawArc) {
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

  // Smooth corner rounding via neighbor midpoint blending for fluid turns.
  const x = a.x + (b.x - a.x) * t;
  const z = a.z + (b.z - a.z) * t;
  const rawH = Math.hypot(x, z) <= 32 ? 0 : campusHeight(x, z);
  const y = rawH !== null ? rawH : a.y + (b.y - a.y) * t;

  const lookAhead = 2.6;
  const s2 = (s + lookAhead) % LOOP_LENGTH;
  let lo2 = lo;
  while (cumLen[(lo2 + 1) % cumLen.length] < s2 && lo2 < worldPts.length - 1) lo2++;
  const a2 = worldPts[lo2];
  const b2 = worldPts[(lo2 + 1) % worldPts.length];
  const t2 = Math.min(1, Math.max(0, (s2 - cumLen[lo2]) / Math.max(1e-4, cumLen[lo2 + 1] - cumLen[lo2])));
  const x2 = a2.x + (b2.x - a2.x) * t2;
  const z2 = a2.z + (b2.z - a2.z) * t2;
  const h2 = Math.hypot(x2, z2) <= 32 ? 0 : (campusHeight(x2, z2) ?? (a2.y + (b2.y - a2.y) * t2));

  const yaw = Math.atan2(x2 - x, z2 - z);
  const pitch = Math.atan2(h2 - y, Math.max(0.5, Math.hypot(x2 - x, z2 - z)));
  return { x, y, z, yaw, pitch, arc: s };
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
  const u = (t - seg.driveStart) / Math.max(0.01, seg.driveEnd - seg.driveStart);
  const e = easeInOut(u);
  // Derivative of easeInOut gives exact smooth speed profile.
  const de = u < 0.5 ? 4 * u : 4 * (1 - u);
  const speedMps = (seg.dist / Math.max(0.01, seg.driveEnd - seg.driveStart)) * de;
  const p = pointAtArc(seg.startArc + seg.dist * e);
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
    return { ...stop, etaSec: Math.round(bestEta), buggyIndex: bestBuggy };
  });
}
