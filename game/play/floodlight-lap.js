// Floodlight Lap. One lap in lane four. Footprints on the track say when the left and the right foot come down:
// hit them in time and the legs get faster. Pushing is faster still and costs breath.
import * as T from 'three';
import {lapLength, trackAt} from '../../shared/missions.mjs';
import {MODES, RUSH} from '../../shared/movement-core.mjs';
import {CORAL, GOLD, MINT, clamp, dice, ease, lerp, wrap} from './kit.js';

const LANE = 4, LIMIT = 85, TOP = MODES.walk.speed[1] * RUSH, AHEAD = 7, RIVALS = [[2, 56], [3, 61], [5, 66], [6, 71], [7, 78]];
const PLACE = ['1st', '2nd', '3rd', '4th', '5th', '6th'];

export async function create(run) {
  const {kit, ctx} = run, {player, input, cam, clock} = ctx, all = lapLength(LANE), rnd = dice(Math.floor(clock.now() / 1000));
  run.sky({cloud: .2, wet: .15});
  run.hour(t => 20.4 + t / 3600);

  // --- the footprints ahead: left ones left, right ones right
  const sole = new T.Shape(), heel = new T.Shape();
  sole.absellipse(0, .1, .12, .19, 0, Math.PI * 2); heel.absellipse(0, -.22, .09, .1, 0, Math.PI * 2);
  const shape = new T.ShapeGeometry([sole, heel], 14).rotateX(-Math.PI / 2).rotateY(Math.PI), prints = [];
  for (let i = 0; i < AHEAD; i++) { const m = new T.Mesh(shape, kit.glow(MINT, {opacity: .9, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -3, polygonOffsetUnits: -3})); m.renderOrder = 3; m.frustumCulled = false; kit.group.add(m); prints.push(m); }
  const goal = kit.beacon(GOLD, 2.2, 26);
  { const f = trackAt(0, LANE); goal.at(f.x, kit.floor(f.x, f.z), f.z); goal.group.visible = false; }

  // --- the others, each in a lane and with a day form
  const rivals = RIVALS.map(([lane, time]) => {
    const p = trackAt(0, lane), a = kit.actor({x: p.x, z: p.z, yaw: p.yaw, sport: true});
    return {a, lane, time: time * rnd.between(.97, 1.03), kick: rnd.between(-.06, .08), f: 0, y: a.pos.y};
  });

  let s = 0, v = 0, form = .35, breath = 1, foot = 0, next = 2.6, streak = 0, best = 0, perfect = 0, missed = 0, spent = false, traceAt = 0, swing = 0, hot = false;
  const stride = () => 1.25 + v * .3, frames = run.ghosts.get('floodlight-lap'), ghost = frames?.length > 3 ? kit.ghost(frames) : null, trace = [];
  // Follows the lane by itself; the legs are the player's business.
  player.haste = true;
  player.guide = () => { const p = trackAt(s + 2.2, LANE), dx = p.x - player.pos.x, dz = p.z - player.pos.z, d = Math.hypot(dx, dz) || 1; return v > .1 ? {x: dx / d, z: dz / d, sprint: true} : {x: 0, z: 0, sprint: false}; };
  cam.setLook(trackAt(0, LANE).yaw, -.22);
  run.hud({objective: 'Left, right: step on the footprints', time: 0, timer: 'up', detail: 'Hold ' + input.label('jump') + ' to push', meters: [{id: 'form', label: 'Rhythm', value: form, warn: false}, {id: 'breath', label: 'Breath', value: 1, warn: false}]});

  function hit(quality) {
    streak = quality > 0 ? streak + 1 : 0; best = Math.max(best, streak);
    if (quality === 2) { form = Math.min(1, form + .1); perfect++; run.sound('step-hit', player.pos); if (streak % 10 === 0) run.flash('In the flow  x' + streak, 'good'); }
    else if (quality === 1) { form = Math.min(1, form + .035); run.sound('step-ok', player.pos); }
    else { form = Math.max(0, form - .17); missed++; run.sound('step-miss', player.pos); }
    swing = quality;
    next += stride(); foot ^= 1;
  }

  return {
    get s() { return s; }, get next() { return next; }, get foot() { return foot; }, get v() { return v; }, get breath() { return breath; },
    update(dt, t, going) {
      goal.update(dt);
      for (const r of rivals) {
        // Everybody runs one lap of his own lane; some save a kick for the last third.
        if (going) { const pace = 1 / r.time * (r.f > .68 ? 1 + r.kick * 2 : 1 - r.kick * .9) * Math.min(1, .35 + t * .4); r.f = r.f < 1 ? r.f + pace * dt : r.f + pace * dt * .5; }
        const p = trackAt(r.f * lapLength(r.lane), r.lane);
        if (r.f < 1.06) kit.walk(r.a, p.x, p.z, dt, p.yaw); else if (!r.rest) { r.rest = true; r.a.speed = 0; r.a.play('idle'); }
      }
      if (going) {
        const p = player.pos, at = trackAt(s, LANE);
        s = Math.max(s, s + (p.x - at.x) * Math.sin(at.yaw) + (p.z - at.z) * Math.cos(at.yaw));
        const touch = input.device === 'touch';
        if (touch) hot = breath > .55 || hot && breath > .22;
        const push = !spent && (touch ? hot : input.held('jump') || input.sprint);

        // Time to the next print decides, so the beat is as wide at every speed.
        const off = (next - s) / Math.max(3, v), key = input.pressed('left') ? 0 : input.pressed('right') ? 1 : -1;
        if (key >= 0) {
          if (key === foot && Math.abs(off) < .075) hit(2);
          else if (key === foot && Math.abs(off) < .15) hit(1);
          else if (off < .3) { hit(0); run.flash(key === foot ? off > 0 ? 'Too early' : 'Too late' : 'Wrong foot', 'bad'); }
        } else if (off < -.15) hit(0);

        breath = clamp(breath + (push ? -.105 : v < 7.6 ? .05 : .03) * dt * (push ? 1.15 - form * .3 : 1));
        if (breath <= 0 && !spent) { spent = true; run.flash('Out of breath', 'bad'); }
        if (spent && breath > .3) spent = false;
        form = Math.max(0, form - dt * .02);
        const want = (spent ? 4.4 : 5.3) + form * 2.5 + (push ? 1.7 : 0);
        v += (want - v) * ease(1.6, dt);
        player.pace = clamp(v / TOP, .2, 1);
        cam.kick += ((push ? 7 : form * 3) - cam.kick) * ease(3, dt);
        if (t >= traceAt) { traceAt += .1; trace.push([+t.toFixed(2), +p.x.toFixed(2), +p.y.toFixed(2), +p.z.toFixed(2)]); }
        ghost?.update(t);
        goal.group.visible = s > all * .5;

        const mine = s / all, rank = 1 + rivals.filter(r => r.f > mine).length;
        run.hud({detail: `${PLACE[rank - 1]} of 6   ${Math.max(0, Math.round(all - s))} m`, meters: [{id: 'form', label: 'Rhythm', value: Math.round(form * 50) / 50, warn: form < .2}, {id: 'breath', label: 'Breath', value: Math.round(breath * 50) / 50, warn: breath < .25}]});
        if (s >= all - .2 && run.arrived) {
          trace.push([+t.toFixed(2), p.x, p.y, p.z]);
          run.finish({win: t <= 75, time: t, title: t <= 75 ? rank === 1 ? 'FIRST ACROSS THE LINE' : PLACE[rank - 1] + ' PLACE' : 'TOO SLOW TODAY', lines: [{label: 'Time', value: t.toFixed(2) + ' s'}, {label: 'Place', value: `${PLACE[rank - 1]} of 6`}, {label: 'Perfect steps', value: perfect}, {label: 'Longest streak', value: best}, {label: 'Missed', value: missed}], keepGhost: trace});
        } else if (t > LIMIT) run.finish({win: false, title: 'LIGHTS OUT', lines: [{label: 'Still to go', value: Math.round(all - s) + ' m'}, {label: 'Perfect steps', value: perfect}, {label: 'Missed', value: missed}]});
        swing *= Math.exp(-dt * 6);
      }
      const look = trackAt(s + 4, LANE).yaw;
      if (!run.free) cam.setLook(cam.yaw + wrap(look - cam.yaw) * ease(5, dt), -.24);
      let q = next, side = foot;
      for (let i = 0; i < AHEAD; i++) {
        const m = prints[i], p = trackAt(q, LANE), x = p.x + Math.cos(p.yaw) * (side ? -.2 : .2), z = p.z - Math.sin(p.yaw) * (side ? -.2 : .2);
        m.position.set(x, kit.ground(x, z) + .03, z);
        m.rotation.y = p.yaw;
        m.material.userData.base.set(side ? GOLD : MINT);
        m.scale.setScalar(i ? 1.15 : 1.35 + .35 * clamp(1 - Math.abs(q - s) / 4));
        m.material.opacity = i ? lerp(.8, .25, i / AHEAD) : 1;
        m.visible = q < all + 1;
        q += stride(); side ^= 1;
      }
    },
    done() { player.guide = null; player.haste = false; player.pace = 1; },
    remove() { player.guide = null; goal.remove(); ghost?.remove(); for (const m of prints) { m.removeFromParent(); m.material.dispose(); } shape.dispose(); for (const r of rivals) r.a.remove(); }
  };
}
