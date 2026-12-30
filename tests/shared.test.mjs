import test from 'node:test';
import assert from 'node:assert/strict';
import {DAY_MS, gameDay, gameTime, strike, untilHour, weather} from '../shared/clock.mjs';
import {CATEGORIES, PLACES, areaName, findPlaces, nearestPlace, place} from '../shared/places.mjs';
import {createSpots, isSeat, spots} from '../shared/seats.mjs';
import {BUGGY_COUNT, BUGGY_CYCLE_SEC, BUGGY_SPEED_MPS, BUGGY_STOP_WORLD, getBuggySchedule, passenger, sampleBuggy, transit} from '../shared/buggy.mjs';
import {campus} from '../shared/physics.mjs';
import {createPlayer, act, landing, spawn} from '../shared/room.mjs';
import {validLook} from '../shared/look.mjs';

test('one game day is 48 minutes and nights pass faster', () => {
  assert.equal(gameTime(0), 0);
  assert.ok(Math.abs(gameTime(DAY_MS / 2) - 12) < 1e-9);
  let last = -1, light = 0;
  for (let i = 0; i < 1000; i++) { const h = gameTime(i / 1000 * DAY_MS); assert.ok(h > last); last = h; if (h >= 6 && h < 18.5) light++; }
  assert.ok(light > 580, 'daylight share ' + light / 1000);
  const now = 1.8e12;
  assert.ok(Math.abs(gameTime(now + untilHour(now, 18)) - 18) < .001);
  assert.equal(gameDay(DAY_MS * 3 + 1), 3);
});
test('weather is repeatable, smooth and mostly dry', () => {
  let dry = 0, wet = 0, storm = 0, last = weather(0);
  for (let i = 1; i <= 40000; i++) {
    const w = weather(i * 5000);
    for (const [key, value] of Object.entries(w)) { assert.ok(value >= 0 && value <= 1, key); assert.ok(Math.abs(value - last[key]) < .5, `${key} jumps at ${i}`); }
    if (w.cloud < .6) dry++;
    if (w.rain > .05) { wet++; assert.ok(w.cloud > .5, 'rain from a blue sky'); }
    if (w.thunder > .3) storm++;
    last = w;
  }
  assert.ok(dry > 22000 && wet > 3000 && wet < 11000 && storm > 200, `${dry} ${wet} ${storm}`);
  assert.deepEqual(weather(1.8e12), weather(1.8e12));
  for (let i = 0, found = 0; i < 5000; i++) { const s = strike(i * 9000); if (s) { found++; assert.ok(s.age >= 0 && s.age < 18 && weather(i * 9000 - s.age * 1000).thunder >= .3); } if (i === 4999) assert.ok(found > 5); }
});
test('places are complete, unique and reachable on the current map', () => {
  assert.equal(new Set(PLACES.map(p => p.id)).size, PLACES.length);
  for (let i = 1; i <= 23; i++) assert.ok(place('b' + i), 'hostel block ' + i);
  for (const id of ['ab1', 'ab2', 'ab3', 'ab4', 'ab5', 'fc1', 'fc2', 'sp', 'sports-park']) assert.ok(place(id), id);
  const boys = [5, 6, 9, 10, 14, 15, 16, 17, 18, 19, 20, 23];
  for (let i = 1; i <= 23; i++) assert.equal(place('b' + i).for, boys.includes(i) ? 'boys' : 'girls', 'block ' + i);
  for (const p of PLACES) { assert.ok(p.cat in CATEGORIES || CATEGORIES.some?.(c => c.id === p.cat || c === p.cat), p.cat); assert.ok(p.desc.length > 10); const at = landing(p.id, []); assert.ok(at, 'no landing at ' + p.id); assert.ok(campus().support(at.x, at.z, at.y + 1.9, 0) <= at.y + .01, 'under a floor at ' + p.id); }
  assert.ok(landing('sp', []).y > .5, 'on the plaza floor');
  assert.equal(nearestPlace(0, 0).id, 'sp');
  assert.equal(areaName(0, 0), 'Student Plaza');
  assert.ok(findPlaces('AB3').some(p => p.id === 'ab3'));
  assert.equal(landing('nowhere', []), null);
  assert.equal(landing({x: 1e6, z: 0}, []), null);
});
test('every seat on the current map can be left again', () => {
  const seats = spots.all.filter(isSeat);
  for (const s of seats) {
    const p = createPlayer(s, 1);
    Object.assign(p, {mode: 'sit', spot: s.id});
    assert.ok(act(p, 'stand', 1, []));
    assert.equal(p.mode, 'walk');
    assert.ok(campus().clear(p.x, p.z, p.y), s.id);
  }
});
test('spots turn into the game frame', () => {
  const s = createSpots([{id: 'a', kind: 'seat', p: [3, 4, 1], deg: 90}]);
  const a = s.get('a');
  assert.deepEqual([a.x, a.y, a.z], [3, 1, -4]);
  assert.ok(Math.abs(Math.sin(a.yaw)) < 1e-9 && Math.cos(a.yaw) < 0, 'north is -z');
  assert.equal(s.nearest(3, 1, -5, 2, () => true), a);
  assert.equal(s.nearest(3, 8, -5, 2, () => true), null, 'another storey');
});
test('sixteen players arrive on open plaza floor, apart, facing the centre', () => {
  const all = [];
  for (let i = 0; i < 16; i++) all.push(createPlayer(spawn(all), 0));
  all.forEach((p, i) => {
    const r = Math.hypot(p.x, p.z);
    assert.ok(r > 5 && r < 9, 'radius ' + r);
    assert.ok(Math.sin(p.yaw) * -p.x + Math.cos(p.yaw) * -p.z > r * .99, 'faces the centre');
    for (const q of all.slice(i + 1)) assert.ok(Math.hypot(p.x - q.x, p.z - q.z) > 1);
  });
});
test('buggies keep to the speed limit and wait at every stop', () => {
  let last = sampleBuggy(0, 0);
  for (let t = .05; t < BUGGY_CYCLE_SEC; t += .05) {
    const b = sampleBuggy(0, t);
    assert.ok(Math.hypot(b.x - last.x, b.z - last.z) / .05 <= BUGGY_SPEED_MPS + .3);
    last = b;
  }
  for (const stop of getBuggySchedule(1000)) {
    const at = 1000 + stop.etaSec + (stop.etaSec ? .5 : 0), b = sampleBuggy(stop.buggyIndex, at);     // one that stands there already may leave at any moment
    assert.equal(b.atStop?.id, stop.id);
    const p = createPlayer({x: stop.wx, y: stop.wy, z: stop.wz, yaw: 0}, 0), now = at * 1000;
    assert.ok(transit(p, 'stop:' + stop.id, now, []), 'stand at ' + stop.id);
    assert.ok(campus().clear(p.x, p.z, p.y));
    assert.ok(transit(p, 'board:' + stop.buggyIndex, now, []), 'board at ' + stop.id);
    assert.equal(p.mode, 'ride');
    const seat = passenger(sampleBuggy(p.buggyId, now / 1000), p.buggySeat);
    assert.ok(Math.hypot(seat.x - p.x, seat.z - p.z) < 1e-9);
    assert.ok(transit(p, 'alight', now, []));
  }
  assert.equal(BUGGY_COUNT, 4);
  assert.ok(BUGGY_STOP_WORLD.length >= 3);
});
test('looks are short plain codes', () => {
  for (const good of ['0', 'm1.2-3', 'a'.repeat(64)]) assert.equal(validLook(good), good);
  for (const bad of ['', '-a', 'A', 'a b', '<b>', 'a'.repeat(65), 5, null]) assert.equal(validLook(bad), '');
});
