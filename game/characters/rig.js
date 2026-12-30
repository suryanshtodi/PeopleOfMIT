// Bones, clips and pose arithmetic. A pose is one rotation per bone, local to its parent, and the place of the hips in leg lengths.
export const BONES = 52, ROW = BONES * 3;
const names = ['pelvis', 'spine1', 'spine2', 'spine3', 'neck', 'head'];
for (const s of 'LR') names.push('clavicle' + s, 'arm' + s, 'fore' + s, 'hand' + s);
for (const s of 'LR') names.push('thigh' + s, 'calf' + s, 'foot' + s, 'ball' + s);
for (const s of 'LR') for (const f of ['thumb', 'index', 'middle', 'ring', 'pinky']) for (const i of [1, 2, 3]) names.push(f + i + s);
/** Bone numbers by name: B.head, B.handR … */
export const B = Object.fromEntries(names.map((n, i) => [n, i]));

/** A weight per bone: mask({spine1: .3, armR: 1}) also counts for every bone below unless it has its own weight. */
export function mask(weights, parents) {
  const m = new Float32Array(BONES);
  for (let i = 0; i < BONES; i++) m[i] = weights[names[i]] ?? (parents[i] < 0 ? 0 : m[parents[i]]);
  return m;
}

/** `file`: an ArrayBuffer or a promise of one. */
export async function loadClips(file, into = {}) {
  const buffer = await file, n = new DataView(buffer).getUint32(0, true), head = JSON.parse(new TextDecoder().decode(new Uint8Array(buffer, 4, n))), all = new Int16Array(buffer, 4 + n);
  for (const c of head.clips) {
    const moving = new Uint8Array(BONES), k = c.move.length, rest = [];
    for (const b of c.move) moving[b] = 1;
    for (let b = 0; b < BONES; b++) if (!moving[b]) rest.push(b);
    let at = c.at;
    const q = all.subarray(at, at += c.frames * k * 4), r = all.subarray(at, at += rest.length * 4), p = all.subarray(at, at + c.frames * 3);
    into[c.name] = {...c, q, r, p, rest, length: (c.frames - 1) / c.fps};
  }
  return into;
}

const tq = new Float32Array(BONES * 4), tp = new Float32Array(3);
/** Rotations and hips of a clip at `t` seconds, into scratch arrays. */
function sample(c, t, loop) {
  let f = t * c.fps;
  const last = c.frames - 1;
  f = loop ? (f % last + last) % last : Math.min(Math.max(f, 0), last);
  const i = Math.min(f | 0, last - 1), k = f - i, w = c.move.length * 4, q = c.q, a = i * w, b = a + w;
  for (let j = 0; j < c.move.length; j++) {
    const o = c.move[j] * 4, s = j * 4;
    for (let e = 0; e < 4; e++) tq[o + e] = q[a + s + e] + (q[b + s + e] - q[a + s + e]) * k;
  }
  for (let j = 0; j < c.rest.length; j++) { const o = c.rest[j] * 4; for (let e = 0; e < 4; e++) tq[o + e] = c.r[j * 4 + e]; }
  for (let e = 0; e < 3; e++) tp[e] = (c.p[i * 3 + e] + (c.p[i * 3 + 3 + e] - c.p[i * 3 + e]) * k) / 8192;
}

/** Local pose that clips are mixed into. */
export class Pose {
  constructor() { this.q = new Float32Array(BONES * 4); this.p = new Float32Array(3); this.sum = 0; }
  copy(o) { this.q.set(o.q); this.p.set(o.p); return this; }
  clear() { this.q.fill(0); this.p.fill(0); this.sum = 0; }
  /** Weighted sum; finish with done(). */
  add(clip, t, w, loop = true) {
    if (w <= 0) return;
    sample(clip, t, loop);
    const q = this.q;
    for (let o = 0; o < BONES * 4; o += 4) {
      const s = (q[o] * tq[o] + q[o + 1] * tq[o + 1] + q[o + 2] * tq[o + 2] + q[o + 3] * tq[o + 3] < 0 ? -w : w) / 32767;
      q[o] += tq[o] * s; q[o + 1] += tq[o + 1] * s; q[o + 2] += tq[o + 2] * s; q[o + 3] += tq[o + 3] * s;
    }
    for (let e = 0; e < 3; e++) this.p[e] += tp[e] * w;
    this.sum += w;
  }
  done() { const q = this.q, k = 1 / (this.sum || 1); for (let e = 0; e < 3; e++) this.p[e] *= k; for (let o = 0; o < BONES * 4; o += 4) unit(q, o); this.sum = 0; }
  /** Moves the pose towards a clip, per bone. `hips` is the share of the clip's hip movement. */
  over(clip, t, w, m, loop = true, hips = 0) {
    if (w <= .001) return;
    sample(clip, t, loop);
    for (let b = 0, o = 0; b < BONES; b++, o += 4) { const k = w * (m ? m[b] : 1); if (k > .001) turn(this.q, o, tq, o, k, 1 / 32767); }
    if (hips) for (let e = 0; e < 3; e++) this.p[e] += (tp[e] - this.p[e]) * hips * w;
  }
  mix(o, w) { for (let i = 0; i < BONES * 4; i += 4) turn(this.q, i, o.q, i, w, 1); for (let e = 0; e < 3; e++) this.p[e] += (o.p[e] - this.p[e]) * w; }
}
function unit(q, o) { const n = 1 / (Math.sqrt(q[o] * q[o] + q[o + 1] * q[o + 1] + q[o + 2] * q[o + 2] + q[o + 3] * q[o + 3]) || 1); q[o] *= n; q[o + 1] *= n; q[o + 2] *= n; q[o + 3] *= n; }
function turn(q, o, r, i, k, scale) {
  const s = q[o] * r[i] + q[o + 1] * r[i + 1] + q[o + 2] * r[i + 2] + q[o + 3] * r[i + 3] < 0 ? -k * scale : k * scale, u = 1 - k;
  q[o] = q[o] * u + r[i] * s; q[o + 1] = q[o + 1] * u + r[i + 1] * s; q[o + 2] = q[o + 2] * u + r[i + 2] * s; q[o + 3] = q[o + 3] * u + r[i + 3] * s;
  unit(q, o);
}

