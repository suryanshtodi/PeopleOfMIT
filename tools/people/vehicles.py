"""Campus vehicles from simple solids: python vehicles.py [buggy cycle scooter]. Frame: x left, y up, z forward, metres, ground at y = 0. The attribute _KIND picks paint, rubber, vinyl … in game/vehicles/paint.js."""
import sys, os, numpy as np
import glb
PAINT, BLACK, VINYL, STEEL, RUBBER, HEAD, TAIL, WHITE, ROOF, AMBER, GLASS, DARK, PLATE = range(13)
OUT = 'E:/Hobby Projects/PeopleOfMIT/public/models/vehicles/'
a_ = lambda *x: np.array(x, float); unit = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)
def tris(q): q = np.array(q); return np.vstack([q[:, [0, 1, 2]], q[:, [0, 2, 3]]])
def grid(P, wrap_u=False, wrap_v=False):
    """P (n, m, 3) -> vertices and triangles, front side towards dP/dm x dP/dn."""
    n, m = P.shape[:2]; i = np.arange(n if wrap_u else n - 1); j = np.arange(m if wrap_v else m - 1); I, J = np.meshgrid(i, j, indexing='ij'); I, J = I.ravel(), J.ravel(); k = lambda a, b: (a % n) * m + b % m
    return P.reshape(-1, 3), tris(np.stack([k(I, J), k(I, J + 1), k(I + 1, J + 1), k(I + 1, J)], 1))
def outward(v, t, c=None):
    c = v.mean(0) if c is None else c; f = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]); return t if (f * (v[t].mean(1) - c)).sum() > 0 else t[:, ::-1]
def rbox(x, y, z, r=.02, k=2, taper=None, bow=0):
    """Box between (x0, x1) … with round edges; taper(p) may move points afterwards."""
    lo, hi = a_(x[0], y[0], z[0]), a_(x[1], y[1], z[1]); r = min(r, (hi - lo).min() / 2 * .98); V, T, o = [], [], 0; s = np.concatenate([np.linspace(0, 1, k + 1) * 0 + np.tan(np.linspace(-np.pi / 4, 0, k + 1)), np.tan(np.linspace(0, np.pi / 4, k + 1))]); corner = np.concatenate([np.full(k + 1, -1.), np.full(k + 1, 1.)])
    for ax in range(3):
        for sg in (-1, 1):
            u, w = (ax + 1) % 3, (ax + 2) % 3; A, B = np.meshgrid(s, s, indexing='ij'); CA, CB = np.meshgrid(corner, corner, indexing='ij'); d = np.zeros(A.shape + (3,)); d[..., ax] = sg; d[..., u] = A; d[..., w] = B; d = unit(d); mid = np.zeros(A.shape + (3,)); half = (hi - lo) / 2 - r; mid[..., ax] = sg * half[ax]; mid[..., u] = CA * half[u]; mid[..., w] = CB * half[w]; P = (lo + hi) / 2 + mid + d * r; v, t = grid(P); V.append(v); T.append(outward(v, t, (lo + hi) / 2) + o); o += len(v)
    v = np.vstack(V)
    if bow: q = (v - (lo + hi) / 2) / ((hi - lo) / 2); v[:, 1] += bow * (1 - q[:, 0] ** 2) * (1 - .6 * q[:, 2] ** 2)
    return (taper(v) if taper else v), np.vstack(T)
def tube(path, r, n=8, closed=False, flat=1.):
    p = np.array(path, float); m = len(p); r = np.broadcast_to(r, (m,)); t = unit(np.roll(p, -1, 0) - np.roll(p, 1, 0)) if closed else unit(np.gradient(p, axis=0)); up = a_(0, 1, 0) if abs(t[0][1]) < .9 else a_(1, 0, 0); N = []; e = unit(np.cross(t[0], up))
    for i in range(m): e = unit(e - t[i] * (e @ t[i])); N.append(e.copy())
    N = np.array(N); B = np.cross(t, N); a = np.linspace(0, 2 * np.pi, n, endpoint=False); P = p[:, None] + (N[:, None] * np.cos(a)[None, :, None] + B[:, None] * np.sin(a)[None, :, None] * flat) * r[:, None, None]; v, T = grid(P, closed, True); T = T if closed else T; f = np.cross(v[T[:, 1]] - v[T[:, 0]], v[T[:, 2]] - v[T[:, 0]]); c = np.repeat(p, n, 0); T = T if (f * (v[T[:, 0]] - c[T[:, 0]])).sum() > 0 else T[:, ::-1]
    if not closed:
        for i, s in ((0, -1), (m - 1, 1)):
            o = len(v); v = np.vstack([v, P[i], p[i][None]]); cap = np.array([[o + j, o + (j + 1) % n, o + n] for j in range(n)]); g = np.cross(v[cap[0][1]] - v[cap[0][0]], v[cap[0][2]] - v[cap[0][0]]); cap = cap if g @ (t[i] * s) > 0 else cap[:, ::-1]; T = np.vstack([T, cap])
    return v, T
