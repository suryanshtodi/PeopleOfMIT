// The local server: riding the campus buggies.
import test from 'node:test';
import assert from 'node:assert/strict';
import {gap, local, until, wait, world} from './local.mjs';
const {BUGGY_COUNT, sampleBuggy} = await import('../shared/buggy.mjs');
const {join} = await local(4307);

test('buggies: stop, board, ride, get off', async t => {
  const a = await join(t, 1), b = await join(t, 2);
  assert.equal((await a.act('board:0')).mode, 'walk', 'none here');
  const waiting = await until(() => { for (let i = 0; i < BUGGY_COUNT; i++) { const v = sampleBuggy(i, Date.now() / 1000); if (v.stopped && v.dwellLeft > 3) return v; } }, 'a waiting buggy', 25000);
  for (const p of [a, b]) { const s = await p.act('stop:' + waiting.atStop.id); assert.ok(gap(s, waiting) < 8, 'at the stop'); }
  const [r, q] = [await a.act('board:' + waiting.index), await b.act('board:' + waiting.index)];
  assert.deepEqual([r.mode, q.mode], ['ride', 'ride']);
  assert.notEqual(r.buggySeat, q.buggySeat);
  await until(() => !sampleBuggy(waiting.index, Date.now() / 1000).stopped, 'departure', 12000);
  await wait(1500);
  a.send({runs: []});
  await a.answered();
  assert.ok(gap(a.me, r) > 1, 'carried along');
  for (const p of [a, b]) { const s = await p.act('alight'); assert.equal(s.mode, 'walk'); assert.ok(world.clear(s.x, s.z, s.y)); }
});
