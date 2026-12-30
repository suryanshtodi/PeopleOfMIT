"""Builds the shipped parts: python parts.py body | wear [names]. Body = head, limbs and a plain inner body that casts the shadow; wear = everything from bake.py."""
import sys, os, json, numpy as np, scipy.sparse as sp
from functools import lru_cache
from PIL import Image
import mh, cut, glb
from clips import BONES, skeleton, qrot, qinv
TMP = glb.TMP; OUT = glb.OUT
BUILDS = ('heavy', 'slim', 'strong')

@lru_cache(None)
def bone_weights():
    w, names = mh.weights(); W = np.zeros((len(w), len(BONES)))
    for i, n in enumerate(names): W[:, BONES.index(n) if n in BONES else 0] += w[:, i]
    return W

@lru_cache(None)
def build_delta(sex, build):
    """How a build changes the skin, without moving the joints: the skeleton stays the same for all builds."""
    a, b = cut.body(sex), cut.body(sex, build); Ja, Jb = mh.joints(a), mh.joints(b); shift = np.array([Jb[n][0] - Ja[n][0] for n in BONES]); return b - a - bone_weights() @ shift

pair = lambda p: {f'{p}': 1}
def both(p, w=1): return {p.replace('*', 'l'): w, p.replace('*', 'r'): w}
def mix(*ds): return {k: v for d in ds for k, v in d.items()}
# Face layers: (what +1 does, what -1 does). Cranium and eye positions stay, so hair and glasses fit everybody.
FACE = {
    'round': (mix({'head/head-round': .55, 'head/head-fat-incr': .45}, both('cheek/*-cheek-volume-incr', .5)), mix({'head/head-rectangular': .45, 'head/head-fat-decr': .5}, both('cheek/*-cheek-volume-decr', .5))),
    'jaw': ({'chin/chin-width-incr': .8, 'chin/chin-prominent-incr': .4, 'head/head-square': .35}, {'chin/chin-width-decr': .8, 'chin/chin-triangle': .4}),
    'chin': ({'chin/chin-height-incr': .7, 'chin/chin-bones-incr': .3}, {'chin/chin-height-decr': .7, 'chin/chin-prominent-decr': .4}),
    'nosewide': ({'nose/nose-scale-horiz-incr': .55, 'nose/nose-volume-incr': .5, 'nose/nose-flaring-incr': .4}, {'nose/nose-scale-horiz-decr': .5, 'nose/nose-volume-decr': .45, 'nose/nose-point-width-decr': .4}),
    'nosehigh': ({'nose/nose-hump-incr': .55, 'nose/nose-scale-depth-incr': .5, 'nose/nose-greek-incr': .3, 'nose/nose-point-down': .35}, {'nose/nose-curve-concave': .5, 'nose/nose-scale-depth-decr': .5, 'nose/nose-point-up': .35}),
    'lips': ({'mouth/mouth-upperlip-volume-incr': .6, 'mouth/mouth-lowerlip-volume-incr': .6, 'mouth/mouth-lowerlip-height-incr': .4, 'mouth/mouth-upperlip-height-incr': .4}, {'mouth/mouth-upperlip-volume-decr': .5, 'mouth/mouth-lowerlip-volume-decr': .5, 'mouth/mouth-scale-vert-decr': .3}),
    'mouthwide': ({'mouth/mouth-scale-horiz-incr': .7}, {'mouth/mouth-scale-horiz-decr': .6}),
    'eyes': (mix(both('eyes/*-eye-scale-incr', .55), both('eyes/*-eye-height2-incr', .5)), mix(both('eyes/*-eye-scale-decr', .4), both('eyes/*-eye-height2-decr', .4), both('eyes/*-eye-eyefold-down', .4))),
    'brows': ({'eyebrows/eyebrows-trans-down': .5, 'eyebrows/eyebrows-angle-down': .5, 'forehead/forehead-nubian-incr': .3}, {'eyebrows/eyebrows-trans-up': .5, 'eyebrows/eyebrows-angle-up': .5}),
    'cheekbones': (both('cheek/*-cheek-bones-incr', .8), both('cheek/*-cheek-inner-incr', .6)),
}
U = 'expression/units/caucasian/'
EXPRESSION = {
    'blink': {U + 'eye-left-closure': 1, U + 'eye-right-closure': 1},
    'smile': {U + 'mouth-corner-puller': .85, U + 'mouth-retraction': .15, U + 'eye-left-slit': .3, U + 'eye-right-slit': .3, U + 'mouth-part-later': .25},
    'open': {U + 'mouth-open': .8},
    'surprise': {U + 'eyebrows-left-up': .8, U + 'eyebrows-right-up': .8, U + 'eye-left-opened-up': .5, U + 'eye-right-opened-up': .5},
}
LAYERS = list(FACE) + list(EXPRESSION)
def blend(d): return sum(w * mh.target(p) for p, w in d.items()) * .1

