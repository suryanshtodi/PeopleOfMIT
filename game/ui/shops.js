// Counters, desks, boards and hostel doors: the painted menu, the receipt that comes out of it, and the bag.
import {h, icon, fill, say, clockText, plural, metres} from './kit.js';
import {shutButton} from './menus.js';
import {notices} from './notices.js';
import {nextBuggy} from './map.js';
import {place, nearestPlace} from '../../shared/places.mjs';
import {BUGGY_STOP_WORLD, getBuggySchedule} from '../../shared/buggy.mjs';
import {placeKind, keycap} from './hud.js';

// The canteen of the plaza, for servers that do not know the separate menus yet.
const OLD = {title: 'Chai & Noodles', line: 'The plaza canteen. Steam, noise and the best view of everybody else.', open: true, items: [
  {id: 'chai', name: 'Chai', price: 10, note: 'Small glass, strong', veg: true, kind: 'drink'}, {id: 'noodles', name: 'Masala noodles', price: 15, note: 'Two minutes, allegedly', veg: true, kind: 'food'}, {id: 'umbrella', name: 'Umbrella', price: 90, note: 'Yours for good. You will need it', kind: 'thing'}]};
const DESKS = {
  'ab3-desk': ['The desk is staffed until five. Attendance questions go to your class teacher, politely.', 'ab3'],
  'ab4-desk': ['Project labs are upstairs. Visitors look at the prototypes on the ground floor and touch nothing.', 'ab4'],
  'ab5-desk': ['Lost in AB5 is normal. Room numbers start with the floor, then the wing, then hope.', 'ab5']
};
const DOOR = ['No rooms to visit yet, only the front of the house. The reception waves at you.', 'The warden looks up, then down at the register again.', 'Slippers in a row, a cat on the step, somebody’s washing in the rain.', 'Someone upstairs plays the same song for the ninth time.'];

/** The menus give '7:00 to 9:45, 12:00 to 14:30'; the board says what matters now, in the clock's own words. */
function hoursText(menu, shut, hour) {
  const number = t => { const [a, b] = String(t).split(':').map(Number); return a + (b || 0) / 60; };
  if (shut) return menu.opens ? 'Closed now. Opens at ' + clockText(number(menu.opens)) : 'Closed now';
  const now = menu.hours.split(', ').map(part => part.split(' to ').map(number)).find(([a, b]) => a < b ? hour >= a && hour < b : hour >= a || hour < b);
  return !now ? menu.hours : now[1] - now[0] >= 24 || now[0] === now[1] ? 'Open day and night' : 'Open until ' + clockText(now[1] % 24);
}

