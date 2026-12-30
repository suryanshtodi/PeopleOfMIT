// Campus directory. Facts come from the 2026 research briefs, positions from world/place.py.
// pos is [x, z] in the game frame (x east, z = -north); r is the radius that still counts as being there.
const P = (id, short, name, cat, e, n, r, desc, more) => ({id, short, name, cat, pos: [e, -n], r, desc, ...more});
const B = (n, e, north, r, desc, more) => P('b' + n, 'B' + n, 'Block ' + n, 'hostel', e, north, r, desc,
  {for: [5, 6, 9, 10, 14, 15, 16, 17, 18, 19, 20, 23].includes(n) ? 'boys' : 'girls', ...more});

export const PLACES = [
  P('sp', 'SP', 'Student Plaza', 'hub', 0, 0, 32, 'The round heart of campus: two shop buildings, two seating walls and two colonnades. Everyone calls it SP.'),

  P('ab1', 'AB1', 'Academic Block 1', 'academic', -46, 588.5, 62, 'The main block. Three storeys of open corridors around a lawn, a stage at the south end and the big canopy at the front.'),
  P('ab2', 'AB2', 'Academic Block 2', 'academic', 65.2, 577.9, 58, 'A cluster of linked blocks around small tree-filled courts, joined to AB1 by an overhead link.'),
  P('ab3', 'AB3', 'Academic Block 3', 'academic', -33.7, 444.5, 34, 'Terracotta brick with curved balconies and yellow bands. A skybridge crosses to AB4.'),
  P('ab4', 'AB4', 'AB4 Innovation Centre', 'academic', -68.9, 454.6, 32, 'Six storeys around a blue glass drum with two white fins.'),
  P('ab5', 'AB5', 'Academic Block 5', 'academic', 36.1, 699, 72, 'The largest block on campus, built around a sunken green court.'),
  P('nlh', 'NLH', 'New Lecture Hall', 'academic', -34.7, 511.5, 36, 'Lecture halls between AB1 and the library.'),
  P('library', 'Library', 'Central Library', 'academic', 1.5, 476.2, 28, 'Five levels, stepped back in terraces, with skylights along the roof.'),
  P('kef', 'KEF', 'KEF R&D Centre', 'academic', 92.9, 502.5, 30, 'Two pale concrete boxes with scattered window frames painted yellow inside.'),
  P('chemical', 'Chemical', 'Chemical Block', 'academic', -56, 339.7, 40, 'Chemical Engineering, with Humanities and Management. Two storeys and a tiled porch.'),
  P('design', 'Design', 'Department of Design', 'academic', 167.9, -753.6, 58, 'At the far south end of campus.'),
  P('techshop', 'TechShop', 'TechShop', 'academic', 37, -268, 28, 'Tall ringed brick arches, balconies under pink canopies and a woven brick side wall. Opposite the Sports Park.'),
  P('workshops', 'Workshops', 'Workshops', 'academic', -12, 345, 42, 'Four low saw-tooth and gable-roofed sheds under big rain trees, south of AB3.'),

  P('fc1', 'FC1', 'Food Court 1', 'mess', 79.7, 25.4, 34, 'The one with the giant concrete rings, like a spiral notebook. A row of shops on the south side.'),
  P('fc2', 'FC2', 'Food Court 2', 'mess', 341.4, -193, 34, 'A curved hall under a big orange roof, between the hostel towers.'),
  P('ananya', 'Ananya', 'Ananya Mess', 'mess', 12.8, 222.5, 22, 'Between Blocks 1 and 2.'),
  P('ashraya', 'Ashraya', 'Ashraya Mess', 'mess', 47.4, 103.9, 20, 'Red-tiled single-storey mess between Blocks 3 and 4.'),
  P('adithya-mess', 'Adithya', 'Adithya Mess', 'mess', 58.1, -80.9, 20, 'Red-tiled single-storey mess between Blocks 5 and 6.'),
  P('apoorva-mess', 'Apoorva', 'Apoorva Mess', 'mess', 117.5, -162.5, 16, 'Open late, near Blocks 8 and 14.'),
  P('annapoorna', 'Annapoorna', 'Annapoorna Mess', 'mess', 209.6, -425.5, 30, 'Next to Block 9.'),
  P('sindhi-mess', 'Sindhi', 'Sindhi Mess', 'mess', 140.1, -19.7, 10, 'A small old house by the forest path, closed on Sundays.'),
  P('aradhana', 'Aradhana', 'Aradhana Mess', 'mess', -165, -446, 9, 'Inside Block 12.'),

  B(1, -19.5, 247.1, 24, 'Three storeys around a grass court, under clay tiles. Next to Ananya Mess.'),
  B(2, -4.8, 186.4, 24, 'Three storeys around a grass court, under clay tiles. Next to Ananya Mess.'),
  B(3, 7.4, 127.6, 24, 'Clay-tiled courtyard block by Ashraya Mess.'),
  B(4, 20.5, 67.2, 24, 'Clay-tiled courtyard block, the closest one to Gate 2.'),
  B(5, 49, -53.1, 26, 'Clay-tiled courtyard block just south of the plaza, beside Adithya Mess.'),
  B(6, 61.1, -108.6, 26, 'Clay-tiled courtyard block beside Adithya Mess.'),
  B(7, 60.6, -169.3, 20, 'Four storeys, opposite Block 21.'),
  B(8, 149.6, -136, 18, 'Four storeys, tucked behind Blocks 6 and 7.'),
  B(9, 209.4, -345.6, 48, 'Two courtyards, four storeys and red-brown bands. Annapoorna Mess is next door.'),
  B(10, 139.7, -595.5, 66, 'Two linked squares around garden courts, painted cream and terracotta.'),
  B(11, -93.9, -474.6, 26, 'Three storeys, behind Block 12.'),
  B(12, -177.7, -441.4, 26, 'Open corridors around a court, with Aradhana Mess inside.'),
  B(13, 66.5, 187.3, 50, 'One very long bar with tall red window strips.'),
  B(14, 234.7, -231.2, 46, 'Twelve-storey tower, the twin of Block 15.'),
  B(15, 275.6, -222.6, 46, 'Twelve-storey tower, the twin of Block 14.'),
  B(16, 351.3, -130.9, 46, 'Twelve-storey tower at the bottom of Temple Run, near FC2.'),
  B(17, 380.6, -243.2, 46, 'Twelve-storey tower, almost a mirror image of Block 16.'),
  B(18, 365.5, -22.6, 44, 'Long yellow block on the eastern slope.'),
  B(19, 393, -120, 42, 'Long yellow block behind Block 16.'),
  B(20, 421.1, -237.4, 42, 'The easternmost hostel, a long yellow block beside Block 17.'),
  B(21, 12, -206.5, 40, 'The New Ladies Block: two bars beside the TechShop.'),
  B(22, -1.7, -103.8, 42, 'Five storeys with louvred panels, freshly painted white, just south of the plaza.'),
  B(23, 139, 639, 20, 'The Regency, a former hotel close to AB5.', {name: 'Block 23 (Regency)'}),

  P('sports-park', 'Sports Park', 'MIT Sports Park', 'sports', 90, -392, 88, 'Opened in 2026: a 400 m track with eight lanes around a football pitch.'),
  P('hockey', 'Hockey', 'Hockey Turf', 'sports', -18, -392, 48, 'Water-based blue hockey turf beside the track.'),
  P('cricket', 'Cricket', 'Cricket Ground', 'sports', -26, -528, 66, 'Grass outfield with five clay pitches in the middle.'),
  P('park-courts', 'New courts', 'Sports Park Courts', 'sports', 117, -509, 52, 'Two basketball and two volleyball courts at the south end of the Sports Park.'),
  P('courts', 'Courts', 'Older Basketball Courts', 'sports', -83, 160, 28, 'Two courts side by side, west of Blocks 2 and 3.'),
  P('tennis', 'Tennis', 'Tennis Courts', 'sports', 172, -281, 24, 'Two green courts with the indoor badminton hall next door.'),
  P('pool', 'Pool', 'Swimming Pool', 'sports', -112, -29, 24, 'West of the plaza.'),

  P('temple', 'Temple', 'Sri Venugopala Temple', 'sight', -235, -273, 24, 'Krishna temple with a golden shell and a tall tower. Shoes off, voices low.', {quiet: true}),
  P('temple-garden', 'Garden', 'Temple Garden', 'sight', -203, -215, 42, 'Two elephants, a stepped water channel and rows of mast trees.'),
  P('temple-run', 'Temple Run', 'Temple Run', 'sight', 249, 48, 40, 'The forest footpath between Food Court 1 and Blocks 16, 17 and 18. It drops about 17 metres, and mornings go uphill.',
    {path: [[118, 3], [161, -5], [231, -44], [249, -48], [266, -8], [278, 23], [301, 56], [322, 66]]}),

  P('om-xerox', 'Om Xerox', 'Om Xerox row', 'shop', -58.2, 480.3, 12, 'Photocopies, Classic Xerox and Maggi under the trees between NLH and AB4.'),
  P('cafe', 'Cafe', 'Campus Cafe', 'shop', -11, 491, 9, 'Between NLH and the library.'),
  P('campus-store', 'Store', 'Campus Store', 'shop', -23.5, 84.2, 12, 'Mini supermarket with photocopying, facing Block 13.'),
  P('courier', 'Courier', 'Courier Counter', 'shop', -42.9, 57.1, 14, 'Parcel pickup by Gate 2.'),

  P('gate1', 'Gate 1', 'Gate 1', 'gate', -190, 619, 20, 'Where MIT Inside Road leaves the main road, near AB1.'),
  P('gate2', 'Gate 2', 'Gate 2', 'gate', -14.9, 45.4, 14, 'Just north of the plaza, with the auto stand beyond it.'),
  P('gate3', 'Gate 3', 'Gate 3', 'gate', -216, -63, 18, 'On the west side, by the faculty tower.'),
  P('gate4', 'Gate 4', 'Gate 4', 'gate', -272, -290, 18, 'A curved entry road beside the temple.'),
  P('gate5', 'Gate 5', 'Gate 5', 'gate', -270, -508, 18, 'The south-west corner, past Block 12.'),
  P('gate8', 'Gate 8', 'Gate 8', 'gate', 91, 782, 18, 'A narrow lane to the highway behind AB5.')
];

