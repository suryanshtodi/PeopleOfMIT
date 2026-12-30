// Web Audio engine: buses, limiter, one-shot voices from the sound banks, and loops that load, start and stop by themselves.
// Positions are turned into the listener's own axes here, so nothing depends on AudioListener, which browsers disagree about.
import {DEFAULTS} from '../settings.js';

const BASE = new URL('../../public/audio/', import.meta.url).href, MAX = 46, SILENT = .0012;
const clamp = (v, lo = 0, hi = 1) => Math.min(hi, Math.max(lo, v));
/** 1 at the defaults, where every sound was measured. */
const level = (settings, key) => (settings.values[key] / DEFAULTS[key]) ** 1.5;

export async function createMixer({settings, world, offline = null}) {
  const index = await (await fetch(BASE + 'sounds.json')).json(), files = new Map(), voices = new Set(), loops = new Set(), last = new Map();
  let ac = null, out = null, echo = null, spatial = false, muted = false, playing = 0, age = 0, swept = 0;
  const buses = {}, ear = {x: 0, y: 0, z: 0, rx: 1, ry: 0, rz: 0, fx: 0, fy: 0, fz: -1, roof: 0}, pending = new Map();
  const url = entry => BASE + entry.f + '?h=' + entry.h;
  const bytes = entry => { if (!pending.has(entry.f)) pending.set(entry.f, fetch(url(entry)).then(r => { if (!r.ok) throw Error(entry.f + ' ' + r.status); return r.arrayBuffer(); })); return pending.get(entry.f); };
  bytes(index.banks.first).catch(() => pending.delete(index.banks.first.f));

  /** Decoded sound or null while it loads; a failed file is asked for again after a while. */
  function buffer(entry) {
    let f = files.get(entry.f);
    if (!f && ac) {
      files.set(entry.f, f = {data: null, offset: 0});
      f.ready = bytes(entry).then(b => ac.decodeAudioData(b)).then(data => {
        // Decoders add between 0 and 50 ms in front of an MP3. Banks begin with a click that shows how much.
        if (entry.mark) { const c = data.getChannelData(0), n = Math.round(data.sampleRate * .28); let i = 0; while (i < n && Math.abs(c[i]) < .3) i++; f.offset = i < n ? i / data.sampleRate - entry.mark : 0; }
        if (entry.pad) {
          // Both ends carry a wrapped piece of the loop, but MP3 noise differs between them: slide into the piece before the start, then the jump back is exact.
          const from = Math.round(entry.pad * data.sampleRate), to = from + Math.round(entry.len * data.sampleRate), n = Math.round(data.sampleRate * .012);
          for (let c = 0; c < data.numberOfChannels; c++) { const d = data.getChannelData(c); for (let i = 0; i < n; i++) { const w = (i + 1) / n; d[to - n + i] += (d[from - n + i] - d[to - n + i]) * w; } }
          f.loop = [from / data.sampleRate, to / data.sampleRate];
        }
        f.data = data;
      }).catch(error => { console.warn('Sound: ' + error.message); setTimeout(() => files.delete(entry.f), 15000); }).finally(() => pending.delete(entry.f));
    }
    if (f) f.used = age;
    return f?.data ?? null;
  }
  const forget = entry => files.delete(entry.f), span = entry => files.get(entry.f)?.loop;

  function open(context) {
    ac = context;
    const gain = (to, value = 1) => { const g = ac.createGain(); g.gain.value = value; g.connect(to); return g; };
    // Limiter: the built-in compressor adds make-up gain by its own formula, which is taken away again; the soft shaper catches what is faster than its attack.
    const shaper = ac.createWaveShaper(), curve = new Float32Array(2049), knee = .8;
    for (let i = 0; i < 2049; i++) { const x = (i - 1024) / 1024 * 2, a = Math.abs(x); curve[i] = Math.sign(x) * (a < knee ? a : knee + (.97 - knee) * Math.tanh((a - knee) / (.97 - knee))); }
    shaper.curve = curve; shaper.connect(ac.destination);
    const press = ac.createDynamicsCompressor(), T = -5, R = 20, makeup = 10 ** (-T * (1 - 1 / R) * .6 / 20);
    for (const [k, v] of Object.entries({threshold: T, knee: 0, ratio: R, attack: .002, release: .16})) press[k].value = v;
    press.connect(gain(shaper, .5 / makeup));                    // the shaper reads -2..2
    out = gain(press, 0);
    buses.effects = gain(out); buses.ui = gain(out); buses.ambience = gain(out); buses.music = gain(out);
    // Things further away than the next wall lose their treble when a roof or walls close in.
    const shelf = ac.createBiquadFilter(); shelf.type = 'highshelf'; shelf.frequency.value = 1800; shelf.connect(buses.ambience); buses.outside = shelf;
    const n = Math.round(ac.sampleRate * .55), ir = ac.createBuffer(2, n, ac.sampleRate);
    for (let c = 0; c < 2; c++) { const d = ir.getChannelData(c); let low = 0; for (let i = 0; i < n; i++) { const t = i / ac.sampleRate; low += (Math.random() * 2 - 1 - low) * .28; d[i] = low * Math.exp(-t / .11) * Math.min(1, t / .008); } }
    const room = ac.createConvolver(); room.buffer = ir; room.connect(gain(buses.effects, .8)); buses.effects.wet = echo = gain(room, 0);
    buses.steps = gain(buses.effects); buses.steps.connect(echo);
    apply(); buffer(index.banks.first); out.gain.setTargetAtTime(level(settings, 'volume'), ac.currentTime, .08);
  }
  const slide = (param, value, tc = .06) => param.setTargetAtTime(value, ac.currentTime, tc);
  function apply() {
    if (!ac) return;
    slide(out.gain, muted ? 0 : level(settings, 'volume'), .03);
    slide(buses.effects.gain, level(settings, 'effects')); slide(buses.ui.gain, level(settings, 'effects')); slide(buses.ambience.gain, level(settings, 'ambience')); slide(buses.music.gain, level(settings, 'music'));
  }

  // ---- space
  /** Distance, side and gain of a point: full within `ref`, then 1/d, silent at `max`. */
  const spot = {d: 0, side: 0, gain: 1, x: 0, y: 0, z: 0};
  function hear(x, y, z, ref, max) {
    const dx = x - ear.x, dy = y - ear.y, dz = z - ear.z, d = Math.hypot(dx, dy, dz) || .01, edge = clamp((max - d) / (max * .3));
    spot.d = d; spot.x = (dx * ear.rx + dy * ear.ry + dz * ear.rz) / d; spot.z = -(dx * ear.fx + dy * ear.fy + dz * ear.fz) / d; spot.y = dy / d;
    spot.side = spot.x * clamp(d / 2.5) * .85; spot.gain = Math.min(1, ref / d) * edge * edge * (3 - 2 * edge);
    return spot;
  }
  /** Is a wall in the way? Two lines, so that a tree trunk alone does not count. */
  const hidden = (x, y, z) => !!world?.raySolid && world.raySolid(ear.x, ear.y, ear.z, x, y + .2, z) < .96 && world.raySolid(ear.x, ear.y + .9, ear.z, x + .7, y + 1.3, z + .7) < .96;

  /** Gain, low-pass and direction of one voice. Making these nodes costs more than everything else about a footstep, so they are used again. */
  const spare = new Map();
  function take(bus, round) {
    const kind = bus + (round ? '*' : ''), free = spare.get(kind)?.pop();
    if (free) return free;
    const gain = ac.createGain(), filter = ac.createBiquadFilter(), side = round ? ac.createPanner() : ac.createStereoPanner?.();
    filter.type = 'lowpass'; filter.Q.value = .4;
    if (round) { side.panningModel = 'HRTF'; side.rolloffFactor = 0; }
    gain.connect(filter); if (side) filter.connect(side); (side ?? filter).connect(buses[bus]);
    return {kind, gain, filter, side};
  }
  function drop(v) {
    v.src.disconnect(); voices.delete(v);
    if (!spare.has(v.strip.kind)) spare.set(v.strip.kind, []);
    spare.get(v.strip.kind).push(v.strip);
  }
  function room4(priority) {
    if (voices.size + playing < MAX) return true;
    let worst = null;
    for (const v of voices) if (v.priority < priority && (!worst || v.priority < worst.priority || v.priority === worst.priority && v.loud < worst.loud)) worst = v;
    if (!worst) return false;
    voices.delete(worst); slide(worst.gain.gain, 0, .008); try { worst.src.stop(ac.currentTime + .05); } catch { /* ended */ }
    return true;
  }
  const find = name => index.banks.first.sounds[name] ? index.banks.first : index.banks.later.sounds[name] ? index.banks.later : null;

  /** One-shot. Options: x, y, z (world), volume, rate, delay, pan, bus, cut (Hz), ref, max (metres), priority 0-3, wall (false = never muffled). */
  function play(name, {x, y, z, volume = 1, rate = 1, delay = 0, pan = 0, bus = 'effects', cut = 0, ref = 4, max = 70, priority = 1, wall = true} = {}) {
    if (!ac || ac.state !== 'running' && !offline || volume <= 0) return null;
    const bank = find(name);
    if (!bank) return null;
    const placed = Number.isFinite(x) && Number.isFinite(z);
    let gain = volume, at = null;
    if (placed) {
      at = hear(x, Number.isFinite(y) ? y : ear.y, z, ref, max); gain *= at.gain;
      if (gain < .004) return null;
      const air = 21000 / (1 + at.d / 28);
      if (air < 15000) cut = Math.min(cut || 1e5, air);
      if (wall && at.d > 6 && hidden(x, y ?? ear.y, z)) { cut = Math.min(cut || 1e5, 1300); gain *= .6; }
    }
    const data = buffer(bank), s = bank.sounds[name];
    if (!data || !room4(priority)) return null;
    let k = Math.floor(Math.random() * s.s.length);
    if (k === last.get(name)) k = (k + 1) % s.s.length;
    last.set(name, k);
    const src = ac.createBufferSource(), t = ac.currentTime + delay, [from, sec] = s.s[k], round = placed && spatial && at.d > 1.5, strip = take(buses[bus] ? bus : 'effects', round), {gain: g, filter, side} = strip;
    src.buffer = data; src.playbackRate.value = rate; src.connect(g);
    g.gain.cancelScheduledValues(0); g.gain.value = gain * s.g[k]; filter.frequency.value = cut && cut < 17000 ? cut : 20000;
    if (round) { const u = at.x * 4, h = at.y * 4, w = at.z * 4; if (side.positionX) { side.positionX.value = u; side.positionY.value = h; side.positionZ.value = w; } else side.setPosition(u, h, w); }
    else if (side) side.pan.value = placed ? at.side : pan;
    const v = {src, gain: g, strip, priority, loud: gain * s.g[k], name, side: placed ? at.side : pan};
    src.onended = () => drop(v);
    voices.add(v);
    src.start(t, from + files.get(bank.f).offset, sec);
    return v;
  }

  /** A bed or engine sound. Set level() as often as you like: it loads, starts, fades and stops by itself. */
  function loop(name, {bus = 'ambience', mono = false} = {}) {
    const entry = index.loops[name], L = {name, want: 0, rate: 1, pan: 0, cut: 20000, src: null, idle: 0, sent: {}};
    if (!entry) throw Error('No loop ' + name);
    /** Only real changes reach the audio thread. */
    const send = (key, param, value, tc) => { const old = L.sent[key]; if (old === undefined || Math.abs(value - old) > Math.abs(old) * .02 + (key === 'pan' ? .01 : .0004)) { L.sent[key] = value; slide(param, value, tc); } };
    function start(data) {
      const src = ac.createBufferSource(), g = ac.createGain(), f = ac.createBiquadFilter();
      g.gain.value = 0; f.type = 'lowpass'; f.Q.value = .3; f.frequency.value = L.cut;
      src.buffer = data; src.loop = true; [src.loopStart, src.loopEnd] = files.get(entry.f).loop; src.playbackRate.value = L.rate;
      src.connect(f).connect(g); L.nodes = [src, f, g];
      if (mono && ac.createStereoPanner) { const p = ac.createStereoPanner(); p.pan.value = L.pan; g.connect(p).connect(buses[bus]); L.nodes.push(p); L.panner = p; } else g.connect(buses[bus]);
      src.start(0, entry.pad + Math.random() * entry.len); Object.assign(L, {src, g, f, idle: 0, sent: {}}); playing++;
    }
    function stop() { if (!L.src) return; L.src.stop(); for (const n of L.nodes) n.disconnect(); L.src = null; playing--; }
    Object.assign(L, {
      level(v) { L.want = v; return L; },
      /** Place it in the world; `volume` is the gain within `ref` metres. */
      at(x, y, z, volume, ref, max) { const h = hear(x, y, z, ref, max); L.pan = h.side; L.want = volume * h.gain; L.cut = clamp(21000 / (1 + h.d / 28), 700, 20000); L.d = h.d; return L; },
      step(dt) {
        const on = L.want * entry.g > SILENT * .3 && L.want > .003;
        if (on && !L.src) { const data = buffer(entry); if (data) start(data); }
        if (!L.src) return;
        const file = files.get(entry.f); if (file) file.used = age;
        send('gain', L.g.gain, on ? L.want * entry.g : 0, .12); send('rate', L.src.playbackRate, L.rate, .07); send('cut', L.f.frequency, L.cut, .1);
        if (L.panner) send('pan', L.panner.pan, L.pan, .07);
        if (on) L.idle = 0; else if ((L.idle += dt) > 2) stop();
      },
      remove() { loops.delete(L); if (L.src) { slide(L.g.gain, 0, .04); setTimeout(stop, 250); } }
    });
    loops.add(L);
    return L;
  }

  return {
    index, buses, ear, play, loop, open, apply, buffer, forget, span, slide, hear, hidden, level: key => level(settings, key),
    get ac() { return ac; }, get running() { return !!ac && (ac.state === 'running' || !!offline); },
    get stats() { return {voices: voices.size, loops: playing, files: files.size, names: [...loops].filter(l => l.src).map(l => l.name + ' ' + l.want.toFixed(2))}; },
    set spatial(v) { spatial = v; },
    /** Walls around the listener: how much of the steps comes back, and how dull the far world gets. */
    around(walls, roof) { if (ac) { slide(echo.gain, .05 + .22 * walls + .3 * roof, .3); slide(buses.outside.gain, -7 * roof - 2 * walls, .3); } },
    duck(to = .4, seconds = 1) { if (ac) { const p = buses.music.gain, v = level(settings, 'music'); p.cancelScheduledValues(ac.currentTime); p.setTargetAtTime(v * to, ac.currentTime, .06); p.setTargetAtTime(v, ac.currentTime + seconds, .5); } },
    /** The rest of the one-shots; called when the game has settled. */
    more() { if (ac) buffer(index.banks.later); },
    mute(on) { muted = on; apply(); },
    update(dt) {
      if (!ac) return;
      age += dt; for (const l of loops) l.step(dt);
      // Decoded sound is large. What nobody has needed for a minute goes and comes back from the browser's cache.
      if (age - swept > 10) { swept = age; for (const [name, f] of files) if (f.data && age - f.used > 60 && name !== index.banks.first.f && name !== index.banks.later.f) files.delete(name); }
    }
  };
}
