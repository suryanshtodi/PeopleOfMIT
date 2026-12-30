// The rules of the missions that servers and clients must agree on: where they start, which way they lead,
// which results are possible, what they are worth. How they look and play is in game/play/.
import {spots} from './seats.mjs';

/** Seconds between the start signal of a server and the "go" of the client: teleport and countdown. */
export const LEAD = 5;
/** A run that nobody finishes is forgotten after this many milliseconds. */
export const RUN_MS = 15 * 60000;

// ---- the running track: u along the straights, v across, lane 1 to 8. Runners go anticlockwise seen from above.
const HALF = 42.2, INNER = 36.5, LANE = 1.22, COS = .92388, SIN = .38268;
const park = (u, v) => ({x: 90 + SIN * u + COS * v, z: 392 + COS * u - SIN * v});
export const lapLength = lane => 4 * HALF + 2 * Math.PI * (INNER + LANE * (lane - 1) + .3);
/** Point and heading `s` metres after the finish line in a lane. */
export function trackAt(s, lane = 1) {
  const r = INNER + LANE * (lane - 1) + .3, bend = Math.PI * r, all = lapLength(lane);
  let d = (s % all + all) % all, u, v, du, dv;
  // The finish is at the end of the straight on the side of the stand (v < 0), running towards +u.
  if (d < bend) { const a = d / r; u = HALF + Math.sin(a) * r; v = -Math.cos(a) * r; du = Math.cos(a); dv = Math.sin(a); }
  else if ((d -= bend) < 2 * HALF) { u = HALF - d; v = r; du = -1; dv = 0; }
  else if ((d -= 2 * HALF) < bend) { const a = d / r; u = -HALF - Math.sin(a) * r; v = Math.cos(a) * r; du = -Math.cos(a); dv = -Math.sin(a); }
  else { u = -HALF + d - bend; v = -r; du = 1; dv = 0; }
  const p = park(u, v), q = park(u + du, v + dv);
  return {...p, yaw: Math.atan2(q.x - p.x, q.z - p.z)};
}

// ---- hostels: the player's own block is where the evening missions end
// One entry per block; a block may have several doors (21 and 21S), and any of them will do.
export const HOMES = [];
for (const d of spots.kind('door').filter(s => parseInt(s.block)).sort((a, b) => parseInt(a.block) - parseInt(b.block) || String(a.block).length - String(b.block).length || a.id.localeCompare(b.id))) {
  const id = String(parseInt(d.block)), at = {x: d.x, y: d.y, z: d.z, yaw: d.yaw}, last = HOMES.at(-1);
  if (last?.id === id) last.doors.push(at); else HOMES.push({id, label: d.label, ...at, doors: [at]});
}
const home = id => HOMES.find(h => h.id === id);
const door = (id, r = 4.5) => { const h = home(id); return h ? [{x: h.x, y: h.y, z: h.z, r, doors: h.doors}] : null; };
/** Places to be at 11:20 in the evening. */
export const HANGOUTS = {sp: ['Student Plaza', 3, 5], fc2: ['Food Court 2', 343, 170], park: ['Sports Park', 32, 306], fc1: ['Food Court 1', 31.2, -16.2], library: ['Library', -8, -404]};

const whole = v => Number.isInteger(v) && v >= 0;
/**
 * order 'time': the shorter the better, 'score': the more the better. start(variant) -> {x, z, yaw} in the game frame,
 * course(variant) -> places to pass in this order, the last one ends the run. least(variant): seconds nobody can beat.
 * most(seconds): highest score possible after that time. stars: limits for one, two and three.
 */
export const MISSIONS = [
  {id: 'first-day', name: 'First Day', line: 'Plaza, mess, class, buggy, cycle, home. Learn the campus by crossing it.', place: 'sp', minutes: 4, players: '1', tag: 'Start here', hour: 9.6,
    order: 'time', usesHome: true, start: () => ({x: 2.5, z: 9, yaw: Math.PI}), valid: v => !!home(v), course: v => door(v, 6), least: () => 60, stars: () => [900, 420, 300]},
  {id: 'temple-run', name: 'Temple Run to the 8 AM', line: 'You overslept. Up the forest path and into class before the clock strikes eight.', place: 'temple-run', minutes: 2, players: '1', tag: 'Run', hour: 7.95,
    order: 'time', variants: [{id: 'ab3', label: 'To AB3'}, {id: 'ab1', label: 'To AB1, the long way'}], valid: v => v === 'ab3' || v === 'ab1',
    start: () => ({x: 317.5, z: 72.5, yaw: -2.35}), course: v => v === 'ab1' ? [{x: -66.5, z: -629, r: 6}] : [{x: -37, z: -441, r: 5.5}],
    least: v => v === 'ab1' ? 104 : 80, stars: v => v === 'ab1' ? [142, 132, 123] : [110, 102, 95]},
  {id: 'perm-time', name: 'Perm Time', line: '11:20 PM. Punch in at your own block by 11:30, and bring your friends.', place: 'sp', minutes: 3, players: '1', tag: 'Night run', hour: 23.33,
    order: 'score', usesHome: true, valid: v => { const [h, from] = v.split('.'); return !!home(h) && Object.hasOwn(HANGOUTS, from); },
    start: v => { const [, x, z] = HANGOUTS[v.split('.')[1]] ?? HANGOUTS.sp; return {x, z, yaw: 0}; }, course: v => door(v.split('.')[0]), least: () => 12, most: () => 2400, stars: () => [1, 700, 1100]},
  {id: 'buggy-shift', name: 'Buggy Shift', line: 'Take the wheel. Pick up waving students, drive like glass is on board, beat the clock.', place: 'sp', minutes: 4, players: '1', tag: 'Drive', hour: 17.2,
    order: 'score', start: () => ({x: -34.6, z: 1, yaw: Math.PI}), drive: true, controls: 'drive', least: () => 45, most: t => 300 + Math.floor(t / 7) * 420, stars: () => [500, 1200, 2200]},
  {id: 'floodlight-lap', name: 'Floodlight Lap', line: 'Four hundred metres under the lights. Left, right, left, right, and save some breath.', place: 'sports-park', minutes: 1, players: '1', tag: 'Rhythm', hour: 20.4,
    order: 'time', start: () => trackAt(0, 4), controls: 'rhythm', course: () => [.25, .5, .75, 1].map(k => ({...trackAt(lapLength(4) * k, 4), r: 9})), least: () => 45, stars: () => [75, 64, 57]},
  {id: 'gate-run', name: 'Gate Run', line: 'Dinner is at the gate, reception shuts at eleven. How many boxes can you balance?', place: 'gate2', minutes: 3, players: '1', tag: 'Balance', hour: 22.85,
    order: 'score', usesHome: true, start: () => ({x: -19, z: -40, yaw: 2.6}), valid: v => !!home(v), course: v => door(v), least: () => 10, most: () => 1500, stars: () => [150, 500, 900]}
];
export const LONG = new Set(['temple-run']);         // records are kept per variant
const byId = new Map(MISSIONS.map(m => [m.id, m]));
export const mission = id => byId.get(id) ?? null;
/** Name under which a best value is stored. */
export const recordKey = (id, variant) => LONG.has(id) && variant ? id + '.' + variant : id;
export const better = (id, a, b) => b === undefined || b === null ? true : mission(id).order === 'time' ? a < b : a > b;

