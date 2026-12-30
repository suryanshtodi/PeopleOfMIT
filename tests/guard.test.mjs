// The guard against devices that run out of memory, on made-up devices.
import {test} from 'node:test';
import assert from 'node:assert/strict';

let n = 0;
/** One page load on a device; stores survive between loads of the same `tab` and `disk`. */
async function load({phone = false, quality = 'auto', tab = new Map(), disk = new Map()} = {}) {
  const store = m => ({getItem: k => m.get(k) ?? null, setItem: (k, v) => m.set(k, v), removeItem: k => m.delete(k)});
  const handlers = {}, on = (type, fn) => (handlers[type] ??= []).push(fn), fire = (type, event = {}) => (handlers[type] ?? []).forEach(fn => fn(event));
  const page = {hidden: false, addEventListener: on, reloads: 0};
  const names = {navigator: {userAgent: phone ? 'Mozilla/5.0 (Linux; Android 16) Mobile' : 'Mozilla/5.0 (Windows NT 10.0)', maxTouchPoints: phone ? 5 : 0}, matchMedia: () => ({matches: phone}),
    sessionStorage: store(tab), localStorage: store(disk), document: page, addEventListener: on, location: {reload() { page.reloads++; }}, setInterval: () => 0};
  for (const [k, v] of Object.entries(names)) Object.defineProperty(globalThis, k, {value: v, configurable: true, writable: true});
  const values = {quality}, busOn = {}, bus = {on: (t, fn) => (busOn[t] ??= []).push(fn), emit: (t, e) => (busOn[t] ?? []).forEach(fn => fn(e))};
  const settings = {values, set(key, value) { if (values[key] !== value) { values[key] = value; bus.emit('settings', {key, value}); } }};
  const {createGuard} = await import('../game/guard.js?' + n++);
  return {guard: createGuard({bus, settings, canvas: {addEventListener: on}}), settings, bus, fire, page, tab, disk};
}

test('a phone gets no heavy level, and a saved one goes back to automatic', async () => {
  const p = await load({phone: true, quality: 'ultra'});
  assert.equal(p.settings.values.quality, 'auto');
  assert.deepEqual(p.guard.levels, ['low', 'medium']);
  const pc = await load({quality: 'ultra'});
  assert.equal(pc.settings.values.quality, 'ultra');
  assert.equal(pc.guard.limit('ultra'), 'ultra');
});

test('every run that dies makes the next one lighter, down to the lightest', async () => {
  let run = await load({quality: 'ultra'});
  for (const [died, limit, light] of [['ultra', 'high', false], ['high', 'medium', false], ['medium', 'low', false], ['low', 'low', true], ['low', 'low', true]]) {
    run.bus.emit('quality', {tier: died, load: died});
    run = await load({quality: run.settings.values.quality, tab: run.tab, disk: run.disk});
    assert.equal(run.settings.values.quality, 'auto');
    assert.equal(run.guard.limit('ultra'), limit, 'after ' + died);
    assert.equal(run.guard.light, light);
  }
});

test('leaving, hiding or choosing by hand is no crash', async () => {
  let run = await load();
  run.bus.emit('quality', {tier: 'high'});
  run.fire('pagehide');
  run = await load({tab: run.tab, disk: run.disk});
  assert.equal(run.guard.limit('high'), 'high');
  run.page.hidden = true; run.fire('visibilitychange');
  run = await load({tab: run.tab, disk: run.disk});
  assert.equal(run.guard.limit('high'), 'high');
  run.bus.emit('quality', {tier: 'medium'});
  run = await load({tab: run.tab, disk: run.disk});
  assert.equal(run.guard.limit('high'), 'low');
  run.settings.set('quality', 'high');                       // a wish of the player lifts the limit
  assert.equal(run.guard.limit('high'), 'high');
});

test('lost graphics: load again, and on a phone lighter', async () => {
  let run = await load({phone: true});
  run.bus.emit('quality', {tier: 'medium'});
  run.fire('webglcontextlost');
  run.fire('pagehide');
  run = await load({phone: true, tab: run.tab, disk: run.disk});
  assert.equal(run.guard.limit('medium'), 'low');
  let pc = await load();
  pc.bus.emit('quality', {tier: 'high'});
  pc.fire('webglcontextlost');
  pc = await load({tab: pc.tab, disk: pc.disk});
  assert.equal(pc.guard.limit('high'), 'high', 'a computer is not blamed the first time');
  pc.page.hidden = true; pc.fire('webglcontextlost');
  assert.equal(pc.page.reloads, 0);
  pc.page.hidden = false; pc.fire('visibilitychange');
  assert.equal(pc.page.reloads, 1);
});
