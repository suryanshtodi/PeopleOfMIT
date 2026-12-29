// Campus buggies on a timetable: a pure function of time, so servers and clients agree without messages.
import {campus} from './physics.mjs';
import {lanes, stopIndices, BUGGY_STOPS} from './drive.mjs';
export {BUGGY_STOPS};
export const BUGGY_COUNT = 4, BUGGY_SPEED_MPS = 11, BUGGY_DWELL_SEC = 9, BUGGY_SEATS = 6;
export const BOARD_REACH = 8;

const points = lanes.map(([e, n]) => ({x: e, z: -n}));
const along = [0];
points.forEach((a, i) => { const b = points[(i + 1) % points.length]; along.push(along[i] + Math.hypot(b.x - a.x, b.z - a.z)); });
export const LOOP_LENGTH = along[points.length];
/** Road level. Heights wait for the first question, because building the collision world at import would slow a Worker start. */
const level = (x, z) => campus().terrain(x, z) ?? 0;
export const BUGGY_WORLD_POINTS = points;

function position(raw) {
  const s = (raw % LOOP_LENGTH + LOOP_LENGTH) % LOOP_LENGTH;
  let lo = 0, hi = points.length - 1;
  while (lo < hi) { const mid = lo + hi + 1 >> 1; if (along[mid] <= s) lo = mid; else hi = mid - 1; }
  const a = points[lo], b = points[(lo + 1) % points.length], t = Math.min(1, (s - along[lo]) / Math.max(1e-4, along[lo + 1] - along[lo]));
  return {x: a.x + (b.x - a.x) * t, z: a.z + (b.z - a.z) * t};
}
/** Pose of a vehicle whose middle is `arc` metres along the route, standing on both axles. */
function pose(arc) {
  const p = position(arc), a = position(arc - 1.25), b = position(arc + 1.25);
  const ya = level(a.x, a.z), yb = level(b.x, b.z), dx = b.x - a.x, dz = b.z - a.z;
  return {x: p.x, y: (ya + yb) / 2, z: p.z, yaw: Math.atan2(dx, dz), pitch: Math.atan2(yb - ya, Math.hypot(dx, dz))};
}

export const BUGGY_STOP_WORLD = BUGGY_STOPS.map(stop => {
  const arc = along[stopIndices[stop.wpIndex]], p = position(arc), a = position(arc - 1.25), b = position(arc + 1.25);
  return {...stop, arc, wx: p.x, wz: p.z, yaw: Math.atan2(b.x - a.x, b.z - a.z), get wy() { return level(p.x, p.z); }};
});

const legs = [];
let cycle = 0;
BUGGY_STOP_WORLD.forEach((a, i) => {
  const dist = (BUGGY_STOP_WORLD[(i + 1) % BUGGY_STOP_WORLD.length].arc - a.arc + LOOP_LENGTH) % LOOP_LENGTH;
  const start = cycle + BUGGY_DWELL_SEC, end = start + Math.max(6, dist / BUGGY_SPEED_MPS + 3);
  legs.push({arc: a.arc, dist, dwell: cycle, start, end});
  cycle = end;
});
export const BUGGY_CYCLE_SEC = cycle;

// Cosine ramps of three seconds at both ends of a leg. Returns distance and speed.
function travel(t, duration, dist) {
  const ramp = 3, cruise = dist / (duration - ramp), k = Math.min(t, duration - t);
  if (k >= ramp) return [cruise * (t - ramp / 2), cruise];
  const phase = Math.PI * k / ramp, d = cruise * (k - ramp * Math.sin(phase) / Math.PI) / 2;
  return [t <= ramp ? d : dist - d, cruise * (1 - Math.cos(phase)) / 2];
}
const clock = (index, sec) => ((sec + index / BUGGY_COUNT * cycle) % cycle + cycle) % cycle;

/** Buggy `index` at `timeSec` (epoch seconds): {x, y, z, yaw, pitch, speedMps, stopped, dwellLeft, atStop, nextStop}. */
export function sampleBuggy(index, timeSec) {
  const t = clock(index, timeSec);
  let i = legs.findIndex(l => t < l.end);
  if (i < 0) i = 0;
  const l = legs[i], nextStop = BUGGY_STOP_WORLD[(i + 1) % legs.length];
  if (t < l.start) return {index, ...pose(l.arc), arc: l.arc, speedMps: 0, dwellLeft: l.start - t, atStop: BUGGY_STOP_WORLD[i], nextStop, stopped: true};
  const [d, speedMps] = travel(t - l.start, l.end - l.start, l.dist);
  return {index, ...pose(l.arc + d), arc: l.arc + d, speedMps, dwellLeft: 0, atStop: null, nextStop, stopped: false};
}

