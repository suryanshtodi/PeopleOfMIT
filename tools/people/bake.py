"""Turns a draped garment into a light mesh with a wrinkle map. python bake.py <names> -> baked/<name>.npz and baked/<name>.png (r, g normal; b folds and gaps; a detail mask).
Low normals come from a smoothed copy of the cloth; the map holds what the smoothing took away, so any triangle count shades the same."""
import sys, os, numpy as np, scipy.sparse as sp
from PIL import Image
from scipy.ndimage import distance_transform_edt, gaussian_filter
import cut, details
TMP = os.environ.get('PEOPLE_TMP', 'E:/mitgame/tmp/people'); os.makedirs(TMP + '/baked', exist_ok=True)
SIZE = 1024

def smoother(F, n):
    E = np.stack([F, np.roll(F, -1, 1)], 2).reshape(-1, 2); A = sp.csr_matrix((np.ones(len(E) * 2), (np.append(E[:, 0], E[:, 1]), np.append(E[:, 1], E[:, 0]))), (n, n)); A.data[:] = 1
    return sp.diags(1 / np.maximum(np.asarray(A.sum(1)).ravel(), 1)) @ A

def raster(uv, F, attrs, size=SIZE):
    """Interpolates vertex data over the pattern. attrs (n,k) -> (size,size,k), mask."""
    T = np.vstack([F[:, [0, 1, 2]], F[:, [0, 2, 3]]]) if F.shape[1] == 4 else F; p = uv[T] * size - .5; out = np.zeros((size, size, attrs.shape[1]), 'f'); hit = np.zeros((size, size), bool)
    lo = np.maximum(np.floor(p.min(1)).astype(int), 0); hi = np.minimum(np.ceil(p.max(1)).astype(int), size - 1); wh = hi - lo + 1
    d = (p[:, 1, 1] - p[:, 2, 1]) * (p[:, 0, 0] - p[:, 2, 0]) + (p[:, 2, 0] - p[:, 1, 0]) * (p[:, 0, 1] - p[:, 2, 1]); ok = np.abs(d) > 1e-9
    # triangles of about the same pixel box go through numpy together
    order = np.nonzero(ok)[0]; order = order[np.argsort(wh[order].max(1))]; i = 0
    while i < len(order):
        side = int(wh[order[min(i + 4000, len(order)) - 1]].max()); take = max(1, min(4000, 4_000_000 // (side * side))); c = order[i:i + take]; i += take; bw, bh = wh[c].max(0); gx, gy = np.meshgrid(np.arange(bw), np.arange(bh)); gx, gy = gx.ravel(), gy.ravel()
        X = lo[c, 0:1] + gx; Y = lo[c, 1:2] + gy; q = p[c]; D = d[c][:, None]
        a = ((q[:, 1, 1] - q[:, 2, 1])[:, None] * (X - q[:, 2, 0:1]) + (q[:, 2, 0] - q[:, 1, 0])[:, None] * (Y - q[:, 2, 1:2])) / D; b = ((q[:, 2, 1] - q[:, 0, 1])[:, None] * (X - q[:, 2, 0:1]) + (q[:, 0, 0] - q[:, 2, 0])[:, None] * (Y - q[:, 2, 1:2])) / D; g = 1 - a - b
        e = -.02; m = (a >= e) & (b >= e) & (g >= e) & (X < size) & (Y < size); ti, pi = np.nonzero(m); t = T[c[ti]]; w = np.stack([a[m], b[m], g[m]], 1)
        out[Y[m], X[m]] = (attrs[t] * w[:, :, None]).sum(1); hit[Y[m], X[m]] = True
    return out, hit

def spread(img, hit):
    """Fills the gaps between panels with the nearest pixel, against seams in the mip levels."""
    i = distance_transform_edt(~hit, return_distances=False, return_indices=True); return img[i[0], i[1]]

def tangents(v, uv, F, n):
    T = np.vstack([F[:, [0, 1, 2]], F[:, [0, 2, 3]]]); e1, e2 = v[T[:, 1]] - v[T[:, 0]], v[T[:, 2]] - v[T[:, 0]]; d1, d2 = uv[T[:, 1]] - uv[T[:, 0]], uv[T[:, 2]] - uv[T[:, 0]]; r = d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]; r = np.where(np.abs(r) < 1e-12, 1e-12, r)[:, None]
    t = (e1 * d2[:, 1:] - e2 * d1[:, 1:]) / np.abs(r) * np.sign(r); a = np.zeros_like(v)
    for i in range(3): np.add.at(a, T[:, i], t)
    a -= n * (a * n).sum(1, keepdims=True); return a / np.maximum(np.linalg.norm(a, axis=1, keepdims=True), 1e-9)

def bake(name, soft=14):
    c = np.load(f'{TMP}/cut/{name}.npz'); v = np.load(f'{TMP}/drape/{name}.npz')['v'].astype(float); F = c['f']; U = np.load(f'{TMP}/uv/{name}.npz'); src, G, uv = U['src'], U['f'], U['uv']; metres = float(U['metres']); n = len(v)
    A = smoother(F, n); v = v + .5 * (A @ v - v); s = v.copy()
    for _ in range(soft): s = s + .6 * (A @ s - s); s = s + -.4 * (A @ s - s) if _ % 2 else s
    nh, ns = cut.vertex_normals(v, F), cut.vertex_normals(s, F); curv = ((A @ v - v) * nh).sum(1); wide = v.copy()
    for _ in range(24): wide = wide + .7 * (A @ wide - wide)
    gap = ((wide - v) * nh).sum(1)                                        # positive in valleys
    t = tangents(s[src], uv, G, ns[src]); b = np.cross(ns[src], t); hi = nh[src]
    data = np.concatenate([np.stack([(hi * t).sum(1), (hi * b).sum(1), np.clip(1 - 26 * np.maximum(gap[src], 0) - 60 * np.maximum(curv[src], 0) + 8 * np.maximum(-gap[src], 0), .35, 1.15)], 1), c['v'][src], ns[src]], 1)
    img, hit = raster(uv, G, data); nx, ny, ao = img[..., 0], img[..., 1], img[..., 2]; rest = img[..., 3:6]; height, mask, shade = details.draw(name, rest, img[..., 6:9], hit, metres, c['panel'], raster(uv, G, np.eye(8)[np.clip(panel_of(c['panel'], src, F), 0, 7)])[0])
    k = SIZE / metres; gy, gx = np.gradient(gaussian_filter(height, .7)); nx, ny = nx - gx * k, ny - gy * k; l = np.sqrt(nx * nx + ny * ny); lim = np.minimum(1, .92 / np.maximum(l, 1e-6)); nx, ny = nx * lim, ny * lim; ao = np.clip(ao * shade, 0, 1.15)
    px = spread(np.stack([nx * .5 + .5, ny * .5 + .5, ao / 1.15, mask], 2), hit); Image.fromarray((np.clip(px, 0, 1) * 255 + .5).astype('u1')[::-1]).save(f'{TMP}/baked/{name}.png')
    np.savez(f'{TMP}/baked/{name}.npz', v=v[src], n=ns[src], uv=np.stack([uv[:, 0], 1 - uv[:, 1]], 1), f=G, src=src, metres=metres, rest=c['v'][src]); print('BAKED', name, len(src), 'verts')

def panel_of(panel, src, F):
    p = np.zeros(src.max() + 1, int); p[F.ravel()] = np.repeat(panel, 4); return p[src]
if __name__ == '__main__':
    for n in sys.argv[1:]: bake(n)
