// Smaller files for the hosted site, without losing a bit. Every packed file is unpacked again here and compared.
import {gzip as gz, gunzipSync, constants} from 'node:zlib';
import {promisify} from 'node:util';
import {GROUND, join, split, streams, unpackGround, unpackMesh} from '../game/world/pack.js';
const zip = promisify(gz), gzip = (b, level = 9) => zip(b, {level, strategy: constants.Z_DEFAULT_STRATEGY});
const plain = b => b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength);

/** A world mesh (format in world/CONTRACT.md): each stream is packed only if that makes it smaller. */
export async function packMesh(file) {
  const raw = new Uint8Array(plain(gunzipSync(file))), v = new DataView(raw.buffer);
  if (v.getUint32(0, true) !== 0x3154494d) throw Error('not a mesh');
  const n = v.getUint32(4, true), head = JSON.parse(new TextDecoder().decode(raw.subarray(8, 8 + n))), at = 8 + n;
  if (head.groups.some(g => g.z)) return file;
  const body = raw.slice(at);
  await Promise.all(head.groups.map(async g => {
    g.z = await Promise.all(streams(g).map(async ([rows, k, size], i) => {
      const own = body.slice(g.off[i], g.off[i] + rows * k * size), packed = split(own, rows, k, size), [a, b] = await Promise.all([gzip(own, 6), gzip(packed, 6)]);
      if (b.length >= a.length * .98) return 0;
      body.set(packed, g.off[i]);
      return 1;
    }));
  }));
  let text = JSON.stringify(head); while ((8 + text.length) % 4) text += ' ';
  const out = Buffer.alloc(8 + text.length + body.length); raw.subarray(0, 4).forEach((b, i) => out[i] = b); out.writeUInt32LE(text.length, 4); out.write(text, 8, 'latin1'); out.set(body, 8 + text.length);
  const small = await gzip(out);
  if (small.length >= file.length) return file;
  // the way back, exactly as the game does it
  const back = plain(gunzipSync(small)), m = new DataView(back).getUint32(4, true), h2 = JSON.parse(new TextDecoder().decode(new Uint8Array(back, 8, m)));
  unpackMesh(back, h2, 8 + m);
  if (Buffer.compare(Buffer.from(back, 8 + m), Buffer.from(raw.buffer, at))) throw Error('packing changed a mesh');
  return small;
}
export async function packGround(file, w, h) {
  const raw = new Uint8Array(plain(gunzipSync(file)));
  if (raw.length !== w * h * 3) return file;
  const small = await gzip(Buffer.concat([Buffer.from(GROUND), raw.subarray(0, w * h), split(raw.slice(w * h), w * h, 1, 2)]));
  if (Buffer.compare(Buffer.from(unpackGround(plain(gunzipSync(small)), w, h)), Buffer.from(raw))) throw Error('packing changed the terrain');
  return small;
}
/** Models and movements: the host compresses scripts and text by itself, but not these. */
export async function packModel(file) { const small = await gzip(file); return small.length < file.length * .95 ? small : file; }
export {join};
