// Photo mode: a free camera near the player, own hour and weather on this screen, blur and film looks, prints kept in the browser.
import {h, icon, clamp, clockText, say, show, memory} from './kit.js';
import {choice} from './missions.js';
import {keycap} from './hud.js';
import {areaName} from '../../shared/places.mjs';

const FILMS = [['none', 'As it is', ''], ['monsoon', 'Monsoon', 'saturate(1.12) contrast(1.06) hue-rotate(-6deg) brightness(.97)'], ['afternoon', 'Afternoon', 'sepia(.22) saturate(1.25) contrast(1.03)'], ['print', 'Old print', 'sepia(.42) saturate(.85) contrast(.92) brightness(1.06)'], ['paper', 'Newspaper', 'grayscale(1) contrast(1.18)']];
const SKIES = [['', 'As it is', null], ['clear', 'Clear', {rain: 0, wet: 0, cloud: .15, wind: .15, thunder: 0}], ['cloud', 'Clouds', {rain: 0, wet: .15, cloud: .8, wind: .35, thunder: 0}], ['rain', 'Rain', {rain: .7, wet: 1, cloud: .9, wind: .5, thunder: 0}]];

// ---- prints live in IndexedDB; without it they stay until the page closes
let opening = null;
const loose = [];
const db = () => opening ??= new Promise((resolve, reject) => { const r = indexedDB.open('mitgame.photos', 1); r.onupgradeneeded = () => r.result.createObjectStore('prints', {keyPath: 'id'}); r.onsuccess = () => resolve(r.result); r.onerror = () => reject(r.error); }).catch(() => null);
async function run(mode, fn) { const d = await db(); if (!d) return null; return new Promise((resolve, reject) => { const t = d.transaction('prints', mode), r = fn(t.objectStore('prints')); t.oncomplete = () => resolve(r?.result); t.onerror = () => reject(t.error); }); }
export const prints = {
  async all() { return ((await run('readonly', s => s.getAll())) ?? loose).slice().sort((a, b) => b.id - a.id); },
  async add(p) { if (await run('readwrite', s => s.put(p)).catch(() => null) === null) loose.push(p); const all = await prints.all(); for (const old of all.slice(60)) await prints.remove(old.id); },
  async remove(id) { const i = loose.findIndex(p => p.id === id); if (i >= 0) loose.splice(i, 1); await run('readwrite', s => s.delete(id)).catch(() => {}); }
};
export const fileName = p => `the-mit-game-${(p.place || 'campus').toLowerCase().replace(/[^a-z0-9]+/g, '-')}-${p.id}.jpg`;
export function save(p) {
  const url = URL.createObjectURL(p.blob), a = h('a', {href: url, download: fileName(p)});
  document.body.append(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 4000);
}

