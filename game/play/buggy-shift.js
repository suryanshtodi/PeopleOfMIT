// Buggy Shift. A real shift at the wheel: students wave at the kerb, each wants to go somewhere, the clock runs.
// Every delivery buys time. How gently they were driven decides what they pay.
import {lanes} from '../../shared/drive.mjs';
import {BUGGY_COUNT, sampleBuggy} from '../../shared/buggy.mjs';
import {CORAL, GOLD, SKY, clamp, dice, ease, lerp, wrap} from './kit.js';
import {drive} from './ways.js';

const PLACES = [['Block 7', 57, 192], ['Apoorva Mess', 129, 174], ['Block 14', 201, 171], ['Block 15', 303, 229], ['Block 17', 325, 295], ['Food Court 2', 363, 181], ['Block 16', 326, 126], ['Block 19', 395, 180], ['TechShop', 61, 246], ['Sports Park', 26, 300],
  ['Block 21', -2, 239], ['Block 22', -32, 103], ['Student Plaza', -30, 26], ['Gate 2', -6, -45], ['Block 3', -22, -119], ['Block 1', -55, -262], ['Chemical Block', -81, -327], ['AB1', -74, -659], ['AB2', 13, -582], ['NLH', 13, -515], ['Library', 26, -453], ['AB3', -20, -399], ['Block 5', 20, 60]];
const SEATS = 5, STOP = 6.6, START = 110, WAITING = 3;
const NAMES = ['Aarav', 'Diya', 'Kabir', 'Meera', 'Rohan', 'Ananya', 'Ishaan', 'Tara', 'Nikhil', 'Sana', 'Dev', 'Zoya'];
const road = r => r.c === 'path' ? 9 : r.c === 'track' ? 5 : 1;

