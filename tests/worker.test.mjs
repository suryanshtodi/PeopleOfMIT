// The background worker that unpacks world meshes: how its collision tables grow with the size of a mesh.
import assert from 'node:assert/strict';
import test from 'node:test';
import {gzipSync} from 'node:zlib';

const answers = new Map();
globalThis.onmessage = null;
globalThis.postMessage = ({id, out, err}) => { answers.get(id)(err ? Promise.reject(Error(err)) : out); };
await import('../game/world/worker.js');
let seq = 0;
const ask = (op, ...args) => new Promise(done => { answers.set(++seq, done); globalThis.onmessage({data: {id: seq, op, args}}); });

/** A square of n by n fields, `size` metres wide, in the file format of world/build.py. */
function file(size, n) {
  const nv = (n + 1) ** 2, ni = n * n * 6, p = new Uint16Array(nv * 4), N = new Int8Array(nv * 4), uv = new Int16Array(nv * 2), c = new Uint8Array(nv * 4), ix = new Uint16Array(ni);
  for (let z = 0, i = 0; z <= n; z++) for (let x = 0; x <= n; x++, i++) { p.set([x / n * 65535, 0, z / n * 65535, 0], i * 4); N.set([0, 127, 0, 0], i * 4); }
  for (let z = 0, o = 0; z < n; z++) for (let x = 0; x < n; x++, o += 6) { const a = z * (n + 1) + x; ix.set([a, a + n + 1, a + 1, a + 1, a + n + 1, a + n + 2], o); }
  const parts = [p, N, uv, c, ix].map(a => Buffer.from(a.buffer)), off = []; let at = 0;
  for (const b of parts) { off.push(at); at += b.length; }
  let head = JSON.stringify({s: size, o: [-size / 2, 0, -size / 2], groups: [{g: 'solid', nv, ni, off, wide: false}]});
  while ((head.length + 8) % 4) head += ' ';
  const start = Buffer.alloc(8); start.writeUInt32LE(0x3154494d, 0); start.writeUInt32LE(head.length, 4);
  return 'data:application/octet-stream;base64,' + gzipSync(Buffer.concat([start, Buffer.from(head), ...parts])).toString('base64');
}

test('the hills around the campus do not fill the memory of a phone', async () => {
  const {cols} = await ask('mesh', file(19600, 47), true), bytes = cols.start.byteLength + cols.list.byteLength;
  assert.ok(bytes < 1e6, `${(bytes / 1e6).toFixed(1)} MB of collision tables for one mesh`);
});

test('buildings and ground tiles keep columns of two metres', async () => {
  const {cols} = await ask('mesh', file(122, 20), true);
  assert.equal(cols.cell, 2);
  assert.equal(cols.nx, 61);
});

test('every triangle is listed in the columns it covers', async () => {
  for (const size of [40, 2700, 19600]) {
    const {cols: {v, start, list, nx, cell, x, z}} = await ask('mesh', file(size, 12), true);
    for (let t = 0; t < v.length / 9; t++) {
      const cx = (v[t * 9] + v[t * 9 + 3] + v[t * 9 + 6]) / 3, cz = (v[t * 9 + 2] + v[t * 9 + 5] + v[t * 9 + 8]) / 3, q = Math.floor((cz - z) / cell) * nx + Math.floor((cx - x) / cell);
      assert.ok(list.subarray(start[q], start[q + 1]).includes(t), `triangle ${t} of a mesh of ${size} m`);
    }
  }
});

test('far levels carry no tables', async () => { assert.equal((await ask('mesh', file(122, 4), false)).cols, null); });