/** `mission:<id>` or `mission:<id>.<variant>` as a new run, or null. */
export function openRun(text, now) {
  const i = text.indexOf('.'), id = i < 0 ? text : text.slice(0, i), variant = i < 0 ? '' : text.slice(i + 1), m = mission(id);
  if (!m || (m.valid ? !m.valid(variant) : variant)) return null;
  return {id, variant, at: now, step: 0, done: 0};
}
/** Marks the places of a run as passed. at: server time of the position. */
export function trackRun(run, x, z, at) {
  if (!run || run.done) return;
  // The clock of the claim cannot be younger than the first step. Counting down and loading may take any time before it.
  run.from ??= [x, z];
  if (!run.go && Math.hypot(x - run.from[0], z - run.from[1]) > .6) run.go = at;
  const course = mission(run.id)?.course?.(run.variant), goal = course?.[run.step];
  if (!goal || !(goal.doors ?? [goal]).some(d => Math.hypot(d.x - x, d.z - z) <= goal.r)) return;
  if (++run.step === course.length) run.done = at;
}

export function starsFor(id, variant, value) {
  const m = mission(id), limits = m.stars(variant);
  return limits.filter(l => m.order === 'time' ? value <= l : value >= l).length;
}
/**
 * Checks a finished run against what the room saw. run: the player's run in his room, claim: {id, variant, time, score}.
 * Returns {key, value, stars} or an error text.
 */
export function judge(run, claim, now) {
  const m = mission(claim?.id), time = Number(claim?.time), score = claim?.score;
  if (!m || !run || run.id !== m.id || run.variant !== (claim.variant ?? '')) return 'This run was not started here';
  if (now - run.at > RUN_MS) return 'This run is too old';
  if (m.course && !run.done) return 'This run did not reach its end';
  // A race ends at the goal. Where points count, something is left to do there: a scan, a delivery.
  const race = m.order === 'time' && run.done, since = from => ((race || now) - from) / 1000;
  if (!Number.isFinite(time) || time > since(run.at) + 1.5 || time < since(run.go ?? run.at + LEAD * 1000) - (race ? 1.5 : 8) || time < m.least(run.variant)) return 'The time does not fit this run';
  if (m.order === 'score' && (!whole(score) || score > m.most(time))) return 'The score does not fit this run';
  const value = m.order === 'time' ? Math.round(time * 100) / 100 : score;
  return {key: recordKey(m.id, run.variant), value, stars: starsFor(m.id, run.variant, value)};
}

/** Reward per star and day. Playing again on the same day only pays for stars that are new on that day. */
export const XP_STAR = 10, COIN_STAR = 5, XP_FIRST = 25;
/** Books a result into an account. Returns {best, isBest, stars, xp, coins, total}. day: name of the calendar day. */
export function book(a, {key, value, stars}, day, now) {
  const id = key.split('.')[0], old = a.best?.[key], isBest = better(id, value, old?.v);
  a.best ??= {};
  if (isBest) a.best[key] = {v: value, s: Math.max(stars, old?.s ?? 0), t: now}; else if (stars > old.s) old.s = stars;
  if (a.paid?.day !== day) a.paid = {day};
  const fresh = Math.max(0, stars - (a.paid[id] ?? 0)), xp = fresh * XP_STAR + (old || !stars ? 0 : XP_FIRST), coins = fresh * COIN_STAR;
  a.paid[id] = Math.max(stars, a.paid[id] ?? 0);
  a.xp = (a.xp ?? 0) + xp;
  if (coins) { a.balance += coins; a.ledger.push({amount: coins, reason: mission(id).name, time: now}); }
  return {best: a.best[key].v, isBest, stars, xp, coins, total: a.xp};
}
