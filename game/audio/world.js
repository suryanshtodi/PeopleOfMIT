// Everything the campus sounds like by itself: weather, trees, animals, people, courts, messes, the temple, and steps on every ground.
import {PLACES, place} from '../../shared/places.mjs';

const clamp = (v, lo = 0, hi = 1) => Math.min(hi, Math.max(lo, v)), rise = (v, a, b) => { v = clamp((v - a) / (b - a)); return v * v * (3 - 2 * v); };
/** 1 between two hours, with soft edges of `soft` hours. */
const during = (h, a, b, soft = .5) => rise(h, a - soft, a + soft) * (1 - rise(h, b - soft, b + soft));
const any = (a, b) => a + Math.random() * (b - a), pick = list => list[Math.floor(Math.random() * list.length)];
const GROUND = {asphalt: 'asphalt', paver: 'paver', grass: 'grass', lawn_short: 'grass', laterite: 'soil', forest: 'soil', stone: 'stone', turf: 'track', track: 'track', water: 'puddle', building: 'tile', none: 'soil'};
const PALMS = new Set(['coconut', 'areca']), LOW = new Set(['shrub', 'ixora', 'hibiscus', 'bougainvillea', 'fern', 'hedge']);
const MESS = PLACES.filter(p => p.cat === 'mess'), LIBRARY = place('library'), TEMPLE = place('temple');
const PLANTS = [[90, 540], [372, 176]].map(([x, z]) => ({x, z}));                       // plant rooms: KEF, behind FC2 (assumed, no source)
const COURTS = [['courts', 'ball'], ['park-courts', 'ball'], ['tennis', 'racket'], ['sports-park', 'kick']].map(([id, game]) => ({...place(id), game, wait: any(0, 2), end: 0, side: 1}));

