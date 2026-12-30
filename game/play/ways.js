// Ways over the campus for missions: the road map as a graph, short searches around doors, and lines to run along.
import {campus} from '../../shared/physics.mjs';

const STEP = 8, JOIN = 7.5;
/** Foot links over open ground that the road map does not know: [x, z, x, z]. */
const LINKS = [[250, 295, 250, 345]];
let graph = null;
export const setRoads = roads => { graph = build(roads); };
/** Loads the road map once. */
let loading = null;
export const ready = () => loading ??= fetch(new URL('../../public/world/minimap.json', import.meta.url)).then(r => r.json()).then(map => setRoads(map.roads)).catch(e => console.warn('No road map for missions: ' + e.message));

function build(roads) {
  const nodes = [], cells = new Map(), key = (x, z) => Math.floor(x / JOIN) * 8192 + Math.floor(z / JOIN);
  const add = (x, z, road) => { const n = {i: nodes.length, x, z, road, to: []}, k = key(x, z); nodes.push(n); if (cells.has(k)) cells.get(k).push(n); else cells.set(k, [n]); return n; };
  const link = (a, b, k) => { const d = Math.hypot(a.x - b.x, a.z - b.z) * k; a.to.push([b.i, d]); b.to.push([a.i, d]); };
  roads.forEach((r, road) => {
    // Busy town roads are a detour nobody should be sent on.
    let last = null;
    for (const [x, z] of r.p) {
      if (!last) { last = add(x, z, road); continue; }
      const from = last, d = Math.hypot(x - from.x, z - from.z), n = Math.max(1, Math.ceil(d / STEP));
      for (let i = 1; i <= n; i++) { const next = add(from.x + (x - from.x) * i / n, from.z + (z - from.z) * i / n, road); link(last, next, r.c === 'town' ? 1.6 : r.c === 'track' ? 1.05 : 1); last = next; }
    }
  });
  const around = (x, z, fn) => { const a = Math.floor(x / JOIN), b = Math.floor(z / JOIN); for (let i = a - 1; i <= a + 1; i++) for (let j = b - 1; j <= b + 1; j++) for (const n of cells.get(i * 8192 + j) ?? []) fn(n); };
  for (const n of nodes) {
    const best = new Map();
    around(n.x, n.z, m => { const d = Math.hypot(m.x - n.x, m.z - n.z); if (m.road !== n.road && d < JOIN && !(best.get(m.road)?.d <= d)) best.set(m.road, {m, d}); });
    for (const {m} of best.values()) link(n, m, 1.02);
  }
  const at = (x, z) => nodes.reduce((a, b) => Math.hypot(b.x - x, b.z - z) < Math.hypot(a.x - x, a.z - z) ? b : a);
  for (const [a, b, c, d] of LINKS) if (nodes.length) link(at(a, b), at(c, d), 1);
  return {nodes, roads};
}
class Heap {
  list = [];
  push(f, v) { const a = this.list; let i = a.push([f, v]) - 1; while (i) { const p = i - 1 >> 1; if (a[p][0] <= a[i][0]) break; [a[p], a[i]] = [a[i], a[p]]; i = p; } }
  pop() { const a = this.list, top = a[0], last = a.pop(); if (a.length) { a[0] = last; for (let i = 0; ;) { let c = 2 * i + 1; if (c >= a.length) break; if (a[c + 1]?.[0] < a[c][0]) c++; if (a[i][0] <= a[c][0]) break; [a[c], a[i]] = [a[i], a[c]]; i = c; } } return top[1]; }
  get size() { return this.list.length; }
}
const nearest = (x, z, test) => { let best = null, limit = Infinity; for (const n of graph.nodes) { const d = Math.hypot(n.x - x, n.z - z); if (d < limit && (!test || test(graph.roads[n.road]))) { limit = d; best = n; } } return best; };

