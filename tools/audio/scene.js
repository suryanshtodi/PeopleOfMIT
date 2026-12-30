// Runs the real sound engine in an OfflineAudioContext with an invented player, sky and camera. Driven by scene.mjs.
import {create} from '../../game/audio/index.js';
import {createBus} from '../../game/bus.js';
import {DEFAULTS} from '../../game/settings.js';
import {campus} from '../../shared/physics.mjs';
import {sampleBuggy} from '../../shared/buggy.mjs';

const RATE = 44100, FRAME = 1 / 30;
const kinds = (async () => {
  const m = (await (await fetch('/public/world/ground.json')).json()), g = m.map, b = new Uint8Array(await new Response((await fetch('/public/world/' + g.f)).body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer());
  return (x, z) => m.kinds[b[Math.floor(x - g.e0) + g.w * Math.floor(-z - g.n0)]] ?? 'none';
})(), lights = fetch('/public/world/world.json').then(r => r.json()).then(w => w.lights);
const EPOCH = 1.79e12, person = (id, x, z, more = {}) => ({id, self: false, pos: {x, y: campus().terrain(x, z) ?? 0, z}, yaw: 0, speed: 0, air: false, mode: 'walk', info: {}, ...more});
const SKY = {clear: {rain: 0, wet: 0, cloud: .1, wind: .15, thunder: 0}, breeze: {rain: 0, wet: 0, cloud: .4, wind: .5, thunder: 0}, damp: {rain: 0, wet: .9, cloud: .6, wind: .25, thunder: 0}, drizzle: {rain: .25, wet: .7, cloud: .7, wind: .3, thunder: 0}, rain: {rain: .75, wet: 1, cloud: .92, wind: .6, thunder: 0}, storm: {rain: 1, wet: 1, cloud: 1, wind: .9, thunder: 1}};

/** o: {sec, hour, sky, at: [x, z], walk (m/s), people, mute: [...buses], script(t, tools)} */
const SCENES = {
  'night-walk': {hour: 23.4, at: [8, 6], walk: 3.8}, 'night-forest': {hour: 23.4, at: [200, 20]}, 'after-rain-night': {hour: 22, sky: 'damp', at: [200, 20], walk: 3.8},
  'rain-open': {hour: 14, sky: 'rain', at: [90, -392 + 784], walk: 3.8}, 'rain-tree': {hour: 14, sky: 'rain', at: 'crown', umbrella: false}, 'rain-umbrella': {hour: 14, sky: 'rain', at: [90, 392], umbrella: true}, 'rain-roof': {hour: 14, sky: 'rain', at: 'roof'}, drizzle: {hour: 14, sky: 'drizzle', at: [90, 392]},
  storm: {hour: 15, sky: 'storm', at: [90, 392], sec: 16, script(t, g) { if (t === 2) g.bus.emit('thunder', {distance: 500, bearing: 1}); if (t === 9) g.bus.emit('thunder', {distance: 2600, bearing: -1}); }},
  morning: {hour: 6.6, at: [200, 20], sec: 16}, dusk: {hour: 18.4, sky: 'breeze', at: [200, 20], sec: 14}, plaza: {hour: 18.6, at: [4, 4], people: 14, walk: 1.5, sec: 14}, crowd: {hour: 18.6, at: [4, 4], crowd: 90, sec: 12}, mess: {hour: 13, at: [79, 6]}, temple: {hour: 18.8, at: [-225, 260], sec: 16}, courts: {hour: 17.6, at: [110, 495], sec: 16}, west: {hour: 11, at: [-300, 200]},
  pass: {hour: 16, at: 'road', sec: 14}, ride: {hour: 16, at: 'ride', sec: 14}, cycle: {hour: 16, at: [90, 392], cycle: true, sec: 12},
  mission: {hour: 17, at: [6, 10], walk: 6.2, sec: 40, script(t, g) {
    const b = g.bus; if (t === .5) b.emit('mission:start', {}); if (t === 1 || t === 2 || t === 3) b.emit('sound', {name: 'count'}); if (t === 4) { b.emit('sound', {name: 'go'}); b.emit('mission:hud', {time: 31, timer: 'down'}); }
    if (t === 8) { b.emit('mission:hud', {time: 27}); b.emit('sound', {name: 'pickup'}); b.emit('mission:flash', {text: '+20'}); } if (t === 16) b.emit('mission:hud', {time: 19}); if (t === 24) b.emit('mission:hud', {time: 11}); if (t === 35) { b.emit('sound', {name: 'win'}); b.emit('mission:end', {result: 'win'}); } }},
  title: {hour: 18.6, at: [4, 4], away: true, sec: 30}, interface: {hour: 12, at: [90, 392], sec: 14, mute: ['ambience'], script(t, g) { const i = Math.round(t * 2) - 1, l = ['ui-tap', 'ui-open', 'ui-close', 'ui-confirm', 'ui-error', 'ui-reward', 0, 0, 'count', 'go', 0, 'good', 'bad', 'pickup', 'coin', 'notify', 'stamp', 'scan', 'scan-ok', 'shutter', 'near', 'bump', 'horn', 0, 'whistle']; if (Number.isInteger(t * 2) && l[i]) g.bus.emit('sound', {name: l[i]}); }}
};

export async function render(name) {
  const o = {sec: 11, sky: 'clear', walk: 0, people: 0, ...SCENES[name]}, world = campus(), ac = new OfflineAudioContext(2, o.sec * RATE, RATE), bus = createBus(), captions = [];
  bus.on('caption', c => captions.push(c.text));
  let time = 0, seed = 5; const random = Math.random; Math.random = () => { seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
  const kind = await kinds, find = test => { for (let i = 0; i < 9000; i++) { const x = -150 + 6 * (i % 90), z = -600 + 6 * Math.floor(i / 90) * .9, y = world.terrain(x, z); if (y !== null && test(x, y, z)) return [x, z]; } return [0, 0]; };
  const t0 = EPOCH / 1000; let bug = 0;
  if (o.at === 'road') { const b = sampleBuggy(0, t0 + 4); o.at = [b.x + 3, b.z]; } else if (o.at === 'roof') o.at = find((x, y, z) => (world.height(x, z, y + .3) ?? -99) > y - .1 && world.raySolid(x, y + 1.6, z, x, y + 26, z) < .3 && kind(x, z) !== 'building');
  const tree = o.at === 'crown'; if (tree) o.at = [200, 20]; const ride = o.at === 'ride'; if (ride) o.at = [0, 0];
  const p = person(1, ...o.at, {self: true, mode: ride ? 'ride' : o.cycle ? 'cycle' : 'walk', buggyId: ride ? 0 : -1}), players = new Map([[1, p]]);
  const members = new Map(); for (let i = 0; i < (o.crowd ?? 0); i++) { const q = person('c' + i, o.at[0] + Math.cos(i * 2.4) * (2 + i * .3), o.at[1] + Math.sin(i * 2.4) * (2 + i * .3)); members.set(q.id, {s: Object.assign(q.pos, {speed: i % 4 ? 0 : 1.4, mode: 'walk', talk: i % 3 === 0})}); }
  for (let i = 0; i < o.people; i++) players.set(i + 2, person(i + 2, o.at[0] + Math.cos(i * 2.4) * (3 + i * .8), o.at[1] + Math.sin(i * 2.4) * (3 + i * .8), {speed: i % 3 ? 3 : 0}));
  const e = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1], held = new Map([[1, {item: o.umbrella === false ? '' : 'umbrella'}]]);
  const ctx = {bus, world, camera: {matrixWorld: {elements: e}}, settings: {values: {...DEFAULTS, captions: true}}, net: {players, me: o.away ? null : p}, input: {move: {x: 0, y: 1}, pressed: () => o.cycle && Math.abs(time - 9) < .02}, play: {active: null},
    clock: {hour: o.hour, weather: SKY[o.sky], now: () => EPOCH + time * 1000}, gfx: {groundKind: kind, stream: {world: {lights: await lights}}}, chars: {crowd: 1, debug: {actors: new Set(), players: held, crowd: o.crowd ? {members} : null}}};
  const audio = await create(ctx, {context: ac}), {index} = audio.mixer, all = [...Object.values(index.banks), ...Object.values(index.loops), ...Object.values(index.music)];
  for (const entry of all) audio.mixer.buffer(entry);
  while (!all.every(entry => audio.mixer.buffer(entry))) await new Promise(r => setTimeout(r, 30));
  audio.mixer.forget = () => {};
  const played = {}, play = audio.mixer.play; const parts = {}, timed = (name, fn) => (...a) => { const t = performance.now(), r = fn(...a); parts[name] = (parts[name] ?? 0) + performance.now() - t; return r; };
  audio.world.update = timed('world', audio.world.update); audio.vehicles.update = timed('vehicles', audio.vehicles.update); audio.mixer.update = timed('loops', audio.mixer.update);
  const timedPlay = timed('play', play); audio.mixer.play = (n, ...a) => { const v = timedPlay(n, ...a); if (v) played[n] = (played[n] ?? 0) + 1; return v; };
  await audio.world.plant(); if (tree) { for (let i = 0; i < 400; i++) { const x = 180 + (i % 20) * 3, z = -20 + Math.floor(i / 20) * 3; if (audio.world.crown(x, z) > .9) { p.pos.x = x; p.pos.z = z; break; } } p.pos.y = world.terrain(p.pos.x, p.pos.z); }
  if (!o.away) bus.emit('entered', {});
  for (const b of o.mute ?? []) ctx.settings.values[b] = 0;
  audio.mixer.apply();
  let stride = 0; const peak = {voices: 0, loops: 0, cost: 0}, costs = [];
  function frame() {
    if (ride) { const b = sampleBuggy(0, t0 + time); Object.assign(p.pos, {x: b.x, y: b.y + .8, z: b.z}); p.speed = b.speedMps; }
    if (o.cycle) { p.speed = time < 5 ? Math.min(6, time * 2) : Math.max(0, 6 - (time - 5) * .5); ctx.input.move.y = time < 5 ? 1 : 0; }
    for (const q of players.values()) if (!q.self && q.speed) { const a = time * .5 + q.id; q.pos.x += Math.cos(a) * q.speed * FRAME; q.pos.z += Math.sin(a) * q.speed * FRAME; }
    for (const {s} of members.values()) if (s.speed) s.x += s.speed * FRAME;
    if (o.walk && (stride += o.walk * FRAME) > .62 + o.walk * .085) { stride = 0; bus.emit('step', {x: p.pos.x, y: p.pos.y, z: p.pos.z, run: o.walk > 5, self: true}); }
    e[12] = p.pos.x; e[13] = p.pos.y + 2.4; e[14] = p.pos.z + 3.4;
    if (Math.abs(time * 2 - Math.round(time * 2)) < 1e-6) o.script?.(Math.round(time * 2) / 2, ctx);
    const t = performance.now(); audio.update(FRAME, time * 1000); costs.push(performance.now() - t);
    const s = audio.mixer.stats; peak.voices = Math.max(peak.voices, s.voices); peak.loops = Math.max(peak.loops, s.loops);
  }
  // Let the surroundings settle before the recording starts.
  for (let i = 0; i < 240; i++) audio.world.update(.04, i * 40);
  const frames = Math.floor(o.sec / FRAME) - 1;
  for (let i = 1; i < frames; i++) ac.suspend(i * FRAME).then(() => { time = i * FRAME; frame(); ac.resume(); });
  frame();
  const names = new Set(), watch = setInterval(() => audio.mixer.stats.names.forEach(n => names.add(n.split(' ')[0])), 5), done = await ac.startRendering();
  clearInterval(watch); Math.random = random; costs.sort((a, b) => a - b);
  const L = done.getChannelData(0), R = done.getChannelData(1), out = new Float32Array(L.length * 2); for (let i = 0; i < L.length; i++) { out[2 * i] = L[i]; out[2 * i + 1] = R[i]; }
  await fetch('/save/' + name, {method: 'POST', body: out});
  return {name, at: [p.pos.x, p.pos.z].map(Math.round), ground: kind(p.pos.x, p.pos.z), ...peak, ms: +(costs.reduce((a, b) => a + b) / costs.length).toFixed(3), ms99: +costs[Math.floor(costs.length * .99)].toFixed(2), parts: Object.fromEntries(Object.entries(parts).map(([k, v]) => [k, +(v / costs.length).toFixed(3)])), loopsUsed: [...names].join(' '), state: Object.fromEntries(Object.entries(audio.world.state).map(([k, v]) => [k, +v.toFixed(2)])), captions, played};
}
window.render = render; window.scenes = Object.keys(SCENES);
