"""Cuts clothes from MakeHuman's helper surfaces, gives them ease and hands them to drape.py. Output: E:/mitgame/tmp/people/cut/<name>.npz
Every garment vertex stays a linear mix of base-mesh vertices (matrix S), so skin weights and body builds carry over without fitting."""
import sys, os, numpy as np, scipy.sparse as sp
import mh
OUT = os.environ.get('PEOPLE_TMP', 'E:/mitgame/tmp/people') + '/cut/'
AVG = {'male': dict(muscle=.52, weight=.46, height=.52, proportions=.62), 'female': dict(muscle=.44, weight=.44, height=.55, proportions=.62, cup=.46)}
BUILDS = {'heavy': dict(weight=.84, muscle=.42), 'slim': dict(weight=.12, muscle=.34), 'strong': dict(weight=.56, muscle=.86)}

def body(sex, build=None):
    p = dict(AVG[sex]); p.update(BUILDS.get(build, {})); return mh.metres(mh.shape(sex, **p))

def quads(group): return np.array([q for q, _ in mh.base()[2][group]])

def subdivide(S, F, n, tags):
    """Catmull-Clark on the matrix S (rows = vertices as mixes of base vertices). tags: per-face arrays."""
    for _ in range(n):
        nv = S.shape[0]; nf = len(F)
        E = np.stack([F, np.roll(F, -1, 1)], 2).reshape(-1, 2); key = np.sort(E, 1); u, inv, cnt = np.unique(key, axis=0, return_inverse=True, return_counts=True); inv = inv.ravel(); ne = len(u)
        fi = np.repeat(np.arange(nf), 4)
        A = sp.csr_matrix((np.full(nf * 4, .25), (fi, F.ravel())), (nf, nv))                                       # face points
        mid = sp.csr_matrix((np.full(ne * 2, .5), (np.repeat(np.arange(ne), 2), u.ravel())), (ne, nv))
        ef = sp.csr_matrix((np.ones(nf * 4), (inv, fi)), (ne, nf)); inner = cnt == 2; D = sp.diags(inner * .5) ; B = sp.diags((~inner).astype(float))
        edge = D @ mid + sp.diags(inner * .25) @ ef @ A + B @ mid
        vf = sp.csr_matrix((np.ones(nf * 4), (F.ravel(), fi)), (nv, nf)); k = np.maximum(np.asarray(vf.sum(1)).ravel(), 1)
        ve = sp.csr_matrix((np.ones(ne * 2), (u.ravel(), np.repeat(np.arange(ne), 2))), (nv, ne)); rim = np.zeros(nv, bool); rim[u[~inner].ravel()] = True
        I = sp.identity(nv, format='csr'); smooth = sp.diags(1 / k) @ (sp.diags(1 / k) @ vf @ A + 2 * sp.diags(1 / k) @ ve @ mid + sp.diags(k - 3) @ I)
        verim = ve @ sp.diags((~inner).astype(float)); hem = .5 * I + .25 * verim @ mid
        vert = sp.diags((~rim).astype(float)) @ smooth + sp.diags(rim.astype(float)) @ hem
        S = sp.vstack([vert, edge, A]) @ S
        e = nv + inv.reshape(nf, 4); c = nv + ne + np.arange(nf)
        F = np.concatenate([np.stack([F[:, i], e[:, i], c, e[:, i - 1]], 1) for i in range(4)]); tags = [np.tile(t, 4) for t in tags]
    return S.tocsr(), F, tags