/** Is the straight line between two places free of walls, posts and steps? */
function plain(ax, az, bx, bz, wide = 0) {
  const w = campus(), d = Math.hypot(bx - ax, bz - az), n = Math.ceil(d), sx = -(bz - az) / (d || 1) * wide, sz = (bx - ax) / (d || 1) * wide;
  let y = null;
  for (let i = 0; i <= n; i++) {
    const x = ax + (bx - ax) * i / n, z = az + (bz - az) * i / n, t = w.terrain(x, z), h = t === null ? null : w.height(x, z, t + .3);
    if (h === null || y !== null && Math.abs(h - y) > .45 || !w.clear(x, z, h) || wide && !(w.clear(x + sx, z + sz, h) && w.clear(x - sx, z - sz, h))) return false;
    y = h;
  }
  return true;
}
/** Shortest way between two points over roads: list of [x, z]. avoid(road) -> factor on the length, for a detour. */
function overland(from, to, avoid, loose, yaw) {
  const a = nearest(from.x, from.z), b = nearest(to.x, to.z), n = graph.nodes.length, dist = new Float64Array(n).fill(Infinity), up = new Int32Array(n).fill(-1), open = new Heap();
  // Any road close to the start will do, whichever leads there sooner.
  const reach = Math.hypot(a.x - from.x, a.z - from.z) + (loose ? 14 : 0);
  for (const s of loose ? graph.nodes : [a]) { const d = Math.hypot(s.x - from.x, s.z - from.z); if (d > reach || loose && s !== a && !plain(from.x, from.z, s.x, s.z, yaw === undefined ? 0 : .8)) continue; const cost = d * 1.5 + (yaw !== undefined && (s.x - from.x) * Math.sin(yaw) + (s.z - from.z) * Math.cos(yaw) < 1 ? 60 : 0); dist[s.i] = cost; open.push(cost, s.i); }
  while (open.size) {
    const u = open.pop();
    if (u === b.i) break;
    for (const [v, d] of graph.nodes[u].to) { const g = dist[u] + d * (avoid?.(graph.roads[graph.nodes[v].road], graph.nodes[v]) ?? 1); if (g < dist[v] - 1e-9) { dist[v] = g; up[v] = u; open.push(g + Math.hypot(graph.nodes[v].x - b.x, graph.nodes[v].z - b.z) * .98, v); } }
  }
  const path = [];
  for (let i = b.i; i >= 0; i = up[i]) path.push([graph.nodes[i].x, graph.nodes[i].z]);
  return path.reverse();
}

/** A* on the collision world for the last metres to a door or bench. Points are {x, y, z}; returns [x, z][] or null. */
export function closeWay(from, to, near = 1.3, limit = 14000) {
  const w = campus(), C = .5, key = (i, j, y) => (i + 4096) * 8192 * 64 + (j + 4096) * 64 + (Math.round(y / .8) + 32 & 63), open = new Heap(), best = new Map();
  const i0 = Math.round(from.x / C), j0 = Math.round(from.z / C), first = {i: i0, j: j0, y: from.y, g: 0, up: null};
  best.set(key(i0, j0, from.y), 0); open.push(0, first);
  for (let count = 0; open.size && count < limit; count++) {
    const n = open.pop(), x = n.i * C, z = n.j * C;
    if (Math.hypot(x - to.x, z - to.z) < near && Math.abs(n.y - to.y) < 1.5) {
      const path = [];
      for (let m = n; m; m = m.up) path.push([m.i * C, m.j * C]);
      return path.reverse();
    }
    if (n.g > best.get(key(n.i, n.j, n.y)) + 1e-6) continue;
    for (let a = -1; a <= 1; a++) for (let b = -1; b <= 1; b++) if (a || b) {
      let y = n.y, ok = true;
      for (const t of [.5, 1]) {
        const h = w.height(x + a * C * t, z + b * C * t, y);
        if (h === null || y - h > .5 || h > y && w.kind === 0 && h - y > .6 * C * Math.hypot(a, b)) { ok = false; break; }
        y = h;
      }
      if (!ok) continue;
      const u = x + a * C, v = z + b * C;
      let tight = 0;
      for (const [p, q] of [[.45, 0], [-.45, 0], [0, .45], [0, -.45]]) if (!w.clear(u + p, v + q, y)) tight++;
      const g = n.g + C * Math.hypot(a, b) * (1 + tight * .8), k = key(n.i + a, n.j + b, y);
      if (g < (best.get(k) ?? Infinity) - 1e-6) { best.set(k, g); open.push(g + Math.hypot(u - to.x, v - to.z), {i: n.i + a, j: n.j + b, y, g, up: n}); }
    }
  }
  return null;
}

