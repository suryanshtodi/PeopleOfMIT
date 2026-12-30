// What a server does with one player of the new game. The local Node server and the Durable Object both call this,
// so walking, sitting, cycling and buggies follow the same rules in both places.
import {campus} from './physics.mjs';
import {TICK_MS, active, newState, replay, roomToDrive, step, validRun} from './movement-core.mjs';
import {transit, updateRider} from './buggy.mjs';
import {isSeat, spots} from './seats.mjs';
import {place as campusPlace} from './places.mjs';
import {LINES, SAY_GAP, SAY_MS} from './lines.mjs';
import {RUN_MS, mission, openRun, trackRun} from './missions.mjs';
export {validLook} from './look.mjs';

export const PROTOCOL = 2, ROOM_SIZE = 16;
/** What this server version knows. Clients read it, because the parts of the hosted game are updated one after another. */
export const ROOM_CAN = ['missions', 'say'], ACCOUNT_CAN = ['records', 'menus'];
export const SIT_REACH = 2.4, MOUNT_REACH = 3;
/** Emotes below LOOPED play once, the others run until the player moves. */
export const EMOTES = 32, LOOPED = 16;
// A client may be this many ticks ahead of the clock: enough for a late packet, too little to outrun anybody.
const START = 15, BANK = 60;

/** A loose ring on the plaza floor. Newcomers face the centre. */
export function spawn(peers, count = peers.length) {
  const world = campus(), taken = (x, z) => peers.some(p => Math.abs(p.y - .6) < 2 && Math.hypot(p.x - x, p.z - z) < 1);
  for (let i = 0; i < 40; i++) {
    const a = (count + i) * 2.399963, r = 6 + (count + i) % 4 * .55, x = Math.sin(a) * r, z = Math.cos(a) * r;
    const y = world.height(x, z, 1);
    if (y !== null && !taken(x, z)) return {x, y, z, yaw: Math.atan2(-x, -z)};
  }
  return {...world.openSpot(0, 0, 1, 40, taken, 4) ?? {x: 0, y: .6, z: 0}, yaw: 0};
}

export function createPlayer(at, now) {
  return {...newState(at.x, at.y, at.z, at.yaw), spot: '', buggyId: -1, buggySeat: -1, back: null, run: null,
    seq: -1, action_ack: 0, transfer: 0, emote: 0, emoteEnd: 0, say: 0, sayEnd: 0, budget: START, at: now, sampled: now, origin: null};
}

/** Open ground for the owner's visit tool: destination is a place id or {x, z}. Null when nothing is free there. */
export function landing(destination, peers) {
  const known = typeof destination === 'string' ? campusPlace(destination) : null;
  const x = known ? known.pos[0] : Number(destination?.x), z = known ? known.pos[1] : Number(destination?.z), world = campus();
  if (!Number.isFinite(x) || !Number.isFinite(z) || Math.hypot(x, z) > 2000) return null;
  const y = Number.isFinite(destination?.y) ? destination.y : world.terrain(x, z);
  if (y === null) return null;
  const spot = world.openSpot(x, z, y, known ? Math.max(40, known.r) : 12, (u, v) => peers.some(p => Math.abs(p.y - y) < 3 && Math.hypot(p.x - u, p.z - v) < 1), 3);
  return spot && {...spot, yaw: Math.hypot(x - spot.x, z - spot.z) > .5 ? Math.atan2(x - spot.x, z - spot.z) : 0};
}

/** Put a player somewhere else. The transfer count tells every client to cut instead of gliding there. */
export function place(p, at) {
  Object.assign(p, {vx: 0, vy: 0, vz: 0, air: false, grace: 0, rush: 0, steer: 0, mode: 'walk', spot: '', buggyId: -1, buggySeat: -1, back: null}, at);
  p.transfer++;
}

function stand(p, peers) {
  const world = campus(), seat = p.y, level = h => h !== null && Math.abs(h - seat) < 1.3;
  const free = (x, z) => !peers.some(q => Math.abs(q.y - seat) < 1.4 && Math.hypot(q.x - x, q.z - z) < .6);
  for (const d of [.55, .75, 1]) for (const turn of [0, .5, -.5]) {
    const x = p.x + Math.sin(p.yaw + turn) * d, z = p.z + Math.cos(p.yaw + turn) * d, y = world.height(x, z, seat);
    if (level(y) && free(x, z)) return place(p, {x, y, z});
  }
  const b = p.back, h = b && world.height(b[0], b[2], b[1]);
  place(p, b && h !== null ? {x: b[0], y: h, z: b[2]} : world.openSpot(p.x, p.z, seat, 12, null, 3) ?? spawn(peers));
}