def split(groups, keep):
    """Triangles of base-mesh faces with one vertex per (position, uv) pair."""
    q = [(v, t) for g in groups for v, t in mh.base()[2][g]]; V = np.array([v for v, _ in q]); T = np.array([t for _, t in q]); m = keep(V); V, T = V[m], T[m]; key, inv = np.unique(np.stack([V.ravel(), T.ravel()], 1), axis=0, return_inverse=True); F = inv.reshape(-1, 4); return key[:, 0], mh.base()[1][key[:, 1]], np.vstack([F[:, [0, 1, 2]], F[:, [0, 2, 3]]])

def tri_normals(v, T):
    n = np.zeros_like(v); f = np.cross(v[T[:, 1]] - v[T[:, 0]], v[T[:, 2]] - v[T[:, 0]])
    for i in range(3): np.add.at(n, T[:, i], f)
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
@lru_cache(None)
def base_tris(group): q = cut.quads(group); return np.vstack([q[:, [0, 1, 2]], q[:, [0, 2, 3]]])

HEAD_UV = dict(male=(.63, .17, 1., .84), female=(.63, .17, 1., .84))       # window of the MakeHuman sheet that holds the head
def leg_t(v, J):
    t = np.zeros(len(v)); left = v[:, 0] > 0
    for s in 'lr':
        m = left == (s == 'l'); a, b, c = J['thigh_' + s], J['calf_' + s], J['foot_' + s]; u, w = cut.along(v[m], a, b), cut.along(v[m], b, c); t[m] = np.where(u < 1, u, 1 + np.maximum(w, 0))
    return t

