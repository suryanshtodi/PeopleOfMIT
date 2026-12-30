import test from 'node:test';
import assert from 'node:assert/strict';
import {createPhysics} from '../shared/collision.mjs';
import {CYCLE, F_JUMP, F_SPRINT, SPRINT, TICK, WALK, active, copyState, newState, quantise, replay, step, validRun} from '../shared/movement-core.mjs';
import * as W from './world.mjs';

const world = createPhysics({...W.terrainMesh(), floors: W.floors, blocks: W.blocks, trunks: W.trunks});
const near = (a, b, d, text = '') => assert.ok(Math.abs(a - b) <= d, `${text}: ${a} is not ${b}`);
/** Walks towards a point until it is reached or the ticks run out. */
function go(s, x, z, ticks = 600, sprint = false) {
  for (let n = 0; n < ticks; n++) {
    if (Math.hypot(x - s.x, z - s.z) < .12) return true;
    step(s, ...quantise(x - s.x, z - s.z, sprint), world);
  }
  return false;
}
const random = seed => () => { seed = Math.imul(seed ^ seed >>> 15, 1 | seed); seed = seed + Math.imul(seed ^ seed >>> 7, 61 | seed) ^ seed; return ((seed ^ seed >>> 14) >>> 0) / 4294967296; };

