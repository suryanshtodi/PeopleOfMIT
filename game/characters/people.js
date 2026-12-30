// Everybody on screen: one row of data and one row of bones per person, one instanced mesh per part and detail level.
import * as T from 'three';
import {FIELDS, U, material, depth} from './materials.js';
import {ROW} from './rig.js';

const BASE = new URL('../../public/models/people/', import.meta.url).href, SHADOW_LAYER = 3, POSES = 96, ROWS = 256;
export const url = name => BASE + name;
const TYPES = {5120: Int8Array, 5121: Uint8Array, 5123: Uint16Array, 5125: Uint32Array, 5126: Float32Array}, SIZE = {SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4};
const NAMES = {POSITION: 'position', NORMAL: 'normal', TEXCOORD_0: 'uv', JOINTS_0: 'aJoint', WEIGHTS_0: 'aWeight', _KIND: 'aKind', _BUILD_0: 'aHeavy', _BUILD_1: 'aSlim', _BUILD_2: 'aStrong'};

/** A file of ours as an ArrayBuffer. The hosted site keeps models and movements in gzip, see scripts/pack.mjs. */
export async function bytes(address) {
  const response = await fetch(address);
  if (!response.ok) throw Error(address.split('/').pop() + ' ' + response.status);
  const b = await response.arrayBuffer(), v = new Uint8Array(b, 0, Math.min(2, b.byteLength));
  return v[0] === 0x1f && v[1] === 0x8b ? new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer() : b;
}
/** Reads our own quantised GLB files (tools/people/glb.py): {extras, parts: {name: {attributes, levels, extras, box}}}. */
export async function readGlb(name) {
  const buffer = await bytes(url(name)), v = new DataView(buffer), n = v.getUint32(12, true), j = JSON.parse(new TextDecoder().decode(new Uint8Array(buffer, 20, n))), base = 28 + n, parts = {}, shared = new Map();
  const view = i => ({at: base + (j.bufferViews[i].byteOffset ?? 0), length: j.bufferViews[i].byteLength, stride: j.bufferViews[i].byteStride});
  const flat = i => { const a = j.accessors[i], w = view(a.bufferView); return new TYPES[a.componentType](buffer, w.at + (a.byteOffset ?? 0), a.count * SIZE[a.type]); };
  const attribute = i => {
    const a = j.accessors[i], w = view(a.bufferView), A = TYPES[a.componentType], key = a.bufferView + A.name;
    if (!shared.has(key)) shared.set(key, new T.InterleavedBuffer(new A(buffer, w.at, w.length / A.BYTES_PER_ELEMENT), w.stride / A.BYTES_PER_ELEMENT));
    return new T.InterleavedBufferAttribute(shared.get(key), SIZE[a.type], (a.byteOffset ?? 0) / A.BYTES_PER_ELEMENT, a.normalized);
  };
  for (const node of j.nodes) {
    const levels = [], first = j.meshes[node.mesh], attributes = {};
    for (const [k, i] of Object.entries(first.primitives[0].attributes)) attributes[NAMES[k]] = attribute(i);
    for (let m = node.mesh; m < j.meshes.length && j.meshes[m].name.startsWith(node.name + '.'); m++) levels.push(new T.BufferAttribute(flat(j.meshes[m].primitives[0].indices), 1));
    parts[node.name] = {name: node.name, attributes, levels, extras: first.extras ?? {}, box: [...node.translation, node.scale[0]], count: attributes.position.count, layers: first.extras?.layers ? flat(first.extras.layers.accessor) : null};
  }
  return {extras: j.extras ?? {}, parts};
}
const plain = {premultiplyAlpha: 'none', colorSpaceConversion: 'none'}, pictures = new T.ImageBitmapLoader().setOptions(plain), smaller = new T.ImageBitmapLoader().setOptions({...plain, resizeWidth: 512, resizeHeight: 512, resizeQuality: 'high'});
/** `half`: 512 instead of 1024 texels a side, a quarter of the memory. */
export async function picture(name, {wrap = T.ClampToEdgeWrapping, half = false} = {}) {
  const t = new T.Texture(await (half ? smaller : pictures).loadAsync(url(name)));
  t.flipY = false; t.wrapS = t.wrapT = wrap; t.anisotropy = 4; t.generateMipmaps = true; t.minFilter = T.LinearMipmapLinearFilter; t.needsUpdate = true;
  return t;
}
/** Face layers as bytes around 128 in a texture of 2048 texels per line. */
function layerTexture(src) {
  const h = Math.ceil(src.length / 8192), d = new Uint8Array(8192 * h);
  for (let i = 0; i < src.length; i++) d[i] = src[i] + 128;
  const t = new T.DataTexture(d, 2048, h);
  t.needsUpdate = true;
  return t;
}

