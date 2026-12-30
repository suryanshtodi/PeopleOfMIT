// game.html in real browsers: a desktop with the real renderer and an iPhone (emulated) in the same room.
// The interface is the real one.
import {freePort} from './port.mjs';
import test from 'node:test';
import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import {mkdir} from 'node:fs/promises';
import {chromium, devices} from '@playwright/test';

const port = await freePort(), origin = 'http://127.0.0.1:' + port, out = 'test-results/smoke';
const server = spawn(process.execPath, ['scripts/play.mjs', '--local'], {env: {...process.env, PEOPLEOFMIT_PLAY_PORT: String(port), PLAZA_DB: ':memory:'}, stdio: ['ignore', 'pipe', 'inherit']});
await once(server.stdout, 'data');
const browser = await chromium.launch({channel: 'msedge', args: ['--use-angle=d3d11', '--enable-gpu', '--ignore-gpu-blocklist', '--force_high_performance_gpu']});
test.after(async () => { await browser.close(); server.kill(); });
await mkdir(out, {recursive: true});

const near = (a, b, d, text = '') => assert.ok(Math.abs(a - b) <= d, `${text}: ${a} is not ${b}`);
/** Parts that nobody has written yet are allowed to be missing, nothing else may go wrong. */
const pending = /\/(game\/(ui|render|characters|vehicles|play|audio|world)\/[\w-]+\.js|favicon\.ico|shared\/[\w-]+-data\.mjs)$/;
async function open(options, query) {
  const context = await browser.newContext(options), page = await context.newPage(), problems = [];
  page.setDefaultTimeout(20000);
  page.on('pageerror', e => problems.push(e.stack));
  page.on('console', m => m.type() === 'error' && !(m.text().includes('404') && pending.test(m.location().url)) && problems.push(m.text() + ' ' + m.location().url));
  await page.addInitScript(() => { window.sockets = []; window.WebSocket = class extends WebSocket { constructor(...a) { super(...a); sockets.push(this); } }; });
  await page.goto(origin + '/?hour=15&weather=clear&' + query);
  return {page, problems, joined: () => page.waitForFunction(() => window.game?.net.status === 'online' && game.net.me, null, {timeout: 60000}),
    state: () => page.evaluate(() => { const g = game, p = g.player; return {x: p.pos.x, y: p.pos.y, z: p.pos.z, speed: p.speed, mode: p.mode, spot: p.spot, air: p.air, yaw: g.cam.yaw, view: g.cam.mode, status: g.net.status, near: g.interact.spot?.id, prompt: g.interact.prompt}; }),
    until: (fn, arg, timeout = 8000) => page.waitForFunction(fn, arg, {timeout})};
}
/** Until the page draws evenly: the first shaders and a busy computer cause gaps that say nothing about the game. */
const steady = ({page}, calm = 1000) => page.evaluate(calm => new Promise(done => { let last = performance.now(), since = last; const from = last; (function look() { const now = performance.now(); if (now - last > 250) since = now; last = now; if (now - since > calm || now - from > 30000) done(); else requestAnimationFrame(look); })(); }), calm);
const face = (page, x, z) => page.evaluate(([x, z]) => { const p = game.player.pos; game.cam.setLook(Math.atan2(x - p.x, z - p.z), -.2); }, [x, z]);

const [desk, phone] = await Promise.all([
  open({viewport: {width: 1280, height: 720}}, 'demo=1&q=low'),
  open({...devices['iPhone 13 landscape'], defaultBrowserType: undefined, deviceScaleFactor: 1}, 'gfx=stub')
]);

test('both get in: a test account by link, a student through the form', async () => {
  const form = phone.page.locator('form');
  await form.waitFor({timeout: 60000});
  await phone.page.fill('input[name=fullName]', 'Diya Rao');
  await phone.page.fill('input[name=collegeId]', '12');
  await phone.page.getByRole('button', {name: 'Play'}).click();
  await phone.page.getByRole('alert').filter({hasText: 'College ID'}).waitFor();
  await phone.page.fill('input[name=collegeId]', '230905123');
  await phone.page.getByRole('button', {name: 'Play'}).click();
  await Promise.all([desk.joined(), phone.joined()]);
  assert.equal(await form.count(), 0);
  for (const p of [desk, phone]) { await p.until(() => game.net.players.size === 2); near(Math.hypot((await p.state()).x, (await p.state()).z), 6.8, 1.3, 'spawn ring'); }
  assert.equal(await desk.page.locator('#boot').count() === 0 || await desk.page.locator('#boot.done').count() === 1, true, 'loading screen gone');
});

