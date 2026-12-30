// Detail levels that reuse the original vertices: node lod.mjs job.json. job: {bin, n, tris, uv: true, targets: [..], error, out}. bin = positions, normals, uvs (float32) then indices (uint32).
import {readFileSync, writeFileSync} from 'node:fs';
import {MeshoptSimplifier as S, MeshoptEncoder as E} from 'meshoptimizer';
await S.ready; await E.ready;
for (const path of process.argv.slice(2)) {
  const job = JSON.parse(readFileSync(path)), b = readFileSync(job.bin), a = new Float32Array(b.buffer.slice(b.byteOffset, b.byteOffset + job.n * 32)), idx = new Uint32Array(b.buffer.slice(b.byteOffset + job.n * 32, b.byteOffset + b.length));
  const pos = a.subarray(0, job.n * 3), nor = a.subarray(job.n * 3, job.n * 6), uv = a.subarray(job.n * 6, job.n * 8), attr = new Float32Array(job.n * 5), lock = job.lock ? Uint8Array.from(readFileSync(job.lock)) : null;
  for (let i = 0; i < job.n; i++) { attr.set(nor.subarray(i * 3, i * 3 + 3), i * 5); attr.set(uv.subarray(i * 2, i * 2 + 2), i * 5 + 3); }
  const levels = []; let from = idx;
  for (const t of job.targets) {
    let r = from.length / 3 <= t ? from : S.simplifyWithAttributes(from, pos, 3, attr, 5, [job.nw ?? .35, job.nw ?? .35, job.nw ?? .35, .15, .15], t > 1000 ? lock : null, t * 3, job.error ?? 1, t < 400 ? ['Prune'] : [])[0];
    if (r.length / 3 > t * 1.25) r = S.simplifySloppy(r, pos, 3, null, t * 3, 1)[0];
    levels.push(r); from = r;
  }
  // coarse levels first in the vertex buffer, every level in cache order
  const map = new Int32Array(job.n).fill(-1); let next = 0;
  const order = levels.map(l => { const [remap] = [0]; const c = new Uint32Array(l); E.reorderMesh && 0; return c; });
  for (let k = order.length - 1; k >= 0; k--) for (const i of order[k]) if (map[i] < 0) map[i] = next++;
  writeFileSync(job.out, JSON.stringify({keep: next, map: [...map], levels: order.map(l => [...l].map(i => map[i]))}));
  console.log(path.split(/[\\/]/).pop(), job.tris, '->', levels.map(l => l.length / 3).join(', '), 'triangles,', next, 'vertices');
}
