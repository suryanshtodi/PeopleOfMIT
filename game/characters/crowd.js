// Students of the campus. Who walks, sits or stands where follows from the game clock alone, so every player sees about the same people.
// Near figures are animated like players; the others play poses that were worked out once at the start and cost next to nothing.
import {BUGGY_COUNT, sampleBuggy} from '../../shared/buggy.mjs';
import {DAY_MS} from '../../shared/clock.mjs';
import {nearestPlace, place} from '../../shared/places.mjs';
import {spots} from '../../shared/seats.mjs';
import {Figure} from './figure.js';
import {decode, encode, hash} from './looks.js';
import {U} from './materials.js';
import {url} from './people.js';
import {ROW} from './rig.js';

/** Most people at once, and the share of a real crowd that shows up: a lively campus, not a full one. Phones get fewer still. */
const LIMIT = {low: 10, medium: 22, high: 40, ultra: 55}, PHONE = 8, SHARE = .4, REACH = {low: 45, medium: 75, high: 110, ultra: 140}, FULL = {low: 2, medium: 4, high: 6, ultra: 12};
const SPACING = 15, clamp = (v, a, b) => Math.min(b, Math.max(a, v)), smooth = t => t * t * (3 - 2 * t), mod = (a, n) => (a % n + n) % n;
const chance = (...a) => hash(a.join(':')) % 9973 / 9973;
// how busy each kind of place is, hour by hour from 0 to 23
const DAY = Object.fromEntries(Object.entries({
  academic: '0 0 0 0 0 0 2 25 60 50 70 60 65 50 60 60 70 55 30 20 15 10 5 2', hostel: '15 6 2 1 1 3 12 40 40 20 15 15 25 25 15 15 30 50 60 60 70 70 60 40',
  mess: '5 2 0 0 0 0 5 55 75 40 15 20 75 85 35 20 50 60 40 75 90 60 30 15', hub: '12 4 2 1 1 2 8 20 35 28 42 45 60 60 45 42 60 82 92 95 95 90 75 50',
  sports: '2 0 0 0 0 8 42 35 12 6 5 5 4 4 6 15 50 90 100 80 60 35 12 5', shop: '4 0 0 0 0 0 0 8 25 40 55 55 50 45 45 45 55 60 60 60 55 40 20 8'
}).map(([k, v]) => [k, v.split(' ').map(n => n / 100)]));
DAY.sight = DAY.shop; DAY.gate = DAY.shop;
const busy = (cat, hour) => { const h = mod(hour, 24), t = DAY[cat] ?? DAY.shop, i = Math.floor(h); return t[i] + (t[(i + 1) % 24] - t[i]) * (h % 1); };

/** The crowd wears a small part of the wardrobe: every piece more is one more draw call at every level of detail. */
const WEARS = {m: {hair: '0236', bottom: '013', shoes: '01', glasses: '01'}, f: {hair: '479d', bottom: '16', shoes: '01', glasses: '01'}};
function plain(code) { const k = decode(code); for (const [g, list] of Object.entries(WEARS[k.body])) if (!list.includes(k[g])) k[g] = list[hash(code + g) % list.length]; return encode(k); }

