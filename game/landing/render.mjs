// Renders the pictures of the landing page again: node game/landing/render.mjs [names...]. Views are in shots.json, results go to public/ui/.
// Uses tools/gfxshot.mjs (one browser) and sharp, which comes with wrangler.
import {execFileSync} from 'node:child_process';
import {mkdirSync, readFileSync, statSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {fileURLToPath} from 'node:url';
import sharp from 'sharp';

const root = fileURLToPath(new URL('../../', import.meta.url)), shots = JSON.parse(readFileSync(new URL('./shots.json', import.meta.url)));
const names = process.argv.length > 2 ? process.argv.slice(2) : Object.keys(shots), raw = n => `${tmpdir()}/mitgame-landing-${n}.png`;
const unknown = names.filter(n => !shots[n]);
if (unknown.length) throw Error('Not in shots.json: ' + unknown.join(', '));
execFileSync(process.execPath, ['tools/gfxshot.mjs', ...names.flatMap((n, i) => [...i ? ['--'] : [], raw(n), ...shots[n].args.split(' '), 'q=ultra', 'size=' + shots[n].size])], {cwd: root, stdio: ['ignore', 'ignore', 'inherit']});
mkdirSync(root + 'public/ui', {recursive: true});
for (const n of names) for (const w of shots[n].out) {
  const file = `${root}public/ui/${n}-${w}.webp`;
  await sharp(raw(n)).resize(w).webp({quality: shots[n].quality, effort: 6}).toFile(file);
  console.log(`${n}-${w}.webp ${(statSync(file).size / 1024).toFixed(0)} kB`);
}
