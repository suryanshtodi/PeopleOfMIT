"""Hair from cards that grow out of the scalp: python hair.py [names] | atlas. Strands follow a combing field, gravity and the skull; every style is a set of rules.
hair.webp: r shade, g root to tip, b strand, a cover; four columns from dense to thin."""
import sys, os, numpy as np
from functools import lru_cache
from PIL import Image, ImageDraw
from scipy.spatial import cKDTree
from scipy.ndimage import gaussian_filter as blur
import mh, cut, glb, parts
from clips import BONES
unit = lambda a: a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-9)
def step(x, a, b): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)

def atlas(size=1024):
    rng = np.random.default_rng(3); ss = 2; W = size * ss; ch = [Image.new('L', (W, W), v) for v in (110, 0)]; d = [ImageDraw.Draw(c) for c in ch]; col = W // 4
    for k, (n, wide, wave, tip) in enumerate(((150, 5, 10, .10), (95, 5, 16, .30), (48, 4, 22, .42), (80, 5, 60, .25))):
        for i in range(n):
            x0 = (k + .07 + .86 * rng.random()) * col; edge = abs((x0 / col) % 1 - .5) * 2; end = 1 - tip * rng.random() - .22 * edge ** 3 * rng.random(); ph, fr, am = rng.random() * 6.3, 1 + rng.random() * (1.5 if k < 3 else 4), wave * (.3 + rng.random()); shade = int(70 + 150 * rng.random()); start = .0 if rng.random() < .8 else .2 * rng.random(); pinch = (rng.random() - .5) * 30
            y = np.linspace(start, end, 40); x = x0 + am * np.sin(ph + y * fr * 5) * y + pinch * y ** 2; x = np.clip(x, k * col + 6, (k + 1) * col - 7)
            for j in range(39):
                w = max(1, round(wide * ss * .5 * (1 - (j / 39) ** 3 * .75))); s = [(x[j], y[j] * W), (x[j + 1], y[j + 1] * W)]; d[0].line(s, fill=shade, width=w); d[1].line(s, fill=255, width=w)
    a = [np.asarray(c.resize((size, size), Image.LANCZOS)) / 255. for c in ch]; cover = np.clip(a[1] * 1.25, 0, 1); near = blur(a[0] * a[1], 6) / np.maximum(blur(a[1], 6), .02); shade = np.where(a[1] > .3, a[0], near); g = np.tile(np.linspace(0, 1, size)[:, None], (1, size)); ids = blur(np.random.default_rng(5).random((size, size)), (90, 3)); ids = np.clip((ids - ids.mean()) / ids.std() * .25 + .5, 0, 1)
    im = Image.fromarray((np.stack([shade, g, ids, cover], 2) * 255).astype('u1'), 'RGBA'); im.save(glb.OUT + 'hair.webp', quality=82, method=6, alpha_quality=80, exact=True); print('atlas', os.path.getsize(glb.OUT + 'hair.webp') // 1024, 'KB')

@lru_cache(None)
def head(sex):
    v = cut.body(sex); J = mh.joints(v); eye = v[mh.group_verts('helper-l-eye')].mean(0); T = parts.base_tris('body'); N = parts.tri_normals(v, T); c = np.array([0, eye[1] + .040, J['head'][0][2] + .016]); ids = np.unique(T); top = ids[v[ids][:, 1] > J['spine_01'][0][1]]; tree = cKDTree(v[top])
    return dict(v=v, J=J, eye=eye, T=T, N=N, c=c, top=top, tree=tree)
def hairline(sex, x, y, z, h):
    """> 0 inside the hair area; metres above the hairline."""
    e = h['eye'][1]; ax = np.abs(x); fore = .066 if sex == 'male' else .070; back = h['J']['head'][0]; line = np.interp(ax, [0, .02, .042, .058, .070, .085], [fore, fore + .003, fore - .002, .044, .012, -.012]) + e; up = y - line; nape = y - (back[1] - .010); return np.where(z < back[2] + .022, nape, up)
def roots(sex, count, rng, inside=.003, where=None):
    h = head(sex); T = h['T']; v = h['v']; cen = v[T].mean(1); keep = (cen[:, 1] > h['J']['neck_01'][0][1]) & (hairline(sex, *cen.T, h) > -.01) & (np.linalg.norm(cen - h['c'], axis=1) < .16); T = T[keep]; ear = (np.abs(cen[keep][:, 0]) > .068) & (cen[keep][:, 1] < h['eye'][1] + .018) & (np.abs(cen[keep][:, 2] - h['J']['head'][0][2]) < .028); T = T[~ear]
    a = np.linalg.norm(np.cross(v[T[:, 1]] - v[T[:, 0]], v[T[:, 2]] - v[T[:, 0]]), axis=1); P, M = [], []; pts = np.zeros((0, 3)); nor = np.zeros((0, 3)); want = count * 12; t = T[rng.choice(len(T), want, p=a / a.sum())]; r = rng.random((want, 2)); s = np.sqrt(r[:, :1]); w = np.hstack([1 - s, s * (1 - r[:, 1:]), s * r[:, 1:]]); p = (v[t] * w[:, :, None]).sum(1); n = unit((h['N'][t] * w[:, :, None]).sum(1)); ok = hairline(sex, *p.T, h) > inside; ok &= where(p, h) if where else True; p, n = p[ok], n[ok]
    # even spread: farthest candidates first
    pick = [0]; d = np.linalg.norm(p - p[0], axis=1)
    for _ in range(min(count, len(p)) - 1): i = int(d.argmax()); pick.append(i); d = np.minimum(d, np.linalg.norm(p - p[i], axis=1))
    return p[pick], n[pick]
def grow(sex, p, n, length, comb, lift, fall, thick, curl=(0, 0), segs=5, stiff=.55, rng=None, clear=.016, sub=4):
    """Strands as (count, segs + 1, 3). comb(p, u) -> direction to lie, lift = how much they stand up at the root, fall = gravity, thick = height of the hair over the skull."""
    h = head(sex); m = segs * sub; x = p.copy(); X = [x.copy()]; u = unit(p - h['c']); d = unit(n * lift[:, None] + comb(p, u)); L = (length / m)[:, None]; ph = rng.random(len(p)) * 6.3
    for k in range(m):
        t = (k + 1) / m; field = comb(x, unit(x - h['c'])); d = unit(d * stiff + field * (1 - stiff) * .6 + np.array([0, -1, 0]) * fall[:, None] * (.3 + t)); x = x + d * L; dist, i = h['tree'].query(x); i = h['top'][i]; out = ((x - h['v'][i]) * h['N'][i]).sum(1); skull = h['v'][i][:, 1] > h['J']['neck_01'][0][1] + .05; need = np.where(skull, thick * min(1, t * 3), clear); push = np.maximum(0, need - out); x = x + h['N'][i] * push[:, None]; X.append(x.copy())
    X = np.stack(X, 1)
    if curl[0]: t = np.linspace(0, 1, m + 1)[None]; a = unit(np.cross(unit(X[:, -1] - X[:, 0]), u)); b = unit(np.cross(unit(X[:, -1] - X[:, 0]), a)); w = ph[:, None] + t * curl[1] * length[:, None] / .1 * 6.28; amp = curl[0] * np.minimum(1, t * 2.2); X = X + a[:, None] * (np.cos(w) * amp)[:, :, None] + b[:, None] * (np.sin(w) * amp)[:, :, None]
    return X[:, ::sub] if not curl[0] else X[:, np.linspace(0, m, segs + 1).round().astype(int)]
def cards(sex, X, width, column, rng, spread=.35, roll=.35):
    """Ribbons across the strands, normals from the head outwards so that light flows over the whole shape."""
    h = head(sex); n, m = X.shape[:2]; t = unit(np.gradient(X, axis=1)); u = unit(X - (h['c'] + np.array([0, -.02, 0]))); neck = h['J']['neck_01'][0][1] + .02; flat = np.stack([X[..., 0], np.zeros((n, m)), X[..., 2] - h['c'][2]], -1); u = np.where(X[..., 1:2] < neck + .05, unit(flat * .7 + u * .3), u); side = unit(np.cross(t, u)); ang = (rng.random(n) - .5)[:, None, None] * 2 * roll; side = unit(side * np.cos(ang) + unit(np.cross(side, t)) * np.sin(ang)); s = np.linspace(0, 1, m); prof = (.75 + .35 * np.sin(np.pi * np.minimum(s * 1.2, 1)))[None, :, None] * width[:, None, None]
    V = np.stack([X - side * prof / 2, X + side * prof / 2], 2); nor = unit(u[:, :, None] + np.stack([-side, side], 2) * spread); U = np.zeros((n, m, 2, 2)); flip = rng.random(n) < .5; a = column * .25 + .01; b = a + .23; U[:, :, 0, 0] = np.where(flip, a, b)[:, None]; U[:, :, 1, 0] = np.where(flip, b, a)[:, None]; U[..., 1] = (.01 + .97 * s)[None, :, None]
    o = np.arange(n * m * 2).reshape(n, m, 2); q = np.stack([o[:, :-1, 0], o[:, :-1, 1], o[:, 1:, 1], o[:, 1:, 0]], -1).reshape(-1, 4); return V.reshape(-1, 3), nor.reshape(-1, 3), U.reshape(-1, 2), np.vstack([q[:, [0, 1, 2]], q[:, [0, 2, 3]]])
def clip(p, n, T, g):
    """Cuts triangles along g = 0, so that the hairline is a line and not a row of teeth."""
    P, N, out, cut_ = list(p), list(n), [], {}
    def mid(a, b):
        k = (min(a, b), max(a, b))
        if k not in cut_: t = g[k[0]] / (g[k[0]] - g[k[1]]); cut_[k] = len(P); P.append(p[k[0]] * (1 - t) + p[k[1]] * t); N.append(unit(n[k[0]] * (1 - t) + n[k[1]] * t))
        return cut_[k]
    for t in T:
        ring = []
        for a, b in zip(t, np.roll(t, -1)):
            if g[a] > 0: ring.append(a)
            if (g[a] > 0) != (g[b] > 0): ring.append(mid(a, b))
        out += [(ring[0], ring[i], ring[i + 1]) for i in range(1, len(ring) - 1)]
    P, N, out = np.array(P), np.array(N), np.array(out); used, inv = np.unique(out, return_inverse=True); return P[used], N[used], inv.reshape(-1, 3)
def shell(sex, thick, inside=0., keep=None):
    """Closed cap under the cards, and the whole hair far away."""
    h = head(sex); T = h['T']; v = h['v']; cen = v[T].mean(1); near = (cen[:, 1] > h['J']['neck_01'][0][1]) & (np.linalg.norm(cen - h['c'], axis=1) < .16); ear = (np.abs(cen[:, 0]) > .066) & (cen[:, 1] < h['eye'][1] + .016) & (np.abs(cen[:, 2] - h['J']['head'][0][2]) < .03); T = T[near & ~ear]; ids, inv = np.unique(T, return_inverse=True); p, n = v[ids], h['N'][ids]; p, n, T = clip(p, n, inv.reshape(-1, 3), hairline(sex, *p.T, h) - inside)
    k = thick(p, h) if callable(thick) else np.full(len(p), thick); up = np.clip(hairline(sex, *p.T, h) / .018, 0, 1); q = p + n * (k * up + .0006)[:, None]; uv = np.stack([.02 + .2 * ((np.arctan2(p[:, 0], p[:, 2] - h['c'][2]) * 3) % 1), np.clip(.25 + .5 * (1 - (p[:, 1] - p[:, 1].min()) / np.ptp(p[:, 1])), 0, 1)], 1); return q, n, uv, T
def save(sex, name, pieces, far, extras=None, targets=None):
    """pieces: list of (V, N, U, T, kind); far = coarse pieces for the lowest level."""
    def join(ps): o = 0; out = [[], [], [], [], []]; [(out[0].append(p[0]), out[1].append(p[1]), out[2].append(p[2]), out[4].append(np.full(len(p[0]), p[4])))for p in ps]; T = []; [T.append(p[3] + sum(len(q[0]) for q in ps[:i])) for i, p in enumerate(ps)]; return np.vstack(out[0]), np.vstack(out[1]), np.vstack(out[2]), np.vstack(T), np.concatenate(out[4])
    h = head(sex); V, N, U, T, K = join(pieces); V2, N2, U2, T2, K2 = join(far); n = len(V); mid = np.concatenate([p[3][: len(p[3])] + sum(len(q[0]) for q in pieces[:i]) for i, p in enumerate(pieces) if p[4] != 9 and (i % 2 == 0 or len(pieces) < 3)]); allv = np.vstack([V, V2]); W = np.zeros((len(allv), len(BONES))); J = h['J']; low = step(allv[:, 1], J['neck_01'][0][1] + .075, J['spine_03'][0][1] + .10); W[:, BONES.index('head')] = 1 - low; W[:, BONES.index('spine_03')] = low * .85; W[:, BONES.index('neck_01')] = low * .15
    p = dict(pos=allv, nor=np.vstack([N, N2]), uv=np.vstack([U, U2]), W=W, kind=np.concatenate([K, K2])); g = glb.Glb(); f = f'{sex[0]}-{name}'; lv = (np.arange(len(allv)), [T.ravel(), mid.ravel(), T2.ravel() + n])
    if len(T2) > 5000: lv = glb.levels({f: dict(pos=V, nor=N, uv=U, tri=T, targets=[3600, 1000, 300], nw=.4)})[f]; T, mid, T2 = [a.reshape(-1, 3) for a in lv[1]]
    glb.part(g, f, p, lv); g.extras = extras or {}; print(f, len(T), len(mid), len(T2), 'tris', g.save(glb.OUT + f + '.glb') // 1024, 'KB')

lerp = lambda a, b, t: a + (b - a) * t
def layer(sex, rng, count, length, width, column, comb, lift=.5, fall=.25, thick=.012, curl=(0, 0), segs=5, stiff=.55, where=None, inside=.003, clear=.016, roll=.35, part=None):
    p, n = roots(sex, count, rng, inside, where);
    if part is not None: m = np.abs(p[:, 0] - part) > .004; p, n = p[m], n[m]
    h = head(sex); F = lambda a: a(p, h) if callable(a) else np.full(len(p), float(a)); L = F(length) * (.82 + .36 * rng.random(len(p))); X = grow(sex, p, n, L, comb, F(lift), F(fall), F(thick) * (.55 + .6 * rng.random(len(p))), curl, segs, stiff, rng, clear); wide = F(width) * (.8 + .4 * rng.random(len(p)))
    if part is not None:                                # nothing hangs in front of the eyes and the mouth
        e = h['eye'][1]; face = (np.abs(X[..., 0]) < np.interp(X[..., 1], [e - .13, e - .03, e + .03, e + .06], [.060, .066, .060, .028]) + wide[:, None] * .35) & (X[..., 1] < e + .058) & (X[..., 1] > e - .16) & (X[..., 2] > h['c'][2] + .035); m = ~face.any(1); X, wide = X[m], wide[m]
    return (*cards(sex, X, wide, column, rng, roll=roll), 0)
def top(p, h): """1 on the crown, 0 below the temples"""; return step(p[:, 1], h['eye'][1] + .045, h['eye'][1] + .085)
def front(p, h): return step(p[:, 2], h['c'][2] + .02, h['c'][2] + .085)
V3 = lambda *a: np.array(a, float)
# combing fields: where hair lies at x, u = direction from the middle of the head
back = lambda x, u: V3(0, -.25, -1)[None] - 0 * u
def swept(side, fwd=.35): return lambda x, u: unit(np.stack([np.full(len(x), side * 1.) - 1.1 * u[:, 0], -.35 - .6 * np.abs(u[:, 0]) + .95 * step(u[:, 2], .35, .9), fwd * step(u[:, 2], -.2, .5) - .8 * step(u[:, 2], .1, -.6)], 1))
def crown(x, u): c = V3(.012, .115, -.045); r = unit(u - unit(c)[None]); return unit(r + V3(0, -.35, 0))
def parted(at=0., fwd=0.): return lambda x, u: unit(np.stack([np.sign(x[:, 0] - at) * (.9 - .5 * np.abs(u[:, 0])), -.55 - .8 * np.abs(u[:, 0]), -.55 + fwd * step(u[:, 2], .1, .8)], 1))
def gathered(q): return lambda x, u: unit(unit(q[None] - x) + .25 * u * 0)

def short(sex, rng, long=.055, side=1, sides=.018, fwd=.0, lift=1.15, curl=(0, 0), thick=.018, count=360):
    L = lambda p, h: lerp(sides, long, top(p, h)) * lerp(.75, 1.1, front(p, h)); th = lambda p, h: lerp(.004, thick, top(p, h)); comb = (lambda x, u: (lambda k: unit(swept(side, fwd)(x, u) * k + crown(x, u) * (1 - k)))(np.maximum(step(u[:, 1], .45, .75), step(u[:, 2], .45, .8))[:, None]))
    base = shell(sex, lambda p, h: lerp(.002, thick * .55, top(p, h)), .002); a = layer(sex, rng, count, L, .019, 0, comb, lift, .22, th, curl, 4); b = layer(sex, rng, count // 2, lambda p, h: L(p, h) * 1.1, .016, 1, comb, lift * 1.15, .15, lambda p, h: th(p, h) * 1.35, curl, 4); c = layer(sex, rng, count // 4, lambda p, h: L(p, h) * 1.2, .012, 2, comb, lift * 1.3, .1, lambda p, h: th(p, h) * 1.6, curl, 4)
    return [(*base, 1), a, b, c], [(*shell(sex, lambda p, h: lerp(.004, thick * 1.2, top(p, h))), 1)]
def long(sex, rng, length=.42, at=.012, wave=(0, 0), thick=.016, count=330, bangs=0):
    face = parted(at, bangs); chin = head(sex)['J']['head'][0][1] + .005      # below the chin hair goes behind the shoulders, only a few strands stay in front
    mid, eye = head(sex)['c'], head(sex)['eye'][1]
    def comb(x, u): k = step(x[:, 1], chin + .06, chin - .02)[:, None]; behind = np.stack([-22 * (x[:, 0] - np.clip(x[:, 0], -.068, .068)), np.full(len(x), -1.), -9 * np.clip(x[:, 2] - head(sex)['c'][2] + .085, 0, .25)], 1); near = (step(x[:, 2], mid[2] + .02, mid[2] + .065) * step(x[:, 1], eye + .085, eye + .055))[:, None]; aside = np.stack([np.sign(x[:, 0] - at) * 1.7, np.full(len(x), -.45), np.full(len(x), -.9)], 1); return unit((face(x, u) * (1 - near) + unit(aside) * near) * (1 - k) + unit(behind) * k)
    L = lambda p, h: length * lerp(.92, 1.05, top(p, h)) ; base = shell(sex, lambda p, h: .003, .001); w = dict(lift=.55, fall=.55, thick=thick, curl=wave, segs=7, stiff=.5, clear=.026, part=at)
    a = layer(sex, rng, count, L, .031, 0, comb, **w); a2 = layer(sex, rng, 80, L, .024, 0, comb, **{**w, 'where': lambda p, h: (np.abs(p[:, 0]) < .062) & (p[:, 2] > h['c'][2] + .045) & (p[:, 1] < h['eye'][1] + .092)}); b = layer(sex, rng, count // 2, lambda p, h: L(p, h) * 1.03, .027, 1, comb, **{**w, 'thick': thick * 1.35, 'clear': .032}); c = layer(sex, rng, count // 5, lambda p, h: L(p, h) * .95, .016, 2, comb, **{**w, 'thick': thick * 1.35, 'clear': .03, 'inside': .014}); far = layer(sex, rng, 60, L, .075, 0, comb, **{**w, 'segs': 4})
    return [(*base, 1), a, a2, b, c], [(*shell(sex, .014), 1), far]
def tube(path, radius, sides=6, turns=0.):
    """Closed tube along a path (n, 3): plaits and hair ties."""
    n = len(path); t = unit(np.gradient(path, axis=0)); u = unit(np.cross(t, V3(0, .2, 1)[None])); w = np.cross(t, u); a = np.linspace(0, 2 * np.pi, sides + 1)[None] + np.linspace(0, turns * 6.283, n)[:, None]; r = np.broadcast_to(radius, n)[:, None, None]
    N = np.cos(a)[..., None] * u[:, None] + np.sin(a)[..., None] * w[:, None]; V = path[:, None] + N * r; U = np.stack([np.broadcast_to(.03 + np.linspace(0, .16, sides + 1), (n, sides + 1)), np.broadcast_to(np.linspace(.25, .95, n)[:, None], (n, sides + 1))], -1); o = np.arange(n * (sides + 1)).reshape(n, sides + 1); q = np.stack([o[:-1, :-1], o[:-1, 1:], o[1:, 1:], o[1:, :-1]], -1).reshape(-1, 4); return V.reshape(-1, 3), N.reshape(-1, 3), U.reshape(-1, 2), np.vstack([q[:, [0, 1, 2]], q[:, [0, 2, 3]]])
def combed(sex, rng, q, count=230, loose=.0):
    """Hair combed back flat to the point q."""
    h = head(sex); p, n = roots(sex, count, rng); d = np.linalg.norm(q - p, axis=1); L = np.maximum(d * 1.12, .02)
    def comb(x, u): v = q[None] - x; v = unit(v); return unit(v + u * .10)
    X = grow(sex, p, n, L, comb, np.full(len(p), .16), np.zeros(len(p)), np.full(len(p), .007) + loose * rng.random(len(p)), segs=4, stiff=.25, rng=rng, clear=.004); k = np.linspace(0, 1, X.shape[1])[None, :, None] ** 3; X = X * (1 - k) + (q[None, None] + (X - q) * .18) * k
    return (*cards(sex, X, .030 * (.8 + .4 * rng.random(len(p))), 0, rng, roll=.2), 0), (*shell(sex, lambda p, h: .0035 + .004 * top(p, h), .001), 1)
def tail(sex, rng, q, length, count=70, wide=.020, wave=(0, 0), sway=.05):
    """A bundle that hangs from q."""
    m = 7; t = np.linspace(0, 1, m); a = rng.random(count) * 6.283; r = np.sqrt(rng.random(count)); L = length * (.72 + .32 * rng.random(count)); fat = (np.interp(t, [0, .12, .5, 1], [.45, 1, 1.15, .55]) * wide)[None] * r[:, None]
    X = np.stack([q[0] + np.cos(a)[:, None] * fat, q[1] + .012 * np.sin(np.minimum(t * 6, 3.14))[None] - (t[None] ** 1.12) * L[:, None], q[2] - sway * np.sin(np.minimum(t * 2.6, 1.571))[None] + np.sin(a)[:, None] * fat * .8 + .030 * np.maximum(t - .55, 0)[None]], -1)
    if wave[0]: X[..., 0] += wave[0] * np.sin(t * wave[1] * 6.28 + a[:, None])
    return (*cards(sex, X, np.full(count, .024), 0, rng, roll=.8), 0)
def knot(sex): h = head(sex); return V3(0, h['eye'][1] + .030, h['c'][2] - .118)
def ponytail(sex, rng):
    q = knot(sex) + V3(0, .035, .002); a, b = combed(sex, rng, q); ring = tube(np.stack([np.cos(np.linspace(0, 6.283, 13)) * .013, np.sin(np.linspace(0, 6.283, 13)) * .013, np.zeros(13)], 1) + q - V3(0, 0, .010), .005, 5); t = tail(sex, rng, q - V3(0, 0, .012), .30, wave=(.004, .8)); coarse = tube(np.stack([np.zeros(6), np.linspace(0, -.27, 6), np.array([0, -.045, -.05, -.05, -.045, -.035])], 1) + q, np.array([.012, .022, .023, .022, .018, .008]), 5)
    return [b, a, (*ring, 1), t], [b, (*coarse, 1)]
def plait(sex, rng):
    q = knot(sex) - V3(0, .050, -.012); a, b = combed(sex, rng, q); n = 46; t = np.linspace(0, 1, n); L = .40; back = V3(0, 0, 0) + np.stack([np.zeros(n), -t * L, -.022 * np.sin(np.minimum(t * 5, 1.571)) - .030 * step(t, .10, .5)], 1); w = np.interp(t, [0, .1, .8, 1], [.55, 1, .8, .5]); strands = []
    for k in range(3): ph = t * 9.5 * np.pi + k * 2.094; strands.append((*tube(q + back + np.stack([np.sin(ph) * .0125 * w, np.zeros(n), np.sin(ph * 2) * .0060 * w], 1), .0088 * w, 6), 1))
    end = tail(sex, rng, q + back[-1], .055, 14, .008, sway=0.); coarse = tube((q + back)[::9], .016 * w[::9], 5); return [b, a, *strands, end], [b, (*coarse, 1)]
def bun(sex, rng, low=0.):
    q = knot(sex) + V3(0, .030 - low, .004); a, b = combed(sex, rng, q); t = np.linspace(0, 1, 60); c = q - V3(0, 0, .020); coil = lambda k: c + np.stack([np.cos(t * 6.283 * 2.2 + k) * (.024 - .010 * t), np.sin(t * 6.283 * 2.2 + k) * (.024 - .010 * t), -.016 * t + .006], 1); return [b, a, (*tube(coil(0), .0125, 6), 1), (*tube(coil(3.14), .0125, 6), 1)], [b, (*tube(c + V3(0, 0, .02) - V3(0, 0, 1) * np.linspace(0, .042, 5)[:, None], np.array([.02, .034, .036, .028, .006]), 6), 1)]
def cover(sex, inside, thick, smooth=0, ripple=None, kind=0):
    """Cloth over the head from the body's own surface: the part where inside() is positive, lifted off and smoothed."""
    h = head(sex); v = h['v']; T = h['T']; g = inside(v, h); near = (g[T] > 0).any(1); ids, inv = np.unique(T[near], return_inverse=True); p, n, F = clip(v[ids], h['N'][ids], inv.reshape(-1, 3), g[ids])
    for _ in range(1): E = np.sort(np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1); u, k = np.unique(E, axis=0, return_inverse=True); k = k.ravel() + len(p); m = len(F); a, b, c = k[:m], k[m:2 * m], k[2 * m:]; p = np.vstack([p, p[u].mean(1)]); F = np.vstack([np.stack(x, 1) for x in ((F[:, 0], a, c), (a, F[:, 1], b), (c, b, F[:, 2]), (a, b, c))])
    import scipy.sparse as sp
    E = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); A = sp.csr_matrix((np.ones(len(E) * 2), (np.append(E[:, 0], E[:, 1]), np.append(E[:, 1], E[:, 0]))), (len(p), len(p))); A.data[:] = 1; A = sp.diags(1 / np.asarray(A.sum(1)).ravel()) @ A; n = parts.tri_normals(p, F); q = p + n * thick(p, h)[:, None]; tree, skin = h['tree'], h['v'][h['top']]; sn = h['N'][h['top']]
    for i in range(smooth):
        q = q + .6 * (A @ q - q); d, j = tree.query(q); out = ((q - skin[j]) * sn[j]).sum(1); need = np.maximum(.006 - out, 0) * (d < .05); q = q + sn[j] * need[:, None]
    if ripple is not None: m = parts.tri_normals(q, F); q = q + m * ripple(q, h)[:, None]
    return q, parts.tri_normals(q, F), np.stack([np.arctan2(q[:, 0], q[:, 2] - h['c'][2]) / 6.283 + .5, np.clip((q[:, 1] - q[:, 1].min()) / np.ptp(q[:, 1]), 0, 1)], 1), F, kind
def turban(sex, rng):
    def inside(v, h): e = h['eye'][1]; z = v[:, 2] - h['c'][2]; line = e + np.interp(z, [-.11, -.05, .0, .06, .10], [-.055, -.045, -.012, .042, .062]) - .010 * np.clip(np.abs(v[:, 0]) / .07, 0, 1); return v[:, 1] - line
    def thick(p, h): y = (p[:, 1] - h['eye'][1]); s = np.clip(inside(p, h) / .07, 0, 1); return .008 + .034 * np.sin(np.pi * np.clip(s * .62 + .05, 0, 1)) + .010 * np.clip(-(p[:, 2] - h['c'][2]) / .1, 0, 1) * s
    def ripple(q, h): x, y = q[:, 0], q[:, 1] - h['eye'][1]; a = np.arctan2(np.abs(x), q[:, 2] - h['c'][2] + .02); w = (y - .045 - .055 * np.cos(a)) / .0135; return .0030 * np.abs(np.sin(w * np.pi / 2)) ** .7 * step(y, -.06, .0) * (1 - .8 * step(y, .115, .135))
    return [cover(sex, inside, thick, 6, ripple)], [cover(sex, inside, thick, 6)]
def hijab(sex, rng):
    def inside(v, h):
        e = h['eye'][1]; J = h['J']; x, y, z = v[:, 0], v[:, 1] - e, v[:, 2] - h['c'][2]; oval = 1 - np.sqrt((x / .063) ** 2 + ((y + .010) / np.where(y > -.01, .066, .108)) ** 2); face = np.where(z > .0, oval, -1); low = v[:, 1] - (J['neck_01'][0][1] - .085 + .050 * np.clip(np.abs(x) / .15, 0, 1) ** 2); side = .150 - np.abs(x); return np.minimum(np.minimum(-face * .06, low), side)
    def thick(p, h): return .015 + .020 * step(p[:, 1], h['eye'][1] - .05, h['J']['neck_01'][0][1])
    def ripple(q, h): y = q[:, 1] - h['eye'][1]; low = step(-y, .07, .16); a = np.arctan2(q[:, 0], q[:, 2] - h['c'][2] + .05); return low * .0042 * np.sin(a * 7 + y * 42) + .0012 * np.sin(y * 150 + a * 3) * (1 - low)
    return [cover(sex, inside, thick, 70, ripple)], [cover(sex, inside, thick, 50)]
STYLES = {
    'side': lambda s, r: short(s, r), 'messy': lambda s, r: short(s, r, long=.072, sides=.028, fwd=.45, lift=1.35, thick=.026, curl=(.003, .6)), 'curls': lambda s, r: short(s, r, long=.07, sides=.030, lift=1.5, thick=.030, curl=(.0085, 3.2), count=430),
    'crop': lambda s, r: short(s, r, long=.030, sides=.007, thick=.010, lift=1.3), 'afro': lambda s, r: short(s, r, long=.085, sides=.060, lift=1.9, thick=.052, curl=(.010, 3.4), count=460), 'bob': lambda s, r: long(s, r, .185, .015, thick=.015),
    'ponytail': ponytail, 'plait': plait, 'bun': bun, 'turban': turban, 'hijab': hijab,
    'long': lambda s, r: long(s, r), 'wavy': lambda s, r: long(s, r, .45, -.02, (.012, .5), .021)}
PARTS = {'long': .012, 'wavy': -.02, 'bob': .015}                     # where the parting runs, x in metres
if __name__ == '__main__':
    names = sys.argv[1:] or ['atlas', *STYLES]
    for n in names:
        if n == 'atlas': atlas(); continue
        for sex in ('male', 'female')[{'turban': slice(0, 1), 'crop': slice(0, 1), 'hijab': slice(1, 2), 'plait': slice(1, 2), 'bob': slice(1, 2)}.get(n, slice(0, 2))]: pieces, far = STYLES[n](sex, np.random.default_rng(sum(map(ord, n)))); h = head(sex); save(sex, 'hair-' + n, pieces, far, {'part': [PARTS[n], round(float(h['c'][2] - .01), 4), round(float(h['eye'][1] + .05), 4), 1]} if n in PARTS else None)
