// First Day. A second-year student shows the way: plaza, breakfast, a seat on the steps, the buggy, a cycle, one class, home.
// Every stop teaches one thing by doing it, and nothing here can go wrong.
import {spots} from '../../shared/seats.mjs';
import {BUGGY_STOP_WORLD, getBuggySchedule} from '../../shared/buggy.mjs';
import {MINT, clamp, ease, wrap} from './kit.js';
import {way} from './ways.js';

const GUIDE = 'Riya', PATIENCE = 42;
/** What she tells while everybody waits for the buggy. */
const TALK = ['The big circle is where every fest starts.', 'Monsoon is June to September. Never trust a dry morning.', 'Hostel gates shut at half past eleven. Watch the clock!', 'Shortcut to the academic blocks: straight up past Blocks 1 to 3.', 'The best noodles are the ones at one in the morning.', 'Seniors look scary. They are not.'];

export async function create(run) {
  const {kit, ctx, home} = run, {player, cam, clock, input, net, bus, interact} = ctx, goal = run.goals[0], door = {x: goal.x, y: goal.y, z: goal.z};
  const canteen = spots.get('plaza-canteen') ?? {x: 20, y: 1.35, z: -8}, stop = id => { const s = BUGGY_STOP_WORLD.find(q => q.id === id); return {x: s.wx, y: s.wy, z: s.wz, yaw: s.yaw}; };
  const kerb = s => kit.world.openSpot(s.x + Math.cos(s.yaw) * 3.3, s.z - Math.sin(s.yaw) * 3.3, s.y, 4, null, 2) ?? s;
  const sp = kerb(stop('sp')), courts = kerb(stop('courts')), hall = {x: -37, y: kit.floor(-37, -441), z: -441}, key = action => input.device === 'touch' ? '' : input.label(action);
  run.sky({cloud: .3, wet: .1});
  run.hour(t => 8.4 + t / 260);

  const riya = kit.actor({x: 3.4, z: -3, yaw: Math.PI, anim: 'wave', name: GUIDE});
  riya.play('wave');
  const beacon = kit.beacon(MINT, 1.6, 20), guide = kit.guide(way({x: player.state.x, y: player.state.y, z: player.state.z}, sp));
  let step = -1, hold = 0, done = 0, line = null, plan = 0, rode = false, stood = false, eta = null, off = [], since = 0, waved = false, foot = null, talk = 0, told = 0;

  const cycleSpot = () => spots.nearest(player.pos.x, player.pos.y, player.pos.z, 90, s => s.kind === 'cycle') ?? spots.get('b1-cycle-1');
  /**
   * at(): where to go, near: how close, hold: text for holding the use key there, when(): true ends the step,
   * only(spot): what may be used meanwhile, say: Riya's line at the start.
   */
  const steps = [
    {text: 'Say hello to ' + GUIDE, tip: () => key('forward') ? 'Walk with W A S D, look around with the mouse' : 'Left thumb walks, right thumb looks', at: () => riya.pos, near: 2.6, after: 'Welcome to campus! I am Riya, second year.'},
    {text: 'Run once round the plaza circle', tip: () => key('sprint') ? `Hold ${key('sprint')} to run, ${key('jump')} to jump` : 'Push the stick all the way to run', when: dt => (hold += (player.speed > 5 ? dt : 0) / 3.2) >= 1, meter: true, after: 'You will need that at 7:58.'},
    {text: 'Get breakfast at the plaza canteen', tip: () => 'Follow the arrows', at: () => canteen, near: 2.7, hold: 'Hold to order idli vada and chai', sound: 'plate', after: 'Idli vada, chai: best start there is.'},
    {text: 'Sit down on the steps and eat', tip: () => `Stand at a step and press ${key('use') || 'the button'}`, at: () => stepSpot, near: 0, only: s => s.kind === 'seat', when: () => player.mode === 'sit', sound: 'eat', after: 'Everybody meets on these steps.'},
    {text: 'Wave to the people on the plaza', tip: () => key('emote') ? `Hold ${key('emote')} and pick a wave, or stand up again` : 'Use the smiley button, or stand up', only: s => s.kind === 'stand', when: () => since > 1.2 && (waved || player.mode === 'walk'), after: 'See, you know somebody already.'},
    {text: 'Take the buggy to the courts', tip: () => player.mode === 'ride' ? 'Get off at the Basketball Courts' : foot ? 'The next buggy is far away. Run, it is 160 m' : eta === null ? 'Wait at the stop' : eta > 0 ? `The next one comes in ${eta} s` : 'It is here: get on!', at: () => player.mode === 'ride' ? null : rode || foot ? courts : sp, near: 0, only: s => s.kind === 'buggy' || s.kind === 'alight',
      when: () => { rode ||= player.mode === 'ride'; return player.mode === 'walk' && kit.distance(courts) < (rode ? 45 : 14); }, after: 'Here the academic half begins.'},
    {text: 'Take a cycle', tip: () => 'Cycles stand at every block', at: cycleSpot, near: 0, only: s => s.kind === 'cycle', when: () => player.mode === 'cycle', after: 'Fast downhill, honest uphill.'},
    {text: 'Ride to your first class at AB3', tip: () => `Steer with ${key('left') ? 'A and D' : 'the stick'}, ${key('sprint') || 'push'} for more speed`, at: () => hall, near: 6, hold: 'Hold to answer "Present!"', sound: 'punch', after: 'Attendance: 1 of 1. Keep it above 75.'},
    {text: 'Go home to ' + home.label, tip: () => player.mode === 'walk' ? 'A cycle is faster: there are racks everywhere' : 'The map shows the whole campus', only: s => s.kind === 'cycle' || s.kind === 'dismount' || s.kind === 'buggy' || s.kind === 'alight', at: () => door, near: goal.r - .5, hold: 'Hold to open your door', after: ''}
  ];
  const stepSpot = spots.nearest(canteen.x, canteen.y, canteen.z, 14, s => s.kind === 'seat') ?? canteen;
  const place = s => ({x: s.x, y: s.y ?? kit.floor(s.x, s.z), z: s.z});

  function next() {
    const last = steps[step];
    if (last?.after) { run.flash(last.after, 'good'); run.sound(last.sound ?? 'good', player.pos); }
    step++; hold = 0; since = 0; waved = false; line = null; plan = 0;
    const s = steps[step];
    interact.only = s.only ?? (q => q.kind === 'stand' || q.kind === 'dismount');
    run.hud({objective: s.text, detail: s.tip(), step, steps: steps.length});
    run.prompt(null);
  }
  function lead(s, dt) {
    const target = s.at?.();
    beacon.group.visible = guide.mesh.visible = !!target;
    if (!target) { run.waypoint(null); return null; }
    const at = place(target);
    if ((plan -= dt) <= 0) {
      plan = 2;
      const off = line && guide.current.project(player.pos.x, player.pos.z, guide.along).d;
      if (!line || off > 10 || line !== target) { guide.line(way({x: player.pos.x, y: player.pos.y, z: player.pos.z}, at)); line = target; run.waypoint(at, s.text); beacon.at(at.x, kit.floor(at.x, at.z), at.z); }
    }
    guide.update(dt); beacon.update(dt);
    return Math.abs(at.y - player.pos.y) < 2.5 ? kit.distance(at) : Infinity;
  }
  off.push(bus.on('emote', () => { waved = true; }));
  cam.setLook(Math.atan2(riya.pos.x - player.state.x, riya.pos.z - player.state.z), -.14);
  run.hud({time: 0, timer: 'up'});

  return {
    steps, get step() { return step; },
    update(dt, t, going) {
      // Riya keeps the player company as far as the buggy stop.
      const p = player.pos, d = kit.distance(riya.pos);
      if (going && step > 0 && step < 6) { if (d > 3 && d < 60) kit.goTo(riya, p.x, p.z, clamp(d * 1.1, 1.2, 7), dt); else { if (riya.speed > .1) riya.play('idle'); kit.walk(riya, riya.pos.x, riya.pos.z, dt, Math.atan2(p.x - riya.pos.x, p.z - riya.pos.z)); } }
      else riya.yaw += wrap(Math.atan2(p.x - riya.pos.x, p.z - riya.pos.z) - riya.yaw) * ease(5, dt);
      if (!going) { beacon.update(dt); return; }
      if (step < 0) next();
      since += dt;
      const s = steps[step];
      if ((net.me?.emoteEnd ?? 0) > clock.now()) waved = true;
      const dist = lead(s, dt);
      if (s.text.startsWith('Take the buggy') && player.mode !== 'ride') { const b = getBuggySchedule(clock.now() / 1000).find(q => q.id === 'sp'); eta = kit.distance(sp) < 40 ? b.etaSec : null;
        // A long wait is no fun: decided once, on arrival at the stop.
        if (foot === null && kit.distance(sp) < 9) { foot = eta > PATIENCE; if (foot) run.flash('The buggy has just left. We run!', 'info'); }
        if (foot === false && (talk -= dt) <= 0) { talk = 6.5; run.flash(TALK[told++ % TALK.length], 'info'); } }
      let ok = false;
      if (s.hold) {
        const there = dist !== null && dist < s.near, still = player.speed < .8;
        if (there && input.held('use') && still) hold += dt / 1.1; else hold = 0;
        run.prompt(there ? {text: still ? s.hold : 'Stop first', action: 'use', hold: hold || null} : null);
        ok = hold >= 1 && (step < steps.length - 1 || run.arrived);
      } else if (s.when) { ok = s.when(dt); if (s.meter) run.hud({meters: [{id: 'run', label: 'Running', value: Math.round(clamp(hold) * 50) / 50, warn: false}]}); }
      else ok = dist !== null && dist < s.near;
      run.hud({detail: s.tip()});
      if (!ok) return;
      if (s.meter) run.hud({meters: []});
      if (step < steps.length - 1) { next(); return; }
      done = t;
      run.finish({win: true, time: t, title: 'WELCOME HOME', lines: [{label: 'Your first day', value: `${Math.floor(t / 60)} min ${Math.floor(t % 60)} s`}, {label: 'Attendance', value: '100 percent'}, {label: 'Friends', value: 'One: ' + GUIDE}]});
    },
    done() { run.prompt(null); interact.only = null; },
    remove() { for (const f of off) f?.(); guide.remove(); beacon.remove(); riya.remove(); interact.only = null; }
  };
}