export const CATEGORIES = {hub: 'Student Plaza', academic: 'Academic', hostel: 'Hostels', mess: 'Food', sports: 'Sports', shop: 'Shops', sight: 'Places to see', gate: 'Gates'};
const byId = new Map(PLACES.map(p => [p.id, p]));
export const place = id => byId.get(id) ?? null;

/** Metres outside a place's own area; negative inside it. Paths are measured along their line. */
function outside(p, x, z) {
  if (!p.path) return Math.hypot(x - p.pos[0], z - p.pos[1]) - p.r;
  let best = Infinity;
  for (let i = 1; i < p.path.length; i++) {
    const [ax, az] = p.path[i - 1], [bx, bz] = p.path[i], ex = bx - ax, ez = bz - az;
    const t = Math.max(0, Math.min(1, ((x - ax) * ex + (z - az) * ez) / (ex * ex + ez * ez)));
    best = Math.min(best, Math.hypot(x - ax - ex * t, z - az - ez * t) - 7);
  }
  return best;
}
/** The place whose area contains or is closest to the point, or null beyond `reach` metres. */
export function nearestPlace(x, z, reach = 60) {
  let best = null, score = reach;
  for (const p of PLACES) {
    const d = outside(p, x, z), s = d <= 0 ? d / p.r - 1 : d;   // inside several: the relatively closest centre
    if (s < score) { score = s; best = p; }
  }
  return best;
}
/** Text for the HUD: "AB3", "Near FC1" or the campus name. */
export function areaName(x, z) {
  const p = nearestPlace(x, z);
  if (!p) return 'MIT Manipal';
  return outside(p, x, z) <= 6 ? p.name : 'Near ' + p.short;
}
/** Case-insensitive search over names, for the map and phone. */
export function findPlaces(text, cat = '') {
  const q = text.toLowerCase().replace(/[^a-z0-9]/g, '');
  return PLACES.filter(p => (!cat || p.cat === cat) && (p.name + p.short).toLowerCase().replace(/[^a-z0-9]/g, '').includes(q));
}