export function createWorld(ctx, mixer, caption) {
  const {net, clock, world, bus} = ctx, {ear} = mixer;
  const beds = Object.fromEntries(['rain-light', 'rain', 'rain-leaves', 'rain-roof', 'rain-umbrella'].map(n => [n, mixer.loop(n, {bus: 'ambience'})]));
  for (const n of ['wind', 'leaves', 'palms', 'crickets', 'cicadas', 'frogs', 'murmur']) beds[n] = mixer.loop(n, {bus: 'outside'});
  const near = {mess: mixer.loop('mess', {mono: true, bus: 'outside'}), road: mixer.loop('road', {mono: true, bus: 'outside'}), drone: mixer.loop('drone', {mono: true, bus: 'outside'}), hum: mixer.loop('hum', {mono: true, bus: 'outside'}), generator: mixer.loop('generator', {mono: true, bus: 'outside'})};
  const state = {roof: 0, crown: 0, umbrella: 0, walls: 0, broad: .5, palm: .2, people: 0, quiet: 0, gust: .5};
  let slowTick = 0, since = 0, phase = 3, turn = 0, side = 0, birds = 4, drip = 0, frog = 5, bell = 12, strokes = 0, raining = null, lights = null;
  const wall = [0, 0, 0, 0];

  // ---- trees: crowns on a 4 m grid, trunks in 32 m boxes for birds
  const grid = {x0: -340, z0: -860, w: 216, h: 430, crown: null}, boxes = new Map(), key = (x, z) => Math.floor(x / 32) * 1000 + Math.floor(z / 32);
  async function plant() {
    const data = await (await fetch(new URL('../../public/world/plants.json', import.meta.url))).json(), crown = new Uint8Array(grid.w * grid.h);
    for (const [name, a] of Object.entries(data.species)) {
      if (LOW.has(name)) continue;
      const width = data.info[name]?.w ?? 6, palm = PALMS.has(name);
      for (let i = 0; i + 5 < a.length; i += 6) {
        if (i % 2400 === 2394) await new Promise(r => setTimeout(r));
        const x = a[i], z = -a[i + 1], r = width * a[i + 4] * .45, k = key(x, z);
        if (!boxes.has(k)) boxes.set(k, {broad: 0, palm: 0, trees: []});
        const b = boxes.get(k);
        if (palm) b.palm++; else { b.broad += (width / 9) ** 2; b.trees.push([x, a[i + 2] + (data.info[name]?.h ?? 9) * a[i + 4] * .7, z]); }
        for (let u = Math.floor((x - r - grid.x0) / 4); u <= (x + r - grid.x0) / 4; u++) for (let v = Math.floor((z - r - grid.z0) / 4); v <= (z + r - grid.z0) / 4; v++)
          if (u >= 0 && v >= 0 && u < grid.w && v < grid.h && Math.hypot(grid.x0 + u * 4 + 2 - x, grid.z0 + v * 4 + 2 - z) < r) crown[v * grid.w + u] = Math.max(crown[v * grid.w + u], palm ? 90 : 255);
      }
    }
    grid.crown = crown;
  }
  bus.once('ready', () => setTimeout(() => plant().catch(error => console.warn('Trees for the sound: ' + error.message)), 2500));
  const crownAt = (x, z) => { const u = Math.floor((x - grid.x0) / 4), v = Math.floor((z - grid.z0) / 4); return grid.crown && u >= 0 && v >= 0 && u < grid.w && v < grid.h ? grid.crown[v * grid.w + u] / 255 : 0; };
  function density(x, z) {
    let broad = 0, palm = 0;
    for (const u of [-16, 16]) for (const v of [-16, 16]) { const b = boxes.get(key(x + u, z + v)); if (b) { broad += b.broad; palm += b.palm; } }
    return boxes.size ? [clamp(broad / 14), clamp(palm / 9)] : [.4, .2];
  }
  const tree = (x, z) => { const b = boxes.get(key(x + any(-48, 48), z + any(-48, 48))); return b?.trees.length ? pick(b.trees) : null; };

  // ---- steps
  const covered = (x, y, z) => world.raySolid ? world.raySolid(x, y + 2, z, x, y + 26, z) < 1 : false;
  function groundAt(x, y, z, roof) {
    const level = world.terrain?.(x, z);
    if (level !== null && level !== undefined && y > level + .22) return roof ? 'tile' : 'stone';
    return GROUND[ctx.gfx?.groundKind?.(x, z)] ?? 'paver';
  }
  /** One footfall. The same places are puddles for everybody. */
  function step(x, y, z, {self = false, run = false, volume = 1, roof = state.roof > .5} = {}) {
    const wet = roof ? 0 : clock.weather.wet;
    let kind = groundAt(x, y, z, roof);
    if (wet > .35 && /asphalt|paver|soil|stone/.test(kind)) { const h = Math.sin(Math.floor(x / 1.6) * 127.1 + Math.floor(z / 1.6) * 311.7) * 43758.5; if (h - Math.floor(h) < (wet - .35) * .42) kind = 'puddle'; }
    const o = {volume: volume * (run ? 1.55 : 1) * any(.82, 1.1), rate: any(.95, 1.06) * (run ? 1.06 : 1), bus: 'steps', priority: self ? 3 : 0, ref: 2.2, max: 32, wall: false};
    if (!self) Object.assign(o, {x, y: y + .1, z}); else o.pan = any(-.08, .08);
    mixer.play('step-' + kind, o);
    if (wet > .25 && kind !== 'puddle' && (self || Math.hypot(x - ear.x, z - ear.z) < 7)) mixer.play('step-wet', {...o, volume: o.volume * wet});
    return kind;
  }
  /** The students the characters part draws around us: Map of {s: {x, y, z, speed, mode, talk}}, or nothing yet. */
  const drawn = () => ctx.chars?.debug?.crowd?.members;
  const strides = new Map();
  let breath = 7;                                                                         // at most this many steps of others at once, 10 a second
  function walkers(dt) {
    const seen = turn;
    breath = Math.min(7, breath + dt * 10);
    const walk = (id, p, speed, volume) => {
      const {x, y, z} = p, dx = x - ear.x, dz = z - ear.z;
      if (dx * dx + dz * dz > 440) return;
      let s = strides.get(id);
      if (!s) strides.set(id, s = {x, z, way: Math.random() * .6, seen});
      const d = Math.hypot(x - s.x, z - s.z);
      s.x = x; s.z = z; s.seen = seen;
      if (d > 1.5 || dt <= 0) return;                                                      // moved by the server
      s.way += d;
      const v = d / dt, length = .62 + Math.min(v, 7) * .085;
      if (s.way > length) {
        s.way %= length;
        if (speed < .4 || breath < (dx * dx + dz * dz > 60 ? 4 : 1)) return;                // far ones give way first
        breath--;
        if (!((s.steps = (s.steps ?? 0) + 1) % 6) || s.steps === 1) s.roof = covered(x, y, z);
        step(x, y, z, {run: v > 5, volume, roof: s.roof});
      }
    };
    for (const p of net.players.values()) if (!p.self && p.mode === 'walk' && !p.air) walk(p.id, p.pos, p.speed, .9);
    for (const m of drawn()?.values() ?? []) if (m.s?.mode === 'walk' && m.s.speed > .4) walk(m, m.s, m.s.speed, .75);
    for (const a of ctx.chars?.debug?.actors ?? []) if (a.api) walk(a.api, a.api.pos, a.api.speed, a.api.kind === 'person' ? .8 : .22);
    if (turn % 600 === 0) for (const [id, s] of strides) if (turn - s.seen > 300) strides.delete(id);
  }

  // ---- what surrounds the listener: one ray a tick, so that it never costs much
  function sense(dt) {
    const {x, y, z} = ear, i = side = (side + 1) % 4, a = i * Math.PI / 2 + .4, ease = 1 - Math.exp(-dt * 3.5);
    if (world.raySolid) wall[i] = 1 - world.raySolid(x, y + .5, z, x + Math.cos(a) * 14, y + 1.5, z + Math.sin(a) * 14);
    const me = net.me, up = covered(x, y - 1, z), w = clock.weather, crown = crownAt(x, z), [broad, palm] = density(x, z);
    const riding = me && (me.mode === 'ride' || me.mode === 'drive');
    const held = me && !up && w.rain > .15 && (ctx.chars?.debug?.players?.get(me.id)?.item === 'umbrella' || riding);
    for (const [k, v] of [['roof', up ? 1 : 0], ['crown', crown], ['umbrella', held ? 1 : 0], ['walls', (wall[0] + wall[1] + wall[2] + wall[3]) / 4], ['broad', Math.max(broad, crown)], ['palm', palm]]) state[k] += (v - state[k]) * ease;
    ear.roof = state.roof;
    beds['rain-umbrella'].rate = riding ? .8 : 1;
    let count = 0;
    for (const p of net.players.values()) if (!p.self) count += near1(p.pos);
    for (const c of ctx.chars?.debug?.actors ?? []) if (c.api?.kind === 'person') count += near1(c.api.pos);
    const crowd = drawn();
    for (const m of crowd?.values() ?? []) if (m.s) count += near1(m.s) * (m.s.talk ? 1.5 : .6);
    // The daily rhythm of the places stands in for everybody who is not drawn: people behind walls, or all of them while there is no crowd.
    const h = clock.hour; let busy = 0;
    for (const p of PLACES) {
      const d = Math.hypot(x - p.pos[0], z - p.pos[1]), reach = p.r + 38;
      if (d > reach) continue;
      const wake = p.cat === 'mess' ? .25 + meals(h) : p.cat === 'hub' ? .3 + .7 * during(h, 16.5, 22) : p.cat === 'academic' ? during(h, 8, 17.4) * .55 : p.cat === 'sports' ? during(h, 16.5, 20.5) * .5 : p.cat === 'hostel' ? during(h, 17.5, 22.5) * .4 : p.cat === 'shop' ? .4 : 0;
      busy = Math.max(busy, wake * during(h, 7, 22.7, .8) * (1 - rise(d, p.r * .5, reach)));
    }
    state.quiet = 1 - rise(Math.hypot(x - LIBRARY.pos[0], z - LIBRARY.pos[1]), LIBRARY.r - 4, LIBRARY.r + 14);
    const people = (rise(count, 1, 24) + busy * (crowd ? .25 : .45) * (ctx.chars?.crowd ?? 1) * (1 - .6 * w.rain)) * (1 - .92 * state.quiet);
    state.people += (people - state.people) * ease * .5;
    mixer.around(state.walls, state.roof);
  }
  const near1 = p => 1 / (1 + ((p.x - ear.x) ** 2 + (p.z - ear.z) ** 2) / 90);
  const meals = h => Math.max(during(h, 7.5, 9.5, .3), during(h, 12, 14, .3), .5 * during(h, 16.5, 17.75, .25), during(h, 19.5, 21.5, .3));

  function weather(now) {
    const {rain: r, wet, wind} = clock.weather, {roof: R, crown: C, umbrella: U, broad, palm} = state, open = 1 - R, h = clock.hour;
    const heavy = rise(r, .2, .85), light = clamp(r / .2) * (1 - .75 * heavy), some = r ** .7, dark = 1 - during(h, 5.9, 18.6, .5), calm = 1 - .45 * state.quiet;
    beds.rain.cut = beds['rain-light'].cut = 20000 - 16500 * R;
    beds.rain.level(heavy * (open * (1 - .5 * C) + .34 * R));
    beds['rain-light'].level(light * (open * (1 - .6 * C) + .2 * R));
    beds['rain-leaves'].level(some * open * Math.max(C, .3 * broad));
    beds['rain-roof'].level(some * R);
    beds['rain-umbrella'].level(some * U * (1 - .3 * C));
    // Gusts wander by themselves; everybody hears roughly the same because the wind itself is shared.
    state.gust += ((.5 + .3 * Math.sin(now / 4100) + .25 * Math.sin(now / 1730 + 1)) - state.gust) * .1;
    const w = clamp(wind * (.65 + .7 * state.gust)), outside = open * .75 + .25;
    beds.wind.level((.18 + .82 * w) * outside * calm);
    beds.leaves.level(clamp(w * 1.25) * broad * outside * calm); beds.palms.level(clamp(w * 1.3 - .06) * palm * outside);
    const green = .35 + .65 * broad;
    beds.crickets.level(dark * (1 - .8 * heavy) * green * (.8 + .2 * wet) * calm * outside);
    beds.cicadas.level(Math.max(during(h, 17.9, 19.1, .35), .22 * during(h, 10, 16, 1) * (1 - clock.weather.cloud)) * (1 - rise(r, .02, .2)) * broad * outside * calm);
    beds.frogs.level(dark * rise(wet, .15, .8) * (1 - .5 * heavy) * (.4 + .6 * broad) * outside);
    beds.murmur.level(clamp(state.people));
    if (raining !== null && raining !== r > .06) caption(r > .06 ? 'Rain begins' : 'The rain stops', 'rain');
    raining = r > .06;
  }

  function places(dt) {
    const h = clock.hour, {x, z} = ear, w = clock.weather, day = during(h, 6.5, 22.5, 1);
    let best = null, score = Infinity;
    for (const p of MESS) { const d = Math.hypot(x - p.pos[0], z - p.pos[1]) - p.r; if (d < score) { score = d; best = p; } }
    const open = meals(h) * (best.id === 'apoorva-mess' ? 1 : .95) + .06 * day;
    near.mess.at(best.pos[0], ear.y, best.pos[1], open * (1 - .4 * w.rain), best.r * .8, best.r + 55);
    // The highway runs along the west side. Less traffic at night, but nothing covers it then.
    near.road.at(-430, ear.y, z, (.75 + .25 * day) * (1 - .55 * w.rain) * (1 - .4 * state.quiet), 170, 900);
    const service = Math.max(during(h, 5.8, 7.8), during(h, 11.6, 12.6), during(h, 17.6, 20.4));
    near.drone.at(TEMPLE.pos[0], ear.y, TEMPLE.pos[1], .35 + .65 * service, 16, 75);
    const g = PLANTS.reduce((a, b) => Math.hypot(a.x - x, a.z - z) < Math.hypot(b.x - x, b.z - z) ? a : b);
    near.generator.at(g.x, ear.y - 1, g.z, .7 * during(h, 7, 22.5), 5, 60);
    lights ??= ctx.gfx?.stream?.world?.lights?.filter(l => l.kind === 'flood').map(l => [l.p[0], l.p[2], -l.p[1]]) ?? null;
    let lamp = null, close = 45;
    if (lights?.length && (h > 18.3 || h < 1)) for (const l of lights) { const d = Math.hypot(l[0] - x, l[2] - z); if (d < close) { close = d; lamp = l; } }
    if (lamp) near.hum.at(lamp[0], lamp[1], lamp[2], 1, 13, 45); else near.hum.level(0);
    if (Math.hypot(x - TEMPLE.pos[0], z - TEMPLE.pos[1]) < 260 && (bell -= dt) < 0 && (service > .3 || during(h, 5.5, 21, .3) > .5)) {
      mixer.play('temple-bell', {x: TEMPLE.pos[0], y: ear.y + 2, z: TEMPLE.pos[1], ref: 14, max: service > .3 ? 260 : 110, volume: any(.6, 1), rate: any(.995, 1.005), bus: 'ambience', wall: false});
      if (--strokes > 0) bell = any(.9, 1.5); else { bell = service > .3 ? any(7, 18) : any(45, 130); strokes = service > .3 ? Math.round(any(3, 8)) : 1; }
    }
  }

  // ---- animals: a voice now and then, out of a real tree
  function animals(dt) {
    const h = clock.hour, w = clock.weather, dawn = during(h, 5.4, 8.3, .4), dusk = during(h, 17.2, 18.8, .3), day = during(h, 6, 18.3, .4);
    if ((birds -= dt * (dawn * 2.6 + dusk * 1.7 + day * .75) * (1 - .85 * rise(w.rain, .05, .5)) * (1 - .5 * state.quiet)) < 0) {
      birds = any(4, 11);
      const t = tree(ear.x, ear.z);
      if (t || !boxes.size) {
        const a = any(0, 6.28), [x, y, z] = t ?? [ear.x + Math.cos(a) * 35, ear.y + 7, ear.z + Math.sin(a) * 35], d = Math.hypot(x - ear.x, z - ear.z);
        const list = dawn > .3 ? ['bulbul', 'bulbul', 'tailorbird', 'koel', 'crow', 'barbet', 'myna'] : dusk > .3 ? ['myna', 'myna', 'myna', 'crow', 'crow', 'koel', 'bulbul'] : ['crow', 'crow', 'barbet', 'bulbul', 'tailorbird', 'myna'];
        let name = pick(list);
        if ((name === 'koel' || name === 'barbet') && d < 22) name = 'bulbul';
        const o = {x, y, z, ref: name === 'koel' || name === 'barbet' ? 30 : 18, max: 130, bus: 'outside', volume: any(.55, 1), rate: any(.96, 1.05), priority: 0, wall: false};
        mixer.play(name, o);
        if (name === 'myna' && Math.random() < .6) mixer.play('myna', {...o, x: x + any(-5, 5), z: z + any(-5, 5), delay: any(.5, 1.6), rate: any(.95, 1.08)});
        if (name === 'crow' && Math.random() < .4) mixer.play('crow', {...o, x: x + any(-20, 20), z: z + any(-20, 20), delay: any(.9, 2.2), rate: any(.92, 1.02)});
      }
    }
    const dark = 1 - during(h, 6, 18.8, .3);
    if (dark * w.wet > .3 && (frog -= dt) < 0) { frog = any(3, 14); const a = any(0, 6.28), d = any(8, 26); mixer.play('frog', {x: ear.x + Math.cos(a) * d, y: ear.y - 1.4, z: ear.z + Math.sin(a) * d, ref: 7, max: 45, bus: 'outside', rate: any(.88, 1.12), priority: 0, wall: false}); }
    // After the rain, and at the edge of every roof while it falls.
    const under = Math.max(state.crown, state.roof), rate = w.rain < .1 ? rise(w.wet, .12, .7) * (.35 + 3 * under) : state.roof * 2.5;
    if (rate > .02 && (drip -= dt * rate) < 0) { drip = any(.3, 1.6); const a = any(0, 6.28), d = any(1.6, 8); mixer.play('drip', {x: ear.x + Math.cos(a) * d, y: ear.y - 1.5, z: ear.z + Math.sin(a) * d, ref: 2.5, max: 14, volume: any(.5, 1.1), rate: any(.8, 1.3), bus: 'ambience', priority: 0, wall: false}); }
  }

  // ---- evening games, heard from the courts
  function games(dt) {
    const h = clock.hour, on = during(h, 16.6, 21.2, .4) * (clock.weather.rain < .12 ? 1 : 0) * (ctx.chars?.crowd ?? 1);
    if (on < .3) return;
    for (const c of COURTS) {
      const d = Math.hypot(ear.x - c.pos[0], ear.z - c.pos[1]);
      if (d > c.r + 95 || (c.wait -= dt) > 0) continue;
      const at = (name, dx, dz, delay = 0, volume = 1, rate = 1) => mixer.play(name, {x: c.pos[0] + dx, y: ear.y - .8, z: c.pos[1] + dz, delay, volume, rate: rate * any(.97, 1.03), ref: 9, max: 125, priority: 0, bus: 'effects'});
      if (c.game === 'ball') {
        const x = any(-9, 9), z = any(-6, 6), n = Math.round(any(3, 8)), pace = any(.42, .62);
        for (let i = 0; i < n; i++) at('ball', x + i * .7, z, i * pace, any(.7, 1));
        if (Math.random() < .6) at('shoe', x + 3, z, any(.4, n * pace));
        if (Math.random() < .55) { const t = n * pace + .7; at(Math.random() < .55 ? 'rim' : 'net', 13, 0, t); at('ball', 12, 0, t + .75, .9); at('ball', 11, 1, t + 1.3, .6); at('ball', 11, 1, t + 1.65, .4); c.wait = t + any(2, 5); } else c.wait = n * pace + any(1, 4);
      } else if (c.game === 'racket') {
        const n = Math.round(any(2, 9)); let t = 0;
        for (let i = 0; i < n; i++) { c.side = -c.side; at('racket', any(-4, 4), c.side * 11, t, any(.75, 1)); at('tennis-bounce', any(-4, 4), -c.side * 7, t + .55, .8); t += any(1.05, 1.4); }
        c.wait = t + any(4, 9);
      } else { at('kick', any(-30, 30), any(-24, 24), 0, any(.6, 1)); if (Math.random() < .05) at('whistle', 0, 0, .6, .7); c.wait = any(1.4, 6); }
    }
  }

  bus.on('thunder', ({distance = 1500, bearing = 0}) => {
    const kind = distance < 800 ? 'near' : distance < 1900 ? 'mid' : 'far', span = {near: [350, 800], mid: [800, 1900], far: [1900, 3600]}[kind], k = clamp((distance - span[0]) / (span[1] - span[0]));
    mixer.play('thunder-' + kind, {volume: 1.15 - .55 * k, rate: any(.94, 1.04), pan: clamp((Math.sin(bearing) * ear.rx - Math.cos(bearing) * ear.rz) * .7, -.7, .7), bus: 'ambience', cut: state.roof > .5 ? 1400 : 0, priority: 3});
    caption(kind === 'far' ? 'Thunder far away' : kind === 'near' ? 'Thunder, close' : 'Thunder', 'thunder');
  });

  return {
    state, step, groundAt, plant, crown: crownAt, beds, near,
    update(dt, now) {
      turn++;
      walkers(dt);
      // The slow things take turns, one a frame, each about seven times a second.
      since += dt;
      if (phase < 3) phase++; else if (since >= .14) { phase = 0; slowTick = since; since = 0; } else return;
      if (phase === 0) sense(slowTick); else if (phase === 1) weather(now); else if (phase === 2) places(slowTick); else { animals(slowTick); games(slowTick); }
    }
  };
}