test('keyboard and mouse: walk, sprint, jump, look, change the view', async () => {
  await steady(desk);
  const {page} = desk, start = await desk.state();
  await page.keyboard.down('KeyW');
  await page.waitForTimeout(700);
  await desk.until(() => Math.abs(game.player.speed - 3.8) < .1);
  const walking = await desk.state();
  const ahead = (walking.x - start.x) * Math.sin(start.yaw) + (walking.z - start.z) * Math.cos(start.yaw);
  assert.ok(ahead > 2, 'forward is where the camera looks, ' + ahead);
  await page.keyboard.down('ShiftLeft');
  await desk.until(() => Math.abs(game.player.speed - 7.2) < .2);
  await page.keyboard.press('Space');
  await desk.until(() => game.player.air);
  await page.keyboard.up('KeyW');
  await page.keyboard.up('ShiftLeft');
  await desk.until(() => !game.player.air && game.player.speed < .05);
  await page.mouse.move(640, 300);
  await page.mouse.down({button: 'right'});
  await page.mouse.move(800, 330, {steps: 8});
  await page.mouse.up({button: 'right'});
  await desk.until(yaw => Math.abs(game.cam.yaw - yaw) > .2, walking.yaw);
  await page.keyboard.press('KeyV');
  await desk.until(() => game.cam.mode === 'first' && !game.cam.showsSelf);
  await page.keyboard.press('KeyV');
  await page.keyboard.press('KeyP');
  await desk.until(() => game.cam.mode === 'photo');
  const before = await desk.state();
  await page.keyboard.down('KeyW');
  await page.waitForTimeout(400);
  await page.keyboard.up('KeyW');
  const after = await desk.state();
  near(after.x, before.x, 1e-6, 'the player waits while the photo camera flies');
  await page.keyboard.press('KeyP');
  await desk.until(() => game.cam.mode === 'third');
});

test('touch: stick, look, jump button; nothing sticks out of the screen', async () => {
  const {page} = phone, cdp = await page.context().newCDPSession(page), box = await page.locator('.st-stick').boundingBox();
  const touch = (type, ...points) => cdp.send('Input.dispatchTouchEvent', {type, touchPoints: points.map(([x, y, id]) => ({x, y, id}))});
  const cx = box.x + box.width / 2, cy = box.y + box.height / 2, start = await phone.state();
  await touch('touchStart', [cx, cy, 1]);
  await touch('touchMove', [cx, cy - 44, 1]);
  await page.waitForTimeout(900);
  assert.ok((await phone.state()).speed > 3, 'moves with the stick');
  // A second finger turns the view while the first keeps walking.
  await touch('touchStart', [cx, cy - 44, 1], [600, 160, 2]);
  for (let i = 1; i <= 6; i++) await touch('touchMove', [cx, cy - 44, 1], [600 - i * 15, 160, 2]);
  await phone.until(yaw => Math.abs(Math.sin(game.cam.yaw - yaw)) > .2, start.yaw);
  await touch('touchEnd');
  await phone.until(() => game.player.speed < .05);
  await page.locator('.st-jump').dispatchEvent('pointerdown');
  await phone.until(() => game.player.air);
  await phone.until(() => !game.player.air);
  for (const size of [{width: 390, height: 844}, {width: 844, height: 390}]) {
    await page.setViewportSize(size);
    await page.waitForTimeout(150);
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth && game.camera.aspect.toFixed(2) === (innerWidth / innerHeight).toFixed(2)));
    for (const name of ['.st-stick', '.st-jump', '.st-run']) { const b = await page.locator(name).boundingBox(); assert.ok(b.x >= 0 && b.y >= 0 && b.x + b.width <= size.width && b.y + b.height <= size.height, name); }
  }
  await page.screenshot({path: out + '/phone.jpg', type: 'jpeg', quality: 80});
});