export async function create(run) {
  const {kit, ctx} = run, {player, clock, cam, input, bus} = ctx, rnd = dice(Math.floor(clock.now() / 1000));
  run.sky({cloud: .3, wet: 0});
  run.hour(t => 17.15 + t / 420);
  ctx.interact.only = () => false;

  // --- places on the lane, with room to stand on the kerb
  const places = PLACES.map(([name, x, z]) => {
    let at = 0, best = Infinity;
    lanes.forEach(([e, n], i) => { const d = Math.hypot(e - x, -n - z); if (d < best) { best = d; at = i; } });
    const [e, n] = lanes[at], [e2, n2] = lanes[(at + 3) % lanes.length], yaw = Math.atan2(e2 - e, n - n2), y = kit.floor(e, -n);
    const side = [3.4, 2.7, 4.3, -3.4, -4.3].map(d => ({x: e + Math.cos(yaw) * d, z: -n - Math.sin(yaw) * d})).find(p => kit.world.clear(p.x, p.z, kit.floor(p.x, p.z)) && Math.abs(kit.floor(p.x, p.z) - y) < 1.2) ?? {x: e, z: -n};
    return {name, x: e, y, z: -n, yaw, kerb: side};
  });
  const here = () => ({x: player.pos.x, y: player.pos.y, z: player.pos.z, yaw: player.state.yaw}), trip = (a, b) => drive(a, b, road);
  const guide = kit.guide(trip(here(), places[0]), GOLD, 18), goal = kit.beacon(GOLD, 3.4, 30);
  goal.group.visible = false;

  const waiting = [], riders = [], leaving = [], walkers = [], met = new Set();
  let left = START, count = 0, comfort = 1, aim = null, plan = 0, still = 0, v = 0, was = 0, yaw = player.state.yaw, sample = 0, jerk = 0, turn = 0, cross = 5, crash = 0, honk = 0, rough = 0, shown = -1, distance = 0, last = here(), best = 0;

  function invite(first) {
    const p = here(), busy = new Set([...waiting.map(w => w.from), ...riders.map(r => r.to)]);
    const near = places.filter(q => !busy.has(q)).map(q => ({q, d: kit.distance(q, p)})).filter(({q, d}) => d > (first ? 40 : 55) && (!first || (q.x - p.x) * Math.sin(p.yaw) + (q.z - p.z) * Math.cos(p.yaw) > 20)).sort((a, b) => a.d - b.d).slice(0, 9)
      // Near by road, not as the crow flies.
      .map(({q}) => ({q, l: trip(p, q).length})).sort((a, b) => a.l - b.l).filter(({l}, i) => !i || l < 260).slice(0, first ? 3 : 4);
    if (!near.length) return;
    const from = rnd.pick(near).q;
    // Trips of a few hundred metres, and rather onwards than back through a U-turn.
    const ends = places.filter(q => q !== from && kit.distance(q, from) > 80 && kit.distance(q, from) < 330).map(q => ({q, k: rnd()})).sort((a, b) => a.k - b.k).slice(0, 6).map(({q}) => ({q, l: trip(from, q).length})).filter(({l}) => l > 110 && l < 380).map(({q}) => q);
    if (!ends.length) return;
    // Somebody going where others already go is a good deal, so it happens now and then.
    const shared = riders.map(r => r.to).filter(q => ends.includes(q)), to = shared.length && rnd.chance(.45) ? rnd.pick(shared) : rnd.pick(ends), a = kit.actor({x: from.kerb.x, z: from.kerb.z, yaw: 0, anim: 'wave'});
    a.play('wave');
    waiting.push({a, from, to, name: rnd.pick(NAMES), mark: kit.beacon(SKY, 1.5, 22).at(from.kerb.x, a.pos.y, from.kerb.z)});
  }
  function target() {
    // With people aboard the nearest place to let somebody off, otherwise the nearest one waving. It stays until something lies right on the way.
    const list = riders.length ? riders.map(r => r.to) : waiting.map(w => w.from);
    const p = here(), ahead = q => (q.x - p.x) * Math.sin(p.yaw) + (q.z - p.z) * Math.cos(p.yaw) > 4;
    if (list.includes(aim)) return kit.distance(aim) > 60 && list.find(q => q !== aim && kit.distance(q) < 30 && ahead(q)) || aim;
    return list.map(q => ({q, l: trip(p, q).length})).sort((a, b) => a.l - b.l)[0]?.q ?? null;
  }
  function route() {
    const next = target();
    if (!next) { aim = null; return; }
    if (next !== aim) run.waypoint(next, riders.length ? next.name : 'Pick up: ' + next.name);
    aim = next;
    const line = trip(here(), next);
    distance = line.length;
    guide.line(line);
    goal.group.visible = riders.length > 0;
    goal.at(next.x, next.y, next.z);
  }
  function hurt(points, cost, text) {
    comfort = Math.max(0, comfort - cost);
    run.score -= points;
    cam.shake(clamp(cost * 2, .2, .9));
    run.flash(text + (points ? '  -' + points : ''), 'bad');
    run.hud({score: run.score});
  }
  const off = bus.on('bump', ({power}) => { if (crash > 0 || power < 1.2) return; crash = 1; run.sound('bump', player.pos); hurt(Math.min(50, Math.round(power) * 5), clamp(power * .07, .1, .5), power > 5 ? 'Crash!' : 'Careful!'); });
  const horn = () => { if (honk > 0) return; honk = .45; run.sound('horn', player.pos); for (const w of walkers) if (kit.distance(w.a.pos) < 26) w.rush = 2.2; };

  function seatsUpdate(dt) {
    const buggy = run.buggy;
    riders.forEach((r, i) => {
      const s = buggy?.seat(i + 1, r.seat ??= {});
      if (!s) return;
      r.in = Math.min(1, (r.in ?? 0) + dt * 1.6);
      if (r.in < 1) { r.a.pos.set(lerp(r.out.x, s.x, r.in), lerp(r.out.y, s.y, r.in), lerp(r.out.z, s.z, r.in)); r.a.yaw += wrap(s.yaw - r.a.yaw) * ease(8, dt); r.a.speed = 1.5; }
      else { if (!r.sat) { r.sat = true; r.a.play('sit'); } r.a.pos.set(s.x, s.y, s.z); r.a.yaw = s.yaw; r.a.speed = 0; }
    });
    for (let i = leaving.length - 1; i >= 0; i--) { const l = leaving[i]; l.t += dt; if (l.t < .7) { l.a.pos.lerpVectors(l.a.pos, l.to, ease(7, dt)); } else if (!l.waved) { l.waved = true; l.a.pos.copy(l.to); l.a.play(l.happy ? 'cheer' : 'wave'); } if (l.t > 5) { l.a.remove(); leaving.splice(i, 1); } }
  }
  const stopped = () => {
    // Off: everybody who wanted to come here.
    for (let i = riders.length - 1; i >= 0; i--) {
      const r = riders[i];
      if (Math.hypot(r.to.x - player.pos.x, r.to.z - player.pos.z) > STOP + 1.5) continue;
      riders.splice(i, 1);
      const smooth = comfort > .85, pay = Math.round((90 + r.trip * .45) * lerp(.4, 1, comfort) * (smooth ? 1.4 : 1) / 5) * 5, more = Math.round((r.trip / 8 + 13) * .96 ** count);
      count++; best = Math.max(best, pay);
      run.score += pay; left += more;
      r.a.play('walk');
      leaving.push({a: r.a, t: 0, happy: smooth, to: r.a.pos.clone().set(r.to.kerb.x + rnd.between(-.8, .8), kit.floor(r.to.kerb.x, r.to.kerb.z), r.to.kerb.z + rnd.between(-.8, .8))});
      run.sound('coin', player.pos); if (smooth) run.sound('good', player.pos);
      run.flash(`${smooth ? 'Smooth ride!  ' : ''}+${pay}   +${more} s`, 'good');
      run.hud({score: run.score, time: left + Math.random() * .001, timer: 'down'});
      aim = null;
    }
    // On: the ones who wave at this kerb.
    for (let i = waiting.length - 1; i >= 0; i--) {
      const w = waiting[i];
      if (kit.distance(w.a.pos) > STOP || riders.length >= SEATS) continue;
      waiting.splice(i, 1);
      w.mark.remove();
      riders.push({a: w.a, name: w.name, to: w.to, trip: trip(w.from, w.to).length, out: w.a.pos.clone()});
      w.a.play('walk');
      if (riders.length === 1) comfort = Math.max(comfort, .75);
      run.sound('pickup', player.pos);
      run.flash(`${w.name}: ${w.to.name}, please`, 'info');
      aim = null;
    }
  };

  for (let i = 0; i < WAITING; i++) invite(true);
  route();
  cam.setLook(player.state.yaw, -.2);
  run.hud({objective: 'Pick up the waving students', score: 0, time: left, timer: 'down', detail: '', meters: [{id: 'comfort', label: 'Comfort', value: 1, warn: false}]});
  run.prompt({text: 'Horn: people make way', action: 'horn'});

  return {
    riders, waiting, walkers, get aim() { return aim; }, get left() { return left; }, get comfort() { return comfort; }, get line() { return guide; }, trip,
    update(dt, t, going) {
      for (const w of waiting) { w.mark.update(dt); w.a.yaw = Math.atan2(player.pos.x - w.a.pos.x, player.pos.z - w.a.pos.z); w.a.speed = 0; }
      goal.update(dt); guide.update(dt); seatsUpdate(dt);
      if (!going) return;
      const p = player.pos;
      left -= dt; crash -= dt; honk -= dt;
      if (input.pressed('horn') || input.pressed('use')) horn();
      if (t > 7 && shown < 0) { shown = 0; run.prompt(null); }

      // How it feels in the back: ten times a second, forwards and sideways.
      if ((sample += dt) >= .1) {
        const s = player.state, now = s.vx * Math.sin(s.yaw) + s.vz * Math.cos(s.yaw), a = (now - was) / sample, side = now * wrap(s.yaw - yaw) / sample;
        jerk = lerp(jerk, a, .5); turn = lerp(turn, side, .5); was = now; yaw = s.yaw; v = now;
        const bad = Math.max(0, -jerk - 4.2) * .09 + Math.max(0, Math.abs(turn) - 3.6) * .1;
        if (riders.length) { comfort = clamp(comfort + (bad ? -bad * sample * 2 : .035 * sample)); if (bad > .1 && rough <= 0) { rough = 4; run.flash(jerk < -4.2 ? 'Easy on the brake!' : 'Slower round the corner!', 'bad'); } } else comfort = Math.min(1, comfort + .2 * sample);
        rough -= sample; sample = 0;
      }
      still = Math.abs(v) < .45 ? still + dt : 0;
      if (still > .3) { stopped(); still = .15; }
      while (waiting.length < WAITING) { const n = waiting.length; invite(false); if (waiting.length === n) break; }
      // Too far away now: somebody nearer gets the chance.
      for (let i = waiting.length - 1; i >= 0; i--) if (kit.distance(waiting[i].a.pos) > 420) { waiting[i].a.remove(); waiting[i].mark.remove(); waiting.splice(i, 1); }
      // A new line only when the old one is no use: another road taken, somebody nearer, or just turned round.
      if (!aim) { plan = 2.5; route(); }
      else if ((plan -= dt) <= 0) { plan = 1; const l = guide.current, at = l.project(p.x, p.z, guide.along); if (at.d > 9 || Math.cos(l.at(at.s + 3).yaw - player.state.yaw) < -.5 && Math.abs(v) > 3 || target() !== aim) route(); }
      distance = Math.max(0, distance - kit.distance(last)); last = here();

      // People cross the road ahead. The horn hurries them.
      if ((cross -= dt) <= 0 && Math.abs(v) > 4 && walkers.length < 4) {
        cross = rnd.between(4, 9) * lerp(1, .6, clamp(t / 180));
        const f = rnd.between(26, 40), s = guide.along + f, q = guide.current.at(s), way = rnd.chance(.5) ? 1 : -1, y = kit.floor(q.x, q.z);
        const from = guide.current.at(s, way * 5.5), to = guide.current.at(s, way * -6);
        if (s < guide.current.length - 14 && Math.abs(kit.floor(from.x, from.z) - y) < 1 && kit.world.clear(from.x, from.z, kit.floor(from.x, from.z))) walkers.push({a: kit.actor({x: from.x, z: from.z, yaw: q.yaw - way * 1.57}), to, pace: rnd.between(1.1, 1.7), rush: 1, t: 0});
      }
      for (let i = walkers.length - 1; i >= 0; i--) {
        const w = walkers[i], dx = w.a.pos.x - p.x, dz = w.a.pos.z - p.z, s = player.state, f = dx * Math.sin(s.yaw) + dz * Math.cos(s.yaw), side = dx * Math.cos(s.yaw) - dz * Math.sin(s.yaw);
        w.t += dt;
        const d = kit.goTo(w.a, w.to.x, w.to.z, w.pace * w.rush, dt);
        if (!w.hit && Math.abs(v) > 1 && Math.abs(f) < 2.1 && Math.abs(side) < 1) { w.hit = true; w.a.play('stumble'); w.rush = 2.4; run.sound('bump', p); hurt(60, .3, 'Watch the people!'); }
        else if (!w.hit && !w.near && Math.abs(v) > 6 && Math.abs(f) < 2 && Math.abs(side) < 2) { w.near = true; run.sound('near', p); }
        if (d < .3 || w.t > 25 || kit.distance(w.a.pos) > 90) { w.a.remove(); walkers.splice(i, 1); }
      }
      for (let i = 0; i < BUGGY_COUNT; i++) {
        const b = sampleBuggy(i, clock.now() / 1000), dx = b.x - p.x, dz = b.z - p.z;
        if (dx * dx + dz * dz > 100) met.delete(i);
        else if (!met.has(i) && dx * dx + dz * dz < 9 && Math.abs(b.y - p.y) < 2) { const s = player.state, f = dx * Math.sin(s.yaw) + dz * Math.cos(s.yaw), side = dx * Math.cos(s.yaw) - dz * Math.sin(s.yaw); if (Math.abs(f) < 3 && Math.abs(side) < 1.35) { met.add(i); crash = 1; run.sound('bump', p); hurt(60, .35, 'You hit another buggy!'); } }
      }

      goal.colour(comfort < .4 ? CORAL : GOLD);
      const text = riders.length ? `${Math.round(distance)} m   ${riders.length} of ${SEATS} aboard` : `${Math.round(distance)} m`;
      run.hud({objective: aim ? riders.length ? 'Drive to ' + aim.name : 'Pick up at ' + aim.name : 'Look for waving students', detail: text, meters: [{id: 'comfort', label: 'Comfort', value: Math.round(comfort * 50) / 50, warn: comfort < .4}]});
      if (left < 10 && left + dt >= 10) run.sound('bell');
      if (left <= 0) run.finish({win: run.score >= 500, title: run.score >= 500 ? 'GOOD SHIFT' : 'SHIFT OVER', lines: [{label: 'Delivered', value: count}, {label: 'Best fare', value: best}, {label: 'Points', value: run.score}]});
    },
    done() { run.prompt(null); },
    remove() { off(); guide.remove(); goal.remove(); for (const w of waiting) { w.a.remove(); w.mark.remove(); } for (const r of [...riders, ...leaving, ...walkers]) r.a.remove(); }
  };
}
