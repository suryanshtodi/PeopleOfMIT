// Look codes: one character per choice in a fixed order, "a" in front as version. New groups are only ever added at the end.
import {validLook} from '../../shared/look.mjs';

const linear = hex => [16, 8, 0].map(s => ((hex >> s & 255) / 255) ** 2.2), css = hex => '#' + hex.toString(16).padStart(6, '0');
const colours = list => list.map(([label, hex], i) => ({id: i.toString(36), label, swatch: css(hex), rgb: linear(hex)}));
const plain = list => list.map(([id, label, extra]) => ({id, label, ...extra}));

/** The six shirt colours that accounts had before looks existed. */
export const SHIRTS = {charcoal: '0', lilac: '1', terracotta: '2', sage: '3', navy: '4', mustard: '5'};
const CLOTH = [['Charcoal', 0x3a3f46], ['Lilac', 0xa99bd0], ['Terracotta', 0xc0694a], ['Sage', 0x7d9a78], ['Navy', 0x2a3a5c], ['Mustard', 0xc9962c], ['White', 0xe9e6df], ['Black', 0x1b1c1f], ['Maroon', 0x6e2330], ['Bottle green', 0x1f4d3c], ['Sky blue', 0x86aecb], ['Royal blue', 0x2b4c9b], ['Pink', 0xd48aa0], ['Olive', 0x5f6038], ['Beige', 0xc9b596], ['Grey', 0x8b8f94], ['Teal', 0x1f7377], ['Saffron', 0xe08a35], ['Red', 0xb3272d], ['Brown', 0x6a4a35]];