class Cage:
    """A quad mesh whose vertices are mixes of base vertices, plus free offsets added on top."""
    def __init__(s, sex, F):
        s.sex = sex; s.v0 = body(sex); used, F = np.unique(F, return_inverse=True); s.F = F.reshape(-1, 4)
        s.S = sp.csr_matrix((np.ones(len(used)), (np.arange(len(used)), used)), (len(used), len(s.v0))); s.D = np.zeros((len(used), 3)); s.panel = np.zeros(len(s.F), int)
    @property
    def v(s): return s.S @ s.v0 + s.D
    @v.setter
    def v(s, p): s.D = p - s.S @ s.v0
    def keep(s, faces):
        used, F = np.unique(s.F[faces], return_inverse=True); s.F = F.reshape(-1, 4); s.S = s.S[used]; s.D = s.D[used]; s.panel = s.panel[faces]
    def rims(s):
        """Open edges as ordered loops of vertex indices."""
        E = np.stack([s.F, np.roll(s.F, -1, 1)], 2).reshape(-1, 2); have = {tuple(e) for e in E}; nxt = {b: a for a, b in have if (b, a) not in have}; loops = []
        while nxt:
            a = next(iter(nxt)); l = [a]
            while nxt.get(l[-1]) not in (None, a): l.append(nxt[l[-1]])
            for i in l: nxt.pop(i, None)
            loops.append(np.array(l))
        return loops
    def extrude(s, loop, rows):
        """Adds rings below a rim. rows: list of functions(points of the rim) -> points."""
        p = s.v[loop]; n = len(loop); last = loop
        for f in rows:
            q = f(p); base = s.S.shape[0]; s.S = sp.vstack([s.S, s.S[loop]]).tocsr(); s.D = np.vstack([s.D, q - s.S[loop] @ s.v0]); new = np.arange(base, base + n)
            s.F = np.vstack([s.F, np.stack([last, np.roll(last, -1), np.roll(new, -1), new], 1)]); s.panel = np.append(s.panel, np.zeros(n, int)); last = new
        return last

def limbs(sex, S=None):
    """Shares of arm and leg per base vertex, joints."""
    w, names = mh.weights(); ix = lambda *p: [i for i, n in enumerate(names) if n.startswith(p)]
    J = {k: a for k, (a, b) in mh.joints(body(sex)).items()}
    return w[:, ix('upperarm', 'lowerarm', 'hand', 'thumb', 'index', 'middle', 'ring', 'pinky')].sum(1), w[:, ix('thigh', 'calf', 'foot', 'ball')].sum(1), J

def arm_free(S, v): return (S @ limbs('male')[0] < .3).astype(float)

def along(p, a, b): d = b - a; return ((p - a) @ d) / (d @ d)

def arm_t(v, J):
    """0 at the shoulder, 1 at the elbow, 2 at the wrist; side +1 left (x > 0)."""
    side = np.where(v[:, 0] > 0, 'l', 'r'); t = np.zeros(len(v))
    for s in 'lr':
        m = side == s; a, b, c = J['upperarm_' + s], J['lowerarm_' + s], J['hand_' + s]; u, w = along(v[m], a, b), along(v[m], b, c); t[m] = np.where(u < 1, np.minimum(u, 1), 1 + np.maximum(w, 0))
    return t

def limb_axis(v, J, names):
    """Nearest point on a joint chain and its direction."""
    best = np.full(len(v), 1e9); q = v.copy(); d = np.zeros_like(v)
    for a, b in zip(names, names[1:]):
        A, B = J[a], J[b]; t = np.clip(along(v, A, B), -.6 if a == names[0] else 0, 1.4 if b == names[-1] else 1)[:, None]; p = A + (B - A) * t; r = np.linalg.norm(v - p, axis=1); m = r < best
        best[m] = r[m]; q[m] = p[m]; d[m] = (B - A) / np.linalg.norm(B - A)
    return q, d

def flatten_rim(c, loop, point, normal):
    v = c.v; n = normal / np.linalg.norm(normal); v[loop] -= np.outer((v[loop] - point) @ n, n); c.v = v

def smooth_step(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)

def round_rim(c, r):
    """A neckline without corners: its radius becomes a smooth function of the angle."""
    p = c.v[r]; m = p.mean(0); u, w, vt = np.linalg.svd(p - m); x, y = (p - m) @ vt[0], (p - m) @ vt[1]; a = np.arctan2(y, x); d = np.hypot(x, y); A = np.stack([np.ones_like(a), np.cos(a), np.sin(a), np.cos(2 * a), np.sin(2 * a)], 1); k = np.linalg.lstsq(A, d, rcond=None)[0]; o = np.argsort(a); even = np.empty(len(a)); even[o] = np.linspace(a.min(), a.min() + 2 * np.pi, len(a), endpoint=False); a = a * .35 + even * .65
    A = np.stack([np.ones_like(a), np.cos(a), np.sin(a), np.cos(2 * a), np.sin(2 * a)], 1); d = A @ k; c.v[r] = m + (np.cos(a) * d)[:, None] * vt[0] + (np.sin(a) * d)[:, None] * vt[1]