def body(sex):
    v = cut.body(sex); W = bone_weights(); arm, leg, J = cut.limbs(sex); N = tri_normals(v, base_tris('body')); neck = J['neck_01']; builds = [build_delta(sex, b) for b in BUILDS]
    # head with neck and the top of the chest, eyes, teeth and lashes
    line = (v[:, 1] - neck[1]) + .55 * (v[:, 2] - neck[2]); hw = W[:, [BONES.index('head'), BONES.index('neck_01')]].sum(1)
    parts = []; jobs = {}
    src, uv, T = split(['body'], lambda V: (line[V].mean(1) > -.105) & (arm[V].mean(1) < .12) & (np.abs(v[V][:, :, 0]).mean(1) < .125)); x0, y0, x1, y1 = HEAD_UV[sex]
    outside = (uv[:, 0] < x0) | (uv[:, 1] < y0) | (uv[:, 1] > y1); kind = np.where(outside, 1, 0)      # chest skin uses the limb sheet
    u = np.where(outside[:, None], uv, (uv - [x0, y0]) / [x1 - x0, y1 - y0]); u[:, 1] = 1 - u[:, 1]
    piece = [dict(src=src, uv=u, T=T, kind=kind, nor=N[src])]
    for s in 'lr':
        g = f'helper-{s}-eye'; es, eu, eT = split([g], lambda V: np.ones(len(V), bool)); c = v[es].mean(0); d = v[es] - c; r = np.linalg.norm(d, axis=1, keepdims=True); en = d / r
        piece.append(dict(src=es, uv=np.stack([en[:, 0] * .5 + .5, .5 - en[:, 1] * .5], 1), T=eT, kind=np.where(en[:, 2] > -.2, 2, 6), nor=en))
    for g, k in (('helper-upper-teeth', 3), ('helper-lower-teeth', 3), ('helper-l-eyelashes-1', 4), ('helper-l-eyelashes-2', 4), ('helper-r-eyelashes-1', 4), ('helper-r-eyelashes-2', 4)):
        es, eu, eT = split([g], lambda V: np.ones(len(V), bool)); eu = (eu - eu.min(0)) / np.maximum(np.ptp(eu, 0), 1e-6); piece.append(dict(src=es, uv=eu, T=eT, kind=np.full(len(es), k), nor=tri_normals(v, base_tris(g))[es] if k == 3 else np.tile([0, .5, .85], (len(es), 1))))
    off = 0; P = dict(src=[], uv=[], T=[], kind=[], nor=[])
    for p in piece: P['src'].append(p['src']); P['uv'].append(p['uv']); P['T'].append(p['T'] + off); P['kind'].append(p['kind']); P['nor'].append(p['nor']); off += len(p['src'])
    P = {k: np.concatenate(x) for k, x in P.items()}; s = P['src']; eye_like = np.isin(P['kind'], (2, 6, 4, 3)); layers = {}
    def layer(d):
        q = v + d; n = tri_normals(q, base_tris('body')) - N; dn = n[s]; dn[eye_like] = 0; return d[s], dn
    for k, (a, b) in FACE.items(): layers[k] = layer((blend(a) - blend(b)) * .5)
    for k, d in EXPRESSION.items(): layers[k] = layer(blend(d))
    closed = P['kind'] == 2
    for k in EXPRESSION: layers[k][0][closed] = 0
    WW = W[s].copy(); WW[P['kind'] >= 2] = 0; WW[P['kind'] >= 2, BONES.index('head')] = 1
    jaw = P['kind'] == 3
    # skin that clothes cover sinks a little, so that it never shows through at the shoulders
    sunk = np.clip((-.040 - line[s]) / .03, 0, 1) * np.clip((np.abs(v[s][:, 0]) - .055) / .03 + np.clip((-.075 - line[s]) / .03, 0, 1), 0, 1) * (P['kind'] < 2)
    head = dict(pos=v[s] - N[s] * (.013 * sunk)[:, None], nor=P['nor'], uv=P['uv'], kind=P['kind'], W=WW, builds=[b[s] for b in builds], layers=layers); lock = np.zeros(len(s), bool)
    face = (v[s][:, 2] > J['head'][2] + .055) & (P['kind'] == 0); lock |= np.isin(P['kind'], (2,)) 
    jobs['head'] = dict(pos=head['pos'], nor=head['nor'], uv=head['uv'], tri=P['T'], targets=[6200, 1500, 320], lock=lock, nw=.5); parts.append(('head', head))
    # arms and legs
    at, lt = cut.arm_t(v, J), leg_t(v, J); wa = arm > .5; wl = leg > .5
    src, uv, T = split(['body'], lambda V: ((arm[V].mean(1) > .62) & (at[V].mean(1) > .1)) | ((leg[V].mean(1) > .9) & (lt[V].mean(1) > .34))); a, l = at[src], lt[src]; isarm = arm[src] > .5; hand = W[src][:, [i for i, b in enumerate(BONES) if b.startswith(('hand', 'thumb', 'index', 'middle', 'ring', 'pinky'))]].sum(1) > .5; foot = v[src][:, 1] < J['foot_l'][1] + .012
    kind = np.where(isarm, np.where(hand, 3, np.digitize(a, [.42, .92, 9])), 4 + np.where(foot, 4, np.digitize(l, [.62, 1.0, 1.62])))
    # every triangle belongs to one region: points on a border exist once per region
    pair, T = np.unique(np.stack([T.ravel(), np.repeat(kind[T].max(1), 3)], 1), axis=0, return_inverse=True); T = T.reshape(-1, 3); kind = pair[:, 1]; src, uv = src[pair[:, 0]], uv[pair[:, 0]]; u = np.stack([uv[:, 0], 1 - uv[:, 1]], 1)
    slim = .009 * (np.isin(kind, (0, 1)) * (1 - cut.smooth_step(.46, .66, cut.arm_t(v, J)[src])))[:, None]      # under a short sleeve the arm steps back, so that coarse levels do not cut through the cloth
    limbs = dict(pos=v[src] - N[src] * slim, nor=N[src], uv=u, kind=kind, W=W[src], builds=[b[src] for b in builds]); jobs['limbs'] = dict(strict=True, pos=limbs['pos'], nor=limbs['nor'], uv=u + kind[:, None] * 3., tri=T, targets=[4600, 900, 220]); parts.append(('limbs', limbs))
    # inner body for shadows
    q = v - N * .007; src, uv, T = split(['body'], lambda V: ~np.isin(V, list({i for g in ('helper-l-eye',) for i in mh.group_verts(g)})).any(1)); _, first, inv = np.unique(src, return_index=True, return_inverse=True); T = inv[T]; src = src[first]
    proxy = dict(pos=q[src], nor=N[src], uv=np.zeros((len(src), 2)), W=W[src], builds=[b[src] for b in builds]); jobs['proxy'] = dict(pos=proxy['pos'], nor=proxy['nor'], uv=proxy['uv'], tri=T, targets=[1500, 420], nw=.1); parts.append(('proxy', proxy))
    lv = glb.levels({f'{sex[0]}-{k}': j for k, j in jobs.items()}); g = glb.Glb(); P0, F0 = skeleton(sex)
    ids, L = lv[f'{sex[0]}-limbs']; print('mixed regions', [int((np.ptp(kind[ids[l]].reshape(-1, 3), 1) > 0).sum()) for l in L])
    for name, p in parts: glb.part(g, name, p, lv[f'{sex[0]}-{name}'])
    g.extras = {'sex': sex, 'bones': BONES, 'parents': PARENTS, 'rest': np.round(P0, 5).tolist(), 'frames': np.round(F0, 6).tolist(), 'layers': LAYERS, 'height': round(float(v[mh.group_verts('body')][:, 1].max()), 4), 'eye': [np.round(v[mh.group_verts(f'helper-{s}-eye')].mean(0), 4).tolist() for s in 'lr'], 'eyeRadius': round(float(np.linalg.norm(v[mh.group_verts('helper-l-eye')] - v[mh.group_verts('helper-l-eye')].mean(0), axis=1).mean()), 5)}
    print(f'body-{sex[0]}.glb', g.save(OUT + f'body-{sex[0]}.glb') // 1024, 'KB')
from clips import PARENT as PARENTS

# what each garment covers on the limbs: upper arm, elbow, forearm, hand, thigh, knee, shin, ankle, foot
COVER = {'tee': [0], 'jersey': [0], 'shirt': [0], 'shirtlong': [0, 1, 2], 'kurta': [0, 1, 2], 'kurti': [0, 1], 'hoodie': [0, 1, 2], 'jeans': [4, 5, 6], 'slim': [4, 5, 6], 'cargo': [4, 5, 6], 'salwar': [4, 5, 6], 'leggings': [4, 5, 6], 'shorts': [4], 'joggers': [4, 5, 6]}
TARGETS = {'shorts': [1500, 420, 110]}
LEGS = ('jeans', 'slim', 'cargo', 'salwar', 'leggings', 'shorts', 'joggers')
def cloth_weights(name, F):
    S = sp.load_npz(f'{TMP}/cut/{name}.S.npz').astype(float); kind = name[2:]
    W = S @ bone_weights(); hand = [i for i, b in enumerate(BONES) if b.startswith(('hand', 'thumb', 'index', 'middle', 'ring', 'pinky', 'head'))]; low = {s: (BONES.index('hand' + s), BONES.index('lowerarm' + s)) for s in ('_l', '_r')}
    for h, l in low.values(): W[:, l] += W[:, h]
    W[:, BONES.index('neck_01')] += W[:, BONES.index('head')]; W[:, hand] = 0
    if kind not in LEGS:                                # a hanging hem follows hips more than thighs
        for s in ('_l', '_r'): t = BONES.index('thigh' + s); W[:, 0] += W[:, t] * .35; W[:, t] *= .65
    import bake; A = bake.smoother(F, len(W))
    for _ in range(10 if kind not in ('kurta', 'kurti') else 40): W = W + .6 * (A @ W - W)
    if kind in ('kurta', 'kurti'):                       # below the hips the front goes with the thighs, the back hangs
        v = np.load(f'{TMP}/cut/{name}.npz')['v']; y0 = cut.H('male' if name[0] == 'm' else 'female', 'pelvis') - .02; far = cut.smooth_step(y0, y0 - .22, v[:, 1]) * (cut.arm_free(S, v) > 0); k = far * np.interp(v[:, 2], [-.06, .06], [.56, .74]); left = cut.smooth_step(-.07, .07, v[:, 0]); D = np.zeros_like(W)
        D[:, 0] = 1 - k; D[:, BONES.index('thigh_l')] = k * left; D[:, BONES.index('thigh_r')] = k * (1 - left); on = cut.smooth_step(y0 + .06, y0 - .04, v[:, 1])[:, None] * (cut.arm_free(S, v) > 0)[:, None]; W = W * (1 - on) + D * on
    return W / W.sum(1, keepdims=True)

def hems(p, G, F, src, thick=.0032, fold=.016, below=9):
    """Cloth edges get thickness and an inside, so that hems, cuffs and collars do not look like paper."""
    E = np.sort(np.stack([F, np.roll(F, -1, 1)], 2).reshape(-1, 2), 1); u, c = np.unique(E, axis=0, return_counts=True); n = int(F.max()) + 1; open_ = np.sort(u[c == 1][:, 0].astype(np.int64) * n + u[c == 1][:, 1]); ga, gb = G.ravel(), np.roll(G, -1, 1).ravel(); a, b = src[ga].astype(np.int64), src[gb].astype(np.int64)
    m = np.isin(np.minimum(a, b) * n + np.maximum(a, b), open_) & (p['pos'][ga][:, 1] < below); q = np.repeat(np.arange(len(G)), 4)[m]; ga, gb = ga[m], gb[m]; d = np.zeros((n, 3)); mid = (p['pos'][ga] + p['pos'][gb]) / 2 - p['pos'][G[q]].mean(1)
    for g in (ga, gb): np.add.at(d, src[g], mid)
    rim = np.unique(np.append(ga, gb)); at = np.full(len(src), -1); at[rim] = np.arange(len(rim)); N = np.zeros((n, 3)); N[src[rim]] = p['nor'][rim]
    for _ in range(10): M = N * 2; np.add.at(M, src[ga], N[src[gb]]); np.add.at(M, src[gb], N[src[ga]]); N = M / np.maximum(np.linalg.norm(M, axis=1, keepdims=True), 1e-9); q2 = d.copy(); np.add.at(q2, src[ga], d[src[gb]]); np.add.at(q2, src[gb], d[src[ga]]); d = q2 / 3
    N = N[src[rim]]; d = d[src[rim]]; d -= N * (d * N).sum(1, keepdims=True); d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9); base = len(src); k = len(rim)
    rows = [(d * thick * .45 - N * thick * .5, d), (-N * thick, -N), (-N * thick * 1.1 - d * fold, -N)]; pos = [p['pos']] + [p['pos'][rim] + o for o, _ in rows]; nor = [p['nor']] + [x for _, x in rows]; T = []; last = lambda g: g
    for i in range(3):
        new = lambda g, i=i: base + i * k + at[g]; T += [np.stack([last(ga), new(ga), new(gb)], 1), np.stack([last(ga), new(gb), last(gb)], 1)]; last = new
    more = lambda x: np.concatenate([x] + [x[rim]] * 3); return dict(pos=np.concatenate(pos), nor=np.concatenate(nor), uv=more(p['uv']), W=more(p['W']), builds=[more(b) for b in p['builds']]), np.concatenate(T), rim

