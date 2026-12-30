// The local server: seats and cycles.
import test from 'node:test';
import assert from 'node:assert/strict';
import {local, near, until, world} from './local.mjs';
const {join} = await local(4305);

test('a seat takes one player and lets him stand up again', async t => {
  const a = await join(t, 1, {at: [-6, -28]}), b = await join(t, 2);
  assert.equal((await b.act('sit:seat-5')).mode, 'walk', 'too far away');
  assert.equal((await b.post('/owner', {type: 'visit', destination: {x: -5, z: -29}})).status, 200);
  await until(() => b.me.z < -25, 'the second player');
  await Promise.all([[a, -2.5, -32.9], [b, -1.4, -32.7]].map(async ([p, x, z]) => { assert.ok(await p.walkTo(x, z, .35), `on the way, at ${p.me.x}, ${p.me.z}`); await p.stop(); }));
  const seated = await a.act('sit:seat-5');
  assert.equal(seated.spot, 'seat-5');
  assert.deepEqual([seated.mode, seated.y], ['sit', .45]);
  near(Math.cos(seated.yaw), 1, 1e-9, 'faces south');
  await until(() => b.sees(a).spot === 'seat-5', 'the seated player on the other screen');
  assert.equal((await b.act('sit:seat-5')).mode, 'walk', 'occupied');
  const other = await b.act('sit');
  assert.ok(other.mode === 'sit' && other.spot !== 'seat-5', 'the nearest free seat');
  a.send({runs: [[20, 0, 1]]});
  await a.answered();
  assert.equal(a.me.x, seated.x, 'nobody walks while sitting');
  for (const p of [a, b]) { const s = await p.act('stand'); assert.deepEqual([s.mode, s.spot], ['walk', '']); near(s.y, 0, .01, 'feet on the ground'); assert.ok(world.clear(s.x, s.z, s.y)); }
});

test('a cycle needs a rack, is faster and can be left anywhere', async t => {
  const a = await join(t, 3), b = await join(t, 4, {at: [2, -9]});
  assert.equal((await b.act('mount:rack')).mode, 'walk', 'too far away');
  assert.ok(await b.walkTo(8, -7.5, 1), `on the way, at ${b.me.x}, ${b.me.z}`);
  await b.stop();
  assert.equal((await b.act('mount:rack')).mode, 'cycle');
  await b.run(768, 1, 150);
  near(Math.hypot(b.me.vx, b.me.vz), 9, .3, 'speed');
  await until(() => a.sees(b).mode === 'cycle', 'the cycle on the other screen');
  assert.equal((await b.act('dismount')).mode, 'walk');
  assert.equal((await b.act('drive')).mode, 'walk', 'unknown actions do nothing');
});
