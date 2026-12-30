// Missions: their starting points in the world, one running game at a time, countdown, clock, results and records.
// Each game lives in its own file and exports create(run) -> {update(dt, t), remove(), done?()}.
import * as T from 'three';
import {HANGOUTS, HOMES, MISSIONS, better, recordKey, starsFor} from '../../shared/missions.mjs';
import {GOLD, createKit, ease, exact, lerp} from './kit.js';
import {ready as roadsReady} from './ways.js';

const FILES = {'first-day': './first-day.js', 'temple-run': './temple-run.js', 'perm-time': './perm-time.js', 'buggy-shift': './buggy-shift.js', 'floodlight-lap': './floodlight-lap.js', 'gate-run': './gate-run.js'};
const STORE = 'mitgame.play';

export async function create(ctx) {
  const {bus, net, player, clock, cam, interact} = ctx, kit = createKit(ctx);
  await roadsReady();
  let saved = {best: {}, home: '16', ghosts: {}};
  try { saved = {...saved, ...JSON.parse(localStorage.getItem(STORE))}; } catch { /* first visit or no storage */ }
  if (!HOMES.some(h => h.id === saved.home)) saved.home = HOMES.find(h => h.id === String(parseInt(saved.home)))?.id ?? '16';
  const keep = () => { try { localStorage.setItem(STORE, JSON.stringify(saved)); } catch { /* storage is optional */ } };
  const text = (id, value) => value === undefined || value === null ? '' : MISSIONS.find(m => m.id === id).order === 'time' ? exact(value) : value + ' points';

  /** What the interface sees of a mission. */
  const views = MISSIONS.map(m => {
    const at = m.start(m.variants?.[0].id ?? '16'), marker = MARKERS[m.id] ?? at, y = kit.floor(marker.x, marker.z);
    const best = variant => saved.best[recordKey(m.id, variant)];
    return {id: m.id, name: m.name, line: m.line, place: m.place, x: marker.x, y, z: marker.z, minutes: m.minutes, players: m.players, tag: m.tag, unlocked: true, usesHome: !!m.usesHome, controls: m.controls ?? '',
      variant: m.variants?.[0].id ?? '', variants: (m.variants ?? []).map(v => ({...v, get best() { return text(m.id, best(v.id)?.v); }})),
      get best() { return text(m.id, best(this.variant)?.v); }, get stars() { return best(this.variant)?.s ?? 0; }};
  });
  const view = id => views.find(v => v.id === id);

  let session = null, busy = 0, last = null, sky = null;
  const play = {
    missions: views, homes: HOMES.map(({id, label}) => ({id, label})),
    get home() { return saved.home; },
    setHome(id) { if (HOMES.some(h => h.id === id)) { saved.home = id; keep(); } },
    get active() { return session?.state === 'over' ? null : session?.view ?? null; },
    /** For tests and debugging: the running game. */
    get session() { return session; },
    start: (id, options = {}) => start(id, options, false),
    restart: () => last ? start(last.id, {variant: last.variant}, true) : Promise.resolve(false),
    abort: () => { if (session && session.state !== 'over') end({result: 'abort', title: 'Mission stopped', lines: []}); },
    /** The ten best of a mission: [{name, value, self, rank, stars}], values ready to print. */
    async records(id, variant = view(id)?.variant) {
      if (net.can.records) try { return (await net.post('/mission', {type: 'records', id, variant})).records.map(r => ({...r, value: text(id, r.value)})); } catch { /* the own best is still known */ }
      const own = saved.best[recordKey(id, variant)];
      return own ? [{name: net.name, value: text(id, own.v), stars: own.s, self: true, rank: 0}] : [];
    },
    update
  };

  // ---- starting points
  const stands = views.map(v => {
    const mark = kit.beacon(GOLD, .9, 5), gem = new T.Mesh(kit.geo.gem ??= new T.OctahedronGeometry(.26).scale(1, 1.35, 1), kit.solid(GOLD, .25, {emissive: GOLD, emissiveIntensity: .35, metalness: .1}));
    mark.at(v.x, v.y, v.z);
    gem.position.y = 1.9;
    gem.castShadow = true;
    mark.group.add(gem);
    interact.add({id: 'mission-' + v.id, kind: 'mission', x: v.x, y: v.y, z: v.z, reach: 2.4, around: true, verb: 'Play: ' + v.name, label: v.name, mission: v.id});
    return {v, mark, gem};
  });
  bus.on('spot:use', event => {
    if (event.spot.kind !== 'mission') return;
    event.handled = true;
    const v = view(event.spot.mission);
    if (v && !play.active) bus.emit('mission:offer', {mission: v});
  });

  // ---- running
  function variantFor(m, wish) {
    if (m.id === 'perm-time') return wish?.includes('.') ? wish : saved.home + '.' + hangoutFor(saved.home);
    if (m.usesHome) return saved.home;
    return m.variants ? m.variants.some(v => v.id === wish) ? wish : m.variants[0].id : '';
  }
  /** A place to be late from: far enough for a run, near enough to make it. */
  function hangoutFor(id) {
    const h = HOMES.find(q => q.id === id), off = from => Math.abs(Math.hypot(HANGOUTS[from][1] - h.x, HANGOUTS[from][2] - h.z) - 390);
    return Object.keys(HANGOUTS).sort((a, b) => off(a) - off(b))[0];
  }

  async function start(id, {variant, home} = {}, again) {
    const m = MISSIONS.find(q => q.id === id), mine = ++busy;
    if (!m) return false;
    if (home) play.setHome(home);
    if (!net.ready()) { bus.emit('toast', {text: 'Wait for the connection, then try again.', kind: 'info'}); return false; }
    if (!net.can.missions) { bus.emit('toast', {text: 'Missions open soon: the game server is being updated.', kind: 'info'}); return false; }
    if (session) clear();
    const loading = import(FILES[id]), pick = variantFor(m, variant), v = view(id), old = player.run?.at;
    if (m.variants) v.variant = pick;
    last = {id, variant: pick};
    interact.current = null;
    player.holds.add('mission');
    interact.only = () => false;
    const s = session = {m, view: v, variant: pick, state: 'wait', t: -9, again, hud: {}, out: {}, score: 0};
    bus.emit('mission:start', {mission: v, variant: pick, again});
    if (!sky) sky = {before: clock.override ? {...clock.override} : null};
    sky.fade = 0;
    s.sky = {rain: 0, wet: 0, cloud: .35, wind: .25, thunder: 0};
    setSky(s, m.hour);
    await player.act('mission:' + id + (pick ? '.' + pick : ''));
    if (mine !== busy) return false;
    if (!player.run || player.run.at === old || player.run.id !== id) { end({result: 'abort', title: 'The start is blocked', lines: [{label: 'Please try again', value: ''}]}); return false; }
    try {
      const run = makeRun(s);
      s.game = await (await loading).create(run);
    } catch (error) { console.error(error); end({result: 'abort', title: 'This mission could not start', lines: []}); return false; }
    if (mine !== busy) { s.game?.remove?.(); return false; }
    s.state = 'count'; s.beat = 3; s.wait = 0; s.gap = again ? .5 : .75;
    return true;
  }
  function setSky(s, hour) { clock.setOverride({...s.sky, hour: (hour + 24) % 24}); }

  /** What a game may do. */
  const makeRun = s => ({
    kit, ctx, variant: s.variant, home: HOMES.find(h => h.id === saved.home) ?? HOMES[0], again: s.again, start: s.m.start(s.variant), mission: s.m,
    goals: s.m.course?.(s.variant) ?? [],
    /** The nearest door of the player's block. */
    door() { return this.goals.at(-1).doors.reduce((a, b) => kit.distance(b) < kit.distance(a) ? b : a); },
    get t() { return s.t; },
    /** The buggy the player drives: {group, seat(i, out)}. */
    get buggy() { return driven.get(net.me?.id)?.car; },
    get score() { return s.score; }, set score(v) { s.score = Math.max(0, Math.round(v)); },
    /** Weather and clock of this mission; hour may run faster than real time. */
    sky(values) { Object.assign(s.sky, values); }, hour: fn => { s.hour = fn; },
    /** Only what changed goes out, at most ten times a second. */
    hud(values) { Object.assign(s.hud, values); },
    prompt(value) {
      const next = value ?? {text: ''}, key = next.text + '|' + (next.action ?? '') + '|' + (next.hold === undefined || next.hold === null ? '' : Math.round(next.hold * 50));
      if (key === s.prompt) return;
      s.prompt = key;
      bus.emit('mission:prompt', next.text ? {hold: null, ...next, key: next.action ? ctx.input.label(next.action) : ''} : {text: ''});
    },
    flash: kit.flash, sound: kit.sound,
    waypoint(at, label) { if (at) bus.emit('waypoint', {id: 'mission', x: at.x, y: at.y ?? kit.floor(at.x, at.z), z: at.z, label, kind: 'mission'}); else bus.emit('waypoint:clear', {id: 'mission'}); },
    ghosts: {get: key => saved.ghosts[key], set(key, frames) { saved.ghosts[key] = frames; keep(); }},
    /** Has the room seen the player at the last goal? */
    get arrived() { return !!player.run?.done; },
    finish(result) { finish(s, result); }
  });

  /** result: {win, time?, lines, title}. Asks the server to book it and shows the end card. */
  async function finish(s, {win, time = s.t, title, lines = [], keepGhost}) {
    if (s.state !== 'run') return;
    s.state = 'done';
    const {m} = s, value = m.order === 'time' ? Math.round(time * 100) / 100 : s.score, key = recordKey(m.id, s.variant), old = saved.best[key];
    let stars = win ? Math.max(1, starsFor(m.id, s.variant, value)) : 0, isBest = win && better(m.id, value, old?.v), extra = [];
    s.game.done?.(win);
    if (win && net.can.records) try {
      if (m.course) for (let i = 0; i < 30 && !player.run?.done; i++) await new Promise(r => setTimeout(r, 50));
      const booked = await Promise.race([net.post('/mission', {type: 'finish', id: m.id, variant: s.variant, time, score: s.score}), new Promise((_, no) => setTimeout(() => no(Error('The record table did not answer')), 3500))]);
      stars = Math.max(stars, booked.stars);
      if (booked.xp) extra.push({label: 'Experience', value: '+' + booked.xp});
      if (booked.coins) extra.push({label: 'Coins', value: '+' + booked.coins});
    } catch (error) { extra.push({label: 'Not in the table', value: error.message}); }
    if (session !== s || s.state !== 'done') return;
    if (win) { if (isBest) { saved.best[key] = {v: value, s: Math.max(stars, old?.s ?? 0)}; if (keepGhost) saved.ghosts[key] = keepGhost; } else if (stars > (old?.s ?? 0)) old.s = stars; keep(); }
    end({result: win ? 'win' : 'lose', title, lines: [...lines, ...extra], stars, isBest});
  }
  function end({result, title, lines, stars = 0, isBest = false}) {
    const s = session;
    if (!s || s.state === 'over') return;
    busy++;
    clear(true);
    s.state = 'over';
    if (player.run) player.act('mission:end');
    kit.sound(result === 'win' ? 'win' : result === 'lose' ? 'lose' : 'ui-close');
    if (result !== 'abort') setTimeout(() => session === s && kit.sound('stamp'), 550);
    bus.emit('mission:end', {mission: s.view, result, title, lines, stars, best: s.view.best, isBest});
    sky.fade = result === 'abort' ? .01 : 5;
  }
  /** Takes everything of the current game out of the world. */
  function clear(ending = false) {
    const s = session;
    if (!s) return;
    s.game?.remove?.();
    s.game = null;
    player.holds.delete('mission');
    interact.only = null;
    Object.assign(player, {pace: 1, guide: null, haste: false});
    cam.kick = 0;
    if (s.prompt && s.prompt[0] !== '|') bus.emit('mission:prompt', {text: ''});
    bus.emit('waypoint:clear', {id: 'mission'});
    if (!ending) session = null;
  }
  bus.on('net', ({status}) => { if (status === 'ended' && session) { clear(); restoreSky(); } });
  function restoreSky() { clock.setOverride(null); if (sky?.before) clock.setOverride(sky.before); sky = null; }

  // ---- the buggies of everybody who drives one, also in other players' missions
  const driven = new Map();
  function drivers(dt) {
    for (const p of net.players.values()) {
      if (p.mode !== 'drive' || driven.has(p.id) || !ctx.vehicles?.create) continue;
      driven.set(p.id, {car: ctx.vehicles.create('buggy'), x: p.pos.x, z: p.pos.z, speed: 0, pitch: 0});
    }
    for (const [id, d] of driven) {
      const p = net.players.get(id);
      if (p?.mode !== 'drive') { d.car.remove(); driven.delete(id); continue; }
      const {x, y, z} = p.pos, sin = Math.sin(p.yaw), cos = Math.cos(p.yaw), ground = f => kit.world.height(x + sin * f, z + cos * f, y) ?? y;
      const v = dt > 0 ? ((x - d.x) * sin + (z - d.z) * cos) / dt : 0;
      d.x = x; d.z = z;
      const before = d.speed;
      d.speed = lerp(d.speed, Math.abs(v) < 20 ? v : 0, ease(12, dt));
      d.pitch = lerp(d.pitch, Math.atan2(ground(1.2) - ground(-1.2), 2.4), ease(10, dt));
      d.car.group.position.set(x, y, z);
      d.car.group.rotation.set(-d.pitch, p.yaw, 0, 'YXZ');
      d.car.set({speed: d.speed, steer: p.steer ?? 0, brake: d.speed - before < -2.5 * dt, lights: clock.hour > 18 || clock.hour < 6.4, riders: 0});
    }
  }

  let hudWait = 0;
  function sendHud(s, dt) {
    if ((hudWait -= dt) > 0) return;
    const changed = {};
    for (const [key, value] of Object.entries(s.hud)) { const print = typeof value === 'object' ? JSON.stringify(value) : value; if (s.out[key] !== print) { s.out[key] = print; changed[key] = value; } }
    if (Object.keys(changed).length) { hudWait = .1; bus.emit('mission:hud', changed); }
  }

  function update(dt, now) {
    kit.update();
    drivers(dt);
    const near = !play.active;
    for (const {mark, gem, v} of stands) {
      const d = kit.distance(v);
      mark.group.visible = near && d < 140 && !!net.me;
      if (!mark.group.visible) continue;
      mark.update(dt);
      gem.rotation.y += dt * 1.6;
      gem.position.y = 1.9 + Math.sin(now / 600) * .08;
    }
    const s = session;
    if (s && (s.state === 'count' || s.state === 'run')) {
      // The room forgot the run: the connection was replaced or the server started again.
      if (net.ready() && !player.run) { end({result: 'abort', title: 'The connection was lost', lines: []}); return; }
      if (s.state === 'count') {
        if ((s.wait -= dt) <= 0) {
          bus.emit('mission:count', {n: s.beat});
          kit.sound(s.beat ? 'count' : 'go');
          if (!s.beat) { s.state = 'run'; s.from = performance.now(); player.holds.delete('mission'); }
          s.beat--; s.wait = s.gap;
        }
        s.t = Math.min(-.001, -(s.beat + 1) * s.gap + s.gap - s.wait);
      }
      if (s.state === 'run') s.t = (performance.now() - s.from) / 1000;
      s.game.update(dt, Math.max(0, s.t), s.state === 'run');
      if (session === s && s.state !== 'over') { if (s.hour) setSky(s, s.hour(Math.max(0, s.t))); sendHud(s, dt); }
    } else if (s?.state === 'done') s.game?.update(dt, (performance.now() - s.from) / 1000, false);
    else if (sky && (!s || s.state === 'over')) {
      // The real hour comes back as a short time lapse.
      if ((sky.fade -= dt) > 0) return;
      if (sky.before) return restoreSky();
      const {day, hour} = clock, override = clock.override;
      clock.setOverride(null);
      const real = {hour: clock.hour, ...clock.weather};
      if (sky.fade < -2.5) { sky = null; return; }
      const k = ease(2.4, dt), off = ((real.hour - hour + 36) % 24) - 12, next = {hour: (hour + off * k + 24) % 24};
      for (const part of ['rain', 'wet', 'cloud', 'wind', 'thunder']) next[part] = lerp(override[part] ?? real[part], real[part], k);
      clock.setOverride(next);
    }
  }
  bus.on('entered', async () => {
    // Records of this account from other devices.
    if (net.can.records) try { const {best} = await net.post('/mission', {type: 'mine'}); for (const [key, b] of Object.entries(best)) if (better(key.split('.')[0], b.v, saved.best[key]?.v)) saved.best[key] = {v: b.v, s: b.s}; else saved.best[key].s = Math.max(saved.best[key].s, b.s); keep(); } catch { /* local values stay */ }
  });
  return play;
}
/** Where a mission is offered, when that is not where it begins. */
const MARKERS = {'perm-time': {x: -6.5, z: 9.5}, 'first-day': {x: 5.2, z: 9.8}, 'buggy-shift': {x: -31.5, z: -12}, 'temple-run': {x: 319.5, z: 75.2}, 'gate-run': {x: -21.5, z: -38.5}};

