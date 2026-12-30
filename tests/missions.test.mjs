// Rules of missions and menus on the real campus: starts, goals, plausibility, rewards, opening hours.
import test from 'node:test';
import assert from 'node:assert/strict';
import {HANGOUTS, HOMES, LEAD, MISSIONS, book, judge, lapLength, openRun, starsFor, trackAt, trackRun} from '../shared/missions.mjs';
import {act, applyInput, createPlayer, settle} from '../shared/room.mjs';
import {campus} from '../shared/physics.mjs';
import {driveCode, newState, step} from '../shared/movement-core.mjs';
import {allItems, menuFor, sells} from '../shared/menus.mjs';
import {spots} from '../shared/seats.mjs';
const world = campus(), T = 1.8e12;
const variants = m => m.id === 'perm-time' ? HOMES.flatMap(h => Object.keys(HANGOUTS).map(from => h.id + '.' + from)) : m.usesHome ? HOMES.map(h => h.id) : m.variants?.map(v => v.id) ?? [''];

test('every mission starts on free ground and its goals can be stood on', () => {
  assert.ok(HOMES.length >= 20, HOMES.length + ' blocks');
  for (const m of MISSIONS) for (const variant of variants(m)) {
    const p = createPlayer({x: 0, y: .6, z: 0, yaw: 0}, T), name = m.id + '.' + variant;
    assert.ok(act(p, 'mission:' + m.id + (variant && '.' + variant), T, []), name);
    const at = m.start(variant);
    assert.ok(Math.hypot(at.x - p.x, at.z - p.z) < 14, name + ' start');
    assert.equal(p.mode, m.drive ? 'drive' : 'walk');
    for (const g of m.course?.(variant) ?? []) assert.ok(world.openSpot(g.x, g.z, g.y ?? world.terrain(g.x, g.z), g.r - .5, null, 2), `${name} goal ${g.x}, ${g.z}`);
    act(p, 'mission:end', T, []);
    assert.deepEqual([p.run, p.mode, p.rush], [null, 'walk', 0]);
  }
  for (const bad of ['nothing', 'temple-run', 'temple-run.ab9', 'perm-time.16.moon', 'buggy-shift.x', 'perm-time.16.constructor']) assert.equal(openRun(bad, T), null, bad);
});

test('every block is one home, and each of its doors counts', () => {
  assert.equal(HOMES.length, 23);
  assert.deepEqual(HOMES.map(h => h.id), Array.from({length: 23}, (_, i) => String(i + 1)));
  assert.equal(new Set(HOMES.map(h => h.label)).size, 23);
  assert.ok(HOMES.find(h => h.id === '21').doors.length >= 2, 'Block 21 has two doors');
  for (const h of HOMES) for (const d of h.doors) {
    const run = openRun(`perm-time.${h.id}.sp`, T);
    trackRun(run, d.x + 30, d.z, T + 1000);
    trackRun(run, d.x, d.z, T + 2000);
    assert.equal(run.done, T + 2000, `${h.label} at ${d.x}, ${d.z}`);
  }
});

test('sixteen drivers get their own buggy', () => {
  const all = [];
  for (let i = 0; i < 16; i++) { const p = createPlayer({x: 0, y: .6, z: 0, yaw: 0}, T); if (act(p, 'mission:buggy-shift', T, all)) all.push(p); }
  assert.ok(all.length >= 6, all.length + ' started');
  for (const p of all) for (const q of all) assert.ok(p === q || Math.hypot(p.x - q.x, p.z - q.z) > 3.9);
});