test('the other player moves smoothly on this screen', async () => {
  const id = await desk.page.evaluate(() => game.net.id);
  // Speeds over a tenth of a second, and the longest gap between two frames. A run during which either page stood still is repeated.
  const watch = (page, id) => page.evaluate(id => {
    const p = id ? game.net.players.get(id) : game.player, at = [], track = window.track = {fastest: 0, back: 0, gap: 0, frames: 0};
    (function look() {
      const now = performance.now(), last = at.at(-1);
      if (last) { track.gap = Math.max(track.gap, now - last.t); track.back = Math.max(track.back, last.x - p.pos.x); track.frames++; }
      at.push({x: p.pos.x, z: p.pos.z, t: now});
      while (at.length > 2 && now - at[1].t > 100) at.shift();
      if (now - at[0].t > 100) track.fastest = Math.max(track.fastest, Math.hypot(p.pos.x - at[0].x, p.pos.z - at[0].z) / (now - at[0].t) * 1000);
      if (!track.done) requestAnimationFrame(look);
    })();
  }, id), result = page => page.evaluate(() => { track.done = true; return track; });
  let track;
  for (let i = 0; i < 6; i++) {
    // Along the middle of the plaza, away from walls.
    await desk.page.evaluate(() => game.net.tools.visit({x: -9, z: 0}));
    await desk.until(() => Math.abs(game.player.pos.x + 9) < 1);
    await face(desk.page, 20, 0);
    await phone.until(id => Math.abs(game.net.players.get(id).pos.x + 9) < 1, id);
    await steady(desk); await steady(phone);
    await watch(phone.page, id); await watch(desk.page, 0);
    await desk.page.keyboard.down('KeyW');
    await desk.page.keyboard.down('ShiftLeft');
    await desk.page.waitForTimeout(1700);
    await desk.page.keyboard.up('KeyW');
    await desk.page.keyboard.up('ShiftLeft');
    await desk.page.waitForTimeout(900);
    track = await result(phone.page);
    if (Math.max(track.gap, (await result(desk.page)).gap) < 250) break;
  }
  const a = await desk.state(), seen = await phone.page.evaluate(id => ({...game.net.players.get(id).pos}), id);
  assert.ok(Math.hypot(seen.x - a.x, seen.z - a.z) < .05, 'ends in the same place');
  assert.ok(track.fastest > 5 && track.fastest < 13, 'no jumps, fastest ' + track.fastest.toFixed(1) + ' m/s');
  assert.ok(track.back < .08, `never backwards, ${track.back.toFixed(3)} m, longest gap ${track.gap.toFixed(0)} ms`);
});

test('sitting on the plaza steps, seen by both', async () => {
  const seat = await desk.page.evaluate(() => { const s = game.world.spots.all.filter(s => s.kind === 'seat').sort((a, b) => Math.hypot(a.x, a.z) - Math.hypot(b.x, b.z))[0]; return {id: s.id, x: s.x, z: s.z, yaw: s.yaw}; });
  await desk.page.evaluate(s => game.net.tools.visit({x: s.x + Math.sin(s.yaw) * 1.5, z: s.z + Math.cos(s.yaw) * 1.5}), seat);
  await desk.until(s => Math.hypot(game.player.pos.x - s.x, game.player.pos.z - s.z) < 2.3, seat);
  await face(desk.page, seat.x, seat.z);
  await desk.until(() => game.interact.prompt === 'Sit down');
  await desk.page.keyboard.press('KeyE');
  await desk.until(() => game.player.mode === 'sit');
  const id = await desk.page.evaluate(() => game.net.id), at = await desk.state();
  await phone.until(([id, spot]) => { const p = game.net.players.get(id); return p.mode === 'sit' && p.spot === spot; }, [id, at.spot]);
  await desk.page.waitForTimeout(700);
  await desk.page.screenshot({path: out + '/desktop.jpg', type: 'jpeg', quality: 80});
  await desk.page.keyboard.press('KeyW');
  await desk.page.keyboard.down('KeyW');
  await desk.until(() => game.player.mode === 'walk');
  await desk.page.keyboard.up('KeyW');
});

test('a lost connection comes back by itself in the same place', async () => {
  const at = await desk.state();
  await desk.page.evaluate(() => sockets.at(-1).close());
  await desk.until(() => game.net.status !== 'online');
  await desk.until(() => game.net.status === 'online' && game.net.players.size === 2);
  const back = await desk.state();
  assert.ok(Math.hypot(back.x - at.x, back.z - at.z) < .8, 'same place');
  await desk.page.keyboard.down('KeyS');
  await desk.page.waitForTimeout(500);
  await desk.page.keyboard.up('KeyS');
  const moved = await desk.state();
  assert.ok(Math.hypot(moved.x - back.x, moved.z - back.z) > .5, 'can walk on');
});

test('leaving the page removes the player, and nothing went wrong on the way', async () => {
  await phone.page.close({runBeforeUnload: false});
  await desk.until(() => game.net.players.size === 1);
  assert.deepEqual(desk.problems, []);
  // The wrong College ID of the first test, and nothing else.
  assert.equal(phone.problems.length, 1, phone.problems.join('\n'));
  assert.match(phone.problems[0], /400.*\/join$/);
});
