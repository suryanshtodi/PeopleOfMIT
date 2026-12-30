// One movement step for the local server, the Durable Object and client prediction.
// Time advances in fixed ticks. A player's input is a list of runs [ticks, direction, flags], so the server
// replays exactly the ticks the client already showed, and both end up in the same place.
import {HEIGHT, STEP, TERRAIN} from './collision.mjs';

export const TICK = .02, TICK_MS = 20;
export const WALK = 3.8, SPRINT = 7.2, CYCLE = 9, JUMP = 5.4, GRAVITY = 18;
/** Ticks after walking off a ledge in which a jump still counts. */
const GRACE = 6;
export const F_SPRINT = 1, F_JUMP = 2;              // bits 2 to 4 hold the stick: 0 full, 1 to 7 eighths; bits 5 to 7 take sixty-fourths off
const DIRS = 1024, TURN = Math.PI * 2;
const SIN = Float64Array.from({length: DIRS}, (_, i) => Math.sin(i / DIRS * TURN));
const COS = Float64Array.from({length: DIRS}, (_, i) => Math.cos(i / DIRS * TURN));

/** speed: normal and sprint. Vehicles steer: they keep a heading and turn it at `turn` rad/s, less at speed. */
export const MODES = {
  walk: {speed: [WALK, SPRINT], accel: 34, stop: 42, air: 11, jump: true},
  cycle: {speed: [6, CYCLE], accel: 4.5, stop: 4, brake: 10, turn: [3.2, 1.45]},
  drive: {speed: [11, 11]}                            // a buggy at the wheel, see drive() below
};
/** Running late: a mission may lend this factor on foot for a counted number of ticks. */
export const RUSH = 1.5;

/** Steering (-1 left, 1 right) and pedals (-1 brake or reverse, 1 full power) as the direction number of `drive`. */
export function driveCode(steer, pedal) {
  const c = v => Math.max(-1, Math.min(1, v));
  return Math.round((c(steer) + 1) * 16) + 33 * Math.round((c(pedal) + 1) * 15);
}

/** Movement of a stick or keys in world axes as [direction, flags]. Direction -1 means no input. fine: sixty-fourths instead of eighths. */
export function quantise(x, z, sprint = false, jump = false, fine = false) {
  const m = Math.hypot(x, z), f = (sprint ? F_SPRINT : 0) | (jump ? F_JUMP : 0);
  if (m < .08) return [-1, jump ? F_JUMP : 0];
  const eighths = Math.min(8, Math.max(1, Math.round(m * 8)));
  const n = Math.min(64, Math.max(1, Math.round(m * 64))), up = Math.ceil(n / 8), dir = Math.round(Math.atan2(x, z) / TURN * DIRS) & DIRS - 1;
  return fine ? [dir, f | (up & 7) << 2 | up * 8 - n << 5] : [dir, f | (eighths & 7) << 2];
}
export const validRun = r => Array.isArray(r) && r.length === 3 && Number.isInteger(r[0]) && r[0] > 0 && r[0] <= 250 &&
  Number.isInteger(r[1]) && r[1] >= -1 && r[1] < DIRS && Number.isInteger(r[2]) && r[2] >= 0 && r[2] < 256;

export const newState = (x = 0, y = 0, z = 0, yaw = 0) => ({x, y, z, vx: 0, vy: 0, vz: 0, yaw, air: false, grace: 0, rush: 0, steer: 0, mode: 'walk'});
export const copyState = (a, b) => {
  b.x = a.x; b.y = a.y; b.z = a.z; b.vx = a.vx; b.vy = a.vy; b.vz = a.vz; b.yaw = a.yaw; b.air = a.air; b.grace = a.grace ?? 0; b.rush = a.rush ?? 0; b.steer = a.steer ?? 0; b.mode = a.mode;
  return b;
};
/** Still moving on its own: falling, braking or rolling. The client keeps sending ticks until this is false. */
export const active = s => s.air || s.vx !== 0 || s.vz !== 0;

const wrap = a => a - TURN * Math.floor((a + Math.PI) / TURN);
const out = {x: 0, z: 0};

/**
 * Advance s by one tick. peers: {x, y, z}[] of other bodies, which push softly and never block.
 * Returns the impact speed when the player lands in this tick, minus the speed when a buggy hits something, otherwise 0.
 */