/** Poses of the whole crowd in one texture: {name: {row, n, length (s) or stride (m)}} per body. */
async function bake(kit) {
  const list = {}, rows = [], clips = kit.clips, out = new Float32Array(ROW * 4), pause = () => new Promise(r => setTimeout(r));
  for (const sex of ['m', 'f']) {
    list[sex] = {};
    const add = (name, n, length, state, time = 1.3) => {
      const f = new Figure(kit, .5), s = {x: 0, y: 0, z: 0, yaw: 0, speed: 0, vy: 0, air: false, mode: 'walk', scale: 1, sole: 0, ground: null, ...state}; f.wear(sex); f.seed = 0; f.time = time - 1.2; f.phase = 0;
      if (s.speed) { f.update(.05, s, out, 1); f.v = s.speed; const a = f.phase; f.update(.05, s, out, 1); length = .05 / mod(f.phase - a, 1); }
      for (let i = 0; i < 12; i++) f.update(.1, s, out, 1);
      f.phase = 0;
      list[sex][name] = {row: rows.length, n, length: s.speed ? length * s.speed : length};
      for (let i = 0; i < n; i++) { f.update(i ? length / n : 0, s, out, 1); rows.push(out.slice()); }
    };
    add('walk', 24, 0, {speed: 1.25}); add('walkU', 24, 0, {speed: 1.25, load: 'umbrella'}); add('idleU', 12, 4, {load: 'umbrella'});
    await pause();
    ['idle', 'idle2', 'listen', 'fold'].forEach((c, i) => add('stand' + i, 20, Math.min(clips[c].length, 9), {}, [0, 1, 3, 5][i] * 11 + 1.3));
    add('talk', 24, Math.min(clips.talk.length, 9), {talk: true});
    await pause();
    for (const [name, floor] of [['chair', -.45], ['step', -.3]]) { add(name, 14, Math.min(clips.sit.length, 8), {mode: 'sit', ground: () => floor}); add(name + 'Talk', 14, Math.min(clips.sittalk.length, 8), {mode: 'sit', talk: true, ground: () => floor}); }
    await pause();
  }
  const all = new Float32Array(ROW * 4 * rows.length); rows.forEach((r, i) => all.set(r, i * ROW * 4));
  const t = U.uBaked.value; t.dispose(); t.image = {data: all, width: ROW, height: rows.length}; t.needsUpdate = true;
  return list;
}

/** Paths and the places to stand from tools/people/walks.mjs. */
async function ways() {
  const b = await (await fetch(url('walks.bin'))).arrayBuffer(), n = new DataView(b).getUint32(0, true), j = JSON.parse(new TextDecoder().decode(new Uint8Array(b, 4, n))), d = new Int16Array(b, 4 + n); let o = 0;
  const read = count => { const p = new Float32Array(count * 4), s = new Float32Array(count); for (let i = 0; i < count; i++, o += 4) { p[i * 4] = d[o] / 10; p[i * 4 + 1] = d[o + 1] / 100; p[i * 4 + 2] = d[o + 2] / 10; p[i * 4 + 3] = d[o + 3] / 10; } for (let i = 1; i < s.length; i++) { const a = (i - 1) * 4, e = i * 4; s[i] = s[i - 1] + Math.hypot(p[e] - p[a], p[e + 2] - p[a + 2]); } return {p, s, n: count, len: s[s.length - 1]}; };
  const cat = id => id === 'sp' || id === 'fc1' || id === 'fc2' ? 'hub' : place(id)?.cat ?? 'shop';
  const routes = j.routes.map(([a, b, w, n], i) => ({...read(n), i, w, from: cat(a), to: cat(b)})), groups = j.groups.map(id => { const q = read(1).p; return {id, cat: cat(id), x: q[0], y: q[1], z: q[2], room: q[3]}; }).filter(g => Math.hypot(g.x, g.z) > 9.2);      // nobody stands where new students arrive
  return {routes, groups};
}
/** Point at s metres along a way: out = {x, y, z, room}. */
function along(way, s, out, hint) {
  const {p, n} = way; s = way.closed ? mod(s, way.len) : clamp(s, 0, way.len);
  let i = hint.i ?? 0; const last = way.s.length - 2; i = clamp(i, 0, last);
  while (i < last && way.s[i + 1] < s) i++; while (i > 0 && way.s[i] > s) i--;
  hint.i = i;
  const a = i * 4, b = (i + 1) % n * 4, t = (s - way.s[i]) / (way.s[i + 1] - way.s[i] || 1);
  out.x = p[a] + (p[b] - p[a]) * t; out.y = p[a + 1] + (p[b + 1] - p[a + 1]) * t; out.z = p[a + 2] + (p[b + 2] - p[a + 2]) * t; out.room = Math.min(p[a + 3], p[b + 3]);
  return out;
}

