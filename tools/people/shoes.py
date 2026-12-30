"""Shoes: python shoes.py [names]. Shapes start from MakeHuman's CC0 shoe geometry, colours, seams, laces and soles are drawn here; sandals are built from the foot itself."""
import sys, os, numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter as blur, distance_transform_edt as edt
import mh, cut, glb, fit, bake, parts
from clips import BONES
def compact(a, keep):
    t = fit.triangles(a['f']); t = t[keep[t].all(1)]; ids, inv = np.unique(t, return_inverse=True); return {**a, 'v': a['v'][ids], 'uv': a['uv'][ids], 'S': a['S'][ids], 'src': a['src'][ids], 'T': inv.reshape(-1, 3)}
def normals(v, T, src):
    _, i = np.unique(src, return_inverse=True); n = np.zeros((i.max() + 1, 3)); f = np.cross(v[T[:, 1]] - v[T[:, 0]], v[T[:, 2]] - v[T[:, 0]])
    for k in range(3): np.add.at(n, i[T[:, k]], f)
    n = n[i]; return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
def ship(name, a, nor, rgba, size, targets, extras, W=None):
    sex = 'male' if name[0] == 'm' else 'female'; W = a['S'] @ parts.bone_weights() if W is None else W; p = dict(pos=a['v'], nor=nor, uv=a['uv'], W=W, builds=[a['S'] @ parts.build_delta(sex, b) for b in parts.BUILDS])
    lv = glb.levels({name: dict(pos=p['pos'], nor=nor, uv=p['uv'], tri=a['T'], targets=targets, nw=.3)}); g = glb.Glb(); glb.part(g, name, p, lv[name]); g.extras = extras; n = g.save(glb.OUT + name + '.glb'); im = Image.fromarray((np.clip(rgba, 0, 1) * 255 + .5).astype('u1'), 'RGBA')
    im.save(glb.OUT + name + '.webp', quality=86, method=6, exact=True); Image.merge('RGBA', [c.resize((size // 2, size // 2), Image.LANCZOS) for c in im.split()]).save(glb.OUT + name + '.512.webp', quality=86, method=6, exact=True); print(name, n // 1024, 'KB +', os.path.getsize(glb.OUT + name + '.webp') // 1024, 'KB')
def relief(h, metres, size): gy, gx = np.gradient(h); k = size / metres; return np.clip(.5 - gx * k * .5, 0, 1), np.clip(.5 - gy * k * .5, 0, 1)
def trainers(name, shape, size=1024):
    sex = 'male' if name[0] == 'm' else 'female'; b = cut.body(sex); a = fit.asset(fit.SYS + 'clothes/' + shape, b); a['uv'][:, 1] = 1 - a['uv'][:, 1]; a = compact(a, a['v'][:, 1] < .165); v = a['v']; N = normals(v, a['T'], a['src'])
    e = v[a['T']]; t = a['uv'][a['T']]; area = lambda p, q: np.abs(p[..., 0] * q[..., 1] - p[..., 1] * q[..., 0]) if p.shape[-1] == 2 else np.linalg.norm(np.cross(p, q), axis=-1); metres = float(np.sqrt(area(e[:, 1] - e[:, 0], e[:, 2] - e[:, 0]).sum() / area(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]).sum()))
    img, hit = bake.raster(a['uv'], a['T'], np.concatenate([v, N], 1), size); img = bake.spread(img, hit); X, Y, Z, NY = np.abs(img[..., 0]), img[..., 1], img[..., 2], img[..., 4]; J = mh.joints(b); ball = J['ball_l'][0]; ank = J['foot_l'][0]; cx = np.interp(Z, [ank[2], ball[2], ball[2] + .08], [ank[0], ball[0], ball[0] - .008]); x = X - cx; low = v[:, 1].min(); top = low + .036 + .010 * np.clip((ank[2] + .02 - Z) / .06, 0, 1) + .004 * np.clip((Z - ball[2]) / .06, 0, 1)
    soft = lambda d, w=.0008: np.clip(.5 + d / w, 0, 1); sole = soft(top - Y); sock = soft(Y - (low + .098 + .012 * np.clip((ank[2] - Z) / .05, 0, 1) + .008 * np.clip((Z - ank[2] - .02) / .03, 0, 1))); up = (1 - sole) * (1 - sock)
    h = np.zeros_like(X); mask = np.maximum(sole, sock); lines = lambda d, w: np.exp(-(d / w) ** 2)
    if 'trainers' in name:
        tongue = soft(.0165 + .05 * np.clip(Z - ank[2] - .05, 0, .1) - np.abs(x)) * soft(ball[2] + .012 - Z) * soft(Z - ank[2] - .022) * soft(NY - .1, .2) * up
        lace = tongue * (np.abs(((Z - ank[2]) / .0135) % 1 - .5) < .27) ; toe = np.hypot(x / .9, (Z - ball[2] - .005)); cap = lines(toe - .036, .0011) * (Z > ball[2] + .008) * up; heel = lines(Z - ank[2] + .005 + .35 * (Y - low - .05), .0011) * up; wave = lines(Y - (low + .058 + .018 * np.sin((Z - ank[2]) * 24)), .0012) * up * (Z < ball[2] + .01)
        mask = np.maximum(mask, lace); h += blur(lace.astype(float), 1.2) * .0016 - tongue * .0007 - .0006 * (cap + heel + wave) + .0004 * blur(((np.random.default_rng(1).random(X.shape) > .5) * up).astype(float), 1)
        ridge = (np.abs((Z * 160) % 1 - .5) < .1) * sole * (Y < low + .014); h += -.0005 * ridge - .0009 * lines(Y - top, .0011) - .0004 * lines(Y - low - .018, .0008) * sole
    else: h += -.0008 * lines(Y - top, .001); welt = lines(np.hypot(x / .95, Z - ball[2] + .02) - .05, .0012) * up * (Z > ball[2] - .02); h -= welt * .0006; mask = sock * .98
    h += .0005 * np.sin(img[..., 0] * 0 + np.arctan2(x, Z) * 60) * sock * .4; r, g = relief(blur(h, .7), metres, size); ao = 1 - .45 * lines(Y - top, .004) * (1 - .3 * sole) - .5 * lines(sock - .5, .4) * 0 - .25 * np.clip((low + .012 - Y) / .012, 0, 1); rgba = np.stack([r, g, np.clip(blur(ao, 1.5), 0, 1) / 1.15, mask], 2)
    ship(name, a, N, rgba, size, [1900, 560, 130], dict(metres=round(metres, 4), covers=[8], sole=round(float(-low), 4)))
def sandals(name, size=512):
    """Rubber slippers: footbed from the outline of the foot, Y strap of two arcs from the toe post."""
    sex = 'male' if name[0] == 'm' else 'female'; b = cut.body(sex); J = mh.joints(b); g = mh.group_verts('body'); f = b[g]; f = f[(f[:, 1] < .05) & (f[:, 0] > 0)]; zs = np.linspace(f[:, 2].min() - .006, f[:, 2].max() + .007, 22); lo, hi = [], []
    for z in zs: m = f[np.abs(f[:, 2] - z) < .010]; m = m if len(m) else f[np.argsort(np.abs(f[:, 2] - z))[:6]]; lo.append(m[:, 0].min() - .004); hi.append(m[:, 0].max() + .004)
    k = np.array([.25, .5, .25]); sm = lambda a: np.convolve(np.pad(a, 1, 'edge'), k, 'valid'); lo, hi = sm(sm(np.array(lo))), sm(sm(np.array(hi))); mid = (lo + hi) / 2; w = (hi - lo) / 2 * np.sqrt(np.clip(1 - (np.abs(np.linspace(-1, 1, 22)) ** 7), .12, 1)); V, T, U, M = [], [], [], []
    def sheet(P, u0, closed=False, flip=False):
        o = sum(len(x) for x in V); n, m = P.shape[:2]; V.append(P.reshape(-1, 3)); U.append(np.stack(np.meshgrid(np.linspace(0, 1, m) * .46 + .02 + u0, np.linspace(.02, .98, n)), -1).reshape(-1, 2))
        for i in range(n - 1):
            for j in range(m - 1): q = [o + i * m + j, o + i * m + j + 1, o + i * m + m + j + 1, o + i * m + m + j]; q = q[::-1] if flip else q; T.append([q[0], q[1], q[2]]); T.append([q[0], q[2], q[3]])
    thick = .017; ring = np.array([[-1, -thick], [-1, .0], [-.92, .003], [-.45, .001], [.45, .001], [.92, .003], [1, .0], [1, -thick], [.5, -thick], [-.5, -thick], [-1, -thick]])
    P = np.array([[[mid[i] + w[i] * r, y + .001 + .010 * np.clip((zs[4] - zs[i]) / .05, 0, 1) * 0, zs[i]] for r, y in ring] for i in range(22)]); sheet(P, 0)
    post = np.array([J['ball_l'][0][0] - .018, .012, J['ball_l'][0][2] + .022]); skin = b[g]; skin = skin[(skin[:, 0] > 0) & (skin[:, 1] < .12)]
    for side in (-1, 1):
        i = 9; end = np.array([mid[i] + side * (w[i] - .002), .004, zs[i]]); R = []
        for t in np.linspace(0, 1, 12):
            c = post * (1 - t) + end * t; c = c + np.array([side * .016 * np.sin(np.pi * t), 0, .004 * np.sin(np.pi * t)]); near = skin[np.hypot(skin[:, 0] - c[0], skin[:, 2] - c[2]) < .009]; y = near[:, 1].max() + .0035 if len(near) and t < .93 else c[1]; c[1] = max(y, c[1]); wide = .0045 + .005 * np.sin(np.pi * min(t * 1.1, 1)); d = np.array([end[2] - post[2], 0, -(end[0] - post[0])]); d /= np.linalg.norm(d); nrm = np.array([side * .35, 1, 0]) / 1.06; R.append([c - d * wide, c - d * wide + nrm * .003, c + nrm * .004, c + d * wide + nrm * .003, c + d * wide])
        R = np.array(R); R[1:-1] = (R[:-2] + 2 * R[1:-1] + R[2:]) / 4; sheet(R, .5, flip=side > 0)
    v = np.vstack(V); T = np.array(T); uv = np.vstack(U); n1 = len(v); v2 = v * [-1, 1, 1]; T = np.vstack([T, T[:, ::-1] + n1]); v = np.vstack([v, v2]); uv = np.vstack([uv, uv]); e = np.cross(v[T[:, 1]] - v[T[:, 0]], v[T[:, 2]] - v[T[:, 0]]); N = np.zeros_like(v)
    for k_ in range(3): np.add.at(N, T[:, k_], e)
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
    if N[3:7, 1].mean() < 0: T = T[:, ::-1]; N = -N
    W = np.zeros((len(v), len(BONES))); toe = np.clip((v[:, 2] - J['ball_l'][0][2] + .012) / .03, 0, 1)
    for s, m in (('_l', v[:, 0] > 0), ('_r', v[:, 0] <= 0)): W[m, BONES.index('ball' + s)] = toe[m]; W[m, BONES.index('foot' + s)] = 1 - toe[m]
    a = dict(v=v, uv=uv, T=T, src=np.arange(len(v)), S=__import__('scipy.sparse', fromlist=['x']).csr_matrix((len(v), len(b)))); rgba = np.zeros((size, size, 4)); rgba[..., :2] = .5; rgba[..., 2] = 1 / 1.15; col = np.arange(size) / size; top = (col > .11) & (col < .30); dots = ((np.arange(size)[:, None] // 6 + np.arange(size)[None] // 6) % 2) * .06; rgba[:, top, 0] += dots[:, top]; rgba[..., 3] = top[None] * .85
    ship(name, a, N, rgba, size, [1500, 700, 200], dict(metres=.25, covers=[], sole=round(thick, 4)), W=W)
if __name__ == '__main__':
    for n in sys.argv[1:] or ['m-trainers', 'f-trainers', 'm-loafers', 'f-loafers', 'm-sandals', 'f-sandals']: sandals(n) if 'sandals' in n else trainers(n, 'shoes02' if 'trainers' in n else 'shoes01')
