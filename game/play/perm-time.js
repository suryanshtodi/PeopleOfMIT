// Perm Time. Ten minutes of the clock are left to reach the hostel. Friends wait beside the way and are worth a detour,
// but they stop for chai, so somebody has to look back. At the door only standing still counts as punching in.
import {CORAL, GOLD, MINT, SKY, clamp, dice, ease} from './kit.js';
import {beside, closeWay, way} from './ways.js';

const NAMES = ['Aarav', 'Diya', 'Kabir', 'Meera', 'Rohan', 'Ananya', 'Ishaan', 'Tara', 'Nikhil', 'Sana'];
const EXCUSES = ['stopped for chai', 'met a senior', 'saw a cat', 'is taking a selfie', 'forgot the ID card', 'is tying a shoelace'];
const BASE = 200, FRIEND = 150, SCAN = 2.2, CALL = 30, GAP = 1.25;

export async function create(run) {
  const {kit, ctx, home} = run, {player, cam, clock, input} = ctx, goal = run.goals[0], from = {x: player.state.x, y: player.state.y, z: player.state.z};
  let door = run.door();
  const main = way(from, door), rnd = dice(Math.floor(clock.now() / 1000));
  const limit = Math.round(clamp(main.length / 5 + 34, 75, 210));
  run.sky({cloud: .25, wet: .1, wind: .2});
  run.hour(t => 23 + (20 + 10 * Math.min(1, t / limit)) / 60);
  const names = NAMES.map(n => [rnd(), n]).sort((a, b) => a[0] - b[0]).map(n => n[1]);

  // --- friends: one in each fifth of the way, on a side road or a few steps beside it
  const friends = [];
  for (let i = 0; i < 5; i++) {
    const lo = main.length * (.1 + i * .165), hi = lo + main.length * .14, side = beside(main, lo, hi, 9, 30).filter(q => friends.every(f => Math.hypot(f.x - q.x, f.z - q.z) > 18));
    let at = null;
    // Only where a short walk really leads: not behind a railing and not on another level.
    for (let n = 0; n < 4 && side.length && !at; n++) {
      const [q] = side.splice(Math.floor(rnd() * side.length), 1), p = main.at(q.s), y = kit.floor(q.x, q.z), walk = closeWay({x: p.x, y: kit.floor(p.x, p.z), z: p.z}, {x: q.x, y, z: q.z}, 1.2, 5000);
      if (walk && walk.length < q.d * 3 + 12) at = q;
    }
    if (!at) { const p = main.at((lo + hi) / 2, rnd.chance(.5) ? 3 : -3); at = kit.world.openSpot(p.x, p.z, kit.floor(p.x, p.z), 6, null, 2) ?? main.at((lo + hi) / 2); }
    const a = kit.actor({x: at.x, z: at.z, yaw: rnd() * 6, anim: 'wave'});
    a.play('wave');
    friends.push({a, x: at.x, z: at.z, name: names[i], state: 'wait', order: 0, away: 0, mark: kit.beacon(SKY, 1.3, 16).at(at.x, a.pos.y, at.z)});
  }
  const guide = kit.guide(main), beacon = kit.beacon(GOLD, goal.r - .6, 34).at(door.x, kit.floor(door.x, door.z), door.z);
  run.waypoint(door, home.label);
  cam.setLook(main.at(6).yaw, -.14);

  player.haste = true;                                 // nobody gets out of breath ten minutes before the gate shuts
  const trail = [], crew = () => friends.filter(f => f.state === 'crew').sort((a, b) => a.order - b.order);
  let line = main, along = 0, lost = 0, joined = 0, next = 12, scan = 0, warned = 0, quarter = null, beeps = -1, beepAt = 0, left = main.length;
  run.hud({objective: 'Punch in at ' + home.label + ' before 11:30', time: limit, timer: 'down', score: 0, detail: 'Friends 0 of 5'});

  function follow(f, i, dt) {
    // Everybody runs where the player ran, a little further back.
    let need = GAP * (i + 1.2), at = trail.at(-1) ?? player.pos;
    for (let k = trail.length - 1; k > 0 && need > 0; k--) { const d = Math.hypot(trail[k].x - trail[k - 1].x, trail[k].z - trail[k - 1].z); need -= d; at = trail[k - 1]; }
    const side = (i % 2 ? .4 : -.4), dx = at.x + side * Math.cos(player.heading) - f.a.pos.x, dz = at.z - side * Math.sin(player.heading) - f.a.pos.z, d = Math.hypot(dx, dz);
    if (d < .15) return kit.walk(f.a, f.a.pos.x, f.a.pos.z, dt, player.heading);
    const step = Math.min(d, Math.min(10, 1 + d * 2.6) * dt);
    kit.walk(f.a, f.a.pos.x + dx / d * step, f.a.pos.z + dz / d * step, dt);
  }
  function drift(f) {
    f.state = 'stray'; f.away = 10;
    f.a.play('phone');
    f.mark = kit.beacon(CORAL, 1, 12).at(f.a.pos.x, f.a.pos.y, f.a.pos.z);
    run.sound('bad', f.a.pos);
    run.flash(f.name + ' ' + rnd.pick(EXCUSES) + '!', 'bad');
  }
  function join(f, text) {
    f.state = 'crew'; f.order = ++joined;
    f.a.play('walk');
    f.mark?.remove(); f.mark = null;
    run.sound('pickup', f.a.pos);
    run.flash(text, 'good');
    next = Math.max(next, 7);
  }

  return {
    friends, main, limit, get scan() { return scan; },
    update(dt, t, going) {
      const p = player.pos;
      beacon.update(dt); guide.update(dt);
      for (const f of friends) {
        f.mark?.update(dt);
        if (f.state === 'wait') { f.a.yaw = Math.atan2(p.x - f.a.pos.x, p.z - f.a.pos.z); f.a.speed = 0; }
        if (f.state === 'stray') f.a.speed = 0;
      }
      // After the punch every friend beeps in, one after the other.
      if (beeps >= 0) {
        const list = crew();
        if ((beepAt -= dt) <= 0) {
          beepAt = .32;
          if (beeps < list.length) { const f = list[beeps++]; run.score += FRIEND; f.a.play('cheer'); run.sound('scan-ok', p, .8 + beeps * .04); run.flash(f.name + ' is in  +' + FRIEND, 'good'); run.hud({score: run.score}); }
          else { beeps = -1; const spare = Math.max(0, limit - quarter);
            run.finish({win: true, time: quarter, title: list.length === 5 ? 'EVERYBODY IS IN' : 'PUNCHED IN', lines: [{label: 'Time to spare', value: Math.floor(spare) + ' s'}, {label: 'Friends', value: list.length + ' of 5'}, {label: 'On time', value: '+' + BASE}, {label: 'Early', value: '+' + Math.min(300, Math.floor(spare) * 6)}]}); }
        }
        return;
      }
      if (!going) return;

      const last = trail.at(-1);
      if (!last || Math.hypot(last.x - p.x, last.z - p.z) > .35) { trail.push({x: p.x, z: p.z}); if (trail.length > 90) trail.shift(); }
      const here = line.project(p.x, p.z, along);
      along = here.s; left = line.length - along + here.d;
      lost = here.d > 14 ? lost + dt : 0;
      if (run.door() !== door && kit.distance(run.door()) < 25) { door = run.door(); lost = 3; beacon.at(door.x, kit.floor(door.x, door.z), door.z); run.waypoint(door, home.label); }
      if (lost > 2) { lost = 0; line = way({x: p.x, y: p.y, z: p.z}, door); along = 0; guide.line(line); }

      const list = crew(), stray = friends.find(f => f.state === 'stray');
      list.forEach((f, i) => follow(f, i, dt));
      player.pace += ((1 - list.length * .025) - player.pace) * ease(3, dt);                 // a group is slower than one
      for (const f of friends) if (f.state === 'wait' && kit.distance(f.a.pos) < 3) join(f, f.name + ' joins you');
      const home = kit.distance(door), quiet = home < goal.r - .4 && Math.abs(p.y - door.y) < 2;
      if (list.length && !stray && home > 45 && (next -= dt) <= 0) { next = rnd.between(11, 18); drift(rnd.pick(list)); }

      let prompt = null;
      if (stray) {
        const d = kit.distance(stray.a.pos);
        stray.away -= dt;
        if (d < CALL) prompt = {text: `Shout for ${stray.name}`, action: 'use'};
        if (d < 2.6 || d < CALL && input.pressed('use')) { run.sound('whistle', p); join(stray, stray.name + ' comes along'); prompt = null; }
        else if (stray.away <= 0) { stray.state = 'gone'; stray.mark.remove(); stray.mark = null; run.sound('bad'); run.flash(stray.name + ' stays out tonight', 'bad'); prompt = null; next = Math.max(next, 9); }
        else if (d >= CALL) prompt = {text: `${stray.name} is falling behind`};
      } else if (quiet) {
        const still = player.speed < .4, held = input.held('use');
        if (still && held) { if (scan === 0) run.sound('scan', p); scan += dt / SCAN; } else { if (scan > .15 && !still) run.flash('Hold still for the scanner', 'bad'); scan = 0; }
        prompt = {text: scan ? 'Scanning, do not move' : still ? 'Hold to punch in' : 'Stop at the scanner', action: 'use', hold: scan ? clamp(scan) : null};
        if (scan >= 1 && run.arrived) {
          quarter = t; beeps = 0; beepAt = .5;
          run.score = BASE + Math.min(300, Math.floor(limit - t) * 6);
          run.sound('scan-ok', p); run.flash('Punched in', 'good');
          run.hud({score: run.score, timer: null});
          prompt = null;
        }
      } else scan = 0;
      run.prompt(prompt);

      const rest = limit - t;
      if (warned < 1 && rest < 30) { warned = 1; run.sound('whistle'); run.flash('Three minutes!', 'info'); beacon.colour(MINT); }
      if (warned < 2 && rest < 10) { warned = 2; run.sound('bell'); run.flash('Last call!', 'bad'); }
      if (beeps < 0) run.hud({detail: `Friends ${list.length} of 5   ${Math.round(Math.max(0, left))} m`});
      if (rest <= 0 && beeps < 0) run.finish({win: false, title: 'LATE ENTRY', lines: [{label: 'Still to go', value: Math.round(left) + ' m'}, {label: 'Friends', value: list.length + ' of 5'}, {label: 'Tonight', value: 'The night guard wants to talk'}]});
    },
    done() { player.pace = 1; player.haste = false; run.prompt(null); },
    remove() { guide.remove(); beacon.remove(); for (const f of friends) { f.mark?.remove(); f.a.remove(); } }
  };
}
