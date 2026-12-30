// Settings: one form, five pages. Every change works at once and is kept in this browser.
import {h, icon, memory, clamp, fill} from './kit.js';
import {tabs} from './panels.js';
import {shutButton} from './menus.js';
import {keycap} from './hud.js';
import {ACTIONS} from '../input.js';

const NAMES = {forward: 'Walk forward', back: 'Walk back', left: 'Walk left', right: 'Walk right', sprint: 'Run', jump: 'Jump', down: 'Down (free camera)', use: 'Use', view: 'First or third person', shoulder: 'Other shoulder', photo: 'Photo mode', map: 'Map', phone: 'Phone', bag: 'Bag', emote: 'Emotes', people: 'People', chat: 'Quick lines', horn: 'Horn', menu: 'Menu', help: 'Help', fly: 'Free flight (owner)'};
const TIERS = [['auto', 'Automatic'], ['low', 'Low'], ['medium', 'Medium'], ['high', 'High'], ['ultra', 'Ultra']];

export function createSettingsPanel(ui) {
  const {ctx, sound} = ui, {settings, input, bus} = ctx;
  const row = (title, note, control) => h('div.set', {}, h('div', {}, h('b', {}, title), note && h('small', {}, note)), control);
  const get = key => settings.values[key];

  /** key of the game's settings, or a pair of functions for things only the interface keeps */
  const bind = key => typeof key === 'string' ? [() => get(key), v => settings.set(key, v)] : key;
  function toggle(title, note, key) {
    const [read, write] = bind(key), word = h('span'), b = h('button.switch', {role: 'switch', 'aria-label': title, onclick: () => { write(!read()); draw(); sound('ui-tap'); }}, word, h('i'));
    const draw = () => { b.setAttribute('aria-checked', String(!!read())); word.textContent = read() ? 'On' : 'Off'; };
    draw();
    return row(title, note, b);
  }
  function pick(title, note, key, options) {
    const [read, write] = bind(key), text = h('span'), at = () => Math.max(0, options.findIndex(o => o[0] === read()));
    const step = d => { write(options[(at() + d + options.length) % options.length][0]); draw(); sound('ui-tap'); };
    const b = h('button.stepper', {'aria-label': title, data: {step: ''}, onclick: e => step(e.offsetX < 0 || e.clientX && e.clientX < b.getBoundingClientRect().left + b.offsetWidth * .35 ? -1 : 1), onstep: e => step(e.detail)}, h('span', {}, icon('back')), text, h('span', {}, icon('next')));
    const draw = () => { text.textContent = options[at()][1]; b.setAttribute('aria-valuetext', options[at()][1]); };
    draw();
    return row(title, note, b);
  }
  function slide(title, note, key, min, max, step, print) {
    const [read, write] = bind(key), out = h('span');
    const r = h('input', {type: 'range', min, max, step, 'aria-label': title, oninput: () => { write(Number(r.value)); draw(); }});
    const draw = () => { r.style.setProperty('--at', clamp((read() - min) / (max - min) * 100, 0, 100) + '%'); out.textContent = print(read()); r.setAttribute('aria-valuetext', print(read())); };
    r.value = read();
    draw();
    return row(title, note, h('div.slide', {}, r, out));
  }
  const percent = v => Math.round(v * 100) + ' %';
  const mine = (key, fallback, after) => [() => memory.get(key, fallback), v => { memory.set(key, v); after?.(v); }];

  const pages = panel => [
    {id: 'picture', label: 'Picture', icon: icon('eye'), build() {
      const live = h('small'), draw = () => { const s = ctx.gfx.stats?.(); live.textContent = `${ctx.stats.fps} frames per second${s ? `, ${TIERS.find(t => t[0] === s.tier)?.[1] ?? s.tier} at ${s.width} x ${s.height}` : ''}`; };
      draw(); panel.tick = draw;
      const top = pick('Graphics', ctx.guard?.phone ? 'Automatic suits most phones. Higher levels need the memory of a computer.' : 'Automatic keeps the game smooth on your device.', 'quality', TIERS.filter(([id]) => id === 'auto' || (ctx.guard?.levels ?? [id]).includes(id))); top.firstChild.append(h('br'), live);
      return h('div', {}, top, slide('Field of view', 'How much you see to the sides.', 'fov', 50, 90, 1, v => v + '°'),
        toggle('Show frames per second', '', mine('fps', false, () => ui.hud.refresh())), toggle('Small map', 'The arch in the corner.', mine('mini', input.device !== 'touch', () => ui.hud.setupMini())), toggle('Names over heads', '', 'names'), toggle('Key hints', 'In the lower corner during the first visits.', 'hints'));
    }},
    {id: 'sound', label: 'Sound', icon: icon('sound'), build: () => h('div', {}, slide('Everything', '', 'volume', 0, 1, .05, percent), slide('Music', '', 'music', 0, 1, .05, percent), slide('Steps, food, buggies', '', 'effects', 0, 1, .05, percent), slide('Rain, birds, crowd', '', 'ambience', 0, 1, .05, percent), toggle('Captions', 'Writes important sounds at the bottom of the screen.', 'captions'))},
    {id: 'camera', label: 'Camera', icon: icon('camera'), build: () => h('div', {}, pick('View', '', 'view', [['third', 'Behind you'], ['first', 'Through your eyes']]), slide('Turning speed', 'Mouse, thumb and right stick.', 'sensitivity', .3, 2.5, .1, v => v.toFixed(1) + ' x'), slide('Distance', '', 'distance', 1.7, 8, .1, v => v.toFixed(1) + ' m'), toggle('Turn up and down the other way', '', 'invertY'), toggle('Follow by itself', 'The camera comes round behind you on wheels, on touch and with a gamepad.', 'follow'))},
    {id: 'controls', label: 'Controls', icon: icon('keyboard'), build: () => bindings(panel)},
    {id: 'access', label: 'Easier to use', icon: icon('person'), build: () => h('div', {}, slide('Size of text and buttons', '', 'uiScale', .8, 1.5, .05, percent), toggle('Less motion', 'No sliding panels, no camera shake, no widening view.', 'reducedMotion'), toggle('Colour-safe signs', 'Blue and orange instead of green and red.', mine('colourSafe', false, ui.applyAccess)), toggle('Captions', 'Writes important sounds at the bottom of the screen.', 'captions'), toggle('Always run', 'The run key then makes you walk.', 'autoSprint'))}
  ];

  let waiting = null;
  function bindings(panel) {
    if (input.device === 'touch') return h('p', {}, 'The buttons on the screen are fixed. Connect a keyboard to choose keys.');
    const note = h('p.muted', {role: 'status'}, 'Choose an action, then press its new key. Esc cancels.'), list = h('div.bindings');
    const draw = () => fill(list, ...Object.entries(NAMES).filter(([a]) => a !== 'fly' || ui.tools).map(([a, name]) => {
      const caps = input.keys(a).map(code => h('kbd', {class: 'wide'}, print(code)));
      const b = h('button.bind', {class: waiting === a ? 'wait' : '', data: {action: a}, onclick: () => { waiting = a; draw(); list.querySelector(`[data-action=${a}]`).focus(); }}, h('span', {}, name), h('span', {}, waiting === a ? 'Press a key' : caps.length ? caps : h('i.error', {}, 'No key')));
      return b;
    }));
    const listen = e => {
      if (!waiting) return;
      e.preventDefault(); e.stopImmediatePropagation();
      const a = waiting;
      waiting = null;
      if (e.code !== 'Escape' && e.code) {
        const other = Object.keys(ACTIONS).find(o => o !== a && input.keys(o).includes(e.code));
        input.bind(a, e.code);
        note.textContent = other ? `${print(e.code)} is now ${NAMES[a]}. ${NAMES[other]} has lost this key.` : `${print(e.code)} is now ${NAMES[a]}.`;
        sound('ui-confirm');
      }
      draw();
      list.querySelector(`[data-action=${a}]`)?.focus();
    };
    addEventListener('keydown', listen, true);
    panel.stop = () => { waiting = null; removeEventListener('keydown', listen, true); };
    draw();
    return h('div', {}, note, list, h('p', {style: 'margin-top:1rem'}, h('button.btn.small', {onclick: () => { settings.set('keys', {}); draw(); note.textContent = 'All keys are back to normal.'; }}, 'Reset the keys')));
  }
  const WORDS = {Space: 'Space', Escape: 'Esc', Enter: 'Enter', Tab: 'Tab', ShiftLeft: 'Shift', ShiftRight: 'Right shift', ControlLeft: 'Ctrl', ControlRight: 'Right ctrl', AltLeft: 'Alt', AltRight: 'Right alt', ArrowUp: 'Up', ArrowDown: 'Down', ArrowLeft: 'Left', ArrowRight: 'Right', Comma: ',', Period: '.', Slash: '/', Semicolon: ';', Quote: '\'', BracketLeft: '[', BracketRight: ']', Minus: '-', Equal: '=', Backquote: '`', Backslash: '\\'};
  const print = code => WORDS[code] ?? code.replace(/^(Key|Digit)/, '').replace('Numpad', 'Num ');

  ui.panels.register('settings', ({tab}, panel) => {
    const t = tabs(pages(panel), tab, id => { if (id !== 'controls') { panel.stop?.(); panel.stop = null; } if (id !== 'picture') panel.tick = null; }, 'vert');
    let next = 0;
    panel.update = (dt, now) => { if (panel.tick && now > next) { next = now + 500; panel.tick(); } };
    panel.onclose = () => panel.stop?.();
    const reset = h('button.btn.small', {onclick: () => { settings.reset(); memory.set('colourSafe', false); memory.set('fps', false); ui.applyAccess(); ui.hud.refresh(); t.redraw(); ui.toast('Settings are back to normal', 'good'); }}, 'Reset all');
    return h('section.sheet.paper', {}, h('header.head', {}, h('h2.sign', {}, 'Settings'), h('div.foot', {}, reset, shutButton(panel))), h('div.split', {}, t.list, t.page));
  }, {label: 'Settings', cover: true, scrim: true});
  return {};
}
