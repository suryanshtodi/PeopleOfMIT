// Pictures of people in the real renderer: node tools/people/shot.mjs name=x hour=16 weather=clear q=high js="code in the page" views="name:x,y,z,tx,ty,tz,fov;…" wait=1500
// The code runs with `game` in reach; the free camera replaces the player's camera while pictures are taken.
import {createRequire} from 'node:module'; import {spawn} from 'node:child_process'; import {once} from 'node:events'; import {readFileSync, existsSync} from 'node:fs';
const root = 'E:/Hobby Projects/PeopleOfMIT', {chromium} = createRequire(root + '/package.json')('@playwright/test'), out = 'E:/mitgame/tmp/people/shots/';
const o = Object.fromEntries(process.argv.slice(2).map(a => [a.slice(0, a.indexOf('=')), a.slice(a.indexOf('=') + 1)])), port = Number(o.port || 4377), t0 = Date.now();
const server = spawn(process.execPath, ['scripts/play.mjs', '--local'], {cwd: root, env: {...process.env, PLAZA_DB: ':memory:', PEOPLEOFMIT_PLAY_PORT: String(port)}});
server.stderr.pipe(process.stderr); await once(server.stdout, 'data');
const browser = await chromium.launch({channel: 'msedge', args: ['--use-angle=d3d11', '--enable-gpu', '--ignore-gpu-blocklist', '--force_high_performance_gpu']});
try {
  const [w, h] = (o.size || '1280x720').split('x').map(Number), page = await browser.newPage({viewport: {width: w, height: h}}), seen = new Set();
  page.on('pageerror', e => console.log('PAGEERROR', e.stack.slice(0, 500)));
  page.on('console', m => { const t = m.type() + ' ' + m.text().slice(0, 1500); if (m.type() !== 'log' && !/favicon|X4122|X3577|X4000/.test(t) && !seen.has(t)) { seen.add(t); console.log(t); } });
  await page.goto(`http://127.0.0.1:${port}/?demo=1&hour=${o.hour || 16}&weather=${o.weather || 'clear'}&ui=stub&q=${o.q || 'high'}${o.at ? '&at=' + o.at : ''}${o.query ? '&' + o.query : ''}`);
  await page.waitForFunction(() => window.game?.net.me, null, {timeout: 90000});
  await page.evaluate(() => { window.view = null; const cam = game.cam, old = cam.update.bind(cam), c = game.camera; cam.update = (dt, now) => { old(dt, now); if (view) { const v = typeof view === 'function' ? view() : view; c.position.set(v[0], v[1], v[2]); c.up.set(0, 1, 0); c.lookAt(v[3], v[4], v[5]); c.fov = v[6] ?? 30; c.updateProjectionMatrix(); } }; });
  // For page scripts: await shoot('name') takes a picture now, near(right, up, front, up of the target, fov) looks at the player.
  await page.exposeFunction('shoot', name => page.screenshot({path: `${out}${o.name || 's'}-${name}.jpg`, type: 'jpeg', quality: 88}).then(() => null));
  await page.evaluate(() => { window.near = (r, u, f, tu, fov, who) => { window.view = () => { const p = who?.pos ?? game.net.me.pos, y = who?.yaw ?? game.net.me.yaw, s = Math.sin(y), c = Math.cos(y); return [p.x - r * c + f * s, p.y + u, p.z + r * s + f * c, p.x, p.y + tu, p.z, fov]; }; }; });
  const js = o.file ? readFileSync(o.file, 'utf8') : o.js;
  if (js) { const r = await page.evaluate('(async()=>{' + js + '})()').catch(e => 'JS: ' + e.message.slice(0, 600)); if (r !== undefined) console.log(JSON.stringify(r)); }
  await page.waitForTimeout(Number(o.wait ?? 1200));
  for (const v of (o.views || '').split(';').filter(Boolean)) {
    const [name, rest] = v.split(':'), n = rest.split(',').map(Number);
    await page.evaluate(v => { window.view = v; }, n); await page.waitForTimeout(Number(o.gap ?? 350));
    await page.screenshot({path: `${out}${o.name || 's'}-${name}.jpg`, type: 'jpeg', quality: 88});
  }
  if (o.end) console.log(JSON.stringify(await page.evaluate('(async()=>{' + o.end + '})()')));
} finally { await browser.close(); server.kill(); console.log(((Date.now() - t0) / 1000).toFixed(0) + ' s'); }
