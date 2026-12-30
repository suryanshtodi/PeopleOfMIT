// Protocol 2 on the real Worker and Durable Objects, run by Wrangler on this computer. The small campus of world.mjs
// is bundled in, and nothing is watched, so other work in this folder cannot restart the Worker in the middle.
import test from 'node:test';
import assert from 'node:assert/strict';
import {createHash, randomBytes} from 'node:crypto';
import {build} from 'esbuild';
import {unstable_dev} from 'wrangler';
import {mkdir, readFile, rm, writeFile} from 'node:fs/promises';
import {resolve} from 'node:path';
import './hooks.mjs';
import {freePort} from './port.mjs';
const {Bot, wait, until} = await import('./bot.mjs');
const {campus} = await import('../shared/physics.mjs');

const DATA = ['ground-data', 'solids-data', 'trunks-data', 'spots-data', 'drive'];
const bundle = await build({entryPoints: ['cloudflare/worker.mjs'], bundle: true, write: false, format: 'esm', target: 'es2022', external: ['cloudflare:workers'], logLevel: 'error', plugins: [{name: 'small campus', setup(b) {
  b.onResolve({filter: /\.\/(?:[\w]+-data|drive)\.mjs$/}, args => /[\\/]shared[\\/]/.test(args.importer) ? {path: args.path.replace(/^.*\/|\.mjs$/g, ''), namespace: 'small'} : null);
  b.onLoad({filter: /.*/, namespace: 'small'}, async ({path}) => {
    assert.ok(DATA.includes(path), path);
    return {contents: Object.entries(await import(`../shared/${path}.mjs`)).map(([k, v]) => `export const ${k}=${JSON.stringify(v)};`).join('\n')};
  });
}}]});
const port = await freePort(), origin = 'http://127.0.0.1:' + port, key = () => randomBytes(24).toString('base64url'), hash = v => createHash('sha256').update(v).digest('base64url');
const passes = [key(), key(), key()], owner = key();
const folder = resolve('.wrangler/test-hosted-' + port), staging = JSON.parse(await readFile('wrangler.jsonc', 'utf8'));
await mkdir(folder, {recursive: true});
await writeFile(folder + '/worker.js', bundle.outputFiles[0].text);
await writeFile(folder + '/wrangler.json', JSON.stringify({name: 'test-hosted', main: 'worker.js', no_bundle: true, compatibility_date: staging.compatibility_date, durable_objects: staging.env.staging.durable_objects, migrations: staging.env.staging.migrations}));
const server = await unstable_dev(folder + '/worker.js', {config: folder + '/wrangler.json', ip: '127.0.0.1', port, persist: false, local: true, logLevel: 'error', experimental: {disableExperimentalWarning: true},
  vars: {ALLOWED_ORIGIN: origin, PLAYTEST_ORIGIN: '', PLAZA_REALTIME_SECRET: key(), PLAZA_OWNER_HASH: hash(owner), PLAZA_PASSES: JSON.stringify(passes.map(p => ({hash: hash(p), student: false})))}});
test.after(async () => { await server.stop(); await rm(folder, {recursive: true, force: true}).catch(() => {}); });
const world = campus(), near = (a, b, d, text = '') => assert.ok(Math.abs(a - b) <= d, `${text}: ${a} is not ${b}`), gap = (a, b) => Math.hypot(a.x - b.x, a.z - b.z);
const join = (pass, extra = {}, version = 2) => new Bot(origin, world, 340).join('/join', {pass, adult: true, fullName: 'Asha Rao', ...extra}, version);
let a, b;

