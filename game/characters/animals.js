// Dogs and cats: same drawing as people, own skeleton and clips.
import * as T from 'three';
import {Body, Pose, Skeleton, loadClips} from './rig.js';
import {bytes, picture, readGlb, url} from './people.js';
import {hash} from './looks.js';

const smooth = t => t * t * (3 - 2 * t), clamp = (v, a, b) => Math.min(b, Math.max(a, v));
// fur over the ginger parts, fur over the white parts
const COATS = {dog: [[[.38, .23, .11], [.56, .43, .28]], [[.50, .33, .17], [.70, .58, .43]], [[.045, .033, .028], [.34, .21, .11]], [[.20, .11, .06], [.33, .22, .14]], [[.60, .50, .38], [.76, .70, .61]], [[.03, .025, .022], [.07, .055, .045]], [[.42, .27, .13], [.78, .73, .66]]],
  cat: [[[.44, .20, .06], [.75, .66, .55]], [[.10, .09, .08], [.62, .60, .56]], [[.03, .027, .025], [.05, .045, .04]], [[.22, .17, .12], [.40, .34, .27]]]};
const CLIP = {idle: 'idle', walk: 'idle', sit: 'sit', sleep: 'sleep', scratch: 'scratch-ear', bark: 'bark', talk: 'bark', wave: 'bark', cheer: 'play-bow', play: 'play-bow', shake: 'shake-off', phone: 'idle-alert', alert: 'idle-alert'};

/** Loads both kinds on first use: {dog: {part, skeleton}, cat: …, clips}. */
export function animals(people) {
  let kit = null;
  return () => kit ??= (async () => {
    const clips = {}, [dog, cat, map] = await Promise.all([readGlb('dog.glb'), readGlb('cat.glb'), picture('fur.webp'), loadClips(bytes(url('animals.bin')), clips)]);
    const one = (glb, name) => ({skeleton: new Skeleton(glb.extras), box: glb.extras.box, names: glb.extras.names, part: people.addPart(glb.parts[name], 'fur', 'fur', {map, tex: [1, 0, name === 'cat' ? 1 : 0, 1], side: T.DoubleSide})});
    return {dog: one(dog, 'dog'), cat: one(cat, 'cat'), clips};
  })();
}

