// Shared time of day and weather. Pure functions of epoch milliseconds, so everyone sees the same sky.
export const DAY_MS = 48 * 60000;
const SWING = 1.55;              // hours of warp: nights pass about 2.4 times faster than middays
const clamp = v => v < 0 ? 0 : v > 1 ? 1 : v;
const smooth = v => { v = clamp(v); return v * v * (3 - 2 * v); };
const lerp = (a, b, t) => a + (b - a) * t;

/** Hour of the game day, 0 to 24. */
export function gameTime(epochMs) {
  const u = ((epochMs / DAY_MS) % 1 + 1) % 1;
  return (24 * u + SWING * Math.sin(2 * Math.PI * u) + 24) % 24;
}
/** Whole game days since 1970: a seed for daily missions and menus. */
export const gameDay = epochMs => Math.floor(epochMs / DAY_MS);
/** Milliseconds until the game clock next shows `hour`. */
export function untilHour(epochMs, hour) {
  let lo = 0, hi = 1;
  for (let i = 0; i < 40; i++) {
    const m = (lo + hi) / 2;
    if (24 * m + SWING * Math.sin(2 * Math.PI * m) < hour) lo = m; else hi = m;
  }
  const u = ((epochMs / DAY_MS) % 1 + 1) % 1;
  return ((lo - u + 1) % 1) * DAY_MS;
}

/** Repeatable noise in 0..1 for a whole number and a channel. */
function hash(n, channel = 0) {
  let h = Math.imul(n | 0, 0x27d4eb2d) ^ Math.imul(channel + 1, 0x165667b1);
  h = Math.imul(h ^ h >>> 15, 0x85ebca6b); h = Math.imul(h ^ h >>> 13, 0xc2b2ae35);
  return ((h ^ h >>> 16) >>> 0) / 4294967296;
}

// The sky changes in seven minute spells. Rain comes in the middle of a spell and always has cloudy neighbours.
const SPELL = 7 * 60000;
//            chance cloud  rain  wind thunder
const KINDS = [
  [.30, .12, 0, .15, 0],         // clear
  [.36, .42, 0, .25, 0],         // sun and clouds
  [.12, .80, 0, .35, 0],         // overcast
  [.09, .72, .28, .30, 0],       // drizzle
  [.08, .92, .75, .60, 0],       // monsoon shower
  [.05, 1.0, 1.0, .90, 1]        // thunderstorm
];
function spell(i) {
  let r = hash(i), k = 0;
  while (k < KINDS.length - 1 && r >= KINDS[k][0]) r -= KINDS[k++][0];
  return KINDS[k];
}
function rainAt(t) {
  const i = Math.floor(t / SPELL), k = spell(i);
  if (!k[2]) return 0;
  const f = t / SPELL - i, start = .04 + .14 * hash(i, 1), end = .78 + .16 * hash(i, 2);
  // Two slow waves keep a shower from sounding like a tap that is simply on.
  const pulse = .82 + .12 * Math.sin(f * 23 + 6 * hash(i, 3)) + .06 * Math.sin(f * 71);
  return k[2] * pulse * smooth((f - start) / .12) * smooth((end - f) / .16);
}
/**
 * @returns {{rain, wet, cloud, wind, thunder}} all 0 to 1. wet rises within a minute of rain and dries over about eight.
 * Pass `out` to reuse an object.
 */
export function weather(epochMs, out = {}) {
  const i = Math.floor(epochMs / SPELL), f = epochMs / SPELL - i;
  const a = spell(i - 1), b = spell(i), c = spell(i + 1);
  const mix = n => f < .25 ? lerp((a[n] + b[n]) / 2, b[n], smooth(f / .25)) : f > .75 ? lerp(b[n], (b[n] + c[n]) / 2, smooth((f - .75) / .25)) : b[n];
  out.rain = clamp(rainAt(epochMs));
  let wet = 0;
  for (let s = 0; s <= 720; s += 24) wet = Math.max(wet, rainAt(epochMs - s * 1000) * 1.6 * smooth((s + 20) / 60) * (1 - s / 744));
  out.wet = clamp(Math.max(wet, out.rain * .55));
  out.cloud = clamp(Math.max(mix(1) + .07 * Math.sin(epochMs / 97000) * (1 - mix(1)), out.rain * .85));
  out.wind = clamp(mix(3) + .08 * Math.sin(epochMs / 13000) + .05 * Math.sin(epochMs / 3700));
  out.thunder = b[4] * smooth(out.rain * 1.6 - .5);
  return out;
}

const BEAT = 9000;
/** Latest lightning strike of a storm: {id, age in s, bearing, distance in m} or null. Thunder follows distance / 340 s later. */
export function strike(epochMs) {
  for (let n = Math.floor(epochMs / BEAT), k = 0; k < 2; k++, n--) {
    const at = n * BEAT + hash(n, 5) * BEAT * .8;
    if (at > epochMs || hash(n, 6) > .62 || weather(at).thunder < .3) continue;
    return {id: n, age: (epochMs - at) / 1000, bearing: hash(n, 7) * Math.PI * 2, distance: 350 + 3200 * hash(n, 8)};
  }
  return null;
}
