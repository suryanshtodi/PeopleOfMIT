// Everything on screen while you play. The frame loop only writes transforms; texts change a few times a second.
import {h, icon, say, show, clamp, turn, clockText, metres, memory, fill} from './kit.js';
import {PLACES, CATEGORIES} from '../../shared/places.mjs';
import {sampleBuggy} from '../../shared/buggy.mjs';
import {drawMap, loadMap, mapData} from './mapdraw.js';

const DEG = 180 / Math.PI, STONE = 3.3;                     // rem per 15 degrees of the compass
/** What the campus is doing at this hour. Times from the hostel rules of 2026-27. */
const PHASES = [[0, 'Quiet hours until 6 AM'], [6, 'The campus wakes up'], [7.5, 'Breakfast until 9:30 AM'], [9.5, 'Classes are on'], [12, 'Lunch until 2 PM'], [14, 'Classes are on'],
  [16.5, 'Snacks until 5:45 PM'], [17.75, 'Evening on campus'], [19.5, 'Dinner until 9:30 PM'], [21.5, 'Punch in by 11:30 PM'], [23.5, 'Hostels are closed']];
export const phaseAt = hour => PHASES.findLast(p => hour >= p[0]);
export function skyIcon(sky, hour) {
  if (sky.thunder > .3) return 'storm';
  if (sky.rain > .04) return 'rain';
  if (sky.cloud > .62) return 'cloud';
  const night = hour < 6 || hour >= 18.6;
  return night ? 'moon' : sky.cloud > .3 ? 'suncloud' : 'sun';
}
export const placeKind = p => p.cat === 'hostel' ? (p.for === 'girls' ? 'Girls’ hostel' : 'Boys’ hostel') : CATEGORIES[p.cat];
/** Labels for keys: a square for a keyboard, a round one for a gamepad. */
export function keycap(input, action, label = input.label(action)) {
  const pad = input.device === 'gamepad';
  return h('kbd', {class: pad ? label.length > 2 ? 'pad wide' : 'pad' : ''}, label || '?');
}

