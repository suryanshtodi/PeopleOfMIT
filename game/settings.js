// Player preferences, kept in this browser.
const KEY = 'mitgame.settings';
export const DEFAULTS = {
  quality: 'auto',                       // auto, low, medium, high, ultra
  fov: 66, sensitivity: 1, invertY: false, view: 'third', shoulder: 1, follow: true, distance: 3.4,
  volume: .8, music: .5, effects: .9, ambience: .8,
  names: true, hints: true, captions: false, reducedMotion: false, uiScale: 1, autoSprint: false,
  keys: {}                               // action -> [KeyboardEvent.code], only the changed ones
};

export function createSettings(bus) {
  let saved = {};
  try { saved = JSON.parse(localStorage.getItem(KEY)) ?? {}; } catch { /* private browsing or damaged data */ }
  const values = {...DEFAULTS, reducedMotion: matchMedia('(prefers-reduced-motion: reduce)').matches};
  for (const key of Object.keys(DEFAULTS)) if (typeof saved[key] === typeof DEFAULTS[key] && saved[key] !== null) values[key] = saved[key];
  let timer = 0;
  function save() {
    clearTimeout(timer);
    timer = setTimeout(() => { try { localStorage.setItem(KEY, JSON.stringify(values)); } catch { /* storage is optional */ } }, 200);
  }
  return {
    /** Read freely, change only through set(). */
    values,
    get: key => values[key],
    set(key, value) {
      if (!(key in DEFAULTS) || values[key] === value) return;
      values[key] = value;
      save();
      bus.emit('settings', {key, value});
    },
    reset() { for (const [key, value] of Object.entries(DEFAULTS)) this.set(key, structuredClone(value)); }
  };
}