// ---- world space of one body ----
function mul(o, i, a, j, b, k) {        // o[i] = a[j] * b[k]
  const x = a[j], y = a[j + 1], z = a[j + 2], w = a[j + 3], X = b[k], Y = b[k + 1], Z = b[k + 2], W = b[k + 3];
  o[i] = w * X + x * W + y * Z - z * Y; o[i + 1] = w * Y - x * Z + y * W + z * X; o[i + 2] = w * Z + x * Y - y * X + z * W; o[i + 3] = w * W - x * X - y * Y - z * Z;
}
function spin(o, i, q, j, v, k) {       // o[i] = q[j] turns v[k]
  const x = q[j], y = q[j + 1], z = q[j + 2], w = q[j + 3], a = v[k], b = v[k + 1], c = v[k + 2], tx = 2 * (y * c - z * b), ty = 2 * (z * a - x * c), tz = 2 * (x * b - y * a);
  o[i] = a + w * tx + y * tz - z * ty; o[i + 1] = b + w * ty + z * tx - x * tz; o[i + 2] = c + w * tz + x * ty - y * tx;
}
const h4 = new Float32Array(4), a3 = new Float32Array(3), b3 = new Float32Array(3), c3 = new Float32Array(3);

/** Rest skeleton of a body, from the extras of body-m.glb or body-f.glb. */
export class Skeleton {
  constructor({rest, frames, parents}) {
    this.parents = parents;
    this.rest = new Float32Array(rest.flat());
    this.offset = new Float32Array(BONES * 3);
    this.back = new Float32Array(BONES * 4);
    const inv = this.back, F = frames.flat();
    for (let i = 0; i < BONES; i++) { inv[i * 4] = -F[i * 4]; inv[i * 4 + 1] = -F[i * 4 + 1]; inv[i * 4 + 2] = -F[i * 4 + 2]; inv[i * 4 + 3] = F[i * 4 + 3]; }
    for (let i = 1; i < BONES; i++) { const p = parents[i]; for (let e = 0; e < 3; e++) a3[e] = this.rest[i * 3 + e] - this.rest[p * 3 + e]; spin(this.offset, i * 3, inv, p * 4, a3, 0); }
    this.leg = this.rest[B.thighL * 3 + 1] - this.rest[B.footL * 3 + 1];
    this.ankle = this.rest[B.footL * 3 + 1];
    this.children = Array.from({length: BONES}, (_, i) => { const l = []; for (let c = i + 1; c < BONES; c++) if (c !== i && (parents[c] === i || l.includes(parents[c]))) l.push(c); return l; });
  }
}
/** World rotations and joints of one figure, in body space (metres, feet on y = 0, facing +z). */
export class Body {
  constructor(skeleton) { this.s = skeleton; this.w = new Float32Array(BONES * 4); this.x = new Float32Array(BONES * 3); }
  solve(pose) {
    const {s, w, x} = this;
    for (let e = 0; e < 4; e++) w[e] = pose.q[e];
    for (let e = 0; e < 3; e++) x[e] = s.rest[e] + pose.p[e] * s.leg;
    for (let i = 1; i < BONES; i++) { mul(w, i * 4, w, s.parents[i] * 4, pose.q, i * 4); this.place(i); }
  }
  place(i) { const {s, w, x} = this, p = s.parents[i] * 3; spin(a3, 0, w, s.parents[i] * 4, s.offset, i * 3); for (let e = 0; e < 3; e++) x[i * 3 + e] = x[p + e] + a3[e]; }
  shift(dx, dy, dz) { const x = this.x; for (let i = 0; i < x.length; i += 3) { x[i] += dx; x[i + 1] += dy; x[i + 2] += dz; } }
  /** Turns a bone and everything below it by the world rotation (x, y, z, w). */
  turn(bone, qx, qy, qz, qw) {
    const {s, w} = this, q = h4;
    q[0] = qx; q[1] = qy; q[2] = qz; q[3] = qw;
    const own = bone * 4;
    mul(w, own, q, 0, w, own);
    for (const c of s.children[bone]) { mul(w, c * 4, q, 0, w, c * 4); this.place(c); }
  }
  /** Turns by an angle around a world axis. */
  tilt(bone, x, y, z, angle) { const k = Math.sin(angle / 2); this.turn(bone, x * k, y * k, z * k, Math.cos(angle / 2)); }
  /** Smallest turn of `bone` that points the line from it to `tip` at the direction (x, y, z). */
  aim(bone, tip, x, y, z) {
    const X = this.x, i = bone * 3, j = tip * 3;
    let u = X[j] - X[i], v = X[j + 1] - X[i + 1], n = X[j + 2] - X[i + 2];
    const l = 1 / (Math.hypot(u, v, n) || 1), m = 1 / (Math.hypot(x, y, z) || 1);
    u *= l; v *= l; n *= l; x *= m; y *= m; z *= m;
    const w = 1 + u * x + v * y + n * z, a = v * z - n * y, b = n * x - u * z, c = u * y - v * x, k = 1 / (Math.hypot(a, b, c, w) || 1);
    this.turn(bone, a * k, b * k, c * k, w * k);
  }
  /** Two-bone reach: root, middle, end go to (x, y, z), the middle joint points along (px, py, pz). The end keeps its rotation. */
  reach(root, mid, end, x, y, z, px, py, pz) {
    const X = this.x, w = this.w, r = root * 3, m = mid * 3, e = end * 3, keep = w.slice(end * 4, end * 4 + 4);
    const l1 = Math.hypot(X[m] - X[r], X[m + 1] - X[r + 1], X[m + 2] - X[r + 2]), l2 = Math.hypot(X[e] - X[m], X[e + 1] - X[m + 1], X[e + 2] - X[m + 2]);
    let dx = x - X[r], dy = y - X[r + 1], dz = z - X[r + 2], d = Math.hypot(dx, dy, dz) || 1e-4;
    dx /= d; dy /= d; dz /= d;
    d = Math.min(Math.max(d, Math.abs(l1 - l2) + .01), (l1 + l2) * .9985);
    const k = px * dx + py * dy + pz * dz;
    px -= dx * k; py -= dy * k; pz -= dz * k;
    const n = 1 / (Math.hypot(px, py, pz) || 1), c = (l1 * l1 + d * d - l2 * l2) / (2 * d), h = Math.sqrt(Math.max(0, l1 * l1 - c * c)) * n;
    this.aim(root, mid, dx * c + px * h, dy * c + py * h, dz * c + pz * h);
    this.aim(mid, end, X[r] + dx * d - X[m], X[r + 1] + dy * d - X[m + 1], X[r + 2] + dz * d - X[m + 2]);
    this.setTurn(end, keep[0], keep[1], keep[2], keep[3]);
  }
  /** Gives a bone the world rotation q; what is below follows. */
  setTurn(bone, x, y, z, q) {
    const w = this.w, o = bone * 4, a = -w[o], b = -w[o + 1], c = -w[o + 2], d = w[o + 3];
    this.turn(bone, q * a + x * d + y * c - z * b, q * b - x * c + y * d + z * a, q * c + x * b - y * a + z * d, q * d - x * a - y * b - z * c);
  }
  /** Skin matrices as three rows of four per bone. */
  write(out, o) {
    const {s, w, x} = this;
    for (let i = 0; i < BONES; i++, o += 12) {
      mul(h4, 0, w, i * 4, s.back, i * 4);
      const [a, b, c, d] = h4, r = i * 3, X = s.rest[r], Y = s.rest[r + 1], Z = s.rest[r + 2];
      const m0 = 1 - 2 * (b * b + c * c), m1 = 2 * (a * b - c * d), m2 = 2 * (a * c + b * d), m4 = 2 * (a * b + c * d), m5 = 1 - 2 * (a * a + c * c), m6 = 2 * (b * c - a * d), m8 = 2 * (a * c - b * d), m9 = 2 * (b * c + a * d), m10 = 1 - 2 * (a * a + b * b);
      out[o] = m0; out[o + 1] = m1; out[o + 2] = m2; out[o + 3] = x[r] - (m0 * X + m1 * Y + m2 * Z);
      out[o + 4] = m4; out[o + 5] = m5; out[o + 6] = m6; out[o + 7] = x[r + 1] - (m4 * X + m5 * Y + m6 * Z);
      out[o + 8] = m8; out[o + 9] = m9; out[o + 10] = m10; out[o + 11] = x[r + 2] - (m8 * X + m9 * Y + m10 * Z);
    }
  }
  joint(bone, out) { out.x = this.x[bone * 3]; out.y = this.x[bone * 3 + 1]; out.z = this.x[bone * 3 + 2]; return out; }
}