export function step(s, dir, flags, world, peers = null) {
  const m = MODES[s.mode];
  if (!m) return 0;                                  // seated or riding
  if (world.support(s.x, s.z, s.y) === world.NONE) rescue(s, world);
  if (s.mode === 'drive') return drive(s, dir, world);
  const stick = ((flags >> 2 & 7) / 8 || 1) - (flags >> 5) / 64, top = m.speed[flags & F_SPRINT] * stick * (s.rush > 0 && s.mode === 'walk' ? RUSH : 1);
  if (s.rush > 0) s.rush--;
  if (m.turn) steer(s, m, dir, top); else {
    const tx = dir < 0 ? 0 : SIN[dir] * top, tz = dir < 0 ? 0 : COS[dir] * top;
    const change = (s.air ? m.air : dir < 0 ? m.stop : m.accel) * TICK;
    const dx = tx - s.vx, dz = tz - s.vz, d = Math.sqrt(dx * dx + dz * dz);
    if (d <= change) { s.vx = tx; s.vz = tz; } else if (!s.air || dir >= 0) { s.vx += dx / d * change; s.vz += dz / d * change; }
    if (dir >= 0) s.yaw = wrap(dir / DIRS * TURN);
    if (flags & F_JUMP && m.jump && (!s.air || s.grace > 0)) { s.air = true; s.vy = JUMP; s.grace = 0; }
  }
  let mx = s.vx * TICK, mz = s.vz * TICK;
  if (peers) for (let i = 0; i < peers.length; i++) {
    const p = peers[i], dy = p.y - s.y;
    let dx = s.x - p.x, dz = s.z - p.z, d = dx * dx + dz * dz;
    if (d > .49 || dy > 1.4 || dy < -1.4) continue;
    d = Math.sqrt(d);
    if (d < 1e-4) { dx = 1; dz = 0; d = 1; }
    dx /= d; dz /= d;
    // Pushing through somebody costs half the speed at most, so nobody can close a doorway by standing in it.
    const overlap = d === 1 && dx === 1 ? .7 : .7 - d, into = (mx * dx + mz * dz) * overlap / 1.4;
    if (into < 0) { mx -= dx * into; mz -= dz * into; }
    const push = Math.min(1.2, overlap * 5) * TICK;
    mx += dx * push; mz += dz * push;
  }
  if (mx || mz) travel(s, mx, mz, world);
  if (!s.air) {
    // Steps and slopes follow the feet down; anything deeper is a ledge.
    const h = world.support(s.x, s.z, s.y);
    if (h >= s.y - STEP) s.y = h; else { s.air = true; s.vy = 0; s.grace = GRACE; }
  } else if (s.grace > 0) s.grace--;
  return s.air ? fall(s, world) : 0;
}

function steer(s, m, dir, top) {
  let v = Math.sqrt(s.vx * s.vx + s.vz * s.vz), target = 0;
  if (dir >= 0) {
    const off = wrap(dir / DIRS * TURN - s.yaw), size = Math.abs(off);
    const rate = m.turn[0] + (m.turn[1] - m.turn[0]) * Math.min(1, v / m.speed[1]);
    if (!s.air) s.yaw = wrap(s.yaw + Math.sign(off) * Math.min(size, rate * TICK));
    target = top * (size > 2 ? .22 : 1 - .4 * Math.min(1, size / 1.3));
  }
  if (!s.air) v = v < target ? Math.min(target, v + m.accel * TICK) : Math.max(target, v - (dir < 0 ? m.stop : m.brake) * TICK);
  s.vx = Math.sin(s.yaw) * v; s.vz = Math.cos(s.yaw) * v;
  if (v < .02 && dir < 0) s.vx = s.vz = 0;
}

