// One moving person: chooses and mixes clips from what the game says (speed, mode, emote, load), then places feet, hands and head.
import {GESTURES} from './gestures.js';
import {B, Body, Pose, mask} from './rig.js';

const smooth = t => t * t * (3 - 2 * t), clamp = (v, a, b) => Math.min(b, Math.max(a, v)), wrap = a => Math.atan2(Math.sin(a), Math.cos(a));
let M = null;
/** Bone weights for layers; needs the parents of the skeleton once. */
const masks = parents => M ??= {
  upper: mask({spine1: .25, spine2: .6, spine3: .9, neck: .8, head: .8}, parents), arms: mask({clavicleL: 1, clavicleR: 1}, parents), right: mask({clavicleR: 1}, parents), left: mask({clavicleL: 1}, parents),
  fingersR: mask({thumb1R: 1, index1R: 1, middle1R: 1, ring1R: 1, pinky1R: 1}, parents), fingersL: mask({thumb1L: 1, index1L: 1, middle1L: 1, ring1L: 1, pinky1L: 1}, parents)};

/** What the hands do for a load: r and l = hand places in chest space (right, up, forward from the breastbone, metres), n = where the palm looks. */
const LOADS = {
  cup: {r: [.17, -.10, .30], turn: [0, .3, 0], grip: .8}, plate: {r: [.14, -.12, .32], turn: [0, 0, 0], grip: .35}, umbrella: {r: [.13, -.02, .24], turn: [0, 0, 0], grip: 1},
  parcels: {r: [.195, -.20, .27], l: [-.195, -.20, .27], grip: .12}, phone: null};
for (const k of ['glass', 'cone', 'wrap', 'fruit', 'bottle', 'packet']) LOADS[k] = LOADS.cup;
LOADS.bowl = LOADS.plate;

const times = (a, b) => [a[3] * b[0] + a[0] * b[3] + a[1] * b[2] - a[2] * b[1], a[3] * b[1] - a[0] * b[2] + a[1] * b[3] + a[2] * b[0], a[3] * b[2] + a[0] * b[1] - a[1] * b[0] + a[2] * b[3], a[3] * b[3] - a[0] * b[0] - a[1] * b[1] - a[2] * b[2]];
/** Rotation whose y axis is u and whose z axis is as near to f as it can be. */
function frame(u, f) {
  const l = Math.hypot(...u), y = u.map(v => v / l), d = f[0] * y[0] + f[1] * y[1] + f[2] * y[2], g = f.map((v, e) => v - y[e] * d), n = Math.hypot(...g), z = g.map(v => v / n), x = [y[1] * z[2] - y[2] * z[1], y[2] * z[0] - y[0] * z[2], y[0] * z[1] - y[1] * z[0]], t = x[0] + y[1] + z[2];
  const q = t > 0 ? [y[2] - z[1], z[0] - x[2], x[1] - y[0], 1 + t] : x[0] > y[1] && x[0] > z[2] ? [1 + x[0] - y[1] - z[2], x[1] + y[0], z[0] + x[2], y[2] - z[1]] : y[1] > z[2] ? [x[1] + y[0], 1 - x[0] + y[1] - z[2], y[2] + z[1], z[0] - x[2]] : [z[0] + x[2], y[2] + z[1], 1 - x[0] - y[1] + z[2], x[1] - y[0]], m = 1 / Math.hypot(...q);
  return q.map(v => v * m);
}

export class Figure {
  /** kit = {skeletons: {m, f}, clips} */
  constructor(kit, seed = Math.random()) {
    this.kit = kit; this.seed = seed; this.pose = new Pose(); this.from = new Pose(); this.fade = 1; this.fadeTime = .25;
    this.phase = seed; this.time = seed * 40; this.state = ''; this.v = 0; this.yaw = 0; this.lean = 0; this.bank = 0; this.stateAt = 0; this.landed = 9; this.airTime = 0; this.drop2 = 0;
    this.look = {yaw: 0, pitch: 0}; this.eye = {x: 0, y: 0, next: 0, tx: 0, ty: 0}; this.blinkAt = 1 + seed * 4; this.step = [0, 0]; this.drop = 0; this.hold = 0; this.load = null; this.pedal = 0; this.first = true;
    this.body = null; this.sex = ''; this.face = {blink: 0, smile: .1, open: 0, surprise: 0};
  }
  wear(sex) { if (sex !== this.sex) { this.sex = sex; this.body = new Body(this.kit.skeletons[sex]); masks(this.body.s.parents); } }
  enter(state, time = .25) { if (state === this.state) return; if (!this.first) { this.from.copy(this.pose); this.fade = 0; this.fadeTime = time; } this.state = state; this.stateAt = 0; }