export function createPhoto(ui) {
  const {ctx, root, panels} = ui, {bus, cam, input, canvas, clock, player} = ctx;
  const look = {film: 'none', sky: '', hour: null, blur: 0, strip: memory.get('strip', true), grid: false};
  let on = false, busy = false, focus = 6, wait = 0;
  const shutter = h('button.shutter', {'aria-label': 'Take the picture', onclick: () => shoot()}), hint = h('p.photohint.cut'), dist = h('span');
  const el = h('div.viewfinder', {hidden: true}, h('i.c1'), h('i.c2'), h('i.c3'), h('i.c4'), h('i.focusmark'), h('div.thirds', {hidden: true}), h('div.photobar', {}, hint, h('div.photoacts', {}, h('button.tb.tiny', {'aria-label': 'Light and film', onclick: () => ui.toggle('film')}, icon('settings')), shutter, h('button.tb.tiny', {'aria-label': 'Leave photo mode', onclick: leave}, icon('close')))));
  const flash = h('div.photoflash', {hidden: true});
  root.append(el, flash);
  const film = () => FILMS.find(f => f[0] === look.film)[2];
  function leave() { panels.closeAll(); if (cam.mode === 'photo') cam.setMode(ctx.settings.values.view); }

  bus.on('camera', ({mode}) => {
    const next = mode === 'photo';
    if (next === on) return;
    on = next;
    show(el, on);
    root.toggleAttribute('data-photo', on);
    if (on) { panels.closeAll(); drawHint(); apply(); bus.emit('sound', {name: 'ui-open'}); }
    else { canvas.style.filter = ''; clock.setOverride(null); ctx.gfx.photo?.(null); look.sky = ''; look.hour = null; }
  });
  bus.on('device', drawHint);
  function drawHint() {
    if (input.device === 'touch') return hint.replaceChildren('Drag to look, walk with the ring');
    const pad = input.device === 'gamepad';
    const key = a => keycap(input, a), step = (...parts) => h('span', {}, ...parts);
    hint.replaceChildren(...pad ? [step(key('jump'), 'Up'), step(key('use'), 'Take it'), step('Menu button: light and film')]
      : [step(h('kbd.wide', {}, 'Click'), 'Take it'), step(key('use'), 'Light and film'), step(...['forward', 'left', 'back', 'right'].map(key), 'Move'), step(key('photo'), 'Done')]);
  }
  function apply() {
    canvas.style.filter = film();
    const sky = SKIES.find(s => s[0] === look.sky)[2];
    clock.setOverride(null);
    if (sky || look.hour !== null) clock.setOverride({...sky, ...look.hour === null ? {} : {hour: look.hour}});
    ctx.gfx.photo?.(look.blur > 0 ? {focus, aperture: look.blur} : null);
  }
  bus.on('click', () => { if (on && !panels.isOpen) shoot(); });
  bus.on('press', ({action}) => {
    if (!on) return;
    if (action === 'use' && !panels.isOpen) input.device === 'gamepad' ? shoot() : panels.open('film');
  });

  /** The picture is read in the frame that drew it, so nothing has to be kept for it. */
  function shoot() {
    if (busy || !on) return;
    busy = true;
    requestAnimationFrame(() => requestAnimationFrame(async () => {
      let sheet;
      try {
        const w = canvas.width, hh = canvas.height, bar = look.strip ? Math.round(Math.max(w, hh) * .045) : 0;
        sheet = document.createElement('canvas');
        sheet.width = w; sheet.height = hh + bar;
        const g = sheet.getContext('2d');
        g.filter = film() || 'none';
        g.drawImage(canvas, 0, 0);
        g.filter = 'none';
        const name = areaName(player.pos.x, player.pos.z), time = clockText(clock.hour);
        if (bar) strip(g, w, hh, bar, name, time);
        show(flash, true); flash.style.animation = 'none'; void flash.offsetWidth; flash.style.animation = ''; setTimeout(() => show(flash, false), 450);
        bus.emit('sound', {name: 'shutter'});
        const blob = await new Promise(resolve => sheet.toBlob(resolve, 'image/jpeg', .92));
        if (!blob) throw Error('empty');
        const p = {id: Date.now(), blob, place: name, time, w: sheet.width, h: sheet.height};
        await prints.add(p);
        const url = URL.createObjectURL(blob), bye = ui.hud.slip('Kept in your phone.', 'info', {ms: 5000, node: h('div.row', {}, h('button.btn.small', {onclick: () => { save(p); bye(); }}, 'Save as file'), h('button.btn.small', {onclick: () => { bye(); leave(); ui.open('phone', {page: 'photos'}); }}, 'Look at it'))});
        setTimeout(() => URL.revokeObjectURL(url), 1000);
        bus.emit('photo', {place: name});
      } catch { ui.toast('The picture could not be kept. Try once more.', 'error'); } finally { busy = false; }
    }));
  }
  /** A strip of kerb and paper below the picture with place and hour, like the border of a print. */
  function strip(g, w, y, b, name, time) {
    g.fillStyle = '#f7f8f3'; g.fillRect(0, y, w, b);
    const s = b * .16, stone = b * .62;
    for (let x = 0, i = 0; x < w; x += stone, i++) { g.fillStyle = i % 2 ? '#f8f9f2' : '#11805b'; g.fillRect(x, y, stone, s); }
    g.fillStyle = '#13211b'; g.textBaseline = 'middle';
    g.font = `800 condensed ${b * .46}px 'MIT Sign',sans-serif`; g.fillText(name, b * .4, y + s + (b - s) * .52);
    g.textAlign = 'right'; g.font = `600 ${b * .34}px 'MIT Sign',sans-serif`; g.fillText(`The MIT Game, ${time}`, w - b * .4, y + s + (b - s) * .52);
  }

  panels.register('film', (data, panel) => {
    const out = h('span', {}, look.hour === null ? 'Now' : clockText(look.hour)), hour = h('input', {type: 'range', min: 0, max: 23.9, step: .1, value: look.hour ?? clock.hour, 'aria-label': 'Hour of the day', oninput: () => { look.hour = Number(hour.value); at(hour, look.hour / 23.9); out.textContent = clockText(look.hour); apply(); }});
    const at = (r, k) => r.style.setProperty('--at', k * 100 + '%'), blurText = h('span', {}, look.blur ? look.blur.toFixed(1) : 'Off'), blur = h('input', {type: 'range', min: 0, max: 2, step: .1, value: look.blur, 'aria-label': 'Blur behind', oninput: () => { look.blur = Number(blur.value); at(blur, look.blur / 2); blurText.textContent = look.blur ? look.blur.toFixed(1) : 'Off'; apply(); }});
    at(hour, (look.hour ?? clock.hour) / 23.9); at(blur, look.blur / 2);
    const tick = (label, key, after) => { const c = h('input', {type: 'checkbox', checked: look[key], onchange: () => { look[key] = c.checked; after?.(); }}); return h('label.tick', {}, c, label); };
    return h('section.paper.filmbox', {}, h('div.filmrow', {}, h('b', {}, 'Hour'), h('div.slide', {}, hour, out)), h('div.filmrow', {}, h('b', {}, 'Sky'), choice('Sky', SKIES.map(([id, label]) => ({id, label})), look.sky, id => { look.sky = id; apply(); })),
      h('div.filmrow', {}, h('b', {}, 'Film'), choice('Film', FILMS.map(([id, label]) => ({id, label})), look.film, id => { look.film = id; apply(); })), ctx.gfx.photo && h('div.filmrow', {}, h('b', {}, 'Blur'), h('div.slide', {}, blur, blurText)),
      h('div.foot', {}, tick('Print place and hour below', 'strip', () => memory.set('strip', look.strip)), tick('Lines of thirds', 'grid', () => show(el.querySelector('.thirds'), look.grid)), h('button.btn.small', {onclick: () => { Object.assign(look, {film: 'none', sky: '', hour: null, blur: 0}); apply(); panel.close(); panels.open('film'); }}, 'As it was'), h('button.btn.main.small', {data: {focus: ''}, onclick: panel.close}, 'Back to the camera')));
  }, {label: 'Light and film'});

  return {
    get on() { return on; }, shoot, leave,
    update(dt) {
      if (!on || (wait -= dt) > 0) return;
      wait = .2;
      if (look.blur <= 0) return;
      // Sharp is whatever stands in the middle: a person first, then the wall behind.
      const c = ctx.camera.position, sx = Math.sin(cam.yaw) * Math.cos(cam.pitch), sy = Math.sin(cam.pitch), sz = Math.cos(cam.yaw) * Math.cos(cam.pitch);
      let d = ctx.world.raySolid(c.x, c.y, c.z, c.x + sx * 90, c.y + sy * 90, c.z + sz * 90) * 90;
      for (const p of ctx.net.players.values()) { const x = p.pos.x - c.x, y = p.pos.y + 1.2 - c.y, z = p.pos.z - c.z, along = x * sx + y * sy + z * sz; if (along > .5 && along < d && Math.hypot(x - sx * along, y - sy * along, z - sz * along) < .6) d = along; }
      focus = clamp(d, .5, 90);
      ctx.gfx.photo?.({focus, aperture: look.blur});
      say(dist, focus.toFixed(1));
    }
  };
}