// A buggy: 2.4 m between the axles, weight, slopes and tyres that hold 6 m/s2 sideways. The body is six circles.
const AXLES = 2.4, GRIP = 6, BODY = [[1.4, .42], [1.4, -.42], [-1.4, .42], [-1.4, -.42], [0, .45], [0, -.45]];
/** 0 when a buggy fits here, otherwise which side is blocked: 1 left, 2 right, 3 both. */
function hits(x, z, y, yaw, world) {
  const fx = Math.sin(yaw), fz = Math.cos(yaw);
  let side = 0;
  for (let i = 0; i < 6; i++) {
    const [a, b] = BODY[i], u = x + fx * a + fz * b, v = z + fz * a - fx * b, h = world.support(u, v, y);
    if (h === world.NONE || h < y - .75 || !world.clear(u, v, h)) side |= b > 0 ? 1 : 2;
  }
  return side;
}
/** Is there room for a buggy with its middle at (x, z)? */
export const roomToDrive = (x, z, y, yaw, world) => !hits(x, z, y, yaw, world);
/** Height of the front and rear axle: [front, rear]. */
export function axles(x, z, y, yaw, world) {
  const fx = Math.sin(yaw) * AXLES / 2, fz = Math.cos(yaw) * AXLES / 2, a = world.support(x + fx, z + fz, y), b = world.support(x - fx, z - fz, y);
  return [a === world.NONE ? y : a, b === world.NONE ? y : b];
}
/** A buggy that got wedged, on a kerb for example, is set down at the nearest place where it fits. */
function loosen(s, world) {
  for (const d of [.08, .2, .4, .7, 1.1, 1.6]) for (let i = 0; i < 8; i++) for (const turn of [0, .12, -.12]) {
    const x = s.x + Math.sin(s.yaw + Math.PI + i * Math.PI / 4) * d, z = s.z + Math.cos(s.yaw + Math.PI + i * Math.PI / 4) * d, h = world.support(x, z, s.y);
    if (h === world.NONE || Math.abs(h - s.y) > .9 || hits(x, z, h, s.yaw + turn, world)) continue;
    s.x = x; s.z = z; s.y = h; s.yaw = wrap(s.yaw + turn); s.vx = s.vz = 0;
    return;
  }
}
function drive(s, dir, world) {
  const code = dir < 0 ? 511 : dir, turn = code % 33 / 16 - 1, pedal = Math.floor(code / 33) / 15 - 1;
  let v = s.vx * Math.sin(s.yaw) + s.vz * Math.cos(s.yaw);
  const [a, b] = axles(s.x, s.z, s.y, s.yaw, world), slope = Math.max(-.4, Math.min(.4, (a - b) / AXLES));
  if (pedal > .01) v += v < -.2 ? 8 * pedal * TICK : (4.8 * pedal * Math.max(0, 1 - Math.max(0, v) / 12.5) - 5 * slope) * TICK;
  else if (pedal < -.01) v = v > .15 ? Math.max(0, v + (8 * pedal - 5 * slope) * TICK) : Math.max(-3, v + 2.4 * pedal * TICK);
  else {
    // Rolling out; the parking brake holds a buggy that stands.
    const drag = (.9 + .012 * v * v) * TICK;
    v = Math.abs(v) < .25 ? 0 : v - Math.sign(v) * drag - 5 * slope * TICK;
  }
  v = Math.max(-3, Math.min(12, v));
  const most = Math.min(.72, Math.atan(GRIP * AXLES / Math.max(1, v * v))), want = turn * most, rate = (Math.abs(want) > Math.abs(s.steer) ? 1.5 : 2.6) * TICK;
  s.steer += Math.max(-rate, Math.min(rate, want - s.steer));
  // Positive steering is to the right, which lowers the yaw.
  const yaw = wrap(s.yaw - v * Math.tan(s.steer) / AXLES * TICK);
  s.rush = 0;
  let x = s.x + Math.sin(yaw) * v * TICK, z = s.z + Math.cos(yaw) * v * TICK, hit = 0;
  const side = v ? hits(x, z, s.y, yaw, world) : 0;
  if (side) {
    // One flank only: scrape along with less speed. Head on: a short bounce, standing where it still fitted.
    const push = side === 1 ? -.07 : .07, u = x + Math.cos(s.yaw) * push, w = z - Math.sin(s.yaw) * push;
    if (side < 3 && !hits(u, w, s.y, s.yaw, world)) { x = u; z = w; hit = Math.abs(v) * .3; v *= .93; s.vx = Math.sin(s.yaw) * v; s.vz = Math.cos(s.yaw) * v; } else {
      hit = Math.abs(v);
      if (hits(s.x, s.z, s.y, s.yaw, world)) { loosen(s, world); return -hit; }
      v *= hit > 1 ? -.3 : 0;
      s.vx = Math.sin(s.yaw) * v; s.vz = Math.cos(s.yaw) * v;
      return -hit;
    }
  } else { s.yaw = yaw; s.vx = Math.sin(yaw) * v; s.vz = Math.cos(yaw) * v; }
  s.x = x; s.z = z;
  if (!v) { s.vx = s.vz = 0; return 0; }
  const [front, rear] = axles(x, z, s.y, s.yaw, world), y = (front + rear) / 2;
  s.y += Math.max(-.12, Math.min(.12, y - s.y));
  return -hit;
}