export class Animal {
  constructor(ctx, people, load, kind, seed) {
    const n = hash(seed);
    Object.assign(this, {ctx, kind, slot: people.add(), seed: n % 1000 / 1000, pose: new Pose(), from: new Pose(), fade: 1, time: n % 40, phase: 0, clip: '', v: 0, beat: n % 4, skipped: 0, first: true, load: null, look: {yaw: 0}});
    this.s = {x: 0, y: 0, z: 0, yaw: 0, speed: 0, scale: (kind === 'dog' ? .9 : .95) + this.seed * .18, target: null, sole: 0};
    load().then(kit => {
      if (!this.slot) return;
      const coat = COATS[kind][n % COATS[kind].length], d = this.slot.d;
      this.kit = kit[kind]; this.clips = kit.clips; this.body = new Body(this.kit.skeleton); this.ready = true; this.slot.wear = [[this.kit.part, 0, 0, 0]];
      this.ears = this.kit.names.flatMap((name, i) => /^ear/.test(name) ? [[i, name.endsWith('l') ? -1 : 1]] : []); this.flop = kind === 'dog' ? [0, 1.1, 0, .7][n % 4] : 0; this.head = this.kit.names.indexOf('head'); this.neck = this.kit.names.indexOf('spine_5'); this.tail = ['tail_1', 'tail_2', 'tail_3', 'tail_4'].map(b => this.kit.names.indexOf(b));
      d.set([...coat[0], this.seed, ...coat[1], 0], 16);
    }).catch(error => console.warn('Animals: ' + error.message));
  }
  place(x, y, z) { const s = this.s, p = this.slot; s.x = x; s.y = y; s.z = z; if (p) { p.x = x; p.y = y; p.z = z; } }
  hands() {}
  lowest() {
    const {w, x} = this.body;
    let low = 9;
    this.kit.box.forEach((c, i) => {
      if (!c) return;
      const [X, Y, Z, W] = w.subarray(i * 4, i * 4 + 4), a = 2 * (X * Y + Z * W), b = 1 - 2 * (X * X + Z * Z), d = 2 * (Y * Z - X * W);
      low = Math.min(low, x[i * 3 + 1] + a * c[0] + b * c[1] + d * c[2] - Math.hypot(a * c[3], b * c[4], d * c[5]));
    });
    return low;
  }
  remove() { this.slot?.remove(); this.slot = null; }
  /** anim: what to do while standing still. */
  update(dt, frame, anim = this.anim) {
    const {slot, s} = this;
    if (!slot || !this.ready) return;
    this.skipped += dt;
    const every = !slot.seen && !slot.casts ? 0 : slot.near < 22 ? 1 : 3, bones = slot.ownPose(), d = slot.d;
    if (!bones) return;
    d[0] = s.x; d[1] = s.y; d[2] = s.z; d[3] = s.scale; d[4] = Math.sin(s.yaw); d[5] = Math.cos(s.yaw);
    if (!this.first && (!every || (frame + this.beat) % every)) return;
    dt = Math.min(this.skipped, .2); this.skipped = 0;
    const P = this.pose, C = this.clips, b = this.body;
    this.time += dt; this.v += (s.speed - this.v) * (1 - Math.exp(-dt * 9));
    const v = this.v / s.scale, moving = v > .08, want = moving ? 'move' : CLIP[anim] ?? 'idle';
    if (want !== this.clip) { if (!this.first) { this.from.copy(P); this.fade = 0; } this.clip = want; this.at = 0; }
    this.at += dt;
    P.clear();
    if (moving) {
      const t = smooth(clamp((v - .6) / .5, 0, 1)), r = smooth(clamp((v - 1.7) / 1.1, 0, 1)), stride = (C.walk.stride * (1 - t) + C.trot.stride * t) * (1 - r) + C.run.stride * r;
      this.phase = (this.phase + dt * v / (stride * clamp(v / 1.2, 1, 1.9))) % 1;
      P.add(C.walk, this.phase * C.walk.length, 1 - t); P.add(C.trot, this.phase * C.trot.length, t * (1 - r)); P.add(C.run, this.phase * C.run.length, t * r);
    } else P.add(C[want], want === 'idle' ? this.time : this.at, 1);
    P.done();
    if (this.fade < 1) { this.fade = Math.min(1, this.fade + dt / (moving ? .25 : .6)); P.mix(this.from, 1 - smooth(this.fade)); }
    b.solve(P);
    if (this.flop) for (const [ear, side] of this.ears) b.tilt(ear, 0, 0, 1, side * this.flop);
    b.shift(0, -this.lowest(), 0);                          // paws or the lying body touch the ground
    const sin = Math.sin(s.yaw), cos = Math.cos(s.yaw), h = this.ctx.world, f = h.height(s.x + sin * .22, s.z + cos * .22, s.y + .3), g = h.height(s.x - sin * .22, s.z - cos * .22, s.y + .3);
    if (f !== null && g !== null && Math.abs(f - g) < .4) { const a = Math.atan2(f - g, .44); this.slope = (this.slope ?? a) + (a - (this.slope ?? a)) * (1 - Math.exp(-dt * 8)); if (Math.abs(this.slope) > .02) b.tilt(0, 1, 0, 0, -this.slope); }
    let yaw = 0;
    if (s.target && want !== 'sleep') { const dx = s.target.x - s.x, dz = s.target.z - s.z; yaw = Math.atan2(dx * cos - dz * sin, dx * sin + dz * cos); yaw = Math.abs(yaw) > 1.9 ? 0 : clamp(yaw, -.9, .9); }
    this.look.yaw += (yaw - this.look.yaw) * (1 - Math.exp(-dt * 4));
    if (Math.abs(this.look.yaw) > .01) { b.tilt(this.neck, 0, 1, 0, this.look.yaw * .4); b.tilt(this.head, 0, 1, 0, this.look.yaw * .5); }
    if (want !== 'sleep' && this.kind === 'dog') { const near = s.target ? 1 : .35, wag = Math.sin(this.time * (9 + near * 7)) * .22 * near; for (const t of this.tail) b.tilt(t, 0, 1, 0, wag); }
    b.write(bones, 0);
    this.first = false;
  }
}