test('walking and sprinting reach their speed, and stopping is quick', () => {
  for (const [flag, speed] of [[0, WALK], [F_SPRINT, SPRINT]]) {
    const s = newState(0, 0, 0);
    for (let i = 0; i < 100; i++) step(s, 256, flag, world);
    near(Math.hypot(s.vx, s.vz), speed, 1e-9, 'speed');
    const x = s.x;
    for (let i = 0; i < 20; i++) step(s, -1, 0, world);
    assert.equal(active(s), false);
    assert.ok(s.x - x < .8, 'stopping distance ' + (s.x - x));
  }
});
test('through the doorway, up the stairs, across the upper floor and back', () => {
  const s = newState(19.7, 0, 8);
  for (const [x, z] of [[19.7, 2], [22, 3.2], [23.9, 3.1], [23.9, -2.8], [18, -1]]) assert.ok(go(s, x, z), `stuck at ${s.x}, ${s.y}, ${s.z} on the way to ${x}, ${z}`);
  near(s.y, 3.2, .001, 'upper floor');
  for (const [x, z] of [[23.9, -2.8], [23.9, 3.2], [19.7, 2], [19.7, 8]]) assert.ok(go(s, x, z), 'way back');
  near(s.y, 0, .001, 'outside again');
});
test('walls slide, a stage needs a jump, ledges drop', () => {
  const s = newState(16, 0, 5.5);
  for (let i = 0; i < 60; i++) step(s, ...quantise(1, -1), world);
  assert.ok(s.x > 18 && s.z > 4.2 && s.z < 4.4, `slides along the wall: ${s.x}, ${s.z}`);
  const a = newState(0, 0, -10);
  assert.equal(go(a, 0, -20, 300), false, 'the stage is too high to step on');
  const b = newState(0, 0, -16);
  for (let i = 0; i < 60; i++) step(b, 512, i === 10 ? F_JUMP : 0, world);
  near(b.y, 1, .001, 'on the stage after a jump');
  let impact = 0;
  for (let i = 0; i < 200; i++) impact = Math.max(impact, step(b, 0, 0, world));
  near(b.y, 0, .001, 'back on the ground');
  assert.ok(impact > 2 && impact < 9, 'landing impact ' + impact);
});
test('a late jump after leaving a ledge still counts, a much later one does not', () => {
  for (const [late, works] of [[3, true], [15, false]]) {
    const s = newState(0, 1, -18);
    while (!s.air) step(s, 0, 0, world);
    for (let i = 1; i < late; i++) step(s, 0, 0, world);
    const y = s.y;
    step(s, 0, F_JUMP, world);
    assert.equal(s.vy > 0, works, `jump ${late} ticks late from ${y}`);
  }
});
test('ramps carry in both directions', () => {
  const s = newState(-22, 0, -2);
  assert.ok(go(s, -11, -2));
  near(s.y, 1.8, .001, 'deck');
  assert.ok(go(s, -22, -2));
  near(s.y, 0, .001, 'ground');
});
test('cycles are faster, need room to turn and do not jump', () => {
  const s = newState(-36, 0, -10, Math.PI / 2);
  s.mode = 'cycle';
  for (let i = 0; i < 260; i++) step(s, 256, F_SPRINT | (i === 200 ? F_JUMP : 0), world, null);
  assert.equal(s.air, false);
  const v = Math.hypot(s.vx, s.vz);
  assert.ok(v > CYCLE * .95 && v <= CYCLE + 1e-9, 'speed ' + v);
  const yaw = s.yaw;
  step(s, 0, F_SPRINT, world);
  assert.ok(Math.abs(s.yaw - yaw) < .06, 'no turning on the spot');
});
test('players push each other softly and never lock', () => {
  const a = newState(0, 0, 0), b = newState(.05, 0, 0);
  for (let i = 0; i < 100; i++) { step(a, -1, 0, world, [b]); step(b, -1, 0, world, [a]); }
  assert.ok(Math.hypot(a.x - b.x, a.z - b.z) > .6, 'apart after two seconds');
  const c = newState(0, 0, -5);
  for (let i = 0; i < 150; i++) step(c, 0, 0, world, [{x: 0, y: 0, z: 0}]);
  assert.ok(c.z > 1, 'walks past somebody standing in the way');
});
test('replay gives the same result as single steps, in any split, and honours the limit', () => {
  const runs = [[40, 100, 1], [1, 100, 3], [60, 300, 0], [30, -1, 0]], a = newState(5, 0, 5), b = copyState(a, {}), c = copyState(a, {});
  replay(a, runs, Infinity, world);
  for (const [n, d, f] of runs) for (let i = 0; i < n; i++) replay(b, [[1, d, i ? f & ~F_JUMP : f]], Infinity, world);
  assert.deepEqual(a, b);
  assert.equal(replay(c, runs, 25, world), 25);
  assert.equal([[1, -1, 0], [250, 1023, 255]].every(validRun), true);
  for (const bad of [[0, 0, 0], [251, 0, 0], [1, 1024, 0], [1, -2, 0], [1.5, 0, 0], [1, 0, 256], [1, 0], 'abc', null, [1, '0', 0]]) assert.ok(!validRun(bad), JSON.stringify(bad));
});
test('fuzz: never inside a solid, never through a floor, never faster than allowed', () => {
  const rnd = random(11);
  let ticks = 0;
  for (let round = 0; round < 160; round++) {
    let p;
    do p = world.openSpot((rnd() - .5) * 90, (rnd() - .5) * 70, rnd() * 4, 1, null, 5); while (!p);
    const s = newState(p.x, p.y, p.z);
    s.mode = round % 4 ? 'walk' : 'cycle';
    let dir = 0, flags = 0;
    for (let i = 0; i < 1500; i++, ticks++) {
      if (rnd() < .03) { dir = rnd() < .1 ? -1 : Math.floor(rnd() * 1024); flags = rnd() < .5 ? F_SPRINT : 0; }
      const x = s.x, z = s.z;
      step(s, dir, flags | (rnd() < .02 ? F_JUMP : 0), world);
      const where = `round ${round} tick ${i} at ${s.x}, ${s.y}, ${s.z}`, floor = world.support(s.x, s.z, s.y);
      assert.ok(world.clear(s.x, s.z, s.y), 'inside a solid, ' + where);
      assert.ok(floor !== world.NONE, 'off the world, ' + where);
      if (!s.air) near(s.y, floor, 1e-6, 'floating, ' + where);
      assert.ok(Math.hypot(s.x - x, s.z - z) <= .56, 'too fast, ' + where);
    }
    // Wherever the walk ended, some direction must lead out.
    const from = {x: s.x, z: s.z};
    let free = 0;
    for (let d = 0; d < 1024; d += 64) { const t = copyState(s, {}); t.mode = 'walk'; for (let i = 0; i < 50; i++) step(t, d, i === 10 ? F_JUMP : 0, world); free = Math.max(free, Math.hypot(t.x - from.x, t.z - from.z)); }
    assert.ok(free > .5, `stuck in round ${round} at ${s.x}, ${s.y}, ${s.z}`);
  }
  assert.ok(ticks * TICK > 4000);
});
