import test from 'node:test';
import assert from 'node:assert/strict';
import {createPhysics, decodeSolids, HEIGHT, RADIUS, STEP} from '../shared/collision.mjs';
import * as W from './world.mjs';

const world = createPhysics({...W.terrainMesh(), floors: W.floors, blocks: W.blocks, trunks: W.trunks});
const near = (a, b, d = 1e-6, text) => assert.ok(Math.abs(a - b) <= d, `${text ?? ''} ${a} is not ${b}`);

/** Height of the 5 m test mesh, whose cells are split from south-west to north-east. */
function meshHeight(x, z) {
  const e = Math.floor(x / 5) * 5, n = Math.floor(-z / 5) * 5, u = (x - e) / 5, v = (-z - n) / 5, g = (a, b) => W.ground(a, -b);
  const sw = g(e, n), ne = g(e + 5, n + 5);
  return u > v ? sw + (g(e + 5, n) - sw) * u + (ne - g(e + 5, n)) * v : sw + (g(e, n + 5) - sw) * v + (ne - g(e, n + 5)) * u;
}
test('terrain height matches the mesh and has no holes', () => {
  for (let i = 0; i < 4000; i++) {
    const x = (i * 37 % 230) - 115 + .013, z = (i * 91 % 229) - 114 + .017, h = world.terrain(x, z);
    assert.notEqual(h, null, `hole at ${x}, ${z}`);
    near(h, meshHeight(x, z), 1e-5, 'terrain');
  }
  assert.equal(world.height(500, 0, 0), null, 'outside the map');
});
test('storeys: the floor in reach is chosen, never the one above the head', () => {
  near(world.height(18, 0, .15), .15);
  near(world.height(18, 0, 3.2), 3.2);
  near(world.height(18, 0, 3), 3.2, 1e-6, 'one step up');
  near(world.height(18, 0, 2.7), .15, 1e-6, 'upper floor out of reach');
});
test('blocks and trunks stop a body, doorways let it through', () => {
  assert.equal(world.height(17, 3.9, 0), null, 'wall');
  assert.equal(world.height(17, 3.9 + .1 + RADIUS - .03, 0), null, 'body radius counts');
  assert.notEqual(world.height(17, 3.9 + .1 + RADIUS + .03, 0), null);
  near(world.height(19.7, 3.9, 0), .15, .16, 'doorway');
  assert.equal(world.height(8, 12, 0), null, 'trunk');
  assert.equal(world.clear(19.7, 3.9, 2.4 - HEIGHT + .1), false, 'lintel at head height');
  assert.equal(world.clear(0, -20, 0), false, 'inside the stage');
  near(world.height(0, -20, 1), 1, 1e-6, 'top of the stage can be stood on');
});
test('rays stop at solids and pass openings', () => {
  assert.equal(world.raySolid(0, 1.5, -5, 0, 1.5, 5), 1);
  const hit = world.raySolid(17, 1.5, 8, 17, 1.5, 0);
  near(hit, (8 - 4) / 8, .02, 'wall face');
  assert.equal(world.raySolid(19.7, 1.5, 8, 19.7, 1.5, 0), 1, 'through the doorway');
});
test('openSpot finds free ground and keeps away from others', () => {
  const a = world.openSpot(17, 3.9, 0, 6, null, 1);
  assert.ok(a && world.clear(a.x, a.z, a.y));
  const b = world.openSpot(0, 0, 0, 6, (x, z) => Math.hypot(x, z) < 2, 1);
  assert.ok(Math.hypot(b.x, b.z) >= 2);
});
test('records of the build pipeline decode to the game frame', () => {
  const raw = Buffer.from(new Float32Array([0, 3, 1, 2, 5, 3, 2, 5, 3, 4, 5, 1, 3, -1, 2, 0, 0, 1, 0, 1, 1]).buffer).toString('base64');
  const {floors, blocks} = decodeSolids(raw);
  assert.deepEqual(floors, [[[1, -2, 5], [3, -2, 5], [3, -4, 5]]]);
  assert.deepEqual([blocks[0].y0, blocks[0].y1, blocks[0].p.map(p => p.map(v => v + 0))], [-1, 2, [[0, 0], [1, 0], [1, -1]].map(p => p.map(v => v + 0))]);
});
test('height() costs less than 4 microseconds', () => {
  const n = 200000, start = performance.now();
  let sum = 0;
  for (let i = 0; i < n; i++) sum += world.height((i * 7 % 90) - 45, (i * 13 % 70) - 35, i % 4) ?? 0;
  const each = (performance.now() - start) / n * 1000;
  assert.ok(each < 4, each.toFixed(2) + ' us');
  assert.ok(Number.isFinite(sum) && STEP > 0);
});
