// The local player: runs the shared simulation at once, sends the same ticks to the server and
// folds its answer back in without a visible jump.
import * as T from 'three';
import {campus} from '../shared/physics.mjs';
import {F_JUMP, MODES, TICK, active, copyState, driveCode, newState, quantise, replay, step} from '../shared/movement-core.mjs';
import {passenger, sampleBuggy} from '../shared/buggy.mjs';
import {areaName, nearestPlace} from '../shared/places.mjs';

const BUFFER = 7, MAX_TICKS = 12;                    // jump pressed up to 7 ticks before landing still counts

export function createPlayer({bus, net, input, settings, clock}) {
  const world = campus(), s = newState(0, .6, 0), prev = newState(0, .6, 0), check = newState();
  let pedal = 0, pedalAt = 0;
  const pending = [], runs = [], peers = [], error = new T.Vector3();
  let time = 0, transfer = -1, jump = 0, lastDir = -1, urgent = false, stride = 0, foot = 0, checkArea = 0, place = null, winded = false, hold = 0, shownYaw = 0, speed = 0;

  const player = {
    /** Feet position for this frame (Vector3), heading and horizontal speed. */
    pos: new T.Vector3(0, .6, 0), yaw: 0, speed: 0, vy: 0, air: false, mode: 'walk', spot: '',
    /** 1 fresh, 0 out of breath. Only this client counts it. */
    stamina: 1, sprinting: false, place: null, area: '',
    /** World direction the camera looks along; movement is relative to it. The camera sets it. */
    heading: Math.PI,
    /** A subsystem that needs the body to stand still (menu, cut scene) adds its name here. */
    holds: new Set(),
    /** Extra limit on speed, for example while carrying something: 0 to 1. */
    pace: 1,
    /** A mission may steer the body: a function returning {x, z, sprint} in world axes, length at most 1, or null for the player's own input. */
    guide: null,
    /** Always at full speed and never out of breath: the player is late. */
    haste: false,
    /** The mission run as the server sees it: {id, variant, at, step, done} or null. */
    run: null,
    state: s, error,
    get asleep() { return (net.me?.info.effect?.napEnd ?? 0) > clock.now(); },
    act: action => { hold = 30; return net.act(action); },
    sit: id => player.act('sit' + (id ? ':' + id : '')),
    stand: () => player.act('stand'),
    mount: id => player.act('mount:' + id),
    dismount: () => player.act('dismount'),
    board: buggy => player.act('board:' + buggy),
    alight: () => player.act('alight'),
    /** Free ride to a buggy stop. */
    goToStop: id => player.act('stop:' + id),
    emote: index => net.emote(index),
    distanceTo: p => Math.hypot(p.x - player.pos.x, p.z - player.pos.z),
    update
  };

  net.onSelf = (row, full) => {
    player.run = row.run ?? null;
    while (pending.length && pending[0].seq <= row.seq) pending.shift();
    if (row.transfer !== transfer || !net.me || net.status !== 'online') {
      // Teleport, seat, vehicle or a new room: take it as it is.
      const moved = Math.hypot(row.x - s.x, row.z - s.z) + Math.abs(row.y - s.y);
      transfer = row.transfer;
      pending.length = runs.length = 0;
      const mode = player.mode;
      copyState(row, s); copyState(row, prev);
      error.set(0, 0, 0);
      if (moved < 3.5 && (mode === 'sit' || row.mode === 'sit' || mode === 'ride' || row.mode === 'ride')) error.copy(player.pos).sub(s);
      shownYaw = moved > 3.5 ? s.yaw : shownYaw;
      setMode(row);
      if (moved > 3.5 || full) bus.emit('teleport', {pos: s, distance: moved});
      return;
    }
    setMode(row);
    if (s.mode === 'sit' || s.mode === 'ride') { copyState(row, s); return; }
    copyState(row, check);
    collectPeers();
    for (const p of pending) replay(check, p.runs, Infinity, world, peers);
    replay(check, runs, Infinity, world, peers);
    const dx = s.x - check.x, dy = s.y - check.y, dz = s.z - check.z, off = Math.abs(dx) + Math.abs(dy) + Math.abs(dz);
    player.drift = off;
    if (off < .002) return;
    copyState(check, s);
    prev.x -= dx; prev.y -= dy; prev.z -= dz;
    if (off > 4) error.set(0, 0, 0); else error.x += dx, error.y += dy, error.z += dz;
  };
  function setMode(row) {
    s.mode = row.mode;
    player.spot = row.spot; player.buggyId = row.buggyId; player.buggySeat = row.buggySeat;
    if (row.mode === player.mode) return;
    const from = player.mode;
    player.mode = row.mode;
    bus.emit('mode', {mode: row.mode, from});
  }
  function collectPeers() {
    peers.length = 0;
    for (const p of net.players.values()) if (!p.self && p.mode !== 'sit' && p.mode !== 'ride' && Math.abs(p.pos.x - s.x) < 14 && Math.abs(p.pos.z - s.z) < 14) peers.push(p.pos);
  }

  /** The direction and flags for the coming ticks. */
  function wish() {
    if (player.holds.size || player.asleep || hold > 0 || !net.ready()) return [-1, 0];
    const led = player.guide?.();
    if (led) { player.sprinting = !!led.sprint; return quantise(led.x * player.pace, led.z * player.pace, led.sprint, false, true); }
    const {x, y} = input.move, k = player.pace;
    if (s.mode === 'drive') {
      // A key is all or nothing, a foot is not: the longer S is held, the harder the brake. Space brakes at once.
      const now = performance.now(), rolling = s.vx * Math.sin(s.yaw) + s.vz * Math.cos(s.yaw) > .3, sec = Math.min(.1, (now - pedalAt) / 1000), foot = input.device === 'gamepad' && input.sprint && !y ? 1 : y;
      pedalAt = now;
      pedal = foot * pedal <= 0 ? foot * (foot < 0 && rolling ? .3 : .55) : foot > 0 ? Math.min(foot, pedal + sec * 1.5) : Math.max(foot, pedal - sec * (rolling ? .85 : 3));
      const push = input.held('jump') ? rolling ? -1 : 0 : pedal;
      return x || push ? [driveCode(x * Math.abs(x) ** .4, push), 0] : [-1, 0];
    }
    const fx = Math.sin(player.heading), fz = Math.cos(player.heading);
    const moving = x || y;
    // Full speed costs breath on foot; it comes back while walking.
    const wants = (input.sprint || player.haste) && moving && Math.hypot(x, y) > .6;
    player.sprinting = wants && (!winded || player.haste);
    return quantise((fx * y - fz * x) * k, (fz * y + fx * x) * k, player.sprinting, false, k < 1);
  }

  function tick(dir, flags) {
    const grounded = !s.air || s.grace > 0;
    if (jump > 0 && grounded && MODES[s.mode]?.jump) { flags |= F_JUMP; jump = 0; urgent = true; bus.emit('jump', {}); }
    const last = runs.at(-1);
    if (last && last[1] === dir && last[2] === flags && !(flags & F_JUMP) && last[0] < 250) last[0]++; else runs.push([1, dir, flags]);
    copyState(s, prev);
    const impact = step(s, dir, flags, world, peers);
    if (impact > 2.5) bus.emit('land', {impact, self: true});
    if (impact < -.4) bus.emit('bump', {power: -impact});
    if (impact) { urgent = impact > 0 || impact < -2; stride = 0; }
    if (jump > 0) jump--;
    if (!s.air && s.mode === 'walk') {
      const v = Math.hypot(s.x - prev.x, s.z - prev.z);
      stride += v;
      const length = .62 + v / TICK * .085;
      if (stride > length) { stride -= length; foot ^= 1; bus.emit('step', {foot, run: v / TICK > 5, x: s.x, y: s.y, z: s.z, self: true}); }
    }
  }

  function update(dt) {
    const now = clock.now();
    if (input.pressed('jump')) {
      if (player.mode === 'sit') player.stand(); else jump = BUFFER;
    }
    if (player.mode === 'sit' && (input.move.x || input.move.y) && !net.acting && Math.hypot(input.move.x, input.move.y) > .5) player.stand();
    if (hold > 0 && !net.acting) hold = 0;

    if (s.mode === 'ride') {
      const seat = passenger(sampleBuggy(player.buggyId, now / 1000), player.buggySeat);
      Object.assign(s, {x: seat.x, y: seat.y, z: seat.z, yaw: seat.yaw});
      copyState(s, prev);
      time = 0;
    } else if (s.mode === 'sit' || !net.ready()) time = 0; else {
      const [dir, flags] = wish();
      if ((dir < 0) !== (lastDir < 0)) urgent = true;
      lastDir = dir;
      time += Math.min(dt, .25);
      collectPeers();
      let n = 0;
      while (time >= TICK) {
        time -= TICK;
        if (n++ > MAX_TICKS) { time = 0; break; }
        if (hold > 0) hold--;
        if (dir >= 0 || jump > 0 || active(s) || crowded()) tick(dir, flags); else { copyState(s, prev); time = 0; break; }
      }
    }
    send();

    // Between two ticks, plus whatever is left of a correction.
    const k = Math.min(1, time / TICK), still = 1 - Math.exp(-dt * (error.lengthSq() > .25 ? 7 : 12));
    error.multiplyScalar(1 - still);
    player.pos.set(prev.x + (s.x - prev.x) * k + error.x, prev.y + (s.y - prev.y) * k + error.y, prev.z + (s.z - prev.z) * k + error.z);
    const flat = s.mode === 'ride' ? sampleBuggy(player.buggyId, now / 1000).speedMps : Math.hypot(s.vx, s.vz);
    speed += (flat - speed) * (1 - Math.exp(-dt * 18));
    shownYaw += Math.atan2(Math.sin(s.yaw - shownYaw), Math.cos(s.yaw - shownYaw)) * (1 - Math.exp(-dt * (s.mode === 'cycle' ? 25 : s.mode === 'drive' ? 40 : 14)));
    Object.assign(player, {yaw: shownYaw, speed, vy: s.vy, air: s.air, steer: s.steer});
    breathe(dt);
    const me = net.me;
    if (me) {
      me.pos.copy(player.pos);
      Object.assign(me, {yaw: shownYaw, speed, vy: s.vy, air: s.air, steer: s.steer, mode: player.mode, spot: player.spot, buggyId: player.buggyId ?? -1, buggySeat: player.buggySeat ?? -1});
    }
    if ((checkArea -= dt) < 0) {
      checkArea = .4;
      place = nearestPlace(s.x, s.z);
      const area = areaName(s.x, s.z);
      if (area !== player.area) { player.area = area; player.place = place; bus.emit('area', {place, name: area}); }
    }
  }
  /** Standing inside somebody pushes both apart, also without input. */
  const crowded = () => peers.some(p => Math.abs(p.y - s.y) < 1.4 && Math.hypot(p.x - s.x, p.z - s.z) < .68);

  function breathe(dt) {
    const running = player.sprinting && !player.haste && s.mode === 'walk' && speed > 5;
    player.stamina = Math.min(1, Math.max(0, player.stamina + (running ? -dt / 16 : dt / (speed > 1 ? 9 : 5))));
    if (player.stamina <= 0) winded = true;
    if (winded && player.stamina > .25) winded = false;
    if (s.mode === 'cycle') winded = false;
  }

  function send() {
    const now = urgent || net.urgent;
    if (!runs.length && !net.urgent || !net.due(now)) {
      // Offline for a moment: do not store minutes of walking.
      if (runs.length > 60) runs.length = 0;
      return;
    }
    const batch = runs.splice(0, runs.length), seq = net.send(batch);
    pending.push({seq, runs: batch});
    if (pending.length > 40) pending.shift();
    urgent = false;
  }
  return player;
}
