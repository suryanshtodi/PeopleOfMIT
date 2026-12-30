// The wardrobe: choose a look. Options come from ctx.chars.looks; until characters exist there are only shirt colours.
import {h, icon, memory, fill} from './kit.js';
import {tabs} from './panels.js';
import {freeSide} from './stage.js';

const SHIRTS = [['charcoal', '#3a4144'], ['lilac', '#9a86b0'], ['terracotta', '#b9553c'], ['sage', '#6d9273'], ['navy', '#2f4a6b'], ['mustard', '#d29a35']];
const SHOT = [[/hair|face|skin|eye|glass|beard|head|cap|brow|ear/i, 'face'], [/top|shirt|kurta|jacket|upper|bag|colou?r/i, 'top'], [/shoe|feet|foot|sock|sandal/i, 'feet']];

export function createLooks(ui) {
  const {ctx, stage, sound} = ui, {net} = ctx, saved = net.access().saved ?? {};
  let shirt = saved.shirt ?? 'charcoal';
  const real = () => ctx.chars?.looks?.length && ctx.chars.encode;
  let code = memory.get('look', saved.look ?? '');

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
      const page = group => {
        const parts = ctx.chars.decode(looks.code), box = h('div.options', {role: 'radiogroup', 'aria-label': group.label});
        box.classList.toggle('dots', group.options.every(o => o.swatch));
        box.append(...group.options.map(o => option(o, parts[group.id] === o.id, () => { looks.set(ctx.chars.encode({...ctx.chars.decode(looks.code), [group.id]: o.id})); })));
        return box;
      };
      const t = tabs(ctx.chars.looks.map(g => ({id: g.id, label: g.label, build: () => page(g)})), ctx.chars.looks[0].id, id => { const g = ctx.chars.looks.find(q => q.id === id); stage.shot(SHOT.find(([test]) => test.test(g.id + ' ' + g.label))?.[1] ?? 'body'); }, 'thin');
      looks.redraw = t.redraw;
      return h('div.wardrobe', {}, t.list, t.page);
    }
  };
  function option(o, on, pick) {
    const b = h('button.option', {role: 'radio', 'aria-checked': String(!!on), 'aria-label': o.label, title: o.label, onclick: () => { for (const n of b.parentNode.children) n.setAttribute('aria-checked', String(n === b)); pick(); sound('ui-tap'); }}, o.swatch && h('i.swatch', {style: 'background:' + o.swatch}), h('span', {}, o.label));
    return b;
  }

  // During the game: an avatar stands in front of the player, the camera turns to it.
  ui.panels.register('look', (data, panel) => {
    const before = looks.code, beforeShirt = shirt;
    looks.set(net.me?.info.look || looks.code);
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
    return wrap;
  }, {label: 'Your look', cover: true});
  return looks;
}