def over_trousers(sex, b):
    """Collision body for tops: hips thicker by the cloth of the trousers, so that hems hang outside."""
    q = quads('helper-tights'); y0 = mh.joints(body(sex))['pelvis'][0][1]; k = 1 - smooth_step(y0 + .07, y0 + .17, b[:, 1]); b = b + vertex_normals(b, q) * (.017 * k)[:, None]
    # cloth spans the hollows of the back and between the legs: they are filled, never cut
    E = np.stack([q, np.roll(q, -1, 1)], 2).reshape(-1, 2); n = len(b); A = sp.csr_matrix((np.ones(len(E) * 2), (np.append(E[:, 0], E[:, 1]), np.append(E[:, 1], E[:, 0]))), (n, n)); d = np.asarray(A.sum(1)).ravel(); A = sp.diags(1 / np.maximum(d, 1)) @ A; arm = limbs(sex)[0]; w = smooth_step(y0 - .22, y0 - .12, b[:, 1]) * (1 - smooth_step(y0 + .42, y0 + .50, b[:, 1])) * (arm < .05) * (d > 0)
    for _ in range(40): N = vertex_normals(b, q); out = ((A @ b - b) * N).sum(1); b = b + N * (np.maximum(out, 0) * w * .7)[:, None]
    return b

def collar(c, loop, style, n):
    """Collars and hoods: rings that grow out of the neckline. They are pinned in the simulation. Heights go along n (up), widths away from the neck."""
    p = c.v[loop]; mid = p.mean(0); n = n / np.linalg.norm(n); out = p - mid; out -= np.outer(out @ n, n); out /= np.linalg.norm(out, axis=1, keepdims=True); a = np.abs(np.arctan2(p[:, 0], p[:, 2] - mid[2])); open_ = smooth_step(.05, .42, a); tip = np.exp(-((a - .46) / .16) ** 2); rear = .5 - .5 * np.cos(a)
    side = np.sign(p[:, 0]) * (a < .8); point = np.exp(-((a - .33) / .26) ** 2)          # the leaf ends beside the front in two points
    rows = {'shirt': [(.018 * open_, -.003), (.033 * open_, .000), (.036 * open_, .006, -.55 * p[:, 0] * point), (.020 * open_ - .006 * point, .015 + .006 * point, -.004 * side * point), (-.004 * open_ - .014 * point, .021 + .022 * point, .020 * side * point)],
            'band': [(.014, -.001), (.028 * (.55 + .45 * open_), .000)],
            'hood': [(.018, .008), (.032 + .012 * rear, .018 + .030 * rear), (.026 + .004 * rear, .030 + .080 * rear), (.002 - .050 * rear, .034 + .105 * rear), (-.014 - .110 * rear, .024 + .085 * rear), (-.010 - .100 * rear, .012 + .045 * rear)]}[style]
    was = c.S.shape[0]; had = len(c.F); X = np.array([1., 0, 0]); c.extrude(loop, [lambda q, r=r: q + np.outer(np.broadcast_to(r[0], len(q)), n) + out * np.broadcast_to(r[1], len(q))[:, None] + np.outer(np.broadcast_to(r[2] if len(r) > 2 else 0., len(q)), X) for r in rows]); c.pin = np.zeros(c.S.shape[0]); c.pin[was:] = 1; c.pin[loop] = 1
    if style == 'shirt': k = len(loop); mid = a.argmin(); gone = [had + k * r + j for r in (3, 4) for j in (mid, (mid - 1) % k)]; ok = np.ones(len(c.F), bool); ok[gone] = 0; c.pin = c.pin[np.unique(c.F[ok])]; c.keep(ok)