export const looks = [
  {id: 'body', label: 'Body', options: plain([['m', 'Masculine'], ['f', 'Feminine']])},
  {id: 'build', label: 'Build', options: plain([['0', 'Average', {b: [0, 0, 0]}], ['1', 'Slim', {b: [0, .85, 0]}], ['2', 'Very slim', {b: [0, 1.25, 0]}], ['3', 'Sturdy', {b: [.45, 0, .25]}], ['4', 'Heavy', {b: [.95, 0, 0]}], ['5', 'Athletic', {b: [0, .1, .9]}]])},
  {id: 'height', label: 'Height', options: plain([['0', 'Short', {h: .935}], ['1', 'Below average', {h: .968}], ['2', 'Average', {h: 1}], ['3', 'Tall', {h: 1.032}], ['4', 'Very tall', {h: 1.065}]])},
  {id: 'skin', label: 'Skin', options: colours([['Fair', 0xdeb799], ['Light', 0xcfa283], ['Light wheat', 0xbf8f6e], ['Wheat', 0xae7d5d], ['Tan', 0x9e6d4f], ['Medium brown', 0x8b5c42], ['Brown', 0x784d37], ['Deep brown', 0x643f2d], ['Dark', 0x513325], ['Very dark', 0x40281d]])},
  {id: 'face', label: 'Face', options: Array.from({length: 24}, (_, i) => ({id: i.toString(36), label: 'Face ' + (i + 1)}))},
  {id: 'hair', label: 'Hair', options: plain([['0', 'Buzz cut', {part: null, scalp: .92, likely: {m: 8, f: 0}}], ['1', 'Side sweep', {part: 'side', likely: {m: 30, f: 0}}], ['2', 'Messy', {part: 'messy', likely: {m: 26, f: 0}}], ['3', 'Curls', {part: 'curls', likely: {m: 14, f: 4}}], ['4', 'Long, straight', {part: 'long', likely: {m: 1, f: 26}}], ['5', 'Long, wavy', {part: 'wavy', likely: {m: 1, f: 24}}],
    ['6', 'Short crop', {part: 'crop', only: 'm', likely: {m: 22, f: 0}}], ['7', 'Ponytail', {part: 'ponytail', likely: {m: 1, f: 26}}], ['8', 'Plait', {part: 'plait', only: 'f', likely: {m: 0, f: 14}}], ['9', 'Bun', {part: 'bun', likely: {m: 2, f: 11}}], ['a', 'Bob', {part: 'bob', only: 'f', likely: {m: 0, f: 11}}], ['b', 'Big curls', {part: 'afro', likely: {m: 4, f: 5}}],
    ['c', 'Turban', {part: 'turban', only: 'm', wrap: true, scalp: 0, likely: {m: 4, f: 0}}], ['d', 'Hijab', {part: 'hijab', only: 'f', wrap: true, scalp: 0, likely: {m: 0, f: 7}}]])},
  {id: 'haircolour', label: 'Hair colour', options: colours([['Black', 0x17120f], ['Soft black', 0x241a15], ['Dark brown', 0x38241a], ['Brown', 0x533422], ['Henna', 0x6a2c1c], ['Copper', 0x8a4a26], ['Golden streaks', 0x9c7443], ['Ash', 0x6b6560], ['Blue', 0x24477a], ['Burgundy', 0x5b1a2c]])},
  {id: 'beard', label: 'Beard', options: plain([['0', 'None', {d: 0}], ['1', 'Light stubble', {d: .18}], ['2', 'Stubble', {d: .42}], ['3', 'Short beard', {d: .8}]])},
  {id: 'top', label: 'Top', options: plain([['0', 'T-shirt', {part: 'tee', likely: {m: 54, f: 40}}], ['1', 'Shirt', {part: 'shirt', likely: {m: 27, f: 17}}], ['2', 'Kurta', {part: {m: 'kurta', f: 'kurti'}, likely: {m: 6, f: 32}}], ['3', 'Hoodie', {part: 'hoodie', likely: {m: 13, f: 11}}]])},
  {id: 'topcolour', label: 'Top colour', options: colours(CLOTH)},
  {id: 'pattern', label: 'Pattern', options: plain([['0', 'Plain', {p: 0, s: .05}], ['1', 'Gingham', {p: 1, s: .022}], ['2', 'Checks', {p: 2, s: .07}], ['3', 'Bands', {p: 3, s: .07}], ['4', 'Pinstripe', {p: 4, s: .018}], ['5', 'Flowers', {p: 5, s: .05}], ['6', 'Chest band', {p: 6, s: .05}]])},
  {id: 'secondcolour', label: 'Second colour', options: colours(CLOTH)},
  {id: 'bottom', label: 'Bottom', options: plain([['0', 'Jeans', {part: 'jeans', likely: {m: 32, f: 22}}], ['1', 'Slim jeans', {part: 'slim', likely: {m: 26, f: 27}}], ['2', 'Joggers', {part: 'joggers', likely: {m: 17, f: 10}}], ['3', 'Shorts', {part: 'shorts', likely: {m: 14, f: 5}}], ['4', 'Cargo', {part: 'cargo', only: 'm', likely: {m: 11}}], ['5', 'Salwar', {part: 'salwar', only: 'f', likely: {f: 14}}], ['6', 'Leggings', {part: 'leggings', only: 'f', likely: {f: 22}}]])},
  {id: 'bottomcolour', label: 'Bottom colour', options: colours([['Indigo', 0x2c3b57], ['Mid blue', 0x4a6485], ['Light blue', 0x8aa3ba], ['Black', 0x1d1e22], ['Grey', 0x5e6166], ['Khaki', 0xa38d69], ['Olive', 0x55573a], ['Beige', 0xc4b08f], ['White', 0xe4e0d8], ['Navy', 0x232f4b], ['Maroon', 0x5e2230], ['Brown', 0x59402f]])},
  {id: 'shoes', label: 'Shoes', options: plain([['0', 'Trainers', {part: 'trainers'}], ['1', 'Slippers', {part: 'sandals'}], ['2', 'Slip-ons', {part: 'loafers'}]])},
  {id: 'shoecolour', label: 'Shoe colour', options: colours([['White', 0xdedbd4], ['Black', 0x1c1c1f], ['Grey', 0x74777b], ['Navy', 0x27365a], ['Brown', 0x5b3c28], ['Tan', 0x9b7048], ['Red', 0x9c2b2e], ['Olive', 0x565a3c], ['Blue', 0x3a62a0], ['Pink', 0xc98a9c]])},
  {id: 'glasses', label: 'Glasses', options: plain([['0', 'None', {part: null}], ['1', 'Black frame', {part: 'glasses'}], ['2', 'Round, metal', {part: 'round'}]])},
  {id: 'bag', label: 'Bag', options: plain([['0', 'None', {part: null}], ['1', 'Backpack', {part: 'backpack'}]])},
  {id: 'card', label: 'ID card', options: plain([['0', 'None', {part: null}], ['1', 'Lanyard', {part: 'lanyard'}]])}
];
const byId = Object.fromEntries(looks.map(g => [g.id, g])), pick = (group, id) => byId[group].options.find(o => o.id === id) ?? byId[group].options[0];
/** The chosen option object of a group; what only fits the other body (option.only) becomes the most usual choice of this one. */
export const chosen = (parts, group) => {
  const o = pick(group, parts[group]);
  return !o.only || o.only === parts.body ? o : byId[group].options.filter(a => !a.only || a.only === parts.body).sort((a, b) => (b.likely?.[parts.body] ?? 0) - (a.likely?.[parts.body] ?? 0))[0];
};