/** Every stop with the seconds until its next buggy (0 while one is waiting). */
export function getBuggySchedule(timeSec) {
  return BUGGY_STOP_WORLD.map((stop, i) => {
    let etaSec = Infinity, buggyIndex = 0;
    for (let b = 0; b < BUGGY_COUNT; b++) {
      const t = clock(b, timeSec), l = legs[i], eta = t >= l.dwell && t < l.start ? 0 : (l.dwell - t + cycle) % cycle;
      if (eta < etaSec) { etaSec = eta; buggyIndex = b; }
    }
    return {...stop, etaSec: Math.ceil(etaSec), buggyIndex};
  });
}

/** Seat transform of a passenger: three rows of two, first row in front. y is the seat surface. */
export function passenger(b, slot) {
  const side = slot % 2 ? .44 : -.44, row = .76 - 1.2 * Math.floor(slot / 2), up = .78;
  const f = row * Math.cos(b.pitch) - up * Math.sin(b.pitch);
  return {x: b.x + f * Math.sin(b.yaw) + side * Math.cos(b.yaw), z: b.z + f * Math.cos(b.yaw) - side * Math.sin(b.yaw),
    y: b.y + up * Math.cos(b.pitch) + row * Math.sin(b.pitch), yaw: b.yaw};
}

/** Free standing place beside a vehicle or stop, off the road if there is room. */
function beside(b, y, taken) {
  const world = campus();
  for (const d of [3.35, 4.45, 2.25, -3.35, -4.45, -2.25]) for (const a of [0, 1.1, -1.1, 2.2, -2.2, 3.3, -3.3]) {
    const x = b.x + Math.cos(b.yaw) * d + Math.sin(b.yaw) * a, z = b.z - Math.sin(b.yaw) * d + Math.cos(b.yaw) * a, h = world.height(x, z, y);
    if (h !== null && Math.abs(h - y) <= 1.25 && !taken(x, z)) return {x, y: h, z};
  }
  return null;
}

/** board:<buggy>, alight, stop:<id>. Changes the player and returns true, or leaves it alone. */
export function transit(player, action, now, peers) {
  const taken = (x, z) => peers.some(p => p !== player && Math.hypot(p.x - x, p.z - z) < .9);
  const stand = (spot, yaw) => Object.assign(player, spot, {mode: 'walk', buggyId: -1, buggySeat: -1, spot: '', vx: 0, vy: 0, vz: 0, air: false, yaw});
  if (/^board:\d$/.test(action)) {
    const id = Number(action.slice(6));
    if (id >= BUGGY_COUNT || player.mode !== 'walk' || player.air) return false;
    const b = sampleBuggy(id, now / 1000);
    if (!b.stopped || Math.hypot(player.x - b.x, player.z - b.z) > BOARD_REACH || Math.abs(player.y - b.y) > 2.5) return false;
    for (let slot = 0; slot < BUGGY_SEATS; slot++) if (!peers.some(p => p !== player && p.buggyId === id && p.buggySeat === slot)) {
      Object.assign(player, passenger(b, slot), {mode: 'ride', buggyId: id, buggySeat: slot, vx: 0, vy: 0, vz: 0, air: false});
      return true;
    }
    return false;
  }
  if (action === 'alight' && player.mode === 'ride') {
    const b = sampleBuggy(player.buggyId, now / 1000), spot = beside(b, b.y, taken);
    return spot ? !!stand(spot, b.yaw) : false;
  }
  if (action.startsWith('stop:') && player.mode !== 'drive') {
    const s = BUGGY_STOP_WORLD.find(q => q.id === action.slice(5)), spot = s && beside({x: s.wx, z: s.wz, yaw: s.yaw}, s.wy, taken);
    return spot ? !!stand(spot, s.yaw) : false;
  }
  return false;
}
/** Keep a passenger on the moving vehicle. */
export function updateRider(player, now) {
  if (player.mode === 'ride') Object.assign(player, passenger(sampleBuggy(player.buggyId, now / 1000), player.buggySeat));
}
