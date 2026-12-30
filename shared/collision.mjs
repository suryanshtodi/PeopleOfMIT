// Collision world shared by both servers and the client. Game frame: X east, Y up, Z = -north.
// Everything lives in flat arrays behind one uniform grid, so a query never allocates.
export const RADIUS = .35, HEIGHT = 1.75, STEP = .36, RAMP_STEP = .45;
export const TERRAIN = 0, FLOOR = 1, RAMP = 2, BLOCK = 3;
const CELL = 4, EPS = 1e-3, NONE = -1e9;

function bytes(s) {
  const text = atob(s), out = new Uint8Array(text.length);
  for (let i = 0; i < out.length; i++) out[i] = text.charCodeAt(i);
  return out.buffer;
}
const floats = v => typeof v === 'string' ? new Float32Array(bytes(v)) : v ?? [];

/** Records from world/build.py: [0, n, (e, n, z) * n] is a floor, [1, n, z0, z1, (e, n) * n] a solid. */
export function decodeSolids(data) {
  const a = floats(data), floors = [], blocks = [];
  for (let i = 0; i < a.length;) {
    const kind = a[i], n = a[i + 1], p = [];
    if (kind === 0) {
      for (let k = i + 2; k < i + 2 + 3 * n; k += 3) p.push([a[k], -a[k + 1], a[k + 2]]);
      floors.push(p); i += 2 + 3 * n;
    } else if (kind === 1) {
      for (let k = i + 4; k < i + 4 + 2 * n; k += 2) p.push([a[k], -a[k + 1]]);
      blocks.push({p, y0: a[i + 2], y1: a[i + 3]}); i += 4 + 2 * n;
    } else throw Error('Unknown collision record ' + kind);
  }
  return {floors, blocks};
}

/** Terrain module: base64 Float32 (e, n, z) vertices, base64 Uint32 indices, bounds [minE, minN, maxE, maxN]. */
export function decodeGround(m) {
  if (!m?.vertices) return {bounds: m?.bounds && toBounds(m.bounds)};
  const vertices = floats(m.vertices);
  const triangles = typeof m.triangles === 'string' ? new Uint32Array(bytes(m.triangles)) : m.triangles;
  return {vertices, triangles, bounds: m.bounds && toBounds(m.bounds)};
}
const toBounds = ([e0, n0, e1, n1]) => ({x0: e0, z0: -n1, x1: e1, z1: -n0});

/** @returns {{x,z,y,r}[]} */
export function decodeTrunks(data) {
  const a = floats(data), out = [];
  for (let i = 0; i + 3 < a.length; i += 4) out.push({x: a[i], z: -a[i + 1], y: a[i + 2], r: a[i + 3]});
  return out;
}

/** Least squares plane y = a x + b z + c. Corners from the modelling kit can be a few millimetres off. */
function plane(p) {
  let mx = 0, my = 0, mz = 0;
  for (const [x, z, y] of p) { mx += x; my += y; mz += z; }
  mx /= p.length; my /= p.length; mz /= p.length;
  let xx = 0, xz = 0, zz = 0, xy = 0, zy = 0;
  for (const [x, z, y] of p) {
    const u = x - mx, v = z - mz, w = y - my;
    xx += u * u; xz += u * v; zz += v * v; xy += u * w; zy += v * w;
  }
  const det = xx * zz - xz * xz;
  if (det < 1e-9) return [0, 0, my];
  const a = (xy * zz - zy * xz) / det, b = (zy * xx - xy * xz) / det;
  return [a, b, my - a * mx - b * mz];
}

/**
 * @param vertices,triangles terrain mesh in the modelling frame (e, n, z)
 * @param floors [[x, z, y], ...][]  @param blocks {p: [x, z][], y0, y1}[]  @param trunks {x, z, y, r}[]
 * @param bounds {x0, z0, x1, z1}. Without terrain, level ground at `flat` fills the bounds.
 */
