// Records whole scenes with the real engine: node tools/audio/scene.mjs [name ...], then python tools/audio/scene.py out.png [name ...]
import {createServer} from 'node:http';
import {readFile, writeFile, mkdir} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import {extname, normalize} from 'node:path';
import {chromium} from '@playwright/test';

const root = fileURLToPath(new URL('../../', import.meta.url)), out = 'E:/mitgame/tmp/audio/scenes/', TYPES = {'.js': 'text/javascript', '.mjs': 'text/javascript', '.json': 'application/json', '.html': 'text/html', '.mp3': 'audio/mpeg'};
await mkdir(out, {recursive: true});
const server = createServer(async (req, res) => {
  const path = decodeURIComponent(new URL(req.url, 'http://x').pathname);
  if (req.method === 'POST' && /^\/save\/[\w-]+$/.test(path)) { const parts = []; for await (const p of req) parts.push(p); await writeFile(out + path.slice(6) + '.f32', Buffer.concat(parts)); return res.end(); }
  if (!/^\/(game|shared|public|tools\/audio)\//.test(path) || path.includes('..')) return res.writeHead(404).end();
  try { const data = await readFile(root + normalize(path)); res.writeHead(200, {'content-type': TYPES[extname(path)] ?? 'application/octet-stream'}).end(data); } catch { res.writeHead(404).end(); }
}).listen(0, '127.0.0.1');
await new Promise(r => server.on('listening', r));
const browser = await chromium.launch({channel: 'msedge'});
try {
  const pages = await Promise.all([0, 1, 2].map(async () => {
  const page = await browser.newPage();
  page.on('console', m => m.type() !== 'log' && console.log(m.type(), m.text())); page.on('pageerror', e => console.log(e.stack));
  await page.goto(`http://127.0.0.1:${server.address().port}/tools/audio/scene.html`); await page.waitForFunction(() => window.scenes);
  return page; }));
  const names = process.argv.slice(2).length ? process.argv.slice(2) : await pages[0].evaluate(() => scenes);
  await Promise.all(pages.map(async page => { for (let n; n = names.shift();) { const {name, state, ...rest} = await page.evaluate(n => render(n), n); console.log(name.padEnd(16), JSON.stringify(rest), JSON.stringify(state)); } }));
} finally { await browser.close(); server.close(); }