def wear(names):
    jobs, made = {}, {}
    for name in names:
        sex = 'male' if name[0] == 'm' else 'female'; kind = name[2:]; z = np.load(f'{TMP}/baked/{name}.npz'); S = sp.load_npz(f'{TMP}/cut/{name}.S.npz').astype(float); src = z['src']; F = np.load(f'{TMP}/cut/{name}.npz')['f']
        W = cloth_weights(name, F); G = z['f']; T = np.vstack([G[:, [0, 1, 2]], G[:, [0, 2, 3]]]); p = dict(pos=z['v'], nor=z['n'], uv=z['uv'], W=W[src], builds=[(S @ build_delta(sex, b))[src] for b in BUILDS]); p, more, rim = hems(p, G, F, src, below=float(z['v'][:, 1].mean()) if kind in LEGS else 9); T = np.vstack([T, more]); edge = np.zeros(len(p['pos'])); edge[rim] = 1; y = z['v'][rim][:, 1]; low = y[y < y.min() + .06].mean(); made[name] = (p, float(z['metres']), kind, float(low))
        jobs[name] = dict(pos=p['pos'], nor=p['nor'], uv=p['uv'], tri=T, targets=TARGETS.get(kind, [4200, 800, 180]), nw=.25, edge=edge)
    lv = glb.levels(jobs)
    for name, (p, metres, kind, low) in made.items():
        g = glb.Glb(); glb.part(g, name, p, lv[name]); g.extras = {'metres': round(metres, 4), 'covers': COVER.get(kind, []), **({} if kind in LEGS else {'hem': round(low, 4)})}; n = g.save(OUT + name + '.glb'); im = Image.open(f'{TMP}/baked/{name}.png'); im.save(OUT + name + '.webp', quality=88, method=6, alpha_quality=70, exact=True); Image.merge('RGBA', [c.resize((512, 512), Image.LANCZOS) for c in im.split()]).save(OUT + name + '.512.webp', quality=88, method=6, exact=True); print(name, n // 1024, 'KB +', os.path.getsize(OUT + name + '.webp') // 1024, 'KB')

if __name__ == '__main__':
    what, *names = sys.argv[1:]
    if what == 'body': [body(s) for s in names or ('male', 'female')]
    else: wear(names)
