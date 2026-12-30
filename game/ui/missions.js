// Missions as hall tickets: the same slip offers the run, and comes back stamped with the result.
import {h, icon, say, show, fill, clamp, timer} from './kit.js';
import {place} from '../../shared/places.mjs';
import {snippet} from './mapdraw.js';

export const stars = (n, cls = '') => h('span.stars', {class: cls, role: 'img', 'aria-label': `${n} of 3 stars`}, ...[1, 2, 3].map(i => icon(i <= n ? 'star' : 'staroff', i <= n ? 'on' : '')));
export const row = (label, ...value) => h('div.line', {}, h('dt', {}, label), h('dd', {}, ...value));

/** Chooses one of a few options; a real radio group. */
export function choice(label, options, value, onpick) {
  const g = h('div.choice', {role: 'radiogroup', 'aria-label': label}), buttons = options.map(o => h('button.btn.small', {role: 'radio', 'aria-checked': String(o.id === value), onclick: () => { buttons.forEach((b, i) => b.setAttribute('aria-checked', String(options[i].id === o.id))); onpick(o.id); }}, o.swatch && h('i.swatch', {style: `background:${o.swatch}`}), o.label));
  g.append(...buttons);
  return g;
}
/** Own hostel block: Perm Time, Gate Run and First Day end there. */
export function homeSelect(ui) {
  const list = ui.homes(), s = h('select', {name: 'home', 'aria-label': 'Your hostel block', onchange: () => ui.setHome(s.value)}, ...list.map(o => h('option', {value: o.id}, o.label)));
  s.value = ui.home() ?? '';
  return s;
}

