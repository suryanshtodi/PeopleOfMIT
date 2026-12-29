// Interaction points placed by the modellers, in the game frame, with quick lookup by id and by position.
import {spots as raw} from './spots-data.mjs';

/** @returns {{id, kind, x, y, z, yaw}} plus whatever extra data the modeller attached (label, sells, open...) */
export function toSpot({p, deg = 0, ...rest}) {
  const a = deg * Math.PI / 180;
  // deg turns anticlockwise from east; game yaw is atan2(dx, dz) with z = -north.
  return {...rest, x: p[0], y: p[2], z: -p[1], yaw: Math.atan2(Math.cos(a), -Math.sin(a))};
}
const CELL = 8, key = (x, z) => Math.floor(x / CELL) * 4096 + Math.floor(z / CELL);

export function createSpots(list) {
  const all = list.map(toSpot), ids = new Map(all.map(s => [s.id, s])), grid = new Map();
  for (const s of all) {
    const k = key(s.x, s.z);
    if (grid.has(k)) grid.get(k).push(s); else grid.set(k, [s]);
  }
  /** Calls fn(spot, distance) for every spot within `radius` metres on the same storey. */
  function near(x, y, z, radius, fn) {
    for (let i = Math.floor((x - radius) / CELL); i <= Math.floor((x + radius) / CELL); i++)
      for (let j = Math.floor((z - radius) / CELL); j <= Math.floor((z + radius) / CELL); j++) {
        const cell = grid.get(i * 4096 + j);
        if (cell) for (const s of cell) {
          const d = Math.hypot(s.x - x, s.z - z);
          if (d <= radius && Math.abs(s.y - y) < 1.9) fn(s, d);
        }
      }
  }
  function nearest(x, y, z, radius, test) {
    let best = null, limit = Infinity;
    near(x, y, z, radius, (s, d) => { if (d < limit && test(s)) { best = s; limit = d; } });
    return best;
  }
  return {all, get: id => ids.get(id) ?? null, near, nearest, kind: k => all.filter(s => s.kind === k)};
}

export const spots = createSpots(raw ?? []);
/** Kinds a player occupies alone, one player per spot and room. */
export const isSeat = s => s.kind === 'seat' || s.kind === 'bed' || s.kind === 'desk';
/** The old arcade counter stays usable until the modelled plaza publishes a shop. */
const counter = {id: 'canteen', kind: 'shop', x: -4.24, y: .6, z: -23.67, yaw: 0};
export const SHOP_REACH = 3;
/** The counter this player can order from, or null. */
export function shopNear({x, y, z}) {
  return spots.nearest(x, y, z, SHOP_REACH, s => s.kind === 'shop') ??
    (shops[0] === counter && y < 2 && Math.hypot(x - counter.x, z - counter.z) <= SHOP_REACH ? counter : null);
}
const modelled = spots.kind('shop');
export const shops = modelled.length ? modelled : [counter];
export function shopDistance({x, z}) {
  let best = Infinity;
  for (const s of shops) best = Math.min(best, Math.hypot(s.x - x, s.z - z));
  return Math.round(best);
}
