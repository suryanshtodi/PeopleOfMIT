// Everything that opens: one stack of panels, focus kept inside the top one, and focus that moves with arrows or a gamepad.
import {h} from './kit.js';

const FOCUS = 'button:not(:disabled):not([hidden]),input:not(:disabled),textarea,select,a[href],[tabindex="0"]';

export function createPanels(ui) {
  const {ctx, sound} = ui, {input, bus, canvas} = ctx, makers = new Map(), stack = [];
  const scrim = h('div.scrim', {hidden: true}), layer = h('div.panels', {}, scrim);
  let wasLocked = false, pad = {next: 0, held: new Set()};
  ui.root.append(layer);

  const api = {
    layer,
    get isOpen() { return stack.length > 0; },
    get name() { return stack.at(-1)?.name ?? ''; },
    /** maker(data, panel) returns the element; options: label, cover (hides the HUD), scrim, side. */
    register(name, maker, options = {}) { makers.set(name, {maker, options}); },
    has: name => makers.has(name),
    open(name, data = {}, {keep = false} = {}) {
      const entry = makers.get(name);
      if (!entry) return null;
      if (stack.at(-1)?.name === name && !keep) dismiss();
      const panel = {name, data, options: entry.options, from: document.activeElement, update: null, onclose: null, close: () => api.close(panel), back: null};
      panel.el = entry.maker(data, panel);
      if (!panel.el) return null;
      panel.el.classList.add('panel', 'live');
      panel.el.setAttribute('role', 'dialog');
      panel.el.setAttribute('aria-modal', 'true');
      panel.el.setAttribute('aria-label', entry.options.label ?? name);
      panel.el.tabIndex = -1;
      if (!stack.length) { wasLocked = input.locked; input.block('ui'); }
      if (stack.length) stack.at(-1).el.inert = true;
      stack.push(panel);
      layer.append(panel.el);
      refresh();
      sound('ui-open');
      focusFirst(panel.el);
      return panel;
    },
    /** Closes one panel (the top one by default). */
    close(panel = stack.at(-1)) {
      if (!panel || !stack.includes(panel)) return;
      while (stack.length) { const top = stack.at(-1); dismiss(); if (top === panel) break; }
      sound('ui-close');
      settle();
    },
    closeAll() {
      if (!stack.length) return;
      while (stack.length) dismiss();
      sound('ui-close');
      settle();
    },
    /** One step back: inside the panel when it has something to go back to, otherwise out of it. */
    back() {
      const top = stack.at(-1);
      if (!top) return false;
      if (top.back?.()) sound('ui-tap'); else if (!top.options.stay) api.close(top);
      return true;
    },
    move,
    update(dt, now) {
      for (const p of stack) p.update?.(dt, now);
      if (stack.length) gamepad(now);
    }
  };

  function dismiss() {
    const p = stack.pop();
    p.onclose?.();
    p.el.remove();
    if (stack.length) stack.at(-1).el.inert = false;
    if (p.from?.isConnected && p.from !== document.body) p.from.focus?.({preventScroll: true});
  }
  function settle() {
    refresh();
    if (stack.length) return;
    input.unblock('ui');
    canvas.focus({preventScroll: true});
    if (wasLocked && input.device === 'keyboard') input.lock();
  }
  function refresh() {
    const top = stack.at(-1);
    scrim.hidden = !stack.some(p => p.options.scrim);
    let covered = false;
    for (const p of [...stack].reverse()) { p.el.classList.toggle('under', covered); covered ||= !!p.options.cover; }
    ui.root.toggleAttribute('data-panel', !!top);
    ui.root.toggleAttribute('data-cover', stack.some(p => p.options.cover));
    bus.emit('panel', {name: top?.name ?? ''});
  }
  scrim.addEventListener('pointerdown', () => { if (!stack.at(-1)?.options.stay) api.back(); });

  // ---- focus
  const seen = n => { const r = n.getBoundingClientRect(); return r.width > 0 && r.height > 0 && getComputedStyle(n).visibility !== 'hidden'; };
  const targets = root => [...root.querySelectorAll(FOCUS)].filter(n => !n.closest('[inert],[hidden]') && seen(n));
  function focusFirst(el) {
    const first = el.querySelector('[data-focus]') ?? (input.device === 'touch' ? null : el.querySelector('[role=tab][aria-selected=true]') ?? targets(el)[0]);
    (first && !(input.device === 'touch' && /INPUT|TEXTAREA/.test(first.tagName)) ? first : el).focus({preventScroll: true});
  }
  /** Moves the focus to the nearest control in a direction. */
  function move(dx, dy) {
    const top = stack.at(-1)?.el ?? ui.root.querySelector('.titlecard');
    if (!top) return;
    const list = targets(top), at = document.activeElement;
    if (!list.length) return;
    if (!list.includes(at)) return list[0].focus();
    const a = at.getBoundingClientRect(), ax = a.left + a.width / 2, ay = a.top + a.height / 2;
    let best = null, score = Infinity;
    for (const n of list) {
      if (n === at) continue;
      const r = n.getBoundingClientRect(), gapX = Math.max(r.left - a.right, a.left - r.right, 0), gapY = Math.max(r.top - a.bottom, a.top - r.bottom, 0);
      const x = r.left + r.width / 2 - ax, y = r.top + r.height / 2 - ay, along = x * dx + y * dy;
      if (along <= 2 || (dx ? gapX : gapY) === 0 && Math.abs(dx ? x : y) < 8) continue;
      const s = (dx ? gapX : gapY) + (dx ? gapY : gapX) * 2.4 + (dx ? Math.abs(y) : Math.abs(x)) * .15;
      if (s < score) { score = s; best = n; }
    }
    if (best) { best.focus(); best.scrollIntoView({block: 'nearest', inline: 'nearest'}); }
  }
  /** Sliders and steppers take left and right for themselves. */
  function nudge(dx) {
    const n = document.activeElement;
    if (n?.type === 'range') { n.value = Number(n.value) + dx * Number(n.step || 1); n.dispatchEvent(new Event('input', {bubbles: true})); return true; }
    if (n?.dataset.step !== undefined) { n.dispatchEvent(new CustomEvent('step', {detail: dx})); return true; }
    return false;
  }
  layer.addEventListener('keydown', e => {
    const top = stack.at(-1);
    if (!top) return;
    const text = /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName) && !/range|checkbox|radio/.test(e.target.type);
    const way = {ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1]}[e.code];
    if (way && !text && !e.target.closest('[data-arrows]')) {
      if (way[0] && e.target.type === 'range') return;
      e.preventDefault();
      if (!(way[0] && nudge(way[0]))) move(...way);
    }
    if (e.code !== 'Tab') return;
    const list = targets(top.el), i = list.indexOf(document.activeElement);
    if (!list.length) return e.preventDefault();
    if (e.shiftKey ? i <= 0 : i === list.length - 1 || i < 0) { e.preventDefault(); list.at(e.shiftKey ? -1 : 0).focus(); }
  });
  /** The title screen has no panel but wants the same gamepad handling. */
  api.pad = gamepad;
  function gamepad(now) {
    const p = navigator.getGamepads?.().find(g => g?.connected && g.mapping === 'standard');
    if (!p) return;
    const [lx, ly, , ry] = p.axes, on = new Set();
    p.buttons.forEach((b, i) => b.pressed && on.add(i));
    const fresh = i => on.has(i) && !pad.held.has(i);
    const dx = on.has(15) || lx > .55 ? 1 : on.has(14) || lx < -.55 ? -1 : 0, dy = on.has(13) || ly > .55 ? 1 : on.has(12) || ly < -.55 ? -1 : 0;
    if (!dx && !dy) pad.next = 0;
    else if (now > pad.next) {
      pad.next = now + (pad.next ? 130 : 360);
      if (dy) move(0, dy); else if (!nudge(dx)) move(dx, 0);
    }
    if (fresh(0)) { const n = document.activeElement; if (n?.type === 'checkbox' || n?.closest?.('button,a')) n.click(); }
    if (fresh(4) || fresh(5)) {
      const tabs = [...(stack.at(-1)?.el.querySelectorAll('[role=tab]') ?? [])].filter(seen), i = tabs.findIndex(t => t.getAttribute('aria-selected') === 'true');
      if (tabs.length) { const t = tabs[(i + (fresh(5) ? 1 : -1) + tabs.length) % tabs.length]; t.click(); t.focus(); }
    }
    if (Math.abs(ry) > .25 && !stack.at(-1)?.ownStick) { const s = document.activeElement?.closest?.('.scroll') ?? stack.at(-1)?.el.querySelector('.scroll'); if (s) s.scrollTop += ry * 16; }
    pad.held = on;
  }
  return api;
}