  /**
   * s: {x, y, z, yaw, speed, air, vy, mode, steer, scale, sole, emote: {name, t, loop} | null, load, talk, phone, target: {x, y, z} | null, ground(x, z, y)}
   * out: row of bone matrices.
   */
  update(dt, s, out, detail = 0) {
    const {clips} = this.kit, P = this.pose, body = this.body, scale = s.scale || 1, female = this.sex === 'f';
    this.time += dt; this.stateAt += dt;
    const old = this.v, turned = wrap(s.yaw - this.yaw) / Math.max(dt, .001);
    this.yaw = s.yaw;
    this.v += (s.speed - this.v) * (1 - Math.exp(-dt * 11));
    if (this.first) this.v = s.speed;
    const speed = this.v / scale, sits = s.mode === 'sit' || s.mode === 'ride' || s.mode === 'drive' || s.mode === 'cycle';
    this.lean += (clamp((this.v - old) / Math.max(dt, .001) * .022, -.16, .2) - this.lean) * (1 - Math.exp(-dt * 7));
    this.bank += (clamp(-turned * this.v * .011, -.14, .14) - this.bank) * (1 - Math.exp(-dt * 6));
    if (s.air && !sits) this.airTime += dt; else { if (this.airTime > .16) this.landed = 0; this.airTime = 0; }
    this.landed += dt;
    this.drop2 += ((this.airTime > .07 ? 1 : 0) - this.drop2) * (1 - Math.exp(-dt * 11));    // arms stay lower in a jump than in the clip
    const aloft = this.airTime > .07, emote = s.emote && clips[s.emote.name] ? s.emote : null, whole = emote && !sits && !aloft && speed < .4;
    this.enter(sits ? s.mode : aloft ? 'air' : whole ? 'emote:' + s.emote.name : 'move', aloft ? .12 : sits || this.state === 'sit' ? .45 : this.state === 'air' ? .14 : .28);

    // ---- base movement ----
    P.clear();
    if (this.state === 'sit' || this.state === 'ride') P.add(s.talk ? clips.sittalk : clips.sit, this.time, 1);
    else if (this.state === 'drive' || this.state === 'cycle') P.add(clips.drive, this.time * .3, 1);
    else if (this.state === 'air') P.add(clips.air, this.time, 1);
    else if (whole) P.add(clips[s.emote.name], s.emote.t, 1, s.emote.loop);
    else {
      const walk = s.phone === 'text' ? clips.text : s.load === 'parcels' ? clips.carry : female ? clips.walkf : this.seed < .5 ? clips.walk : clips.stroll, go = smooth(clamp((speed - .08) / .5, 0, 1)), run = smooth(clamp((speed - 1.9) / 1.0, 0, 1)), fast = smooth(clamp((speed - 3.4) / 2.6, 0, 1));
      const stride = walk.stride * clamp(.55 + speed * .42, .7, 1.18), length = (stride * (1 - run) + run * (clips.run.stride * clamp(speed / 3.1, .8, 1.12) * (1 - fast) + clips.sprint.stride * fast)) || 1;
      this.phase = (this.phase + dt * speed / length) % 1;
      const idle = s.phone ? clips.phone : s.talk ? clips.talk : clips[['idle', 'idle2', 'idle', 'listen', 'idle2', 'fold'][Math.floor(this.time / 11 + this.seed * 6) % 6]];
      if (idle !== this.idle) { if (this.idle && go < 1) { this.from.copy(this.last ?? P); this.fade = 0; this.fadeTime = .7; } this.idle = idle; }
      P.add(idle, this.time, 1 - go);
      P.add(walk, this.phase * walk.length, go * (1 - run));
      P.add(clips.run, this.phase * clips.run.length, run * (1 - fast));
      P.add(clips.sprint, this.phase * clips.sprint.length, run * fast);
    }
    P.done();
    if (this.landed < .55 && this.state === 'move') P.over(clips.land, .22 + this.landed * 1.5, smooth(1 - this.landed / .55) * (speed < 1 ? 1 : .25), null, false, 1);
    if (emote && !whole && this.state !== 'air') { const e = clips[emote.name], end = emote.loop ? 1 : clamp((e.length - emote.t) / .3, 0, 1); P.over(e, emote.t, smooth(clamp(emote.t / .25, 0, 1)) * end, M.upper, emote.loop); }
    this.last ??= new Pose();
    if (this.fade < 1) { this.fade = Math.min(1, this.fade + dt / this.fadeTime); P.mix(this.from, 1 - smooth(this.fade)); }
    this.last.copy(P);

    // ---- in space ----
    body.solve(P);
    const X = body.x, up = s.sole || 0, floor = -s.y, sin = Math.sin(s.yaw), cos = Math.cos(s.yaw);
    const under = (x, z, high) => { const g = s.ground?.(s.x + (x * cos + z * sin) * scale, s.z + (z * cos - x * sin) * scale, s.y + high); return g === null || g === undefined ? null : (g + floor) / scale; };
    if (sits) {
      const seat = s.mode === 'drive' || s.mode === 'ride' ? .088 : s.mode === 'cycle' ? .075 : .09;
      body.shift(-X[0], seat - (X[B.thighL * 3 + 1] + X[B.thighR * 3 + 1]) / 2, (s.mode === 'cycle' ? 0 : -.04) - X[2]);
      if (s.mode === 'cycle') this.ride(dt, s, scale); else this.sit(s, scale, under);
    } else {
      if (this.lean || this.bank) { if (Math.abs(this.lean) > .004) body.tilt(B.pelvis, 1, 0, 0, this.lean); if (Math.abs(this.bank) > .004) body.tilt(B.pelvis, 0, 0, 1, this.bank); }
      if (this.state === 'move' || this.state === 'air') this.relax(clamp(1 - this.v / 4, .25, 1), s.build || 0);
      if (detail === 0 && !s.air && s.ground) this.feet(dt, under, up);
      else if (this.drop || this.step[0] || this.step[1]) { this.drop *= .85; this.step[0] *= .85; this.step[1] *= .85; body.shift(0, this.drop, 0); }
    }
    if (s.tilt) { const h = X[1]; body.tilt(B.pelvis, 0, 0, 1, s.tilt); body.shift(X[0] * (Math.cos(s.tilt) - 1) - h * Math.sin(s.tilt), h * (Math.cos(s.tilt) - 1), 0); }
    if (s.pitch) body.tilt(B.pelvis, 1, 0, 0, -s.pitch);
    this.carry(dt, s, scale);
    this.head(dt, s, scale, cos, sin, emote);
    if (whole && GESTURES[s.emote.name]) { this.relax(1, s.build || 0); GESTURES[s.emote.name].act(this, body, s.emote.t); }
    body.write(out, 0);
    this.first = false;
  }

