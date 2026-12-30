// Small DOM helpers shared by every part of the interface.
import {ICONS} from './icons.js';

/** h('button.btn.main', {onclick, 'aria-label': 'x'}, icon('map'), 'Map'). Text is always set as text, never as HTML. */
export function h(spec, props = {}, ...children) {
  const [tag, ...classes] = spec.split('.');
  const n = document.createElement(tag || 'div');
  if (classes.length) n.className = classes.join(' ');
  if (tag === 'button') n.type = 'button';
  for (const [key, value] of Object.entries(props ?? {})) {
    if (value === undefined || value === null || value === false) continue;
    if (key.startsWith('on')) n.addEventListener(key.slice(2), value);
    else if (key === 'class') n.className += ' ' + value;
    else if (key === 'text') n.textContent = value;
    else if (key === 'style') n.style.cssText = value;
    else if (key === 'data') Object.assign(n.dataset, value);
    else if (key in n && typeof value !== 'string' && !key.startsWith('aria')) n[key] = value;
    else n.setAttribute(key, value === true ? '' : value);
  }
  add(n, children);
  return n;
}
export function add(n, children) {
  for (const c of [children].flat(9)) if (c !== null && c !== undefined && c !== false) n.append(c);
  return n;
}
export const fill = (n, ...children) => { n.replaceChildren(); return add(n, children); };

const shapes = new Map();
/** One of our own icons; decorative, so the control around it needs a name. */
export function icon(name, cls = '') {
  if (!shapes.has(name)) {
    const t = document.createElement('template');
    t.innerHTML = `<svg class="ico" viewBox="0 0 24 24" aria-hidden="true">${ICONS[name] ?? ICONS.dot}</svg>`;
    shapes.set(name, t.content.firstChild);
  }
  const n = shapes.get(name).cloneNode(true);
  if (cls) n.classList.add(...cls.split(' '));
  return n;
}
/** Writes text only when it changed. */
export function say(n, text) { if (n._text !== text) { n._text = text; n.textContent = text; } }
/** Through the attribute, because drawings (SVG) do not know the property. */
export const show = (n, on) => { if (n.hasAttribute('hidden') === !!on) n.toggleAttribute('hidden', !on); };

export const clamp = (v, lo, hi) => v < lo ? lo : v > hi ? hi : v;
export const turn = a => Math.atan2(Math.sin(a), Math.cos(a));
/** 16.5 -> "4:30 PM" */
export function clockText(hour) {
  const m = Math.floor(((hour % 24 + 24) % 24) * 60 + 1e-6), hh = Math.floor(m / 60);
  return (hh % 12 || 12) + ':' + String(m % 60).padStart(2, '0') + (hh < 12 ? ' AM' : ' PM');
}
/** Seconds -> "1:05" or "0:07.4" */
export function timer(s, tenths = false) {
  s = Math.max(0, s);
  const whole = tenths ? Math.floor(s) : Math.round(s), m = Math.floor(whole / 60);
  return m + ':' + String(whole % 60).padStart(2, '0') + (tenths ? '.' + Math.floor(s * 10 % 10) : '');
}
export const metres = d => d < 1000 ? Math.round(d < 30 ? d : d / 5) * (d < 30 ? 1 : 5) + ' m' : (d / 1000).toFixed(1) + ' km';
/** Paths bend, so a walk is about a quarter longer than the straight line. 3.8 m/s is the walking pace of the game. */
export const walkSeconds = d => d * 1.25 / 3.8;
export const walkText = d => { const s = walkSeconds(d); return s < 45 ? 'under a minute on foot' : `about ${Math.max(1, Math.round(s / 60))} min on foot`; };
export const plural = (n, one, many = one + 's') => `${n} ${n === 1 ? one : many}`;
export const wait = ms => new Promise(resolve => setTimeout(resolve, ms));

/** Things only the interface remembers. The game's own settings live in ctx.settings. */
const KEY = 'mitgame.ui';
let kept = {};
try { kept = JSON.parse(localStorage.getItem(KEY)) ?? {}; } catch { /* private browsing */ }
export const memory = {
  get: (key, fallback) => kept[key] ?? fallback,
  set(key, value) { kept[key] = value; try { localStorage.setItem(KEY, JSON.stringify(kept)); } catch { /* optional */ } }
};

/** A button that waits for its promise, shows that it works and reports the error through `fail`. */
export function action(spec, props, label, run, fail) {
  const b = h(spec, {...props, async onclick(event) {
    if (b.getAttribute('aria-busy') === 'true') return;
    b.setAttribute('aria-busy', 'true');
    try { await run(event); } catch (error) { fail(error.message); } finally { b.removeAttribute('aria-busy'); }
  }}, label);
  return b;
}