test('a buggy accelerates, steers, brakes and stops at walls', () => {
  const p = createPlayer({x: 0, y: .6, z: 0, yaw: 0}, T);
  act(p, 'mission:buggy-shift', T, []);
  const from = {x: p.x, z: p.z, yaw: p.yaw}, turned = () => Math.abs(Math.atan2(Math.sin(p.yaw - from.yaw), Math.cos(p.yaw - from.yaw)));
  let now = T, seq = 0;
  const go = (steer, pedal, seconds, flags = 0) => { for (let t = 0; t < seconds; t += .1) { now += 100; applyInput(p, {seq: seq++, stamp: now - T, runs: [[5, driveCode(steer, pedal), flags]]}, now, []); } return Math.hypot(p.vx, p.vz); };
  assert.ok(go(0, 1, 2) > 3, 'speed');
  assert.ok(Math.hypot(p.x - from.x, p.z - from.z) > 3);
  assert.ok(turned() < .05, 'straight ahead');
  go(.6, .4, .8);
  assert.ok(turned() > .05, 'turned');
  let brake = 0;
  while (Math.hypot(p.vx, p.vz) > .3 && (brake += .1) < 2) go(0, -1, .1);
  assert.ok(brake < 1.5, `stops in ${brake.toFixed(1)} s`);
  go(0, 0, .5);
  assert.ok(Math.hypot(p.vx, p.vz) < .3, 'stopped');
  assert.ok(go(0, 1, 60) <= 12.1);
  assert.ok(world.height(p.x, p.z, p.y) !== null, 'on the ground');
  now += 5000; go(0, 1, .4); settle(p, now + 4000);
  assert.ok(Math.hypot(p.vx, p.vz) < .01, 'a silent driver rolls to a stop');
});

test('a buggy wedged against posts gets free again', () => {
  let tried = 0;
  // Two real posts beside the road at the plaza, touched from all sides.
  for (let i = 0; i < 24; i++) {
    const yaw = i * Math.PI / 12, x = 19.2 - Math.sin(yaw) * 1.35, z = 45 - Math.cos(yaw) * 1.35, y = world.terrain(x, z), s = Object.assign(newState(x, y, z, yaw), {mode: 'drive'});
    for (let t = 0; t < 100; t++) step(s, driveCode(0, -1), 0, world);
    for (let t = 0; t < 100; t++) step(s, driveCode(.6, 1), 0, world);
    assert.ok([s.x, s.y, s.z].every(Number.isFinite));
    if (Math.hypot(s.x - x, s.z - z) > .5) tried++;
  }
  assert.ok(tried >= 22, tried + ' of 24 came free');
});

test('a run counts only when it was started, finished and possible', () => {
  const run = openRun('temple-run.ab3', T), [goal] = MISSIONS.find(m => m.id === 'temple-run').course('ab3'), claim = {id: 'temple-run', variant: 'ab3', time: 100};
  assert.match(judge(null, claim, T), /not started/);
  assert.match(judge(run, claim, T + 105000), /did not reach/);
  // Eight seconds of loading and counting down on a slow computer, then the first step.
  trackRun(run, 0, 0, T + 2000); trackRun(run, .1, 0, T + 7900); trackRun(run, 1, 0, T + 8100); trackRun(run, 60, 0, T + 50000);
  assert.equal(run.done, 0);
  trackRun(run, goal.x, goal.z, T + 104000);
  trackRun(run, goal.x, goal.z, T + 109000);
  assert.equal(run.done, T + 104000, 'the first arrival counts');
  assert.deepEqual(judge(run, claim, T + 104500), {key: 'temple-run.ab3', value: 100, stars: 2});
  assert.equal(judge(run, {...claim, time: 95}, T + 104500).value, 95, 'slow to load is not cheating');
  for (const time of [60, 90, 94, 107, NaN, Infinity, '1', undefined, -5]) assert.match(judge(run, {...claim, time}, T + 104500), /does not fit/, String(time));
  assert.match(judge(run, {...claim, variant: 'ab1'}, T + 104500), /not started/);
  assert.match(judge(run, claim, T + 3600000), /too old/);
  const night = openRun('perm-time.16.sp', T), [gate] = MISSIONS.find(m => m.id === 'perm-time').course('16.sp');
  trackRun(night, gate.x, gate.z, T + 90000);
  assert.equal(judge(night, {id: 'perm-time', variant: '16.sp', time: 95, score: 700}, T + 100000).stars, 2, 'scanning takes a while after the arrival');
  const shift = openRun('buggy-shift', T), done = {id: 'buggy-shift', time: 60, score: 900};
  assert.equal(judge(shift, done, T + 64000).value, 900);
  for (const score of [1e6, -1, .5, '900', undefined, 9e15]) assert.match(judge(shift, {...done, score}, T + 64000), /does not fit/, String(score));
  assert.match(judge(shift, {...done, time: 30}, T + 64000), /does not fit/);
  for (const m of MISSIONS) for (const v of variants(m).slice(0, 2)) { const s = m.stars(v); assert.ok(m.order === 'time' ? s[0] > s[1] && s[1] > s[2] && s[2] > m.least(v) : s[0] < s[1] && s[1] < s[2] && s[2] <= m.most(300), m.id); assert.equal(starsFor(m.id, v, s[2]), 3); }
  assert.ok(LEAD > 3);
});