def smooth(p, n=12):
    """Catmull-Rom through the given points."""
    p = np.array(p, float); q = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]]); out = []
    for i in range(1, len(q) - 2):
        for t in np.linspace(0, 1, n, endpoint=False): out.append(.5 * ((2 * q[i]) + (q[i + 1] - q[i - 1]) * t + (2 * q[i - 1] - 5 * q[i] + 4 * q[i + 1] - q[i + 2]) * t * t + (3 * q[i] - q[i - 1] - 3 * q[i + 1] + q[i + 2]) * t ** 3))
    return np.array(out + [p[-1]])
def lathe(profile, n=28, axis=0):
    """Turns (radius, along) pairs around the x axis."""
    p = np.array(profile, float); a = np.linspace(0, 2 * np.pi, n, endpoint=False); P = np.stack([np.broadcast_to(p[:, 1], (n, len(p))), np.cos(a)[:, None] * p[:, 0], np.sin(a)[:, None] * p[:, 0]], -1); v, t = grid(P, True); f = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]); mid = np.array([p[:, 0].mean(), p[:, 1].mean()]); c = v[t].mean(1); rad = unit(np.stack([c[:, 0] * 0, c[:, 1], c[:, 2]], 1)) * mid[0]; rad[:, 0] = mid[1]; return v, t if (f * (c - rad)).sum() > 0 else t[:, ::-1]
def slab(outline, thick):
    """Flat closed outline (n, 3) extruded along x by ±thick / 2."""
    o = np.array(outline, float); n = len(o); L, R = o + a_(thick / 2, 0, 0), o - a_(thick / 2, 0, 0); c = o.mean(0); v = np.vstack([L, R, [c + a_(thick / 2, 0, 0)], [c - a_(thick / 2, 0, 0)]]); t = []
    for i in range(n): j = (i + 1) % n; t += [[i, j, 2 * n], [n + j, n + i, 2 * n + 1], [i, n + i, n + j], [i, n + j, j]]
    return v, outward(v, np.array(t), c)
class Build:
    def __init__(s): s.p = []
    def add(s, vt, kind, move=None, turn=None, mirror=False):
        v, t = vt; v = np.array(v, float)
        if turn is not None: ax, deg, piv = turn; c, n = np.cos(np.radians(deg)), np.sin(np.radians(deg)); R = {'x': a_([1, 0, 0], [0, c, -n], [0, n, c]), 'y': a_([c, 0, n], [0, 1, 0], [-n, 0, c]), 'z': a_([c, -n, 0], [n, c, 0], [0, 0, 1])}[ax]; v = (v - piv) @ R.T + piv
        if move is not None: v = v + a_(*move)
        s.p.append((v, t, kind))
        if mirror: s.p.append((v * [-1, 1, 1], t[:, ::-1], kind))
        return s
    def mesh(s, angle=42):
        """Joins the solids; edges sharper than `angle` get their own normals."""
        V, N, K, T, o = [], [], [], [], 0
        for v, t, k in s.p:
            _, w = np.unique(np.round(v * 1e5).astype(int), axis=0, return_inverse=True); w = w.ravel(); f = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]); ok = np.linalg.norm(f, axis=1) > 1e-12; t, f = t[ok], f[ok]; u = unit(f); cn = w[t.ravel()]; order = np.argsort(cn, kind='stable'); lim = np.cos(np.radians(angle)); face = np.repeat(np.arange(len(t)), 3); nor = np.zeros((len(cn), 3)); start = np.searchsorted(cn[order], np.arange(cn.max() + 2))
            for c in range(cn.max() + 1):
                q = order[start[c]:start[c + 1]]; g = face[q]
                if len(g): m = (u[g] @ u[g].T) > lim; nor[q] = m @ f[g]
            nor = unit(nor); key = np.concatenate([np.round(v[t.ravel()] * 2e4), np.round(nor * 40)], 1).astype(int); _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); V.append(v[t.ravel()][first]); N.append(nor[first]); K.append(np.full(len(first), k)); T.append(inv.reshape(-1, 3) + o); o += len(first)
        return np.vstack(V), np.vstack(N), np.concatenate(K), np.vstack(T)
