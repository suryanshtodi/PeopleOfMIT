// Temple Run to the 8 AM. Always at full speed; clean running builds up flow, and flow is speed.
// Near misses and jumped puddles feed it, wet shoes and people in the way eat it.
import {BUGGY_COUNT, sampleBuggy} from '../../shared/buggy.mjs';
import {CORAL, GOLD, clamp, dice, ease, exact, lerp} from './kit.js';
import {way} from './ways.js';

const LIMIT = {ab3: 110, ab1: 142}, NAME = {ab3: 'AB3', ab1: 'AB1'};
const SLOW = .74;                                    // share of full speed without any flow

export async function create(run) {
  const {kit, ctx, variant} = run, {player, clock, cam, input} = ctx, goal = run.goals.at(-1), limit = LIMIT[variant];
  const target = {x: goal.x, y: kit.floor(goal.x, goal.z), z: goal.z}, from = {x: player.state.x, y: player.state.y, z: player.state.z};
  const main = way(from, target), detour = way(from, target, {avoid: (road, n) => road.c === 'path' && n.x > 120 ? 6 : 1});
  const rnd = dice(Math.floor(clock.now() / 864e5) * 13 + variant.charCodeAt(2));
  run.sky({wet: .95, cloud: .55, rain: 0});
  run.hour(t => 8 - (limit - t) / 3600);

  // --- puddles: more of them on the muddy forest track, none where the start and the goal are
  const wet = [];
  function pour(line, gap, small) {
    for (let s = 16; s < line.length - 30; s += rnd.between(gap * .6, gap * 1.4)) {
      const c = line.at(s), slim = small || c.x > 130 && c.z > -5, p = line.at(s, rnd.between(-1.3, 1.3) * (slim ? .35 : 1)), r = rnd.between(slim ? .75 : 1, slim ? 1.2 : 1.9);
      if (!wet.some(q => Math.hypot(q.x - p.x, q.z - p.z) < q.r + r + 5) && kit.world.clear(p.x, p.z, kit.floor(p.x, p.z))) wet.push({x: p.x, z: p.z, r, state: 0});
    }
  }
  pour(main, 21, false);
  pour(detour, 13, true);
  const water = kit.puddles(wet);

  // --- people on the way: strollers in both directions, pairs that block the path, one of them on the phone
  const people = [];
  const walker = (s, side, pace, dir, more = {}) => {
    const p = main.at(s, side), a = kit.actor({x: p.x, z: p.z, yaw: p.yaw + (dir < 0 ? Math.PI : 0), ...more});
    if (more.anim) a.play(more.anim);
    people.push({a, s, side, pace, dir, r: .62, passed: false, off: 0});
  };
  const wide = s => { const p = main.at(s); return p.x > 130 && p.z > -5 ? .75 : 2; };        // the forest path is narrow
  for (let s = 34; s < main.length - 25 && people.length < 21; s += rnd.between(26, 50)) {
    const w = wide(s), side = rnd.between(-w, w), dir = rnd.chance(.42) ? -1 : 1, pace = rnd.between(.9, 1.5);
    walker(s, side, pace, dir, rnd.chance(.3) ? {anim: 'phone'} : {});
    if (rnd.chance(.36)) walker(s + .3, side + (side > 0 ? -1.05 : 1.05), pace, dir);
  }
  // --- a dog asleep in the middle of the path
  const spot = main.at(main.length * .16 + 6, .15), dog = kit.actor({kind: 'dog', x: spot.x, z: spot.z, yaw: spot.yaw + 1.4, anim: 'sleep'});
  dog.play('sleep');
  const sleeper = {a: dog, awake: 0, passed: false};

  const guide = kit.guide(main), beacon = kit.beacon(GOLD, 3.2, 40).at(target.x, target.y, target.z);
  run.waypoint(target, NAME[variant]);
  cam.setLook(main.at(6).yaw, -.14);
  const best = run.ghosts.get('temple-run.' + variant), ghost = best?.length > 3 ? kit.ghost(best) : null, trace = [];

  let flow = .3, stumble = 0, soaked = 0, streak = 0, along = 0, line = main, lost = 0, air = 0, warned = false, misses = 0, jumped = 0, hits = 0, traceAt = 0, honk = 0, left = main.length;
  player.haste = true;
  run.hud({objective: 'Get to ' + NAME[variant] + ' before 8:00', time: limit, timer: 'down', detail: Math.round(left) + ' m to go', meters: [{id: 'flow', label: 'Flow', value: flow, warn: false}]});

  const good = (gain, text) => { flow = Math.min(1, flow + gain); streak++; if (text) run.flash(streak > 2 ? text + '  x' + streak : text, 'good'); };
  function trip(text, cost = .5, time = .5) {
    if (stumble > 0) return;
    stumble = time; flow = Math.max(0, flow - cost); streak = 0; hits++;
    cam.shake(.7);
    run.sound('bump', player.pos);
    run.flash(text, 'bad');
  }

  return {
    get flow() { return flow; }, main, detour, wet, people,
    update(dt, t, going) {
      const p = player.pos;
      beacon.update(dt);
      for (const w of people) {
        w.s += w.pace * w.dir * dt;
        if (w.s < 2 || w.s > main.length - 8) w.dir *= -1;
        w.off *= Math.exp(-dt * .8);
        const q = main.at(w.s, w.side + w.off);
        if (kit.distance(q) > 90) { w.a.pos.x = q.x; w.a.pos.z = q.z; w.a.pos.y = kit.world.terrain(q.x, q.z) ?? w.a.pos.y; w.a.yaw = q.yaw + (w.dir < 0 ? Math.PI : 0); w.a.speed = w.pace; continue; }
        kit.walk(w.a, q.x, q.z, dt);
      }
      if (!going) { guide.update(dt); return; }

      // The way there: the guide follows whoever takes another road.
      const here = line.project(p.x, p.z, along);
      along = here.s; left = line.length - along + here.d;
      lost = here.d > 9 ? lost + dt : 0;
      if (lost > 1.2) { lost = 0; line = way({x: p.x, y: p.y, z: p.z}, target); along = 0; guide.line(line); }
      guide.update(dt);
      ghost?.update(t);
      if (t >= traceAt) { traceAt += .1; if (trace.length < 2200) trace.push([+t.toFixed(2), +p.x.toFixed(2), +p.y.toFixed(2), +p.z.toFixed(2)]); }

      // Flow: rises slowly while running, stands still in the air.
      const running = player.speed > 6;
      if (running && !player.air && soaked <= 0) flow += clamp(.62 - flow, -.3, .3) * dt * .07;       // clean running carries to .6, the rest takes tricks
      if (!running) flow = Math.max(0, flow - dt * .12);
      stumble = Math.max(0, stumble - dt); soaked = Math.max(0, soaked - dt);
      air = player.air ? air + dt : 0;

      for (const w of wet) {
        const d = Math.hypot(w.x - p.x, w.z - p.z);
        if (d < w.r * .92 && !player.air) {
          if (w.state !== 1) { flow = Math.max(0, flow - .16); streak = 0; run.sound('splash', p); if (soaked <= 0) run.flash('Splash!', 'bad'); }
          w.state = 1; soaked = .35;
        } else if (d < w.r && player.air && w.state === 0) w.state = 2;
        else if (d > w.r + .4 && w.state) { if (w.state === 2) { jumped++; good(.11, 'Dry shoes'); run.sound('near', p); } w.state = 0; }
      }
      for (const w of people) {
        const d = Math.hypot(w.a.pos.x - p.x, w.a.pos.z - p.z);
        if (d < w.r && Math.abs(w.a.pos.y - p.y) < 1.4) { w.passed = true; w.off += (w.side + w.off >= here.side ? 1 : -1) * .9; w.a.play('stumble'); setTimeout(() => w.a.play(w.pace ? 'walk' : 'idle'), 900); trip('Sorry!'); }
        else if (d < 1.55 && running) w.close = true;
        else if (d > 2.2 && w.close) { w.close = false; if (!w.passed && stumble <= 0) { misses++; good(.1, 'Close!'); run.sound('near', p); } w.passed = false; }
      }
      {
        const d = Math.hypot(dog.pos.x - p.x, dog.pos.z - p.z);
        if (!sleeper.awake && d < .75 && !player.air) { sleeper.awake = 1; dog.play('stand'); run.sound('bark', dog.pos); trip('You woke the dog', .4, .6); }
        else if (!sleeper.awake && d < 1 && player.air) sleeper.close = true;
        else if (!sleeper.awake && d > 2 && sleeper.close) { sleeper.close = false; good(.2, 'Let sleeping dogs lie'); }
        if (sleeper.awake && sleeper.awake < 7) { sleeper.awake += dt; if (d > 1.6) kit.goTo(dog, p.x, p.z, 5.5, dt); else kit.walk(dog, dog.pos.x, dog.pos.z, dt); if (sleeper.awake % 1.6 < dt) run.sound('bark', dog.pos, .8); } else if (sleeper.awake) kit.walk(dog, dog.pos.x, dog.pos.z, dt);
      }
      honk -= dt;
      for (let i = 0; i < BUGGY_COUNT; i++) {
        const b = sampleBuggy(i, clock.now() / 1000), dx = p.x - b.x, dz = p.z - b.z;
        if (dx * dx + dz * dz > 400 || Math.abs(b.y - p.y) > 3) continue;
        const f = dx * Math.sin(b.yaw) + dz * Math.cos(b.yaw), side = dx * Math.cos(b.yaw) - dz * Math.sin(b.yaw);
        if (Math.abs(f) < 2 && Math.abs(side) < .95) trip('Look out, a buggy!', .7, .8);
        else if (f > 0 && f < 16 && Math.abs(side) < 1.4 && b.speedMps > 3 && honk < 0) { honk = 3; run.sound('horn', b); }
      }

      const pace = stumble > 0 ? .34 : lerp(SLOW, 1, flow) * (soaked > 0 ? .62 : 1);
      player.pace += (pace - player.pace) * ease(pace < player.pace ? 14 : 3.5, dt);
      cam.kick += ((running ? flow * 9 : 0) - cam.kick) * ease(3, dt);
      if (!warned && limit - t < 15) { warned = true; run.sound('bell'); run.flash('First bell!', 'info'); beacon.colour(CORAL); }
      run.hud({detail: Math.max(0, Math.round(left)) + ' m to go' + (streak > 2 ? '   x' + streak : ''), meters: [{id: 'flow', label: 'Flow', value: Math.round(flow * 50) / 50, warn: flow < .15}]});

      const lines = [{label: 'Arrived', value: '7:' + String(59 - Math.floor((limit - t) / 60)).padStart(2, '0') + ':' + String(Math.floor(59.99 - (limit - t) % 60)).padStart(2, '0') + ' AM'}, {label: 'Near misses', value: misses}, {label: 'Dry jumps', value: jumped}, {label: 'Collisions', value: hits}];
      if (Math.hypot(goal.x - p.x, goal.z - p.z) < goal.r - .4) {
        const old = best ? best.at(-1)[0] : 0;
        trace.push([+t.toFixed(2), p.x, p.y, p.z]);
        run.finish({win: true, time: t, title: 'PRESENT', lines: [{label: 'Time', value: exact(t) + (old ? ` (${t < old ? '-' : '+'}${Math.abs(t - old).toFixed(1)} s)` : '')}, ...lines], keepGhost: trace});
      } else if (t >= limit) { run.sound('bell'); run.finish({win: false, title: 'ABSENT', lines: [{label: 'Still to go', value: Math.round(left) + ' m'}, ...lines.slice(1)]}); }
    },
    done() { player.haste = false; player.pace = .55; },
    remove() { guide.remove(); beacon.remove(); water.remove(); ghost?.remove(); dog.remove(); for (const w of people) w.a.remove(); }
  };
}