/** Start of a mission: its place, a buggy for the driver, and the note that the result is checked against. */
function startRun(p, text, now, peers) {
  const run = openRun(text, now);
  if (!run) return false;
  const m = mission(run.id), at = m.start(run.variant), world = campus(), y = world.terrain(at.x, at.z);
  const taken = (x, z) => peers.some(q => Math.hypot(q.x - x, q.z - z) < (m.drive ? 4 : .9));
  let spot = null;
  if (m.drive) {
    // Several drivers line up behind each other along the kerb.
    for (let i = 0; i < 16 && !spot; i++) {
      const x = at.x - Math.sin(at.yaw) * i * 4.6, z = at.z - Math.cos(at.yaw) * i * 4.6, h = world.height(x, z, y ?? 0);
      if (h !== null && !taken(x, z) && roomToDrive(x, z, h, at.yaw, world)) spot = {x, y: h, z};
    }
  } else spot = world.openSpot(at.x, at.z, y ?? 0, 14, taken, 3);
  if (!spot) return false;
  place(p, {...spot, yaw: at.yaw});
  p.run = run;
  if (m.drive) p.mode = 'drive'; else p.rush = m.id === 'temple-run' || m.id === 'floodlight-lap' ? 9000 : 0;
  return true;
}
/** Ends a mission for this player; a driver gets out beside the buggy. */
function endRun(p) {
  if (!p.run) return false;
  p.run = null;
  p.rush = 0;
  if (p.mode === 'drive') getOut(p);
  return true;
}
function getOut(p) {
  const world = campus();
  for (const d of [1.7, -1.7, 2.6, -2.6]) {
    const x = p.x - Math.cos(p.yaw) * d, z = p.z + Math.sin(p.yaw) * d, y = world.height(x, z, p.y);
    if (y !== null && Math.abs(y - p.y) < 1) return place(p, {x, y, z});
  }
  place(p, world.openSpot(p.x, p.z, p.y, 12, null, 3) ?? {x: p.x, y: p.y, z: p.z});
}

const ACTION = /^(sit|stand|mount|dismount|board|alight|stop|mission)(?::([\w.-]{1,64}))?$/;
/** Runs one action. Returns true when it changed the player. peers: everybody else in the room. */
export function act(p, action, now, peers) {
  const [, name, id] = ACTION.exec(action) ?? [];
  if (name === 'sit') {
    if (p.mode !== 'walk' || p.air) return false;
    const usable = s => isSeat(s) && !peers.some(q => q.spot === s.id);
    const s = id ? spots.get(id) : spots.nearest(p.x, p.y, p.z, SIT_REACH, usable);
    if (!s || !usable(s) || Math.hypot(s.x - p.x, s.z - p.z) > SIT_REACH + .3 || Math.abs(s.y - p.y) > 1.9) return false;
    const back = [p.x, p.y, p.z];
    place(p, {x: s.x, y: s.y, z: s.z, yaw: s.yaw, mode: 'sit', spot: s.id, back});
    return true;
  }
  if (name === 'stand') { if (p.mode !== 'sit') return false; stand(p, peers); return true; }
  if (name === 'mount') {
    const s = id && spots.get(id);
    if (p.mode !== 'walk' || p.air || s?.kind !== 'cycle' || Math.hypot(s.x - p.x, s.z - p.z) > MOUNT_REACH || Math.abs(s.y - p.y) > 1.9) return false;
    p.mode = 'cycle';
    p.vx = p.vz = 0;
    return true;
  }
  if (name === 'mission') return id === 'end' ? endRun(p) : startRun(p, id ?? '', now, peers);
  if (name === 'dismount') {
    if (p.mode === 'drive') return endRun(p);
    if (p.mode !== 'cycle' || p.air) return false;
    p.mode = 'walk';
    p.vx = p.vz = 0;
    return true;
  }
  if (name && transit(p, action, now, peers)) { p.transfer++; p.back = null; return true; }
  return false;
}

