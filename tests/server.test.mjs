// Several players on the real local server, on the small campus of world.mjs.
import test from 'node:test';
import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import './hooks.mjs';
const {Bot, wait, until} = await import('./bot.mjs');
const {campus} = await import('../shared/physics.mjs');
const {BUGGY_COUNT, sampleBuggy} = await import('../shared/buggy.mjs');

const port = 4303, origin = 'http://127.0.0.1:' + port, world = campus();
const server = spawn(process.execPath, ['--import', './tests/hooks.mjs', 'scripts/play.mjs', '--local'], {env: {...process.env, PEOPLEOFMIT_PLAY_PORT: String(port), PLAZA_DB: ':memory:'}, stdio: ['ignore', 'pipe', 'inherit']});
await once(server.stdout, 'data');
test.after(() => server.kill());
const bots = [];
const join = async (account, body) => { const b = await new Bot(origin, world).join('/join?account=' + account, body); bots.push(b); return b; };
const near = (a, b, d, text = '') => assert.ok(Math.abs(a - b) <= d, `${text}: ${a} is not ${b}`);
const gap = (a, b) => Math.hypot(a.x - b.x, a.z - b.z);

test('only public files are served', async () => {
  for (const path of ['/', '/classic', '/home', '/game/main.js', '/shared/room.mjs', '/play.js', '/three/build/three.module.js', '/fonts/plus-jakarta-sans.woff2']) assert.equal((await fetch(origin + path)).status, 200, path);
  for (const path of ['/data/pilot.sqlite', '/package.json', '/.env', '/scripts/play.mjs', '/game/', '/game', '/game/..%2fpackage.json', '/game/%2e%2e/package.json', '/shared/.hidden.mjs', '/shared//room.mjs', '/world/build.py', '/tests/world.mjs', '/public/world/../../package.json', '/game/main.js.map', '/three/build/../../../package.json'])
    assert.equal((await fetch(origin + path)).status, 404, path);
  const page = await fetch(origin + '/');
  assert.match(await page.text(), /The MIT Game/);
  const first = await fetch(origin + '/game/main.js'), again = await fetch(origin + '/game/main.js', {headers: {'if-none-match': first.headers.get('etag')}});
  assert.equal(first.headers.get('cache-control'), 'no-cache');
  assert.equal(again.status, 304);
  assert.match((await fetch(origin + '/game/main.js?h=12ab34cd')).headers.get('cache-control'), /immutable/);
});

test('prediction and server agree exactly while walking, sprinting and jumping', async () => {
  const a = await join(1, {look: 'm1.2'}), b = await join(2);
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
  near(b.sees(a).x, a.me.x, .01, 'both screens agree');
});

test('extra ticks, old messages and nonsense gain nothing', async () => {
  const [a] = bots, from = {...a.me}, started = Date.now();
  for (let i = 0; i < 40; i++) a.send({runs: [[250, 768, 1]]});
  await a.answered();
  const allowed = (Date.now() - started) / 1000 * 7.2 + 60 * .144 + .5;
  assert.ok(gap(a.me, from) <= allowed, `${gap(a.me, from)} m in ${Date.now() - started} ms`);
  const at = {...a.me};
  a.pending.length = 0;
  for (const bad of [{runs: [[5, 2000, 0]]}, {runs: 'x'}, {runs: [[1e9, 0, 0]]}, {runs: Array(100).fill([1, 0, 0])}, {x: 500, z: 500, runs: []}]) a.send(bad);
  a.ws.send(JSON.stringify({type: 'input', seq: 1, runs: [[50, 0, 1]]}));
  await a.answered();
  assert.ok(gap(a.me, at) < 1.2, 'only the rest of the movement, ' + gap(a.me, at));
  const c = await join(12);
  c.ws.send('null');
  await until(() => c.closed, 'the socket to be closed');
  assert.equal((await fetch(origin + '/status')).status, 200, 'the server survives');
});

test('a seat takes one player and lets him stand up again', async () => {
  const [a, b] = bots;
  for (const p of [a, b]) p.seat = p === a ? [-2.5, 32.9] : [-1.4, 32.7];
  const go = async p => { for (const [x, z] of [[-6, 0], [-6, 28], p.seat]) assert.ok(await p.walkTo(x, z, .35), `on the way to ${x}, ${z}, at ${p.me.x}, ${p.me.z}`); await p.stop(); };
  assert.equal((await b.act('sit:seat-5')).mode, 'walk', 'too far away');
  await Promise.all([go(a), go(b)]);
  const seated = await a.act('sit:seat-5');
  assert.equal(seated.spot, 'seat-5');
  assert.deepEqual([seated.mode, seated.y], ['sit', .45]);
  near(Math.cos(seated.yaw), 1, 1e-9, 'faces south');
  assert.equal((await b.act('sit:seat-5')).mode, 'walk', 'occupied');
  const other = await b.act('sit');
  assert.ok(other.mode === 'sit' && other.spot !== 'seat-5', 'the nearest free seat');
  a.send({runs: [[20, 0, 1]]});
  await a.answered();
  assert.equal(a.me.x, seated.x, 'nobody walks while sitting');
  for (const p of [a, b]) { const s = await p.act('stand'); assert.deepEqual([s.mode, s.spot], ['walk', '']); near(s.y, 0, .01, 'feet on the ground'); }
});

