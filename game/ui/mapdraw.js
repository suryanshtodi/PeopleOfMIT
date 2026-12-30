// Draws public/world/minimap.json: the campus as a printed visitor map. Shared by the big map, the small map and the tickets.
let ready = null, data = null;
export const loadMap = () => ready ??= fetch('/public/world/minimap.json').then(r => { if (!r.ok) throw Error('The campus map could not be loaded.'); return r.json(); }).then(prepare).catch(error => { ready = null; throw error; });
export const mapData = () => data;

export const COLOUR = {
  land: '#dfe8cf', woods: '#a9c79a', woodsDark: '#93b685', lawns: '#c4dba9', bare: '#dcc3a0', paving: '#e9d9bd', water: '#7fc0d6', fence: '#7c8f79',
  road: '#ffffff', casing: '#b9c0ab', path: '#f3e6c8', pathCasing: '#cbb98d', shuttle: '#11805b',
  hostel: '#e3b98b', academic: '#cf6f52', mess: '#efc04a', food: '#efc04a', sports: '#7fae93', shop: '#8fa9c4', sight: '#e9c36a', gate: '#7a8a7a', other: '#d3cdbd', hub: '#b03f27',
  line: '#5c4a3b', ink: '#13211b'
};
const CAT = {hostel: 'hostel', academic: 'academic', mess: 'mess', food: 'mess', sports: 'sports', shop: 'shop', sight: 'sight', temple: 'sight'};

function area(polygons) {
  const path = new Path2D();
  for (const rings of polygons) for (const ring of rings) { ring.forEach(([x, z], i) => i ? path.lineTo(x, z) : path.moveTo(x, z)); path.closePath(); }
  return path;
}
const line = points => { const path = new Path2D(); points.forEach(([x, z], i) => i ? path.lineTo(x, z) : path.moveTo(x, z)); return path; };

function prepare(raw) {
  const d = {bounds: raw.bounds, areas: {}, roads: [], buildings: [], sports: [], fence: null, shuttle: null, plaza: raw.plaza};
  for (const key of ['woods', 'lawns', 'bare', 'paving', 'water']) d.areas[key] = area(raw[key] ?? []);
  d.sports = (raw.sports ?? []).map(s => ({kind: s.k, path: area(s.p)}));
  const by = new Map();
  for (const r of raw.roads ?? []) { const k = r.c + ':' + r.w; if (!by.has(k)) by.set(k, {foot: /path|foot|step|walk/.test(r.c), w: r.w, path: new Path2D()}); by.get(k).path.addPath(line(r.p)); }
  d.roads = [...by.values()].sort((a, b) => b.foot - a.foot || a.w - b.w);
  const kinds = new Map();
  for (const b of raw.buildings ?? []) {
    const c = CAT[b.c] ?? 'other';
    if (!kinds.has(c)) kinds.set(c, new Path2D());
    kinds.get(c).addPath(area([].concat(b.p[0][0].length === 2 && typeof b.p[0][0][0] === 'number' ? [b.p] : b.p)));
  }
  d.buildings = [...kinds].map(([c, path]) => ({c, path}));
  d.fence = line(raw.fence ?? []); d.fence.closePath();
  if (raw.shuttle?.length) { d.shuttle = line(raw.shuttle); d.shuttle.closePath(); }
  // Trees as small marks inside the woods, always in the same places.
  const [x0, z0, x1, z1] = raw.bounds, test = document.createElement('canvas').getContext('2d');
  d.trees = [];
  let seed = 7;
  const rnd = () => (seed = seed * 16807 % 2147483647) / 2147483647;
  for (let x = x0; x < x1; x += 15) for (let z = z0; z < z1; z += 15) {
    const px = x + rnd() * 13, pz = z + rnd() * 13;
    if (test.isPointInPath(d.areas.woods, px, pz, 'evenodd')) d.trees.push([px, pz, 3.2 + rnd() * 2.6]);
  }
  return data = d;
}