test('two invites meet in one room; prediction matches the Durable Object', async () => {
  assert.equal((await new Bot(origin, world).post('/join', {pass: key(), adult: true, fullName: 'Asha Rao'})).status, 403);
  a = await join(passes[0], {look: 'm1.2'}); b = await join(passes[1]);
  await until(() => a.sees(b) && b.sees(a), 'each other');
  assert.equal(a.full.interval, 333);
  assert.equal(b.sees(a).look, 'm1.2');
  near(Math.hypot(a.me.x, a.me.z), 6.8, 1.2, 'spawn ring');
  const end = await a.run(256, 1, 60);
  assert.ok(Math.hypot(end.x - a.me.x, end.y - a.me.y, end.z - a.me.z) < 1e-9, 'no correction needed');
  await until(() => gap(b.sees(a), a.me) < .01, 'the same place on the other screen');
  assert.deepEqual(b.sees(a).trail.map(t => t[0]), [180, 100], 'start and middle of the last nine ticks');
  await a.stop();
});
test('a flood of messages neither moves faster nor breaks the room', async () => {
  const from = {...a.me}, started = Date.now();
  for (let i = 0; i < 60; i++) a.send({runs: [[250, 768, 1]]});
  await wait(700);
  a.pending.length = 0;
  a.send({runs: []});
  await a.answered();
  assert.ok(gap(a.me, from) <= (Date.now() - started) / 1000 * 7.2 + 60 * .144 + .5, 'distance ' + gap(a.me, from));
  assert.equal(a.closed, null);
  await wait(2200);
  await a.stop();
});
test('the counter needs a signed position from the room', async () => {
  const buy = (bot, proof) => bot.post('/intent', {type: 'purchase', item: 'chai'}, proof ? {'x-plaza-position': proof} : {});
  assert.equal((await buy(b)).status, 400, 'no proof');
  const ask = async bot => { bot.proof = ''; bot.ws.send(JSON.stringify({type: 'proof'})); return until(() => bot.proof, 'a proof'); };
  assert.equal((await buy(b, await ask(b))).status, 400, 'far away');
  assert.ok(await b.walkTo(0, 10.2, .6), `at ${b.me.x}, ${b.me.z}`);
  await b.stop();
  const proof = await ask(b);
  assert.equal((await buy(a, proof)).status, 400, 'the proof of somebody else');
  const intent = await buy(b, proof);
  assert.equal(intent.status, 200, JSON.stringify(intent.body));
  assert.equal((await b.post('/confirm', {intent: intent.body.id}, {'x-plaza-position': proof})).body.inventory.chai, 1);
});
test('a mission is booked only with the run the room has signed', async () => {
  assert.deepEqual(a.full.can.slice().sort(), ['missions', 'say']);
  const proof = async bot => { bot.proof = ''; bot.ws.send(JSON.stringify({type: 'proof'})); return until(() => bot.proof, 'a proof'); };
  const claim = async (bot, signed, more) => bot.post('/mission', {type: 'finish', id: 'perm-time', variant: '16.sp', time: 12.5, score: 800, ...more}, signed ? {'x-plaza-position': signed} : {});
  const started = Date.now();
  await a.act('mission:perm-time.16.sp');
  assert.match((await claim(a, await proof(a))).body.error, /did not reach/);
  await wait(Math.max(0, 12600 - (Date.now() - started)));
  assert.ok(await a.walkTo(-23, 7.5, .6), `way home, at ${a.me.x}, ${a.me.z}`);
  await until(() => a.me.run.done, 'the arrival');
  const time = (a.me.run.done - a.me.run.at) / 1000 - 3, signed = await proof(a);
  assert.equal((await claim(a, '', {time})).status, 400, 'nothing without a proof');
  assert.equal((await claim(b, signed, {time})).status, 400, 'the run of somebody else');
  const won = await claim(a, signed, {time});
  assert.equal(won.status, 200, JSON.stringify(won.body));
  assert.deepEqual([won.body.best, won.body.stars], [800, 2]);
  assert.deepEqual((await claim(a, signed, {time})).body, won.body, 'booked once');
  const [row] = (await b.post('/mission', {type: 'records', id: 'perm-time'})).body.records;
  assert.deepEqual([row.value, row.stars, row.self, row.rank], [800, 2, false, 1]);
  await a.act('mission:end');
});
test('looks travel, seats are taken once', async () => {
  assert.equal((await a.post('/account', {type: 'look', look: 'z.7'})).status, 200);
  await until(() => b.sees(a).look === 'z.7', 'the new look');
  const host = await join(owner);
  assert.equal(host.room, 'studio');
  assert.equal((await host.post('/owner', {type: 'visit', destination: {x: -2.5, z: -32.6}})).status, 200);
  await until(() => gap(host.me, {x: -2.5, z: -32.6}) < 2, 'the landing');
  const seated = await host.act('sit:seat-5');
  assert.deepEqual([seated.mode, seated.spot], ['sit', 'seat-5']);
  assert.equal((await host.act('stand')).mode, 'walk');
  assert.equal((await a.post('/owner', {type: 'visit', destination: 'sp'})).status, 403, 'guests have no tools');
  host.ws.close();
});
test('a dropped connection continues at the same place', async () => {
  const {x, z} = a.me, others = b.messages;
  await a.close();
  await until(() => !b.sees(a) || b.messages > others, 'the departure');
  a.ticket = (await a.post('/realtime-token')).body.token;
  await a.connect();
  near(a.me.x, x, 1e-9, 'x'); near(a.me.z, z, 1e-9, 'z');
  await wait(340);                                   // ticks are only accepted as they pass in real time
  const end = await a.run(0, 0, 17);
  assert.ok(Math.hypot(end.x - a.me.x, end.z - a.me.z) < 1e-9);
  await until(() => b.sees(a), 'the return');
});
test('the old game and the new one share a room without seeing each other', async () => {
  const old = await join(passes[2], {}, 1);
  assert.equal(old.full.players.length, 1);
  assert.ok(old.full.positionProof, 'the old protocol is unchanged');
  old.ws.send(JSON.stringify({type: 'input', seq: 1, x: 1, z: 0, sprint: false}));
  await wait(400);
  assert.ok(!a.sees(old));
  assert.equal(a.players.size, 2);
  old.ws.close();
});
test('blocking hides both, changing rooms moves the connection', async () => {
  assert.equal((await a.post('/account', {type: 'block', target: b.id})).status, 200);
  await until(() => !b.sees(a), 'the blocked player to disappear');
  await until(() => !a.sees(b), 'both directions');
  assert.equal((await a.post('/party', {type: 'move', room: 'plaza-3'})).status, 200);
  await until(() => a.moved && a.full?.room === 'plaza-3', 'the new room');
  assert.equal(a.players.size, 1);
  assert.equal((await a.post('/leave')).status, 200);
  await until(() => a.closed, 'the end of the session');
});