/** A line to follow: `at(s, side)` gives a point s metres along it, `project(x, z)` the way back. */
export class Line {
  constructor(points) {
    this.p = points.filter((q, i) => !i || Math.hypot(q[0] - points[i - 1][0], q[1] - points[i - 1][1]) > .05);
    this.s = [0];
    for (let i = 1; i < this.p.length; i++) this.s.push(this.s[i - 1] + Math.hypot(this.p[i][0] - this.p[i - 1][0], this.p[i][1] - this.p[i - 1][1]));
    this.length = this.s.at(-1);
  }
  segment(s) { let lo = 0, hi = this.p.length - 2; while (lo < hi) { const m = lo + hi + 1 >> 1; if (this.s[m] <= s) lo = m; else hi = m - 1; } return lo; }
  /** side: metres to the right of the line. */
  at(s, side = 0, out = {}) {
    s = Math.max(0, Math.min(this.length, s));
    const i = this.segment(s), [ax, az] = this.p[i], [bx, bz] = this.p[i + 1], d = this.s[i + 1] - this.s[i] || 1, k = (s - this.s[i]) / d, dx = (bx - ax) / d, dz = (bz - az) / d;
    out.x = ax + (bx - ax) * k - dz * side; out.z = az + (bz - az) * k + dx * side; out.yaw = Math.atan2(dx, dz);
    return out;
  }
  /** Nearest place on the line: {s, side, d}. Searches around `hint` first when given. */
  project(x, z, hint) {
    let best = {s: 0, side: 0, d: Infinity};
    const look = (from, to) => {
      for (let i = from; i < to; i++) {
        const [ax, az] = this.p[i], ex = this.p[i + 1][0] - ax, ez = this.p[i + 1][1] - az, l = this.s[i + 1] - this.s[i];
        const t = Math.max(0, Math.min(1, ((x - ax) * ex + (z - az) * ez) / (l * l))), ox = x - ax - ex * t, oz = z - az - ez * t, d = Math.hypot(ox, oz);
        if (d < best.d) best = {s: this.s[i] + t * l, side: (ox * -ez + oz * ex) / l, d};
      }
    };
    if (hint !== undefined) look(Math.max(0, this.segment(Math.max(0, hint - 25))), Math.min(this.p.length - 1, this.segment(Math.min(this.length, hint + 40)) + 1));
    if (best.d > 25) look(0, this.p.length - 1);
    return best;
  }
}
/** Rounds corners so that people and guides do not turn on the spot. */
function soften(points) {
  let p = points;
  for (let n = 0; n < 2; n++) p = p.flatMap((q, i) => !i || i === p.length - 1 ? [q] : [[q[0] * .75 + p[i - 1][0] * .25, q[1] * .75 + p[i - 1][1] * .25], [q[0] * .75 + p[i + 1][0] * .25, q[1] * .75 + p[i + 1][1] * .25]]);
  return p;
}
/** The road map is coarser than the campus: moves every point that touches a railing, post or wall to the side with room. */
function clean(points, y) {
  const w = campus(), out = [points[0]], fits = (x, z, h) => h !== null && [-1, 1].every(d => w.terrain(x + d, z) !== null && w.terrain(x, z + d) !== null) && w.clear(x, z, h) && w.clear(x + .45, z, h) && w.clear(x - .45, z, h) && w.clear(x, z + .45, h) && w.clear(x, z - .45, h);
  let last = 0;
  for (let i = 1; i < points.length; i++) {
    const [ax, az] = points[i - 1], [bx, bz] = points[i], d = Math.hypot(bx - ax, bz - az), n = Math.max(1, Math.ceil(d / 1.6));
    for (let k = 1; k <= n; k++) {
      const x = ax + (bx - ax) * k / n, z = az + (bz - az) * k / n, level = (u, v) => { const t = w.terrain(u, v), h = w.height(u, v, y); return h !== null && Math.abs(h - y) < 1.3 ? h : t === null ? null : w.height(u, v, t + .3); };
      let best = null;
      if (i < points.length - 1 || k < n) for (const s of [0, ...[.4, -.4, .8, -.8, 1.2, -1.2, 1.7, -1.7, 2.3, -2.3].sort((p, q) => Math.abs(p - last) - Math.abs(q - last))]) {
        const u = x - (bz - az) / (d || 1) * s, v = z + (bx - ax) / (d || 1) * s, h = level(u, v);
        if (fits(u, v, h)) { best = [u, v]; y = h; last = s; break; }
      }
      out.push(best ?? [x, z]);
    }
  }
  return out;
}
/**
 * The way from a to b ({x, y, z}): straight search when both are close, otherwise the roads with short searches at both ends.
 * Returns a Line, or null before the road map has arrived.
 */
