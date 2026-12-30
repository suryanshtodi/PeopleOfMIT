// The first two minutes: a slip that ticks itself off while the player tries things. Skippable, shown once.
import {h, icon, memory, fill} from './kit.js';
import {keycap} from './hud.js';

export function createFirstSteps(ui) {
  const {ctx} = ui, {bus, input, player} = ctx;
  let box = null, list = null, done = new Set(), turned = 0, lastYaw = null, walked = 0;
  const STEPS = [
    ['look', () => input.device === 'touch' ? 'Drag the picture to look around' : input.device === 'gamepad' ? 'Look around with the right stick' : ctx.input.locked ? 'Move the mouse to look around' : 'Click the picture, then move the mouse'],
    ['walk', () => input.device === 'touch' ? 'Walk with the ring on the left' : input.device === 'gamepad' ? 'Walk with the left stick' : ['Walk with ', ...['forward', 'left', 'back', 'right'].map(a => keycap(input, a))]],
    ['map', () => input.device === 'touch' ? 'Open the map, upper corner' : ['Open the map with ', keycap(input, 'map')]],
    ['sit', () => 'Find a step or a bench and sit down']
  ];
  function draw() {
    if (!box) return;
    fill(list, ...STEPS.map(([id, text]) => h('li', {class: done.has(id) ? 'done' : ''}, icon(done.has(id) ? 'check' : 'dot'), h('span', {}, text()), done.has(id) && h('span.sr', {}, ' done'))));
  }
  function tick(id) {
    if (!box || done.has(id)) return;
    done.add(id);
    ui.sound('ui-confirm');
    draw();
    if (done.size < STEPS.length) return;
    memory.set('steps', 'done');
    setTimeout(() => { stop(); ui.hud.slip('That is all you need. The yellow markers start missions.', 'good', {ms: 7000}); }, 1100);
  }
  function stop() { box?.remove(); box = null; }
  function start(again) {
    if (box || !again && memory.get('steps')) return;
    done = new Set(); turned = walked = 0; lastYaw = null;
    list = h('ul');
    box = h('section.steps.torn', {'aria-label': 'First steps'}, h('h2', {}, 'First day here?'), list, h('button.btn.bare', {onclick: () => { memory.set('steps', 'skipped'); stop(); }}, 'Skip this'));
    ui.root.append(box);
    draw();
  }
  bus.on('entered', () => setTimeout(() => start(), 2500));
  bus.on('device', draw); bus.on('lock', draw);
  bus.on('panel', ({name}) => { if (name === 'map') tick('map'); if (box) box.hidden = !!name; });
  bus.on('mode', ({mode}) => mode === 'sit' && tick('sit'));
  bus.on('mission:start', stop);
  return {start, stop, update(dt) {
    if (!box || ui.panels.isOpen) return;
    const yaw = ctx.cam.yaw;
    if (lastYaw !== null) turned += Math.abs(Math.atan2(Math.sin(yaw - lastYaw), Math.cos(yaw - lastYaw)));
    lastYaw = yaw;
    if (turned > 1.2) tick('look');
    if (player.mode === 'walk') walked += player.speed * dt;
    if (walked > 8) tick('walk');
  }};
}
