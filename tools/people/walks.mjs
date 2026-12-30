// Where students walk, stand and jog: node tools/people/walks.mjs -> public/models/people/walks.bin. Run again after buildings, steps or paths change (about 10 s).
// Every path is a cheapest way over a 1 m grid of the game's own physics, so nobody walks through a wall or up a bank.
import {readFileSync, writeFileSync} from 'node:fs';
import {gunzipSync} from 'node:zlib';
import {campus} from '../../shared/physics.mjs';
import {PLACES, place} from '../../shared/places.mjs';
import {spots} from '../../shared/seats.mjs';

const root = new URL('../../', import.meta.url), P = campus(), {x0, z0, x1, z1} = P.bounds, W = x1 - x0, H = z1 - z0, N = W * H, t0 = performance.now();
const info = JSON.parse(readFileSync(new URL('public/world/ground.json', root))), gm = info.map, raw = gunzipSync(readFileSync(new URL('public/world/' + gm.f, root)));
const gx0 = gm.e0, gz0 = -(gm.n0 + gm.h), kindAt = (x, z) => { const c = Math.floor(x - gx0), r = gm.h - 1 - Math.floor(z - gz0); return c < 0 || r < 0 || c >= gm.w || r >= gm.h ? 'none' : info.kinds[raw[r * gm.w + c]]; };
const COST = {asphalt: 1.35, paver: 1, stone: 1, laterite: 1.5, lawn_short: 3.2, grass: 4, forest: 8, track: 2.4, turf: 5, building: 1.1, none: 12, water: 1e9};
const X = i => x0 + i % W + .5, Z = i => z0 + Math.floor(i / W) + .5, cell = (x, z) => Math.floor(z - z0) * W + Math.floor(x - x0), DIR = [[1, 0], [-1, 0], [0, 1], [0, -1], [1, 1], [1, -1], [-1, 1], [-1, -1]];

// 1. ground that can be reached on foot from the middle of the plaza
const Y = new Float32Array(N).fill(NaN), queue = new Int32Array(N); let head = 0, tail = 0;
{ const s = cell(0, 0); Y[s] = P.height(X(s), Z(s), 1); queue[tail++] = s; }
const passes = (x, z, y) => { const h = P.height(x, z, y + .35); return h !== null && Math.abs(h - y) < .45 && P.clear(x, z, h) ? h : null; };
while (head < tail) {
  const i = queue[head++], c = i % W, r = Math.floor(i / W);
  for (let d = 0; d < 4; d++) {
    const a = c + DIR[d][0], b = r + DIR[d][1], j = b * W + a; if (a < 0 || b < 0 || a >= W || b >= H || Y[j] === Y[j]) continue;
    const m = passes((X(i) + X(j)) / 2, (Z(i) + Z(j)) / 2, Y[i]), h = m === null ? null : passes(X(j), Z(j), m); if (h === null || kindAt(X(j), Z(j)) === 'water') continue;
    Y[j] = h; queue[tail++] = j;
  }
}
// 2. room to the nearest wall or edge, in metres
const room = new Float32Array(N); for (let i = 0; i < N; i++) room[i] = Y[i] === Y[i] ? 9 : 0;
for (const s of [1, -1]) for (let k = s > 0 ? 0 : N - 1; k >= 0 && k < N; k += s) { const c = k % W; if (!room[k]) continue; if (c) room[k] = Math.min(room[k], (room[k - s] ?? 0) + 1); room[k] = Math.min(room[k], (room[k - s * W] ?? 0) + 1, (room[k - s * W + 1] ?? 0) + 1.41, (room[k - s * W - 1] ?? 0) + 1.41); }
const inRoad = new Uint8Array(N); for (let i = 0; i < N; i++) if (kindAt(X(i), Z(i)) === 'asphalt') { let n = 0; for (const [a, b] of [[3, 0], [-3, 0], [0, 3], [0, -3]]) n += kindAt(X(i) + a, Z(i) + b) === 'asphalt'; inRoad[i] = n === 4; }
const cost = new Float32Array(N); for (let i = 0; i < N; i++) cost[i] = COST[kindAt(X(i), Z(i))] * (inRoad[i] ? 1.9 : 1) * (room[i] < 1.5 ? 2.4 : room[i] < 2.5 ? 1.35 : 1);

