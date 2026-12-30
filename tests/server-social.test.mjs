// The local server: who sees whom, the shop, test tools, parties and full rooms.
import test from 'node:test';
import assert from 'node:assert/strict';
import {Bot, gap, local, near, until, wait, world} from './local.mjs';
const {origin, join} = await local();

test('blocked players disappear for each other, the old game stays apart', async t => {
  const a = await join(t, 1), b = await join(t, 2);
  await until(() => a.sees(b), 'each other');
  assert.equal((await a.post('/account', {type: 'block', target: b.id})).status, 200);
  await until(() => !a.sees(b) && !b.sees(a), 'both to disappear');
  await a.run(0, 0, 10);
  assert.ok(!b.sees(a));
  await a.post('/account', {type: 'unblock', target: b.id});
  await until(() => a.sees(b) && b.sees(a), 'both to come back');
  const old = await new Bot(origin, world).join('/join?account=7', {}, 1);
  t.after(() => old.post('/leave'));
  assert.equal(old.full.players.length, 1);
  assert.ok(!a.sees(old));
  assert.equal((await a.post('/account', {type: 'look', look: 'k9.z'})).status, 200);
  await until(() => b.sees(a).look === 'k9.z', 'the new look');
  assert.equal((await a.post('/account', {type: 'look', look: '<img>'})).status, 400);
});

test('the shop checks the distance, and everybody sees what was eaten', async t => {
  const a = await join(t, 3), b = await join(t, 4);
  assert.equal((await a.post('/intent', {type: 'purchase', item: 'chai'})).status, 400, 'far from the counter');
  assert.equal((await a.post('/owner', {type: 'kit'})).status, 200);
  assert.equal((await a.post('/owner', {type: 'visit', destination: {x: 0, z: 11}})).status, 200);
  await until(() => gap(a.me, {x: 0, z: 11}) < 3, 'arrival');
  await wait(150);                                   // the notice about the restock is out, so only the meal can cause the next one
  const intent = await a.post('/intent', {type: 'use', item: 'chai'});
  assert.equal(intent.status, 200);
  assert.equal((await a.post('/confirm', {intent: intent.body.id})).body.meters.chai, 1);
  await until(() => a.me.effect.chai === 1 && b.sees(a).effect.chai === 1, 'the effect in the room');
});

test('test tools are for demo accounts on this computer', async t => {
  const guest = await new Bot(origin, world).join('/join', {collegeId: 'TEST9000123', fullName: 'Asha Rao', look: 'g1'});
  t.after(() => guest.post('/leave'));
  assert.equal(guest.me.look, 'g1');
  for (const type of ['visit', 'kit', 'recover']) assert.equal((await guest.post('/owner', {type, destination: 'ab3'})).status, 400, type);
});

test('a party moves together and a room takes sixteen', async t => {
  const a = await join(t, 5);
  assert.equal((await a.post('/party', {type: 'move', room: 'plaza-2'})).status, 200);
  await until(() => a.full.room === 'plaza-2', 'the new room');
  assert.equal(a.players.size, 1);
  near(Math.hypot(a.me.x, a.me.z), 6.8, 1.2, 'arrives in the ring');
  await a.post('/party', {type: 'move', room: 'plaza-1'});
  await until(() => a.full.room === 'plaza-1', 'the way back');
  // Accounts of the other tests have left; fifteen more fill the room and the next one opens another.
  const crowd = await Promise.all([1, 2, 3, 4, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16].map(i => join(t, i)));
  await until(() => a.players.size === 16, 'the crowd');
  await Promise.all(crowd.map((c, i) => c.run(i * 68, i % 2, 40)));
  await until(() => crowd.every(c => gap(a.sees(c), c.me) < .01), 'everybody in the right place');
  const late = await new Bot(origin, world).join('/join', {collegeId: 'TEST9000124', fullName: 'Diya Rao'});
  t.after(() => late.post('/leave'));
  assert.equal(late.room, 'plaza-2');
});