test('rewards cannot be farmed', () => {
  const a = {balance: 100, ledger: []}, two = {key: 'temple-run.ab3', value: 100, stars: 2}, three = {...two, value: 94, stars: 3};
  assert.deepEqual(book(a, two, 'mon', T), {best: 100, isBest: true, stars: 2, xp: 45, coins: 10, total: 45});
  assert.deepEqual([book(a, two, 'mon', T).xp, book(a, two, 'mon', T).coins], [0, 0], 'the same again');
  assert.deepEqual(book(a, three, 'mon', T), {best: 94, isBest: true, stars: 3, xp: 10, coins: 5, total: 55}, 'only the new star');
  assert.equal(book(a, {...three, key: 'temple-run.ab1'}, 'mon', T).coins, 0, 'variants share the reward of the day');
  assert.equal(book(a, two, 'tue', T).coins, 10, 'a new day');
  assert.equal(a.best['temple-run.ab3'].v, 94);
  assert.equal(a.balance, 100 + a.ledger.reduce((n, l) => n + l.amount, 0));
});

test('the running track is one closed line of 400 metres', () => {
  assert.ok(Math.abs(lapLength(1) - 400) < .1, lapLength(1) + ' m');
  for (const lane of [1, 4, 8]) for (let s = 0, n = lapLength(lane); s < n; s += 5) {
    const a = trackAt(s, lane), b = trackAt(s + 1, lane);
    assert.ok(Math.abs(Math.hypot(a.x - b.x, a.z - b.z) - 1) < .01, `lane ${lane} at ${s}`);
    if (lane === 4) assert.ok(world.height(a.x, a.z, world.terrain(a.x, a.z)) !== null, 'ground at ' + s);
  }
});

test('every counter has a menu, hours and fair prices', () => {
  const ids = new Set(allItems().map(i => i.id));
  assert.equal(ids.size, allItems().length);
  for (const i of allItems()) {
    assert.ok(i.name && Number.isInteger(i.price) && i.price > 0 && i.price <= 120, i.id);
    assert.ok(!['food', 'drink'].includes(i.kind) || i.carry && typeof i.veg === 'boolean', i.id);
  }
  const shops = spots.kind('shop');
  assert.ok(shops.length >= 30, shops.length + ' shops');
  for (const s of shops) {
    let open = 0;
    for (let h = 0; h < 24; h += .25) { const m = menuFor(s, h); if (m.open) open++; assert.ok(m.items.length >= 2 && m.items.every(Boolean), s.id + ' at ' + h); assert.match(m.opens, /^\d{1,2}:\d\d$/); }
    assert.ok(open >= 24, s.id + ' opens long enough');
    assert.notEqual(menuFor(s).title, 'Counter', s.id + ' needs a menu of its own');
  }
  const mess = h => menuFor('annapoorna-counter', h);
  assert.deepEqual([mess(8).open, mess(10.5).open, mess(10.5).opens, mess(23).opens], [true, false, '12:00', '7:00']);
  assert.notDeepEqual(mess(8).items, mess(13).items);
  assert.equal(menuFor('plaza-canteen', .5).open, true, 'after midnight');
  assert.equal(menuFor({kind: 'seat', id: 'x'}, 12), null);
});

test('an account that holds something no longer sold still loads and works', async () => {
  process.env.PLAZA_DB = ':memory:';
  const store = await import('../scripts/pilot-store.mjs'), gone = 'id-lanyard', at = {menus: true, room: 'r', epoch: 'e'};
  assert.ok(!allItems().some(i => i.id === gone) && !spots.kind('shop').some(s => sells(s.id, gone)));
  const a = store.getAccount(9);
  Object.assign(a.inventory, {[gone]: 2, samosa: 1});
  store.saveAccount(a);
  const b = store.settle(store.getAccount(9));
  assert.deepEqual([b.inventory[gone], b.inventory.samosa, b.balance], [2, 1, a.balance]);
  assert.throws(() => store.issueIntent(9, {type: 'use', item: gone}, at), /Unknown item/);
  const eaten = store.confirmIntent(9, store.issueIntent(9, {type: 'use', item: 'samosa'}, at).id, at);
  assert.deepEqual([eaten.inventory[gone], eaten.inventory.samosa, eaten.lastUsed], [2, undefined, 'samosa']);
});