def ship(file, nodes, extras):
    """nodes: {name: (Build, place, [triangle targets])}"""
    g = glb.Glb(); jobs = {}; M = {}
    for n, (b, at, targets) in nodes.items(): V, N, K, T = b.mesh(); M[n] = (V, N, K, T, at); jobs[f'{file}-{n}'] = dict(pos=V, nor=N, uv=np.stack([K * .5, K * 0], 1).astype(float), tri=T, targets=[len(T)] + targets, nw=.12)
    lv = glb.levels(jobs)
    for n, (V, N, K, T, at) in M.items():
        ids, L = lv[f'{file}-{n}']; V, N, K = V[ids], N[ids], K[ids]; lo = V.min(0); size = float((V.max(0) - lo).max()); q = np.round((V - lo) / size * 65535).astype('<u2'); row = np.zeros((len(V), 12), 'u1'); row[:, :6] = np.ascontiguousarray(q).view('u1').reshape(-1, 6); row[:, 6:8] = np.ascontiguousarray(K.astype('<u2')).view('u1').reshape(-1, 2); row[:, 8:11] = np.round(N * 127).astype('i1').view('u1'); v = g.add(row.tobytes(), 12, 34962)
        A = {'POSITION': g.accessor(v, 0, 5123, len(V), 'VEC3', True, min=(q.min(0) / 65535).tolist(), max=(q.max(0) / 65535).tolist()), '_KIND': g.accessor(v, 6, 5123, len(V), 'SCALAR'), 'NORMAL': g.accessor(v, 8, 5120, len(V), 'VEC3', True)}; first = len(g.meshes)
        for i, l in enumerate(L): g.meshes.append({'name': f'{n}.{i}', 'primitives': [{'attributes': A, 'indices': g.accessor(g.add(l.astype('<u2').tobytes(), None, 34963), 0, 5123, len(l), 'SCALAR')}], **({'extras': {'at': list(map(float, at))}} if i == 0 else {})})
        g.nodes.append({'name': n, 'mesh': first, 'translation': lo.tolist(), 'scale': [size] * 3}); print(' ', n, [len(l) // 3 for l in L], 'tris', len(V), 'verts')
    g.extras = extras; os.makedirs(OUT, exist_ok=True); print(file, g.save(OUT + file + '.glb') // 1024, 'KB')

def buggy():
    b = Build(); box = lambda x, y, z, k, r=.02, **o: b.add(rbox(x, y, z, r), k, **o); wide = .66
    # chassis, floor, side sills
    box((-.50, .50), (.20, .30), (-1.98, 1.55), DARK, .03); box((-.62, .62), (.295, .335), (-2.02, 1.30), BLACK, .012); box((.585, wide), (.255, .375), (-.86, .86), PAINT, .035, mirror=True)
    # nose: one shell from the dash down to the bumper
    prof = smooth([[1.30, 1.02], [1.44, .985], [1.62, .90], [1.76, .76], [1.825, .60], [1.815, .44], [1.74, .36]], 5); n = len(prof); xs = np.linspace(-1, 1, 23); P = np.zeros((n, 23, 3)); half = np.interp(np.linspace(0, 1, n), [0, .3, .7, 1], [.655, .665, .655, .60])
    for i in range(n): e = np.abs(xs) ** 5; P[i] = np.stack([-xs * half[i], prof[i, 1] - .035 * np.abs(xs) ** 3 - .05 * e, prof[i, 0] - .12 * np.abs(xs) ** 3 - .05 * e], 1)
    v, t = grid(P); f = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]); t = t if f[:, 2].sum() > 0 else t[:, ::-1]; b.add((v, t), PAINT); side = []
    for s in (0, 22):                                             # cheeks close the nose towards the wheels
        e = P[:, s]; q = e.copy(); q[:, 2] = 1.30; q[:, 0] *= .985; w = np.stack([e, q], 1); v, t = grid(w); f = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]); t = t if f[:, 0].sum() * e[0, 0] > 0 else t[:, ::-1]; b.add((v, t), PAINT)
    b.add(rbox((-.60, .60), (.30, .43), (1.70, 1.86), .05, 3), BLACK); b.add(rbox((-.24, .24), (.47, .57), (1.795, 1.842), .02), BLACK); b.add(rbox((-.16, .16), (.325, .405), (1.853, 1.867), .006), PLATE)
    b.add(rbox((.37, .565), (.615, .715), (1.70, 1.795), .04, 3, taper=lambda v: v + np.stack([v[:, 0] * 0, v[:, 0] * 0, -(v[:, 0] - .42).clip(0) * .55], 1)), HEAD, mirror=True); b.add(rbox((.35, .585), (.595, .735), (1.67, 1.768), .05, 3, taper=lambda v: v + np.stack([v[:, 0] * 0, v[:, 0] * 0, -(v[:, 0] - .42).clip(0) * .55], 1)), BLACK, mirror=True); b.add(rbox((.575, .625), (.63, .69), (1.585, 1.68), .018), AMBER, mirror=True)
    # wheel arches: half rings over all four wheels
    for z, r0 in ((1.2, .335), (-1.2, .335)):
        a = np.radians(np.linspace(8, 172, 15)); R = np.stack([np.stack([np.full(15, x), .27 + np.sin(a) * r, z + np.cos(a) * r], 1) for x, r in ((.47, r0 - .01), (.60, r0 + .004), (.695, r0 - .004), (.715, r0 - .03), (.70, r0 - .045))], 1); v, t = grid(R); f = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]); t = t if f[:, 1].sum() > 0 else t[:, ::-1]; b.add((v, t), PAINT if z > 0 else PAINT, mirror=True)
    # dash with column
    box((-.63, .63), (.86, 1.035), (1.22, 1.345), BLACK, .04); box((-.60, .60), (.34, .88), (1.29, 1.335), BLACK, .015); b.add(rbox((-.20, .02), (.90, .99), (1.212, 1.232), .01), DARK); b.add(tube([[-.44, .62, 1.33], [-.44, 1.045, 1.195]], .022), BLACK); box((-.52, -.44), (.335, .36), (1.02, 1.17), STEEL, .008, turn=('x', -28, a_(0, .34, 1.17))); box((-.40, -.33), (.335, .36), (1.02, 1.17), STEEL, .008, turn=('x', -28, a_(0, .34, 1.17)))
    # three benches: box, cushion, back, rails
    for i, z in enumerate((.76, -.44, -1.64)):
        x = .60 if i < 1 else .455 if i == 2 else .60; box((-x, x), (.335, .655), (z - .24, z + .16), WHITE if i else PAINT, .03)
        for s in (-1, 1): b.add(rbox(sorted((s * .015, s * .625)), (.655, .785), (z - .25, z + .235), .045, 3, bow=.012), VINYL); b.add(rbox(sorted((s * .015, s * .615)), (.90, 1.27), (z - .335, z - .255), .038, 3), VINYL, turn=('x', -9, a_(0, .9, z - .3)))
        b.add(tube(smooth([[.60, .66, z - .22], [.625, .84, z - .30], [.622, 1.20, z - .36], [.56, 1.26, z - .375], [0, 1.262, z - .38], [-.56, 1.26, z - .375], [-.622, 1.20, z - .36], [-.625, .84, z - .30], [-.60, .66, z - .22]], 4), .0135), BLACK); b.add(tube(smooth([[.635, .70, z + .20], [.655, .92, z + .17], [.65, .985, z + .08], [.645, .985, z - .24], [.63, .97, z - .33]], 4), .0125), BLACK, mirror=True)
        if i: b.add(tube([[-.55, 1.02, z + .80 - .02 + .02 * 0 - .335], [.55, 1.02, z + .80 - .335]], .011), BLACK) if False else None
    # tail
    box((-.62, .62), (.34, .66), (-2.06, -1.90), PAINT, .04); box((-.60, .60), (.27, .38), (-2.13, -2.02), BLACK, .04); b.add(rbox((.46, .60), (.52, .60), (-2.075, -2.05), .01), TAIL, mirror=True); b.add(rbox((.46, .60), (.455, .505), (-2.075, -2.05), .01), AMBER, mirror=True); b.add(rbox((-.17, .17), (.47, .56), (-2.072, -2.056), .006), PLATE)
    # posts and roof
    b.add(tube([[.61, .95, 1.36], [.60, 1.45, 1.27], [.585, 1.97, 1.13]], .018), BLACK, mirror=True); b.add(tube([[.625, .36, .40], [.625, 1.2, .385], [.60, 1.96, .36]], .017), BLACK, mirror=True); b.add(tube([[.625, .36, -.83], [.625, 1.2, -.84], [.60, 1.96, -.86]], .017), BLACK, mirror=True); b.add(tube([[.60, .62, -2.0], [.61, 1.25, -2.04], [.595, 1.96, -2.0]], .018), BLACK, mirror=True)
    b.add(rbox((-.70, .70), (1.955, 2.03), (-2.16, 1.36), .034, 3, bow=.05), ROOF); b.add(rbox((-.655, .655), (1.935, 1.96), (-2.08, 1.28), .01), WHITE); b.add(rbox((-.03, .03), (1.915, 1.94), (-.16, .02), .008), HEAD)
    b.add(rbox((.735, .80), (1.12, 1.25), (1.275, 1.31), .015), BLACK, mirror=True); b.add(tube([[.605, 1.20, 1.31], [.74, 1.185, 1.30]], .008), BLACK, mirror=True)
    g = Build(); g.add(rbox((-.575, .575), (1.03, 1.90), (1.236, 1.242), .002, 1, taper=lambda v: np.stack([v[:, 0] * (1 - (v[:, 1] - 1.03) * .02), v[:, 1], v[:, 2] + .10 - (v[:, 1] - 1.03) * .235], 1)), GLASS)
    w = Build(); w.add(lathe([(.165, -.07), (.225, -.088), (.258, -.080), (.270, -.055), (.272, 0), (.270, .055), (.258, .080), (.225, .088), (.165, .07)], 30), RUBBER); w.add(lathe([(.172, .060), (.168, .078), (.150, .070), (.120, .045), (.070, .052), (.045, .068), (.0, .070)], 30), WHITE); w.add(lathe([(.172, -.060), (.165, -.074), (.12, -.05), (.0, -.05)], 20), DARK); w.add(lathe([(.045, .066), (.040, .082), (.0, .084)], 14), STEEL)
    for i in range(5): a = i * 2 * np.pi / 5; w.add(tube([[.046, np.cos(a) * .10, np.sin(a) * .10], [.060, np.cos(a) * .10, np.sin(a) * .10]], .022, 10), DARK)
    s = Build(); a = np.linspace(0, 2 * np.pi, 28, endpoint=False); s.add(tube(np.stack([np.sin(a) * .178, np.cos(a) * .178, a * 0], 1), .0135, 8, True), BLACK); s.add(lathe([(.045, -.012), (.05, .0), (.03, .016), (0, .018)], 14), BLACK, turn=('y', -90, a_(0, 0, 0)))
    for d in (0, 120, 240): s.add(tube([[0, 0, .0], [np.sin(np.radians(d + 180)) * .17, np.cos(np.radians(d + 180)) * .17, 0]], .011, 6, flat=.5), BLACK)
    ship('buggy', {'body': (b, (0, 0, 0), [2600]), 'glass': (g, (0, 0, 0), []), 'wheel': (w, (0, 0, 0), [240]), 'steering': (s, (-.44, 1.06, 1.185), [160])}, {'wheels': [[.6, .27, 1.2], [-.6, .27, 1.2], [.6, .27, -1.2], [-.6, .27, -1.2]], 'radius': .27, 'tilt': .55})

