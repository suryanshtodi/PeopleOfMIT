// Pause board, help, leaving and the site office (test tools of the owner).
import {h, icon, fill, memory, show, clockText} from './kit.js';
import {keycap, phaseAt} from './hud.js';
import {PLACES, CATEGORIES} from '../../shared/places.mjs';

export const roomName = room => room === 'studio' ? 'Private room' : 'Room ' + (/\d+/.exec(room ?? '')?.[0] ?? '');
export const shutButton = panel => h('button.shut', {'aria-label': 'Close', onclick: panel.close}, icon('close'));

const HELP = {
  keyboard: [['Walk', ['forward', 'left', 'back', 'right']], ['Look around', 'Mouse'], ['Run', ['sprint']], ['Jump', ['jump']], ['Use, sit, order, board', ['use']], ['First or third person', ['view']], ['Look over the other shoulder', ['shoulder']], ['Map', ['map']], ['Phone', ['phone']], ['Bag', ['bag']], ['People', ['people']], ['Emotes', ['emote']], ['Say a quick line', ['chat']], ['Photo mode', ['photo']], ['Horn', ['horn']], ['Free the mouse, menu', ['menu']]],
  gamepad: [['Walk', 'Left stick'], ['Look around', 'Right stick'], ['Run', ['sprint']], ['Jump', ['jump']], ['Use, sit, order, board', ['use']], ['First or third person', ['view']], ['Map', ['map']], ['Phone', ['phone']], ['People', ['people']], ['Bag', ['bag']], ['Emotes', ['emote']], ['Horn', ['horn']], ['Photo mode', ['photo']], ['Menu', ['menu']]],
  touch: [['Walk', 'Drag the ring on the left'], ['Run', 'Drag past the ring, or tap the runner'], ['Look around', 'Drag anywhere on the picture'], ['Jump', 'Large button on the right'], ['Use, sit, order, board', 'Tap the green board that appears'], ['Emotes and quick lines', 'Tap the hand'], ['Map, phone, menu', 'Buttons in the upper corner']]
};
const TIPS = [
  ['Getting around', 'Cycles stand at most blocks and nobody minds if you take one. Buggies wait nine seconds at every stop, and the map shows when the next one comes.'],
  ['Time', 'A campus day lasts 48 minutes and is the same for everybody. Hostels close at 11:30 PM, just like the real ones.'],
  ['Rain', 'It is Manipal, so it will rain. Buy an umbrella or run for the arcade.'],
  ['Missions', 'Yellow markers start one. You can also start any of them from your phone.'],
  ['People', 'Tap a name in the People list to add a friend, mute, block or report.']
];

