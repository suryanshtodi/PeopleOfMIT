// The wardrobe: choose a look. Options come from ctx.chars.looks; until characters exist there are only shirt colours.
import {h, icon, memory, fill, show} from './kit.js';
import {tabs} from './panels.js';
import {freeSide} from './stage.js';

const SHIRTS = [['charcoal', '#3a4144'], ['lilac', '#9a86b0'], ['terracotta', '#b9553c'], ['sage', '#6d9273'], ['navy', '#2f4a6b'], ['mustard', '#d29a35']];
// Sixteen groups are too many for one row of tabs: they are sorted onto six pages. Unknown groups land under Extras.
const PAGES = [['shoes', 'Shoes', /shoe|sock|sandal|feet/i, 'feet'], ['face', 'Face', /face|beard|brow|eye|glass/i, 'face'], ['hair', 'Hair', /hair/i, 'face'], ['bottom', 'Bottom', /bottom|trouser|skirt/i, 'body'],
  ['top', 'Top', /^top|pattern|second|shirt|kurta|jacket/i, 'top'], ['body', 'Body', /body|build|height|skin/i, 'body'], ['extras', 'Extras', /./, 'body']];
const ORDER = ['body', 'face', 'hair', 'top', 'bottom', 'shoes', 'extras'];

export function createLooks(ui) {
  const {ctx, stage, sound} = ui, {net} = ctx, saved = net.access().saved ?? {};
  let shirt = saved.shirt ?? 'charcoal';
  const real = () => ctx.chars?.looks?.length && ctx.chars.encode;
  let code = memory.get('look', saved.look ?? ''), tab = 'body';

  const looks = {
    get code() { if (!code && real()) code = ctx.chars.random(); return code; },
    get shirt() { return shirt; },
    get fresh() { return !memory.get('look'); },
    set(next) { code = next; stage.wear(code); },
    keep() { if (code) memory.set('look', code); },
    shuffle() { if (real()) looks.set(ctx.chars.random()); else shirt = SHIRTS[Math.floor(Math.random() * SHIRTS.length)][0]; },
    /** The options as tabs with swatches. */
    editor() {
      if (!real()) return h('div.wardrobe', {}, h('p.muted', {}, 'Shirt colour'), h('div.options', {role: 'radiogroup', 'aria-label': 'Shirt colour'}, ...SHIRTS.map(([id, colour]) => option({id, label: id[0].toUpperCase() + id.slice(1), swatch: colour}, id === shirt, () => { shirt = id; }))));
      const pages = new Map(ORDER.map(id => [id, []]));
      for (const g of ctx.chars.looks) pages.get(PAGES.find(p => p[2].test(g.id))[0]).push(g);
      const parts = () => ctx.chars.decode(looks.code), fits = (g, now) => g.options.filter(o => !o.only || o.only === now.body);
      /** Groups with nothing to choose stay away: one garment only, a beard on a feminine body, a second colour without a pattern. */
      const useful = (g, now) => fits(g, now).length > 1 && !(g.id === 'beard' && now.body === 'f') && !(g.id === 'secondcolour' && now.pattern === '0');
      const page = groups => {
        const now = parts(), rows = groups.map(g => {
          const box = h('div.options', {role: 'radiogroup', 'aria-label': g.label}), dots = g.options.every(o => o.swatch), many = !dots && g.options.length > 12;
          box.classList.toggle('dots', dots); box.classList.toggle('nums', many);
          box.append(...fits(g, now).map(o => option(o, now[g.id] === o.id, () => { looks.set(ctx.chars.encode({...parts(), [g.id]: o.id})); sync(); }, many)));
          return [g, h('section.pick', {}, h('h3', {}, g.label), box)];
        });
        const sync = () => { const next = parts(); for (const [g, el] of rows) show(el, useful(g, next)); };
        sync();
        return h('div.picks', {}, ...rows.map(q => q[1]));
      };
      const items = [...pages].filter(([, groups]) => groups.some(g => useful(g, {...parts(), pattern: '1'}))).map(([id, groups]) => ({id, label: PAGES.find(p => p[0] === id)[1], build: () => page(groups)}));
      const t = tabs(items, items.some(i => i.id === tab) ? tab : items[0].id, id => { tab = id; stage.shot(PAGES.find(p => p[0] === id)[3]); }, 'thin');
      looks.redraw = t.redraw;
      return h('div.wardrobe', {}, t.list, t.page);
    }
  };
  // One stop for the Tab key per group; arrow keys move inside it.
  function option(o, on, pick, short) {
    const b = h('button.option', {role: 'radio', 'aria-checked': String(!!on), 'aria-label': o.label, title: o.label, onclick: () => { for (const n of b.parentNode.children) { n.setAttribute('aria-checked', String(n === b)); n.tabIndex = n === b ? 0 : -1; } pick(); sound('ui-tap'); }, onkeydown(e) {
      const step = {ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1}[e.code];
      if (!step) return;
      e.preventDefault(); e.stopPropagation();
      const all = [...b.parentNode.children], next = all[(all.indexOf(b) + step + all.length) % all.length];
      next.focus(); next.click();
    }}, o.swatch && h('i.swatch', {style: 'background:' + o.swatch}), h('span', {}, short ? o.label.replace(/^\D+/, '') : o.label));
    b.tabIndex = on ? 0 : -1;
    return b;
  }

  // During the game: an avatar stands in front of the player, the camera turns to it.
  ui.panels.register('look', (data, panel) => {
    const before = looks.code, beforeShirt = shirt;
    looks.set(net.me?.info.look || looks.code);
    tab = 'body';
    stage.open({where: stage.near(), ...freeSide(ui)});
    stage.wear(looks.code);
    const error = h('p.error', {role: 'alert'}), box = h('div'), draw = () => fill(box, looks.editor());
    draw();
    const save = h('button.btn.main', {data: {focus: ''}, async onclick() {
      save.setAttribute('aria-busy', 'true');
      try {
        if (real()) await net.post('/account', {type: 'look', look: looks.code});
        else { const a = net.account ?? await net.post('/account'); await net.post('/account', {type: 'profile', shirt, shareYear: a.shareYear, effects: a.effects}); }
        looks.keep(); saved_ = true; panel.close();
        ui.toast('New look saved', 'good');
      } catch (e) { error.textContent = e.message; } finally { save.removeAttribute('aria-busy'); }
    }}, 'Wear this');
    let saved_ = false;
    panel.update = () => {};
    panel.onclose = () => { stage.close(); if (!saved_) { code = before; shirt = beforeShirt; } ctx.cam.snap(); };
    const card = h('section.paper.side.wardrobecard', {}, h('header.head', {}, h('h2.sign', {}, 'Your look'), h('button.btn.small', {onclick: () => { looks.shuffle(); draw(); sound('ui-tap'); }}, icon('dice'), 'Shuffle')), box, error, h('footer.foot', {}, save, h('button.btn', {onclick: panel.close}, 'Keep the old one')));
    const wrap = h('div.lookwrap', {}, card);
    stage.grab(wrap);
    stage.beside(card);
    return wrap;
  }, {label: 'Your look', cover: true});
  return looks;
}
