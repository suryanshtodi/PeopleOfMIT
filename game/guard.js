// A device that runs out of memory: browsers end the page and load it again, and with the same settings it would end again.
// This tab leaves a note while the game runs and takes it back when it is left properly. A note that is still there means the
// last run died, and the next one starts one level lighter. Phones never get the two heaviest levels.
const RUN = 'mitgame.run', TOP = 'mitgame.top', LOST = 'mitgame.lost', DAY = 864e5;
export const LEVELS = ['low', 'medium', 'high', 'ultra'];

const agent = navigator.userAgent;
/** Phones and tablets: one memory for everything, and a browser that ends pages which take too much of it. */
export const phone = matchMedia('(pointer: coarse)').matches || /Android|iPhone|iPad|iPod/i.test(agent) || navigator.maxTouchPoints > 1 && /Macintosh/.test(agent);

const read = (store, key) => { try { return JSON.parse(store().getItem(key)); } catch { return null; } };
const write = (store, key, value) => { try { value === null ? store().removeItem(key) : store().setItem(key, JSON.stringify(value)); } catch { /* storage is optional */ } };
const tab = () => sessionStorage, browser = () => localStorage;

export function createGuard({bus, settings, canvas}) {
  const last = read(tab, RUN), kept = read(browser, TOP);
  let top = kept && Date.now() - kept.at < 14 * DAY ? kept.level : null, level = null, dying = false, away = false, notice = '';

  if (phone && LEVELS.indexOf(settings.values.quality) > 1) settings.set('quality', 'auto');
  if (last && Date.now() - last.at < 3 * 60000) {
    top = last.level === 'low' || last.level === 'light' ? 'light' : LEVELS[Math.max(0, LEVELS.indexOf(last.level) - 1)];
    write(browser, TOP, {level: top, at: Date.now()});
    settings.set('quality', 'auto');
    notice = 'The graphics were too heavy for this device. They are lighter now, and you can change them in Settings.';
  }

  const note = () => { if (!dying) write(tab, RUN, document.hidden ? null : {level: level ?? (settings.values.quality === 'auto' ? top ?? 'medium' : settings.values.quality), at: Date.now()}); };
  note();
  setInterval(note, 4000);
  addEventListener('pagehide', () => { if (!dying) write(tab, RUN, null); });
  addEventListener('pageshow', note);
  document.addEventListener('visibilitychange', () => { if (away && !document.hidden) { write(tab, RUN, null); dying = true; location.reload(); } else note(); });
  // Noted before the change begins, because the change itself may be what ends the page.
  bus.on('settings', ({key, value}) => {
    if (key !== 'quality' || value === 'auto') return;
    top = null; write(browser, TOP, null);
    level = value; note();
  });
  bus.on('quality', ({tier, load}) => { level = top === 'light' ? 'light' : load ?? tier; note(); });
  bus.on('entered', () => { if (notice) setTimeout(() => { bus.emit('toast', {text: notice, kind: 'info'}); notice = ''; }, 1500); });

  canvas.addEventListener('webglcontextlost', () => {
    if (dying) return;
    if (document.hidden) { away = true; return; }        // the system took it back from a game in the background
    const times = (read(tab, LOST) ?? []).filter(t => Date.now() - t < 3 * 60000).concat(Date.now());
    write(tab, LOST, times);
    if (!phone && times.length < 2) write(tab, RUN, null); else note();   // a computer may lose it once without any fault of ours
    dying = true;
    if (times.length < 4) { setTimeout(() => location.reload(), 300); return; }
    const box = document.createElement('div'), again = document.createElement('button');
    box.setAttribute('role', 'alert');
    box.style.cssText = 'position:fixed;inset:0;z-index:99;display:grid;place-content:center;justify-items:center;gap:1rem;padding:2rem;text-align:center;background:#07251d;color:#fffefa;font:600 1.05rem/1.5 "Plus Jakarta Sans Variable",sans-serif';
    box.append('This device keeps running out of graphics memory. Close other tabs and apps, then load the game again.', again);
    again.textContent = 'Load again';
    again.style.cssText = 'padding:.8rem 1.4rem;border:0;background:#fffefa;color:#0a1f18;font:inherit';
    again.onclick = () => { write(tab, LOST, null); location.reload(); };
    document.body.append(box);
  });

  return {
    phone,
    /** The levels this device may choose. */
    levels: phone ? LEVELS.slice(0, 2) : LEVELS,
    /** What the automatic choice may use at most. */
    limit: tier => top && LEVELS.indexOf(tier) > Math.max(0, LEVELS.indexOf(top)) ? LEVELS[Math.max(0, LEVELS.indexOf(top))] : tier,
    /** Even the lowest level was too much. */
    get light() { return top === 'light'; }
  };
}