export function createHud(ui) {
  const {ctx} = ui, {bus, input, net, player, clock, camera, settings} = ctx;
  const el = h('div.hud'), world = h('div.world', {'aria-hidden': 'true'});
  ui.root.append(world, el);

  // ---- compass
  const tape = h('div.tape'), compass = h('div.compass', {'aria-hidden': 'true'}, tape, h('div.here'));
  for (let i = -4; i <= 12; i++) {
    const b = h('b.cut', {class: i % 2 ? 'minor' : ''}, ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW'][(i + 8) % 8]);
    b.style.left = (i * 3 + 12) * STONE + 'rem';
    tape.append(b);
  }
  const names = Array.from({length: 4}, () => { const n = h('i.name.cut'); compass.append(n); return {n, place: null, angle: 0}; });

  // ---- clock, place, prompt, breath, speed, slips
  const skyNode = h('span'), time = h('span'), phase = h('p.phase.cut'), clockBox = h('div.clock', {}, h('div.board', {}, skyNode, time), phase);
  const nowName = h('span.cut'), nowBox = h('p.now', {}, icon('pin'), nowName), arriveName = h('strong'), arriveLine = h('span');
  const place = h('div.place', {}, nowBox, h('div.board.arrive', {'aria-hidden': 'true'}, arriveName, arriveLine));
  const prompt = h('div.prompt'), breathLeft = h('i'), breath = h('div.breath', {'aria-hidden': 'true'}, breathLeft);
  const speed = h('b'), next = h('small.next'), going = h('div.going.cut', {hidden: true}, h('div', {}, next, h('div', {}, speed, h('small', {}, ' km/h'))));
  const slips = h('div.slips', {role: 'status', 'aria-live': 'polite'}), lost = h('div.lost.paper', {hidden: true, role: 'alert'}, icon('offline'), h('span', {}, 'Connection lost. Trying to get you back in.'));
  const caption = h('p.caption', {hidden: true, 'aria-live': 'polite'}), fps = h('p.fps.cut', {hidden: true}), keys = h('div.keys.cut', {'aria-hidden': 'true'});
  el.append(compass, clockBox, place, prompt, breath, going, keys, fps);
  ui.root.append(slips, lost, caption);

  // ---- small map
  const miniTurn = h('div.turn'), miniCanvas = document.createElement('canvas'), north = h('div.north', {}, h('b.cut', {}, 'N'));
  const me = h('div'); me.innerHTML = '<svg class="me" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 2l8 19-8-5-8 5z"/></svg>';
  miniTurn.append(miniCanvas);
  const mini = h('div.mini', {'aria-hidden': 'true', hidden: true}, miniTurn, north, me.firstChild), dots = new Map();
  el.append(mini);
  const MINI = 1.6, corner = {x: 0, z: 0};
  let miniReady = false, miniDots = [];
  function wantMini() { return memory.get('mini', input.device !== 'touch'); }
  function setupMini() {
    show(mini, wantMini() && miniReady);
    if (miniReady || !wantMini()) return;
    loadMap().then(() => {
      if (miniReady) return;
      const [x0, z0, x1, z1] = mapData().bounds, w = Math.round((x1 - x0) * MINI), hh = Math.round((z1 - z0) * MINI);
      miniCanvas.width = w; miniCanvas.height = hh;
      drawMap(miniCanvas.getContext('2d'), {x: (x0 + x1) / 2, z: (z0 + z1) / 2, scale: MINI, w, h: hh}, {shuttle: false});
      corner.x = x0; corner.z = z0;
      miniReady = true;
      show(mini, wantMini());
    }).catch(() => {});
  }

  // ---- marks (waypoints) on compass, screen and small map
  const marks = new Map();
  const ICON = {mission: 'flag', user: 'pin', person: 'person'};
  bus.on('waypoint', mark => {
    let m = marks.get(mark.id);
    if (!m) {
      const flag = h('i.mark', {class: mark.kind}), txt = h('span'), far = h('small'), node = h('div.way', {class: mark.kind}, h('div.arrow'), h('div.pin', {}, icon(ICON[mark.kind] ?? 'flag')), h('div.txt.cut', {}, txt, far));
      const dot = h('i.mark', {class: mark.kind});
      compass.append(flag); world.append(node); mini.append(dot);
      m = {flag, node, txt, far, dot, arrow: node.firstChild, edge: false};
      marks.set(mark.id, m);
    }
    Object.assign(m, {id: mark.id, x: mark.x, y: mark.y ?? ctx.world.terrain(mark.x, mark.z) ?? 0, z: mark.z, kind: mark.kind, player: mark.player ?? 0, label: mark.label ?? ''});
    say(m.txt, m.label);
    slow = 0;
  });
  function clearMark(id) {
    const m = marks.get(id);
    if (!m) return;
    m.flag.remove(); m.node.remove(); m.dot.remove();
    marks.delete(id);
  }
  bus.on('waypoint:clear', ({id}) => clearMark(id));

  // ---- events
  let arrived = {id: '', at: 0}, arriveTimer = 0;
  bus.on('area', ({place: p, name}) => {
    say(nowName, name);
    if (!p || /^Near |^MIT Manipal$/.test(name) || arrived.id === p.id && performance.now() - arrived.at < 90000) return;
    arrived = {id: p.id, at: performance.now()};
    say(arriveName, p.name);
    const kind = placeKind(p); say(arriveLine, kind === p.name ? '' : kind);
    place.classList.remove('old');
    place.classList.add('new');
    clearTimeout(arriveTimer);
    arriveTimer = setTimeout(() => { place.classList.replace('new', 'old'); arriveTimer = setTimeout(() => place.classList.remove('old'), 320); }, 3200);
  });

  const VERB_ICON = {seat: 'sit', bed: 'hostel', desk: 'sit', cycle: 'cycle', shop: 'food', door: 'door', info: 'info', board: 'notice', view: 'eye', buggy: 'buggy', stand: 'stand', dismount: 'walk', alight: 'walk', mission: 'ticket'};
  let spot = null, words = '', ask = null;
  function drawPrompt() {
    if (ask?.text) return drawAsk();
    if (!spot || !words) return prompt.replaceChildren();
    prompt.replaceChildren(h('button.board', {tabindex: '-1', onclick: () => ctx.interact.use()}, input.device === 'touch' ? icon(VERB_ICON[spot.kind] ?? 'hand') : keycap(input, 'use'), words));
  }
  bus.on('spot:near', data => { spot = data.spot; words = data.prompt; drawPrompt(); });

  // Missions ask for a key to press or to hold; the ring shows how long is left.
  let ringRun = null;
  function drawAsk() {
    if (!ask.action && !ask.key) { ringRun = null; return prompt.replaceChildren(h('p.board.tell', {role: 'status'}, ask.text)); }
    const name = ask.action ?? (ask.key in {use: 1, jump: 1, sprint: 1, left: 1, right: 1, horn: 1} ? ask.key : 'use'), touch = input.device === 'touch';
    const label = touch ? '' : ask.action ? input.label(ask.action) : ask.key && ask.key !== name ? ask.key : input.label(name), holds = typeof ask.hold === 'number';
    const ring = h('span.ring');
    if (holds) { ring.innerHTML = '<svg viewBox="0 0 40 40" aria-hidden="true"><circle class="rail" cx="20" cy="20" r="17"/><circle class="run" cx="20" cy="20" r="17" pathLength="100"/></svg>'; ringRun = ring.querySelector('.run'); ringRun.style.strokeDashoffset = 100 - ask.hold * 100; } else ringRun = null;
    ring.append(touch ? icon('hand') : h('kbd', {class: input.device === 'gamepad' ? 'pad' : ''}, label));
    const button = h('button.board.ask', {tabindex: '-1', 'aria-label': ask.text + (holds ? ', hold' : '')}, ring, ask.text);
    if (touch) {
      button.addEventListener('pointerdown', e => { e.preventDefault(); button.setPointerCapture(e.pointerId); input.press(name, 'touch'); });
      for (const end of ['pointerup', 'pointercancel']) button.addEventListener(end, () => input.release(name, 'touch'));
    } else button.addEventListener('click', () => input.tap(name));
    prompt.replaceChildren(button);
  }
  bus.on('mission:prompt', data => {
    const same = ask?.text && data.text === ask.text && data.key === ask.key && data.action === ask.action && typeof data.hold === typeof ask.hold;
    ask = data.text ? {...data} : null;
    if (same && ringRun) ringRun.style.strokeDashoffset = 100 - clamp(data.hold, 0, 1) * 100; else if (!same) { if (!ask) input.release('use', 'touch'); drawPrompt(); }
  });
  const clearAsk = () => { if (ask) { ask = null; drawPrompt(); } };
  bus.on('mission:end', clearAsk);

  /** kind: info, good, error or ask. node: extra content such as buttons. Returns a function that removes it. */
  function slip(text, kind = 'info', {glyph, node, ms = kind === 'error' ? 6500 : 4200} = {}) {
    const n = h('div.slip.torn', {class: kind}, icon(glyph ?? {good: 'check', error: 'report', ask: 'people'}[kind] ?? 'info'), h('div', {}, text, node));
    const bye = () => { if (!n.isConnected || n.classList.contains('bye')) return; n.classList.add('bye'); setTimeout(() => n.remove(), 220); };
    for (const old of [...slips.children]) if (old._text === text) old.remove();
    n._text = text;
    slips.append(n);
    while (slips.children.length > 4) slips.firstChild.remove();
    n.addEventListener('click', e => { if (!e.target.closest('button')) bye(); });
    setTimeout(bye, ms);
    return bye;
  }
  bus.on('toast', ({text, kind}) => { if (!text) return; slip(text, kind === 'success' ? 'good' : kind); if (kind === 'error') ui.sound('ui-error'); });

  let captionTimer = 0;
  bus.on('caption', ({text}) => {
    if (!settings.values.captions || !text) return;
    say(caption, text); show(caption, true);
    clearTimeout(captionTimer);
    captionTimer = setTimeout(() => show(caption, false), 2600);
  });

  let lostTimer = 0;
  bus.on('net', ({status}) => {
    clearTimeout(lostTimer);
    if (status === 'lost') lostTimer = setTimeout(() => show(lost, true), 900);
    else { if (!lost.hidden && status === 'online') slip('Back online', 'good'); show(lost, false); }
  });

  // Keys in the corner for the first minutes, then again whenever the device changes.
  let keysLeft = memory.get('keys', 3);
  function drawKeys() {
    const touch = input.device === 'touch';
    show(keys, settings.values.hints && !touch && keysLeft > 0);
    if (touch) return;
    fill(keys, ...[['map', 'Map'], ['phone', 'Phone'], ['emote', 'Wave'], ['menu', 'Menu']].map(([a, t]) => h('span', {}, keycap(input, a), t)));
  }
  bus.on('entered', () => { memory.set('keys', Math.max(0, --keysLeft)); setTimeout(() => keys.classList.add('gone'), 75000); drawKeys(); phaseShown = ''; });
  bus.on('device', () => { drawKeys(); drawPrompt(); });
  bus.on('settings', ({key}) => { if (key === 'keys' || key === 'hints') { drawKeys(); drawPrompt(); } });

  // ---- name labels
  const tags = new Map(), head = new ctx.T.Vector3();
  let lines = null, look = 0;
  ui.lines.then(list => { lines = list; });
  function dropTag(id) { const t = tags.get(id); if (t) { t.node.remove(); tags.delete(id); } }
  bus.on('player:leave', ({player: p}) => { dropTag(p.id); const d = dots.get(p.id); if (d) { d.remove(); dots.delete(p.id); } });
  function tag(p) {
    const says = h('p.says', {hidden: true}), who = h('span'), mark = icon('star'), node = h('div.tag', {}, says, h('p.who.cut', {}, mark, who));
    world.append(node);
    const t = {node, says, who, mark, opacity: 0, wall: false, x: 0, y: 0, k: 1};
    tags.set(p.id, t);
    return t;
  }
  function textFor(p, t) {
    const friend = ui.people.isFriend(p.id), muted = ui.people.isMuted(p.id), speaking = !muted && lines && p.sayEnd > clock.now();
    say(t.who, p.info.name ?? 'Student');
    t.node.classList.toggle('friend', friend);
    show(t.mark, friend);
    t.reach = friend ? 90 : 38;
    const text = speaking ? lines[p.say]?.text : !muted && t.near < 7 && p.info.bio ? p.info.bio : '';
    if (text) say(t.says, text);
    show(t.says, !!text);
    t.speaks = !!speaking;
  }
  function placeTags(W, H) {
    let i = 0;
    const eye = camera.position, count = tags.size;
    look = (look + 1) % Math.max(1, count);
    for (const p of net.players.values()) {
      if (p.self) continue;
      const t = tags.get(p.id) ?? tag(p);
      if (!ctx.chars?.head?.(p.id, head)) head.set(p.pos.x, p.pos.y + (p.mode === 'sit' || p.mode === 'ride' ? 1.35 : 1.95), p.pos.z);
      const d = Math.hypot(head.x - eye.x, head.y - eye.y, head.z - eye.z);
      t.near = d;
      if (i++ === look) t.wall = d > 1.5 && ctx.world.raySolid(eye.x, eye.y, eye.z, head.x, head.y, head.z) < .97;
      let want = settings.values.names && d < (t.reach ?? 38) ? clamp(((t.reach ?? 38) - d) / 10, 0, 1) : 0;
      if (t.wall && !t.speaks) want *= t.reach > 60 ? .4 : 0;
      if (want) {
        head.project(camera);
        if (head.z > 1 || Math.abs(head.x) > 1.15 || Math.abs(head.y) > 1.3) want = 0;
        else {
          const x = (head.x * .5 + .5) * W, y = (.5 - head.y * .5) * H - 4, k = clamp(1.08 - d / 85, .74, 1.05);
          if (Math.abs(x - t.x) > .1 || Math.abs(y - t.y) > .1 || k !== t.k) { t.x = x; t.y = y; t.k = k; t.node.style.transform = `translate3d(${x.toFixed(1)}px,${y.toFixed(1)}px,0) scale(${k.toFixed(3)})`; }
        }
      }
      t.seen = want > 0;
      if (t.under) want = 0;
      if (Math.abs(want - t.opacity) > .04 || want === 0 && t.opacity) { t.opacity = want; t.node.style.opacity = want.toFixed(2); }
    }
  }
  /** Where names would lie on top of each other, friends, speakers and nearer people keep theirs. */
  function untangle() {
    const list = [...tags.values()].filter(t => t.seen).sort((a, b) => (b.speaks - a.speaks) || (b.reach - a.reach) || a.near - b.near), em = ui.rem;
    list.forEach((t, i) => {
      t.half = Math.min(7.5, ((t.who._text ?? '').length * .27 + .5)) * em * t.k;
      t.under = list.slice(0, i).some(o => !o.under && Math.abs(o.x - t.x) < o.half + t.half && Math.abs(o.y - t.y) < 1.35 * em);
    });
  }
  function placeMarks(W, H) {
    const rem = ui.rem, pos = player.pos;
    for (const m of [...marks.values()]) {
      if (m.player) {
        const p = net.players.get(m.player);
        if (!p) { clearMark(m.id); slip(m.label + ' has left this room.'); continue; }
        m.x = p.pos.x; m.y = p.pos.y + 2.2; m.z = p.pos.z;
      }
      const dx = m.x - pos.x, dz = m.z - pos.z;
      m.d = Math.hypot(dx, dz);
      const off = turn(Math.atan2(dx, -dz) - bearing);
      m.flag.style.transform = `translate3d(${(clamp(off * DEG, -58, 58) / 15 * STONE * rem).toFixed(1)}px,0,0) rotate(45deg)`;
      head.set(m.x, m.y + 2.3, m.z).applyMatrix4(camera.matrixWorldInverse);
      const behind = head.z > -.1;
      head.applyMatrix4(camera.projectionMatrix);
      let x = head.x, y = head.y;
      if (behind) { x = -x; y = -Math.abs(y) - .4; }
      const ex = 1 - 4.2 * rem / W * 2, ey = 1 - 6.4 * rem / H * 2, r = Math.hypot(x / ex, y / ey), edge = behind || Math.abs(x) > ex || Math.abs(y) > ey;
      if (edge) { x /= r; y /= r; }
      if (edge !== m.edge) { m.edge = edge; m.node.classList.toggle('edge', edge); }
      if (edge) m.arrow.style.transform = `rotate(${Math.atan2(-y * H, x * W).toFixed(3)}rad)`;
      m.node.style.transform = `translate3d(${((x * .5 + .5) * W).toFixed(1)}px,${((.5 - y * .5) * H).toFixed(1)}px,0)`;
    }
  }
  function placeMini() {
    if (mini.hidden) return;
    const rem = ui.rem, k = rem / 16 * 1.25, scale = k / MINI, angle = -bearing, sin = Math.sin(angle), cos = Math.cos(angle), pos = player.pos;
    miniCanvas.style.transform = `rotate(${angle.toFixed(4)}rad) scale(${scale.toFixed(4)}) translate(${((corner.x - pos.x) * MINI).toFixed(2)}px,${((corner.z - pos.z) * MINI).toFixed(2)}px)`;
    north.style.transform = `rotate(${angle.toFixed(4)}rad)`;
    const W = 10.5 * rem, H = 12 * rem, cx = W / 2, cy = H * .6, put = (n, x, z, stick) => {
      let u = ((x - pos.x) * cos - (z - pos.z) * sin) * k, v = ((x - pos.x) * sin + (z - pos.z) * cos) * k;
      const m = Math.hypot(u, v), lim = v < 0 ? W / 2 - rem * .8 : Math.min(W / 2 - rem * .7, (H * .4 - rem * .7) / Math.max(.01, v / m));
      if (m > lim) { if (!stick) { u = 9999; } else { u *= lim / m; v *= lim / m; } }
      n.style.transform = `translate3d(${(cx + u).toFixed(1)}px,${(cy + v).toFixed(1)}px,0)`;
    };
    for (const m of marks.values()) put(m.dot, m.x, m.z, true);
    for (const [n, p] of miniDots) put(n, p.pos.x, p.pos.z, n.friend);
  }

  // ---- slow part, four times a second
  let slow = 0, bearing = 0, phaseShown = '', phaseTimer = 0, skyShown = '', roundName = 0;
  function pickNames() {
    const pos = player.pos, found = [];
    for (const p of PLACES) {
      const dx = p.pos[0] - pos.x, dz = p.pos[1] - pos.z, d = Math.hypot(dx, dz);
      if (d > 330 || d < p.r) continue;
      found.push({p, d, angle: Math.atan2(dx, -dz)});
    }
    found.sort((a, b) => a.d - b.d);
    const kept = [];
    for (const f of found) {
      if (Math.abs(turn(f.angle - bearing)) > 62 / DEG || kept.some(k => Math.abs(turn(k.angle - f.angle)) < 26 / DEG)) continue;
      if (kept.push(f) === names.length) break;
    }
    // A name keeps its element, so that it glides instead of jumping between slots.
    for (const n of names) { const at = kept.findIndex(k => k.p === n.place); if (at >= 0) { n.angle = kept[at].angle; kept.splice(at, 1); } else n.place = null; }
    for (const n of names) if (!n.place) { const k = kept.shift(); if (k) { n.place = k.p; n.angle = k.angle; say(n.n, k.p.short); } show(n.n, !!k); }
  }
  function texts() {
    const hour = clock.hour, sky = skyIcon(clock.weather, hour), [, line] = phaseAt(hour);
    say(time, clockText(hour));
    if (sky !== skyShown) { skyShown = sky; skyNode.replaceChildren(icon(sky)); }
    if (line !== phaseShown) {
      phaseShown = line;
      say(phase, line);
      phase.classList.remove('gone');
      clearTimeout(phaseTimer);
      phaseTimer = setTimeout(() => phase.classList.add('gone'), 14000);
    }
    show(fps, memory.get('fps', false));
    if (!fps.hidden) say(fps, ctx.stats.fps + ' fps');
    const mode = player.mode, wheels = mode === 'cycle' || mode === 'drive' || mode === 'ride';
    show(going, wheels && input.device !== 'touch' || mode === 'ride');
    if (wheels) {
      say(speed, String(Math.round(player.speed * 3.6)));
      const b = mode === 'ride' && sampleBuggy(player.buggyId, clock.now() / 1000);
      say(next, b ? b.stopped ? 'Stopped at ' + b.atStop.name : 'Next stop: ' + b.nextStop.name : '');
    }
    for (const [id, t] of tags) { const p = net.players.get(id); if (p) textFor(p, t); else dropTag(id); }
    for (const m of [...marks.values()]) {
      say(m.far, m.d === undefined ? '' : metres(m.d));
      m.node.style.visibility = m.d < 3.5 ? 'hidden' : '';
      if (m.kind === 'user' && m.d < 9) { clearMark(m.id); bus.emit('waypoint:clear', {id: m.id}); slip('You are here: ' + (m.label || 'your marker'), 'good'); }
    }
    untangle();
    pickNames();
    setMiniDots();
  }
  function setMiniDots() {
    if (mini.hidden) return;
    miniDots = [];
    for (const p of net.players.values()) {
      if (p.self) continue;
      let n = dots.get(p.id);
      if (!n) { n = h('i'); dots.set(p.id, n); mini.append(n); }
      n.friend = ui.people.isFriend(p.id);
      n.classList.toggle('friend', n.friend);
      miniDots.push([n, p]);
    }
    for (const [id, n] of dots) if (!net.players.has(id)) { n.remove(); dots.delete(id); }
  }

  let breathShown = 0;
  function update(dt) {
    const on = !!net.me;
    if (el.hidden === on) { el.hidden = !on; world.hidden = !on; }
    if (!on) return;
    bearing = Math.PI - ctx.cam.yaw;
    const {w: W, h: H, rem} = ui, deg = ((bearing * DEG) % 360 + 360) % 360;
    if ((slow -= dt) <= 0) { slow = .25; texts(); }
    if (el.classList.contains('off') && ui.hidden) return;
    tape.style.transform = `translate3d(${((180 - deg) / 15 * STONE * rem).toFixed(1)}px,0,0)`;
    for (const n of names) if (n.place) n.n.style.transform = `translate3d(${(turn(n.angle - bearing) * DEG / 15 * STONE * rem).toFixed(1)}px,0,0)`;
    if (tags.size || marks.size || net.players.size > 1) {
      camera.updateMatrixWorld();
      placeTags(W, H);
      placeMarks(W, H);
    }
    placeMini();
    const s = player.stamina, tired = player.mode === 'walk' && s < .9;
    if (tired !== breath._on) { breath._on = tired; breath.classList.toggle('on', tired); }
    if (tired && Math.abs(s - breathShown) > .006) { breathShown = s; breathLeft.style.transform = `translate3d(${((s - 1) * 100).toFixed(1)}%,0,0)`; if ((s < .25) !== breath._low) { breath._low = s < .25; breath.classList.toggle('low', breath._low); } }
  }

  drawKeys();
  setupMini();
  bus.on('device', setupMini);
  return {el, world, slip, marks, update, setupMini, clearAsk, refresh: () => { slow = 0; }, get bearing() { return bearing; }};
}
