// The full map: a printed visitor map with a list beside it, live buggies and players on top, and a ticket for every place.
import {h, icon, fill, say, clamp, metres, walkText, walkSeconds, plural} from './kit.js';
import {ICONS} from './icons.js';
import {loadMap, mapData, drawMap} from './mapdraw.js';
import {placeKind} from './hud.js';
import {shutButton} from './menus.js';
import {PLACES, CATEGORIES, areaName} from '../../shared/places.mjs';
import {BUGGY_COUNT, BUGGY_STOP_WORLD, getBuggySchedule, sampleBuggy} from '../../shared/buggy.mjs';
import {campus} from '../../shared/physics.mjs';

const GLYPH = {hub: 'hub', academic: 'academic', hostel: 'hostel', mess: 'food', sports: 'sports', shop: 'shop', sight: 'sight', gate: 'gate', stop: 'buggy', mission: 'flag'};
export const TONE = {hub: '#96341f', academic: '#9c4029', hostel: '#7a4d17', mess: '#7a5600', sports: '#1f6b4c', shop: '#33597c', sight: '#6b3f86', gate: '#46554d', stop: '#0d6b4b', mission: '#ffc44d'};
const RANK = {hub: 0, academic: 1, mess: 2, sports: 2, sight: 3, shop: 4, hostel: 3, gate: 4};
export const nextBuggy = s => s <= 0 ? 'Waiting now' : s < 60 ? `in ${s} s` : `in ${Math.floor(s / 60)} min ${String(s % 60).padStart(2, '0')} s`;

