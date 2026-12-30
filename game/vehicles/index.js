// Buggies on their timetable, cycles under the players who ride, and single vehicles for missions.
import * as T from 'three';
import {BUGGY_COUNT, passenger, sampleBuggy} from '../../shared/buggy.mjs';
import {readGlb} from '../characters/people.js';
import {hash} from '../characters/looks.js';
import {paint} from './paint.js';

const PAINTS = {buggy: [0xece6d6], gents: [0x15171a, 0x4a1620, 0x123a2e, 0x1b2c52], ladies: [0x7c1f33, 0x1d5c66, 0x5b3a78, 0xb8bcc0]}, clamp = (v, a, b) => Math.min(b, Math.max(a, v)), wrap = a => Math.atan2(Math.sin(a), Math.cos(a));

export async function create(ctx) {
  const [buggy, gents, ladies] = await Promise.all(['buggy', 'cycle-gents', 'cycle-ladies'].map(n => readGlb(`../vehicles/${n}.glb`)));
  const models = {buggy, gents, ladies}, geometry = new Map(), eye = new T.Vector3();
  for (const m of Object.values(models)) for (const [name, p] of Object.entries(m.parts)) geometry.set(p, p.levels.map(index => { const g = new T.BufferGeometry(); for (const [k, a] of Object.entries(p.attributes)) g.setAttribute(k, a); g.setIndex(index); g.boundingSphere = null; g.name = name; return g; }));
  const beam = new T.PlaneGeometry(4.4, 9, 1, 1).rotateX(-Math.PI / 2).translate(0, .05, 6.4), beamLight = paint.beam();

  /** Pivot with the mesh of one part; both levels of detail share a vertex buffer. */
  function node(part, material, parent, at = [0, 0, 0]) {
    const pivot = new T.Group(), levels = geometry.get(part), mesh = new T.Mesh(levels[0], material);
    mesh.position.set(part.box[0], part.box[1], part.box[2]); mesh.scale.setScalar(part.box[3]);
    mesh.castShadow = material.userData.glass !== true; mesh.receiveShadow = true; mesh.userData.levels = levels;
    pivot.position.set(...at); pivot.add(mesh); parent.add(pivot);
    pivot.mesh = mesh;
    return pivot;
  }
  function build(kind, seed = 0) {
    const model = models[kind], P = model.parts, x = model.extras, group = new T.Group(), colour = PAINTS[kind][seed % PAINTS[kind].length], m = paint(colour), meshes = [], N = (p, at, parent = group, mat = m) => { const n = node(p, mat, parent, at); meshes.push(n.mesh); return n; };
    group.rotation.order = 'YXZ';
    const v = {kind, group, material: m, model: x, spin: 0, pedal: 0, steer: 0, speed: 0, brake: 0, lights: null, near: 0};
    if (kind === 'buggy') {
      N(P.body); N(P.glass, undefined, group, paint.glass);
      v.wheels = x.wheels.map(at => { const w = N(P.wheel, at); if (at[0] < 0) w.scale.x = -1; w.rotation.order = 'YXZ'; return w; });
      v.wheel = N(P.steering, P.steering.extras.at); v.wheel.rotation.order = 'XZY'; v.wheel.rotation.x = -x.tilt;
      v.beam = new T.Mesh(beam, beamLight); v.beam.visible = false; v.beam.renderOrder = 3; group.add(v.beam);
    } else {
      N(P.frame); v.rear = N(P.wheel, x.rear); v.crank = N(P.crank, x.crank);
      v.pedals = [1, -1].map(() => N(P.pedal));
      const turn = new T.Group(), axis = new T.Vector3(...x.axis), pivot = new T.Vector3(...x.pivot);
      group.add(turn); v.turn = turn; v.axis = axis; v.pivot = pivot; N(P.fork, undefined, turn); v.front = N(P.wheel, x.front, turn);
    }
    v.pose = (dt, dark) => {
      const lit = v.lights ?? dark;
      v.spin = (v.spin + v.speed * dt / x.radius) % (Math.PI * 2);
      m.own.uLamp.value.set(lit ? 1 : 0, v.brake ? 1 : lit ? .25 : 0, ctx.clock.weather.wet || 0);
      if (v.wheels) {
        v.wheels.forEach((w, i) => { w.rotation.y = i < 2 ? v.steer * (w.scale.x < 0 ? 1 : 1) * -1 : 0; w.rotation.x = v.spin; });
        v.wheel.rotation.z = v.steer * 4.5; v.beam.visible = lit && dark;
      } else {
        v.rear.rotation.x = v.front.rotation.x = v.spin; v.crank.rotation.x = v.pedal;
        v.pedals.forEach((p, i) => { const a = v.pedal + (i ? Math.PI : 0); p.position.set(i ? -x.pedal : x.pedal, x.crank[1] - Math.cos(a) * x.arm, x.crank[2] - Math.sin(a) * x.arm); });
        v.turn.quaternion.setFromAxisAngle(v.axis, -v.steer); v.turn.position.copy(v.pivot).sub(eye.copy(v.pivot).applyQuaternion(v.turn.quaternion));
      }
      const far = group.position.distanceTo(ctx.camera.position) > (kind === 'buggy' ? 32 : 16);
      if (far !== v.far) { v.far = far; for (const q of meshes) q.geometry = q.userData.levels[Math.min(far ? 1 : 0, q.userData.levels.length - 1)]; }
    };
    v.dispose = () => { group.removeFromParent(); m.dispose(); };
    ctx.scene.add(group);
    return v;
  }

  const night = () => { const h = ctx.clock.hour; return h < 6.2 || h > 18.2 || ctx.clock.weather.rain > .5; };
  const fleet = Array.from({length: BUGGY_COUNT}, (_, i) => { const v = build('buggy', i); v.yaw = null; return v; }), riders = new Map(), own = new Set();
  await ctx.gfx?.warm?.(...fleet[0].group.children.flatMap(c => c.isMesh ? [c] : [c.mesh]));

  /** One vehicle for a mission: {group, set({speed, steer, brake, lights, riders}), seat(i, out), remove()}. */
  function make(kind, options = {}) {
    const v = build(kind === 'cycle' ? options.model ?? 'gents' : 'buggy', options.seed ?? own.size), handle = {
      group: v.group, set(values) { for (const k of ['speed', 'steer', 'brake', 'lights']) if (k in values) v[k] = values[k] ?? (k === 'lights' ? null : 0); },
      seat(i, out = {}) { const g = v.group, s = passenger({x: g.position.x, y: g.position.y, z: g.position.z, yaw: g.rotation.y, pitch: -g.rotation.x}, i); return Object.assign(out, s); },
      remove() { own.delete(v); v.dispose(); }};
    own.add(v);
    return handle;
  }

  /** Who drives a timetable buggy: a member of staff, unless a player sits there. */
  function driver(v, i, b) {
    const taken = [...ctx.net.players.values()].find(p => p.mode === 'ride' && p.buggyId === i && p.buggySeat === 0);
    if (taken) taken.steer = v.steer * 4.5 / 1.6;
    if (taken || v.group.position.distanceTo(ctx.camera.position) > 170 || !ctx.chars?.actor || !ctx.chars.encode) { v.driver?.remove(); v.driver = null; return; }
    const s = passenger(b, 0);
    v.driver ??= ctx.chars.actor({kind: 'person', look: ctx.chars.encode({...ctx.chars.decode(ctx.chars.random(900 + i)), body: 'm', build: ['0', '3', '4', '0'][i], top: ctx.chars.looks.some(g => g.id === 'top' && g.options.some(o => o.id === '1')) ? '1' : '0', topcolour: '4', pattern: '0', bottomcolour: '3', hair: '1', beard: ['0', '1', '3', '2'][i]}), ...s, anim: 'drive'});
    v.driver.pos.set(s.x, s.y, s.z); v.driver.yaw = b.yaw; v.driver.steer = v.steer * 4.5 / 1.6; v.driver.pitch = b.pitch;
  }

  return {create: make, debug: {fleet, riders, build}, update(dt) {
    const time = ctx.clock.now() / 1000, dark = night();
    fleet.forEach((v, i) => {
      const b = sampleBuggy(i, time), g = v.group;
      g.position.set(b.x, b.y, b.z); g.rotation.set(-b.pitch, b.yaw, 0);
      const rate = v.yaw === null ? 0 : wrap(b.yaw - v.yaw) / Math.max(dt, .001);
      v.yaw = b.yaw;
      // a left turn has a growing yaw; right is positive for the wheels
      const want = b.speedMps > .4 ? clamp(-Math.atan(rate * 2.4 / b.speedMps), -.55, .55) : 0;
      v.steer += (want - v.steer) * (1 - Math.exp(-dt * 6)); v.brake = b.stopped || b.speedMps < (v.speed || 0) - .01; v.speed = b.speedMps;
      driver(v, i, b); v.pose(dt, dark);
    });
    for (const p of ctx.net.players.values()) {
      if (p.mode === 'ride' && p.buggyId >= 0) { p.pitch = -fleet[p.buggyId]?.group.rotation.x || 0; continue; }
      if (p.mode !== 'cycle') continue;
      let v = riders.get(p.id);
      if (!v) { const n = hash(p.id); riders.set(p.id, v = build(n % 3 ? 'gents' : 'ladies', n >>> 3)); v.yaw = p.yaw; }
      const g = v.group, rate = wrap(p.yaw - v.yaw) / Math.max(dt, .001), s = Math.sin(p.yaw), c = Math.cos(p.yaw), k = 1 - Math.exp(-dt * 7);
      v.yaw = p.yaw; v.speed = p.speed;
      const a = ctx.world.height(p.pos.x + s * .62, p.pos.z + c * .62, p.pos.y + .3) ?? p.pos.y, b = ctx.world.height(p.pos.x - s * .5, p.pos.z - c * .5, p.pos.y + .3) ?? p.pos.y;
      v.pitch = (v.pitch ?? 0) + (clamp(Math.atan2(a - b, 1.12), -.4, .4) - (v.pitch ?? 0)) * k;
      v.tilt = (v.tilt ?? 0) + (clamp(-rate * p.speed * .075, -.38, .38) - (v.tilt ?? 0)) * k;
      v.steer += (clamp(-Math.atan(rate * 1.12 / Math.max(p.speed, 1.5)), -.6, .6) - v.steer) * k;
      v.pedal = (v.pedal + dt * p.speed / 4.6 * Math.PI * 2) % (Math.PI * 2);
      p.pedal = v.pedal; p.tilt = v.tilt; p.pitch = v.pitch; p.steer = v.steer;
      g.position.copy(p.pos); g.rotation.set(-v.pitch, p.yaw, v.tilt); g.visible = !p.self || ctx.cam.showsSelf; v.pose(dt, dark);
    }
    for (const [id, v] of riders) if (ctx.net.players.get(id)?.mode !== 'cycle') { v.dispose(); riders.delete(id); }
    for (const v of own) v.pose(dt, dark);
  }};
}
