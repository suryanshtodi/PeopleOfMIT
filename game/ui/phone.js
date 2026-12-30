// The phone: people, parties, missions, prints, notices and buggy times. One device, one page at a time.
import {h, icon, fill, say, clockText, plural, metres, memory} from './kit.js';
import {stars, homeSelect} from './missions.js';
import {forecast, notices} from './notices.js';
import {nextBuggy} from './map.js';
import {prints, save, fileName} from './photo.js';
import {roomName} from './menus.js';
import {place} from '../../shared/places.mjs';
import {BUGGY_STOP_WORLD, getBuggySchedule} from '../../shared/buggy.mjs';

export function createPhone(ui) {
  const {ctx, panels, people, sound} = ui, {bus, net, clock, input, player} = ctx;

  const APPS = [
    ['people', 'People', 'people', '#2b6ea3'], ['party', 'Party', 'leader', '#b03f27'], ['missions', 'Missions', 'ticket', '#8f5c00'], ['map', 'Map', 'map', '#11805b'],
    ['say', 'Say', 'chat', '#52359a'], ['photos', 'Photos', 'photo', '#13211b'], ['buggy', 'Buggies', 'buggy', '#0d6b4b'], ['notices', 'Notices', 'notice', '#75281a'],
    ['bag', 'Bag', 'bag', '#7a4d17'], ['card', 'My card', 'person', '#33597c'], ['camera', 'Camera', 'camera', '#46554d'], ['settings', 'Settings', 'settings', '#46554d']
  ];

  function device(data, panel, first) {
    const body = h('div.phonebody.scroll'), title = h('h2.sign'), backTo = h('button.shut', {'aria-label': 'Back', onclick: () => go(from())}, icon('back')), close = h('button.shut', {'aria-label': 'Put the phone away', onclick: panel.close}, icon('close'));
    const time = h('b'), bars = h('span'), top = h('div.phonetop', {'aria-hidden': 'true'}, time, bars), head = h('header.phonehead', {}, backTo, title, close), live = [];
    const el = h('section.phone', {}, h('div.screen', {}, top, head, body));
    let page = '', arg = null, next = 0;
    const from = () => page === 'person' ? 'people' : page === 'print' ? 'photos' : 'home';
    panel.back = () => { if (page === 'home' || page === first && first !== 'home') return false; go(from()); return true; };
    const error = text => { const e = body.querySelector('.error') ?? body.insertBefore(h('p.error', {role: 'alert'}), body.firstChild); e.textContent = text; sound('ui-error'); e.scrollIntoView({block: 'nearest'}); };
    const act = (glyph, text, run, cls = '') => { const b = h('button.btn.small', {class: cls, async onclick() { b.setAttribute('aria-busy', 'true'); try { await run(); } catch (e) { error(e.message); } finally { b.removeAttribute('aria-busy'); } }}, glyph && icon(glyph), text); return b; };

    function go(name, value = null, quiet) {
      if (name === 'map' || name === 'say' || name === 'bag' || name === 'settings') { panel.close(); return ui.open(name); }
      if (name === 'camera') { panel.close(); return ctx.cam.setMode('photo'); }
      page = name; arg = value; live.length = 0;
      const [text, ...rest] = PAGES[name](value);
      title.textContent = text;
      head.hidden = name === 'home' && input.device !== 'touch';                    // no Escape key on a phone, so the close button stays
      backTo.style.visibility = name === 'home' ? 'hidden' : '';
      el.dataset.page = name;
      fill(body, ...rest);
      body.scrollTop = 0;
      if (!quiet) { sound('ui-tap'); if (input.device !== 'touch') (body.querySelector('button,select,input') ?? backTo).focus({preventScroll: true}); }
    }
    const redraw = () => { if (['people', 'person', 'party', 'home'].includes(page) && !body.contains(document.activeElement?.closest?.('form'))) { const y = body.scrollTop, i = [...body.querySelectorAll('button')].indexOf(document.activeElement); go(page, arg, true); body.scrollTop = y; if (i >= 0) body.querySelectorAll('button')[i]?.focus({preventScroll: true}); } };

    // ---- people
    const face = id => { const n = people.name(id); return h('i.face', {style: `background:hsl(${id * 137 % 360} 34% 36%)`, 'aria-hidden': 'true'}, n.split(/\s+/).map(w => w[0]).slice(0, 2).join('').toUpperCase()); };
    const personRow = (id, note, ...acts) => h('li.personrow', {}, h('button.who', {onclick: () => go('person', id)}, face(id), h('span', {}, h('b', {}, people.name(id)), h('small', {}, note))), ...acts);
    const where = id => { const p = net.players.get(id); if (!p || p.pos.y < -100) return ''; const d = player.distanceTo(p.pos); return d < 6 ? 'right beside you' : metres(d) + ' away'; };
    const others = () => [...net.players.values()].filter(p => !p.self);

    const PAGES = {
      home() {
        const near = BUGGY_STOP_WORLD.map(s => [s, Math.hypot(s.wx - player.pos.x, s.wz - player.pos.z)]).sort((a, b) => a[1] - b[1])[0], eta = h('span'), big = h('strong.sign'), sky = forecast(clock, 2), ask = (net.account?.requests?.length ?? 0) + (people.party?.invitations?.length ?? 0);
        live.push(() => { say(big, clockText(clock.hour)); say(eta, nextBuggy(getBuggySchedule(clock.now() / 1000).find(s => s.id === near[0].id).etaSec)); });
        return ['Phone', h('div.lockclock', {}, big, h('p', {}, icon(sky[0].icon), sky[0].name + (sky[1].name === sky[0].name ? '' : ', ' + sky[1].name.toLowerCase() + ' later'))),
          h('button.widget', {onclick: () => go('buggy')}, icon('buggy'), h('span', {}, h('b', {}, near[0].name), h('small', {}, metres(near[1]) + ' from you')), eta),
          h('nav.apps', {'aria-label': 'Apps'}, ...APPS.filter(([id]) => id !== 'say' || net.can?.say).map(([id, label, glyph, tone]) => { const n = id === 'people' ? net.account?.requests?.length : id === 'party' ? people.party?.invitations?.length : 0; return h('button.app', {onclick: () => go(id), 'aria-label': n ? `${label}, ${n} new` : label}, h('i', {style: `background:${tone}`}, icon(glyph), n > 0 && h('em', {}, String(n))), h('span', {}, label)); }))];
      },
      people() {
        const a = net.account, asked = a?.requests ?? [], friends = a?.friends ?? [], here = others();
        const id = h('input', {type: 'number', min: 1, inputmode: 'numeric', placeholder: 'Player number', 'aria-label': 'Number of a player'}), form = h('form.addform', {async onsubmit(e) { e.preventDefault(); const n = Number(id.value); if (!n) return; try { await people.act('friend', n); ui.toast(people.isFriend(n) ? 'You are friends now' : 'Request sent', 'good'); id.value = ''; } catch (x) { error(x.message); } }}, id, h('button.btn.small', {type: 'submit'}, 'Ask'));
        return ['People', asked.length > 0 && h('h3', {}, 'Wants to be friends'), asked.length > 0 && h('ul.list', {}, ...asked.map(n => personRow(n, 'Player ' + n, act('', 'Accept', () => people.act('friend', n), 'go')))),
          h('h3', {}, `Here, ${roomName(net.room)}`), here.length ? h('ul.list', {}, ...here.sort((x, y) => player.distanceTo(x.pos) - player.distanceTo(y.pos)).map(p => personRow(p.id, [people.isFriend(p.id) && 'Friend', where(p.id), people.isMuted(p.id) && 'muted'].filter(Boolean).join(', ') || 'Here'))) : h('p.muted', {}, 'Just you and the crows. Other rooms may be livelier: look under Party.'),
          friends.length > 0 && h('h3', {}, 'Friends'), friends.length > 0 && h('ul.list', {}, ...friends.map(n => personRow(n, people.here(n) ? 'In this room' : 'Not in this room'))),
          h('h3', {}, 'Add by number'), h('p.muted', {}, `Yours is ${net.id}. Everybody finds it on My card.`), form];
      },
      person(id) {
        const p = net.players.get(id), info = p?.info ?? {}, friend = people.isFriend(id), blocked = net.account?.blocked?.includes(id), asked = net.account?.requests?.includes(id), mates = people.party?.party?.members?.includes(id);
        const line = [info.course, info.branch && info.branch !== 'Undecided' && info.branch, info.year && 'Year ' + info.year].filter(Boolean).join(', ');
        return [people.name(id), h('div.idline', {}, face(id), h('p', {}, h('b', {}, people.name(id)), h('small', {}, line || 'Player ' + id), h('small', {}, p ? where(id) : 'Not in this room'))), info.bio && h('p.quote', {}, info.bio),
          h('div.acts2', {}, !friend && !blocked && act('add', asked ? 'Accept' : 'Add friend', async () => { await people.act('friend', id); ui.toast(people.isFriend(id) ? `${people.name(id)} is a friend now` : 'Request sent', 'good'); }, 'go'),
            p && act('pin', 'Follow', () => { bus.emit('waypoint', {id: 'person-' + id, kind: 'person', player: id, x: p.pos.x, y: p.pos.y + 1, z: p.pos.z, label: people.name(id)}); panel.close(); }),
            friend && !p && act('door', 'Join their room', async () => { await people.partyAct({type: 'joinFriend', target: id}); ui.toast('You are in the same room now', 'good'); }), friend && !mates && act('leader', 'Invite to party', async () => { await people.partyAct({type: 'invite', target: id}); ui.toast('Invitation sent', 'good'); }),
            act('mute', people.isMuted(id) ? 'Unmute' : 'Mute', () => { people.mute(id, !people.isMuted(id)); go('person', id, true); }), blocked ? act('block', 'Unblock', () => people.act('unblock', id)) : act('block', 'Block', async () => { await people.act('block', id); ui.toast('Blocked. You will not see each other’s requests.'); }, 'danger')),
          h('details.more', {}, h('summary', {}, 'Report to the hosts'), reportForm(id))];
      },
      party() {
        const s = people.party, mine = s?.party, calls = s?.invitations ?? [], rooms = s?.rooms ?? [], lead = mine?.leader === net.id, friendsHere = (net.account?.friends ?? []).filter(id => !mine?.members.includes(id));
        if (!s) people.refresh();
        return ['Party and rooms', calls.length > 0 && h('ul.list', {}, ...calls.map(i => personRow(i.from, 'Invites you', act('', 'Join', () => people.partyAct({type: 'accept', invite: i.id}), 'go')))),
          mine ? [h('h3', {}, 'Your party'), h('ul.list', {}, ...mine.members.map(id => personRow(id, [id === mine.leader && 'Leads', id === net.id && 'you'].filter(Boolean).join(', ') || 'Member'))), h('p.muted', {}, lead ? 'When you change the room, everybody comes along.' : 'You move together when the leader changes the room.'), act('leave', 'Leave the party', () => people.partyAct({type: 'leave'}))]
            : [h('p', {}, 'A party stays together when it changes rooms.'), act('add', 'Start a party', () => people.partyAct({type: 'create'}), 'go')],
          mine && friendsHere.length > 0 && [h('h3', {}, 'Invite'), h('ul.list', {}, ...friendsHere.map(id => personRow(id, people.here(id) ? 'In this room' : 'Friend', act('', 'Invite', async () => { await people.partyAct({type: 'invite', target: id}); ui.toast('Invitation sent', 'good'); }))))],
          h('h3', {}, 'Rooms'), rooms.length ? h('ul.list', {}, ...rooms.map(r => h('li.roomrow', {}, h('span', {}, h('b', {}, roomName(r.room)), h('small', {}, r.count >= 16 ? 'Full' : r.count + ' of 16')), h('i.fillbar', {'aria-hidden': 'true'}, h('i', {style: `width:${r.count / 16 * 100}%`})), r.room === net.room ? h('em', {}, 'You are here') : act('', 'Go', async () => { await people.partyAct({type: 'move', room: r.room}); ui.toast('You are in ' + roomName(net.room)); people.refresh(); })))) : h('p.muted', {}, 'Looking for rooms')];
      },
      missions() {
        const list = ctx.play?.missions ?? [];
        return ['Missions', list.length ? h('ul.tickets', {}, ...list.map(m => h('li', {}, h('button.stub', {class: m.stars ? 'done' : '', disabled: m.unlocked === false, onclick: () => { panel.close(); ui.open('mission', {mission: m}); }}, h('span', {}, h('b.sign', {}, m.name), h('small', {}, `${place(m.place)?.short ?? 'Campus'}, about ${m.minutes} min`)), h('span.res', {}, m.unlocked === false ? icon('lock') : stars(m.stars ?? 0), h('small', {}, m.best || 'No try yet')))))) : h('p.muted', {}, 'No missions yet. The campus is still getting dressed.'),
          h('label.field.homefield', {}, 'Evening missions end at', homeSelect(ui))];
      },
      buggy() {
        const rows = BUGGY_STOP_WORLD.map(s => ({s, em: h('em')})), sorted = rows.slice().sort((a, b) => Math.hypot(a.s.wx - player.pos.x, a.s.wz - player.pos.z) - Math.hypot(b.s.wx - player.pos.x, b.s.wz - player.pos.z));
        live.push(() => { const by = getBuggySchedule(clock.now() / 1000); for (const r of rows) say(r.em, nextBuggy(by.find(b => b.id === r.s.id).etaSec)); });
        return ['Buggy times', h('p.muted', {}, 'Four buggies, one loop. Tap a stop to see it on the map.'), h('ul.list', {}, ...sorted.map(r => h('li', {}, h('button.stoprow', {onclick: () => { panel.close(); ui.open('map', {stop: r.s.id, cat: 'stop'}); }}, h('span', {}, h('b', {}, r.s.name), h('small', {}, r.s.sub)), r.em))))];
      },
      notices: () => ['Notices', ...notices(ui)],
      photos() {
        const grid = h('div.prints', {}, h('p.muted', {}, 'Opening the album'));
        prints.all().then(all => { if (!grid.isConnected) return; fill(grid, ...all.length ? all.map(p => { const url = URL.createObjectURL(p.blob); urls.push(url); return h('button.print', {'aria-label': `${p.place}, ${p.time}`, onclick: () => go('print', p)}, h('img', {src: url, alt: '', loading: 'lazy'})); }) : [h('div.nothing', {}, h('p', {}, h('b', {}, 'No pictures yet.')), h('p.muted', {}, 'Open the camera, find some good light, and shoot.'), h('button.btn.go', {onclick: () => go('camera')}, icon('camera'), 'Open the camera'))]); });
        return ['Photos', grid];
      },
      print(p) {
        const url = URL.createObjectURL(p.blob); urls.push(url);
        const file = new File([p.blob], fileName(p), {type: 'image/jpeg'}), can = navigator.canShare?.({files: [file]});
        return [p.place, h('img.bigprint', {src: url, alt: `Picture taken at ${p.place}, ${p.time}`}), h('p.muted', {}, `${p.time} on campus, ${p.w} x ${p.h}`), h('div.acts2', {}, act('save', 'Save as file', () => save(p), 'go'), can && act('up', 'Share', () => navigator.share({files: [file]}).catch(() => {})), act('trash', 'Delete', async () => { await prints.remove(p.id); go('photos'); }, 'danger'))];
      },
      card() {
        const a = net.account ?? {}, values = {};
        const f = (label, name, max, more = {}) => h('label.field', {}, label, values[name] = h('input', {type: 'text', name, maxlength: max, value: a[name] === 'Undecided' ? '' : a[name] ?? '', autocomplete: 'off', ...more}));
        const share = h('input', {type: 'checkbox', checked: !!a.shareYear}), form = h('form.cardform', {async onsubmit(e) {
          e.preventDefault();
          const b = form.querySelector('[type=submit]'); b.setAttribute('aria-busy', 'true');
          try { await net.post('/account', {type: 'profile', ...Object.fromEntries(Object.entries(values).map(([k, n]) => [k, n.value.trim()])), shareYear: share.checked, effects: a.effects !== false, shirt: a.shirt}); ui.toast('Your card is up to date', 'good'); } catch (x) { error(x.message); } finally { b.removeAttribute('aria-busy'); }
        }}, !a.collegeId && f('Name', 'name', 32), f('One line about you', 'bio', 160, {placeholder: 'Always late, always with chai'}), h('div.pair', {}, f('Course', 'course', 40, {placeholder: 'BTech'}), f('Branch', 'branch', 60, {placeholder: 'CSE'})), h('div.pair', {}, f('Year', 'year', 4, {placeholder: '2'}), h('label.tick', {}, share, 'Show my year')), h('button.btn.go', {type: 'submit'}, 'Save'));
        return ['My card', h('div.idcard', {}, face(net.id), h('p', {}, h('b.sign', {}, net.name || a.name), h('small', {}, 'Player number'), h('strong', {}, String(net.id)))), h('label.field.homefield', {}, 'Your hostel block', homeSelect(ui)), h('button.btn', {onclick: () => { panel.close(); ui.open('look'); }}, icon('shirt'), 'Change your look'), h('h3', {}, 'What others read'), form];
      }
    };
    function reportForm(id) {
      const REASONS = ['Rude name or text', 'Harassment', 'Cheating', 'Something else'], what = h('select', {'aria-label': 'What happened'}, ...REASONS.map(r => h('option', {}, r))), more = h('textarea', {rows: 3, maxlength: 400, placeholder: 'What happened, in a sentence or two', 'aria-label': 'Details'});
      const form = h('form.cardform', {async onsubmit(e) { e.preventDefault(); try { await people.act('report', id, {reason: what.value + (more.value.trim() ? ': ' + more.value.trim() : '')}); fill(form, h('p', {role: 'status'}, 'Thank you. The hosts will read it. You can also block this player.')); } catch (x) { error(x.message); } }}, h('label.field', {}, 'What happened', what), more, h('button.btn', {type: 'submit'}, 'Send the report'));
      return form;
    }

    const urls = [], offs = [bus.on('people', redraw), bus.on('account', redraw), bus.on('player:join', redraw), bus.on('player:leave', redraw)];
    panel.onclose = () => { for (const off of offs) off(); for (const u of urls) URL.revokeObjectURL(u); };
    panel.update = (dt, now) => { if (now < next) return; next = now + 500; say(time, clockText(clock.hour)); say(bars, net.status === 'online' ? 'MIT campus' : 'No signal'); for (const f of live) f(); };
    go(first === 'home' ? data.page ?? 'home' : first, null, true);
    panel.update(0, 1);
    people.refresh();
    return el;
  }
  panels.register('phone', (data, panel) => device(data, panel, 'home'), {label: 'Phone'});
  panels.register('people', (data, panel) => device(data, panel, 'people'), {label: 'People'});
  return {};
}