def top(sex, hem, sleeve, ease=.10, sleeve_ease=.28, neck=.02, flare=0., slit=0, step=.028, style=None):
    """Upper garment. hem: height of the lower edge in m; sleeve: 0.55 short, 1.9 full; neck: how far below the neck joint the collar line sits."""
    arm, leg, J = limbs(sex); c = Cage(sex, quads('helper-tights')); v = c.v; a, l = c.S @ arm, c.S @ leg
    at = arm_t(v, J) * (a > .5); cut_y = max(hem, J['pelvis'][1] - .045); f = c.F; nk = J['neck_01']
    neck_n = np.array([0, 1, .62]) if sex == 'male' else np.array([0, 1, .66])       # the collar line falls to the front
    neck_p = nk + np.array([0, -neck + .012, .0]); over = (v - neck_p) @ (neck_n / np.linalg.norm(neck_n))
    ok = (at[f].mean(1) < sleeve + .02) & (v[f, 1].mean(1) > cut_y) & (over[f].mean(1) < 0); c.keep(ok); v = c.v; a = c.S @ arm; at = arm_t(v, J) * (a > .5)
    rims = c.rims(); rims.sort(key=lambda r: -len(r)); kind = {}
    for r in rims:
        m = v[r].mean(0)
        if m[1] > nk[1] - .12 and abs(m[0]) < .04: kind['neck'] = r; flatten_rim(c, r, neck_p, neck_n)
        elif abs(m[0]) < .04: kind['hem'] = r; flatten_rim(c, r, np.array([0, cut_y, 0]), np.array([0, 1., 0]))
        else:
            s = 'l' if m[0] > 0 else 'r'; A, B, H = J['upperarm_' + s], J['lowerarm_' + s], J['hand_' + s]; P, d = (A + (B - A) * sleeve, B - A) if sleeve < 1 else (B + (H - B) * (sleeve - 1), H - B); kind['cuff_' + s] = r; flatten_rim(c, r, P, d)
    round_rim(c, kind['neck'])
    # ease: torso wider around its own axis, sleeves around the arm
    v = c.v; w = smooth_step(.25, .8, a); axis = np.array([0, 0, J['spine_02'][2]]); up = smooth_step(nk[1] + .02, nk[1] - .34, v[:, 1]); q = v.copy(); r = v - axis; r[:, 1] = 0; rl = np.linalg.norm(r, axis=1, keepdims=True)
    e = (ease * rl + .008) * (up * (1 - w))[:, None]; e *= 1 + .45 * smooth_step(J['spine_03'][1], J['pelvis'][1], v[:, 1])[:, None]; q += r / np.maximum(rl, 1e-6) * e
    for s in 'lr':
        m = (v[:, 0] > 0) == (s == 'l'); p, d = limb_axis(v[m], J, ['upperarm_' + s, 'lowerarm_' + s, 'hand_' + s]); o = v[m] - p; o -= (o * d).sum(1, keepdims=True) * d; q[m] += (o * sleeve_ease + .006 * o / np.maximum(np.linalg.norm(o, axis=1, keepdims=True), 1e-6)) * w[m][:, None]
    n = vertex_normals(q, c.F); q += n * .004; c.v = q
    if hem < cut_y - .01:
        k = max(1, round((cut_y - hem) / step)); mid = c.v[kind['hem']].mean(0)
        def row(i):
            t = i / k
            def f(p):
                o = p - mid; o[:, 1] = 0; ang = np.arctan2(o[:, 0], o[:, 2]); hullr = np.array([(o @ np.array([np.sin(b), 0, np.cos(b)])).max() for b in ang]); rad = np.linalg.norm(o, axis=1); rad = rad + (np.minimum(hullr, rad * 1.25) - rad) * min(1, t * 2.5); rad *= 1 + flare * t
                return np.stack([mid[0] + np.sin(ang) * rad, np.full(len(p), cut_y + (hem - cut_y) * t), mid[2] + np.cos(ang) * rad], 1)
            return f
        c.extrude(kind['hem'], [row(i + 1) for i in range(k)])
    if style: collar(c, kind['neck'], style, neck_n)
    # panels: 0 front, 1 back, 2 and 3 left sleeve, 4 and 5 right sleeve
    ctr = c.v[c.F].mean(1); fn = np.cross(c.v[c.F[:, 2]] - c.v[c.F[:, 0]], c.v[c.F[:, 3]] - c.v[c.F[:, 1]]); arm2 = np.zeros(len(c.F)); a2 = c.S @ arm; arm2 = a2[c.F].mean(1)
    back = ctr[:, 2] <= np.interp(ctr[:, 1], [J['spine_01'][1], J['spine_03'][1], nk[1] + .02], [J['pelvis'][2] - .012, J['spine_03'][2] + .012, nk[2] + .012])
    for s in 'lr':
        m = (arm2 > .55) & ((ctr[:, 0] > 0) == (s == 'l')); p, _ = limb_axis(ctr[m], J, ['upperarm_' + s, 'lowerarm_' + s, 'hand_' + s]); back[m] = ctr[m, 2] < p[:, 2]
    back = back.astype(int); c.panel = np.where(arm2 > .55, np.where(ctr[:, 0] > 0, 2, 4) + back, back); c.J = J; c.slit = slit; return c