export function createShops(ui) {
  const {ctx, panels, sound} = ui, {bus, net, clock, input} = ctx;
  let menus = null;
  import('../../shared/menus.mjs').then(m => { menus = m; }).catch(() => {});
  const live = () => menus && net.can?.menus, item = id => menus?.itemById?.(id) ?? OLD.items.find(i => i.id === id) ?? {id, name: id[0].toUpperCase() + id.slice(1), kind: 'food'};
  const veg = i => i.veg === undefined ? null : h('i.veg', {class: i.veg ? '' : 'non', role: 'img', 'aria-label': i.veg ? 'Vegetarian' : 'Not vegetarian', title: i.veg ? 'Vegetarian' : 'Not vegetarian'});
  const verb = i => i.kind === 'drink' ? 'Drink' : 'Eat';

  /** Both steps of the server: a price that holds for a minute, then the payment. Throws a readable error. */
  async function confirm(intent) {
    const result = await net.post('/confirm', {intent: intent.id});
    if (result.error) throw Error(result.error);
    return result;
  }
  async function use(id) {
    await confirm(await net.post('/intent', {type: 'use', item: id}));
    panels.closeAll();
    sound(item(id).kind === 'drink' ? 'drink' : 'eat');
  }

  // ---- the painted menu
  panels.register('shop', ({spot}, panel) => {
    const menu = live() ? menus.menuFor(spot, clock.hour) : spot.id === 'plaza-canteen' ? OLD : null, at = place(spot.place) ?? nearestPlace(spot.x, spot.z);
    const slot = h('div.receiptslot', {'aria-live': 'polite'}), purse = h('span'), drawPurse = () => { purse.textContent = net.account ? `${net.account.balance} Machaas` : ''; };
    drawPurse();
    const off = bus.on('account', drawPurse);
    panel.onclose = off;
    const title = menu?.title ?? spot.label, shut = menu && !menu.open;
    let last = null;
    const cancel = back => { slot.replaceChildren(); panel.back = null; if (back) last?.focus(); };
    const slip = (...rest) => { fill(slot, h('section.receipt.paper.torn', {}, h('p.shopname', {}, title), h('p.shopline', {}, at?.name ?? 'MIT Manipal', h('br'), 'Day ' + clock.day % 1000 + ', ' + clockText(clock.hour)), ...rest)); panel.back = () => { cancel(true); return true; }; };
    const money = (label, value, cls = '') => h('p.money', {class: cls}, h('span', {}, label), h('b', {}, value));

    async function order(i, button) {
      last = button;
      button.setAttribute('aria-busy', 'true');
      let intent;
      try { intent = await net.post('/intent', {type: 'purchase', item: i.id}); } catch (e) { slip(h('p.error', {role: 'alert'}, e.message), h('button.btn.small', {onclick: () => cancel(true)}, 'All right')); sound('ui-error'); slot.querySelector('button').focus(); return; } finally { button.removeAttribute('aria-busy'); }
      const price = intent.price ?? i.price, have = net.account?.balance ?? 0, short = have < price;
      const pay = h('button.btn.main', {disabled: short, async onclick() {
        pay.setAttribute('aria-busy', 'true');
        try { done(i, price, await confirm(intent)); } catch (e) { error.textContent = e.message; sound('ui-error'); pay.removeAttribute('aria-busy'); pay.disabled = true; }
      }}, `Pay ${price}`), error = h('p.error', {role: 'alert'}, short ? `You have ${have}. The ATM at Food Court 1 gives 30 a day, and missions pay too.` : '');
      slip(money(i.name, price + '/-'), h('hr'), money('Total', price + '/-', 'total'), money('Left after that', String(have - price)), error, h('div.foot', {}, pay, h('button.btn', {onclick: () => cancel(true)}, short ? 'Back' : 'Not now')));
      sound('ui-tap');
      (short ? slot.querySelector('.btn:not(.main)') : pay).focus();
    }
    function done(i, price, result) {
      const count = result.inventory?.[i.id] ?? 0, eat = i.kind === 'food' || i.kind === 'drink', error = h('p.error', {role: 'alert'});
      const now = eat && h('button.btn.go', {async onclick() { now.setAttribute('aria-busy', 'true'); try { await use(i.id); } catch (e) { error.textContent = e.message; now.removeAttribute('aria-busy'); } }}, verb(i) + ' it now');
      slip(money(i.name, price + '/-', 'total'), h('p', {}, result.served || (eat ? count > 1 ? `In your bag. That makes ${count}.` : 'In your bag.' : i.kind === 'thing' ? 'It is yours now.' : 'Thank you, come again.')), h('span.stamp', {'aria-hidden': 'true'}, 'Paid'), error, h('div.foot', {}, now, h('button.btn', {onclick: () => cancel(true)}, eat ? 'Keep it for later' : 'Good')));
      sound('coin');
      slot.querySelector('.btn').focus();
    }

    const rows = menu?.items.map(i => h('li', {}, h('button.menurow', {disabled: shut, onclick: e => order(i, e.currentTarget)}, veg(i) ?? h('i.veg.no'), h('span.what', {}, h('b', {}, i.name), i.note && h('small', {}, i.note)), h('span.price', {}, i.price ? i.price + '/-' : 'Free'))));
    return h('div.shopwrap', {}, h('section.menuboard.board', {}, h('header', {}, h('h2.sign', {}, title), shutButton(panel)),
      menu?.line && h('p.line1', {}, menu.line), menu?.hours && h('p.hours', {}, icon('clock'), h('span', {title: menu.hours}, hoursText(menu, shut, ctx.clock.hour))),
      rows?.length ? h('ul.menu.scroll', {}, ...rows) : h('div.soon', {}, h('p', {}, h('b', {}, 'Opening soon.')), h('p', {}, 'The shutter is half down and somebody is still painting the menu. The plaza canteen already serves chai.')),
      h('footer', {}, icon('wallet'), purse, h('button.btn.small', {onclick: () => { panel.close(); ui.open('bag'); }}, icon('bag'), 'Bag'))), slot);
  }, {label: 'Counter', cover: true, scrim: false});

  // ---- the bag
  panels.register('bag', (data, panel) => {
    const body = h('div.bagbody.scroll'), error = h('p.error', {role: 'alert'});
    const act = (label, fn, cls = '') => { const b = h('button.btn.small', {class: cls, async onclick() { b.setAttribute('aria-busy', 'true'); error.textContent = ''; try { await fn(); } catch (e) { error.textContent = e.message; sound('ui-error'); } finally { b.removeAttribute('aria-busy'); } }}, label); return b; };
    function draw() {
      const a = net.account;
      if (!a) return fill(body, h('p.muted', {}, 'Looking into the bag'));
      const things = Object.entries(a.inventory ?? {}).filter(([, n]) => n > 0).map(([id, n]) => [item(id), n]), open = a.equipped === 'umbrella';
      fill(body, h('div.purse', {}, icon('wallet'), h('b.sign', {}, String(a.balance)), h('span', {}, 'Machaas')),
        things.length ? h('ul.list.things', {}, ...things.map(([i, n]) => h('li', {}, h('span.thingface', {class: i.kind}, icon(i.id === 'umbrella' ? 'umbrella' : i.kind === 'drink' ? 'cup' : i.kind === 'thing' ? 'star' : 'food')), h('span', {}, h('b', {}, i.name), h('small', {}, i.kind === 'thing' ? 'Yours for good' : plural(n, i.kind === 'drink' ? 'cup' : 'portion'))),
          i.id === 'umbrella' ? act(open ? 'Fold' : 'Open', () => net.post('/account', {type: 'equip', item: open ? 'none' : 'umbrella'}), open ? '' : 'go') : i.kind !== 'thing' && act(verb(i), () => use(i.id), 'go')))) : h('div.nothing', {}, h('p', {}, h('b', {}, 'Nothing in here but an old bus ticket.')), h('p.muted', {}, 'Order at any counter with a green board. Chai at the plaza canteen costs 10.')),
        error, a.ledger?.length > 0 && [h('h3', {}, 'Receipts'), h('ol.ledger', {}, ...a.ledger.slice(-6).reverse().map(l => h('li', {}, h('span', {}, item(l.reason).name), h('b', {class: l.amount > 0 ? 'plus' : ''}, (l.amount > 0 ? '+' : '') + l.amount))))]);
    }
    draw();
    panel.onclose = bus.on('account', draw);
    net.post('/account').catch(() => {});
    return h('section.paper.side.bag', {}, h('header.head', {}, h('h2.sign', {}, 'Your bag'), shutButton(panel)), body);
  }, {label: 'Your bag'});

  // ---- cards: hostel doors, desks, cash machine, bus stops
  const card = (panel, title, sub, body, acts) => h('section.card.board', {}, h('header.head', {}, h('div', {}, h('h2.sign', {}, title), sub && h('p.muted', {}, sub)), shutButton(panel)), ...[].concat(body), h('footer.foot', {}, ...[].concat(acts)));
  const p = text => h('p', {}, text);
  panels.register('door', ({spot}, panel) => {
    const id = String(spot.block ?? '').toLowerCase(), at = place('b' + parseInt(id)), mine = ui.home() === id, night = clock.hour >= 23.5 || clock.hour < 6;
    return card(panel, spot.label, at ? placeKind(at) : '', [p(night ? 'The door is shut for the night. A bulb hums over the register.' : DOOR[(parseInt(id) || 0) % DOOR.length]), h('dl', {}, h('div.line', {}, h('dt', {}, 'Punch-in'), h('dd', {}, '9:30 to 11:30 PM')), h('div.line', {}, h('dt', {}, 'Visitors'), h('dd', {}, '4:00 to 6:00 PM, reception')))],
      [mine ? h('p', {}, h('b', {}, 'This is your block. Evening missions end here.')) : id && h('button.btn.main', {onclick: () => { ui.setHome(id); ui.toast(spot.label + ' is your block now', 'good'); panel.close(); }}, 'Make this my block'), h('button.btn', {onclick: panel.close}, 'Back')]);
  }, {label: 'Hostel entrance'});

  panels.register('desk', ({spot}, panel) => {
    const name = spot.name ?? spot.label;
    if (/atm/.test(spot.id)) {
      const day = new Intl.DateTimeFormat('en-CA', {timeZone: 'Asia/Kolkata'}).format(new Date()), taken = net.account?.refillDay === day, note = h('p', {role: 'status'}, taken ? 'You had today’s money already. The next 30 come after midnight, real time.' : 'Your account gives 30 Machaas a day.');
      const take = !taken && h('button.btn.main', {async onclick() { take.setAttribute('aria-busy', 'true'); try { await confirm(await net.post('/intent', {type: 'refill'})); note.textContent = `Here you are. You have ${net.account.balance} Machaas now.`; sound('coin'); take.remove(); } catch (e) { note.textContent = e.message; sound('ui-error'); take.removeAttribute('aria-busy'); } }}, 'Take 30');
      return card(panel, 'ATM', net.account ? `Balance: ${net.account.balance} Machaas` : '', note, [take, h('button.btn', {onclick: panel.close}, 'Back')]);
    }
    if (/^st-stop/.test(spot.id)) {
      const near = BUGGY_STOP_WORLD.map(s => [s, Math.hypot(s.wx - spot.x, s.wz - spot.z)]).sort((a, b) => a[1] - b[1])[0][0], i = BUGGY_STOP_WORLD.indexOf(near), rows = [0, 1, 2, 3].map(k => BUGGY_STOP_WORLD[(i + k) % BUGGY_STOP_WORLD.length]);
      const list = h('ol.stoplist', {}, ...rows.map((s, k) => h('li', {class: k ? '' : 'here'}, h('b', {}, s.name), h('span', {}, s.sub), h('em'))));
      const draw = () => { const by = getBuggySchedule(clock.now() / 1000); rows.forEach((s, k) => say(list.children[k].lastChild, k ? '' : nextBuggy(by.find(b => b.id === s.id).etaSec))); };
      draw();
      let next = 0;
      panel.update = (dt, now) => { if (now > next) { next = now + 500; draw(); } };
      return card(panel, near.name, 'Buggy stop. Buggies wait nine seconds', list, [h('button.btn.main', {onclick: () => { panel.close(); ui.open('map', {stop: near.id, cat: 'stop'}); }}, icon('map'), 'All stops'), h('button.btn', {onclick: panel.close}, 'Back')]);
    }
    const [text, id] = DESKS[spot.id] ?? [], at = place(id) ?? nearestPlace(spot.x, spot.z);
    return card(panel, name, at && at.name !== name ? at.name : '', [p(text ?? at?.desc ?? 'Nobody at the desk right now.')], [h('button.btn.main', {onclick: () => { panel.close(); ui.open('map', at ? {place: at.id} : {}); }}, icon('map'), 'Show the map'), h('button.btn', {onclick: panel.close}, 'Back')]);
  }, {label: 'Desk'});

  panels.register('board', (data, panel) => h('section.noticeboard', {}, h('header', {}, h('h2.sign', {}, 'Student Plaza notices'), shutButton(panel)), h('div.pins.scroll', {}, ...notices(ui))), {label: 'Notice board', cover: true, scrim: true});

  const OPEN = {shop: 'shop', door: 'door', info: 'desk', board: 'board'};
  bus.on('spot:use', event => {
    const {spot} = event;
    if (event.handled) return;
    if (spot.kind === 'view') { event.handled = true; ctx.cam.setMode('photo'); ui.toast(`${spot.label}. A good place for a picture.`); return; }
    if (!OPEN[spot.kind]) return;
    event.handled = true;
    ui.open(OPEN[spot.kind], {spot});
  });
  return {item, use, live, metres};
}
