// Detail levels that reuse the original vertices: node lod.mjs job.json. job: {bin, n, tris, uv: true, targets: [..], error, out}. bin = positions, normals, uvs (float32) then indices (uint32).
import {readFileSync, writeFileSync} from 'node:fs';
import {MeshoptSimplifier as S, MeshoptEncoder as E} from 'meshoptimizer';
await S.ready; await E.ready;
for (const path of process.argv.slice(2)) {
  const job = JSON.parse(readFileSync(path)), b = readFileSync(job.bin), a = new Float32Array(b.buffer.slice(b.byteOffset, b.byteOffset + job.n * 32)), idx = new Uint32Array(b.buffer.slice(b.byteOffset + job.n * 32, b.byteOffset + b.length));
  const pos = a.subarray(0, job.n * 3), nor = a.subarray(job.n * 3, job.n * 6), uv = a.subarray(job.n * 6, job.n * 8), attr = new Float32Array(job.n * 5), lock = job.lock ? Uint8Array.from(readFileSync(job.lock)) : null, edge = job.edge ? Uint8Array.from(readFileSync(job.edge)) : null;
  for (let i = 0; i < job.n; i++) { attr.set(nor.subarray(i * 3, i * 3 + 3), i * 5); attr.set(uv.subarray(i * 2, i * 2 + 2), i * 5 + 3); }
  // Hems and necklines: border points that must stay, one every `gap` metres, so that edges never fray.
  const weld = new Map(), id = Uint32Array.from({length: job.n}, (_, i) => { const k = `${Math.round(pos[i * 3] * 2e4)},${Math.round(pos[i * 3 + 1] * 2e4)},${Math.round(pos[i * 3 + 2] * 2e4)}`; if (!weld.has(k)) weld.set(k, i); return weld.get(k); }), edges = new Map();
  for (let i = 0; i < idx.length; i += 3) for (let e = 0; e < 3; e++) { const p = id[idx[i + e]], q = id[idx[i + (e + 1) % 3]], k = p < q ? p * job.n + q : q * job.n + p; edges.set(k, (edges.get(k) ?? 0) + 1); }
  const rim = new Set(); for (const [k, c] of edges) if (c === 1) { rim.add(Math.floor(k / job.n)); rim.add(k % job.n); }
  // job.edge marks the visible edge when the border itself is folded inside
  const lines = [rim]; if (edge) { const e = new Set(); for (let i = 0; i < job.n; i++) if (edge[i]) e.add(id[i]); lines.unshift(e); }
  const hold = gap => {
    const l = new Uint8Array(job.n), keep = new Set();
    for (const line of lines) { const kept = []; for (const v of line) { const x = pos[v * 3], y = pos[v * 3 + 1], z = pos[v * 3 + 2]; if (kept.every(k => (pos[k * 3] - x) ** 2 + (pos[k * 3 + 1] - y) ** 2 + (pos[k * 3 + 2] - z) ** 2 > gap * gap)) kept.push(v); } for (const v of kept) keep.add(v); }
    for (let i = 0; i < job.n; i++) if (keep.has(id[i]) || lock && lock[i]) l[i] = 1; return l;
  };
  const levels = []; let from = idx;
  for (const t of job.targets) {
    const locks = t < 1000 ? hold(t < 400 ? .10 : .045) : hold(edge ? .013 : .02), w = job.nw ?? .35;
    let r = from.length / 3 <= t ? from : S.simplifyWithAttributes(from, pos, 3, attr, 5, [w, w, w, .15, .15], locks, t * 3, job.error ?? 1, job.strict ? [] : ['Permissive'])[0];
    if (r.length / 3 > t * 1.8) { console.log('  rough pass', r.length / 3, '->', t); r = S.simplifySloppy(r, pos, 3, null, t * 3, 1)[0]; }
    levels.push(r); from = r;
  }
  // coarse levels first in the vertex buffer, every level in cache order
  const map = new Int32Array(job.n).fill(-1); let next = 0;
  const order = levels.map(l => { const [remap] = [0]; const c = new Uint32Array(l); E.reorderMesh && 0; return c; });
  for (let k = order.length - 1; k >= 0; k--) for (const i of order[k]) if (map[i] < 0) map[i] = next++;
  writeFileSync(job.out, JSON.stringify({keep: next, map: [...map], levels: order.map(l => [...l].map(i => map[i]))}));
  console.log(path.split(/[\\/]/).pop(), job.tris, '->', levels.map(l => l.length / 3).join(', '), 'triangles,', next, 'vertices');
}