def bottom(sex, ankle, waist=.03, ease=.10, knee=.16, hemwide=.30, extra=.02, edge=.052):
    """Trousers. ankle: height of the lower edge in m; ease at the hip, at the knee and at the hem as a share of the radius; extra length for folds."""
    arm, leg, J = limbs(sex); c = Cage(sex, quads('helper-tights')); v = c.v; a = c.S @ arm; f = c.F; top_y = J['spine_01'][1] + waist - .02; low = max(ankle, .105)
    ok = (a[f].mean(1) < .3) & (v[f, 1].mean(1) < top_y) & (v[f, 1].mean(1) > low); c.keep(ok); v = c.v; ends = []
    for r in c.rims():
        m = v[r].mean(0); mid = abs(m[0]) < .03; flatten_rim(c, r, np.array([0, top_y if mid else low, 0]), np.array([0, 1., .12 if mid else 0])); ends += [] if mid else [r]
    v = c.v; q = v.copy(); hipy, kney = J['thigh_l'][1], J['calf_l'][1]; crotch = hipy - .10
    leg_share = smooth_step(crotch + .10, crotch - .10, v[:, 1]); axis = np.array([0, 0, J['pelvis'][2] - .01]); r = v - axis; r[:, 1] = 0; hip = smooth_step(top_y, top_y - .12, v[:, 1]); q += r * (ease * hip * (1 - leg_share))[:, None]
    e = np.interp(-v[:, 1], [-crotch, -kney, -low], [ease * 1.1, knee, hemwide]) if low < kney else np.interp(-v[:, 1], [-crotch, -low], [ease * 1.1, hemwide])
    for s in 'lr':
        m = (v[:, 0] > 0) == (s == 'l'); p, d = limb_axis(v[m], J, ['thigh_' + s, 'calf_' + s, 'foot_' + s]); o = v[m] - p; o -= (o * d).sum(1, keepdims=True) * d; rad = np.linalg.norm(o, axis=1, keepdims=True); want = o * (1 + e[m])[:, None]
        # a straight leg does not follow the calf: never narrower than a line from knee to hem
        line = np.interp(-v[m][:, 1], [-kney, -low], [.066 * (1 + knee), edge * (1 + hemwide)])[:, None] if hemwide > .12 else 0; under = smooth_step(kney + .02, kney - .06, v[m][:, 1])[:, None]
        want = want * (1 - under) + under * o / np.maximum(rad, 1e-6) * np.maximum(np.linalg.norm(want, axis=1, keepdims=True), line); q[m] += (want - o) * leg_share[m][:, None]
    q += vertex_normals(q, c.F) * .003; below = np.clip((kney + .12 - q[:, 1]) / (kney + .12 - ankle), 0, 1); c.v = q
    if ankle < low - .01:
        k = max(1, round((low - ankle) / .028))
        for r in ends: c.extrude(r, [lambda p, t=(i + 1) / k: (p - p.mean(0)) * np.array([1 + .06 * t, 1, 1 + .09 * t]) + p.mean(0) + np.array([0, (ankle - low) * t, .012 * t]) for i in range(k)])
    below = np.clip((kney + .12 - c.v[:, 1]) / (kney + .12 - ankle), 0, 1); c.stretch = extra * below   # used as longer rest length
    ctr = c.v[c.F].mean(1); fn = np.cross(c.v[c.F[:, 2]] - c.v[c.F[:, 0]], c.v[c.F[:, 3]] - c.v[c.F[:, 1]]); az = np.interp(-ctr[:, 1], [-J['pelvis'][1], -J['calf_l'][1], -J['foot_l'][1]], [J['pelvis'][2] - .008, J['calf_l'][2] - .012, J['foot_l'][2] - .004]); c.panel = np.where(ctr[:, 2] > az, 0, 1) + np.where(ctr[:, 0] > 0, 0, 2); c.J = J; return c

