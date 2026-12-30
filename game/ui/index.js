// The interface: builds the root, loads the styles and connects the parts. Contract: world/CONTRACT.md, "Interface".
import {h, clamp, memory} from './kit.js';
import {createPanels} from './panels.js';
import {createHud} from './hud.js';
import {createPeople} from './people.js';
import {createStage} from './stage.js';
import {createLooks} from './looks.js';
import {createTitle} from './title.js';
import {createMissions} from './missions.js';
import {createTouch} from './touch.js';
import {createMenus} from './menus.js';
import {createMap} from './map.js';
import {createPhone} from './phone.js';
import {createShops} from './shops.js';
import {createWheel} from './wheel.js';
import {createPhoto} from './photo.js';
import {createSettingsPanel} from './settings.js';
import {createFirstSteps} from './steps.js';
import {place} from '../../shared/places.mjs';

const STYLES = ['base', 'hud', 'panel', 'mission', 'title', 'map', 'phone', 'touch'];
const styles = () => Promise.all(STYLES.map(name => new Promise(resolve => {
  const link = h('link', {rel: 'stylesheet', href: new URL(`./css/${name}.css`, import.meta.url).href, onload: resolve, onerror: resolve});
  document.head.append(link);
  setTimeout(resolve, 8000);
})));

export async function create(ctx) {
  const {bus, input, settings, net} = ctx, root = h('div', {id: 'ui'});
  await styles();
  document.body.append(root);
  const ui = {
    ctx, root, memory, w: innerWidth, h: innerHeight, rem: 16, hidden: false,
    lines: import('../../shared/lines.mjs').then(m => m.LINES).catch(() => []),
    sound: name => bus.emit('sound', {name}),
    toast: (text, kind = 'info') => bus.emit('toast', {text, kind}),
    open: (name, data) => ui.panels.open(name, data),
    toggle(name, data) { if (ui.panels.name === name) ui.panels.closeAll(); else { ui.panels.closeAll(); ui.panels.open(name, data); } },
    /** The player's own block; missions end there. */
    homes: () => ctx.play?.homes ?? Array.from({length: 23}, (_, i) => ({id: String(i + 1), label: place('b' + (i + 1))?.name ?? 'Block ' + (i + 1)})),
    home: () => ctx.play?.home ?? memory.get('home', '16'),
    setHome(id) { ctx.play?.setHome?.(id); memory.set('home', id); bus.emit('home', {id}); },
    /** Test tools: the owner pass, or a demo account on this computer. */
    get tools() { return net.owner || net.access().kind === 'demo'; },
    waypoint(p) { bus.emit('waypoint', {id: 'user', kind: 'user', x: p.x, y: p.y, z: p.z, label: p.label}); ui.sound('ui-confirm'); }
  };

  function size() {
    ui.w = innerWidth; ui.h = innerHeight;
    const small = Math.min(ui.w, ui.h), phone = matchMedia('(pointer: coarse)').matches || input.device === 'touch';
    ui.rem = (phone ? clamp(small / 25, 14.5, 18) : clamp(Math.min(ui.h / 62, ui.w / 100), 14.5, 26)) * settings.values.uiScale;
    document.documentElement.style.fontSize = ui.rem.toFixed(2) + 'px';
    bus.emit('ui:size', {});
  }
  function access() {
    root.toggleAttribute('data-still', settings.values.reducedMotion);
    root.toggleAttribute('data-safe', memory.get('colourSafe', false));
  }
  ui.applyAccess = access;

  ui.panels = createPanels(ui);
  ui.stage = createStage(ui);
  ui.people = createPeople(ui);
  ui.hud = createHud(ui);
  ui.looks = createLooks(ui);
  ui.missions = createMissions(ui);
  ui.title = createTitle(ui);
  ui.menus = createMenus(ui);
  ui.map = createMap(ui);
  ui.shops = createShops(ui);
  ui.phone = createPhone(ui);
  ui.wheel = createWheel(ui);
  ui.settings = createSettingsPanel(ui);
  ui.photo = createPhoto(ui);
  ui.touch = createTouch(ui);
  ui.steps = createFirstSteps(ui);
  size(); access();
  addEventListener('resize', size);
  bus.on('device', size);
  bus.on('settings', ({key}) => { if (key === 'uiScale') size(); if (key === 'reducedMotion') access(); });
  bus.on('panel', () => ui.hud.el.classList.toggle('off', root.hasAttribute('data-cover')));

  // ---- keys that open things
  const OPENS = {map: 'map', phone: 'phone', bag: 'bag', emote: 'emote', people: 'people', chat: 'say', help: 'help'};
  let escaped = 0;
  bus.on('press', ({action, blocked}) => {
    if (!net.me || ui.title.open) return;
    const open = ui.panels.isOpen, pad = input.device === 'gamepad';
    if (action === 'menu') {
      if (performance.now() - escaped < 350) return;             // the browser already told us through the lock
      if (open) ui.panels.back(); else if (ctx.cam.mode === 'photo') ctx.cam.setMode(settings.values.view); else ui.open('pause');
      escaped = performance.now();
      return;
    }
    const name = OPENS[action];
    if (!name || ctx.cam.mode === 'photo') return;
    // In a panel Tab, Enter and the arrows of a gamepad move the focus; the letters still switch panels.
    if (open && (pad && action !== 'map' || action === 'phone' || action === 'chat')) return;
    if (blocked && !open) return;
    ui.toggle(name);
  });
  bus.on('back', () => { if (ui.panels.isOpen) ui.panels.back(); else if (ctx.cam.mode === 'photo') ctx.cam.setMode(settings.values.view); });
  // The first Esc only frees the mouse in most browsers, and the page never sees the key.
  let blurred = 0;
  addEventListener('blur', () => { blurred = performance.now(); });
  bus.on('lock', ({locked}) => {
    if (locked || input.blocked || !net.me || ctx.cam.mode === 'photo' || ctx.cam.mode === 'fly') return;
    setTimeout(() => {
      if (input.locked || input.blocked || document.hidden || !document.hasFocus() || performance.now() - blurred < 400 || performance.now() - escaped < 350) return;
      escaped = performance.now();
      ui.open('pause');
    }, 60);
  });
  bus.on('entered', () => { root.classList.remove('arrive'); void root.offsetWidth; root.classList.add('arrive'); });

  return {
    signIn: () => ui.title.signIn(),
    open: (name, data) => ui.open(name, data),
    close: () => ui.panels.closeAll(),
    get isOpen() { return ui.panels.isOpen; },
    parts: ui,
    update(dt, now) {
      if (net.me && ui.stage.on) { if (ui.stage.early) { ui.stage.close(); ctx.cam.snap(); } else ui.stage.update(dt, now); }
      ui.panels.update(dt, now);
      if (ui.title.open && !ui.panels.isOpen) ui.panels.pad(now);
      ui.hud.update(dt);
      ui.missions.update(now);
      ui.photo.update(dt);
      ui.steps.update(dt);
    }
  };
}