export function createMissions(ui) {
  const {ctx, sound, panels} = ui, {bus, input} = ctx;

  // ---- the ticket
  function records(mission, variant, box) {
    fill(box, h('p.muted', {}, 'Looking up the records'));
    Promise.resolve(ctx.play?.records?.(mission.id, variant) ?? []).then(list => {
      if (!list.length) return fill(box, h('p.muted', {}, 'Nobody has finished this yet. The first line is free.'));
      fill(box, h('ol.records', {}, ...list.map((r, i) => h('li', {class: r.self ? 'self' : ''}, h('b', {}, r.rank ? String(r.rank) : r.rank === 0 ? '' : String(i + 1)), h('span', {}, r.name), r.stars !== undefined && stars(r.stars), h('em', {}, String(r.value))))));
    }).catch(error => fill(box, h('p.error', {}, error.message)));
  }
  function ticket(mission, {title, body, foil, cls = ''}) {
    const map = snippet(document.createElement('canvas'), mission, [132, 156], 150);
    return h('section.ticket', {class: cls}, h('div.paper.main', {}, h('header', {}, h('div.photo', {}, map), h('div', {}, h('p.form', {}, 'Hall ticket'), h('h2.sign', {}, title), ...[].concat(body.top ?? []))), ...[].concat(body.rest)), h('div.paper.foil', {}, ...foil));
  }

  panels.register('mission', ({mission}, panel) => {
    let variant = mission.variant;
    const best = h('span'), box = h('div.recordbox'), more = h('button.btn.small.bare', {'aria-expanded': 'false', onclick: () => { const open = box.hidden; box.hidden = !open; more.setAttribute('aria-expanded', String(open)); if (open) records(mission, variant, box); }}, 'Records');
    box.hidden = true;
    const drawBest = () => { const v = mission.variants?.find(v => v.id === variant), text = v ? v.best : mission.best; fill(best, text || 'No try yet', ' ', mission.stars ? stars(mission.stars, 'small') : ''); };
    drawBest();
    const begin = () => { panels.closeAll(); ctx.play.start(mission.id, mission.variants?.length ? {variant} : {}); };
    return ticket(mission, {title: mission.name, body: {top: h('p', {}, mission.line), rest: [
      h('dl', {}, row('Starts at', place(mission.place)?.name ?? 'Here'), row('Takes', `about ${mission.minutes} min`), row('Best', best),
        mission.variants?.length > 0 && row('Route', choice('Route', mission.variants, variant, id => { variant = id; drawBest(); if (!box.hidden) records(mission, variant, box); })),
        mission.usesHome && row('Your block', homeSelect(ui))), more, box]},
    foil: [h('div', {}, h('p.sign.tagline', {}, mission.tag ?? 'Mission'), mission.stars > 0 && stars(mission.stars, 'big')), h('div.acts', {}, mission.unlocked === false ? h('p.muted', {}, icon('lock'), ' Not open yet') : h('button.btn.main', {data: {focus: ''}, onclick: begin}, 'Start'), h('button.btn', {onclick: panel.close}, 'Not now'))]});
  }, {label: 'Mission', scrim: true});

  panels.register('result', ({mission, result, title, lines, stars: n, best, isBest}, panel) => {
    const won = result === 'win', stopped = result === 'abort';
    const mark = stopped ? null : h('span.stamp', {class: won ? '' : 'dt', 'aria-hidden': 'true'}, won ? 'Present' : 'DT');
    return ticket(mission, {title, cls: won ? 'won' : 'late', body: {top: h('p', {}, mission.name), rest: [
      h('dl', {}, ...(lines ?? []).map(l => row(l.label, String(l.value))), best ? row('Best', String(best), isBest && h('b.new', {}, 'New best')) : null), mark]},
    foil: [stopped ? h('p.sign.tagline', {}, 'Stopped') : stars(n ?? 0, 'big'), h('div.acts', {}, h('button.btn.main', {data: {focus: ''}, onclick: () => { panels.closeAll(); ctx.play.restart?.(); }}, 'Again'), h('button.btn', {onclick: panel.close}, 'Close'))]});
  }, {label: 'Result', scrim: true});

  // ---- on screen while it runs
  const objective = h('p.goal'), detail = h('p.detail'), steps = h('div.stones', {hidden: true}), meters = h('div.meters');
  const task = h('div.task.board', {hidden: true}, objective, detail, steps, meters);
  const time = h('span.time'), score = h('b'), scoreLabel = h('small'), scoreBox = h('span.score', {hidden: true}, score, scoreLabel), dial = h('div.dial.cut', {hidden: true}, time, scoreBox);
  const count = h('div.count.cut', {'aria-live': 'assertive'}), flash = h('p.flash.cut', {role: 'status'}), live = h('p.sr', {'aria-live': 'polite'});
  const el = h('div.mhud', {}, task, dial, count, flash, live);
  ui.root.append(el);
  let state = null, since = 0, bars = new Map(), flashTimer = 0, tenths = -1;

  bus.on('mission:offer', ({mission}) => { if (!panels.isOpen) panels.open('mission', {mission}); });
  bus.on('mission:start', ({mission}) => {
    panels.closeAll();
    state = {mission}; since = performance.now(); bars.clear();
    meters.replaceChildren(); count.textContent = ''; flash.textContent = '';
    say(objective, mission.name); say(detail, ''); show(detail, false); show(steps, false); show(scoreBox, false); say(time, '');
    show(task, true); show(dial, true);
    ui.root.toggleAttribute('data-mission', true);
  });
  bus.on('mission:count', ({n}) => {
    const b = h('span', {class: n ? '' : 'go'}, n ? String(n) : 'Go');
    count.replaceChildren(b);
    setTimeout(() => b.remove(), n ? 980 : 800);
  });
  bus.on('mission:hud', data => {
    if (!state) return;
    Object.assign(state, data);
    if ('time' in data || 'timer' in data) { since = performance.now(); tenths = -1; }
    if ('objective' in data) { say(objective, data.objective ?? ''); say(live, data.objective ?? ''); }
    if ('detail' in data) { say(detail, data.detail ?? ''); show(detail, !!data.detail); }
    if ('score' in data || 'scoreLabel' in data) { show(scoreBox, !!state.score || !!state.scoreLabel && state.score !== undefined && state.score !== null); say(score, String(state.score ?? '')); say(scoreLabel, ' ' + (state.scoreLabel || 'points')); }
    if ('step' in data || 'steps' in data) {
      const all = state.steps ?? 0;
      show(steps, all > 1);
      if (steps.children.length !== all) fill(steps, ...Array.from({length: Math.min(all, 24)}, () => h('i')));
      [...steps.children].forEach((n, i) => n.classList.toggle('on', i < (state.step ?? 0)));
      steps.setAttribute('aria-label', `Step ${state.step} of ${all}`);
    }
    for (const m of data.meters ?? []) {
      let b = bars.get(m.id);
      if (!b) { const run = h('i'), label = h('span'); b = {run, label, box: h('div.meter', {}, label, h('div.rail', {}, run))}; bars.set(m.id, b); meters.append(b.box); }
      say(b.label, m.label ?? '');
      b.run.style.transform = `translate3d(${((clamp(m.value ?? 0, 0, 1) - 1) * 100).toFixed(1)}%,0,0)`;
      b.box.classList.toggle('warn', !!m.warn);
    }
    if (data.meters) for (const [id, b] of bars) if (!data.meters.some(m => m.id === id)) { b.box.remove(); bars.delete(id); }
  });
  bus.on('mission:flash', ({text, kind}) => {
    clearTimeout(flashTimer);
    flash.className = 'flash cut ' + (kind ?? 'info');
    flash.textContent = '';
    void flash.offsetWidth;                                   // restarts the short animation
    flash.textContent = text;
    flash.classList.add('on');
    flashTimer = setTimeout(() => { flash.textContent = ''; }, 1700);
  });
  bus.on('mission:end', data => {
    state = null;
    show(task, false); show(dial, false); count.textContent = '';
    ui.root.toggleAttribute('data-mission', false);
    if (data.result === 'abort' && !data.lines?.length) return ui.toast(data.title || 'Mission stopped', 'info');
    sound(data.result === 'win' ? 'ui-reward' : 'ui-error');
    ui.panels.closeAll();
    ui.open('result', data);
  });

  return {
    stars,
    get running() { return !!state; },
    update(now) {
      if (!state?.timer) { if (state && !dial._quiet) { dial._quiet = true; say(time, ''); } return; }
      dial._quiet = false;
      const past = (now - since) / 1000, t = Math.max(0, state.timer === 'down' ? state.time - past : state.time + past), urgent = state.timer === 'down' && t < 10, part = Math.floor(t * 10);
      if (part === tenths) return;
      tenths = part;
      say(time, timer(t, state.timer === 'up' || urgent));
      if (urgent !== dial._urgent) { dial._urgent = urgent; dial.classList.toggle('urgent', urgent); }
    }
  };
}
