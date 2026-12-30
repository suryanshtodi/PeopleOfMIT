// A small synthetic campus for tests: hills, a two-storey house with stairs, a stage, walls, a pit and trees.
// Coordinates are game frame [x, z]. Also usable instead of the generated data files (see hooks.mjs).
export const sq = (x, z, w, d) => [[x - w / 2, z - d / 2], [x + w / 2, z - d / 2], [x + w / 2, z + d / 2], [x - w / 2, z + d / 2]];
export const flat = (p, y) => p.map(([x, z]) => [x, z, y]);
const wall = (x, z, w, d, y0 = 0, y1 = 3) => ({p: sq(x, z, w, d), y0, y1});

export const SIZE = 120;
export const ground = (x, z) => {
  const r = Math.hypot(x, z);
  return r < 45 ? 0 : Math.min(1, (r - 45) / 15) * (2.2 * Math.sin(x / 11) * Math.cos(z / 13));
};
export function terrainMesh(cell = 5) {
  const n = 2 * SIZE / cell, vertices = [], triangles = [];
  for (let j = 0; j <= n; j++) for (let i = 0; i <= n; i++) {
    const e = i * cell - SIZE, north = j * cell - SIZE;
    vertices.push(e, north, ground(e, -north));
    if (i < n && j < n) { const a = j * (n + 1) + i; triangles.push(a, a + 1, a + n + 2, a, a + n + 2, a + n + 1); }
  }
  return {vertices, triangles};
}

// House 10 x 8 at (20, 0): ground floor .15, upper floor 3.2 with a stair well on the east side.
const H = [20, 0];
const stairs = [];
for (let i = 0; i < 18; i++) stairs.push(flat(sq(23.9, 3 - i * .28 - .14, 1.6, .28), .15 + 3.05 * (i + 1) / 18));
export const floors = [
  flat(sq(...H, 10, 8), .15),
  flat(sq(19, 0, 8, 8), 3.2), flat(sq(24, -3.02, 2, 1.96), 3.2),
  ...stairs,
  [[-20, -4, 0], [-14, -4, 1.8], [-14, 0, 1.8], [-20, 0, 0]],                      // ramp up to a deck
  flat(sq(-11, -2, 6, 6), 1.8)
];
export const blocks = [
  wall(15.1, 0, .2, 8, 0, 6), wall(24.9, 0, .2, 8, 0, 6), wall(20, -3.9, 10, .2, 0, 6),
  wall(17, 3.9, 4, .2, 0, 6), wall(22.7, 3.9, 4.6, .2, 0, 6), wall(19.7, 3.9, 1.4, .2, 2.4, 6),   // 1.4 m doorway at x 19 to 20.4
  wall(0, -20, 8, 5, -1, 1),                                                    // stage, 1 m high
  wall(0, 20, 6, .1), wall(3, 23, .1, 6), wall(-3, 23, .1, 6), wall(0, 26, 6, .1),   // sealed room of thin walls
  wall(-30, 20, 4, 4, 0, .3), wall(-30, 26, 1, 6, 0, .9),                          // low step, bench wall
  wall(-26, 20, .3, 8, 0, 2), wall(-25.4, 20, .3, 8, 0, 2),                          // 0.3 m gap between two walls
  {p: [[30, 20], [38, 20], [38, 28], [36, 28], [36, 22], [32, 22], [32, 28], [30, 28]], y0: 0, y1: 3}   // concave U
];
export const trunks = [{x: 8, z: 12, y: 0, r: .3}, {x: -8, z: 14, y: 0, r: .5}];
export const spotList = [
  ...Array.from({length: 24}, (_, i) => ({id: 'seat-' + i, kind: 'seat', p: [-8 + (i % 12) * 1.1, 34 + Math.floor(i / 12) * 1.2, .45], deg: -90})),
  {id: 'canteen', kind: 'shop', p: [0, -12, 0], deg: 90, label: 'Counter'},                 // open all day
  {id: 'home-16', kind: 'door', p: [-24, -8, 0], deg: 0, label: 'Block 16', block: '16'},
  {id: 'rack', kind: 'cycle', p: [8, 6, 0], deg: 0},
  {id: 'board-1', kind: 'info', p: [-6, 6, 0], deg: 0}
];

// A round buggy route of 38 m radius with three stops.
export const lanes = Array.from({length: 72}, (_, i) => [38 * Math.cos(i * Math.PI / 36), 38 * Math.sin(i * Math.PI / 36)]);
export const spine = lanes, spur = [], stopIndices = [0, 24, 48];
export const BUGGY_STOPS = ['east', 'north-west', 'south-west'].map((id, wpIndex) => ({id, name: id, wpIndex}));