  /** The clips come from a broad game figure: arms closer to the body, feet closer together. */
  relax(k, heavy) {
    const b = this.body, X = b.x, still = clamp(1 - this.v / .8, 0, 1) * k, arm = (.17 - heavy * .1) * k + this.drop2 * .62;
    if (!this.load || this.hold < .5) { b.tilt(B.armL, 0, 0, 1, -arm); b.tilt(B.armR, 0, 0, 1, arm); }
    if (still < .02) return;
    let lift = .05; const at = [];
    for (let i = 0; i < 2; i++) {
      const f = (i ? B.footR : B.footL) * 3, c = (i ? B.calfR : B.calfL) * 3, h = (i ? B.thighR : B.thighL) * 3, side = i ? -1 : 1, want = side * Math.max(.080, Math.abs(X[f]) * .42);
      const x = Math.abs(X[f]) > Math.abs(want) ? X[f] + (want - X[f]) * still : X[f], long = .992 * (Math.hypot(X[c] - X[h], X[c + 1] - X[h + 1], X[c + 2] - X[h + 2]) + Math.hypot(X[f] - X[c], X[f + 1] - X[c + 1], X[f + 2] - X[c + 2]));
      lift = Math.min(lift, Math.sqrt(Math.max(0, long * long - (x - X[h]) ** 2 - (X[f + 2] - X[h + 2]) ** 2)) - X[h + 1] + X[f + 1]); at.push(x, X[f + 1], X[f + 2]);
    }
    b.shift(0, Math.max(0, lift) * still, 0);                 // the straighter leg carries, its knee is not bent
    for (let i = 0; i < 2; i++) { const side = i ? -1 : 1, f = i ? B.footR : B.footL; b.reach(i ? B.thighR : B.thighL, i ? B.calfR : B.calfL, f, at[i * 3], at[i * 3 + 1], at[i * 3 + 2], side * .15, 0, 1); b.tilt(f, 0, 1, 0, -side * .12 * still); }
  }
  /** Feet follow steps and slopes; the hips sink to the lower foot. */
  feet(dt, under, up) {
    const b = this.body, X = b.x, k = 1 - Math.exp(-dt * 14);
    let low = 0;
    for (let i = 0; i < 2; i++) {
      const f = (i ? B.footR : B.footL) * 3, g = under(X[f], X[f + 2] + .05, .45), h = g === null || Math.abs(g) > .42 ? 0 : g;
      this.step[i] += (h - this.step[i]) * k;
      if (Math.abs(this.step[i]) < .002) this.step[i] = 0;
      low = Math.min(low, this.step[i]);
    }
    this.drop += (low - this.drop) * k;
    if (Math.abs(this.drop) < .002) this.drop = 0;
    if (!this.drop && !this.step[0] && !this.step[1]) return;
    b.shift(0, this.drop, 0);
    for (let i = 0; i < 2; i++) { const f = i ? B.footR : B.footL, d = this.step[i] - this.drop; if (Math.abs(d) > .002) b.reach(i ? B.thighR : B.thighL, i ? B.calfR : B.calfL, f, X[f * 3], X[f * 3 + 1] + d, X[f * 3 + 2], 0, .15, 1); }
  }
  /** On a seat: both feet on the ground in front, or hanging when it is too far down. */
  sit(s, scale, under) {
    const b = this.body, X = b.x, ankle = b.s.ankle + (s.sole || 0) / scale, floor = s.mode === 'sit' ? this.seatFloor(under) : -(s.floor ?? .44) / scale;
    for (let i = 0; i < 2; i++) {
      const side = i ? -1 : 1, thigh = i ? B.thighR : B.thighL, calf = i ? B.calfR : B.calfL, foot = i ? B.footR : B.footL, high = floor > -.32, a = (this.seed * 7 + i * 3) % 1;
      const y = Math.max(floor, -.50) + ankle, z = .40 + (high ? .12 : 0) + a * .07 - (floor < -.5 ? .05 : 0);
      b.reach(thigh, calf, foot, side * (.10 + a * .04 + (this.sex === 'm' ? .03 : 0)), y, z + (s.mode === 'drive' ? .1 : 0), side * .12, 1, .7);
      b.setTurn(foot, b.s.back[foot * 4] * -1, b.s.back[foot * 4 + 1] * -1, b.s.back[foot * 4 + 2] * -1, b.s.back[foot * 4 + 3]);
    }
    if (s.mode === 'drive' || s.wheel) {
      const t = s.steer || 0;                                 // hands on the wheel rim
      for (let i = 0; i < 2; i++) { const side = i ? -1 : 1, a = side * 1.25 - t * 1.6; this.hand(i, Math.sin(a) * .17 + (s.wheelX || 0), .30 + Math.cos(a) * .12, .43 + Math.cos(a) * .10, side * .6, -1, -.2); this.curl(i, .8); }
    } else if (!this.load || this.hold < .5) for (let i = 0; i < 2; i++) this.offThigh(i, b.s.build || 0);
  }
  /** Keeps a resting hand on the thigh instead of in it. */
  offThigh(i) {
    const X = this.body.x, a = (i ? B.thighR : B.thighL) * 3, c = (i ? B.calfR : B.calfL) * 3, h = (i ? B.handR : B.handL) * 3;
    let ux = X[c] - X[a], uy = X[c + 1] - X[a + 1], uz = X[c + 2] - X[a + 2], l = ux * ux + uy * uy + uz * uz;
    const t = clamp(((X[h] - X[a]) * ux + (X[h + 1] - X[a + 1]) * uy + (X[h + 2] - X[a + 2]) * uz) / l, .35, .9), px = X[a] + ux * t, py = X[a + 1] + uy * t, pz = X[a + 2] + uz * t;
    let dx = X[h] - px, dy = Math.max(X[h + 1] - py, .06), dz = X[h + 2] - pz;
    const d = Math.hypot(dx, dy, dz), r = .135 - .025 * t;
    if (d >= r) return;
    this.hand(i, px + dx / d * r, py + dy / d * r, pz + dz / d * r, i ? -.8 : .8, -.4, -.6);
  }
  seatFloor(under) { if (this.stateAt < .5 || this.floorAt === undefined || this.time - this.floorAt > 2) { this.floorAt = this.time; this.floorY = under(0, .48, -.1) ?? -.45; if (this.floorY < -.62 || this.floorY > -.1) this.floorY = clamp(this.floorY, -.6, -.2); } return this.floorY; }
  hand(right, x, y, z, px, py, pz) { this.body.reach(right ? B.armR : B.armL, right ? B.foreR : B.foreL, right ? B.handR : B.handL, x, y, z, px, py, pz); }
  /** On a cycle: s.y is the ground, geometry in metres from the point between the wheels. */
  ride(dt, s, scale) {
    const b = this.body, c = s.cycle ?? {saddle: [.872, -.235], crank: [.29, 0], bar: [.985, .28, .264], arm: .165, pedal: .105};
    b.shift(0, c.saddle[0] / scale - .02, c.saddle[1] / scale);
    b.tilt(B.spine1, 1, 0, 0, .22); b.tilt(B.neck, 1, 0, 0, -.18);
    this.pedal = s.pedal ?? (this.pedal + dt * Math.max(0, this.v) / 5.2 * Math.PI * 2) % (Math.PI * 2);
    for (let i = 0; i < 2; i++) {
      const a = this.pedal + (i ? Math.PI : 0), side = i ? -1 : 1, foot = i ? B.footR : B.footL, y = (c.crank[0] - Math.cos(a) * c.arm) / scale + b.s.ankle + .02, z = (c.crank[1] - Math.sin(a) * c.arm) / scale - .07;
      b.reach(i ? B.thighR : B.thighL, i ? B.calfR : B.calfL, foot, side * c.pedal, y, z, side * .1, .3, 1);
      const back = b.s.back, tip = .10 + .18 * Math.sin(a);
      b.setTurn(foot, -back[foot * 4], -back[foot * 4 + 1], -back[foot * 4 + 2], back[foot * 4 + 3]); b.tilt(foot, 1, 0, 0, -tip);
      const steer = s.steer || 0, bx = side * c.bar[2] / scale, bz = c.bar[1] / scale;
      this.hand(i, bx * Math.cos(steer), c.bar[0] / scale + .022, bz - .055 - bx * Math.sin(steer), side * .7, -1, -.1); this.curl(i, .9);
    }
  }
  carry(dt, s) {
    const want = s.load ? LOADS[s.load] : null, b = this.body, X = b.x;
    if (want) this.load = want;
    this.hold += ((want ? 1 : 0) - this.hold) * (1 - Math.exp(-dt * 9));
    if (this.hold < .01 || !this.load) return;
    const k = this.hold, c = B.spine3 * 3, L = this.load, w = b.w, q = B.spine3 * 4, r = b.s.back, F = [-r[q], -r[q + 1], -r[q + 2], r[q + 3]];
    // how far the chest is turned from facing forward
    const x0 = w[q] * F[3] - w[q + 3] * F[0] - w[q + 1] * F[2] + w[q + 2] * F[1], y0 = w[q + 1] * F[3] - w[q + 3] * F[1] - w[q + 2] * F[0] + w[q] * F[2], z0 = w[q + 2] * F[3] - w[q + 3] * F[2] - w[q] * F[1] + w[q + 1] * F[0], w0 = w[q + 3] * F[3] + w[q] * F[0] + w[q + 1] * F[1] + w[q + 2] * F[2];
    const turn = Math.atan2(2 * (x0 * z0 + w0 * y0), 1 - 2 * (x0 * x0 + y0 * y0)), sn = Math.sin(turn), cs = Math.cos(turn);
    for (const [i, at] of [[1, L.r], [0, L.l]]) {
      if (!at) continue;
      const h = (i ? B.handR : B.handL) * 3, side = i ? -1 : 1, tx = X[c] - at[0] * cs + at[2] * sn, ty = X[c + 1] + .06 + at[1], tz = X[c + 2] + at[2] * cs + at[0] * sn;
      this.hand(i, X[h] + (tx - X[h]) * k, X[h + 1] + (ty - X[h + 1]) * k, X[h + 2] + (tz - X[h + 2]) * k, side * .8, -1, -.25);
      this.fist(i, L.grip * k);
    }
  }
  /** Hand to a point, k = share of the way from where the clip has it. */
  reachTo(right, x, y, z, k, px, py, pz) { const X = this.body.x, h = (right ? B.handR : B.handL) * 3; this.hand(right, X[h] + (x - X[h]) * k, X[h + 1] + (y - X[h + 1]) * k, X[h + 2] + (z - X[h + 2]) * k, px, py, pz); }
  /** Turns a hand: the thumb side looks along `up`, the fingers as far as possible along `along`. */
  palm(right, up, along, k) {
    const b = this.body, h = right ? B.handR : B.handL, R = b.s.rest, at = n => [0, 1, 2].map(e => R[B[n + (right ? 'R' : 'L')] * 3 + e]), minus = (a, c) => a.map((v, e) => v - c[e]), i = at('index1'), p = at('pinky1'), w = R.subarray(h * 3, h * 3 + 3);
    const from = frame(minus(i, p), minus(at('middle1'), w)), to = frame(up, along), rest = b.s.back, o = h * 4, q = times(times(to, [-from[0], -from[1], -from[2], from[3]]), [-rest[o], -rest[o + 1], -rest[o + 2], rest[o + 3]]), a = b.w.slice(o, o + 4), s = a[0] * q[0] + a[1] * q[1] + a[2] * q[2] + a[3] * q[3] < 0 ? -1 : 1;
    const m = q.map((v, e) => a[e] + (v * s - a[e]) * k), l = 1 / Math.hypot(...m); b.setTurn(h, m[0] * l, m[1] * l, m[2] * l, m[3] * l);
  }
  victory(right, k) { const b = this.body, X = b.x, S = right ? 'R' : 'L', t = B['index1' + S] * 3, q = B['pinky1' + S] * 3, m = 1 / Math.hypot(X[t] - X[q], X[t + 1] - X[q + 1], X[t + 2] - X[q + 2]); for (const n of ['ring', 'pinky', 'thumb']) for (let i = 1; i < 4; i++) b.tilt(B[n + i + S], (X[t] - X[q]) * m, (X[t + 1] - X[q + 1]) * m, (X[t + 2] - X[q + 2]) * m, (right ? 1 : -1) * k * (n === 'thumb' ? .5 : 1.2)); }
  /** Forearm rolls so that the thumb looks up, fingers close. */
  fist(right, k) {
    const b = this.body, h = right ? B.handR : B.handL, f = right ? B.foreR : B.foreL, X = b.x, side = right ? 1 : -1;
    // current thumb direction against up, around the forearm
    let ax = X[h * 3] - X[f * 3], ay = X[h * 3 + 1] - X[f * 3 + 1], az = X[h * 3 + 2] - X[f * 3 + 2];
    const n = 1 / Math.hypot(ax, ay, az); ax *= n; ay *= n; az *= n;
    b.aim(h, right ? B.middle1R : B.middle1L, ax, ay, az);
    const t = (right ? B.index1R : B.index1L) * 3, q = (right ? B.pinky1R : B.pinky1L) * 3;
    let tx = X[t] - X[q], ty = X[t + 1] - X[q + 1], tz = X[t + 2] - X[q + 2];
    const d = tx * ax + ty * ay + tz * az; tx -= ax * d; ty -= ay * d; tz -= az * d;
    const ux = -ay * ax, uy = 1 - ay * ay, uz = -ay * az, angle = Math.atan2((ty * uz - tz * uy) * ax + (tz * ux - tx * uz) * ay + (tx * uy - ty * ux) * az, tx * ux + ty * uy + tz * uz);
    b.tilt(h, ax, ay, az, angle * Math.min(1, k * 1.4));
    this.curl(right, k);
  }
  /** Fingers close around the line from the little finger to the index finger. */
  curl(right, k) {
    const b = this.body, X = b.x, side = right ? 1 : -1, t = (right ? B.index1R : B.index1L) * 3, q = (right ? B.pinky1R : B.pinky1L) * 3, cx = X[t] - X[q], cy = X[t + 1] - X[q + 1], cz = X[t + 2] - X[q + 2], m = 1 / Math.hypot(cx, cy, cz);
    for (const name of ['index', 'middle', 'ring', 'pinky']) for (let i = 1; i < 4; i++) b.tilt(B[name + i + (right ? 'R' : 'L')], cx * m, cy * m, cz * m, side * k * (i === 1 ? .75 : .85));
  }
  /** Head and eyes towards the target, blinking, small eye movements. */
  head(dt, s, scale, cos, sin, emote) {
    const b = this.body, X = b.x, h = B.head * 3, L = this.look;
    let yaw = 0, pitch = 0;
    if (s.target && !emote) {
      const dx = s.target.x - s.x, dz = s.target.z - s.z, lx = dx * cos - dz * sin - X[h] * scale, lz = dx * sin + dz * cos - X[h + 2] * scale, d = Math.hypot(lx, lz);
      yaw = Math.atan2(lx, lz); pitch = Math.atan2(s.target.y - s.y - (X[h + 1] + .08) * scale, d);
      if (Math.abs(yaw) > 1.75 || d < .25) yaw = pitch = 0;
      yaw = clamp(yaw, -1.05, 1.05); pitch = clamp(pitch, -.5, .45);
    }
    const k = 1 - Math.exp(-dt * 4.5);
    L.yaw += (yaw - L.yaw) * k; L.pitch += (pitch - L.pitch) * k;
    if (Math.abs(L.yaw) > .01 || Math.abs(L.pitch) > .01) { b.tilt(B.neck, 0, 1, 0, L.yaw * .4); b.tilt(B.head, 0, 1, 0, L.yaw * .5); b.tilt(B.head, Math.cos(L.yaw), 0, -Math.sin(L.yaw), -L.pitch * .8); }
    const e = this.eye, f = this.face;
    if ((e.next -= dt) < 0) { e.next = .5 + Math.random() * 2.4; const wide = s.target ? .05 : .16; e.tx = (Math.random() - .5) * 2 * wide + clamp(yaw - L.yaw, -.3, .3) * .6; e.ty = (Math.random() - .5) * wide; }
    const q = 1 - Math.exp(-dt * 40);
    e.x += (e.tx - e.x) * q; e.y += (e.ty - e.y) * q;
    if ((this.blinkAt -= dt) < 0) this.blinkAt = Math.random() < .12 ? .28 : 1.8 + Math.random() * 4;
    f.blink = this.blinkAt < .16 ? Math.sin(this.blinkAt / .16 * Math.PI) : 0;
    const smile = s.smile ?? (emote ? .6 : s.talk || s.target ? .3 : .06), talk = s.talk && this.state !== 'ride' ? Math.max(0, Math.sin(this.time * 9) * Math.sin(this.time * 3.1 + 1)) * .5 : 0;
    f.smile += (smile - f.smile) * k; f.open += (talk - f.open) * (1 - Math.exp(-dt * 20));
  }
  /** Crown of the head and any joint in the world. */
  world(bone, s, out, dy = 0) { const X = this.body.x, i = bone * 3, k = s.scale || 1, c = Math.cos(s.yaw), n = Math.sin(s.yaw); out.x = s.x + (X[i] * c + X[i + 2] * n) * k; out.y = s.y + (X[i + 1] + dy) * k; out.z = s.z + (X[i + 2] * c - X[i] * n) * k; return out; }
}