def cycle():
    R = .345; rear, front, bb = a_(0, R, -.50), a_(0, R, .625), a_(0, .29, 0.)
    def wheel():
        w = Build(); a = np.linspace(0, 2 * np.pi, 40, endpoint=False); ring = lambda r: np.stack([a * 0, np.cos(a) * r, np.sin(a) * r], 1); w.add(tube(ring(R - .016), .0165, 7, True), RUBBER); w.add(lathe([(R - .040, -.011), (R - .030, -.014), (R - .030, .014), (R - .040, .011), (R - .036, 0)], 40), STEEL); w.add(tube([[-.036, 0, 0], [-.02, 0, 0], [.02, 0, 0], [.036, 0, 0]], [.012, .019, .019, .012], 10), STEEL)
        for i in range(28): s = 1 if i % 2 else -1; p = i * 2 * np.pi / 28; q = p + (1 if i % 4 < 2 else -1) * .85; w.add(tube([[s * .018, np.cos(q) * .018, np.sin(q) * .018], [0, np.cos(p) * (R - .036), np.sin(p) * (R - .036)]], .0011, 3), STEEL)
        return w
    def guard(b, c, a0, a1, r=.030): a = np.radians(np.linspace(a0, a1, 16)); P = np.stack([np.stack([np.full(16, x), c[1] + np.sin(a) * (R + d), c[2] + np.cos(a) * (R + d)], 1) for x, d in ((-r, .012), (-r * .8, .026), (0, .034), (r * .8, .026), (r, .012))], 1); v, t = grid(P); f = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]); m = v[t].mean(1) - c; t = t if (f * m).sum() > 0 else t[:, ::-1]; b.add((v, t), PAINT)
    def crank():
        k = Build(); a = np.linspace(0, 2 * np.pi, 24, endpoint=False); k.add(lathe([(.088, -.063), (.088, -.058), (.070, -.057), (.070, -.064)], 24), STEEL)
        for s in (1, -1): k.add(tube([[s * .05, 0, 0], [s * .062, -s * .165, 0]], [.012, .009], 6, flat=.7), STEEL); k.add(tube([[-.05, 0, 0], [.05, 0, 0]], .012, 8), STEEL) if s > 0 else None
        for i in range(5): q = i * 2 * np.pi / 5; k.add(tube([[-.06, 0, 0], [-.06, np.cos(q) * .075, np.sin(q) * .075]], .006, 4), STEEL)
        return k
    def pedal(): p = Build(); p.add(rbox((-.045, .045), (-.011, .011), (-.045, -.018), .005, 1), BLACK); p.add(rbox((-.045, .045), (-.011, .011), (.018, .045), .005, 1), BLACK); p.add(tube([[-.05, 0, 0], [.05, 0, 0]], .006, 6), STEEL); p.add(rbox((-.03, .03), (-.006, .006), (.0452, .0475), .001, 1), AMBER); return p
    for kind in ('gents', 'ladies'):
        lady = kind == 'ladies'; b = Build(); t = lambda p, q, r=.0145, k=PAINT, n=9, **o: b.add(tube([p, q], r, n), k, **o); head_t, head_b = a_(0, .845, .445), a_(0, .70, .49); seat_t = a_(0, .765, -.205); T = unit(head_t - head_b)
        t(bb, seat_t); t(head_b - T * .01, head_t + T * .02, .019)
        if lady: b.add(tube(smooth([head_t - T * .03, [0, .60, .24], [0, .45, .02], bb + (seat_t - bb) * .30], 6), .014, 9), PAINT); b.add(tube(smooth([head_b, [0, .47, .25], [0, .34, .06], bb], 6), .0155, 9), PAINT)
        else: t(head_t - T * .02, seat_t + a_(0, -.03, .012)); t(head_t - T * .075, seat_t + a_(0, -.09, .028), .0125); t(head_b + T * .01, bb, .0155)
        for s in (.052, -.052): b.add(tube([bb + a_(s * .6, 0, -.03), rear + a_(s, 0, 0)], .0085, 7), PAINT); b.add(tube([seat_t + a_(s * .3, -.05, 0), rear + a_(s, .01, 0)], .0078, 7), PAINT)
        guard(b, rear, 20, 205); b.add(tube([[-.05, R, -.50], [-.034, .33, -.83]], .003, 4), STEEL, mirror=True)
        # full chain case, carrier, stand, saddle
        a1 = np.radians(np.linspace(90, 270, 9)); o = [[-.072, bb[1] + np.sin(x) * -.108 * -1, bb[2] - np.cos(x) * .108] for x in a1[::-1]] + [[-.072, rear[1] + np.sin(x) * .052, rear[2] + np.cos(x) * .052] for x in a1]; b.add(slab(o, .026), PAINT if lady else BLACK)
        for x in (-.062, 0, .062): b.add(tube(smooth([[x, .74, -.30], [x, .745, -.45], [x, .745, -.68]], 3), .0055, 6), STEEL)
        for z in (-.31, -.45, -.68): b.add(tube([[-.065, .744, z], [.065, .744, z]], .005, 6), STEEL)
        b.add(tube([[.062, .74, -.62], [.056, R + .01, -.505]], .005, 6), STEEL, mirror=True); b.add(tube([[.055, .30, -.44], [.062, .33, -.72]], .0075, 6), STEEL, mirror=True); b.add(rbox((-.045, .045), (.56, .60), (-.892, -.872), .006, 1), TAIL)
        t(seat_t + a_(0, -.02, 0), a_(0, .84, -.222), .0125, STEEL); wide = lambda v: np.stack([v[:, 0] * np.interp(v[:, 2], [-.36, -.28, -.20, -.08], [1, 1, .55, .22]), v[:, 1] + .012 * np.clip((-.27 - v[:, 2]) / .08, 0, 1) - .8 * np.clip(np.abs(v[:, 0]) - .05, 0, 1) ** 1 * .35, v[:, 2]], 1); b.add(rbox((-.105, .105), (.815, .872), (-.36, -.08), .027, 4, taper=wide), BLACK)
        for s in (.05, -.05): b.add(tube([[s, .79 + .0015 * i, -.325 + .013 * np.cos(i * 1.2)] for i in range(18)], .003, 4), STEEL) if False else None
        # front: fork, bars, mudguard, lamp, basket for the ladies' model; built around the steering axis
        f = Build(); d = head_t + T * .02
        for s in (.05, -.05): f.add(tube(smooth([head_b + a_(s * .8, -.012, .003), [s, .52, .545], [s, R + .02, .612], front + a_(s, 0, 0)], 5), [.0115] * 16, 8), PAINT)
        f.add(tube([head_b + a_(-.045, -.008, .002), head_b + a_(.045, -.008, .002)], .013, 8), PAINT); guard(f, front, 62 if False else 35, 165); f.add(tube([d - T * .02, d + T * .085], .011, 8), STEEL); top = d + T * .085
        f.add(tube(smooth([[.265, .985, .235], [.262, .99, .315], [.235, .995, .40], [.13, .975, .445], [0, top[1], top[2]], [-.13, .975, .445], [-.235, .995, .40], [-.262, .99, .315], [-.265, .985, .235]], 5), .0105, 8), STEEL); f.add(tube([[.265, .985, .225], [.2625, .989, .325]], .0155, 9), BLACK, mirror=True); f.add(tube(smooth([[.262, .965, .29], [.24, .955, .37], [.12, .94, .43]], 4), .0045, 5), STEEL, mirror=True)
        f.add(lathe([(0, .0), (.034, .012), (.040, .045), (.036, .05), (0, .055)], 14), STEEL, turn=('y', -90, a_(0, 0, 0)), move=(0, .885, .50)); f.add(lathe([(0, .050), (.033, .052), (0, .064)], 14), HEAD, turn=('y', -90, a_(0, 0, 0)), move=(0, .885, .50)); f.add(lathe([(0, 0), (.022, .004), (.024, .012), (.012, .022), (0, .024)], 12), STEEL, turn=('z', 90, a_(0, 0, 0)), move=(.10, .995, .435))
        if lady:
            for y in np.linspace(.70, .90, 6): x, z0, z1 = .13 + (y - .7) * .12, .53, .74 + (y - .7) * .15; f.add(tube([[x, y, z0], [x, y, z1], [-x, y, z1], [-x, y, z0]], .0028 if y < .89 else .0045, 4, True), STEEL)
            for u in np.linspace(-1, 1, 9): f.add(tube([[u * .13, .70, .74], [u * .154, .90, .77]], .0022, 4), STEEL); f.add(tube([[u * .13, .70, .53], [u * .13, .70, .74]], .0022, 4), STEEL)
            for z in np.linspace(.55, .72, 5): f.add(tube([[.13, .70, z], [.154, .90, z * 1.03]], .0022, 4), STEEL, mirror=True)
        ship('cycle-' + kind, {'frame': (b, (0, 0, 0), [900]), 'fork': (f, (0, 0, 0), [500]), 'wheel': (wheel(), (0, 0, 0), [420]), 'crank': (crank(), (0, 0, 0), [150]), 'pedal': (pedal(), (0, 0, 0), [])}, {'rear': rear.tolist(), 'front': front.tolist(), 'crank': bb.tolist(), 'arm': .165, 'pedal': .105, 'radius': R, 'axis': T.tolist(), 'pivot': head_b.tolist(), 'saddle': [.872, -.235], 'bar': [.985, .28, .264]})
if __name__ == '__main__':
    for n in sys.argv[1:] or ['buggy', 'cycle']: globals()[n]()