def vertex_normals(v, F):
    n = np.zeros_like(v); fn = np.cross(v[F[:, 2]] - v[F[:, 0]], v[F[:, 3]] - v[F[:, 1]])
    for i in range(F.shape[1]): np.add.at(n, F[:, i], fn)
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)

def tidy(panel, F):
    """Every panel becomes one connected piece: strays join the neighbour they touch most."""
    from scipy.sparse.csgraph import connected_components
    panel = panel.copy(); n = len(F); E = np.sort(np.stack([F, np.roll(F, -1, 1)], 2).reshape(-1, 2), 1); _, inv = np.unique(E, axis=0, return_inverse=True); fi = np.repeat(np.arange(n), 4)
    B = sp.csr_matrix((np.ones(len(fi)), (fi, inv.ravel())), (n, inv.max() + 1)); A = (B @ B.T).tocoo(); m = A.row != A.col; a, b = A.row[m], A.col[m]
    for _ in range(12):
        same = panel[a] == panel[b]; k, lab = connected_components(sp.csr_matrix((np.ones(same.sum()), (a[same], b[same])), (n, n)), directed=False); size = np.bincount(lab); big = {p: max(np.unique(lab[panel == p]), key=lambda l: size[l]) for p in np.unique(panel)}; done = True
        for l in np.argsort(size):
            i = np.nonzero(lab == l)[0]; p = panel[i[0]]
            if big[p] == l: continue
            near = b[np.isin(a, i)]; near = near[lab[near] != l]
            if len(near): panel[i] = np.bincount(panel[near]).argmax(); done = False
        if done: break
    nb = sp.csr_matrix((np.ones(len(a)), (a, b)), (n, n))
    for _ in range(3):
        votes = np.stack([nb @ (panel == p) for p in range(panel.max() + 1)], 1); w = votes.argmax(1); flip = (votes.max(1) >= 3) & (w != panel); panel[flip] = w[flip]
    return panel