/** Client clock (milliseconds since its page opened) to server time, never more than 250 ms in the past. */
function sampleTime(p, stamp, now) {
  if (!Number.isFinite(stamp) || stamp < 0) return now;
  if (p.origin === null || stamp + p.origin > now) p.origin = now - stamp;            // the fastest packet so far
  else p.origin += Math.min(1.5, (now - stamp - p.origin) * .02);                     // follow slow clock drift
  return Math.max(p.sampled + 1, now - 250, Math.min(now, stamp + p.origin));
}

/**
 * One `input` message. peers: everybody else this player can see. frozen: asleep after too much food, for example.
 * Returns null when the message is invalid, otherwise {ticks, acted, trail}; trail lists earlier positions
 * as [milliseconds before p.sampled, x, y, z].
 */
export function applyInput(p, msg, now, peers, frozen = false) {
  const runs = msg.runs ?? [];
  if (!Number.isSafeInteger(msg.seq) || msg.seq <= p.seq || !Array.isArray(runs) || runs.length > 64 || !runs.every(validRun)) return null;
  p.seq = msg.seq;
  p.budget = Math.min(BANK, p.budget + Math.max(0, now - p.at) / TICK_MS);
  p.at = Math.max(p.at, now);
  const trail = [], from = [p.x, p.y, p.z];
  let ticks = 0;
  if (runs.length && !frozen && (p.mode === 'walk' || p.mode === 'cycle' || p.mode === 'drive')) {
    const bodies = peers.filter(q => q.mode !== 'sit' && q.mode !== 'ride' && Math.abs(q.x - p.x) < 14 && Math.abs(q.z - p.z) < 14);
    ticks = replay(p, runs, Math.floor(p.budget), campus(), bodies, trail);
    p.budget -= ticks;
    // Where the movement started, so that others do not see a slow slide across the pause before it.
    if (ticks) trail.unshift([ticks, ...from]);
    if (p.emote >= LOOPED && runs.some(r => r[1] >= 0)) p.emoteEnd = 0;
  }
  if (Number.isInteger(msg.emote) && msg.emote >= 0 && msg.emote < EMOTES && !(p.emote < LOOPED && p.emoteEnd > now)) {
    p.emote = msg.emote;
    p.emoteEnd = now + (msg.emote < LOOPED ? 2800 : 60000);
  }
  if (Number.isInteger(msg.say) && msg.say >= 0 && msg.say < LINES.length && now >= (p.sayEnd ?? 0) - SAY_MS + SAY_GAP) { p.say = msg.say; p.sayEnd = now + SAY_MS; }
  let acted = false;
  if (Number.isSafeInteger(msg.actionId) && msg.actionId > p.action_ack) {
    p.action_ack = msg.actionId;
    if (typeof msg.action === 'string' && !frozen) acted = act(p, msg.action, now, peers);
  }
  p.sampled = sampleTime(p, msg.stamp, now);
  updateRider(p, now);
  if (p.run) {
    if (now - p.run.at > RUN_MS) endRun(p);
    else for (const [ago, x, , z] of [...trail, [0, p.x, 0, p.z]]) trackRun(p.run, x, z, p.sampled - ago * TICK_MS);
  }
  return {ticks, acted, trail: trail.map(([n, x, y, z]) => [n * TICK_MS, r3(x), r3(y), r3(z)])};
}

/** A player whose client went silent in mid-air still comes down, and does not keep running. */
export function settle(p, now) {
  if (now - p.at < 1500 || !(p.mode === 'walk' || p.mode === 'cycle' || p.mode === 'drive') || !active(p)) return false;
  for (let i = 0; i < 600 && active(p); i++) step(p, -1, 0, campus());
  p.vx = p.vz = 0;
  return true;
}

const r3 = v => Math.round(v * 1000) / 1000;
/** The part of a player that changes while moving. The player itself gets exact numbers to replay from. */
export function motion(p, id, exact = false) {
  const f = exact ? v => v : r3;
  return {id, t: p.sampled, x: f(p.x), y: f(p.y), z: f(p.z), yaw: f(p.yaw), vx: f(p.vx), vy: f(p.vy), vz: f(p.vz), air: p.air, mode: p.mode,
    spot: p.spot, buggyId: p.buggyId, buggySeat: p.buggySeat, emote: p.emote, emoteEnd: p.emoteEnd, ...(p.sayEnd > p.at ? {say: p.say, sayEnd: p.sayEnd} : {}), transfer: p.transfer};
}
/** What a player's own client needs to continue its prediction. */
export const ack = p => ({seq: p.seq, actionAck: p.action_ack, grace: p.grace, rush: p.rush, steer: p.steer, run: p.run ?? null});
