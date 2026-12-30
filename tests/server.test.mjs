// The local server: files, movement protocol, cheating and lost connections.
import test from 'node:test';
import assert from 'node:assert/strict';
import {gap, local, near, until} from './local.mjs';
const {origin, join} = await local(4303);

test('only public files are served', async () => {
  for (const path of ['/', '/classic', '/home', '/game/main.js', '/shared/room.mjs', '/play.js', '/three/build/three.module.js', '/fonts/plus-jakarta-sans.woff2']) assert.equal((await fetch(origin + path)).status, 200, path);
  for (const path of ['/data/pilot.sqlite', '/package.json', '/.env', '/scripts/play.mjs', '/game/', '/game', '/game/..%2fpackage.json', '/game/%2e%2e/package.json', '/shared/.hidden.mjs', '/shared//room.mjs', '/world/build.py', '/tests/world.mjs', '/public/world/../../package.json', '/game/main.js.map', '/public/ui/../../package.json', '/public/assets/', '/three/build/../../../package.json'])
    assert.equal((await fetch(origin + path)).status, 404, path);
  const page = await fetch(origin + '/');
  assert.match(await page.text(), /The MIT Game/);
  const first = await fetch(origin + '/game/main.js'), again = await fetch(origin + '/game/main.js', {headers: {'if-none-match': first.headers.get('etag')}});
  assert.equal(first.headers.get('cache-control'), 'no-cache');
  assert.equal(again.status, 304);
  assert.match((await fetch(origin + '/game/main.js?h=12ab34cd')).headers.get('cache-control'), /immutable/);
});

test('prediction and server agree exactly while walking, sprinting and jumping', async t => {
  const a = await join(t, 1, {look: 'm1.2'}), b = await join(t, 2);
  assert.equal(a.me.look, 'm1.2');
  near(Math.hypot(a.me.x, a.me.z), 6.8, 1.2, 'spawn ring');
  assert.ok(gap(a.me, b.me) > 1);
  await until(() => a.sees(b), 'the other player');
  const end = await a.run(256, 1, 60);
  assert.ok(Math.hypot(end.x - a.me.x, end.z - a.me.z, end.y - a.me.y) < 1e-9, 'no correction needed');
  a.send({runs: [[1, 256, 3], [9, 256, 1]]});
  await a.answered();
  assert.equal(a.me.air, true, 'in the air');
  await until(() => b.sees(a).air, 'the jump on the other screen');
  assert.ok(b.sees(a).trail.length >= 2, 'path of the jump');
  assert.ok(b.sees(a).seq === undefined && b.sees(a).positionProof === undefined, 'private fields stay private');
  await a.run(-1, 0, 50);
  assert.deepEqual([a.me.air, a.me.vx, a.me.vz], [false, 0, 0]);
  await until(() => gap(b.sees(a), a.me) < .01, 'both screens to agree');
});

test('extra ticks, old messages and nonsense gain nothing', async t => {
  const a = await join(t, 3), from = {...a.me}, started = Date.now();
  await a.run(-1, 0, 5);
  for (let i = 0; i < 40; i++) a.send({runs: [[250, 768, 1]]});
  await a.answered();
  const allowed = (Date.now() - started) / 1000 * 7.2 + 60 * .144 + .5;
  assert.ok(gap(a.me, from) > 1 && gap(a.me, from) <= allowed, `${gap(a.me, from)} m in ${Date.now() - started} ms`);
  const at = {...a.me};
  a.pending.length = 0;
  for (const bad of [{runs: [[5, 2000, 0]]}, {runs: 'x'}, {runs: [[1e9, 0, 0]]}, {runs: Array(100).fill([1, 0, 0])}, {x: 500, z: 500, runs: []}]) a.send(bad);
  a.ws.send(JSON.stringify({type: 'input', seq: 1, runs: [[50, 0, 1]]}));
  await a.answered();
  assert.ok(gap(a.me, at) < 1.2, 'only the rest of the movement, ' + gap(a.me, at));
  const c = await join(t, 4);
  c.ws.send('null');
  await until(() => c.closed, 'the socket to be closed');
  assert.equal((await fetch(origin + '/status')).status, 200, 'the server survives');
});

test('a dropped connection continues at the same place', async t => {
  const a = await join(t, 5);
  await a.run(256, 0, 30);
  await a.stop();
  const {x, z} = a.me;
  await a.close();
  await a.connect();
  near(a.me.x, x, 1e-9); near(a.me.z, z, 1e-9);
  const end = await a.run(512, 0, 10);
  assert.ok(gap(end, a.me) < 1e-9 && gap(a.me, {x, z}) > .3, 'and can walk on');
});
