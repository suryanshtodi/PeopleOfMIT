// Sound of the game: everything is made by tools/audio, placed and mixed here. Contract: world/CONTRACT.md, "Sound".
import {createMixer} from './mixer.js';
import {createWorld} from './world.js';
import {createVehicles} from './vehicles.js';
import {createMusic} from './music.js';

const CAPTIONS = {horn: 'Horn', bell: 'Bell', whistle: 'Whistle', bark: 'A dog barks', 'scan-ok': 'Punch-in beep', 'temple-bell': 'Temple bell', splash: 'Splash', 'cycle-bell': 'Cycle bell'};
/** How sounds asked for by other parts carry: full loudness within ref metres, gone at max. */
const REACH = {horn: [9, 160], bell: [12, 220], whistle: [10, 140], bark: [7, 90], scan: [3, 25], 'scan-ok': [4, 35], bump: [5, 50], drop: [5, 40], splash: [4, 40]};

/** options.context: an OfflineAudioContext, used by tools/audio/scene.mjs to measure whole scenes. */
export async function create(ctx, {context = null} = {}) {
  const {bus, settings, net, camera} = ctx, mixer = await createMixer({settings, world: ctx.world, offline: context}), {ear} = mixer;
  const said = new Map();
  function caption(text, id = text, side = 0) {
    const now = performance.now();
    if (!settings.values.captions || now - (said.get(id) ?? -1e9) < 4000) return;
    said.set(id, now); bus.emit('caption', {text: text + (side < -.35 ? ', on the left' : side > .35 ? ', on the right' : '')});
  }
  const world = createWorld(ctx, mixer, caption), vehicles = createVehicles(ctx, mixer), music = createMusic(ctx, mixer);

  function play(name, {x, y, z, volume = 1, rate = 1, ...more} = {}) {
    if (name === 'win' || name === 'lose') return music.stinger(name);
    const ui = !Number.isFinite(x), [ref, max] = REACH[name] ?? [4, 60];
    // What the own body does sounds from here, not from a point that the camera moves past.
    const me = net.me?.pos, own = !ui && me && Math.hypot(x - me.x, z - me.z) < 1.2;
    const v = mixer.play(name, own || ui ? {volume, rate, bus: ui ? 'ui' : 'effects', priority: 2, ...more} : {x, y, z, volume, rate, ref, max, priority: 2, ...more});
    if (CAPTIONS[name] && (v || !mixer.running)) caption(CAPTIONS[name], name, v?.side);
    return v;
  }

  // ---- starts after the first touch, click or key
  let gone = 0, started = false;
  function start() {
    if (context || document.hidden || navigator.userActivation && !navigator.userActivation.hasBeenActive) return;
    started = true;
    if (mixer.ac.state !== 'running') mixer.ac.resume().catch(() => {});
  }
  // The context is made behind the loading screen, asleep: making it takes up to a quarter of a second, which nobody should feel at the first key.
  const Context = window.AudioContext ?? window.webkitAudioContext;
  if (context) mixer.open(context); else if (Context) {
    mixer.open(new Context()); mixer.ac.suspend().catch(() => {});
    for (const type of ['pointerdown', 'pointerup', 'touchend', 'click', 'keydown']) addEventListener(type, start, {capture: true, passive: true});
    document.addEventListener('visibilitychange', () => {
      if (!started) return;
      clearTimeout(gone); mixer.mute(document.hidden);
      if (document.hidden) gone = setTimeout(() => document.hidden && mixer.ac.suspend().catch(() => {}), 150); else mixer.ac.resume().catch(() => {});
    });
  }

  let jumped = -1e9, bumped = -1e9;
  bus.on('sound', ({name, ...options}) => { play(name, options); });
  bus.on('settings', ({key}) => { if (['volume', 'music', 'effects', 'ambience'].includes(key)) mixer.apply(); });
  bus.on('step', s => world.step(s.x, s.y, s.z, {self: true, run: s.run}));
  bus.on('jump', () => { const now = performance.now(); if (now - jumped > 250) { jumped = now; mixer.play('jump', {bus: 'steps', priority: 2}); } });
  bus.on('land', ({impact = 3}) => {
    const p = net.me?.pos, power = Math.min(1.5, .35 + impact / 9);
    if (p) world.step(p.x, p.y, p.z, {self: true, volume: power}); mixer.play('land', {bus: 'steps', volume: power, priority: 2});
  });
  bus.on('bump', ({power = 1}) => { const now = performance.now(); if (power > 2.5 && now - bumped > 700 && !ctx.play?.active) { bumped = now; mixer.play('bump', {bus: 'steps', volume: Math.min(1, power / 7), priority: 1}); } });
  bus.on('mode', ({mode, from}) => { if (mode === 'sit' || from === 'sit' || mode === 'ride' || from === 'ride') mixer.play('sit', {bus: 'steps', priority: 1}); });
  bus.on('say', ({player}) => { if (!player.self) play('say', {x: player.pos.x, y: player.pos.y + 1.6, z: player.pos.z}); });
  const tier = name => { mixer.spatial = name === 'high' || name === 'ultra'; };
  bus.on('quality', q => tier(q.tier === 'auto' ? ctx.gfx?.tier : q.tier));
  bus.on('ready', () => tier(ctx.gfx?.tier));
  bus.on('mission:offer', () => mixer.more());
  bus.on('entered', () => setTimeout(() => mixer.more(), 4000));                     // the campus itself loads first

  function listen() {
    const e = camera.matrixWorld.elements, p = net.me?.pos;
    // Ears are at the player's head and look where the camera looks; a free camera carries them along.
    const near = p && (e[12] - p.x) ** 2 + (e[13] - p.y - 1.6) ** 2 + (e[14] - p.z) ** 2 < 150;
    ear.x = near ? p.x : e[12]; ear.y = near ? p.y + 1.6 : e[13]; ear.z = near ? p.z : e[14];
    ear.rx = e[0]; ear.ry = e[1]; ear.rz = e[2]; ear.fx = -e[8]; ear.fy = -e[9]; ear.fz = -e[10];
  }
  let settled = 0, odd = false; const turns = [0, 0];
  const audio = {
    play, mixer, world, music, vehicles, cost: 0,
    get names() { return [...Object.keys(mixer.index.banks.first.sounds), ...Object.keys(mixer.index.banks.later.sounds), 'win', 'lose']; },
    update(dt, now) {
      if (!mixer.running) return;
      const t = performance.now();
      if (settled < 6 && (settled += dt) >= 6) mixer.more();
      listen(); world.update(dt, now); vehicles.bell(); music.update(dt);
      // Engines and loops glide by themselves; every second frame is enough.
      odd = !odd; turns[0] += dt; turns[1] += dt; if (odd) { vehicles.update(turns[1]); turns[1] = 0; } else { mixer.update(turns[0]); turns[0] = 0; }
      audio.cost += (performance.now() - t - audio.cost) * .02;
    }
  };
  return audio;
}