# name: (cage, subdivisions, cloth settings)
def H(sex, key): return limbs(sex)[2][key][1]
GARMENTS = {
    'm-tee': (lambda: top('male', H('male', 'pelvis') - .11, .62, ease=.12, sleeve_ease=.20, neck=.018), 2, dict(bend=.8, mass=.2, friction=.8)),
    'f-tee': (lambda: top('female', H('female', 'pelvis') - .07, .76, ease=.10, sleeve_ease=.15, neck=.004), 2, dict(bend=.8, mass=.2, friction=.8)),
    'm-shirt': (lambda: top('male', H('male', 'pelvis') - .14, .74, ease=.15, sleeve_ease=.30, neck=.010, style='shirt'), 2, dict(bend=1.2, mass=.18, friction=.8)),
    'f-shirt': (lambda: top('female', H('female', 'pelvis') - .10, .84, ease=.13, sleeve_ease=.22, neck=.002, style='shirt'), 2, dict(bend=1.2, mass=.18, friction=.8)),
    'm-kurta': (lambda: top('male', H('male', 'pelvis') - .40, 1.84, ease=.16, sleeve_ease=.38, neck=.004, flare=.10, style='band'), 2, dict(bend=.9, mass=.2, friction=.8)),
    'f-kurti': (lambda: top('female', H('female', 'pelvis') - .38, 1.42, ease=.11, sleeve_ease=.24, neck=.014, flare=.18), 2, dict(bend=.7, mass=.2, friction=.8)),
    'm-hoodie': (lambda: top('male', H('male', 'pelvis') - .09, 1.90, ease=.22, sleeve_ease=.46, neck=.000, style='hood'), 2, dict(bend=2.4, mass=.35, stiff=20, friction=.8)),
    'f-hoodie': (lambda: top('female', H('female', 'pelvis') - .06, 1.90, ease=.20, sleeve_ease=.44, neck=-.004, style='hood'), 2, dict(bend=2.4, mass=.35, stiff=20, friction=.8)),
    'm-slim': (lambda: bottom('male', .055, ease=.045, knee=.06, hemwide=.121, extra=.05, edge=.046), 2, dict(bend=2.2, mass=.42, stiff=28)),
    'f-slim': (lambda: bottom('female', .055, ease=.03, knee=.04, hemwide=.121, extra=.04, edge=.041), 2, dict(bend=2.2, mass=.42, stiff=28)),
    'm-joggers': (lambda: bottom('male', .085, ease=.12, knee=.24, hemwide=.121, extra=.09, edge=.044), 2, dict(bend=1., mass=.25)),
    'f-joggers': (lambda: bottom('female', .085, ease=.10, knee=.22, hemwide=.121, extra=.08, edge=.040), 2, dict(bend=1., mass=.25)),
    'm-shorts': (lambda: bottom('male', H('male', 'calf_l') + .035, ease=.12, hemwide=.34, extra=0), 2, dict(bend=.8, mass=.2)),
    'f-shorts': (lambda: bottom('female', H('female', 'calf_l') + .05, ease=.10, hemwide=.30, extra=0), 2, dict(bend=.8, mass=.2)),
    'm-cargo': (lambda: bottom('male', .03, ease=.11, knee=.26, hemwide=.20, extra=.06, edge=.056), 2, dict(bend=1.8, mass=.35, stiff=20)),
    'f-salwar': (lambda: bottom('female', .07, ease=.16, knee=.52, hemwide=.16, extra=.10, edge=.048), 2, dict(bend=.5, mass=.18)),
    'f-leggings': (lambda: bottom('female', .10, ease=.0, knee=.0, hemwide=.02, extra=.0), 2, dict(bend=1., mass=.2, friction=6, frames=16)),
    'm-jeans': (lambda: bottom('male', .03, ease=.07, knee=.10, hemwide=.14, extra=.05), 2, dict(bend=2.2, mass=.42, stiff=28)),
    'f-jeans': (lambda: bottom('female', .022, ease=.05, knee=.07, hemwide=.13, extra=.035), 2, dict(bend=2.2, mass=.42, stiff=28)),
}
if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    for name in sys.argv[1:] or GARMENTS:
        make, n, cloth = GARMENTS[name]; c = make(); c.panel = tidy(c.panel, c.F); D = c.D; S, F, (panel,) = subdivide(sp.hstack([c.S, sp.csr_matrix(sp.identity(c.S.shape[0]))]).tocsr(), c.F, n, [c.panel]); k = c.S.shape[1]; Sb, Sc = S[:, :k], S[:, k:]
        v = Sb @ c.v0 + Sc @ D; b = body(c.sex); bq = quads('helper-tights'); b = over_trousers(c.sex, b) if hasattr(c, 'slit') else b; st = Sc @ c.stretch if hasattr(c, 'stretch') else np.zeros(len(v))
        sp.save_npz(OUT + name + '.S.npz', Sb.astype('f'))
        np.savez(OUT + name + '.npz', v=v, f=F, panel=panel, body=b, bodyf=bq, stretch=st, color=(.25, .35, .5), **({'pin': np.clip(Sc @ c.pin, 0, 1)} if hasattr(c, 'pin') else {}), **{'c_' + a: x for a, x in cloth.items()}); print(name, len(v), 'verts', len(F), 'quads', 'height', v[:, 1].min().round(3), v[:, 1].max().round(3), 'rims', [len(r) for r in c.rims()])