test('a cycle needs a rack, is faster and can be left anywhere', async () => {
  const [, b] = bots;
  assert.equal((await b.act('mount:rack')).mode, 'walk', 'too far away');
  assert.ok(await b.walkTo(-6, 28) && await b.walkTo(-6, 6) && await b.walkTo(8, 7.5, 1));
  await b.stop();
  assert.equal((await b.act('mount:rack')).mode, 'cycle');
  await b.run(768, 1, 150);
  near(Math.hypot(b.me.vx, b.me.vz), 9, .3, 'speed');
  await until(() => bots[0].sees(b).mode === 'cycle', 'the cycle on the other screen');
  assert.equal((await b.act('dismount')).mode, 'walk');
  assert.equal((await b.act('drive')).mode, 'walk', 'unknown actions do nothing');
});

test('buggies: stop, board, ride, get off', async () => {
  const [a, b] = bots;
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

test('a dropped connection continues at the same place', async () => {
  const [a] = bots;
  await a.run(256, 0, 30);
  await a.stop();
  const {x, z} = a.me;
  await a.close();
  await a.connect();
  near(a.me.x, x, 1e-9); near(a.me.z, z, 1e-9);
  await a.run(512, 0, 10);
});

test('blocked players disappear for each other, the old game stays apart', async () => {
  const [a, b] = bots;
  assert.equal((await a.post('/account', {type: 'block', target: b.id})).status, 200);
  await until(() => !a.sees(b) && !b.sees(a), 'both to disappear');
  await a.run(0, 0, 10);
  assert.ok(!b.sees(a));
  await a.post('/account', {type: 'unblock', target: b.id});
  await until(() => a.sees(b) && b.sees(a), 'both to come back');
  const old = new Bot(origin, world);
  await old.join('/join?account=7', {}, undefined);
  assert.equal(old.full.players.length, 1);
  assert.ok(!a.sees(old));
  old.ws.close();
  const looks = await a.post('/account', {type: 'look', look: 'k9.z'});
  assert.equal(looks.status, 200);
  await until(() => b.sees(a).look === 'k9.z', 'the new look');
  assert.equal((await a.post('/account', {type: 'look', look: '<img>'})).status, 400);
});

test('test tools are for demo accounts on this computer; the shop checks the distance', async () => {
  const [a] = bots;
  assert.equal((await a.post('/intent', {type: 'use', item: 'chai'})).status, 400, 'far from the counter');
  assert.equal((await a.post('/owner', {type: 'kit'})).status, 200);
  assert.equal((await a.post('/owner', {type: 'visit', destination: {x: 0, z: -11}})).status, 200);
  await until(() => gap(a.me, {x: 0, z: -11}) < 3, 'arrival');
  const intent = await a.post('/intent', {type: 'use', item: 'chai'});
  assert.equal(intent.status, 200);
  const used = await a.post('/confirm', {intent: intent.body.id});
  assert.equal(used.body.meters.chai, 1);
  await until(() => a.me.effect.chai === 1, 'the effect in the room');
  const guest = new Bot(origin, world);
  await guest.join('/join', {collegeId: 'TEST9000123', fullName: 'Asha Rao', look: 'g1'});
  assert.equal((await guest.post('/owner', {type: 'visit', destination: 'ab3'})).status, 400, 'a normal account');
  guest.ws.close();
});

test('a party moves together and a room takes sixteen', async () => {
  const [a] = bots;
  assert.equal((await a.post('/party', {type: 'move', room: 'plaza-2'})).status, 200);
  await until(() => a.full.room === 'plaza-2', 'the new room');
  assert.equal(a.players.size, 1);
  near(Math.hypot(a.me.x, a.me.z), 6.8, 1.2, 'arrives in the ring');
  await a.post('/party', {type: 'move', room: 'plaza-1'});
  await until(() => a.full.room === 'plaza-1', 'the way back');
  const crowd = await Promise.all([3, 4, 5, 6, 8, 9, 10, 11].map(i => join(i)));
  await until(() => a.players.size >= 10, 'the crowd');
  await Promise.all(crowd.map((c, i) => c.run(i * 128, i % 2, 40)));
  await until(() => crowd.every(c => gap(a.sees(c), c.me) < .01), 'everybody in the right place');
});