export const encode = parts => 'a' + looks.map(g => pick(g.id, parts[g.id]).id).join('');
export function decode(look) {
  const code = validLook(look);
  return Object.fromEntries(looks.map((g, i) => [g.id, pick(g.id, code[0] === 'a' ? code[i + 1] : '').id]));
}

export const hash = text => { let h = 2166136261; for (const c of String(text)) h = Math.imul(h ^ c.charCodeAt(0), 16777619); return h >>> 0; };
export const random32 = seed => { let a = seed >>> 0; return () => { a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; };
/** Likely combinations; the numbers are weights by option id. */
const LIKELY = {
  body: {m: 62, f: 38}, build: {0: 40, 1: 26, 2: 9, 3: 12, 4: 7, 5: 8}, height: {0: 10, 1: 24, 2: 34, 3: 22, 4: 8}, skin: {0: 3, 1: 8, 2: 15, 3: 20, 4: 19, 5: 15, 6: 10, 7: 6, 8: 3, 9: 1},
  haircolour: {0: 58, 1: 27, 2: 10, 3: 2, 4: 1, 5: 1, 9: 1}, beard: {0: 38, 1: 24, 2: 20, 3: 18}, glasses: {0: 72, 1: 17, 2: 11}, bag: {0: 66, 1: 34}, card: {0: 70, 1: 30}, pattern: {0: 74, 1: 3, 2: 7, 3: 6, 4: 3, 5: 3, 6: 4}, bottomcolour: {0: 24, 1: 20, 2: 10, 3: 22, 4: 7, 5: 6, 6: 3, 7: 4, 9: 4}
};
export function random(seed = Math.floor(Math.random() * 4294967296)) {
  const r = random32(typeof seed === 'number' ? seed : hash(seed)), out = {};
  for (const g of looks) {
    const body = out.body, w = g.options.map(o => o.only && o.only !== body ? 0 : (o.likely?.[body] ?? LIKELY[g.id]?.[o.id] ?? (LIKELY[g.id] ? 0 : 10)));
    let t = r() * w.reduce((a, b) => a + b, 0), i = 0;
    while (i < w.length - 1 && (t -= w[i]) > 0) i++;
    out[g.id] = g.options[i].id;
  }
  // what nobody wears together, and checks belong on shirts
  if (out.top === '2') { out.pattern = r() < .3 ? '5' : '0'; if (out.bottom === '3' || out.bottom === '2') out.bottom = out.body === 'f' ? '6' : '0'; }
  if (out.build === '4') out.bag = out.card = '0';
  if (out.top === '1') out.pattern = '0124'[Math.floor(r() * 4)];
  if (out.top === '3' && out.pattern !== '6') out.pattern = '0';
  return encode(out);
}

const faces = new Map();
// round, jaw, chin, nose width, nose bridge, lips, mouth width, eyes, brows, cheekbones: what faces have in common here
const COMMON = {m: [-.05, .25, .05, -.05, .30, -.10, .05, .25, .10, -.10], f: [.05, -.30, -.10, -.35, .12, .10, -.05, .55, -.15, .05]};
/** Ten face layers from the face number, −1 to 1. */
export function face(id, body) {
  const key = id + body;
  if (!faces.has(key)) { const r = random32(hash('face' + id) + 11); faces.set(key, COMMON[body].map(c => { const v = (r() + r() + r()) / 1.5 - 1; return Math.max(-1, Math.min(1, c + v * 1.15)); })); }
  return faces.get(key);
}