export function way(a, b, {avoid, near = 1.3} = {}) {
  const w = campus(), far = Math.hypot(a.x - b.x, a.z - b.z);
  if (far < 45) { const direct = closeWay(a, b, near); if (direct) return new Line([[a.x, a.z], ...direct]); }
  if (!graph) return new Line([[a.x, a.z], [b.x, b.z]]);
  const end = ([x, z], y) => { const h = w.terrain(x, z); return {x, y: h ?? y, z}; };
  // Cut the ends off where the search from the door reaches the road.
  let points = soften(overland(a, b, avoid, true)), first = closeWay(end(points[0], a.y), a, 1.3, 9000);
  if (!first) { points = soften(overland(a, b, avoid, false)); first = closeWay(end(points[0], a.y), a, 1.3); }
  const last = closeWay(end(points.at(-1), b.y), b, near);
  // Where the way from the door meets the road, the part of the road behind that point is left out.
  const start = first ? first.reverse() : [[a.x, a.z]], path = clean(points, end(points[0], a.y).y);
  return new Line([[a.x, a.z], ...start.slice(1), ...path, ...last ? last.slice(1) : [[b.x, b.z]]]);
}
/** The way of a vehicle: only roads, smooth, on the left side of them. a.yaw: turning round counts as a detour. */
export function drive(a, b, avoid) {
  if (!graph) return new Line([[a.x, a.z], [b.x, b.z]]);
  const road = soften(overland(a, b, avoid, a.yaw !== undefined, a.yaw)), line = road.length > 1 ? new Line(road) : new Line([[a.x, a.z], [b.x, b.z]]), points = [[a.x, a.z]];
  const from = line.project(a.x, a.z).s, to = line.project(b.x, b.z).s;
  for (let s = from + 6; s < to - 5; s += 4) { const p = line.at(s, -1.5); points.push([p.x, p.z]); }
  return new Line([...points, [b.x, b.z]]);
}
/** Centre lines of roads, for traffic and passengers: roads(r => r.c === 'main'). */
export const roads = test => graph ? graph.roads.filter(test) : [];
export const roadNear = (x, z, test) => graph && nearest(x, z, test);
/** Places on side roads between lo and hi metres beside a stretch of a Line: [{x, z, s, d}]. */
export function beside(line, from, to, lo, hi) {
  const found = [];
  for (const n of graph?.nodes ?? []) {
    if (graph.roads[n.road].c === 'town') continue;
    const q = line.project(n.x, n.z);
    if (q.s >= from && q.s <= to && q.d >= lo && q.d <= hi) found.push({x: n.x, z: n.z, s: q.s, d: q.d});
  }
  return found;
}
