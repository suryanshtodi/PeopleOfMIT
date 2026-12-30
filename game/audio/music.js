// Music: the title piece, three layers of mission groove that share one clock, win and lose, and rare pieces while exploring.
const LAYERS = ['mission', 'mission-hurry', 'mission-last'];

export function createMusic(ctx, mixer) {
  const {bus, clock, net} = ctx, {index} = mixer, playing = new Set();
  let title = null, stems = null, bed = null, pause = 100 + Math.random() * 90, level = 0, left = null, whole = 0, warned = 0, entered = false, wanted = '';

  function voice(name, {gain = 1, when = 0, fade = .02} = {}) {
    const entry = index.music[name], data = entry && mixer.buffer(entry), ac = mixer.ac;
    if (!data) return null;
    const src = ac.createBufferSource(), g = ac.createGain(), t = Math.max(when, ac.currentTime), v = {name, g, gain: gain * entry.g, src,
      to(k, seconds = 1) { g.gain.cancelScheduledValues(ac.currentTime); g.gain.setTargetAtTime(v.gain * k, ac.currentTime, seconds / 3); },
      stop(seconds = 1) { v.to(0, seconds); try { src.stop(ac.currentTime + seconds * 1.6); } catch { /* ended */ } }};
    src.buffer = data; if (entry.pad) { src.loop = true; [src.loopStart, src.loopEnd] = mixer.span(entry); }
    g.gain.value = 0; g.gain.setTargetAtTime(v.gain, t, fade);
    src.connect(g).connect(mixer.buses.music); src.start(t, entry.pad);
    src.onended = () => { playing.delete(v); src.disconnect(); g.disconnect(); if (![...playing].some(p => p.name === name) && !/^(win|lose|mission)/.test(name)) mixer.forget(entry); };
    playing.add(v);
    return v;
  }
  const load = () => mixer.ac && [...LAYERS, 'win', 'lose'].forEach(n => mixer.buffer(index.music[n]));
  const quiet = seconds => { title?.stop(seconds); bed?.stop(seconds); title = bed = null; };
  function endStems(seconds) { wanted = ''; for (const s of stems ?? []) s.stop(seconds); stems = null; }

  bus.on('entered', () => { entered = true; title?.stop(5); title = null; });
  bus.on('net', ({status}) => { if (status === 'ended') { entered = false; quiet(1); } });
  bus.on('mission:offer', load);
  bus.on('mission:start', () => { load(); quiet(1.5); endStems(.3); wanted = 'mission'; level = warned = whole = 0; left = null; });
  bus.on('mission:hud', hud => {
    if ('timer' in hud && hud.timer !== 'down') left = null;
    if (Number.isFinite(hud.time) && (hud.timer === 'down' || left !== null)) { left = hud.time; whole = Math.max(whole, left); }
    if (hud.meters) warned = hud.meters.some(m => m.warn) ? 1 : 0;
  });
  bus.on('mission:end', ({result}) => { endStems(result === 'abort' ? 1.2 : .25); pause = Math.max(pause, 120); });
  bus.on('mission:flash', () => { if (stems) mixer.duck(.45, .8); });

  return {
    /** Win and lose come in as sounds from the missions. */
    stinger(name) { load(); endStems(.25); mixer.duck(1, 0); return !!voice(name); },
    get state() { return {title: !!title, stems: !!stems, bed: bed?.name ?? '', level, left}; },
    update(dt) {
      if (!mixer.running) return;
      if (left !== null) left -= dt;
      if (!entered && !net.me && !title) title = voice('title', {fade: 1.2});
      if (wanted && !stems && LAYERS.every(n => mixer.buffer(index.music[n]))) {
        const when = mixer.ac.currentTime + .06;
        stems = LAYERS.map((n, i) => voice(n, {when, gain: 1, fade: i ? .01 : .15})); stems.slice(1).forEach(s => s.to(0, .01)); level = 0;
      }
      if (stems) {
        const want = left !== null && left < 11 ? 2 : left !== null && left < Math.min(40, whole * .35) || warned ? 1 : 0;
        if (want !== level) { level = want; stems[1].to(level > 0 ? 1 : 0, level ? .6 : 2); stems[2].to(level > 1 ? 1 : 0, level ? .4 : 2); }
      } else if (entered && net.me && !wanted && !bed && (pause -= dt) < 0) {
        const h = clock.hour, name = h > 18.7 || h < 5.6 ? 'night' : 'day';
        if (clock.weather.rain > .5) pause = 60; else if (bed = voice(name, {fade: 1})) { const b = bed; pause = 260 + Math.random() * 260; b.src.addEventListener('ended', () => { if (bed === b) bed = null; }); }
      }
    }
  };
}
