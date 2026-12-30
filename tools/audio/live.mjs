// The real game with sound in Edge: start, files, hidden tab, volume, voice limit, HRTF. node tools/audio/live.mjs
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import assert from 'node:assert/strict';
import {chromium} from '@playwright/test';
import {freePort} from '../../tests/port.mjs';

const port = await freePort(), server = spawn(process.execPath, ['scripts/play.mjs', '--local'], {env: {...process.env, PEOPLEOFMIT_PLAY_PORT: String(port), PLAZA_DB: ':memory:'}, stdio: ['ignore', 'pipe', 'inherit']});
await once(server.stdout, 'data');
const browser = await chromium.launch({channel: 'msedge', args: ['--use-angle=d3d11', '--enable-gpu', '--ignore-gpu-blocklist', '--autoplay-policy=user-gesture-required']});
try {
  const page = await browser.newPage({viewport: {width: 1000, height: 560}}), problems = [];
  page.on('pageerror', e => problems.push(e.stack.slice(0, 300))); page.on('console', m => /audio|sound/i.test(m.text() + m.location().url) && ['error', 'warning'].includes(m.type()) && problems.push(m.text().slice(0, 200)));
  let first = 0, started = false; page.on('response', async r => { if (/public\/audio/.test(r.url())) { assert.equal(r.status(), 200, r.url()); if (!started) first += (await r.body()).length; } });
  await page.goto(`http://127.0.0.1:${port}/?demo=1&q=low&hour=21&weather=wet`); await page.waitForFunction(() => window.game?.net.me && game.audio?.mixer, null, {timeout: 60000});
  const run = (fn, arg) => page.evaluate(fn, arg), wait = ms => page.waitForTimeout(ms);
  assert.equal(await run(() => game.audio.mixer.ac.state), 'suspended', 'silent before the first input'); assert.ok(first < 400000, 'first part ' + first);
  // An analyser behind the limiter sees what the player hears.
  await run(() => { window.gap = 0; let last = performance.now(); const f = now => { gap = Math.max(gap, performance.now() - last); last = performance.now(); requestAnimationFrame(f); }; requestAnimationFrame(f); }); await wait(1200);
  const usual = await run(() => { const g = gap; gap = 0; return Math.round(g); }); await page.mouse.click(400, 300); started = true; await wait(1200); console.log('longest frame before the first input', usual, 'ms, at it', await run(() => Math.round(gap)), 'ms');
  await page.waitForFunction(() => game.audio.mixer.running && game.audio.mixer.stats.loops > 3, null, {timeout: 15000});
  await run(() => { const p = AudioParam.prototype.setTargetAtTime; window.auto = 0; AudioParam.prototype.setTargetAtTime = function (...a) { auto++; return p.apply(this, a); }; window.cost = []; const u = game.audio.update; game.audio.update = (...a) => { const t = performance.now(); u(...a); cost.push(performance.now() - t); }; });
  await page.keyboard.down('KeyW'); await wait(3000); await run(() => { cost.length = 0; auto = 0; }); await wait(6000); await page.keyboard.up('KeyW');
  const walk = await run(() => { const c = cost.sort((a, b) => a - b), n = c.length; return {frames: n, people: game.chars.debug?.crowd?.count?.() ?? 0, fps: game.stats.fps, median: +c[n >> 1].toFixed(2), mean: +(c.reduce((a, b) => a + b, 0) / n).toFixed(3), p95: c[Math.floor(n * .95)].toFixed(2), automations: +(auto / n).toFixed(1), ...game.audio.mixer.stats}; }); console.log('walking', JSON.stringify(walk));
  // Too much at once: the limit holds and important sounds still get through.
  const crowd = await run(() => { for (let i = 0; i < 90; i++) game.audio.mixer.play('ui-reward', {volume: .01, priority: 0}); const v = game.audio.play('horn'); const s = game.audio.mixer.stats; return {total: s.voices + s.loops, horn: !!v}; }); console.log('flood', JSON.stringify(crowd)); assert.ok(crowd.total <= 48 && crowd.horn);
  await run(() => { game.settings.set('volume', 0); }); await wait(400); await run(() => game.settings.set('volume', .8));
  await run(() => { game.audio.mixer.spatial = true; for (let i = 0; i < 6; i++) game.audio.play('bark', {x: game.player.pos.x + 9 * Math.cos(i), y: 1, z: game.player.pos.z + 9 * Math.sin(i)}); }); await wait(300);
  // Another tab in front.
  await run(() => { window.gone = true; Object.defineProperty(document, 'hidden', {get: () => window.gone, configurable: true}); document.dispatchEvent(new Event('visibilitychange')); }); await wait(600);
  const hidden = await run(() => game.audio.mixer.ac.state); await run(() => { window.gone = false; document.dispatchEvent(new Event('visibilitychange')); }); await wait(500);
  const back = await run(() => game.audio.mixer.ac.state); console.log('hidden', hidden, 'back', back); assert.deepEqual([hidden, back], ['suspended', 'running']);
  console.log('first part', Math.round(first / 1000), 'kB, problems', problems.length ? problems : 'none'); assert.equal(problems.length, 0);
} finally { await browser.close(); server.kill(); }
