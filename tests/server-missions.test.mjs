// The local server: missions with records and rewards, menus, quick messages, driving.
import test from 'node:test';
import assert from 'node:assert/strict';
import {local, near, until, wait} from './local.mjs';
import {driveCode} from '../shared/movement-core.mjs';
const {join} = await local(4310);
const claim = (bot, more) => bot.post('/mission', {type: 'finish', ...more});

test('a night run is booked once, appears in the table and pays only new stars', async t => {
  const a = await join(t, 1), b = await join(t, 2), home = {id: 'perm-time', variant: '16.sp', time: 12.5, score: 800};
  assert.deepEqual(a.full.can, ['missions', 'say']);
  assert.match((await claim(a, home)).body.error, /not started/);
  const started = Date.now(), me = await a.act('mission:perm-time.16.sp');
  near(Math.hypot(me.x - 3, me.z - 5), 0, 4, 'start');
  assert.equal(me.run.id, 'perm-time');
  assert.match((await claim(a, home)).body.error, /did not reach/);
  assert.ok(await a.walkTo(-23, 7.5, .6), `way home, at ${a.me.x}, ${a.me.z}`);
  await until(() => a.me.run.done, 'the arrival');
  assert.match((await claim(a, home)).body.error, /does not fit/, 'too fast to be true');
  // A second, slower run.
  await a.act('mission:perm-time.16.sp');
  const again = Date.now();
  assert.ok(again > started);
  await wait(12600);
  assert.ok(await a.walkTo(-23, 7.5, .6));
  await until(() => a.me.run.done, 'the second arrival');
  const time = (a.me.run.done - a.me.run.at) / 1000 - 3, [one, two] = await Promise.all([claim(a, {...home, time}), claim(a, {...home, time})]);
  assert.equal(one.status, 200, JSON.stringify(one.body));
  assert.deepEqual([one.body.best, one.body.stars, one.body.xp, one.body.coins], [800, 2, 45, 10]);
  assert.deepEqual(two.body, one.body, 'a repeated claim gets the same answer');
  assert.equal((await a.post('/account')).body.balance, 130);
  const table = (await b.post('/mission', {type: 'records', id: 'perm-time'})).body.records;
  assert.deepEqual(table, [{name: 'Student 1', value: 800, stars: 2, self: false, rank: 1}]);
  await b.post('/account', {type: 'block', target: 1});
  assert.deepEqual((await b.post('/mission', {type: 'records', id: 'perm-time'})).body.records, [], 'blocked players are hidden');
  assert.equal((await a.post('/mission', {type: 'mine'})).body.best['perm-time'].v, 800);
  for (const bad of [{type: 'records', id: "x'"}, {type: 'records'}, {type: 'nothing'}, {}]) assert.equal((await a.post('/mission', bad)).status, 400);
});

test('a driver has a buggy, gets out when the shift ends, and others see him drive', async t => {
  const a = await join(t, 3), b = await join(t, 4);
  assert.equal((await a.act('mission:temple-run.ab3')).run, null, 'no ground there on the small campus');
  const start = {...await a.act('mission:buggy-shift')};
  assert.equal(start.mode, 'drive');
  await a.run(driveCode(0, 1), 0, 75);
  assert.ok(Math.hypot(a.me.vx, a.me.vz) > 2.5 && Math.hypot(a.me.x - start.x, a.me.z - start.z) > 2, 'rolls');
  await until(() => b.sees(a).mode === 'drive', 'the buggy on the other screen');
  assert.equal((await a.act('sit')).mode, 'drive', 'no other action behind the wheel');
  const out = await a.act('mission:end');
  assert.deepEqual([out.mode, out.run], ['walk', null]);
  const fast = {...await a.act('mission:perm-time.16.sp')};
  assert.equal(fast.rush, 0, 'the quick legs belong to the races');
});

test('ordering at a counter: menu, price, bag, eating in public', async t => {
  const a = await join(t, 5, {at: [0, 10.6]}), b = await join(t, 6);
  const order = (bot, item, type = 'purchase') => bot.post('/intent', {type, item});
  assert.match((await order(b, 'chai')).body.error, /Walk to a counter/);
  for (const [item, text] of [['masala-dosa', /not sold here/], ['constructor', /Unknown/], [7, /Unknown/], ['samosa', /not sold/]]) assert.match((await order(a, item)).body.error, text, String(item));
  const intent = (await order(a, 'chai')).body;
  assert.deepEqual([intent.price, intent.name], [10, 'Chai']);
  assert.equal((await b.post('/confirm', {intent: intent.id})).status, 400, 'the order of somebody else');
  const [paid, twice] = await Promise.all([a.post('/confirm', {intent: intent.id}), a.post('/confirm', {intent: intent.id})]);
  assert.deepEqual([paid.body.balance, paid.body.inventory.chai, twice.body.balance], [110, 1, 110], 'paid once');
  const left = (await order(a, 'noodles')).body;
  assert.equal((await b.post('/owner', {type: 'visit', destination: {x: 0, z: 14}})).status, 200);
  assert.ok(await a.walkTo(0, 2, .8));
  assert.match((await a.post('/confirm', {intent: left.id})).body.error, /Go back/);
  const sip = (await order(a, 'chai', 'use')).body;
  const used = (await a.post('/confirm', {intent: sip.id})).body;
  assert.deepEqual([used.inventory.chai, used.lastUsed], [0, 'chai'], 'away from the counter');
  await until(() => b.sees(a)?.effect.carry === 'cup' && b.sees(a).effect.useEnd > Date.now(), 'the cup on the other screen');
  assert.match((await a.post('/confirm', {intent: (await order(a, 'chai', 'use')).body.id})).body.error, /One thing/);
  assert.match((await order(a, 'umbrella', 'use')).body.error, /keepsake/);
});

test('quick messages reach the others and cannot be spammed', async t => {
  const a = await join(t, 7), b = await join(t, 8);
  a.send({runs: [], say: 3});
  await until(() => b.sees(a).say === 3 && b.sees(a).sayEnd > Date.now(), 'the message');
  for (const say of [4, 99, -1, 'x']) a.send({runs: [], say});
  await a.answered();
  await wait(150);
  assert.equal(b.sees(a).say, 3, 'too soon or unknown');
});
