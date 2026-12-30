// Gate Run. Food may not come past the gate, so somebody has to fetch it. How many boxes is up to you:
// each one is worth more than the last, weighs more, and the tower sways with every fast step and turn.
import * as T from 'three';
import {CORAL, GOLD, SKY, clamp, dice, ease, lerp, wrap} from './kit.js';
import {way} from './ways.js';

const WORTH = [0, 100, 230, 390, 580, 800], MOST = 5, PICK = .55, HAND = .98;
const FOOD = ['biryani', 'shawarma', 'pizza', 'momos', 'dosa'];

export async function create(run) {
  const {kit, ctx, home} = run, {player, cam, clock, input} = ctx, goal = run.goals[0], from = {x: player.state.x, y: player.state.y, z: player.state.z};
  let door = run.door();
  const rnd = dice(Math.floor(clock.now() / 1000)), main = way(from, door), limit = Math.round(clamp(main.length / 4.9 + 26, 60, 230));
  run.sky({cloud: .3, wet: .1});
  run.hour(t => 22.85 + .15 * Math.min(1, t / limit));

  // --- the boxes: some on the wall at the gate, the ones taken in the arms
  const box = new T.BoxGeometry(.36, .15, .3), card = kit.solid(0xb88a56, .85), tape = kit.solid(0xf2e7cf, .6), strip = new T.BoxGeometry(.365, .152, .07), boxes = [];
  const table = kit.world.openSpot(from.x + Math.sin(player.state.yaw) * 2, from.z + Math.cos(player.state.yaw) * 2, from.y, 4, null, 1) ?? from, stand = new T.Mesh(new T.BoxGeometry(1.5, .75, .6).translate(0, .375, 0), kit.solid(0x5b6166, .6));
  stand.position.set(table.x, kit.floor(table.x, table.z), table.z);
  stand.rotation.y = player.state.yaw;
  stand.castShadow = stand.receiveShadow = true;
  kit.group.add(stand);
  for (let i = 0; i < MOST; i++) { const g = new T.Group(); g.add(new T.Mesh(box, card), new T.Mesh(strip, tape)); for (const m of g.children) m.castShadow = true; const side = (i - 2) * .27; g.position.set(stand.position.x + Math.cos(stand.rotation.y) * side, stand.position.y + .83 + (i % 2) * .15, stand.position.z - Math.sin(stand.rotation.y) * side); g.rotation.y = stand.rotation.y + rnd.between(-.2, .2); g.rotation.order = 'YXZ'; kit.group.add(g); boxes.push({g, state: 'table', v: 0}); }
  const guard = kit.actor({x: stand.position.x + Math.sin(stand.rotation.y) * 1.1, z: stand.position.z + Math.cos(stand.rotation.y) * 1.1, yaw: stand.rotation.y + Math.PI, anim: 'idle'});

  // --- people on the way and a hungry dog
  const people = [];
  for (let s = 40; s < main.length - 22; s += rnd.between(34, 60)) { const side = rnd.between(-1.6, 1.6), p = main.at(s, side), dir = rnd.chance(.5) ? 1 : -1; people.push({a: kit.actor({x: p.x, z: p.z, yaw: p.yaw}), s, side, dir, pace: rnd.between(.9, 1.4), off: 0}); }
  const lair = main.at(main.length * rnd.between(.35, .55), rnd.chance(.5) ? 5 : -5), dog = kit.actor({kind: 'dog', x: lair.x, z: lair.z, anim: 'sleep'});
  dog.play('sleep');
  let hunt = 0;

  const guide = kit.guide(main), beacon = kit.beacon(GOLD, goal.r - .6, 34).at(door.x, kit.floor(door.x, door.z), door.z);
  run.waypoint(door, home.label);
  cam.setLook(main.at(5).yaw, -.14);
  let held = [], dropped = 0, sway = 0, lean = 0, swing = 0, heading = player.state.yaw, line = main, along = 0, lost = 0, pick = 0, left = main.length, hits = 0, warned = 0, knock = 0, ring = 0, over = null, empty = 0;
  run.hud({objective: 'Take the food and be at ' + home.label + ' by 11:00', time: limit, timer: 'down', score: 0, scoreLabel: 'worth', detail: 'No boxes yet', meters: [{id: 'sway', label: 'Tower', value: 0, warn: false}]});

  function take() {
    const b = boxes.find(q => q.state === 'table');
    if (!b) return;
    b.state = 'held'; held.push(b);
    run.sound('pickup', player.pos);
    run.flash(`${FOOD[held.length - 1]}!  ${held.length} ${held.length === 1 ? 'box' : 'boxes'}, worth ${WORTH[held.length]}`, 'good');
    run.hud({score: WORTH[held.length]});
    sway = Math.max(0, sway - .3);
  }
  function drop() {
    const b = held.pop();
    b.state = 'fall'; b.v = 0; b.side = Math.sign(lean) || 1;
    dropped++; sway = .35;
    run.sound('drop', player.pos);
    cam.shake(.3);
    // One box is enough for the dog.
    const fed = hunt > 0 && kit.distance(dog.pos) < 3.5;
    if (fed) { hunt = -1; dog.play('stand'); dog.speed = 0; }
    run.flash(fed ? 'The dog got one. It is happy now.' : 'A box is gone!', 'bad');
    run.hud({score: WORTH[held.length]});
  }

  return {
    boxes, main, get held() { return held.length; }, get sway() { return sway; },
    update(dt, t, going) {
      const p = player.pos;
      beacon.update(dt); guide.update(dt);
      for (const w of people) {
        w.s += w.pace * w.dir * dt;
        if (w.s < 12 || w.s > main.length - 6) w.dir *= -1;
        w.off *= Math.exp(-dt * .7);
        const q = main.at(w.s, w.side + w.off);
        if (kit.distance(q) < 90) kit.walk(w.a, q.x, q.z, dt); else w.a.pos.set(q.x, kit.floor(q.x, q.z), q.z);
      }
      guard.yaw += wrap(Math.atan2(p.x - guard.pos.x, p.z - guard.pos.z) - guard.yaw) * ease(4, dt);

      // The tower: a pendulum that gets longer with every box.
      const yaw = player.state.yaw, turn = wrap(yaw - heading) / Math.max(dt, .001);
      heading = yaw;
      const n = held.length, fast = clamp((player.speed - 3.4) / 3.8), push = turn * player.speed * .012;
      swing += (-lean * 34 - swing * 2.6 + push * 26 + (fast ? Math.sin(t * 11) * fast * (.5 + n * .32) : 0)) * dt;
      lean = clamp(lean + swing * dt, -.5, .5);
      held.forEach((b, i) => {
        const h = i * .155, x = p.x + Math.sin(player.yaw) * .46 + Math.cos(player.yaw) * lean * (h + .1) * 1.2, z = p.z + Math.cos(player.yaw) * .46 - Math.sin(player.yaw) * lean * (h + .1) * 1.2;
        // From the table into the arms, then part of the player.
        b.k = Math.min(1, (b.k ?? 0) + dt * 4);
        const from = b.from ??= b.g.position.clone(), y = p.y + HAND + h + (player.air ? .1 : 0);
        b.g.position.set(lerp(from.x, x, b.k), lerp(from.y, y, b.k) + Math.sin(b.k * Math.PI) * .25, lerp(from.z, z, b.k));
        b.g.rotation.set(0, player.yaw, -lean * .7);
      });
      for (const b of boxes) if (b.state === 'fall') { b.v += 9.8 * dt; b.g.position.y -= b.v * dt; b.g.position.x += Math.cos(yaw) * b.side * dt * 1.4; b.g.position.z -= Math.sin(yaw) * b.side * dt * 1.4; b.g.rotation.z += dt * 5 * b.side; const f = kit.ground(b.g.position.x, b.g.position.z); if (b.g.position.y < f + .08) { b.g.position.y = f + .08; b.g.rotation.z = 0; b.state = 'lost'; } }

      // Handing over: box by box, then the result.
      if (over) {
        if ((ring -= dt) <= 0) {
          ring = .3;
          const b = held.pop();
          if (b) { b.state = 'done'; b.g.position.set(door.x + rnd.between(-.4, .4), kit.floor(door.x, door.z) + .08 + over.n * .155, door.z); b.g.rotation.set(0, rnd() * 3, 0); over.n++; run.sound('good', p); }
          else { const spare = Math.max(0, Math.floor(limit - over.t)), early = Math.min(200, spare * 5); run.score = WORTH[over.n] + early; run.finish({win: true, time: over.t, title: over.n === MOST ? 'THE WHOLE FLOOR EATS' : over.n > 2 ? 'DINNER IS SERVED' : 'STILL WARM', lines: [{label: 'Boxes', value: over.n + ' of ' + MOST}, {label: 'Food', value: '+' + WORTH[over.n]}, {label: 'Early', value: '+' + early}, {label: 'Dropped', value: dropped}]}); }
        }
        return;
      }
      if (!going) return;

      const near = kit.distance(stand.position) < 2.4 && Math.abs(stand.position.y - p.y) < 1.5, free = boxes.some(b => b.state === 'table');
      if (near && free && n < MOST) {
        if (input.held('use')) { pick += dt / PICK; if (pick >= 1) { pick = 0; take(); } } else pick = 0;
        run.prompt({text: n ? `Hold for one more: worth ${WORTH[n + 1]}, but heavier` : 'Hold to take a box', action: 'use', hold: pick || null});
      } else { pick = 0; run.prompt(null); }

      const here = line.project(p.x, p.z, along);
      along = here.s; left = line.length - along + here.d;
      lost = here.d > 14 ? lost + dt : 0;
      if (run.door() !== door && kit.distance(run.door()) < 25) { door = run.door(); lost = 3; beacon.at(door.x, kit.floor(door.x, door.z), door.z); run.waypoint(door, home.label); }
      if (lost > 2) { lost = 0; line = way({x: p.x, y: p.y, z: p.z}, door); along = 0; guide.line(line); }

      // What makes it sway: weight, speed, turning, jumping, bumps. Walking calms it.
      const heavy = n * n * .011 + n * .02, wild = heavy * (fast * 1.35 + Math.min(1.5, Math.abs(turn) * player.speed * .06)) + (player.air && n ? .22 * n / 3 : 0);
      sway = clamp(sway + (wild - (player.speed < 4.2 ? .34 : .1)) * dt, 0, 1.05);
      knock = Math.max(0, knock - dt);
      if (sway >= 1 && n) drop();
      player.pace = lerp(1, .78, n / MOST) * (knock > 0 ? .4 : 1);
      for (const w of people) {
        if (knock > 0 || Math.hypot(w.a.pos.x - p.x, w.a.pos.z - p.z) > .68 || Math.abs(w.a.pos.y - p.y) > 1.4) continue;
        knock = .7; hits++; w.off += w.side > here.side ? 1 : -1; w.a.play('stumble');
        run.sound('bump', p); run.flash('Mind the food!', 'bad');
        if (n) { sway = Math.min(1.04, sway + .32 + n * .05); swing += rnd.chance(.5) ? 2 : -2; }
        setTimeout(() => w.a.play('walk'), 900);
      }
      // The dog smells more than one box.
      const d = Math.hypot(dog.pos.x - p.x, dog.pos.z - p.z);
      if (!hunt && n > 1 && d < 16) { hunt = 11; dog.play('stand'); run.sound('bark', dog.pos); run.flash('The dog smells biryani!', 'bad'); }
      if (hunt > 0) {
        hunt -= dt;
        kit.goTo(dog, p.x, p.z, 4.9, dt);
        if (hunt % 2.2 < dt) run.sound('bark', dog.pos, .8);
        if (d < 1.1 && n) { sway = Math.min(1.04, sway + dt * .9); }
        if (hunt <= 0 || !n) { hunt = -1; dog.play('sleep'); dog.speed = 0; if (n) run.flash('The dog gives up', 'good'); }
      }

      if (kit.distance(door) < goal.r - .3 && Math.abs(p.y - door.y) < 2 && run.arrived) {
        if (n) { over = {t, n: 0}; ring = .3; run.sound('scan-ok', p); run.hud({timer: null}); run.prompt(null); return; }
        run.prompt({text: 'Everybody waits for the food. Back to the gate!'});
      }
      const rest = limit - t;
      // Nothing left to bring: no need to wait for the clock.
      if (!n && !free && (empty += dt) > 1.6) { run.finish({win: false, title: 'DINNER ON THE ROAD', lines: [{label: 'Dropped', value: dropped + ' boxes'}, {label: 'Still to go', value: Math.round(left) + ' m'}]}); return; }
      if (warned < 1 && rest < 25) { warned = 1; run.sound('whistle'); run.flash('Reception shuts soon!', 'info'); beacon.colour(SKY); }
      if (warned < 2 && rest < 10) { warned = 2; beacon.colour(CORAL); run.sound('bell'); }
      run.hud({detail: `${n} ${n === 1 ? 'box' : 'boxes'}   ${Math.round(Math.max(0, left))} m`, meters: [{id: 'sway', label: 'Tower', value: Math.round(clamp(sway) * 50) / 50, warn: sway > .65}]});
      if (rest <= 0) run.finish({win: false, title: 'COLD DINNER', lines: [{label: 'Boxes', value: n}, {label: 'Still to go', value: Math.round(left) + ' m'}, {label: 'Dropped', value: dropped}]});
    },
    done() { player.pace = 1; run.prompt(null); },
    remove() { guide.remove(); beacon.remove(); guard.remove(); dog.remove(); for (const w of people) w.a.remove(); for (const b of boxes) b.g.removeFromParent(); stand.removeFromParent(); stand.geometry.dispose(); stand.material.dispose(); box.dispose(); strip.dispose(); card.dispose(); tape.dispose(); }
  };
}