// 3. cheapest ways from one place to all others
class Heap { constructor() { this.k = []; this.v = []; } push(k, v) { const K = this.k, V = this.v; let i = K.length; while (i) { const p = i - 1 >> 1; if (K[p] <= k) break; K[i] = K[p]; V[i] = V[p]; i = p; } K[i] = k; V[i] = v; }
  pop() { const K = this.k, V = this.v, top = V[0], k = K.pop(), v = V.pop(), n = K.length; if (n) { let i = 0; for (;;) { let c = i * 2 + 1; if (c >= n) break; if (c + 1 < n && K[c + 1] < K[c]) c++; if (K[c] >= k) break; K[i] = K[c]; V[i] = V[c]; i = c; } K[i] = k; V[i] = v; } return top; } }
function from(s) {
  const best = new Float32Array(N).fill(1e9), back = new Int32Array(N).fill(-1), done = new Uint8Array(N), q = new Heap(); best[s] = 0; q.push(0, s);
  while (q.k.length) {
    const i = q.pop(); if (done[i]) continue; done[i] = 1; const c = i % W;
    for (let d = 0; d < 8; d++) {
      const [a, b] = DIR[d]; if (c + a < 0 || c + a >= W) continue; const j = i + b * W + a; if (j < 0 || j >= N || !room[j] || done[j] || Math.abs(Y[j] - Y[i]) > (d < 4 ? .75 : .9) || d > 3 && (!room[i + a] || !room[i + b * W])) continue;
      const k = best[i] + (cost[i] + cost[j]) / 2 * (d < 4 ? 1 : 1.414) + Math.abs(Y[j] - Y[i]) * 1.5; if (k < best[j]) { best[j] = k; back[j] = i; q.push(k, j); }
    }
  }
  return back;
}
// a place is entered at its door, else where its area is walkable and closest to the middle
function entry(p, turn) {
  // the plaza and the food courts are entered at their counters, a different one for every way
  const [px, pz] = p.pos, open = ['sp', 'fc1', 'fc2'].includes(p.id) ? spots.kind('shop').filter(s => Math.hypot(s.x - px, s.z - pz) < p.r + 6) : [], shop = open.length ? open[turn * 5 % open.length] : null, door = shop ??  spots.kind('door').map(s => [Math.hypot(s.x - px, s.z - pz), s]).filter(([d]) => d < p.r + 12).sort((a, b) => a[0] - b[0])[0]?.[1], tx = door ? door.x : px, tz = door ? door.z : pz; let win = -1, score = 1e9;
  for (let dz = -70; dz <= 70; dz++) for (let dx = -70; dx <= 70; dx++) { const x = tx + dx, z = tz + dz; if (x < x0 || z < z0 || x >= x1 || z >= z1) continue; const i = cell(x, z), k = Math.hypot(dx, dz) + (cost[i] > 2.2 ? 6 : 0); if (room[i] && k < score) { score = k; win = i; } }
  return win;
}
const near = (p, list) => list.map(place).filter(Boolean).sort((a, b) => Math.hypot(a.pos[0] - p.pos[0], a.pos[1] - p.pos[1]) - Math.hypot(b.pos[0] - p.pos[0], b.pos[1] - p.pos[1])).map(q => q.id);
const MESS = ['fc1', 'fc2', 'ananya', 'ashraya', 'adithya-mess', 'apoorva-mess', 'annapoorna'], pairs = [], add = (a, b, w = 1) => { if (a !== b && !pairs.some(p => p[0] === a && p[1] === b || p[0] === b && p[1] === a)) pairs.push([a, b, w]); };
for (const p of PLACES.filter(p => p.cat === 'hostel')) { const m = near(p, MESS); add(p.id, m[0], 1); add(p.id, near(p, ['sp', 'fc2'])[0], .8); add(p.id, near(p, ['ab1', 'ab3', 'nlh', 'ab5', 'workshops', 'design'])[0], 1); }
for (const [a, b, w] of [['sp', 'fc1', 1.6], ['sp', 'fc2', 1.2], ['sp', 'ab3', 1.6], ['sp', 'ab1', 1.4], ['sp', 'chemical', .8], ['sp', 'sports-park', 1.1], ['sp', 'gate2', 1], ['sp', 'courts', .5], ['sp', 'campus-store', .7], ['fc1', 'courier', .5], ['ab1', 'ab2', 1.5], ['ab1', 'nlh', 1.5], ['ab1', 'ab5', 1.3], ['ab2', 'ab5', 1], ['ab2', 'library', 1], ['ab3', 'library', 1.2], ['ab3', 'ab4', 1], ['nlh', 'library', 1.2], ['nlh', 'om-xerox', 1], ['library', 'cafe', .8], ['kef', 'library', .6], ['chemical', 'workshops', .5], ['gate1', 'ab1', .8], ['gate8', 'ab5', .6], ['gate3', 'b22', .4], ['gate4', 'sports-park', .5], ['gate5', 'hockey', .4], ['fc2', 'sports-park', 1], ['annapoorna', 'sports-park', .8], ['b10', 'sports-park', .7], ['temple', 'b21', .4], ['temple-garden', 'gate4', .3], ['techshop', 'sp', .4], ['pool', 'sp', .3], ['tennis', 'fc2', .4], ['cricket', 'annapoorna', .4], ['park-courts', 'b9', .6], ['temple-run', 'fc1', .4], ['design', 'b10', .6]]) add(a, b, w);

