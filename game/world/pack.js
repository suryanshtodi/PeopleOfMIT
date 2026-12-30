// How world files are packed for the way to the player (scripts/pack.mjs) and unpacked again. A stream is a table of n rows with
// k whole numbers each; packed, it holds the difference to the row above, one byte plane after another, which gzip likes far better.
const VIEW = {1: Uint8Array, 2: Uint16Array, 4: Uint32Array};
/** The five streams of a draw group: position, normal, texture coordinates, colour, triangles as [rows, columns, bytes]. */
export const streams = g => [[g.nv, 4, 2], [g.nv, 4, 1], [g.nv, 2, 2], [g.nv, 4, 1], [g.ni, 1, g.wide ? 4 : 2]];

export function split(bytes, n, k, size) {
  const a = new VIEW[size](bytes.buffer, bytes.byteOffset, n * k), out = new Uint8Array(n * k * size);
  let o = 0;
  for (let c = 0; c < k; c++) for (let s = 0; s < size; s++, o += n) for (let i = 0, last = 0; i < n; i++) { const v = a[i * k + c]; out[o + i] = v - last >>> s * 8; last = v; }
  return out;
}
/** Undoes split() in place. */
export function join(bytes, n, k, size) {
  const src = bytes.slice(), a = new VIEW[size](bytes.buffer, bytes.byteOffset, n * k);
  let o = 0;
  for (let c = 0; c < k; c++, o += n * size) {
    let v = 0;
    if (size === 1) for (let i = 0; i < n; i++) a[i * k + c] = v += src[o + i];
    else if (size === 2) for (let i = 0; i < n; i++) a[i * k + c] = v += src[o + i] | src[o + n + i] << 8;
    else for (let i = 0; i < n; i++) a[i * k + c] = v += src[o + i] | src[o + n + i] << 8 | src[o + n * 2 + i] << 16 | src[o + n * 3 + i] << 24;
  }
}
/** Unpacks the marked streams of a mesh whose header is `head` and whose data begins at `at`. */
export function unpackMesh(buf, head, at) {
  for (const g of head.groups) if (g.z) { streams(g).forEach(([n, k, size], i) => { if (g.z[i]) join(new Uint8Array(buf, at + g.off[i], n * k * size), n, k, size); }); delete g.z; }
}
/** Terrain map: kinds, then heights. Four bytes in front mark the packed form; the heights then follow split(), row after row. */
export const GROUND = [71, 77, 68, 49];
export function unpackGround(buf, w, h) {
  if (buf.byteLength !== w * h * 3 + 4) return buf;
  const out = new Uint8Array(buf, 4).slice(), high = new Uint8Array(w * h * 2);
  high.set(out.subarray(w * h)); join(high, w * h, 1, 2); out.set(high, w * h);
  return out.buffer;
}
