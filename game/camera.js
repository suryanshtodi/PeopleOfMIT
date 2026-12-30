// Third person on a spring arm, first person, and a free camera for photos and for the owner.
import * as T from 'three';
import {campus} from '../shared/physics.mjs';

const EYE = 1.62, damp = (a, b, rate, dt) => a + (b - a) * (1 - Math.exp(-rate * dt));
const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));
const ARMS = {walk: [1, .42, 1.5], sit: [.95, .3, .95], cycle: [1.45, .25, 1.55], ride: [2.1, 0, 1.5], drive: [2, 0, 1.6]};   // length, shoulder, height

export function createCamera({bus, input, settings, player, camera}) {
  const world = campus(), look = {x: 0, y: 0, zoom: 0};
  const pivot = new T.Vector3(), want = new T.Vector3(), right = new T.Vector3(), dir = new T.Vector3(), corner = new T.Vector3(), fly = new T.Vector3();
  let yaw = Math.PI, pitch = -.12, arm = 3, fov = settings.values.fov, height = 1.5, side = .42, idle = 0, mode = settings.values.view === 'first' ? 'first' : 'third', back = mode, zoom = 0, started = false, rideYaw = null;

  const rig = {
    /** third, first, photo (free, near the player) or fly (free, anywhere). */
    get mode() { return mode; },
    get yaw() { return yaw; }, get pitch() { return pitch; },
    /** False in first person, where the own body must be hidden. */
    get showsSelf() { return mode !== 'first'; },
    setMode, setLook(y, p = pitch) { yaw = y; pitch = clamp(p, -1.45, 1.3); },
    /** Puts the free camera at a point in the world, looking at another. */
    flyTo(at, target) {
      if (mode !== 'fly') setMode('fly');
      fly.set(at.x, at.y, at.z);
      if (target) { const x = target.x - at.x, y = target.y - at.y, z = target.z - at.z; rig.setLook(Math.atan2(x, z), Math.atan2(y, Math.hypot(x, z))); }
    },
    /** A short knock, 0 to 1. Off with reduced motion. */
    shake(power) { if (!settings.values.reducedMotion) knock = Math.min(1, knock + power); },
    /** Extra degrees of view, for example during a race. */
    kick: 0,
    snap() { started = false; },
    aim, update
  };
  let knock = 0;

  function setMode(next) {
    if (next === mode) return;
    if (mode === 'third' || mode === 'first') back = mode;
    const wasFree = mode === 'photo' || mode === 'fly', isFree = next === 'photo' || next === 'fly';
    mode = next;
    zoom = 0;
    if (isFree && !wasFree) { fly.copy(camera.position); player.holds.add('camera'); }
    if (!isFree) { player.holds.delete('camera'); started = started && !wasFree; settings.set('view', next); }
    bus.emit('camera', {mode});
  }

  function freeMove(dt) {
    const fast = input.sprint ? 4 : 1, speed = (mode === 'fly' ? 22 : 4) * fast;
    const up = (input.held('jump') ? 1 : 0) - (input.held('down') ? 1 : 0);
    want.set(0, 0, 0).addScaledVector(dir, input.move.y).addScaledVector(right, input.move.x);
    want.y += up;
    fly.addScaledVector(want, speed * dt);
    if (mode === 'photo') {
      // Near enough that nobody uses it to look around the campus or inside houses.
      want.subVectors(fly, player.pos);
      if (want.length() > 14) fly.copy(player.pos).addScaledVector(want.normalize(), 14);
      const from = pivot.set(player.pos.x, player.pos.y + EYE, player.pos.z), t = world.raySolid(from.x, from.y, from.z, fly.x, fly.y, fly.z);
      if (t < 1) fly.lerpVectors(from, fly, Math.max(.05, t - .06));
    }
    const ground = world.terrain(fly.x, fly.z);
    if (ground !== null) fly.y = Math.max(fly.y, ground + .25);
    fly.y = Math.min(fly.y, 420);
    zoom = clamp(zoom + look.zoom * 3, -38, 14);
    fov = damp(fov, settings.values.fov + zoom, 10, dt);
    camera.position.copy(fly);
  }

  function follow(dt) {
    const v = settings.values, [length, shoulder, high] = ARMS[player.mode] ?? ARMS.walk;
    const p = player.pos, first = mode === 'first';
    if (look.zoom && !first) settings.set('distance', clamp(v.distance * (look.zoom > 0 ? 1.12 : 1 / 1.12), 1.7, 8));
    const eye = player.mode === 'sit' ? .72 : player.mode === 'ride' ? .78 : player.mode === 'cycle' ? 1.58 : EYE;
    if (!started || Math.abs(p.y - pivot.y) > 6) pivot.y = p.y;
    // Stairs and curbs glide past instead of shaking the picture.
    pivot.set(p.x, player.air ? p.y : damp(pivot.y, p.y, 16, dt), p.z);
    height = started ? damp(height, first ? eye : high, 10, dt) : first ? eye : high;
    side = started ? damp(side, shoulder * v.shoulder, 8, dt) : shoulder * v.shoulder;

    if (first) {
      camera.position.set(p.x + Math.sin(yaw) * .1, pivot.y + height, p.z + Math.cos(yaw) * .1);
      arm = .4;
    } else {
      const y = pivot.y + height, back = v.distance * length;
      // The arm starts inside the body, moves to the shoulder and then back; each part stops at walls.
      const reach = Math.abs(side) < .02 ? 1 : world.raySolid(p.x, y, p.z, p.x + right.x * side * 1.7, y, p.z + right.z * side * 1.7);
      const s = side * clamp(reach * 1.7 - .55, 0, 1), sx = p.x + right.x * s, sz = p.z + right.z * s;
      let open = 1;
      for (let i = 0; i < 5; i++) {
        // Middle and four corners of a small square, so that the near plane never cuts a wall.
        const a = i === 1 || i === 2 ? .17 : i ? -.17 : 0, b = i === 1 || i === 3 ? .13 : i ? -.13 : 0;
        corner.set(sx - dir.x * back + right.x * a, y - dir.y * back + b, sz - dir.z * back + right.z * a);
        open = Math.min(open, world.raySolid(sx, y, sz, corner.x, corner.y, corner.z));
      }
      const room = Math.max(.35, open < 1 ? back * open - .18 : back);
      // In fast when something is in the way, out slowly.
      arm = !started ? room : room < arm ? damp(arm, room, 30, dt) : damp(arm, room, 5, dt);
      if (arm > room + .4) arm = room + .4;
      camera.position.set(sx - dir.x * arm, y - dir.y * arm, sz - dir.z * arm);
      const ground = world.terrain(camera.position.x, camera.position.z);
      if (ground !== null && camera.position.y < ground + .22 && p.y > ground - 1.5) camera.position.y = ground + .22;
    }
    const rush = v.reducedMotion ? 0 : player.mode === 'walk' ? clamp((player.speed - 4.2) / 3, 0, 1) * 7 : player.mode === 'cycle' ? clamp((player.speed - 4) / 5, 0, 1) * 9 : 0;
    fov = started ? damp(fov, v.fov + rush + rig.kick, 6, dt) : v.fov;
    started = true;
  }

  /** Turns the view. Runs before the player moves, because movement is relative to the view. */
  function aim(dt) {
    input.takeLook(look);
    const isFree = mode === 'photo' || mode === 'fly';
    if (!isFree && input.pressed('view')) setMode(mode === 'first' ? 'third' : 'first');
    if (input.pressed('shoulder')) settings.set('shoulder', -settings.values.shoulder);
    if (input.pressed('photo')) setMode(mode === 'photo' ? back : 'photo');
    const k = isFree ? fov / 70 : 1;
    yaw -= look.x * k; pitch = clamp(pitch - look.y * k, isFree ? -1.5 : -1.35, isFree ? 1.5 : 1.15);
    idle = look.x || look.y ? 0 : idle + dt;
    // Vehicles, touch and gamepad: come round behind the player when nobody steers the view.
    const wheels = player.mode === 'cycle' || player.mode === 'drive', easy = input.device !== 'keyboard' && player.mode === 'walk';
    if (!isFree && settings.values.follow && (wheels || easy) && idle > (wheels ? .9 : .5) && player.speed > 1 && !input.dragging) {
      const off = Math.atan2(Math.sin(player.yaw - yaw), Math.cos(player.yaw - yaw));
      if (wheels || Math.abs(off) < 2.3) yaw += off * (1 - Math.exp(-dt * (wheels ? 1.7 : .55 * Math.abs(Math.sin(off)))));
    }
    // On a buggy the view turns with the vehicle, and looking around is relative to it.
    if (player.mode === 'ride' && !isFree) {
      if (rideYaw === null) yaw = player.state.yaw; else yaw += Math.atan2(Math.sin(player.state.yaw - rideYaw), Math.cos(player.state.yaw - rideYaw));
      rideYaw = player.state.yaw;
    } else rideYaw = null;
    yaw = Math.atan2(Math.sin(yaw), Math.cos(yaw));
    if (!isFree) player.heading = yaw;
    dir.set(Math.sin(yaw) * Math.cos(pitch), Math.sin(pitch), Math.cos(yaw) * Math.cos(pitch));
    right.set(-Math.cos(yaw), 0, Math.sin(yaw));
  }
  /** Places the camera once the player stands where this frame shows him. */
  function update(dt, now) {
    if (mode === 'photo' || mode === 'fly') freeMove(dt); else follow(dt);
    if (knock > .001) {
      knock *= Math.exp(-dt * 7);
      camera.position.y += Math.sin(now * .06) * knock * .07;
      camera.position.addScaledVector(right, Math.sin(now * .047) * knock * .05);
    }
    camera.up.set(0, 1, 0);
    camera.lookAt(camera.position.x + dir.x, camera.position.y + dir.y, camera.position.z + dir.z);
    if (Math.abs(camera.fov - fov) > .01) { camera.fov = fov; camera.updateProjectionMatrix(); }
  }
  bus.on('land', ({impact}) => impact > 6 && rig.shake((impact - 6) / 14));
  bus.on('teleport', ({distance}) => { if (distance > 3.5) { started = false; if (mode === 'third' || mode === 'first') yaw = player.state.yaw; } });
  return rig;
}