/** Paints everything between two corners. view: {x, z (middle), scale (pixels per metre), w, h (pixels)} */
export function drawMap(g, view, {shuttle = false, trees = true} = {}) {
  const d = data, {x, z, scale: s, w, h} = view;
  g.setTransform(1, 0, 0, 1, 0, 0);
  g.fillStyle = COLOUR.woods;
  g.fillRect(0, 0, w, h);
  if (!d) return;
  g.setTransform(s, 0, 0, s, w / 2 - x * s, h / 2 - z * s);
  g.lineJoin = 'round'; g.lineCap = 'round';
  const px = v => v / s, area = (path, colour, edge, width) => { g.fillStyle = colour; g.fill(path, 'evenodd'); if (edge) { g.strokeStyle = edge; g.lineWidth = px(width); g.stroke(path); } };
  g.fillStyle = COLOUR.land; g.fill(d.fence);
  area(d.areas.woods, COLOUR.woods);
  area(d.areas.lawns, COLOUR.lawns); area(d.areas.bare, COLOUR.bare); area(d.areas.paving, COLOUR.paving);
  if (trees && s > .35) {
    g.fillStyle = COLOUR.woodsDark;
    const x0 = x - w / 2 / s - 6, x1 = x + w / 2 / s + 6, z0 = z - h / 2 / s - 6, z1 = z + h / 2 / s + 6;
    g.beginPath();
    for (const [tx, tz, r] of d.trees) if (tx > x0 && tx < x1 && tz > z0 && tz < z1) { g.moveTo(tx + r, tz); g.arc(tx, tz, r, 0, 7); }
    g.fill();
  }
  area(d.areas.water, COLOUR.water, '#3f8ba6', 1);
  for (const r of d.roads) { g.strokeStyle = r.foot ? COLOUR.pathCasing : COLOUR.casing; g.lineWidth = Math.max(r.w, px(r.foot ? 1 : 2)) + px(r.foot ? 1 : 2); if (!r.foot) g.stroke(r.path); }
  for (const r of d.roads) { g.strokeStyle = r.foot ? COLOUR.path : COLOUR.road; g.lineWidth = Math.max(r.w, px(r.foot ? 1.2 : 2)); g.stroke(r.path); }
  for (const c of d.sports) area(c.path, /track/.test(c.kind) ? '#c5603f' : /hockey|water|pool/.test(c.kind) ? '#4f9fc0' : /court|tennis|basket/.test(c.kind) ? '#5f9f86' : '#8fc07a', '#ffffff', 1.2);
  if (shuttle && d.shuttle) {
    // The buggy route is a line of kerb stones.
    g.lineCap = 'butt';
    g.strokeStyle = '#08271f'; g.lineWidth = px(6); g.stroke(d.shuttle);
    g.strokeStyle = COLOUR.road; g.lineWidth = px(3.6); g.stroke(d.shuttle);
    g.strokeStyle = COLOUR.shuttle; g.setLineDash([px(9), px(9)]); g.stroke(d.shuttle); g.setLineDash([]);
  }
  for (const b of d.buildings) {
    if (s > .9) { g.save(); g.translate(1.1, 1.5); g.fillStyle = '#13211b2e'; g.fill(b.path, 'evenodd'); g.restore(); }
    area(b.path, COLOUR[b.c], COLOUR.line, s > 1.2 ? 1.2 : .7);
  }
  if (d.plaza) {
    const c = d.plaza.c ?? [0, 0], r = d.plaza.r;
    g.fillStyle = '#f0dcae'; g.beginPath(); g.arc(c[0], c[1], r * .72, 0, 7); g.fill();
    g.strokeStyle = COLOUR.hub; g.lineWidth = Math.max(.8, px(1.2));
    for (const k of [.72, .5, .26]) { g.beginPath(); g.arc(c[0], c[1], r * k, 0, 7); g.stroke(); }
  }
  g.strokeStyle = COLOUR.fence; g.lineWidth = px(1.4); g.setLineDash([px(6), px(4)]); g.stroke(d.fence); g.setLineDash([]);
  g.setTransform(1, 0, 0, 1, 0, 0);
}
/** A small framed piece of the map for tickets and cards. */
export function snippet(canvas, {x, z}, size, metres, mark = true) {
  const k = Math.min(2, devicePixelRatio || 1), [w, hh] = size;
  canvas.width = w * k; canvas.height = hh * k;
  loadMap().then(() => {
    const g = canvas.getContext('2d');
    drawMap(g, {x, z, scale: w * k / metres, w: w * k, h: hh * k});
    if (!mark) return;
    g.fillStyle = '#b03f27'; g.strokeStyle = '#fff'; g.lineWidth = 2.5 * k;
    g.beginPath(); g.arc(w * k / 2, hh * k / 2, 6 * k, 0, 7); g.fill(); g.stroke();
  }).catch(() => {});
  return canvas;
}
