// Emotes in a ring and quick lines in a list. Both close as soon as something is chosen.
import {h, icon, fill, clamp} from './kit.js';

const FALLBACK = ['Wave', 'Namaste', 'Clap', 'Cheer', 'Laugh', 'Point', 'Nod', 'Shrug'].map((name, index) => ({index, name, loop: false}));
const PER = 8;

export function createWheel(ui) {
  const {ctx, panels} = ui, {input, net, bus} = ctx;
  let lastPage = 0, lastSaid = 0;

  panels.register('emote', (data, panel) => {
    const all = ctx.chars?.emotes?.length ? ctx.chars.emotes : FALLBACK, once = all.filter(e => !e.loop), keep = all.filter(e => e.loop);
    const cut = (list, title) => Array.from({length: Math.ceil(list.length / PER)}, (_, i) => ({title, list: list.slice(i * PER, i * PER + PER)}));
    const pages = [...cut(once, 'Once'), ...cut(keep, 'Until you move')];
    let page = clamp(lastPage, 0, pages.length - 1), chosen = -1;
    const ring = h('div.wheelring', {role: 'menu', 'aria-label': 'Emotes'}), name = h('b.sign'), note = h('span'), say = h('button.btn.small', {onclick: () => { panel.close(); panels.open('say'); }}, icon('chat'), 'Say something');
    const flip = d => { page = lastPage = (page + d + pages.length) % pages.length; chosen = -1; draw(); ui.sound('ui-tap'); };
    const hub = h('div.wheelhub', {}, name, note, pages.length > 1 && h('div.flip', {}, h('button.shut', {'aria-label': 'Previous page', onclick: () => flip(-1)}, icon('back')), h('span', {}, ''), h('button.shut', {'aria-label': 'Next page', onclick: () => flip(1)}, icon('next'))));
    const run = i => { const e = pages[page].list[i]; if (!e) return; panel.close(); if (ctx.player.mode === 'ride' || ctx.player.mode === 'drive') return ui.toast('Not while the buggy is moving'); net.emote(e.index); };
    function draw() {
      const list = pages[page].list, n = Math.max(6, list.length), step = Math.PI * 2 / n;
      ring.replaceChildren();
      // Stones of a round kerb, green and white in turn.
      const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
      svg.setAttribute('viewBox', '-200 -200 400 400'); svg.setAttribute('aria-hidden', 'true');
      const at = (r, a) => (Math.sin(a) * r).toFixed(1) + ' ' + (-Math.cos(a) * r).toFixed(1);
      svg.innerHTML = Array.from({length: n}, (_, i) => { const a = (i - .5) * step + .012, b = (i + .5) * step - .012; return `<path data-i="${i}" class="${i % 2 ? 'odd' : ''} ${list[i] ? '' : 'none'}" d="M${at(104, a)}L${at(194, a)}A194 194 0 0 1 ${at(194, b)}L${at(104, b)}A104 104 0 0 0 ${at(104, a)}z"/>`; }).join('');
      // The whole stone answers, not only its word.
      svg.addEventListener('click', e => { const i = e.target.dataset?.i; if (i !== undefined) run(Number(i)); });
      ring.append(svg, ...list.map((e, i) => { const a = i * step, b = h('button.wheelitem', {role: 'menuitem', class: i % 2 ? 'odd' : '', data: {i}, onclick: () => run(i), onfocus: () => pick(i), onpointerenter: () => pick(i)}, input.device === 'keyboard' && h('small', {}, String(i + 1)), e.name); b.style.left = 50 + Math.sin(a) * 37.2 + '%'; b.style.top = 50 - Math.cos(a) * 37.2 + '%'; return b; }));
      const f = hub.querySelector('.flip>span'); if (f) f.textContent = `${page + 1} of ${pages.length}`;
      pick(-1);
    }
    function pick(i) {
      chosen = i;
      for (const p of ring.querySelectorAll('path')) p.classList.toggle('on', Number(p.dataset.i) === i);
      for (const b of ring.querySelectorAll('.wheelitem')) b.classList.toggle('on', Number(b.dataset.i) === i);
      name.textContent = pages[page].list[i]?.name ?? 'Emotes';
      note.textContent = pages[page].title;
    }
    draw();
    const el = h('div.wheel', {}, h('div.wheelbox', {}, ring, hub), net.can?.say && say);
    el.addEventListener('keydown', e => { const n = /^Digit([1-8])$/.exec(e.code); if (n) { e.preventDefault(); run(n[1] - 1); } if (e.code === 'KeyQ') flip(-1); if (e.code === 'KeyE') flip(1); });
    // The left stick points at a stone, A does it.
    panel.update = () => {
      if (input.device !== 'gamepad') return;
      const p = navigator.getGamepads?.().find(g => g?.connected && g.mapping === 'standard');
      if (!p || Math.hypot(p.axes[0], p.axes[1]) < .6) return;
      const n = Math.max(6, pages[page].list.length), i = (Math.round(Math.atan2(p.axes[0], -p.axes[1]) / (Math.PI * 2 / n)) + n) % n;
      if (i !== chosen && pages[page].list[i]) ring.querySelector(`.wheelitem[data-i="${i}"]`)?.focus();
    };
    return el;
  }, {label: 'Emotes', scrim: true});

  panels.register('say', (data, panel) => {
    const box = h('div.saylist.scroll', {role: 'menu', 'aria-label': 'Quick lines'}), note = h('p.muted', {role: 'status'});
    const send = i => {
      const left = 3000 - (performance.now() - lastSaid);
      if (left > 0) { note.textContent = 'One line every three seconds.'; return; }
      lastSaid = performance.now();
      net.say(i);
      panel.close();
    };
    if (!net.can?.say) fill(box, h('p', {}, 'Quick lines open soon. Until then, wave.'));
    else ui.lines.then(lines => fill(box, ...lines.map((l, i) => h('button.sayitem', {role: 'menuitem', data: i ? {} : {focus: ''}, onclick: () => send(i)}, input.device === 'keyboard' && i < 9 && h('kbd', {}, String(i + 1)), l.text)))).then(() => input.device !== 'touch' && box.querySelector('button')?.focus());
    const el = h('section.paper.side.say', {}, h('header.head', {}, h('h2.sign', {}, 'Say'), h('button.shut', {'aria-label': 'Close', onclick: panel.close}, icon('close'))), box, note);
    el.addEventListener('keydown', e => { const n = /^Digit([1-9])$/.exec(e.code); if (n && net.can?.say) { e.preventDefault(); send(n[1] - 1); } });
    return el;
  }, {label: 'Quick lines'});
  return {};
}