export function createMenus(ui) {
  const {ctx, panels} = ui, {net, input, bus} = ctx;

  panels.register('pause', (data, panel) => {
    const go = (name, d) => () => { panel.close(); panels.open(name, d); };
    const item = (glyph, text, run, action) => h('li', {}, h('button', {onclick: run}, icon(glyph), text, action && input.device !== 'touch' && input.label(action) && keycap(input, action)));
    return h('nav.hallboard.board', {}, h('h2.sign', {}, 'The MIT Game'), h('p.sub', {}, `${roomName(net.room)}, ${net.players.size} of 16 here. It is ${clockText(ctx.clock.hour)}.`), h('ul', {},
      item('walk', 'Keep playing', panel.close), ctx.play?.active && item('flag', 'Stop this mission', () => { panel.close(); ctx.play.abort(); }),
      item('map', 'Map', go('map'), 'map'), item('phone', 'Phone', go('phone'), 'phone'), item('bag', 'Bag', go('bag'), 'bag'), item('camera', 'Photo mode', () => { panel.close(); ctx.cam.setMode('photo'); }, 'photo'),
      item('shirt', 'Your look', go('look')), item('settings', 'Settings', go('settings')), item('help', 'Help', go('help'), 'help'), ui.tools && item('tool', 'Site office', go('office')), item('leave', 'Leave the campus', go('leave'))),
      h('p.credits', {}, h('a', {href: '/public/world/CREDITS.txt', target: '_blank', rel: 'noopener'}, 'Credits')));
  }, {label: 'Menu', cover: true, scrim: true});

  panels.register('help', (data, panel) => {
    const list = HELP[input.device] ?? HELP.keyboard;
    return h('section.sheet.paper', {}, h('header.head', {}, h('h2.sign', {}, 'How to play'), shutButton(panel)), h('div.helpbody.scroll', {}, h('div', {}, h('h3', {}, 'Controls'), h('dl', {}, ...list.map(([what, how]) => h('div.line', {}, h('dt', {}, what), h('dd', {}, ...Array.isArray(how) ? how.map(a => keycap(input, a)) : [how])))),
      input.device === 'keyboard' && h('button.btn.small', {onclick: () => { panel.close(); panels.open('settings', {tab: 'controls'}); }}, 'Change keys')),
    h('div', {}, h('h3', {}, 'Good to know'), ...TIPS.map(([t, p]) => h('div.tip', {}, h('b', {}, t), h('p', {}, p))), h('button.btn.small', {onclick: () => { memory.set('steps', null); panel.close(); ui.steps.start(true); }}, 'Show the first steps again'))));
  }, {label: 'Help', cover: true, scrim: true});

  panels.register('leave', (data, panel) => h('section.card.paper', {}, h('h2.sign', {}, 'Leave the campus?'), h('p', {}, 'Your bag, friends and records are kept. You come back in at Student Plaza.'), h('footer.foot', {},
    h('button.btn.main', {async onclick(e) { e.currentTarget.setAttribute('aria-busy', 'true'); await net.leave(); location.href = net.hosted ? '/' : '/home'; }}, 'Leave'), h('button.btn', {data: {focus: ''}, onclick: panel.close}, 'Stay'))), {label: 'Leave', scrim: true});

  // ---- site office
  panels.register('office', (data, panel) => {
    const note = h('p', {role: 'status'}), tell = (text, bad) => { note.className = bad ? 'error' : 'muted'; note.textContent = text; };
    const run = (label, fn, cls = '') => { const b = h('button.btn.small', {class: cls, async onclick() { b.setAttribute('aria-busy', 'true'); tell(''); try { const text = await fn(); if (text) tell(text); } catch (e) { tell(e.message, true); } finally { b.removeAttribute('aria-busy'); } }}, label); return b; };
    const where = h('select', {'aria-label': 'Place'}, ...Object.entries(CATEGORIES).map(([cat, label]) => h('optgroup', {label}, ...PLACES.filter(p => p.cat === cat).map(p => h('option', {value: p.id}, p.name)))));
    const {clock} = ctx, hour = h('input', {type: 'range', min: 0, max: 23.9, step: .1, value: clock.hour, style: `--at:${clock.hour / 23.9 * 100}%`, 'aria-label': 'Hour on this screen', oninput: () => { hour.style.setProperty('--at', hour.value / 23.9 * 100 + '%'); clock.setOverride({hour: Number(hour.value)}); hourText.textContent = clockText(Number(hour.value)); }}), hourText = h('span', {}, clockText(clock.hour));
    const skies = {Clear: {rain: 0, wet: 0, cloud: .15, wind: .15, thunder: 0}, Drizzle: {rain: .28, wet: .6, cloud: .72, wind: .3, thunder: 0}, Shower: {rain: .75, wet: 1, cloud: .92, wind: .6, thunder: 0}, Storm: {rain: 1, wet: 1, cloud: 1, wind: .9, thunder: 1}};
    const sky = h('div.foot', {}, ...Object.entries(skies).map(([label, s]) => h('button.btn.small', {onclick: () => clock.setOverride(s)}, label)), h('button.btn.small', {onclick: () => { clock.setOverride(null); hour.value = clock.hour; hourText.textContent = clockText(clock.hour); }}, 'Real sky'));
    const solo = net.room === 'studio';
    return h('section.sheet.slim.paper', {}, h('header.head', {}, h('h2.sign', {}, 'Site office'), shutButton(panel)), h('div.officebody.scroll', {}, h('p.muted', {}, 'Tools for testing. Other players do not have them.'), note,
      h('h3', {}, 'Go to a place'), h('div.foot', {}, h('label.field', {style: 'flex:1'}, where), run('Go', async () => { await net.tools.visit(where.value); panel.close(); }, 'main'), h('button.btn.small', {onclick: () => { panel.close(); ctx.cam.setMode(ctx.cam.mode === 'fly' ? 'third' : 'fly'); ui.toast(ctx.cam.mode === 'fly' ? 'Flying. Open the site office to land.' : 'Back on your feet'); }}, icon('bird'), ctx.cam.mode === 'fly' ? 'Land' : 'Fly')),
      h('h3', {}, 'Hour and weather on this screen'), h('div.slide', {}, hour, hourText), sky,
      h('h3', {}, 'Bag'), h('div.foot', {}, run('Fill the bag', async () => { await net.tools.kit(); await net.post('/account'); return 'The bag is full: 1,000 Machaas, food and an umbrella.'; }), run('Clear food effects', async () => { await net.tools.recover(); return 'Fresh again.'; })),
      net.owner && [h('h3', {}, 'Room'), h('div.foot', {}, solo ? run('Join the others', async () => { await net.move('plaza-1'); return 'You are in Room 1.'; }) : run('Go to the private room', async () => { await net.tools.solo(); return 'You are alone in the private room.'; }))],
      !net.hosted && moderation(run, tell)));
  }, {label: 'Site office', cover: true, scrim: true});

  /** Reports and suspensions of a server on this network; its key is printed in the terminal. */
  function moderation(run) {
    const key = h('input', {type: 'password', autocomplete: 'off', placeholder: 'Printed in the terminal of the server'}), target = h('input', {type: 'number', min: 1, placeholder: 'Number of the account'}), list = h('ul.list');
    const ask = async body => {
      const r = await fetch('/admin', {method: 'POST', headers: {'content-type': 'application/json', 'x-plaza': '1', authorization: key.value}, body: JSON.stringify(body)}), d = await r.json().catch(() => ({}));
      if (!r.ok) throw Error(d.error || 'That did not work');
      return d;
    };
    const load = async () => { const all = (await ask({type: 'reports'})).filter(r => r.status === 'open'); fill(list, ...all.map(r => h('li.report', {}, h('p', {}, h('b', {}, `${ui.people.name(r.reporter)} about ${ui.people.name(r.target)} (${r.target}): `), r.reason), run('Resolve', async () => { await ask({type: 'resolve', id: r.id}); await load(); })))); return all.length ? '' : 'No open reports.'; };
    return h('details.more', {}, h('summary', {}, 'Moderation of this server'), h('label.field', {}, 'Moderator key', key), h('div.foot', {}, run('Load reports', load), run('Close the campus', async () => { await ask({type: 'toggle', open: false}); return 'Closed. Everybody was signed out.'; }), run('Open it again', async () => { await ask({type: 'toggle', open: true}); return 'Open.'; })), list,
      h('div.foot', {}, h('label.field', {style: 'flex:1'}, 'Account', target), run('Suspend', async () => { await ask({type: 'suspend', target: Number(target.value)}); return 'Suspended.'; }), run('Restore', async () => { await ask({type: 'restore', target: Number(target.value)}); return 'Restored.'; })));
  }
  return {};
}
