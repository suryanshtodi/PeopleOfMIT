// Touch controls. Left thumb walks, right thumb looks, jumps and uses; everything stays within reach of the lower corners.
import {h, icon, clamp} from './kit.js';

export function createTouch(ui) {
  const {ctx} = ui, {bus, input, player} = ctx;
  const knob = h('i'), stick = h('div.st-stick', {role: 'application', 'aria-label': 'Walk: drag in a direction, drag past the edge to run'}, h('span'), knob);
  const jump = h('button.st-jump.tb', {'aria-label': 'Jump'}, icon('jump')), run = h('button.st-run.tb', {'aria-label': 'Run', 'aria-pressed': 'false'}, icon('run'));
  const horn = h('button.tb.horn', {'aria-label': 'Horn', hidden: true}, icon('horn')), wave = h('button.tb.tiny.wave', {'aria-label': 'Emotes and quick lines', onclick: () => ui.open('emote')}, icon('wave'));
  const top = h('nav.quick', {'aria-label': 'Menus'}, ...[['map', 'Map'], ['phone', 'Phone'], ['menu', 'Menu']].map(([id, label]) => h('button.tb.tiny', {'aria-label': label, onclick: () => ui.open(id === 'menu' ? 'pause' : id)}, icon(id))));
  const left = h('button.beat', {'aria-label': 'Left foot'}, 'Left'), right = h('button.beat', {'aria-label': 'Right foot'}, 'Right'), beats = h('div.beats', {hidden: true}, left, right);
  const hint = h('div.turnhint.paper.torn', {hidden: true, role: 'note'}, icon('turn'), h('p', {}, 'Turn the phone for a wider view.'), h('button.btn.small', {onclick: () => { hint.hidden = true; ui.memory.set('turned', true); }}, 'Fine as it is'));
  const el = h('div.pads', {hidden: true}, top, stick, wave, run, jump, horn, beats, hint);
  ui.root.append(el);

  let held = null, box = null, running = false, scheme = '';
  function move(e) {
    if (held !== e.pointerId) return;
    const r = box.width / 2 * .74, x = (e.clientX - box.left - box.width / 2) / r, y = (e.clientY - box.top - box.height / 2) / r, m = Math.hypot(x, y), k = m > 1 ? 1 / m : 1;
    // Pulling the knob over the edge of the ring runs, like leaning into it.
    const push = m > 1.45, reach = push ? 1 : Math.min(m, .95);
    knob.style.transform = `translate3d(${(x * k * r).toFixed(1)}px,${(y * k * r).toFixed(1)}px,0)`;
    stick.classList.toggle('push', push);
    if (m < .12) input.setStick(0, 0); else input.setStick(x / m * reach, -y / m * reach);
  }
  function drop() { held = null; knob.style.transform = ''; stick.classList.remove('push'); input.setStick(0, 0); setRun(false); }
  stick.addEventListener('pointerdown', e => { if (held !== null) return; e.preventDefault(); held = e.pointerId; box = stick.getBoundingClientRect(); try { stick.setPointerCapture(held); } catch { /* gone */ } move(e); });
  stick.addEventListener('pointermove', move);
  for (const end of ['pointerup', 'pointercancel', 'lostpointercapture']) stick.addEventListener(end, e => { if (held === e.pointerId) drop(); });
  function setRun(on) {
    if (on === running) return;
    running = on;
    run.setAttribute('aria-pressed', String(on));
    if (on) input.press('sprint', 'touch'); else input.release('sprint', 'touch');
  }
  run.addEventListener('pointerdown', e => { e.preventDefault(); setRun(!running); });
  jump.addEventListener('pointerdown', e => { e.preventDefault(); input.tap('jump'); });
  const holdable = (n, name) => {
    n.addEventListener('pointerdown', e => { e.preventDefault(); n.classList.add('down'); input.press(name, 'touch'); });
    for (const end of ['pointerup', 'pointercancel', 'pointerleave']) n.addEventListener(end, () => { n.classList.remove('down'); input.release(name, 'touch'); });
  };
  holdable(horn, 'horn'); holdable(left, 'left'); holdable(right, 'right');

  function layout() {
    const on = input.device === 'touch' && !!ctx.net.me, wheels = player.mode === 'cycle' || player.mode === 'drive' || scheme === 'drive', seated = player.mode === 'sit' || player.mode === 'ride';
    el.hidden = !on;
    ui.root.classList.toggle('touch', input.device === 'touch');
    stick.hidden = scheme === 'rhythm' || player.mode === 'ride';
    jump.hidden = scheme !== '' && scheme !== 'walk' || wheels || seated;
    run.hidden = seated || scheme === 'drive' || scheme === 'rhythm';
    horn.hidden = !(scheme === 'drive' || player.mode === 'drive');
    beats.hidden = scheme !== 'rhythm';
    hint.hidden = !on || ui.memory.get('turned', false) || ui.w > ui.h || Math.min(ui.w, ui.h) > 560;
  }
  bus.on('device', layout); bus.on('mode', layout); bus.on('entered', layout); bus.on('ui:size', layout); bus.on('room', layout);
  bus.on('net', layout);
  bus.on('mission:start', ({mission}) => { scheme = mission?.controls ?? ''; drop(); layout(); });
  bus.on('mission:end', () => { scheme = ''; for (const a of ['left', 'right', 'horn']) input.release(a, 'touch'); layout(); });
  bus.on('blocked', ({blocked}) => { if (blocked) drop(); });
  layout();
  return {el, layout};
}