/** Slide along walls, step up and down. Never leaves the body inside a solid. */
function travel(s, mx, mz, world) {
  const x = s.x, z = s.z, whole = shift(s, mx, mz, world);
  if (!whole && !(mx && shift(s, mx, 0, world))) if (mz) shift(s, 0, mz, world);
  // A blocked body loses the speed it could not use.
  const ax = s.x - x, az = s.z - z, want = mx * mx + mz * mz, did = ax * ax + az * az;
  if (did < want * .98) {
    const v = Math.sqrt(s.vx * s.vx + s.vz * s.vz), n = Math.sqrt(did) / TICK, k = n > v && n ? v / n : 1;
    s.vx = ax / TICK * k; s.vz = az / TICK * k;
  }
}
function shift(s, mx, mz, world) {
  let x = s.x + mx, z = s.z + mz;
  const d = Math.sqrt(mx * mx + mz * mz);
  if (!world.clear(x, z, s.y)) {
    if (!world.resolve(x, z, s.y, out)) return false;
    // The push only takes back what went into the wall; it must not throw the body somewhere else.
    if ((out.x - s.x) * (out.x - s.x) + (out.z - s.z) * (out.z - s.z) > (d + .03) * (d + .03)) return false;
    x = out.x; z = out.z;
  }
  let h = world.support(x, z, s.y);
  if (h === world.NONE) return false;
  if (h > s.y) {
    if (!s.air && world.kind === TERRAIN && h - s.y > d * 1.25 + .03) return false;      // too steep to walk
    if (!world.clear(x, z, h)) return false;
    s.y = h;
  } else if (!s.air && h < s.y && h >= s.y - STEP && !world.clear(x, z, h)) {
    // One step down next to a low wall: stand a little further out.
    if (!world.resolve(x, z, h, out)) return false;
    const g = world.support(out.x, out.z, s.y);
    if (g === world.NONE || !world.clear(out.x, out.z, s.y) || Math.hypot(out.x - s.x, out.z - s.z) > d + .36) return false;
    if (g >= s.y - STEP && !world.clear(out.x, out.z, g)) return false;
    x = out.x; z = out.z;
  }
  s.x = x; s.z = z;
  return true;
}

function fall(s, world) {
  let y = s.y + s.vy * TICK - GRAVITY / 2 * TICK * TICK, h = world.support(s.x, s.z, s.y);
  s.vy = Math.max(-38, s.vy - GRAVITY * TICK);
  if (s.vy > 0) {
    const roof = world.ceiling(s.x, s.z, s.y) - HEIGHT;
    if (y > roof) { y = Math.max(s.y, roof); s.vy = 0; }
  }
  let to = Math.max(y, h);
  if (!world.clear(s.x, s.z, to)) {
    // Dropping past the edge just left: slide off it. With no room the rim holds the body, which can still walk off.
    let ok = world.resolve(s.x, s.z, to, out);
    if (ok) {
      h = world.support(out.x, out.z, s.y); to = Math.max(y, h);
      ok = h !== world.NONE && world.clear(out.x, out.z, to);
    }
    if (!ok) { s.vy = 0; s.air = false; return 0; }
    s.x = out.x; s.z = out.z;
  }
  s.y = to;
  if (to > h + 1e-6 || s.vy > 0) return 0;
  const impact = -s.vy;
  s.vy = 0; s.air = false;
  return impact;
}

/** The world changed under a saved position, or it was never valid: put the player on the nearest open ground. */
export function rescue(s, world) {
  const y = world.terrain(s.x, s.z);
  const spot = (y === null ? null : world.openSpot(s.x, s.z, y, 24, null, 4)) ?? world.openSpot(0, 0, 1, 30, null, 4);
  if (spot) { s.x = spot.x; s.y = spot.y; s.z = spot.z; }
  s.vx = s.vy = s.vz = 0; s.air = false;
}

/**
 * Replay runs, at most `limit` ticks. trail, when given, collects [ticks before the end, x, y, z] every 5 ticks,
 * which lets other players see curves, stairs and jumps although messages are rare.
 */
export function replay(s, runs, limit, world, peers = null, trail = null) {
  let total = 0, done = 0;
  for (const r of runs) total += r[0];
  total = Math.min(total, limit);
  for (const [n, dir, flags] of runs) for (let i = 0; i < n && done < total; i++) {
    step(s, dir, i ? flags & ~F_JUMP : flags, world, peers);
    if (trail && ++done < total && (total - done) % 5 === 0) trail.push([total - done, s.x, s.y, s.z]);
    else if (!trail) done++;
  }
  return done;
}