export function createPeople(ctx) {
  const pose = new Float32Array(ROW * 4 * POSES), data = new Float32Array(FIELDS * 4 * ROWS), group = new T.Group(), parts = new Set(), people = new Set();
  const floats = (a, w, h) => { const t = new T.DataTexture(a, w, h, T.RGBAFormat, T.FloatType); t.needsUpdate = true; return t; };
  U.uPose.value = floats(pose, ROW, POSES); U.uData.value = floats(data, FIELDS, ROWS);
  U.uBaked.value = floats(new Float32Array(4), 1, 1);
  group.name = 'people'; group.matrixAutoUpdate = false;
  ctx.scene.add(group);
  const freePose = Array.from({length: POSES}, (_, i) => POSES - 1 - i), freeRow = Array.from({length: ROWS}, (_, i) => ROWS - 1 - i);

  const warm = new Map();
  /** One part in the scene. look: 'skin' | 'cloth' | 'plain' | 'hair', colours as in materials.js. */
  function addPart(p, kind, colours, o = {}) {
    const main = material(kind, colours, {box: p.box, build: p.extras.build ?? 0, ...p.layers && o.face ? {layers: layerTexture(p.layers)} : {}, ...o}), hard = depth(main, !!o.cutout), L = p.extras.layers;
    const part = {name: p.name, extras: p.extras, lod: [], small: p.name === 'glasses' || p.name === 'round', wide: p.name === 'umbrella' || p.name === 'parcels'};
    let far = null;
    p.levels.forEach((index, l) => {
      const make = (mat, cast) => {
        const g = new T.InstancedBufferGeometry();
        for (const [k, a] of Object.entries(p.attributes)) g.setAttribute(k, a);
        g.setIndex(index); g.instanceCount = 0;
        const m = new T.Mesh(g, mat);
        m.frustumCulled = m.matrixAutoUpdate = false; m.visible = false; m.name = p.name + l + (cast ? ' shadow' : '');
        m.receiveShadow = !cast; m.castShadow = cast;
        if (cast) { m.layers.set(SHADOW_LAYER); m.customDepthMaterial = hard; }
        group.add(m);
        const list = {mesh: m, n: 0, was: -1, a: new Float32Array(0), grow(n) {
          const a = new Float32Array(n * 4);
          a.set(list.a); list.a = a;
          const b = new T.InstancedBufferAttribute(a, 4);
          b.setUsage(T.DynamicDrawUsage); g.setAttribute('iA', b); delete g._maxInstanceCount; list.dirty = true;
        }};
        list.grow(16);
        return list;
      };
      // only the nearest level moves its face
      let mat = main;
      if (L && o.face) { if (l === 0) main.own.uLayer.value.set(p.count, L.names.length, L.pos, L.nor); else { mat = far ??= material(kind, colours, {box: p.box, build: p.extras.build ?? 0, ...o, layers: main.own.uLayers.value}); mat.own.uLayer.value.set(p.count, 10, L.pos, L.nor); } }
      part.lod.push({main: make(mat, false), cast: make(mat, true)});
    });
    // the driver builds the shaders of a new kind of cloth in the background; drawn too early they would stop the game for a second
    const key = [kind, colours, o.side, !!o.cutout, !!o.face, ...Object.keys(o.defines ?? {})].join(), first = part.lod[0], state = part.state = {live: false};
    if (!warm.has(key)) warm.set(key, Promise.resolve(ctx.gfx?.warm?.(first.main.mesh, new T.Mesh(first.cast.mesh.geometry, first.cast.mesh.customDepthMaterial))).catch(error => console.warn('Shader: ' + error.message)));
    part.ready = warm.get(key).then(() => { state.live = true; });
    parts.add(part);
    return part;
  }

  /** A person slot. `wear` = [[part, a, b, c], …]; `d` is the row of 16 vec4. */
  function add() {
    const row = freeRow.pop();
    if (row === undefined) return null;
    const p = {row, d: data.subarray(row * FIELDS * 4, (row + 1) * FIELDS * 4), pose: -1, bones: null, wear: [], on: false, x: 0, y: 0, z: 0, lod: 2, near: 1e9,
      ownPose() { if (p.pose < 0 && freePose.length) { p.pose = freePose.pop(); p.bones = pose.subarray(p.pose * ROW * 4, (p.pose + 1) * ROW * 4); p.range = {start: p.pose * ROW * 4, count: ROW * 4}; p.d[8] = p.d[9] = p.pose; p.d[10] = p.d[11] = 0; } return p.bones; },
      dropPose() { if (p.pose >= 0) { freePose.push(p.pose); p.pose = -1; p.bones = null; } },
      remove() { if (!people.delete(p)) return; p.dropPose(); p.d.fill(0); freeRow.push(row); }};
    p.d.fill(0); p.d[3] = 1; p.d[5] = 1;
    people.add(p);
    return p;
  }

  const frustum = new T.Frustum(), pm = new T.Matrix4(), ball = new T.Sphere(new T.Vector3(), 1.3), stats = {shown: 0, draws: 0, tris: 0};
  const push = (list, row, w) => { const o = list.n++ * 4; if (o >= list.a.length) list.grow(list.n * 4); const a = list.a; if (a[o] !== row || a[o + 1] !== w[1] || a[o + 2] !== w[2] || a[o + 3] !== w[3]) { a[o] = row; a[o + 1] = w[1]; a[o + 2] = w[2]; a[o + 3] = w[3]; list.dirty = true; } };
  // metres to the first and second change of detail and to the last shadow; for players and mission actors, then for the crowd
  const RANGE = {low: [5, 14, 25], medium: [7, 20, 40], high: [9, 26, 60], ultra: [14, 40, 100]}, CROWD = {low: [2.5, 8, 12], medium: [3.5, 12, 24], high: [5, 16, 42], ultra: [9, 26, 70]};
  /** Distances and visibility; called before poses are made so that far figures can move at a lower rate. */
  function sort() {
    const c = ctx.camera, e = c.matrixWorld.elements, lens = 50 / c.fov, own = RANGE[ctx.gfx?.tier] ?? RANGE.high, many = CROWD[ctx.gfx?.tier] ?? CROWD.high;
    c.updateMatrixWorld();
    frustum.setFromProjectionMatrix(pm.multiplyMatrices(c.projectionMatrix, c.matrixWorldInverse));
    for (const p of people) {
      const R = p.crowd ? many : own, d = Math.hypot(p.x - e[12], p.y + .9 - e[13], p.z - e[14]) / lens;
      ball.center.set(p.x, p.y + .9, p.z);
      p.near = d; p.seen = p.on && frustum.intersectsSphere(ball);
      const l = p.lod;                                     // a little slack keeps the level from flickering
      p.lod = d < R[0] * (l === 0 ? 1.1 : 1) ? 0 : d < R[1] * (l === 1 ? 1.1 : 1) ? 1 : 2;
      p.casts = p.on && d < (p.seen ? R[2] : Math.min(R[2], 24));
    }
  }
  const PLAIN = [null, 0, 0, 0];
  function draw() {
    stats.shown = stats.draws = stats.tris = 0;
    const ranges = U.uPose.value.updateRanges; ranges.length = 0;
    for (const p of people) {
      if (p.pose >= 0 && p.on) ranges.push(p.range);
      if (!p.seen && !p.casts) continue;
      if (p.seen) stats.shown++;
      for (const w of p.wear) {
        const l = w[0].lod; if (!w[0].state.live) continue;
        if (p.seen && !(p.lod > 1 && w[0].small)) push(l[Math.min(p.lod, l.length - 1)].main, p.row, w);
        if (p.casts && (!p.lod && !p.crowd || w[0].wide)) push(l[Math.min(1, l.length - 1)].cast, p.row, w);
      }
      if (p.casts && p.solid && (p.lod || p.crowd) && p.solid.state.live) push(p.solid.lod[p.crowd && p.lod ? 1 : 0].cast, p.row, PLAIN);      // for the crowd and further away one simple body is shadow enough
    }
    for (const part of parts) for (const l of part.lod) for (const list of [l.main, l.cast]) {
      const g = list.mesh.geometry;
      if (list.dirty) { const a = g.attributes.iA; a.clearUpdateRanges(); a.addUpdateRange(0, Math.max(4, list.n * 4)); a.needsUpdate = true; list.dirty = false; }
      g.instanceCount = list.n; list.mesh.visible = list.n > 0;
      if (list.n) { stats.draws++; stats.tris += list.n * g.index.count / 3; }
      list.n = 0;
    }
    U.uData.value.needsUpdate = true;
    if (ranges.length) U.uPose.value.needsUpdate = true;                                       // only the rows that somebody uses go to the card
  }
  return {group, people, parts, add, addPart, sort, draw, stats};
}