/** Tabs that work with mouse, arrows, gamepad shoulders and screen readers. items: [{id, label, icon?, build()}] */
export function tabs(items, start, onchange, cls = '') {
  const list = h('div.tabs', {role: 'tablist', class: cls}), page = h('div.page.scroll', {role: 'tabpanel', tabindex: '-1'});
  let current = '';
  const buttons = items.map(item => h('button.tab', {role: 'tab', 'aria-selected': 'false', data: {id: item.id}, onclick: () => pick(item.id)}, item.icon, h('span', {}, item.label)));
  list.append(...buttons);
  function pick(id, quiet) {
    if (id === current) return;
    current = id;
    buttons.forEach((b, i) => { const on = items[i].id === id; b.setAttribute('aria-selected', String(on)); b.tabIndex = on ? 0 : -1; if (on && !quiet) b.scrollIntoView({block: 'nearest', inline: 'center'}); });
    page.replaceChildren(items.find(i => i.id === id).build());
    page.scrollTop = 0;
    onchange?.(id);
  }
  list.addEventListener('keydown', e => {
    const step = {ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1}[e.code], vertical = cls.includes('vert');
    if (!step || vertical !== (e.code === 'ArrowDown' || e.code === 'ArrowUp')) return;
    e.preventDefault(); e.stopPropagation();
    const i = (items.findIndex(t => t.id === current) + step + items.length) % items.length;
    pick(items[i].id); buttons[i].focus();
  });
  pick(start ?? items[0].id, true);
  return {list, page, pick, get current() { return current; }, redraw() { const id = current; current = ''; pick(id, true); }};
}