export function createMap(ui) {
  const {ctx, panels} = ui, {bus, clock, net, input} = ctx;
  let kept = null, sprites = null;
  const stops = BUGGY_STOP_WORLD.map(s => ({type: 'stop', key: 'stop-' + s.id, id: s.id, cat: 'stop', x: s.wx, z: s.wz, name: s.name + ' stop', short: s.name, desc: s.sub}));
  const places = PLACES.map(p => ({type: 'place', key: p.id, id: p.id, cat: p.cat, x: p.pos[0], z: p.pos[1], r: p.r, name: p.name, short: p.short, desc: p.desc, kind: placeKind(p)}));
  const missions = () => (ctx.play?.missions ?? []).map(m => ({type: 'mission', key: 'mission-' + m.id, id: m.id, cat: 'mission', x: m.x, z: m.z, name: m.name, short: m.name, desc: m.line, mission: m}));
  const people = () => [...net.players.values()].filter(p => !p.self && p.pos.y > -100).map(p => ({type: 'person', key: 'person-' + p.id, id: p.id, cat: 'person', get x() { return p.pos.x; }, get z() { return p.pos.z; }, name: p.info.name || 'Student', short: p.info.name, desc: p.info.bio, player: p}));
  const level = (x, z) => campus().support?.(x, z, 60) ?? campus().terrain(x, z) ?? 0;

  function loadSprites() {
    return sprites ??= Object.fromEntries(Object.entries(GLYPH).map(([cat, name]) => {
      const i = new Image();
      i.src = 'data:image/svg+xml,' + encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="${cat === 'mission' ? '#13211b' : '#fff'}" stroke-width="2.4"><style>.f{fill:${cat === 'mission' ? '#13211b' : '#fff'};stroke:none}</style>${ICONS[name]}</svg>`);
      return [cat, i];
    }));
  }

  panels.register('map', (data, panel) => {
    const me = () => ctx.player.pos;
    const base = h('canvas', {'aria-hidden': 'true'}), marks = h('canvas', {'aria-hidden': 'true'}), live = h('div.maplive', {'aria-hidden': 'true'});
    const field = h('div.mapfield', {tabindex: '0', role: 'application', 'aria-label': 'Map of the campus. Arrow keys move it, plus and minus zoom.', data: {arrows: ''}}, base, marks, live);
    const search = h('input', {type: 'search', placeholder: 'Search a place', 'aria-label': 'Search a place', autocomplete: 'off', spellcheck: 'false', oninput: () => { filter.q = search.value; openCard(null); drawList(); }});
    const list = h('ul.maplist'), card = h('div.mapcard', {hidden: true}), chips = h('div.mapchips', {role: 'group', 'aria-label': 'Show'});
    const filter = {q: '', cat: data.cat ?? ''};
    const box = h('div.mapbox.scroll', {}, list), column = h('aside.mapside.paper', {}, h('header.head', {}, h('h2.sign', {}, 'Campus map'), shutButton(panel)), h('label.mapsearch', {}, icon('search'), search), chips, box, card);
    const tools = h('div.mapzoom', {}, tool('plus', 'Zoom in', () => zoom(1.5)), tool('minus', 'Zoom out', () => zoom(1 / 1.5)), tool('locate', 'Go to where you are', () => go(me(), Math.max(view.s, 1.3))));
    const el = h('section.mapview', {}, field, column, tools, h('p.mapcredit', {}, 'Map data © ', h('a', {href: 'https://www.openstreetmap.org/copyright', target: '_blank', rel: 'noopener'}, 'OpenStreetMap contributors')), h('div.maprose', {'aria-hidden': 'true'}, h('b.sign', {}, 'N')));
    function tool(glyph, label, run) { return h('button.kerbstone', {'aria-label': label, title: label, onclick: run}, icon(glyph)); }

    // ---- view: middle in metres and CSS pixels per metre
    let W = 1, H = 1, free = {x: 0, y: 0, w: 1, h: 1}, dirty = true, chosen = null, goal = null, hover = null, cost = 0, painted = null, stale = 0, shown = [];
    const start = data.place ? places.find(p => p.id === data.place) : data.stop ? stops.find(s => s.id === data.stop) : null;
    const view = kept && !start ? {...kept} : {x: (start ?? me()).x, z: (start ?? me()).z, s: 1.25};
    const least = () => { const b = mapData()?.bounds; return b ? Math.min(free.w / (b[2] - b[0]), free.h / (b[3] - b[1])) * .92 : .4; };
    // The free part of the picture is what the paper leaves open; its middle is the middle of the view.
    const sx = x => (x - view.x) * view.s + free.x + free.w / 2, sy = z => (z - view.z) * view.s + free.y + free.h / 2;
    const wx = x => (x - free.x - free.w / 2) / view.s + view.x, wz = y => (y - free.y - free.h / 2) / view.s + view.z;
    function limit() {
      const b = mapData()?.bounds;
      view.s = clamp(view.s, Math.min(1, least()), 9);
      if (b) { view.x = clamp(view.x, b[0], b[2]); view.z = clamp(view.z, b[1], b[3]); }
      dirty = true;
    }
    function zoom(k, x = free.x + free.w / 2, y = free.y + free.h / 2, smooth = true) {
      const s = clamp(view.s * k, Math.min(1, least()), 9), px = wx(x), pz = wz(y);
      const to = {s, x: px - (x - free.x - free.w / 2) / s, z: pz - (y - free.y - free.h / 2) / s};
      if (smooth && !ctx.settings.values.reducedMotion) goal = to; else { Object.assign(view, to); limit(); }
    }
    function go(p, s = view.s) { goal = {x: p.x, z: p.z, s}; }
    function measure() {
      const r = el.getBoundingClientRect(), c = column.getBoundingClientRect(), upright = c.width > r.width * .7;
      W = r.width; H = r.height;
      free = upright ? {x: 0, y: 0, w: W, h: Math.max(120, c.top - r.top)} : {x: c.right - r.left, y: 0, w: W - (c.right - r.left), h: H};
      dirty = true;
    }

    // ---- drawing
    function paint() {
      const k = Math.min(2, devicePixelRatio || 1), t = performance.now();
      if (base.width !== Math.round(W * k) || base.height !== Math.round(H * k)) for (const c of [base, marks]) { c.width = Math.round(W * k); c.height = Math.round(H * k); }
      const mid = {x: wx(W / 2), z: wz(H / 2)};
      drawMap(base.getContext('2d'), {...mid, scale: view.s * k, w: base.width, h: base.height}, {shuttle: !filter.cat || filter.cat === 'stop'});
      paintMarks(k);
      base.style.transform = marks.style.transform = '';
      painted = {...view}; cost = performance.now() - t; dirty = false;
    }
    /** While a finger or the wheel moves the map on a slow device, the old picture is stretched until there is time for a new one. */
    function stretch() {
      const k = view.s / painted.s, x0 = free.x + free.w / 2, y0 = free.y + free.h / 2;
      base.style.transform = marks.style.transform = `translate(${x0 + (painted.x - view.x) * view.s - x0 * k}px,${y0 + (painted.z - view.z) * view.s - y0 * k}px) scale(${k})`;
    }
    function paintMarks(k) {
      const g = marks.getContext('2d'), s = view.s, art = loadSprites(), taken = [];
      g.setTransform(k, 0, 0, k, 0, 0);
      g.clearRect(0, 0, W, H);
      shown = [];
      const all = [...missions(), ...stops, ...places].filter(i => !filter.cat || i.cat === filter.cat || i === chosen);
      const weight = i => i.key === chosen?.key ? -9 : i.type === 'mission' ? .5 : i.type === 'stop' ? 1.5 : RANK[i.cat];
      all.sort((a, b) => weight(a) - weight(b));
      const hit = (x0, y0, x1, y1) => taken.some(r => x0 < r[2] && x1 > r[0] && y0 < r[3] && y1 > r[1]);
      const em = ui.rem;
      for (const i of all) {
        const x = sx(i.x), y = sy(i.z), on = i.key === chosen?.key;
        if (x < -40 || y < -40 || x > W + 40 || y > H + 40) continue;
        const minor = i.cat === 'gate' || i.cat === 'shop' || i.type === 'stop', r = em * (on ? .95 : .72);
        if (!on && minor && s < .75 && filter.cat !== i.cat) continue;
        if (!on && hit(x - r * .8, y - r * .8, x + r * .8, y + r * .8) && s < 5) { if (i.type !== 'mission') continue; }
        taken.push([x - r, y - r, x + r, y + r]);
        shown.push({i, x, y, r: Math.max(r, input.device === 'touch' ? 22 : 14)});
        g.save();
        g.translate(x, y);
        g.fillStyle = TONE[i.cat]; g.strokeStyle = i.type === 'mission' ? '#13211b' : '#fff'; g.lineWidth = 2;
        g.shadowColor = '#04120d80'; g.shadowBlur = 4; g.shadowOffsetY = 1;
        g.beginPath();
        if (i.type === 'mission') { g.moveTo(0, -r * 1.2); g.lineTo(r * 1.2, 0); g.lineTo(0, r * 1.2); g.lineTo(-r * 1.2, 0); g.closePath(); }
        else if (i.type === 'stop') g.rect(-r * .85, -r * .85, r * 1.7, r * 1.7);
        else if (i.cat === 'hostel') g.rect(-r * 1.1, -r * .8, r * 2.2, r * 1.6);
        else g.arc(0, 0, r, 0, 7);
        g.fill(); g.shadowColor = '#0000'; g.stroke();
        if (i.cat === 'hostel') { g.fillStyle = '#fff'; g.font = `800 ${r * 1.15}px 'MIT Sign',sans-serif`; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(i.short.slice(1), 0, r * .06); }
        else if (art[i.cat].complete) g.drawImage(art[i.cat], -r * .68, -r * .68, r * 1.36, r * 1.36);
        g.restore();
        // Name to the right, else to the left, else below; dropped when there is no room.
        const long = s > 2.2 || on, text = i.cat === 'hostel' ? (long ? i.name : '') : long ? i.name : i.short, big = i.cat === 'hub' || i.cat === 'academic';
        if (!text || !on && minor && s < 1.3 && filter.cat !== i.cat) continue;
        const px = em * (on ? 1.05 : big ? .92 : .82);
        g.font = `${big || on ? 800 : 700} condensed ${px}px 'MIT Sign',sans-serif`;
        const w = g.measureText(text).width, hh = px * .62, gap = r * 1.25 + 3;
        const spot = [[x + gap, y], [x - gap - w, y], [x - w / 2, y + r + hh + 3], [x - w / 2, y - r - hh - 3]].find(([a, b]) => on || a > 0 && a + w < W && !hit(a - 2, b - hh, a + w + 2, b + hh));
        if (!spot) continue;
        taken.push([spot[0] - 2, spot[1] - hh, spot[0] + w + 2, spot[1] + hh]);
        g.textAlign = 'left'; g.textBaseline = 'middle'; g.lineJoin = 'round';
        g.strokeStyle = '#f7f8f3eb'; g.lineWidth = px * .3; g.strokeText(text, spot[0], spot[1]);
        g.fillStyle = '#13211b'; g.fillText(text, spot[0], spot[1]);
      }
    }

    // ---- live things: buggies, people, waypoints and you
    const dots = new Map();
    const dot = (key, make) => { let n = dots.get(key); if (!n) { n = make(); dots.set(key, n); live.append(n); } n._seen = true; return n; };
    const put = (n, x, z, extra = '') => { n.style.transform = `translate3d(${sx(x).toFixed(1)}px,${sy(z).toFixed(1)}px,0) ${extra}`; };
    function drawLive() {
      for (const n of dots.values()) n._seen = false;
      const now = clock.now() / 1000;
      if (!filter.cat || filter.cat === 'stop') for (let i = 0; i < BUGGY_COUNT; i++) { const b = sampleBuggy(i, now); put(dot('b' + i, () => h('i.mbuggy', {}, icon('buggy'))), b.x, b.z); }
      for (const m of ui.hud.marks.values()) put(dot('w' + m.id, () => h('i.mway', {class: m.kind}, h('span', {}, icon('pin')))), m.x, m.z);
      for (const p of net.players.values()) if (!p.self) { const friend = ui.people.isFriend(p.id), n = dot('p' + p.id, () => h('i.mman', {}, h('b', {}, p.info.name))); n.classList.toggle('friend', friend); n.classList.toggle('named', friend || view.s > 2 || filter.cat === 'person'); put(n, p.pos.x, p.pos.z); }
      const n = dot('me', () => { const e = h('i.mme'); e.innerHTML = '<svg viewBox="-12 -12 24 24"><path d="M0-10L8 9 0 4.500-8 9z"/></svg>'; return e; });
      put(n, me().x, me().z, `rotate(${(180 - ctx.cam.yaw * 180 / Math.PI).toFixed(0)}deg)`);
      for (const [key, d] of dots) if (!d._seen) { d.remove(); dots.delete(key); }
    }

    // ---- list and tickets
    const CHIPS = [['', 'Everything'], ['stop', 'Buggy stops'], ['mission', 'Missions'], ['person', 'People'], ['mess', 'Food'], ['academic', 'Academic'], ['hostel', 'Hostels'], ['sports', 'Sports'], ['shop', 'Shops'], ['sight', 'Places to see'], ['gate', 'Gates']];
    fill(chips, ...CHIPS.map(([cat, label]) => h('button.chip', {'aria-pressed': String(filter.cat === cat), data: {cat}, onclick: () => { filter.cat = filter.cat === cat ? '' : cat; for (const c of chips.children) c.setAttribute('aria-pressed', String(c.dataset.cat === filter.cat)); openCard(null); drawList(); dirty = true; ui.sound('ui-tap'); }}, cat && h('i', {style: `background:${TONE[cat] ?? '#2b6ea3'}`}), label)));
    const swatch = i => h('i.pinface', {class: 'is-' + i.type, style: i.type === 'person' ? '' : `background:${TONE[i.cat]}`}, i.cat === 'hostel' ? h('b', {}, i.short.slice(1)) : icon(GLYPH[i.cat] ?? 'person'));
    const away = i => Math.hypot(i.x - me().x, i.z - me().z);
    const under = i => i.type === 'stop' ? h('small', {data: {stop: i.id}}, '') : h('small', {}, (i.type === 'place' ? i.kind : i.type === 'mission' ? 'Mission' : ui.people.isFriend(i.id) ? 'Friend' : 'In this room') + ', ' + (walkSeconds(away(i)) < 12 ? 'right here' : Math.max(1, Math.round(walkSeconds(away(i)) / 60)) + ' min'));
    function found() {
      const q = filter.q.toLowerCase().replace(/[^a-z0-9]/g, ''), all = [...places, ...stops, ...missions(), ...people()].filter(i => !filter.cat || i.cat === filter.cat);
      return all.filter(i => !q || (i.name + ' ' + (i.short ?? '') + ' ' + (i.kind ?? '')).toLowerCase().replace(/[^a-z0-9]/g, '').includes(q)).sort((a, b) => away(a) - away(b));
    }
    function drawList() {
      const all = found();
      const none = filter.q ? `Nothing called “${filter.q}”. Try a block number, AB3 or mess.` : filter.cat === 'person' ? 'Nobody else is in this room right now.' : filter.cat === 'mission' ? 'Missions are not ready yet.' : 'Nothing to show.';
      fill(list, ...all.length ? all.map(i => h('li', {}, h('button.maprow', {onclick: () => { openCard(i); go(i, Math.max(view.s, 1.8)); }}, swatch(i), h('span', {}, h('b', {}, i.name), under(i))))) : [h('li.empty', {}, none)]);
      times(true);
    }
    let nextTimes = 0;
    function times() {
      const by = new Map(getBuggySchedule(clock.now() / 1000).map(s => [s.id, s.etaSec]));
      for (const n of column.querySelectorAll('[data-stop]')) say(n, (n.dataset.long ? 'Next buggy ' : 'Buggy ') + nextBuggy(by.get(n.dataset.stop)).replace(/^W/, 'w'));
    }
    function openCard(i, from) {
      chosen = i; dirty = true;
      const had = card.contains(document.activeElement);
      card.hidden = !i; box.hidden = !!i;
      panel.back = i ? () => { openCard(null); return true; } : null;
      column.classList.toggle('carded', !!i);
      if (!i) { if (had) list.querySelector('button')?.focus(); measure(); return; }
      const d = away(i), stop = i.type === 'place' ? stops.map(s => [s, Math.hypot(s.x - i.x, s.z - i.z)]).sort((a, b) => a[1] - b[1])[0] : null;
      const act = (glyph, text, run, cls = '') => h('button.btn', {class: cls, onclick: run}, icon(glyph), text);
      fill(card, h('button.btn.bare.small', {onclick: () => openCard(null)}, icon('back'), 'All places'),
        h('div.placecard', {}, h('div.tickethead', {style: `background:${i.type === 'person' ? '#2b6ea3' : i.type === 'point' ? '#46554d' : TONE[i.cat]}`, class: 'is-' + i.type}, swatch(i), h('span', {}, h('small', {}, i.type === 'stop' ? 'Buggy stop' : i.type === 'mission' ? `Mission, about ${i.mission.minutes} min` : i.type === 'person' ? (ui.people.isFriend(i.id) ? 'Friend' : 'Student') : i.type === 'point' ? 'A point on the map' : i.kind), h('h3.sign', {}, i.name))),
          h('div.ticketbody', {}, i.desc && h('p', {}, i.desc), i.type === 'stop' && h('p.eta', {data: {stop: i.id, long: '1'}}),
            h('p', {}, h('b', {}, metres(d)), ', ', walkText(d)), stop && stop[1] < 400 && stop[1] > 5 && h('p.muted', {}, `Nearest stop: ${stop[0].short}, ${metres(stop[1])} away. `, h('span', {data: {stop: stop[0].id, long: '1'}})))),
        h('div.foot', {}, i.type === 'person' ? act('pin', 'Follow', () => { bus.emit('waypoint', {id: 'person-' + i.id, kind: 'person', player: i.id, x: i.x, y: i.player.pos.y + 1, z: i.z, label: i.name}); panel.close(); }, 'main') : act('pin', 'Set waypoint', () => { ui.waypoint({x: i.x, y: level(i.x, i.z) + 1.6, z: i.z, label: i.type === 'point' ? 'Your pin' : i.short}); panel.close(); }, 'main'),
          i.type === 'stop' && act('buggy', 'Ride here', async e => { const b = e.currentTarget; b.setAttribute('aria-busy', 'true'); const ok = await ctx.player.goToStop(i.id); b.removeAttribute('aria-busy'); if (ok === false) ui.toast('No seat free right now. Try again in a moment.', 'error'); else { panel.close(); ui.toast('You got off at ' + i.short); } }),
          i.type === 'mission' && act('flag', 'Open mission', () => { panel.close(); ui.open('mission', {mission: i.mission}); }),
          ui.hud.marks.has('user') && h('button.btn', {onclick: () => { bus.emit('waypoint:clear', {id: 'user'}); openCard(i); }}, 'Remove pin'),
          ui.tools && i.type !== 'person' && act('bird', 'Go there', async e => { const b = e.currentTarget; b.setAttribute('aria-busy', 'true'); try { await net.tools.visit(i.type === 'place' ? i.id : {x: i.x, z: i.z}); panel.close(); } catch (error) { ui.toast(error.message, 'error'); b.removeAttribute('aria-busy'); } })));
      times();
      measure();
      if (from !== 'map' && input.device !== 'touch') card.querySelector('.btn.main').focus();
    }

    // ---- fingers, mouse, keys and sticks
    const fingers = new Map();
    let moved = 0, spread = 0, vx = 0, vz = 0, lastMove = 0;
    const local = e => { const r = field.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
    field.addEventListener('pointerdown', e => { field.setPointerCapture(e.pointerId); fingers.set(e.pointerId, local(e)); if (fingers.size === 1) moved = 0; else moved = 99; goal = null; vx = vz = 0; spread = 0; field.focus({preventScroll: true}); });
    field.addEventListener('pointermove', e => {
      const [x, y] = local(e), old = fingers.get(e.pointerId);
      if (!old) { hover = near(x, y); field.style.cursor = hover ? 'pointer' : ''; return; }
      fingers.set(e.pointerId, [x, y]);
      moved += Math.hypot(x - old[0], y - old[1]);
      if (moved < 5) return;
      const n = fingers.size, dx = (x - old[0]) / n, dy = (y - old[1]) / n, t = performance.now();
      view.x -= dx / view.s; view.z -= dy / view.s;
      if (n === 1) { const dt = Math.max(8, t - lastMove); vx = -dx / dt; vz = -dy / dt; lastMove = t; }
      if (n === 2) { const [a, b] = [...fingers.values()], d = Math.hypot(a[0] - b[0], a[1] - b[1]); if (spread) zoom(d / spread, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2, false); spread = d; }
      limit();
    });
    const lift = e => {
      if (!fingers.delete(e.pointerId)) return;
      spread = 0;
      if (performance.now() - lastMove > 60) vx = vz = 0;
      if (e.type !== 'pointerup' || moved >= 5) return;
      const [x, y] = local(e), i = near(x, y);
      openCard(i ?? {type: 'point', key: 'point', cat: 'gate', x: wx(x), z: wz(y), name: areaName(wx(x), wz(y)), short: 'Pin'}, 'map');
      ui.sound('ui-tap');
    };
    field.addEventListener('pointerup', lift); field.addEventListener('pointercancel', lift);
    field.addEventListener('wheel', e => { e.preventDefault(); const [x, y] = local(e); if (goal) Object.assign(view, goal); goal = null; zoom(Math.exp(-clamp(e.deltaY, -120, 120) * .0022), x, y, false); }, {passive: false});
    field.addEventListener('dblclick', e => zoom(2, ...local(e)));
    field.addEventListener('keydown', e => {
      const way = {ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1]}[e.code];
      if (way) { e.preventDefault(); view.x += way[0] * 70 / view.s; view.z += way[1] * 70 / view.s; limit(); }
      if (e.key === '+' || e.key === '=') zoom(1.4);
      if (e.key === '-') zoom(1 / 1.4);
    });
    const near = (x, y) => { let best = null, d = Infinity; for (const p of shown) { const q = Math.hypot(p.x - x, p.y - y); if (q < p.r && q < d) { d = q; best = p.i; } } for (const p of people()) { const q = Math.hypot(sx(p.x) - x, sy(p.z) - y); if (q < 16 && q < d) { d = q; best = p; } } return best; };

    panel.ownStick = true;
    panel.update = (dt, now) => {
      if (!mapData()) return;
      const pad = input.device === 'gamepad' && navigator.getGamepads?.().find(g => g?.connected && g.mapping === 'standard');
      if (pad) {
        const [, , rx, ry] = pad.axes, z = (pad.buttons[7]?.value ?? 0) - (pad.buttons[6]?.value ?? 0);
        if (Math.hypot(rx, ry) > .2) { view.x += rx * dt * 620 / view.s; view.z += ry * dt * 620 / view.s; goal = null; limit(); }
        if (Math.abs(z) > .1) zoom(Math.exp(z * dt * 2.2), undefined, undefined, false);
      }
      if (goal) {
        const k = ctx.settings.values.reducedMotion ? 1 : 1 - Math.exp(-dt * 11);
        view.x += (goal.x - view.x) * k; view.z += (goal.z - view.z) * k; view.s *= (goal.s / view.s) ** k;
        if (Math.abs(goal.x - view.x) * view.s < .5 && Math.abs(goal.z - view.z) * view.s < .5 && Math.abs(goal.s / view.s - 1) < .004) { Object.assign(view, goal); goal = null; }
        limit();
      } else if (!fingers.size && Math.hypot(vx, vz) > .02) {
        const k = Math.exp(-dt * 5);
        view.x += vx * dt * 1000 / view.s; view.z += vz * dt * 1000 / view.s; vx *= k; vz *= k;
        limit();
      }
      if (dirty) { if (!painted || cost < 9 || now - stale > 140 || !goal && !fingers.size && Math.hypot(vx, vz) < .02) { stale = now; paint(); } else stretch(); }
      drawLive();
      if (now > nextTimes) { nextTimes = now + 1000; times(); }
    };
    const watch = new ResizeObserver(measure);
    watch.observe(el); watch.observe(column);
    panel.onclose = () => { kept = {...view}; watch.disconnect(); };
    loadMap().then(() => { measure(); if (start) openCard(start); limit(); }).catch(error => { fill(live, h('p.mapfail', {}, error.message)); });
    Promise.all(Object.values(loadSprites()).map(i => i.decode().catch(() => {}))).then(() => { dirty = true; });
    document.fonts?.load("700 condensed 14px 'MIT Sign'").then(() => { dirty = true; }).catch(() => {});
    drawList();
    queueMicrotask(() => input.device !== 'touch' && field.focus({preventScroll: true}));
    return el;
  }, {label: 'Campus map', cover: true});
  return {nextBuggy};
}