const data = [], routes = [], ways = new Map(), at = new Map(); let points = 0;
const door = (id, turn) => { const p = place(id), key = ['sp', 'fc1', 'fc2'].includes(id) ? id + turn : id; if (!at.has(key)) at.set(key, entry(p, turn)); return at.get(key); };
/** Free straight line between two cells for shoulders 1 m wide; heights must follow. */
function sees(a, b) { const ax = X(a), az = Z(a), bx = X(b), bz = Z(b), n = Math.ceil(Math.hypot(bx - ax, bz - az) * 2); if (n > 60) return false; let y = Y[a], c = 0; for (let k = 1; k <= n; k++) { const x = ax + (bx - ax) * k / n, z = az + (bz - az) * k / n, i = cell(x, z); if (!room[i] || Math.abs(Y[i] - y) > .7) return false; if (Math.abs(Y[a] + (Y[b] - Y[a]) * k / n - Y[i]) > .22) return false; y = Y[i]; c += cost[i]; } return c / n; }
for (const [turn, [a, b, w]] of pairs.entries()) {
  const s = door(a, turn), e = door(b, turn); if (s < 0 || e < 0) { console.log('no entry', a, b); continue; }
  if (!ways.has(e)) ways.set(e, from(e)); const back = ways.get(e); let path = []; for (let i = s; i >= 0; i = back[i]) path.push(i);
  if (path[path.length - 1] !== e) { console.log('no way', a, b); continue; }
  // corners that a person would cut
  const line = [path[0]]; for (let i = 0; i < path.length - 1;) { let j = i + 1, own = 0; for (let k = i + 1; k < Math.min(path.length, i + 24); k++) { own += cost[path[k]]; const c = sees(path[i], path[k]); if (c && c <= own / (k - i) * 1.12 + .02) j = k; } line.push(path[j]); i = j; }
  let length = 0; line.forEach((i, k) => { if (k) length += Math.hypot(X(i) - X(line[k - 1]), Z(i) - Z(line[k - 1])); data.push(Math.round(X(i) * 10), Math.round(Y[i] * 100), Math.round(Z(i) * 10), Math.round(Math.min(room[i], 4) * 10)); });
  routes.push({a, b, w, n: line.length, len: Math.round(length)}); points += line.length;
}
// 4. a lap of the running track
const lap = []; { const [cx, cz] = place('sports-park').pos; for (let k = 0; k < 72; k++) { const a = k / 72 * Math.PI * 2, r = []; for (let d = 15; d < 130; d += .5) if (kindAt(cx + Math.sin(a) * d, cz + Math.cos(a) * d) === 'track') r.push(d); if (!r.length) continue; const d = r[0] + Math.min(3.4, (r[r.length - 1] - r[0]) * .4), i = cell(cx + Math.sin(a) * d, cz + Math.cos(a) * d); if (room[i]) { lap.push(k); data.push(Math.round((cx + Math.sin(a) * d) * 10), Math.round(Y[i] * 100), Math.round((cz + Math.cos(a) * d) * 10), 20); } } }
// 5. places to stand and talk: open paving near the places where people meet
const groups = []; let seed = 7; const rnd = () => (seed = Math.imul(seed ^ seed >>> 15, 0x2c1b3c6d) + 0x9e3779b9 | 0, (seed >>> 0) / 4294967296);
for (const [id, want] of [['sp', 16], ['fc1', 6], ['fc2', 9], ['ab1', 7], ['ab2', 5], ['ab3', 4], ['ab4', 3], ['ab5', 6], ['nlh', 5], ['library', 4], ['om-xerox', 3], ['sports-park', 6], ['park-courts', 5], ['courts', 3], ['hockey', 2], ['annapoorna', 3], ['ananya', 2], ['ashraya', 2], ['adithya-mess', 2], ['apoorva-mess', 2], ['cafe', 2], ['design', 3], ['gate2', 2], ['campus-store', 2], ['b9', 2], ['b13', 2], ['b14', 2], ['b16', 2], ['b10', 2], ['b21', 2], ['b22', 2]]) {
  const p = place(id), mine = []; for (let k = 0; k < 4000 && mine.length < want; k++) { const a = rnd() * 6.283, d = Math.sqrt(rnd()) * (p.r + 8), i = cell(p.pos[0] + Math.sin(a) * d, p.pos[1] + Math.cos(a) * d); if (!(room[i] >= 1.9) || !['paver', 'stone'].includes(kindAt(X(i), Z(i))) || mine.some(j => Math.hypot(X(i) - X(j), Z(i) - Z(j)) < 5)) continue; if (spots.all.some(s => Math.hypot(s.x - X(i), s.z - Z(i)) < 1.8)) continue; mine.push(i); }
  for (const i of mine) { groups.push([id]); data.push(Math.round(X(i) * 10), Math.round(Y[i] * 100), Math.round(Z(i) * 10), Math.round(Math.min(room[i], 4) * 10)); }
  if (mine.length < want / 2) console.log('few standing places', id, mine.length);
}
const headj = Buffer.from(JSON.stringify({routes: routes.map(r => [r.a, r.b, r.w, r.n, r.len]), lap: lap.length, groups: groups.map(g => g[0])})), pad = (4 - (4 + headj.length) % 2) % 2, out = Buffer.alloc(4 + headj.length + pad + data.length * 2, 32);
out.writeUInt32LE(headj.length + pad, 0); headj.copy(out, 4); data.forEach((v, i) => out.writeInt16LE(v, 4 + headj.length + pad + i * 2)); writeFileSync(new URL('public/models/people/walks.bin', root), out);
console.log(`${tail} m2 reachable, ${routes.length} of ${pairs.length} ways, ${(routes.reduce((s, r) => s + r.len, 0) / 1000).toFixed(1)} km, ${points} points, lap ${lap.length}, groups ${groups.length}, ${(out.length / 1024).toFixed(0)} KB, ${((performance.now() - t0) / 1000).toFixed(1)} s`);
if (process.argv[2]) writeFileSync(process.argv[2], JSON.stringify({W, H, x0, z0, room: Buffer.from(Uint8Array.from(room, v => v * 20)).toString('base64'), data, routes, lap: lap.length}));
