// The one campus everybody stands on: terrain, floors, solids and trunks from the generated data files.
// Built on first use, not on import, so that a Worker starts quickly.
import {createPhysics, decodeGround, decodeSolids, decodeTrunks} from './collision.mjs';
export * from './collision.mjs';

// A data file that does not exist yet must not stop the game from starting.
const none = () => ({});
const [ground, solids, trunks] = await Promise.all([
  import('./ground-data.mjs').catch(none), import('./solids-data.mjs').catch(none), import('./trunks-data.mjs').catch(none)
]);

let world = null;
/** The decoded shapes themselves, for debug views: {vertices, triangles, bounds, floors, blocks, trunks}. */
export const shapes = () => ({...decodeGround(ground), ...decodeSolids(solids.solids), trunks: decodeTrunks(trunks.trunks)});
export const campus = () => world ??= createPhysics(shapes());
/** Best standing height at (x, z) for a player whose feet are at y; null when blocked or off the map. */
export const height = (x, z, y = 0) => campus().height(x, z, y);
/** Is a body with its feet at y free of solids here? */
export const clear = (x, z, y) => campus().clear(x, z, y);
/** Fraction (0 to 1) of the segment a -> b that is free. */
export const raySolid = (ax, ay, az, bx, by, bz) => campus().raySolid(ax, ay, az, bx, by, bz);
export const terrain = (x, z) => campus().terrain(x, z);
export const openSpot = (x, z, y, reach, taken, drop) => campus().openSpot(x, z, y, reach, taken, drop);
