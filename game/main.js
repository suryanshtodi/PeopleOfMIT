// Boots the game, builds ctx and runs the frame loop. Every subsystem is optional: a missing or broken one is replaced by its stand-in.
import * as T from 'three';
import {campus} from '../shared/physics.mjs';
import {spots, shops} from '../shared/seats.mjs';
import * as places from '../shared/places.mjs';
import {createBus} from './bus.js';
import {createSettings} from './settings.js';
import {createGuard} from './guard.js';
import {createInput} from './input.js';
import {createClock} from './clock.js';
import {createNet} from './net.js';
import {createPlayer} from './player.js';
import {createCamera} from './camera.js';
import {createInteract} from './interact.js';

const REAL = {ui: './ui/index.js', gfx: './render/index.js', chars: './characters/index.js', vehicles: './vehicles/index.js', play: './play/index.js', audio: './audio/index.js'};
const WHAT = {ui: 'Interface', gfx: 'Building the campus', chars: 'Calling the students', vehicles: 'Starting the buggies', play: 'Setting up missions', audio: 'Tuning the sound'};
const query = new URLSearchParams(location.search), boot = document.getElementById('boot'), bar = document.getElementById('boot-bar'), note = document.getElementById('boot-text');
const local = ['localhost', '127.0.0.1'].includes(location.hostname);

const bus = createBus();
let shown = 0;
bus.on('load', ({fraction, text}) => {
  shown = Math.max(shown, fraction);
  if (bar) bar.style.transform = `scaleX(${shown})`;
  if (note && text) note.textContent = text;
});
const paint = () => new Promise(resolve => { const t = setTimeout(resolve, 60); requestAnimationFrame(() => { clearTimeout(t); setTimeout(resolve); }); });
const progress = async (fraction, text) => { bus.emit('load', {fraction, text}); await paint(); };

// All parts are requested at once and created in order.
const modules = Object.fromEntries(Object.entries(REAL).filter(([name]) => query.get(name) !== 'stub').map(([name, path]) => [name, import(path)]));
for (const module of Object.values(modules)) module.catch(() => {});          // load() reports it
async function load(name, ctx) {
  if (modules[name]) try {
    return await (await modules[name]).create(ctx);
  } catch (error) { console.warn('Stand-in used for ' + name + ': ' + error.message); if (!/fetch|import|load/i.test(error.message)) console.error(error); }
  return (await import(`./stubs/${name}.js`)).create(ctx);
}