export function createPhysics({vertices, triangles, floors = [], blocks = [], trunks = [], bounds, flat = 0} = {}) {
  const nt = triangles ? triangles.length / 3 : 0;
  if (!bounds) {
    bounds = {x0: -330, z0: -830, x1: 480, z1: 820};
    if (nt) {
      bounds = {x0: 1e9, z0: 1e9, x1: -1e9, z1: -1e9};
      for (let i = 0; i < vertices.length; i += 3) {
        const x = vertices[i], z = -vertices[i + 1];
        bounds.x0 = Math.min(bounds.x0, x + 1); bounds.x1 = Math.max(bounds.x1, x - 1);
        bounds.z0 = Math.min(bounds.z0, z + 1); bounds.z1 = Math.max(bounds.z1, z - 1);
      }
    }
  }
  const {x0, z0, x1, z1} = bounds;
  const nx = Math.ceil((x1 - x0) / CELL) + 1, nz = Math.ceil((z1 - z0) / CELL) + 1;

  // --- terrain: origin, barycentric rows and height, plus two slopes per triangle
  const tri = new Float64Array(nt * 7), slope = new Float64Array(nt * 2);
  for (let t = 0; t < nt; t++) {
    const a = triangles[3 * t] * 3, b = triangles[3 * t + 1] * 3, c = triangles[3 * t + 2] * 3;
    const ax = vertices[a], az = -vertices[a + 1], ay = vertices[a + 2];
    const bx = vertices[b] - ax, bz = -vertices[b + 1] - az, by = vertices[b + 2] - ay;
    const cx = vertices[c] - ax, cz = -vertices[c + 1] - az, cy = vertices[c + 2] - ay;
    const det = bx * cz - bz * cx;
    if (Math.abs(det) < 1e-9) { tri[7 * t + 2] = NaN; continue; }
    tri.set([ax, az, cz / det, -cx / det, -bz / det, bx / det, ay], 7 * t);
    slope[2 * t] = (by * cz - cy * bz) / det; slope[2 * t + 1] = (cy * bx - by * cx) / det;
  }

  // --- polygons: floors first, then blocks
  const nf = floors.length, nb = blocks.length, np = nf + nb;
  const start = new Int32Array(np + 1), box = new Float64Array(np * 4);
  const fa = new Float64Array(nf), fb = new Float64Array(nf), fc = new Float64Array(nf), ramp = new Uint8Array(nf);
  const y0 = new Float64Array(nb), y1 = new Float64Array(nb);
  let total = 0;
  for (let i = 0; i < np; i++) { total += (i < nf ? floors[i] : blocks[i - nf].p).length; start[i + 1] = total; }
  const px = new Float64Array(total), pz = new Float64Array(total);
  for (let i = 0; i < np; i++) {
    const p = i < nf ? floors[i] : blocks[i - nf].p;
    let lx = 1e9, lz = 1e9, hx = -1e9, hz = -1e9;
    p.forEach(([x, z], k) => {
      px[start[i] + k] = x; pz[start[i] + k] = z;
      lx = Math.min(lx, x); hx = Math.max(hx, x); lz = Math.min(lz, z); hz = Math.max(hz, z);
    });
    box.set([lx, lz, hx, hz], 4 * i);
    if (i < nf) {
      [fa[i], fb[i], fc[i]] = plane(p);
      ramp[i] = Math.hypot(fa[i], fb[i]) > .02 ? 1 : 0;
    } else { y0[i - nf] = blocks[i - nf].y0; y1[i - nf] = blocks[i - nf].y1; }
  }
  const nk = trunks.length, kx = new Float64Array(nk), kz = new Float64Array(nk), kr = new Float64Array(nk), ky = new Float64Array(nk);
  trunks.forEach((t, i) => { kx[i] = t.x; kz[i] = t.z; kr[i] = t.r; ky[i] = t.y ?? 0; });

  // --- uniform grid. Each list is stored as offsets plus ids.
  function index(count, cover) {
    const size = new Int32Array(nx * nz + 1);
    let ids = null, at = null;
    const put = (id, cx0, cx1, cz) => {
      if (cz < 0 || cz >= nz) return;
      for (let c = Math.max(0, cx0); c <= Math.min(nx - 1, cx1); c++) {
        if (ids) ids[at[cz * nx + c]++] = id; else size[cz * nx + c + 1]++;
      }
    };
    for (let i = 0; i < count; i++) cover(i, put);
    for (let i = 0; i < nx * nz; i++) size[i + 1] += size[i];
    at = size.slice(); ids = new Int32Array(size[nx * nz]);
    for (let i = 0; i < count; i++) cover(i, put);
    return [size, ids];
  }
  /** Rows of cells touched by a closed outline grown by `pad`: per row, the x extent of its edges in that band. */
  function outline(id, n, x, z, pad, put) {
    let lz = 1e9, hz = -1e9;
    for (let i = 0; i < n; i++) { const v = z(i); if (v < lz) lz = v; if (v > hz) hz = v; }
    for (let r = Math.floor((lz - pad - z0) / CELL); r <= Math.floor((hz + pad - z0) / CELL); r++) {
      const a = z0 + r * CELL - pad - EPS, b = z0 + (r + 1) * CELL + pad + EPS;
      let lo = 1e9, hi = -1e9;
      for (let i = 0, j = n - 1; i < n; j = i++) {
        let ax = x(j), az = z(j), bx = x(i), bz = z(i);
        if (az > bz) { [ax, bx] = [bx, ax]; [az, bz] = [bz, az]; }
        if (bz < a || az > b) continue;
        const s = (bx - ax) / Math.max(1e-12, bz - az);
        const u = az < a ? ax + s * (a - az) : ax, v = bz > b ? ax + s * (b - az) : bx;
        lo = Math.min(lo, u, v); hi = Math.max(hi, u, v);
      }
      if (lo <= hi) put(id, Math.floor((lo - pad - EPS - x0) / CELL), Math.floor((hi + pad + EPS - x0) / CELL), r);
    }
  }
  const corner = (t, k, d) => vertices[triangles[3 * t + k] * 3 + d];
  const [tAt, tId] = index(nt, (t, put) => outline(t, 3, k => corner(t, k, 0), k => -corner(t, k, 1), 0, put));
  const poly = pad => (i, put) => outline(i, start[i + 1] - start[i], k => px[start[i] + k], k => pz[start[i] + k], pad, put);
  const [fAt, fId] = index(nf, poly(0));
  const cover = poly(RADIUS + .02);
  const [bAt, bId] = index(nb, (i, put) => cover(nf + i, (_, a, b, r) => put(i, a, b, r)));
  const [kAt, kId] = index(nk, (i, put) => {
    const r = kr[i] + RADIUS + .02;
    for (let row = Math.floor((kz[i] - r - z0) / CELL); row <= Math.floor((kz[i] + r - z0) / CELL); row++)
      put(i, Math.floor((kx[i] - r - x0) / CELL), Math.floor((kx[i] + r - x0) / CELL), row);
  });

  const cellOf = (x, z) => x < x0 || x > x1 || z < z0 || z > z1 ? -1 : ((z - z0) / CELL | 0) * nx + ((x - x0) / CELL | 0);
  function inside(i, x, z) {
    const b = 4 * i;
    if (x < box[b] || z < box[b + 1] || x > box[b + 2] || z > box[b + 3]) return false;
    let hit = false;
    const s = start[i], e = start[i + 1];
    for (let k = s, j = e - 1; k < e; j = k++) {
      const zk = pz[k], zj = pz[j];
      if ((zk > z) !== (zj > z) && x < (px[j] - px[k]) * (z - zk) / (zj - zk) + px[k]) hit = !hit;
    }
    return hit;
  }

  // The answer of the last support() call, kept outside the return value to stay allocation free.
  const world = {bounds, kind: TERRAIN, counts: {triangles: nt, floors: nf, blocks: nb, trunks: nk}};
  let found = NONE, foundKind = TERRAIN;

  /** Highest standing surface not more than one step above y. Ignores walls. NONE when there is none. */
  function support(x, z, y, step = STEP) {
    found = NONE; foundKind = TERRAIN;
    const c = cellOf(x, z);
    if (c < 0) return NONE;
    if (nt) {
      for (let i = tAt[c]; i < tAt[c + 1]; i++) {
        const t = tId[i], o = 7 * t, dx = x - tri[o], dz = z - tri[o + 1];
        const u = dx * tri[o + 2] + dz * tri[o + 3];
        if (!(u >= -1e-6 && u <= 1.000001)) continue;
        const v = dx * tri[o + 4] + dz * tri[o + 5];
        if (v < -1e-6 || u + v > 1.000001) continue;
        const h = tri[o + 6] + dx * slope[2 * t] + dz * slope[2 * t + 1];
        if (h > found && h <= y + step) found = h;
      }
    } else if (flat <= y + step) found = flat;
    for (let i = fAt[c]; i < fAt[c + 1]; i++) {
      const f = fId[i], h = fa[f] * x + fb[f] * z + fc[f];
      if (h > found && h <= y + (ramp[f] ? step + RAMP_STEP - STEP : step) && inside(f, x, z)) { found = h; foundKind = ramp[f] ? RAMP : FLOOR; }
    }
    for (let i = bAt[c]; i < bAt[c + 1]; i++) {
      const b = bId[i];
      if (y1[b] > found && y1[b] <= y + step && inside(nf + b, x, z)) { found = y1[b]; foundKind = BLOCK; }
    }
    world.kind = foundKind;
    return found;
  }

  /** Would a body with its feet at y touch a solid here? Anything low enough to step on does not count. */
  function clear(x, z, y, radius = RADIUS) {
    const c = cellOf(x, z);
    if (c < 0) return false;
    const lo = y + STEP + EPS, hi = y + HEIGHT, rr = (radius - EPS) * (radius - EPS);
    for (let i = bAt[c]; i < bAt[c + 1]; i++) {
      const b = bId[i];
      if (y1[b] <= lo || y0[b] >= hi) continue;
      const p = nf + b, o = 4 * p;
      if (x < box[o] - radius || z < box[o + 1] - radius || x > box[o + 2] + radius || z > box[o + 3] + radius) continue;
      if (near(p, x, z) < rr) return false;
    }
    for (let i = kAt[c]; i < kAt[c + 1]; i++) {
      const k = kId[i];
      if (ky[k] + 8 <= lo || ky[k] - 2 >= hi) continue;
      const dx = x - kx[k], dz = z - kz[k], r = kr[k] + radius - EPS;
      if (dx * dx + dz * dz < r * r) return false;
    }
    return true;
  }

  // Closest outline point of the last near() call.
  let qx = 0, qz = 0, deep = false;
  /** Squared distance to polygon p, 0 when inside. */
  function near(p, x, z) {
    let best = 1e18, hit = false;
    const s = start[p], e = start[p + 1];
    for (let k = s, j = e - 1; k < e; j = k++) {
      const ax = px[j], az = pz[j], ex = px[k] - ax, ez = pz[k] - az;
      if ((pz[k] > z) !== (az > z) && x < (ax - px[k]) * (z - pz[k]) / (az - pz[k]) + px[k]) hit = !hit;
      let t = ((x - ax) * ex + (z - az) * ez) / (ex * ex + ez * ez || 1);
      t = t < 0 ? 0 : t > 1 ? 1 : t;
      const cx = ax + ex * t, cz = az + ez * t, d = (x - cx) * (x - cx) + (z - cz) * (z - cz);
      if (d < best) { best = d; qx = cx; qz = cz; }
    }
    deep = hit;
    return hit ? 0 : best;
  }

  /**
   * Nearest position beside the solids that a body at (x, z, y) overlaps. Writes out.x, out.z.
   * Returns false when it does not find a free spot within a few pushes.
   */
  function resolve(x, z, y, out) {
    for (let pass = 0; pass < 6; pass++) {
      const c = cellOf(x, z);
      if (c < 0) return false;
      const lo = y + STEP + EPS, hi = y + HEIGHT;
      let worst = EPS, mx = 0, mz = 0;
      for (let i = bAt[c]; i < bAt[c + 1]; i++) {
        const b = bId[i];
        if (y1[b] <= lo || y0[b] >= hi) continue;
        const d = Math.sqrt(near(nf + b, x, z));
        if (d >= RADIUS) continue;
        let dx = x - qx, dz = z - qz;
        const n = Math.sqrt(dx * dx + dz * dz);
        const depth = deep ? n + RADIUS : RADIUS - d;
        if (depth <= worst) continue;
        if (n < 1e-9) continue;
        worst = depth;
        const s = (deep ? -depth : depth) / n;
        mx = dx * s; mz = dz * s;
      }
      for (let i = kAt[c]; i < kAt[c + 1]; i++) {
        const k = kId[i];
        if (ky[k] + 8 <= lo || ky[k] - 2 >= hi) continue;
        const dx = x - kx[k], dz = z - kz[k], n = Math.sqrt(dx * dx + dz * dz), depth = kr[k] + RADIUS - n;
        if (depth <= worst || n < 1e-9) continue;
        worst = depth; mx = dx * depth / n; mz = dz * depth / n;
      }
      if (worst <= EPS) { out.x = x; out.z = z; return clear(x, z, y); }
      x += mx * 1.0005; z += mz * 1.0005;
    }
    out.x = x; out.z = z;
    return clear(x, z, y);
  }

  /** Lowest floor or solid underside above a standing head, for jumps. */
  function ceiling(x, z, y) {
    const c = cellOf(x, z);
    let low = 1e9;
    if (c < 0) return low;
    for (let i = fAt[c]; i < fAt[c + 1]; i++) {
      const f = fId[i], h = fa[f] * x + fb[f] * z + fc[f];
      if (h > y + 1.5 && h < low && inside(f, x, z)) low = h;
    }
    for (let i = bAt[c]; i < bAt[c + 1]; i++) {
      const b = bId[i];
      if (y0[b] > y + 1.5 && y0[b] < low && near(nf + b, x, z) < RADIUS * RADIUS) low = y0[b];
    }
    return low;
  }

  /** Standing height for a player whose feet are at y, or null when blocked or off the map. */
  function height(x, z, y = 0) {
    const h = support(x, z, y);
    return h === NONE || !clear(x, z, h) ? null : h;
  }

  /** Terrain height alone, or null outside it. */
  function terrain(x, z) {
    const c = cellOf(x, z);
    if (c < 0) return null;
    if (!nt) return flat;
    let best = null;
    for (let i = tAt[c]; i < tAt[c + 1]; i++) {
      const t = tId[i], o = 7 * t, dx = x - tri[o], dz = z - tri[o + 1];
      const u = dx * tri[o + 2] + dz * tri[o + 3], v = dx * tri[o + 4] + dz * tri[o + 5];
      if (!(u >= -1e-6 && v >= -1e-6 && u + v <= 1.000001)) continue;
      const h = tri[o + 6] + dx * slope[2 * t] + dz * slope[2 * t + 1];
      if (best === null || h > best) best = h;
    }
    return best;
  }

  /** Fraction of the segment a -> b that is free: 1 when nothing is hit. Tests solids, floors, trunks and terrain. */
  function raySolid(ax, ay, az, bx, by, bz) {
    const dx = bx - ax, dy = by - ay, dz = bz - az;
    let best = 1;
    // Clip to the grid, then walk its cells in order.
    let cx = Math.floor((ax - x0) / CELL), cz = Math.floor((az - z0) / CELL);
    const sx = dx > 0 ? 1 : -1, sz = dz > 0 ? 1 : -1;
    const kxs = dx ? CELL / Math.abs(dx) : 1e18, kzs = dz ? CELL / Math.abs(dz) : 1e18;
    let nextX = dx ? (x0 + (cx + (dx > 0 ? 1 : 0)) * CELL - ax) / dx : 1e18;
    let nextZ = dz ? (z0 + (cz + (dz > 0 ? 1 : 0)) * CELL - az) / dz : 1e18;
    for (let t = 0; t <= best && t <= 1;) {
      if (cx >= 0 && cz >= 0 && cx < nx && cz < nz) {
        const c = cz * nx + cx;
        for (let i = bAt[c]; i < bAt[c + 1]; i++) best = rayBlock(bId[i], ax, ay, az, dx, dy, dz, best);
        for (let i = fAt[c]; i < fAt[c + 1]; i++) {
          const f = fId[i], den = dy - fa[f] * dx - fb[f] * dz;
          if (Math.abs(den) < 1e-9) continue;
          const u = (fa[f] * ax + fb[f] * az + fc[f] - ay) / den;
          if (u > 0 && u < best && inside(f, ax + dx * u, az + dz * u)) best = u;
        }
        for (let i = kAt[c]; i < kAt[c + 1]; i++) {
          const k = kId[i], ox = ax - kx[k], oz = az - kz[k], a = dx * dx + dz * dz, b = ox * dx + oz * dz;
          const q = b * b - a * (ox * ox + oz * oz - kr[k] * kr[k]);
          if (q <= 0 || a < 1e-12) continue;
          const u = (-b - Math.sqrt(q)) / a, y = ay + dy * u;
          if (u > 0 && u < best && y > ky[k] - 1 && y < ky[k] + 6) best = u;
        }
        for (let i = tAt[c]; i < tAt[c + 1]; i++) {
          const q = tId[i], o = 7 * q, gx = slope[2 * q], gz = slope[2 * q + 1], den = dy - gx * dx - gz * dz;
          if (!(den < 0)) continue;                     // one sided: only from above
          const u = (tri[o + 6] + (ax - tri[o]) * gx + (az - tri[o + 1]) * gz - ay) / den;
          if (!(u > 0 && u < best)) continue;
          const hx = ax + dx * u - tri[o], hz = az + dz * u - tri[o + 1];
          const b = hx * tri[o + 2] + hz * tri[o + 3], g = hx * tri[o + 4] + hz * tri[o + 5];
          if (b >= -1e-6 && g >= -1e-6 && b + g <= 1.000001) best = u;
        }
      }
      if (nextX < nextZ) { t = nextX; nextX += kxs; cx += sx; } else { t = nextZ; nextZ += kzs; cz += sz; }
    }
    if (!nt && dy < 0 && ay > flat) best = Math.min(best, (flat - ay) / dy);
    return best;
  }
  function rayBlock(b, ax, ay, az, dx, dy, dz, best) {
    const p = nf + b, s = start[p], e = start[p + 1], lo = y0[b], hi = y1[b];
    if (Math.max(ay, ay + dy) < lo || Math.min(ay, ay + dy) > hi) return best;
    for (let k = s, j = e - 1; k < e; j = k++) {
      const ex = px[k] - px[j], ez = pz[k] - pz[j], den = dx * ez - dz * ex;
      if (Math.abs(den) < 1e-12) continue;
      const ox = px[j] - ax, oz = pz[j] - az, u = (ox * ez - oz * ex) / den, v = (ox * dz - oz * dx) / den;
      if (u <= 0 || u >= best || v < 0 || v > 1) continue;
      const y = ay + dy * u;
      if (y >= lo && y <= hi) best = u;
    }
    for (const cap of [hi, lo]) {
      if (Math.abs(dy) < 1e-9) break;
      const u = (cap - ay) / dy;
      if (u > 0 && u < best && inside(p, ax + dx * u, az + dz * u)) best = u;
    }
    return best;
  }

  /** Closest free standing place to (x, z), searching outwards in rings. For spawns, landings and getting up. */
  /** The ground goes on underneath a paved floor. Whoever is placed there belongs on top of it, not in between. */
  function topmost(x, z, h) {
    for (let k = 0; h !== null && k < 4; k++) {
      const up = support(x, z, h + HEIGHT + .2, 0);
      if (up <= h + EPS) return h;
      h = clear(x, z, up) ? up : null;
    }
    return h;
  }
  function openSpot(x, z, y, reach = 8, taken = null, drop = 1.5) {
    for (let r = 0; r <= reach; r += r < 2 ? .35 : .7) {
      const n = r ? Math.max(8, Math.ceil(r * 9)) : 1;
      for (let i = 0; i < n; i++) {
        const a = i / n * Math.PI * 2, u = x + r * Math.cos(a), v = z + r * Math.sin(a), h = topmost(u, v, height(u, v, y));
        if (h !== null && Math.abs(h - y) <= drop && !taken?.(u, v, h)) return {x: u, z: v, y: h};
      }
    }
    return null;
  }

  return Object.assign(world, {height, support, clear, resolve, ceiling, terrain, raySolid, openSpot, NONE});
}