export async function createCrowd({ctx, people, kit, Avatar, random, covered, stage}) {
  const [poses, {routes, groups}] = await Promise.all([bake(kit), ways()]), members = new Map(), A = {}, C = {}, Q = {};
  const seats = spots.kind('seat').map((s, i) => ({...s, i, cat: (p => p ? p.id === 'sp' || p.id === 'fc1' || p.id === 'fc2' ? 'hub' : p.cat : 'shop')(nearestPlace(s.x, s.z, 200))}));

  class Member extends Avatar {
    constructor(id, plan) { super(id); if (this.slot) this.slot.crowd = true; Object.assign(this, {id, plan, dx: 0, dz: 0, lag: 0, hint: {}, near: false, due: 0, glid: 0, h: null, blink: this.figure.seed * 5}); this.wear(plain(random(hash(plan.look ?? id) % 400))); this.stand = 'stand' + Math.floor(this.figure.seed * 4); }
    /** Straight on between two looks at the plan. */
    glide(dt) { const s = this.s; if (!this.vx && !this.vz) return; this.place(s.x + this.vx * dt, s.y + this.vy * dt, s.z + this.vz * dt); this.walked += s.speed * dt; this.glid += dt; }
    /** Where the plan puts this person now. */
    follow(dt, now, player) {
      const {plan, s} = this;
      if (plan.way) {
        const sign = plan.back ? -1 : 1, w = plan.way, m = (now - plan.start) / 1000 * plan.speed - this.lag, at = plan.back ? w.len - m : m;
        this.over = !w.closed && (m < 0 || m > w.len);
        along(w, at - .9, A, this.hint); along(w, at + .9, C, this.hint); along(w, at, Q, this.hint);
        let ux = (C.x - A.x) * sign, uz = (C.z - A.z) * sign; const l = Math.hypot(ux, uz) || 1; ux /= l; uz /= l;
        const side = clamp(plan.lane, .25, Math.max(.25, Math.min(Q.room, 3) - .6)) + (plan.beside || 0);   // people keep left
        this.free ??= side; this.free += (side - this.free) * Math.min(1, dt * .8);
        const x = (A.x + C.x + Q.x * 2) / 4 + uz * this.free, z = (A.z + C.z + Q.z * 2) / 4 - ux * this.free;
        // step aside for the player and for others who come the other way
        let px = 0, pz = 0, slow = 0;
        const meet = (ox, oz, r) => { const ex = x + this.dx - ox, ez = z + this.dz - oz, d = Math.hypot(ex, ez); if (d > r || d < .01) return; const ahead = -(ex * ux + ez * uz) / d, k = (r - d) / r; px += (ex / d + uz * .6) * k; pz += (ez / d - ux * .6) * k; if (ahead > .8 && d < 1.1) slow = 1; };
        if (this.slot?.near < 22) { for (const p of player.values()) meet(p.pos.x, p.pos.z, 1.7); for (const b of buggies) if (Math.abs(b.x - x) + Math.abs(b.z - z) < 14) for (const f of [-1.2, 1.2, 4]) meet(b.x + Math.sin(b.yaw) * f, b.z + Math.cos(b.yaw) * f, 2.5); if (this.near) for (const o of close) if (o !== this && !(o.plan.pair && o.plan.pair === plan.pair)) meet(o.s.x, o.s.z, .95); }
        const k = 1 - Math.exp(-dt * 3.5), limit = Math.max(.3, Q.room - .4 - Math.abs(this.free)); px = clamp(px * 1.3, -limit, limit); pz = clamp(pz * 1.3, -limit, limit);
        const ox = this.dx, oz = this.dz; this.dx += (px - this.dx) * k; this.dz += (pz - this.dz) * k;
        this.lag = slow ? this.lag + plan.speed * dt * .85 : Math.max(0, this.lag - dt * .18);
        const vx = ux * plan.speed * (slow ? .15 : 1) + (this.dx - ox) / Math.max(dt, .001), vz = uz * plan.speed * (slow ? .15 : 1) + (this.dz - oz) / Math.max(dt, .001), yaw = Math.atan2(vx + ux * .3, vz + uz * .3);
        s.speed = slow ? .15 : plan.speed; s.yaw = this.h === null ? yaw : s.yaw + Math.atan2(Math.sin(yaw - s.yaw), Math.cos(yaw - s.yaw)) * (1 - Math.exp(-dt * 6));
        const X = x + this.dx, Z = z + this.dz, g = this.slot?.near < 45 ? ctx.world.height(X, Z, Q.y + .7) : null, y = g !== null && Math.abs(g - Q.y) < 1 ? g : Q.y;
        this.h = this.h === null || Math.abs(y - this.h) > 1.2 ? y : this.h + (y - this.h) * (1 - Math.exp(-dt * 11));
        const old = this.due > 0 && this.vx !== undefined ? 1 / this.due : 0; this.vx = (X - this.ex) * old || 0; this.vy = (this.h - this.ey) * old || 0; this.vz = (Z - this.ez) * old || 0; this.ex = X; this.ey = this.h; this.ez = Z;
        this.place(X, this.h, Z); this.walked = (this.walked ?? this.figure.seed * 3) + s.speed * (dt - this.glid); this.glid = 0;
        s.mode = 'walk';
      } else {
        this.place(plan.x, this.h = plan.y, plan.z); s.yaw = plan.yaw; s.speed = 0; s.mode = plan.sit ? 'sit' : 'walk';
        s.talk = plan.talks && (plan.talks < 0 || Math.floor(now / 5200 + plan.talks) % plan.of === plan.turn);
      }
    }
    update(dt, frame) {
      const {slot, s, ready, figure: f} = this;
      if (!slot || !ready) return;
      if (this.near) { super.update(dt, frame); return; }
      if (slot.pose >= 0) { slot.dropPose(); f.first = true; }
      if (!slot.seen && !slot.casts) return;
      const d = slot.d, T = poses[ready.sex], umbrella = s.load === 'umbrella', plan = this.plan;
      const p = plan.way ? T[umbrella ? 'walkU' : 'walk'] : plan.sit ? T[plan.sit + (s.talk ? 'Talk' : '')] : s.talk ? T.talk : umbrella ? T.idleU : T[this.stand];
      const at = plan.way ? this.walked / s.scale / p.length : ctx.clock.now() / 1000 / p.length + f.seed * 7, t = mod(at, 1) * p.n, i = Math.floor(t) % p.n;
      if (plan.way) f.phase = mod(at, 1);
      d[8] = p.row + i; d[9] = p.row + (i + 1) % p.n; d[10] = t % 1; d[11] = 1;
      d[0] = s.x; d[1] = s.y + (plan.sit ? 0 : s.sole * s.scale); d[2] = s.z; d[3] = s.scale; d[4] = Math.sin(s.yaw); d[5] = Math.cos(s.yaw);
      this.blink -= dt; if (this.blink < 0) this.blink = 2 + chance(this.id, frame) * 4; d[50] = this.blink < .12 ? 1 : 0; d[51] = plan.talks ? .3 : .08;
      d[15] = d[58] = this.wet += ((ctx.clock.weather.rain > .1 && !this.dry ? 1 : 0) - this.wet) * Math.min(1, dt * .05);
    }
  }
  let buggies = [], close = [], next = 0, filling = 4, level = 1, tick = 0, search = null; const was = {x: 0, z: 0};

  /** Everybody who should be around (x, z) now: Map of id -> plan. */
  function* wanted(x, z, reach, now, crowd) {
    const h = ctx.clock.hour, rain = ctx.clock.weather.rain, out = [], put = (id, d, plan) => out.push([d, id, plan]), dry = rain > .12 ? .45 : 1, m = h % 1, change = h > 7.5 && h < 17.3 ? Math.max(0, 1 - Math.min(m, 1 - m) * 60 / 13) : 0;
    for (const r of routes) {
      if (r.i % 9 === 8) yield;
      let lo = 1e9, hi = -1; for (let i = 0; i < r.n - 1; i++) { const a = i * 4, bx = r.p[a + 4] - r.p[a], bz = r.p[a + 6] - r.p[a + 2], l = bx * bx + bz * bz || 1, t = clamp(((x - r.p[a]) * bx + (z - r.p[a + 2]) * bz) / l, 0, 1), d = Math.hypot(r.p[a] + bx * t - x, r.p[a + 2] + bz * t - z); if (d > reach) continue; const half = Math.sqrt(reach * reach - d * d), c = r.s[i] + Math.sqrt(l) * t; lo = Math.min(lo, Math.max(r.s[i], c - half)); hi = Math.max(hi, Math.min(r.s[i + 1], c + half)); }
      if (hi < 0) continue;
      for (const back of [0, 1]) {
        const a = back ? r.to : r.from, b = back ? r.from : r.to, P = SPACING / r.w * 1000, s0 = back ? r.len - hi : lo, s1 = back ? r.len - lo : hi;
        for (let n = Math.floor((now - s1 / 1.05 * 1000) / P); n <= (now - s0 / 1.45 * 1000) / P; n++) {
          const id = `w${r.i}.${back}.${n}`, start = (n + chance(id, 's') * .9) * P, g = mod(h - (now - start) / DAY_MS * 24, 24), school = a === 'academic' || b === 'academic', flow = (.62 * busy(b, g + .2) + .25 * busy(a, g)) * (school ? .55 + change * 1.1 : 1) * dry * crowd;
          if (chance(id) > flow) continue;
          const speed = (1.08 + .32 * chance(id, 'v')) * (rain > .2 ? 1.1 : 1), at = (now - start) / 1000 * speed; if (at < s0 || at > s1) continue;
          along(r, back ? r.len - at : at, Q, {}); const d = Math.hypot(Q.x - x, Q.z - z); if (d > reach) continue;
          const lane = .4 + chance(id, 'l') * 1.5, pair = chance(id, 'p') < .38 ? id : null; put(id, d, {way: r, back, start, speed, lane, pair});
          if (pair) put(id + 'b', d + .5, {way: r, back, start: start + 180, speed, lane, pair, beside: lane > 1.1 ? -.68 : .68});
        }
      }
    }
    yield;
    const spell = (key, length) => Math.floor(now / length + chance(key));
    for (const s of seats) {
      const d = Math.hypot(s.x - x, s.z - z); if (d > reach) continue;
      const id = `s${s.i}.${spell(s.id, 3e5)}`; if (chance(id) > busy(s.cat, h) * .62 * crowd) continue;
      if (rain > .12 && !(s.roof ??= covered(s.x, s.y, s.z))) continue;
      put(id, d, {x: s.x, y: s.y, z: s.z, yaw: s.yaw, sit: s.floor ??= (f => f !== null && s.y - f < .37 ? 'step' : 'chair')(ctx.world.height(s.x + Math.sin(s.yaw) * .45, s.z + Math.cos(s.yaw) * .45, s.y + .1)), talks: chance(id, 't') < .4 ? s.i + 1 : 0, of: 3, turn: s.i % 3});
    }
    groups.forEach((g, i) => {
      const d = Math.hypot(g.x - x, g.z - z); if (d > reach) return;
      const id = `g${i}.${spell('g' + i, 4.2e5)}`; if (chance(id) > busy(g.cat, h) * .95 * crowd || rain > .12 && !(g.roof ??= covered(g.x, g.y, g.z)) && chance(id, 'r') < .7) return;
      const n = 2 + Math.floor(chance(id, 'n') * 3.4), r = .42 + n * .09, turn0 = chance(id, 'a') * 6.28;
      for (let k = 0; k < n; k++) { const a = turn0 + (k + chance(id, k) * .35) / n * 6.283, q = r * (.92 + chance(id, k, 'r') * .22), gx = g.x + Math.sin(a) * q, gz = g.z + Math.cos(a) * q; put(id + '.' + k, d, {x: gx, y: ctx.world.height(gx, gz, g.y + .5) ?? g.y, z: gz, yaw: a + Math.PI + (chance(id, k, 'y') - .5) * .5, talks: i + 1, of: n, turn: k}); }
    });
    return out.sort((a, b) => a[0] - b[0]);
  }

  return {
    members, groups,
    /** The nearest ones, for others to look at. */
    get close() { return close; },
    /** 0 to 1: share of the usual number for this hour. */
    set level(v) { level = v; if (!v) this.clear(); }, get level() { return level; },
    count: () => members.size,
    plan(dt) {
      const now = ctx.clock.now(), c = ctx.camera.position, tier = ctx.gfx?.tier ?? 'high', show = stage(), max = ctx.guard?.light ? 4 : ctx.guard?.phone ? Math.min(PHONE, LIMIT[tier] ?? PHONE) : LIMIT[tier] ?? 40, reach = REACH[tier] ?? 115, real = ctx.net.players;
      if (Math.hypot(c.x - was.x, c.z - was.z) > 40) { filling = 3; next = 0; search = null; }     // after a jump across the campus people may simply be there
      was.x = c.x; was.z = c.z; filling -= dt;
      if (!search && (next -= dt) < 0) { next = 1; search = wanted(c.x, c.z, reach, now, level * SHARE); }
      let found = search?.next(); while (found && !found.done && filling > 0) found = search.next();      // a few ways per frame, all at once only after a jump
      if (found?.done) {
        search = null; const list = found.value, keep = new Set(); let made = 0;
        for (const [d, id, plan] of list) {
          if (keep.size >= max) break;
          if (!plan.way && taken(plan)) continue;
          keep.add(id); if (members.has(id)) continue;
          // nobody appears in plain view close by
          if (filling < 0 && (made > 12 || d < 40 && !plan.way && inView(plan))) { keep.delete(id); continue; }
          const m = new Member(id, plan); if (!m.slot) break; members.set(id, m); made++;
        }
        for (const [id, m] of members) if (!keep.has(id) && (!m.slot?.seen || m.slot.near > 45 || m.over || m.plan.sit && taken(m.plan))) { m.remove(); members.delete(id); }
      }
      if (++tick % 6 === 0) for (let i = 0; i < BUGGY_COUNT; i++) buggies[i] = sampleBuggy(i, now / 1000);
      for (const m of members.values()) {                                          // who is far away or out of view moves in fewer, longer steps
        const p = m.slot, turn = tick + p.row; m.due += dt;
        if (m.h !== null && turn % (m.near ? 1 : !p.seen ? 8 : p.near < 12 ? 2 : 4)) { if (p.seen) m.glide(dt); continue; }
        m.follow(m.due, now, real); m.due = 0; p.on = !!m.ready && !m.over && !(show && inTheWay(m.s, show, c));
        if (!m.held || turn % 16 === 0) { m.held = true; m.hands(null, dt * 16); }
      }
      if (tick % 12 === 0) {
        for (const m of close) m.near = false; close.length = 0;
        for (const m of members.values()) if (m.slot.on && m.slot.seen && m.slot.near < 17) close.push(m);
        close.sort((a, b) => a.slot.near - b.slot.near); close.length = Math.min(close.length, FULL[tier] ?? 6); for (const m of close) m.near = true;
      }
    },
    update(dt, frame) { for (const m of members.values()) m.update(dt, frame); },
    clear() { close.length = 0; for (const m of members.values()) m.remove(); members.clear(); filling = 3; next = 0; search = null; }
  };
  /** While somebody chooses clothes: close to that figure or between it and the camera. */
  function inTheWay(s, show, c) {
    const x = c.x - show.x, z = c.z - show.z, t = clamp(((s.x - show.x) * x + (s.z - show.z) * z) / (x * x + z * z || 1), 0, 1);
    return Math.hypot(s.x - show.x, s.z - show.z) < 4.6 || Math.hypot(s.x - show.x - x * t, s.z - show.z - z * t) < 1.8;
  }
  /** A player stands or sits there. */
  function taken(plan) { for (const p of ctx.net.players.values()) if (Math.abs(p.pos.y - plan.y) < 1.5 && Math.hypot(p.pos.x - plan.x, p.pos.z - plan.z) < .7) return true; return false; }
  function inView(p) { const e = ctx.camera.matrixWorld.elements, dx = p.x - e[12], dz = p.z - e[14], l = Math.hypot(dx, dz) || 1; return (dx * -e[8] + dz * -e[10]) / l > .45; }
}