async function start() {
  await progress(.04, 'Waking up the campus');
  const canvas = document.getElementById('view'), settings = createSettings(bus), clock = createClock();
  const guard = createGuard({bus, settings, canvas});
  let renderer;
  try { renderer = new T.WebGLRenderer({canvas, antialias: query.get('gfx') === 'stub', powerPreference: 'high-performance'}); } catch { throw Error('This browser cannot show 3D graphics. Try another browser or turn on hardware acceleration.'); }
  renderer.setPixelRatio(Math.min(devicePixelRatio, 1.5));
  const scene = new T.Scene(), camera = new T.PerspectiveCamera(settings.values.fov, 1, .12, 6000);
  const world = Object.assign(Object.create(campus()), {spots, shops, places});
  await progress(.12, 'Measuring the ground');
  const input = createInput({bus, settings, canvas}), net = createNet({bus, clock}), player = createPlayer({bus, net, input, settings, clock});
  const cam = createCamera({bus, input, settings, player, camera}), interact = createInteract({bus, net, input, player, clock});
  const ctx = {T, scene, camera, renderer, canvas, bus, net, input, settings, clock, player, world, cam, interact, guard, query, stats: {fps: 0, frame: 0}, gfx: null, chars: null, vehicles: null, ui: null, play: null, audio: null};
  if (local || query.has('debug')) window.game = ctx;
  if (query.has('hour')) clock.setOverride({hour: Number(query.get('hour'))});
  const sky = {clear: {rain: 0, wet: 0, cloud: .2, thunder: 0}, cloudy: {rain: 0, wet: 0, cloud: .8, thunder: 0}, wet: {rain: 0, wet: .9, cloud: .6, thunder: 0}, rain: {rain: .7, wet: 1, cloud: .9, thunder: 0}, storm: {rain: 1, wet: 1, cloud: 1, wind: 1, thunder: 1}}[query.get('weather')];
  if (sky) clock.setOverride(sky);

  function resize() {
    const w = innerWidth, h = innerHeight;
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    if (ctx.gfx?.resize) ctx.gfx.resize(w, h); else renderer.setSize(w, h, false);
  }
  addEventListener('resize', resize);
  resize();
  const names = Object.keys(REAL);
  for (const [i, name] of names.entries()) {
    await progress(.16 + i / names.length * .7, WHAT[name]);
    ctx[name] = await load(name, ctx);
  }
  resize();

  // One failing subsystem must not freeze the others.
  const broken = new Set(), run = (name, part, dt, now) => {
    try { part.update(dt, now); } catch (error) { if (!broken.has(name)) { broken.add(name); console.error('Update of ' + name, error); } }
  };
  let last = performance.now(), slow = 16.7;
  const was = {x: 0, z: 0, hour: clock.hour};
  function frame(now) {
    requestAnimationFrame(frame);
    const real = Math.max(0, now - last), dt = Math.min(.1, real / 1000);
    last = now;
    slow += (real - slow) * .05;
    ctx.stats.fps = Math.round(1000 / Math.max(slow, 1)); ctx.stats.frame = slow;
    clock.update();
    input.update(dt);
    cam.aim(dt);
    run('player', player, dt, now);
    run('net', net, dt, now);
    run('camera', net.me ? cam : title, dt, now);
    run('interact', interact, dt, now);
    // After a jump in space or time sky and brightness must not fade over from the old ones.
    const p = player.pos, gap = Math.abs(clock.hour - was.hour);
    if (Math.hypot(p.x - was.x, p.z - was.z) > 25 || Math.min(gap, 24 - gap) > .75) ctx.gfx.snap?.();
    was.x = p.x; was.z = p.z; was.hour = clock.hour;
    for (const name of ['vehicles', 'chars', 'play', 'ui', 'audio', 'gfx']) run(name, ctx[name], dt, now);
    input.endFrame();
    if (ctx.gfx.render) ctx.gfx.render(dt, now); else renderer.render(scene, camera);
  }
  // Before anybody signed in: a slow turn around the plaza. The interface may replace it through ctx.title.
  const title = {update(dt, now) {
    if (ctx.title) return ctx.title.update(dt, now);
    const a = now / 26000 + 2.4, r = 44;
    camera.position.set(Math.sin(a) * r, 15 + Math.sin(a * 1.7) * 3, Math.cos(a) * r);
    camera.lookAt(0, 3, 0);
  }};
  requestAnimationFrame(frame);

  // Shaders that the first real frames need are finished behind the loading screen, not while somebody walks.
  await progress(.97, 'Opening the gates');
  await ctx.gfx.smooth?.(4000);
  bus.emit('load', {fraction: 1, text: 'Ready'});
  bus.emit('ready', ctx);
  boot?.classList.add('done');
  setTimeout(() => boot?.remove(), 700);

  async function enter() {
    const access = net.access();
    if (access.kind === 'demo') await net.join({demo: access.demo}); else if (ctx.ui.signIn) await ctx.ui.signIn(net);
    cam.snap();
    const at = query.get('at');
    if (at && access.kind === 'demo') {
      const [x, z] = at.split(',').map(Number);
      await net.tools.visit(Number.isFinite(x) && Number.isFinite(z) ? {x, z} : at).catch(error => bus.emit('toast', {text: error.message, kind: 'error'}));
    }
    if (query.has('look')) { const [yaw, pitch] = query.get('look').split(',').map(v => Number(v) * Math.PI / 180); setTimeout(() => cam.setLook(yaw, pitch || 0), 300); }
    bus.emit('entered', {});
  }
  bus.on('net', ({status, reason}) => {
    if (status !== 'ended') return;
    bus.emit('toast', {text: reason, kind: 'error'});
    net.players.clear();
    net.me = null;
    if (net.access().kind !== 'demo') enter().catch(fail);
  });
  await enter();
}
function fail(error) {
  console.error(error);
  if (boot && boot.isConnected) { boot.classList.add('failed'); note.textContent = error.message; } else bus.emit('toast', {text: error.message, kind: 'error'});
}
start().catch(fail);
