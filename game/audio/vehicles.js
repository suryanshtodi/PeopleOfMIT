// Electric buggies and bicycles: loops that follow the speed, brakes, horn and bell.
import {BUGGY_COUNT, sampleBuggy} from '../../shared/buggy.mjs';

const clamp = (v, lo = 0, hi = 1) => Math.min(hi, Math.max(lo, v)), REACH = 75;

export function createVehicles(ctx, mixer) {
  const {net, clock} = ctx, {ear} = mixer, live = new Map(), pool = {buggy: [], cycle: []};
  const PARTS = {buggy: ['motor', 'tyres'], cycle: ['chain', 'freewheel', 'tyres']};
  const fresh = kind => pool[kind].pop() ?? PARTS[kind].map(n => mixer.loop(n, {mono: true, bus: 'effects'}));
  const rest = new Float32Array(BUGGY_COUNT);
  let honk = 0, frame = 0;

  function sound(id, kind, x, y, z, speed, dt, own) {
    const d = Math.hypot(x - ear.x, y - ear.y, z - ear.z);
    let v = live.get(id);
    if (d > (kind === 'buggy' ? REACH : 40)) { if (v) release(id, v); return; }
    if (!v) live.set(id, v = {kind, parts: fresh(kind), speed, d, pull: 0, braked: true, frame});
    v.frame = frame;
    const slower = (v.speed - speed) / Math.max(dt, .004), rate = clamp(1 - (d - v.d) / Math.max(dt, .004) / 340, .94, 1.06);
    v.pull += (clamp(-slower / 2, -1, 1) - v.pull) * Math.min(1, dt * 6); v.speed = speed; v.d = d;
    const s = Math.abs(speed), wet = clock.weather.wet, ref = own ? 6 : 3.4, at = (part, volume, r) => { part.rate = r * rate; part.at(x, y + .4, z, volume, ref, kind === 'buggy' ? REACH : 40); if (own) part.pan *= .2; };
    if (kind === 'buggy') {
      const k = s / 11;
      at(v.parts[0], clamp(s / 1.6) * (.34 + .5 * k + .28 * Math.max(0, v.pull)), .3 + .74 * k + .05 * v.pull);
      at(v.parts[1], clamp(s / 2) * k ** 1.15 * (1 + .5 * wet), .72 + .34 * k + .08 * wet);
      if (s > 3.2) v.braked = false;
      if (!v.braked && s < 2 && v.pull < -.1) { v.braked = true; mixer.play('brake', {x, y: y + .3, z, ref: 5, max: 45, volume: .8, rate: .92 + Math.random() * .16}); }
    } else {
      const push = own ? ctx.input?.move?.y > .1 || Math.abs(ctx.input?.move?.x ?? 0) > .3 : v.pull > -.12, turning = s > .5;
      v.push = (v.push ?? 0) + ((push && turning ? 1 : 0) - (v.push ?? 0)) * Math.min(1, dt * 9);
      at(v.parts[0], v.push * clamp(s / 2), .55 + s / 11); at(v.parts[1], (1 - v.push) * clamp((s - .6) / 1.5), s / 5); at(v.parts[2], clamp(s / 9) * .5 * (1 + .6 * wet), .9 + s / 30);
    }
  }
  function release(id, v) { for (const p of v.parts) p.level(0); pool[v.kind].push(v.parts); live.delete(id); }

  return {live,
    /** Every frame, because a key press lives only that long. */
    bell() { if (net.me?.mode === 'cycle' && honk < 4 && ctx.input?.pressed?.('horn')) { honk = 4.6; mixer.play('cycle-bell', {volume: 1, priority: 2, rate: .98 + Math.random() * .04}); } },
    update(dt) {
    if (!mixer.running) return;
    frame++; honk -= dt;
    const time = clock.now() / 1000, me = net.me;
    for (let i = 0; i < BUGGY_COUNT; i++) {
      if ((rest[i] -= dt) > 0) continue;                                                              // far away: look again when it could be here
      const b = sampleBuggy(i, time), far = Math.hypot(b.x - ear.x, b.z - ear.z);
      if (far > REACH + 30) { rest[i] = (far - REACH) / 40; continue; }
      sound('b' + i, 'buggy', b.x, b.y, b.z, b.speedMps, dt, me?.mode === 'ride' && me.buggyId === i);
      if (me?.mode === 'walk' && honk < 0 && b.speedMps > 3 && !ctx.play?.active) {                   // somebody stands in the lane ahead
        const dx = me.pos.x - b.x, dz = me.pos.z - b.z, f = dx * Math.sin(b.yaw) + dz * Math.cos(b.yaw), side = dx * Math.cos(b.yaw) - dz * Math.sin(b.yaw);
        if (f > 1 && f < 15 && Math.abs(side) < 1.5 && Math.abs(me.pos.y - b.y) < 2) { honk = 5; ctx.bus.emit('sound', {name: 'horn', x: b.x, y: b.y + 1, z: b.z}); }
      }
    }
    for (const p of net.players.values()) {
      if (p.mode === 'drive') sound('d' + p.id, 'buggy', p.pos.x, p.pos.y, p.pos.z, p.speed, dt, p.self);
      else if (p.mode === 'cycle') sound('c' + p.id, 'cycle', p.pos.x, p.pos.y, p.pos.z, p.speed, dt, p.self);
    }
    for (const [id, v] of live) if (v.frame !== frame) release(id, v);
  }};
}
